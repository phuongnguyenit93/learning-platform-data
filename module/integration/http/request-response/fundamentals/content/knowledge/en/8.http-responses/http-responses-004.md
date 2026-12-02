# Kết quả thành công ở cấp HTTP và kết quả nghiệp vụ trong dữ liệu

Khi nhận `HTTP/1.1 200 OK`, nhiều người vội kết luận “giao dịch đã thành công”. Kết luận đó chỉ đúng nếu **thành công ở cấp HTTP** cũng chính là **kết quả nghiệp vụ mà client đang hỏi tới**. Trên thực tế, một HTTP request có thể được server xử lý hoàn toàn hợp lệ trong khi dữ liệu trả về cho biết người dùng **không đủ điều kiện vay**, **không còn hàng**, **đơn hàng chưa được giao** hoặc **tác vụ chạy nền đã thất bại**.

Ví dụ một client hỏi hệ thống còn đủ hàng để bán hay không:

```http
GET /v1/inventory/availability?sku=KB-42&quantity=2 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "sku": "KB-42",
  "requestedQuantity": 2,
  "available": false,
  "availableQuantity": 0
}
```

**Không có mâu thuẫn:** request kiểm tra tồn kho được xử lý thành công nên server trả `200`. Câu trả lời nghiệp vụ hợp lệ là `available: false`. Nếu code phía client chỉ kiểm tra `status == 200` rồi bật nút “Đặt hàng thành công”, nó đã nhầm **thành công của việc hỏi** với **kết quả được hỏi**.

Bài thuộc chương **Phản hồi HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu là đọc đúng ngữ nghĩa request–response từ URL, method, status, headers và body, sau đó lựa chọn hành động phù hợp khi gặp cache, redirect, content negotiation, xử lý bất đồng bộ hoặc lỗi truyền tải.

## 1. Ba tầng kết quả cần phân biệt

Trong ứng dụng client–server, thường phải đặt ba câu hỏi khác nhau:

| Tầng quan sát | Câu hỏi | Tín hiệu điển hình |
|---|---|---|
| **Truyền tải/kết nối** | Client có trao đổi và nhận được một HTTP response hoàn chỉnh không? | DNS, TLS, timeout, ngoại lệ I/O, framing và tình trạng nhận body |
| **Ngữ nghĩa HTTP** | Request được đáp ứng với status code nào, theo method và quy tắc HTTP? | Mã `2xx`, `3xx`, `4xx`, `5xx`; headers như `Location`, `Retry-After` |
| **Nghiệp vụ/miền dữ liệu** | Kết quả cụ thể có ý nghĩa gì với người dùng hoặc quy trình? | `available=false`, `decision=DECLINED`, `jobState=FAILED` |

Ba tầng có liên quan nhưng không đồng nhất:

- Client **nhận được `409 Conflict`**: việc truyền nhận response đã diễn ra, nhưng request không được thực hiện theo ngữ nghĩa HTTP; có thể do xung đột trạng thái đơn hàng.
- Client **nhận được `200 OK` với `eligible: false`**: HTTP request thành công, phép đánh giá nghiệp vụ đã hoàn tất, kết quả đánh giá là “không đủ điều kiện”.
- Client **nhận được `202 Accepted`**: yêu cầu đã được tiếp nhận để xử lý, nhưng chưa thể suy ra tác vụ nghiệp vụ hoàn tất hay thành công.
- Client **timeout trước khi nhận response**: chưa có status code HTTP để kết luận; với thao tác ghi, cũng chưa biết chắc server đã thực hiện thay đổi hay chưa.
- Client **nhận `200` rồi mất kết nối giữa body**: mã HTTP đã được gửi, nhưng nội dung trả về có thể thiếu; chưa thể tin rằng đã đọc được kết quả nghiệp vụ đầy đủ.

Có thể hình dung cách client đánh giá thông điệp:

```mermaid
flowchart TD
    A["Gửi HTTP request"] --> B{"Nhận đủ response?"}
    B -- "Không" --> X["Lỗi truyền tải; kết quả có thể chưa rõ"]
    B -- "Có" --> C["Đọc status code và headers"]
    C --> D{"Mã 2xx?"}
    D -- "Không" --> E["Xử lý 3xx, 4xx, 5xx theo ngữ nghĩa HTTP"]
    D -- "Có" --> F{"Có body được mong đợi?"}
    F -- "Không" --> G["Xử lý 204 hoặc quy tắc method/status"]
    F -- "Có" --> H["Xác thực Content-Type và phân tích body"]
    H --> I["Đọc trạng thái/kết quả nghiệp vụ theo API contract"]
```

