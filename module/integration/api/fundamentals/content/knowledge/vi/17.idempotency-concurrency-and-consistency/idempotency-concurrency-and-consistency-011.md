# Nhất quán tức thời, nhất quán cuối cùng và kỳ vọng đọc sau khi ghi

> **Chương:** Tính lũy đẳng, đồng thời và tính nhất quán  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một hệ thống bán hàng gọi API tạo vận đơn và nhận `201 Created` kèm `shipmentId = shp_8245`. Ngay sau đó, hệ thống gọi `GET /v1/shipments/shp_8245` và nhận `200 OK`. Nhưng màn hình tra cứu vận đơn sử dụng `GET /v1/shipments?orderId=ord_8245` lại chưa thấy bản ghi. Sau vài giây, kết quả tìm kiếm mới xuất hiện.

Đây có thể là hành vi **đúng hợp đồng** nếu API đã ghi vận đơn vào nguồn dữ liệu chính và đảm bảo đọc trực tiếp theo ID, còn danh sách tìm kiếm được cập nhật **bất đồng bộ**. Ngược lại, nếu tài liệu hứa “mọi truy vấn đều nhìn thấy thay đổi ngay sau `201`”, sự chậm trễ này là lỗi vi phạm hợp đồng, dù không có HTTP status 5xx.

Một ví dụ khác: API nhận yêu cầu cấp chứng chỉ và trả `202 Accepted`, nhưng tác vụ cấp chứng chỉ thực sự vẫn đang `PENDING`. Client không được coi `202` là bằng chứng chứng chỉ đã được cấp. Nếu response bị mất giữa mạng, client cũng không được suy ra “chưa ghi gì” chỉ từ timeout.

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API được thiết kế như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response và dữ liệu đến HTTP, lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng. Chủ đề này tập trung vào **những gì client có thể quan sát sau khi ghi** và cách tránh những giả định nguy hiểm khi backend có database, replica, cache, search index, queue và worker.

Sau bài này, bạn có thể:

1. Phân biệt **nhất quán tức thời/strong consistency** (đặc biệt tính *linearizable*), **nhất quán cuối cùng/eventual consistency** và bảo đảm **read-your-writes**.
2. Giải thích vì sao `201 Created`, `200 OK` và `202 Accepted` **không tự quy định** toàn bộ ngữ nghĩa nhất quán giữa các endpoint.
3. Thiết kế hành vi `GET` ngay sau `POST`, `PUT` hoặc `PATCH` khi nguồn ghi và các bản sao đọc không cập nhật cùng lúc.
4. Chọn các kỹ thuật như **đọc từ nguồn có thẩm quyền, consistency token, min-version, session routing, status endpoint và polling có giới hạn**.
5. Đánh giá tác động của **retry, idempotency, ETag, concurrency, cache, phân trang và phân quyền** đến kết quả sau ghi.
6. Phân biệt **độ trễ xử lý nghiệp vụ**, **độ trễ sao chép**, **độ trễ lập chỉ mục** và **độ trễ quan sát được**.
7. Viết hợp đồng API và tiêu chí kiểm thử để các hệ thống tích hợp không nhầm lẫn trạng thái “đã chấp nhận”, “đã commit”, “đã hiển thị” và “đã hoàn thành nghiệp vụ”.

## 1. Bắt đầu từ một hành trình request–response

Giả sử API vận chuyển lưu dữ liệu tại một database chính, trong khi endpoint tìm kiếm đọc từ search index được cập nhật qua event:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Shipping API
    participant DB as Primary DB
    participant Q as Outbox / Event Pipeline
    participant IDX as Search Index
    C->>A: POST /v1/shipments
    A->>DB: Commit vận đơn shp_8245
    DB-->>A: Commit thành công, version=7
    A-->>C: 201 Created + Location + shipmentId
    C->>A: GET /v1/shipments/shp_8245
    A->>DB: Đọc theo ID từ nguồn đã commit
    DB-->>A: Vận đơn version=7
    A-->>C: 200 OK
    C->>A: GET /v1/shipments?orderId=ord_8245
    A->>IDX: Tìm trong chỉ mục hiện tại
    IDX-->>A: Chưa có shp_8245
    A-->>C: 200 OK + items=[]
    Q->>IDX: Áp event vận đơn version=7
    C->>A: GET /v1/shipments?orderId=ord_8245
    A->>IDX: Tìm lại
    IDX-->>A: Có shp_8245
    A-->>C: 200 OK + items=[shp_8245]
```

Trong hành trình này có ít nhất ba cột mốc:

| Cột mốc | Câu hỏi | Ý nghĩa |
| --- | --- | --- |
| **Ghi đã commit** | Database chính đã xác nhận trạng thái mới bền vững theo cơ chế đã chọn chưa? | Tài nguyên có thể đã tồn tại ở nguồn ghi. |
| **Đọc trực tiếp thấy bản ghi** | Endpoint đọc theo ID có được định tuyến tới nguồn đủ mới chưa? | Client có thể quan sát thay đổi theo cơ chế đọc được cam kết. |
| **Đọc qua projection/search thấy bản ghi** | Chỉ mục hoặc read model đã bắt kịp thay đổi chưa? | Trang danh sách/tìm kiếm bắt đầu phản ánh bản ghi. |

Cũng có một cột mốc thứ tư nếu nghiệp vụ còn xử lý sau commit: **hãng vận chuyển đã tiếp nhận thực sự, hoặc chứng chỉ đã được phát hành**. Không được nhập nhằng với việc ghi một yêu cầu trong database.

### 1.1. Một kết quả HTTP thành công có thể có nhiều mức hoàn tất

Ví dụ, `POST /v1/shipments` có thể được định nghĩa là **tạo tài nguyên vận đơn** ngay lập tức, hoặc chỉ **tiếp nhận yêu cầu tạo vận đơn** để xử lý sau. Cần phân biệt trong URI, response, schema và status. Không chọn mã 201 hay 202 chỉ để “trông đúng chuẩn” mà không xác định trạng thái sau response.

## 2. Những thuật ngữ nhất quán cốt lõi

### 2.1. Nhất quán mạnh và tính linearizable

**Linearizability** là một bảo đảm nhất quán mạnh: mỗi thao tác đọc/ghi có thể được xem như xảy ra tại một thời điểm nguyên tử nằm giữa khi nó bắt đầu và khi nó hoàn tất, đồng thời tôn trọng thứ tự thời gian thực của những thao tác **không chồng lấn**.

Ở một đối tượng cụ thể:
- Ghi `status = APPROVED` hoàn tất thành công.
- Sau đó **mới bắt đầu** một lần đọc linearizable của chính đối tượng ấy.
- Nếu không có ghi khác chen vào làm đổi trạng thái, lần đọc phải thấy `APPROVED`, không được thấy phiên bản cũ `PENDING`.

Nếu có ghi hợp lệ khác xảy ra sau đó, lần đọc có thể thấy giá trị **mới hơn**. Linearizability không hứa “luôn đọc đúng giá trị lần ghi của tôi” khi các client khác tiếp tục cập nhật.

### 2.2. “Strong consistency” không phải tên một cơ chế duy nhất

Trong tài liệu sản phẩm, “strong consistency” đôi khi chỉ **linearizable read**, đôi khi chỉ **đọc từ leader**, **read quorum**, hoặc một phạm vi đảm bảo khác. Vì thế, khi viết hợp đồng tích hợp, đừng chỉ ghi “strongly consistent” rồi bỏ qua:
- Áp dụng cho **một key, một partition, một bảng, một giao dịch hay nhiều service**?
- Bao gồm những endpoint đọc nào?
- Khi sự cố vùng/replica xảy ra, API **đợi, báo lỗi hay trả dữ liệu cũ**?
- Một write được coi là hoàn tất ở cột mốc nào?

Đọc từ “primary” thường giúp đạt read-after-write trong một kiến trúc phổ biến, nhưng **không tự chứng minh linearizability** cho mọi triển khai, nhất là khi có failover, replica bất đồng bộ, cache, transaction chưa commit và chính sách isolation khác nhau.

### 2.3. Nhất quán cuối cùng

**Eventual consistency** thường được hiểu: nếu không có cập nhật mới và hệ thống vận hành đáp ứng các giả định cần thiết, các bản sao/biểu diễn sẽ **hội tụ** về trạng thái phù hợp sau một khoảng thời gian. Nó **không mặc định cam kết một giới hạn thời gian cụ thể**.

Đọc ngay sau ghi có thể thấy:
- Giá trị cũ;
- Chưa có tài nguyên trong search/index;
- Một phần của projection chưa kịp cập nhật;
- Các replica khác nhau trả các phiên bản khác nhau.

**Không có nghĩa** eventual consistency cho phép hệ thống sai mãi mãi: nếu replica không hội tụ do lỗi dữ liệu/pipeline, đó là sự cố cần phát hiện và sửa chữa. Nhưng phát biểu “eventually” tự nó không cho client một deadline hữu hạn để chờ.

### 2.4. Read-your-writes

**Read-your-writes (RYW)** là một bảo đảm theo **phiên hoặc ngữ cảnh của bên gọi**: sau khi client đã ghi thành công, những lần đọc tiếp theo nằm trong phạm vi bảo đảm sẽ thấy kết quả của lần ghi đó **hoặc phiên bản mới hơn thích hợp**.

RYW có thể đạt được trên một hệ thống có các replica eventual thông qua routing, token phiên bản hoặc chờ replica bắt kịp. Vì thế:

- **Eventual consistency của toàn hệ thống** và **RYW cho một client/session** không mâu thuẫn nhau.
- RYW **không tự đồng nghĩa** mọi client khác nhìn thấy thay đổi ngay.
- RYW cần quy tắc **phạm vi**: một browser tab, một user, một client session, một token, một tenant, một resource ID hoặc mọi endpoint?

### 2.5. Bảng so sánh chính xác

| Khái niệm | Điều client có thể kỳ vọng | Điều không tự được bảo đảm |
| --- | --- | --- |
| **Linearizable read/write** trong phạm vi công bố | Đọc bắt đầu sau ghi đã hoàn tất không thấy phiên bản cũ hơn nếu không có ghi phù hợp khác chen vào. | Giao dịch nguyên tử xuyên mọi service, projection hay search index. |
| **Eventual consistency** | Các bản sao hội tụ nếu không còn ghi mới và pipeline hoạt động đúng. | Giới hạn thời gian tối đa để thấy ghi, hoặc đọc được giá trị mới ngay. |
| **Read-your-writes** | Client/phiên đã ghi thấy ít nhất thay đổi của mình theo phạm vi hợp đồng. | Client khác thấy ngay, hoặc mọi hệ thống downstream đã xong. |
| **Monotonic reads** | Trong một phiên đọc, client không quay về phiên bản cũ hơn phiên bản đã quan sát. | Mọi lần đọc đều thấy bản mới nhất toàn hệ thống. |
| **Bounded staleness** nếu được cung cấp | Độ cũ nằm trong giới hạn đã định nghĩa và đo/đảm bảo theo cơ chế hệ thống. | Linearizability; hoặc bất kỳ giới hạn nào chỉ vì API “thường nhanh”. |
| **Snapshot consistency** | Những lần đọc theo snapshot thấy một ảnh chụp nhất quán tại mốc được xác định. | Mọi thay đổi mới nhất hoặc quyền truy cập không cần kiểm lại. |

## 3. Dùng trục thời gian để phân biệt các kỳ vọng

Giả sử bản ghi `shp_501` đang có `status=PENDING`, `version=4`.

```text
Thời gian →
T0    Client A đọc version=4, PENDING
T1    Client A gửi PATCH status=APPROVED
T2    Primary commit version=5
T3    API trả 200 OK, version=5
T4    Client A GET theo ID
T5    Read replica nhận version=5
T6    Search index cập nhật version=5
```

Nếu `GET` tại T4 đọc replica còn ở version 4:
- API **eventual** có thể trả PENDING theo hợp đồng eventual.
- API đã **hứa RYW** cho client A mà không có ngoại lệ thì **không được** trả version 4; phải đọc nguồn khác, đợi, hoặc phản hồi không thành công phù hợp.
- API **linearizable** của đối tượng này không được trả version 4 khi PATCH đã hoàn tất trước GET và chưa có ghi khác.

Nếu GET có cache không hợp lệ trả version 4 dù DB đã đủ mới, **bảo đảm đọc của endpoint** vẫn bị vi phạm. Tên cơ sở dữ liệu phía sau không cứu được một hợp đồng đọc không chính xác.

### 3.1. Đọc được version lớn hơn có nghĩa gì?

Nếu client A vừa ghi version 5, client B sau đó ghi version 6, lần đọc tiếp theo của A có thể thấy version 6. Điều này **không vi phạm RYW** nếu phiên bản 6 là hậu duệ hợp lệ bao gồm thay đổi theo quy tắc của tài nguyên; nhưng nếu B ghi đè mất trường A mà không có kiểm soát, đó là **vấn đề lost update hoặc nghiệp vụ**, không thể được giải quyết chỉ bằng lựa chọn consistency của GET.

## 4. Nhất quán tức thời phải được định nghĩa theo **đối tượng và thao tác**

Một API có thể:
- Cung cấp strong/linearizable semantics khi đọc `GET /shipments/{id}`;
- Cung cấp eventual semantics khi `GET /shipments?status=...`;
- Cung cấp consistent snapshot cho một export đã đóng;
- Cung cấp trạng thái tác vụ bất đồng bộ ở `GET /shipment-requests/{id}`.

Vì vậy, không nên nói “toàn bộ Shipping API là eventual” hoặc “toàn hệ thống là strong” trừ khi những câu đó thực sự đúng theo phạm vi được cam kết.

### 4.1. Đơn vị nhất quán rất quan trọng

| Đơn vị | Ví dụ | Lưu ý |
| --- | --- | --- |
| **Một record/key** | Trạng thái `shipmentId=shp_501`. | Một dịch vụ có thể hỗ trợ đọc mới nhất cho key này. |
| **Một transaction trong DB** | Ghi shipment và outbox event trong một transaction. | Không đồng nghĩa search index đã xử lý event. |
| **Nhiều record trong cùng DB** | Chuyển hàng tồn từ kho A sang B. | Cần isolation/transaction phù hợp, không chỉ RYW cho từng dòng. |
| **Nhiều service** | Payment thành công rồi phát hành chứng chỉ. | Thường cần workflow/saga và trạng thái tổng hợp; không tự có atomicity toàn cục. |
| **Read model/search index** | Tìm danh sách chứng chỉ theo học viên. | Có thể cập nhật bất đồng bộ từ nguồn chính. |
| **Nhiều region** | Ghi tại region A, đọc tại B. | Lag, failover và read routing có thể thay đổi cam kết. |

### 4.2. Linearizability khác serializability

**Serializability** là thuộc tính isolation cho các giao dịch: kết quả tương đương một thứ tự tuần tự nào đó của các giao dịch. **Linearizability** thêm yêu cầu tôn trọng thứ tự thời gian thực của thao tác không chồng lấn trong phạm vi áp dụng. Một DB hỗ trợ transaction serializable **không tự chứng minh** rằng mọi replica đọc xuyên vùng đều linearizable.

Đừng dùng từ “transaction ACID” thay cho một cam kết GET sau ghi qua cache/index.

## 5. Vì sao một hệ thống có nhiều độ trễ quan sát?

Một thay đổi có thể đi qua:

```mermaid
flowchart LR
    C[Client POST/PATCH] --> A[API Service]
    A --> DB[(Primary Store)]
    DB --> O[Transactional Outbox / CDC]
    O --> Q[Message Broker]
    Q --> P[Projection Worker]
    P --> R[(Read Model / Search Index)]
    DB --> REP[(Read Replica)]
    R --> CACHE[API / CDN Cache]
    REP --> CACHE
    CACHE --> U[Client GET / List]
