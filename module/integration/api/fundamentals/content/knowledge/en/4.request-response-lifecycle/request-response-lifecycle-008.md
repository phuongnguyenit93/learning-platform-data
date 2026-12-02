# Lỗi xảy ra trước, trong và sau khi máy chủ thực hiện thay đổi

## 1. Một lỗi mạng không cho biết chắc nghiệp vụ đã thất bại

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**. Khi hệ thống A gọi API của hệ thống B để đọc dữ liệu, tạo đơn hàng, giữ tồn kho hoặc thanh toán, hợp đồng cần mô tả không chỉ request, response và mã HTTP, mà còn **thời điểm thay đổi có hiệu lực** và **cách xử lý khi bên gọi không biết kết quả cuối**.

Giả sử ứng dụng bán hàng gọi:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "customerId": "CUS-81",
  "items": [{"sku": "BOOK-42", "quantity": 2}]
}
~~~

Client chờ vài giây rồi nhận thông báo *timeout*. Có ít nhất ba khả năng:

1. Request không tới được dịch vụ tạo đơn; **chưa có đơn hàng nào được tạo**.
2. Server đã nhận request và bắt đầu xử lý, nhưng thao tác **chưa hoàn tất**, có thể được rollback hoặc có một số tác dụng phụ còn lại.
3. Server đã tạo và lưu đơn hàng thành công, nhưng response **không tới được client**.

**Quan sát giống nhau ở phía client — timeout — có thể tương ứng với ba trạng thái nghiệp vụ khác nhau.** Đây là lý do quan trọng để hiểu lỗi xảy ra **trước, trong và sau khi máy chủ thực hiện thay đổi**.

Mục tiêu bài học là biết xác định ranh giới thực thi, tránh xử lý trùng khi retry, thiết kế cách xác minh kết quả và chọn hợp đồng API phù hợp với yêu cầu **độ tin cậy, hiệu năng, bảo mật và khả năng tương thích**.

## 2. Đặt lỗi lên vòng đời request–response

Với một API có tác dụng thay đổi trạng thái, có thể phác họa các bước:

~~~text
Client                           Gateway/API                         Database
   |                                  |                                  |
   |-- (1) Gửi HTTP request --------->|                                  |
   |                                  |-- (2) Xác thực, kiểm tra đầu vào |
   |                                  |-- (3) Bắt đầu xử lý nghiệp vụ    |
   |                                  |---------------- (4) Ghi dữ liệu -->|
   |                                  |<--------------- (5) Commit OK ---|
   |<-- (6) HTTP response ------------|                                  |
   |-- (7) Nhận và diễn giải kết quả  |                                  |
~~~

Sơ đồ giản lược chỉ có một nơi lưu dữ liệu. Trong thực tế, còn có DNS, TLS, load balancer, proxy, message broker, nhiều database và dịch vụ phụ trợ. Bất cứ đường truyền hoặc thành phần nào cũng có thể lỗi.

Để phân tích nhất quán, bài học sử dụng các **mốc nghiệp vụ**:

| Mốc | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Chưa thực thi** | Server chưa bắt đầu thao tác tạo thay đổi | Có bằng chứng request bị chặn trước khi vào phần ghi không? |
| **Đang thực thi** | Có xử lý nhưng chưa xác nhận toàn bộ kết quả | Có giao dịch đang mở? Có tác dụng phụ bên ngoài đã xảy ra chưa? |
| **Đã commit** | Thay đổi được xác nhận bền vững tại nguồn dữ liệu có thẩm quyền theo hợp đồng | Response đã tới client chưa? Có công việc phụ trợ còn chờ không? |
| **Client đã nhận kết quả** | Client đã đọc và xử lý phản hồi | Kết quả HTTP xác nhận điều gì, có bao gồm cả downstream không? |

**Commit** ở đây là thời điểm một thay đổi được hệ thống lưu trữ có thẩm quyền xác nhận. Nếu một nghiệp vụ liên quan nhiều dịch vụ, mỗi hệ thống có thể có commit riêng; không có một commit duy nhất bao phủ toàn bộ mạng nếu kiến trúc chưa thiết kế cơ chế phối hợp.

### Ai biết điều gì?

| Bên quan sát | Có thể biết | Không thể tự suy ra chỉ từ quan sát đó |
| --- | --- | --- |
| **Client** | Đã gửi gì; nhận response nào; có timeout hoặc đứt kết nối không | Server đã commit hay chưa nếu response bị mất |
| **Gateway** | Request có đi qua gateway; upstream có phản hồi đúng hạn không | Trạng thái database phía sau nếu upstream timeout |
| **Application server** | Đã vào handler; đã gọi database; có nhận được commit confirmation không | Client chắc chắn đã nhận và xử lý response hay chưa |
| **Database** | Giao dịch đã commit hoặc rollback theo phạm vi của nó | Mọi tác dụng phụ ở email, broker hoặc dịch vụ ngoài đã hoàn tất hay chưa |

**Lỗi ở thời điểm nào** là một sự thật của hệ thống; **bên gọi nhìn thấy lỗi gì** là một quan sát có thể không đủ để suy ra sự thật đó.

## 3. Nhóm 1 — Lỗi trước khi máy chủ thực hiện thay đổi

