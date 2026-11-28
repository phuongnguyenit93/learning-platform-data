# Trạng thái tại phía gọi, phía phục vụ và các hệ thống phụ thuộc

## 1. Một HTTP request có thể “thất bại” ở client nhưng đã thành công ở server

Hãy tưởng tượng ứng dụng bán hàng gọi API để tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-attempt-8f42

{
  "externalOrderId": "partner-a-20261127-42",
  "sku": "SKU-42",
  "quantity": 1
}
~~~

Ứng dụng chờ 3 giây rồi nhận **timeout**. Người dùng nhìn thấy “Không thể tạo đơn”. Có phải đơn hàng chắc chắn chưa được tạo?

**Không thể kết luận như vậy chỉ từ timeout.** Một khả năng là yêu cầu chưa tới API. Một khả năng khác là API đã tạo đơn và giữ tồn kho thành công, nhưng response bị chậm hoặc mất trên đường về. Trong cả hai trường hợp, phía gọi có thể nhìn thấy cùng một lỗi timeout, trong khi trạng thái dữ liệu khác hoàn toàn.

Để thiết kế một **hợp đồng API giữa các hệ thống**, cần phân biệt rõ ba góc nhìn:

1. **Phía gọi (caller/client):** biết đã chuẩn bị request, gửi đi, quan sát response hay timeout; không tự nhìn được mọi thay đổi ở server.
2. **Phía phục vụ (server/API):** biết request đã đến lớp nào, được xác thực/kiểm tra, đã thực hiện những thao tác nào, đã commit dữ liệu chưa, và đã thử gửi response chưa.
3. **Các hệ thống phụ thuộc (downstream):** có thể đã đọc/ghi dữ liệu, giữ tồn kho, xử lý thanh toán, ghi message vào hàng đợi hoặc trả lỗi cho API. Trạng thái của chúng không nhất thiết trùng trạng thái tại server.

Bài học thuộc chương **Vòng đời request–response và ranh giới lỗi qua mạng** của module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu là hiểu ranh giới quan sát và cách thiết kế API phù hợp với nhu cầu tích hợp về **tính đúng đắn, độ tin cậy, bảo mật, hiệu năng và khả năng tương thích**.

Sau bài, người học cần trả lời được: *khi một request thất bại, chính xác điều gì đã được quan sát, điều gì chắc chắn xảy ra và điều gì vẫn chưa biết?*

## 2. Ba phía có những trạng thái khác nhau

### 2.1. Bảng trạng thái tham chiếu

| Phía | Một số trạng thái có thể quan sát | Điều không thể tự suy ra |
| --- | --- | --- |
| **Client** | Chưa gửi, đang kết nối, đang gửi, chờ response, đã nhận HTTP response, timeout, hủy, lỗi kết nối | Server đã commit hay chưa chỉ dựa trên lỗi mạng |
| **API server** | Chưa nhận, đã nhận một phần/đầy đủ, đã parse, đã xác thực, đã validate, đang xử lý, đã ghi DB, đang gọi downstream, đã tạo response, đã ghi response ra kết nối | Client đã nhận và xử lý response thành công |
| **Downstream** | Chưa thấy lệnh, đã nhận, đang xử lý, đã commit, đã trả lời, đã phát event, đang chờ hoặc lỗi | Caller ngoài cùng đã biết kết quả hay chưa |

Các nhãn này là **mô hình phân tích**, không phải trạng thái tiêu chuẩn chung do HTTP bắt buộc mỗi ứng dụng lưu trữ. Một sản phẩm có thể cài đặt nhiều trạng thái chi tiết hơn hoặc đơn giản hơn.

Ví dụ: server ghi xong response lên socket chỉ biết đã bàn giao dữ liệu cho tầng mạng ở mức tương ứng; nó **không chứng minh** ứng dụng client đã đọc toàn bộ, lưu kết quả và cập nhật giao diện. Tương tự, TCP acknowledgment ở mức giao thức truyền tải không phải xác nhận nghiệp vụ đã commit.

### 2.2. Không có một đồng hồ trạng thái chung

Cùng một thời điểm, ba phía có thể đang ở các trạng thái khác nhau:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant D as Dịch vụ tồn kho
    C->>A: POST /orders
    Note over C: Đang chờ response
    A->>D: Reserve(SKU-42, 1)
    D->>D: Commit giữ tồn kho
    D-->>A: 200 Reserved
    A->>A: Commit đơn hàng
    Note over A: Đơn đã được tạo
    A--xC: 201 Created (response mất)
    Note over C: Timeout, kết quả chưa biết
~~~

Sau luồng này:

- **Client:** biết mình không nhận được response thành công, nhưng **không biết đơn đã tồn tại hay chưa**.
- **API:** có thể biết đơn và dữ liệu liên quan đã được commit; việc gửi response thất bại không tự động rollback.
- **Downstream:** đã giữ tồn kho, dù client ngoài cùng không nhận được thông báo.

**Trạng thái yêu cầu của client**, **trạng thái xử lý của server** và **trạng thái nghiệp vụ đã lưu** là các khái niệm khác nhau.

## 3. Theo dõi vòng đời một request từ đầu đến cuối

Một HTTP request đi qua nhiều bước, đôi khi có proxy, gateway, bộ cân bằng tải, dịch vụ ứng dụng, cơ sở dữ liệu và hàng đợi.

~~~text
Caller
  ├─ Chuẩn bị payload và thông tin xác thực
  ├─ DNS / kết nối TCP / bắt tay TLS (tùy hạ tầng)
  ├─ Gửi HTTP request
  │
  v
Gateway / Proxy
  ├─ Nhận request, kiểm tra kích thước và quota
  ├─ Xác thực / định tuyến / chuyển tiếp
  │
  v
API Server
  ├─ Parse và validate
  ├─ Xác thực / phân quyền nghiệp vụ
  ├─ Xử lý và gọi downstream
  ├─ Commit hoặc ghi nhận kết quả
  ├─ Tạo HTTP response
  │
  v
Gateway / Network
  │
  v
Caller
  ├─ Nhận status, headers và body
  ├─ Giải mã và kiểm tra kết quả
  └─ Cập nhật trạng thái phía gọi
~~~

Bất kỳ đường nối nào cũng có thể gặp lỗi hoặc timeout. Cần xác định **điểm thất bại** trước khi quyết định retry và trước khi khẳng định kết quả nghiệp vụ.

### 3.1. Trước khi request rời client

Một số lỗi có thể được xác định tương đối chắc chắn ngay tại client, ví dụ:

- Payload không vượt qua validation cục bộ và ứng dụng **không gọi** HTTP client.
- Không tạo được request vì cấu hình URL không hợp lệ.
- Hệ thống chủ động chặn thao tác khi người dùng chưa được xác thực, trước khi gửi dữ liệu.

Trong các tình huống đó, nếu không có nỗ lực gửi nào khác cho cùng thao tác, request cụ thể **chưa được phát đi**. Đây là một bằng chứng mạnh hơn nhiều so với việc “đã gọi HTTP client nhưng thư viện báo lỗi”.

Ngược lại, một lỗi trong quá trình kết nối hoặc ghi dữ liệu vào socket cần xem xét chi tiết: proxy, cơ chế retry ngầm của thư viện hoặc thành phần trung gian có thể đã nhận và chuyển tiếp request. Không nên tự phân loại mọi lỗi kết nối là “server chắc chắn chưa nhận”.