```

Mỗi mũi tên có thể có **độ trễ hoặc lỗi độc lập**:
1. **Request processing:** authenticate, validate, authorize, xử lý nghiệp vụ.
2. **Commit latency:** ghi vào nguồn trạng thái chính.
3. **Replication lag:** replica đọc nhận các commit mới.
4. **Event publication lag:** outbox/CDC đưa thay đổi ra broker.
5. **Consumer lag:** worker xử lý event và cập nhật projection.
6. **Index refresh lag:** search engine cho truy vấn nhìn thấy tài liệu mới.
7. **Cache staleness:** cached response còn tồn tại hoặc invalidation đến trễ.
8. **Client delay:** browser/CDN/client state chưa gọi lại hoặc đang hiển thị dữ liệu cũ.

**Đọc sau ghi** cần biết lần đọc đi qua **đường nào**. Đưa dữ liệu vào primary không bảo đảm một read model thứ cấp đã bắt kịp.

### 5.1. Projection khác dữ liệu gốc

Một projection có thể chỉ lưu vài trường để tìm nhanh: `shipmentId`, `orderId`, `status`, `createdAt`. Một thay đổi đã commit ở primary nhưng event chưa được áp vào projection thì search vẫn chưa cập nhật. Cần có cơ chế **đối soát/replay** để khắc phục event bị mất, duplicate hoặc sai thứ tự, thay vì chỉ tăng thời gian polling.

## 6. HTTP 200, 201 và 202 nói gì — không nói gì?

HTTP status phản ánh **kết quả xử lý request theo ngữ nghĩa HTTP và hợp đồng endpoint**, không tự định nghĩa consistency model cho toàn hệ thống.

| Response | Ý nghĩa thường dùng | Không thể suy ra chỉ từ status |
| --- | --- | --- |
| **`200 OK`** | Request đã được thực hiện thành công theo phương thức và contract. | Mọi replica, search index và client khác đã thấy dữ liệu. |
| **`201 Created`** | Một hoặc nhiều tài nguyên đã được tạo do request; thường có `Location` chỉ tài nguyên chính. | Mọi cách liệt kê và tìm kiếm đã phản ánh tài nguyên. |
| **`202 Accepted`** | Request đã được chấp nhận xử lý, nhưng quá trình xử lý chưa hoàn tất tại thời điểm response. | Tác vụ chắc chắn sẽ thành công, hoặc tài nguyên cuối đã tồn tại. |
| **`204 No Content`** | Request đã được xử lý thành công và không có body response. | Những read model bất đồng bộ đã bắt kịp. |
| **`404 Not Found`** khi đọc | Không tìm thấy/không tiết lộ tài nguyên theo **đường đọc và policy** của endpoint. | Trong hệ thống eventual, không thể luôn kết luận một lần ghi đã thất bại. |
| **`409 Conflict`/`412 Precondition Failed`** | Có xung đột trạng thái/ngữ nghĩa hoặc precondition không còn đúng. | Đây là lỗi replication lag trong mọi trường hợp. |
| **`503 Service Unavailable`/`504 Gateway Timeout`** | Lỗi khả dụng/chờ upstream theo ngữ nghĩa. | Ghi chắc chắn chưa commit. |

### 6.1. `201 Created` phải gắn với cột mốc đã cam kết

Một endpoint `POST /shipments` trả `201` sau khi đã tạo tài nguyên tại nguồn chính có thể hứa `GET /shipments/{id}` sẽ nhìn thấy. Nhưng nếu hệ thống chỉ nhận một **lệnh yêu cầu tạo vận đơn**, API nên thiết kế resource yêu cầu hoặc operation, thường trả `202` nếu chưa xử lý xong, thay vì gọi nó là vận đơn đã hoàn tất.

Một `201` không đồng nghĩa việc hãng vận chuyển bên ngoài đã tiếp nhận nếu nghiệp vụ còn bước sau; contract phải phân biệt **resource created** với **fulfillment completed**.

### 6.2. `202 Accepted` không chỉ là “201 chậm”

Sau `202`, phía cung cấp có thể chưa bắt đầu hoặc đang xử lý. Request có thể thành công, thất bại hoặc bị hủy theo policy. Cần trả **operation/request ID** và nơi tra cứu trạng thái, chứ không bắt client đoán dựa vào thời gian.

## 7. Ví dụ hợp đồng: ghi tức thời nhưng tìm kiếm eventual

Một hợp đồng có thể công bố:

| Operation | Cột mốc success | Kỳ vọng sau response |
| --- | --- | --- |
| `POST /v1/shipments` | Vận đơn được commit ở nguồn chính. | Trả `201` và `Location`; đọc theo ID ngay sau success thấy vận đơn hoặc phiên bản mới hơn, trừ lỗi/tài nguyên bị thay đổi hợp lệ sau đó. |
| `GET /v1/shipments/{id}` | Đọc trực tiếp từ nguồn bảo đảm đúng phạm vi consistency. | Đọc theo ID có **read-after-write** với request đã commit theo phạm vi công bố. |
| `GET /v1/shipments?orderId=...` | Truy vấn projection/search index. | **Eventual**; một vận đơn mới có thể chưa xuất hiện ngay, dù GET trả 200 và items rỗng. |
| `POST /v1/shipment-requests` | Ý định đã được tiếp nhận bền vững. | `202` và operation ID; chưa khẳng định vận đơn cuối được tạo. |
| `GET /v1/shipment-requests/{id}` | Đọc trạng thái công việc. | Trả `PENDING`, `RUNNING`, `SUCCEEDED` hoặc `FAILED` theo trạng thái đã ghi. |

Các bảo đảm là **ví dụ thiết kế**, không phải hành vi mặc định của mọi REST API.

### 7.1. Request tạo vận đơn

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json
Idempotency-Key: shipment-order-8245

{
  "orderId": "ord_8245",
  "serviceLevel": "STANDARD"
}
```

