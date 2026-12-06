# Toán tử matcher bằng, khác, khớp và không khớp biểu thức chính quy

## Mục tiêu bài học

Trong Prometheus, cùng một tên metric có thể chứa hàng nghìn hoặc hàng triệu chuỗi thời gian (*time series*) khác nhau. Chẳng hạn, `http_requests_total` có thể được phân tách theo `job`, `instance`, `method`, `route`, `status` và `environment`. Muốn xem riêng lỗi HTTP 5xx của dịch vụ checkout tại production, ta cần **chọn đúng các chuỗi dựa trên giá trị nhãn** trước khi tính tốc độ, tổng hợp hoặc xây dựng cảnh báo.

PromQL cung cấp **bốn toán tử label matcher** dùng trong bộ chọn vector:

| Toán tử | Tên gọi | Chọn chuỗi khi |
|---|---|---|
| `=` | Bằng (*equal*) | Giá trị nhãn bằng chính xác chuỗi được chỉ định. |
| `!=` | Khác (*not equal*) | Giá trị nhãn khác chuỗi được chỉ định. |
| `=~` | Khớp biểu thức chính quy (*regex match*) | Giá trị nhãn khớp mẫu regex. |
| `!~` | Không khớp biểu thức chính quy (*negative regex match*) | Giá trị nhãn không khớp mẫu regex. |

Bài thuộc chương **PromQL cơ bản** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung liên hệ trực tiếp với scrape, service discovery, relabeling, thiết kế labels, truy vấn PromQL, recording/alerting rules, TSDB, Grafana và xử lý cardinality. Mục tiêu chính là **lọc time series đúng và giải thích được kết quả**, thay vì chỉ nhớ cú pháp.

Sau bài học, bạn có thể:

1. Viết bộ chọn series bằng `=`, `!=`, `=~`, `!~` trong dấu ngoặc nhọn `{...}`.
2. Hiểu regex PromQL sử dụng cú pháp RE2 và mặc định **khớp toàn bộ giá trị nhãn**.
3. Phân biệt nhãn rỗng, nhãn không tồn tại và metric/series thực sự không được lưu trong TSDB.
4. Kết hợp nhiều matcher, phân biệt giao các điều kiện với hợp nhiều bộ chọn bằng `or`.
5. Áp dụng matcher trước `rate()`, `sum by (...)` và các biểu thức cảnh báo.
6. Tránh một số lỗi hiệu năng và hiểu rằng lọc ở PromQL **không xóa cardinality đã ingest**.

## 1. Bộ chọn series: tên metric và các nhãn

### 1.1. Mỗi bộ nhãn xác định một chuỗi khác nhau

Xem một tập dữ liệu **minh họa**. Các số dưới đây là giá trị Counter được giả định tại một thời điểm, không phải số liệu được thu thập từ hệ thống thật:

```text
http_requests_total{job="checkout",instance="api-1:8080",environment="production",method="GET",route="/checkout",status="200"} 120
http_requests_total{job="checkout",instance="api-1:8080",environment="production",method="POST",route="/checkout",status="500"} 3
http_requests_total{job="checkout",instance="api-2:8080",environment="staging",method="GET",route="/health",status="200"} 40
http_requests_total{job="checkout",instance="api-2:8080",method="POST",route="/checkout",status="503"} 2
http_requests_total{job="checkout",instance="api-3:8080",environment="production",method="GET",route="/checkout",status="404"} 8
```

Lưu ý chuỗi thứ tư **không có nhãn `environment`**. Một tên metric có thể có các tập nhãn không hoàn toàn giống nhau, dù trong hệ thống chuẩn hóa tốt người vận hành thường cố gắng thống nhất label schema.

Về mặt khái niệm, mỗi dòng khác nhau ở ít nhất một cặp `tên_nhãn=giá_trị` là một time series. `instance` khác, `status` khác hoặc `method` khác đều có thể tạo ra một chuỗi riêng.

### 1.2. Cú pháp tổng quát

```promql
metric_name{label_name="value"}
```

Ví dụ:

```promql
http_requests_total{job="checkout",environment="production"}
```

Bộ chọn này không tự tính tổng số request. Nó trả **instant vector** gồm những chuỗi `http_requests_total` có cả `job="checkout"` **và** `environment="production"` tại thời điểm truy vấn; mỗi chuỗi còn giữ giá trị và các nhãn riêng của nó.

Có thể viết:

```promql
http_requests_total

http_requests_total{status="500"}

{__name__="http_requests_total",status="500"}
```

Ba biểu thức trên khác nhau về phạm vi: biểu thức thứ nhất không lọc nhãn; hai biểu thức sau tương đương về điều kiện chọn tên metric và `status`. `__name__` là nhãn đặc biệt biểu diễn **tên metric** trong Prometheus; cú pháp tên metric đứng trước ngoặc nhọn thường dễ đọc hơn.

### 1.3. Matcher là điều kiện trên **nhãn**, không phải phép so sánh giá trị metric

```promql
# Lọc chuỗi theo giá trị nhãn status
http_requests_total{status!="200"}

# So sánh giá trị SỐ của metric up với 0
up{job="checkout"} == 0
```

`status!="200"` là **label matcher** nằm trong `{...}`, xử lý chuỗi ký tự. `== 0` là **toán tử so sánh số** bên ngoài bộ chọn, đánh giá giá trị mẫu. Đừng nhầm chúng chỉ vì đều có ký hiệu `=` hoặc `!`.

