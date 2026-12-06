# label_replace và label_join để biến đổi nhãn trong kết quả truy vấn

Trong một hệ thống giám sát lớn, nhãn Prometheus có thể đến từ ứng dụng, exporter, service discovery, target relabeling hoặc từ nhiều nhóm vận hành khác nhau. Một nhóm đặt `service="payments/checkout"`, nhóm khác dùng `job="checkout"`; dashboard lại muốn hiển thị `application="checkout"` hoặc ghép `environment` và `region` thành một chiều `location`. Không phải lúc nào bạn cũng sửa ngay được instrumentation hay cấu hình scrape. **`label_replace()` và `label_join()`** là hai hàm PromQL giúp **biến đổi nhãn ngay trong kết quả truy vấn**, trước khi thực hiện aggregation, vector matching, recording rule hoặc hiển thị Grafana.

Bài thuộc chương **Hàm PromQL** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Khi vận hành Prometheus từ chuỗi thời gian, scrape, discovery, relabeling đến PromQL, rules, TSDB và Grafana, cần hiểu rõ giới hạn của các hàm này: **chúng không sửa các samples đã lưu trong TSDB, không đổi nhãn ở exporter và không thay thế bộ lọc tại bước scrape**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc đúng cú pháp, số lượng/thứ tự tham số và kiểu dữ liệu đầu vào/đầu ra của `label_replace()` và `label_join()`.
2. Trích xuất một phần nhãn bằng regular expression RE2, sử dụng nhóm `$1`, `$2` hoặc nhóm có tên `$name`.
3. Ghép nhiều nhãn thành một giá trị theo separator và thứ tự source labels đã chọn.
4. Dự đoán hành vi khi nhãn nguồn thiếu, regex không khớp hoặc nhãn đích đã tồn tại.
5. Phân biệt hai hàm PromQL với `relabel_configs`, `metric_relabel_configs` và `write_relabel_configs`.
6. Kết hợp biến đổi nhãn với `sum by(...)`, `rate()` và biểu thức alert/recording rule mà không phá ngữ nghĩa Counter.
7. Nhận diện rủi ro trùng labelset, nhãn không ổn định, cardinality và chi phí CPU của regex lúc query.
8. Kiểm chứng truy vấn qua Expression Browser/HTTP API, đọc labels kết quả và khắc phục lỗi thường gặp.

## 2. Dữ liệu mẫu và ý nghĩa của việc đổi nhãn

Giả sử Prometheus có ba series của metric `up`:

```text
up{job="checkout",instance="10.20.0.11:8080",environment="production",region="eu"} 1
up{job="catalog",instance="10.20.0.12:8080",environment="production",region="us"} 1
up{job="checkout",instance="10.20.0.13:8080",environment="staging"} 0
```

Đây là **dữ liệu giả lập**; `up` do Prometheus tạo ra khi scrape target. Các labels chỉ để luyện tập, không khẳng định target thật của bạn có `environment` hoặc `region`.

Một time series được nhận diện qua **tên metric + toàn bộ tập labels**. Hai series đầu có `up=1`, series cuối có `up=0`, nhưng `label_replace`/`label_join` sẽ **không chuyển 1 thành 0 hay ngược lại**. Chúng chỉ thêm/thay đổi nhãn trên các phần tử **instant vector** được trả về.

```mermaid
flowchart LR
    EXP["Exporter / target labels"] --> SCR["Prometheus scrape<br/>relabel / metric relabel"]
    SCR --> TSDB["TSDB: samples và labels gốc"]
    TSDB --> Q["PromQL selector"]
    Q --> X["label_replace / label_join"]
    X --> AGG["sum by / matching / rules / Grafana"]
    TSDB -. "Không bị sửa bởi hai hàm" .-> TSDB
```

Nếu truy vấn ngay sau đó không còn dùng nhãn vừa tạo, giá trị mới **không tự được ghi ngược vào TSDB**. Chỉ khi bạn viết **recording rule** với biểu thức này thì Prometheus mới lưu **một metric mới chứa các labels của kết quả rule**; series gốc vẫn giữ nguyên.

## 3. So sánh nhanh hai hàm

| Đặc điểm | `label_replace()` | `label_join()` |
|---|---|---|
| Mục đích | Dùng **regex** để suy ra giá trị nhãn đích từ **một nhãn nguồn** | **Ghép** các giá trị từ **một hoặc nhiều nhãn nguồn** |
| Đầu vào | **Instant vector** | **Instant vector** |
| Đầu ra | **Instant vector** với labelset có thể thay đổi | **Instant vector** với labelset có thể thay đổi |
| Tham số chính | Nhãn đích, replacement, nhãn nguồn, regex | Nhãn đích, separator, danh sách nhãn nguồn |
| Điều kiện kích hoạt | Chỉ sửa nhãn đích **nếu regex khớp** | Ghép giá trị cho từng phần tử đầu vào |
| Nếu source label thiếu | Regex so với **chuỗi rỗng** | Giá trị của nhãn thiếu góp vào phép ghép như **chuỗi rỗng** |
| Nếu đích đã có giá trị | Khi regex khớp, giá trị mới có thể **ghi đè** giá trị đích | Giá trị ghép có thể **ghi đè** giá trị đích |
| Tác động lên sample | Giữ nguyên **giá trị số hoặc histogram sample** | Giữ nguyên **giá trị số hoặc histogram sample** |
| Tác động lên dữ liệu đã lưu | Không | Không |

Cả hai hàm áp dụng được cho phần tử **float** và **native histogram** trong instant vector theo tài liệu Prometheus hiện hành. Không suy từ khả năng này rằng chúng biến Counter thành Gauge, classic histogram thành native histogram, hay tự cộng các series.

## 4. label_replace(): cú pháp và cách đọc

Cú pháp:

```promql
label_replace(
  v,
  dst_label,
  replacement,
  src_label,
  regex
)
```