Response minh họa:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/shp_8245
ETag: "shipment-v7"
Cache-Control: no-store

{
  "shipmentId": "shp_8245",
  "orderId": "ord_8245",
  "status": "CREATED",
  "version": 7,
  "createdAt": "2026-11-27T03:00:00Z"
}
```

Giả định hợp đồng nói **GET theo ID là read-after-write consistent**. Client có thể dùng `Location` để xem chi tiết, thay vì bắt đầu bằng cách tìm trong danh sách eventual rồi kết luận tạo thất bại khi danh sách trống.

### 7.2. Truy vấn tìm kiếm chưa bắt kịp

```http
GET /v1/shipments?orderId=ord_8245 HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "queryConsistency": "EVENTUAL"
}
```

`queryConsistency` là **metadata do API ví dụ tự định nghĩa**, không phải field bắt buộc của HTTP. Trong một endpoint tìm kiếm eventual, danh sách rỗng phản ánh **kết quả truy vấn hiện tại của projection**, không chứng minh nguồn chính chưa có vận đơn.

## 8. Kỳ vọng “đọc sau khi ghi” phải trả lời năm câu hỏi

Một tài liệu nói “hỗ trợ read-your-writes” vẫn thiếu nhiều chi tiết. Hãy xác định:

1. **Ai được bảo đảm?** Client vừa ghi, cùng user, cùng phiên đăng nhập, cùng access token, hay tất cả người đọc?
2. **Đọc ở đâu?** `GET /{id}`, endpoint list, search, dashboard, export hay webhook?
3. **Sau mốc nào?** Sau response `200/201`, sau commit token đã cấp, hay sau `operation.status=SUCCEEDED`?
4. **Trong điều kiện nào?** Cùng tenant, vùng triển khai, session token, consistency header, TTL và các lỗi có thể trả?
5. **Nếu dữ liệu chưa sẵn sàng thì sao?** Đợi có giới hạn, chuyển sang nguồn mạnh hơn, trả lỗi khả dụng, hay yêu cầu retry có hướng dẫn?

**Không được viết một lời hứa rộng hơn điều hệ thống thực sự kiểm soát**. Ví dụ “RYW cho GET theo ID” không tự kéo theo “RYW cho toàn bộ search index”.

### 8.1. RYW không có nghĩa dữ liệu không bao giờ đổi

Một lần ghi version 7 thành công. Sau đó một service hợp lệ cập nhật version 8. Client đọc thấy version 8 thay vì 7 là hợp lệ nếu thứ tự/hậu quả cập nhật thỏa hợp đồng. RYW không phải cơ chế **khóa đối tượng** hoặc **không cho ghi đồng thời**.

### 8.2. Nếu client đổi thiết bị hoặc tab

Một bảo đảm gắn với in-memory session của một tab có thể không chuyển sang thiết bị khác. Nếu nghiệp vụ yêu cầu liên tục qua nhiều thiết bị, cần cơ chế bền hơn như **token phiên bản có thể chuyển theo hợp đồng**, routing theo user hoặc đọc từ nguồn đủ mạnh.

## 9. Các chiến lược đạt read-your-writes

### 9.1. Đọc từ nguồn có thẩm quyền

Sau ghi vào primary, đưa `GET /{id}` tới đường đọc không bị stale trong phạm vi cam kết. Ưu điểm: đơn giản cho consumer, không cần truyền cursor consistency. Đánh đổi: tăng tải primary/leader, khả năng cao phải chờ hoặc fail khi leader không sẵn sàng.

**Cảnh báo:** “đọc primary” không tự động đúng trong failover nếu đọc có thể đến leader cũ hoặc transaction mới chưa bền theo mô hình hệ thống. Cần kiểm đặc tính thực sự của storage và router.

### 9.2. Sticky routing/session affinity

Giữ một phiên ghi và đọc ở vùng hoặc replica có quan hệ nhất quán với ghi. Ưu điểm: giảm chuyển đổi giữa bản sao. Hạn chế: sticky session một mình không chứng minh replica được chọn **đã bắt kịp**; failover và load balancing có thể phá giả định.

### 9.3. Consistency token hoặc minimum version

Server trả một **mốc phiên bản/commit** sau ghi; client gửi mốc đó khi đọc. Server chỉ trả dữ liệu nếu nguồn đọc đã đạt mốc cần thiết, hoặc chờ/chuyển tuyến/trả lỗi theo contract.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Write-Version: opaque-write-version-7

{
  "shipmentId": "shp_8245",
  "status": "APPROVED"
}
```

Sau đó:

```http
GET /v1/shipments/shp_8245 HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
X-Min-Read-Version: opaque-write-version-7
```

**Đây là các header giả định của một API**, không phải header HTTP chuẩn. Server cần định nghĩa:
- Token áp cho một resource, một partition hay cả hệ thống?
- Token gắn tenant/subject/route thế nào?
- So sánh thứ tự version theo quy tắc nào?
- Chờ tối đa bao lâu trước khi báo lỗi?
- Khi tài nguyên bị xóa hoặc quyền thay đổi thì xử lý ra sao?
- Khi failover/restore xảy ra, token còn hợp lệ không?

### 9.4. Chờ replica bắt kịp watermark

Nếu backend dùng commit position/replication watermark, read service có thể chờ tới khi replica đã áp **đúng thay đổi cần thiết**. Không lấy timestamp đồng hồ tường làm chứng cứ đủ mới nếu pipeline không có ánh xạ đáng tin tới tiến độ áp dữ liệu.

### 9.5. Operation/status endpoint

Với lệnh bất đồng bộ, thay vì hứa ngay dữ liệu cuối, API trả một **operation resource**:

```http
HTTP/1.1 202 Accepted
Location: /v1/shipment-requests/srq_8245
Content-Type: application/json

{
  "operationId": "srq_8245",
  "processingStatus": "PENDING"
}
```

Client hỏi:

```http
GET /v1/shipment-requests/srq_8245 HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "srq_8245",
  "processingStatus": "SUCCEEDED",
  "resourceId": "shp_8245"
}
```

`SUCCEEDED` nghĩa gì còn phụ thuộc contract: vận đơn **đã được tạo trong nguồn chính**, **đã gửi hãng vận chuyển**, hay **đã xuất hiện trong search**? Phải chốt mốc cụ thể, không gom mọi thứ vào một Boolean “done”.

### 9.6. Chờ có giới hạn tại server

API có thể xử lý một consistency constraint bằng cách **chờ** tới khi đủ phiên bản hoặc deadline. Nếu không đạt, trả lỗi có khả năng phục hồi phù hợp. Không được lặng lẽ trả dữ liệu cũ trong response `200` khi client đã yêu cầu mốc version tối thiểu bắt buộc và contract hứa chỉ trả nếu thỏa.

## 10. Thiết kế token phiên bản an toàn và dễ tương thích

Một token consistency có thể tham chiếu đến:

```json
{
  "versionFormat": 1,
  "resourceScope": "shipment",
  "resourceId": "shp_8245",
  "tenantBinding": "tenant-scope",
  "commitPosition": "opaque-source-position",
  "issuedAt": "2026-11-27T03:00:00Z"
}
```

Đây là **mô hình dữ liệu bên trong**, không phải payload client cần tự tạo. Token thực tế có thể opaque và xác thực integrity, hoặc chỉ là một version number trong phạm vi resource khi không có thông tin nhạy cảm và semantics đơn giản.

### 10.1. Version không tự có ý nghĩa toàn cục

`version=7` của `shp_A` không thể so sánh với `version=7` của `shp_B` nếu các counter độc lập. Commit sequence tại region A có thể không so sánh được với sequence region B. Một token hợp lệ phải định nghĩa **phạm vi và quan hệ thứ tự**.

### 10.2. Token không phải credential cấp quyền

Dù token consistency có MAC hoặc chữ ký, client vẫn phải xác thực và **được phép đọc resource hiện tại**. Không để người gọi dùng token của tenant khác để truy vấn dữ liệu ngoài quyền, suy đoán tiến độ ghi hoặc dò sự tồn tại tài nguyên.

### 10.3. Cần versioning token khi đổi storage

Nếu chuyển DB, phân vùng hoặc chiến lược replication, token trước đây có thể không còn ánh xạ được. API cần:
- Format version;
- TTL hoặc thời hạn còn dùng;
- Cách nâng cấp/chuyển đổi token hợp lệ;
- Lỗi có mã rõ khi token hết hạn/không tương thích;
- Hướng dẫn consumer bắt đầu lại hoặc tra cứu resource ID.

**Đừng bắt consumer tự giải mã offset hoặc địa chỉ replica** từ token nếu muốn thay đổi backend mà không phá tích hợp.

## 11. Xử lý GET trả 404 ngay sau POST: không suy diễn quá mức

Giả sử:
1. `POST /v1/certificates` trả `201 Created` với `certificateId=cert_123`.
2. Client gọi `GET /v1/certificates/cert_123` ngay lập tức.
3. GET trả `404 Not Found`.

