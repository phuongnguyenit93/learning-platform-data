# Gửi truy vấn có ký tự đặc biệt bằng GET hoặc POST đúng định dạng

## 1. Vì sao PromQL đúng nhưng gọi HTTP API vẫn thất bại?

Trong chương **HTTP API** của module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus được dùng để thu thập metrics dạng chuỗi thời gian, truy vấn PromQL, xây recording/alerting rules và cung cấp dữ liệu cho Grafana hoặc các ứng dụng vận hành. Khi tự động hóa bằng shell script, CI/CD, ứng dụng Go/Java/Python hoặc công cụ nội bộ, bạn thường gửi PromQL qua HTTP API thay vì gõ vào giao diện web.

Một câu PromQL hợp lệ:

```promql
sum by (method) (
  rate(
    http_requests_total{
      job="checkout",
      route="/v1/orders?status=ok&zone=a+b"
    }[5m]
  )
)
```

có nhiều ký tự đặc biệt: dấu cách, ngoặc tròn `( )`, ngoặc nhọn `{ }`, ngoặc vuông `[ ]`, dấu kép `"`, dấu bằng `=`, dấu `?`, dấu `&` và dấu `+`. Nếu nối nguyên câu này vào URL, các thành phần HTTP sẽ có thể hiểu sai:

- `&` bắt đầu một **tham số query-string khác**, thay vì là ký tự trong giá trị nhãn `route`.
- `+` thường được giải mã thành **dấu cách** trong định dạng form URL-encoded.
- `#` là dấu mở đầu **URL fragment**, nên phần sau nó có thể **không được gửi tới server**.
- `%` bắt đầu một chuỗi **percent-encoding**; ký tự phần trăm thực phải được mã hóa đúng.
- Dấu cách, dấu ngoặc, dấu nháy, dấu `=` và ký tự tiếng Việt cần biểu diễn đúng trong URL/form body.
- Shell có thể diễn giải `$`, `&`, dấu nháy và khoảng trắng **trước cả khi HTTP request được gửi**.

Vì vậy cần phân biệt **truy vấn PromQL**, **cú pháp shell**, **HTTP URL/form encoding** và **JSON response**. Một lỗi ở bất kỳ lớp nào đều có thể khiến Prometheus nhận câu query khác với câu bạn tưởng đã gửi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn đúng `GET` hoặc `POST` cho `/api/v1/query` và `/api/v1/query_range`.
2. Gửi PromQL chứa `&`, `+`, `?`, `#`, `%`, `"`, `{ }`, dấu cách và UTF-8 **mà không tự ghép URL thô**.
3. Hiểu `curl -G --data-urlencode` cho GET và `--data-urlencode` cùng `application/x-www-form-urlencoded` cho POST.
4. Dùng đúng tên tham số `query`, `time`, `start`, `end`, `step` và phân biệt URL query-string với PromQL.
5. Nhận biết khác biệt giữa **shell escaping**, **PromQL string escaping**, **percent-encoding** và **JSON escaping**.
6. Đọc `status`, `data.resultType`, `data.result`, `warnings`, `infos` và HTTP status; không nhầm vector rỗng với request lỗi.
7. Dựng lab Docker Compose, gửi truy vấn bằng GET/POST, đối chiếu kết quả và xử lý tình huống encoding sai.
8. Thiết kế API client an toàn, tránh URL length limits, query injection, timeout, high-cardinality và lộ credentials trong logs.

## 2. API endpoints và phương thức được Prometheus hỗ trợ

Hai endpoint truy vấn PromQL thường dùng nhất:

| Endpoint | Mục đích | GET | POST |
| --- | --- | --- | --- |
| `/api/v1/query` | Đánh giá PromQL tại một **thời điểm** (instant query) | Có | Có, với tham số được gửi dạng form URL-encoded |
| `/api/v1/query_range` | Đánh giá lặp lại một instant expression trên các bước thời gian, trả **range query result** | Có | Có, với tham số được gửi dạng form URL-encoded |

**Không** dùng `POST` ở một endpoint tùy ý rồi suy rằng nó tự hiểu body JSON. Những ví dụ POST trong bài gửi tham số bằng **`application/x-www-form-urlencoded`**, không phải JSON object `{"query":"..."}`. Hành vi của các proxy hoặc các backend tương thích Prometheus API có thể khác; ưu tiên hợp đồng của **Prometheus server đang dùng**.

### Sơ đồ đường đi

```mermaid
flowchart LR
  P["PromQL nguyên bản"] --> S["Shell / HTTP client"]
  S --> E["URL encode parameters"]
  E --> G["GET: query string"]
  E --> O["POST: form body"]
  G --> H["Prometheus /api/v1/query"]
  O --> H
  H --> V["PromQL evaluator"]
  V --> J["JSON response"]
```

Khi dùng cả GET và POST với **cùng nội dung `query` và cùng evaluation timestamp**, kết quả PromQL về nguyên tắc tương đương. POST không làm câu PromQL “chính xác hơn”; nó thay **cách vận chuyển tham số** qua HTTP.

## 3. Bốn lớp escaping: đừng giải quyết ở sai tầng

### Lớp 1 — PromQL

PromQL muốn biết metric, selectors, string literals, regular expressions, arithmetic và time windows. Ví dụ:

```promql
http_requests_total{
  route="/v1/orders?status=ok&zone=a+b",
  service="đơn-hàng"
}
```

`route` chứa literal `?`, `&` và `+`. Các ký tự này là **nội dung của giá trị nhãn**, không phải cú pháp HTTP trong PromQL.

### Lớp 2 — Shell quoting

Trong Bash/zsh, đặt toàn bộ tham số curl trong **dấu nháy đơn** để shell không nội suy `$`, không tách từ theo khoảng trắng, và không cho `&` mang ý nghĩa chạy lệnh nền:

```bash
--data-urlencode 'query=http_requests_total{route="/v1/orders?status=ok&zone=a+b"}'
```

Đây là **một argument** cho curl. Dấu nháy đơn chỉ phục vụ shell: sau khi shell xử lý, chúng không phải là một phần của HTTP request.

### Lớp 3 — HTTP URL/form encoding

Curl nhận tham số `query=...`, rồi `--data-urlencode` mã hóa **phần giá trị PromQL** theo quy tắc `application/x-www-form-urlencoded`. Ví dụ một dấu `+` thực trong label value được chuyển thành `%2B` để server không diễn giải thành dấu cách.

### Lớp 4 — JSON response

Prometheus trả JSON, trong đó text, dấu nháy, Unicode và backslash phải theo quy tắc escaping của JSON. Ví dụ label value có dấu kép trong JSON có thể hiển thị là `\"`, nhưng đó là **serialization**, không phải giá trị nhãn đã bị thay đổi.

### Bảng quyết định tầng cần xử lý

| Tình huống | Tầng cần xử lý | Cách làm |
| --- | --- | --- |
| Nhãn PromQL chứa dấu kép thật | PromQL string escaping | Dùng cú pháp chuỗi hợp lệ, ví dụ `\\"` bên trong chuỗi PromQL kép |
| Query có dấu `&` hoặc `+` | HTTP encoding | `--data-urlencode 'query=...'` |
| Query có ký tự `$` trên Bash | Shell | Dùng nháy đơn, tránh shell expansion |
| Dùng PowerShell 5.1 có alias `curl` | Shell/client | Gọi `curl.exe` rõ ràng |
| Phân tích `data.result` | JSON parsing | Dùng JSON parser, không tách chuỗi thủ công |

**Quy tắc thiết kế:** tạo câu PromQL **đúng nội dung trước**, rồi để **HTTP client encode tham số một lần**. Không tự biến `&` thành `%26` trong PromQL rồi lại yêu cầu client encode lần nữa, trừ khi bạn **cố ý** muốn gửi một giá trị nhãn chứa chính chuỗi chữ `%26`.

## 4. Những ký tự dễ làm hỏng GET request nhất

| Ký tự literal trong PromQL | Vì sao nhạy cảm trong URL/form | Giá trị percent-encoding thường gặp |
| --- | --- | --- |
| Dấu cách | Tách token trong shell, không nên để thô trong URL | `+` hoặc `%20` |
| `&` | Tách các tham số query/form | `%26` |
| `+` | Có thể biểu thị dấu cách trong form encoding | `%2B` |
| `=` | Phân tách tên và giá trị tham số | `%3D` khi nằm trong giá trị được encode |
| `?` | Dấu bắt đầu URL query-string | `%3F` khi nằm trong giá trị |
| `#` | Bắt đầu URL fragment | `%23` |
| `%` | Mở đầu percent-escape sequence | `%25` |
| `"` | Dấu nháy trong PromQL string/URL | `%22` |
| `{`, `}` | Selectors PromQL | `%7B`, `%7D` |
| `[`, `]` | Range selectors PromQL | `%5B`, `%5D` |
| `/` | Dấu phân cách đường dẫn URL | `%2F` khi được encode như nội dung giá trị |
| `<`, `>` | Shell redirection và ký tự URL | `%3C`, `%3E` |
| `:` | PromQL metric name/time syntax | `%3A` khi client encode giá trị |
| Chữ tiếng Việt `đ, á` | UTF-8 nhiều byte | Encode các **byte UTF-8** thành các `%HH` tương ứng |

Các chuỗi trên mô tả **biểu diễn tham khảo** cho từng ký tự trong parameter value, không bắt buộc một client luôn encode tất cả ký tự theo đúng cùng cách (ví dụ dấu cách có thể thành `+` hoặc `%20` tùy lớp encoder). Điều quan trọng là server **giải mã lại đúng cùng giá trị PromQL**.

### Vì sao dấu cộng nguy hiểm hơn tưởng tượng?

Giá trị nhãn thực là:

```text
/v1/orders?status=ok&zone=a+b
```

Nếu bạn gửi đoạn form text:

```text
query=...zone=a+b...
```

mà không encode dấu cộng, server có thể đọc nó thành:

```text
...zone=a b...
```

**Đó là một selector khác.** Câu PromQL vẫn có thể hợp lệ nhưng trả **vector rỗng**, khiến bạn lầm tưởng metric không được thu thập.

### Vì sao dấu thăng dễ mất dữ liệu?

Một URL người viết tay:

```text
http://127.0.0.1:9090/api/v1/query?query=demo_special_requests_total{route="/v1/items#detail"}
```

có `#detail"...` được diễn giải như URL fragment bởi nhiều client. **Fragment không được gửi qua HTTP tới server**. API có thể chỉ nhận query bị cắt còn một phần trước dấu `#`. Với `--data-urlencode`, dấu thăng trở thành `%23` trong tham số và không bị cắt.

## 5. Cách chuẩn cho instant query qua GET

Cú pháp an toàn với curl trong Bash/zsh:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Giải thích:

- `-G` hoặc `--get`: đưa tham số `--data-urlencode` vào **URL query-string**, nên request là **GET**.
- `--data-urlencode`: tự mã hóa giá trị tham số `query` đúng định dạng.
- `-f`: coi HTTP 4xx/5xx là lỗi curl; dùng phù hợp khi viết script.
- `-sS`: tắt progress nhưng vẫn in thông báo lỗi mạng/HTTP khi curl thất bại.
- URL `/api/v1/query`: endpoint thực thi **instant query**.