Đây là trường hợp request thất bại **trước khi bước gây tác dụng phụ diễn ra**. Nếu có bằng chứng rõ ràng rằng phần xử lý có tác dụng phụ chưa chạy, việc gửi lại sau khi khắc phục nguyên nhân thường không tạo trùng từ lần trước.

### 3.1. Ví dụ thường gặp

- Client chưa gửi được request vì DNS không phân giải được tên máy chủ.
- Kết nối TCP/TLS thất bại **trước khi request tới được server**.
- Gateway từ chối request vì không có token hoặc request vượt giới hạn được kiểm tra tại gateway.
- Server nhận request nhưng validation đầu vào thất bại **trước khi có ghi dữ liệu**.
- Hệ thống chủ động từ chối nhận việc trước khi ghi hoặc xếp bất kỳ công việc nào.

Ví dụ server kiểm tra dữ liệu và trả lỗi:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "Quantity must be greater than zero."
}
~~~

Nếu hợp đồng bảo đảm **validation diễn ra trước mọi tác dụng phụ**, phản hồi này cho biết request không tạo đơn. Client cần **sửa đầu vào**, chứ không gửi lại y nguyên liên tục.

### 3.2. Không được suy diễn từ thông báo mạng

Một lỗi “connection reset”, “timeout khi ghi request” hoặc “không nhận response” **không tự chứng minh** server chưa nhận request. Client có thể đã gửi toàn bộ request vào hệ thống mạng trước khi thư viện báo lỗi. Proxy cũng có thể chuyển request tới upstream rồi mất kết nối với client.

Vì vậy, cần phân biệt:

- **Biết chắc chưa gửi/chưa thực thi**: ví dụ kiểm tra đầu vào ngay trong client thất bại trước lời gọi mạng.
- **Không biết đã thực thi hay chưa**: ví dụ đã bắt đầu gửi request và kết nối bị ngắt.

Chỉ trường hợp thứ nhất có thể dùng kết luận “chưa có thay đổi” mà không cần tra cứu trạng thái server.

## 4. Nhóm 2 — Lỗi trong lúc máy chủ thực hiện thay đổi

Server có thể đã đi vào logic nghiệp vụ nhưng chưa hoàn thành. Những gì còn lại sau lỗi phụ thuộc vào **ranh giới giao dịch và các tác dụng phụ**.

### 4.1. Một transaction cơ sở dữ liệu

Ví dụ tạo đơn hàng và các dòng hàng trong **cùng một transaction**:

~~~text
BEGIN TRANSACTION
  INSERT order
  INSERT order_item #1
  INSERT order_item #2
COMMIT
~~~

Nếu transaction thất bại và **rollback thành công trước commit**, các ghi dữ liệu được bao trong transaction thường không tồn tại trong trạng thái đã commit. Đặc tính atomicity của transaction giúp tránh trường hợp tạo đơn mà mất một số dòng hàng.

Nhưng phải đặt câu hỏi:

- Các bảng và thao tác có thật sự dùng **cùng transaction** không?
- Server đã gửi lệnh commit chưa và **có biết kết quả commit** không?
- Có thao tác ngoài database, chẳng hạn gửi email, đẩy sự kiện hoặc gọi cổng thanh toán, nằm ngoài transaction không?

Ngay cả khi server báo timeout lúc đợi kết quả commit, có thể tồn tại tình huống **database đã commit nhưng server chưa nhận được xác nhận**. Trạng thái khi đó cũng trở nên **không chắc chắn với application server**, không riêng client.

### 4.2. Tác dụng phụ đã xảy ra trước lỗi

Giả sử API thực hiện tuần tự:

~~~text
1. Ghi nhận yêu cầu mua hàng vào database       -> thành công
2. Gọi nhà cung cấp thanh toán                  -> thành công
3. Gửi sự kiện "order paid" tới message broker  -> thất bại
4. Trả response cho client                      -> chưa thực hiện
~~~

Không có một transaction database thông thường nào tự động rollback được thao tác thanh toán ở hệ thống bên ngoài. Nếu server chỉ rollback bản ghi nội bộ, **khoản thanh toán có thể vẫn tồn tại**.

Đây là **lỗi từng phần (partial failure)**: một số thành phần thành công, thành phần khác thất bại. Bên tích hợp phải thiết kế cách **đối soát, khôi phục và bù trừ** thay vì giả định tất cả hoạt động như một hàm nguyên tử.

### 4.3. Trạng thái trung gian không phải lời cam kết cuối

Trong các tác vụ dài, server có thể ghi trạng thái `processing` trước khi hoàn tất. Client nhìn thấy `processing` không nên diễn giải thành `succeeded`. Hợp đồng cần quy định các trạng thái trung gian, quyền hủy, cách xử lý khi worker chết và thời hạn kết thúc.

## 5. Nhóm 3 — Lỗi sau khi server đã commit, trước khi client nhận response

Đây là tình huống nguy hiểm nhất khi thiết kế retry cho thao tác có tác dụng phụ.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant D as Database
    C->>S: POST /orders (ý định A)
    S->>D: INSERT đơn hàng
    D-->>S: COMMIT thành công
    Note over S,D: Đơn ORD-743 đã được tạo
    S--xC: Response 201 bị mất trên đường truyền
    Note over C: Client chỉ thấy timeout
    C->>S: Retry POST /orders (ý định A)
    Note over S: Nếu thiếu chống trùng, có thể tạo đơn thứ hai
