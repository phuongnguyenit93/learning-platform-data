# Optimistic concurrency với phiên bản tài nguyên, ETag và If-Match

## 1. Hai client sửa cùng một tài nguyên: vì sao kết quả cuối có thể sai?

Giả sử Orders API quản lý một đơn hàng có trạng thái và địa chỉ giao hàng:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response ở thời điểm ban đầu:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v7"
Cache-Control: private, no-store

{
  "id": "ord_42",
  "status": "DRAFT",
  "shippingAddress": "12 Nguyen Van A",
  "note": "Giao giờ hành chính"
}
~~~

Hai ứng dụng cùng đọc phiên bản **v7**:

- **Client A** muốn đổi **shippingAddress**.
- **Client B** muốn đổi **note**.
- Cả hai cùng xây một **PUT chứa toàn bộ biểu diễn** theo dữ liệu đã đọc từ v7.

Nếu server cứ ghi đè không kiểm tra phiên bản, A có thể commit trước, rồi B ghi bản toàn phần từ trạng thái cũ, làm **shippingAddress của A biến mất**. Đây là **lost update**: hai request đều có thể nhận 200 nhưng kết quả cuối không phản ánh ý định của cả hai.

Một ví dụ minh họa:

| Thời điểm | Client A | Client B | Giá trị đang lưu |
| --- | --- | --- | --- |
| T0 | Đọc v7 | Đọc v7 | address=12, note=giờ hành chính |
| T1 | Gửi đổi address=99 | | v7 |
| T2 | Server ghi A | | address=99, note=giờ hành chính |
| T3 | | Gửi bản toàn phần đọc từ v7, đổi note=đầu giờ | v8 |
| T4 | | Server ghi B không kiểm tra version | **address quay về 12**, note=đầu giờ |

**Optimistic concurrency control (OCC)** giải quyết một phần vấn đề bằng cách yêu cầu client chứng minh: **“Tôi chỉ muốn sửa nếu tài nguyên vẫn ở phiên bản tôi đã đọc.”** Trong HTTP, có thể dùng **ETag** để đại diện cho validator của tài nguyên và **If-Match** làm điều kiện trên request ghi.

Bài **“Optimistic concurrency với phiên bản tài nguyên, ETag và If-Match”** thuộc chương **Tính lũy đẳng, đồng thời và tính nhất quán** trong module **INTEGRATION_API_FUNDAMENTALS**. Module xây dựng API như **hợp đồng giao tiếp giữa các hệ thống**, từ request-response, HTTP và dữ liệu trao đổi đến lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng. Chủ đề này kết nối trực tiếp **HTTP preconditions** với **bảo vệ dữ liệu thực tế tại nơi commit**.

**Sau bài học, người học có thể:**

1. Nhận diện **lost update**, read-modify-write race và tình huống sử dụng OCC.
2. Phân biệt **resource version**, **ETag mạnh/yếu**, **If-Match**, **If-None-Match** và những điều kiện HTTP khác.
3. Thiết kế vòng **GET + ETag → PUT/PATCH + If-Match → 2xx/412**, xử lý thiếu điều kiện bằng **428** khi API bắt buộc.
4. Triển khai cập nhật có điều kiện **nguyên tử** trong SQL/transaction hoặc nguồn lưu trữ tương đương.
5. Phân biệt **412 Precondition Failed**, **409 Conflict**, **404/403** và lỗi validation.
6. Phối hợp optimistic concurrency với **Idempotency-Key**, retry sau timeout, side effects, phân quyền và tính nhất quán phân tán.
7. Viết hợp đồng OpenAPI, xử lý trong client và xây ma trận kiểm thử cạnh tranh đồng thời.

> **Nguyên tắc:** **If-Match bảo vệ quyết định ghi dựa trên một phiên bản đã biết; database hoặc nguồn lưu dữ liệu vẫn phải enforce điều kiện ấy một cách nguyên tử.**

## 2. Lost update không chỉ xảy ra với PUT

### 2.1. Read–modify–write tạo cửa sổ cạnh tranh

Mô hình rủi ro:

~~~text
Client A: READ version 7
Client B: READ version 7
Client A: COMPUTE new value
Client B: COMPUTE new value
Client A: WRITE unconditionally
Client B: WRITE unconditionally
~~~

Nếu cả hai ghi vào cùng tài nguyên mà không có điều kiện, request đến sau có thể **ghi đè thay đổi trước**, hoặc các side effects được tạo từ hai trạng thái cũ có thể xung đột.

### 2.2. PATCH cũng có race

PATCH chỉ mô tả cập nhật một phần, nhưng **không tự chống lost update**. Ví dụ:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json

{"shippingAddress":"99 Nguyen Van A"}
~~~

Nếu hai PATCH sửa **hai field độc lập**, backend có thể ghép chúng an toàn trong một số điều kiện. Nhưng nếu hai PATCH cùng sửa một field, hoặc quy tắc nghiệp vụ phụ thuộc **giá trị trường khác**, vẫn có race.

Ví dụ một PATCH đổi **quantity=8** dựa trên **unitPrice=100**, trong khi PATCH khác vừa đổi **unitPrice=200**. Dù không ghi đè trực tiếp cùng trường, business invariant về tổng tiền có thể bị sai nếu không tái kiểm tra state/transaction.

### 2.3. Nhiều request 200 không có nghĩa dữ liệu nhất quán

HTTP status mô tả kết quả một request. Nó không tự bảo đảm nhiều request đồng thời đã được serializable hóa hay mọi invariant được bảo vệ. API cần một chiến lược concurrency và data consistency phù hợp.

### 2.4. OCC và pessimistic locking

- **Optimistic concurrency:** cho phép nhiều bên đọc/sửa dự kiến, chỉ kiểm tra xung đột tại lúc commit. Phù hợp khi xung đột tương đối hiếm.
- **Pessimistic locking:** giữ khóa/lease trong khoảng thao tác, hạn chế các bên cùng ghi ngay từ trước. Có thể hữu ích khi xung đột cao hoặc transaction ngắn nhưng tạo contention/deadlock.

Không có một phương pháp luôn tốt hơn. API thường ưu tiên **ETag/If-Match** để quản lý bản cập nhật client kéo dài qua nhiều HTTP request, vì không nên giữ database lock trong suốt thời gian người dùng mở form chỉnh sửa.

## 3. Resource version là gì?

Một mô hình phổ biến lưu số phiên bản:

~~~text
orders
  id
  tenant_id
  status
  shipping_address
  note
  version
  updated_at
~~~

Khi thay đổi có ý nghĩa đối với tài nguyên được commit, server tăng **version**:

~~~text
version: 7 -> 8 -> 9 ...
~~~

Client đọc version 7, sau đó yêu cầu cập nhật có điều kiện **version vẫn là 7**. Nếu một request khác đã commit version 8, server từ chối ghi dựa trên version 7.

### 3.1. Version là công cụ phát hiện xung đột, không nhất thiết là timestamp

Một số hệ thống dùng **integer monotonic version**, **revision ID**, **opaque commit token** hoặc **content hash** theo quy tắc rõ ràng. Cần bảo đảm **không lặp lại một version cho các state có thể tạo xung đột**, nhất là khi xóa rồi tạo lại cùng ID.

**updatedAt** thường không đủ an toàn khi timestamp có độ phân giải thấp, clock lệch, hai ghi trong một tick, hoặc dữ liệu nhập lại từ bên ngoài. Nó có thể là tín hiệu bổ sung nhưng không nên mặc định là nguồn phát hiện concurrency duy nhất.

### 3.2. Version phải gắn với ranh giới consistency được bảo vệ

Nếu representation của **order** gồm status, shippingAddress và note, thì việc đổi bất kỳ trường nào ảnh hưởng ranh giới write bảo vệ bởi OCC thường phải làm validator không còn so khớp. Nếu ETag chỉ thay khi shippingAddress đổi nhưng backend vẫn cho client PUT bản toàn phần ghi status, có thể không phát hiện lost update ở status.

Định nghĩa rõ:

- Phiên bản áp dụng cho **đơn hàng** hay chỉ **shipping subresource**?
- Những thay đổi nào làm validator đổi?
- Có dùng chung version cho toàn bộ aggregate domain không?
- Có event, snapshot, projection hoặc data import nào cập nhật trạng thái mà không tăng version?

### 3.3. Version monotonic và ABA

Giả sử giá trị từ **A → B → A**. Nếu ETag chỉ hash nội dung hiện tại và cùng representation bytes, validator có thể lại giống lúc đầu, dù tài nguyên đã trải qua một chuỗi thay đổi.

Với một số hợp đồng, **chỉ cần so nội dung**; với hợp đồng yêu cầu nhận biết **mọi thay đổi kể từ khi đọc**, nên dùng monotonic revision/generation để tránh hiện tượng **ABA**. Nếu tài nguyên bị xóa rồi tạo lại cùng ID, cân nhắc **resource generation identifier** ngoài counter version.

**Một ETag trùng không tự mang ý nghĩa lịch sử** trừ khi thiết kế validator đảm bảo điều đó.

## 4. ETag là validator của representation trong HTTP

**ETag** là HTTP response header biểu diễn **entity tag** do server cấp cho một **selected representation** của tài nguyên.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v7"

{"id":"ord_42","status":"DRAFT"}
~~~

Trong hợp đồng này, **"order-42-v7"** là một opaque tag. Client không được tách v7 rồi tự tăng thành v8 hoặc dựa vào cấu trúc chuỗi để xây concurrency algorithm.

### 4.1. ETag không nhất thiết là version number

Server có thể dùng:

- Revision number đã encode theo cách server chọn.
- Hash của representation.
- Opaque token từ storage.
- Giá trị kết hợp resource version, projection variant và generation.

**HTTP không yêu cầu ETag phải là số nguyên hay hash mật mã**. Tag chỉ cần đáp ứng semantics validator mà server công bố/sử dụng.

### 4.2. Entity tag có dấu ngoặc kép

Ví dụ hợp lệ:

~~~http
ETag: "rev-19"
~~~

Dấu **"..."** là một phần cú pháp của entity-tag, không phải vật trang trí nên bỏ trước khi gửi If-Match. Header condition:

~~~http
If-Match: "rev-19"
~~~

Không gửi:

~~~http
If-Match: rev-19
~~~

vì đây không phải cú pháp entity-tag chuẩn.

### 4.3. Opaque nghĩa là client không diễn giải

Client chỉ có nghĩa vụ nhận ETag và truyền lại nguyên giá trị trong If-Match. Server có thể đổi thuật toán tạo tag mà không đổi hành vi API nếu bảo đảm các validator đã phát hành còn được kiểm tra đúng trong phạm vi chính sách.

**Không đưa thông tin nhạy cảm trực tiếp vào tag** như tenant secret, email hoặc nội dung nội bộ có thể giải mã được. Header có thể xuất hiện trong logs/cache.

## 5. Strong ETag và weak ETag khác nhau