## 2. Toán tử bằng `=`: chính xác một giá trị

```promql
http_requests_total{job="checkout"}
```

Chỉ chọn các chuỗi mà nhãn `job` có giá trị **bằng chính xác** `checkout`. Không khớp `checkout-api`, `checkout2` hay `Checkout` vì so sánh phân biệt chữ hoa/chữ thường.

Lọc nhiều nhãn:

```promql
http_requests_total{
  job="checkout",
  environment="production",
  status="500"
}
```

Kết quả của dữ liệu minh họa là **một series** ở `api-1:8080`, `method="POST"`, `route="/checkout"`, `status="500"`. Các điều kiện phải đồng thời đúng.

Khi đã biết chính xác một giá trị, **ưu tiên `=`** để truy vấn rõ nghĩa và tránh viết regex không cần thiết:

```promql
up{job="node-exporter",instance="host-a:9100"}
```

Ví dụ này thường dùng khi cần xác nhận một exporter có scrape thành công không. Nếu target còn hoạt động trong danh sách scrape nhưng scrape gần nhất thất bại, giá trị `up` thường là `0`; matcher ở đây chỉ **chọn target** chứ không kết luận sức khỏe.

### 2.1. Khoảng trắng và ký tự đặc biệt

Matcher phải dùng cú pháp chuỗi của PromQL; đừng viết `job=checkout` mà không có dấu nháy:

```promql
# Đúng
up{job="checkout"}

# Đúng: nhãn có thể chứa dấu chấm, dấu gạch chéo trong VALUE
up{environment="prod/eu-west.1"}
```

Ký tự `.` và `/` ở đây chỉ là ký tự bình thường vì `=` **không dùng regex**. Không cần escape chúng. Dấu nháy trong label value cần được biểu diễn theo quy tắc literal string của PromQL.

## 3. Toán tử khác `!=`: ngoại trừ giá trị xác định

```promql
http_requests_total{job="checkout",status!="200"}
```

Trong dữ liệu minh họa, bộ chọn này lấy `status="500"`, `status="503"` và `status="404"`. Nó loại các series có `status="200"`.

Một ví dụ thực tế khi đo CPU không ở trạng thái idle:

```promql
node_cpu_seconds_total{job="node-exporter",mode!="idle"}
```

Lưu ý metric `node_cpu_seconds_total`, các label `mode` và `job` phải thực sự được exporter/Prometheus đưa vào TSDB. Sau khi chọn series, cần tiếp tục `rate()` và tổng hợp đúng nếu muốn tỷ lệ sử dụng CPU; bản thân `!=` không tính phần trăm.

### 3.1. **Bẫy quan trọng: nhãn không tồn tại cũng có thể được chọn**

Giả sử trong dữ liệu minh họa:

- Chuỗi thứ nhất có `environment="production"`.
- Chuỗi thứ ba có `environment="staging"`.
- Chuỗi thứ tư **không có** nhãn `environment`.

Truy vấn:

```promql
http_requests_total{job="checkout",environment!="production"}
```

chọn cả các chuỗi:

- Có `environment="staging"`.
- **Không có nhãn `environment`**.

Nguyên nhân là Prometheus xét nhãn **không tồn tại tương đương giá trị rỗng** cho mục đích label matching. Vì chuỗi rỗng `""` khác `"production"`, điều kiện `!=` vẫn đúng.

Nếu mong muốn “chỉ những target **có khai báo environment** và không phải production”, thêm điều kiện giá trị không rỗng:

```promql
http_requests_total{
  job="checkout",
  environment!="production",
  environment=~".+"
}
```

Đây là sự kết hợp **AND** của hai điều kiện cùng nhãn: khác production **và** có giá trị không rỗng. Nếu label schema của hệ thống đã bảo đảm mọi series đều có environment, có thể không cần điều kiện bổ sung này.

## 4. Toán tử khớp regex `=~`: nhiều giá trị theo mẫu

`=~` dùng khi muốn chọn **tập giá trị nhãn** thỏa một mẫu thay vì một literal chính xác.

### 4.1. Chọn nhiều tên dịch vụ

```promql
up{job=~"checkout|payments"}
```

Chọn target có `job` bằng **checkout hoặc payments**. Cặp dấu `|` là toán tử **OR bên trong regex**, không phải toán tử `or` giữa các instant vector.

Truy vấn tương ứng khi chỉ có hai giá trị cụ thể:

```promql
up{job="checkout"} or up{job="payments"}
```

Hai cách có thể chọn các series giống nhau trong ví dụ này, nhưng **cơ chế đánh giá khác**: `=~` là một label matcher trong một bộ chọn; `or` kết hợp **hai tập vector**. Nếu cần xử lý tập giá trị cùng một nhãn, `=~"checkout|payments"` thường gọn hơn.

### 4.2. Chọn nhóm mã HTTP

```promql
http_requests_total{job="checkout",status=~"5.."}
```

`.` là ký tự đại diện cho **một ký tự** trong regex, nên `5..` khớp chuỗi ba ký tự bắt đầu bằng `5`. Trên dữ liệu minh họa, nó chọn `500` và `503`.

Nếu muốn chính xác **ba chữ số**:

```promql
http_requests_total{job="checkout",status=~"5[0-9]{2}"}
```