Trong đó:

| Vị trí | Tham số | Ý nghĩa |
|---|---|---|
| 1 | `v` | Biểu thức **instant vector** cần biến đổi |
| 2 | `dst_label` | **Tên nhãn đích** cần tạo/thay |
| 3 | `replacement` | Chuỗi tạo giá trị đích; có thể chứa `$1`, `$2`, `$name` |
| 4 | `src_label` | **Tên nhãn nguồn** mà regex sẽ đọc giá trị |
| 5 | `regex` | Regular expression RE2 so khớp giá trị của nhãn nguồn |

Ví dụ PromQL đơn giản:

```promql
label_replace(
  up{job="checkout"},
  "node",
  "$1",
  "instance",
  "([^:]+):[0-9]+"
)
```

Với series:

```text
Trước:
up{job="checkout",instance="10.20.0.11:8080",environment="production",region="eu"} 1

Sau:
up{job="checkout",instance="10.20.0.11:8080",environment="production",region="eu",node="10.20.0.11"} 1
```

Đọc từng bước:

1. `up{job="checkout"}` chọn các series cần xử lý; không chọn `job="catalog"`.
2. Đọc giá trị nhãn `instance`, ở đây là `10.20.0.11:8080`.
3. Regex `([^:]+):[0-9]+` khớp chuỗi dạng host không chứa dấu hai chấm, sau đó dấu hai chấm và một port gồm chữ số.
4. Nhóm ngoặc đầu tiên `([^:]+)` bắt `10.20.0.11`, thay vào `$1`.
5. Tạo nhãn `node="10.20.0.11"` và **giữ** nhãn `instance` gốc.

**Giới hạn quan trọng:** regex này là ví dụ cho địa chỉ IPv4/hostname đơn giản. Với `instance="[2001:db8::1]:9100"` (IPv6 có ngoặc), biểu thức `[^:]+` sẽ không trích xuất host đúng. Khi giám sát nhiều loại địa chỉ, hãy thiết kế regex hỗ trợ IPv6 hoặc lấy thông tin host từ service discovery thay vì phụ thuộc chuỗi `instance`.

### 4.1. label_replace không phải hàm “xóa nhãn nguồn”

Ở ví dụ trên, giá trị `instance` **vẫn được giữ**, còn `node` là nhãn mới. Việc trích xuất một nhóm regex **không loại bỏ** nhãn nguồn.

Muốn dashboard nhóm theo `node`:

```promql
count by (node) (
  label_replace(
    up{job="checkout"},
    "node",
    "$1",
    "instance",
    "([^:]+):[0-9]+"
  )
)
```

Biểu thức này đếm **số series `up` trong mỗi nhóm node**, kể cả series có `up=0`. Nếu mục tiêu là đếm target scrape **thành công**, cần phân biệt `count` với `sum`:

```promql
sum by (node) (
  label_replace(
    up{job="checkout"},
    "node",
    "$1",
    "instance",
    "([^:]+):[0-9]+"
  )
)
```

Vì `up` là 0 hoặc 1, `sum` cho số target UP theo nhóm `node`; `count` đếm số phần tử bất kể giá trị.

## 5. Nhóm bắt bằng số: `$1`, `$2` và ghép lại

Giả sử label `service` theo quy ước `team/application`:

```text
http_requests_total{service="payments/checkout",region="eu",method="GET"} 12340
http_requests_total{service="payments/refunds",region="eu",method="POST"} 813
http_requests_total{service="catalog/search",region="us",method="GET"} 7540
```

Bạn muốn tạo nhãn `team` bằng phần trước dấu `/`:

```promql
label_replace(
  http_requests_total,
  "team",
  "$1",
  "service",
  "([^/]+)/([^/]+)"
)
```

Đối với `service="payments/checkout"`, `$1` là `payments`, `$2` là `checkout`. Nếu muốn nhãn `application` chứa phần sau:

```promql
label_replace(
  http_requests_total,
  "application",
  "$2",
  "service",
  "([^/]+)/([^/]+)"
)
```

Hoặc sử dụng cả hai nhóm trong một replacement:

```promql
label_replace(
  http_requests_total,
  "service_key",
  "$1-$2",
  "service",
  "([^/]+)/([^/]+)"
)
```

Output minh họa:

```text
Input service              team       application  service_key
payments/checkout          payments   checkout     payments-checkout
payments/refunds           payments   refunds      payments-refunds
catalog/search             catalog    search       catalog-search
```

Mỗi lần gọi `label_replace` có **một dst_label**. Muốn tạo cả `team` và `application` trong cùng biểu thức, cần **lồng hai lời gọi**:

```promql
label_replace(
  label_replace(
    http_requests_total,
    "team",
    "$1",
    "service",
    "([^/]+)/([^/]+)"
  ),
  "application",
  "$2",
  "service",
  "([^/]+)/([^/]+)"
)
```

Hàm ngoài nhận instant vector mà hàm trong đã thêm nhãn `team`. Nó không chạy lại scrape, nhưng regex được áp dụng **thêm một lần trên các phần tử kết quả**, nên với tập series lớn sẽ tăng chi phí truy vấn.

## 6. Nhóm có tên trong label_replace

Prometheus hỗ trợ **named capture groups** theo cú pháp RE2 `(?P<name>...)` và tham chiếu bằng `$name`.

Với `service="checkout:v2"`:

```promql
label_replace(
  up{service="checkout:v2"},
  "application",
  "$app",
  "service",
  "(?P<app>[^:]+):(?P<version>v[0-9]+)"
)
```

Kết quả tạo `application="checkout"`. Nếu muốn trích phiên bản, đổi `dst_label` thành `"release"` và `replacement` thành `"$version"`.

Đây là tương đương về mục đích với capture group theo số:

```promql
label_replace(
  up{service="checkout:v2"},
  "application",
  "$1",
  "service",
  "([^:]+):(v[0-9]+)"
)
```

