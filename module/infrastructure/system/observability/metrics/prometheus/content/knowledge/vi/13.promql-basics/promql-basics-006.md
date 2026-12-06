# Nhãn thiếu, giá trị rỗng và điều kiện bộ chọn hợp lệ

## 1. Vì sao một matcher tưởng đơn giản có thể làm truy vấn PromQL sai?

Trong chương **PromQL cơ bản** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nhãn (label) quyết định bạn đang chọn các chuỗi thời gian nào. Một metric như `http_requests_total` có thể được công bố bởi nhiều dịch vụ, instance và phương thức HTTP; mỗi tập giá trị nhãn tạo nên một danh tính series riêng. Khi viết PromQL cho Grafana, recording/alerting rules hoặc phân tích TSDB, chỉ cần dùng một bộ chọn nhãn không đúng là biểu đồ có thể hiển thị **No data**, đếm thiếu, đếm trùng hoặc âm thầm gom cả những target ngoài dự kiến.

Ba biểu thức thoạt nhìn gần giống nhau lại có ý nghĩa khác biệt:

```promql
demo_orders_total{region=""}
```

```promql
demo_orders_total{region!=""}
```

```promql
demo_orders_total{region!="ap-southeast-1"}
```

Biểu thức đầu chọn series có `region` **rỗng hoặc không tồn tại**; biểu thức thứ hai chọn `region` **có giá trị khác chuỗi rỗng**; biểu thức thứ ba chọn tất cả series có giá trị `region` khác `ap-southeast-1`, **kể cả series không có nhãn `region`**. Đây là một điểm cốt lõi của cách PromQL so khớp nhãn.

Bài học này tập trung vào:

1. Cấu trúc và bốn toán tử matcher: `=`, `!=`, `=~`, `!~`.
2. Ý nghĩa của **nhãn không tồn tại** và **nhãn có chuỗi rỗng** trong bộ chọn PromQL.
3. Quy tắc **bộ chọn không nêu tên metric** phải chứa matcher không khớp chuỗi rỗng.
4. Regex được **neo toàn bộ chuỗi**, và vì sao `.*` khác `.+`.
5. Khác biệt giữa **vector rỗng**, **sample bằng 0**, **target `up=0`** và **target biến mất**.
6. Lab với exporter chứa các trường hợp có/mất/để trống nhãn, truy vấn PromQL, API và cách kiểm tra.
7. Thiết kế queries, recording/alerting rules và Grafana tránh các lỗi do nhãn thiếu hoặc giá trị rỗng.

## 2. Trước hết: metric name, nhãn và danh tính time series

Một time series của Prometheus gồm **tên metric** và một tập cặp `label_name="value"`. Giá trị sample (ví dụ 0, 5 hoặc 100) biến đổi theo thời gian; nó không nằm trong phần định danh chuỗi.

Ví dụ:

```text
http_requests_total{
  job="checkout",
  instance="checkout-1:8080",
  method="GET",
  code="200"
} 125
```

Nhìn vào đây:

- `http_requests_total` là tên metric.
- `job`, `instance` là các nhãn target phổ biến do scrape configuration/discovery cung cấp.
- `method`, `code` là nhãn thường do ứng dụng xuất qua `/metrics`.
- `125` là giá trị mẫu của Counter tại thời điểm lấy mẫu.

Một giá trị `method="POST"` tạo ra một series **khác** với `method="GET"`, nếu các nhãn khác không đổi. Nếu `method` biến mất sau một lần phát hành ứng dụng, các mẫu mới có thể đi vào một danh tính series khác; series cũ trở nên không còn dữ liệu hiện hành khi ngừng được xuất.

### Nhãn nào do ứng dụng phát, nhãn nào do Prometheus gắn?

```mermaid
flowchart LR
    E["Exporter /metrics<br/>http_requests_total{method=\"GET\"}"] --> S["Scrape"]
    T["Service discovery + target relabeling<br/>job, instance, env, service"] --> S
    S --> M["Metric relabeling"]
    M --> D["TSDB: metric + bộ nhãn cuối"]
    D --> P["PromQL selector / rules / Grafana"]
```

Hãy nhớ: một nhãn như `region` có thể được gắn **ở target** hoặc chỉ có trên **một metric cụ thể trong exporter**. Nếu exporter chỉ thêm `region` cho `demo_orders_total`, điều đó **không có nghĩa** series `up` của cùng target có nhãn `region`. `up` chủ yếu dùng bộ nhãn target sau relabeling, không tự sao chép các nhãn tùy ý của từng metric ứng dụng.

Đây là lý do nên nhìn các nhãn thực tế ngay trong Prometheus, không suy từ tài liệu ứng dụng hoặc một ví dụ metric khác.

## 3. Cấu trúc bộ chọn vector trong PromQL

Một **instant vector selector** có thể có tên metric và một hoặc nhiều label matchers:

```promql
http_requests_total
```

```promql
http_requests_total{job="checkout",method="GET"}
```

```promql
{__name__="http_requests_total",job="checkout"}
```

```promql
{job="checkout",method=~"GET|POST"}
```

Hai cách đầu dùng tên metric trực tiếp. Cách thứ ba dùng nhãn đặc biệt `__name__` để chọn tên metric. Cách cuối **không viết tên metric**, nhưng có matcher `job="checkout"` với giá trị không rỗng nên có thể là một bộ chọn hợp lệ.

### Tên metric là một bộ lọc rất quan trọng

Nếu bạn viết chỉ:

```promql
{job="checkout"}
```

Prometheus có thể trả **mọi metric** thuộc job checkout có series khớp, không chỉ request counter. Trên hệ thống nhiều metric families, truy vấn này có thể rất rộng và tốn tài nguyên. Nếu cần phân tích một tín hiệu cụ thể, nên ưu tiên:

```promql
http_requests_total{job="checkout"}
```

Nếu cần xem nhiều metric names có cùng tiền tố và thực sự muốn lựa chọn đa metric, có thể dùng matcher tên:

```promql
{__name__=~"http_.*",job="checkout"}
```

Trong đó `__name__` là tên nhãn đặc biệt đại diện **tên metric**. Các toán tử khớp áp dụng cho nó, nhưng việc query nhiều metric names có ý nghĩa khác với query một metric được chọn rõ ràng.

## 4. Bốn toán tử so khớp nhãn: bằng, khác, regex, phủ định regex

| Cú pháp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `label="value"` | Bằng chính xác chuỗi value | `method="GET"` |
| `label!="value"` | Giá trị khác chuỗi value | `method!="GET"` |
| `label=~"regex"` | Khớp biểu thức chính quy | `method=~"GET|POST"` |
| `label!~"regex"` | Không khớp biểu thức chính quy | `method!~"GET|POST"` |

Trong PromQL, **regex matcher khớp toàn bộ chuỗi nhãn**. Vì vậy:

```promql
http_requests_total{method=~"GET|POST"}
```

chọn `GET` hoặc `POST`, chứ không chọn một chuỗi dài hơn chỉ vì nó chứa `GET` bên trong. Khi bạn thực sự cần chứa một đoạn văn bản, dùng `.*` ở hai đầu, ví dụ:

```promql
http_requests_total{route=~".*/checkout/.*"}
```

Việc khớp toàn bộ chuỗi không thay đổi sự khác biệt giữa `.*` và `.+`:

- `.*`: khớp **0 hoặc nhiều** ký tự, do đó **khớp chuỗi rỗng**.
- `.+`: khớp **1 hoặc nhiều** ký tự, do đó **không khớp chuỗi rỗng**.
- `^$`: khớp đúng chuỗi rỗng; trong PromQL, không bắt buộc thêm `^`/`$` để matcher regex khớp toàn chuỗi, nhưng cách này dễ diễn giải khi nói về chuỗi rỗng.

Một regex không hợp lệ, ví dụ thiếu dấu đóng ngoặc:

```promql
http_requests_total{method=~"(GET|POST"}
```

sẽ bị PromQL parser từ chối. Hãy phân biệt lỗi cú pháp regex với trường hợp regex **hợp lệ nhưng chọn nhầm series**.

## 5. Nhãn thiếu và giá trị rỗng: khác ở đầu vào nhưng cùng cách khớp chuỗi rỗng

Xét ba series giả lập:

```text
demo_orders_total{source="a",region="ap-southeast-1"} 10
demo_orders_total{source="b",region=""} 20
demo_orders_total{source="c"} 30
```

- Series **a** có `region` và giá trị khác rỗng.
- Series **b** ghi rõ `region=""` ở exposition.
- Series **c** **không có nhãn `region`**.

Khi PromQL đánh giá label matchers, một nhãn **không tồn tại được xử lý như có giá trị chuỗi rỗng cho mục đích matching**. Bởi vậy, không thể chỉ dùng bộ chọn `{region=""}` để phân biệt b với c. Ở một số bước lưu trữ/hiển thị, nhãn rỗng cũng có thể được chuẩn hóa hoặc không được bảo tồn như một chiều khác biệt độc lập; đừng xây logic nghiệp vụ phụ thuộc việc giữ riêng hai trường hợp này.

### Bảng chân trị phải nhớ

| Matcher | a: `region="ap-southeast-1"` | b: `region=""` | c: thiếu `region` |
| --- | :---: | :---: | :---: |
| `region=""` | Không | **Có** | **Có** |
| `region!=""` | **Có** | Không | Không |
| `region="ap-southeast-1"` | **Có** | Không | Không |
| `region!="ap-southeast-1"` | Không | **Có** | **Có** |
| `region=~".*"` | **Có** | **Có** | **Có** |
| `region=~".+"` | **Có** | Không | Không |
| `region!~".+"` | Không | **Có** | **Có** |
| `region=~"^$"` | Không | **Có** | **Có** |

**Điểm dễ sai nhất:** `region!="ap-southeast-1"` **không** có nghĩa “region tồn tại và không phải ap-southeast-1”; nó bao gồm cả series thiếu region. Khi muốn “có region và không phải ap-southeast-1”, hãy kết hợp thêm matcher **khác rỗng**:

```promql
demo_orders_total{
  region!="",
  region!="ap-southeast-1"
}
```

Bạn có thể dùng hai matcher trên cùng một label; chúng cùng được áp dụng theo quan hệ **AND** cho mỗi series.

### Nhãn không tồn tại không tương đương với sample không tồn tại

Ba khái niệm riêng:

1. **Thiếu nhãn:** metric có series, nhưng không có một label key nhất định.
2. **Nhãn có giá trị rỗng:** exporter có thể đưa key với `""`; trong matcher PromQL, nó được khớp như trường hợp thiếu.
3. **Không có series/sample đang chọn được:** expression có thể trả **instant vector rỗng**; trường hợp này không tự bằng giá trị 0.

Lỗi phổ biến là nhìn truy vấn `metric{region=""}` trả 3 series rồi kết luận “3 exporters đã chủ động đặt region rỗng”. Trên thực tế, chúng có thể đơn giản **không khai báo region**.

## 6. Bộ chọn không ghi tên metric phải có matcher không khớp rỗng

PromQL có một quy tắc cú pháp/giới hạn rất quan trọng: **nếu không viết tên metric trực tiếp, bộ chọn phải có ít nhất một label matcher không khớp chuỗi rỗng**. Quy tắc này tránh một bộ chọn chỉ dựa vào điều kiện khớp rỗng quét mọi series không có nhãn tương ứng.

### Trường hợp không hợp lệ

```promql
{job=~".*"}
```

Matcher `job=~".*"` có thể khớp chuỗi rỗng. Nếu nó là matcher duy nhất, bộ chọn **không hợp lệ**.

```promql
{region=""}
```

`region=""` cũng khớp cả nhãn thiếu; bộ chọn không có tên metric và không có matcher nào loại chuỗi rỗng, nên **không hợp lệ**.

```promql
{region="",env=~".*"}
```

Cả hai matchers đều khớp rỗng, vì vậy **vẫn không hợp lệ**. Thêm nhiều matcher không đảm bảo hợp lệ nếu **không matcher nào** loại chuỗi rỗng.

```promql
{region!="prod"}
```

Do nhãn thiếu có giá trị rỗng khi matching, `region!="prod"` cũng khớp rỗng. Đứng một mình và không có metric name, nó **không hợp lệ**.

### Trường hợp hợp lệ

```promql
{job=~".+"}
```

`job=~".+"` đòi hỏi ít nhất một ký tự, nên **không khớp rỗng**.

```promql
{job="checkout"}
```

`job="checkout"` không khớp rỗng.

```promql
{job!="",region=""}
```

`job!=""` **không** khớp giá trị rỗng; nó giới hạn bộ chọn đủ để hợp lệ. Matcher `region=""` sau đó tiếp tục chọn các series region thiếu/rỗng trong tập đã giới hạn.

```promql
{job=~"checkout|payments",region=~".*"}
```

Matcher job có regex không khớp rỗng; toàn bộ selector hợp lệ.

```promql
{__name__=~"demo_.*"}
```

Regex trên tên metric chỉ khớp metric names bắt đầu bằng `demo_`, không khớp chuỗi rỗng.

### Có tên metric trực tiếp thì khác

```promql
demo_orders_total{region=""}
```

**Hợp lệ**: metric name đã xác định phạm vi. Nó chọn series `demo_orders_total` mà region thiếu/rỗng.

```promql
demo_orders_total{region=~".*"}
```

**Hợp lệ** nhưng matcher regex khớp rỗng nên bao gồm cả những series thiếu region. Biểu thức này thường không giúp lọc thêm so với tên metric, có thể khiến người đọc hiểu nhầm rằng region luôn hiện diện.

```promql
{__name__="demo_orders_total",region=""}
```

**Hợp lệ** vì `__name__="demo_orders_total"` là matcher không khớp rỗng, dù không viết tên metric trực tiếp.

### Bảng đối chiếu hợp lệ/không hợp lệ

| Bộ chọn | Kết luận | Lý do |
| --- | --- | --- |
| `demo_orders_total` | Hợp lệ | Có tên metric |
| `demo_orders_total{region=""}` | Hợp lệ | Có tên metric |
| `{region=""}` | **Không hợp lệ** | Không metric name, matcher khớp rỗng |
| `{job=~".*"}` | **Không hợp lệ** | `.*` khớp rỗng |
| `{job=~".+"}` | Hợp lệ | `.+` không khớp rỗng |
| `{job!=""}` | Hợp lệ | Giá trị rỗng bị loại |
| `{job!="checkout"}` | **Không hợp lệ** | Giá trị rỗng khác checkout |
| `{job="checkout",region=""}` | Hợp lệ | Job exact không khớp rỗng |
| `{env=~"prod|staging"}` | Hợp lệ | Regex không khớp rỗng |
| `{env=~".*",region=""}` | **Không hợp lệ** | Cả hai khớp rỗng |
| `{__name__="demo_orders_total"}` | Hợp lệ | Metric name matcher không khớp rỗng |
| `{__name__=~"demo_.*"}` | Hợp lệ | Regex metric name không khớp rỗng |
| `{__name__=~".*"}` | **Không hợp lệ** | Không matcher nào loại rỗng |