### 3.2. Khi đang gửi request

Với body lớn, server có thể nhận:

- Chưa nhận byte nào.
- Đã nhận header và một phần body.
- Đã nhận đủ body nhưng chưa gọi handler.
- Đã bắt đầu xử lý body theo streaming.
- Đã xử lý xong dù client chưa biết.

HTTP không mặc định yêu cầu tất cả ứng dụng phải chờ nhận đủ body mới tạo tác dụng phụ. Một API có streaming ingest có thể đã tiêu thụ một phần dữ liệu trước khi kết nối đứt. Đối với thao tác ghi, cần nêu rõ **khi nào kết quả được xem là chấp nhận/commit**, có giao dịch nguyên tử hay có cơ chế khôi phục.

Thông báo kiểu “request body sent” tại client chỉ nói thư viện đã thực hiện bước gửi theo cách của nó; đây không phải chứng nhận server đã lưu dữ liệu thành công.

### 3.3. Trong khi xử lý và gọi downstream

API có thể:

1. Validate request thành công.
2. Gọi dịch vụ tồn kho và nhận xác nhận đã giữ hàng.
3. Ghi đơn vào cơ sở dữ liệu.
4. Phát sự kiện **OrderCreated**.
5. Gửi response cho client.

Nếu bước 4 hoặc 5 lỗi, ta cần biết **bước nào đã commit**. Không thể lấy HTTP response cuối cùng để tự suy ra toàn bộ các thao tác bên trong được rollback.

Một response có thể thất bại sau khi thao tác quan trọng đã thành công; cũng có thể thành công ở mức nhận yêu cầu nhưng quá trình nghiệp vụ còn chưa hoàn tất.

### 3.4. Khi response quay lại client

Tương tự request, response có thể bị mất/trễ hoặc chỉ đến một phần. Có những trường hợp:

- Gateway nhận được response backend nhưng không chuyển được cho client.
- Client nhận header **200 OK** nhưng body bị cắt giữa chừng.
- Client đã nhận hết body nhưng ứng dụng lỗi khi parse hoặc xử lý.
- Client xử lý response rồi giao diện bị lỗi, dẫn đến người dùng nghĩ thao tác chưa hoàn tất.

Cần phân biệt **response đã được tạo**, **response đã được nhận**, **response hợp lệ theo hợp đồng** và **nghiệp vụ đã được người dùng nhìn thấy**. Đây là các mốc khác nhau.

## 4. Ma trận thời điểm lỗi và mức độ chắc chắn

Giả sử thao tác là **POST tạo đơn** có tác dụng phụ, không thể coi retry tùy ý là an toàn.

| Điểm phát hiện lỗi | Client quan sát | Điều có thể chắc chắn | Điều còn chưa biết | Bước tiếp theo phù hợp |
| --- | --- | --- | --- | --- |
| Validation cục bộ từ chối trước khi gửi | Lỗi ngay trên ứng dụng | Request này chưa được gửi | Có thao tác khác đã tạo đơn hay chưa | Sửa dữ liệu; kiểm tra nếu có thao tác trước |
| DNS/kết nối gặp lỗi | Lỗi kết nối | Không nhận response nghiệp vụ | Có proxy hoặc một attempt khác đã nhận/gửi không | Dựa vào log/attempt và chính sách retry |
| Đứt kết nối khi gửi body | Connection reset | Không có response đầy đủ | Server nhận/commit bao nhiêu | Tra cứu bằng khóa nghiệp vụ/idempotency |
| API trả **400** do validation | HTTP 400 và lỗi có cấu trúc | Server báo request không hợp lệ | Có thể có thành phần ngoài hợp đồng đã tác động nếu triển khai sai | Sửa đầu vào; không retry nguyên dạng |
| API nhận downstream timeout | Có thể HTTP 504/503/5xx | API không có kết quả downstream được xác nhận trong thời hạn | Downstream đã commit hay chưa | Đối soát trạng thái, retry có kiểm soát |
| Server commit rồi response mất | Client timeout | Client không biết kết quả | Server có thể đã hoàn tất thành công | Retry cùng idempotency key hoặc tra cứu |
| Nhận **202 Accepted** | HTTP 202 và mã job | Yêu cầu đã được tiếp nhận ở mức contract quy định | Công việc nền đã hoàn tất chưa | Theo dõi trạng thái job |
| Nhận **201 Created** và body hợp lệ | HTTP 201 và ID tài nguyên | Server công bố tài nguyên đã tạo theo hợp đồng | Các tác vụ sau response nếu có đã hoàn tất chưa | Ghi nhận ID; kiểm tra trạng thái phụ trợ nếu cần |
| Nhận body bị cắt | Lỗi đọc/parse | Có phần response đến client | Trạng thái thực tế có thể đã thành công | Không suy diễn từ body thiếu; tra cứu |
| Client chủ động hủy khi đang chờ | Cancelled | Client không còn chờ | Handler và downstream có dừng không | Kiểm tra hậu quả trước khi tạo request mới |

**Mức độ chắc chắn phụ thuộc bằng chứng quan sát.** Log server ghi “đã bắt đầu xử lý” không tương đương “đã commit”. Log “đã trả HTTP 201” chưa chắc client nhận. Và client nhận 202 không tương đương mọi hệ thống phụ thuộc đều hoàn tất.

## 5. Phân biệt HTTP status, trạng thái transport và trạng thái nghiệp vụ

### 5.1. HTTP status là một phần của hợp đồng, không phải toàn bộ sự thật

Một số mã trạng thái thường gặp trong tích hợp:

| Mã hoặc tình huống | Ý nghĩa ở mức HTTP thường gặp | Điều cần tránh suy diễn |
| --- | --- | --- |
| **200 OK** | Request đã thành công theo semantics endpoint và response được trả | Mọi tác vụ bất đồng bộ liên quan đã hoàn tất |
| **201 Created** | Server báo tài nguyên đã được tạo | Mọi hệ thống ngoại vi đều cập nhật ngay |
| **202 Accepted** | Yêu cầu đã được chấp nhận để xử lý, có thể chưa hoàn tất | Tác vụ đã thành công hoặc sẽ chắc chắn thành công |
| **204 No Content** | Xử lý thành công nhưng không có response body | Không cần kiểm tra trạng thái nghiệp vụ khác theo hợp đồng |
| **400 Bad Request** | Request không đáp ứng yêu cầu | Có thể retry nguyên body để tự hết lỗi |
| **401 / 403** | Thiếu chứng thực phù hợp / không được phép | Nên tự động retry liên tục với cùng credentials |
| **404 Not Found** | Server không tìm thấy biểu diễn tài nguyên được yêu cầu | Mọi dữ liệu liên quan chắc chắn chưa từng tồn tại |
| **409 Conflict** | Request xung đột với trạng thái hiện tại | Hệ thống tự giải quyết được bằng retry vô điều kiện |
| **412 Precondition Failed** | Điều kiện như **If-Match** không thỏa | Nên bỏ điều kiện rồi ghi đè |
| **429 Too Many Requests** | Vượt giới hạn tốc độ | Retry ngay lập tức với tốc độ cũ |
| **500 Internal Server Error** | Server gặp tình huống không thể hoàn thành theo cách dự kiến | Không có tác dụng phụ nào xảy ra |
| **502 Bad Gateway** | Gateway nhận response không hợp lệ từ upstream | Upstream chắc chắn chưa xử lý |
| **503 Service Unavailable** | Server tạm thời không thể xử lý | Retry ngay, vô hạn là an toàn |
| **504 Gateway Timeout** | Gateway không nhận phản hồi upstream kịp thời | Upstream chắc chắn chưa commit |