Named groups có ích khi regex dài, nhiều nhóm và người đọc không muốn đếm `$1`/`$2`. **Không nhầm cú pháp `$name` của PromQL replacement với biến dashboard Grafana**; Grafana cũng có cú pháp biến bắt đầu bằng `$` và có thể nội suy từ phía giao diện. Khi kiểm thử bằng Grafana, hãy xem Query Inspector để chắc chắn biểu thức gửi đến Prometheus vẫn giữ nguyên capture reference theo ý định.

## 7. Regex không khớp, source label thiếu và dst_label đã có

Hành vi quan trọng nhất của `label_replace`: **nếu regex không khớp, phần tử series được trả về nguyên trạng**. Điều này nghĩa là hàm **không phải bộ lọc**.

Giả sử:

```text
up{service="payments/checkout",instance="app-a:8080"} 1
up{service="checkout",instance="app-b:8080"} 1
up{instance="app-c:8080"} 0
```

Truy vấn:

```promql
label_replace(
  up,
  "team",
  "$1",
  "service",
  "([^/]+)/([^/]+)"
)
```

| Giá trị `service` | Regex khớp? | Nhãn `team` kết quả |
|---|---|---|
| `payments/checkout` | Có | `payments` |
| `checkout` | Không (thiếu dấu `/`) | Không thêm nhãn `team` mới |
| *Không có service* | Không, nguồn được xem là `""` | Không thêm nhãn `team` mới |

**Đặc biệt:** nếu series vốn đã có `team="legacy"`, một lần regex **không khớp** sẽ **giữ nguyên `team="legacy"`**, không tự xóa hoặc ghi `team=""`.

### 7.1. Regex khớp cả chuỗi rỗng

```promql
# "." + "*" có thể khớp chuỗi rỗng.
label_replace(up, "team", "$1", "service", "(.*)")
```

Với series thiếu `service`, `(.*)` khớp rỗng và replacement `$1` cũng là rỗng. Trong mô hình labels của Prometheus, nhãn có giá trị rỗng được xem tương đương **nhãn vắng mặt**. Không dùng `(.*)` nếu chủ đích là chỉ xử lý các giá trị thực sự có nội dung; hãy dùng regex cụ thể như `(.+)` hoặc mô hình `([^/]+)/([^/]+)`.

### 7.2. Ghi đè nhãn đích

Ví dụ series đã có `application="legacy"` và `service="payments/checkout"`. Nếu:

```promql
label_replace(
  up,
  "application",
  "$2",
  "service",
  "([^/]+)/([^/]+)"
)
```

thì `application` trên series **khớp regex** sẽ thành `checkout`. Đây là **thay giá trị nhãn trong kết quả query**, không phải sửa nhãn gốc trong TSDB. Vì nhãn có thể đang được dùng cho vector matching, grouping hoặc cảnh báo, chỉ ghi đè khi đã xác định rõ giá trị nào là nguồn sự thật.

## 8. RE2: khớp toàn giá trị và tránh regex sai

Trong `label_replace`, regex được Prometheus biên dịch để **khớp toàn bộ giá trị source label**. Mẫu `"checkout"` không tự trích chuỗi con `checkout` từ `"payments/checkout"`.

| Source value | Regex | Khớp? | Giải thích |
|---|---|---|---|
| `checkout` | `checkout` | Có | Toàn giá trị |
| `payments/checkout` | `checkout` | Không | Chỉ là hậu tố |
| `payments/checkout` | `.*/checkout` | Có | Phần đầu được cho phép |
| `checkout-v2` | `(checkout)-v[0-9]+` | Có | `$1` là `checkout` |
| `checkout-canary` | `checkout` | Không | Có thêm hậu tố |
| `orders.v2` | `orders.v2` | Có thể khớp rộng | `.` là ký tự wildcard, không phải dấu chấm literal |

Ví dụ dùng regex trên label chứa tên vùng:

```promql
label_replace(
  up{region=~"eu-.*"},
  "continent",
  "europe",
  "region",
  "eu-.*"
)
```

Ở đây `replacement="europe"` là giá trị hằng **không cần capture group**, miễn regex khớp. Có thể dùng cách này để đặt một nhãn nhóm trên tập series phù hợp đã được chọn trước.

Khi cần dấu chấm literal trong một **PromQL string có dấu nháy kép**, phải escape qua cả lớp PromQL string và lớp regex. Ví dụ:

```promql
label_replace(
  up{instance="api.example.org:8080"},
  "host",
  "$1",
  "instance",
  "([a-z]+\\.example\\.org):[0-9]+"
)
```

RE2 không hỗ trợ nhiều phép PCRE như lookbehind, lookahead và backreferences. Nếu expression phức tạp, hãy kiểm tra regex với những giá trị nhãn có thật thay vì phỏng đoán từ cú pháp PCRE.

**Lưu ý version/encoding:** tên nhãn Prometheus có quy tắc/khả năng UTF-8 khác nhau theo phiên bản. Trong code và tài liệu nội bộ, nên dùng tên nhãn phổ biến như `team`, `application`, `node`, `region` và `service_key` để tương thích rộng.

## 9. label_join(): cú pháp và thứ tự nguồn

Cú pháp:

```promql
label_join(
  v,
  dst_label,
  separator,
  src_label_1,
  src_label_2,
  ...
)
```

Hàm này **không dùng regex**. Nó lấy giá trị các source labels **theo thứ tự tham số**, nối bằng `separator`, rồi đặt kết quả vào `dst_label`.

Ví dụ:

```promql
label_join(
  up{job=~"checkout|catalog"},
  "location",
  "/",
  "environment",
  "region"
)
```

Với ba series đầu bài:

```text
Trước:
up{job="checkout",environment="production",region="eu",instance="10.20.0.11:8080"} 1
up{job="catalog",environment="production",region="us",instance="10.20.0.12:8080"} 1
up{job="checkout",environment="staging",instance="10.20.0.13:8080"} 0

Sau:
up{job="checkout",environment="production",region="eu",instance="10.20.0.11:8080",location="production/eu"} 1
up{job="catalog",environment="production",region="us",instance="10.20.0.12:8080",location="production/us"} 1
up{job="checkout",environment="staging",instance="10.20.0.13:8080",location="staging/"} 0
```

Với series staging không có `region`, giá trị vùng được coi là chuỗi rỗng nên giá trị ghép có **dấu `/` ở cuối**: `staging/`. Đây là khác biệt quan trọng với một số hàm join trong các ngôn ngữ lập trình tự bỏ qua thành phần rỗng.

### 9.1. Thứ tự các source labels làm thay đổi kết quả

```promql
label_join(up, "location", "/", "region", "environment")
```

Với cùng nhãn `production`/`eu`, kết quả là `location="eu/production"` chứ không phải `production/eu`. Thứ tự nằm **trong tham số**, không phụ thuộc thứ tự các labels được in ra trong HTTP API.

### 9.2. Separator có thể là chuỗi tùy chọn

```promql
# Separator là dấu gạch chéo.
label_join(up, "scope", "/", "environment", "job")
```

```promql
# Separator là dấu hai chấm.
label_join(up, "scope", ":", "environment", "job")
```

```promql
# Separator rỗng: ghép sát hai giá trị.
label_join(up, "scope", "", "environment", "job")
```

Nếu `environment=production` và `job=checkout`, ba biểu thức có thể cho `production/checkout`, `production:checkout` hoặc `productioncheckout`. Separator rỗng dễ tạo sự mơ hồ: `"ab"+"c"` và `"a"+"bc"` cùng thành `abc`. Chỉ dùng khi định dạng nguồn đã có quy ước phân tách rõ.

### 9.3. Ghép ba nhãn trở lên

```promql
label_join(
  http_requests_total{environment="production"},
  "scope",
  "/",
  "environment",
  "region",
  "service"
)
```

Ví dụ một sample có các giá trị `production`, `eu`, `checkout` sẽ nhận `scope="production/eu/checkout"`. Mọi source label vẫn được giữ nếu không có bước aggregation/biến đổi sau đó; việc tạo thêm `scope` **không tự loại** `environment`, `region` hay `service`.

## 10. Những giới hạn dễ quên của label_join()

### 10.1. Label nguồn bị thiếu không làm bỏ qua separator

Với `environment="production"` nhưng không có `region`:

```promql
label_join(up, "location", "/", "environment", "region")
```

kết quả vẫn có giá trị logic `production/`. Nếu muốn các series thiếu region không được đưa vào báo cáo, lọc **trước** phép join:

```promql
label_join(
  up{environment=~".+",region=~".+"},
  "location",
  "/",
  "environment",
  "region"
)
```

Hai matchers `=~".+"` chỉ chọn series có giá trị nhãn tương ứng **không rỗng**. Cách này khác với tưởng tượng rằng `label_join` tự phát hiện và bỏ qua các nhãn không có giá trị.

### 10.2. dst_label đã có sẽ bị ghi đè bởi giá trị ghép

Nếu source labels cho kết quả `production/eu` mà series đã có `location="old-region"`, lời gọi `label_join(...,"location","/","environment","region")` trả `location="production/eu"`. Giá trị gốc của `location` trong TSDB vẫn không đổi.

### 10.3. label_join không phải string parser tổng quát

Nếu bạn cần tách `"payments/checkout"` thành hai thành phần, `label_replace` với capture groups là công cụ phù hợp. `label_join` chỉ **ghép các nhãn đã tồn tại**. Ngược lại, để ghép `region` và `environment`, không cần regex phức tạp chỉ vì `label_replace` cũng tạo được nhãn mới.

### 10.4. Có thể dùng một source label

```promql
label_join(up, "service_name", "", "job")
```

Với một source, giá trị mới giống `job`; tuy hợp lệ, nhưng cần xác định vì sao không dùng nhãn `job` gốc hoặc xử lý tại rule/dashboard. Không tạo hàng loạt nhãn đồng nghĩa chỉ để “đổi tên” nếu không có nhu cầu rõ.

## 11. Kết hợp label_replace và label_join trong một truy vấn

Giả sử series của `http_requests_total` có:

```text
service="payments/checkout"
environment="production"
region="eu"
instance="checkout-01:8080"
```

Bạn muốn tạo nhãn `application=checkout`, sau đó ghép thành `service_location=checkout@production/eu`.

Đầu tiên, trích application:

```promql
label_replace(
  http_requests_total,
  "application",
  "$2",
  "service",
  "([^/]+)/([^/]+)"
)
```

Sau đó ghép nhãn mới với các nhãn gốc:

```promql
label_join(
  label_replace(
    http_requests_total,
    "application",
    "$2",
    "service",
    "([^/]+)/([^/]+)"
  ),
  "service_location",
  "@",
  "application",
  "environment",
  "region"
)
```

Kết quả theo đúng separator `@` có dạng `checkout@production@eu`. Nếu muốn đúng chuỗi `checkout@production/eu` với **hai loại separator**, hãy dùng hai bước:

```promql
label_join(
  label_join(
    label_replace(
      http_requests_total,
      "application",
      "$2",
      "service",
      "([^/]+)/([^/]+)"
    ),
    "location",
    "/",
    "environment",
    "region"
  ),
  "service_location",
  "@",
  "application",
  "location"
)
```

Đây là ví dụ **để hiểu thứ tự biến đổi**, không phải khuyến nghị lồng ba hàm cho mọi dashboard. Mỗi lần gọi xử lý labelsets của những series đầu vào; khi schema nhãn ổn định và truy vấn lặp lại nhiều nơi, có thể cân nhắc sửa instrumentation/target labels hoặc dùng recording rules.