### Một truy vấn có đầy đủ ký tự đặc biệt

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{service="đơn-hàng",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

Curl sẽ encode phần `query=...`, bao gồm dấu `&` giữa `status` và `zone`, dấu `+` giữa `a` và `b`, cũng như chữ tiếng Việt UTF-8 trong `service`.

**Không** bao thêm dấu nháy kép ở bên ngoài nội dung `query` một cách vô cớ. Trong ví dụ, dấu nháy đơn của shell không xuất hiện trong request; dấu nháy kép xung quanh giá trị nhãn **là cú pháp PromQL cần giữ**.

### Kiểm tra URL mà curl thực sự gửi

Trong lab, có thể chạy:

```bash
curl -vG \
  --data-urlencode 'query=demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Ở chế độ verbose, curl hiển thị request line để bạn thấy URL đã được encode. **Chỉ làm điều này với dữ liệu lab**, vì verbose logs có thể ghi query, credentials hoặc URL nhạy cảm vào terminal/CI logs.

## 6. Cách chuẩn cho instant query qua POST

Prometheus chấp nhận POST tới `/api/v1/query` với các tham số được gửi như **HTML form URL-encoded**:

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Curl `--data-urlencode` ở phương thức POST sẽ đặt tham số trong **request body**; header `Content-Type` được ghi rõ để hợp đồng rõ ràng. Các lệnh curl thông thường với `--data-urlencode` cũng tự đặt form content type, nhưng khai báo header giúp người đọc thấy định dạng API yêu cầu.

### POST với biểu thức chứa ký tự đặc biệt

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{service="đơn-hàng",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Cùng PromQL, cùng timestamp ⇒ cùng ý nghĩa** như GET. POST thường được chọn khi câu query dài hoặc chứa rất nhiều label matchers vì URL quá dài có thể bị proxy/load balancer/trình duyệt từ chối, log lại hoặc cắt.

### POST không có nghĩa body JSON

**Không dùng mặc định**:

```bash
# Ví dụ sai hợp đồng Prometheus /api/v1/query.
curl -X POST \
  -H 'Content-Type: application/json' \
  -d '{"query":"up"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Body JSON như trên không phải cách Prometheus `/api/v1/query` thông thường nhận tham số. Kết quả có thể báo thiếu `query`, trả lỗi 4xx hoặc được xử lý khác bởi một gateway không chuẩn. Với API Prometheus trực tiếp, dùng **`application/x-www-form-urlencoded`**.

### Không nhầm `--data` với `--data-urlencode`

```bash
# Nguy hiểm: curl -d gửi nguyên dấu '&' chưa escape.
curl -X POST \
  --data 'query=demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Khi body là form, `&` chưa encode có thể thành điểm tách tham số khác. `--data-urlencode` loại bỏ lỗi này. Nếu một thư viện tự mã hóa form fields thì `--data` với dữ liệu **đã được encode đúng một lần** có thể hợp lệ; điều không được làm là gửi nội dung thô chứa reserved characters rồi giả định server tự biết chúng thuộc cùng tham số.

## 7. Truy vấn tại thời điểm chỉ định với `time`

`/api/v1/query` đánh giá một PromQL expression tại một thời điểm. Các tham số chính:

| Tham số | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `query` | Có | Chuỗi PromQL, phải được URL/form encoded khi gửi |
| `time` | Không | Thời điểm đánh giá; nếu bỏ, server dùng thời điểm hiện tại |
| `timeout` | Không | Thời gian tối đa cho phép xử lý query trong giới hạn cấu hình server |
| `limit` | Không (nếu server hỗ trợ) | Giới hạn số series trả về; không làm `sum` hay `rate` tiết kiệm toàn bộ chi phí tính toán một cách tự động |

Thời gian trong Prometheus API có thể được biểu diễn dưới dạng **Unix timestamp tính bằng giây**, có thể có phần thập phân, hoặc **RFC3339**. Ví dụ thời điểm minh họa:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'time=2026-12-06T00:00:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Đây là ví dụ thời điểm cố định.** Nếu Prometheus lab chưa lưu dữ liệu tại mốc đó, kết quả có thể là vector rỗng. Để thực hành trên dữ liệu mới scrape, **bỏ `time`** sẽ lấy evaluation time hiện tại.

### Thời điểm đánh giá khác timestamp của raw sample

Một instant query tại `10:00:30Z` có thể đọc một sample vừa scrape lúc `10:00:25Z` trong giới hạn lookback/semantics của selector, hoặc kết quả `rate(metric[5m])` được tính từ nhiều samples trong khoảng trước `10:00:30Z`. **Timestamp của sample trong JSON response đối với instant query thường thể hiện thời điểm đánh giá**, không phải bằng chứng exporter vừa ghi dữ liệu chính xác tại giây đó.

### Timezone và chữ `Z`

`Z` trong `2026-12-06T00:00:00Z` chỉ UTC. Không gửi thời gian địa phương nhưng lại thêm `Z` nếu chưa chuyển sang UTC; bạn sẽ truy vấn sai mốc. Khi script cần thời gian tương đối, ưu tiên Unix seconds hoặc chuyển thành UTC rõ ràng.

## 8. Truy vấn khoảng thời gian với `/api/v1/query_range`

`query_range` không phải một cú pháp PromQL hoàn toàn khác. Server **lặp lại việc đánh giá một expression ở nhiều thời điểm** theo bước `step` và trả các time series dạng **matrix**.

Các tham số:

| Tham số | Bắt buộc? | Ví dụ | Vai trò |
| --- | --- | --- | --- |
| `query` | Có | `sum(rate(http_requests_total[5m]))` | PromQL được đánh giá |
| `start` | Có | Unix seconds hoặc RFC3339 | Bắt đầu khoảng truy vấn |
| `end` | Có | Unix seconds hoặc RFC3339 | Kết thúc khoảng truy vấn |
| `step` | Có | `15` hoặc `15s` | Bước đánh giá; numeric thường là giây |
| `timeout` | Không | `30s` | Giới hạn thời gian thực thi theo server |
| `limit` | Không, tùy phiên bản | `200` | Số series output tối đa, không phải giới hạn số sample points của mỗi series |

### GET query_range trên dữ liệu hiện tại

Trên Linux/macOS với shell hỗ trợ POSIX và `date +%s`:

```bash
END=$(date -u +%s)
START=$((END - 600))

curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab"}[1m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=15s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Ở đây, query range kéo dài **10 phút** với bước 15 giây, và PromQL `rate(...[1m])` dùng một cửa sổ **1 phút tại mỗi bước**. Hai khoảng này không giống nhau:

- `end − start = 10 phút`: phạm vi điểm mà API sẽ trả.
- `step=15s`: khoảng giữa hai evaluation timestamps.
- `[1m]` trong PromQL: dữ liệu raw được dùng để tính `rate` tại **mỗi timestamp**.

Với 10 phút và bước 15 giây, tối đa khoảng `600/15 + 1 = 41` mốc đánh giá (tính cả đầu/cuối khi khớp), **cho mỗi series output**. Dữ liệu thực có thể thiếu ở một số mốc do target, staleness hoặc không đủ raw samples.

### POST query_range cùng dữ liệu

```bash
END=$(date -u +%s)
START=$((END - 600))

curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab"}[1m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=15s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Trong POST, tất cả tham số nằm trong **form body**. Không đặt `start/end/step` vào một JSON object mà backend Prometheus không yêu cầu.

### Các trường hợp sai phạm vi

- `start > end`: thông số thời gian không hợp lệ.
- `step=0`, bước âm hoặc chuỗi duration không hợp lệ: API có thể báo lỗi tham số.
- `step` quá nhỏ trên khoảng rất dài: số evaluation points tăng, có thể bị giới hạn bởi `--query.max-samples`, `--query.max-concurrency`, timeout, proxy hoặc hạn chế xử lý.
- `[1m]` với scrape interval cũng 1 phút: `rate` có thể thiếu ít nhất hai samples ở nhiều thời điểm; cần thiết kế cửa sổ phù hợp nhịp scrape.
- Nhiều series đầu ra + nhiều step: số điểm dữ liệu có thể lớn; không giải quyết hoàn toàn bằng `limit` vì giới hạn series không nhất thiết giảm số points trong từng series.

## 9. Query trên nhiều dòng vẫn là một tham số `query`

PromQL có thể xuống dòng, thụt đầu dòng và dùng regex. Khi dài, cách an toàn hơn là **lưu nguyên câu PromQL trong file text UTF-8 của lab**, sau đó để curl đọc và encode.

Ví dụ, người học tạo file `query.promql` trong thư mục lab:

```promql
sum by (method) (
  rate(
    demo_special_requests_total{
      job="api-lab",
      service="đơn-hàng",
      route="/v1/orders?status=ok&zone=a+b"
    }[2m]
  )
)
```

Đối với GET:

```bash
curl -fsSG \
  --data-urlencode 'query@query.promql' \
  'http://127.0.0.1:9090/api/v1/query'
```

Đối với POST:

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query@query.promql' \
  'http://127.0.0.1:9090/api/v1/query'
```

Trong cú pháp curl `--data-urlencode name@filename`, curl đọc nội dung file **làm giá trị tham số `name`**, URL-encode nó và gửi đi. Ví dụ `query@query.promql` có nghĩa tên tham số là `query` và giá trị là toàn bộ nội dung file.

### Lợi ích

1. Không cần khớp hàng chục cặp dấu nháy của shell.
2. Có thể giữ PromQL nhiều dòng, có comment phù hợp với parser và cấu trúc dễ review.
3. Cùng một file test được cả GET/POST để so sánh semantics.
4. Tránh việc một lập trình viên đã percent-encode chuỗi còn người khác tiếp tục percent-encode lần nữa.

### Cẩn trọng với encoding file

File `query.promql` nên lưu **UTF-8**, không có BOM nếu có thể; không chèn thông tin bí mật vào tên file/query rồi commit lên Git. Nếu editor thêm ký tự điều khiển không hợp lệ hoặc smart quotes `“ ”` thay dấu ASCII `"` của PromQL, query có thể parse error. Các dấu tiếng Việt **bên trong label value** là hợp lệ khi dữ liệu thực chứa đúng Unicode tương ứng; tên label của Prometheus có những quy tắc đặt tên khác.

## 10. PromQL escaping khác với URL encoding

### Trường hợp nhãn chứa dấu kép thật

Giả sử giá trị label thực tế là:

```text
search?text="special"&source=a+b
```

Để viết **chuỗi PromQL kiểu double-quoted**, dấu kép bên trong cần được **escape theo cú pháp PromQL**:

```promql
demo_special_requests_total{
  route="search?text=\"special\"&source=a+b"
}
```

Đây là PromQL gốc. Khi gửi HTTP, còn phải URL-encode **toàn bộ tham số `query`**. Không được dùng percent-encoding `%22` **bên trong PromQL source** rồi mong parser hiểu nó như dấu kép: PromQL không tự URL-decode lại label literals sau khi HTTP layer đã giải mã tham số.

### Trường hợp có dấu gạch chéo ngược

Giá trị label có ký tự `\` cần được escape trong một PromQL double-quoted string bằng `\\`. Ví dụ nếu một đường dẫn thực có dấu backslash, câu truy vấn có thể cần:

```promql
demo_path_metric{path="C:\\temp\\metrics"}
```

Một JSON client sẽ còn escape các backslashes thêm **ở tầng JSON serialization**, nhưng khi dùng POST form body không cần đổi sang JSON. Hãy kiểm tra **giá trị thực nhận ở server** thay vì đếm số backslashes theo trực giác.

### Trường hợp regex chứa `?` và `+`

Trong `=~`, bạn đang cung cấp **regular expression**, không phải so sánh literal. `?` và `+` là **regex metacharacters**; muốn khớp literal cần cú pháp regex phù hợp và escape đúng qua chuỗi PromQL.

Một cách tránh backslash kép khi biểu diễn các ký tự literal:

```promql
demo_special_requests_total{
  route=~"/v1/orders[?]status=ok&zone=a[+]b"
}
```

Trong regex kiểu RE2, `[?]` khớp dấu hỏi thật và `[+]` khớp dấu cộng thật. Phép so sánh `=~` của Prometheus được áp dụng trên **toàn bộ giá trị nhãn**; vì vậy pattern trên là chính xác cho một route bằng chuỗi mô tả. Khi muốn khớp prefix, dùng regex phù hợp như `"/v1/orders[?].*"` thay vì giả định `=~"orders"` tự tìm substring.

**Hai cấp escaping khác nhau:** một dấu `+` literal trong regex được viết `[+]` ở PromQL, rồi cả câu PromQL được URL-encode khi gửi. URL encoding đúng **không thay cho** escaping regex, và escaping regex đúng **không thay cho** URL encoding.

## 11. Dùng PowerShell an toàn, đặc biệt trên Windows PowerShell 5.1

Trên một số phiên bản **Windows PowerShell 5.1**, `curl` có thể là alias của `Invoke-WebRequest`, không phải curl CLI. Dùng `curl.exe` khi bạn thực sự muốn cú pháp `--data-urlencode`, hoặc sử dụng API .NET/PowerShell trực tiếp với form encoding rõ ràng.

### Cách A — Dùng PowerShell `Invoke-RestMethod` cho GET

```powershell
$base = 'http://127.0.0.1:9090/api/v1/query'
$promql = 'demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}'

# EscapeDataString encodes the entire query as a URL parameter value.
$encoded = [System.Uri]::EscapeDataString($promql)
$uri = $base + '?query=' + $encoded

$response = Invoke-RestMethod -Method Get -Uri $uri
$response.data.result | ConvertTo-Json -Depth 8
```

`$promql` là chuỗi PromQL gốc; dấu nháy đơn của PowerShell giữ nguyên dấu kép bên trong. `EscapeDataString` biến ký tự Unicode và reserved characters trong **giá trị tham số** thành percent-encoding. **Không encode toàn URL** `$base + '?query='`, chỉ encode **giá trị `$promql`**.

### Cách B — Dùng PowerShell `Invoke-RestMethod` cho POST

```powershell
$uri = 'http://127.0.0.1:9090/api/v1/query'
$promql = 'demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}'
$encoded = [System.Uri]::EscapeDataString($promql)

$response = Invoke-RestMethod `
  -Method Post `
  -Uri $uri `
  -ContentType 'application/x-www-form-urlencoded; charset=UTF-8' `
  -Body ('query=' + $encoded)

$response.data.result | ConvertTo-Json -Depth 8
```

Trong PowerShell, dấu **backtick ở cuối dòng** là toán tử tiếp diễn dòng; nó khác với backslash `\` của shell Bash. Khi copy, không để ký tự whitespace sau backtick tiếp diễn. Đoạn trên gửi **form body** đã được encode một lần.

### Cách C — Dùng `curl.exe` đúng chương trình

```powershell
curl.exe --get --data-urlencode 'query=up{job="prometheus"}' 'http://127.0.0.1:9090/api/v1/query'
```

Với câu PromQL phức tạp và nhiều nháy kép trên Windows PowerShell 5.1, cách native argument passing có thể khác shell Bash. **Ưu tiên `Invoke-RestMethod` với `EscapeDataString` như trên**, hoặc đặt truy vấn trong file UTF-8 và dùng `curl.exe --data-urlencode 'query@query.promql'`. Đừng copy nguyên lệnh Bash `curl -G \` vào PowerShell.

### Một lưu ý về tiếng Việt và UTF-8

`[System.Uri]::EscapeDataString` tạo percent-encoding trên biểu diễn Unicode/UTF-8 của chuỗi. Nếu console hoặc file đầu vào bị mã hóa sai trước đó, việc encode không thể phục hồi chữ `đơn-hàng` đã biến thành mojibake. Kiểm tra nội dung `$promql` trước khi gửi, và lưu file UTF-8 nhất quán.

## 12. Lab tái lập: Prometheus và exporter có nhãn chứa nhiều ký tự đặc biệt

Để bài không phụ thuộc vào dữ liệu production, chúng ta dựng một **Prometheus** và một exporter Python tiêu chuẩn trong Docker Compose. Exporter tạo một Counter `demo_special_requests_total` có nhãn:

- `service="đơn-hàng"`: Unicode tiếng Việt.
- `route="/v1/orders?status=ok&zone=a+b"`: chứa `?`, `=`, `&` và `+`.
- `route="/v1/items#detail"`: chứa `#`.
- `route="/v1/percent%done"`: chứa `%`.
- `route="/v1/sản-phẩm?loại=áo&size=M+L"`: Unicode trộn với ký tự URL reserved.
- `method="GET"` hoặc `method="POST"`.

**Đây là các route giả lập cố ý chứa query strings và ký tự đặc biệt để kiểm tra HTTP encoding.** Trong ứng dụng thực, nên label theo **route template** (ví dụ `/v1/orders`) thay vì raw URL chứa query parameters, ID người dùng hoặc các trường có cardinality không kiểm soát. Bài học dùng chúng để phơi bày lỗi encoding, **không** khuyến nghị raw URLs làm metric labels trong production.

### Dữ liệu mô phỏng

| `method` | `route` | Counter tăng mỗi giây |
| --- | --- | ---: |
| GET | `/v1/orders?status=ok&zone=a+b` | 5 req/s |
| POST | `/v1/orders?status=ok&zone=a+b` | 3 req/s |
| GET | `/v1/items#detail` | 2 req/s |
| POST | `/v1/percent%done` | 1 req/s |
| GET | `/v1/sản-phẩm?loại=áo&size=M+L` | 4 req/s |

Tổng theo method: **GET ≈ 11 requests/giây**, **POST ≈ 4 requests/giây**. Riêng route `/v1/orders?status=ok&zone=a+b`: GET ≈ 5 req/s, POST ≈ 3 req/s.

Những con số là **tốc độ giả lập**, không phải dữ liệu traffic thật. Trong lab, Counter tăng theo thời gian thực đã trôi nên `rate` sau vài chu kỳ scrape có thể gần các giá trị trên; không đòi đúng tuyệt đối tại từng thời điểm do thời điểm scrape, reset, mất mẫu và phép extrapolation.

### 12.1. Tạo thư mục

Trên Linux/macOS có Docker Compose:

```bash
mkdir -p prometheus-http-encoding-lab/config
mkdir -p prometheus-http-encoding-lab/exporter
cd prometheus-http-encoding-lab
```

Các file người học tự tạo:

```text
prometheus-http-encoding-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

Trên PowerShell, có thể tạo cấu trúc tương đương; lệnh `mkdir -p` ở trên dành cho môi trường POSIX. Lab không cần một công cụ sinh dữ liệu hay agent ngoài nào khác.

### 12.2. Exporter Python chỉ dùng standard library

Tạo file `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

STARTED = monotonic()

# (HTTP method, deliberately unusual route label, requests per second)
ROWS = [
    ("GET", "/v1/orders?status=ok&zone=a+b", 5),
    ("POST", "/v1/orders?status=ok&zone=a+b", 3),
    ("GET", "/v1/items#detail", 2),
    ("POST", "/v1/percent%done", 1),
    ("GET", "/v1/sản-phẩm?loại=áo&size=M+L", 4),
]


def build_metrics():
    # Synthetic monotonic Counter values.
    elapsed = max(0, int(monotonic() - STARTED))
    result = [
        "# HELP demo_special_requests_total Synthetic HTTP requests.",
        "# TYPE demo_special_requests_total counter",
    ]

    for method, route, rate in ROWS:
        labels = (
            f'service="đơn-hàng",'
            f'method="{method}",'
            f'route="{route}"'
        )
        result.append(
            f"demo_special_requests_total{{{labels}}} {elapsed * rate}"
        )

    return ("\n".join(result) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        body = build_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Chương trình dùng một HTTP server lắng nghe port 8000 **bên trong Compose network**. Nó không mở xác thực/TLS, không có readiness endpoint/healthcheck production. Trên hệ thống thật, cần tuân thủ security policy và instrumentation standards của tổ chức.

`elapsed` làm các Counter tăng từ 0; khi process restart, Counter reset, và `rate` của Prometheus được thiết kế để nhận biết reset trên từng series. Số mẫu trong cửa sổ `[2m]` cần tối thiểu hai điểm để tính rate có nghĩa.

### 12.3. Prometheus configuration

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: api-lab
    metrics_path: /metrics
    scrape_interval: 10s
    static_configs:
      - targets: ["demo-exporter:8000"]
```

Prometheus tự gắn `job="api-lab"` và `instance="demo-exporter:8000"` lên các metrics xuất từ exporter. Các nhãn `route`, `method` và `service` đến từ nội dung exposition. Không có `metric_relabel_configs` nào trong lab, nên các chuỗi chứa ký tự đặc biệt không bị đổi nhãn hoặc lọc mất sau scrape.

### 12.4. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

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

Image tags ở đây là **ví dụ cố định cho lab**, không khẳng định chúng là bản phát hành mới nhất hoặc được bảo trì mãi mãi. Trước production cần kiểm tra release notes/registry, cập nhật security patches và pin digest nếu policy yêu cầu.

Port Prometheus bind loopback host; exporter không publish port ra host. `depends_on` giúp thứ tự khởi tạo containers nhưng **không chờ exporter sẵn sàng**, vì vậy lần scrape đầu có thể DOWN.

## 13. Khởi động lab và xác nhận metric thực có tồn tại

Ở thư mục `prometheus-http-encoding-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
```

Mở `http://127.0.0.1:9090` và kiểm tra **Status → Targets**: job `api-lab` nên trở thành **UP** sau khi exporter ready. Trong expression browser, thử:

```promql
up{job="api-lab"}
```

```promql
demo_special_requests_total{job="api-lab"}
```

```promql
count(demo_special_requests_total{job="api-lab"})
```

Kỳ vọng `up=1`, năm raw series cho Counter và `count=5`. Nếu không đạt, kiểm tra Docker Compose service, Python exporter log và scrape targets **trước khi sửa HTTP query encoding**.

### Truy vấn một route bằng expression browser

```promql
demo_special_requests_total{
  job="api-lab",
  route="/v1/orders?status=ok&zone=a+b"
}
```

Kỳ vọng **hai series** tương ứng `method="GET"` và `method="POST"`. Dấu `+` trong nhãn phải tồn tại nguyên vẹn. Hãy đối chiếu raw labels trong Prometheus UI; đây là tiêu chuẩn để kiểm tra HTTP API sau đó.

### Tại sao rate có thể chưa xuất hiện ngay?

`rate(...[2m])` cần đủ sample points để ước lượng tốc độ. Nếu vừa khởi động exporter và Prometheus mới scrape một lần:

```promql
rate(demo_special_requests_total{job="api-lab"}[2m])
```

có thể trả vector rỗng hoặc chưa đủ dữ liệu. Không nhầm với lỗi encoding; thử **raw Counter query** trước (nó chỉ cần một sample hiện hành), rồi mới kiểm tra rates sau vài lần scrape.

## 14. Thí nghiệm 1: GET giữ nguyên ký tự `&` và `+`

### 14.1. Truy vấn một route chứa cả hai ký tự

Chạy trong Bash:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng JSON `status="success"`, `data.resultType="vector"` và **hai phần tử** trong `data.result`, mỗi phần tử có nhãn `route="/v1/orders?status=ok&zone=a+b"`.

### 14.2. Tổng hợp theo method

Sau khi `rate` đã có đủ samples:

```bash
curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng kết quả có hai labelsets `method="GET"` và `method="POST"`, values lần lượt gần **5** và **3**. Những kết quả đó phụ thuộc dataset mô phỏng và thời điểm scrape; đừng xem chúng là API tự sinh ra từ chuỗi query.

### 14.3. Vì sao cách nối chuỗi thủ công có thể sai?

**Không khuyến nghị**:

```bash
curl 'http://127.0.0.1:9090/api/v1/query?query=demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}'
```

Nhiều HTTP clients coi `&zone=a+b"}` là **một tham số URL khác**, không phải một phần của `query`; kết quả có thể 400 parse error hoặc một truy vấn khác với intent. Một số curl versions còn từ chối ký tự ngoặc thô trong URL. Dùng `--data-urlencode` thay vì sửa URL bằng tay.

## 15. Thí nghiệm 2: POST cho cùng câu query

Chạy:

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng **hai raw series giống GET** khi gửi tại thời điểm gần nhau. Vì Counter tăng liên tục, raw sample values trong hai responses có thể thay đổi giữa hai lần gọi, và `value[0]` timestamp có thể khác; điều cần so sánh là:

1. Cùng `status="success"`.
2. Cùng `resultType="vector"`.
3. Cùng **bộ labels và số phần tử**.
4. Values có cùng **ý nghĩa**, không nhất thiết bằng nhau chính xác đến từng chữ số khi truy vấn vào hai thời điểm khác.

### Nếu muốn kiểm tra giá trị hoàn toàn giống nhau

Đối với hai API calls, gửi **cùng tham số `time`** nằm trong khoảng TSDB đã có dữ liệu. Ví dụ trên lab đang chạy, chọn một Unix timestamp đã qua rồi truyền vào cả GET và POST. Đây là cách kiểm thử transport equivalence có kiểm soát, thay vì so hai Counters tại các thời điểm hiện tại khác nhau.

### Chọn GET hay POST?

| Tình huống | Ưu tiên | Lý do |
| --- | --- | --- |
| Query ngắn, thử trực tiếp bằng terminal | GET | Dễ nhìn, dễ cache/trace trong môi trường phù hợp |
| Query dài, có nhiều label matchers | POST form-encoded | Tránh giới hạn độ dài URL ở nhiều proxy/gateway |
| Có nhu cầu không lộ câu query trong URL access logs | POST, kèm bảo vệ body logs | Query không nằm trong URL, **nhưng body vẫn có thể bị log** |
| Debug bằng curl, GET/POST cùng test case | Cả hai | So semantics và phát hiện encode sai |
| API client có thư viện form encoder | POST khi phù hợp | Giảm thao tác nối URL bằng tay |

**POST không phải “an toàn hơn” một cách tự động.** Cả GET và POST đều cần HTTPS trong mạng không tin cậy, authentication/authorization, timeout và giới hạn query cost. POST body cũng có thể bị proxy/HTTP client log lại. Nội dung PromQL có thể làm lộ tên dịch vụ, labels, tổ chức hoặc cấu trúc hạ tầng.

## 16. Thí nghiệm 3: dấu `#`, `%` và Unicode tiếng Việt

### 16.1. Route có dấu `#`

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route="/v1/items#detail"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng **một series** có `method="GET"` và `route="/v1/items#detail"`. Nếu tự nối `#` vào URL, client có thể coi phần sau là fragment **không truyền đến Prometheus**.

### 16.2. Route có dấu `%`

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route="/v1/percent%done"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng **một series** với `method="POST"`. Ký tự `%` trong route thực phải được URL-encode thành dữ liệu an toàn; không gửi một chuỗi `%do` thô rồi mong client/server hiểu như một dấu phần trăm literal.

### 16.3. Route và service có Unicode

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",service="đơn-hàng",route="/v1/sản-phẩm?loại=áo&size=M+L"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng **một series GET**. Curl sẽ encode các byte UTF-8 trong URL/form parameter. Nếu response không có dữ liệu, chạy raw query trong Prometheus UI và so **chính xác từng ký tự Unicode**: dấu gạch nối, dấu thanh, chữ `đ` và giá trị `M+L`.

### 16.4. Regex với dấu hỏi và cộng literal

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{job="api-lab",route=~"/v1/orders[?]status=ok&zone=a[+]b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng **hai series** cùng route orders. `[?]`/`[+]` ở đây là cú pháp regex literal, còn `--data-urlencode` tiếp tục xử lý HTTP transport. Nếu dùng regex `/v1/orders?status=...` mà không escape, `?` trở thành **lượng từ regex**, không còn nghĩa dấu hỏi literal.

## 17. Thí nghiệm 4: GET và POST `query_range` với PromQL phức tạp

Ở một instant query, response chứa một sample đánh giá tại một thời điểm cho mỗi series. `query_range` cho phép xem giá trị ở nhiều bước thời gian. Nó đặc biệt hữu ích cho biểu đồ Grafana, batch exports và so sánh trước/sau deploy.

### 17.1. GET trong 5 phút gần nhất

Sau khi lab chạy đủ vài lần scrape:

```bash
END=$(date -u +%s)
START=$((END - 300))

curl -fsSG \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Kỳ vọng JSON `resultType="matrix"`, hai metric labelsets theo `method` (GET/POST), và một danh sách `values` gồm các cặp `[timestamp,value]` cho từng series. Dữ liệu có thể thiếu ở những bước đầu do lab chưa đủ raw samples cho `rate[2m]`.

### 17.2. POST có cùng tham số

```bash
END=$(date -u +%s)
START=$((END - 300))

curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (method) (rate(demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**Để kiểm thử tương đương tuyệt đối**, giữ nguyên `START` và `END` giữa hai lời gọi (không tính lại bằng `date` mỗi lần), đồng thời đảm bảo dữ liệu tại khoảng đó không bị thay đổi bởi remote ingestion hay replay. GET/POST chỉ khác transport, không khác cách diễn giải expression.

### 17.3. Bước thời gian không phải cửa sổ `rate`

`step=30s` nghĩa là đánh giá expression sau mỗi 30 giây, còn `[2m]` nghĩa là mỗi lần đánh giá cần **2 phút Counter samples** để tính tốc độ. Nếu đổi step xuống 1 giây, bạn có thể nhận 301 mốc trong 5 phút mà dữ liệu nguồn vẫn scrape 10 giây một lần. Tăng mật độ điểm đánh giá không tự tạo ra quan sát thực mới; nó tăng tải query và độ dài response.

### 17.4. So sánh kết quả GET và POST mà không lệ thuộc thứ tự

Prometheus không cam kết mọi client sẽ giữ một thứ tự cố định cho các series trong `data.result` theo yêu cầu đối chiếu của ứng dụng. Khi so kết quả hai request, nên so theo **bộ nhãn metric** và các cặp timestamp/value, không chỉ `result[0]`. Nếu các values khác ít do thời điểm query khác, hãy cố định start/end/time trước khi kết luận có vấn đề.

## 18. Đọc JSON response: success, vector, matrix và sample values

API Prometheus thông thường trả JSON với cấu trúc:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Ở response success, `data.result` có thể rỗng mà **không có lỗi cú pháp**. Nó chỉ có nghĩa không có phần tử đáp ứng expression tại thời điểm truy vấn.

### 18.1. Instant vector với metric và sample

Ví dụ **rút gọn để giải thích cấu trúc** (timestamp và giá trị chỉ minh họa, không phải output live của lab):

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "demo_special_requests_total",
          "job": "api-lab",
          "instance": "demo-exporter:8000",
          "service": "đơn-hàng",
          "method": "GET",
          "route": "/v1/orders?status=ok&zone=a+b"
        },
        "value": [1735689600, "125"]
      }
    ]
  }
}
```

Trong response thực của lab, query raw route orders sẽ có **hai phần tử** (GET và POST), còn ví dụ trên chỉ hiển thị một phần tử cho gọn:

- `metric`: bộ nhãn của phần tử, có thể có `__name__` đối với raw metric selector.
- `value[0]`: Unix timestamp tính bằng giây, có thể là số thực.
- `value[1]`: giá trị sample **biểu diễn dưới dạng chuỗi JSON**, ví dụ `"125"`.
- `route` trong JSON vẫn chứa literal `?`, `&`, `+` — các ký tự `%HH` của URL đã được HTTP layer giải mã **trước khi PromQL tìm nhãn**.

**Đừng** xem `"125"` là text tùy ý; Prometheus biểu diễn float sample value thành chuỗi trong JSON để hỗ trợ các giá trị float đặc biệt. Client cần parse numeric theo ngữ nghĩa dữ liệu, có xử lý `NaN`/`Inf` khi gặp.

### 18.2. Matrix từ `query_range`

Response rút gọn:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "method": "GET"
        },
        "values": [
          [1735689600, "5"],
          [1735689630, "5"],
          [1735689660, "5"]
        ]
      }
    ]
  }
}
```

