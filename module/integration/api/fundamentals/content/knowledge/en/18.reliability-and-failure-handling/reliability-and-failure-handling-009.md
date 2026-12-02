# Thiết kế suy giảm chức năng khi một khả năng tích hợp không sẵn sàng

## 1. Tình huống: chỉ một dịch vụ phụ lỗi, tại sao cả API phải ngừng hoạt động?

Một nền tảng thương mại điện tử cung cấp **Product API** để ứng dụng đối tác hiển thị thông tin sản phẩm. Khi client yêu cầu một sản phẩm, hệ thống có thể cần ghép dữ liệu từ nhiều nơi:

~~~mermaid
flowchart LR
    C["Ứng dụng đối tác"] --> G["Product API"]
    G --> P["Product Catalog"]
    G --> R["Recommendations"]
    G --> I["Inventory"]
    G --> PR["Pricing"]
    R --> ML["Mô hình gợi ý"]
~~~

Giả sử Product Catalog vẫn trả tên, mô tả và hình ảnh sản phẩm; Pricing vẫn cung cấp giá; nhưng Recommendations bị timeout. Nếu Product API luôn coi **mọi phụ thuộc đều bắt buộc**, chỉ một dịch vụ gợi ý chậm có thể khiến toàn bộ trang sản phẩm trả **503**. Người dùng không thấy được cả dữ liệu cơ bản vốn đang hoạt động.

Ở chiều ngược lại, nếu **Inventory** không thể xác nhận còn hàng, server không nên đơn giản coi “không gọi được Inventory” là **“còn hàng”** rồi cho đặt đơn. Với thanh toán, nếu Payment API mất kết nối sau khi nhận yêu cầu, server cũng không được tùy tiện tuyên bố “thanh toán thất bại nên cứ thử lại” vì có thể giao dịch đã được ghi nhận.

**Graceful degradation — suy giảm chức năng có kiểm soát** — nghĩa là hệ thống duy trì những khả năng **vẫn còn an toàn, đúng hợp đồng và có ích** khi một hoặc nhiều phụ thuộc không khả dụng, đồng thời **hiển thị giới hạn của kết quả** thay vì tạo một thành công giả.

Bài **“Thiết kế suy giảm chức năng khi một khả năng tích hợp không sẵn sàng”** thuộc chương **Độ tin cậy và hành vi khi có sự cố** trong module **INTEGRATION_API_FUNDAMENTALS**. Module hướng đến việc thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request-response và HTTP đến dữ liệu, lỗi, phiên bản, bảo mật, hiệu năng và khả năng tương thích. Trong bối cảnh này, suy giảm chức năng **không chỉ là xử lý exception**; đó là quyết định về ý nghĩa nghiệp vụ của kết quả mà API còn có thể cam kết.

**Sau bài học, người học có thể:**

1. Phân loại các khả năng tích hợp thành **bắt buộc, tùy chọn và tùy ngữ cảnh**, dựa trên từng operation.
2. Phân biệt **fallback an toàn**, dữ liệu **stale có giới hạn**, **partial response**, **async acceptance** và trường hợp cần **fail closed**.
3. Thiết kế hợp đồng HTTP/JSON rõ ràng khi một phần kết quả không sẵn sàng, tránh nhầm **unavailable** với **empty**, **false** hoặc **zero**.
4. Sử dụng timeout budget, circuit breaker, bulkhead, retry/backoff và load shedding để tránh lan truyền sự cố.
5. Xử lý các thao tác có side effect với trạng thái **unknown outcome**, idempotency, outbox, queue và đối soát.
6. Định nghĩa trạng thái suy giảm, cơ chế phục hồi, observability, SLO và kiểm thử fault injection.
7. Viết tài liệu OpenAPI và ma trận kiểm thử để client vẫn hoạt động đúng khi phụ thuộc lỗi.

> **Nguyên tắc trung tâm:** **Chỉ suy giảm phần có thể suy giảm mà không phá vỡ an toàn, tính đúng đắn và cam kết nghiệp vụ của API.** Nếu không thể bảo đảm lõi bắt buộc, hãy từ chối hoặc chuyển sang một trạng thái xử lý bất đồng bộ **được thiết kế rõ ràng**, không giả vờ đã thành công.

## 2. Khái niệm “khả năng tích hợp” và ranh giới lỗi

Trong một API tổng hợp, một request có thể dùng nhiều **capability**:

| Capability | Ví dụ nguồn phụ thuộc | Kết quả mang lại |
| --- | --- | --- |
| Tra cứu sản phẩm | Catalog database/service | Tên, mô tả, mã sản phẩm |
| Giá hiện hành | Pricing service | Giá có hiệu lực và điều kiện báo giá |
| Gợi ý liên quan | Recommendation service | Danh sách mặt hàng đề xuất |
| Xác nhận tồn | Inventory service | Khả năng giữ hàng và số lượng khả dụng |
| Thuế/phí | Tax/shipping service | Tổng thanh toán dự kiến |
| Thanh toán | Payment provider | Trạng thái authorization/capture |
| Ghi audit | Event/log pipeline | Bằng chứng hoạt động, đối soát, tuân thủ |
| Danh tính/quyền | Identity/authorization system | Quyền xem hoặc thay đổi tài nguyên |

Một **capability** khác với một **server**. Có thể nhiều capabilities cùng chạy trên một service, hoặc một capability cần nhiều services. Việc “Recommendations lỗi” có thể do network, mô hình ML, database hoặc quota, nhưng với Product API, điều quan trọng trước hết là **tính năng đề xuất không còn đáp ứng trong giới hạn thời gian/hợp đồng**.

### 2.1. Không khả dụng có nhiều biểu hiện

- **Connection refused / DNS / TLS failure:** không thiết lập được kênh.
- **Timeout:** không nhận kết quả trong deadline; trạng thái công việc phía phụ thuộc có thể chưa biết.
- **HTTP 429 / 503:** phụ thuộc từ chối vì rate/quota/capacity.
- **HTTP 502 / 504 tại gateway:** lỗi giao tiếp hoặc đợi upstream.
- **Response sai schema:** nhận được dữ liệu nhưng không thể tin/parse.
- **Response rỗng nhưng hợp lệ:** không có recommendations, khác hẳn với timeout.
- **Kết quả stale:** dữ liệu trả được nhưng không còn đáp ứng freshness SLO.
- **Partial dependency response:** chỉ một phần dữ liệu hoặc một shard được đọc.
- **Quyền thay đổi:** không được phép truy cập dữ liệu, không phải tình huống để tự fallback sang nguồn rộng quyền hơn.

**Không dùng một catch-all “nếu có lỗi thì trả mảng rỗng” cho tất cả tình huống.** Các trường hợp trên có semantics và hành động phục hồi khác nhau.

### 2.2. Sự cố phụ thuộc khác với vi phạm hợp đồng của client

Một client gửi JSON sai cú pháp cần **400**; token không hợp lệ có thể cần **401**; thiếu scope có thể là **403**. Không gọi đó là “hệ thống đang degraded” rồi chuyển sang response 200.

Suy giảm chức năng nhắm tới **một khả năng được phép sử dụng nhưng hiện không thể thực hiện**, chứ không phải bỏ kiểm tra input, authentication hoặc authorization.

## 3. Bốn kiểu phản ứng của một API trước lỗi phụ thuộc

| Kiểu | Ý nghĩa | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Fail fast/closed** | Không thể cam kết core behavior nên từ chối | Không xác minh được quyền truy cập dữ liệu nhạy cảm | Không thay lỗi bằng success |
| **Partial result có công bố** | Trả phần chính và đánh dấu capability phụ đang không sẵn sàng | Catalog có, recommendations timeout | Client phải phân biệt dữ liệu thiếu và danh sách rỗng thật |
| **Fallback dữ liệu khác** | Dùng bản cache/snapshot/nguồn thay thế theo chính sách | Gợi ý cũ trong TTL cho phép | Cần freshness, provenance, quyền truy cập và độ tin cậy |
| **Asynchronous acceptance** | Tiếp nhận bền vững, xử lý sau | Tạo export job khi report engine tạm chậm | 202 không cam kết hoàn tất; phải có job trạng thái |

### 3.1. Suy giảm không luôn đồng nghĩa “trả 200”

Nếu phần còn lại vẫn thực hiện đúng lời hứa cốt lõi, **200** với metadata degraded có thể hợp lý. Nếu lời hứa cốt lõi không thể thực hiện, **503** hoặc lỗi thích hợp có thể đúng hơn. Nếu request được **ghi nhận bền vững để xử lý sau**, **202** có thể phù hợp.

**Mã HTTP phụ thuộc semantics của toàn request**, không đơn giản phụ thuộc số downstream services đang xanh/đỏ.

### 3.2. Fallback cần định nghĩa trước sự cố

Nếu lúc bình thường API luôn trả giá real-time, lúc Pricing lỗi lại tự dùng giá 12 ngày trước mà không báo cho client, đó không phải graceful degradation tốt: người dùng có thể bị báo sai giá và hệ thống vi phạm hợp đồng.

Thiết kế fallback phải xác định trước:

- Dữ liệu thay thế lấy từ đâu?
- Cũ tối đa bao lâu?
- Áp dụng cho operation nào?
- Ai được phép nhìn dữ liệu đó?
- Response có đánh dấu tình trạng thiếu/freshness không?
- Khi không có fallback đạt yêu cầu thì làm gì?

## 4. Phân loại critical, optional và conditional theo từng operation

Một capability **không có nhãn critical cố định cho mọi bối cảnh**.

| Capability | GET trang giới thiệu sản phẩm | POST tạo đơn giữ hàng | GET biên nhận thanh toán |
| --- | --- | --- | --- |
| Catalog name/description | **Bắt buộc** để hiển thị sản phẩm | Có thể đã được snapshot trong command | Tùy representation |
| Recommendations | **Tùy chọn** | Không liên quan | Không liên quan |
| Pricing | Có thể báo giá tham khảo nếu policy cho phép | **Bắt buộc** xác nhận tổng/giá | Cần giá đã commit trong giao dịch |
| Inventory | Có thể chỉ hiển thị “chưa biết tồn” | **Bắt buộc** nếu hợp đồng hứa giữ hàng ngay | Không liên quan |
| Payment status | Thường không cần | Phụ thuộc luồng thanh toán | **Bắt buộc** để xác nhận “đã thanh toán” |
| Audit trail | Có thể chỉ metric phụ | Có thể **bắt buộc** theo nghĩa vụ tuân thủ | Có thể bắt buộc |
| Authorization | **Bắt buộc** với dữ liệu bảo vệ | **Bắt buộc** | **Bắt buộc** |

### 4.1. Critical nghĩa là không thể giả lập an toàn

Ví dụ một đơn được coi là **PLACED** chỉ khi đã reserve inventory thành công. Inventory API timeout thì không thể coi nó là thành công. Có thể tạo trạng thái **PENDING_INVENTORY** nếu business workflow được thiết kế cho phép, nhưng **không tự trả PLACED**.

### 4.2. Optional không có nghĩa được phép sai dữ liệu

Recommendations có thể optional cho hiển thị sản phẩm, nhưng nếu client yêu cầu **include=recommendations&require=all**, cùng capability đó trở thành **bắt buộc cho request cụ thể** nếu hợp đồng hỗ trợ mode “all-or-nothing”.