~~~

Các nguyên nhân có thể gồm:

- Kết nối bị đóng trong khi server đang viết response.
- Gateway hết thời gian chờ rồi trả **504 Gateway Timeout**, trong khi upstream vẫn hoàn tất ghi dữ liệu.
- Một proxy hoặc process lỗi ngay sau commit.
- Client tự đặt timeout ngắn hơn thời gian xử lý của server.
- Client hủy request, nhưng server đã commit hoặc tiếp tục công việc chưa thể hủy ngay.

**Timeout, 502 hoặc 504 không phải bằng chứng chắc chắn rằng upstream chưa tạo thay đổi.** Một response lỗi 5xx cũng không luôn cho biết thao tác nghiệp vụ trước đó chưa từng xảy ra.

### Hệ quả nếu retry mù quáng

Lần thứ nhất server tạo **ORD-743**; client không nhận được response. Lần thứ hai client tạo **ORD-744** với nội dung giống hệt. Hệ thống có hai đơn, có thể tiếp tục giữ hàng hoặc thanh toán hai lần.

Vì vậy, khi thao tác **không có tính idempotent được bảo đảm**, câu hỏi sau timeout phải là:

> “Làm sao xác minh ý định nghiệp vụ này đã được xử lý hay chưa?”

Không nên mặc định:

> “Không nhận response, vậy chắc chắn request không thành công.”

## 6. Lỗi sau khi client nhận response: việc phụ trợ còn tiếp diễn

Ngay cả khi client đã nhận **201 Created**, **200 OK** hoặc **202 Accepted**, vẫn cần phân biệt **điều đã được xác nhận bởi response** với **các bước tiếp tục sau đó**.

### 6.1. Phản hồi 201 khi tạo tài nguyên

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-743
Content-Type: application/json

{"id":"ORD-743","status":"created"}
~~~

Nếu API đã commit tài nguyên đơn hàng và trả **201**, việc tạo đơn đã hoàn tất theo hợp đồng. Nhưng **gửi email xác nhận**, **đồng bộ kho** hay **giao hàng** có thể là các quy trình tiếp theo với thành công/thất bại riêng. Không được coi 201 là cam kết tất cả workflow downstream đã hoàn thành nếu hợp đồng không nói vậy.

### 6.2. Phản hồi 202 khi mới chấp nhận xử lý

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/IMP-91
Content-Type: application/json

{"operationId":"IMP-91","state":"queued"}
~~~

**202 Accepted** nghĩa là request đã được chấp nhận để xử lý; việc cuối cùng **có thể thất bại**. Client cần cách tra cứu kết quả:

~~~http
GET /v1/operations/IMP-91 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "IMP-91",
  "state": "failed",
  "error": {"code":"SOURCE_UNAVAILABLE"}
}
~~~

Lần **GET** thành công nên có thể nhận HTTP **200**, còn `state: failed` biểu thị kết quả của **tác vụ trước đó**.

Thiết kế 202 tốt còn cần bảo đảm bước **tiếp nhận công việc** đủ bền vững theo cam kết. Trả 202 trước khi ghi nhận yêu cầu một cách đáng tin cậy khiến client tin hệ thống đã nhận việc trong khi công việc có thể biến mất nếu process chết.

### 6.3. Ba ranh giới cần công bố

1. **Accepted**: yêu cầu đã được chấp nhận ở mức nào, có được lưu bền vững chưa?
2. **Committed/created**: tài nguyên hoặc thay đổi chính được xác nhận ở hệ thống nào?
3. **Completed**: toàn bộ kết quả nghiệp vụ mà consumer quan tâm đã hoàn thành chưa?

Ba ranh giới này có thể trùng hoặc khác nhau. API cần chọn status và body phù hợp với **ranh giới thực sự đã đạt**.

## 7. Vì sao mã HTTP và lỗi transport chưa đủ để xác minh kết quả?

| Điều client nhìn thấy | Điều có thể kết luận | Điều **không thể** kết luận chỉ từ tín hiệu này |
| --- | --- | --- |
| **400/422** từ API với hợp đồng kiểm tra đầu vào trước ghi | Request bị từ chối vì dữ liệu không hợp lệ | Mọi implementation đều không có tác dụng phụ, nếu hợp đồng không bảo đảm |
| **201 Created** kèm ID | Server xác nhận tài nguyên đã tạo theo ngữ nghĩa API | Tất cả bước email/kho/thanh toán phía sau đã xong |
| **202 Accepted** kèm job ID | Server chấp nhận công việc | Job chắc chắn hoàn tất thành công |
| **204 No Content** | Thao tác đã thành công, không có response body | Mọi thay đổi trên hệ thống phụ trợ đã hoàn tất ngoài phạm vi hợp đồng |
| **409 Conflict** | Request xung đột với trạng thái hiện tại | Đây nhất thiết là lỗi không thể giải quyết bằng cách đọc lại trạng thái |
| **500 Internal Server Error** | Server gặp lỗi xử lý | Server chắc chắn chưa thay đổi dữ liệu |
| **502/504** từ gateway | Gateway gặp vấn đề với phản hồi upstream hoặc timeout | Upstream chắc chắn chưa commit |
| **Timeout/connection reset phía client** | Client không nhận kết quả hoàn chỉnh đúng hạn | Server chưa nhận request hoặc chưa thực hiện thay đổi |