Mã trạng thái là **quan sát tại lớp HTTP của thành phần trả response**. Một số lỗi có thể do gateway tạo ra trước khi request đến ứng dụng; một số khác do chính ứng dụng. Việc phân biệt nguồn phát giúp điều tra, nhưng không thay thế thông tin về giao dịch nghiệp vụ.

**HTTP 499** thường xuất hiện trong log một số reverse proxy để biểu thị client đóng kết nối; đây là mã **không chuẩn** của HTTP. Nó mô tả góc nhìn proxy về kết nối, không chứng nhận backend đã hủy xử lý.

### 5.2. “Success” trong body có thể có nhiều giai đoạn

Ví dụ endpoint nhập đơn bất đồng bộ:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/import-jobs/job_42
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "queued"
}
~~~

Server đã xác nhận **đã nhận nhiệm vụ để xử lý** theo hợp đồng của endpoint. Nó chưa thể khẳng định toàn bộ đơn đã được nhập.

Một API có thể định nghĩa các trạng thái job:

~~~text
queued -> running -> succeeded
                 \-> failed
                 \-> cancelled
~~~

Nhưng cần làm rõ trường hợp **partial_success** nếu batch cho phép thành công một phần, cũng như cách xử lý job mất kết nối, retry nội bộ và giữ kết quả. Các tên trạng thái trên chỉ là ví dụ; hệ thống cần công bố tập trạng thái chính thức.

### 5.3. Lỗi nghiệp vụ khác lỗi cơ sở hạ tầng

“Không đủ tồn kho” là một kết quả nghiệp vụ có thể xác định; “dịch vụ tồn kho timeout” là sự thiếu chắc chắn về trạng thái từ phía gọi. Hai tình huống không nên bị gộp thành một mã chung **ORDER_FAILED**, vì cách xử lý tiếp theo khác nhau.

- Nếu downstream trả kết quả xác thực **OUT_OF_STOCK**, client thường cần thay đổi số lượng hoặc lựa chọn sản phẩm.
- Nếu downstream timeout, có thể trạng thái giữ tồn kho đã xảy ra; cần đối soát trước khi gửi lệnh giữ mới.
- Nếu phía API chưa thể biết chắc, response có thể công bố trạng thái đang xử lý/không xác định với **operationId** để client tra cứu, nếu mô hình nghiệp vụ cho phép.

Thiết kế tốt phải cho phép client **quyết định được hành động** sau lỗi: sửa đầu vào, chờ, kiểm tra trạng thái, retry an toàn hoặc chuyển hỗ trợ.

## 6. Một tình huống ba hệ thống: tạo đơn và giữ tồn kho

Giả sử hệ thống bán hàng **A** (caller) gửi POST đến **Order API B** (server), trong khi B phải gọi **Inventory C** (downstream) để giữ sản phẩm.

**Yêu cầu nghiệp vụ:** mỗi **externalOrderId** chỉ được tạo một đơn logic; chỉ trả trạng thái đã xác nhận hoàn tất khi đơn và phần giữ tồn kho đã được ghi nhận theo chính sách của B.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as A - Client
    participant B as B - Order API
    participant DB as B - Order DB
    participant C as C - Inventory
    A->>B: POST /orders (Idempotency-Key K)
    B->>B: Auth, validate, kiểm tra K
    B->>C: Reserve(orderId, sku, qty)
    C->>C: Ghi nhận giữ hàng
    C-->>B: Reserved
    B->>DB: Commit Order + trạng thái Reserved
    DB-->>B: Commit OK
    B-->>A: 201 Created + orderId
~~~

Sơ đồ này là **luồng thành công minh họa**. Nếu C đã giữ hàng nhưng DB của B commit thất bại, cần cơ chế xử lý bất nhất như **hủy giữ hàng (compensation)**, retry có kiểm soát, lưu trạng thái chờ đối soát hoặc thiết kế lại thứ tự bước. Sơ đồ không có nghĩa hai cơ sở dữ liệu của B và C nằm trong một giao dịch nguyên tử.

### 6.1. Cách nhìn khi C timeout

Giả sử B gửi lệnh Reserve đến C nhưng không thấy response trước deadline.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as A - Client
    participant B as B - Order API
    participant C as C - Inventory
    A->>B: POST /orders, key K
    B->>C: Reserve, operationId R
    C->>C: Có thể commit giữ hàng
    C--xB: Phản hồi trễ/mất
    Note over B: Không biết R đã commit chưa
    B-->>A: 503 hoặc trạng thái pending theo hợp đồng
    Note over A: Cần truy vấn/tiếp tục cùng định danh
~~~

**Điểm quan trọng:** B không thể suy ra **C chưa giữ tồn kho** chỉ từ việc C không phản hồi. Nếu B gửi một lệnh Reserve mới với một định danh khác, C có thể giữ hai lần. Vì vậy mỗi thao tác quan trọng cần có **định danh ổn định** để kiểm tra và thực hiện idempotency.

Khi B đã trả trạng thái pending, server cần có cơ chế theo dõi/đối soát để làm rõ kết quả cuối. Không nên chọn **202 Accepted** nếu server chưa có bằng chứng đã tiếp nhận yêu cầu đúng theo hợp đồng; ví dụ queue hoặc trạng thái job chưa được lưu bền vững.

### 6.2. Cách nhìn khi B commit rồi response mất

Giả sử C đã giữ hàng, B đã commit đơn và định gửi **201 Created**, nhưng A timeout.

**Ở A:** chưa có response thành công.

**Ở B:** có đơn hàng **ord_42**, đã xác nhận trạng thái theo hợp đồng.

**Ở C:** có bản ghi giữ hàng cho operation R.

Hành động phù hợp của A là **kiểm tra trạng thái bằng externalOrderId hoặc operationId**, hoặc retry **cùng Idempotency-Key K** nếu contract hỗ trợ. Hành động không an toàn là tạo một request mới với ID khác để “chắc chắn thành công”.

### 6.3. Trường hợp một hệ thống đã commit, hệ thống còn lại chưa

| B - Order DB | C - Inventory | Trạng thái cần quản lý |
| --- | --- | --- |
| Chưa ghi | Chưa giữ hàng | Chưa bắt đầu/đã từ chối; có thể xử lý lại khi phù hợp |
| Đã ghi **pending** | Chưa biết C đã giữ chưa | Cần tra cứu/đối soát C; không khẳng định thành công |
| Đã ghi đơn | C đã giữ hàng | Có thể hoàn tất theo hợp đồng sau khi xác nhận đủ điều kiện |
| Đã ghi đơn | C từ chối giữ hàng | Cần chuyển trạng thái đơn, hủy hoặc quy trình nghiệp vụ bù |
| Chưa commit đơn | C đã giữ hàng | Nguy cơ giữ hàng mồ côi; cần bù hoặc khôi phục |
| B/C có trạng thái lệch do event đến muộn | Không đồng nhất | Cần quy tắc đối soát, ưu tiên nguồn sự thật và xử lý trùng |