Ký hiệu `[0-9]{2}` nghĩa là đúng hai chữ số. Mẫu này thường diễn đạt ý định “HTTP 5xx” rõ hơn.

### 4.3. Regex dùng cho tiền tố, hậu tố hoặc nhóm tên

```promql
# job bắt đầu bằng "api-"
up{job=~"api-.+"}

# namespace production hoặc staging
up{namespace=~"production|staging"}

# instance bắt đầu bằng host-, có số thứ tự và cổng 9100
up{instance=~"host-[0-9]+:9100"}

# route bắt đầu bằng /api/ và có ít nhất một ký tự tiếp theo
http_requests_total{route=~"/api/.+"}
```

Ở đây `.+` nghĩa là **một hoặc nhiều** ký tự, còn `.*` nghĩa là **không hoặc nhiều** ký tự. Lựa chọn giữa hai mẫu ảnh hưởng đến khả năng khớp giá trị rỗng hoặc nhãn thiếu.

## 5. Toán tử không khớp regex `!~`

`!~` chọn time series khi giá trị của nhãn **không phù hợp** mẫu regex.

```promql
http_requests_total{job="checkout",route!~"/health|/metrics"}
```

Loại các chuỗi có `route` bằng chính xác `/health` hoặc `/metrics`; những route khác, ví dụ `/checkout`, được giữ.

Một ví dụ chọn namespace ngoài các khu thử nghiệm:

```promql
up{namespace!~"development|sandbox"}
```

**Cảnh báo:** matcher trên vẫn có thể chọn time series **không có nhãn `namespace`**, bởi giá trị rỗng không khớp `development|sandbox`. Muốn chỉ xét những series có namespace thực:

```promql
up{
  namespace!~"development|sandbox",
  namespace=~".+"
}
```

### 5.1. Tương đương và khác nhau của `!=` với `!~`

```promql
up{job!="checkout"}

up{job!~"checkout"}
```

Trong trường hợp đơn giản, hai bộ chọn trên đều loại các series có `job="checkout"`. Nhưng:

```promql
up{job!~"checkout|payments"}
```

loại **hai giá trị**, trong khi:

```promql
up{job!="checkout|payments"}
```

chỉ loại giá trị literal **`checkout|payments`**. Với `!=`, dấu `|` không còn ý nghĩa OR; nó là ký tự bình thường trong chuỗi.

### 5.2. `!~` không tạo ra dữ liệu không tồn tại

Nếu một target đã biến mất khỏi service discovery, không còn series hiện hành trong TSDB, viết:

```promql
up{job!~"excluded"}
```

**không** khiến Prometheus tạo ra một chuỗi `up=0` cho target đã biến mất. Negative matcher chỉ **lọc tập time series đang có**, không phải truy vấn inventory các máy phải tồn tại. Khi cần phát hiện target thiếu, phải phối hợp trạng thái kỳ vọng, metrics inventory hoặc các hàm như `absent()` trong hoàn cảnh phù hợp.

## 6. RE2 và quy tắc **khớp toàn bộ giá trị nhãn**

PromQL label matcher dùng regular expression theo cú pháp **RE2**. Điểm rất quan trọng: **regex matcher được neo ở cả đầu và cuối giá trị nhãn**. Mẫu `"api"` không có nghĩa “tìm chuỗi con api ở bất kỳ đâu”; nó chỉ khớp giá trị nhãn bằng `api`.

### 6.1. Minh họa full anchoring

Giả sử các giá trị `job` tồn tại là:

```text
api
api-checkout
checkout-api
payments
```

| Matcher | `api` | `api-checkout` | `checkout-api` | `payments` |
|---|:---:|:---:|:---:|:---:|
| `job=~"api"` | Có | Không | Không | Không |
| `job=~"api.*"` | Có | Có | Không | Không |
| `job=~".*api"` | Có | Không | Có | Không |
| `job=~".*api.*"` | Có | Có | Có | Không |
| `job!~"api"` | Không | Có | Có | Có |

Có thể thêm `^` và `$` để thể hiện ý định trong một số biểu thức, nhưng **không cần** làm vậy để neo toàn chuỗi khi viết label matcher thông thường. Cần đặc biệt tránh kỳ vọng cú pháp của regex search trong một số công cụ khác sẽ giống PromQL.

### 6.2. Một số cú pháp RE2 thường dùng

| Cú pháp | Ý nghĩa | Ví dụ matcher |
|---|---|---|
| `a|b` | a hoặc b | `job=~"api|worker"` |
| `.` | Một ký tự bất kỳ | `status=~"5.."` |
| `.*` | Không hoặc nhiều ký tự | `job=~"api.*"` |
| `.+` | Một hoặc nhiều ký tự | `namespace=~".+"` |
| `[0-9]` | Một chữ số | `instance=~"node-[0-9]:9100"` |
| `[0-9]{2}` | Đúng hai chữ số | `status=~"5[0-9]{2}"` |
| `(api|web)-.+` | Nhóm và lựa chọn | `job=~"(api|web)-.+"` |
| `[.]` | Dấu chấm literal | `instance=~"host[.]example[.]com:9100"` |
| `(?i)api` | Bỏ qua phân biệt hoa/thường trong mẫu | `job=~"(?i)api"` |

RE2 **không hỗ trợ lookahead/lookbehind và backreference kiểu PCRE**, ví dụ những mẫu đòi hỏi `(?=...)` hoặc `\1`. Đừng viết các regex phụ thuộc tính năng đó trong label matcher; hãy kết hợp nhiều điều kiện đơn giản hoặc điều chỉnh nhãn ở nguồn.