Ở đây `values` (số nhiều) là nhiều điểm theo thời gian cho **một series**. Các mốc chỉ là minh họa. Với lab, khi `sum by(method)`, metric output không còn `__name__` do phép số học/aggregation; điều này bình thường.

### 18.3. Native histogram samples

Khi query trả **native histogram samples**, cấu trúc JSON sample có thể dùng trường histogram riêng thay vì cặp `value` float. Đừng viết parser production giả định mọi kết quả của `/api/v1/query` đều chỉ có `value[1]` dạng float, đặc biệt khi module cũng thực hành native histogram và PromQL distribution queries.

### 18.4. `warnings` và `infos`

Prometheus API có thể đưa ra các trường bổ sung như `warnings` hoặc `infos`, đặc biệt khi query chạy thành công nhưng có vấn đề về kiểu sample, hỗn hợp histogram, semantics hoặc dữ liệu bị bỏ qua.

**`status="success"` không bảo đảm mọi metric mong muốn đã được trả đầy đủ.** Nếu response có `warnings`/`infos`, cần xem nội dung và kiểm tra input series trước khi sử dụng kết quả cho tự động hóa.

## 19. Phân biệt HTTP error, PromQL error và “No data”

### 19.1. Bốn trường hợp quan trọng

| Trường hợp | HTTP status thường thấy | JSON body | Cách diễn giải |
| --- | --- | --- | --- |
| Query hợp lệ, có kết quả | `200` | `status=success`, `result` có phần tử | Thành công |
| Query hợp lệ, không có series | `200` | `status=success`, `result=[]` | Không có dữ liệu/matching hiện tại |
| Thiếu tham số, query syntax sai | `400` hoặc lỗi 4xx tùy loại | `status=error`, `errorType`/`error` | Lỗi request/PromQL; cần sửa câu gọi |
| Expression không thực thi được | Thường `422` | `status=error`, có message | Query evaluation error |
| Query timeout/aborted | Thường `503` | `status=error` hoặc gateway error | Quá tải/timeout/bị hủy |