**Quy tắc ghi nhớ:** khi thấy bộ chọn dạng `{...}`, hãy tự hỏi: *có ít nhất một matcher loại được chuỗi rỗng không?* Nếu không, hãy thêm tên metric hoặc một điều kiện thực sự có giới hạn. Đừng thêm `job=~".*"` như “phương án sửa” vì nó không giới hạn rỗng.

## 7. Toán tử phủ định thường chọn rộng hơn bạn tưởng

Xét `http_requests_total` có các series:

```text
http_requests_total{method="GET",code="200"} 10
http_requests_total{method="POST",code="201"} 6
http_requests_total{method="PUT",code="409"} 2
http_requests_total{code="500"} 1
```

Truy vấn:

```promql
http_requests_total{method!="GET"}
```

trả **POST**, **PUT** và **series thiếu method**. Không được gọi đây là “mọi request dùng method đã được instrument nhưng không phải GET”.

Muốn chỉ lấy các method hiện diện và khác GET:

```promql
http_requests_total{
  method!="",
  method!="GET"
}
```

Tương tự với regex phủ định:

```promql
http_requests_total{method!~"GET|POST"}
```

chọn PUT **và** series thiếu method, do chuỗi rỗng không khớp regex `GET|POST`.

Nếu muốn “không phải GET/POST nhưng có method”:

```promql
http_requests_total{
  method!~"GET|POST",
  method!=""
}
```

### Khi nào phủ định là đúng?

Phủ định hữu ích khi bạn **muốn bao gồm cả series chưa được gắn nhãn**. Ví dụ đang điều tra một rollout mà label `region` bị thiếu, bộ chọn `region!="ap-southeast-1"` có thể chủ đích tìm tất cả dữ liệu không ở region ấy **cộng cả trường hợp chưa rõ region**. Nhưng nếu dashboard báo cáo dữ liệu “các region khác”, việc gom unknown vào nhóm có tên là sai ngữ nghĩa.

**Thiết kế nhất quán:** nếu một nhãn là bắt buộc để phân tích, hãy áp dụng validation tại exporter/instrumentation hoặc pipeline scrape, thay vì ngầm coi missing label là một giá trị phân loại hợp lệ.

## 8. Regex được neo toàn chuỗi và phép chọn rỗng bằng regex

### Regex khớp toàn bộ chuỗi

```promql
http_requests_total{route=~"/api"}
```

chỉ khớp nếu `route` đúng là `/api`, không tự khớp `/api/orders`. Muốn mọi route bắt đầu bằng `/api/`:

```promql
http_requests_total{route=~"/api/.*"}
```

Muốn chuỗi **có chứa** `orders`:

```promql
http_requests_total{route=~".*orders.*"}
```

Nếu route là đường dẫn có ID động, việc gắn route thô như `/orders/12345` vào nhãn có thể tạo high cardinality. Prometheus query regex không sửa được lỗi thiết kế nhãn: exporter nên dùng route template như `/orders/{id}` theo instrumentation phù hợp.

### Những regex đáng ghi nhớ

| Regex | Khớp rỗng? | Tình huống |
| --- | --- | --- |
| `.*` | Có | Mọi chuỗi, gồm rỗng/missing trong label matcher |
| `.+` | Không | Mọi chuỗi có ít nhất một ký tự |
| `^$` | Có | Chỉ chuỗi rỗng/missing |
| `prod|staging` | Không | Giá trị đúng prod hoặc staging |
| `prod.*` | Không | Các chuỗi bắt đầu bằng prod và dài ít nhất 4 ký tự |
| `.*prod.*` | Không | Chuỗi chứa prod |
| `a*` | Có | Chuỗi rỗng hoặc nhiều ký tự a |
| `(prod|)` | Có | prod **hoặc** chuỗi rỗng |

**Lưu ý:** giá trị là một khoảng trắng `" "` **không** phải chuỗi rỗng `""`. Một nhãn chỉ chứa spaces vẫn khớp `.+`. Nếu hệ thống yêu cầu region chuẩn hóa, cần xử lý trimming/validation từ nguồn thay vì mong `region!=""` loại mọi giá trị “trông như rỗng”.

### Regex và dấu backslash

PromQL có quy tắc escaping cho string literals. Khi dùng **double-quoted strings**, một dấu backslash cần được escape theo cú pháp chuỗi trước khi regex engine nhận được nó. Với ví dụ cơ bản, ưu tiên character classes không cần escape phức tạp:

```promql
http_requests_total{code=~"2[0-9][0-9]"}
```

Nó khớp các mã HTTP dạng ba chữ số 200–299. Không viết `code=~"2.*"` nếu chỉ muốn mã trạng thái HTTP ba chữ số và không muốn chuỗi không hợp lệ lọt qua.

## 9. Lab end-to-end: tạo series có nhãn đầy đủ, nhãn rỗng và nhãn thiếu

Lab dưới đây dùng **một HTTP exporter Python tiêu chuẩn**, một Prometheus chạy qua Docker Compose và một file cấu hình scrape. Nó cố tình phát bốn series để bạn thấy rõ logic matcher. Tất cả hoạt động trong thư mục lab; không cần sửa hệ thống ứng dụng thật.

### 9.1. Chuẩn bị cấu trúc thư mục

Với shell Linux/macOS tương thích POSIX:

```bash
mkdir -p promql-empty-label-lab/config
mkdir -p promql-empty-label-lab/exporter
cd promql-empty-label-lab
```

Sau khi tạo file:

```text
promql-empty-label-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

Trên PowerShell/Docker Desktop, tạo cấu trúc tương đương và điều chỉnh cú pháp tạo thư mục. Compose dựa vào các đường dẫn tương đối so với project; phải bảo đảm host directories được chia sẻ với Docker.

### 9.2. Exporter với bốn nguồn dữ liệu

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        # Counter giả lập tăng theo thời gian.
        elapsed = int(monotonic() - START)
        lines = [
            "# HELP demo_orders_total Demo orders per synthetic source.",
            "# TYPE demo_orders_total counter",
            # Region tồn tại và khác rỗng.
            'demo_orders_total{source="tagged",env="prod",region="ap-southeast-1"} '
            + str(10 + elapsed * 3),
            # Region xuất hiện với chuỗi rỗng.
            'demo_orders_total{source="explicit_empty",env="prod",region=""} '
            + str(20 + elapsed * 2),
            # Không có key region.
            'demo_orders_total{source="missing",env="prod"} '
            + str(30 + elapsed),
            # Staging cũng không có key region.
            'demo_orders_total{source="staging",env="staging"} '
            + str(40 + elapsed),
            "",
        ]
        data = "\n".join(lines).encode("utf-8")
        self.send_response(200)
        self.send_header(
            "Content-Type", "text/plain; version=0.0.4; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Ở đây, nhãn `source` luôn khác nhau để bốn series có danh tính riêng dù hai hoặc ba series cùng không có giá trị region hữu ích. Đây là **Counter mô phỏng**: mỗi giá trị tăng theo số giây từ lúc process bắt đầu. Dùng `rate` sau khi có đủ samples để luyện thêm, nhưng trọng tâm của lab là **label selection**, không phải chất lượng mô hình kinh doanh.

**Một lưu ý quan trọng:** exposition cho phép bạn nhìn thấy sự khác biệt giữa khai báo `region=""` và không khai báo key. Khi vào hệ thống nhãn Prometheus, không được dựa vào việc phân biệt hai trường hợp đó bằng matcher `region=""`.

### 9.3. Cấu hình Prometheus

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-selector
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
          service: orders
          team: platform
```