Sơ đồ mang tính khái quát: phản hồi `304 Not Modified` có thể giúp dùng lại dữ liệu đã cache dù không thuộc `2xx`; `101 Switching Protocols` lại chuyển sang giao thức khác. Điều quan trọng là **đọc status trước, sau đó áp dụng contract của endpoint để hiểu dữ liệu**.

## 2. “HTTP thành công” thực sự có nghĩa gì?

Theo ngữ nghĩa HTTP, nhóm `2xx` biểu thị request đã được **nhận, hiểu và xử lý thành công theo ý nghĩa của mã cụ thể**. Định nghĩa này không hứa rằng mọi mục tiêu ngoài đời của người dùng đã đạt được.

| Status | Thành công ở cấp HTTP | Điều chưa được tự động bảo đảm |
|---|---|---|
| `200 OK` | Request đã thành công theo method; với `GET` thường là trả representation | Dữ liệu có `approved=true`, còn hàng hoặc tác vụ nền thành công |
| `201 Created` | Request đã tạo một hay nhiều tài nguyên | Tài nguyên vừa tạo đã qua mọi trạng thái nghiệp vụ về sau |
| `202 Accepted` | Request đã được chấp nhận để xử lý | Công việc đã hoàn tất, chắc chắn sẽ hoàn tất hoặc chắc chắn thành công |
| `204 No Content` | Request thành công và không có response content | Client sẽ tìm thấy JSON hay thuộc tính `success` trong body |
| `206 Partial Content` | Server đã đáp ứng request lấy phần nội dung theo range hợp lệ | Đã tải xong toàn bộ file hoặc đã có toàn bộ kết quả |

### 2.1. Phải đọc status cùng với request method

Ý nghĩa của `200` đối với `GET /v1/checks/42` có thể là “lấy được kết quả kiểm tra”. Với `POST /v1/checks`, `200` có thể là “đã thực hiện phép kiểm tra và gửi kết quả”. Còn `201` sau `POST /v1/orders` thường chỉ ra **tài nguyên đơn hàng đã được tạo**; đơn có thể vẫn ở trạng thái `PENDING_PAYMENT`.

Một `DELETE` được thực hiện thành công có thể trả `204` và không kèm JSON. Client không được cố phân tích body rỗng rồi coi lỗi parse là dấu hiệu server từ chối thao tác.

Các mã `3xx`, `4xx`, `5xx` là **phản hồi cuối cùng** của request hiện tại nhưng không thuộc nhóm HTTP success `2xx`. Chẳng hạn, `302` có thể dẫn đến một request khác; `304` nói representation trong cache còn dùng được; `409` thường thể hiện xung đột trạng thái; `503` có thể gợi ý thử lại sau. Không chuyển tất cả thành một giá trị boolean `success` chung.

### 2.2. HTTP success không đồng nghĩa mọi bước hệ thống phía sau đều xong

Một API có thể chỉ chịu trách nhiệm **nhận lệnh, tạo tài nguyên, cung cấp trạng thái hoặc thực hiện phép đánh giá**. Vì thế phải hỏi: endpoint hứa điều gì?

- `POST /v1/reports` trả `202`: hệ thống đã đưa yêu cầu tạo báo cáo vào quy trình xử lý. Tệp báo cáo chưa chắc tồn tại.
- `POST /v1/orders` trả `201` và `orderState: "NEW"`: đơn hàng đã được tạo. Chưa thể kết luận đã thanh toán hay vận chuyển.
- `GET /v1/jobs/abc` trả `200` và `state: "FAILED"`: API đọc trạng thái job hoạt động bình thường; bản thân job đã thất bại trước đó.

Đây là lý do cùng một hệ thống cần ít nhất **status HTTP** và **trường trạng thái miền nghiệp vụ**.

## 3. Kết quả nghiệp vụ được biểu diễn trong dữ liệu

Một API nên mô tả rõ **tên trường, kiểu dữ liệu và tập giá trị có thể có**. Ví dụ contract cho một phép đánh giá điều kiện:

```json
{
  "assessmentId": "asmt-482",
  "decision": "INELIGIBLE",
  "reasons": [
    {"code": "MINIMUM_AGE_NOT_MET", "message": "Chưa đạt điều kiện độ tuổi"}
  ],
  "evaluatedAt": "2026-11-29T09:00:00Z"
}
```

