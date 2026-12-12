# Phạm vi kiểm thử timeout, retry, cache và idempotency

Trong hợp đồng HTTP, phương thức, đường dẫn, header, mã trạng thái và nội dung phản hồi là những điều hai dịch vụ có thể thỏa thuận và xác minh. Nhưng khi hệ thống vận hành thực tế, một lời gọi còn có thể hết thời gian chờ (timeout), được gửi lại (retry), trả dữ liệu từ cache hoặc được thực hiện nhiều lần với cùng một yêu cầu nghiệp vụ (idempotency). Những hành vi này có thể gây lỗi tích hợp nghiêm trọng dù JSON của API không hề thay đổi.

Với hệ thống Java/Spring, Pact, Pact Broker và Spring Cloud Contract giúp kiểm tra **các cam kết có thể quan sát tại ranh giới HTTP**: chẳng hạn provider trả `429` kèm `Retry-After`, hỗ trợ `ETag` và `304`, hoặc chấp nhận header `Idempotency-Key`. Chúng không tự chứng minh mạng luôn phản hồi trong hạn mức thời gian, client đã retry theo nhịp đúng, cache phân tán luôn nhất quán hoặc một giao dịch chỉ được ghi nhận đúng một lần khi có nhiều request đồng thời.

Bài học này tập trung vào cách **vạch ranh giới kiểm thử**: nội dung nào nên đưa vào consumer/provider contract, nội dung nào phải kiểm tra bằng test logic phía client, integration test với trạng thái thật, kiểm thử lỗi mạng hoặc kiểm thử tải.

## 1. Phân biệt bốn hành vi và mức bảo đảm

Giả sử `checkout-service` gọi `payment-service` qua HTTP để tạo thanh toán. Client đặt thời gian chờ 2 giây, có thể gửi lại request khi gặp lỗi tạm thời và sử dụng một idempotency key để tránh tạo hai khoản thanh toán cho cùng thao tác. Một endpoint GET tra cứu thanh toán có thể dùng cache/conditional request để giảm tải.