### 6.3. Escape regex và escape string là hai lớp khác nhau

Nếu muốn khớp dấu chấm trong hostname, dùng lớp ký tự `[.]` để dễ đọc:

```promql
up{instance=~"api-[0-9]+[.]example[.]com:9100"}
```

Dấu `.` viết trần mang nghĩa “một ký tự bất kỳ”. Nếu dùng backslash để escape metacharacter, cần chú ý **lớp escape trong string literal của PromQL**: với chuỗi có dấu nháy kép, backslash regex thường phải escape thêm lần nữa. Ví dụ:

```promql
up{instance=~"api-[0-9]+\\.example\\.com:9100"}
```

Trong Markdown nhìn thấy `\\.` nhưng parser string nhận `\.` cho regex; cuối cùng regex hiểu dấu chấm literal. Dùng `[.]` có thể giúp tránh nhầm lẫn giữa dấu escape của PromQL, shell và template trong dashboard.

**Không** sử dụng một regex không kiểm soát do người dùng truyền thẳng vào dashboard. Một giá trị như `foo|.*` nếu được coi là regex thay vì escaped literal có thể làm mở rộng tập series bất ngờ. Với Grafana variables cần chọn định dạng interpolation/escaping phù hợp.

## 7. Nhãn rỗng, nhãn vắng mặt và regex khớp chuỗi rỗng

Đây là phần dễ gây lỗi nhất khi sử dụng `!=` và `!~`.

Giả sử một tập metric `demo_tasks_total` có các giá trị nhãn `team` như sau (bảng chỉ để tư duy về matcher):

| Series | Nhãn `team` |
|---|---|
| A | `team="platform"` |
| B | `team="application"` |
| C | `team=""` (rỗng) |
| D | **Không có nhãn `team`** |

Trong cách xử lý selector của Prometheus, **không có nhãn** và **có nhãn với giá trị rỗng** được xem tương đương về matching. Ở mức biểu diễn lưu trữ, nhãn rỗng có thể được chuẩn hóa như nhãn không tồn tại; bảng trên không hàm ý luôn có hai series C và D khác nhau nếu các nhãn còn lại giống hệt nhau.

### 7.1. Bảng kết quả đầy đủ

| Matcher | A: platform | B: application | C: rỗng | D: thiếu |
|---|:---:|:---:|:---:|:---:|
| `team="platform"` | Có | Không | Không | Không |
| `team!="platform"` | Không | Có | Có | Có |
| `team=""` | Không | Không | Có | Có |
| `team!=""` | Có | Có | Không | Không |
| `team=~"platform|application"` | Có | Có | Không | Không |
| `team!~"platform|application"` | Không | Không | Có | Có |
| `team=~".*"` | Có | Có | Có | Có |
| `team=~".+"` | Có | Có | Không | Không |
| `team!~".*"` | Không | Không | Không | Không |
| `team!~".+"` | Không | Không | Có | Có |

Ba kết luận vận hành:

1. `label=""` **không chỉ** tìm nhãn có chuỗi rỗng; nó còn chọn series **không có nhãn**.
2. `label!="X"` và `label!~"X"` có thể **bao gồm series thiếu label** nếu `X` không khớp chuỗi rỗng.
3. `label=~".+"` là cách thông dụng để yêu cầu label **có giá trị không rỗng**.

Ví dụ với `environment`:

```promql
# Mọi series của metric có environment khác production,
# BAO GỒM series thiếu environment.
http_requests_total{environment!="production"}

# Chỉ series có environment khác production VÀ không rỗng.
http_requests_total{
  environment!="production",
  environment=~".+"
}
```

### 7.2. Tại sao `{job=~".*"}` không hợp lệ khi không có tên metric?

PromQL yêu cầu một vector selector **phải có tên metric hoặc ít nhất một label matcher không khớp chuỗi rỗng**. Điều này ngăn những bộ chọn quá rộng được mô tả chỉ bằng điều kiện luôn đúng với nhãn thiếu:

```promql
# KHÔNG HỢP LỆ: thiếu metric name, regex khớp chuỗi rỗng
{job=~".*"}

# KHÔNG HỢP LỆ: thiếu metric name, matcher cũng khớp nhãn vắng
{job!="checkout"}

# HỢP LỆ: job phải có ít nhất một ký tự
{job=~".+"}

# HỢP LỆ: có metric name rõ ràng
up{job=~".*"}

# HỢP LỆ: có matcher không khớp chuỗi rỗng
{job=~".*",environment="production"}
```

**Đúng cú pháp không đồng nghĩa truy vấn tốt:** `{job=~".+"}` vẫn có thể duyệt rất nhiều metric. Nên chỉ định tên metric hoặc một nhóm tên metric hẹp để giảm chi phí truy vấn.

### 7.3. Nhãn thiếu không phải series thiếu

Một series hiện có nhưng không có nhãn `team` **có thể** khớp `team=""`. Ngược lại, một target đã ngừng scrape, hoặc một metric chưa từng được ingest, **không** được Prometheus tự tạo ra chỉ vì matcher cho phép giá trị thiếu.