Khi request `GET /v1/assessments/asmt-482` trả `200 OK`, client đã **lấy thành công kết quả đánh giá**. Quyết định `INELIGIBLE` là một giá trị nghiệp vụ có nghĩa, không phải lỗi mạng hay lỗi HTTP.

### 3.1. Phân biệt kết quả đánh giá và việc thực thi hành động

So sánh hai endpoint giả định:

| Request | Ý định của client | Kết quả minh họa | Cách hiểu |
|---|---|---|---|
| `GET /v1/eligibility?product=P1` | Hỏi có đủ điều kiện hay không | `200` + `{"eligible":false}` | Hỏi thành công; câu trả lời là “không” |
| `POST /v1/eligibility-checks` | Tạo một bản ghi kiểm tra | `201` + `{"decision":"REJECTED"}` | Đã tạo bản ghi kết quả; quyết định là từ chối |
| `POST /v1/orders` | Yêu cầu tạo một đơn hàng | `409` + body lỗi khi tồn kho thay đổi | Không tạo được đơn theo yêu cầu do xung đột trạng thái |
| `GET /v1/jobs/7` | Đọc tiến trình xử lý | `200` + `{"state":"FAILED"}` | Đọc thành công bản ghi job đã thất bại |

Nếu hành động mà endpoint cam kết là **thực hiện đơn hàng**, khi đơn không thể được tạo vì xung đột tồn kho, `409 Conflict` có thể phản ánh chính xác hơn `200 {"success":false}`. Nhưng khi hành động là **tính toán khả năng đáp ứng**, một kết quả `false` hợp lệ có thể đi với `200`.

**Chọn mã dựa vào ngữ nghĩa endpoint và hợp đồng API**, không dựa vào cảm giác “người dùng vui/buồn” trước kết quả.

### 3.2. Đừng dùng một cờ `success` mơ hồ cho mọi thứ

Giả sử API trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Connection: close

{"success":false,"message":"Không đủ điều kiện"}
```

Cách trả này **có thể hợp lý** nếu `success` được định nghĩa rõ là “đạt điều kiện nghiệp vụ” và endpoint chuyên làm phép kiểm tra. Tuy nhiên, trong một endpoint ra lệnh thực thi, cùng cấu trúc có thể gây hiểu nhầm vì status HTTP báo thành công còn `success` báo thất bại mà không nêu rõ thất bại **của thao tác nào**.

Ưu tiên tên trường cụ thể:

```json
{
  "evaluationCompleted": true,
  "eligible": false,
  "reasonCode": "INSUFFICIENT_BALANCE"
}
```

Với quy trình nhiều bước, dùng trạng thái rõ nghĩa như `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED` hoặc `CANCELLED` thay vì một boolean không giải thích trạng thái trung gian.

Một API vẫn có thể dùng `success` nếu contract đã quy định nhất quán. Client phải theo đúng contract đó, đồng thời **không xem trường trong body là bản thay thế status code HTTP**.

## 4. Bốn tình huống dễ nhầm trong thực tế

### Tình huống A — Kết quả “không” của một truy vấn thành công

Client hỏi “tài khoản này có đủ số dư để chuyển 300 đơn vị tiền tệ không?”:

```http
GET /v1/accounts/17/transfer-eligibility?amount=300 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Connection: close

{
  "accountId": 17,
  "requestedAmount": 300,
  "eligible": false,
  "reasonCode": "INSUFFICIENT_FUNDS"
}
```

Phép kiểm tra hoàn tất bình thường. Client nên hiển thị “Không đủ số dư”, không báo “Máy chủ lỗi”. Dù status là `200`, cũng **không được tiến hành chuyển tiền** vì `eligible=false`. Do số dư thay đổi, một lần kiểm tra thành công không đảm bảo số dư vẫn đủ khi người dùng thực sự yêu cầu chuyển; server phải kiểm tra lại điều kiện ở bước thực hiện.

### Tình huống B — Yêu cầu thực hiện giao dịch không thể áp dụng

Client ra lệnh chuyển tiền nhưng điều kiện thực hiện không thỏa:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/insufficient-funds",
  "title": "Transfer cannot be completed",
  "status": 422,
  "detail": "Số dư khả dụng không đủ để chuyển 300 đơn vị.",
  "code": "INSUFFICIENT_FUNDS"
}
```