### 4.3. Conditional phụ thuộc vào yêu cầu hiện tại

Ví dụ:

~~~http
GET /v1/products/prod_42?include=recommendations,availability HTTP/1.1
Accept: application/json
~~~

Nếu client muốn hiển thị sản phẩm nhưng không cần cho đặt hàng, availability có thể biểu diễn **UNKNOWN**. Nếu client dùng response này để quyết định mua ngay, phải có bước xác minh inventory có thẩm quyền tại **thời điểm reserve/commit**, bất kể GET đã trả “inStock=true”.

### 4.4. Ghi rõ bảng phân loại trong thiết kế

Mỗi operation nên có **dependency criticality matrix** được thỏa thuận giữa API owner, security, domain experts, SRE và client stakeholders. Tài liệu chỉ ghi “nếu lỗi thì fallback” nhưng không có bảng này thường dẫn đến quyết định sai vào đúng lúc sự cố.

## 5. Bảo toàn ý nghĩa dữ liệu: empty, unknown, unavailable và stale

Một sai lầm nguy hiểm:

~~~json
{
  "productId": "prod_42",
  "recommendations": []
}
~~~

Nếu Recommendations API timeout nhưng Product API trả mảng rỗng, client không thể phân biệt:

1. Hệ thống đã truy vấn thành công và **không có gợi ý**.
2. Hệ thống **không thể truy vấn gợi ý**.
3. Hệ thống đã truy vấn nhưng bộ lọc quyền không cho thấy gợi ý nào.
4. Dữ liệu không được yêu cầu.
5. Hệ thống đang dùng fallback nhưng fallback rỗng.

Tương tự, không thể dùng **stock=0** để biểu diễn “không xác minh được tồn”, vì **hết hàng** và **chưa biết còn hàng** là hai trạng thái kinh doanh khác nhau.

### 5.1. Tách dữ liệu và trạng thái capability

Một response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "product": {
    "id": "prod_42",
    "name": "Bình nước giữ nhiệt",
    "price": {
      "amount": "350000",
      "currency": "VND",
      "verifiedAt": "2026-11-27T09:00:00Z"
    }
  },
  "extensions": {
    "recommendations": {
      "state": "UNAVAILABLE",
      "items": null
    },
    "availability": {
      "state": "UNKNOWN",
      "quantity": null
    }
  },
  "degradation": {
    "state": "PARTIAL",
    "unavailableCapabilities": [
      "recommendations",
      "availability"
    ]
  }
}
~~~

Đây là **schema do API ví dụ tự định nghĩa**, không có chuẩn chung bắt buộc cho các field **extensions/degradation**.

- **UNAVAILABLE** nghĩa là không thể lấy dữ liệu capability trong yêu cầu hiện tại.
- **UNKNOWN** nghĩa là hệ thống không thể khẳng định một trạng thái domain như còn hàng/hết hàng.
- **null** ở đây được hợp đồng dành riêng cho “không có giá trị đáng tin để công bố”, không phải mặc nhiên là “rỗng”.
- **PARTIAL** nói rõ request đạt core objective nhưng không có đầy đủ extension đã yêu cầu.

### 5.2. Khi thật sự không có gợi ý

~~~json
{
  "recommendations": {
    "state": "AVAILABLE",
    "items": []
  }
}
~~~

Giá trị **items=[]** lúc này là kết quả xác định **không có item nào**. Không đánh đồng với **UNAVAILABLE**.

### 5.3. Khi fallback có dữ liệu cũ được phép dùng

~~~json
{
  "recommendations": {
    "state": "STALE_FALLBACK",
    "items": [
      {"id": "prod_57"},
      {"id": "prod_61"}
    ],
    "asOf": "2026-11-27T08:55:00Z",
    "freshnessAgeSeconds": 300,
    "source": "last-known-good"
  }
}
~~~

Client có thể hiển thị gợi ý vì product team đã cho phép fallback tối đa 10 phút. Không dùng cách này cho **quyết định tài chính, quyền truy cập hoặc cam kết tồn kho** nếu dữ liệu cũ không đủ an toàn.

### 5.4. Trường vắng mặt cũng cần semantics rõ

Nếu không yêu cầu **include=recommendations**, trường recommendations có thể **không xuất hiện**. Nhưng nếu client **đã yêu cầu**, API phải phân biệt rõ **không yêu cầu**, **không có kết quả**, **chưa biết**, **không sẵn sàng** và **đã dùng dữ liệu stale** theo contract.

Đây là vấn đề về **schema và giao tiếp**, không chỉ về implementation.

## 6. Response envelope cho partial result và khả năng tương thích

Một hợp đồng tối giản:

~~~json
{
  "data": {
    "id": "prod_42",
    "name": "Bình nước giữ nhiệt"
  },
  "capabilities": {
    "catalog": {
      "state": "AVAILABLE"
    },
    "recommendations": {
      "state": "UNAVAILABLE",
      "retryable": true
    }
  },
  "degraded": true,
  "requestId": "req_prod_42"
}
~~~

Khi thiết kế envelope, cần cân nhắc:

- **Nội dung core:** cái gì phải có để status 200 là đúng?
- **Extension contract:** field optional có state/status độc lập không?
- **Client compatibility:** client cũ có hiểu enum state mới và field null không?
- **Error code:** có cần action hướng dẫn refresh riêng cho capability?
- **RequestId:** giúp hỗ trợ đối soát nhưng không thay observability nội bộ.
- **Security:** không đưa tên host, stack trace, internal dependency IDs vào public response.

### 6.1. Không tự ý đổi kiểu field

Một API ban đầu công bố:

~~~json
{
  "recommendations": []
}
~~~

không thể tùy tiện đổi thành:

~~~json
{
  "recommendations": {
    "state": "UNAVAILABLE",
    "items": null
  }
}
~~~

nếu client cũ đang mong một array. Đây là breaking change của schema. Các phương án tương thích hơn có thể gồm:

- Duy trì **recommendations** theo schema hiện có và thêm metadata **recommendationsStatus**, nếu không đánh mất nghĩa.
- Giới thiệu field/representation mới theo API version.
- Hỗ trợ **include**/media type mới để client opt-in degradation metadata.
- Chỉ bổ sung property đã cho phép mở rộng, và đảm bảo client có thể bỏ qua field mới.

Không nên duy trì mảng rỗng “giả” chỉ để giữ tương thích nếu nó làm client đưa ra quyết định sai: khi không thể biểu diễn an toàn, cần nâng hợp đồng có kiểm soát.

### 6.2. Enum phải có chiến lược mở rộng

Nếu dùng **AVAILABLE**, **UNAVAILABLE**, **STALE_FALLBACK**, một client phải biết xử lý state không quen thuộc theo fail-safe policy. Với capability chỉ để trang trí, state lạ có thể ẩn khối UI. Với capability quyết định giao dịch, state lạ phải ngăn tiếp tục chứ không mặc định **AVAILABLE**.

### 6.3. Tổng trạng thái không thay trạng thái từng capability

**degraded=true** giúp client nhận biết nhanh, nhưng chưa đủ để biết **phần nào** thiếu và có được sử dụng phần còn lại không. Cần cấu trúc cụ thể cho critical capabilities và chỉ dẫn client.

## 7. Chọn mã HTTP cho suy giảm chức năng

Một câu hỏi quan trọng: **có phải cứ có 1 downstream thất bại thì trả HTTP 206?** Câu trả lời thường là **không**.

| Tình huống | HTTP status thường phù hợp | Ý nghĩa |
| --- | --- | --- |
| Core resource vẫn đầy đủ, extension tùy chọn không có và schema cho phép | **200 OK** | Toàn request thành công theo contract degraded |
| Tác vụ dài đã được tiếp nhận bền vững, xử lý sau | **202 Accepted** | Chưa xác nhận kết quả nghiệp vụ cuối |
| Core operation không thể thực hiện do capacity/phụ thuộc | **503 Service Unavailable** | Tạm không sẵn sàng |
| Gateway nhận upstream response không hợp lệ | **502 Bad Gateway** | Lỗi gateway/upstream response |
| Gateway không kịp nhận upstream response | **504 Gateway Timeout** | Timeout tại vai trò gateway/proxy |
| Resource state làm lệnh không thể áp dụng | **409 Conflict** | Business state conflict |
| Caller thiếu quyền/tài khoản bị thu hồi | **401/403/404** theo policy | Không được “fallback quyền” |
| Request bị rate-limit | **429 Too Many Requests** | Caller cần giảm nhịp |
| Input không hợp lệ | **400/422** theo contract | Sửa request thay vì retry |

### 7.1. Vì sao 206 Partial Content không phải “partial business success”?

**206 Partial Content** theo HTTP dùng cho **range requests** khi server trả một phần representation theo phạm vi byte hoặc unit đã thỏa thuận. Nó **không phải mã chung** để nói “chúng tôi không lấy được Recommendations”.

Nếu API muốn thể hiện dữ liệu tổng hợp thiếu một capability, thường dùng **200 + metadata có nghĩa**, hoặc **503** khi lõi không đáp ứng. Không tái định nghĩa 206 trái semantics để client/cache hiểu sai.

### 7.2. Có nên dùng 207 Multi-Status?

**207 Multi-Status** là cơ chế xuất phát từ WebDAV cho nhiều trạng thái trong một response. Nó không trở thành mặc định thích hợp cho mọi aggregate JSON API chỉ vì có hai downstream. Nếu chọn một multi-status contract chuyên biệt, phải document đầy đủ semantics và support client; phần lớn trường hợp **200 + per-capability status** dễ tích hợp hơn.

### 7.3. 424 Failed Dependency không tự là giải pháp phổ quát

**424 Failed Dependency** xuất phát từ WebDAV, không phải mã tổng quát bắt buộc cho mọi service dependency failure. Nhiều API chọn **503**, **502/504** ở gateway hoặc **business-specific error code** để diễn đạt đúng nguyên nhân.

### 7.4. 503 và Retry-After

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/capability-temporarily-unavailable",
  "title": "Khả năng xử lý yêu cầu tạm không sẵn sàng",
  "status": 503,
  "code": "CAPABILITY_UNAVAILABLE",
  "requestId": "req_checkout_42",
  "action": "RETRY_OR_CHECK_STATUS"
}
~~~

**Retry-After** là hướng dẫn thời gian thử lại, không phải cam kết chắc chắn phụ thuộc sẽ phục hồi đúng lúc. **code/action/requestId** là extensions theo hợp đồng Problem Details RFC 9457, không bắt buộc bởi tiêu chuẩn.

### 7.5. Lỗi gateway có thể không mang schema JSON

Khi reverse proxy tạo 502/504, response có thể là HTML hoặc body rỗng. Client phải dùng **HTTP status và Content-Type** để fallback an toàn; không assume mọi lỗi mạng đều có JSON với code. Nếu organization muốn error contract thống nhất, cần cấu hình cả gateway.

## 8. Thiết kế policy matrix: lỗi nào được fallback?

Một bảng policy thực tế cần xác định cho **từng operation**.