**HTTP 414** (URI too long), **413** (payload too large), **429** (rate limited), **502/504** (gateway errors) có thể đến từ reverse proxy hoặc API gateway, **không phải mọi mã này đều do Prometheus tự trả**. Đọc headers và logs để xác định lớp gây lỗi.

### 19.2. Đọc error response đầy đủ

Ví dụ lỗi minh họa:

```json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "invalid parameter \"query\": parse error at char ..."
}
```

**Đây không phải văn bản lỗi bất biến giữa các phiên bản**. Parser và HTTP stack có thể đưa thông báo khác; quan trọng là phân biệt HTTP status, `status` JSON và `errorType/error`.

### 19.3. Dùng curl hiển thị HTTP code để debug

Khi đang thử một query có thể lỗi, bỏ `-f` để vẫn xem body:

```bash
curl -sS -iG \
  --data-urlencode 'query=up{' \
  'http://127.0.0.1:9090/api/v1/query'
```

`-i` in response headers, bao gồm HTTP status line. Với query `up{` thiếu ngoặc đóng, bạn sẽ thấy lỗi parse hoặc 4xx tương ứng. Trên một proxy, HTTP response có thể là HTML error page thay vì JSON; không giả định body luôn parse được khi lỗi.

Một lựa chọn thuận tiện khi viết script:

```bash
curl -sSG \
  --data-urlencode 'query=up{job="api-lab"}' \
  --write-out '\nHTTP_STATUS=%{http_code}\n' \
  'http://127.0.0.1:9090/api/v1/query'
```

Lúc này stdout gồm **JSON kèm một dòng HTTP_STATUS** do curl tự thêm; nếu định parse JSON bằng `jq`, hãy **không** đưa dòng HTTP_STATUS vào cùng JSON stream. Đối với script production, lấy status/body ở hai kênh riêng hoặc dùng HTTP client trả metadata có cấu trúc.

### 19.4. “Không có kết quả” không luôn là lỗi encode

Sau khi `status=success` nhưng `result=[]`, cần phân biệt:

1. Metric không có ở target/exporter.
2. Target DOWN hoặc bị gỡ khỏi discovery.
3. Label value khác một ký tự, ví dụ `a+b` bị gửi thành `a b`.
4. Query tại thời điểm quá khứ không có samples.
5. `rate[W]` chưa đủ samples.
6. Biểu thức số học/so sánh không có matching labelsets.
7. Relabeling làm metric/label bị drop hoặc rewrite.
8. Bộ lọc regex không khớp toàn bộ giá trị label như dự kiến.

**Quy trình:** trước hết query raw metric không có label filters, sau đó thêm từng matcher, rồi thêm rate/aggregation. Nếu raw metric ở Prometheus UI có dữ liệu nhưng API query có matcher đặc biệt trả rỗng, kiểm tra **HTTP/form encoding và PromQL escaping**.

## 20. Kiểm tra truy vấn được truyền đúng mà không lộ dữ liệu nhạy cảm

### 20.1. Đối chiếu cùng PromQL từ ba đường

Đối với một query phức tạp:

```promql
demo_special_requests_total{
  job="api-lab",
  route="/v1/orders?status=ok&zone=a+b"
}
```

thực hiện:

1. Chạy trong Prometheus expression browser để có baseline.
2. Gửi bằng `curl -G --data-urlencode`.
3. Gửi bằng POST `--data-urlencode`.

Nếu (1) thành công mà (2)/(3) không khớp, vấn đề có thể ở **transport encoding hoặc shell quoting**. Nếu cả ba đều rỗng, cần xem raw labels/metric existence và evaluation time, không đổ lỗi cho HTTP request.

### 20.2. Đừng double-encode

Giả sử giá trị label thật chứa `+`. Bạn muốn HTTP layer nhận:

```text
route="/v1/orders?status=ok&zone=a+b"
```

Khi dùng `--data-urlencode`, truyền **PromQL literal** vào curl. Nếu tự thay `+` trong PromQL thành `%2B` rồi tiếp tục `--data-urlencode`, curl có thể encode dấu `%` thành `%25` và server nhận literal `%2B` **bên trong query**, khiến PromQL tìm label sai.

### 20.3. Khi cần xem request line thật

`curl -v` hoặc các chế độ trace có thể giúp thấy URL và headers. Nhưng thông tin ở đó có thể chứa:

- Access tokens trong `Authorization`.
- Internal service names, paths, label values.
- Query chứa dữ liệu nhạy cảm.
- Thông tin gateway hoặc reverse proxy.

Chỉ bật verbose ở môi trường lab/có phân quyền, **không đăng logs lên issue public**, và che secrets nếu phải chia sẻ kết quả debug.

### 20.4. POST body cũng có thể được log

Một số proxy/API gateways ghi cả request body để debug; vì vậy chuyển GET sang POST **không tự tạo bảo mật**. Cần HTTPS, policy rõ ràng cho access logs, authentication, role-based access và tránh đưa dữ liệu cá nhân vào metric labels/queries.

## 21. Tạo HTTP client bằng Python: để thư viện encode thay vì nối URL

Trong một chương trình tự động hóa, không nên lặp lại string concatenation kiểu `base + "?query=" + promql`. Hãy chuyển PromQL thành **một phần tử trong map các tham số**, rồi để HTTP library thực hiện encoding.

### Cách A — Python `requests` với GET

Ví dụ cần thư viện thứ ba `requests` trong môi trường học viên:

```python
import requests

url = "http://127.0.0.1:9090/api/v1/query"
promql = (
    'demo_special_requests_total{'
    'job="api-lab",'
    'service="đơn-hàng",'
    'route="/v1/orders?status=ok&zone=a+b"'
    '}'
)

response = requests.get(
    url,
    params={"query": promql},
    timeout=(3.0, 15.0),  # connect timeout, read timeout
)
response.raise_for_status()
body = response.json()

if body.get("status") != "success":
    raise RuntimeError(body.get("error", "Prometheus query failed"))

print("type:", body["data"]["resultType"])
for item in body["data"]["result"]:
    print(item["metric"], item.get("value"))
```

`params={"query": promql}` là điểm mấu chốt: `requests` sẽ encode toàn bộ giá trị PromQL, kể cả `&`, `+`, Unicode và dấu nháy. `timeout=(3,15)` chỉ là giới hạn **phía client**, không tự sửa các giới hạn xử lý của Prometheus.

### Cách B — Python `requests` với POST form body

```python
import requests

url = "http://127.0.0.1:9090/api/v1/query"
promql = (
    'demo_special_requests_total{'
    'job="api-lab",'
    'route="/v1/orders?status=ok&zone=a+b"'
    '}'
)

response = requests.post(
    url,
    data={"query": promql},  # form-encoded, NOT JSON
    timeout=(3.0, 15.0),
)
response.raise_for_status()
result = response.json()
print(result["data"]["resultType"])
print(result["data"]["result"])
```

Với `data=dict`, `requests` gửi body `application/x-www-form-urlencoded` theo cách thông thường. Nếu thay thành `json={"query":promql}`, request không còn đúng hợp đồng của Prometheus query endpoint đang học.

### Cách C — Python standard library với POST

Khi không muốn thêm dependency:

```python
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

promql = (
    'demo_special_requests_total{'
    'job="api-lab",'
    'route="/v1/orders?status=ok&zone=a+b"'
    '}'
)

payload = urlencode({"query": promql}).encode("utf-8")
request = Request(
    "http://127.0.0.1:9090/api/v1/query",
    data=payload,
    headers={"Content-Type": "application/x-www-form-urlencoded"},
    method="POST",
)

with urlopen(request, timeout=15) as response:
    body = json.load(response)

if body["status"] != "success":
    raise RuntimeError(body.get("error", "unexpected Prometheus error"))

print(body["data"]["result"])
```

`urllib.parse.urlencode` chuẩn hóa các form fields; nó **biến dấu `+` literal thành `%2B`**, không ghi thô. Phần `.encode("utf-8")` chuyển text form-encoded thành bytes của HTTP body. Với input text Unicode gốc, cách này tránh tự thay từng ký tự bằng các chuỗi `%HH` thủ công.

### Query range với một client map tham số

```python
from time import time
import requests

end = int(time())
start = end - 300

params = {
    "query": (
        'sum by (method) (rate('
        'demo_special_requests_total{'
        'job="api-lab",route="/v1/orders?status=ok&zone=a+b"'
        '}[2m]))'
    ),
    "start": start,
    "end": end,
    "step": "30s",
}

response = requests.post(
    "http://127.0.0.1:9090/api/v1/query_range",
    data=params,
    timeout=(3.0, 15.0),
)
response.raise_for_status()
data = response.json()
assert data["status"] == "success"
assert data["data"]["resultType"] == "matrix"
```

Mỗi tham số được encode riêng. **Không** ghép `"&start="` hay `"&step="` vào nội dung `query`; `start`, `end` và `step` là các **HTTP parameters khác**, không phải một phần của ngôn ngữ PromQL.

## 22. Java và Spring Boot: dùng form encoder chuẩn để gửi POST

Với ứng dụng JVM tích hợp Prometheus/Grafana, một cách đơn giản là sử dụng `java.net.http.HttpClient` (Java 11+, ví dụ dưới phù hợp Java 17). Điểm quan trọng là **`URLEncoder` cho giá trị form**, không phải tự percent-encode từng dấu.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PrometheusApiFormPost {
    public static void main(String[] args) throws Exception {
        String promql =
            "demo_special_requests_total{" +
            "job=\"api-lab\"," +
            "route=\"/v1/orders?status=ok&zone=a+b\"" +
            "}";

        String form = "query=" +
            URLEncoder.encode(promql, StandardCharsets.UTF_8);

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:9090/api/v1/query"))
            .timeout(Duration.ofSeconds(15))
            .header("Content-Type",
                "application/x-www-form-urlencoded; charset=UTF-8")
            .POST(HttpRequest.BodyPublishers.ofString(form))
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("HTTP: " + response.statusCode());
        System.out.println(response.body());
    }
}
```

Trong ví dụ:

- `\"` trong Java source thể hiện dấu kép thực trong **chuỗi PromQL**.
- `URLEncoder.encode` mã hóa toàn bộ **giá trị tham số query** theo `application/x-www-form-urlencoded`; dấu cộng literal trở thành `%2B`.
- `HttpRequest.BodyPublishers.ofString(form)` gửi chuỗi form đã encode; không gửi JSON.
- `request.timeout` và `client.connectTimeout` giới hạn thời gian chờ, nhưng không thay `timeout` API của Prometheus hay giới hạn xử lý phía server.

### Trong Spring Boot dùng `WebClient`

Khi hệ thống đã sử dụng Spring WebFlux và muốn gửi form qua `WebClient`, cấu trúc nên là:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;

String promql =
    "demo_special_requests_total{" +
    "job=\"api-lab\"," +
    "route=\"/v1/orders?status=ok&zone=a+b\"" +
    "}";

WebClient webClient = WebClient.create(
    "http://127.0.0.1:9090"
);

String json = webClient.post()
    .uri("/api/v1/query")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData("query", promql))
    .retrieve()
    .bodyToMono(String.class)
    .block();