**Mã HTTP là một phần của hợp đồng**, nhưng khi response bị mất hoặc lỗi xảy ra trong lúc thực hiện, client có thể thiếu bằng chứng. Khi đó cần cơ chế xác minh bằng **định danh ý định nghiệp vụ**, tài nguyên trạng thái hoặc đối soát.

Ngoài HTTP, điều tương tự tồn tại với RPC/gRPC: một lời gọi bị `DEADLINE_EXCEEDED` hoặc `UNAVAILABLE` không tự chứng minh rằng thao tác có tác dụng phụ đã bị hủy trước khi commit.

## 8. Idempotency: gửi lại cùng một ý định mà không tạo thêm tác dụng phụ

**Idempotency** là thuộc tính theo đó thực hiện lại cùng một thao tác với cùng ý định không làm trạng thái cuối của tài nguyên thay đổi thêm so với thực hiện một lần, theo phạm vi được bảo đảm. Nó đặc biệt quan trọng khi request có thể đã hoàn tất nhưng response không tới client.

### 8.1. Method HTTP và tính idempotent

| Method | Ngữ nghĩa HTTP | Lưu ý |
| --- | --- | --- |
| **GET** | Safe, idempotent theo ngữ nghĩa method | Không nên gây thay đổi nghiệp vụ do client yêu cầu |
| **PUT** | Idempotent theo ngữ nghĩa method | Cùng representation gửi lặp có cùng hiệu ứng mong muốn; response từng lần có thể khác |
| **DELETE** | Idempotent theo ngữ nghĩa method | Xóa lặp không cần giữ nguyên mã response; lần sau có thể nhận 404 |
| **POST** | Không mặc định idempotent | Tạo đơn, thu tiền, phát hành hóa đơn cần cơ chế riêng nếu muốn retry an toàn |
| **PATCH** | Không mặc định idempotent | Một phép gán giá trị có thể idempotent; phép tăng số lượng thường không |

Ví dụ:

- `PUT /settings/customer-81` với cùng representation nhiều lần thường đưa tài nguyên về cùng trạng thái mong muốn.
- `PATCH /counter` với thao tác “tăng thêm 1” **không** idempotent nếu áp dụng lại.
- `POST /payments` có thể thu tiền hai lần nếu server không nhận diện đó là cùng một ý định.

Thuộc tính idempotency phụ thuộc **ngữ nghĩa thao tác và cách server thực hiện**; đổi method POST thành PUT mà không sửa logic không tự loại bỏ được trùng lặp.

### 8.2. Idempotency key trong yêu cầu tạo mới

Client tạo một khóa ổn định cho **một ý định tạo đơn**:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: 9d6a1fe2-6c12-4d92-965d-774693ff4d3d

{
  "customerId": "CUS-81",
  "items": [{"sku":"BOOK-42","quantity":2}]
}
~~~

Nếu request timeout, client **gửi lại cùng khóa và cùng payload** để server nhận ra cùng ý định. Khóa này là cơ chế cần được **API công bố và triển khai**, không phải chỉ thêm header là tự động chống trùng.

Hợp đồng cần quy định:

| Quy tắc | Câu hỏi cần chốt |
| --- | --- |
| **Phạm vi khóa** | Khóa duy nhất theo tenant, người gọi, endpoint hoặc hành động nghiệp vụ nào? |
| **Payload** | Cùng khóa với payload khác được từ chối như thế nào? |
| **Thời hạn giữ khóa** | Server lưu kết quả bao lâu? Client được retry trong bao lâu? |
| **Concurrent duplicate** | Nếu hai request cùng khóa đến đồng thời, request thứ hai chờ, trả trạng thái đang xử lý hay bị từ chối? |
| **Kết quả cần phát lại** | Server trả lại ID/URI/resource và mã tương ứng như thế nào? |
| **Lỗi có được lưu không** | Validation error, lỗi tạm thời và kết quả không chắc chắn được xử lý ra sao? |
| **Bảo mật** | Làm sao tránh tenant này đoán khóa và xem kết quả của tenant khác? |

### 8.3. Thiết kế phía server phải chống race condition

Một cách triển khai khái niệm:

~~~text
POST /orders + Idempotency-Key = K

1. Xác thực caller và kiểm tra input.
2. Xác định scope = (tenant, operation) và hash của payload chuẩn hóa.
3. Bắt đầu transaction.
4. Đăng ký (scope, K) dưới ràng buộc UNIQUE.
   - Nếu K đã tồn tại:
     * Payload khác -> trả lỗi key reuse.
     * Đã có kết quả cuối -> trả lại kết quả đã lưu.
     * Đang xử lý -> theo chính sách chờ/trả trạng thái.
   - Nếu K mới: tiếp tục xử lý.
5. Ghi order, ID tài nguyên và kết quả cần phát lại.
6. Commit order và bản ghi idempotency trong cùng ranh giới nhất quán.
7. Gửi response cho client.
~~~