Hai dạng thường gặp:

~~~http
ETag: "rev-19"
~~~

và:

~~~http
ETag: W/"rev-19"
~~~

**W/** đánh dấu **weak entity tag**.

### 5.1. Strong validator

Strong entity tag được dùng với **so sánh mạnh**, phục vụ các tình huống cần khẳng định selected representation không thay đổi theo ngữ nghĩa strong validator.

Đối với **If-Match**, HTTP sử dụng **strong comparison**. Vì vậy một ETag yếu **không thể làm điều kiện If-Match khớp** với ETag mạnh, ngay cả khi phần opaque tag trông giống nhau.

### 5.2. Weak validator

Weak ETag phù hợp hơn cho một số cách xác minh cache khi những biểu diễn được coi là tương đương cho mục đích đọc dù bytes khác nhau. Với **If-None-Match** cho GET/HEAD, HTTP dùng **weak comparison**.

Không nên trả duy nhất **W/"v7"** cho một endpoint bắt buộc client sử dụng **If-Match**, vì client không thể dựa vào tag yếu đó để cập nhật theo strong comparison.

### 5.3. Ví dụ so sánh

| Current ETag | Condition | So sánh | Khớp? |
| --- | --- | --- | --- |
| **"v7"** | **If-Match: "v7"** | Mạnh | Có |
| **"v7"** | **If-Match: W/"v7"** | Mạnh | **Không** |
| **W/"v7"** | **If-Match: "v7"** | Mạnh | **Không** |
| **"v8"** | **If-Match: "v7"** | Mạnh | Không |
| **W/"v7"** | **If-None-Match: "v7"** khi GET | Yếu | Có thể khớp theo weak comparison |

**Quan trọng:** Không được tự loại bỏ tiền tố **W/** rồi so chuỗi. Điều đó làm sai HTTP semantics và có thể đánh đồng các representation chưa đủ điều kiện cập nhật an toàn.

## 6. Vòng đời GET → If-Match → commit

### 6.1. Client đọc tài nguyên và lưu ETag

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json

~~~

Server trả:

~~~http
HTTP/1.1 200 OK
ETag: "order-42-v7"
Content-Type: application/json

{
  "id": "ord_42",
  "status": "DRAFT",
  "note": "Giao giờ hành chính"
}
~~~

### 6.2. Client gửi yêu cầu ghi có điều kiện

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Content-Type: application/merge-patch+json

{"note":"Giao đầu giờ"}
~~~

### 6.3. Server kiểm tra điều kiện tại thời điểm commit

Nếu current selected representation vẫn có tag **"order-42-v7"**, và authorization, validation, business invariants đều hợp lệ, server thực hiện update **nguyên tử**, đổi version, tạo ETag mới:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v8"

{
  "id": "ord_42",
  "status": "DRAFT",
  "note": "Giao đầu giờ"
}
~~~

Nếu endpoint không trả body, có thể dùng **204 No Content** với ETag mới khi hợp đồng và HTTP semantics phù hợp.

### 6.4. Precondition fail không phải một lần ghi thành công

Nếu current ETag đã là **"order-42-v8"** nhưng client gửi **If-Match: "order-42-v7"**, điều kiện thất bại. Server thông thường trả **412 Precondition Failed**, không tự ghi đè phiên bản mới.

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Phiên bản tài nguyên đã thay đổi",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "action": "REFETCH_AND_RECONCILE"
}
~~~

**code/action** là extension theo hợp đồng ví dụ dựa trên RFC 9457 Problem Details, không phải member bắt buộc của HTTP/RFC 9457.

## 7. Sequence diagram: hai client cạnh tranh cùng ETag

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant B as Client B
    participant API as Orders API
    participant DB as Database
    A->>API: GET /orders/42
    API-->>A: 200 + ETag "v7"
    B->>API: GET /orders/42
    API-->>B: 200 + ETag "v7"
    A->>API: PATCH + If-Match "v7"
    API->>DB: UPDATE ... WHERE version=7
    DB-->>API: affected=1, version=8
    API-->>A: 200 + ETag "v8"
    B->>API: PATCH + If-Match "v7"
    API->>DB: UPDATE ... WHERE version=7
    DB-->>API: affected=0
    API-->>B: 412 STALE_RESOURCE_VERSION
    B->>API: GET /orders/42
    API-->>B: 200 + current ETag "v8"
    Note over B: Reconcile hoặc yêu cầu người dùng quyết định
~~~

**Không bắt buộc A luôn thắng**. Nếu B giành commit đầu tiên, A phải nhận 412 tương ứng. Điều cần đảm bảo là **cả hai không cùng ghi thành công dựa trên một version cũ**, nếu cùng cạnh tranh trên một ranh giới OCC.

## 8. If-Match là HTTP precondition, không phải header tùy ý

Theo **RFC 9110 HTTP Semantics**, **If-Match** là điều kiện để thực thi request **chỉ khi** giá trị hiện tại khớp entity tag được chỉ định theo **strong comparison**.

~~~http
If-Match: "v7"
~~~

Giải thích: “Chỉ thực hiện request nếu current selected representation có strong ETag khớp **"v7"**.”

### 8.1. If-Match có thể có nhiều entity tags

~~~http
If-Match: "v5", "v6", "v7"
~~~

Server dùng strong comparison, và điều kiện khớp nếu bất kỳ tag nào trong danh sách khớp current selected representation. Với client chỉ sửa một bản đang đọc, thường nên gửi **một tag hiện tại**, tránh vô tình cho phép những phiên bản client không thực sự biết.

### 8.2. If-Match: * là điều kiện tồn tại, không phải version cụ thể

~~~http
If-Match: *
~~~

Điều kiện **\*** khớp nếu có current representation của target resource theo semantics HTTP, không phải một cách thay thế “phiên bản tôi đã đọc”. Nó hữu ích cho một số thao tác yêu cầu tài nguyên đã tồn tại, nhưng **không chống lost update giữa hai phiên bản cùng tồn tại**.

Nếu cần OCC dựa trên phiên bản cụ thể, một API có thể **không coi If-Match: \*** là đủ cho thao tác ghi nhạy cảm, theo contract riêng.

### 8.3. If-Match không nhận bare version integer

Không dùng:

~~~http
If-Match: 7
~~~

như thể đây là syntax entity-tag. Nếu muốn conditional update qua custom version field, phải thiết kế contract riêng; với HTTP ETag, dùng **chuỗi entity-tag hợp lệ** như **If-Match: "v7"**.

### 8.4. Không nhầm If-Match với If-None-Match

**If-None-Match** có semantics ngược lại: điều kiện được thỏa khi entity tag **không khớp** theo quy tắc của phương thức. Với GET/HEAD thường dùng **If-None-Match** và **304 Not Modified** cho cache revalidation. Với thao tác ghi create-only có thể dùng **If-None-Match: \*** để chỉ tạo nếu chưa có representation.

### 8.5. HTTP không tự cung cấp transaction

Ngay cả khi server parse **If-Match** đúng, nếu nó đọc current tag rồi ghi không điều kiện, hai request đồng thời có thể **cùng đi qua bước kiểm tra**. Việc đối chiếu với dữ liệu hiện tại phải kết nối với commit nguyên tử hoặc concurrency primitive tại nguồn dữ liệu.

## 9. Nếu client không gửi If-Match: 428 Precondition Required

Một API muốn mọi ghi nhạy cảm đều có precondition có thể quy định:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json

{"note":"Giao đầu giờ"}
~~~

Nếu thiếu If-Match, server có thể trả:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Yêu cầu cập nhật phải có If-Match",
  "status": 428,
  "code": "PRECONDITION_REQUIRED",
  "action": "GET_RESOURCE_THEN_RETRY"
}
~~~

**428 Precondition Required** được định nghĩa trong **RFC 6585**, dùng khi origin server yêu cầu một request phải có điều kiện để tránh tình trạng ghi đè không kiểm soát. RFC cũng quy định responses với **428** **không được lưu trong cache**.

### 9.1. Không phải mọi PUT/PATCH bắt buộc có If-Match theo HTTP

If-Match là **cơ chế HTTP chuẩn**, nhưng việc **bắt buộc** header cho một endpoint là **chính sách của API**. Một API public có thể cho phép ghi vô điều kiện nếu có lý do, nhưng nên công bố nguy cơ và quyết định rõ.

### 9.2. Có header nhưng sai version là 412, không phải 428

| Tình huống | Status ví dụ | Lý do |
| --- | --- | --- |
| Thiếu If-Match khi endpoint bắt buộc | **428** | Thiếu precondition mà API yêu cầu |
| Có If-Match hợp lệ nhưng không khớp hiện tại | **412** | Precondition thất bại |
| Có If-Match mạnh khớp nhưng trạng thái nghiệp vụ cấm thao tác | **409** hoặc **422** theo contract | Xung đột/quy tắc nghiệp vụ, không phải stale version |
| Không có quyền với tài nguyên | **403** hoặc **404** | Authorization/visibility |
| If-Match có syntax sai | **400** | HTTP header/request không hợp lệ |
| Không có resource cần thiết | **404** hoặc **412** tùy target/precondition và xử lý HTTP | Điều kiện tồn tại/target không thỏa |

### 9.3. Authorization phải được xem xét trước khi lộ version

Không trả ETag hiện tại, owner hoặc trường mới của tài nguyên không thuộc quyền caller chỉ để giải thích “vì sao stale”. Một hệ thống có thể ẩn tồn tại bằng 404 theo chính sách.

## 10. 412 Precondition Failed khác 409 Conflict

### 10.1. 412: request dựa trên trạng thái đã cũ

Client đọc **v7** rồi request:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "order-42-v7"
Content-Type: application/merge-patch+json

{"note":"Giao đầu giờ"}
~~~

Nhưng tài nguyên hiện **v8**; **If-Match** không khớp. Đây là **412 Precondition Failed**. Client thường cần **GET lại**, so thay đổi và quyết định hợp nhất hoặc hỏi người dùng.

### 10.2. 409: resource ở trạng thái hiện tại nhưng nghiệp vụ không cho thao tác

Client đã có ETag **v8** đúng, nhưng muốn đổi trạng thái đơn đã giao từ **DELIVERED** về **DRAFT**, điều business state machine không cho phép.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order-state-transition",
  "title": "Không thể chuyển trạng thái đơn hàng",
  "status": 409,
  "code": "INVALID_STATE_TRANSITION"
}
~~~

**409** ở đây mô tả xung đột với trạng thái tài nguyên/nghiệp vụ, không phải cơ chế HTTP ETag bị sai. Trong hệ thống khác, một quy tắc input/domain có thể dùng **422** nếu phù hợp contract. Đừng chỉ dựa vào tên exception DB để chọn status.

### 10.3. Hai điều kiện có thể cùng sai

Nếu request **If-Match v7** đã cũ và lệnh cũng không hợp lệ ở state v8, server có thể ưu tiên trả **412** khi đánh giá HTTP precondition theo RFC và policy. Client đọc lại v8, sau đó mới đánh giá tính hợp lệ của sửa đổi. Tránh lộ chi tiết state v8 cho caller chưa có quyền.

### 10.4. 200/204 khi precondition thất bại?

RFC 9110 có một ngoại lệ tinh tế: trong một số trường hợp server có thể trả **2xx thay vì 412** nếu xác minh được requested state change **đã thành công trước đó** (ví dụ duplicate request sau mất response). Không nên tùy tiện dùng ngoại lệ này để biến các request stale thành success: server phải có bằng chứng đáng tin request **đã được áp dụng**, không đơn thuần thấy dữ liệu hiện tại ngẫu nhiên giống payload.

Một thiết kế dùng **Idempotency-Key** và durable operation record thường giúp xác minh duplicate an toàn hơn việc suy đoán từ current representation.

## 11. Atomic compare-and-swap ở nơi lưu dữ liệu

### 11.1. Sai: check rồi update tách rời

~~~sql
-- Pseudocode SQL nguy hiểm nếu không có transaction/lock/CAS.
SELECT version FROM orders WHERE id = :id;
-- Nếu = 7...
UPDATE orders
SET note = :new_note
WHERE id = :id;
~~~

Hai request đồng thời có thể đều thấy version 7, rồi lần lượt ghi. Kiểm tra If-Match tại application layer mà không gắn với update nguyên tử **không ngăn lost update**.

### 11.2. Đúng hơn: conditional UPDATE

~~~sql
UPDATE orders
SET
  note = :new_note,
  version = version + 1
WHERE id = :id
  AND tenant_id = :authorized_tenant
  AND version = :expected_version
RETURNING id, version, status, note;
~~~

Trong DB hỗ trợ atomic UPDATE với điều kiện như PostgreSQL, thao tác kiểm tra **version=expected** và cập nhật được thực hiện atomically ở ranh giới row tương ứng. Nếu hai request cùng mong version=7, tại thời điểm commit hợp lệ chỉ request đầu tiên có thể cập nhật row từ version 7; request kia sẽ không match trạng thái mới.

Đây là ví dụ mô hình; hệ thống thực cần transaction, mapping version/tag, authorization và isolation semantics phù hợp DB thực tế. **Không dùng** câu SQL này nguyên văn nếu DB không hỗ trợ **RETURNING** hay cách xử lý lock khác.

### 11.3. Phân biệt affected rows = 0

Không nhận row từ conditional update có thể có nhiều nguyên nhân:

- Không có ID.
- Tài nguyên thuộc tenant khác.
- Resource bị xóa hoặc ẩn theo quyền.
- Version không khớp.
- Điều kiện business bổ sung khiến update bị chặn.

**Không tự trả 412 cho mọi zero-row nếu có thể tiết lộ tài nguyên không thuộc quyền**. Cần phân loại theo chính sách bảo mật và contract, nhưng đừng thực hiện lại ghi vô điều kiện để “xem có thành công không”.

### 11.4. Kiểm tra constraint cùng transaction

Một version match không đủ để bảo vệ mọi domain invariant. Ví dụ khi tăng quantity, vẫn phải bảo đảm **quantity >= 0**, tổng giữ hàng không vượt tồn và trạng thái cho phép thao tác. Các invariant liên quan nhiều row hoặc downstream có thể cần lock, conditional update, transaction isolation, unique constraints, outbox hoặc saga riêng.

**ETag giải quyết lost update theo ranh giới đã chọn, không thay thế mọi kiểm soát nhất quán.**

## 12. Chuyển ETag public thành version nội bộ như thế nào?

Giả sử server dùng:

~~~text
ETag: "ord-42-g3-v7"
~~~

Một parser nội bộ có thể xác minh tag theo format đã phát hành để lấy **resource generation g3** và **version 7**, rồi dùng conditional update.

Nhưng vì ETag là opaque đối với client, **không được cho caller tự gửi version=7 ngoài header rồi bỏ qua kiểm chứng ETag**.

### 12.1. Tag cần có scope

Một tag nội bộ có thể gắn với:

- Resource identifier/tenant.
- Resource generation.
- Revision/version.
- Selected representation variant (media type, projection, content encoding).
- Server-side validator format version.

Tuy vậy, **If-Match theo HTTP so sánh entity-tag của selected representation**, không phải custom version API tự do. Nếu API phát các ETag khác nhau cho từng representation (chẳng hạn JSON đầy đủ so với bản sparse), cần định nghĩa write precondition so với đúng selected representation.

### 12.2. Tránh lấy một chuỗi do client chọn làm version có thẩm quyền

Nếu ETag encode số version dễ đoán, điều đó không nhất thiết sai: **If-Match không phải credential**, và version vốn có thể công khai. Nhưng server phải:

1. Xác định target resource từ request đã xác thực/phân quyền.
2. Xác định current selected representation/validator theo chính sách.
3. So sánh **strong entity-tag**.
4. Dùng **current authoritative row version** làm điều kiện cập nhật nguyên tử.

**Không tin một version do client khai mà không đối chiếu trạng thái hiện tại.**

### 12.3. Tag có thể là opaque random/commit token

Không cần để ETag chứa chính xác version theo cú pháp công khai. Nếu dùng random token hoặc hash, server cần ánh xạ token sang revision hoặc kiểm tra trực tiếp điều kiện trên storage; phải bảo đảm tag không được reuse gây nhận nhầm trạng thái.

## 13. Representation variant: ETag có thể khác dù cùng resource

HTTP ETag gắn với **selected representation**, không nhất thiết “một ETag chung cho mọi hình thức trả dữ liệu”.

### 13.1. Accept/content type và projection

Cùng tài nguyên có thể được trả như:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Accept: application/json
~~~

hoặc:

~~~http
GET /v1/orders/ord_42?fields=id,status HTTP/1.1
Accept: application/json
~~~

Nếu body khác, strong validator có thể/đôi khi cần khác theo representation. Một ETag chỉ tăng khi **note** đổi nhưng projection **id,status** không đổi có thể vẫn phù hợp làm validator cho bản sparse, nhưng **không đủ để bảo vệ PUT toàn phần** dựa trên trường note.

**Đặc tả write precondition phải cho client một validator phù hợp ranh giới write**. Có thể chọn canonical representation riêng cho việc cập nhật, endpoint resource chuẩn, hoặc version token domain được map chặt, miễn đáp ứng semantics HTTP và chống mất cập nhật.

### 13.2. Content-Encoding cũng quan trọng

Cùng JSON có thể được gửi ở dạng **identity** hoặc **gzip**. Khi strong validator phục vụ selected representation data khác nhau ở mức encoding, ETag mạnh có thể cần phân biệt coding variants theo HTTP semantics. Không dùng cùng strong tag cho các biểu diễn content-coded khác nhau nếu điều đó phá strong comparison/cache semantics.

### 13.3. Ngôn ngữ và Vary

Một API hỗ trợ **Accept-Language** có thể localize trường mô tả. Các representation khác nhau phải có cache/ETag policy phù hợp; **Vary** giúp cache biết các chiều chọn biểu diễn, nhưng **không tự bảo vệ OCC** nếu validator của bản localized không gắn với version dữ liệu được sửa.

### 13.4. Dữ liệu tính toán và timestamp thay đổi trên mỗi GET

Nếu response luôn thêm **generatedAt=now** trong body, cùng một resource version có thể tạo bytes khác nhau. Nếu vẫn phát strong ETag cố định, cần xem lại sự phù hợp validator. Thiết kế tốt thường tách metadata volatile khỏi canonical mutable representation hoặc tạo ETag theo nội dung thực sự được bảo vệ.

### 13.5. Authorization variant và an toàn dữ liệu

Hai user có thể thấy projection khác nhau do phân quyền. Không được lấy ETag của một representation đầy đủ để cho user ít quyền ghi trường bị ẩn. ETag **không phải bằng chứng authorization**. Quyền và field-level update permissions vẫn cần kiểm tra.

## 14. PUT, PATCH, DELETE và thao tác trạng thái: đặt If-Match ở đâu?

### 14.1. PUT thay thế một biểu diễn theo contract

~~~http
PUT /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Content-Type: application/json

{
  "id": "ord_42",
  "status": "DRAFT",
  "shippingAddress": "99 Nguyen Van A",
  "note": "Giao giờ hành chính"
}
~~~

Nếu current ETag v7 và domain checks hợp lệ, server thực hiện PUT theo semantics resource, rồi phát ETag mới nếu phù hợp. Nếu current ETag v8, **412** bảo vệ cập nhật dựa trên bản cũ.

**PUT là phương thức idempotent về intended effect theo HTTP semantics, nhưng idempotent không có nghĩa update không cần If-Match**. Một PUT có điều kiện stale có thể thất bại sau lần thành công đầu vì ETag đã đổi.

### 14.2. PATCH với JSON Merge Patch

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Content-Type: application/merge-patch+json

{"note":"Giao đầu giờ"}
~~~

Trong JSON Merge Patch (RFC 7396), **null** thể hiện xóa member, khác với **member vắng mặt**. Cần phân biệt rõ semantics cập nhật và field permissions.

### 14.3. PATCH với JSON Patch

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Content-Type: application/json-patch+json

[
  {"op":"test","path":"/status","value":"DRAFT"},
  {"op":"replace","path":"/note","value":"Giao đầu giờ"}
]
~~~

**test operation** trong RFC 6902 là điều kiện trên dữ liệu tại path; nó có thể bổ sung bảo vệ logic cho patch. Nhưng **test không thay thế If-Match** khi yêu cầu là phát hiện **mọi thay đổi trên resource** từ khi client đọc, kể cả ngoài các field được test.

### 14.4. DELETE có điều kiện

~~~http
DELETE /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
~~~

Nếu tài nguyên đã đổi thành v8 trước khi DELETE, server có thể trả 412 thay vì xóa một trạng thái mà client chưa thấy. Khi tài nguyên đã bị xóa, cách trả 404/412 hoặc xử lý duplicate phải theo HTTP preconditions, visibility và idempotency policy.

### 14.5. Domain action endpoint

Một API dùng:

~~~http
POST /v1/orders/ord_42:confirm HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Idempotency-Key: confirm-ord-42-attempt-1
Content-Type: application/json

{"confirmedBy":"user_42"}
~~~

Nếu hành động confirm có ý nghĩa phụ thuộc version và trạng thái đơn, server có thể yêu cầu **If-Match** để ngăn thao tác trên state cũ. Cần rõ **ETag được lấy từ representation nào** và điều kiện áp vào resource nào, vì POST tới URI action có selected representation khác với URI đơn hàng. Một phương án khác là dùng **expectedVersion** trong body/domain command với contract riêng thay vì khẳng định If-Match ở action URI luôn so với ETag của /orders/ord_42.

**Khi dùng If-Match theo HTTP, target resource là URI nhận request; không tự chuyển precondition sang một tài nguyên khác mà không thiết kế rõ.**

## 15. Header liên quan: If-None-Match, If-Unmodified-Since và Last-Modified

### 15.1. If-None-Match cho cache hoặc create-only

~~~http
GET /v1/orders/ord_42 HTTP/1.1
If-None-Match: "order-42-v7"
~~~

Nếu current representation vẫn khớp theo weak comparison, server có thể trả **304 Not Modified** với GET/HEAD theo HTTP semantics, giúp revalidation cache.

Với create-only:

~~~http
PUT /v1/orders/ord_42 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"id":"ord_42","status":"DRAFT"}
~~~

Điều kiện **If-None-Match: \*** yêu cầu chưa có current representation; nếu đã tồn tại, server từ chối với **412**, giúp tránh ghi đè/tạo trùng ở target đã có. Đây là trường hợp khác với **If-Match**.

### 15.2. If-Unmodified-Since yếu hơn ETag strong

~~~http
If-Unmodified-Since: Fri, 27 Nov 2026 10:00:00 GMT
~~~

Header này yêu cầu resource chưa được sửa sau thời điểm nhất định theo Last-Modified semantics; nhưng timestamp HTTP thường có độ phân giải giây và có thể không phân biệt nhiều cập nhật nhanh. Khi có cả **If-Match** và **If-Unmodified-Since**, HTTP định nghĩa thứ tự đánh giá preconditions, và **If-Match được ưu tiên** theo RFC 9110.

Trong API có cạnh tranh cập nhật cao, **strong ETag/If-Match** thường là lựa chọn phù hợp hơn timestamp-based precondition.

### 15.3. Last-Modified và ETag phục vụ cả caching

Một response GET có thể trả:

~~~http
HTTP/1.1 200 OK
ETag: "order-42-v7"
Last-Modified: Fri, 27 Nov 2026 10:00:00 GMT
Cache-Control: private, no-store
~~~

Last-Modified giúp những client/cache hỗ trợ validator thời gian; ETag cung cấp cơ chế validator tag. Không coi **ETag** là một timestamp hay tự đổi **If-Match** sang **If-Modified-Since** khi cập nhật.

### 15.4. Thứ tự đánh giá HTTP preconditions có ý nghĩa

RFC 9110 quy định thứ tự đánh giá khi một request có nhiều conditional headers: **If-Match** được xét trước **If-Unmodified-Since**, rồi **If-None-Match** và một số điều kiện chỉ áp dụng GET/HEAD. Đừng implement mỗi header tùy thứ tự if-statements mà có thể tạo kết quả trái HTTP semantics.

## 16. Client gặp 412: refetch, reconcile, không tự ghi đè

Khi nhận 412, client nên hiểu rằng phiên bản nó dựa vào **không còn hiện tại**.

### 16.1. Quy trình hợp nhất thay đổi có kiểm soát

~~~text
1. GET lại tài nguyên hiện tại và ETag mới.
2. So old snapshot, desired change và current snapshot.
3. Xác định field nào đã đổi, có xung đột nghiệp vụ không.
4. Nếu thay đổi tương thích, tạo request dựa trên bản mới.
5. Gửi If-Match với ETag mới.
6. Nếu lại nhận 412, retry có giới hạn hoặc hỏi user.
~~~

**Không được tự gửi request lần hai với If-Match: \*** chỉ để vượt 412: làm vậy mất tính bảo vệ phiên bản.

### 16.2. Three-way merge ở client

Giả sử:

| Thuộc tính | Bản người dùng đọc (base) | User định đổi (ours) | Server hiện tại (theirs) |
| --- | --- | --- | --- |
| shippingAddress | 12 | **99** | 12 |
| note | Giờ hành chính | Giờ hành chính | **Giao đầu giờ** |

Nếu client chỉ định đổi address, còn server chỉ đổi note, có thể **merge thành address=99, note=giao đầu giờ**, khi không có invariant phụ thuộc khác. Sau đó ghi theo **ETag mới**.

Nhưng nếu cả hai cùng đổi **shippingAddress**, hoặc note phụ thuộc việc kiểm tra địa chỉ, cần quy tắc ưu tiên/đồng ý, không tự động gộp tùy tiện.

### 16.3. Không retry vô hạn

Nếu 100 client cùng chỉnh một tài nguyên nóng, mọi client tự động GET/merge/PATCH ngay có thể tạo vòng lặp 412 liên tục. Giới hạn retries, thêm backoff/jitter khi cần và cân nhắc workflow lock hoặc server-side command cho nghiệp vụ xung đột cao.

### 16.4. UI nên giải thích xung đột chứ không mất form

Khi người dùng sửa đơn trong vài phút, nếu nhận 412, client nên giữ bản thay đổi chưa lưu, hiển thị “Dữ liệu đã được cập nhật bởi tiến trình khác” và hướng người dùng so sánh/giải quyết, không làm mất nội dung form.


## 17. If-Match không thay thế Idempotency-Key khi retry

### 17.1. Tình huống: đã commit nhưng response mất

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant API as Orders API
    participant DB as Database
    C->>API: PATCH note, If-Match "v7"
    API->>DB: Conditional UPDATE version 7
    DB-->>API: Commit version 8
    API--xC: HTTP 200 + ETag "v8" bị mất
    Note over C: Client thấy timeout
    C->>API: Retry PATCH, If-Match "v7"
    API->>DB: Conditional UPDATE version 7
    DB-->>API: 0 rows, current version 8
    API-->>C: 412 nếu không có thông tin duplicate
~~~

Ở tình huống này **412 sau retry không chứng minh lần ghi đầu thất bại**. Nó chỉ nói điều kiện If-Match v7 không còn đúng ở thời điểm xử lý retry. Có thể là:

- Chính request ban đầu đã thành công.
- Một client khác đã cập nhật trước.
- Request ban đầu thành công và một client khác lại cập nhật sau đó.
- Một quá trình nền đã thay đổi tài nguyên.

Nếu client tự làm lại cùng thay đổi trên v8 mà không kiểm tra, có thể thực hiện side effect lặp lại hoặc ghi đè thay đổi mới.

### 17.2. OCC và idempotency giải quyết hai câu hỏi khác nhau

| Cơ chế | Câu hỏi giải quyết | Không bảo đảm |
| --- | --- | --- |
| **If-Match** | State hiện tại có còn đúng revision tôi đã đọc không? | Retry là cùng business intent đã commit? |
| **Idempotency-Key** | Đây có phải attempt lặp lại của một intent đã được nhận không? | Intent còn hợp lệ để áp trên mọi revision? |
| **Business key** | Đơn hàng/thanh toán này có cùng định danh nghiệp vụ không? | Request là cùng payload hoặc người gọi có quyền? |
| **Operation status** | Intent đã pending, succeeded hay failed? | Quyền caller được tự động bỏ qua khi truy vấn |

**Idempotency-Key không thay thế OCC**, vì hai intent khác nhau cùng sửa tài nguyên vẫn có thể conflict dù key khác nhau. **OCC không thay thế idempotency**, vì cùng intent retry có thể bị 412 sau khi chính nó thành công.

### 17.3. Phối hợp hai cơ chế

Một hợp đồng có thể hỗ trợ:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <token>
If-Match: "order-42-v7"
Idempotency-Key: modify-note-ord-42-req-9
Content-Type: application/merge-patch+json

{"note":"Giao đầu giờ"}
~~~

Server quản lý một operation record theo scope như **tenant + endpoint/operation + idempotency key**, cùng fingerprint của request/intent, state và kết quả:

~~~json
{
  "operationId": "op_9",
  "idempotencyKeyFingerprint": "opaque-fingerprint",
  "state": "SUCCEEDED",
  "resourceId": "ord_42",
  "resultingVersion": 8
}
~~~

Đây là **state nội bộ minh họa**, không phải response bắt buộc hay format được gửi cho caller. Cần lưu state và mutation trong ranh giới nhất quán phù hợp. Một retry với cùng key và payload có thể nhận kết quả đã ghi hoặc trạng thái operation, còn một request mới với key khác và If-Match cũ phải bị đánh giá là stale.

### 17.4. Không tự động trả 200 cho mọi stale precondition

Theo RFC 9110, 2xx trong một số trường hợp precondition không khớp chỉ phù hợp khi server có thể **xác minh requested state change đã thành công trước đó**. Không dùng logic:

~~~text
If-Match cũ + current note trùng desired note => 200
~~~

như bằng chứng đủ cho **một side effect**; hai intent độc lập có thể cùng tạo ra một giá trị nhưng không phải cùng operation. Dùng operation history/idempotency hoặc bằng chứng đủ mạnh theo yêu cầu hệ thống.

### 17.5. Giữ payload, key và ý định ổn định trong retry

Nếu timeout sau POST/PATCH:

- Không tự sinh **Idempotency-Key mới** cho cùng intent, nếu endpoint hỗ trợ.
- Không đổi payload dưới cùng key khi server yêu cầu request fingerprint không đổi.
- Không loại bỏ If-Match cũ để “cho thành công”.
- Ưu tiên tra cứu operation hoặc GET trạng thái có quyền để đối soát.
- Đặt timeout, retry budget và backoff để tránh tăng tải.

## 18. Cập nhật nguyên tử không kết thúc ở một câu SQL

### 18.1. Toàn bộ các cột thuộc một aggregate có thể được cập nhật cùng lúc

Giả sử version, note, status và business invariants nằm trong cùng row. Một conditional update có thể làm được:

~~~sql
UPDATE orders
SET
  note = :new_note,
  version = version + 1,
  updated_at = CURRENT_TIMESTAMP
WHERE id = :id
  AND tenant_id = :authorized_tenant
  AND version = :expected_version
  AND status = 'DRAFT'
RETURNING id, version, note, status;
~~~

Ở đây **version=expected** bảo vệ OCC; **status='DRAFT'** bảo vệ quy tắc chỉ sửa note khi đơn còn draft. Cần phân loại affected=0 theo **visibility, precondition và domain rule** mà không tiết lộ dữ liệu trái quyền.

### 18.2. Nếu mutation liên quan nhiều bảng

Ví dụ xác nhận đơn phải:

1. Đổi status từ DRAFT sang CONFIRMED.
2. Ghi operation record.
3. Tăng reserved quantity trong inventory local.
4. Ghi event cần gửi đi.

Nếu các bước cùng một database, nên xem xét transaction/unique constraints/conditional updates để **commit nhất quán**. Nếu một bước fail sau khi bước khác commit ở transaction riêng, If-Match trên đơn không tự rollback hậu quả.

### 18.3. Transaction và outbox

Trong kiến trúc event-driven, có thể dùng **transactional outbox**:

~~~text
BEGIN TRANSACTION

UPDATE orders
SET status='CONFIRMED', version=version+1
WHERE id=:id AND version=:expected AND tenant_id=:tenant;

if updated rows != 1:
    ROLLBACK
    return appropriate 412/404/409 according to policy

INSERT INTO outbox(event_id, aggregate_id, aggregate_version, payload)
VALUES (:event_id, :id, :new_version, :event_payload);

COMMIT
~~~

Một worker xuất event từ outbox sau commit. Việc phát sự kiện có thể bị lặp; consumer cần **idempotent processing hoặc dedup** theo event ID/version, không suy ra OCC của HTTP tự bảo vệ downstream.

### 18.4. Đừng gọi downstream trước khi biết có được commit

Một trình tự nguy hiểm:

~~~text
1. Gọi Payment API để charge.
2. UPDATE orders WHERE version=7.
3. UPDATE ảnh hưởng 0 row vì current version=8.
4. Trả 412.
~~~

Client nhận 412 nhưng Payment đã bị charge — sai với kỳ vọng precondition ngăn mutation. Nên kiểm tra/claim state nguyên tử trước side effect, dùng outbox/saga/operation tracking và compensation thích hợp. **Không giữ DB transaction mở qua một network call dài chỉ để tránh thiết kế workflow** nếu điều đó gây lock contention và failure khó xử lý.

### 18.5. Commit và response là hai mốc khác nhau

Sau commit, HTTP response có thể bị mất hoặc request bị client cancel. Mọi side effects đã commit không tự biến mất chỉ vì client không thấy 2xx. Đây là lý do cần kết hợp **OCC + idempotency + operation tracking**.

## 19. OCC trên một row không ngăn mọi race nhiều row

### 19.1. Ví dụ write skew

Một hệ thống có quy tắc: **ít nhất một nhân viên trực phải ở trạng thái on-call**. Có hai hàng user A và B đều đang trực. Hai transaction đồng thời:

~~~text
Transaction A đọc: A=on, B=on
Transaction B đọc: A=on, B=on

A cập nhật hàng A -> off, version A tăng
B cập nhật hàng B -> off, version B tăng
~~~

Mỗi transaction dùng OCC **đúng trên hàng mình sửa** và không conflict, nhưng kết quả cuối **không còn ai trực**.

Nếu invariant liên quan **nhiều row**, row-level versions riêng không đủ. Cần một chiến lược:

- Transaction isolation đủ mạnh cho invariant (có thể **Serializable** với cơ chế retry thích hợp).
- Aggregate root/version chung hoặc explicit guard row.
- Constraint/lock bảo vệ tập row liên quan.
- Conditional mutation dựa trên một authority duy nhất.
- Workflow domain thay đổi cách chia aggregate.

### 19.2. Version của aggregate là quyết định ranh giới

Nếu update **order line items** làm thay đổi tổng tiền đơn, một version chung trên order aggregate có thể phát hiện hai thay đổi cạnh tranh trên line items. Nhưng điều đó tăng tỷ lệ conflict nếu rất nhiều field độc lập cùng ghi.

Phân chia version theo subresource có thể giảm conflict, nhưng phải chỉ ra invariant nào vẫn được bảo vệ giữa các subresources.

### 19.3. Distributed transactions không tự đến từ ETag

Order API, Inventory và Payment là ba hệ thống khác nhau. ETag trên Order không thể bảo đảm nguyên tử cập nhật across all services.

Cần saga/compensation, reservation, outbox, idempotency và trạng thái operation phù hợp. Một **412** trước khi tiếp nhận side effect nên có semantics khác với một operation đã accepted nhưng downstream thất bại sau đó.

### 19.4. “Serializable” không có nghĩa không cần xử lý conflict

Khi dùng isolation mạnh, database có thể abort một transaction để bảo vệ invariant. API phải xử lý serialization failure như một dạng concurrency/retry nội bộ có giới hạn, không trả 500 stack trace. Nếu bắt buộc request client đọc version mới, precondition mismatch vẫn cần trả 412 theo contract.

## 20. Read replicas, caches và version consistency

### 20.1. GET từ replica chậm rồi PATCH tại primary

Giả sử primary có **v8**, replica vẫn ở **v7**. Client GET replica nhận ETag v7, rồi PATCH tới primary với If-Match v7 và nhận 412.

Đây **không nhất thiết là một bug OCC**: primary đúng khi từ chối stale precondition. Nhưng UX có thể xấu nếu client liên tục đọc replica lag và không bao giờ thấy v8.

Giải pháp có thể:

- Đọc authoritative source cho mutation workflows.
- Dùng read-your-writes routing/session consistency.
- Cấu hình replica lag/consistency watermark.
- Sau 412, cung cấp cách GET phiên bản đủ mới nếu contract cần.
- Không tự bỏ If-Match để che replication lag.

### 20.2. Cache cung cấp ETag cũ

Nếu CDN/shared cache trả v7 dù origin có v8, client PATCH origin sẽ nhận 412. Nếu cache sai phạm vi tenant hoặc authorization, nguy cơ còn nghiêm trọng hơn.

Cần thiết kế **Cache-Control**, **Vary**, **Authorization**, ETag và cache invalidation đúng nhu cầu. Các response nhạy cảm có thể dùng:

~~~http
Cache-Control: private, no-store
~~~

Đây là một lựa chọn bảo thủ cho dữ liệu cá nhân hóa, không phải quy định mọi GET có ETag đều phải no-store. **ETag có ích cho conditional GET/cache dù không dùng OCC**.

### 20.3. 304 và 412 phục vụ mục đích khác nhau

- **304 Not Modified:** thường đáp ứng GET/HEAD **If-None-Match** khi representation chưa thay đổi.
- **412 Precondition Failed:** điều kiện request ghi (ví dụ **If-Match**) thất bại; không thực hiện mutation dự kiến.

Không trả 304 cho một PATCH có If-Match stale. Không coi 412 là “not modified, vậy thành công”.

### 20.4. ETag của collection không tự là ETag của item

~~~http
GET /v1/orders HTTP/1.1
ETag: "orders-collection-page-v10"
~~~

ETag trên danh sách/page xác minh **selected representation của trang collection**, không tự là validator của **/v1/orders/ord_42**. Nếu muốn PATCH item có If-Match, client nên lấy **ETag của target item**, không dùng ETag của trang danh sách trừ khi API định nghĩa rõ precondition trên resource phù hợp.