| Operation | Capability lỗi | Fallback cho phép | Không được làm |
| --- | --- | --- | --- |
| GET /products/{id} | Recommendations | Ẩn gợi ý hoặc cache ngắn hạn kèm freshness | Trả [] mà không phân biệt empty và unavailable |
| GET /products/{id} | Product Catalog | Không thể trả resource chính | Tự tạo tên/mã sản phẩm |
| GET /products/{id} | Availability | Trả UNKNOWN nếu chỉ hiển thị | Coi UNKNOWN là inStock=true |
| POST /orders | Inventory reserve | 503 hoặc PENDING_INVENTORY nếu workflow đã thiết kế | Trả CONFIRMED mà chưa reserve |
| POST /payments | Payment processor timeout | Ghi UNKNOWN/PENDING và đối soát theo idempotency | Tự retry với payment key mới và báo “chưa thu tiền” |
| GET /reports | Analytics aggregate | Trả snapshot chỉ nếu hợp đồng cho phép stale | Gắn nhãn real-time cho snapshot cũ |
| GET /accounts | Authorization service | Fail closed hoặc chỉ dùng cache quyền đang hợp lệ theo policy | Bỏ kiểm tra quyền để tiếp tục trả dữ liệu |
| POST /audit-sensitive-action | Audit pipeline | Durable local outbox nếu tuân thủ, hoặc từ chối | Bỏ ghi audit bắt buộc mà báo thành công |

### 8.1. Fallback được phép ở request A không nhất thiết được phép ở request B

Một **mức tồn kho stale** có thể dùng cho thông báo “tham khảo” nhưng không được dùng để quyết định giữ hàng. Một **giá dự kiến** có thể hiển thị với nhãn “ước tính”, nhưng không được sử dụng để charge khi giá chưa xác nhận theo hợp đồng.

### 8.2. Hợp đồng fallback phải bảo đảm domain invariant

Nếu nghiệp vụ yêu cầu:

~~~text
order.status == CONFIRMED
    => inventory.reservation đã được xác nhận
    => payableAmount đã được xác định đúng
    => mọi điều kiện thanh toán áp dụng được đáp ứng
~~~

thì không có chế độ degraded nào được trả **CONFIRMED** khi các điều kiện đó chưa đúng. Có thể có **PENDING**, **AWAITING_VERIFICATION** hoặc **REQUIRES_ACTION** nếu state machine và API contract được xây trước.

## 9. Chọn chiến lược fallback theo độ tin cậy của dữ liệu

### 9.1. Last-known-good cache

Khi Recommendations không trả, có thể dùng bản gợi ý gần nhất:

~~~json
{
  "state": "STALE_FALLBACK",
  "items": [
    {"id": "prod_57"},
    {"id": "prod_61"}
  ],
  "asOf": "2026-11-27T08:55:00Z",
  "validUntil": "2026-11-27T09:05:00Z"
}
~~~

Cần kiểm tra **now <= validUntil** theo server clock tin cậy, phạm vi tenant/user, feature policy, quyền truy cập, schema compatibility và nguồn dữ liệu cache. Không dùng cùng cache entry của user khác nếu recommendations được cá nhân hóa.

### 9.2. Static fallback

Một danh sách gợi ý phổ biến không cá nhân hóa có thể được phát từ cấu hình tĩnh khi ML service down. Nhưng phải đánh dấu nguồn và kiểm tra nội dung không vi phạm chính sách (ví dụ sản phẩm đã gỡ, bị hạn chế địa lý, hết quyền phân phối).

### 9.3. Alternate provider

Có thể thử một Recommendation provider dự phòng. Phải bảo đảm:

- Provider nhận đúng dữ liệu tối thiểu được phép chia sẻ.
- Schema/semantic mapping tương đương.
- Timeout và quota nằm trong budget chung.
- Không gửi PII hoặc credential của provider A sang provider B.
- Có chính sách chi phí và chống vòng lặp fallback.

Provider dự phòng **không mặc nhiên đáng tin hoặc đúng kết quả** chỉ vì trả 200.

### 9.4. Omit/disable optional feature

Nếu không có dữ liệu hợp lệ, client có thể ẩn block gợi ý. Đây thường là lựa chọn đơn giản và an toàn hơn dùng cache không có giới hạn.

### 9.5. Stale response với các trường bắt buộc

Nếu một endpoint hứa **giá hiện tại để thanh toán**, không thể dùng stale price vô hạn và vẫn trả 200 “giá chính xác”. Cần **điều chỉnh contract** thành báo giá có thời hạn, hoặc trả lỗi khi không thể chứng minh giá đã commit. Fallback không được thay đổi ý nghĩa của một field mà client dựa vào.

## 10. Freshness và staleness là một phần của hợp đồng

**Có dữ liệu** không đồng nghĩa **dữ liệu đủ mới**.

Một chính sách cụ thể nên trả lời:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Dữ liệu gợi ý được dùng nếu cũ tối đa bao lâu? | 10 phút |
| Stale tính từ mốc nào? | Thời điểm snapshot được xác minh |
| Đồng hồ sử dụng? | Server time đáng tin |
| Nếu cache không còn hợp lệ? | UNAVAILABLE/omit |
| Có thể phục vụ bản cache của tenant khác? | Không |
| Khi user mất quyền sau snapshot? | Phải tái kiểm tra authorization |
| Có cho phép stale với tồn kho? | Chỉ display-only với nhãn UNKNOWN/ESTIMATED; không reserve |
| Khi sự cố hết, có ưu tiên kết quả mới không? | Có, theo policy kiểm tra phục hồi |

### 10.1. Phân biệt max-age và stale window

Một dữ liệu có thể có **freshness TTL** để dùng như dữ liệu mới, và **stale fallback window** dài hơn nhưng chỉ dùng khi nguồn lỗi, kèm metadata. Ví dụ:

~~~text
freshTTL = 60s
maxStaleFallbackAge = 600s
on fresh cache hit: serve AVAILABLE
on upstream failure and age <= 600s: serve STALE_FALLBACK
otherwise: UNAVAILABLE
~~~

Con số chỉ minh họa. Nếu cache đã hết hạn nhưng không có thông tin **asOf**, không thể đánh giá tuổi dữ liệu an toàn.

### 10.2. Không làm dữ liệu stale sống mãi nhờ liên tục hit cache

Một lỗi triển khai: mỗi lần trả stale lại **reset timestamp freshness** thành now. Sau một tuần dependency down, client vẫn thấy dữ liệu “vừa được cập nhật”. Cần giữ **sourceAsOf** từ lần cập nhật có thẩm quyền, không đánh đồng mốc cache access với mốc dữ liệu được tạo.

### 10.3. Clock skew, precision và timezone

Dùng timestamp UTC có offset rõ trong API, ví dụ **2026-11-27T09:00:00Z**. Đồng hồ lệch giữa các nodes có thể làm cache “trẻ lại” hoặc hết hạn sớm; đo clock skew và sử dụng time source nhất quán với hệ lưu cache.

### 10.4. Chỉ số freshness cần được theo dõi

Không chỉ đếm cache hit: đo **fallbackAgeSeconds**, tỷ lệ vượt max-stale, số request bị trả UNKNOWN, phân bố freshness theo tenant và tỷ lệ clients tiếp tục thao tác dựa trên fallback.

## 11. Failure mode không chỉ là timeout và HTTP 500

Một downstream có thể **trả 200 nhưng sai**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "inventory": "lots",
  "quantity": -99999999
}
~~~

Nếu schema dự kiến **quantity >= 0** và status enum rõ, response trên phải được xem là **không hợp lệ**, không phải “dependency đã khỏe vì status=200”.

### 11.1. Validate response schema và semantic constraints

Phân biệt:

- Transport success: có HTTP 200.
- Protocol success: Content-Type và JSON parse được.
- Schema success: fields/kiểu dữ liệu hợp lệ.
- Domain success: giá trị phù hợp quy tắc, ví dụ currency đúng và quantity không âm.
- Freshness success: dữ liệu đủ mới cho operation.

Chỉ khi đủ các điều kiện liên quan, API mới được dùng response làm nguồn sự thật cho hành động nghiệp vụ.

### 11.2. Một số lỗi không nên retry

- **400/422 từ downstream:** request mapping có thể sai; retry nguyên trạng không sửa được.
- **401/403:** credential/scope sai; không bỏ auth để vượt.
- **404:** có thể là không tồn tại hợp lệ hoặc mismatch mapping; phải xem contract.
- **409:** xung đột nghiệp vụ cần xử lý domain.
- **429/503/504:** có thể retry có giới hạn nếu operation phù hợp, sau khi xét Retry-After/deadline/idempotency.
- **Malformed JSON/unknown schema:** thường là lỗi version/contract; không dùng như dữ liệu đúng.

### 11.3. Lỗi theo dữ liệu cụ thể

Một recommendation trả ID sản phẩm không tồn tại có thể được lọc bỏ nếu API chỉ hứa **gợi ý hợp lệ theo catalog** và có đủ item còn lại. Nhưng một item trong batch thanh toán trả lỗi không được âm thầm bỏ khỏi kết quả tổng rồi báo toàn batch thành công.

**Mức suy giảm phụ thuộc tính chất nghiệp vụ của từng item**, không chỉ “có một số dòng sai”.

## 12. Timeout budget: dành thời gian cho core và fallback

Một API có deadline 1 giây, nhưng gọi tuần tự 4 downstream mỗi nơi timeout 1 giây, là một thiết kế dễ tạo tail latency hơn 4 giây.

### 12.1. Lập ngân sách end-to-end

Ví dụ giới hạn thời gian:

~~~text
Client overall deadline:       1200 ms
Gateway + auth + network:       120 ms
Product Catalog (critical):     250 ms
Pricing (conditional):          200 ms
Recommendations (optional):     150 ms
Inventory (display-only):       150 ms
Response construction margin:   100 ms
Reserved jitter/safety:         230 ms
~~~

Đây là **budget minh họa**, không phải công thức bắt buộc. Các call có thể chạy song song khi an toàn; deadline của từng nhánh phải tính từ **overall deadline**, không cho mỗi retry reset lại thành timeout đầy đủ.

### 12.2. Deadline propagation

~~~text
remaining = overallDeadline - now
if remaining <= requiredResponseMargin:
    stop waiting for optional capability
else:
    childTimeout = min(capabilityTimeout, remaining - responseMargin)
~~~

Nếu Recommendations không đáp ứng trước deadline của nhánh tùy chọn, server có thể **cancel/ignore** call đó và trả core response. Nhưng phải bảo đảm tác vụ downstream có thể dừng hoặc kết quả đến muộn **không âm thầm ghi đè state/side effect**.

### 12.3. Không đợi optional feature tới phút cuối

Nếu Product Catalog hoàn tất sau 150ms nhưng Recommendations mất 900ms, API có thể tránh kéo dài latency khi Recommendations được xếp hạng optional. Một thiết kế linh hoạt có thể cho Recommendations budget 150ms và trả degraded nếu vượt, miễn hợp đồng không đòi complete response.

### 12.4. Hedging là kỹ thuật có chi phí

Gửi một request dự phòng tới replica khác khi request đầu chậm có thể giảm tail latency của **read-only idempotent** operations trong một số môi trường. Nhưng nó **tăng tải downstream**, không tự phù hợp cho POST/charge hoặc khi hệ thống đang quá tải. Chỉ áp dụng với policy, delay threshold và retry budget rõ.


## 13. Retry là một phần của ngân sách lỗi, không phải phản xạ mặc định

Khi Recommendations timeout, server có thể thử lại. Nhưng nếu nhiều tầng đều retry không phối hợp, một request gốc có thể tạo nhiều request tới downstream hơn dự kiến.

### 13.1. Retry amplification