Có nhiều khả năng:
- GET đi vào read replica/index chưa kịp cập nhật.
- Tài nguyên đã bị xóa bởi thao tác hợp lệ sau khi tạo.
- Caller thiếu quyền và API chủ ý ẩn sự tồn tại bằng 404.
- ID/URI/tenant sai.
- POST không thực sự tạo tài nguyên như server vừa báo; có lỗi hệ thống/hợp đồng.
- GET dùng cache của 404 trước đó và chưa được invalidation đúng.

Vì vậy **không** đưa ra quy tắc chung “404 sau POST luôn là eventual, cứ retry”. Chỉ retry có mục tiêu khi **hợp đồng endpoint cho biết trạng thái chưa thấy có thể là tạm thời**, caller có quyền và thời hạn/giới hạn chờ được định nghĩa.

### 11.1. Bảo vệ quyền riêng tư trước khi báo lý do

Một số API dùng cùng response 404 cho **không tồn tại** và **không được quyền biết tài nguyên tồn tại**. Nếu tài liệu công bố “mọi 404 đều do index lag” sẽ làm sai chính sách và gây rò rỉ thông tin. Cách an toàn là hướng dẫn client dựa vào **operation status** hoặc token/URI đã nhận hợp lệ trong phạm vi tenant, không dò tài nguyên tùy ý.

### 11.2. 404 có thể được cache

Nếu cache/CDN lưu một phản hồi 404, một tài nguyên vừa tạo có thể **tiếp tục bị ẩn** sau khi primary đã commit. Cần hợp đồng cache và invalidation phù hợp; với dữ liệu cá nhân, `Cache-Control: private` hoặc `no-store` có thể phù hợp tùy rủi ro. Không dùng response stale do cache để kết luận replication đang chậm.

## 12. Polling: cách chờ an toàn khi dữ liệu chưa hiển thị

Khi API công bố một trạng thái eventual hoặc operation xử lý bất đồng bộ, client có thể polling **theo nguồn trạng thái được khuyến nghị**.

### 12.1. Quy tắc polling tối thiểu

1. Có **resource/operation ID** ổn định và endpoint đúng theo hợp đồng.
2. Có deadline tổng, số lần tối đa và khoảng chờ có giới hạn.
3. Dùng backoff và jitter khi phù hợp để tránh nhiều client cùng đánh vào API.
4. Tôn trọng `Retry-After` khi server cung cấp theo ngữ nghĩa phù hợp.
5. Dừng khi trạng thái cuối `SUCCEEDED` hoặc `FAILED`, không coi mọi `200` là thành công nghiệp vụ.
6. Phân biệt lỗi mạng, `429`, `503`, `401`, `403`, `404` theo contract; không retry tất cả mù quáng.
7. Không tạo lại một operation khác chỉ vì chưa thấy kết quả ngay.

### 12.2. Ví dụ JavaScript xử lý operation polling

```js
const pause = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function waitForCertificateOperation({
  operationId,
  accessToken,
  timeoutMs = 30_000
}) {
  const started = Date.now();
  let attempt = 0;

  while (Date.now() - started < timeoutMs) {
    const response = await fetch(
      "/v1/certificate-requests/" + encodeURIComponent(operationId),
      {
        method: "GET",
        headers: {
          Authorization: "Bearer " + accessToken,
          Accept: "application/json"
        }
      }
    );

    if (response.status === 401 || response.status === 403) {
      throw new Error("AUTHENTICATION_OR_AUTHORIZATION_FAILED");
    }
    if (response.status === 404) {
      // Ví dụ này giả định operation endpoint trả 404 là ID không hợp lệ
      // hoặc không được phép; không tự mặc định 404 là lag.
      throw new Error("OPERATION_NOT_AVAILABLE");
    }
    if (response.ok) {
      const op = await response.json();
      if (op.processingStatus === "SUCCEEDED") return op;
      if (op.processingStatus === "FAILED") {
        throw new Error("BUSINESS_OPERATION_FAILED");
      }
      if (!["PENDING", "RUNNING"].includes(op.processingStatus)) {
        throw new Error("UNKNOWN_OPERATION_STATUS");
      }
    } else if (response.status !== 429 && response.status !== 503) {
      throw new Error("UNEXPECTED_HTTP_STATUS_" + response.status);
    }

    attempt += 1;
    const backoff = Math.min(500 * 2 ** Math.min(attempt, 5), 5_000);
    const jitter = Math.floor(Math.random() * 200);
    const remaining = timeoutMs - (Date.now() - started);
    if (remaining <= 0) break;
    await pause(Math.min(backoff + jitter, remaining));
  }
  throw new Error("OPERATION_STILL_UNKNOWN_AFTER_DEADLINE");
}
```

Đây là mã **minh họa**: chưa quản lý timeout cho mỗi lần `fetch`, cancellation, tổng retry budget, `Retry-After`, log correlation ID hoặc đồng bộ đa tab. Trong production, cần dùng HTTP client có timeout/abort phù hợp; không để một lần fetch treo vô hạn và vô hiệu hóa deadline.

**Quan trọng:** hết deadline polling là trạng thái **chưa biết/không xác nhận**, **không** đồng nghĩa nghiệp vụ thất bại. Client nên ghi operation ID và cho phép tra cứu tiếp.

### 12.3. Tránh “sleep 2 giây” không có contract

Nếu tài liệu ghi “sau POST, sleep 2 giây rồi GET sẽ thấy” nhưng hệ thống không cam kết giới hạn 2 giây, đó không phải bảo đảm. Khi lag tăng, hệ thống client có thể thất bại hàng loạt. Tốt hơn là dùng **operation status, min-version hoặc SLO quan sát có quy tắc retry**.

## 13. Retry sau timeout khác retry một GET chưa thấy

Đây là hai tình huống khác nhau:

- **POST được xác nhận thành công, GET search chưa thấy:** vấn đề **read visibility**; không cần POST lại.
- **POST không nhận response do mạng/504:** **kết quả ghi chưa biết**; có thể đã commit. Cần **idempotency key, operation ID hoặc endpoint tra cứu** trước khi quyết định phát lại lệnh.

### 13.1. Ba khái niệm không thể thay thế nhau

| Khái niệm | Giải quyết | Không giải quyết |
| --- | --- | --- |
| **Idempotency** | Cùng ý định nghiệp vụ được gửi lại không tạo tác dụng phụ mới ngoài hợp đồng. | Replica/index có hiển thị kịp không. |
| **Read-your-writes** | Client đọc sau ghi thấy ít nhất trạng thái/phiên bản đã ghi. | Cùng ý định POST có bị xử lý hai lần không nếu thiếu idempotency. |
| **Optimistic concurrency** | Ngăn ghi đè/ghi trên phiên bản cũ mà không biết. | Search index lập tức bắt kịp, hoặc tránh duplicate POST theo ý định. |

Một API tích hợp đáng tin thường cần **cả ba**, với ranh giới được thiết kế riêng.

### 13.2. Idempotency key khi create

```http
POST /v1/shipment-requests HTTP/1.1
Idempotency-Key: order-8245-shipment-1
Content-Type: application/json

{"orderId":"ord_8245"}
```

Nếu request bị timeout và client retry **cùng ý định**, hãy giữ cùng key trong thời hạn và phạm vi provider công bố. Server có thể trả lại cùng operation/status thay vì tạo yêu cầu mới. Cần ghi **giá trị mặc định động đã chốt** khi tiếp nhận để retry không chọn ngày giao/cước khác.

### 13.3. Một response 504 không phải bằng chứng rollback

Gateway timeout có thể xảy ra ở T3 khi database commit tại T4. Client không biết kết quả nếu chỉ nhận 504. Không tạo key mới rồi retry để “cho chắc”; có thể gây hai vận đơn hoặc hai lần thanh toán. Dùng ID nghiệp vụ và cơ chế đối soát có thẩm quyền.

## 14. Cập nhật đồng thời: nhất quán đọc không ngăn lost update

Giả sử hai client đọc:

```json
{
  "shipmentId": "shp_501",
  "deliveryNote": "Gọi khi đến",
  "version": 7
}
```

Client A đổi ghi chú thành “Giao quầy lễ tân”, client B đổi thành “Giao cửa sau”. Nếu cả hai đều `PUT` hoặc `PATCH` mà không có cơ chế concurrency, **last write wins** có thể ghi đè tác động của lần trước.

Đọc từ primary hay linearizable reads **không tự định nghĩa** cách hai lệnh ghi cạnh tranh phải được giải quyết.

### 14.1. ETag và If-Match

API có thể trả:

```http
HTTP/1.1 200 OK
ETag: "shp_501-v7"
Content-Type: application/json

{"shipmentId":"shp_501","deliveryNote":"Gọi khi đến"}
```

Client dùng precondition:

```http
PATCH /v1/shipments/shp_501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "shp_501-v7"

{"deliveryNote":"Giao quầy lễ tân"}
```

Nếu trạng thái representation đã đổi khiến precondition sai, server trả `412 Precondition Failed`, tránh ghi đè ngoài dự kiến. Nếu API yêu cầu precondition mà client không gửi, `428 Precondition Required` có thể phù hợp. `409 Conflict` có thể dùng cho xung đột nghiệp vụ không được thể hiện chỉ bằng HTTP precondition.

### 14.2. ETag phải gắn với representation

ETag được dùng cho **representation được chọn** và việc đánh giá precondition theo HTTP. Một chuỗi `"v7"` tự tạo chưa đủ bảo đảm nếu nhiều URI/biểu diễn dùng version khác nhau. Cần định nghĩa đúng vị trí xác minh ETag, cách xác định version, thời điểm cập nhật và sự tương thích giữa các biểu diễn.

### 14.3. Một lần đọc stale có thể làm client thất bại precondition

Nếu client GET từ replica đọc version 6 trong khi primary đã là 7, rồi PATCH `If-Match: "v6"`, precondition sẽ thất bại. Đó là **hành vi an toàn**, không phải lý do tự bỏ `If-Match`. Client có thể đọc lại và giải quyết xung đột, không retry ghi trên phiên bản cũ một cách mù quáng.

## 15. Đọc đơn điệu và chuyển giữa các replica

**Monotonic reads** là một session guarantee: sau khi một client đã đọc version 7, nó không nên được trả version 6 trong các lần đọc tiếp theo thuộc phạm vi bảo đảm, dù request được chuyển tới replica khác.

Ví dụ:

```text
T1: GET qua replica A → version 7
T2: Load balancer chuyển GET sang replica B → version 6
T3: Client thấy trạng thái quay ngược
```