## 12. Biến đổi nhãn trước aggregation: ví dụ thực tế

Giả sử nhiều service khác phiên bản nhưng cùng ứng dụng:

```text
http_requests_total{service="checkout-v1",instance="c1",status="200"} 5000
http_requests_total{service="checkout-v2",instance="c2",status="200"} 7000
http_requests_total{service="catalog-v1",instance="g1",status="200"} 3500
```

Mục tiêu: tính **request rate theo tên ứng dụng**, không tách theo version.

**Đúng:** tính rate từng Counter trước, sau đó tạo nhãn ứng dụng và aggregate:

```promql
sum by (application) (
  label_replace(
    rate(http_requests_total{service=~".+-v[0-9]+"}[5m]),
    "application",
    "$1",
    "service",
    "(.+)-v[0-9]+"
  )
)
```

Kết quả là một rate/giây cho `application="checkout"` và một rate/giây cho `application="catalog"`. Tại mỗi instance, `rate()` đã xử lý Counter resets trước khi `sum` gộp các series.

Không tính `rate(sum by (application)(...))` kiểu trực tiếp: sau khi sum, dữ liệu đã mất thông tin resets theo instance. Trong PromQL, `rate` cần range vector và `label_replace` trả instant vector; vì vậy **thứ tự và kiểu dữ liệu** đều quan trọng.

### 12.1. label_join trong aggregation

Ví dụ tạo nhãn `scope` từ environment và region rồi tổng hợp request rate:

```promql
sum by (scope) (
  label_join(
    rate(
      http_requests_total{
        environment=~".+",
        region=~".+"
      }[5m]
    ),
    "scope",
    "/",
    "environment",
    "region"
  )
)
```

Nếu có `scope="production/eu"`, đây là tổng request/s của các series trong phạm vi đó. **Lưu ý nghiệp vụ:** phép tổng hợp bỏ đi các chiều `service`, `instance`, `status`. Nếu cần rate theo HTTP status hoặc service, giữ chúng trong `sum by (scope, status, service)`.

## 13. Hàm biến đổi nhãn không tự lọc các series

Một hiểu nhầm thường gặp:

```promql
label_replace(
  up,
  "team",
  "$1",
  "service",
  "([^/]+)/.*"
)
```

Biểu thức trên **không tự loại** những series có `service` không khớp regex. Với các phần tử đó, toàn bộ labelset được giữ nguyên.

Nếu mục tiêu chỉ lấy các service theo định dạng `team/name`, hãy lọc nguồn trước:

```promql
label_replace(
  up{service=~"[^/]+/[^/]+"},
  "team",
  "$1",
  "service",
  "([^/]+)/[^/]+"
)
```

Hoặc khi cần bỏ staging:

```promql
label_join(
  up{environment="production",region=~".+"},
  "scope",
  "/",
  "environment",
  "region"
)
```

Lưu ý: label matchers ở `{...}` dùng dữ liệu **đã được ingest**. Bạn không thể viết cú pháp `label_replace(...){team="payments"}` để gắn một label selector trực tiếp **sau một biểu thức hàm**. Muốn group theo nhãn mới, dùng `sum by(team)` hoặc các toán tử phù hợp **sau khi tạo nhãn**; muốn lọc nhiều giá trị thì đặt bộ lọc lên nhãn gốc trước khi gọi hàm nếu có thể.

## 14. label_replace trong vector matching: tạo khóa chung

Giả sử bạn có:

- `http_requests_total` có `service="checkout-v1"`.
- `service_capacity` có `application="checkout"`.

Muốn ghép các đại lượng theo tên ứng dụng, trước tiên suy `application` từ `service` ở vế trái:

```promql
sum by (application) (
  label_replace(
    rate(http_requests_total{service=~".+-v[0-9]+"}[5m]),
    "application",
    "$1",
    "service",
    "(.+)-v[0-9]+"
  )
)
/
on(application)
service_capacity
```

Ví dụ này **chỉ hợp lệ khi** `service_capacity` có tối đa một series phù hợp với mỗi giá trị `application` (sau các điều kiện lọc cần thiết), và đơn vị phía phải phù hợp với phép chia. Nếu vế phải có nhiều region/instance cùng application, có thể xảy ra lỗi **many-to-many matching not allowed**; khi đó cần tổng hợp phía phải theo đúng labelset hoặc thiết kế `on(application,region)` phù hợp.

**Không dùng `label_replace` như cách “chữa” lỗi nhiều series về cùng một nhãn** mà không xem nghĩa của phép ghép. Việc đổi labelset có thể làm xuất hiện cặp trùng và sai quan hệ cardinality trong vector matching. Cũng không giả định thay nhãn trên vế trái sẽ tự thay vế phải.

## 15. Sự khác nhau với relabeling trong cấu hình Prometheus

Tên gọi giống nhau nhưng diễn ra ở **những giai đoạn khác nhau**:

| Cơ chế | Giai đoạn | Có lưu labels mới trong local TSDB không? | Mục đích |
|---|---|---|---|
| `relabel_configs` (target relabeling) | Sau service discovery, **trước scrape** | Các target labels được giữ sẽ xuất hiện trong samples ingest | Đổi target address/path/scheme, thêm nhãn, keep/drop target |
| `metric_relabel_configs` | Sau scrape/parse, **trước ingest** | **Có**, nếu sample được giữ | Thay/loại nhãn hoặc samples trước khi lưu |
| `write_relabel_configs` | Trước gửi từng remote_write destination | **Không làm đổi local TSDB** | Thay/loại nhãn trong dữ liệu gửi remote |
| `label_replace()` | **PromQL query evaluation** | **Không**, trừ khi recording rule lưu kết quả mới | Suy nhãn từ regex trên series đã chọn |
| `label_join()` | **PromQL query evaluation** | **Không**, trừ khi recording rule lưu kết quả mới | Ghép giá trị nhiều nhãn trong series đã chọn |