Với hợp đồng của ví dụ này, server hiểu nội dung yêu cầu nhưng **không thể thực hiện chỉ dẫn nghiệp vụ**. `422` là một lựa chọn thích hợp. Nếu từ chối vì xung đột trạng thái tài nguyên được cập nhật đồng thời, `409 Conflict` có thể phù hợp hơn. Các API khác có thể chọn mã khác theo ngữ nghĩa cụ thể; quan trọng là **mã HTTP, cấu trúc body và contract phải nhất quán**.

Body trong ví dụ theo kiểu **Problem Details** (`application/problem+json`). Các trường `type`, `title`, `status`, `detail` giúp mô tả lỗi; `code` là trường mở rộng do API quy định để client phân nhánh máy móc. Đừng bắt client so khớp chuỗi tiếng Việt trong `detail` để xác định mã lỗi nghiệp vụ.

Phân biệt với trường hợp request JSON sai cú pháp có thể dùng `400 Bad Request`, dùng `Content-Type` không được hỗ trợ có thể dùng `415 Unsupported Media Type`, hoặc tài nguyên không tồn tại có thể dùng `404 Not Found`. Không phải mọi kết quả “không được” đều là `422`.

### Tình huống C — Tạo thành công tài nguyên chưa hoàn tất quy trình

```http
HTTP/1.1 201 Created
Location: /v1/orders/548
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "id": 548,
  "state": "PENDING_PAYMENT",
  "paymentReceived": false
}
```

Ý nghĩa chính xác:

1. `201 Created`: HTTP request **tạo đơn hàng** đã thành công; tài nguyên đơn hàng được tạo.
2. `Location`: URI nơi client có thể truy cập tài nguyên mới theo contract.
3. `state: "PENDING_PAYMENT"`: quy trình **thanh toán** chưa xong.

Client có thể thông báo “Đã tạo đơn hàng, đang chờ thanh toán”. Không nên hiển thị “Đã thanh toán thành công” chỉ vì HTTP trả `201`. Nếu một endpoint khác `POST /v1/orders/548/payments` thất bại, kết quả đó thuộc **request khác**, không thay đổi sự thật rằng tài nguyên đơn hàng đã được tạo ở request trước.

### Tình huống D — Nhận việc thành công nhưng tác vụ nền thất bại

Client yêu cầu xuất báo cáo dài, server tiếp nhận việc xử lý:

```http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job-91
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "jobId": "job-91",
  "state": "QUEUED",
  "statusUrl": "/v1/export-jobs/job-91"
}
```

Một lúc sau client truy vấn tiến trình:

```http
GET /v1/export-jobs/job-91 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "jobId": "job-91",
  "state": "FAILED",
  "errorCode": "DATA_SOURCE_UNAVAILABLE"
}
```

Đừng diễn giải nhầm `202` là “đã xuất xong” hoặc `200` lần hai là “báo cáo thành công”. `202` báo **đã chấp nhận công việc**; `200` của lần `GET` thứ hai báo **đã đọc được tài nguyên trạng thái job**; `state=FAILED` mới là kết quả cuối của **công việc tạo báo cáo**.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as HTTP API
    participant W as Background worker
    C->>A: POST /v1/export-jobs
    A-->>C: 202 Accepted + jobId
    A->>W: Giao công việc
    C->>A: GET /v1/export-jobs/job-91
    A-->>C: 200 OK + state=RUNNING
    W-->>A: Job thất bại
    C->>A: GET /v1/export-jobs/job-91
    A-->>C: 200 OK + state=FAILED