Ví dụ `up{job="checkout",environment=""}` có thể trả những target hiện có nhưng thiếu environment; nó không liệt kê mọi target được kỳ vọng trong inventory Kubernetes. Phát hiện sự vắng mặt của time series cần logic khác, ví dụ `absent()` hoặc so sánh với nguồn danh sách target kỳ vọng.

## 8. Nhiều matcher: điều kiện **AND** trong cùng dấu ngoặc

Trong một bộ chọn, các matcher được ngăn bởi dấu phẩy `,` và **đồng thời phải đúng** đối với mỗi time series:

```promql
http_requests_total{
  job="checkout",
  environment="production",
  method=~"GET|POST",
  status!~"2.."
}
```

Diễn giải lần lượt:

1. Tên metric phải là `http_requests_total`.
2. Nhãn `job` bằng `checkout`.
3. Nhãn `environment` bằng `production`.
4. Nhãn `method` bằng `GET` hoặc `POST`.
5. Nhãn `status` không khớp mẫu ba ký tự bắt đầu bằng `2`.

Với dữ liệu minh họa ở mục 1, biểu thức chọn hai series có `status="500"` và `status="404"`, không chọn `503` của chuỗi thiếu environment.

### 8.1. Phân biệt AND với OR

```promql
# AND: phải có cả hai giá trị đúng ở hai label khác nhau
up{job="checkout",environment="production"}

# OR giữa hai giá trị CỦA CÙNG LABEL bằng regex
up{job=~"checkout|payments"}

# OR giữa hai bộ chọn vector
up{job="checkout"} or up{job="payments"}
```

Không viết `up{job="checkout"|job="payments"}`: dấu `|` **không phải** cú pháp nối hai matcher. Dùng regex `=~` hoặc phép toán tập hợp `or` giữa hai biểu thức hoàn chỉnh.

### 8.2. Kết hợp matcher cùng một nhãn

PromQL có thể áp dụng nhiều điều kiện cho cùng nhãn; chúng phải cùng thỏa mãn:

```promql
# Không phải production, và bắt buộc environment có giá trị
up{environment!="production",environment=~".+"}

# HTTP 5xx nhưng loại riêng mã 503
http_requests_total{status=~"5[0-9]{2}",status!="503"}
```

Đoạn thứ hai chỉ chọn những chuỗi có status 5xx **khác** `503`. Cách viết này thường rõ hơn một regex quá phức tạp. Tuy nhiên hãy giữ các điều kiện có mục đích rõ ràng, tránh chồng nhiều matcher khiến dashboard khó bảo trì.

## 9. Áp dụng vào truy vấn theo luồng quan sát thực tế

### 9.1. Kiểm tra exporter hoặc ứng dụng

```promql
# Chọn tất cả Node Exporter của môi trường production
up{job="node-exporter",environment="production"}

# Chọn instance thuộc một nhóm tên theo mẫu
up{job="node-exporter",instance=~"node-[0-9]+:9100"}

# Chọn những job không nằm trong nhóm thử nghiệm
up{job!~"test-.*|sandbox-.*"}
```

Ở ví dụ cuối, matcher âm có thể bao gồm series thiếu `job` về mặt ngữ nghĩa selector; với `up` do Prometheus sinh ra trong scrape job bình thường, `job` thường có sẵn. Nếu hệ thống không bảo đảm điều đó hoặc truy vấn metric khác, dùng thêm `job=~".+"`.

### 9.2. Rate của request lỗi HTTP 5xx

Metric Counter được dùng với `rate()` trên range vector:

```promql
sum by (job, route) (
  rate(
    http_requests_total{
      job="checkout",
      environment="production",
      status=~"5[0-9]{2}"
    }[5m]
  )
)
```

Cách đọc:

1. Chọn time series Counter của checkout tại production, chỉ các status 5xx.
2. Với **mỗi series**, `rate(...[5m])` ước lượng request/giây trung bình trong 5 phút và xử lý reset Counter.
3. `sum by (job, route)` cộng các series theo nhóm job/route, bỏ các chiều như `instance` và `status` khỏi kết quả.

Matcher lọc **trước** `rate`. Dùng `sum(rate(...))` thay vì `rate(sum(...))` đối với các Counter đến từ nhiều replica, vì reset phải được xử lý trên từng series trước khi cộng.

### 9.3. Tỷ lệ lỗi so với toàn bộ request

```promql
sum(
  rate(http_requests_total{job="checkout",status=~"5[0-9]{2}"}[5m])
)
/
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
```

Tử số chỉ gồm status 5xx, mẫu số bao gồm **mọi status** của cùng job (nếu mọi route/status được instrument). Kết quả thường là một tỷ số từ 0 đến 1 khi dữ liệu nhất quán. Không đưa điều kiện `status=~"5.."` vào cả tử và mẫu, nếu mục tiêu là tỷ lệ lỗi trên **tổng request**.

Khi xây cảnh báo từ tỷ lệ lỗi, nên kiểm tra lưu lượng tối thiểu để tránh dao động hoặc chia 0 lúc không có request; cũng nên giới hạn environment/cluster tương ứng ở cả hai vế.

### 9.4. Bộ lọc Histogram bucket

```promql
http_request_duration_seconds_bucket{
  job="checkout",
  route=~"/checkout|/payment"
}
```