Nhãn `service` và `team` ở `static_configs.labels` là **nhãn target** áp dụng cho các metrics scrape được, bao gồm `up`. Ngược lại, `env` và `region` trong ví dụ này do exporter phát trên **`demo_orders_total`**, không mặc định gắn vào `up`.

### 9.4. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro
    restart: unless-stopped

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Các tag cố định trong lab chỉ là **ví dụ để tái tạo môi trường**, không khẳng định chúng là bản mới nhất hoặc phù hợp production. Trước triển khai thật phải kiểm tra image nguồn tin cậy, release notes và bản vá bảo mật, cân nhắc pin digest.

Exporter chỉ cần port **nội bộ** 8000, không publish ra host. Prometheus trên host chỉ publish loopback `127.0.0.1:9090` để giảm rủi ro phơi API trong bài tập. Hai containers dùng tên service của Compose để liên lạc; `localhost` trong Prometheus container không trỏ sang exporter.

### 9.5. Khởi động và kiểm tra

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=60 prometheus
```

Đợi một vài scrape intervals rồi mở `http://127.0.0.1:9090`, kiểm tra **Status → Targets**: job `demo-selector` kỳ vọng `UP`.

```promql
up{job="demo-selector"}
```

```promql
demo_orders_total{job="demo-selector"}
```

Kỳ vọng raw metric có **bốn series** với `source="tagged"`, `"explicit_empty"`, `"missing"` và `"staging"`. Nếu bộ lọc job không trả dữ liệu, bắt đầu từ `up`/Targets và kiểm tra đường dẫn/mount; không vội kết luận về label matcher.

## 10. Thực hành bộ chọn trong lab và đối chiếu kết quả

Khi cả bốn series đã được scrape, chạy **từng biểu thức** trong Prometheus:

### 10.1. Chỉ chọn region có giá trị hữu ích

```promql
demo_orders_total{job="demo-selector",region!=""}
```

Kỳ vọng: **một series**, `source="tagged"`, region `ap-southeast-1`.

Biến thể regex tương đương khi label chứa ít nhất một ký tự:

```promql
demo_orders_total{job="demo-selector",region=~".+"}
```

Kỳ vọng: **một series**, vì chỉ tagged có region không rỗng.

### 10.2. Region rỗng hoặc thiếu

```promql
demo_orders_total{job="demo-selector",region=""}
```

Kỳ vọng: **ba series** `explicit_empty`, `missing`, `staging`. Không khẳng định cả ba exporter đều đã chủ động gắn `region=""`; hai series trong số đó hoàn toàn **không có key region**.

Tương tự:

```promql
demo_orders_total{job="demo-selector",region=~".*"}
```

Kỳ vọng: **bốn series**. Regex `.*` khớp cả region có giá trị và region rỗng/missing.

### 10.3. Bộ chọn phủ định bao gồm missing

```promql
demo_orders_total{
  job="demo-selector",
  region!="ap-southeast-1"
}
```

Kỳ vọng: **ba series** rỗng/missing, không có tagged. Truy vấn này không có series “region khác ap-southeast-1 nhưng thực sự có giá trị”, vì lab không khai báo region thứ hai.

Nếu thêm:

```promql
demo_orders_total{
  job="demo-selector",
  region!="",
  region!="ap-southeast-1"
}
```

Kỳ vọng: **vector rỗng**. Không series nào vừa có region khác rỗng vừa khác ap-southeast-1.

### 10.4. Đếm series, không nhầm với giá trị Counter

```promql
count(demo_orders_total{job="demo-selector"})
```

Kỳ vọng: **4**, vì lab có bốn series.

```promql
count(demo_orders_total{job="demo-selector",region=""})
```

Kỳ vọng: **3**.

```promql
count(demo_orders_total{job="demo-selector",region!=""})
```

Kỳ vọng: **1**.

**Đừng nhầm:** `count(...)` đếm số series; nó không cộng số đơn hàng. Vì `demo_orders_total` là Counter, nếu muốn tốc độ đơn hàng thì tính `rate` trên từng series trước rồi mới cộng:

```promql
sum by (env) (
  rate(demo_orders_total{job="demo-selector"}[5m])
)
```

Sau vài phút dữ liệu, kết quả có thể phản ánh tốc độ giả lập theo environment; series thiếu region vẫn tham gia vì query không yêu cầu region. Nếu cần phân tích tốc độ theo region, bạn phải định nghĩa cách xử lý missing region để tránh làm người dùng hiểu sai.

### 10.5. Tách điều kiện region khỏi environment

```promql
demo_orders_total{
  job="demo-selector",
  env="prod",
  region=""
}
```

Kỳ vọng: **hai series** `explicit_empty` và `missing`. Series `staging` cũng không có region nhưng bị loại bởi `env="prod"`.

```promql
demo_orders_total{
  job="demo-selector",
  env!="prod",
  region=""
}
```

Kỳ vọng: **một series** `staging`. Tuy nhiên, trong dữ liệu khác, `env!="prod"` sẽ **bao gồm cả series thiếu env**. Muốn env thực sự có giá trị và khác prod, thêm `env!=""`.

## 11. Thử selector không hợp lệ mà không làm hỏng cấu hình

Trong giao diện Prometheus Expression Browser hoặc API query, nhập:

```promql
{region=""}
```

Kỳ vọng: **parse error** do bộ chọn không nêu tên metric và chỉ có matcher khớp rỗng.

Nhập:

```promql
{region=~".*"}
```

Cũng **không hợp lệ**: regex khớp chuỗi rỗng.

Nhập:

```promql
{region=~".+"}
```

**Hợp lệ**: chọn mọi metric series có nhãn region khác rỗng; có thể trả nhiều metric types trong một hệ thống thật, nên thường cần thêm tên metric/job để giới hạn.

Nhập:

```promql
{job="demo-selector",region=""}
```

**Hợp lệ** nhờ `job="demo-selector"`, nhưng có thể chọn **nhiều metric names** thuộc job, không chỉ `demo_orders_total`. Vì vậy, một selector hợp lệ về cú pháp vẫn có thể **quá rộng về ngữ nghĩa**.

Để giới hạn chính xác:

```promql
demo_orders_total{job="demo-selector",region=""}
```

Đây là dạng nên dùng trong dashboard/cảnh báo cho metric cụ thể.

### Kiểm tra qua HTTP API

Ví dụ câu truy vấn được URL encode tự động:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_orders_total{job="demo-selector",region=""}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Những selector không hợp lệ thường trả phản hồi API báo lỗi kiểu `bad_data`/parser và HTTP status không thành công. Không được so sánh “trả về JSON” với “query thành công”; kiểm tra `status`, `data.resultType`, `data.result` và các trường lỗi khi có.

## 12. Phân biệt vector rỗng, số không, label rỗng và target DOWN

Đây là bốn khái niệm **khác nhau**, dù nhiều dashboard đều có thể hiện một đường phẳng hoặc “No data”.