Giả sử ba tầng trong chuỗi tích hợp đều có tối đa ba attempts:

~~~text
Client -> Gateway -> Product API -> Recommendations

Mỗi tầng có thể nhân số attempts.
3 * 3 * 3 = 27 downstream attempts trong trường hợp xấu.
~~~

Ví dụ 27 là mô hình đơn giản để thấy **nhân tải**; số thực tế phụ thuộc cách đếm retries/attempts và call path. Khi một dependency đã chậm, dội thêm requests có thể khiến nó càng quá tải.

### 13.2. Retry ownership và budget

Một chính sách tốt cần:

- Mỗi logical operation có **giới hạn tổng attempts** và deadline.
- Một tầng xác định rõ được retry lỗi gì, tránh SDK + gateway + service đều retry.
- Mỗi attempt sử dụng **thời gian còn lại của request gốc**, không tự reset timeout.
- Không retry side-effecting operation nếu không có idempotency/operation tracking tương ứng.
- Tôn trọng **Retry-After** và backoff có jitter khi phù hợp.
- Khi circuit breaker đang open, không cố retry phía sau breaker.

### 13.3. Exponential backoff và jitter

Ví dụ cho một capability đọc tùy chọn:

~~~text
attempt 1: ngay lập tức
attempt 2: sau 100-200ms ngẫu nhiên, nếu còn deadline
attempt 3: sau 200-400ms ngẫu nhiên, nếu còn deadline
sau đó: dùng fallback hoặc UNAVAILABLE theo policy
~~~

Con số chỉ minh họa. Nếu overall deadline là 300ms, không thể thử ba lần với tổng wait vượt deadline. **Jitter** làm giảm hiện tượng nhiều clients đồng loạt retry đúng một thời điểm.

### 13.4. GET và POST không cùng rủi ro retry

HTTP GET là phương thức safe/idempotent về intended effect, nhưng retries vẫn có thể gây tải và cần hạn chế. POST có thể commit side effect trước khi caller timeout.

**Idempotency-Key** có thể liên kết nhiều attempts của cùng business intent, nhưng chỉ an toàn khi backend thực sự ghi nhận/deduplicate operation. Một header tự đặt không làm POST tự trở nên idempotent.

### 13.5. Không retry những lỗi có nguyên nhân cố định

401/403 do credential/quyền sai, 400/422 do input không hợp lệ hoặc schema mapping sai thường không sửa được bằng cách gửi lại nguyên request. 429/503/504 có thể cần retry có điều kiện tùy request, TTL và policy.

## 14. Circuit breaker: ngừng gọi dependency đang hỏng

**Circuit breaker** hạn chế các lời gọi mới tới capability đang lỗi/chậm vượt ngưỡng, giúp tránh lãng phí và cho downstream có cơ hội hồi phục.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: lỗi/timeout vượt ngưỡng
    Open --> HalfOpen: hết khoảng nghỉ
    HalfOpen --> Closed: probe tốt theo policy
    HalfOpen --> Open: probe lỗi/chậm
~~~

### 14.1. Ba trạng thái

- **Closed:** request đi qua; cập nhật metrics và failure window.
- **Open:** chặn nhanh lời gọi mới, sử dụng fallback hoặc trả lỗi theo criticality.
- **Half-open:** chỉ cho một số lượng **probe giới hạn** thử lại trước khi mở toàn bộ traffic.

### 14.2. Ngưỡng minh họa

~~~text
minimumRequestsInWindow = 20
failureRateThreshold = 50%
slowCallThresholdMs = 250
openDurationSeconds = 10
halfOpenMaxProbes = 2
~~~

Không dùng những con số này như policy production chung. Breaker ở tuyến ít request không nên mở toàn bộ chỉ vì một request lỗi; cần minimum sample size và thống kê phù hợp.

### 14.3. Phân loại “lỗi” đúng ngữ nghĩa

- Timeout/connection reset/5xx do dependency có thể được tính là failure.
- 429 do quota/rate cần chính sách riêng, không tự là bằng chứng dependency đang hỏng.
- 400/422 thường liên quan request mapping/schema; cần sửa thay vì mở breaker che bug.
- 401/403 không được phép dẫn tới fallback bỏ authentication/authorization.
- HTTP 200 nhưng payload sai domain/schema có thể coi là capability failure.

### 14.4. Phạm vi breaker

Breaker có thể chia theo **dependency, operation class, region/failure domain** để tránh một provider gợi ý lỗi làm ngừng mọi truy vấn catalog. Nhưng quá nhiều breaker keys ngẫu nhiên cũng gây memory/cardinality explosion; chọn ranh giới có ý nghĩa.

### 14.5. Open breaker không tự tạo thành công

Nếu Recommendations optional, API có thể dùng cache hoặc UNAVAILABLE. Nếu capability critical, breaker open phải dẫn tới **lỗi, trạng thái pending hoặc quy trình nghiệp vụ đã thiết kế**, không được âm thầm chuyển critical thành optional.

## 15. Bulkhead: cô lập tài nguyên giữa các khả năng

Nếu Product API dùng chung 100 worker slots cho Catalog và Recommendations, khi Recommendations chậm có thể giữ hết 100 slots, làm Catalog vốn khỏe cũng không phản hồi.

**Bulkhead** chia pool/concurrency/queue theo dependency hoặc workload:

~~~mermaid
flowchart LR
    C["Requests"] --> A["Product API"]
    A --> CORE["Catalog pool: 30 slots"]
    A --> REC["Recommendations pool: 8 slots"]
    A --> INV["Inventory pool: 10 slots"]
    A --> G["Global admission limit"]
    REC -.-> S["Chậm: giới hạn ở 8 slots"]
    CORE -.-> P["Catalog vẫn có tài nguyên"]
~~~

### 15.1. Các cấp độ cô lập

- Separate thread/executor pools.
- Separate connection pools và giới hạn max in-flight.
- Semaphore tại dependency client.
- Queue có giới hạn theo capability/tenant.
- Process/container resource isolation khi cần.
- Global limit bổ sung để bảo vệ cả cluster.

### 15.2. Bounded queue và deadline

Giới hạn in-flight 8 nhưng queue vô hạn vẫn có thể làm memory và tail latency tăng không kiểm soát. Cần **max queued, max wait, cancellation, total deadline**. Với feature optional, có thể reject nhanh nhánh phụ thay vì giữ request core chờ.

### 15.3. Khác nhau giữa bulkhead, breaker và timeout

- **Timeout:** giới hạn thời gian chờ.
- **Bulkhead:** giới hạn tài nguyên đang dùng.
- **Circuit breaker:** ngừng dội request tới dependency có vấn đề.
- **Retry/backoff:** thử lại trong trường hợp tạm thời, nhưng có thể nhân tải.

Không một cơ chế đơn lẻ thay thế các cơ chế còn lại.

### 15.4. Fallback cũng có dependency và capacity

Nếu Recommendations lỗi rồi fallback đọc một shared database pool đang quá tải, fallback có thể làm Catalog chậm thêm. **Vẽ cả dependency graph của fallback**, đặt limit, cân nhắc failure domain độc lập và policy “fallback cũng hỏng”.

## 16. Load shedding và admission control khi toàn hệ thống quá tải

Khi CPU, DB pool, queue hoặc network đã sát capacity, API cần quyết định **có nên tiếp nhận request mới không**, thay vì nhận tất cả rồi timeout.

### 16.1. Ưu tiên core operation

Một thứ tự ưu tiên minh họa:

1. Xác thực, phân quyền và core đọc dữ liệu.
2. Hoàn tất business operations đã được commit/accepted trước đó.
3. Các request tương tác phù hợp fairness và SLO.
4. Recommendations/analytics optional.
5. Background batch exports có thể hoãn.

Thứ tự thật phụ thuộc nghiệp vụ và nghĩa vụ audit/thanh toán; không tự hạ ưu tiên một critical workflow chỉ vì không xuất hiện trực tiếp trên UI.

### 16.2. Shed optional work trước

~~~text
if globalLoadHigh:
    skip recommendations
    mark recommendations = UNAVAILABLE
else:
    attempt recommendations within optional timeout budget
~~~

Điều này có thể phù hợp dù Recommendation provider chưa lỗi: **giảm tiêu thụ tài nguyên phụ để bảo toàn core**. Cần metrics và hysteresis để tránh bật/tắt liên tục.

### 16.3. Công bằng giữa tenant

Một tenant gửi nhiều exports nặng có thể chiếm hết slots của tenant khác. Kết hợp per-tenant cap, global cap, weighted fairness và API rate limit. Không chỉ dựa vào IP vì NAT và proxy có thể gom nhiều callers hợp lệ.

### 16.4. Queue không vô hạn

Nếu tạo job và trả 202, server phải ghi bền vững intent và giữ queue trong capacity đã định. Khi queue đầy hoặc không thể cam kết xử lý, trả 429/503 theo policy thay vì báo “accepted” vô giới hạn.

## 17. Critical capability: fail closed khi thiếu quyền hoặc tính đúng đắn

### 17.1. Authorization không được fallback thành cho phép tất cả

Một anti-pattern nguy hiểm:

~~~text
try:
    permissions = authorizationService.check(user, resource)
catch timeout:
    permissions = ALLOW_ALL
~~~

Đây là **fail-open authorization**, có thể lộ dữ liệu. Một cached entitlement được xác minh, scoped và chưa hết TTL có thể là lựa chọn riêng nếu threat model/policy cho phép; nếu không, chỉ phục vụ dữ liệu công khai đã phân loại hoặc từ chối.

### 17.2. Inventory, pricing và payment cần bảo đảm đúng lúc commit

- Product page có thể hiển thị **availability=UNKNOWN**.
- Checkout cần inventory reservation thực sự nếu hợp đồng hứa đã giữ hàng.
- Giá thanh toán cuối phải được xác nhận theo quote/version/currency/tax policy.
- Payment timeout không tự chứng minh giao dịch đã thất bại.

Nếu không thể chứng minh các điều kiện critical, API không được trả state cuối **CONFIRMED/PAID**. Có thể dùng **PENDING** nếu workflow hỗ trợ và mô tả rõ.

### 17.3. Audit cũng có thể critical

Với giao dịch chịu yêu cầu kiểm toán, thiếu audit record có thể làm operation không được phép commit. **Transactional outbox** có thể lưu audit intent bền vững cùng mutation, nếu policy tuân thủ cho phép publish sau. Không bỏ hẳn audit bắt buộc rồi trả success.

### 17.4. Fail closed không đồng nghĩa mọi trường hợp trả 500

Có thể trả 403 khi không có quyền, 503 khi không thể xác minh phụ thuộc, hoặc 202 khi đã tiếp nhận bền vững một pending operation hợp lệ. Mục tiêu là **không cấp quyền/commit sai** trong khi response vẫn có error contract nhất quán.

## 18. Unknown outcome của thao tác ghi: rủi ro lớn nhất khi fallback sai

Giả sử Orders API gọi Payment provider:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant P as Payment Provider
    C->>O: POST /payments, Idempotency-Key K1
    O->>P: Authorize payment, reference K1
    P->>P: Có thể đã ghi nhận payment
    P--xO: Response mất hoặc timeout
    Note over O: Outcome chưa xác định
    O-->>C: PENDING/unknown outcome theo contract
    O->>P: Reconcile theo provider reference
    P-->>O: Trạng thái có thẩm quyền