Dù client không vừa ghi gì, hành vi T3 vẫn gây nhầm lẫn. Một hệ thống eventual có thể cung cấp monotonic reads bằng:
- Chọn replica đã đạt session watermark;
- Dùng token minimum version;
- Pin session vào nguồn đủ mới với fallback;
- Tự động chờ hoặc từ chối phản hồi không đủ mới theo contract.

**Không đồng nhất monotonic reads với RYW**: RYW gắn với giá trị client **đã ghi**, còn monotonic reads gắn với phiên bản client **đã nhìn thấy**.

### 15.1. Khi có cập nhật cạnh tranh

Một record version 8 có thể thay đổi nội dung so với version 7 theo policy “last write wins”. Monotonic reads đảm bảo **không quay ngược version**, không đảm bảo người dùng thích nội dung của mọi ghi cạnh tranh. Cần optimistic concurrency hoặc quy tắc hợp nhất nghiệp vụ nếu muốn tránh mất thay đổi.

## 16. Eventual consistency và pipeline sự kiện

Nhiều hệ thống xây read model qua event. Khi primary commit, hệ thống publish thông tin để worker cập nhật projection.

### 16.1. Không phát event trước commit nghiệp vụ

Nếu service publish event rồi DB transaction rollback, search index có thể chứa bản ghi không thật. **Transactional outbox** hoặc cơ chế log-based CDC tương ứng có thể giúp đảm bảo thay đổi nghiệp vụ và bản ghi sự kiện đầu ra được commit trong cùng ranh giới giao dịch.

Nhưng outbox **không tự bảo đảm**:
- Event chỉ được giao đúng một lần;
- Consumer không bao giờ chậm;
- Search index lập tức cập nhật;
- Toàn hệ thống có một transaction nguyên tử.

### 16.2. Consumer phải chấp nhận duplicate/out-of-order

Giả sử projection nhận:

```json
{
  "eventId": "evt_42",
  "shipmentId": "shp_501",
  "shipmentVersion": 8,
  "status": "APPROVED"
}
```

rồi nhận lại event cũ:

```json
{
  "eventId": "evt_41",
  "shipmentId": "shp_501",
  "shipmentVersion": 7,
  "status": "PENDING"
}
```

Nếu worker ghi đè projection theo **thứ tự nhận message** không kiểm version, search có thể quay từ APPROVED về PENDING. Một quy tắc thường dùng là áp event có **resource version mới hơn** và bỏ qua bản cũ/duplicate, trong phạm vi bảo đảm version của nguồn.

```sql
-- SQL minh họa: chỉ thay projection bằng phiên bản mới hơn.
UPDATE shipment_read_model
SET status = :incoming_status,
    source_version = :incoming_version
WHERE shipment_id = :shipment_id
  AND source_version < :incoming_version;
```

Nếu dòng chưa tồn tại, cần chiến lược insert/upsert có kiểm phiên bản **nguyên tử**, không phải `SELECT` rồi `INSERT` với race condition. Xóa cũng cần **tombstone hoặc versioned deletion** để event cũ không hồi sinh dữ liệu đã xóa.

### 16.3. Event ID và resource version khác nhau

- `eventId` nhận diện thông điệp, giúp deduplicate.
- `shipmentVersion` biểu diễn thứ tự thay đổi của một resource khi mô hình có version đơn điệu.
- `traceId` hỗ trợ quan sát đường đi.
- `operationId` liên kết workflow nghiệp vụ.

Không dùng timestamp không đồng bộ của nhiều producer làm tổng thứ tự đáng tin nếu pipeline không cam kết vậy. Nếu có nhiều nguồn ghi độc lập, cần quy tắc merge/causality rõ hơn một số version tăng đơn giản.

## 17. Eventual consistency trong truy vấn tập hợp và phân trang

Giả sử một vận đơn đã commit nhưng chưa được đưa vào search index. Client gọi:

```http
GET /v1/shipments?status=CREATED&limit=20 HTTP/1.1
```

và nhận 20 dòng từ trạng thái index hiện tại. Một vài hệ quả:
- `totalCount` có thể chưa tính vận đơn mới.
- Filter `status=CREATED` có thể thiếu bản ghi vừa cập nhật.
- Sort theo `updatedAt` có thể thay đổi khi index bắt kịp.
- Cursor phân trang không bảo đảm snapshot; các item có thể xuất hiện/bị bỏ qua trong các trang tiếp theo.
- Export dựa trên live search có thể không phản ánh chính xác trạng thái tại một mốc lịch sử.

### 17.1. Cursor ổn định không chữa độ trễ index

Một cursor theo `createdAt DESC, shipmentId DESC` giúp xác định vị trí trong **tập đang được chỉ mục nhìn thấy**, nhưng không bảo đảm một bản ghi đã commit mà chưa index sẽ được thấy khi client vượt qua vị trí đó. Nếu sau đó bản ghi được index vào **phía trước cursor**, client có thể không nhận nó trong lần duyệt đang tiếp tục.

Khi yêu cầu **đối soát đầy đủ theo một mốc**, cần snapshot, export job hoặc change feed/CDC với checkpoint phù hợp. Không coi cursor của một collection eventual là **checkpoint nhận đủ mọi sự kiện**.

### 17.2. Query count cần ngữ nghĩa nhất quán

Một response `items.length = 10` và `totalCount = 200` có thể hợp lệ nếu count được tính theo snapshot/timing khác, nhưng API phải nêu rõ. Không hứa tổng số chính xác “tại thời điểm POST đã thành công” nếu count đọc từ index còn lag.

## 18. Cache, CDN và đọc sau khi ghi

Một endpoint đọc mạnh vẫn có thể trả stale qua:
- Browser cache;
- Reverse proxy/API gateway cache;
- CDN;
- Application cache;
- Cache cho response 404;
- Cache decision/authorization.

### 18.1. Chính sách cache theo mức nhất quán

| Nhu cầu | Chiến lược cân nhắc |
| --- | --- |
| GET chi tiết ngay sau cập nhật phải thấy version mới | Invalidate/update cache đúng thời điểm, bypass cache có kiểm soát hoặc dùng version-aware reads. |
| Dữ liệu danh mục ít thay đổi, chấp nhận độ cũ | TTL/cache theo contract, có `ETag`/revalidation khi cần. |
| Thông tin cá nhân theo tenant | Cache key phải gắn đúng phạm vi quyền; dùng `private`/`no-store` khi phù hợp. |
| Search index eventual | Công bố độ trễ quan sát và không hứa read-after-write nếu cache/index chưa đồng bộ. |
| Operation status `PENDING` → `SUCCEEDED` | Tránh cache PENDING quá lâu; TTL/revalidation phù hợp với polling. |

### 18.2. ETag không tự biến một cache stale thành dữ liệu mới nhất

`ETag` và `If-None-Match` hỗ trợ validation representation theo HTTP. Nếu origin đọc từ replica cũ, nó có thể trả ETag của representation cũ. Muốn đảm bảo min-version cần logic chọn nguồn đủ mới **trước** khi quyết định 200/304 theo yêu cầu consistency.

### 18.3. Cache đúng dữ liệu nhưng sai người vẫn là sự cố

Không được dùng cache toàn cục trả thông tin tenant A cho tenant B chỉ vì URL/cursor giống nhau. Hệ thống consistency phải phối hợp **authorization hiện tại**; việc phản hồi rất nhanh bằng dữ liệu cũ **không thể đánh đổi quyền riêng tư**.

## 19. Cross-region replication và lựa chọn trade-off

Một API đa vùng có thể ghi tại region A và đọc tại region B. Nếu sao chép bất đồng bộ, ngay sau response ghi thành công, B có thể chưa có bản mới.

Có một số lựa chọn:
- Đọc từ region/leader đã commit.
- Đợi một quorum hoặc read barrier theo cơ chế storage.
- Dùng min-version token, route sang replica đủ mới hoặc trả lỗi nếu không đạt.
- Chấp nhận eventual reads với tài liệu rõ khi không cần kết quả mới ngay.
- Dùng một mô hình nhiều leader, kèm quy tắc giải quyết xung đột đủ mạnh, nếu nghiệp vụ thực sự yêu cầu.

### 19.1. Quorum không phải “công thức bảo đảm” độc lập

Một số hệ thống có khái niệm read quorum R, write quorum W, replication factor N. Điều kiện `R + W > N` thường được nêu để giải thích **giao nhau giữa tập đọc và ghi** dưới giả định cụ thể. Nhưng nó **không đủ** để khẳng định linearizability trong mọi hệ thống khi có concurrent writes, hinted handoff, failover, sloppy quorum, đồng hồ, phiên bản hoặc replica bất thường.

**Chỉ dựa trên guarantee của hệ thống storage thực sự dùng**, không suy từ một bất đẳng thức rút gọn.

### 19.2. Availability và latency là đánh đổi có thật

Để không trả stale trong lúc mất liên lạc, một API strong read có thể phải **chờ hoặc báo lỗi** thay vì đọc từ bản sao cũ. Một API eventual có thể tiếp tục trả dữ liệu đọc được trong nhiều tình huống nhưng client cần hiểu độ cũ. Không có lựa chọn “mọi đọc luôn mới nhất, luôn khả dụng, luôn nhanh và không tốn chi phí” cho mọi tình huống phân tán.

Đối với một workflow tài chính/chứng chỉ quan trọng, có thể chọn strong read cho **trạng thái có thẩm quyền**, eventual read cho dashboard/search. Thiết kế theo **mức rủi ro nghiệp vụ**, không áp một cấu hình cho toàn bộ endpoint.

## 20. Tính nhất quán xuyên nhiều service là vấn đề khác

Ví dụ quy trình hoàn tiền:
1. API ghi yêu cầu hoàn tiền.
2. Payment provider xử lý tiền.
3. Order service đổi trạng thái đơn.
4. Notification service gửi thông báo.

Một response `202 Accepted` chỉ xác nhận yêu cầu đã được chấp nhận xử lý theo hợp đồng, **không chứng minh cả bốn bước đều thành công**. Các service có thể quan sát những trạng thái khác nhau trong lúc workflow chạy.

### 20.1. Dùng trạng thái workflow tường minh