```

Đây là đoạn **minh họa tích hợp**, cần Spring WebFlux đúng phiên bản trong môi trường học viên. Khi chạy production, tránh `.block()` trên event-loop của ứng dụng reactive, cấu hình timeouts/retry có kiểm soát, xử lý HTTP errors và JSON `status` đúng cách. `BodyInserters.fromFormData` để framework mã hóa giá trị PromQL đúng cách; **không tự `URLEncoder.encode` trước rồi đưa chuỗi đã encode vào form inserter**, vì dễ double-encode.

### Vì sao không dùng `URI.create(base + "?query=" + promql)`?

Cách nối URL thô trong Java có thể gây `IllegalArgumentException` với dấu cách/ngoặc/Unicode và làm mất nghĩa của `&`/`+`. Dù Java API có thể parse một số ký tự, nó không tự biết ranh giới nội dung PromQL với tham số HTTP. Cần builder hoặc encoder cho **từng parameter value**.

## 23. Giới hạn tài nguyên, độ dài query và các rủi ro production

### POST không giúp bỏ qua giới hạn truy vấn

Chuyển GET sang POST có thể tránh URL bị từ chối do quá dài, nhưng **không** bỏ qua:

- Thời gian xử lý tối đa của Prometheus.
- Giới hạn số samples được tải/đánh giá.
- Query concurrency limits.
- Các giới hạn request body từ reverse proxy/API gateway.
- Retention và lượng dữ liệu TSDB thực có.
- Cardinality và chi phí aggregation/vector matching/regex.
- Quyền truy cập và các quy tắc audit của tổ chức.

Một query `{__name__=~".+"}` trên môi trường có hàng triệu series vẫn có thể rất tốn tài nguyên dù gửi qua POST đúng định dạng.

### Nguyên tắc khi xây HTTP API client cho Grafana/automation

| Nguyên tắc | Lý do |
| --- | --- |
| Cấu hình timeout ở client và server | Tránh script bị treo vô hạn; biết lúc nào query không đáp ứng SLO |
| Giới hạn time range và số steps | Tránh hàng trăm nghìn điểm do `step` quá nhỏ |
| Áp dụng query cost/rate limits | Tránh người dùng hoặc pipeline gây quá tải TSDB |
| Dùng HTTPS/TLS và auth phù hợp | HTTP qua mạng không tin cậy có thể lộ labels/query |
| Không log secrets và raw request bodies | Query/headers có thể chứa thông tin hạ tầng hoặc token |
| Kiểm tra `status` JSON và `warnings` | HTTP 200 không đồng nghĩa dữ liệu đầy đủ, không có cảnh báo |
| Không tự nối query từ input tùy ý | Tránh PromQL injection và truy vấn quá rộng do một matcher được ghép sai |
| Không dùng high-cardinality labels | Raw path/user ID khiến storage và queries tăng mạnh |
| Cẩn trọng với retries | Retry query nặng hoặc lỗi hệ thống có thể làm quá tải thêm |
| Phân biệt no-data/timeout/bad-data | Giữ đúng trạng thái của monitoring pipeline |

### Input từ người dùng và “PromQL injection”

Nếu một ứng dụng chấp nhận trực tiếp một chuỗi `route` từ người dùng rồi nối:

```text
demo_special_requests_total{route="<user-input>"}
```

một giá trị chứa dấu kép hoặc cú pháp matcher có thể **làm đổi cấu trúc PromQL** nếu bạn không escape đúng theo PromQL string literal. URL-encoding **không** thay thế việc xây AST/escaping đúng của **ngôn ngữ PromQL**. Đối với API cho nhiều người dùng:

1. Xem input nào được phép đi vào metric name, label name và label value; chúng có quy tắc khác nhau.
2. Escape PromQL string literal hoặc sử dụng builder có kiểm chứng trước khi HTTP encode.
3. Giới hạn tenant, metric selectors, range, regex và chi phí truy vấn theo quyền của caller.
4. Không coi `application/x-www-form-urlencoded` tự ngăn được mọi truy vấn độc hại — nó chỉ bảo đảm **transport encoding**.

### Credentials và headers

Trong lab chỉ dùng `http://127.0.0.1` không có auth. Khi sử dụng gateway có Basic/OAuth/Bearer hoặc mTLS, **không nhúng credentials trong URL hay bài học**, và không để shell history/CI log chứa token. Tránh bỏ TLS verification bằng các tùy chọn như `curl -k` chỉ để vượt lỗi chứng chỉ. Cần trust store, CA, mTLS và credential policy đúng.

### Chỉ đổi GET thành POST khi phù hợp

Proxy/cache có thể xử lý GET và POST khác nhau; một số firewall chỉ cho phép GET với API read-only. Hãy kiểm tra:

- Endpoint `/api/v1/query`/`query_range` của Prometheus thực hỗ trợ POST.
- Reverse proxy không chặn POST hoặc strip body.
- `Content-Type` vẫn là form URL-encoded.
- Response status/body giống semantics GET.
- Logging, caching, authentication không tạo rủi ro mới.

Với backend PromQL tương thích như hệ thống remote query, không tự suy rằng nó hỗ trợ mọi phương thức/flag theo cùng cách với Prometheus upstream; cần đọc API contract tương ứng.

## 24. Runbook: GET/POST báo lỗi, “No data” hoặc kết quả khác nhau

### Bảng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hành động đầu tiên |
| --- | --- | --- |
| `curl: (3) URL rejected` hoặc bad range | Tự nối URL có `{ }`, `[ ]`, dấu cách/quote | Dùng `curl -G --data-urlencode` |
| GET bị lỗi thiếu `query` | Gọi `curl -X GET --data-urlencode` nhưng quên `-G`, gửi body thay query-string | Dùng `-G` để chuyển form parameters thành URL |
| POST báo thiếu `query` | Body JSON sai hợp đồng, hoặc proxy làm mất body | Đổi sang `--data-urlencode 'query=...'` với form content type |
| HTTP 400 với parse error sau `&` | Dấu `&` chưa encode, query bị cắt thành tham số khác | Không nối query-string thô; encode toàn giá trị |
| Query success nhưng route `a+b` trả rỗng | Dấu `+` bị decode thành space `a b` | Kiểm tra `%2B` trong encoded value; dùng `--data-urlencode` |
| Query chứa `#` bị lỗi hoặc thiếu cuối chuỗi | URL fragment bị loại ở client | Encode `#` thành dữ liệu tham số, không ghép raw URL |
| Route có `%` trả lỗi | Percent-escape sequence sai hoặc double-encode | Encode đúng một lần với form/URL library |
| Unicode label không matching | File/terminal không phải UTF-8, ký tự `đ/á` khác | So raw label value trong Prometheus UI |
| Regex matcher không khớp | `?`/`+` mang nghĩa lượng từ regex | Dùng `[?]`/`[+]` hoặc regex escaping đúng |
| Shell báo syntax error/unexpected token | Quote không khớp, `&` bị shell hiểu | Dùng nháy đơn POSIX hoặc file `query.promql` |
| PowerShell nói không có `--data-urlencode` | `curl` trỏ alias `Invoke-WebRequest` | Dùng `curl.exe` hoặc `Invoke-RestMethod` |
| GET trả JSON, POST trả 4xx/415 | Proxy chặn POST, body/Content-Type sai | Kiểm tra route/gateway, form header, request body |
| GET báo URI too long | Query-string vượt giới hạn gateway | Chuyển sang POST form body, giảm độ dài query |
| POST trả 413 Payload Too Large | Body vượt giới hạn gateway/server | Giảm query, cấu hình limit có kiểm soát |
| API trả 422/execution error | Expression quá nặng, vector matching không duy nhất hoặc lỗi thực thi khác | Đọc `errorType/error`, chia query thành phần nhỏ |
| API trả 503 hoặc gateway 504 | Timeout, max-samples, quá tải | Giảm time range/step/cardinality, kiểm tra server |
| Query_range không có dữ liệu đầu kỳ | Chưa scrape đủ mẫu cho `rate` hoặc start trước retention | Kiểm tra raw Counter, timestamps, window |
| GET và POST có cùng labels nhưng values khác | Evaluation time khác; Counter vẫn tăng | Gửi cùng `time` hoặc cùng `start/end` |
| `data.result=[]` với HTTP 200 | Selector không matching hoặc nguồn mất | So raw metrics, labels, `up` và query time |
| Script parse JSON thất bại | Cộng thêm dòng HTTP_STATUS, proxy trả HTML, hoặc body lỗi | Tách metadata và body, kiểm tra `Content-Type` |
| Query thành công nhưng warnings | Type/schema mismatch, histogram hoặc dữ liệu có vấn đề | Đọc `warnings/infos` và kiểm tra nguồn |
| Client có 401/403 | Auth/token/role qua proxy | Kiểm tra quyền/API gateway, không bỏ bảo mật |
| 404 với `/api/v1/query` | Base path/gateway prefix sai hoặc route không được forward | Kiểm tra public URL chính xác của Prometheus |
| Dashboard No data nhưng API success | Grafana filter/step/time range khác hoặc query result rỗng | So exact query/time/labels ở hai phía |
| POST đúng nhưng không thấy body trong access log | Logging policy không thu request body | Đừng kết luận body rỗng, xem server response |

### Bước 1 — Kiểm tra điểm đến HTTP

Trong lab:

```bash
curl -sS -i 'http://127.0.0.1:9090/-/ready'
curl -sS -iG \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

`/-/ready` giúp kiểm tra readiness của chính Prometheus, còn `up{job="prometheus"}` kiểm tra metric self-scrape. Nếu server không reachable hoặc proxy trả 404, xử lý network/base path trước khi debug PromQL.

### Bước 2 — Loại trừ lỗi PromQL

Chạy query thẳng trong **Prometheus expression browser**. Nếu ở đó cũng parse error, vấn đề nằm ở cú pháp PromQL, không phải HTTP encoding. Nếu browser thành công, lưu **chính xác câu query** rồi dùng `--data-urlencode`.

### Bước 3 — Kiểm tra shell/URL encoding

Trong Bash, dùng:

```bash
curl -sS -iG \
  --data-urlencode 'query=demo_special_requests_total{route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Nếu query chứa dấu nháy đơn literal và bạn không biết cách quote POSIX, đưa nội dung vào file UTF-8 rồi dùng `query@query.promql`. Tránh ghép URL thủ công hoặc copy text đã percent-encode từ trình duyệt vào encoder lần nữa.

### Bước 4 — Phân biệt transport và dữ liệu không tồn tại

Chạy:

```promql
up{job="api-lab"}
```

```promql
demo_special_requests_total{job="api-lab"}
```

```promql
demo_special_requests_total{
  job="api-lab",
  route="/v1/orders?status=ok&zone=a+b"
}
```

Nếu raw metric có nhưng matcher chính xác không có kết quả, so label value, UTF-8, ký tự URL reserved và case sensitivity. Nếu raw metric cũng mất, kiểm tra exporter/scrape/metric relabeling, không tiếp tục thử random percent escapes.

### Bước 5 — Kiểm tra loại kết quả và HTTP status

Đọc các trường:

```text
HTTP response status
Content-Type
JSON status
JSON data.resultType
JSON data.result
JSON errorType/error
JSON warnings/infos
```

Không báo “API trả về lỗi” chỉ vì `result=[]` trong một response `status="success"`. Ngược lại, không bỏ qua `warnings` chỉ vì HTTP status 200.

### Bước 6 — Kiểm tra timestamp và query range

Nếu instant query ở thời gian quá khứ trả rỗng, bỏ `time` và thử thời điểm hiện tại. Nếu query_range đầu kỳ có ít điểm, kiểm tra `start/end/step`, dữ liệu retention và cửa sổ `rate`. Một `step=15s` không có nghĩa exporter đã scrape đúng 15 giây.

### Bước 7 — Kiểm tra GET/POST equivalence

Gửi **cùng PromQL, cùng timestamp** bằng hai phương thức. Nếu một bên không matching, so cách tạo tham số:

- GET phải đưa `query` vào URL query-string (ví dụ `-G --data-urlencode`).
- POST phải gửi form body `query=...`, content type form.
- Không có double-encoding.
- Không có proxy rewrite hoặc path prefix khác.

### Bước 8 — Kiểm tra hiệu năng và quyền

Nếu query bị timeout, hạn chế range/step, chọn metric selectors cụ thể, tránh regex trên mọi metric names và aggregation quá rộng. Nếu 401/403, xử lý auth một cách hợp lệ, không tắt TLS hoặc ghi token vào log.

### Bước 9 — Lưu regression test cho ký tự đặc biệt

Một bộ kiểm thử cho API client nên bao gồm ít nhất:

```text
route chứa dấu &
route chứa dấu + literal
route chứa dấu #
route chứa dấu %
route chứa dấu ? và =
label value chứa UTF-8 như "đơn-hàng"
PromQL nhiều dòng
regex chứa [?] và [+]
GET instant / POST instant
GET range / POST range
success result=[] vs status=error
```

Đây là các ca cố định có thể được chạy lại trong CI của API client sau khi đổi HTTP library hoặc reverse proxy. Chúng không yêu cầu thay đổi cấu hình TSDB đang vận hành.

## 25. Thiết kế một phép so sánh GET/POST có thể lặp lại

Khi kiểm thử client, điều quan trọng là không so **hai timestamp khác nhau** của Counter đang tăng. Dưới đây là ví dụ dùng một thời điểm `T` cố định tại thời điểm script khởi chạy.

### Script Bash minh họa

```bash
T=$(date -u +%s)
Q='demo_special_requests_total{job="api-lab",route="/v1/orders?status=ok&zone=a+b"}'
BASE='http://127.0.0.1:9090/api/v1/query'

# GET: parameters are encoded into the URL.
GET_JSON=$(curl -fsSG \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T" \
  "$BASE")

# POST: parameters are encoded in the form body.
POST_JSON=$(curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T" \
  "$BASE")

printf '%s\n' "$GET_JSON"
printf '%s\n' "$POST_JSON"
```

Vì cả hai request dùng `T` cố định và `Q` giống nhau, chúng được đánh giá tại cùng thời điểm trong TSDB. `$Q` được giữ trong **dấu nháy kép** khi truyền cho curl, nên không bị tách thành nhiều arguments; curl mới là nơi encode nội dung `&` và `+`.

### Đối chiếu có cấu trúc bằng `jq` (nếu đã cài)

```bash
printf '%s\n' "$GET_JSON"  | jq -S '.data.result'
printf '%s\n' "$POST_JSON" | jq -S '.data.result'
```

`jq -S` giúp in JSON object keys theo thứ tự ổn định hơn, nhưng **không sắp xếp thứ tự của các series trong array**. Nếu query trả rất nhiều series, client test nên so bằng khóa labelset sau khi parse, hoặc sắp xếp các phần tử theo một khóa định danh phù hợp. Đối với lab đơn giản có hai series, có thể đối chiếu nhãn `method`, `route`, `job` và giá trị.

### Giới hạn của test

- Nếu time `T` được lấy trước khi exporter được scrape đủ, cả GET và POST có thể cùng trả `result=[]`. Transport equivalence PASS nhưng dữ liệu chưa có.
- Nếu đồng thời có remote write/replay hoặc xử lý sample bất thường, kết quả có thể đổi ngay cả khi `T` cố định.
- Nếu proxy cấu hình cache riêng cho GET và POST, bạn có thể thấy output khác do cache; cần kiểm tra gateway behavior.
- Script này không kiểm tra TLS, auth, multi-tenancy hoặc query cost trên production.

Do đó một bài test tốt phải kiểm tra **status success, loại kết quả, số phần tử, labelsets và sample values theo thời điểm**, không chỉ kiểm tra hai HTTP requests có trả 200 hay không.

## 26. Bài tập thực hành có đáp án

Các bài dùng **lab `api-lab`** và các tình huống giả lập đã nêu. Hãy phân biệt **nghĩa của câu PromQL**, **nội dung HTTP request** và **kết quả TSDB tại thời điểm truy vấn**.

### Bài 1 — Endpoint instant query

Muốn chạy `up{job="api-lab"}` tại thời điểm hiện tại, dùng endpoint nào?

**Đáp án:** `GET /api/v1/query` hoặc `POST /api/v1/query`. Bắt buộc có tham số tên `query`. Nếu bỏ `time`, server dùng thời điểm hiện tại.

### Bài 2 — Endpoint range query

Muốn biểu diễn request rate từ 10 phút trước đến hiện tại theo mỗi bước 15 giây, dùng endpoint và tham số nào?

**Đáp án:** `/api/v1/query_range` với `query`, `start`, `end`, `step=15s`. Cửa sổ `rate(...[1m])` nằm **trong PromQL**, không phải là `step` hoặc `end-start`.

### Bài 3 — GET với curl

Viết lệnh GET an toàn cho `up{job="api-lab"}` trên localhost.

**Đáp án:**

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="api-lab"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

`-G` chuyển parameters thành URL query-string, `--data-urlencode` mã hóa giá trị của `query`.

### Bài 4 — GET dùng `-X GET` nhưng không có `-G`

Một người chạy:

```bash
curl -X GET --data-urlencode 'query=up' \
  'http://127.0.0.1:9090/api/v1/query'
```

Điều gì có thể sai?

**Đáp án:** `-X GET` chỉ yêu cầu phương thức HTTP GET; nó **không có chức năng của `-G`** đưa form parameters vào URL. Tham số có thể nằm trong body GET mà endpoint không xử lý như mong đợi. Dùng `curl -G --data-urlencode` cho GET.

### Bài 5 — POST đúng định dạng

Viết POST gửi `up{job="api-lab"}` đến Prometheus.

**Đáp án:**

```bash
curl -fsS -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=up{job="api-lab"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Không dùng body JSON `{"query":"up"}` cho endpoint Prometheus query thông thường.

### Bài 6 — Dấu `&` trong label

Vì sao không nên nối literal `route="/v1/orders?status=ok&zone=a+b"` vào URL?

**Đáp án:** `&` có thể tách thành một HTTP parameter khác, làm `query` bị cắt. Hãy đưa toàn bộ PromQL chưa percent-encode vào `--data-urlencode 'query=...'`.

### Bài 7 — Dấu `+` biến thành dấu cách

Nếu label thực là `zone=a+b` nhưng HTTP form gửi thô `zone=a+b`, server có thể nhận gì?

**Đáp án:** `zone=a b` sau khi decode dấu `+` thành space, dẫn tới selector khác. Dấu cộng literal phải được encode thành `%2B` **ở tầng HTTP**.

### Bài 8 — Dấu `#`

Route thật là `/v1/items#detail`. Nếu nối dấu `#` thô vào URL, rủi ro gì?

**Đáp án:** dấu `#` mở URL fragment ở client, phần sau có thể không được gửi. Trong giá trị parameter, `#` cần được encode (thường `%23`) bởi HTTP encoder.

### Bài 9 — Dấu `%`

Route thật `/v1/percent%done`. Có nên tự viết `%25` trong PromQL trước rồi lại dùng `--data-urlencode` không?

**Đáp án:** không, trừ khi thật sự muốn tìm chuỗi label chứa `%25`. Phải viết literal `%` trong PromQL, rồi chỉ encode một lần ở HTTP transport. Tự viết `%25` trong PromQL sẽ làm thay đổi label value mà PromQL tìm.

### Bài 10 — Tiếng Việt

Exporter phát `service="đơn-hàng"`. Cách nào giữ nguyên giá trị khi GET request?

**Đáp án:** lưu câu PromQL UTF-8 có `service="đơn-hàng"`, truyền qua `--data-urlencode` hoặc một HTTP encoder chuẩn. Không cần viết từng byte percent-encoding thủ công; nhưng phải bảo đảm console/file có encoding đúng.

### Bài 11 — Dấu nháy kép bên trong label

Label value chứa literal `search?text="special"&source=a+b`. Lúc viết PromQL double-quoted string, phải làm gì?

**Đáp án:** dấu kép literal ở **bên trong** chuỗi PromQL phải được escape theo cú pháp chuỗi (ví dụ `\"`); sau đó **toàn bộ query** tiếp tục được HTTP encode. Không dùng `%22` như một phép thay thế cho escaping PromQL.

### Bài 12 — Regex `?` và `+`

Trong PromQL regex matcher, mẫu nào khớp literal `/v1/orders?status=ok&zone=a+b` mà không phải dùng nhiều backslashes?

**Đáp án:**

```promql
demo_special_requests_total{
  route=~"/v1/orders[?]status=ok&zone=a[+]b"
}
```

`[?]` và `[+]` là regex character classes khớp dấu hỏi/cộng literal. Vẫn cần HTTP encoding khi gửi API.

### Bài 13 — GET và POST khác kết quả values

Hai query `demo_special_requests_total` GET/POST trả cùng labels nhưng một value 100, một value 110. Có chắc transport sai?

**Đáp án:** không. Counter có thể tăng vì calls được gửi ở **hai thời điểm khác nhau**. Để kiểm tra equivalence, gửi cùng `time` hoặc cùng `start/end/step` trên dữ liệu đã ingest.

### Bài 14 — HTTP 200 nhưng vector rỗng

API trả:

```json
{
  "status": "success",
  "data": {"resultType": "vector", "result": []}
}
```

Có phải HTTP request lỗi?

**Đáp án:** không nhất thiết; request/PromQL có thể hợp lệ nhưng **không có series matching** tại thời điểm đó. Kiểm tra metric existence, labels, ký tự `+`/`&`, `up` và query time.

### Bài 15 — Error JSON khác No data

API trả `status="error"` kèm `errorType` và `error`. Nên xử lý như một empty success vector không?

**Đáp án:** không. Đây là lỗi tham số, parse/evaluation hoặc timeout. Client phải đọc HTTP status, error type/message, log có kiểm soát và sửa hoặc retry theo loại lỗi. Không biến sự cố thành “không có metric”.

### Bài 16 — `resultType="matrix"`

Khi nào response có `values` nhiều điểm cho mỗi metric?

**Đáp án:** thường ở `/api/v1/query_range`, với `resultType="matrix"`. `/api/v1/query` thường trả instant vector với `value` đơn, ngoại trừ một số loại kết quả PromQL khác như scalar.

### Bài 17 — Cửa sổ `rate` khác `step`

Query `rate(metric[2m])` được gọi bằng `query_range` với `step=10s`. Có phải rate đang tính trên 10 giây?

**Đáp án:** không. `[2m]` là cửa sổ rate; `step=10s` chỉ định **cứ 10 giây đánh giá lại** expression cho range output.

### Bài 18 — Số mốc đánh giá

`start` tới `end` cách 600 giây, `step=15s`. Nếu bao gồm cả hai mốc khớp, có bao nhiêu timestamps?

**Đáp án:** `600/15+1=41` timestamps cho mỗi output series. Một số series có thể thiếu samples ở vài mốc; số điểm thực phụ thuộc dữ liệu.

### Bài 19 — Python client

Trong `requests`, khác biệt giữa `params={"query":q}` và `data={"query":q}` là gì?

**Đáp án:** `params` đưa tham số vào **URL query-string**; `data` với dictionary đưa vào **form body** của POST. Cả hai đều để thư viện encode giá trị đúng cách. `json={"query":q}` lại tạo JSON body, không phải format POST query mà Prometheus API yêu cầu.

### Bài 20 — Windows PowerShell

Windows PowerShell 5.1 có alias `curl`. Nên làm gì khi muốn dùng cú pháp `--data-urlencode`?