```

Hệ thống production có thể cung cấp webhook, sự kiện hoặc cơ chế thông báo thay cho polling. Nếu dùng polling, client cần tôn trọng hướng dẫn của API, có giới hạn số lần và thời gian chờ.

## 5. Chọn HTTP status khi kết quả nghiệp vụ không thuận lợi

Không tồn tại một quy tắc “cứ nghiệp vụ không thành công thì trả `400`” hoặc “cứ server xử lý được JSON thì trả `200`”. Hãy bắt đầu từ **mục đích và cam kết của request**.

| Trường hợp | Status có thể phù hợp | Vì sao |
|---|---|---|
| `GET` lấy kết quả đánh giá, quyết định `DENIED` là dữ liệu hợp lệ | `200 OK` | Truy vấn và tính toán dữ liệu thành công |
| Tạo bản ghi kiểm tra, nội dung bản ghi cho thấy không đủ điều kiện | `201 Created` | Tài nguyên kết quả kiểm tra được tạo |
| Gửi việc để xử lý sau | `202 Accepted` | Server tiếp nhận, kết quả tương lai chưa xác định |
| Cập nhật thành công mà không cần trả representation | `204 No Content` | Thành công và không có body |
| Payload sai cú pháp hoặc request không thể được xử lý vì lỗi cú pháp | `400 Bad Request` | Vấn đề thuộc request |
| Client chưa xác thực hợp lệ cho tài nguyên | `401 Unauthorized` | Cần thông tin xác thực thích hợp và challenge |
| Server hiểu nhưng không cho phép thực hiện | `403 Forbidden` | Từ chối quyền |
| Tài nguyên đích không tìm thấy | `404 Not Found` | Không có tài nguyên khả dụng theo URI/ngữ cảnh |
| Cập nhật xung đột với trạng thái hiện tại | `409 Conflict` | Ví dụ phiên bản dữ liệu đã thay đổi |
| Điều kiện `If-Match` không thỏa | `412 Precondition Failed` | Điều kiện HTTP của request không đúng |
| Content có cú pháp/kiểu hợp lệ nhưng chỉ dẫn không thể xử lý | `422 Unprocessable Content` | Ví dụ ràng buộc miền theo contract |
| Vượt giới hạn tần suất | `429 Too Many Requests` | Có thể kèm `Retry-After` |
| Server không thể hoàn thành vì lỗi nội bộ hoặc quá tải | `500`/`503` | Cần xử lý lỗi phía server và kế hoạch retry phù hợp |

Các lựa chọn trong bảng là **ví dụ thiết kế hợp lý**, không thể thay cho contract của API cụ thể. Một ràng buộc nghiệp vụ có thể được mô hình hóa như kết quả **đánh giá thành công** trong endpoint này, nhưng là **lệnh không thực hiện được** trong endpoint khác. Khi lập API contract cần nêu rõ ranh giới đó.

### 5.1. Tạo API mới: bảo vệ hai loại kết quả

Thiết kế nên nêu rõ:

1. **Endpoint có nhiệm vụ gì?** Trả lời câu hỏi, tạo tài nguyên, hay thực hiện hành động?
2. **Thành công ở cấp HTTP là gì?** Nếu hứa tạo tài nguyên thì `201` khi đã tạo; nếu chỉ nhận việc thì `202`; nếu trả dữ liệu thì thường `200`.
3. **Kết quả miền nghiệp vụ có những trạng thái nào?** Ví dụ `APPROVED`, `REJECTED`, `PENDING`, `FAILED`; điều kiện chuyển trạng thái và ý nghĩa từng trạng thái.
4. **Lỗi cần xử lý khác nhau ra sao?** HTTP code cho nhóm lỗi; body lỗi có mã máy đọc được, mô tả hữu ích và trường tương quan nếu cần.
5. **Client cần thực hiện hành động tiếp theo nào?** Theo `Location`, xác thực lại, kiểm tra trạng thái job, hoặc yêu cầu người dùng sửa đầu vào.

Không nên trả `200` cho mọi lỗi như thiếu xác thực, thiếu tài nguyên hoặc server không hoạt động chỉ để “client dễ xử lý”. Việc đó làm mất ý nghĩa HTTP, gây khó cho cache, proxy, giám sát, retry và công cụ HTTP chuẩn.

### 5.2. Đừng sao chép nguyên một kết quả nghiệp vụ vào status line

Status code HTTP có tập ý nghĩa được chuẩn hóa, không phải nơi đặt mã nội bộ như `PAYMENT_DECLINED` hoặc `OUT_OF_STOCK`. Reason phrase `OK`, `Bad Request` hay `Service Unavailable` ở HTTP/1.1 chỉ phục vụ người đọc và không phải kênh gửi mã lỗi nghiệp vụ.

Mã cụ thể của miền nên nằm trong representation:

```json
{
  "code": "ORDER_STOCK_CONFLICT",
  "message": "Tồn kho đã thay đổi, hãy kiểm tra lại giỏ hàng.",
  "itemId": "KB-42"
}
```

Response chứa dữ liệu này vẫn cần một HTTP status thích hợp, ví dụ `409 Conflict` cho tình huống cập nhật xung đột trạng thái. Không cần chế ra một HTTP status code không được client hiểu.

## 6. Cách client đọc hai tầng kết quả

### 6.1. Java 11+ với `HttpClient` và JSON

Ví dụ sau đọc tài nguyên kết quả đánh giá đã giới thiệu ở mục 3 và phân nhánh theo **HTTP status** trước khi đọc **trường `decision`**. Phần parse JSON dùng thư viện Jackson (`com.fasterxml.jackson.databind.ObjectMapper`; dự án cần thêm dependency Jackson Databind).

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Locale;

public class EligibilityClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/assessments/asmt-482"))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        int httpStatus = response.statusCode();
        if (httpStatus < 200 || httpStatus >= 300) {
            System.out.println("HTTP request không thành công: " + httpStatus);
            // Có thể đọc body lỗi theo Content-Type và schema của API.
            return;
        }

        if (httpStatus == 202) {
            System.out.println("Đã tiếp nhận; cần lấy trạng thái xử lý sau.");
            return;
        }
        if (httpStatus == 204) {
            System.out.println("Thành công, không có nội dung.");
            return;
        }
        if (httpStatus != 200) {
            System.out.println("2xx khác, xử lý theo contract: " + httpStatus);
            return;
        }

        String mediaType = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);
        if (!"application/json".equals(mediaType)) {
            throw new IllegalStateException("Content-Type không phải JSON");
        }

        ObjectMapper mapper = new ObjectMapper();
        JsonNode root = mapper.readTree(response.body());
        if (root == null || !root.isObject()) {
            throw new IllegalStateException("Response JSON không phải object");
        }
        JsonNode decision = root.get("decision");
        if (decision == null || !decision.isTextual()) {
            throw new IllegalStateException("Thiếu decision hợp lệ");
        }

        switch (decision.asText()) {
            case "ELIGIBLE":
                System.out.println("Phép đánh giá thành công: đủ điều kiện.");
                break;
            case "INELIGIBLE":
                System.out.println("Phép đánh giá thành công: không đủ điều kiện.");
                break;
            default:
                throw new IllegalStateException(
                        "Giá trị decision chưa được hỗ trợ: " + decision.asText());
        }
    }
}
```