| Chủ đề | Cam kết có thể thấy qua HTTP | Điều contract test không tự bảo đảm |
|---|---|---|
| **Timeout** | Mã lỗi `408`, `503`, `504` khi thực sự được trả về; nội dung lỗi theo thỏa thuận | Thời gian mạng, việc client thực sự dừng sau 2 giây, SLA độ trễ dưới tải |
| **Retry** | Mã `429`/`503`, `Retry-After`, response khi yêu cầu được gửi lại | Số lần gọi, khoảng cách backoff, jitter, ngừng retry đúng lúc, an toàn khi mất response |
| **Cache** | `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `304 Not Modified` | Cache hit ratio, hết hạn thực tế trên CDN, invalidation trên toàn hệ thống, tính nhất quán khi có race |
| **Idempotency** | Header `Idempotency-Key`, mã trạng thái, body và lỗi theo chính sách đã công bố | Không tạo bản ghi trùng dưới tải song song, tính nguyên tử trong database, xử lý sau crash giữa chừng |

Một contract test thành công trả lời câu hỏi “provider có đáp ứng **interaction đã công bố** không?”. Nó không trả lời đầy đủ câu hỏi “toàn bộ hệ thống có chịu được mọi sự cố thời gian và gửi lặp không?”. Hai câu hỏi cần những phương pháp kiểm thử khác nhau.

### Bốn lớp kiểm thử bổ sung

1. **Consumer contract test:** consumer gọi mock server/stub từ hợp đồng, xác minh request thực sự tạo ra và cách xử lý response đã mô tả.
2. **Provider verification:** provider thật được chạy trong môi trường kiểm thử, thiết lập provider state và kiểm tra response cho các interaction đã công bố.
3. **Client/integration resilience test:** dùng fake clock, fake HTTP server, fault injection hoặc dependency thật có kiểm soát để tạo timeout, connection reset, nhiều lần retry, cache hit/miss và request lặp.
4. **End-to-end/load/failure test:** thử nhiều thành phần, cạnh tranh đồng thời, hạ tầng cache/broker/database và tình huống lỗi khi triển khai thực tế.

Một hệ thống có thể cần cả bốn nhưng không phải mỗi hành vi đều cần một bài test ở mọi lớp. Nên ưu tiên các rủi ro mà người dùng hoặc hệ thống downstream thực sự gặp.

## 2. Timeout: đâu là nội dung hợp đồng HTTP?

### 2.1. Timeout của client không phải là một HTTP status

Nếu `checkout-service` đợi `payment-service` quá 2 giây rồi chủ động hủy lời gọi, **client có thể chưa nhận được bất kỳ HTTP response nào**. Đây là timeout tại client/transport. Không nên viết pact kiểu “sau 2 giây provider trả HTTP 408” để đại diện cho tình huống đó.

Cần phân biệt:

- **Client-side timeout:** client tự đặt deadline hoặc read/response timeout; lời gọi có thể kết thúc bằng exception/hủy tác vụ mà không có mã HTTP từ provider.
- **HTTP 408 Request Timeout:** server gửi phản hồi rằng nó không nhận được request hoàn chỉnh trong thời gian sẵn sàng chờ. Đây không phải mã mặc định cho việc client chờ response quá lâu.
- **HTTP 504 Gateway Timeout:** gateway/proxy gửi phản hồi vì không nhận được phản hồi kịp từ upstream. Client thực sự có thể nhận một response HTTP 504.
- **HTTP 503 Service Unavailable:** server/gateway tạm thời không phục vụ, có thể kèm `Retry-After`; nguyên nhân không nhất thiết là timeout.
- **Connection refused/reset, DNS failure, TLS failure:** lỗi transport hoặc kết nối, không phải một interaction có HTTP response hợp lệ từ provider.

Nếu một API công bố cấu trúc lỗi khi trả `503` hoặc `504`, hợp đồng có thể kiểm tra cấu trúc đó. Nhưng thời hạn **2 giây** do client tự chọn cần được kiểm tra trong test cấu hình và hành vi client, thường với server giả lập phản hồi chậm hoặc đồng hồ có thể điều khiển.

### 2.2. Những gì nên đưa vào contract

Ví dụ gateway của `payment-service` có giao ước:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/json

{
  "code": "PAYMENT_UPSTREAM_TIMEOUT",
  "retryable": true
}
```

Nếu consumer dựa vào `code` và `retryable` để quyết định hiển thị “Hệ thống đang bận” hoặc chọn chính sách retry, các trường này đáng xuất hiện trong contract. Nếu consumer không đọc nội dung `message` và `traceId`, đừng khóa chúng thành giá trị cố định.

Ngược lại, pact **không nên** tuyên bố rằng provider “phải trả response trong 2000 ms” nếu mục tiêu là xác minh cấu trúc và tương thích. Kiểm thử contract thông thường không có môi trường tải, mạng và điều kiện thời gian đủ đại diện để chứng minh SLA.

### 2.3. Thử hành vi client khi timeout

Đối với yêu cầu thanh toán có side effect, một timeout tạo ra trạng thái **kết quả chưa biết**: request có thể chưa đến provider, đã đến nhưng chưa xử lý, hoặc đã được xử lý thành công nhưng response bị mất. Client không nên suy ra “timeout nghĩa là thanh toán thất bại”.

Ví dụ một test thuộc lớp resilience của consumer có thể kiểm tra:

```text
Given:
  HTTP client có response timeout 2 s
  Fake server giữ kết nối không trả response
When:
  checkout gọi POST /v1/payments
Then:
  client kết thúc theo chính sách timeout
  không thông báo chắc chắn "chưa thanh toán"
  nếu retry thì giữ nguyên Idempotency-Key
  nếu không thể xác định kết quả thì tra cứu trạng thái hoặc báo đang xử lý
```

Bài test này cần công cụ giả lập chậm trễ và/hoặc đồng hồ kiểm thử. Pact chỉ giúp bảo đảm request/response của các interaction liên quan khớp hợp đồng; nó không đủ để chứng minh deadline hoặc quá trình hủy thật sự.

## 3. Retry: hợp đồng cho tín hiệu HTTP, test khác cho thuật toán retry

Retry là hành vi **phía gửi request** quyết định có gửi lại sau thất bại hay không. Provider có thể hỗ trợ retry bằng cách công bố mã lỗi và header nhất quán, nhưng nó không điều khiển toàn bộ chính sách retry của consumer.