### 20.5. HEAD có thể giúp lấy validator nhưng phải đúng policy

HTTP **HEAD** trả headers tương ứng với selected representation của GET trong các điều kiện thích hợp, không có response body. Nếu API hỗ trợ HEAD và ETag, client có thể dùng để kiểm tra validator với ít dữ liệu truyền. Tuy nhiên, HEAD không tự thay thế việc hiểu thay đổi để merge; chỉ nhận ETag mới mà không biết current body có thể không đủ xử lý 412.

## 21. Bảo mật: ETag không phải credential hoặc quyền truy cập

### 21.1. Một ETag có thể bị đoán mà không làm lộ quyền

~~~http
If-Match: "order-42-v8"
~~~

Nếu token này dễ đoán, server vẫn phải:

1. Xác thực caller.
2. Kiểm tra tenant/ownership/field-level permissions.
3. Kiểm tra business state.
4. So strong ETag/expected version.
5. Commit nguyên tử.

**ETag là concurrency validator, không phải bí mật thay thế authorization**. Không thiết kế “ai biết version thì được cập nhật”.

### 21.2. Không dùng lỗi 412 để dò tài nguyên người khác

Một attacker có thể thử nhiều order IDs và If-Match values để quan sát 404/412/403 khác nhau.

Nếu chính sách cần che sự tồn tại tài nguyên, phải tránh phản hồi cho người không có quyền với thông tin như:

~~~json
{
  "code": "STALE_RESOURCE_VERSION",
  "currentVersion": 18,
  "ownerTenant": "tenant-b"
}
~~~

Một response có thể chỉ cung cấp lỗi visibility 404/403 chung mà không tiết lộ ETag hoặc current state, nếu caller không được phép đọc.

### 21.3. ETag có thể làm lộ metadata nếu thiết kế thiếu thận trọng

Một tag chứa timestamp nội bộ, sequence toàn cục hoặc tenant identifier có thể tiết lộ mức hoạt động/hạ tầng. Cân nhắc opaque token, HMAC hoặc format khác phù hợp khi thông tin này nhạy cảm. Nhưng **HMAC/opaque không thay thế per-resource authorization**.

### 21.4. Logging và telemetry

Không log raw body nhạy cảm chỉ để xem update conflict. Có thể ghi:

~~~json
{
  "event": "conditional_write_rejected",
  "route": "PATCH /v1/orders/{id}",
  "status": 412,
  "reason": "stale_etag",
  "requestId": "req_7f42",
  "operationClass": "order-edit"
}
~~~

Không đưa raw Authorization, customer PII, owner tenant khác hoặc request IDs riêng lẻ vào metric labels có cardinality cao.

### 21.5. Cache key và user-specific representations