| Trạng thái | Ví dụ | Có sample đang được chọn không? | Cách đọc |
| --- | --- | --- | --- |
| Giá trị bằng 0 | `up{job="demo-selector"} == 0` khi scrape thất bại | Có, sample `up=0` | Target tồn tại nhưng scrape lỗi |
| Instant vector rỗng | `demo_orders_total{region="eu-west-1"}` khi không có series | Không | Không có dữ liệu phù hợp selector tại thời điểm đánh giá |
| Nhãn rỗng/thiếu | `demo_orders_total{region=""}` | Có thể **có** các series | Region không có giá trị hữu ích |
| Target không còn trong discovery | `up{job="demo-selector"}` không còn series | Có thể không có series `up` hiện hành | Không có target active để scrape |

Ví dụ:

```promql
up{job="demo-selector"} == 0
```

Nếu target đang `UP`, biểu thức này trả **vector rỗng** do phép so sánh **lọc** các samples không đạt điều kiện. Nó không có nghĩa target không tồn tại, và cũng không có nghĩa mẫu trong `up` bằng 0. Muốn xem trạng thái thật, truy vấn:

```promql
up{job="demo-selector"}
```

Ngược lại, nếu job bị gỡ khỏi discovery, có thể không còn series `up` hiện hành để so với 0. Khi đó, một alert `up == 0` **không tự phát hiện** mất hoàn toàn target; phải so với expected inventory hoặc dùng kiểm tra vắng mặt có chủ đích.

### Không dùng `or vector(0)` như “miếng vá” toàn cục

Một biểu thức:

```promql
demo_orders_total{job="demo-selector",region="eu-west-1"} or vector(0)
```

có thể sinh một series 0 **không mang cùng labels** với các series nghiệp vụ thiếu. Điều này không chứng minh orders ở eu-west-1 bằng 0. Nếu mục tiêu là kiểm tra **số series đang hiện diện**, có thể dùng biểu thức đếm với fallback 0:

```promql
count(demo_orders_total{
  job="demo-selector",region="eu-west-1"
}) or vector(0)
```

Nhưng kết quả 0 ở đây có nghĩa **không thấy series phù hợp**, không phải doanh thu/đơn hàng bằng 0. Dashboard phải ghi rõ mục đích panel.

## 13. `absent` và `absent_over_time`: cách diễn đạt sự vắng mặt đúng mục đích

### `absent(v)`

`absent` trả một instant vector có giá trị `1` nếu đầu vào **không có phần tử nào**; nếu đầu vào có ít nhất một series, nó trả **vector rỗng**. Nó không trả số lượng series missing và không kiểm tra từng region đã được biết trước.

```promql
absent(demo_orders_total{
  job="demo-selector",
  env="prod",
  region="eu-west-1"
})
```

Với lab không có region eu-west-1, expression trả một series có giá trị 1. Nhãn trả ra có thể được Prometheus suy ra từ các matcher dạng **bằng giá trị cụ thể**; không nên viết cảnh báo phụ thuộc vào việc regex matcher tự sinh đủ nhãn output.

Khi chỉ cần biết metric có hiện diện hay không cho một job:

```promql
absent(demo_orders_total{job="demo-selector"})
```

Nếu exporter trả bất kỳ `demo_orders_total` nào trong job, `absent(...)` trả vector rỗng. Nếu toàn bộ metric family không còn, biểu thức trả 1 sau khi dữ liệu hiện hành thực sự vắng mặt.

### `absent_over_time(v[window])`

Khi cần tránh cảnh báo vì thiếu một vài scrape mẫu, có thể hỏi metric có **vắng mặt trong toàn bộ khoảng thời gian** không:

```promql
absent_over_time(
  demo_orders_total{job="demo-selector",env="prod"}[10m]
)
```

Trả 1 nếu không có series samples nào trong range vector đầu vào suốt 10 phút; nếu có ít nhất một sample trong cửa sổ, trả vector rỗng. `absent_over_time` không đồng nghĩa với một câu hỏi về **số target mong đợi** khi job có nhiều targets: chỉ cần **một** target còn phát metric là toàn expression không absent.

Nếu cần giám sát từng instance, cần kết hợp inventory/nhãn instance hoặc thiết kế recording rules với scope tương ứng.

### Phân biệt hàm `absent` với matcher label rỗng

```promql
absent(demo_orders_total{region=""})
```

không cho biết có bao nhiêu series thiếu `region`. Nó trả 1 **chỉ khi không series nào khớp** điều kiện region rỗng/missing. Khi lab đang có ba series như vậy, kết quả sẽ rỗng.

Một câu hỏi khác:

```promql
count(demo_orders_total{region=""})
```

cho số lượng series có region rỗng/missing (3 trong lab). Chọn hàm theo câu hỏi vận hành, không thay thế hai loại logic cho nhau.

## 14. Kết hợp `and`, `or` và `unless` khi một nhãn có thể thiếu

PromQL có các toán tử tập hợp nhị phân trên instant vectors:

- `and`: giữ các phần tử bên trái có phần tử matching bên phải.
- `or`: union các phần tử với quy tắc matching phù hợp.
- `unless`: giữ các phần tử bên trái **không** có phần tử matching bên phải.

Chúng thao tác trên **tập series** và bộ nhãn matching, không tự sửa dữ liệu missing.

### Ví dụ một bộ lọc đơn giản

```promql
demo_orders_total{job="demo-selector",env="prod"}
and on (job, instance, source)
demo_orders_total{job="demo-selector",region!=""}
```

Với lab, biểu thức giữ `source="tagged"` vì nó vừa thuộc prod vừa có region không rỗng. Nhưng phép `and on(...)` chỉ có nghĩa hợp lý khi các nhãn dùng làm khóa **đủ để phân biệt series** trong tập đang chọn. Không tùy tiện viết `on(job)` nếu trong job có nhiều sources/instances, vì một match có thể làm giữ những series không liên quan.

### `unless` để so một tập expected với actual

Giả sử inventory riêng công bố metric:

```text
expected_orders_source{job="demo-selector",source="tagged"} 1
expected_orders_source{job="demo-selector",source="missing"} 1
```

Đây là **metric giả định do inventory/exporter khác xuất**, không phải metric có sẵn trong Prometheus hay lab. Khi đã bảo đảm bộ nhãn canonical, có thể truy vấn:

```promql
(expected_orders_source == 1)
unless on (job, source)
demo_orders_total{job="demo-selector"}
```

Nó giữ expected sources **không có bất kỳ series `demo_orders_total` nào matching** theo job/source. Tuy nhiên, metric bên phải có thể chứa nhiều region/env series cho một source, và một source có giá trị Counter bằng 0 vẫn **được tính là hiện diện**. Đây là kiểm tra **presence**, không phải kiểm tra số đơn hàng.

### Tránh ghi “missing” vào region trong query một cách tùy tiện

Khi bạn muốn tính tổng theo các region và gộp những series thiếu nhãn vào nhóm có tên `unknown`, có thể sử dụng một chuẩn hóa ở tầng instrumentation hoặc relabeling. Trong PromQL, `label_replace` là một công cụ biến đổi label tại **kết quả truy vấn**:

```promql
label_replace(
  demo_orders_total{job="demo-selector"},
  "region",
  "unknown",
  "region",
  "^$"
)
```

Regex `^$` khớp giá trị region rỗng; một region **không tồn tại** cũng được xử lý là chuỗi rỗng khi matching. Sau biến đổi, có thể gom những series đó dưới nhãn `region="unknown"`.