**Không có giao dịch ACID duy nhất** xuyên các dịch vụ độc lập trừ khi hệ thống triển khai cơ chế giao dịch phân tán với các ràng buộc cụ thể. Thực tế nhiều kiến trúc chọn **saga/compensation**, idempotency và eventual consistency. Cần làm rõ thao tác bù có thể thất bại và phải được retry/giám sát.

## 7. Xác định ranh giới “đã nhận”, “đã xử lý” và “đã commit”

Trong thiết kế tích hợp, các mốc sau nên được phân biệt tường minh:

| Mốc | Ví dụ bằng chứng | Chưa đảm bảo điều gì? |
| --- | --- | --- |
| **Đã nhận byte** | Proxy đọc được request | Request hợp lệ hay đã đến application handler |
| **Đã chấp nhận** | API validate và lưu job/operation vào kho bền vững | Nghiệp vụ đã hoàn tất |
| **Đã bắt đầu xử lý** | Worker lấy job, ghi trạng thái running | Hệ thống phụ thuộc đã commit |
| **Đã commit cục bộ** | DB của API ghi giao dịch thành công | Downstream đã đồng nhất |
| **Đã xác nhận downstream** | Nhận kết quả tin cậy từ hệ thống phụ thuộc | Client ngoài cùng đã nhận response |
| **Đã phản hồi HTTP** | Server/gateway gửi response theo đường truyền | Ứng dụng client đã đọc và chấp nhận |
| **Đã ghi nhận tại client** | Client parse, validate và lưu ID/trạng thái | Người dùng chắc chắn đã quan sát kết quả trên UI |

Câu “server đã xử lý” thường **mơ hồ**: đã vào handler, đã lưu DB, đã nhận từ đối tác hay đã gửi response? Cần dùng những mốc cụ thể thay cho một chữ “processed” không có định nghĩa.

### 7.1. Điểm commit và transaction boundary

Một API có thể ghi nhiều bảng trong **một giao dịch DB** để bảo đảm **hoặc tất cả hoặc không** ở phạm vi DB đó. Nhưng lời gọi HTTP đến C và ghi vào DB của B là **hai ranh giới commit khác nhau**.

Ví dụ không an toàn:

~~~text
1. Trừ tồn kho ở C, C commit.
2. Ghi đơn ở B, DB lỗi.
3. B trả 500.
4. Caller retry bằng request mới.
5. C trừ tồn kho thêm một lần.
~~~

Cần chọn chiến lược: thay đổi thứ tự hoạt động, sử dụng operationId nhất quán và idempotency ở C, lưu trạng thái trung gian, hoặc thiết kế cơ chế bù/đối soát. Không có một thứ tự các bước đơn giản nào tự giải quyết mọi kiểu lỗi phân tán.

## 8. Hủy request và timeout: thông tin về thời gian chờ, không phải nút undo

### 8.1. Client-side timeout là giới hạn chờ của client

~~~text
T0: Client gửi POST.
T1: Server nhận và bắt đầu thao tác.
T2: Client hết timeout và ngừng chờ.
T3: Downstream hoàn tất.
T4: Server commit và cố trả response.
~~~

Nếu **T2 < T4**, việc client thấy timeout không có nghĩa server dừng ở T2. Một số framework có cancellation token hoặc phát hiện socket bị đóng, nhưng handler có thể **không tự động hủy** mọi thao tác đã gọi và không thể đơn phương rollback những gì downstream đã commit.

### 8.2. Server-side timeout có nhiều lớp

| Timeout | Nơi đặt | Dấu hiệu cần xem xét |
| --- | --- | --- |
| **Connect timeout** | Client hoặc server khi kết nối downstream | Chưa thiết lập được kết nối thành công theo hạn mức; request khác có thể vẫn đang chạy |
| **Read/response timeout** | Caller chờ response từ server/downstream | Không nhận kết quả kịp thời; remote có thể tiếp tục xử lý |
| **Request deadline** | Gateway hoặc ứng dụng | Hạn xử lý tổng; downstream có nhận truyền deadline hay không |
| **Idle timeout** | Proxy/load balancer | Kết nối không có hoạt động trong thời gian quy định |
| **Job deadline** | Worker bất đồng bộ | Job có thể bị đánh dấu hết hạn; tác dụng phụ đã commit cần đối soát |

Thời gian chờ **không nên tăng vô hạn** để che giấu vấn đề. Cần đặt hạn mức phù hợp SLO và kiến trúc, nhưng đồng thời có cơ chế **tra cứu trạng thái và tiếp tục an toàn** khi thời hạn bị vượt.

### 8.3. Deadline lan truyền qua các hệ thống

Nếu client chỉ chờ 2 giây nhưng API có một lời gọi downstream timeout 10 giây, server có thể tiếp tục sử dụng tài nguyên lâu sau khi client đã ngừng chờ. Một chính sách deadline theo ngân sách thời gian có thể giúp giảm các công việc không còn cần thiết.

~~~text
Ngân sách tổng ở gateway: 2.000 ms
- Kiểm tra auth + routing:    100 ms (giả định)
- Xử lý API + DB:            300 ms (giả định)
- Downstream:              1.300 ms (giả định)
- Phần dự phòng:             300 ms
~~~

Các số chỉ là minh họa. Thực tế phải đo p95/p99 từng bước và tính cả biến thiên. Khi job có tác dụng phụ quan trọng, hủy ở thời điểm deadline cần thận trọng: **stop waiting** không bằng **rollback**.

## 9. Retry, idempotency và trạng thái chưa xác định

### 9.1. “Không thấy thành công” không phải điều kiện đủ để retry

Với thao tác đọc không có tác dụng phụ, retry có thể tương đối đơn giản khi lỗi tạm thời. Với thao tác ghi, retry cần biết **thao tác có thể lặp lại an toàn hay không**.

| Thao tác | Tính chất theo semantics HTTP | Lưu ý thực tế |
| --- | --- | --- |
| **GET** | Safe, idempotent về ý định | Có thể bị giới hạn quota; tránh retry quá tải |
| **PUT** | Idempotent theo semantics chuẩn | Server phải thực hiện đúng; cập nhật có thể phát sinh log/event phụ, nhưng hiệu ứng dự kiến trên tài nguyên là idempotent |
| **DELETE** | Idempotent theo semantics chuẩn | Một lần DELETE tiếp theo có thể trả 404; hiệu ứng xóa vẫn ổn định theo intent |
| **POST** | Không mặc định idempotent | Tạo đơn/thanh toán có thể sinh trùng nếu gửi lại |
| **PATCH** | Không mặc định idempotent | Set giá trị có thể idempotent; tăng bộ đếm thường không |

Các thuộc tính trên là **semantics mong đợi**, không bảo đảm mọi implementation đều tuân thủ. Đặc biệt không nên retry lệnh ghi chỉ vì HTTP method trông giống idempotent mà chưa kiểm tra contract và side effects.

### 9.2. Idempotency-Key cho thao tác có tác dụng phụ

Một hợp đồng tạo đơn có thể hỗ trợ:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: partner-a-order-20261127-42

{
  "externalOrderId": "partner-a-order-20261127-42",
  "sku": "SKU-42",
  "quantity": 1
}
~~~