Nếu user A và user B được phép thấy các field khác nhau, việc dùng chung cache/ETag mà không tính **Vary** và quyền có thể gây rò rỉ. Server cần bảo đảm selected representation đúng authorization trước khi phát body/ETag, và không xem một strong ETag trùng là dấu hiệu hai user có cùng quyền.

## 22. Response sau PUT/PATCH: phát ETag mới cho đúng

### 22.1. PATCH thành công và validator mới

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v8"

{
  "id": "ord_42",
  "status": "DRAFT",
  "note": "Giao đầu giờ"
}
~~~

Với PATCH, server có thể cung cấp validator mới khi biết selected representation tương ứng và đã commit. Nếu trả 204, **ETag trong response** có thể giúp client tiếp tục phiên cập nhật khi chính sách validator phù hợp.

### 22.2. Ràng buộc đặc biệt của PUT trong RFC 9110

**RFC 9110 đặt điều kiện chặt cho validator trong response PUT thành công**: origin server **không được gửi ETag/Last-Modified validator** cho response PUT thành công **trừ khi** representation data từ request được lưu **không qua biến đổi nội dung** và validator phản ánh representation mới tương ứng.

Ví dụ nếu PUT nhận:

~~~json
{
  "id": "ord_42",
  "note": "  Giao đầu giờ  "
}
~~~

nhưng server trim note, normalize/transform representation trước khi lưu, **không được phát ETag như validator trong response PUT thành công** theo điều kiện trên. Client có thể cần **GET** lại để nhận representation chuẩn và ETag mới.

### 22.3. Đừng chỉ đổi version trong header nếu body sai

Nếu server trả ETag v8 nhưng body lại từ replica v7, client có thể lưu sai base state. Cần bảo đảm response body/validator nhất quán theo selected representation và trạng thái commit. Với eventual consistency, phải công bố đường read-after-write thích hợp.

### 22.4. Những thay đổi không làm đổi body nhưng tăng revision