~~~

**Timeout nghĩa là không nhận được kết quả đúng hạn, không chứng minh provider chưa commit.**

### 18.1. Không phát sinh thanh toán thứ hai

Một retry với provider reference/idempotency key **mới** có thể tạo một giao dịch thứ hai. Cần business operation ID bền vững, mapping provider reference ổn định và API cho tra cứu trạng thái.

### 18.2. Các trạng thái domain

~~~text
RECEIVED
  -> PENDING_PROVIDER
  -> SUCCEEDED
  -> FAILED_CONFIRMED
  -> REQUIRES_RECONCILIATION
~~~

Một số quy trình chuyển từ REQUIRES_RECONCILIATION sang SUCCEEDED hoặc FAILED_CONFIRMED sau webhook/reconciliation. **Không gắn FAILED nếu mới chỉ biết timeout**.

### 18.3. Idempotency-Key và resource version làm hai việc khác nhau

Idempotency deduplicate **attempts của cùng một intent**; version/If-Match bảo vệ tài nguyên trước **nhiều intent cạnh tranh**. Cả hai có thể cần thiết, nhất là khi hai workers cùng xử lý payment webhook và API request.

### 18.4. Duplicate webhook

Webhook có thể được gửi nhiều lần hoặc tới không theo thứ tự mong đợi. Consumer cần xác minh nguồn/signature, quyền/tenant, deduplicate bằng event ID và cập nhật trạng thái theo state machine/transaction. Không cho SUCCEEDED -> FAILED ngược lại chỉ vì một event cũ đến muộn.

### 18.5. Lựa chọn HTTP khi provider timeout

Nếu không thể accept operation bền vững và core đang unavailable, 503 có thể phù hợp. Nếu operation đã được lưu và sẽ tiếp tục đối soát, 202 có thể phù hợp. **Không trả 200 với kết quả cuối thành công khi mới chỉ gửi request tới provider**.

## 19. 202 Accepted và operation resource khi xử lý sau

Một API đã xác thực caller, kiểm tra quyền và ghi bền vững intent:

~~~http
POST /v1/orders/ord_42:confirm HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: confirm-ord42-20261127
Content-Type: application/json

{"requestedBy":"user_42"}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_42
Content-Type: application/json
Retry-After: 5

{
  "operationId": "op_42",
  "state": "PENDING",
  "statusUrl": "/v1/operations/op_42",
  "acceptedAt": "2026-11-27T09:00:00Z"
}
~~~

### 19.1. 202 chỉ là accepted, không phải SUCCEEDED

Client có thể theo dõi:

~~~http
GET /v1/operations/op_42 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Khi vẫn chờ:

~~~json
{
  "operationId": "op_42",
  "state": "PENDING",
  "result": null
}
~~~

Khi hoàn tất:

~~~json
{
  "operationId": "op_42",
  "state": "SUCCEEDED",
  "result": {
    "orderId": "ord_42",
    "status": "CONFIRMED"
  }
}
~~~

Khi thất bại đã xác nhận:

~~~json
{
  "operationId": "op_42",
  "state": "FAILED",
  "error": {
    "code": "INVENTORY_NOT_AVAILABLE",
    "retryable": false
  }
}
~~~

**GET operation có HTTP 200** là đọc trạng thái thành công; **business operation** vẫn có thể đang PENDING hoặc FAILED.

Trong ví dụ trả **202**, **Retry-After: 5** chỉ là hướng dẫn thời điểm client nên poll lại theo hợp đồng API; **không bảo đảm operation sẽ hoàn tất trong 5 giây**. Client vẫn cần deadline, backoff và giới hạn số lần kiểm tra trạng thái.

### 19.2. Worker không dùng access token của user đã hết hạn

Lưu actor, tenant, intent và policy version trong operation record có kiểm soát, worker dùng service identity và kiểm tra entitlement khi cần. Khi caller tải kết quả, **xác thực và phân quyền lại theo request hiện tại**.

### 19.3. Queue phải có capacity, TTL và cơ chế đối soát

Nếu dependency down kéo dài, backlog tăng. Cần giới hạn max pending, tuổi tối đa, tenant quota, cancellation, DLQ/reconciliation và cơ chế từ chối khi không thể đảm bảo accept bền vững.

### 19.4. Idempotent tạo job

Nếu client gửi lại cùng Idempotency-Key + payload, hệ thống nên liên kết với **cùng operation** theo contract, không tạo ba jobs rồi báo ba lần accepted. Nếu cùng key nhưng payload khác, từ chối với conflict code rõ ràng.


## 20. Outbox, inbox và message delivery khi đường tích hợp bị gián đoạn

Một đơn hàng đã tạo trong database cần gửi event **OrderCreated** đến Shipping. Nếu message broker down đúng thời điểm commit, cách “INSERT order rồi publish event” không có bảo vệ có thể làm **đơn đã có nhưng không bao giờ được gửi đi**.

### 20.1. Transactional outbox

~~~text
BEGIN TRANSACTION
    INSERT orders (...)
    INSERT outbox(event_id, aggregate_id, event_type, payload)
COMMIT

Outbox publisher:
    đọc event chưa publish
    publish theo retry/backoff có giới hạn
    đánh dấu published sau acknowledgement
~~~

Điều kiện: **mutation của order và outbox insert nằm trong cùng transaction có thẩm quyền**. Nếu insert event intent thất bại, transaction không được commit một nửa khi policy yêu cầu atomicity.

### 20.2. Outbox không tự đảm bảo exactly-once end-to-end

Publisher có thể publish thành công rồi crash trước khi đánh dấu đã gửi. Broker hoặc consumer có thể nhận event nhiều lần. Do đó cần **stable eventId**, inbox/dedup hoặc idempotent handler, state machine và provider idempotency khi side effect ở hệ thống khác.

**Outbox thường giúp giữ event intent bền vững; nó không có nghĩa mọi downstream đã hoàn tất lúc upstream trả 201.**

### 20.3. Event lag là một trạng thái suy giảm

Nếu API trả 201 khi order và outbox đã commit nhưng Shipping chưa nhận event, hợp đồng phải nói **201 nghĩa đơn đã được tạo**, không nhất thiết “đã được nhà vận chuyển chấp nhận”. Cần trạng thái **PENDING_DISPATCH**, **DISPATCHED** hoặc **FAILED_DELIVERY** theo domain.

### 20.4. Schema compatibility của backlog

Khi broker gián đoạn lâu, event được tạo ở phiên bản cũ có thể gửi sau khi consumer đã deploy phiên bản mới. Cần event schema versioning, backward compatibility, thời hạn event và quy trình xử lý unknown/poison messages.

## 21. Trạng thái Healthy, Degraded, Unavailable và Recovering

Một service không chỉ có **UP/DOWN**.

~~~mermaid
stateDiagram-v2
    [*] --> Healthy
    Healthy --> Degraded: optional capability lỗi
    Healthy --> Unavailable: core capability lỗi
    Degraded --> Unavailable: mất core guarantee
    Degraded --> Recovering: dependency bắt đầu phục hồi
    Unavailable --> Recovering: có thể chạy probe
    Recovering --> Healthy: ổn định đủ thời gian
    Recovering --> Degraded: chỉ một phần phục hồi
    Recovering --> Unavailable: lỗi tái phát
~~~

### 21.1. Healthy

Các capabilities theo hợp đồng đáp ứng SLO. Không có nghĩa từng request tuyệt đối không lỗi.

### 21.2. Degraded

Core API vẫn phục vụ được với **partial/fallback contract**. Ví dụ Catalog đang hoạt động, Recommendations được tắt; response vẫn có ý nghĩa rõ.

### 21.3. Unavailable

Một core guarantee không còn thực hiện được: ví dụ không xác minh được quyền cho dữ liệu private hoặc không thể commit/accept an toàn checkout.

### 21.4. Recovering

Một số probes đã thành công nhưng chưa đủ bằng chứng dependency nhận được toàn tải. Có thể:

- Giới hạn half-open probe traffic.
- Tăng dần concurrency và rate.
- Tái kiểm tra schema/freshness của kết quả mới.
- Drain queue trong mức năng lực thật, không flood ngay.
- Giám sát latency/error rate và fallback ratio.

### 21.5. Hysteresis chống flapping

Một successful probe chưa đủ mở lại tất cả traffic. Dùng minimum samples, hold-down period, progressive ramp-up và ngưỡng chuyển trạng thái có độ ổn định.

### 21.6. Health phải theo operation

**GET /products** có thể Healthy trong khi **POST /orders** Unavailable. Health dashboard và runbook cần thể hiện theo capability/operation, tránh một cờ toàn service khiến người dùng hiểu sai.

## 22. Liveness, readiness và dependency health

### 22.1. Liveness

Trả lời: tiến trình có còn hoạt động và cần restart không? Nếu Recommendations lỗi nhưng Product API còn phục vụ core, liveness không nên tự fail rồi tạo vòng restart vô ích.

### 22.2. Readiness

Trả lời: instance có tiếp nhận được traffic mà router dự kiến gửi không? Mất DB pool critical có thể làm readiness fail; optional dependency down vẫn có thể readiness=true nếu endpoint hỗ trợ partial an toàn.

### 22.3. Capability health

Một internal status:

~~~json
{
  "service": "product-api",
  "state": "DEGRADED",
  "capabilities": {
    "catalog": "AVAILABLE",
    "pricing": "AVAILABLE",
    "recommendations": "UNAVAILABLE",
    "inventoryDisplay": "STALE_FALLBACK"
  }
}
~~~

Đây là schema minh họa. Public health endpoint không nên tiết lộ hostname nội bộ, DB IP, tenant, secret hoặc deployment IDs nhạy cảm.

### 22.4. Health checks không nên tự gây tải lớn

Nếu mỗi probe gọi mọi downstream quá thường xuyên, sự cố có thể bị khuếch đại bởi chính probes. Có thể dùng passive signals, cached health state, active probes có giới hạn và phân biệt local liveness với downstream health.

### 22.5. Readiness có thể khác nhau theo loại request

Một instance có thể đủ năng lực xử lý GET degraded nhưng không đủ năng lực checkout. Có thể route theo operation/capability nếu kiến trúc hỗ trợ, hoặc giữ readiness chung và trả lỗi tương ứng ở endpoint không còn available.

## 23. Observability: đo cả 200 đã suy giảm

Nếu API trả **200** dù Recommendations down nhiều giờ, dashboard chỉ theo HTTP 5xx sẽ báo xanh trong khi trải nghiệm người dùng đã suy giảm.

### 23.1. Chỉ số theo capability và tác động

| Nhóm | Chỉ số |
| --- | --- |
| Core availability | Requests đáp ứng core guarantee |
| Full-feature availability | Requests đủ các capability đã yêu cầu |
| Degradation ratio | Responses có trạng thái PARTIAL |
| Fallback | Last-known-good/static/omit counts |
| Freshness | Age p50/p95/p99; fallback quá max stale |
| Dependency | Timeout, invalid schema, 429/5xx, latency |
| Circuit breaker | Open duration, trip count, probe result |
| Bulkhead | In-flight, queue depth, rejection, wait time |
| Retry | Attempts per request, retry amplification |
| Async | Pending age, completion rate, DLQ/reconciliation backlog |
| Correctness | Duplicate charge prevention, unknown outcomes |
| Recovery | Time degraded, queue drain, re-fail frequency |
| Client UX | Checkout success, lỗi tính năng, conversion |