**Đáp án:** gọi `curl.exe` rõ ràng, hoặc dùng `Invoke-RestMethod` và `[System.Uri]::EscapeDataString($promql)` cho URL/form field. Không dùng ký tự `\` để tiếp diễn dòng PowerShell như Bash; PowerShell có cách tiếp diễn riêng.

### Bài 21 — Java form encoding

Java `URLEncoder.encode` chuyển literal `+` trong PromQL thành gì trong form body?

**Đáp án:** thường là `%2B`. Dấu cách có thể thành `+`. Vì vậy không tự thay literal `+` thành `%2B` trước khi gọi `URLEncoder.encode`, kẻo bị double-encode.

### Bài 22 — POST có bỏ qua query timeout không?

Một GET query quá nặng bị timeout. Chuyển sang POST có bảo đảm thành công không?

**Đáp án:** không. POST giúp tránh URL length limits ở nhiều proxy, nhưng **không thay đổi độ phức tạp PromQL**, cardinality, max samples, query concurrency hoặc server timeouts.

### Bài 23 — GET request có 414

Gateway trả `414 URI Too Long` khi query có hàng trăm matchers. Cách xử lý hợp lý?

**Đáp án:** chuyển sang POST `application/x-www-form-urlencoded` nếu gateway cho phép, đồng thời **giảm độ dài/độ phức tạp query** khi có thể. Không khẳng định POST sẽ vượt mọi body-size/query-cost limits.

### Bài 24 — SLO query trả rỗng sau khi thêm label regex

Raw metric có series, nhưng selector `route=~"/v1/orders"` trả rỗng trong khi route thực là `/v1/orders?status=ok&zone=a+b`. Có phải lỗi GET encoding?

**Đáp án:** chưa chắc. Regex matchers Prometheus thường phải match **toàn bộ label value**; regex `"/v1/orders"` không match chuỗi có suffix. Dùng pattern đúng như `"/v1/orders[?].*"` rồi vẫn HTTP encode như thường.

### Bài 25 — Thiết kế kiểm thử regression

Nêu tối thiểu năm test cases giúp phát hiện lỗi khi đổi HTTP client.

**Đáp án gợi ý:** (1) dấu `&` trong route; (2) `+` literal; (3) `#`; (4) `%`; (5) Unicode `đơn-hàng`; (6) dấu kép PromQL escaped; (7) regex `[?]`/`[+]`; (8) GET vs POST cùng `time`; (9) `query_range` có `start/end/step`; (10) success-empty vs error JSON. Mỗi test cần đối chiếu **labelsets** và status/JSON structure, không chỉ HTTP status 200.

## 27. Checklist thực hành và triển khai

### A. Cú pháp truy vấn và ký tự đặc biệt

- [ ] Đã xác minh **PromQL gốc hợp lệ** trong Prometheus expression browser trước khi debug transport.
- [ ] Mọi label value chứa dấu kép bên trong được **escape theo PromQL string syntax**.
- [ ] Nếu sử dụng regex `=~`, `?` và `+` được hiểu/escape đúng nghĩa regex literal hay quantifier.
- [ ] Không tự đưa percent-encoding `%HH` **bên trong PromQL** rồi encode HTTP lần nữa.
- [ ] Không nối thủ công `?query=...` với raw PromQL chứa `&`, `+`, `%`, `#` hoặc Unicode.
- [ ] Có test selector với literal `zone=a+b` để phát hiện `+` bị biến thành space.
- [ ] Có test selector với literal `/v1/items#detail` để phát hiện fragment bị cắt.
- [ ] Có test route chứa `%` để phát hiện invalid percent escape hoặc double-encoding.
- [ ] Có test nhãn Unicode và file UTF-8, không nhầm dấu thanh/chữ `đ`.
- [ ] Biết Prometheus label matching **case-sensitive**; không tự lower-case label value khi encode.
- [ ] Biết `__name__` và nhãn ứng dụng khác nhau về semantics; không tự đổi tên metric khi gửi API.

### B. GET, POST và tham số HTTP

- [ ] Với GET `/api/v1/query`, dùng `curl -G --data-urlencode 'query=...'`.
- [ ] Không nhầm `-X GET` với `-G`; có method GET **không tự chuyển body thành URL parameters**.
- [ ] Với POST `/api/v1/query`, gửi `application/x-www-form-urlencoded` và form field `query`.
- [ ] Không dùng JSON body cho Prometheus query endpoint khi không có một gateway API hợp đồng riêng.
- [ ] Với `query_range`, truyền riêng `query`, `start`, `end`, `step`, không nhét vào cùng chuỗi PromQL.
- [ ] `start/end` là Unix seconds hoặc RFC3339 được chuyển timezone đúng; tránh `+07:00` bị giải mã sai do chưa URL-encode.
- [ ] `step` có giá trị dương và phù hợp length của range/retention/request volume.
- [ ] Cửa sổ `rate(metric[5m])` không nhầm với `step` hoặc time range của API.
- [ ] Query dài hoặc nhiều matchers được đưa vào POST khi cần tránh URL length limits, nhưng vẫn có query-cost limits.
- [ ] GET và POST được đối chiếu bằng cùng `time` hoặc cùng bộ `start/end/step`.
- [ ] Query nhiều dòng có thể được lưu UTF-8 và gửi qua curl `--data-urlencode 'query@file'`.
- [ ] Không gửi full URL vào `EscapeDataString`; chỉ encode từng **parameter value**.
- [ ] Không double-encode khi đã dùng HTTP client map form fields/URL params.
- [ ] Có HTTP client timeouts và lỗi mạng được bắt đúng cách.

### C. Shell, PowerShell và ngôn ngữ lập trình

- [ ] Lệnh Bash/zsh có dấu nháy đơn đúng để không shell-expand `$` hoặc tách arguments ở `&`/space.
- [ ] PowerShell 5.1 gọi `curl.exe` nếu muốn dùng cú pháp curl CLI, tránh nhầm với alias.
- [ ] Các lệnh PowerShell dùng `Invoke-RestMethod`/`EscapeDataString` với request form/URL được ghép đúng.
- [ ] Không copy ký tự `\` tiếp diễn dòng Bash trực tiếp sang PowerShell.
- [ ] Java/Spring Boot dùng form encoder chuẩn, ví dụ `URLEncoder` hoặc `BodyInserters.fromFormData`.
- [ ] Python dùng `requests.get(params=...)` hoặc `requests.post(data=...)`, không nối URL từ raw PromQL.
- [ ] Không xây PromQL từ input người dùng bằng string concatenation chưa escape.
- [ ] Code client có structured JSON parser và phân biệt `vector`/`matrix`/`scalar`/native histogram samples theo loại query.
- [ ] Có unit/integration tests với các giá trị label chứa reserved characters và Unicode.

### D. JSON response và chẩn đoán

- [ ] Kiểm tra cả **HTTP status** lẫn **JSON `status`**.
- [ ] Với `status="success"`, xem `data.resultType` và `data.result`.
- [ ] Với `status="error"`, đọc `errorType`/`error` và không biến thành “No data”.
- [ ] Không kết luận API lỗi chỉ vì `data.result=[]`; kiểm tra raw metric/label/time.
- [ ] Biết `value[0]` là timestamp và `value[1]` thường là chuỗi biểu diễn float sample.
- [ ] Với `query_range`, phân biệt `values` (nhiều samples) với `value` (instant sample).
- [ ] Không giả định mọi sample đều là float: native histogram samples có cấu trúc khác.
- [ ] Đã đọc `warnings`/`infos` khi API trả các trường này, ngay cả khi HTTP success.
- [ ] Khi so GET/POST, đối chiếu labelsets và timestamps, không dựa vào thứ tự array.
- [ ] Có quy trình phân biệt HTTP 400/422/503/414/413/429 và lỗi từ proxy/gateway.
- [ ] Khi PromQL trả rỗng, kiểm tra `up`, raw metric, labels, `rate` window và retention.

### E. Vận hành, bảo mật và hiệu năng

- [ ] Không để raw queries, tokens hoặc nội dung hạ tầng nhạy cảm xuất hiện trong URL/server access logs không kiểm soát.
- [ ] POST body cũng được coi là dữ liệu có thể bị log, không mặc định an toàn hơn GET về secrecy.
- [ ] Dùng HTTPS và cơ chế authentication/authorization phù hợp cho môi trường không phải lab.
- [ ] Không tắt TLS verification chỉ để giải quyết lỗi chứng chỉ.
- [ ] Có giới hạn range/step/query concurrency/max samples và chính sách rate limiting hợp lý.
- [ ] Không đưa raw URL, PII, user IDs, request IDs hoặc trace IDs thành metric labels cardinality cao.
- [ ] Khi query dùng regex, cân nhắc chi phí matchers rộng trên rất nhiều series.
- [ ] Không retry tự động các query đang gây quá tải mà không có backoff và giới hạn số lần.
- [ ] Đã kiểm tra proxy có hỗ trợ POST form và body-size limit phù hợp.
- [ ] Có runbook và regression tests cho GET/POST sau mỗi lần đổi client, gateway hoặc Prometheus version.

## 28. Thẻ ghi nhớ, nguồn tham khảo và kết luận

### Thẻ ghi nhớ GET/POST

**Instant query — GET (Bash):**

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Instant query — POST (Bash):**

```bash
curl -fsS \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=up{job="prometheus"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Instant query chứa ký tự đặc biệt — GET:**

```bash
curl -fsSG \
  --data-urlencode 'query=demo_special_requests_total{service="đơn-hàng",route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Instant query chứa ký tự đặc biệt — POST:**

```bash
curl -fsS -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=demo_special_requests_total{service="đơn-hàng",route="/v1/orders?status=ok&zone=a+b"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Range query — GET:**

```bash
END=$(date -u +%s)
START=$((END - 300))
curl -fsSG \
  --data-urlencode 'query=rate(demo_special_requests_total{job="api-lab"}[2m])' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**Range query — POST:**

```bash
END=$(date -u +%s)
START=$((END - 300))
curl -fsS -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=rate(demo_special_requests_total{job="api-lab"}[2m])' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

**Nguyên tắc một dòng:** *Tạo PromQL đúng trước; shell quote đúng; URL/form encode tham số đúng **một lần**; đọc JSON status/result đúng.*

### Tài liệu tham khảo chính thức

- **Prometheus HTTP API — expression queries, query_range, JSON response và error handling:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **PromQL basics — selectors, string literals, instant/range vectors:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **PromQL operators — vector matching và comparison:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL functions — rate và các hàm truy vấn:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus configuration — scrape, evaluation và giới hạn:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **curl — `--data-urlencode`, `--get`, `--data` và HTTP options:** https://curl.se/docs/manpage.html
- **Python `urllib.parse.urlencode`:** https://docs.python.org/3/library/urllib.parse.html
- **Python Requests quickstart — passing parameters, POST form data:** https://requests.readthedocs.io/en/latest/user/quickstart/
- **Java `URLEncoder`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html

Các ví dụ mô tả **Prometheus upstream HTTP API** và những công cụ client thông dụng; phiên bản thực tế của Prometheus, reverse proxy, API gateway hoặc backend tương thích có thể có giới hạn/kiểu dữ liệu hỗ trợ khác. Khi sử dụng trên hệ thống thật, đối chiếu tài liệu với **phiên bản đang chạy**, xác minh cấu hình security và kiểm tra phản hồi end-to-end.

**Kết luận:** Để gửi PromQL chứa ký tự đặc biệt qua **GET** hoặc **POST** đúng định dạng, cần tách biệt cú pháp PromQL với cú pháp HTTP. Với GET, sử dụng `curl -G --data-urlencode 'query=...'` để mã hóa một **URL query parameter**; với POST, sử dụng `application/x-www-form-urlencoded` và `--data-urlencode` để tạo **form body**, không tự thay bằng JSON. Dấu `&`, `+`, `#`, `%` và Unicode phải được bảo toàn đến khi PromQL được parser của Prometheus nhận; đồng thời dấu kép/backslash và regex metacharacters cần đúng cú pháp **PromQL** ngay từ trước khi encode. Khi kết hợp kiểm tra **JSON status, labels, timestamps, query range, sample availability** và bảo vệ giới hạn tài nguyên/credentials, bạn có thể xây API clients đáng tin cho query, recording/alerting workflows, TSDB và Grafana mà không lẫn lỗi vận chuyển tham số với sự cố quan sát dữ liệu.