```json
{
  "operationId": "refund_8245",
  "processingStatus": "RUNNING",
  "steps": [
    {"name": "REQUEST_RECORDED", "status": "SUCCEEDED"},
    {"name": "PAYMENT_REFUND", "status": "RUNNING"},
    {"name": "ORDER_STATUS_UPDATE", "status": "PENDING"},
    {"name": "NOTIFICATION", "status": "PENDING"}
  ]
}
```

Đây là **schema minh họa**, không phải yêu cầu bắt buộc phơi bày mọi bước nội bộ. Trong public API, có thể chỉ trả trạng thái tổng và mã nghiệp vụ đủ dùng, còn chi tiết orchestration nằm trong audit bảo vệ.

### 20.2. Saga và compensation

Nếu các hệ thống không chia sẻ một transaction nguyên tử, có thể cần **saga/orchestration**, retry idempotent, compensation và quy tắc xử lý lỗi từng bước. Compensation **không luôn đưa hệ thống về trạng thái như chưa từng có gì**; ví dụ email đã gửi không thể “thu hồi” chắc chắn.

**Eventual consistency không phải lý do bỏ bất biến nghiệp vụ**, nhất là số dư, tồn kho, quyền truy cập hoặc cấp chứng chỉ. Các bất biến cần được bảo vệ tại nguồn có thẩm quyền và ở đúng ranh giới transaction.

## 21. Đo độ trễ hội tụ và đặt SLO có ý nghĩa

Nếu product nói “thường sẽ xuất hiện trong 2 giây”, câu đó là **quan sát hiệu năng**, không hẳn là cam kết cứng. Cần phân biệt:

- **SLO**: mục tiêu độ trễ/thời gian quan sát, ví dụ 99% event được index trong 5 giây dưới điều kiện hoạt động bình thường.
- **SLA**: mức cam kết dịch vụ có phạm vi/điều kiện và hậu quả được định nghĩa.
- **Hard bound**: giới hạn tối đa thực sự được hệ thống đảm bảo, khó đạt hơn nhiều.
- **No guarantee**: eventual consistency không nêu thời hạn tối đa.

### 21.1. Độ trễ cần đo từ đúng mốc

Một phép đo `projectionLag = indexedAt - committedAt` chỉ có nghĩa nếu:
- `committedAt` phản ánh mốc commit đáng tin;
- Đồng hồ ở các service đủ đồng bộ hoặc dùng offset/sequence phù hợp;
- Có event/record correlation chính xác;
- Không chỉ đo những event thành công rồi bỏ qua event mất/tắc vô hạn.

Nếu chỉ tính p95 của event **đã xử lý xong**, các event đang kẹt không xuất hiện trong mẫu và metric có thể tạo cảm giác pipeline khỏe trong khi backlog tăng.

### 21.2. Các chỉ số hữu ích

| Metric | Dùng để |
| --- | --- |
| `write_commit_latency` | Đo thời gian xử lý và commit request. |
| `replica_apply_lag` | Độ trễ đọc ở replica, theo cách DB hỗ trợ. |
| `outbox_pending_count` / `oldest_pending_age` | Phát hiện event chưa publish. |
| `consumer_lag` / `projection_apply_latency` | Quan sát worker/projection bắt kịp. |
| `search_visibility_latency` | Thời gian từ commit tới lúc query index thấy item. |
| `read_min_version_wait` | Mức độ phải chờ với consistency token. |
| `read_consistency_failures` | Trường hợp không đáp ứng mốc đọc đã yêu cầu. |
| `operation_pending_age` | Tác vụ bất đồng bộ đang chờ/treo bao lâu. |
| `stale_read_incidents` | Sự cố trả dữ liệu cũ trái contract. |

Không dùng `shipmentId`, `requestId` hoặc `traceId` làm **metric label** cho mỗi sample vì cardinality rất lớn. Log/trace có thể giữ ID khi cần và được phân quyền.

### 21.3. Alert theo hậu quả của độ trễ

Một search index chậm 10 giây có thể chỉ ảnh hưởng dashboard nhưng một projection được dùng để ra quyết định cấp quyền **không thể tự cho phép dùng dữ liệu quyền cũ vô hạn**. Cần alert/đường fail-safe phù hợp độ nhạy nghiệp vụ.

## 22. Bảo mật: dữ liệu cũ không được cấp quyền cũ

Nhất quán cuối cùng ảnh hưởng cả **authorization**.

Ví dụ:
1. Admin thu hồi quyền của một user tại T1.
2. Identity service commit thay đổi.
3. Một read replica/cache quyền chưa nhận thông tin mới.
4. API đọc cache cũ và vẫn cho user truy cập dữ liệu nhạy cảm.

Đây không chỉ là “độ trễ UI chấp nhận được”. Với thao tác nhạy cảm, cần quyết định **khi thu hồi quyền có hiệu lực** và làm sao enforce:
- Kiểm quyền từ nguồn đủ mới;
- Token có TTL phù hợp, revalidation hoặc introspection;
- Cache invalidation/permission version;
- Fail closed khi không thể xác minh;
- Tách quyền để xem giao diện với quyền chuyển tiền, xóa dữ liệu, xuất PII.

### 22.1. Không chuyển `missing tenant` thành wildcard

Nếu replica/cache trả thiếu tenant membership, API không được tự hiểu caller được phép mọi tenant. “Dữ liệu eventual” không đồng nghĩa có thể suy diễn quyền rộng. Cần từ chối hoặc trả lỗi dependency thích hợp khi không xác minh được scope.

### 22.2. Snapshot dữ liệu không phải snapshot quyền vĩnh viễn

Một export được chốt dữ liệu lúc 10:00 nhưng user bị thu hồi quyền lúc 10:05. Nếu tải file lúc 10:10, API cần kiểm quyền theo policy hiện hành hoặc cơ chế capability có phạm vi/TTL được thiết kế riêng. Không dùng “đã snapshot” để bỏ authorization trên download.

### 22.3. Read replica không được trộn tenant

Đường đọc eventual vẫn phải lọc tenant, owner, permission và field-level projection. Nếu dữ liệu dùng phân trang/cursor có scope tenant, mọi lần đọc tiếp theo vẫn phải kiểm quyền hiện tại, ngay cả khi token/cursor có chữ ký hợp lệ.

## 23. Thiết kế lỗi và tín hiệu phục hồi cho consistency

Một API có thể cung cấp min-version read, nhưng replication chưa đạt mốc trong deadline.

```http
GET /v1/shipments/shp_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
X-Min-Read-Version: opaque-write-version-7
```

Response minh họa:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2
Cache-Control: no-store
X-Request-Id: req_8245_consistency

{
  "type": "https://api.example.test/problems/read-version-not-available",
  "title": "Requested read version not available",
  "status": 503,
  "code": "READ_VERSION_NOT_AVAILABLE",
  "detail": "Không thể đáp ứng mức nhất quán yêu cầu tại thời điểm này.",
  "requestId": "req_8245_consistency"
}
```

Đây là một **phương án hợp đồng**, không phải mã HTTP chuẩn duy nhất cho lag replica. `Retry-After` có thể là số giây hoặc ngày HTTP theo HTTP; server chỉ dùng khi có ý nghĩa. Nếu token sai định dạng, hết hạn hoặc thuộc tenant khác, có thể dùng lỗi khác theo taxonomy, nhưng không tiết lộ dữ liệu tenant khác trong body.

### 23.1. Bốn loại lỗi cần phân biệt

| Loại | Ví dụ | Phản ứng client |
| --- | --- | --- |
| **Yêu cầu sai** | Consistency token không hợp lệ hoặc scope không khớp. | Sửa request/khởi động lại theo contract; không retry mù quáng. |
| **Thiếu quyền** | Resource thuộc tenant khác. | Không tiếp tục dò bằng token khác; xử lý authorization. |
| **Không đạt mức đọc yêu cầu tạm thời** | Replica chưa tới min-version trong deadline. | Có thể retry có giới hạn hoặc dùng nguồn đọc khác theo contract. |
| **Operation nghiệp vụ thất bại** | Worker cấp chứng chỉ báo `FAILED`. | Xử lý failureCode, không hiểu là replica lag. |

### 23.2. Không để các lỗi giả thành thành công

Một endpoint được yêu cầu tối thiểu version 7 không nên trả `200 OK` với version 6 **mà không nói gì** nếu API hứa chỉ trả khi đạt yêu cầu. Sự “thân thiện” đó khiến consumer đưa ra quyết định trên dữ liệu quá cũ.

## 24. Mô tả consistency contract trong OpenAPI

OpenAPI có thể mô tả token yêu cầu/response và endpoint, nhưng **không tự thực thi** bảo đảm consistency. Cần mô tả thành lời và kiểm thử end-to-end.

Ví dụ OpenAPI 3.1 rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Shipping API
  version: 1.0.0
paths:
  /v1/shipments/{shipmentId}:
    get:
      summary: Đọc chi tiết vận đơn
      description: >-
        Mặc định đọc theo nguồn có thể đáp ứng read-after-write trong
        phạm vi resource và tenant theo hợp đồng. Nếu client gửi
        X-Min-Read-Version, server chỉ trả representation đáp ứng
        phiên bản tối thiểu, hoặc trả lỗi khi không thể đáp ứng.
      parameters:
        - name: shipmentId
          in: path
          required: true
          schema:
            type: string
        - name: X-Min-Read-Version
          in: header
          required: false
          schema:
            type: string
          description: Opaque token của mốc ghi đã được cấp.
      responses:
        "200":
          description: Đọc thành công trong phạm vi consistency được cam kết
          headers:
            ETag:
              schema:
                type: string
            X-Read-Version:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  shipmentId:
                    type: string
                  status:
                    type: string
        "401":
          description: Thiếu credential hợp lệ
        "403":
          description: Không đủ quyền
        "404":
          description: Không tồn tại hoặc không tiết lộ theo policy
        "503":
          description: Tạm không đáp ứng được mức đọc yêu cầu
  /v1/shipments:
    get:
      summary: Tìm kiếm vận đơn
      description: >-
        Danh sách dựa trên search index được cập nhật bất đồng bộ;
        không cam kết read-your-writes cho kết quả tìm kiếm.
      responses:
        "200":
          description: Trang kết quả theo trạng thái chỉ mục hiện có
```

**Lưu ý:** `X-Min-Read-Version`, `X-Read-Version` là các header **tùy biến trong ví dụ**, không phải HTTP chuẩn. Server có thể chọn tên khác hoặc không cung cấp cơ chế token. Không được viết “mặc định đọc mạnh” nếu hạ tầng thực tế chỉ đọc replica eventual.