Ví dụ này dùng key để nhận diện **một ý định tạo đơn**. Nếu caller timeout, caller có thể gửi lại **chính intent đó với key cũ**.

Cần quy định rõ:

1. **Phạm vi key:** theo tenant, client, endpoint hoặc loại nghiệp vụ; tránh va chạm giữa các bên.
2. **Thời hạn lưu key:** bao lâu server còn nhận diện lần thử lại; sau thời hạn phải có cách đối soát bằng khóa nghiệp vụ.
3. **Liên hệ với payload:** cùng key nhưng payload khác phải bị xử lý theo quy tắc rõ (thường lỗi).
4. **Xử lý request cùng lúc:** hai request mang cùng key đến đồng thời không được cùng tạo hai đơn.
5. **Trạng thái kết quả:** server lưu kết quả đã commit và có cơ chế trả lại/tra cứu. Nếu đang xử lý, thông báo trạng thái phù hợp.
6. **Tính bền vững:** key và kết quả cần được ghi theo transaction/thiết kế đủ an toàn để crash không làm mất khả năng chống trùng.
7. **Downstream:** operationId dùng khi gọi C cũng phải có tính ổn định; chống trùng ở B không tự chống trùng tại C nếu C bị gọi lại khác key.

Không có Idempotency-Key mặc định nào tự hoạt động chỉ vì caller thêm header. Phải có **hành vi server được công bố và kiểm chứng**.

### 9.3. Chiến lược retry có giới hạn

Retry phù hợp có thể dùng exponential backoff với jitter:

~~~text
Lần 1: gọi ban đầu
Lần 2: sau khoảng 200–400 ms
Lần 3: sau khoảng 400–800 ms
Lần 4: sau khoảng 800–1.600 ms
=> Dừng khi hết retry budget hoặc deadline tổng.
~~~

Các khoảng là ví dụ, không phải cấu hình khuyến nghị chung. Cần xét **Retry-After** nếu server trả và client hỗ trợ, đồng thời giới hạn số lần thử tại mỗi tầng.

Nếu SDK retry ba lần, gateway cũng retry ba lần và server lại retry xuống downstream ba lần, tổng số nỗ lực có thể tăng theo **tích số lần thử**, gây bùng tải khi đối tác đang chậm. Cần phân công tầng retry có chủ đích, đo số lượt gọi thực và dùng circuit breaker/backpressure khi phù hợp.

### 9.4. Khi không biết kết quả, hãy có đường tra cứu

Một API nên cân nhắc cung cấp **operationId**, **externalOrderId** hoặc **jobId** để client kiểm tra trạng thái sau timeout:

~~~http
GET /v1/order-operations/partner-a-order-20261127-42 HTTP/1.1
Authorization: Bearer <token>
~~~

~~~json
{
  "operationId": "partner-a-order-20261127-42",
  "state": "succeeded",
  "orderId": "ord_42"
}
~~~

Nếu trạng thái vẫn chưa xác định:

~~~json
{
  "operationId": "partner-a-order-20261127-42",
  "state": "reconciling"
}
~~~

Trạng thái **reconciling** chỉ có nghĩa khi hệ thống có quy trình thực tế để xác minh và đi tới kết quả cuối. Hợp đồng phải nói **trạng thái có thể có, thời hạn lưu, tính nhất quán, thời gian dự kiến, quyền truy cập và cách client xử lý từng trạng thái**.

## 10. Tác vụ bất đồng bộ và message queue: thêm một ranh giới trạng thái

Với xử lý kéo dài, API có thể tiếp nhận request và đưa công việc vào hàng đợi.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant DB as Job DB / Outbox
    participant W as Worker
    participant D as Downstream
    C->>A: POST /imports (Idempotency-Key K)
    A->>DB: Lưu operation + work item
    DB-->>A: Commit
    A-->>C: 202 Accepted + operationId
    W->>DB: Nhận việc cần xử lý
    W->>D: Thực hiện tích hợp
    D-->>W: Kết quả
    W->>DB: Cập nhật succeeded/failed
    C->>A: GET /operations/{id}
    A-->>C: Trạng thái đã lưu
~~~

### 10.1. 202 Accepted cần một mốc tiếp nhận rõ ràng

Nếu API trả 202 **trước khi ghi job bền vững** rồi tiến trình chết, client có thể nhận “đã chấp nhận” nhưng không còn dấu vết công việc. Một hợp đồng đáng tin cậy nên định nghĩa lúc nào job được xem là accepted và cơ chế lưu/khôi phục phù hợp.

Dù job đã lưu chắc chắn, **202 không có nghĩa job sẽ thành công**. Downstream vẫn có thể từ chối, hết quota, bị timeout hoặc phát sinh lỗi nghiệp vụ.

### 10.2. Queue acknowledgment và xử lý trùng

Một consumer có thể:

1. Nhận message.
2. Gọi downstream thành công.
3. Chết trước khi ack message.
4. Broker phát lại message.

Nếu consumer xử lý lại không có idempotency, downstream có thể thấy tác dụng phụ trùng. Vì vậy cơ chế **at-least-once delivery** cần được kết hợp với **deduplication/idempotent consumer** cho nghiệp vụ phải chống trùng.

Ngược lại, nếu consumer ack trước khi thực hiện tác vụ rồi chết, công việc có thể bị mất nếu không có cơ chế khôi phục. Lựa chọn thời điểm ack phụ thuộc kiểu broker và thiết kế xử lý, cần được kiểm tra trong các tình huống crash.

### 10.3. Transactional outbox giải quyết vấn đề nào?

Giả sử B ghi đơn hàng vào database rồi phải phát event **OrderCreated**:

~~~text
B ghi Order thành công
   |
   +--- tiến trình chết trước khi publish event
          |
          +--- hệ thống C không bao giờ biết có đơn mới
~~~

Mô hình **transactional outbox** cho phép ghi **Order và OutboxEvent trong cùng giao dịch DB cục bộ**. Sau commit, một publisher phát event ra broker và có thể retry nếu thất bại.

Cần hiểu giới hạn:

- Outbox giúp tránh tình trạng **DB commit nhưng event cần phát bị quên** khi thiết kế đúng và có publisher phục hồi.
- Publisher có thể phát **trùng sự kiện** nếu crash sau publish nhưng trước khi đánh dấu đã gửi.
- Consumer vẫn cần idempotency hoặc cơ chế dedup phù hợp.
- Outbox **không làm giao dịch của B và C trở thành nguyên tử toàn cục**.

## 11. Theo dõi từng trạng thái bằng correlation và tracing

Để điều tra request thất bại, cần ghép các quan sát từ caller, gateway, API và downstream thành một hành trình.

### 11.1. Những định danh không được nhầm

| Định danh | Dùng để làm gì? | Đặc điểm |
| --- | --- | --- |
| **requestId** | Nhận diện một HTTP request hoặc attempt | Một nghiệp vụ retry có thể có nhiều requestId |
| **traceId** | Nối các span của một trace phân tán | Có thể nối nhiều dịch vụ và cuộc gọi downstream |
| **correlationId** | Liên hệ nhiều request/message theo luồng nghiệp vụ | Quy ước ứng dụng; có thể dài hơn tuổi thọ một trace |
| **operationId / jobId** | Tra cứu tiến trình và kết quả của một thao tác | Cần ổn định qua retry/truy vấn |
| **idempotencyKey** | Nhận diện cùng một ý định thao tác để chống trùng | Phạm vi và thời hạn cần được hợp đồng quy định |
| **business key** | Khóa đơn hàng/phiếu giao dịch bên gửi | Có thể có yêu cầu uniqueness và phân quyền riêng |