Ví dụ target relabeling trong `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-01:8080"]
        labels:
          environment: production
          region: eu
    relabel_configs:
      - source_labels: [environment, region]
        separator: "/"
        target_label: scope
        action: replace
```

Tại bước scrape, `scope="production/eu"` sẽ là **target label** trên các series ingest. Trong PromQL:

```promql
label_join(
  up{job="checkout"},
  "scope",
  "/",
  "environment",
  "region"
)
```

chỉ thêm `scope` vào **kết quả query**. Hai cơ chế có thể tạo giá trị tương tự, nhưng có tác động hoàn toàn khác đến số series, thời gian xử lý và khả năng query sau đó.

**Khi nào chọn cách nào?** Nếu một chiều là bản chất ổn định của target và dùng trong rất nhiều alert/dashboard, đặt đúng ở instrumentation hoặc target metadata có thể hợp lý hơn. Nếu muốn thử nghiệm cách nhóm mới, xử lý sự không đồng nhất tạm thời hoặc tạo nhãn phụ cho một dashboard, hai hàm PromQL thường linh hoạt hơn vì không cần sửa dữ liệu ingest.

## 16. Trùng labelset, ghi đè nhãn và chi phí cardinality

### 16.1. Rủi ro hai series trở thành cùng một bộ nhãn

Giả sử hai samples:

```text
up{job="api",service="checkout-v1",instance="shared"} 1
up{job="api",service="checkout-v2",instance="shared"} 0
```

Nếu thay **chính nhãn `service`**:

```promql
label_replace(
  up{job="api",service=~"checkout-v[0-9]+"},
  "service",
  "checkout",
  "service",
  "checkout-v[0-9]+"
)
```

hai phần tử đầu ra có thể **cùng tên metric + labelset**, vì nhãn `service` vốn phân biệt chúng đã bị ghi đè cùng giá trị. Tùy bước truy vấn/engine, kết quả có thể gây lỗi trùng labelset (ví dụ `vector cannot contain metrics with the same labelset`), chứ không được tự động cộng số đo.

**Cách an toàn hơn:** tạo một nhãn nhóm **mới** như `application`, giữ nguyên nhãn `service` để các series còn phân biệt, rồi aggregate rõ ràng:

```promql
sum by (application) (
  label_replace(
    up{job="api",service=~"checkout-v[0-9]+"},
    "application",
    "checkout",
    "service",
    "checkout-v[0-9]+"
  )
)
```

`sum by(application)` trong ví dụ sẽ cộng hai giá trị `up` theo application. Đó là **tổng số target UP**, không phải điều kiện tất cả phiên bản đều UP. Muốn kiểm tra tất cả phiên bản phải UP, có thể dùng `min by(application)` hoặc kiểm kê expected targets, đồng thời xét trường hợp target bị mất khỏi discovery.

### 16.2. Gắn nhãn mới không tự tăng cardinality của TSDB

Ở thời điểm chạy **instant query**, thêm một nhãn có thể thay đổi danh tính các phần tử trong **kết quả vector**, nhưng **không tạo series mới vĩnh viễn trong local TSDB**. Tuy nhiên:

- Nếu recording rule lưu kết quả, nó tạo **một metric mới** có labels mới, có chi phí series/sample trong TSDB.
- Nếu query trên rất nhiều series, các phép regex/ghép chuỗi có thể tiêu CPU/RAM đáng kể ở mỗi lần đánh giá.
- Nếu nhãn đích chứa chuỗi không ổn định (request ID, raw URL, timestamp), downstream query/rules vẫn có thể bị cardinality lớn.
- Nếu ghi đè nhãn phân biệt instance/release hoặc `__name__` không có chủ đích, có thể tạo collisions hoặc ảnh hưởng quy tắc vector matching.

Không dùng `label_replace` để giấu vấn đề **cardinality/churn từ instrumentation**. Nếu exporter đã tạo hàng triệu series vì `request_id` thì việc thêm `application` tại query không giảm chi phí lưu/đọc những series gốc.

### 16.3. Cẩn thận với nhãn đặc biệt `__name__`

`__name__` là nhãn biểu diễn tên metric. Một số phép tính PromQL có thể **loại metric name** khỏi vector đầu ra; cách xử lý này còn thay đổi theo phiên bản và feature flag (ví dụ `promql-delayed-name-removal`). Không thiết kế dashboard hoặc recording rule dựa trên việc `label_replace`/`label_join` ghi đè `__name__` rồi giả định tên metric luôn được giữ xuyên qua phép tính.

Nếu muốn đặt **tên metric mới** và lưu ổn định, dùng `record` trong recording rule; nếu muốn thêm chiều phân tích, dùng một **label thường** như `application` hay `scope`.

## 17. Hiệu năng: regex trong query khác regex lúc scrape

Với `label_replace(v,...)`, regex được áp dụng trên các phần tử của `v` ở thời điểm query. `label_join(v,...)` cũng phải đọc các source labels và tạo giá trị đích trên từng phần tử. Khi một dashboard lặp query mỗi 15 giây, biểu thức với nhiều lớp biến đổi nhãn và hàng chục nghìn series có thể tốn đáng kể CPU/RAM.

### Chọn series sớm và group có chủ đích

```promql
# Tốt: lọc tên metric/job/service trước khi xử lý labelset.
sum by (application) (
  label_replace(
    rate(
      http_requests_total{
        job="api",
        environment="production",
        service=~".+-v[0-9]+"
      }[5m]
    ),
    "application",
    "$1",
    "service",
    "(.+)-v[0-9]+"
  )
)
```

So với việc chạy `label_replace` trên toàn bộ `{__name__=~".*"}`, biểu thức này chỉ xử lý những series thực sự cần đo. Đó là lý do ưu tiên **metric name**, **label matchers cụ thể** và `rate`/aggregate đúng mục tiêu.