Có thể có những cập nhật metadata nội bộ khiến domain version tăng nhưng selected representation JSON không đổi. Khi dùng monotonic revision làm strong ETag, cần xác định validator policy nhất quán. **Strong validator phải thay khi representation data thay đổi**, nhưng việc chọn chính xác những thay đổi nào có ảnh hưởng phụ thuộc representation và consistency contract. Không biến mỗi lần GET thành phát ETag mới vô cớ nếu client cần cache/conditional requests hiệu quả.

## 23. Phối hợp với background workers và event sourcing

### 23.1. Worker cũng là một concurrent writer

Một user đang sửa note, đồng thời worker tự đổi status do thanh toán hoàn tất. Nếu worker cập nhật status mà **không tăng version bảo vệ toàn resource**, client PUT dựa trên bản cũ có thể ghi đè status mới.

Mọi luồng ghi nằm trong ranh giới OCC — HTTP handler, job worker, scheduler, admin tool, data import — đều phải tuân thủ cùng **version bump/conditional mutation** hoặc một cơ chế tương đương.

### 23.2. Event-sourced aggregate và expected revision

Với event store, command handler có thể append event với **expected aggregate revision**:

~~~text
appendEvent(
    streamId = "order-42",
    expectedRevision = 7,
    event = OrderNoteChanged(...)
)
~~~

Nếu stream đã là revision 8, append có điều kiện bị từ chối. API có thể ánh xạ lỗi đó thành **412** nếu nó đến từ HTTP If-Match stale, nhưng phải xử lý domain conflict và authorization riêng.

### 23.3. Read model/projection có thể trễ

Một event store có authoritative revision 8 nhưng read projection mới đến 7. Nếu GET dùng projection v7, PATCH authoritative revision 8 sẽ gặp 412. Nếu yêu cầu UX không chấp nhận vòng lặp, cần session consistency/watermark hoặc đọc nguồn có thẩm quyền cho thao tác ghi.

### 23.4. Command bất đồng bộ cần expectedVersion trong operation

Nếu POST tạo job để cập nhật đơn sau vài phút, resource có thể thay đổi trong khi chờ. Hợp đồng phải xác định:

- **Precondition được kiểm tra lúc tiếp nhận** hay lúc worker commit?
- If-Match trên URI job hay URI order?
- Expected version có được ghi bền vững trong command không?
- Nếu stale tại lúc chạy, job chuyển thành **FAILED_CONFLICT** và client tra cứu thế nào?
- Có retry worker mà không tạo side effect trùng không?

Một **202 Accepted** không hứa command cuối cùng chắc chắn thành công. GET job có thể trả **200 với state=failed và reason=STALE_VERSION** nếu đọc operation status thành công.

## 24. Viết error contract rõ ràng cho xung đột phiên bản

### 24.1. Catalog các loại lỗi gần nhau

| Tình huống | HTTP status ví dụ | Mã public | Hướng xử lý |
| --- | --- | --- | --- |
| Thiếu If-Match trên endpoint bắt buộc | **428** | PRECONDITION_REQUIRED | GET lấy ETag rồi gửi lại |
| ETag stale | **412** | STALE_RESOURCE_VERSION | GET, reconcile, retry có giới hạn |
| ETag malformed | **400** | INVALID_IF_MATCH | Sửa syntax header |
| Weak ETag gửi trong If-Match | **412** khi không khớp strong comparator | STALE_RESOURCE_VERSION | Lấy strong ETag đúng |
| Không có quyền | **403/404** | ACCESS_DENIED/RESOURCE_NOT_FOUND | Không cố xem dữ liệu trái quyền |
| Phiên bản đúng nhưng transition cấm | **409** | INVALID_STATE_TRANSITION | Giải quyết state nghiệp vụ |
| JSON Patch test failure | Theo RFC 5789/RFC 6902 và policy, thường **409/422** hoặc khác | PATCH_TEST_FAILED | Đọc lại/sửa patch |
| Request body không hợp lệ | **400/422** | VALIDATION_FAILED | Sửa input |
| Downstream quá tải | **503** | SERVICE_UNAVAILABLE | Backoff/tra cứu operation |
| Hết rate-limit | **429** | RATE_LIMIT_EXCEEDED | Dùng Retry-After và retry budget |
| Lỗi DB không phân loại | **500/503** | INTERNAL_ERROR/SERVICE_UNAVAILABLE | Không lộ stack/SQL |

**Mỗi status ở đây là lựa chọn thông thường hoặc theo hợp đồng**, không có luật nói mọi domain conflict phải 409. HTTP precondition failure theo If-Match nên thể hiện **412** khi request nếu không có precondition sẽ đáp ứng các yêu cầu xử lý thông thường; cần tôn trọng quy tắc đánh giá preconditions của HTTP.

### 24.2. Problem Details cho 412

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_412_a1

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Tài nguyên đã thay đổi sau lần đọc gần nhất",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION",
  "requestId": "req_412_a1",
  "action": "REFETCH_AND_RECONCILE"
}
~~~

**code/requestId/action** là extensions theo hợp đồng RFC 9457, không bắt buộc trong Problem Details. Tránh echo dữ liệu hiện tại không được phép hoặc SQL/internal exception.

### 24.3. Có nên trả current ETag trong 412?

Đây là **quyết định chính sách**:

- Nếu caller có quyền đọc representation hiện tại, server có thể cung cấp thông tin giúp fetch/merge, nhưng phải không làm lẫn ETag của **error representation** với ETag của **target resource**.
- Cách ít mơ hồ là hướng client **GET lại URI tài nguyên** để nhận selected representation và ETag hiện tại.
- Nếu caller thiếu quyền đọc, không cung cấp current version/ETag.

Không dùng body lỗi 412 như một đường rò dữ liệu cho user có quyền ghi hạn chế nhưng không có quyền đọc toàn bộ.

### 24.4. 428 không tự giải quyết race

Nếu trả 428 khi thiếu If-Match nhưng sau đó mọi request có header đều được chấp nhận bất kể giá trị, đó chỉ là validation hình thức. Cần verify strong tag và enforce atomic compare-and-swap.

## 25. OpenAPI 3.1 mô tả ETag và precondition contract

Ví dụ schema rút gọn cho một endpoint chỉnh sửa đơn:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Concurrency API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, status, note]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [DRAFT, CONFIRMED, SHIPPED]
        note:
          type: string
    MergePatchOrder:
      type: object
      additionalProperties: false
      properties:
        note:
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
  /v1/orders/{orderId}:
    parameters:
      - in: path
        name: orderId
        required: true
        schema:
          type: string
    get:
      summary: Đọc đơn và current strong ETag
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Representation hiện tại của đơn được phép xem.
          headers:
            ETag:
              description: Strong ETag để dùng với If-Match.
              schema:
                type: string
              example: '"order-42-v7"'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '304':
          description: Nếu có GET conditional request tương ứng.
        '401':
          description: Cần xác thực.
        '403':
          description: Không đủ quyền xem.
        '404':
          description: Không có resource có thể cung cấp.
    patch:
      summary: Sửa note nếu tài nguyên chưa thay đổi
      description: >
        Server bắt buộc If-Match là strong ETag phù hợp
        của representation /v1/orders/{orderId}. Nếu
        tài nguyên đổi, trả 412; nếu thiếu header, 428.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: If-Match
          required: true
          description: >
            Entity-tag hợp lệ có dấu nháy kép, ví dụ "order-42-v7".
            Không tự suy ra/tăng version ở phía client.
          schema:
            type: string
          example: '"order-42-v7"'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              $ref: '#/components/schemas/MergePatchOrder'
      responses:
        '200':
          description: Ghi thành công, trả biểu diễn mới và validator.
          headers:
            ETag:
              description: ETag của representation mới nếu có.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '204':
          description: Ghi thành công, không trả body.
          headers:
            ETag:
              description: Validator mới nếu được cung cấp.
              schema:
                type: string
        '400':
          description: Header/body sai cú pháp.
        '401':
          description: Thiếu hoặc sai credential.
        '403':
          description: Không đủ quyền cập nhật.
        '404':
          description: Tài nguyên không thể cung cấp.
        '409':
          description: Xung đột quy tắc nghiệp vụ.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '412':
          description: If-Match không khớp current ETag.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '428':
          description: If-Match bắt buộc nhưng bị thiếu.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
~~~

### 25.1. OpenAPI có thể mô tả những gì?

- GET trả **ETag**.
- PATCH bắt buộc header **If-Match** và body media type.
- Status 200/204/400/401/403/404/409/412/428.
- Problem Details với mã lỗi/action.
- ETag phải là strong tag của target representation và không nên tự phân tích.

### 25.2. Những gì OpenAPI không tự đảm bảo

- Resource version bump của tất cả writers.
- Conditional UPDATE thực sự nguyên tử.
- Không có write skew giữa nhiều bảng.
- ETag strong/weak so sánh đúng.
- ETag và representation cùng một bản snapshot.
- Worker/downstream side effect không được chạy khi precondition fail.
- Retry duplicate sau lost response được đối soát.
- Caching/replica lag không khiến client liên tục nhận ETag cũ.

**Các điều kiện này cần integration tests, concurrency tests, code review và cơ chế lưu trữ phù hợp.**

## 26. Thực hành với curl: đọc, cập nhật và xử lý stale ETag

**api.example.test** là host minh họa. Thử với môi trường được phép, dữ liệu giả, không dùng token thật trong tài liệu hoặc log.

### 26.1. GET để lấy ETag

~~~bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/orders/ord_42'
~~~

Response mong đợi minh họa:

~~~http
HTTP/1.1 200 OK
ETag: "order-42-v7"
Content-Type: application/json

{"id":"ord_42","status":"DRAFT","note":"Giao giờ hành chính"}
~~~

### 26.2. PATCH với If-Match đã nhận

~~~bash
curl -i -X PATCH \
  'https://api.example.test/v1/orders/ord_42' \
  -H 'If-Match: "order-42-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"note":"Giao đầu giờ"}'
~~~

Kỳ vọng: khi version còn v7 và các điều kiện khác hợp lệ, PATCH có thể thành công và trả ETag mới.

### 26.3. Gửi lại If-Match cũ

~~~bash
curl -i -X PATCH \
  'https://api.example.test/v1/orders/ord_42' \
  -H 'If-Match: "order-42-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"note":"Giao đầu giờ"}'
~~~

Nếu tài nguyên đã là v8 và không có cơ chế xác minh duplicate đã thành công, server thường trả **412**.

### 26.4. Bỏ If-Match

~~~bash
curl -i -X PATCH \
  'https://api.example.test/v1/orders/ord_42' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"note":"Giao đầu giờ"}'
~~~

Nếu endpoint bắt buộc conditional write, kỳ vọng **428** theo hợp đồng.

### 26.5. Thử weak ETag không phù hợp

~~~bash
curl -i -X PATCH \
  'https://api.example.test/v1/orders/ord_42' \
  -H 'If-Match: W/"order-42-v8"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"note":"Thay đổi từ client khác"}'
~~~