**Giới hạn:** cách này **không phân biệt được** exporter chủ động xuất `region=""` với exporter không có key region; cả hai đều vào unknown. Nếu một series đã tồn tại với region="unknown", kết quả truy vấn có thể trùng bộ nhãn khi các nhãn còn lại cũng giống nhau. Không xem `label_replace` là phương án sửa data contract lâu dài nếu các nhãn đã bị ingest sai; ưu tiên định nghĩa schema ổn định tại nguồn và kiểm chứng cardinality.

## 15. Aggregation theo nhãn rỗng: hiểu điều gì bị gom vào nhau

Một query:

```promql
count by (region) (
  demo_orders_total{job="demo-selector"}
)
```

không đơn giản là “mỗi region có một bucket”. Với dữ liệu lab:

- `region="ap-southeast-1"` được phân biệt.
- Các series `region=""` hoặc **không có region** đều không có một region hữu ích để trình bày. Khi aggregation, không nên coi chúng là hai nhóm nghiệp vụ độc lập một cách đáng tin.

Điều này đặc biệt quan trọng với:

```promql
sum by (region) (
  rate(demo_orders_total{job="demo-selector"}[5m])
)
```

Một nhóm không có region hữu ích có thể chứa nhiều loại traffic: region chưa được xác định, chưa được instrumentation hoặc bị relabel sai. Không gọi nhóm đó là “other regions” trừ khi đã định nghĩa rõ semantics.

### Thêm nhãn phân loại unknown theo hợp đồng

Cách thích hợp hơn cho hệ thống thực là xuất:

```text
demo_orders_total{region="ap-southeast-1",source="tagged"} ...
demo_orders_total{region="unknown",source="explicit_empty"} ...
demo_orders_total{region="unknown",source="missing"} ...
```

nhưng cần thống nhất rằng `"unknown"` là một giá trị nằm trong danh mục hợp lệ, không phải một region thật. Có thể kèm một metric chất lượng telemetry để phát hiện tỉ lệ unknown tăng, thay vì tự động coi unknown là số 0.

### Không dùng nhãn tùy ý để phân biệt missing

Nhãn như `missing_reason="<message dài động>"` hoặc `source_file="<path có ID ngẫu nhiên>"` có thể tạo high cardinality. Nên dùng danh mục nhỏ, ví dụ `missing_reason="not_in_inventory"` hoặc `"not_instrumented"` khi thật sự có khả năng phân biệt chúng tại nguồn.

## 16. Thực tế với `up`, service discovery và relabeling

Nhãn rỗng có thể xuất hiện **từ target discovery** hoặc **từ metric exposition**. Hai trường hợp có mức tác động khác nhau.

### 16.1. Thiếu nhãn target do file SD

Ví dụ:

```yaml
scrape_configs:
  - job_name: checkout-file-sd
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/checkout-*.json
```

File SD:

```json
[
  {
    "targets": ["checkout-a:8080"],
    "labels": {"env": "prod", "service": "checkout"}
  },
  {
    "targets": ["checkout-b:8080"],
    "labels": {"service": "checkout"}
  }
]
```

Target thứ hai **thiếu env**. Khi Prometheus đã discover và scrape targets, có thể:

```promql
up{job="checkout-file-sd",env=""}
```

để tìm series `up` có env thiếu/rỗng trong job đó; selector hợp lệ vì có tên metric. Khi target ở trạng thái UP hay DOWN, `up` vẫn là một metric target-level nên giúp phân biệt **thiếu nhãn** với **scrape thất bại**.

### 16.2. Relabeling `keep` với nhãn rỗng

Một quy tắc:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

loại target thiếu env hoặc env rỗng **trước khi scrape**. Khi đó, `up{job="checkout-file-sd",env=""}` không trả target bị loại vì target không còn active; phải xem **dropped targets/discovered labels** qua API hoặc UI.

Ngược lại:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: ".*"
    action: keep
```

khớp cả chuỗi rỗng nên **không loại** target thiếu env. Đừng dùng regex `.*` nếu mục đích là bắt buộc một nhãn có giá trị.

Để chỉ giữ target có env khác rỗng:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: ".+"
    action: keep
```

**Cảnh báo ngữ cảnh:** regex trong `relabel_configs` và trong PromQL có mục đích khác nhau, dù cả hai thường dùng biểu thức được neo toàn chuỗi. Relabeling thay **tập targets trước scrape**; PromQL matcher chọn **series đã ingest**. Một target bị drop ở relabeling không thể được phục hồi chỉ bằng PromQL.

### 16.3. Metric relabeling có thể làm missing metric giả

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "demo_.*"
    action: drop
```

Nếu exporter phát `demo_orders_total` nhưng rule này drop toàn bộ `demo_*` trước ingest, query trả vector rỗng dù `up=1`. Không giải thích đây là lỗi do `region=""` trước khi kiểm tra `metric_relabel_configs`.

## 17. PromQL label matcher và no-data trong Grafana

Khi panel hiển thị **No data**, hãy phân tích theo thứ tự:

1. **Datasource/time range**: Grafana trỏ đúng Prometheus chưa? Có mẫu trong thời gian chọn không?
2. **Tên metric**: `demo_orders_total` có tồn tại tại Prometheus không?
3. **Job/instance**: có đang lọc nhãn cũ do rollout đổi `job_name` hoặc target IP không?
4. **Các nhãn tùy chọn**: `region!="prod"` có vô tình kéo thêm missing region không? `region!=""` có làm mất toàn bộ dữ liệu vì tất cả exporters không có region không?
5. **Metric type**: `rate` đang đọc Counter có đủ ít nhất hai samples không? Có chọn khoảng cửa sổ đủ dài không?
6. **Scrape state**: `up` vẫn 1 nhưng metric thiếu, hay target `up=0`, hay target biến mất khỏi discovery?
7. **Relabeling**: target bị `keep/drop`, hoặc metric bị metric relabel drop?

### Biểu đồ không nên tự thay missing bằng zero

Ví dụ một panel latency chưa có metric cho service mới. Nếu thêm:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(http_request_duration_seconds_bucket{job="checkout"}[5m]))
) or vector(0)
```

người xem có thể hiểu p95 latency bằng 0 giây, trong khi hệ thống thực sự **không đủ dữ liệu histogram**. Đây là một kết luận sai. Hãy báo trạng thái telemetry thiếu riêng.

### Dashboard variable và nhãn rỗng

Nếu dashboard dùng variable `region` dựa trên label values, có thể tồn tại giá trị rỗng, mất nhãn hoặc tên region đã đổi. Variable không được giả định luôn trả một giá trị có ý nghĩa. Nên có một lựa chọn tường minh **unknown/unspecified** nếu nghiệp vụ cần, cùng phần mô tả rõ.

Trước khi bật chế độ multi-select/All, kiểm tra regex mà Grafana sinh, không nhầm `.*` với “chỉ mọi region có tên”. Khi variable tạo matcher `region=~".*"`, nó có thể **bao gồm các series thiếu region**.

## 18. Recording rules và alerting rules cho vấn đề nhãn thiếu

### 18.1. Recording rule theo nhãn đủ dữ liệu

Giả sử phần tích hợp thật yêu cầu metrics orders có `env` và `region` không rỗng, bạn có thể tạo một recording rule chỉ chọn dữ liệu đủ chuẩn:

```yaml
groups:
  - name: orders-label-contract
    interval: 30s
    rules:
      - record: orders:rate5m:by_env_region
        expr: |
          sum by (env, region) (
            rate(
              demo_orders_total{
                job="demo-selector",
                env!="",
                region!=""
              }[5m]
            )
          )
```

Rule này **loại missing region**, không tự sửa dữ liệu. Một dashboard chỉ nhìn vào recording rule sẽ không thấy traffic của exporters chưa có region. Do đó, cần giám sát **telemetry completeness** riêng:

```promql
count(demo_orders_total{job="demo-selector",region=""})
or vector(0)
```

Diễn giải: số series orders có region rỗng/missing trong job, không phải số đơn hàng thiếu region. Nếu một exporter có 100 series phân chia theo route/method và thiếu region, phép đếm là 100; dùng các nhãn canonical/aggregation phù hợp nếu cần đếm số **targets** thực tế.

### 18.2. Alert khi còn series thiếu region

```yaml
groups:
  - name: orders-telemetry-quality
    rules:
      - alert: OrdersRegionLabelMissingOrEmpty
        expr: |
          count(
            demo_orders_total{
              job="demo-selector",
              region=""
            }
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Có series orders thiếu giá trị region"
          description: "Kiểm tra exporter instrumentation và labels sau ingest."
```

Đây là **alert ví dụ** cho hợp đồng nhãn yêu cầu mọi series có region. Nếu ứng dụng được phép không gắn region (ví dụ staging), phải bổ sung selector `env="prod"` hoặc xác định contract phù hợp trước khi bật production.

### 18.3. Alert khi cả metric family biến mất

```yaml
groups:
  - name: orders-metric-presence
    rules:
      - alert: OrdersMetricFamilyMissing
        expr: |
          absent(demo_orders_total{job="demo-selector"})
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Không còn series demo_orders_total trong job"
```

Alert này firing khi **toàn metric family vắng mặt** theo selector đã chọn. Nếu còn một instance phát metric, alert không nhận diện các instances khác đã mất metric. Với production, cần đối chiếu mỗi instance mong đợi với inventory/`up`, không chỉ dùng `absent` tổng quát.

### 18.4. Alert job target DOWN và mất target phải riêng

```yaml
groups:
  - name: scrape-availability
    rules:
      - alert: DemoSelectorScrapeDown
        expr: up{job="demo-selector"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được target demo-selector"
```

Nếu job bị gỡ khỏi discovery và không còn `up`, rule này không tự firing. Để phát hiện mất target, nên dựa trên inventory/mức target count mong đợi; `absent(up{job="demo-selector"})` là một tín hiệu kiểm tra job vắng mặt khi job đó **bắt buộc phải tồn tại** và đủ thời gian hội tụ.

## 19. Lỗi thường gặp khi dùng nhãn thiếu/giá trị rỗng

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán |
| --- | --- | --- |
| `{region=""}` báo parse error | Selector không có tên metric, matcher khớp rỗng | Thêm metric name hoặc matcher không khớp rỗng |
| `{job=~".*"}` báo parse error | `.*` khớp chuỗi rỗng | Dùng tên metric, hoặc điều kiện `job=~".+"` khi phù hợp |
| `metric{region=""}` trả nhiều series hơn mong đợi | Gồm cả missing region và explicit empty | Xem raw labels, kiểm tra exporter |
| `metric{region!="prod"}` kéo thêm traffic unknown | Phủ định bao gồm missing label | Thêm `region!=""` nếu chỉ muốn region có giá trị |
| `metric{region=~".*"}` gần như không lọc | Regex khớp cả rỗng | Dùng `region=~".+"` khi cần tồn tại có giá trị |
| `metric{region=~"us"}` không khớp `us-east` | Regex được neo toàn chuỗi | Dùng `us.*` nếu đó là mục tiêu |
| Matcher hợp lệ nhưng vector rỗng | Không series phù hợp hoặc series stale | Bỏ lần lượt filters, xem raw metric/time |
| `up=1` nhưng metric thiếu | Instrumentation hoặc metric relabeling | So exporter `/metrics` với Prometheus |
| `up==0` rỗng nhưng target thật đã bị xóa | Không còn series `up` hiện hành | So expected targets với discovery |
| Rule với `region!=""` mất traffic | Nguồn dữ liệu chưa gắn region | Đếm missing series, sửa data contract |
| Aggregation theo region có nhóm khó hiểu | Missing/empty không mang region hữu ích | Chuẩn hóa unknown tại nguồn và monitor tỷ lệ |
| Grafana variable All làm xuất hiện unknown | Matcher regex `.*` khớp missing | Review variable-generated PromQL |
| `count(...)` trả vector rỗng thay vì 0 | Không có series vào phép aggregation | Chỉ dùng `or vector(0)` khi mục tiêu là **đếm presence** |
| `absent(...)` không firing dù một instance mất | Còn instance khác phát cùng metric family | So theo expected instance inventory |
| Tăng series sau deploy | Nhãn mới/biến thể giá trị, nhiều jobs/instances | So cardinality và hợp đồng nhãn |

### Quy trình chẩn đoán trong 7 bước

1. **Xác định câu hỏi:** cần phân tích giá trị số, số series, target health hay sự hiện diện của nhãn?
2. **Chạy selector thô:** `demo_orders_total` rồi thêm `job` và các labels từng bước.
3. **Xem matcher:** `=""`/`=~".*"` có bao gồm missing? `!="prod"` có vô tình lấy unknown?
4. **Kiểm tra hợp lệ:** với selector không có metric name, có matcher nào **không khớp rỗng** không?
5. **Kiểm tra nguồn:** exporter có phát nhãn? scrape/target relabeling có thêm hoặc bỏ nhãn?
6. **Kiểm tra thời gian:** có sample hiện hành, đủ cửa sổ `rate`, hay series đã stale?
7. **Xác minh hệ quả:** dashboard, rules, aggregation, cardinality và expected inventory có còn đúng hợp đồng?

## 20. Bài tập và đáp án gợi ý

### Bài 1 — Đếm series theo matcher

Cho ba series:

```text
orders_total{region="vn"} 8
orders_total{source="b",region=""} 4
orders_total{source="c"} 3
```

Hỏi `orders_total{region=""}` có thể chọn bao nhiêu series?

**Đáp án:** **2**: series có region rỗng và series thiếu region. Metric name `orders_total` làm selector hợp lệ. Nếu các nhãn cuối vô tình trùng nhau, phải kiểm tra việc ingest/danh tính series thực tế trước khi đếm, nhưng trong ví dụ chúng khác nhau bởi `source`.

### Bài 2 — Điều kiện hợp lệ

Đánh dấu hợp lệ/không hợp lệ:

```text
A. {env=~".*"}
B. {env=~".+"}
C. orders_total{env=""}
D. {env!="prod"}
E. {job="orders",env=""}
F. {__name__="orders_total",env=""}
```

**Đáp án:** A **không hợp lệ**, B **hợp lệ**, C **hợp lệ**, D **không hợp lệ**, E **hợp lệ**, F **hợp lệ**. Điều kiện là có tên metric trực tiếp hoặc, khi không có tên metric, phải có ít nhất một matcher không khớp chuỗi rỗng.

### Bài 3 — Phủ định và missing

Một metric có `region="vn"`, `"sg"` và một series không có `region`. Hỏi `region!="vn"` lấy những series nào?

**Đáp án:** `"sg"` **và** series thiếu region. Muốn chỉ region có giá trị khác vn, dùng cả `region!="vn"` và `region!=""`.