### Tùy chọn recording rule khi lặp lại nhiều

```yaml
groups:
  - name: checkout-by-application
    interval: 1m
    rules:
      - record: application:http_requests:rate5m
        expr: |
          sum by (application) (
            label_replace(
              rate(http_requests_total{service=~".+-v[0-9]+"}[5m]),
              "application", "$1", "service", "(.+)-v[0-9]+"
            )
          )
```

Sau khi rule được chạy và có samples:

```promql
application:http_requests:rate5m{application="checkout"}
```

Recording rule chỉ giúp **precompute biểu thức và lưu kết quả mới**. Nó không làm đổi nhãn của `http_requests_total` gốc. Một rule ghi dữ liệu mỗi phút sẽ có **độ trễ/cadence khác với query tính trực tiếp mọi lúc**; cần kiểm tra sự phù hợp cho dashboard/alerting.

## 18. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `label_replace` không thấy nhãn mới | Regex không khớp toàn giá trị hoặc source thiếu | So giá trị nguồn thực, dùng regex cụ thể; kiểm tra kết quả query trước/sau |
| Nhãn đích có giá trị cũ | Regex không khớp và Prometheus giữ series nguyên trạng | Đừng kỳ vọng non-match xóa nhãn cũ; xem xét lọc nguồn |
| `$1` cho chuỗi không như mong đợi | Ngoặc bắt sai nhóm hoặc regex quá rộng | Kiểm tra `$1`/`$2` và named groups |
| Regex parse lỗi | RE2 không hỗ trợ lookaround/backreferences; dấu gạch chéo ngược escape sai | Viết regex RE2, kiểm tra escaping trong PromQL string |
| `label_join` tạo `production/` | Nhãn region thiếu hoặc rỗng | Lọc `region=~".+"` hoặc chuẩn hóa metadata nguồn |
| `label_join` tạo nhãn thiếu separator | Dùng `separator=""` hoặc sai thứ tự tham số | Chỉ định separator rõ và kiểm tra order |
| Query trả nhiều series dù regex không khớp | `label_replace` không phải filter | Đặt bộ lọc vào selector đầu vào |
| Prometheus báo `expected type instant vector` | Truyền thẳng range vector cho hàm | Đổi thành `rate(metric[5m])` hoặc một hàm trả instant vector |
| Error duplicate labelsets | Ghi đè nhãn đang phân biệt hai series | Tạo nhãn nhóm mới, giữ nhãn gốc, aggregate đúng cách |
| Lỗi many-to-many vector matching | Nhiều series cùng join key mới | Xác định `on(...)` và cardinality, aggregate vế phù hợp |
| Dashboards chậm | Regex/join chạy trên tập series quá rộng hoặc quá nhiều lớp | Lọc sớm, tránh lồng hàm không cần, cân nhắc recording rule |
| Query local khác backend remote | Remote relabeling/labels/retention khác | So data source, labelset và metric hiện hành |
| Nhãn không xuất hiện trong raw `/metrics` | Nhãn chỉ được tạo lúc chạy PromQL | Xem TSDB/PromQL kết quả; nếu cần persisted, sửa instrumentation/rule |
| Nhãn `__name__` bị mất | Một phép tính/xử lý metric name đã loại tên | Dùng recording rule đặt tên mới hoặc nhãn thường |

### Quy trình kiểm tra có thứ tự

1. **Xem labels gốc** trong Prometheus Expression Browser:

   ```promql
   up{job="checkout"}
   ```

2. **Thử một biểu thức nhỏ** với một job/instance; kiểm tra nhãn mới xuất hiện:

   ```promql
   label_replace(
     up{job="checkout"},
     "node",
     "$1",
     "instance",
     "([^:]+):[0-9]+"
   )
   ```

3. **So non-match** bằng target có source label thiếu hoặc không đúng định dạng.
4. **Thử label_join** trên hai nhãn có giá trị rõ ràng và một series thiếu nhãn.
5. **Thêm aggregate** như `sum by(application)` sau khi xác minh labels; không gộp quá sớm làm mất nhãn nguồn.
6. **Đo thời gian query** và xem warnings/errors từ HTTP API/Grafana nếu dữ liệu lớn.
7. **Nếu dùng recording rule**, kiểm tra `promtool check rules`, status của rule và tên metric được ghi mới.

## 19. Thực hành: từ một nhãn nguồn đến dashboard phân nhóm

**Điều kiện:** có Prometheus Server truy vấn được `up` hoặc một Counter ứng dụng, quyền truy cập Expression Browser/HTTP API. Dữ liệu giả lập trong bài có thể dùng để tự suy luận; nếu cluster thực không có `service`/`region` thì thay bằng labels thực tế. Không cần và không nên thay scrape config trong production chỉ để chạy bài học.

### Phần A — label_replace với nhãn instance

1. Chạy `up` và quan sát nhãn `job`, `instance`.
2. Chọn target có instance dạng `hostname:port` hoặc `IPv4:port`.
3. Chạy:

   ```promql
   label_replace(
     up{job="checkout"},
     "node",
     "$1",
     "instance",
     "([^:]+):[0-9]+"
   )
   ```

4. Quan sát nhãn `node` và xác nhận `instance` vẫn còn.
5. Chọn một instance có format không khớp và chứng minh series vẫn xuất hiện, nhưng không có nhãn `node` mới.
6. Với IPv6/địa chỉ phức tạp, giải thích vì sao regex phải thay hoặc cần dùng metadata target.

### Phần B — Trích team/application từ service

Với series giả lập `service="payments/checkout"`:

```promql
label_replace(
  http_requests_total,
  "team",
  "$1",
  "service",
  "([^/]+)/([^/]+)"
)
```

Sau đó thử `replacement="$2"` với `dst_label="application"`. Ghi lại nhãn nào được thêm, nhãn nào giữ nguyên, và dự đoán kết quả nếu `service="checkout"` không có dấu `/`.