### 23.2. Log quyết định fallback

~~~json
{
  "event": "degradation_decision",
  "route": "GET /v1/products/{id}",
  "requestId": "req_prod_42",
  "capability": "recommendations",
  "decision": "STALE_FALLBACK",
  "reasonCategory": "DEPENDENCY_TIMEOUT",
  "fallbackAgeSeconds": 300,
  "policyId": "recommendations-display-v1",
  "responseStatus": 200
}
~~~

Không log raw Authorization, payment data, PII hoặc toàn bộ request body. Metrics labels dùng route template, reason category và operation class, tránh userId/orderId/token từng giá trị gây cardinality cao.

### 23.3. Distributed tracing

Trace có thể cho thấy Catalog hoàn tất sau 50ms, Recommendations timeout 150ms, fallback cache hit sau 2ms và Product API trả 200 PARTIAL sau 220ms. Tránh đưa secret, PII, raw token hoặc internal stack vào spans được chia sẻ rộng.

### 23.4. SLO cần phân biệt core và full-feature

~~~text
coreAvailability =
    requests đạt core guarantee / eligible requests

fullFeatureAvailability =
    requests đầy đủ các capability yêu cầu / eligible requests

degradedResponseRatio =
    responses có degraded marker / eligible responses

fallbackWithinFreshness =
    fallback không quá tuổi cho phép / fallback requests
~~~

Đây là **mô hình metrics khái niệm**, không phải standard name bắt buộc. Cần xác định eligible requests (ví dụ lỗi 400 của client có tính vào availability SLO không) và không chỉ dựa vào 2xx/5xx vì có **200 degraded**, **202 pending**.

### 23.5. Cảnh báo theo tác động

Nhiều fallback 200 có thể cần alert vì tính năng giảm chất lượng; một số 5xx upstream rất ngắn có thể chưa đáng page nếu core vẫn đáp ứng. Xem **error budget burn, degraded duration, business correctness, backlog age và user impact**.

## 24. Quyền riêng tư, bảo mật và compliance của fallback

### 24.1. Personalized cache có thể lộ dữ liệu chéo user

Nếu recommendations của user A dựa trên lịch sử mua hàng, cache key chỉ chứa productId có thể trả thông tin riêng tư cho user B. Cần tenant/principal/entitlement/personalization scope trong key và authorization tại request hiện tại, không coi cache hit là bằng chứng quyền.

### 24.2. Provider dự phòng phải nằm trong trust boundary được phép

Khi provider A lỗi, không tự gửi PII, địa chỉ, credential hoặc raw bearer token sang provider B chưa được duyệt. Cần data processing contract, giới hạn dữ liệu và resource-specific credential.

### 24.3. Stale cache và quyền đã thu hồi

User có thể mất quyền sau khi một snapshot được cache. Không dùng dữ liệu cũ để vượt kiểm tra entitlement hiện tại; nếu không có cơ chế quyền an toàn theo policy, fail closed hoặc chỉ phục vụ public data đã tách khỏi tài nguyên nhạy cảm.

### 24.4. Error contract không tiết lộ nội bộ

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/capability-unavailable",
  "title": "Chức năng tạm không sẵn sàng",
  "status": 503,
  "code": "CAPABILITY_UNAVAILABLE",
  "requestId": "req_42"
}
~~~

Không công bố DB hostname/IP, internal stack, provider secret hoặc tenant khác trong body lỗi. Public response chỉ cần thông tin hành động thích hợp, còn nguyên nhân sâu thuộc logs có phân quyền.

### 24.5. Data residency và retention

Fallback sang region/provider khác có thể vượt giới hạn data residency hoặc retention của tenant. Không ưu tiên availability hơn ranh giới hợp đồng/bảo mật khi xử lý dữ liệu nhạy cảm.


## 25. Tương thích khi bổ sung degraded mode cho API hiện hữu

### 25.1. Một field từng là array không thể đột ngột thành null

Contract cũ:

~~~json
{
  "product": {"id": "prod_42"},
  "recommendations": [{"id": "prod_57"}]
}
~~~

Khi Recommendations lỗi, trả **recommendations=null** có thể làm client cũ crash nếu luôn coi nó là array. **Graceful degradation có thể là breaking change**, ngay cả khi URI và HTTP status vẫn giữ nguyên.

### 25.2. Chiến lược migration

- Opt-in format bằng API version hoặc media type phù hợp.
- Thêm **recommendationsStatus** nếu schema cũ cho phép extension và không làm sai nghĩa mảng.
- Nếu không thể biểu diễn partial an toàn trong contract cũ, trả lỗi toàn request thay vì success giả.
- Nâng SDK, cung cấp mẫu full/degraded/error và thông báo migration.
- Phân biệt **not requested**, **available empty** và **unavailable** theo schema.

### 25.3. Không đổi nghĩa state machine

Nếu **CONFIRMED** từng bảo đảm đã giữ tồn kho và thanh toán, không nới thành “sẽ xác nhận sau”. Dùng **PENDING** hoặc operation resource riêng và version hóa contract/event nếu cần.

### 25.4. Feature flags cần ownership

Flag tắt recommendations khi sự cố phải có owner, quyền thay đổi, runbook, audit, default an toàn nếu config service lỗi, test cả on/off, metrics degraded, rollback và kế hoạch xóa flag khi không cần.

### 25.5. Stale price không tự biến thành live price

Một timestamp **asOf** không đủ biến giá cũ thành giá cuối hợp lệ để charge. Checkout cần authoritative quote/price hoặc trả lỗi nếu không có dữ liệu đáp ứng domain rule.

## 26. Pseudocode orchestration với deadline và fallback

~~~typescript
type Capability<T> =
  | { state: "AVAILABLE"; value: T }
  | { state: "STALE_FALLBACK"; value: T; asOf: string }
  | { state: "UNAVAILABLE"; value: null };

async function getProductPage(
  productId: string,
  auth: VerifiedAuthContext,
  deadline: Deadline
) {
  const product = await catalog.getVisibleProduct(
    productId,
    auth,
    deadline.child("catalog")
  );

  // Không có core resource hoặc quyền: không được tự trả 200.
  if (!product) throw new ProductNotFoundOrNotVisible();

  // Optional capability có budget, breaker, bulkhead và cache policy.
  const recommendations: Capability<ProductSummary[]> =
    await policy.evaluateOptional({
      name: "recommendations",
      deadline: deadline.child("recommendations"),
      live: () => recommender.getRecommendations(productId, auth),
      fallback: () => safeCache.getAuthorizedRecommendations(
        productId, auth
      ),
      maxStaleSeconds: 600
    });

  return {
    product,
    extensions: { recommendations },
    degradation: {
      state: recommendations.state === "AVAILABLE" ? "FULL" : "PARTIAL"
    }
  };
}
~~~

Đây là **pseudocode kiến trúc**, không phải mã production sẵn dùng. Cần implementation cho deadline, breaker, bulkhead, cancellation, auth-aware cache, schema validation và policy resolution.

### 26.1. Không catch mọi lỗi rồi biến thành UNAVAILABLE

- Timeout/503 ở Recommendations optional có thể fallback.
- 400/422 do mapping code sai cần cảnh báo bug và sửa contract.
- 401/403 không được bypass quyền.
- Response sai schema không phải dữ liệu hợp lệ.
- Cache quá tuổi hoặc khác tenant không được dùng.
- Exception làm sai core state không được che bằng 200.

### 26.2. Parallel calls chỉ khi an toàn

Có thể thực hiện các capability độc lập song song để giảm latency nhưng không forward PII trước khi authenticate hoặc tạo side effects khi chưa authorize. Các nhánh optional phải được cancel/ignore theo end-to-end deadline.

### 26.3. Fallback không phải nguồn authoritative

Cached snapshot dùng để hiển thị không tự được phép ghi ngược lên database hiện hành nếu thiếu reconciliation, version check và domain owner policy.

## 27. OpenAPI 3.1 cho full/degraded/error contracts

~~~yaml
openapi: 3.1.0
info:
  title: Product and Order Integration API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Product:
      type: object
      required: [id, name]
      properties:
        id:
          type: string
        name:
          type: string
    ProductSummary:
      type: object
      required: [id]
      properties:
        id:
          type: string
    RecommendationsCapability:
      type: object
      required: [state, items]
      properties:
        state:
          type: string
          enum: [AVAILABLE, STALE_FALLBACK, UNAVAILABLE]
        items:
          type: [array, 'null']
          items:
            $ref: '#/components/schemas/ProductSummary'
        asOf:
          type: string
          format: date-time
          description: Có khi state là STALE_FALLBACK.
    ProductPage:
      type: object
      required: [product, extensions, degradation]
      properties:
        product:
          $ref: '#/components/schemas/Product'
        extensions:
          type: object
          required: [recommendations]
          properties:
            recommendations:
              $ref: '#/components/schemas/RecommendationsCapability'
        degradation:
          type: object
          required: [state, unavailableCapabilities]
          properties:
            state:
              type: string
              enum: [FULL, PARTIAL]
            unavailableCapabilities:
              type: array
              items:
                type: string
    OperationStatus:
      type: object
      required: [operationId, state]
      properties:
        operationId:
          type: string
        state:
          type: string
          enum: [PENDING, SUCCEEDED, FAILED, REQUIRES_RECONCILIATION]
        result:
          type: [object, 'null']
        error:
          type: object
          properties:
            code:
              type: string
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        action:
          type: string
paths:
  /v1/products/{productId}:
    get:
      summary: Đọc sản phẩm, recommendations có thể unavailable.
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: productId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Core product hợp lệ, có thể PARTIAL.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProductPage'
        '401':
          description: Thiếu hoặc sai credential.
        '403':
          description: Không đủ quyền.
        '404':
          description: Không có product khả dụng.
        '503':
          description: Core capability không sẵn sàng.
          headers:
            Retry-After:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
  /v1/orders/{orderId}:confirm:
    post:
      summary: Đề nghị xác nhận đơn, hỗ trợ xử lý async.
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
      responses:
        '202':
          description: Đã nhận bền vững, chưa hoàn tất.
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OperationStatus'
        '409':
          description: Xung đột trạng thái nghiệp vụ.
        '429':
          description: Quá hạn mức caller.
        '503':
          description: Không thể tiếp nhận an toàn.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
~~~

### 27.1. State và data phải được ràng buộc bằng contract

- **AVAILABLE**: items là array, có thể rỗng thật.
- **STALE_FALLBACK**: items là array và asOf bắt buộc.
- **UNAVAILABLE**: items=null, không phải kết quả empty.

Chỉ khai enum trong OpenAPI không tự ràng buộc các quan hệ trên. Nếu cần validation máy đọc được, mô tả các nhánh bằng JSON Schema tương ứng theo khả năng OAS 3.1.

### 27.2. OpenAPI không tự thực thi resilience

Schema không tự bảo đảm cache đúng tenant/freshness, breaker/bulkhead cô lập lỗi, 202 được ghi bền vững, operation dedup hay recovery backlog. Cần implementation, contract tests, load tests và fault injection.


## 28. Thực hành HTTP với curl: quan sát full, partial và unavailable

Các URL **api.example.test** là địa chỉ giả để minh họa. Khi thực hành, dùng môi trường staging/lab được phép, không tạo tình trạng quá tải production để “thử xem fallback có hoạt động không”.