### Bài 4 — `.*` hay `.+`?

Một dashboard chỉ muốn region có ít nhất một ký tự. Nên dùng biểu thức nào?

```promql
orders_total{region=~".*"}
```

hay:

```promql
orders_total{region=~".+"}
```

**Đáp án:** `region=~".+"`. `.*` khớp cả empty/missing. Nhưng nếu region là chuỗi chỉ gồm spaces, `.+` vẫn khớp, nên validation ở nguồn vẫn cần.

### Bài 5 — No data so với 0

Truy vấn `up{job="checkout"} == 0` trả rỗng. Có thể kết luận tất cả checkout instances đều UP?

**Đáp án:** không. Có thể tất cả targets hiện hành đều UP, nhưng cũng có thể job không còn targets hoặc selector không khớp nhãn hiện tại. Hỏi `up{job="checkout"}` trực tiếp và so với expected inventory.

### Bài 6 — `absent` dùng để làm gì?

`absent(orders_total{job="checkout"})` trả vector rỗng khi còn một instance phát orders metric, dù 9 instance khác không phát. Điều này là bug?

**Đáp án:** không. `absent` đánh giá **toàn bộ vector đầu vào**, không kiểm tra từng instance kỳ vọng. Cần dùng expected-instance metric/inventory và vector matching hoặc metric presence rule theo từng target.

### Bài 7 — Regex có neo toàn chuỗi

Giá trị `route="/api/orders"`. Matcher `route=~"/api"` có chọn series không?

**Đáp án:** không. Regex trong PromQL matcher khớp toàn bộ nhãn. Dùng `route=~"/api/.*"` nếu muốn các route dưới `/api/`. Không biến URL có ID động thành label values.

### Bài 8 — Tách thiếu nhãn từ target và metric

Exporter phát:

```text
orders_total{region="vn"} 10
```

nhưng file SD không có nhãn target `region`. Hỏi `up{job="orders",region="vn"}` có nhất thiết trả dữ liệu không?

**Đáp án:** **không**. `up` là series do Prometheus tạo cho target; nhãn `region` chỉ xuất hiện trong metric ứng dụng không tự động được gắn vào `up`. Muốn target-level region, cần thiết kế nó ở service discovery/relabeling.

### Bài 9 — Nhóm “unknown”

Hai nguồn dữ liệu có region rỗng và region thiếu. PM muốn dashboard phân biệt “chưa nhập region” với “exporter không instrument region”. `region=""` có phân biệt không?

**Đáp án:** không. Phải có dữ liệu bổ sung từ nguồn: validation status hoặc một nhãn `missing_reason` có miền giá trị kiểm soát, hoặc truy vết bên ngoài. Bộ chọn PromQL không thể suy nguyên nhân thiếu label nếu schema không mang thông tin đó.

### Bài 10 — Dự đoán kết quả lab

Lab có bốn series `source=tagged,explicit_empty,missing,staging`. Đếm:

```promql
count(demo_orders_total{job="demo-selector",env="prod",region=""})
```

**Đáp án:** 2 (`explicit_empty` và `missing`); tagged có region khác rỗng, staging có env khác prod.

### Bài 11 — Sửa alert thiếu metric

Bạn có:

```promql
up{job="checkout"} == 0
```

và muốn cảnh báo cả khi target biến mất hoàn toàn. Chỉ đổi thành `up != 1` có đủ không?

**Đáp án:** không. `up != 1` vẫn chỉ làm việc trên series `up` **đang tồn tại**; một target không còn discovery không có sample `up` để so. Dùng expected inventory/target count hoặc `absent(up{job="checkout"})` trong phạm vi job bắt buộc tồn tại.

### Bài 12 — Chọn nhanh một selector an toàn

Yêu cầu: chọn `orders_total` của job checkout, chỉ các series có `region` không rỗng và chỉ `env` là prod hoặc staging.

```promql
orders_total{
  job="checkout",
  region!="",
  env=~"prod|staging"
}
```

**Đáp án:** selector hợp lệ và thể hiện đúng yêu cầu. Nếu nguồn có region chỉ là khoảng trắng, matcher không thể tự xác nhận region hợp lệ theo danh mục; phải validate ở nguồn.

## 21. Checklist trước khi lưu một PromQL selector vào rules hoặc Grafana

- [ ] Đã xác định rõ **metric name** và kiểu dữ liệu (Counter, Gauge, Histogram).
- [ ] Nếu không viết metric name, có ít nhất một matcher **không khớp chuỗi rỗng**.
- [ ] Đã nhớ `label=""` chọn cả nhãn rỗng **và nhãn thiếu**.
- [ ] Đã nhớ `label!="value"` có thể chọn nhãn thiếu nếu `value` khác rỗng.
- [ ] Đã phân biệt `.*` (khớp rỗng) với `.+` (không khớp rỗng).
- [ ] Đã nhớ PromQL regex matchers được **neo toàn bộ chuỗi**.
- [ ] Đã xem raw label keys/values và không giả định `up` mang mọi nhãn do exporter phát.
- [ ] Query đã được giới hạn theo `job`/`service`/`env`/`cluster` phù hợp; không vô ý quét mọi metric.
- [ ] Đã phân biệt **vector rỗng**, **sample bằng 0**, **missing label** và **target biến mất**.
- [ ] `absent` hoặc `absent_over_time` được dùng cho kiểm tra presence có chủ đích, không thay thế expected inventory.
- [ ] Các phép `count`/`sum` có ý nghĩa đúng; Counter được `rate` trước khi tổng hợp nhiều instances.
- [ ] Không bổ sung `or vector(0)` để che tín hiệu telemetry bị thiếu.
- [ ] Nếu chuẩn hóa `unknown`, đã định nghĩa rõ nghĩa và nguồn sở hữu, không vô tình tạo trùng series.
- [ ] Label cardinality và nhãn thay đổi theo rollout được kiểm soát trước khi tạo recording rules.
- [ ] Đã kiểm thử trực tiếp expression trên dữ liệu thật và kiểm tra phản hồi API/biểu đồ khi thiếu nhãn.

### Tài liệu chính thức để đối chiếu khi dùng phiên bản cụ thể

- **Prometheus — Basics of PromQL:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus — Operators:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **Prometheus — Functions (absent, absent_over_time, label_replace):** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — Metric and Label Naming:** https://prometheus.io/docs/practices/naming/
- **Prometheus — Recording Rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/

Các đường dẫn tài liệu giúp xác minh hành vi theo phiên bản Prometheus bạn đang chạy. Khi tạo lab hoặc áp dụng vào production, nhớ kiểm tra `promtool`/Prometheus version, nhãn sau scrape, điều kiện query và các quy tắc relabeling đang hoạt động.

**Kết luận:** trong PromQL, **thiếu label** và **label có giá trị rỗng** được xử lý giống nhau khi kiểm tra matcher so với chuỗi rỗng. Điều này khiến `label=""`, `label!="something"` và `label=~".*"` có phạm vi chọn rộng hơn trực giác của người mới học. Khi không ghi tên metric, cần có ít nhất một matcher **không khớp rỗng** để bộ chọn hợp lệ. Hiểu rõ ba nguyên tắc đó cùng sự khác biệt giữa **No data** và **0** là nền tảng để viết PromQL, Grafana panels và recording/alerting rules đúng, đặc biệt khi service discovery, relabeling hoặc instrumentation làm một số nhãn không xuất hiện.