### 24.1. Nên công bố theo từng operation

Với mỗi endpoint, tài liệu nên ghi:
- **Write acknowledgment boundary**: commit, enqueue, publish hay hoàn tất nghiệp vụ?
- **Read source/guarantee**: primary/linearizable, RYW theo session hay eventual?
- **Propagation expectations**: search/analytics/cache cập nhật theo SLO nào?
- **Failure semantics**: khi không đạt consistency, status và retry thế nào?
- **Scope**: một resource/tenant/region hay nhiều nguồn?
- **Versioning**: token, ETag, cursor và mức consistency có được bảo đảm tương thích qua migration không?

## 25. Tình huống tích hợp: cấp chứng chỉ sau khi hoàn thành khóa học

**Bối cảnh:** Một hệ thống đào tạo nhận sự kiện học viên hoàn thành khóa. API cấp chứng chỉ dùng queue/worker và lưu trạng thái operation; danh sách chứng chỉ tìm kiếm qua index eventual.

### 25.1. Quy trình minh họa

1. Client gọi `POST /v1/certificate-requests` với `completionAttemptId` và idempotency key.
2. API kiểm quyền, validate, ghi operation `cerq_123` có trạng thái `PENDING` trong kho có thẩm quyền.
3. API trả `202 Accepted` và `Location: /v1/certificate-requests/cerq_123`.
4. Worker xử lý nghiệp vụ, có thể truy vấn hệ thống khóa học, tạo chứng chỉ và commit `cert_123`.
5. Operation chuyển `SUCCEEDED` cùng `certificateId=cert_123`.
6. `GET /v1/certificates/cert_123` được công bố đọc từ nguồn chính, cho phép quan sát kết quả sau khi operation thành công.
7. `GET /v1/certificates?learnerId=...` đọc search index, có thể chưa trả `cert_123` trong một khoảng thời gian.

### 25.2. Bảng điều consumer được phép kết luận

| Quan sát | Kết luận hợp lệ |
| --- | --- |
| Nhận `202` | Yêu cầu đã được tiếp nhận xử lý theo contract, **không chắc đã cấp chứng chỉ**. |
| `GET operation` trả `PENDING` | Tác vụ chưa được xác nhận hoàn tất. |
| `GET operation` trả `SUCCEEDED` cùng `certificateId` | Chứng chỉ đã đạt cột mốc thành công mà operation contract định nghĩa. |
| `GET certificate/{id}` trả 200 theo đường đọc đủ mới | Đọc được representation hiện tại trong phạm vi quyền. |
| `GET certificates?learnerId=...` trả `items=[]` | Search index hiện chưa có bản ghi phù hợp; **không chứng minh chưa cấp**. |
| `POST` gặp timeout và không nhận operation ID | Chưa biết kết quả; tra cứu theo idempotency key/business ID hoặc retry cùng ý định theo chính sách. |
| `GET operation` trả `FAILED` | Workflow nghiệp vụ đã kết thúc thất bại theo failureCode, không phải chỉ do search lag. |