### 28.1. Đọc Product API

~~~bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/products/prod_42'
~~~

Khi mọi capability cần thiết hoạt động, response có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "product": {
    "id": "prod_42",
    "name": "Bình nước giữ nhiệt"
  },
  "extensions": {
    "recommendations": {
      "state": "AVAILABLE",
      "items": [
        {"id": "prod_57"}
      ]
    }
  },
  "degradation": {
    "state": "FULL",
    "unavailableCapabilities": []
  }
}
~~~

### 28.2. Kiểm tra partial response

Khi Recommendations không sẵn sàng và API không có cache hợp lệ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "product": {
    "id": "prod_42",
    "name": "Bình nước giữ nhiệt"
  },
  "extensions": {
    "recommendations": {
      "state": "UNAVAILABLE",
      "items": null
    }
  },
  "degradation": {
    "state": "PARTIAL",
    "unavailableCapabilities": ["recommendations"]
  }
}
~~~

Client có thể hiển thị tên sản phẩm và ẩn phần gợi ý. **Không hiển thị “không có sản phẩm gợi ý nào” như một sự thật đã được xác định** nếu state là UNAVAILABLE.

### 28.3. Khi core Catalog không sẵn sàng

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/capability-unavailable",
  "title": "Không thể cung cấp thông tin sản phẩm hiện tại",
  "status": 503,
  "code": "CAPABILITY_UNAVAILABLE"
}
~~~

Một client tốt không parse lỗi 503 thành Product JSON rồi hiển thị một sản phẩm giả. Nó tôn trọng Retry-After nếu hợp lệ, có retry budget, hoặc đưa trải nghiệm lỗi phù hợp.

### 28.4. Tạo operation bất đồng bộ

~~~bash
curl -i -X POST \
  'https://api.example.test/v1/orders/ord_42:confirm' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: confirm-ord42-20261127' \
  --data '{"requestedBy":"user_42"}'
~~~

Nếu trả **202**, client lấy **Location/statusUrl** và theo dõi operation. Nếu response bị mất, client dùng cùng business intent/idempotency key hoặc tra cứu operation theo contract, không tạo một lệnh confirm mới chỉ để “thử lại”.

### 28.5. Curl exit code khác HTTP status

Curl có thể hoàn tất transfer với exit code 0 khi nhận HTTP 503 nếu không bật chế độ fail. Test phải assert **status/headers/Content-Type/body semantics**, không chỉ process exit code.

Dùng verbose/trace thận trọng vì có thể in **Authorization**, cookies, query parameters hoặc thông tin nội bộ. Redact trước khi đưa log vào ticket.

## 29. Runbook chuyển vào và thoát khỏi degraded mode

Một runbook khi Recommendations provider outage:

1. **Khoanh vùng:** provider, region, tenant, operation class và thời điểm.
2. **Kiểm chứng core:** Catalog, Pricing, Authorization còn đáp ứng hợp đồng không?
3. **Bật policy đã duyệt:** breaker, feature flag hoặc fallback, không tạo response schema mới tùy hứng.
4. **Bảo vệ năng lực:** timeout, bulkhead, retry budget, bounded queues.
5. **Xác minh fallback:** freshness, cache tenant/permission, content correctness.
6. **Theo dõi user impact:** degraded ratio, core SLO, UI feature unavailable, support tickets.
7. **Kiểm tra pending workflows:** queue age, unknown payment outcomes, outbox backlog và DLQ.
8. **Probe phục hồi hạn chế:** half-open rồi ramp-up concurrency.
9. **Đối soát:** side effects, duplicate events, stale data, operation state.
10. **Kết thúc:** gỡ degraded mode sau ổn định đủ thời gian và hoàn tất postmortem.

### 29.1. Không mở toàn tải khi chỉ có một probe xanh

Provider vừa phục hồi có thể chưa chịu nổi backlog + live traffic. Giới hạn tốc độ drain queue, ưu tiên các operation cần đối soát, theo dõi p99 latency và error rate.

### 29.2. Unknown outcomes phải có owner và thời hạn xử lý

Một payment **REQUIRES_RECONCILIATION** cần alert/owner, stable reference, cách query provider và bước xử lý cuối. Không để tồn tại vô thời hạn hoặc đổi thành FAILED theo cảm tính.

### 29.3. Thông báo đối tác theo đúng contract

Nếu sự cố kéo dài, có thể cần status page/service notice theo chính sách. Công bố phạm vi tính năng bị ảnh hưởng, hành vi API và cách client tiếp tục an toàn; chỉ cung cấp thời điểm phục hồi dự kiến khi có căn cứ, không lộ cấu trúc nội bộ nhạy cảm.

### 29.4. Học từ sự cố

Sau recovery, đánh giá:

- Core có thực sự giữ được dữ liệu đúng không?
- Fallback có trả stale quá TTL hoặc sai tenant không?
- Retry/queue có khuếch đại lỗi không?
- Có operation/payment bị ghi trùng hoặc mất không?
- Client có bị crash do null/unknown enum không?
- Probe/hysteresis có giảm flapping không?
- Runbook cần thay đổi ranh giới criticality hay monitoring không?

## 30. Ma trận 60 trường hợp kiểm thử suy giảm chức năng

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Tất cả dependencies khỏe | 200 FULL, mọi capability theo contract |
| 2 | Recommendations timeout | 200 PARTIAL nếu optional, không ảnh hưởng core |
| 3 | Recommendations trả tập rỗng hợp lệ | AVAILABLE, items=[], không đánh dấu UNAVAILABLE |
| 4 | Recommendations trả 200 nhưng JSON sai | Không coi là dữ liệu hợp lệ; fallback/alert |
| 5 | Recommendations trả enum không biết | Không dùng dữ liệu mà không validation |
| 6 | Catalog unavailable | Không bịa product core; trả lỗi phù hợp |
| 7 | Pricing unavailable khi chỉ display giá ước tính | Chỉ hiển thị theo policy có nhãn/timestamp |
| 8 | Pricing unavailable khi checkout | Không charge theo giá không được xác nhận |
| 9 | Inventory timeout khi hiển thị | Có thể UNKNOWN nếu contract cho phép |
| 10 | Inventory timeout khi reserve | Không trả order CONFIRMED giả |
| 11 | Payment timeout sau khi gửi request | Outcome UNKNOWN/PENDING, không tự FAILED |
| 12 | Payment thành công nhưng response mất | Reconciliation theo provider reference |
| 13 | Retry payment cùng idempotency key | Không tạo charge trùng |
| 14 | Retry payment bằng key khác cho cùng intent | Policy ngăn hoặc phát hiện duplicate |
| 15 | Webhook payment bị gửi hai lần | Dedup/idempotent state transition |
| 16 | Event cũ đến sau event mới | Không ghi lùi trạng thái thành sai |
| 17 | Authorization service timeout | Không fail-open để đọc private data |
| 18 | User bị thu hồi quyền khi cache còn item | Không dùng stale entitlement trái policy |
| 19 | Personalized fallback cache thuộc user khác | Không cross-user data leak |
| 20 | Cache fallback thuộc tenant khác | Không cross-tenant data leak |
| 21 | Fallback vừa dưới max stale | STALE_FALLBACK với asOf đúng và còn trong giới hạn tuổi |
| 22 | Fallback quá max stale | UNAVAILABLE/503 theo criticality |
| 23 | Chỉ refresh mốc cache access, không refresh sourceAsOf | Không làm tuổi dữ liệu trẻ lại sai |
| 24 | Static fallback chứa sản phẩm đã bị hạn chế | Lọc bỏ theo policy hoặc không dùng |
| 25 | Alternate provider chưa được phê duyệt | Không chuyển PII/token sang provider đó |
| 26 | Alternate provider trả schema khác | Mapping/validation, không tự thành success |
| 27 | Dependency trả HTTP 429 | Retry/backoff theo quota và budget, không flood |
| 28 | Dependency trả HTTP 503 | Backoff/Retry-After khi operation an toàn |
| 29 | Dependency trả 401/403 | Không bypass auth, không retry vô hạn |
| 30 | Optional call vượt deadline | Dừng chờ, core response đúng |
| 31 | Toàn request hết deadline | Không tiếp tục chờ optional hoặc chạy side effect muộn trái policy |
| 32 | Ba tầng cùng retry | Test phát hiện retry amplification |
| 33 | Retry có jitter khi outage đồng loạt | Không tạo synchronized storm quá policy |
| 34 | Breaker closed với dependency khỏe | Calls đi qua, metrics đúng |
| 35 | Breaker open khi lỗi vượt ngưỡng | Chặn nhanh, fallback theo criticality |
| 36 | Breaker half-open | Probe giới hạn, không mở toàn tải ngay |
| 37 | Một request lỗi tại tenant A | Không mở breaker của tenant B không liên quan nếu policy tách |
| 38 | Recommendations chậm giữ nhiều slots | Bulkhead bảo vệ Catalog capacity |
| 39 | Bounded queue đầy | Reject có kiểm soát, không memory blowup |
| 40 | Optional request bị cancel | Giải phóng slot/cancellation state đúng |
| 41 | Core overload toàn cluster | Load shedding/503 đúng; không giả 200 |
| 42 | Async 202 khi job record đã commit | Có operation ID bền vững, status endpoint |
| 43 | Async queue không thể ghi bền vững | Không trả 202 giả |
| 44 | Client retry POST 202 cùng key | Không tạo operation trùng |
| 45 | Worker crash sau accept | Job có recovery/reconciliation |
| 46 | Job chạy sau access token hết hạn | Không dùng token user cũ, GET reauthorize |
| 47 | Outbox insert fail trong business transaction | Không commit mutation mà mất event intent |
| 48 | Outbox publish xong rồi worker crash | Event có thể lặp, consumer dedup |
| 49 | Broker down, event backlog tăng | Queue age, capacity, DLQ được giám sát |
| 50 | Backlog cũ có event schema version cũ | Consumer backward compatibility đúng |
| 51 | Dependency recovery với backlog lớn | Ramp-up/drain có giới hạn, không sập lại |
| 52 | Healthy/Degraded flapping | Hysteresis và probe policy hoạt động |
| 53 | Only optional capability down | Liveness/readiness theo contract không restart vô ích |
| 54 | Core dependency down | Readiness/operation availability đúng |
| 55 | Response 200 PARTIAL | Metrics degraded ratio tăng dù HTTP 5xx không tăng |
| 56 | Public 503 error body | Không lộ stack, internal host, secret, tenant |
| 57 | Gateway 502/504 trả HTML | Client fallback theo status/Content-Type |
| 58 | Client cũ gặp recommendations=null | Compatibility test/migration, không crash |
| 59 | Feature flag degraded bật/tắt | Audit, observability và rollback đúng |
| 60 | Fallback qua region khác vi phạm data residency | Không dùng dù tăng availability |

**Ghi chú:** Các enum, status và giới hạn tuổi trong ma trận là những điều cần được thống nhất trong hợp đồng cụ thể; test phải bám schema, không tự tạo thêm biến thể tên trạng thái.

### 30.1. Contract tests khác resilience tests

**Contract tests** xác minh status, schema, required/optional fields, state enum, timestamps, error codes và hành động client.

**Integration tests** dùng dependency stub hoặc test provider để mô phỏng timeout, 429, 503, malformed JSON, stale cache, failover và authorization.