Đoạn mã cho thấy ba việc độc lập: (1) request có status HTTP nào, (2) representation có đúng định dạng và schema không, (3) quyết định nghiệp vụ là gì. Đặc biệt `200` + `INELIGIBLE` **không đi vào nhánh lỗi HTTP**. Trong production cần bổ sung timeout, xử lý `IOException`/`InterruptedException`, mã lỗi cụ thể, xác thực và giới hạn kích thước response.

Java `HttpClient.send()` thông thường **không ném ngoại lệ chỉ vì server trả `404` hoặc `500`**; cần xem `response.statusCode()`. Ngược lại, lỗi DNS, TLS hoặc mất kết nối có thể gây ngoại lệ mà không có HTTP response để đọc. Đây là hai nhánh xử lý khác nhau.

### 6.2. JavaScript `fetch`: hai chữ “ok” khác nhau

```javascript
const response = await fetch("/v1/inventory/availability?sku=KB-42&quantity=2");

if (!response.ok) {
  // response.ok chỉ cho biết status nằm trong khoảng 200..299.
  throw new Error("HTTP status " + response.status);
}

const contentType = response.headers.get("content-type") ?? "";
if (!contentType.includes("application/json")) {
  throw new Error("Response không phải JSON theo contract");
}

const data = await response.json();
if (typeof data.available !== "boolean") {
  throw new Error("Response thiếu trường available");
}

if (data.available) {
  console.log("Có thể tiếp tục bước đặt hàng.");
} else {
  console.log("Hiện không đủ hàng.");
}
```

Trong `fetch`, `response.ok` có nghĩa **HTTP status thuộc nhóm `2xx`**. Nó không có quan hệ trực tiếp với trường `available`, `approved` hay `success` trong JSON. Ngoài ra, `fetch` thường không tự reject Promise chỉ vì nhận `404` hoặc `500`; nhưng có thể reject do lỗi mạng. Lệnh `response.json()` cũng có thể thất bại nếu response không phải JSON hợp lệ hoặc không có body.

Đoạn minh họa giả định endpoint luôn trả `200` kèm JSON khi đánh giá tồn kho thành công; với API khác cần xử lý riêng `202`, `204` hoặc các mã `2xx` khác.

## 7. Cache, redirect, content negotiation tác động thế nào?

Phân biệt kết quả HTTP và dữ liệu nghiệp vụ còn giúp hiểu hành vi của hạ tầng HTTP.

### 7.1. Cache có thể lưu kết quả “không đủ điều kiện”