### 3.1. Phải thỏa thuận tình huống nào có thể retry

Một chính sách minh họa cho client thanh toán:

| Kết quả lời gọi | Cân nhắc retry | Cần kiểm thử |
|---|---|---|
| `429 Too Many Requests` | Thường có thể retry sau thời gian phù hợp | Contract cho `429`/`Retry-After`; consumer test quyết định đợi |
| `503 Service Unavailable` | Có thể retry nếu thao tác an toàn và còn trong ngân sách | Contract cho response; resilience test cho số lần/backoff |
| `502`/`504` | Tùy chính sách API, không tự coi mọi POST là an toàn | Test nhánh lỗi và cơ chế chống trùng |
| Connection reset hoặc timeout không có response | Chưa biết server đã xử lý chưa | Resilience + idempotency integration test |
| `400` do input không hợp lệ | Thông thường không retry nguyên request | Consumer test ngừng retry |
| `401`/`403` | Không retry mù quáng | Auth flow riêng, không lặp vô hạn |
| `409` do idempotency key trùng với payload khác | Không được tự retry cùng key với payload mới | Contract lỗi và kiểm tra logic client |

Bảng là ví dụ chính sách; bộ mã retry được phép phải dựa trên ngữ nghĩa API và quy tắc đã thống nhất. Đặc biệt, **HTTP method an toàn/idempotent** và **hành vi nghiệp vụ an toàn khi gửi lại** là hai điều phải cùng xem xét.

Theo ngữ nghĩa HTTP, GET, HEAD, OPTIONS và TRACE được định nghĩa là safe; PUT và DELETE là idempotent theo hiệu ứng dự kiến của method. POST mặc định không có bảo đảm idempotency. Một DELETE gửi lại có thể trả `404` sau lần `204` đầu nhưng tác dụng mong muốn vẫn là tài nguyên không còn tồn tại. Một POST tạo thanh toán nếu lặp có thể tạo nhiều giao dịch trừ khi hệ thống thiết kế cơ chế riêng.

### 3.2. Header Retry-After có thể đưa vào hợp đồng

`Retry-After` có thể mang **số giây nguyên không âm** hoặc một **HTTP-date**. Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/json

{"code":"RATE_LIMITED"}
```

Nếu consumer đọc `Retry-After`, hợp đồng nên ràng buộc header hiện diện và định dạng/giá trị theo mức mà consumer cần. Với header có giá trị thay đổi, matcher kiểm tra định dạng thường hợp lý hơn khóa cứng số giây chính xác. Một interaction khác có thể mô tả response khi thành công sau khi giới hạn được gỡ.

Trong Java/Spring, Spring Cloud Contract có thể diễn đạt một trường hợp response theo DSL Groovy rút gọn như sau:

```groovy
Contract.make {
    description "Báo giới hạn yêu cầu tạm thời"
    request {
        method GET()
        urlPath("/v1/payments/PAY-42")
    }
    response {
        status 429
        headers {
            contentType(applicationJson())
            header("Retry-After", "3")
        }
        body(code: "RATE_LIMITED")
    }
}
```

Đây là interaction minh họa **HTTP 429 và header mà consumer dựa vào**. Ở dự án thực, hãy chọn matcher phù hợp nếu thời gian chờ được thay đổi động và cấu hình provider state để đưa provider vào tình huống giới hạn yêu cầu. Contract này không yêu cầu consumer phải đợi đúng 3 giây hay retry đúng 2 lần.

### 3.3. Số lần retry, backoff và jitter thuộc kiểm thử resilience

Giả sử consumer được cấu hình tối đa 3 lần gọi (lần đầu + tối đa 2 lần gửi lại), thời gian chờ theo exponential backoff có giới hạn và dừng khi deadline tổng đã hết. Những điều nên thử bằng test phía client:

- Retry với mã/exception được phép, ngừng với `400`, `403` hoặc lỗi không thể khôi phục.
- Tôn trọng `Retry-After` khi chính sách yêu cầu; không gây retry storm.
- Không vượt quá số lần hoặc tổng thời gian chờ.
- Hủy request đang chờ khi tác vụ tổng đã bị hủy.
- Giữ cùng idempotency key và nội dung nghiệp vụ nếu gửi lại POST.
- Khi retry thành công, consumer xử lý response thành công đúng một lần về mặt giao diện/nghiệp vụ.

Có thể dùng WireMock, MockWebServer, fake clock/test scheduler hoặc công cụ tương đương để tạo chuỗi “503 → 503 → 200” rồi kiểm tra số request. Đừng biến số lần retry/backoff thành một pact provider vì provider không chịu trách nhiệm quyết định lịch gọi của consumer.

**Cảnh báo thiết kế:** nếu response đầu tiên từ POST bị mất do timeout, client có thể không biết provider đã tạo tài nguyên hay chưa. Retry chỉ an toàn khi nghiệp vụ có biện pháp chống trùng, hoặc sau khi đối chiếu trạng thái. Phần này gắn trực tiếp với idempotency.

## 4. Cache: nội dung nào thực sự là hợp đồng?

Caching có hai mặt. **Mặt giao thức** thể hiện qua header và status HTTP mà provider phát ra. **Mặt thực thi** nằm ở bộ nhớ cache của client, proxy, CDN hoặc các lớp cache phân tán.

Contract testing phù hợp với mặt giao thức; integration test và test vận hành kiểm tra cache thực thi.

### 4.1. Header về cache và giới hạn sử dụng

Một số ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "payment-v7"

{"paymentId":"PAY-42","status":"PAID"}
```