Với current strong ETag **"order-42-v8"**, weak tag trong If-Match **không khớp theo strong comparison**. Một API đúng không được loại tiền tố W/ và cho phép cập nhật.

### 26.6. Cẩn thận với trace và Authorization

**curl -v** có thể in request headers. Đừng chia sẻ output chứa bearer token, cookies, customer data hoặc full body. Curl có thể exit code 0 dù nhận 412; test phải assert **HTTP status và response headers**, không chỉ process exit code.

## 27. Thư viện client: giữ ETag cùng bản dữ liệu mà nó xác minh

Một lỗi client thường gặp: form đang giữ snapshot **v7** nhưng một tác vụ khác tự cập nhật ETag cache thành **v8**. Client gửi **dữ liệu tính từ v7** với **If-Match v8** và vô tình vượt qua check, vì validator mới không gắn với trạng thái user đã đọc.

### 27.1. Lưu snapshot và validator cùng một phiên bản

~~~typescript
type OrderEditSnapshot = {
  resource: {
    id: string;
    status: string;
    note: string;
  };
  etag: string; // raw ETag header, gồm dấu nháy kép
};

type EditResult =
  | { kind: "saved"; snapshot: OrderEditSnapshot }
  | { kind: "conflict"; action: "REFETCH_AND_RECONCILE" }
  | { kind: "denied" }
  | { kind: "invalid"; code: string };

async function saveNote(snapshot: OrderEditSnapshot, newNote: string)
  : Promise<EditResult> {
  const response = await fetch("/v1/orders/" + snapshot.resource.id, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/merge-patch+json",
      "If-Match": snapshot.etag
    },
    body: JSON.stringify({ note: newNote })
  });

  if (response.status === 412) {
    return { kind: "conflict", action: "REFETCH_AND_RECONCILE" };
  }

  if (response.status === 401 || response.status === 403 ||
      response.status === 404) {
    return { kind: "denied" };
  }

  if (!response.ok) {
    return { kind: "invalid", code: "API_ERROR" };
  }

  const resource = await response.json();
  const etag = response.headers.get("ETag");
  if (!etag) {
    // Không suy ra ETag mới; GET lại khi cần chỉnh tiếp.
    return { kind: "saved", snapshot: {
      resource, etag: ""
    }};
  }
  return { kind: "saved", snapshot: { resource, etag } };
}
~~~

**Pseudocode kiểu TypeScript:** ví dụ giả định endpoint trả **200 JSON** khi thành công. Một client production cần xử lý 204 không có body, 428, network timeout, idempotency, authorization và ETag không có/weak theo contract. Không nên coi chuỗi etag rỗng là validator có thể dùng; khi cần chỉnh tiếp phải GET lại.

### 27.2. Không tự thay ETag của form bằng ETag do request khác lấy được

ETag nên được lưu cùng **base representation đã dùng tạo bản sửa đổi**. Nếu background poll thấy v8, client có thể hiển thị “đã có thay đổi” và mời refetch, nhưng không tự gán v8 cho form xây từ v7.

### 27.3. Xử lý nhiều tab hoặc SDK dùng chung cache

Một app có hai tab có thể cùng sửa ord_42. Tab A lưu v8, tab B vẫn giữ v7. Tab B nên nhận 412, so dữ liệu và chỉ ghi sau khi người dùng xác nhận hoặc merge an toàn. Không tối ưu bằng “always overwrite” khi gặp conflict trừ khi API có endpoint/role công khai riêng cho thao tác ghi đè có chủ đích.


## 28. Ma trận 65 tình huống kiểm thử optimistic concurrency

Một bộ kiểm thử cần xác minh **HTTP contract, storage atomicity, domain invariant, authorization, client recovery và downstream side effects**. Kiểm tra một PATCH tuần tự rồi nhận 200/412 chưa chứng minh ứng dụng chặn lost update dưới cạnh tranh.

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | GET item hợp lệ | 200, strong ETag và body nhất quán |
| 2 | GET item không có quyền | 403/404 theo policy, không lộ ETag |
| 3 | PATCH với strong If-Match hiện tại | Ghi thành công, version/validator mới |
| 4 | PATCH với ETag stale | 412, không ghi đè current state |
| 5 | PATCH thiếu If-Match khi bắt buộc | 428, không mutation |
| 6 | If-Match sai cú pháp | 400 hoặc lỗi parse phù hợp, không crash |
| 7 | Weak ETag gửi trong If-Match | Không khớp strong comparison |
| 8 | If-Match list có strong ETag đúng | Đánh giá danh sách theo HTTP |
| 9 | If-Match list toàn tag cũ | 412 nếu precondition được xét |
| 10 | If-Match: * với resource tồn tại | Đúng existence semantics, kiểm tra policy về exact revision |
| 11 | If-Match: * với resource không tồn tại | Không xem là exact-version update |
| 12 | If-None-Match: * khi tạo target chưa có | Create-only theo contract |
| 13 | If-None-Match: * khi target đã có | 412, không overwrite |
| 14 | GET If-None-Match khớp | 304 theo HTTP semantics |
| 15 | Weak ETag trong If-None-Match GET | Weak comparison hoạt động |
| 16 | Có cả If-Match và If-Unmodified-Since | Đúng thứ tự preconditions |
| 17 | Last-Modified với hai update cùng giây | Nhận biết giới hạn timestamp |
| 18 | Hai PATCH cùng v7 sửa cùng field | Không có hai distinct commits dựa trên v7 |
| 19 | Hai PUT cùng v7 | Một mutation thắng, một stale |
| 20 | Hai PATCH v7 sửa các field khác nhau | OCC toàn resource hoặc policy merge minh bạch |
| 21 | 100 PATCH cùng version tại nhiều replica | Không lost update/version counter sai |
| 22 | Code check-then-write tách riêng | Regression test phát hiện race |
| 23 | Conditional UPDATE version=expected | Atomic compare-and-swap đúng |
| 24 | Affected=0 do thiếu ID | Trả lỗi an toàn, không lộ metadata |
| 25 | Affected=0 do sai tenant | Không tiết lộ version của tenant khác |
| 26 | Affected=0 do stale | 412 với mã public ổn định nếu có quyền |
| 27 | If-Match đúng nhưng domain transition cấm | 409/422 theo contract, không ghi |
| 28 | Input sai và stale đồng thời | Phân loại theo HTTP/precondition policy |
| 29 | Authorization thu hồi giữa GET/PATCH | Quyền được kiểm tra lúc ghi |
| 30 | Field-level permission không cho sửa status | ETag đúng vẫn không vượt quyền |
| 31 | Worker nền đổi status | Version bump khiến client stale |
| 32 | Worker không bump version | Test phát hiện lost update tiềm ẩn |
| 33 | Delete rồi recreate cùng ID | Generation không nhận nhầm revision cũ |
| 34 | State A → B → A | ABA behavior theo yêu cầu revision |
| 35 | Hai ghi cùng timestamp | Không dùng timestamp như concurrency token không đủ mạnh |
| 36 | PUT có server-side transformation | Validator sau PUT tuân RFC 9110 |
| 37 | PATCH trả body v8 nhưng ETag v7 | Test phát hiện mismatch |
| 38 | PATCH 204 không body | Client không cố parse JSON rỗng |
| 39 | Sparse GET tag dùng cho full PUT | Write boundary vẫn được bảo vệ |
| 40 | gzip/identity variants | Strong ETag semantics theo representation |
| 41 | Localization/projection variants | Vary/validator/cache đúng |
| 42 | ETag collection dùng PATCH item | Không dùng nhầm validator target |
| 43 | GET replica lag rồi PATCH primary | 412 và đường refetch version mới |
| 44 | Cached v7 trong khi origin v8 | Không silently overwrite |
| 45 | Form v7 nhưng poller cập nhật tag v8 | Không ghép tag v8 với form cũ |
| 46 | PATCH commit v8, response mất | Client không kết luận chưa commit |
| 47 | Retry If-Match v7 sau commit | 412 hoặc verified duplicate outcome |
| 48 | Retry cùng Idempotency-Key và payload | Không commit side effect trùng |
| 49 | Cùng Idempotency-Key, payload khác | Conflict, không dùng lại result sai |
| 50 | Gọi Payment trước khi CAS stale | Test phát hiện side effect không được phép |
| 51 | Mutation + outbox trong transaction | Event chỉ tồn tại nếu commit thành công |
| 52 | Publish outbox duplicate | Consumer xử lý idempotently |
| 53 | Hai transaction sửa các row khác nhau | Cross-row invariant không bị write skew |
| 54 | Event store expected revision stale | Append fail; API mapping đúng |
| 55 | Async job stale lúc commit | Job failed conflict, có operation status |
| 56 | Proxy cache/đổi 412 | Không nhầm ETag error response với target ETag |
| 57 | Client đổi If-Match thành * sau 412 | Policy chặn bypass exact revision |
| 58 | Tag lộ timestamp/sequence nhạy cảm | Không vượt privacy policy |
| 59 | Nâng cấp backend đổi ETag format | Compatibility/fail safe |
| 60 | 412 lặp liên tục trên hot resource | Retry budget/backoff tránh storm |
| 61 | DB serialization failure/deadlock | Recovery/response an toàn, không SQL stack |
| 62 | HEAD cung cấp ETag rồi PATCH | Validator đúng target representation |
| 63 | ETag của resource khác có cùng số version | Không update nhầm item |
| 64 | Hai tenant có resource ID/version giống nhau | Không cross-tenant authorization |
| 65 | Header If-Match với casing khác nhau | Parse header names case-insensitive |

### 28.1. Test concurrent CAS có hàng rào đồng bộ

~~~text
seed order version=7, note="old"
ensure client A and client B both GET version 7

launch PATCH A with If-Match "v7"
launch PATCH B with If-Match "v7"
wait for both responses

assert exactly one distinct mutation committed version 8
assert persisted version == 8
assert persisted note equals winner's change
assert loser did not overwrite state
assert loser did not cause downstream side effect
~~~

Không nên chỉ chèn một lệnh sleep rồi xem đó là kiểm thử đồng thời chính xác. Có thể dùng barrier/test hooks/controllable storage delay, thực hiện nhiều lần và kiểm tra storage thực tế.

### 28.2. Property-based tests

Với một resource có initial version **n**, nếu N writers cạnh tranh cùng **expectedVersion=n**, và mỗi mutation thành công đều tăng revision trên cùng row bằng atomic CAS, thì **tối đa một distinct mutation** có thể commit từ revision n.

~~~text
distinctCommittedMutationsFromVersion(n) <= 1
staleWritersMustNotOverwriteCommittedState
~~~

Nếu server có cơ chế trả 2xx cho một **verified duplicate** sau response mất, **số response 2xx** có thể lớn hơn số mutation đã commit. Test phải xem **persisted state, operation records và side effects**, không chỉ đếm status.

### 28.3. Fault injection và privacy

Ngoài status, cần kiểm tra:

- Client timeout **trước** commit, **sau** commit và trong lúc response.
- Worker crash giữa ghi resource và phát event.
- Cache/replica stale, nhiều request chạm cùng resource hot.
- Caller thiếu quyền, caller của tenant khác và field-level permission.
- 412 không chứa owner tenant, SQL, stack trace hoặc dữ liệu phiên bản mới không được phép.
- Đúng Content-Type Problem Details và ETag header không bị gắn nhầm vào error representation.
- Headers/tokens được redact trong telemetry.

## 29. Bài tập tình huống: hai nhân viên sửa địa chỉ và xác nhận đơn

**Bối cảnh:** Nhân viên A sửa địa chỉ giao hàng, nhân viên B xác nhận đơn để gửi kho. Cả hai đọc cùng **version 18**:

~~~http
HTTP/1.1 200 OK
ETag: "order-ord42-g2-v18"
Content-Type: application/json

{
  "id": "ord_42",
  "status": "DRAFT",
  "shippingAddress": "12 Nguyen Van A",
  "note": "Giao giờ hành chính"
}
~~~

A gửi:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "order-ord42-g2-v18"
Content-Type: application/merge-patch+json

{"shippingAddress":"99 Nguyen Van A"}
~~~

B gửi gần như đồng thời:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "order-ord42-g2-v18"
Content-Type: application/merge-patch+json

{"status":"CONFIRMED"}
~~~

Giả sử A commit trước, tài nguyên lên **v19**, address=99, status vẫn DRAFT. Request của B với If-Match v18 **phải không ghi đè v19**. B thường nhận **412**, đọc lại v19, biết địa chỉ đã thay đổi, kiểm tra domain rule cho xác nhận đơn rồi gửi lại theo current ETag nếu được phép.

### 29.1. Vì sao B không được “nhanh tay” sửa If-Match thành *?

**If-Match: \*** chỉ nói target có current representation, không khẳng định B đã đọc current revision. Nếu một trạng thái mới khiến việc confirm bị cấm, bỏ exact-version guard sẽ tạo race hoặc xung đột nghiệp vụ.

### 29.2. Nếu hai PATCH sửa hai field khác nhau, có cần 412?

Với **resource-wide revision**, vẫn có thể trả 412: sự thay đổi địa chỉ có thể ảnh hưởng điều kiện xác nhận đơn. Một hợp đồng field-level merge chỉ hợp lệ khi biết các thay đổi độc lập và bảo vệ domain invariants.

### 29.3. Nếu B gọi Inventory trước khi kiểm tra If-Match?

Có thể đã giữ hàng dù B nhận 412. Cần thay thứ tự admission/commit, dùng transaction/outbox hoặc saga và compensation theo workflow; không dựa vào version header để rollback tác động ở dịch vụ khác.

### 29.4. Nếu B GET lại qua replica nhưng vẫn nhận v18?

GET qua replica lag có thể làm B lặp 412. Cần đường đọc authoritative hoặc consistency watermark, không tắt version check.

### 29.5. Nếu B đã confirm thành công nhưng response bị mất?

Lần retry với If-Match v18 có thể nhận 412, không chứng minh B thất bại. Tra cứu operation/idempotency hoặc state hiện tại để đối soát.

### 29.6. Hướng triển khai

1. GET trả strong ETag, selected representation và quyền đọc phù hợp.
2. Client giữ snapshot và ETag cùng revision.
3. PATCH/PUT cần If-Match exact revision theo policy.
4. Server authenticate/authorize, parse precondition và validate input.
5. Conditional update atomically, đồng thời bảo vệ business invariants.
6. Mutation và event/operation record được commit nhất quán.
7. Trả ETag/body mới khi được phép theo RFC.
8. Stale trả 412 với mã máy đọc được; client refetch/reconcile.
9. Domain transition không hợp lệ dù version đúng trả 409 hoặc 422 theo hợp đồng.
10. Timeout/lost response được đối soát, không tự tạo intent mới.

### 29.7. Câu hỏi tự đánh giá

1. ETag là validator của gì theo HTTP?
2. Weak ETag khác strong ETag ở điều kiện If-Match thế nào?
3. 428 khác 412 điểm nào?
4. Vì sao cùng revision chỉ nên có tối đa một writer thắng atomic CAS?
5. Affected rows=0 có luôn chứng minh stale không?
6. Idempotency-Key giải quyết vấn đề nào khác If-Match?
7. Khi nào cần 409 dù ETag hợp lệ?
8. Vì sao row-level OCC không bảo vệ mọi invariant cross-row?
9. Vì sao PUT idempotent vẫn có thể gây lost update nếu thiếu version guard?
10. Nếu GET v7 từ replica, primary v8 nên làm gì?
11. Khi nào server có thể trả 2xx cho verified duplicate sau precondition fail?
12. Ràng buộc đặc biệt của RFC 9110 với ETag trong success PUT là gì?
13. Nếu user không có quyền đọc ord_42, có nên trả current ETag trong lỗi 412 không?
14. Event consumer cần gì khi outbox phát lại một event?
15. Form v7 có nên dùng tag v8 mà poller vừa lấy được không?

**Gợi ý:** (1) Selected representation. (2) If-Match dùng strong comparison. (3) Thiếu điều kiện vs điều kiện không thỏa. (4) Một version chỉ được tiêu thụ một lần theo CAS. (5) Không, còn missing/forbidden/domain predicate. (6) Dedup các attempt của một intent. (7) Xung đột trạng thái nghiệp vụ. (8) Có write skew. (9) Idempotence khác concurrent lost-update protection. (10) Từ chối stale và hỗ trợ đọc đủ mới. (11) Khi có bằng chứng requested change đã thực hiện trước đó. (12) Không phát validator nếu PUT representation đã biến đổi. (13) Không. (14) Idempotency/dedup. (15) Không.

## 30. Checklist thiết kế và review trước khi phát hành

1. **Ranh giới:** OCC áp trên item, subresource hay domain aggregate?
2. **Nguồn version:** Revision monotonic, generation, timestamp hay hash có tính chất gì?
3. **All writers:** API handler, scheduler, worker, admin tool, migration có bump version đúng?
4. **Strong ETag:** GET cung cấp validator dùng được cho If-Match?
5. **Syntax:** Dấu nháy kép, weak tags, multiple tags, wildcard được xử lý theo RFC?
6. **HTTP semantics:** 412/428/409/400/403/404 được phân loại rõ?
7. **Precondition required:** Có bắt buộc If-Match; If-Match:* có đủ theo policy?
8. **Atomicity:** Check version và update nằm trong CAS/transaction ở authoritative storage?
9. **Affected=0:** Có phân biệt stale/missing/forbidden mà không lộ dữ liệu?
10. **Business invariants:** Có constraints/transaction/isolation phù hợp, nhất là nhiều row?
11. **Write skew:** Cross-row invariant được bảo vệ dù update các row khác nhau?
12. **PUT:** Response validator tuân ràng buộc server transformation của RFC 9110?
13. **PATCH:** Merge Patch null, JSON Patch test và field permissions rõ?
14. **Target URI:** If-Match áp đúng selected representation của URI nhận request?
15. **Representation variants:** Projection, content encoding, localization và Vary được xét?
16. **ETag+body:** Có nhất quán với cùng commit không?
17. **Cache/replica:** Có đường GET đủ mới khi client nhận 412?
18. **Auth:** Tenant, owner, scope và field-level permissions được kiểm tra lại?
19. **Privacy:** 412 không lộ current version, owner hoặc dữ liệu ngoài quyền?
20. **Idempotency:** Retry sau response mất có operation tracking, không double side effect?
21. **Outbox:** Side effect sau commit đúng, consumer có dedup khi publish lặp?
22. **Async:** Expected version được kiểm tra tại thời điểm commit job?
23. **Client snapshot:** Dữ liệu form và ETag lưu cùng revision, không tự nâng tag?
24. **UX:** Có cách giữ thay đổi chưa lưu và xử lý merge/conflict?
25. **Retry:** Có budget/backoff; không đổi If-Match thành * để bỏ qua 412?
26. **OpenAPI:** GET ETag và PATCH If-Match, body/status/errors được mô tả?
27. **Observability:** Đo 412/428/409 theo route, không có PII trong metrics labels?
28. **Performance:** Đã đo row contention, transaction retries, conflict rates và hot keys?
29. **Test:** Có thử race thật, timeout sau commit, stale replicas, security và side effects?
30. **Rollout:** Chuyển từ unconditional update sang If-Match có kế hoạch tương thích SDK/client?
31. **Documentation:** Client hiểu chính xác lấy ETag, dùng lại tag và phục hồi khi stale?

## 31. Ghi nhớ

- **Optimistic concurrency control** phát hiện cập nhật dựa trên state cũ mà không giữ khóa xuyên toàn bộ phiên chỉnh sửa của client.
- **ETag là HTTP validator của selected representation**, có thể được server tạo dựa trên resource revision nhưng vẫn phải được client xem là opaque.
- **If-Match dùng strong comparison**; weak ETag với **W/** không đủ để khớp. **If-Match:\*** chỉ kiểm tra tồn tại, không thay exact version.
- Chu trình cơ bản là **GET + strong ETag → PUT/PATCH + If-Match → cập nhật nguyên tử + ETag mới hoặc 412**.
- **428** được dùng khi thiếu điều kiện mà API bắt buộc; **412** khi precondition không khớp; **409** cho xung đột domain dù version đúng theo hợp đồng.
- **Atomic compare-and-swap** là trọng tâm: đọc version rồi UPDATE vô điều kiện vẫn gây lost update.
- OCC trên một row **không bảo vệ mọi invariant nhiều row**, cũng không tự đảm bảo transaction nhiều service. Cần constraints, isolation, outbox, saga và idempotency khi thích hợp.
- **If-Match khác Idempotency-Key**: response mất sau commit có thể khiến retry nhận 412 dù lệnh trước đã thành công.
- **Strong ETag và body phải nhất quán**, đặc biệt với content encoding, projection, caching/replica và quy tắc PUT có transform theo RFC 9110.
- **Client phải giữ base state cùng ETag**, refetch/reconcile khi gặp 412; không tự tăng version, không tự chuyển thành wildcard.
- **ETag không phải credential**. Authorization, tenant isolation, audit và bảo vệ dữ liệu trong error response vẫn bắt buộc.
- Hợp đồng chính xác bao gồm cả **semantics, ranh giới write, hành động recovery, versioning và kiểm thử đồng thời**.

**Tài liệu chuẩn tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585), [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) và [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).

Một API tích hợp đáng tin cậy không chỉ hỏi **“request có quyền và đúng định dạng để sửa không?”**, mà còn phải bảo đảm **“trạng thái client dựa vào có còn đúng ngay tại thời điểm commit hay không?”**. **Phiên bản tài nguyên, ETag, If-Match và cập nhật nguyên tử** tạo thành cơ sở rõ ràng để trả lời câu hỏi đó.