Các bước trên mô tả **ý tưởng**. Hệ thống thực cần quản lý khóa đồng thời, deadlock, transaction isolation và quá trình khôi phục sau crash. Chỉ thực hiện truy vấn “đã có key chưa?” rồi mới insert **không đủ** nếu hai request có thể cùng vượt qua bước kiểm tra; cần unique constraint, transaction hoặc cơ chế đồng bộ tương đương.

**Quan trọng:** Nếu database đã commit đơn hàng nhưng bản ghi kết quả idempotency chưa được lưu bền vững, hệ thống vẫn có thể tạo trùng. Nên đặt những ghi có liên quan trong **cùng transaction phù hợp**, hoặc dùng cơ chế khôi phục tương ứng khi chúng không thể atomic.

### 8.4. Idempotency key không giải quyết mọi vấn đề

Nếu tạo đơn và gọi **cổng thanh toán ngoài** là hai hành động tách biệt, việc deduplicate ở Order API chưa bảo đảm thanh toán không bị gọi trùng. Cần phối hợp:

- Định danh nghiệp vụ ổn định cho lần thanh toán.
- Cơ chế idempotency của nhà cung cấp thanh toán nếu có.
- Trạng thái thanh toán có thể tra cứu.
- Đối soát giao dịch và xử lý trường hợp không chắc kết quả.

Không thể chỉ dựa vào **một header tại điểm vào API** để bảo đảm “exactly once” cho mọi hệ thống phía sau.

## 9. Truy vấn trạng thái và đối soát sau lỗi không rõ kết quả

Idempotency làm cho việc retry an toàn hơn; **truy vấn trạng thái** giúp client biết rốt cuộc chuyện gì đã xảy ra.

Ví dụ client cung cấp mã yêu cầu do chính nó sinh:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-9281

{"clientOrderId":"WEB-9281","customerId":"CUS-81"}
~~~

Nếu mất response, client có thể sử dụng phương thức tra cứu **được hợp đồng công bố**, chẳng hạn:

~~~http
GET /v1/orders/by-client-id/WEB-9281 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Nếu truy vấn trả về đơn hàng với ID máy chủ, client có cơ sở để tiếp tục. Nếu chưa tìm thấy, vẫn cần xét:

- Việc ghi có thể chưa hoàn tất hoặc chỉ mục đọc chưa kịp cập nhật.
- Luồng xử lý có thể đang ở trạng thái `processing`.
- Dịch vụ đọc có thể dùng eventual consistency hoặc cache.
- Mã clientOrderId phải được ràng buộc duy nhất theo phạm vi phù hợp.

Vì thế, **một lần GET 404 không phải lúc nào cũng là bằng chứng chắc chắn request ban đầu chưa chạy**, trừ khi hợp đồng và mô hình nhất quán cho phép kết luận đó. Nên có một **operation/status resource** hoặc cơ chế truy vấn theo idempotency key với ngữ nghĩa rõ.

### Một mẫu trạng thái rõ ràng

~~~json
{
  "requestId": "checkout-9281",
  "state": "succeeded",
  "resourceId": "ORD-743",
  "resourceUrl": "/v1/orders/ORD-743"
}
~~~

Các trạng thái có thể được quy định: `accepted`, `processing`, `succeeded`, `failed`, `cancelled`. Phải nói rõ **failed** có nghĩa không có tác dụng phụ, đã được bù trừ, hay có bước cần xử lý thủ công. Không nên dùng một trạng thái `failed` chung khiến client tưởng giao dịch đã được hoàn tác toàn bộ.

### Khi nào cần reconciliation?

Đối soát (reconciliation) giúp so sánh dữ liệu giữa các hệ thống sau tình huống mất phản hồi, mất sự kiện hoặc kết quả không chắc chắn. Ví dụ mỗi cuối ngày đối chiếu danh sách **request ID, order ID và payment ID** giữa hệ thống bán hàng và thanh toán, rồi xử lý sai lệch theo quy tắc nghiệp vụ đã thống nhất.

Đối soát là một **cơ chế phục hồi và phát hiện lệch trạng thái**; nó không thay thế việc thiết kế chống trùng ở đường xử lý trực tuyến.

## 10. Quy tắc retry theo thời điểm lỗi và đặc tính thao tác

Retry chỉ hữu ích khi có lý do tin rằng lần gửi lại sẽ an toàn và có cơ hội thành công. Cần xét đồng thời **loại lỗi**, **tính idempotent**, **giới hạn thời gian** và **bằng chứng kết quả trước đó**.

| Quan sát/tình huống | Cách xử lý khuyến nghị | Vì sao |
| --- | --- | --- |
| Lỗi validation 400/422 có thông tin rõ | Sửa request, không retry y nguyên | Gửi lại đầu vào sai không giải quyết nguyên nhân |
| 401/403 | Xử lý xác thực/phân quyền theo cơ chế cho phép | Retry liên tục không cấp thêm quyền |
| 409 do xung đột cập nhật | Đọc lại trạng thái và giải quyết xung đột | Tránh ghi đè thay đổi của hệ thống khác |
| 429 hoặc 503 có `Retry-After` | Chờ theo hướng dẫn, retry giới hạn khi an toàn | Giảm áp lực lên dịch vụ |
| GET bị timeout hoặc 502/504 | Có thể retry giới hạn với backoff và deadline | GET được thiết kế an toàn và idempotent theo HTTP |
| POST tạo đơn bị timeout, chưa có chống trùng | Tra cứu trạng thái/đối soát trước khi gửi lại | Lần đầu có thể đã commit |
| POST có idempotency key được hỗ trợ | Retry cùng key và payload theo hợp đồng | Server có thể nhận diện cùng ý định |
| Tác vụ 202 đang chạy | Poll trạng thái theo chính sách | Gửi lại lệnh tạo job có thể tạo job thứ hai |