Một response `200` chứa `available: false` **không phải lỗi HTTP**. Nếu đáp ứng điều kiện cache, nó có thể được lưu và dùng lại. Với dữ liệu tồn kho, giá, quyền truy cập hoặc kết quả cá nhân hóa, API cần thiết kế `Cache-Control`, `Vary`, validator (`ETag`) và cache key phù hợp để không phát lại dữ liệu cũ hoặc dữ liệu của người khác.

`Cache-Control: no-store` là chỉ dẫn không lưu response theo quy tắc cache HTTP. `private` giới hạn nơi lưu trong shared cache nhưng không tự đồng nghĩa với “không bao giờ lưu”. Ví dụ kiểm tra số dư ở trên dùng `no-store` vì kết quả nhạy cảm và nhanh thay đổi; đây là quyết định thiết kế cho tình huống minh họa.

Nếu một cache xác thực representation bằng `If-None-Match` và nhận `304 Not Modified`, phản hồi `304` **không có body mới**; client có thể sử dụng nội dung đã cache theo quy tắc. Không nên nhầm `304` với kết quả “nghiệp vụ thất bại” chỉ vì nó không nằm trong `2xx`.

### 7.2. Redirect chỉ điều khiển nơi gửi request tiếp theo

`302 Found` hoặc `307 Temporary Redirect` có thể thông báo một URI khác trong `Location`. Đây là **kết quả HTTP của request hiện tại**, không phải khẳng định giao dịch nghiệp vụ thành công. Nếu client tự theo redirect, nó có thể nhìn thấy `200` từ request tiếp theo; phải xác định `200` thuộc request nào.

Với request có tác dụng phụ, khác biệt giữa `303` và `307`/`308` có ảnh hưởng đến method được dùng khi theo redirect. Không phát lại `POST` bất cẩn hoặc chuyển tiếp thông tin xác thực sang đích ngoài ý muốn.

### 7.3. Content negotiation quyết định cách đọc dữ liệu

Client có thể gửi `Accept: application/json` và server đáp với `Content-Type: application/json`. Nhưng một phản hồi lỗi có thể dùng `application/problem+json`; một proxy có thể trả trang lỗi HTML; hoặc server có thể trả `406 Not Acceptable` khi không thể đáp ứng điều kiện thương lượng.

Client phải kiểm tra `Content-Type` và status trước khi parse body. **HTTP `200` với nội dung sai schema** là sự cố giao tiếp/contract từ góc nhìn ứng dụng, dù mã status là `200`. Cũng không nên suy luận “nghiệp vụ thành công” chỉ vì đã parse JSON hợp lệ.

## 8. Lỗi truyền tải, retry và rủi ro thực hiện lặp

Khi client gửi `POST /v1/orders` rồi bị timeout, có ít nhất hai khả năng:

1. Server chưa nhận/xử lý request: đơn hàng chưa được tạo.
2. Server đã tạo đơn hàng nhưng response bị mất: client không biết kết quả và có thể gửi lại nhầm.

Đây là **kết quả chưa xác định của thao tác** chứ không phải một status code HTTP. Tự hiển thị “thất bại” và bấm retry lập tức có thể tạo hai đơn hàng.

Nếu API có hỗ trợ, client nên sử dụng **idempotency key** cho các thao tác có tác dụng phụ, hoặc tra cứu trạng thái bằng một định danh giao dịch ổn định trước khi retry. Xem xét semantics của method, chính sách retry, giới hạn số lần, backoff và `Retry-After` nếu có.

Ngược lại, với `200` + `{"state":"FAILED"}` từ một truy vấn đọc trạng thái job, retry **GET để đọc lại** có thể hợp lý nếu contract cho phép, nhưng không tự làm job đã thất bại chạy lại. Phải có lệnh tạo lại job hoặc retry công việc được API hỗ trợ.

## 9. Những trường hợp nâng cao dễ đánh đồng

### 9.1. Một response chứa kết quả của nhiều phần việc

Một request batch có thể hoàn tất ở cấp HTTP nhưng mỗi item có kết quả khác nhau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Connection: close