**Một key không tự thay thế tất cả key khác.** requestId của lần retry phải mới để debug từng lần, nhưng idempotencyKey thường phải giữ nguyên để chống tạo trùng.

### 11.2. Ví dụ bộ log tối thiểu

~~~json
{
  "timestamp": "2026-11-27T09:30:05Z",
  "service": "order-api",
  "event": "order_commit_succeeded",
  "requestId": "req-02",
  "traceId": "f4b8cda38b0a4a7b9f2d394c7096e101",
  "operationId": "op-42",
  "downstreamOperationId": "reserve-42",
  "attempt": 2,
  "durationMs": 187
}
~~~

Nhật ký mẫu này có thể giúp phân biệt “requestId req-02 của lần retry” với “operation op-42 duy nhất”. Để tránh lộ dữ liệu, không tự đưa toàn bộ body đơn hàng, token, thông tin tài chính hoặc header nhạy cảm vào log.

Khi nhận **traceparent** hay correlation header từ client bên ngoài, cần áp dụng quy tắc xác thực/giới hạn độ dài, độ tin cậy và không cho client giả mạo quyền truy cập dữ liệu chỉ nhờ biết traceId.

### 11.3. Đặt tên trạng thái log chính xác

Các sự kiện nên mô tả **mốc thật đã được xác nhận**, ví dụ:

~~~text
request_received
request_validated
downstream_reserve_started
downstream_reserve_timeout
operation_reconciliation_started
inventory_reservation_confirmed
order_transaction_committed
http_response_write_started
http_response_write_failed
~~~

Không dùng một sự kiện mơ hồ **order_success** đặt trước khi đủ điều kiện nghiệp vụ thành công. Log thời gian phải có múi giờ/đồng hồ thống nhất; trong hệ thống phân tán, timestamp có thể lệch do clock skew nên **thứ tự nhân quả từ trace, ID, version và trạng thái bền vững** quan trọng hơn thứ tự timestamp đơn thuần.

## 12. Bảo mật và quyền truy cập trong từng chặng

Quá trình gọi API đi qua nhiều lớp; một lớp xác thực thành công không thay thế các kiểm tra ở lớp khác.

| Vị trí | Kiểm tra cần cân nhắc |
| --- | --- |
| Caller | Không gửi token trong URL/log; xác minh kết nối TLS đến đúng đích |
| Gateway | Xác thực client, rate limit, giới hạn kích thước body, định tuyến |
| API | Phân quyền theo tenant/tài nguyên, validation nghiệp vụ, chống replay |
| Downstream | Xác thực dịch vụ gọi, phân quyền đối tượng được truy cập, giới hạn quota |
| Queue/Storage | Phân quyền producer/consumer, mã hóa phù hợp, retention, audit |
| Truy vấn trạng thái | Chỉ chủ thể có quyền được xem kết quả operation/job |

Đặc biệt, endpoint tra cứu **operationId** để đối soát **không được phép lộ trạng thái đơn của tenant khác** chỉ vì kẻ gọi đoán được ID. Dữ liệu trạng thái có thể nhạy cảm, cần phân quyền như API nghiệp vụ chính.

Bên cạnh đó, một request bị từ chối ở gateway không chứng minh toàn bộ hệ thống “không có đơn này”: nó chỉ cho biết **attempt được quan sát tại gateway** không vượt qua điều kiện ở đó. Một operation khác dùng key khác có thể đang xử lý.

## 13. Thiết kế hợp đồng lỗi và trạng thái để client hành động đúng

Một hợp đồng API nên tách các nhóm kết quả **đã thành công, thất bại xác định, đang xử lý và chưa xác định sau mất liên lạc**.

Ví dụ bảng quy tắc cho **POST /v1/orders**:

| Điều kiện tại server | Phản hồi hợp đồng ví dụ | Hướng xử lý client |
| --- | --- | --- |
| Validation từ chối trước tác dụng phụ | **400/422** + mã lỗi trường | Sửa payload, không retry y nguyên |
| Đã tạo đơn và xác nhận đủ điều kiện | **201** + **orderId** | Ghi nhận kết quả |
| Nhận job bền vững, xử lý chưa xong | **202** + **operationId** | Poll trạng thái với backoff |
| Trùng **Idempotency-Key**, intent giống nhau và đã hoàn tất | Trả lại kết quả cũ hoặc kết quả tương đương theo contract | Coi là cùng operation |
| Trùng key nhưng payload khác | **409 Conflict** hoặc lỗi tương đương | Sửa lỗi dùng key, không tự tạo intent mới |
| Đang xử lý cùng key | Trạng thái pending/409 theo contract, có đường tra cứu | Chờ và truy vấn |
| Quota vượt mức | **429** + **Retry-After** nếu có | Giảm tốc độ; retry có giới hạn |
| Downstream chưa rõ kết quả | State **reconciling** nếu hệ thống lưu được, hoặc lỗi tạm thời | Tra cứu kết quả cũ trước khi thử lại |
| Gặp lỗi hạ tầng chưa biết outcome | **5xx** hoặc mất response | Outcome unknown; truy vấn/retry cùng key theo contract |

Những response và mã lỗi trong bảng là **lựa chọn thiết kế minh họa**. Đặc biệt, nếu server không lưu được operation, không nên trả “đang xử lý” như thể chắc chắn đã lưu. Với HTTP 500/503/504 sau một thao tác ghi, client vẫn phải xử lý khả năng **tác dụng phụ đã xảy ra**.

### 13.1. Ví dụ mã lỗi có thể xử lý bằng máy

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/idempotency-conflict",
  "title": "Idempotency key đã được dùng với nội dung khác",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST"
}
~~~

Trường **code** là phần mở rộng theo hợp đồng ví dụ; nó không phải thành phần bắt buộc của Problem Details. Client nên dựa vào **mã lỗi ổn định và trạng thái nghiệp vụ** thay vì phân tích chuỗi tiếng Việt để quyết định retry.

### 13.2. Mô hình trạng thái operation có thể kiểm thử

Một đề xuất:

~~~mermaid
stateDiagram-v2
    [*] --> accepted
    accepted --> running
    running --> succeeded
    running --> failed
    running --> reconciling
    reconciling --> succeeded
    reconciling --> failed
    accepted --> cancelled
    running --> cancellation_requested
    cancellation_requested --> cancelled
    cancellation_requested --> succeeded
~~~

Nhánh **cancellation_requested → succeeded** không phải lỗi của sơ đồ: khi người dùng yêu cầu hủy, một tác vụ có thể đã đi qua điểm không thể hủy hoặc đã commit ở downstream. Client cần biết **hủy yêu cầu chờ** khác với **hủy kết quả nghiệp vụ đã phát sinh**.

Nếu có khả năng **succeeded → compensated** hoặc **failed → manual_review** trong thực tế, hãy mô tả tường minh. Trạng thái **failed** cũng cần phân biệt *thất bại cuối cùng và không có tác dụng phụ* với *đã bù thành công* hoặc *cần đối soát*.

## 14. Chiến lược xử lý các kiểu lỗi phổ biến