**Load tests** đo nhiều concurrent requests, memory, bounded queue, breaker, retry budget, p95/p99 và sự công bằng giữa tenant.

**Chaos tests** mô phỏng network partition, dependency restart, slow responses, broker outage, cache eviction, clock skew và rollout khi service đang degraded.

### 30.2. Các thuộc tính cần kiểm thử trên domain

~~~text
if coreCapabilityUnavailable and no durable async workflow:
    do not report core business SUCCEEDED

if recommendationsState == UNAVAILABLE:
    recommendationsItems must not be interpreted as empty result

if staleFallbackUsed:
    sourceAsOf must be present
    age(sourceAsOf) <= maxStalePolicy

if authorizationNotVerified:
    do not disclose protected data

if paymentOutcomeUnknown:
    do not create a new payment intent while reconciling old one

if operationState == SUCCEEDED:
    critical domain invariants must hold
~~~

Đây là **pseudocode các invariant**, không phải công thức áp dụng đồng nhất cho mọi loại API. Phải chuyển thành assertions trên **storage, side effects, response và logs**, không chỉ status HTTP.

### 30.3. Stop conditions của fault injection

Không thực hiện thử lỗi trong production một cách tùy tiện. Với staging có sự cho phép, định nghĩa thời lượng, tải tối đa, ranh giới mạng, tenant thử nghiệm, dữ liệu giả, rollback và stop conditions khi downstream/DB dùng chung bắt đầu bị ảnh hưởng.

## 31. Bài tập tình huống: Recommendations lỗi, Inventory chậm, Payment timeout

**Bối cảnh:** Một client muốn hiển thị sản phẩm rồi xác nhận đơn. Trong cùng một sự cố:

1. Catalog khỏe, trả thông tin sản phẩm.
2. Recommendations provider down.
3. Inventory mất 2 giây cho mỗi request, vượt deadline 500ms của nhánh display.
4. Pricing vẫn còn giá có thẩm quyền.
5. Khi khách hàng đặt đơn, Inventory reserve trả kết quả trễ.
6. Payment provider trả timeout sau khi đã nhận lệnh authorization.
7. Broker phát event shipping chậm 15 phút.

### 31.1. Trên trang sản phẩm có thể làm gì?

- Trả **200** với product core hợp lệ.
- Recommendations trả **UNAVAILABLE** hoặc cache stale có giới hạn, không đánh đồng với [] thật.
- Availability cho hiển thị có thể là **UNKNOWN**, không tuyên bố IN_STOCK.
- Giới hạn thời gian gọi Inventory display và không giữ request core chờ 2 giây nếu deadline chỉ 500ms.

### 31.2. Khi xác nhận đơn phải khác thế nào?

- Không lấy availability=UNKNOWN từ Product GET làm bằng chứng đã reserve.
- Dùng một operation theo trạng thái **PENDING_INVENTORY** nếu workflow cho phép, hoặc từ chối 503 khi không thể xử lý.
- Nếu Inventory reserve đã commit nhưng response mất, tra cứu reservation bằng business reference và idempotency key.
- Không gửi Payment charge mới với key mới khi kết quả lần đầu chưa xác định.
- Chỉ trả **CONFIRMED/PAID** sau khi bảo đảm domain conditions đúng.

### 31.3. Broker shipping chậm có làm mất order không?

Nếu order đã commit cùng outbox intent, event có thể publish sau theo retry; API vẫn có thể trả state order đã commit, nhưng **không tuyên bố shipping đã nhận**. Cần hiển thị **shippingStatus=PENDING_DISPATCH** theo contract và giám sát backlog.

### 31.4. Recovery cần làm gì?

- Half-open Recommendations, tăng dần traffic.
- Drain Inventory/Shipping queues trong capacity.
- Reconcile Payment bằng provider reference trước khi tạo intent mới.
- Xác minh không tồn tại duplicate charges, duplicate reservations hoặc event mất.
- Kiểm tra fallback cache đã trở về dữ liệu fresh, degraded ratio giảm, core SLO vẫn đáp ứng.

### 31.5. Câu hỏi tự đánh giá

1. Vì sao Recommendations có thể optional ở GET Product nhưng Inventory là critical ở reserve?
2. Vì sao trả mảng rỗng khi Recommendations timeout có thể làm sai nghĩa dữ liệu?
3. 206 Partial Content có phải status đúng cho partial business response không?
4. Khi nào 200 PARTIAL là hợp lý, khi nào phải trả 503?
5. 202 Accepted cam kết điều gì, và không cam kết điều gì?
6. Vì sao payment timeout không đồng nghĩa payment thất bại?
7. Idempotency-Key hỗ trợ điều gì khi response mất?
8. Vì sao fallback cache cần sourceAsOf và TTL riêng?
9. Circuit breaker khác bulkhead ở điểm nào?
10. Vì sao một probe xanh chưa đủ mở toàn tải?
11. Outbox giúp gì và vì sao vẫn cần consumer dedup?
12. Một response 200 degraded có thể làm hỏng availability metrics nếu chỉ đo HTTP 5xx như thế nào?
13. Tại sao health liveness không nên fail vì optional provider down?
14. Nếu user mất quyền, stale cache có thể được dùng không?
15. Khi nào đổi nullable field có thể là breaking change?

**Gợi ý:** (1) Phụ thuộc mức cam kết của operation. (2) Empty khác unavailable. (3) Không, 206 dành cho range semantics. (4) Khi core còn đúng vs không thực hiện được core. (5) Đã nhận để xử lý, chưa kết quả cuối. (6) Outcome chưa xác định. (7) Liên kết các attempts cùng intent. (8) Giới hạn dùng dữ liệu cũ. (9) Ngừng gửi calls vs cô lập tài nguyên. (10) Cần chứng minh ổn định. (11) Lưu intent bền vững, at-least-once vẫn có duplicate. (12) 200 không đủ chỉ chất lượng. (13) Core vẫn chạy. (14) Chỉ khi entitlement policy hiện tại cho phép. (15) Client cũ có thể crash hoặc hiểu sai.

## 32. Checklist thiết kế graceful degradation

1. **Core guarantee:** Mỗi operation cam kết điều gì khi trả 2xx?
2. **Criticality:** Capability nào bắt buộc/tùy chọn/theo ngữ cảnh?
3. **Dependency map:** Các nhánh live và fallback phụ thuộc vào đâu?
4. **Failure classes:** Timeout, 429, 5xx, malformed data, stale, unauthorized có phân biệt?
5. **Data semantics:** Empty, null, unknown, unavailable, stale và not requested rõ?
6. **Fallback source:** Cache/static/alternate provider được phép và đủ tin?
7. **Freshness:** SourceAsOf, max stale, TTL và clock skew đúng?
8. **Authorization:** Fallback có tái kiểm tra tenant/user/field permissions?
9. **Security:** Không chuyển PII/token trái trust boundary hoặc data residency?
10. **Budget:** End-to-end deadline, per-branch timeout và response margin?
11. **Retry:** Ownership, attempts, backoff/jitter, Retry-After và retry budget?
12. **Circuit breaker:** Ngưỡng lỗi, half-open, probe và scope?
13. **Bulkhead:** Thread/connection/queue isolation, bounded wait và cancellation?
14. **Admission:** Load shedding bảo vệ core và tenant fairness?
15. **HTTP:** 200 PARTIAL, 202 PENDING, 503/502/504, 429/401/403 đúng semantics?
16. **Schema:** State enum/field nullability/version và fallback handling đã document?
17. **Idempotency:** Retry write có thể tạo trùng không, business reference ổn định?
18. **Unknown outcome:** Có trạng thái pending/reconciliation và cách query provider?
19. **Async:** 202 có durable acceptance, operation status, expiry và auth?
20. **Outbox:** Mutation/event intent nguyên tử khi cần, consumer dedup?
21. **Recovery:** Half-open, ramp-up, backlog draining và anti-flapping?
22. **Observability:** Metrics degraded 200, fallback age, breaker, queue, retry amplification?
23. **SLO:** Core availability khác full-feature availability?
24. **Health:** Liveness, readiness, capability health có policy đúng?
25. **Compatibility:** Client cũ có hiểu null/new enum/partial response không?
26. **Feature flag:** Có owner, audit, fallback default và rollback?
27. **Testing:** Có contract, integration, load, chaos, security và failure injection?
28. **Runbook:** Có owner, điều kiện bật/tắt, đối soát và postmortem?
29. **Compliance:** Audit, dữ liệu cá nhân và nghĩa vụ tài chính có được giữ đúng?
30. **Client UX:** Trải nghiệm có trung thực về trạng thái chưa biết/đang chờ không?

## 33. Ghi nhớ

- **Graceful degradation** là giữ những khả năng còn **đúng và an toàn** khi một capability khác lỗi; không phải “catch exception rồi trả 200”.
- **Criticality phụ thuộc từng operation.** Recommendations có thể optional cho GET Product, nhưng Inventory/Payment thường critical cho cam kết checkout.
- **Empty khác unavailable, unknown khác false, stale khác fresh.** Hợp đồng phải biểu diễn rõ để client không đưa ra quyết định sai.
- **200** có thể hợp lý với partial response khi core vẫn đáp ứng; **202** cho operation accepted bền vững; **503** khi không thể thực hiện core. **206** không phải mã chung cho business partial results.
- **Fallback phải có giới hạn** về tuổi dữ liệu, nguồn, tenant scope, authorization, schema và độ chính xác nghiệp vụ.
- **Timeout budget, retry budget, circuit breaker, bulkhead và load shedding** cùng bảo vệ hệ thống; một cơ chế đơn lẻ không thay thế các cơ chế khác.
- **Timeout của thao tác ghi có thể là unknown outcome**. Cần idempotency, operation tracking, reconciliation và state machine, không tạo side effect trùng.
- **Transactional outbox** giữ event intent bền vững, nhưng delivery có thể lặp; consumer vẫn cần dedup.
- **Phục hồi cũng phải có kế hoạch:** probe, hysteresis, ramp-up, backlog drain, kiểm tra dữ liệu đã stale và đối soát business operations.
- **Observability cần đo các 200 degraded**, không chỉ lỗi 5xx, và phân biệt core SLO với full-feature SLO.
- **Thay schema để hỗ trợ degraded mode có thể phá tương thích**; cần công bố và kiểm thử client cũ.
- Bảo mật/authorization/audit không được bỏ qua dưới danh nghĩa availability.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (200, 202, 206, 502, 503, 504, Retry-After), [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) (429), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0) và các hướng dẫn thiết kế bảo vệ hệ thống phân tán như retry budgets, circuit breakers, bulkheads, idempotency và transactional outbox. Không có một chuẩn HTTP duy nhất bắt buộc mọi API biểu diễn trạng thái degraded bằng cùng một JSON schema; **ý nghĩa nghiệp vụ và hành động phục hồi phải được định nghĩa trong hợp đồng API**.

Một API tích hợp bền vững không chỉ cố gắng “luôn trả lời”, mà biết **khi nào có thể trả một kết quả ít tính năng hơn nhưng vẫn đúng**, **khi nào cần trả lỗi minh bạch**, và **khi nào phải giữ operation ở trạng thái chờ để tránh phá vỡ tính đúng đắn**. Thiết kế đó giúp sự cố của một phụ thuộc không lan thành mất dữ liệu, thanh toán trùng hoặc vi phạm quyền truy cập.