{
  "results": [
    {"itemId": "A", "outcome": "UPDATED"},
    {"itemId": "B", "outcome": "REJECTED", "code": "LOCKED"}
  ]
}
```

Trong ví dụ trên, API được thiết kế để **trả một báo cáo kết quả batch**; client phải đọc từng phần tử. Không được suy luận mọi mục `UPDATED` chỉ từ `200`. Một số giao thức mở rộng như WebDAV có `207 Multi-Status` để biểu diễn nhiều trạng thái trong một phản hồi, nhưng không nên tự ý dùng nó cho mọi API JSON nếu contract không quy định.

### 9.2. GraphQL và các API có nhiều loại lỗi trong dữ liệu

Trong một số tình huống, GraphQL có thể trả HTTP `200` kèm đối tượng `errors`, thậm chí cùng với `data` để diễn tả kết quả từng phần. Khi đó phải đọc **contract của giao thức/endpoint** chứ không dựa độc lập vào `response.ok`. Không nên áp dụng bừa quy ước của GraphQL cho một REST API khác.

### 9.3. Dữ liệu bị thiếu hoặc không thể giải mã

HTTP status `200` không bảo đảm body hợp lệ theo schema, đủ byte hay nhất quán. Ví dụ client chờ `decision` nhưng nhận `{}`: HTTP báo thành công, song ứng dụng **chưa có dữ liệu cần thiết để xác định kết quả nghiệp vụ**. Ghi nhận đây là lỗi contract/giải mã, không tự mặc định `decision=APPROVED`.

Nếu kết nối bị cắt sau headers, có thể đã biết status HTTP nhưng chưa đọc được body hoàn chỉnh. Phải tách **đã nhận status** khỏi **đã có dữ liệu đáng tin cậy**.

## 10. Quy trình đọc response để tránh nhầm kết quả

Khi triển khai hoặc debug một API, dùng thứ tự sau:

1. **Xác nhận đã nhận HTTP response hay đang gặp lỗi kết nối.** Không gán mã `500`/`504` nếu client chỉ có timeout ngoại lệ.
2. **Nhìn request gốc.** URL, method, headers, body, mục đích endpoint và contract quyết định “thành công” mang nghĩa gì.
3. **Đọc status code thật.** Chú ý `201` tạo tài nguyên, `202` chấp nhận xử lý, `204` không có body, `3xx` là kết quả request hiện tại.
4. **Đọc headers điều khiển.** `Location`, `Content-Type`, `Cache-Control`, `ETag`, `Retry-After`, `WWW-Authenticate`, v.v. theo nhu cầu.
5. **Đọc và xác thực body khi được phép/cần thiết.** Kiểm tra format, trường bắt buộc, enum, version và khả năng dữ liệu chưa đầy đủ.
6. **Diễn giải kết quả nghiệp vụ theo contract.** `eligible=false`, `state=PENDING`, `decision=DECLINED` không tự động tương đương lỗi HTTP.
7. **Chọn hành động dựa trên cả hai tầng.** Hiển thị thông điệp phù hợp, chờ job, cho người dùng chỉnh đầu vào, chuyển hướng, hoặc retry có kiểm soát.

### Tự kiểm tra

| Response quan sát được | HTTP xử lý thế nào? | Kết quả nghiệp vụ có thể kết luận? |
|---|---|---|
| `200` + `{"available":false}` từ endpoint kiểm tra tồn kho | Truy vấn thành công | Hiện không đủ hàng theo dữ liệu trả về |
| `201` + `{"orderState":"PENDING_PAYMENT"}` | Tạo đơn hàng thành công | Đơn chưa thanh toán |
| `202` + `{"state":"QUEUED"}` | Server chấp nhận việc | Chưa biết kết quả công việc |
| `200` + `{"state":"FAILED"}` khi `GET` trạng thái job | Lấy trạng thái job thành công | Job đã thất bại |
| `422` + Problem Details `INSUFFICIENT_FUNDS` | Yêu cầu không được xử lý thành công theo contract | Không chuyển tiền được; đọc mã lỗi nghiệp vụ |
| `204` không có body | Request thành công, không có nội dung | Không parse JSON; diễn giải thao tác theo method |
| Timeout trước khi có response khi tạo đơn | Chưa có HTTP status xác nhận | Chưa rõ đơn đã được tạo hay chưa |

**Nguyên tắc cốt lõi:** một status `2xx` cho biết **request đã thành công theo ngữ nghĩa HTTP cụ thể**; body có thể kể một câu chuyện khác về **đối tượng, quyết định hoặc quy trình nghiệp vụ**. Cách xử lý đúng là đọc status, headers và body trong bối cảnh request và API contract, đồng thời phân biệt lỗi HTTP, kết quả nghiệp vụ không thuận lợi và lỗi truyền tải.