### 14.1. Khi client không nhận được response

Quy trình cho thao tác ghi:

1. Lưu **operationId/idempotencyKey/business key** tại phía gọi trước khi phát request, nếu hợp đồng hỗ trợ.
2. Gửi request với key đó và ghi requestId cho attempt.
3. Nếu timeout/mất kết nối, đánh dấu kết quả là **unknown** tại client, không tự động “failed chắc chắn”.
4. Tra cứu trạng thái operation hoặc tài nguyên đã tạo theo key.
5. Nếu server xác nhận chưa xử lý và contract cho phép, retry **cùng intent/key** với backoff giới hạn.
6. Nếu trạng thái vẫn chưa xác định, tiếp tục theo quy trình đối soát/hỗ trợ. Không tạo request mới với key khác để né lỗi.

### 14.2. Khi downstream timeout

Ở server:

1. Ghi nhận **downstreamOperationId** và attempt.
2. Không suy ra C chưa commit.
3. Hỏi trạng thái downstream theo operationId nếu API C hỗ trợ, hoặc retry idempotent cùng operationId.
4. Nếu chưa xác định, lưu trạng thái **reconciling/pending** bền vững.
5. Trả kết quả đúng với mức chắc chắn, cung cấp cơ chế tra cứu cho caller.
6. Giám sát và cảnh báo operation quá hạn, không để trạng thái chưa xác định kéo dài không kiểm soát.

### 14.3. Khi phải bù giao dịch

Nếu B đã ghi đơn nhưng C không giữ được tồn kho:

- B có thể chuyển đơn sang trạng thái **cancelled** hoặc **awaiting_stock**, tùy nghiệp vụ.
- Nếu C đã giữ tồn kho nhưng B không thể tạo đơn, B có thể yêu cầu **release reservation** với operationId ổn định.
- Nếu lệnh bù timeout, B lại **không biết đã bù thành công hay chưa**; cần đối soát thao tác bù.
- Phải có hạn xử lý, trách nhiệm vận hành và chính sách thông báo nếu không tự khôi phục.

**Compensation không tương đương rollback ACID.** Đó là một thao tác nghiệp vụ mới có thể có độ trễ, lỗi và hậu quả riêng.

## 15. Đo và giám sát khác biệt trạng thái giữa các phía

Chỉ đếm HTTP 2xx và 5xx ở gateway không đủ để biết hệ thống tích hợp có đang hoạt động đúng hay không.

| Chỉ số | Lợi ích |
| --- | --- |
| **Request started/completed/aborted** theo endpoint | Phân biệt request vào, trả response và bị ngắt |
| **Client timeouts** và **gateway 502/504** | Phát hiện mất khả năng nhận kết quả kịp thời |
| **Business operations accepted/succeeded/failed/reconciling** | Quan sát kết quả nghiệp vụ, không chỉ HTTP |
| **Age of pending/reconciling operations** | Phát hiện công việc bị kẹt |
| **Downstream call attempts, timeouts, latency** | Nhìn nguồn gây lỗi và retry amplification |
| **Idempotency hit/conflict rates** | Phát hiện thao tác lặp và key dùng sai |
| **Compensation attempts/success/failure** | Xác nhận khôi phục khi có trạng thái lệch |
| **Queue depth, oldest age, redelivery count** | Phát hiện backlog, worker chậm và message bị phát lại |
| **Reconciliation mismatch count** | Đo mức dữ liệu B và C không đồng nhất |

Nên có **SLO riêng** cho HTTP latency/availability và cho **hoàn tất nghiệp vụ**. Một API trả 202 trong 30 ms với tỷ lệ 100% vẫn có thể không đáp ứng yêu cầu nếu 20% job bị kẹt. Ngược lại, một thao tác ghi đã hoàn tất nhưng client timeout thường xuyên là vấn đề về độ tin cậy giao tiếp và trải nghiệm tích hợp cần giải quyết.

### 15.1. Tránh trộn đồng hồ và đơn vị

Nếu công bố **p95 latency không quá 500 ms**, phải nói rõ đo từ caller hay gateway, có gồm thời gian mạng/downstream không, trong cửa sổ nào và với workload nào. Với async job, cần một chỉ số khác như **p95 thời gian từ accepted đến terminal state**.

Nếu dùng **trace xuyên dịch vụ**, độ lệch đồng hồ có thể ảnh hưởng phép trừ timestamp giữa các máy. Ưu tiên công cụ tracing có cách đo và tương quan đáng tin cậy, kết hợp log trạng thái bền vững để đối soát khi cần.

## 16. Kiểm thử ranh giới lỗi bằng fault injection

Cần tạo các tình huống lỗi **có chủ đích** để kiểm tra đúng giả định, tránh chỉ thử đường thành công.

| # | Kịch bản | Kỳ vọng kiểm chứng |
| --- | --- | --- |
| 1 | Client validation lỗi, không gọi HTTP | Không xuất hiện request trên server cho attempt đó |
| 2 | Ngắt mạng trước khi gateway nhận đủ body | Không có kết luận sai về commit; xử lý body chưa đủ theo hợp đồng |
| 3 | Request vào gateway nhưng không tới app | Client nhận lỗi phù hợp; app không có side effect của attempt đó |
| 4 | App validate thất bại | Trả lỗi đầu vào; không tạo đơn hay reserve |
| 5 | Downstream trả lỗi nghiệp vụ **OUT_OF_STOCK** | API phản ánh thất bại xác định, không retry vô ích |
| 6 | Downstream commit rồi làm mất response | API không tạo reserve mới ngoài dự kiến; đối soát hoặc retry cùng operationId |
| 7 | Downstream timeout trước khi xử lý | Server vẫn đi qua đường xử lý unknown an toàn |
| 8 | API DB commit thất bại sau khi downstream đã giữ hàng | Có quy trình bù/đối soát; phát hiện giữ hàng mồ côi |
| 9 | API commit thành công rồi response tới client bị mất | Retry cùng idempotency key không tạo đơn thứ hai |
| 10 | Hai request cùng idempotency key đến đồng thời | Chỉ có một intent được thực thi; kết quả nhất quán |
| 11 | Cùng key nhưng payload khác | Conflict được xử lý theo hợp đồng |
| 12 | Client nhận status/header rồi body bị cắt | Không ghi nhận thành công khi chưa validate response cần thiết |
| 13 | Caller hủy request đang xử lý | Xác định handler/downstream tiếp tục hoặc dừng; trạng thái được đối soát |
| 14 | Gateway trả 504 nhưng upstream commit | Client tìm được operation đã thành công; không retry như operation mới |
| 15 | App trả 202 sau khi job lưu bền vững | Worker tiếp tục ngay cả khi client ngắt kết nối |
| 16 | Worker xử lý xong rồi chết trước ack message | Broker phát lại không tạo tác dụng phụ trùng |
| 17 | DB ghi Order và OutboxEvent thành công, publisher chết | Event cuối cùng được phát lại qua cơ chế khôi phục |
| 18 | Publisher phát event rồi chết trước khi đánh dấu sent | Consumer chống xử lý trùng |
| 19 | Retry cùng lúc ở SDK/gateway/downstream | Không khuếch đại tải vượt chính sách; retry budget có hiệu lực |
| 20 | Truy vấn operationId của tenant khác | Bị từ chối do phân quyền |
| 21 | Job chờ quá ngưỡng SLO | Có cảnh báo, quy trình xử lý và trạng thái dễ tra cứu |
| 22 | Lệnh bù gặp timeout | Trạng thái compensation unknown được theo dõi và đối soát |