### Retry có kiểm soát

Một chính sách phổ biến dùng **exponential backoff** với **jitter**:

~~~text
delay_n = min(max_delay, base_delay × 2^n) + jitter
~~~

Đây là công thức minh họa; cách chọn jitter, giới hạn tổng thời gian, số lần thử và ngân sách thời gian phải phù hợp hệ thống. Nếu server trả **Retry-After**, client nên cân nhắc thông tin này cùng deadline và rate limit. Retry vô hạn hoặc hàng loạt cùng thời điểm có thể biến sự cố nhỏ thành quá tải diện rộng.

**Hủy request và deadline không đồng nghĩa rollback.** Khi client hủy một request đang chạy, server có thể chưa quan sát được tín hiệu hủy, hoặc đã thực hiện thay đổi không thể đảo ngược. Cần thiết kế server kiểm tra hủy ở điểm thích hợp nhưng vẫn xử lý trạng thái đã commit đúng.

## 11. Thay đổi qua nhiều hệ thống: outbox, saga và bù trừ

Một đơn hàng có thể trải qua chuỗi:

~~~mermaid
flowchart LR
    A["Order API"] --> B["Database đơn hàng"]
    B --> C["Sự kiện tạo đơn"]
    C --> D["Inventory Service"]
    D --> E["Payment Service"]
    E --> F["Thông báo khách hàng"]
~~~

Nếu một bước thất bại, phải biết **bước nào đã có hiệu lực**. Không nên giả định rollback transaction của Order DB sẽ tự thu hồi thay đổi trong Inventory hoặc Payment.

### 11.1. Transactional outbox

Vấn đề: server commit đơn hàng nhưng chết **trước khi gửi sự kiện**. Downstream không biết đơn mới đã được tạo.

Một cách giải quyết là **transactional outbox**:

1. Trong **cùng transaction database**, ghi đơn hàng và một bản ghi outbox chứa sự kiện cần phát.
2. Commit cả hai cùng nhau.
3. Một worker đọc outbox và chuyển sự kiện tới broker.
4. Worker đánh dấu hoặc cập nhật trạng thái phát; nếu lỗi có thể gửi lại theo chính sách.

Outbox giảm nguy cơ **đã commit dữ liệu nhưng mất vĩnh viễn ý định phát sự kiện**. Tuy nhiên, worker có thể gửi trùng sau crash; consumer vẫn cần **deduplication/idempotent handling** theo event ID. Outbox không tự mang lại bảo đảm “exactly once” trên mọi thành phần.

### 11.2. Saga và hành động bù trừ

Với quy trình dài qua nhiều dịch vụ:

~~~text
1. CreateOrder      -> thành công
2. ReserveStock     -> thành công
3. ChargePayment    -> thất bại
4. ReleaseStock     -> hành động bù trừ
5. MarkOrderFailed  -> cập nhật kết quả cuối
~~~

**Saga** là cách phối hợp các giao dịch cục bộ cùng hành động bù trừ khi một bước thất bại. Hành động bù trừ không phải rollback nguyên tử tức thời: nó có thể thất bại, chạy lại hoặc cần vận hành can thiệp. Hợp đồng phải mô tả trạng thái trung gian và kết quả cuối.

Ví dụ, đã gửi email xác nhận thì không thể “rollback email” theo nghĩa xóa email khỏi hộp thư người nhận; chỉ có thể gửi thông báo sửa sai. Do đó, thứ tự tác dụng phụ và phạm vi cam kết cần được quyết định trước.

## 12. Phân biệt lỗi có thể quan sát với trạng thái nghiệp vụ

Một hệ thống tích hợp nên tách ít nhất ba lớp trạng thái:

| Lớp | Ví dụ | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Transport** | TCP reset, connection timeout, TLS failure | Hai đầu có trao đổi được dữ liệu trên đường truyền không? |
| **API protocol** | HTTP 201, 202, 409, 500, 504; gRPC status | Request đã được API xử lý/được phản hồi thế nào theo giao thức? |
| **Business operation** | Order created, payment captured, job failed, inventory reserved | Nghiệp vụ đã thay đổi hoặc hoàn thành đến đâu? |

Ba lớp có thể khác nhau mà không mâu thuẫn. Ví dụ client nhận **504** từ gateway (protocol), nhưng payment đã **captured** tại nhà cung cấp (business). Hoặc **GET /operations/123** trả HTTP **200** (lần GET thành công) trong khi body ghi `state = failed` cho tác vụ cũ.

**Thiết kế API đúng phải giúp caller đưa ra quyết định dựa trên trạng thái nghiệp vụ đáng tin cậy**, kể cả khi lớp transport không cung cấp kết quả đầy đủ.

## 13. Những điều nên ghi trong hợp đồng API

Để hai bên tích hợp không phải suy đoán trong tình huống lỗi, tối thiểu cần mô tả:

| Nội dung | Quy tắc cần công bố |
| --- | --- |
| **Điểm hoàn tất** | Khi trả 200/201/204, thay đổi nào đã được commit và trong hệ thống nào? |
| **Tiếp nhận bất đồng bộ** | Nếu trả 202, yêu cầu được lưu đến mức nào, theo dõi ra sao, bao lâu có kết quả? |
| **Idempotency** | Operation nào hỗ trợ, tên header/trường, scope key, TTL, hành vi key trùng và payload khác |
| **Định danh tra cứu** | Resource ID, client request ID, operation ID và API để truy vấn trạng thái |
| **Mã lỗi** | Validation, conflict, quota, upstream timeout, lỗi tạm thời và ý nghĩa nghiệp vụ |
| **Retry** | Những lỗi nào retry được, giới hạn, backoff, `Retry-After` và chính sách timeout |
| **Tính nhất quán** | Sau commit đọc ở đâu để thấy dữ liệu mới? Có read-after-write guarantee không? |
| **Tác dụng phụ** | Gửi event, gọi payment, giữ kho, thông báo khách hàng có nằm trong thành công cuối không? |
| **Khôi phục** | Cách đối soát, replay, bù trừ, xác định trạng thái “cần can thiệp” |
| **Bảo mật** | Phạm vi request ID theo tenant; quyền xem trạng thái; bảo vệ PII, token và dữ liệu thanh toán |

### Mẫu diễn đạt hợp đồng cho tạo đơn

> **POST /v1/orders**: Nếu trả **201 Created**, hệ thống đã tạo một đơn hàng bền vững, kèm `Location` và `orderId`. Client nên cung cấp `Idempotency-Key` duy nhất cho mỗi ý định tạo đơn; server công bố thời hạn lưu và cách xử lý gọi trùng. Khi request timeout hoặc kết nối bị ngắt, client sử dụng cùng key theo chính sách hoặc truy vấn trạng thái để xác minh trước khi tạo ý định mới. Việc thanh toán/giao hàng có trạng thái và quy trình riêng, không được suy ra từ 201.

Đây là **mẫu hợp đồng tham khảo**. Các quy tắc cụ thể phải phù hợp dữ liệu, trải nghiệm consumer và khả năng vận hành thực tế; không được tự tuyên bố có idempotency nếu server chưa triển khai.

## 14. Quan sát và chẩn đoán lỗi theo ranh giới commit

Logs và metrics có thể giúp xác minh trạng thái khi response mất, nhưng cần thiết kế hệ thống quan sát đủ chi tiết và không để lộ dữ liệu nhạy cảm.

### 14.1. Dấu mốc cần ghi

- `request_received`: request đã vào service, có correlation ID/operation ID.
- `validation_passed` hoặc `validation_failed`: kết quả kiểm tra đầu vào.
- `transaction_started`: bắt đầu giao dịch.
- `commit_succeeded` hoặc `commit_failed`: kết quả commit mà service biết.
- `event_enqueued` / `outbox_saved` / `event_published`: trạng thái sự kiện.
- `response_written`: server đã cố ghi response; **không có nghĩa client chắc chắn nhận được**.
- `operation_finalized`: kết quả cuối của tác vụ nền.

### 14.2. Metrics và tracing

Nên theo dõi latency theo endpoint, timeout tại client/gateway/server, tỉ lệ lỗi 5xx, số request retry, số lần trùng idempotency key, số tác vụ pending quá lâu, độ trễ outbox và lượng sai lệch phát hiện qua đối soát.

**Correlation ID** giúp lần theo chuỗi qua gateway và các service; **idempotency key** lại xác định cùng một ý định nghiệp vụ. Hai định danh phục vụ hai mục đích khác nhau và không nên dùng thay thế mà không có quy ước rõ.

Về bảo mật, chỉ ghi ID cần thiết và metadata tối thiểu. Không đưa token, nội dung thẻ thanh toán, mật khẩu hay payload nhạy cảm vào logs hoặc response lỗi.

## 15. Kiểm thử các điểm lỗi thay vì chỉ kiểm thử đường thành công

Một bài kiểm thử tin cậy phải mô phỏng lỗi ở **đúng các mốc**. Ví dụ với POST tạo đơn:

| Thời điểm gây lỗi giả lập | Điều cần kiểm tra |
| --- | --- |
| Trước khi request rời client | Không có ý định nào được gửi; hướng dẫn thử lại hợp lý |
| Gateway từ chối trước khi chuyển upstream | Không có ghi ở Order API; trả mã lỗi rõ |
| Validation thất bại trước khi ghi | Không tạo order; lỗi có cấu trúc |
| Trong transaction trước commit | Các ghi trong transaction được rollback; không còn dữ liệu nửa chừng |
| Ngay sau DB commit, trước khi trả response | Retry cùng idempotency key không tạo đơn thứ hai |
| Response bị mất trên mạng | Client có thể truy vấn trạng thái hoặc retry an toàn |
| Hai request cùng key đến đồng thời | Ràng buộc đồng thời ngăn hai order |
| Outbox đã ghi nhưng worker chết trước publish | Sự kiện cuối cùng được gửi khi worker phục hồi |
| Worker gửi trùng event sau crash | Consumer nhận diện trùng, không giữ hàng hai lần |
| Thanh toán thành công nhưng cập nhật đơn thất bại | Có cơ chế đối soát và xử lý trạng thái không chắc |
| Client hủy request sau khi server bắt đầu | Server không giả định hủy đồng nghĩa rollback |