Nếu client hoặc gateway dựa vào `Cache-Control`, `ETag`, `Vary` hoặc `Last-Modified`, sự hiện diện và ngữ nghĩa của chúng đáng được đưa vào hợp đồng. Chú ý:

- `no-store`: chỉ thị không lưu response trong cache theo các quy tắc HTTP.
- `private`: response không dành cho shared cache; không đồng nghĩa mọi dữ liệu sẽ biến mất ngay lập tức.
- `max-age=60`: thời gian freshness theo chỉ thị HTTP; không tự chứng minh CDN đã hết hạn đúng từng giây.
- `ETag`: validator đại diện cho phiên bản biểu diễn tài nguyên; `If-None-Match` cho phép conditional request.
- `Vary`: báo những request header ảnh hưởng đến lựa chọn biểu diễn cache. Với dữ liệu cá nhân, phải áp dụng chính sách cache và phân quyền phù hợp; một header riêng lẻ không thay thế thiết kế bảo mật.

Nếu API trả thông tin thanh toán riêng tư, chính sách cache phải được thiết kế cẩn trọng. Contract có thể ràng buộc `Cache-Control: no-store` cho response nhạy cảm nếu đó là cam kết tích hợp của API. Kiểm thử contract không chứng minh một proxy cấu hình sai sẽ không lưu trữ dữ liệu.

### 4.2. Conditional GET và HTTP 304 là interaction kiểm tra được

Luồng minh họa:

```text
Lần 1
GET /v1/catalog/items/SKU-7
→ 200 OK
  ETag: "sku7-v3"
  Cache-Control: public, max-age=60
  body: {...}

Lần 2 (client đã có representation và validator)
GET /v1/catalog/items/SKU-7
If-None-Match: "sku7-v3"
→ 304 Not Modified
  ETag: "sku7-v3"
  (không có response body)
```

Hợp đồng nên kiểm tra request có header `If-None-Match`, provider trả `304` và những header cần thiết khi validator còn hợp lệ. Với trường hợp tài nguyên đã đổi, có thể có interaction trả `200` cùng body và validator mới.

Đây là phạm vi tốt cho Spring Cloud Contract hoặc Pact. Ví dụ cấu trúc contract Groovy cho trường hợp conditional GET, mang tính minh họa:

```groovy
Contract.make {
    description "ETag còn hiệu lực trả 304"
    request {
        method GET()
        urlPath("/v1/catalog/items/SKU-7")
        headers {
            header("If-None-Match", '"sku7-v3"')
        }
    }
    response {
        status 304
        headers {
            header("ETag", '"sku7-v3"')
            header("Cache-Control", "public, max-age=60")
        }
    }
}
```