Bộ chọn này chọn classic histogram buckets ở các route cần theo dõi. Nếu mục tiêu tính phân vị với `histogram_quantile()`, phải **giữ đủ các bucket cần thiết**, đặc biệt bucket `le="+Inf"`. Không vô tình thêm `le!="+Inf"` vào bộ chọn rồi kỳ vọng tính phân vị histogram đúng. Label matcher chỉ là bước lọc, không thay thế hiểu biết về ý nghĩa từng loại metric.

### 9.5. Truy vấn trên Kubernetes sau relabeling

```promql
up{
  job="kubernetes-pods",
  namespace=~"production|staging",
  app="checkout"
}
```

Biểu thức chỉ có ý nghĩa nếu target relabeling đã chuyển metadata như `__meta_kubernetes_namespace` thành nhãn thường `namespace` và `__meta_kubernetes_pod_label_app` thành `app`. Nhãn `__meta_*` thường **bị loại sau target relabeling** và không thể dùng trực tiếp để lọc series đã lưu.

Nếu query trả rỗng, nên kiểm tra **nhãn thực sự có trong TSDB**, không mặc định mọi metadata discovery sẽ được lưu.

### 9.6. Sử dụng matcher trong alerting rule

Ví dụ alert cho target checkout tại production không được scrape thành công:

```yaml
groups:
  - name: checkout-target.rules
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout",environment="production"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Không scrape được target {{ $labels.instance }}"
```

Trong biểu thức:

- `job="checkout"` và `environment="production"` là **label matchers**.
- `== 0` là **so sánh giá trị của metric `up`**.
- `for: 5m` đòi hỏi biểu thức duy trì điều kiện trong một khoảng đánh giá, không liên quan tới regex.

**Giới hạn:** nếu một target đã biến mất khỏi service discovery, series `up` có thể không còn trong instant vector, vì vậy rule trên **không tự phát hiện mọi trường hợp mất target**. Cần theo dõi số target kỳ vọng hoặc metric từ hệ thống điều phối nếu đó là yêu cầu vận hành.

## 10. Matcher áp dụng vào dữ liệu đã ingest, không sửa nhãn ở nguồn

Một luồng Prometheus thường gặp:

```mermaid
flowchart LR
    A["Exporter /metrics"] --> B["Prometheus scrape"]
    B --> C["Target labels + metric relabeling"]
    C --> D[("TSDB: metric name + labels + samples")]
    D --> E["PromQL: metric{label matcher}"]
    E --> F["Dashboard / Rules"]
```

Bốn toán tử matcher **chỉ chọn các series phù hợp tại thời điểm truy vấn**. Chúng không:

- Tự thêm `environment="production"` vào một series còn thiếu nhãn.
- Tự thay đổi tên Pod, cổng scrape hay thông tin service discovery.
- Xóa các series có cardinality cao khỏi TSDB.
- Làm một target biến mất khỏi danh sách scrape.
- Tạo series cho target bị drop hoặc metric chưa từng được thu thập.

Nếu cần chỉnh sửa/giữ/bỏ **target trước scrape**, dùng `relabel_configs`. Nếu cần lọc/đổi nhãn **metric sau scrape trước ingest**, dùng `metric_relabel_configs`. Dù các cấu hình relabeling có thuật ngữ `regex` hoặc `keep`, chúng hoạt động ở **giai đoạn khác** với bộ chọn PromQL và có quy tắc riêng cho regex/giá trị nhãn.

## 11. Hiệu năng và thiết kế nhãn khi dùng regex

Matcher là công cụ lọc truy vấn, nhưng một selector rộng vẫn có thể phải xét nhiều series. Với hệ thống có cardinality cao:

1. **Ghi rõ tên metric** thay vì truy vấn mọi metric bằng `{job=~".+"}` trừ khi đang làm nhiệm vụ khám phá dữ liệu có kiểm soát.
2. **Ưu tiên `=` cho giá trị cố định** như `job="checkout"`, `environment="production"`; chỉ dùng `=~` khi thật sự cần chọn nhiều giá trị hoặc mẫu.
3. **Giới hạn tập trước bằng label ổn định**: chọn metric, job, cluster/namespace trước; regex trên route/instance phục vụ câu hỏi cụ thể.
4. **Tránh `.*` không có mục đích**: `job=~".*"` thường rộng hơn `job=~".+"` và có thể phù hợp cả nhãn thiếu.
5. **Dùng nhãn có cardinality hữu hạn**: `status`, `method`, route template như `/orders/{id}`; không lưu URL có ID người dùng, request ID hoặc session ID vào labels.
6. **Kiểm tra dữ liệu có thật** trước khi tạo dashboard mặc định. Regex chuẩn cú pháp vẫn có thể trả vector rỗng nếu tên nhãn khác thực tế.
7. **Đo chi phí truy vấn** bằng công cụ Prometheus, số series phù hợp và phạm vi thời gian; khi cần giảm dữ liệu tại nguồn, điều chỉnh instrumentation, label schema hoặc relabeling trước ingest.

### 11.1. Chọn label route có quy ước rõ

Ví dụ hai cách instrument:

```text
# Không tốt: URL chứa ID thật, mỗi request có thể tạo series mới.
http_requests_total{route="/orders/712837",status="200"} 1

# Tốt hơn: route template có tập giá trị hữu hạn.
http_requests_total{route="/orders/{id}",status="200"} 1
```

Khi dữ liệu route đã được chuẩn hóa, matcher:

```promql
http_requests_total{route="/orders/{id}",status=~"5[0-9]{2}"}
```