Kiểm tra không chỉ status HTTP mà cả **số bản ghi được tạo, số lần gọi provider, trạng thái cuối, logs/traces và khả năng khôi phục**. Với hệ thống nhiều thành phần, fault injection có kiểm soát và bài thử mất mạng có thể phát hiện lỗi mà unit test thuần không thấy.

## 16. Bài tập tình huống có lời giải

### Tình huống A — Timeout trước khi gửi request

Ứng dụng kiểm tra thiếu địa chỉ giao hàng, chặn thao tác ngay trong client và chưa mở kết nối. Có nguy cơ tạo đơn trùng từ lần này không?

**Gợi ý:** Nếu request chắc chắn chưa gửi, không có tác dụng phụ từ request đó tại server. Cần sửa dữ liệu trước khi gửi yêu cầu hợp lệ.

### Tình huống B — Server mất kết nối với database khi đợi commit

Order API đã gửi `COMMIT` nhưng mất kết nối database trước khi nhận kết quả. Có thể kết luận transaction đã rollback không?

**Gợi ý:** Không. Database có thể đã commit, còn server chưa biết. Cần truy vấn/đối soát theo ID nghiệp vụ và thiết kế transaction + chống trùng để khôi phục.

### Tình huống C — Gateway trả 504 cho POST thanh toán

Client gọi `POST /payments`, gateway trả 504. Client có nên gửi lại ngay với **một payment ID mới** không?

**Gợi ý:** Không nên; giao dịch thanh toán có thể đã thành công. Nên dùng idempotency key ổn định, truy vấn trạng thái payment hoặc cơ chế của nhà cung cấp.

### Tình huống D — 202 Accepted cho import dữ liệu

API trả 202 và operation ID; vài phút sau, tác vụ import bị lỗi do file nguồn không đọc được. 202 trước đó có sai không?

**Gợi ý:** Không, nếu request thực sự đã được chấp nhận để xử lý. Hợp đồng cần cho client quan sát lỗi cuối và quyết định retry phù hợp.

### Tình huống E — Retry cùng key nhưng payload khác

Client gửi cùng `Idempotency-Key` cho hai giỏ hàng khác nhau. Server nên hiểu đây là cùng ý định không?

**Gợi ý:** Không. Phải kiểm tra payload hoặc fingerprint theo quy tắc hợp đồng, từ chối sử dụng lại key cho ý định khác, tránh trả nhầm kết quả và bảo vệ ranh giới tenant.

### Tình huống F — Outbox gửi một event hai lần

Broker đã nhận sự kiện `OrderCreated` nhưng worker crash trước khi ghi đánh dấu “đã gửi”. Worker khởi động lại và phát cùng event lần nữa. Cần làm gì?

**Gợi ý:** Consumer dùng event ID và cơ chế deduplication/idempotent processing để không áp dụng tác dụng phụ hai lần. Outbox giúp tránh mất ý định phát event, nhưng có thể phát lặp.

## 17. Checklist trước khi công bố API có tác dụng phụ

- [ ] Đã xác định **điểm commit** và phạm vi thay đổi được status thành công xác nhận.
- [ ] Đã phân biệt **lỗi trước thực thi**, **lỗi trong thực thi** và **lỗi sau commit nhưng mất response**.
- [ ] Client không giả định timeout, 502, 504 hoặc cancel đồng nghĩa server chưa thực hiện.
- [ ] Các operation tạo, thanh toán, giữ hàng có **định danh ý định và chính sách idempotency** phù hợp.
- [ ] Server chống được request trùng **đồng thời**, xử lý key trùng/payload khác và lưu kết quả an toàn.
- [ ] Có endpoint hoặc cơ chế xác minh trạng thái đáng tin cậy khi kết quả không rõ.
- [ ] Có định nghĩa riêng cho `accepted`, `committed` và `completed`, đặc biệt với công việc bất đồng bộ.
- [ ] Các tác dụng phụ qua nhiều hệ thống có chiến lược outbox, deduplication, saga/bù trừ hoặc đối soát khi cần.
- [ ] Retry có điều kiện, deadline, backoff, jitter và giới hạn để tránh khuếch đại tải.
- [ ] Logs, trace và metrics theo dõi được ranh giới commit, trùng request, lỗi mạng và trạng thái cuối mà không lộ dữ liệu nhạy cảm.
- [ ] Kiểm thử có mô phỏng lỗi đúng **trước, trong và sau** commit, kể cả mất response và retry song song.

---

**Ghi nhớ:** Trong tích hợp API, **“không nhận được phản hồi” không tương đương “máy chủ chưa thay đổi dữ liệu”**. Phân biệt thời điểm lỗi so với **ranh giới commit**, rồi kết hợp **idempotency, tra cứu trạng thái, retry có kiểm soát và cơ chế phục hồi**. Đó là nền tảng để xây dựng hợp đồng request–response đúng đắn, an toàn và đáng tin cậy khi mạng hoặc hệ thống phụ trợ gặp sự cố.