Contract không có body cho `304` bởi response loại này không được chứa nội dung biểu diễn. Provider verification cần dữ liệu test/validator có thể tái tạo để trường hợp `304` xảy ra ổn định.

Ở Java/Spring, test provider/integration còn có thể dùng `MockMvc` để kiểm tra chi tiết response:

```java
mockMvc.perform(get("/v1/catalog/items/SKU-7")
        .header(HttpHeaders.IF_NONE_MATCH, "\"sku7-v3\""))
    .andExpect(status().isNotModified())
    .andExpect(header().string(HttpHeaders.ETAG, "\"sku7-v3\""))
    .andExpect(content().string(""));
```

Đây là ví dụ assertion HTTP tại provider; nó không đo tỷ lệ cache hit, thời gian hết hạn thực tế hoặc việc cache được invalidated giữa các nút.

### 4.3. Những gì cần test bên ngoài hợp đồng

Những tình huống sau không được bảo đảm chỉ bằng việc `304` hoặc `Cache-Control` khớp pact:

- Một proxy/CDN có cache đúng theo `Vary` và `Authorization` không?
- Sau khi cập nhật dữ liệu, cache có bị vô hiệu hóa đúng khi cần không?
- Client có dùng representation đã lưu đúng cách khi nhận `304` không?
- Stale data có được chấp nhận hay sẽ gây quyết định nghiệp vụ sai?
- Cache key có chứa đủ tenant/user/locale khi cần không?
- Mức tải cao có gây cache stampede hoặc thundering herd không?

Cần integration test với cấu hình cache thực, thử thay đổi dữ liệu qua nhiều request và thử các trường hợp đa tenant/đa quyền. Không nên gán những bảo đảm này cho hợp đồng chỉ vì response có validator đúng.

## 5. Idempotency: ranh giới khó nhất khi gửi lại yêu cầu ghi

**Idempotency** mô tả việc thực hiện cùng một thao tác nhiều lần có **hiệu ứng dự kiến** tương đương một lần. Không nhất thiết mọi lần gọi phải trả cùng status hoặc mọi byte response giống nhau.

Với HTTP, PUT và DELETE được định nghĩa là idempotent theo ngữ nghĩa method, nhưng code triển khai vẫn có thể sai. POST không idempotent theo mặc định. Đối với thao tác như tạo thanh toán, đặt vé hoặc phát hành hóa đơn, cần một cơ chế idempotency ở tầng ứng dụng nếu consumer có thể gửi lại sau timeout.

### 5.1. Thỏa thuận Idempotency-Key

Giả sử API định nghĩa:

```http
POST /v1/payments
Content-Type: application/json
Idempotency-Key: pay-checkout-42

{
  "orderId": "ORD-42",
  "amountCents": 125000,
  "currency": "VND"
}
```

Chính sách nghiệp vụ **phải được công bố rõ**, ví dụ:

1. Với key mới, provider tạo một thanh toán và trả response thành công.
2. Với **cùng key và cùng nội dung thao tác**, provider không tạo thêm thanh toán. API trả lại kết quả đã công bố theo chính sách đã thống nhất.
3. Với **cùng key nhưng payload khác**, provider từ chối theo mã lỗi đã thỏa thuận, không âm thầm sử dụng lại kết quả.
4. Cơ chế có phạm vi nhận diện key cụ thể (ví dụ theo merchant/tenant) và thời hạn lưu giữ xác định. Sau thời hạn đó, chính sách sử dụng key phải được tài liệu hóa.
5. Nếu hai request trùng key đến đồng thời, provider cần cơ chế đồng bộ/ghi nhận nguyên tử phù hợp với nghiệp vụ.

Một API có thể trả `201 Created` cho lần đầu và `200 OK` cho lần gửi lại; API khác có thể trả lại cùng status `201`. Có thể dùng `409 Conflict` khi key đang được xử lý, hoặc dùng mã lỗi khác cho key bị tái sử dụng với payload khác. **Không có quy tắc chung buộc mọi hệ thống phải chọn cùng mã**; hợp đồng phải phản ánh đúng chính sách đã thiết kế.

Ví dụ về **một** lựa chọn hợp đồng:

```text
Lần đầu:
  POST /v1/payments
  Idempotency-Key: pay-checkout-42
  → 201 Created
  body: {paymentId: "PAY-42", status: "ACCEPTED"}

Gửi lại cùng key, cùng payload:
  POST /v1/payments
  Idempotency-Key: pay-checkout-42
  → 200 OK
  body: {paymentId: "PAY-42", status: "ACCEPTED"}

Cùng key nhưng amountCents khác:
  POST /v1/payments
  Idempotency-Key: pay-checkout-42
  → 409 Conflict
  body: {code: "IDEMPOTENCY_KEY_REUSED"}
```

Consumer có thể sử dụng mã status và `paymentId` để xác định thao tác đã có kết quả. Hợp đồng cần ràng buộc header, kiểu dữ liệu và lỗi mà consumer thực sự xử lý.

### 5.2. Pact và Spring Cloud Contract chứng minh phần nào?

Có thể viết những interaction riêng cho:

- Request thiếu `Idempotency-Key` khi API yêu cầu header.
- Request hợp lệ với key mới.
- Request trùng key sau một thao tác đã hoàn tất.
- Request trùng key nhưng payload khác.
- Trạng thái “cùng key đang được xử lý” nếu API có quy ước response riêng.

Trong Pact, **provider state** cho từng interaction có thể thiết lập trạng thái “key chưa tồn tại”, “key đã được xử lý” hoặc “key đã được gắn với payload khác”. Khi provider verification chạy, provider phải trả status, header và body theo pact. Với Spring Cloud Contract, các contract có thể sinh kiểm thử provider và stub tương ứng; dữ liệu provider state cần được thiết lập ở lớp test thích hợp.

Tuy nhiên, việc có hai interaction tách biệt và đều pass **không tự chứng minh** hai request liên tiếp thật sự cùng ghi vào một kho idempotency, cũng không chứng minh chỉ một lần tạo thanh toán nếu chúng đến đồng thời. Matcher chỉ nhìn HTTP response có thể bỏ qua việc hệ thống đã âm thầm ghi hai hàng vào database.

### 5.3. Bài test kiểm chứng hiệu ứng nghiệp vụ phải chạy ở lớp tích hợp

Một integration test nên gửi hai request thật đến cùng phiên bản provider với key/payload giống nhau, rồi kiểm tra state sau cùng:

```java
@Test
void sameKeyMustNotCreateTwoPayments() {
    PaymentRequest request =
        new PaymentRequest("ORD-42", 125000, "VND");

    PaymentResponse first =
        paymentClient.create("pay-checkout-42", request);
    PaymentResponse repeated =
        paymentClient.create("pay-checkout-42", request);

    assertThat(repeated.paymentId()).isEqualTo(first.paymentId());
    assertThat(paymentRepository.countByOrderId("ORD-42"))
        .isEqualTo(1);
}
```

Đây là **mã minh họa ý tưởng**: `paymentClient` và `paymentRepository` là thành phần của một ứng dụng giả định, không phải API sẵn có của Pact hay Spring Cloud Contract. Test cần chạy với kho lưu trữ thật hoặc một môi trường tích hợp đại diện.

Các ca khác cần cân nhắc là hai request đồng thời với cùng key, payload khác nhau nhưng trùng key, restart trong lúc xử lý, mất response sau khi commit, hết hạn key, key thuộc tenant khác và xử lý retry đến từ nhiều instance. Những ca này thường thuộc integration/concurrency/fault test, không thể kết luận chỉ từ một pact.

### 5.4. Timeout + retry + idempotency phải được thiết kế cùng nhau

Một lỗi nguy hiểm diễn ra theo trình tự:

```text
checkout-service                  payment-service
       |  POST /payments, key K          |
       |-------------------------------->|
       |                         ghi payment P thành công
       |              (response 201 bị mất trên mạng)
       |         client timeout          |
       |  POST /payments, key K          |
       |-------------------------------->|
       |                         nhận ra K đã xử lý
       |<--------------------------------|
       |  trả kết quả payment P          |
```