### Phần C — label_join tạo scope

```promql
label_join(
  up,
  "scope",
  "/",
  "environment",
  "region",
  "job"
)
```

So `scope="production/eu/checkout"` với `scope="staging//checkout"` nếu region thiếu. Đổi thứ tự `region` và `environment` rồi giải thích sự khác nhau.

### Phần D — Truy vấn Counter với aggregation

```promql
sum by (application) (
  label_replace(
    rate(http_requests_total{service=~".+-v[0-9]+"}[5m]),
    "application",
    "$1",
    "service",
    "(.+)-v[0-9]+"
  )
)
```

Quan sát số series trước/sau `sum by` và so sánh với `sum by(service)`. Đừng gọi kết quả là tổng requests trong 5 phút: nó vẫn là **request rate/giây**.

### Phần E — Dùng API và Grafana

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=label_join(up, "scope", "/", "job", "instance")' \
  'http://127.0.0.1:9090/api/v1/query'
```

Trong JSON, xem `data.result[].metric` chứa nhãn `scope`. Nếu không có series, kiểm tra selector/target/time; nếu có errors, đọc `errorType`, `error` và warnings. Trong Grafana, có thể xây legend từ `scope` hoặc `application` sau khi query tạo nhãn. Một label chỉ được tạo trong query có thể **không hiện trong dropdown query theo TSDB label values**, vì nó chưa được lưu ở nguồn.

### Câu hỏi kiểm tra cuối bài

1. **`label_replace` có xóa series không khớp regex không?** Không; series được giữ nguyên.
2. **`label_replace` có xóa nhãn nguồn sau khi trích `$1` không?** Không; chỉ sửa nhãn đích.
3. **`label_join` có tự bỏ qua separator khi một nhãn thiếu không?** Không; giá trị nhãn thiếu là chuỗi rỗng trong phép ghép.
4. **Muốn ghép environment và region nên dùng hàm nào?** `label_join`.
5. **Muốn tách team từ `payments/checkout` nên dùng hàm nào?** `label_replace` với capture group.
6. **Hai hàm có thay dữ liệu trong local TSDB không?** Không; chỉ thay nhãn trên kết quả, trừ khi kết quả được một recording rule lưu thành metric mới.
7. **`label_replace(metric[5m], ...)` có hợp lệ không?** Không, nó cần instant vector; dùng một hàm như `rate(metric[5m])` trước.
8. **Ghi đè nhãn đang phân biệt hai series thành một giá trị có rủi ro gì?** Tạo duplicate labelsets hoặc vector matching mơ hồ, không tự động aggregate.
9. **Gắn nhãn application vào rate có giúp xử lý Counter reset không?** Không; `rate` từng Counter series vẫn phải được tính đúng trước aggregate.
10. **Một nhãn có dấu `__name__` dùng để làm gì?** Biểu diễn metric name; không nên tự ghi đè để thay tên metric theo cách ngầm định.

## 20. Checklist triển khai vào dashboard/rules

| Hạng mục | Kiểm tra |
|---|---|
| Nguồn dữ liệu | Query chọn đúng metric và labels thực tế |
| Kiểu đầu vào | `label_replace`/`label_join` nhận instant vector |
| label_replace | Đúng thứ tự 5 tham số, regex khớp toàn chuỗi, capture reference đúng |
| label_join | Đúng tên nhãn đích, separator, thứ tự nguồn |
| Nhãn thiếu | Đã thử với giá trị trống/non-match, không giả định tự lọc |
| Nhãn đích đã có | Đã đánh giá tác động ghi đè và nhãn phân biệt series |
| Trùng labelset | Không tạo nhiều series có cùng labelset sau biến đổi |
| Aggregation | Chọn `sum by`/`count by` phù hợp ý nghĩa, `rate` trước `sum` Counter |
| Vector matching | Join key đơn nghĩa, tránh many-to-many |
| Cardinality | Không đưa raw URL/user ID/timestamp vào nhãn đích |
| Hiệu năng | Lọc đầu vào sớm, không lặp regex trên tập series không cần thiết |
| Dữ liệu lưu | Biết nhãn mới chỉ tồn tại trong query trừ khi recording rule lưu lại |
| Alerting | Đã kiểm tra rule khi nhãn thiếu, target biến mất và values rỗng |
| Grafana | Query Inspector hiển thị nhãn mới, legend/variables không bị nhầm |
| Compatibility | Đúng cú pháp RE2, metric names và Prometheus version đang chạy |

## 21. Tài liệu tham khảo

- [Prometheus — Query functions: label_join, label_replace](https://prometheus.io/docs/prometheus/latest/querying/functions/#label_replace): chữ ký, regex capture, named groups và hành vi non-match.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector/range vector, label matchers, regex và nhãn thiếu.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation và vector matching theo labelset.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): định danh metric/labels, nhãn rỗng và quy tắc tên.
- [Prometheus — Configuration / Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): phân biệt relabeling ở target/sample với biến đổi nhãn tại query.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): dùng `record` để lưu series mới đã được xử lý.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, response vector và đọc lỗi/warnings.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): lưu ý tùy phiên bản về delayed metric name removal.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): chạy PromQL trên dashboard và kiểm tra labels trong kết quả.

**Ghi nhớ:** `label_replace(v, dst, replacement, src, regex)` **trích/chuyển giá trị của một label bằng regex**, còn `label_join(v, dst, separator, src1, src2, ...)` **ghép nhiều giá trị nhãn theo thứ tự**. Cả hai chỉ sửa **labelset trong instant vector kết quả**, không sửa TSDB gốc và không phải bộ lọc. Hãy xử lý nguồn thiếu/regex không khớp, tránh ghi đè nhãn định danh, và kiểm tra thứ tự **rate → biến đổi nhãn → aggregate** để truy vấn vẫn đúng cả khi Counter reset.