Khi kiểm thử, kiểm tra **cả ba nguồn dữ liệu**: kết quả phía client, trạng thái bền vững ở API, trạng thái thực tế ở downstream. Ví dụ test “client timeout” mà chỉ assert HTTP client báo lỗi sẽ **không phát hiện** đơn bị tạo trùng hoặc tồn kho bị giữ hai lần.

Không nhất thiết dùng cùng công cụ cho toàn bộ ma trận; có thể kết hợp integration test, proxy giả lập lỗi mạng, fault injection ở database/broker và đối chiếu log. Điều cần thiết là **tái tạo lỗi đúng thời điểm** và đối chiếu kết quả nghiệp vụ.

## 17. Bài tập tình huống: vì sao hệ thống tạo hai đơn?

**Bối cảnh:** Một đối tác tạo đơn trên Order API với **externalOrderId** hợp lệ. Mỗi POST mất khoảng 1–3 giây. SDK có timeout 2 giây; mỗi khi timeout, SDK gửi POST mới với một **externalOrderId khác**. Order API lại gọi Inventory C để giữ hàng.

Sau một phút, đối tác phát hiện hai đơn gần giống nhau và hai reservation.

**Những dấu hiệu cần điều tra:**

- SDK tạo **intent mới** khi chỉ muốn thử lại intent cũ.
- Timeout client có thể diễn ra **sau** khi Order API đã commit.
- RequestId của hai lần gửi khác nhau nhưng business intent giống nhau.
- Inventory C có thể không nhận diện trùng vì operationId đã đổi.
- Backend có thể không có đường tra cứu trạng thái bằng khóa nghiệp vụ ổn định.

### 17.1. Hướng thiết kế lại

- Phía caller tạo **externalOrderId ổn định** cho một đơn logic.
- Mỗi lần retry gửi **cùng Idempotency-Key** theo hợp đồng.
- B lưu key và trạng thái operation bền vững, kiểm tra cùng key/payload.
- B gắn **downstreamOperationId ổn định** khi gọi C và chỉ định cơ chế đối soát.
- Client gặp timeout chuyển trạng thái thành **chưa biết kết quả**, dùng API tra cứu hoặc retry an toàn.
- Hai phía đo request attempt riêng với business operation để phát hiện retry amplification.

### 17.2. Câu hỏi người học cần trả lời

1. Vì sao **timeout 2 giây** không chứng minh server chưa tạo đơn?
2. Có khác biệt gì giữa **requestId** và **Idempotency-Key**?
3. Nếu B đã commit đơn nhưng mất response, lần retry phải mang định danh gì?
4. Nếu C đã giữ tồn kho nhưng B chưa nhận response, B cần đối soát điều gì trước khi gửi Reserve mới?
5. Nếu job đã nhận 202, client phải kiểm tra trạng thái gì để biết đơn **thực sự hoàn tất**?
6. Vì sao chỉ kiểm tra tỷ lệ HTTP 2xx không đủ để biết tích hợp an toàn?

**Gợi ý:** (1) Timeout chỉ thể hiện client hết thời gian chờ. (2) requestId nhận diện attempt, idempotencyKey nhận diện intent. (3) Dùng cùng key/intent và tra cứu operation. (4) Xác minh reservation theo operationId ổn định. (5) Terminal business state và dữ liệu downstream liên quan. (6) Response HTTP và commit nhiều hệ thống là những mốc khác nhau.

## 18. Checklist trước khi chốt hợp đồng API

Với mỗi endpoint có tác dụng phụ hoặc gọi downstream, nên thống nhất:

1. **Định nghĩa mức hoàn tất:** HTTP 200/201/202 tương ứng với mốc nào? Đã lưu bền vững hay đã commit nghiệp vụ?
2. **Ranh giới giao dịch:** thay đổi nào nằm trong một transaction cục bộ, thay đổi nào thuộc hệ thống khác?
3. **Idempotency:** key gì, phạm vi, thời hạn, concurrency và khác payload xử lý thế nào?
4. **Trạng thái chưa rõ:** client và server tra cứu kết quả sau timeout bằng cách nào?
5. **Điều kiện retry:** lỗi nào retry, backoff/jitter, Retry-After, giới hạn attempt và deadline tổng?
6. **Trạng thái async:** các state, chuyển trạng thái, TTL của operation/job, cách thông báo kết quả và thất bại.
7. **Lỗi downstream:** mã nghiệp vụ, lỗi tạm thời, timeout và cách xác định downstream đã commit.
8. **Compensation/reconciliation:** bên nào sở hữu, thời hạn, retry, cảnh báo và thao tác thủ công.
9. **Bảo mật:** xác thực giữa dịch vụ, phân quyền tra cứu trạng thái, bảo vệ idempotency key và log nhạy cảm.
10. **Quan sát:** requestId/traceId/correlationId/operationId, event log sau commit, chỉ số pending/reconciling.
11. **Hiệu năng:** timeout theo tầng, số lượt gọi nội bộ, retry amplification, queue backlog và SLO hoàn tất.
12. **Tương thích:** khi thêm trạng thái mới, đổi lỗi hoặc thay semantics thành công, client cũ xử lý thế nào?
13. **Kiểm thử:** có fault injection cho commit thành công rồi mất response, downstream timeout, crash trước ack và xử lý trùng chưa?

Các câu trả lời phải thể hiện trong **tài liệu API, ví dụ request-response, error schema, tài liệu vận hành và contract test**. Nếu không, bên gọi và bên phục vụ dễ suy diễn khác nhau về cùng một lỗi mạng.

## 19. Ghi nhớ

- Một request có **ba góc nhìn trạng thái**: caller, API server và hệ thống phụ thuộc. Không có một tín hiệu HTTP duy nhất chứng minh tất cả đã đồng bộ.
- **Timeout, mất kết nối hoặc 5xx không tự chứng minh thao tác chưa commit**. Với lệnh ghi, outcome có thể **unknown** từ góc nhìn client.
- **202 Accepted** mô tả việc tiếp nhận để xử lý; **201 Created** mô tả tài nguyên được tạo theo hợp đồng. Cần nói rõ các thao tác phụ trợ đã hoàn tất tới đâu.
- **Client cancel** có thể dừng chờ nhưng không tự động rollback side effects ở server/downstream.
- Độ tin cậy tích hợp cần **idempotency, khóa nghiệp vụ ổn định, retry có giới hạn, đường tra cứu trạng thái, đối soát và compensation** ở những vị trí phù hợp.
- **Log HTTP không đủ**: cần trạng thái business operation, downstream, queue và các mốc commit bền vững để xác định nguyên nhân.
- Một hợp đồng API tốt phải phân biệt **đã nhận, đã chấp nhận, đang xử lý, đã commit, đã phản hồi và đã quan sát**, đồng thời hướng dẫn cách phục hồi khi một trong các bước bị gián đoạn.

Khi ba phía dùng chung định nghĩa trạng thái và hành vi lỗi, các hệ thống tích hợp có thể xử lý request-response một cách dự đoán được ngay cả khi mạng chậm, response thất lạc, downstream lỗi hoặc người dùng thử lại thao tác.