### 25.3. Ví dụ response trạng thái

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "cerq_123",
  "processingStatus": "SUCCEEDED",
  "resource": {
    "certificateId": "cert_123",
    "href": "/v1/certificates/cert_123"
  },
  "completedAt": "2026-11-27T03:05:00Z"
}
```

Trong sản phẩm thực, quyền đọc operation/certificate phải được kiểm tra theo tenant và owner. Không để một client lấy operation ID của tổ chức khác rồi xem chứng chỉ chỉ vì URL tồn tại.

## 26. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Read-after-write sau commit

```gherkin
Given API cam kết GET theo ID có read-after-write sau POST 201
And không có ghi khác trên resource đang kiểm thử
When client tạo shipment thành công và GET bằng Location ngay sau đó
Then GET thấy shipment vừa tạo hoặc representation mới hơn hợp lệ
And không trả bản ghi cũ chỉ vì read replica chưa bắt kịp
```

### AC-02 — Search eventual không bị nhầm là ghi thất bại

```gherkin
Given POST đã commit shipment S và trả 201
And search index chưa nhận event của S
When client tìm kiếm theo orderId của S
Then kết quả search có thể chưa chứa S theo contract eventual
And client vẫn có thể xác minh S bằng resource ID/đường đọc có thẩm quyền
```

### AC-03 — Không coi 202 là thành công nghiệp vụ cuối

```gherkin
Given API cấp chứng chỉ xử lý bất đồng bộ
When POST trả 202 với operation ID O
Then client không coi chứng chỉ đã được cấp
And có thể GET trạng thái O tới SUCCEEDED hoặc FAILED
```

### AC-04 — Token min-version ngăn stale success

```gherkin
Given client có min-version token V7 của shipment
And read replica hiện chỉ có version V6
When client GET shipment với X-Min-Read-Version V7
Then API không trả 200 chứa V6 trái contract
And server chờ/chuyển nguồn đọc hoặc trả lỗi phù hợp khi hết deadline
```

### AC-05 — Đọc monotonic khi đổi replica

```gherkin
Given client đã thấy version 7 của một shipment
And cùng phiên có bảo đảm monotonic reads
When request tiếp theo được route tới replica còn version 6
Then hệ thống không trả version 6 cho client
And bảo đảm phiên đọc được duy trì hoặc báo không đáp ứng được
```

### AC-06 — Không lấy 404 eventual làm bằng chứng chưa ghi

```gherkin
Given một endpoint search eventual có thể chưa index dữ liệu đã commit
And client có operation ID đã được xác nhận
When search trả danh sách trống
Then client không tự tạo lại business operation
And dùng nguồn trạng thái có thẩm quyền để xác minh kết quả
```

### AC-07 — Timeout POST không tạo hai tác dụng phụ

```gherkin
Given client POST tạo shipment với idempotency key K
And server đã ghi operation nhưng HTTP response bị mất
When client retry cùng ý định với K trong thời hạn hỗ trợ
Then provider liên kết với operation ban đầu theo contract
And không tạo thêm shipment chỉ vì client retry
```

### AC-08 — Concurrency conflict không bị ghi đè âm thầm

```gherkin
Given hai client đã đọc shipment ETag version V7
And client A PATCH thành công tạo version V8
When client B PATCH với If-Match của V7
Then server không ghi đè mù quáng thay đổi V8
And trả 412 hoặc phản hồi xung đột phù hợp theo contract
```

### AC-09 — Event cũ không đảo lùi projection

```gherkin
Given projection đã áp shipmentVersion 8 với status APPROVED
When worker nhận lại event shipmentVersion 7 có status PENDING
Then projection không bị ghi đè về version 7
And duplicate/out-of-order được xử lý theo versioning policy
```

### AC-10 — Resource xóa không bị event cũ hồi sinh

```gherkin
Given shipment đã bị xóa/ẩn bằng tombstone version 9
When event tạo shipment version 7 được giao lại
Then projection không hồi sinh shipment trái policy
And deletion version được tôn trọng khi replay
```

### AC-11 — Quyền bị thu hồi phải có hiệu lực đúng mốc

```gherkin
Given người dùng bị thu hồi quyền xem certificate
And policy yêu cầu thu hồi có hiệu lực trước thao tác đọc tiếp
When API kiểm authorization trên đường đọc eventual/cached
Then không dùng quyền cũ từ cache để Permit trái policy
And không tiết lộ thông tin certificate ngoài phạm vi quyền
```

### AC-12 — Cache 404 không phá cam kết RYW

```gherkin
Given client đã nhận 201 cho resource R
And GET R được hứa read-after-write
When cache từng có response 404 cho R trước lúc tạo
Then cache không trả 404 cũ trái cam kết sau khi R được tạo
And cơ chế invalidation/bypass/version check được áp đúng
```

### AC-13 — Operation polling dừng ở trạng thái cuối

```gherkin
Given operation O có thể PENDING, RUNNING, SUCCEEDED hoặc FAILED
When client polling O trong deadline hợp lệ
Then client chỉ kết luận thành công khi trạng thái SUCCEEDED theo contract
And client báo failureCode khi FAILED
And timeout polling được báo là chưa xác định, không phải chắc chắn FAILED
```

### AC-14 — Filter/search có thể lag nhưng không vượt tenant

```gherkin
Given search index đang chậm cập nhật cho nhiều tenant
And caller chỉ có quyền tenant A
When caller GET danh sách certificates
Then API không trả dữ liệu tenant B bất kể độ trễ index
And query, totalCount và pagination vẫn ràng buộc quyền hiện tại
```

### AC-15 — Trục thời gian đo đúng mốc

```gherkin
Given sự kiện được commit ở primary và cần index bất đồng bộ
When hệ thống đo thời gian hiển thị trong search
Then metric có mốc commit và mốc index/query visibility có nghĩa
And backlog/event quá hạn được tính trong alert, không chỉ những event đã hoàn tất
```

### AC-16 — Read consistency không đạt phải báo đúng loại

```gherkin
Given client GET với minimum version mà hệ thống chưa đáp ứng được
When server hết thời gian chờ nhất quán
Then API không giả vờ trả 200 với phiên bản cũ
And trả status/errorCode/Retry-After theo contract nếu phù hợp
And log có request ID để điều tra mà không lộ dữ liệu riêng tư
```

## 27. Bài thực hành: tích hợp đơn hàng, thanh toán và giao hàng

**Bối cảnh:** Một cửa hàng có các dịch vụ:
- Order API ghi trạng thái đơn vào primary DB;
- Payment API xử lý thanh toán bất đồng bộ;
- Shipping API tạo vận đơn;
- Search API dùng index để hiển thị đơn và vận đơn;
- Analytics nhận event qua queue và cập nhật báo cáo sau;
- Dashboard của nhân viên thường đọc từ cache hoặc search index.

### 27.1. Nhiệm vụ

1. Lập bảng **cột mốc** cho mỗi operation: request accepted, commit, payment completed, shipping created, search visible, analytics updated.
2. Chọn endpoint nào cần bảo đảm **read-after-write** ngay sau 201/200, endpoint nào eventual là chấp nhận được và endpoint nào cần **operation status**.
3. Thiết kế ví dụ `POST /v1/orders` thành công, `Location`, ETag hoặc write version, rồi `GET` theo ID.
4. Giải thích vì sao `GET /v1/orders?customerId=...` có thể chưa thấy đơn mới dù POST đã commit.
5. Đề xuất cơ chế **consistency token** nếu dashboard thực sự cần bảo đảm “sau khi tôi sửa, tôi thấy dữ liệu mới”.
6. Xử lý request thanh toán trả `504`: những ID và cơ chế idempotency/đối soát nào cần dùng trước retry?
7. Viết quy tắc chống **lost update** cho `PATCH /v1/orders/{id}` bằng `If-Match`.
8. Thiết kế event/outbox và cách worker xử lý duplicate/out-of-order khi cập nhật search index.
9. Xác định RYW gắn với một browser session, user account hay mọi region; nêu tác động đến latency/availability.
10. Đưa ra SLO cho search visibility và một phương pháp đo không bỏ sót event đang kẹt.
11. Làm rõ authorization khi người dùng mất quyền giữa lúc order được ghi và lúc search index cập nhật.
12. Viết ít nhất bốn tiêu chí Given–When–Then kiểm được: GET sau ghi, search lag, timeout POST và concurrent PATCH.

### 27.2. Gợi ý thiết kế

Một lựa chọn có cơ sở:
- Order API trả `201` **sau commit**; GET theo ID đi qua đường đọc phù hợp RYW.
- Payment API trả `202` nếu lệnh được chấp nhận nhưng provider thanh toán chưa xác nhận; trả `paymentOperationId` và status endpoint.
- Shipping API nhận request với idempotency key để retry an toàn, còn trạng thái hãng vận chuyển được báo riêng.
- Search/Analytics có consistency `EVENTUAL` và metric lag; dashboard có thể chỉ thị “đang đồng bộ” thay vì hiểu danh sách trống là thất bại.
- Các thao tác thay đổi đơn dùng version/ETag để tránh lost update.
- Authorization và tenant scope được kiểm trên mọi đường đọc, kể cả replica, cache và search.

### 27.3. Một tình huống phải giải thích cho consumer

Giả sử khách hàng được xác nhận thanh toán lúc 10:00:00, Order API hiển thị trạng thái đã thanh toán lúc 10:00:01, nhưng báo cáo doanh thu chưa tăng tới 10:00:15. Nếu Analytics được công bố eventual, đây có thể là độ trễ hiển thị trong phạm vi mục tiêu. **Không tự chạy lại lệnh thu tiền** chỉ vì báo cáo chưa cập nhật. Nếu giao dịch thực sự không được ghi tại hệ thống thanh toán có thẩm quyền, đó là lỗi nghiệp vụ khác cần đối soát theo payment ID.

## 28. Những hiểu nhầm thường gặp

| Hiểu nhầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “201 nghĩa mọi replica đã cập nhật.” | Client dựa vào search/list và kết luận ghi sai. | 201 chỉ cho biết tài nguyên đã được tạo theo contract; phạm vi đọc phải công bố riêng. |
| “202 là nghiệp vụ đã hoàn tất.” | Client phát hành chứng chỉ/thanh toán khi operation còn pending. | 202 chỉ là chấp nhận xử lý; dùng operation status. |
| “200 của GET operation nghĩa công việc SUCCEEDED.” | Nhầm transport success với business outcome. | Đọc `processingStatus`. |
| “Eventual = chắc chắn trong 2 giây.” | Sleep cố định rồi thất bại khi lag tăng. | Chỉ có thời hạn nếu SLO/SLA/hard bound được định nghĩa rõ. |
| “GET sau POST 404 nghĩa POST rollback.” | Retry tạo hai bản ghi. | Xem read path, quyền, cache và nguồn trạng thái có thẩm quyền. |
| “Read-your-writes áp cho mọi user.” | Consumer khác tưởng thấy ngay. | RYW thường theo session/ngữ cảnh đã công bố. |
| “RYW đồng nghĩa linearizability toàn hệ thống.” | Hứa quá mức trên cross-service/search. | RYW là session guarantee có phạm vi; strong consistency cần định nghĩa riêng. |
| “Đọc primary chắc chắn là strong ở mọi lỗi failover.” | Trả stale do route/leader cũ. | Kiểm cơ chế storage/routing thực tế. |
| “Đã có replica read quorum thì luôn linearizable.” | Bỏ qua điều kiện đồng thời/failover. | Dựa vào guarantee DB cụ thể, không chỉ R+W>N. |
| “Đã dùng transactional outbox thì search thấy ngay.” | Bỏ qua queue/consumer/index lag. | Outbox hỗ trợ durability publish, projection vẫn eventual. |
| “Event đến sau là mới hơn.” | Event cũ ghi đè version mới. | Dùng resource version/ordering theo nguồn. |
| “Tombstone không cần version.” | Event cũ hồi sinh bản ghi đã xóa. | Versioned deletion/compaction policy. |
| “Cursor làm cho một collection eventual thành snapshot.” | Bỏ sót bản ghi chưa index trước cursor. | Snapshot/export hoặc change feed nếu cần kiểm kê đầy đủ. |
| “ETag giải quyết mọi loại consistency.” | Không tránh index lag hoặc duplicate POST. | ETag cho conditional representation; phối hợp RYW/idempotency. |
| “Timeout POST thì an toàn tạo key mới để retry.” | Tác dụng phụ trùng. | Giữ idempotency key cho cùng ý định và đối soát. |
| “RYW luôn trả đúng nội dung tôi vừa ghi.” | Không hiểu concurrent writes. | Có thể thấy phiên bản mới hơn; xử lý conflict riêng. |
| “Một phiên bản 7 so được mọi resource/region.” | Min-version token dùng sai phạm vi. | Định nghĩa scope và comparator của version. |
| “Cache chỉ làm nhanh, không ảnh hưởng correctness.” | Cache 404/old value phá read guarantee. | Invalidation, versioning, tenant-safe cache key. |
| “Permission cache cũ có thể dùng cho tới khi đồng bộ.” | Quyền bị thu hồi vẫn được cấp trái policy. | Quyền nhạy cảm cần mốc thu hồi/fail-closed phù hợp. |
| “p95 của event đã hoàn tất phản ánh mọi lag.” | Bỏ qua event kẹt vô hạn. | Theo dõi backlog, oldest age và lỗi hội tụ. |
| “Không tìm thấy trace nghĩa chưa commit.” | Kết luận sai khi log bị mất/sampling. | Kiểm nguồn dữ liệu nghiệp vụ và operation ID. |

## 29. Checklist trước khi công bố consistency contract

- [ ] Đã nêu **cột mốc ghi thành công** cho mỗi POST/PUT/PATCH: accepted, committed hay business completed.
- [ ] Dùng `200`, `201` và `202` phù hợp và **không suy ra mức nhất quán từ status**.
- [ ] Mỗi endpoint đọc nêu rõ **phạm vi consistency**: resource, list, search, region, tenant, session.
- [ ] Thuật ngữ strong/linearizable/read-your-writes/eventual được định nghĩa đủ cụ thể.
- [ ] Nếu hứa RYW, có cơ chế đáp ứng sau write success và xử lý khi replica chưa đủ mới.
- [ ] Có quy tắc cho **monotonic reads** nếu client đổi replica/region trong cùng phiên.
- [ ] Phân biệt dữ liệu mới hơn do concurrent update với stale read của replica.
- [ ] Khi dùng version/token, có phạm vi so sánh, expiry, integrity và authorization rõ.
- [ ] Không để min-version read trả `200` với dữ liệu cũ hơn cam kết.
- [ ] Có đường đọc trạng thái operation cho `202` và ý nghĩa các trạng thái cuối.
- [ ] Client có hướng dẫn không coi search/list eventual trống là write thất bại.
- [ ] Client có deadline, backoff, jitter, Retry-After và xử lý trạng thái chưa rõ khi polling.
- [ ] Retry POST có idempotency key/cách đối soát; timeout không bị hiểu chắc chắn rollback.
- [ ] Có optimistic concurrency/version/ETag khi thao tác ghi có thể tranh chấp.
- [ ] Outbox/CDC và consumer kiểm duplicate, out-of-order, tombstone/replay theo quy tắc nguồn.
- [ ] Đường list, filter, count, search, cursor và export được mô tả độ mới/độ hoàn chỉnh.
- [ ] Đối với báo cáo kiểm kê tại mốc, đã cân nhắc snapshot/export thay vì giả định live cursor đầy đủ.
- [ ] Cache/CDN có TTL, invalidation, ETag và phạm vi tenant phù hợp consistency contract.
- [ ] Permission/tenant authorization không bị nới lỏng vì dữ liệu eventual hoặc policy cache cũ.
- [ ] Cross-region/failover có chính sách rõ khi không thể đáp ứng strong read.
- [ ] Có metric commit-to-visible, replica/index lag, backlog và oldest pending age, không bỏ qua event chưa hoàn tất.
- [ ] Có cảnh báo khi pipeline không hội tụ, thay vì chờ vô thời hạn vì “eventual”.
- [ ] OpenAPI và tài liệu giải thích các header/field tùy biến, không tự nhận chúng là chuẩn.
- [ ] Error contract phân biệt invalid token, missing permission, lag tạm thời, concurrency conflict và business failure.
- [ ] Có Given–When–Then phủ GET ngay sau ghi, index lag, retry, concurrent writes, cache, quyền, failover và event reorder.
- [ ] Thay đổi read path, cache, default consistency, token format hoặc SLO được đánh giá như thay đổi hợp đồng tích hợp.

**Ghi nhớ:** **nhất quán tức thời** mô tả mức độ các phép đọc/ghi được quan sát theo trật tự đã cam kết; **nhất quán cuối cùng** chấp nhận chênh lệch tạm thời giữa các bản sao trước khi hội tụ; **read-your-writes** tập trung vào điều người vừa ghi được phép nhìn thấy ở các lần đọc sau. Một response ghi thành công **không tự đảm bảo search index, cache, báo cáo và hệ thống khác đã cập nhật**. Hợp đồng API đáng tin cậy phải công bố **mốc hoàn tất, phạm vi đọc, đường khôi phục khi chưa nhìn thấy ghi, giới hạn retry và quyền truy cập**, để các hệ thống tích hợp vừa đúng dữ liệu vừa an toàn trước cạnh tranh và lỗi mạng.