Nếu client tạo **key mới** khi retry, provider có thể hiểu đó là giao dịch mới và tạo payment thứ hai. Do đó, contract cần bảo vệ việc consumer gửi `Idempotency-Key` đúng giao ước; client test cần xác minh mọi lần retry của cùng thao tác dùng **cùng key**; provider integration test cần chứng minh store idempotency hoạt động nguyên tử và trả cùng kết quả nghiệp vụ.

Hợp đồng nên ghi rõ điều kiện thực sự quyết định hành vi. Nó không cần ghi chi tiết thuật toán khóa database, isolation level hay cache nội bộ của provider.

## 6. Ghép các tình huống thành một chiến lược kiểm thử hợp lý

Giả sử hệ thống có `checkout-service`, `payment-service` và `catalog-service`. Bảng phân công rủi ro sau giúp tránh viết nhầm loại test:

| Tình huống | Kiểm tra qua contract | Kiểm thử bổ sung |
|---|---|---|
| `payment-service` trả `429` cùng `Retry-After` | Status, header và body lỗi | Client parse giá trị, đợi và ngừng retry đúng chính sách |
| Gateway trả `504` với mã lỗi API | Status, schema lỗi và các trường consumer dùng | Hạ tầng gateway/upstream timeout thật |
| Connection bị cắt trước khi có HTTP response | Không có response để provider contract kiểm tra | Fault injection, client timeout/cancellation test |
| Request POST gửi lại vẫn có cùng `Idempotency-Key` | Kiểm tra yêu cầu trong interaction consumer | Client resilience test qua nhiều lần gửi |
| Provider trả cùng `paymentId` cho key đã xử lý | Interaction với provider state “key đã tồn tại” | Integration test hai request, race/concurrency và database |
| GET có `If-None-Match` nhận `304` | Request header, status, validator, body rỗng | Client tái sử dụng cached representation |
| `Cache-Control: no-store` cho dữ liệu nhạy cảm | Header đúng như giao ước | Kiểm tra proxy, cache configuration và quyền truy cập |
| Cache đã invalidated sau khi cập nhật dữ liệu | Có thể mô tả một số trạng thái HTTP riêng | Integration test chuỗi cập nhật → đọc và kiểm tra dữ liệu |
| Độ trễ p95 dưới tải cao | Không chứng minh bằng contract | Load/performance test |
| Tối đa 2 lần retry với backoff/jitter | Không phải nghĩa vụ provider HTTP contract | Unit/integration test policy với fake clock/server |

### Nguyên tắc thiết kế interaction

**Kiểm tra thứ consumer cần, không sao chép toàn bộ hành vi hệ thống.** Nếu consumer phụ thuộc vào `Retry-After`, contract nên có header đó. Nếu consumer không quan tâm câu chữ `message`, đừng khóa từng ký tự của message.

**Tách trường hợp theo trạng thái quan sát được.** Với idempotency, một interaction “key mới” khác interaction “key đã dùng” và khác “key xung đột”. Với cache, `200` cho tài nguyên mới khác `304` cho validator còn hiệu lực. Provider state phải độc lập và có thể tái tạo.

**Không dùng thời gian thực làm điều kiện chính của contract.** Môi trường CI có độ trễ biến động; kiểm tra “response phải dưới 100 ms” dễ tạo kết quả không ổn định. Cần benchmark/performance test với môi trường và ngưỡng được thiết kế riêng.

**Không dùng stub để kết luận hiệu ứng dữ liệu.** Mock server có thể trả cùng `paymentId` nhiều lần theo fixture nhưng không chứng minh provider không ghi trùng vào database.

**Không tự động retry mọi POST.** Chỉ gửi lại khi thao tác có cơ chế an toàn, kết quả có thể đối chiếu và chính sách đã tính đến tình huống server hoàn tất nhưng client mất response.

## 7. Vận dụng trong quy trình Java/Spring và CI/CD

Một quy trình kiểm thử có thể tổ chức như sau:

1. **Consumer xác định giao ước HTTP:** những response lỗi mà nó nhận biết, header `Retry-After`, validator cache, yêu cầu `Idempotency-Key` và các response trạng thái tương ứng.
2. **Consumer contract test:** gọi logic HTTP client thực qua Pact mock server hoặc stub từ Spring Cloud Contract; mô tả request/response mà client thực sự sử dụng.
3. **Provider verification:** với Pact, chạy provider verification theo pact công bố lên Pact Broker và thiết lập provider state cho các trạng thái “rate limited”, “ETag còn hiệu lực” hoặc “key đã xử lý”; với Spring Cloud Contract, chạy các kiểm thử provider sinh từ contract. Không gắn kết luận thời gian hoặc concurrency vào kết quả này.
4. **Resilience/integration test riêng:** giả lập timeout, connection reset, chuỗi lỗi `503 → 200`, kiểm tra retry policy, gửi request trùng với kho lưu trữ thật, kiểm tra invalidation cache và test đồng thời khi cần.
5. **CI/CD:** công bố phiên bản hợp đồng và kết quả verification. Với Pact Broker, kết hợp version và deployment record để chạy `can-i-deploy` theo phiên bản phù hợp. Dùng thêm các job resilience/integration cho những bảo đảm mà hợp đồng không bao phủ.

**Giới hạn của Pact Broker:** `can-i-deploy` có thể cho biết các phiên bản có bằng chứng tương thích đối với những pact/verification đã được ghi nhận. Nó không tự biết deadline của client có đúng, retry storm có xảy ra hoặc idempotency store có chịu được hai request cùng lúc. Các kết luận đó cần dựa trên những bài test thích hợp và thông tin triển khai đầy đủ.

### Bốn câu hỏi khi xem một yêu cầu kiểm thử mới

Trước khi thêm một assertion vào contract, hãy hỏi:

1. **Có giá trị HTTP quan sát được không?** Ví dụ status 429, header `Retry-After`, response 304, header `Idempotency-Key` hoặc response khi key đã được xử lý.
2. **Consumer có phụ thuộc vào giá trị đó không?** Nếu có, đó là ứng viên tốt cho contract.
3. **Có cần quan sát chuỗi nhiều lời gọi, đồng hồ, mạng hoặc side effect trong kho dữ liệu không?** Nếu có, cần test lớp client/integration/resilience để bổ sung.
4. **Kết quả có ổn định và tái tạo được không?** Nếu provider state chưa cô lập hoặc điều kiện thời gian phụ thuộc môi trường CI, nên chỉnh thiết kế test thay vì khóa cứng một giá trị khó bảo đảm.

## 8. Tình huống tự áp dụng

Một API `POST /v1/reservations` nhận `Idempotency-Key`, đôi khi trả `503` với `Retry-After: 5`. API `GET /v1/reservations/{id}` trả `ETag` và hỗ trợ `If-None-Match`. Consumer có timeout 3 giây và retry tối đa hai lần sau lần gọi đầu tiên.

Những câu hỏi cần tự trả lời trong thiết kế:

- Contract nào bảo vệ POST có header idempotency và cấu trúc response thành công?
- Interaction nào mô tả `503` cùng `Retry-After` và lỗi mà consumer thực sự dùng?
- Interaction nào mô tả conditional GET trả `304` khi `ETag` còn hiệu lực?
- Test nào chứng minh client chờ đúng chính sách, không vượt quá số lần retry và giữ nguyên key khi request đầu bị timeout?
- Test nào chứng minh hai request POST trùng key chỉ tạo một reservation, kể cả khi gửi đồng thời?
- Test nào chứng minh dữ liệu cache được làm mới sau khi reservation thay đổi?

Một cách phân công phù hợp: **contract** kiểm tra header/status/body đã thỏa thuận của các interaction; **consumer resilience test** kiểm tra deadline, retry count, backoff và việc giữ key; **provider integration/concurrency test** kiểm tra hiệu ứng idempotency; **cache integration test** kiểm tra dữ liệu, thời hạn và invalidation với cache thật.

Điểm cốt lõi là hiểu timeout, retry, cache và idempotency có cả **phần giao thức** lẫn **phần hành vi hệ thống**. Pact và Spring Cloud Contract bảo vệ các cam kết HTTP được consumer sử dụng; Pact Broker giúp theo dõi khả năng tương thích theo phiên bản. Sự an toàn khi mạng chập chờn, nhiều request đua nhau hoặc dữ liệu cache cũ chỉ được khẳng định khi có thêm các kiểm thử chuyên biệt ở đúng tầng.