thường dễ quản lý hơn cố gắng dùng regex rộng `route=~"/orders/.*"` để cứu một thiết kế nhãn có cardinality không giới hạn.

### 11.2. Matcher âm không phải câu trả lời cho mọi trường hợp

```promql
http_requests_total{status!="200"}
```

Biểu thức trên có thể **bao gồm 1xx, 3xx, 4xx, 5xx, các giá trị lạ và series thiếu status**. Nếu câu hỏi là **HTTP server errors**, matcher dương:

```promql
http_requests_total{status=~"5[0-9]{2}"}
```

chính xác hơn. Khi biểu diễn allowlist, thường **ưu tiên điều kiện dương** thay vì loại từng trường hợp không mong muốn trong một dữ liệu chưa chuẩn hóa.

## 12. Quy trình gỡ lỗi khi truy vấn trả sai kết quả

### 12.1. Kết quả rỗng

| Khả năng | Ví dụ | Cách kiểm tra |
|---|---|---|
| Không có metric | Sai tên `http_request_total` so với `http_requests_total` | Truy vấn tên metric trước, xác minh instrumentation. |
| Sai tên label | Dùng `env` nhưng dữ liệu lưu `environment` | Xem series labels thực tế trong Prometheus. |
| Giá trị khác chữ hoa/thường | `environment="Production"` thay vì `production` | Chọn giá trị đúng hoặc regex có `(?i)` khi cần. |
| Regex khớp toàn chuỗi | `job=~"api"` không khớp `api-checkout` | Dùng `api.*` nếu thực sự muốn bắt đầu bằng api. |
| Matcher âm vô tình loại mọi series | `job!~".*"` | Đánh giá xem regex có khớp cả chuỗi rỗng không. |
| Series vắng mặt hoặc stale | Target không còn scrape hoặc dữ liệu đã quá cũ | Kiểm tra Targets, thời gian truy vấn và `up`. |
| Nhiều matcher AND quá chặt | `namespace="production",environment="staging"` không có tổ hợp nào | Bỏ lần lượt matcher để xác định điều kiện nào làm rỗng. |

### 12.2. Truy vấn chọn “nhiều hơn dự kiến”

Nếu dùng:

```promql
up{namespace!="production"}
```

và thấy các series của job không phải Kubernetes, rất có thể các series ấy **thiếu `namespace`**. Thử:

```promql
up{namespace!="production",namespace=~".+"}
```

Nếu dùng:

```promql
up{job=~".*api.*"}
```

và thấy cả `payments-api` ngoài ý muốn, hãy đổi thành `job=~"api.*"` để chỉ khớp từ đầu, hoặc dùng `job="api"` khi cần chính xác.

### 12.3. Một quy trình kiểm tra theo từng bước

1. Chạy **metric name đơn lẻ** để biết metric có tồn tại và các nhãn thường gặp.
2. Thêm từng điều kiện `=` cho `job`/`environment` và kiểm tra số lượng series.
3. Thêm điều kiện `=~` hoặc `!~`, đối chiếu một vài giá trị nhãn thực tế.
4. Nếu dùng `!=`/`!~`, kiểm tra giả định về **nhãn thiếu và giá trị rỗng**.
5. Khi bộ chọn đã đúng, mới thêm `rate()`, `sum by(...)`, phép toán số và rules.
6. Đối chiếu thời gian, target scrape và nhãn sau relabeling khi truy vấn không có dữ liệu.

Khi cần đánh giá quy mô kết quả theo các nhãn:

```promql
# Đếm số time series phù hợp (không phải tổng request).
count(http_requests_total{job="checkout",status=~"5[0-9]{2}"})

# Đếm số series theo status, nếu cần quan sát phân bố.
count by (status) (
  http_requests_total{job="checkout"}
)
```

`count` ở đây đếm **số series trong instant vector**, không đếm request. Để tính request/giây, phải dùng `rate()` trên Counter với range phù hợp.

## 13. Bài thực hành: chọn đúng series bằng bốn matcher

Giả sử có sáu series của metric `app_requests_total` (số liệu và nhãn bên dưới chỉ để luyện tập):

| ID | `job` | `environment` | `status` | `route` | Giá trị |
|---|---|---|---|---|---:|
| A | `checkout` | `production` | `200` | `/checkout` | 100 |
| B | `checkout` | `production` | `500` | `/checkout` | 4 |
| C | `checkout` | `staging` | `503` | `/checkout` | 1 |
| D | `payments` | `production` | `404` | `/pay` | 6 |
| E | `payments` | *không có nhãn* | `200` | `/health` | 50 |
| F | `worker` | `development` | `502` | `/jobs` | 2 |

Mỗi dòng còn được giả định có một bộ nhãn `instance` riêng để bảo đảm tính duy nhất của series. Giá trị Counter chỉ để minh họa; bài thực hành tập trung vào **chọn series**, không tính `rate`.

### 13.1. Câu hỏi

1. Viết selector chọn **chỉ A và B**: job checkout, môi trường production, không quan tâm status.
2. Viết selector chọn **mọi series có status 5xx**. Kết quả là những ID nào?
3. Viết selector chọn các job `checkout` hoặc `payments` bằng **một regex matcher**.
4. Viết selector chọn mọi series **không phải** environment production. Nó có bao gồm E không?
5. Sửa câu 4 để chỉ chọn các series có environment **không rỗng** và khác production.
6. Viết selector loại route `/health` nhưng chỉ trong job payments.
7. Với `{job=~".*"}` không có tên metric, cú pháp có hợp lệ không? Vì sao?
8. Khác biệt giữa `app_requests_total{status!="200"}` và `app_requests_total != 200` là gì?
9. Viết selector chọn duy nhất các series có `status=500` hoặc `status=503`, không lấy `502`.
10. Viết PromQL tính tổng **request/giây 5xx** của checkout trong production trên cửa sổ 5 phút, giả định Counter có nhiều sample.

### 13.2. Lời giải

**Câu 1:** chọn A và B:

```promql
app_requests_total{job="checkout",environment="production"}
```

**Câu 2:** chọn B, C, F:

```promql
app_requests_total{status=~"5[0-9]{2}"}
```

**Câu 3:** chọn A, B, C, D, E; loại F:

```promql
app_requests_total{job=~"checkout|payments"}
```

**Câu 4:** chọn C, E, F. **Có E** vì nhãn environment thiếu được xét như chuỗi rỗng, khác production; **không có D** vì D mang environment production:

```promql
app_requests_total{environment!="production"}
```

**Câu 5:** chọn C và F, không có E:

```promql
app_requests_total{environment!="production",environment=~".+"}
```

**Câu 6:** chọn D và không lấy E:

```promql
app_requests_total{job="payments",route!="/health"}
```

**Câu 7:** `{job=~".*"}` **không hợp lệ** khi không có tên metric vì regex khớp cả chuỗi rỗng. Có thể dùng `app_requests_total{job=~".*"}` hoặc matcher không khớp rỗng như `{job=~".+"}`, tùy mục tiêu.

**Câu 8:** `{status!="200"}` chọn time series theo **label string** khác `"200"`; `app_requests_total != 200` so sánh **giá trị số của mẫu Counter** với 200, không quan tâm label status. Kết quả và ý nghĩa hoàn toàn khác.

**Câu 9:** chỉ B và C:

```promql
app_requests_total{status=~"500|503"}
```

**Câu 10:** tính tốc độ request/giây thay vì số request tích lũy:

```promql
sum(
  rate(
    app_requests_total{
      job="checkout",
      environment="production",
      status=~"5[0-9]{2}"
    }[5m]
  )
)
```

Lưu ý: nếu dữ liệu chỉ có **một giá trị** như bảng giả định mà không có mẫu lịch sử, **không thể tính `rate()` có ý nghĩa**. Phần công thức trên đòi hỏi Counter đã được Prometheus scrape nhiều lần trong khoảng 5 phút.

### 13.3. Tự tạo truy vấn mới

Trong Prometheus expression browser, với metric thực tế trên hệ thống của bạn:

- Bắt đầu từ một metric có sẵn và chọn chính xác một `job` bằng `=`.
- Mở rộng sang hai `job` bằng `=~`, đối chiếu số series trước/sau.
- Thử `!=` và `!~` trên một label có thể thiếu; xác minh liệu các chuỗi thiếu nhãn có được chọn không.
- Tạo regex theo tiền tố tên instance, kiểm tra khác biệt `"api"` và `"api.*"`.
- Dùng `count(...)` để biết số series được lọc, rồi dùng `rate(...)` cho Counter khi cần số liệu tốc độ.

## 14. Checklist ghi nhớ

- **`=` và `!=`:** so sánh chính xác chuỗi nhãn; dấu `|` hoặc `.` là ký tự literal.
- **`=~` và `!~`:** so sánh qua RE2 regex; mẫu áp dụng lên **toàn giá trị nhãn**, không phải tự động tìm substring.
- Trong `metric{label1=...,label2=...}`, các matcher là điều kiện **AND**. Muốn OR giữa các giá trị của cùng label dùng `=~"a|b"`, hoặc dùng toán tử vector `or` giữa hai bộ chọn.
- **Label rỗng và label không tồn tại** có cùng ý nghĩa đối với matcher; `label=""` thường chọn cả series thiếu nhãn, `label=~".+"` yêu cầu giá trị không rỗng.
- Một selector **không có metric name** phải chứa ít nhất một matcher **không khớp chuỗi rỗng**; `{job=~".*"}` không hợp lệ, nhưng `up{job=~".*"}` hợp lệ.
- `status!="200"` **không** đồng nghĩa với “HTTP 5xx”; dùng matcher dương `status=~"5[0-9]{2}"` khi đó mới là ý định.
- Matcher **chọn series đã có trong TSDB**, không tạo series cho target mất tích và không giảm cardinality đã ingest. Thiết kế labels/relabeling ở nguồn mới quyết định tập series được lưu.
- Trong `rate(counter{matchers}[5m])`, matcher chọn các series trước, `rate()` tính tốc độ theo thời gian, `sum by(...)` tổng hợp sau cùng.

## Tài liệu tham khảo

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selectors, bốn label matchers, regex anchoring, empty labels và điều kiện selector hợp lệ.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): so sánh numeric, các phép toán tập hợp `and`/`or`/`unless` và vector matching.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `absent()`, `time()` và cách sử dụng với Counter.
- [Google RE2 — Syntax](https://github.com/google/re2/wiki/Syntax): cú pháp regular expression được PromQL label matchers sử dụng.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế tên metrics và labels, giới hạn cardinality.
- [Prometheus — Configuration / relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): phân biệt relabeling trước ingest với label matching trong PromQL.
