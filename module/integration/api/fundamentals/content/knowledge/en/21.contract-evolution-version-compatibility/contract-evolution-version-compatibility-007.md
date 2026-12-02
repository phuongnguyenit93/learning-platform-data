# Phân biệt phiên bản hợp đồng, phiên bản triển khai và phiên bản dữ liệu

Một ứng dụng gọi **GET /v1/orders/ord_901**. Server trả response đúng định dạng API v1, dù code đang chạy là bản phát hành **2026.11.27.3**, database đã trải qua **migration 42** và chính bản ghi đơn hàng mang **version = 17**. Bốn con số này cùng xuất hiện mà **không mâu thuẫn**: chúng trả lời những câu hỏi khác nhau.

Nhầm lẫn giữa phiên bản hợp đồng API, phiên bản triển khai và phiên bản dữ liệu dẫn đến những quyết định nguy hiểm. Một nhóm có thể nâng build nhưng vô tình đổi response làm hỏng client; một nhóm khác tăng URL từ **/v1** lên **/v2** chỉ vì database đổi cột; hoặc rollback chương trình về build cũ sau migration nhưng build ấy không còn hiểu dữ liệu mới.

Trong chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích**, thuộc module **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**. Bài này giúp phân tách các trục phiên bản, nhận diện sự thay đổi nào tác động tới client, thiết kế triển khai an toàn và bảo vệ tính tương thích khi API, mã nguồn và dữ liệu phát triển theo những nhịp khác nhau.

## 1. Ba câu hỏi, ba loại phiên bản

| Loại phiên bản | Câu hỏi chính | Ví dụ | Ai cần quan tâm? |
| --- | --- | --- | --- |
| **Phiên bản hợp đồng (contract/API version)** | Caller và provider đang cam kết giao tiếp theo **hình dạng, ngữ nghĩa và hành vi** nào? | **/v1/orders**, **/v2/orders**, một media type có phiên bản | Client tích hợp, nhóm API, đội kiểm thử hợp đồng |
| **Phiên bản triển khai (implementation/deployment version)** | **Bản code hoặc cấu hình nào** thực sự xử lý request tại một môi trường/instance? | **release-2026.11.27.3**, image digest, Git commit | Nhóm phát triển, DevOps, SRE, hỗ trợ sự cố |
| **Phiên bản dữ liệu (data version)** | **Mô hình lưu trữ, định dạng thông điệp hoặc trạng thái dữ liệu** đang ở thế hệ nào? | **DB schema migration 42**, event schema v3, order revision 17 | Database, service, event consumer, cơ chế đồng thời và migration |

Khái niệm **phiên bản dữ liệu** có thể chỉ nhiều thứ khác nhau: phiên bản **cấu trúc dữ liệu** (*schema version*), phiên bản **định dạng event/file*, phiên bản **một bản ghi** (*revision/version token*) hoặc **snapshot** tại một mốc thời gian. Không nên gộp tất cả thành một trường có tên mơ hồ **version** rồi dùng nó để quyết định tương thích API.

### 1.1. Ví dụ thực tế có đủ ba trục

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response giả định:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_901-r17"
Cache-Control: private, no-cache

{
  "id": "ord_901",
  "status": "confirmed",
  "total_amount": 500000,
  "currency": "VND"
}
~~~

Ở hậu trường:

~~~text
API contract:       Order API v1
Running build:      checkout-service release-2026.11.27.3
Database schema:    migration 42
Order row revision: 17
Event payload:      order.confirmed schema v2
~~~

**/v1** cho biết caller đang dùng hợp đồng API v1 theo thiết kế hệ thống ví dụ. **release-2026.11.27.3** cho biết build đang triển khai. **migration 42** liên quan cấu trúc database. **revision 17** đại diện một trạng thái của đơn hàng để kiểm soát đồng thời, còn **event schema v2** là hợp đồng dữ liệu trên kênh sự kiện. Chúng **không bắt buộc có cùng số hoặc cùng lịch tăng**.

Trong response, **ETag** là một HTTP validator của representation được chọn, do server quản lý. Chuỗi **"order-ord_901-r17"** chỉ là một cách server minh họa việc tạo ETag; **ETag không bắt buộc phải bằng database row version** và không được suy ra bằng cách client tự ghép tên. Nếu server thay đổi representation giữa v1/v2, encoding hoặc các yếu tố khác, quy tắc validator cũng phải đúng theo HTTP semantics.

### 1.2. Sơ đồ quan hệ

~~~mermaid
flowchart LR
    C1[Client cũ: API v1] --> G[API gateway hoặc router]
    C2[Client mới: API v2] --> G
    G --> A[Order Service: build R38]
    A --> D[(Database schema 42)]
    D --> R[Order revision 17]
    A --> E[Event schema v2]
    E --> W[Consumer build R19]
~~~

Một build có thể phục vụ **nhiều phiên bản API**, một database schema có thể phục vụ **nhiều build trong rolling deployment**, và một sự kiện phiên bản v2 có thể được đọc bởi một consumer có phiên bản phần mềm hoàn toàn khác. Bởi vậy, mô hình quan hệ hữu ích hơn là:

~~~text
Contract version --được hỗ trợ bởi--> Running implementation
Running implementation --tương thích với--> Data schemas/formats
Data revision --biểu diễn--> Trạng thái của một tài nguyên cụ thể
~~~

Đây là các **quan hệ tương thích**, không phải một phép ánh xạ một-một.

## 2. Phiên bản hợp đồng: những gì phía gọi được phép kỳ vọng

**API contract** là tập cam kết mà caller có thể dựa vào. Ngoài URL và tên field, nó còn bao gồm:

- Method, URI, query/path/header parameter và kiểu dữ liệu.
- Request/response media type, trường bắt buộc/tùy chọn, enum, ý nghĩa của null và trường vắng mặt.
- Ngữ nghĩa nghiệp vụ: đơn hàng “confirmed” có nghĩa gì; khi nào được hủy; tổng tiền được tính thế nào.
- Mã HTTP, cấu trúc lỗi, idempotency, điều kiện đồng thời và pagination.
- Xác thực, phân quyền, phạm vi tenant và những thay đổi có thể ảnh hưởng khả năng gọi.
- Các cam kết quan sát được về thứ tự, độ mới, giới hạn, timeout và webhook khi được đưa vào hợp đồng.

Đổi một nhãn URL trong khi những cam kết này giữ nguyên **không tự tạo nhu cầu version mới**. Ngược lại, đổi điều kiện mà client phụ thuộc vào **có thể là breaking change dù URL và JSON schema nhìn không đổi**.

### 2.1. Ví dụ thay đổi không nhất thiết cần /v2

API v1 ban đầu:

~~~json
{
  "id": "ord_901",
  "status": "pending"
}
~~~

Về sau server có thể bổ sung một trường tùy chọn:

~~~json
{
  "id": "ord_901",
  "status": "pending",
  "estimated_delivery_at": "2026-12-01T10:00:00Z"
}
~~~

Việc thêm trường response **có thể tương thích ngược** nếu hợp đồng v1 công bố client phải bỏ qua những trường response chưa biết, nghĩa của các trường cũ không đổi và các client thực tế không phụ thuộc vào schema đóng. Nhưng nếu client dùng parser từ chối *additional properties*, thay đổi này có thể gây lỗi. Vì thế “thêm field luôn an toàn” là một quy tắc quá đơn giản: phải xét **hợp đồng được công bố và hành vi client hiện hữu**.

### 2.2. Những thay đổi thường được xem là phá vỡ hợp đồng

| Thay đổi | Rủi ro với caller đang dùng hợp đồng cũ |
| --- | --- |
| Xóa hoặc đổi tên trường đã công bố | Client không parse được hoặc thiếu dữ liệu bắt buộc |
| Chuyển một response field từ string sang number | Decoder, code hoặc giao diện có thể hỏng |
| Biến request field trước đây tùy chọn thành bắt buộc | Request cũ bị từ chối |
| Thay ngữ nghĩa của một giá trị đã tồn tại | Client xử lý sai nghiệp vụ dù parse thành công |
| Thu hẹp điều kiện hợp lệ mà client cũ đang dùng | Thao tác trước đây được phép nay lỗi |
| Đổi status/error contract hoặc semantics retry | Logic phục hồi phía gọi có thể không còn đúng |
| Đổi quy tắc cursor/sort/consistency đã cam kết | Đồng bộ phân trang có thể bỏ sót hoặc lặp dữ liệu |
| Thay scope/quyền theo cách làm client mất khả năng truy cập | Tích hợp có thể bị gián đoạn; cần kế hoạch chuyển đổi |
| Thay format/ý nghĩa event hoặc webhook không tương thích | Consumer có thể bỏ sự kiện hoặc cập nhật sai |
| Tạo thêm enum value trong hợp đồng có tập giá trị đóng | Client có thể không xử lý được trạng thái mới |

Một thay đổi có thể **không phá schema** nhưng **phá semantics**. Ví dụ API giữ trường **price** kiểu number nhưng đổi từ “đơn vị VND” sang “đơn vị nghìn VND” mà không đổi trường/đơn vị công bố. Client vẫn parse được nhưng có thể thanh toán sai. Đây là dạng thay đổi nghiêm trọng.

### 2.3. SemVer có thể dùng, nhưng không có quy tắc HTTP bắt buộc

Một nhóm có thể quản lý tài liệu hoặc package API bằng **MAJOR.MINOR.PATCH** và dùng tăng major khi phá tương thích, tăng minor khi thêm tính năng tương thích, tăng patch khi sửa lỗi không đổi contract. Tuy nhiên:

- **SemVer không phải quy tắc tự động của mọi API HTTP**.
- URL **/v1** không nhất thiết đổi ở mỗi lần tăng minor/patch nội bộ.
- Client cần biết **chính xác contract và compatibility policy**, không chỉ thấy con số tăng.
- Sửa một bug ở server có thể **thay đổi hành vi đang được client phụ thuộc**, nên vẫn cần đánh giá mức độ ảnh hưởng.

API cũng có thể version bằng đường dẫn, query/header hoặc media type. Lựa chọn này là quyết định giao thức và quản trị, không đồng nghĩa phiên bản build hay database.

## 3. Phiên bản triển khai: bản chương trình đang chạy

**Implementation/deployment version** xác định artifact hoặc tổ hợp code/config cụ thể đang phục vụ request: Git SHA, container digest, build number, release tag hoặc một deployment ID. Nó phục vụ **debug, rollout, audit, quan sát sự cố, rollback và kiểm soát tương thích nội bộ**.

Ví dụ các release kế tiếp:

| Release đang chạy | API contract đang hỗ trợ | Thay đổi nội bộ |
| --- | --- | --- |
| R35 | v1 | Cơ chế xử lý đơn hàng trước tối ưu |
| R36 | v1 | Thêm index DB, giảm p95 latency, không đổi response |
| R37 | v1 | Sửa retry cho Payment Service và thêm telemetry |
| R38 | v1 và v2 | Thêm adapter v2 trong khi vẫn giữ v1 |
| R39 | v1 và v2 | Đổi cache implementation, giữ contract |

**Không nên tăng API /v1 thành /v2 chỉ vì phát hành R36, R37 hoặc R39** nếu hành vi đã cam kết vẫn tương thích. Ngược lại, một release có thể triển khai một hợp đồng v2 mới, nhưng không vì thế toàn bộ client cũ bắt buộc phải nâng ngay.

### 3.1. Nhiều phiên bản build có thể chạy cùng lúc

Trong rolling deployment hoặc canary release:

~~~text
Region A: R37 (phục vụ API v1)
Region B: R38 (phục vụ API v1 và v2)
Canary 5%: R39 (phục vụ API v1 và v2)
~~~

Cùng một request **/v1/orders/ord_901** có thể được xử lý bởi R37 hoặc R38 tùy routing. Nếu một build trả trường sai hoặc xử lý enum khác nhau, client có thể gặp lỗi **không ổn định theo từng request**. Vì vậy điều kiện quan trọng là:

> Tất cả build đang nhận traffic cho **cùng một contract version** phải đáp ứng những cam kết của version đó, trừ những khác biệt được công bố và kiểm soát rõ ràng.

Không dựa vào việc canary chỉ 5% để cho phép response v1 phá tương thích ở 5% request. Canary giảm phạm vi ảnh hưởng, **không biến breaking change thành tương thích**.

### 3.2. Build version không nhất thiết xuất hiện trong API response

Một hệ thống có thể cung cấp **request_id**, vùng xử lý hoặc release metadata cho vận hành, nhưng không bắt buộc và đôi khi không nên trả build fingerprint chi tiết cho client ngoài. Phía cung cấp có thể gắn deployment ID trong telemetry nội bộ để tra lỗi, trong khi phía gọi chỉ cần biết API contract.

Nếu có endpoint chẩn đoán phiên bản triển khai, cần tránh tiết lộ thông tin có thể hỗ trợ dò tìm lỗ hổng và kiểm soát quyền phù hợp. **Build number không phải giao diện negotiation cho caller**: client không nên quyết định JSON parser dựa trên việc hôm nay request tình cờ tới pod R38 hay R39.

### 3.3. Feature flag và configuration cũng là trạng thái triển khai

Hai instance dùng cùng container image có thể hành xử khác nếu cờ tính năng hoặc cấu hình khác. Trong hệ thống sản xuất, “release version” để tái hiện sự cố có thể cần:

~~~text
artifact digest + config revision + feature flag snapshot
~~~

Không có nghĩa phải lộ mọi chi tiết này ra API. Điều quan trọng là **theo dõi đủ dữ kiện để giải thích sự khác biệt**, và không bật cờ gây thay đổi hợp đồng v1 cho một nhóm client nếu client ấy chưa được thông báo và chuẩn bị.

## 4. Phiên bản dữ liệu: cần hỏi “dữ liệu nào?”

**Data version** không phải một khái niệm duy nhất. Ít nhất bốn loại cần phân biệt, vì mỗi loại giải quyết một vấn đề riêng:

| Khái niệm | Ví dụ | Mục đích | Không đại diện cho |
| --- | --- | --- | --- |
| **Database schema version** | migration 42 | Theo dõi cấu trúc bảng, index, constraint và trạng thái migration | Phiên bản API contract dành cho client |
| **Record/entity revision** | order.version = 17 | Xác định thế hệ trạng thái của một bản ghi, thường dùng kiểm soát đồng thời | Phiên bản schema hoặc phiên bản build |
| **Data format/schema version** | stored document schema v3, event schema v2 | Giải mã và chuyển đổi payload/file/message | Số lần bản ghi đã thay đổi |
| **Snapshot/checkpoint version** | snapshot ID, sequence 10880, as_of timestamp | Xác định mốc quan sát dữ liệu hoặc vị trí đồng bộ | Phiên bản URL hay code thực thi |

Một bảng có thể ở schema migration 42, nhưng các hàng bên trong có revision lần lượt 3, 17 và 240. Những hàng đó không cần cùng revision. Đồng thời một cột JSON có thể chứa các document schema v2 và v3 trong giai đoạn migration. Vì thế câu “data version đang là 3” là chưa đủ rõ khi thiếu tên hệ thống, tập dữ liệu và mục đích.

### 4.1. Database schema version: thế hệ của cấu trúc lưu trữ

Ví dụ database ban đầu:

~~~sql
CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    total_amount BIGINT NOT NULL
);
~~~

Một migration về sau bổ sung currency:

~~~sql
ALTER TABLE orders
ADD COLUMN currency CHAR(3);
~~~

Giả sử hệ thống ghi nhận thay đổi này là **migration 42**. Đây là phiên bản schema **nội bộ**. Nó giúp đội triển khai biết database nào đã nhận migration, cần chạy bước tiếp theo nào và rollback có an toàn không.

**Không cần đổi /v1 thành /v2 chỉ vì thêm cột currency.** Nếu API v1 từ trước đã trả **total_amount** theo một đơn vị VND cố định, service mới có thể đọc cột currency và vẫn tạo response v1 đúng như cam kết. Với API v2, service có thể công bố thêm currency theo schema v2. Đây là **hai view hợp đồng khác nhau trên cùng dữ liệu lưu trữ**.

Ngược lại, nếu migration đổi cách lưu giá từ **đồng** sang **xu** hoặc sang nhiều loại tiền tệ, service phải chuyển đổi dữ liệu và giữ đúng ngữ nghĩa của các phiên bản API. Việc đổi storage representation không cho phép âm thầm đổi ý nghĩa của **total_amount** mà client v1 đang dùng.

### 4.2. Record revision: trạng thái của một tài nguyên cụ thể

Giả sử order.version = 17, nghĩa là bản ghi hiện tại có revision 17 theo quy tắc của hệ thống. Hai client đồng thời đọc nó rồi cùng gửi PATCH. Nếu không có kiểm soát, thay đổi của một client có thể ghi đè thay đổi của client kia.

Ví dụ API có **ETag** cho cùng tài nguyên:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_901-r17"

{
  "id": "ord_901",
  "status": "draft",
  "shipping_note": "Giao giờ hành chính"
}
~~~

Client gửi yêu cầu có điều kiện:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
If-Match: "order-ord_901-r17"
Content-Type: application/merge-patch+json

{
  "shipping_note": "Giao sau 17 giờ"
}
~~~

Server kiểm tra **If-Match** đối với **representation hiện tại của target resource** theo HTTP precondition, rồi áp dụng kiểm tra quyền, điều kiện nghiệp vụ và cập nhật có kiểm soát. Nếu validator không còn khớp thì **412 Precondition Failed** phù hợp. Với các xung đột trạng thái ứng dụng không biểu diễn bằng HTTP precondition, **409 Conflict** có thể phù hợp theo hợp đồng.

Lưu ý: **If-Match dùng phép so sánh strong ETag theo HTTP semantics**. Không dùng weak ETag làm bằng chứng thay thế tương đương cho một điều kiện ghi yêu cầu strong comparison. ETag phải do server phát hành cho representation; nếu dùng database revision làm đầu vào tạo ETag, server vẫn phải đảm bảo giá trị validator phản ánh đúng những thay đổi có ý nghĩa của representation đang được so khớp.

### 4.3. Data schema version: định dạng payload đang lưu hoặc trao đổi

Giả sử dịch vụ lưu một JSON document trong database:

~~~json
{
  "schema_version": 2,
  "order_id": "ord_901",
  "amount_minor_units": 500000,
  "currency": "VND"
}
~~~

Phiên bản mới có thể đổi cấu trúc nội bộ:

~~~json
{
  "schema_version": 3,
  "order_id": "ord_901",
  "money": {
    "amount_minor_units": 500000,
    "currency": "VND"
  }
}
~~~

Nếu cả v2 và v3 tồn tại trong cùng kho dữ liệu trong quá trình chuyển đổi, service cần **đọc theo schema_version**, chuẩn hóa về domain model rồi mới trả response API theo **contract version mà caller chọn**. Không được tự gửi nguyên document nội bộ v3 cho client API v1 nếu v1 không công bố định dạng đó.

### 4.4. Event schema version có thể đồng thời là một hợp đồng khác

Một event được phát qua broker có thể trông như:

~~~json
{
  "event_id": "evt_901",
  "event_type": "order.confirmed",
  "schema_version": 2,
  "occurred_at": "2026-11-27T08:02:00Z",
  "data": {
    "order_id": "ord_901",
    "total": {
      "amount": 500000,
      "currency": "VND"
    }
  }
}
~~~

**Sắc thái quan trọng:** Event schema version là **phiên bản định dạng dữ liệu** của thông điệp, nhưng khi consumer phụ thuộc vào nó, đó cũng là **phiên bản hợp đồng của giao diện sự kiện**. Nó không đồng nghĩa với **HTTP Order API v2**, dù cả hai có thể cùng dùng số 2. Cần đánh giá tương thích và phát hành contract cho **từng kênh giao tiếp**: HTTP, webhook, message broker, file export.

Khi hệ thống lưu event lâu dài (event store), phiên bản định dạng còn ảnh hưởng **khả năng đọc lại lịch sử**. Một consumer mới chỉ hiểu schema v3 có thể thất bại khi replay event v1/v2; cần adapter/upcaster hoặc cơ chế hỗ trợ tương thích với dữ liệu cũ.

### 4.5. Snapshot version và thời điểm dữ liệu

Một response danh sách có thể bao gồm:

~~~json
{
  "data": [
    {"id": "ord_901", "status": "confirmed"}
  ],
  "meta": {
    "snapshot_id": "snap_10880",
    "as_of": "2026-11-27T08:05:00Z",
    "next_cursor": "opaque-cursor"
  }
}
~~~

Ở đây **snapshot_id** hoặc **as_of** mô tả một mốc quan sát dữ liệu. Chúng có thể hữu ích để giữ tính ổn định phân trang hoặc đánh giá độ mới của reporting/search index. **Chúng không cho biết build đang chạy** và cũng không tự thể hiện **HTTP contract v1/v2**. Nếu cursor mã hóa snapshot, client vẫn nên coi cursor là opaque và dùng theo thời hạn/điều kiện hợp đồng.

## 5. Một release, nhiều contract và nhiều data schema là bình thường

Hãy xét một ma trận triển khai minh họa:

| Thời điểm | Running build | HTTP contracts | DB schema | Dữ liệu có thể tồn tại |
| --- | --- | --- | --- | --- |
| T0 | R35 | v1 | S40 | Hàng theo cấu trúc S40 |
| T1 | R36 | v1 | S41 | Dữ liệu cũ và cột mới còn null |
| T2 | R37 | v1 | S42 | Một phần dữ liệu đã backfill, một phần chưa |
| T3 | R38 | v1, v2 | S42 | Cùng DB phục vụ hai representation API |
| T4 | R39 và R38 cùng chạy | v1, v2 | S42 | Nhiều revision của order, có event schema v1/v2 tùy hợp đồng |
| T5 | R40 | v2; v1 còn qua adapter nếu cam kết | S43 | Dữ liệu chuẩn hóa theo schema mới |

**S40–S43 là nhãn schema giả định**, R35–R40 là tên release giả định, không phải quy ước bắt buộc. Bảng mô tả **những trạng thái có thể chấp nhận nếu kiểm thử tương thích**, không đảm bảo cứ chạy migration hay release theo số tăng là an toàn.

### 5.1. Compatibility matrix giữa build và database

Một nhóm triển khai nên duy trì bảng như:

| Build | S40 | S41 | S42 | S43 |
| --- | --- | --- | --- | --- |
| R35 | Supported | Cần kiểm thử | Unsupported | Unsupported |
| R36 | Supported | Supported | Supported nếu còn cột cũ | Unsupported |
| R38 | Unsupported | Supported | Supported | Cần kiểm thử |
| R40 | Unsupported | Unsupported | Supported | Supported |

Các ô chỉ minh họa **vì sao cần một bảng tương thích**; không khẳng định các build cụ thể trên tồn tại. Nên thể hiện rõ:

- Build nào **đọc được** dữ liệu/schema nào.
- Build nào **ghi ra định dạng** mà build khác có thể đọc.
- Có yêu cầu **feature flag** hoặc **backfill** trước khi bật tính năng hay không.
- Được phép **rollback** về build nào sau mỗi migration.
- Trong rolling deployment, các build cũ/mới có **cùng lúc dùng database** được không.

**Tương thích đọc chưa đủ:** R35 có thể parse cột mới nhưng vẫn ghi lại record theo định dạng cũ làm mất trường mà R38 cần. Phải kiểm tra **khả năng đọc và ghi dưới cấu hình trộn phiên bản**.

### 5.2. Không có ánh xạ “API v2 = DB v2 = build v2”

Việc đặt ba trục cùng số có vẻ đơn giản nhưng dẫn đến phụ thuộc sai:

~~~text
API v1 -> Build R35, R36, R37, R38...
API v2 -> Build R38, R39, R40...
DB S42 -> phục vụ Build R37, R38, R39, R40 nếu tương thích
Order revision 17 -> chỉ một trạng thái của ord_901
~~~

Một client sử dụng API v1 không cần biết database đang S42. Khi đổi database mà API v1 vẫn đúng, không cần buộc client nâng. Khi triển khai bản vá bảo mật mới, không cần thay đồng loạt API path. Và khi một order revision tăng từ 17 lên 18, **API contract và build có thể hoàn toàn không đổi**.

## 6. Tách DTO/API contract khỏi domain model và entity lưu trữ

Một lỗi kiến trúc phổ biến là dùng **cùng một object class** để làm database entity, JSON response và request cập nhật. Khi thêm cột mới, object được serialize trực tiếp và trường mới xuất hiện ngoài API mà chưa được duyệt. Khi đổi field trong database, client đang chạy bỗng không parse được response.

Một thiết kế tách lớp:

~~~mermaid
flowchart LR
    Q[HTTP client: v1 hoặc v2] --> C[Contract adapter: request/response DTO]
    C --> V[Validation và authorization]
    V --> M[Domain model và business rules]
    M --> P[Persistence adapter]
    P --> D[(DB schema hiện hành)]
    M --> O[Event adapter / outbox]
    O --> E[Event schema version riêng]
~~~

Một thay đổi ở **persistence adapter** không mặc nhiên đổi **response DTO**. Một thay đổi ở **contract adapter v2** không buộc **domain model** phải giữ các tên field của v2, và cũng không buộc xóa v1.

### 6.1. Ví dụ TypeScript: hai hợp đồng, cùng model

Giả sử model nội bộ dùng đơn vị tiền rõ ràng:

~~~typescript
type Money = {
  amountMinorUnits: number;
  currency: "VND" | "USD";
};

type Order = {
  id: string;
  status: "pending" | "confirmed" | "cancelled";
  total: Money;
  revision: number;
};

// Hợp đồng v1 đã công bố total_amount là số đồng VND.
type OrderV1 = {
  id: string;
  status: string;
  total_amount: number;
};

// Hợp đồng v2 thể hiện tiền tệ tường minh.
type OrderV2 = {
  id: string;
  status: string;
  total: {
    amount_minor_units: number;
    currency: string;
  };
};

function toOrderV1(order: Order): OrderV1 {
  if (order.total.currency !== "VND") {
    // Contract v1 không biểu diễn được tiền tệ ngoài VND.
    // Không tự ý trả số USD như giá trị VND.
    throw new Error("ORDER_NOT_REPRESENTABLE_IN_V1");
  }
  return {
    id: order.id,
    status: order.status,
    total_amount: order.total.amountMinorUnits
  };
}

function toOrderV2(order: Order): OrderV2 {
  return {
    id: order.id,
    status: order.status,
    total: {
      amount_minor_units: order.total.amountMinorUnits,
      currency: order.total.currency
    }
  };
}
~~~

Ví dụ giả định **total_amount của v1 luôn là VND ở đơn vị nhỏ nhất phù hợp hợp đồng**, và với VND theo quy tắc biểu diễn ví dụ đó chính là số đồng. Đây không phải bộ chuyển đổi tiền tệ; **không được ép một đơn USD thành VND chỉ bằng đổi tên field**.

Điều cần rút ra:

1. **Một Order domain model** có thể tạo ra **hai response contract khác nhau**.
2. **Không nên serialize trực tiếp database entity** nếu nó có field server-owned hoặc khác với contract.
3. Khi v2 có chức năng mà v1 không thể biểu diễn, server cần **quyết định chính sách rõ**: giữ giới hạn nghiệp vụ cho client v1, từ chối trường hợp không biểu diễn được, hoặc cung cấp đường chuyển đổi có kiểm soát.
4. Chỉ tạo adapter ở response chưa đủ: các **request validator, error contract, webhook và side effect** khác nhau cũng phải được đánh giá.

### 6.2. Tránh biến API v1 thành v2 trá hình

Không nên cập nhật một endpoint **/v1/orders** âm thầm trả:

~~~json
{
  "id": "ord_901",
  "status": "confirmed",
  "total": {
    "amount_minor_units": 500000,
    "currency": "VND"
  }
}
~~~

nếu v1 đã công bố trường **total_amount** và client yêu cầu nó. Response v2 có thể phù hợp ở **/v2/orders**, nhưng đổi hợp đồng v1 như vậy khiến những client chưa được nâng phiên bản bị hỏng.

Để hỗ trợ đồng tồn tại, có thể giữ hai router/controller/serializer v1/v2 và sử dụng chung một domain service, hoặc một cơ chế lựa chọn representation đã được công bố. Điều quan trọng không phải số lượng class mà là **bảo tồn đúng cam kết của mỗi version trong toàn bộ quá trình triển khai**.

## 7. Khi nào cần tạo hợp đồng API mới?

Một quyết định thực tế là chia thay đổi thành ít nhất ba nhóm:

| Loại thay đổi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Chỉ nội bộ** | Tối ưu query, đổi framework, thêm index, refactor service | Giữ contract nếu hành vi quan sát được tương thích; tăng build/deployment version |
| **Tương thích ở giao diện** | Bổ sung response field tùy chọn trong schema mở, thêm endpoint mới | Có thể giữ v1 nếu policy và client thật sự cho phép; test và công bố |
| **Phá tương thích** | Xóa field bắt buộc, đổi kiểu/đơn vị, đổi semantics, thu hẹp input không tương thích | Có thể cần contract version mới, migration/adapter hoặc lộ trình deprecation |

Không thể quyết định breaking chỉ bằng việc so sánh OpenAPI JSON. Một contract diff thường phát hiện **field/type/required/status**, nhưng khó tự biết **nghĩa của enum, đơn vị tiền, quy tắc retry, độ mới dữ liệu hoặc quyền truy cập** đã đổi hay chưa.

### 7.1. Thêm trường response: điều kiện tương thích

Bổ sung trường có thể giữ v1 nếu:

- Field cũ, kiểu, điều kiện required và ý nghĩa không đổi.
- Client được yêu cầu **bỏ qua field response chưa biết**, và có bằng chứng phần lớn caller làm đúng.
- Không vô tình lộ dữ liệu riêng tư hoặc server-owned.
- Không làm tăng payload vượt giới hạn mà client đã được cam kết.
- Không làm thay đổi ETag/cache key/serialization theo cách phá contract đã công bố.

**Không tự thêm một field nhạy cảm chỉ vì “schema additive”.** Mỗi trường mới còn cần kiểm tra phân quyền và privacy.

### 7.2. Thêm enum value: an toàn khi tập giá trị được thiết kế mở

Giả sử status từ:

~~~text
pending | confirmed | cancelled
~~~

thành:

~~~text
pending | awaiting_manual_review | confirmed | cancelled
~~~

Client cũ có thể không biết **awaiting_manual_review**. Nếu client parse enum thành tập đóng và throw exception, API mới sẽ phá tích hợp. Nếu contract từ đầu cho phép giá trị mở rộng, client có fallback an toàn cho unknown status, việc thêm trạng thái có thể tương thích hơn.

Tuy nhiên **fallback không nên diễn giải unknown thành confirmed hoặc paid**. Với trạng thái liên quan tiền và quyền, phản ứng an toàn thường là **chưa xác định/chờ xác minh**, không tự quyết định hoàn tất.

### 7.3. Thêm yêu cầu bảo mật không đơn giản là “không breaking”

Ví dụ bổ sung bắt buộc **If-Match** cho PATCH, yêu cầu scope mới hoặc tắt thuật toán ký cũ có thể bảo vệ hệ thống tốt hơn, nhưng caller cũ có thể bị lỗi. Cần cân bằng **yêu cầu an ninh** với **lộ trình chuyển đổi và truyền thông**.

Đối với lỗ hổng nghiêm trọng, nhà cung cấp có thể phải hành động khẩn cấp dù gây không tương thích; khi đó cần thông báo phạm vi ảnh hưởng, đường phục hồi và ngoại lệ hợp đồng phù hợp. Khả năng tương thích **không phải lý do giữ vô hạn một hành vi thiếu an toàn**.

## 8. Expand–migrate–contract: nâng schema mà không cắt đứt client

Để đổi database schema trong hệ thống có nhiều instance và client, một kỹ thuật thường dùng là **expand–migrate–contract**. Ý tưởng là thay đổi lưu trữ theo những bước trung gian có thể chạy song song với code cũ và mới.

Giả sử bảng orders trước đây có:

~~~sql
-- Cột được code cũ sử dụng.
total_amount BIGINT NOT NULL
~~~

Muốn chuyển sang cặp **amount_minor_units** và **currency** để hỗ trợ đa tiền tệ.

### Giai đoạn A — Expand: mở rộng mà chưa xóa đường cũ

Thêm cột mới theo cách tương thích với build hiện có:

~~~sql
ALTER TABLE orders
ADD COLUMN amount_minor_units BIGINT;

ALTER TABLE orders
ADD COLUMN currency CHAR(3);
~~~

Tại thời điểm này, không tự buộc cột mới NOT NULL khi dữ liệu cũ chưa được backfill hoặc code cũ chưa biết ghi. Code cũ tiếp tục ghi **total_amount**; code mới phải tạm hiểu được hàng chưa có cột mới.

**Database migration là một bước triển khai riêng**, cần xét khóa bảng, chi phí scan, khả năng DDL online và giới hạn của hệ quản trị cụ thể. Không phải mọi câu lệnh ALTER ở mọi database đều thực hiện tức thời hoặc không khóa dữ liệu.

### Giai đoạn B — Migrate: đưa dữ liệu và code vào trạng thái chuyển tiếp

Các lựa chọn bao gồm:

- **Backfill** dữ liệu cũ thành giá trị mới theo batch có checkpoint và đối soát.
- **Dual-write có kiểm soát:** code cập nhật cột cũ và mới một cách nhất quán trong transaction phù hợp, nếu còn cần hỗ trợ build cũ.
- **Read fallback:** nếu cột mới chưa có giá trị, đọc từ cột cũ và chuyển đổi đúng đơn vị.
- **Theo dõi số dòng chưa migrate** và kiểm tra biến thể dữ liệu được tạo bởi nhiều build cùng lúc.
- **Bảo vệ tính đúng đắn**: total_amount ở VND không thể chuyển máy móc thành một currency tùy ý nếu ngữ nghĩa cũ không hỗ trợ đa tiền tệ.

Trong giai đoạn này, build cũ và mới có thể chạy cùng DB. Nếu build mới tạo ra đơn **USD** mà build cũ không hiểu, **không nên bật tính năng tạo USD** cho đến khi không còn đường đọc/ghi không hỗ trợ, hoặc có cơ chế cách ly an toàn. Đây là một ví dụ cho thấy **schema sẵn sàng không đồng nghĩa tất cả implementation đang chạy đã sẵn sàng**.

### Giai đoạn C — Contract: bỏ phần cũ khi an toàn

Chỉ sau khi:

1. Tất cả build đang chạy **không còn phụ thuộc cột cũ**.
2. Backfill hoàn tất và đã đối soát các ràng buộc quan trọng.
3. Các worker, job, script theo đường triển khai được quản lý và consumer liên quan đã nâng hoặc có adapter.
4. Kế hoạch rollback không còn cần đường cũ, hoặc đã có kế hoạch roll-forward an toàn.
5. Monitoring xác nhận không có luồng đọc/ghi còn sử dụng cột cũ.

...thì mới cân nhắc **drop** cột cũ, thêm constraint mới và dọn đường tương thích. **Bỏ cột DB cũ không bắt buộc bỏ API v1** nếu service vẫn có thể serialize v1 từ dữ liệu mới đúng ngữ nghĩa. Ngược lại, ngừng hỗ trợ API v1 là quyết định **lifecycle contract** riêng, cần kế hoạch deprecation và phối hợp client.

### 8.1. Trình tự rollout tham khảo

~~~mermaid
flowchart TD
    A[Schema S40 + Build R35 + API v1] --> B[Expand schema: S41]
    B --> C[Deploy build tương thích S40/S41]
    C --> D[Backfill + đọc hai dạng + ghi có kiểm soát]
    D --> E[Deploy toàn bộ build hiểu dạng mới]
    E --> F[Bật chức năng mới và API v2 nếu cần]
    F --> G[Quan sát client và dữ liệu, hoàn tất chuyển đổi]
    G --> H[Contract schema: bỏ cột cũ khi không còn phụ thuộc]
~~~

Đây là hướng điều phối thông dụng, không phải thứ tự tuyệt đối. Một migration cụ thể có thể cần deploy code trước, chạy schema step sau, hoặc chia nhỏ nhiều bước để giảm khóa. Điều bắt buộc là **kiểm chứng khả năng cùng tồn tại của các phiên bản trong mỗi bước và có đường phục hồi trước khi chạy bước kế tiếp**.

### 8.2. Rủi ro dual-write

Việc ghi đồng thời hai cột hoặc hai kho lưu trữ có thể tạo lệch dữ liệu:

~~~text
WRITE old.total_amount = 500000        -> thành công
WRITE new.money.amount = 500000        -> thất bại
~~~

Nếu hai field cùng database, có thể ghi cùng transaction và kiểm tra constraint. Nếu dữ liệu nằm ở **hai database hay service độc lập**, “dual-write” có thể cần outbox, workflow hoặc cơ chế đối soát; không tự giả định hai lần ghi qua HTTP sẽ atomic. Trong thời gian chuyển đổi phải xác định **source of truth** và công cụ phát hiện bản sao sai.

## 9. Triển khai cuốn chiếu, canary và khả năng quay lui

Thay đổi API an toàn không chỉ là “chạy migration trước rồi deploy code”. Cần mô tả trạng thái hệ thống **khi một phần hạ tầng đã nâng và phần còn lại chưa nâng**.

### 9.1. Các bước chuyển tiếp phải tự nhất quán

Giả sử chạy ba instance:

~~~text
Pod A: build R37
Pod B: build R37
Pod C: build R38 (canary)
Database: S42
~~~

R37 và R38 có thể đồng thời:

- Đọc cùng một record.
- Cập nhật cùng một đơn hàng hoặc version của nó.
- Phát event theo những phiên bản schema khác nhau.
- Trả response **API v1** cho cùng một client.

Vì vậy cần kiểm tra:

1. R37 và R38 có cùng hiểu **status**, **currency** và quy tắc nghiệp vụ không?
2. R38 có ghi field/schema mà R37 không đọc được không?
3. Một event do R38 phát có được các consumer cũ nhận đúng không?
4. Hai build có tạo **ETag/version token** hợp lệ, nhất quán cho cùng tài nguyên không?
5. Nếu request đầu qua R38, request retry qua R37, cả hai có hiểu cùng **Idempotency-Key**, trạng thái tác vụ và error contract không?
6. Cache hoặc API gateway có đang lưu response v1/v2 sai biến thể không?

**Canary thành công** cần dựa trên **tính đúng của contract và dữ liệu**, không chỉ CPU và latency. Một build mới xử lý nhanh hơn nhưng trả trạng thái thanh toán khác nghĩa vẫn là thất bại.

### 9.2. Rollback code và rollback data là hai quyết định riêng

Một người vận hành có thể rollback từ R38 về R37 trong vài phút, nhưng **database schema S42 và dữ liệu đã viết theo nghĩa mới vẫn còn đó**. Ví dụ R38 đã tạo bản ghi với currency **USD**, trong khi R37 chỉ hiểu **VND**. Dù binary R37 khởi động được, nó có thể xử lý sai dữ liệu mới.

| Hành động | Có thể nhanh không? | Vấn đề phải đánh giá |
| --- | --- | --- |
| **Rollback ứng dụng** | Có thể nếu artifact cũ còn sẵn | Build cũ có hiểu schema và dữ liệu hiện tại không? |
| **Tắt feature flag** | Có thể | Dữ liệu mới đã ghi còn tồn tại; worker/event có đang chạy không? |
| **Rollback migration thêm cột** | Có thể nhưng thường không cần | Nếu đã có dữ liệu mới, xóa cột sẽ mất dữ liệu |
| **Rollback migration xóa cột** | Thường khó hoặc không thể đảo ngược bằng code đơn giản | Dữ liệu cũ có thể đã mất |
| **Khôi phục backup DB** | Có quy trình riêng, tác động toàn hệ thống | Mất các giao dịch mới, khôi phục và đối soát từ mốc nào? |
| **Roll forward** | Triển khai build sửa lỗi trên schema mới | Cần kiểm thử và khống chế tác dụng phụ đã xảy ra |

Vì vậy lộ trình tốt thường là **mở rộng schema trước**, giữ đường đọc/ghi của build cũ, sau đó mới kích hoạt tính năng chỉ build mới hiểu; dọn cột cũ cuối cùng. Khi đã thực hiện thay đổi dữ liệu không đảo ngược, kế hoạch phục hồi có thể phải ưu tiên **roll forward** thay vì rollback binary.

### 9.3. Backfill dữ liệu không đồng nghĩa thay contract ngay

Backfill có thể chạy hàng giờ hoặc nhiều ngày. Trong khoảng đó, một số record có cột mới, một số không. Service phải xử lý **trạng thái trung gian** mà không trả API v1 sai dữ liệu hoặc gây 500 ngẫu nhiên.

Ví dụ:

~~~text
Record A: total_amount=500000, amount_minor_units=500000, currency=VND
Record B: total_amount=750000, amount_minor_units=NULL, currency=NULL
~~~

Trong thời gian chuyển đổi, adapter có thể dùng đường fallback có kiểm soát cho record B. Chỉ khi toàn bộ record đã được đối soát và các writer đã chuyển sang dạng mới mới nên bắt buộc constraint mới. **Không được đoán currency từ dữ liệu không có nguồn tin cậy**: với dữ liệu cũ có hợp đồng VND rõ ràng, có thể áp dụng quy tắc di chuyển VND; với dữ liệu thiếu thông tin, cần xử lý ngoại lệ thay vì tạo nghĩa sai.

### 9.4. Theo dõi migration theo trạng thái, không chỉ số thứ tự

**Schema migration version = 42** có thể chỉ nói lệnh DDL đã chạy, không chứng minh backfill hoàn tất, dữ liệu đã được xác minh hoặc mọi worker dùng schema mới. Có thể cần các chỉ số bổ sung:

~~~text
schema_migration: 42 applied
backfill_completed_rows: 1,248,000
backfill_remaining_rows: 3,500
dual_write_mismatches: 0 observed
old_field_readers: still present
new_feature_enabled: false
~~~

Những số này là minh họa. Đội vận hành nên ghi nhận trạng thái độc lập cho **schema applied**, **backfill**, **code rollout**, **data validation**, **feature activation** và **old-path removal**; một con số migration đơn lẻ không đại diện cho toàn bộ tiến trình.

## 10. Hợp đồng API được lựa chọn ở đâu?

Phiên bản contract có thể được lựa chọn theo nhiều cách. Không có một cách duy nhất bắt buộc cho mọi API.

### 10.1. Phiên bản trong path

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
~~~

~~~http
GET /v2/orders/ord_901 HTTP/1.1
Host: api.example.test
~~~

**Ưu điểm:** dễ quan sát trong log, cache/routing có thể tách theo URI, tài liệu dễ chia nhóm. **Hạn chế:** có thể có nhiều URI cho cùng tài nguyên nghiệp vụ; cần quản trị canonical links, client migration và vòng đời v1/v2.

### 10.2. Phiên bản trong request header

~~~http
GET /orders/ord_901 HTTP/1.1
Host: api.example.test
API-Version: 2
~~~

**API-Version** ở đây là **header tự định nghĩa trong hợp đồng ví dụ**, không phải header HTTP bắt buộc. Nếu server chọn response khác theo header, cơ chế HTTP caching phải xét biến thể đúng: response có thể cần **Vary: API-Version** theo ngữ nghĩa HTTP khi caching, và CDN phải hỗ trợ chính sách tương ứng. **Vary không tự thay thế phân quyền hoặc chính sách lưu dữ liệu cá nhân**.

### 10.3. Phiên bản qua media type

~~~http
GET /orders/ord_901 HTTP/1.1
Accept: application/vnd.example.order.v2+json
~~~

Server có thể chọn representation dựa vào **Accept** và trả **Content-Type** phù hợp; khi nội dung được cache, phải phân biệt biến thể theo các request header có ảnh hưởng như Accept, ví dụ với **Vary: Accept**. Một request không yêu cầu được representation nào mà server có thể cung cấp có thể nhận **406 Not Acceptable** theo điều kiện giao thức. Với request body, **Content-Type** của body không được hỗ trợ có thể dẫn đến **415 Unsupported Media Type**.

Những tên media type là ví dụ thiết kế. Không nên đổi Content-Type tùy ý hoặc mặc định client sẽ hiểu mọi loại media type mới. Cần mô tả phương thức version negotiation, fallback và cách xử lý không hỗ trợ.

### 10.4. Phiên bản qua query parameter

~~~http
GET /orders/ord_901?api_version=2 HTTP/1.1
~~~

Nếu chọn cách này, phiên bản là **một phần target URI/query**, không cần Vary cho chính query đó. Tuy nhiên, cần quản trị query key, caching, link và quy tắc mặc định. Không để CDN bỏ **api_version** khỏi cache key nếu response v1/v2 khác nhau.

### 10.5. Đừng để hành vi mặc định đổi bất ngờ

Nếu request **GET /orders** không chọn version, hợp đồng phải nói version mặc định là gì, có thay đổi hay không và ai bị ảnh hưởng. Chuyển mặc định từ v1 sang v2 không thông báo có thể làm gãy client dù các URI có version vẫn tồn tại.

Tốt nhất là client có cách **chọn phiên bản ổn định** và server có cơ chế báo version không hỗ trợ. Không nên buộc client dò version bằng cách nhìn **deployment build ID**, vì build có thể thay đổi hàng ngày mà hợp đồng vẫn giữ nguyên.

## 11. OpenAPI và tài liệu không phải ba trục phiên bản giống nhau

Trong một tài liệu OpenAPI có thể có:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 2.0.0
servers:
  - url: https://api.example.test/v2
~~~

Ba nơi thể hiện các ý nghĩa khác nhau:

- **openapi: 3.1.0** chỉ **phiên bản đặc tả OpenAPI** mà tệp tài liệu dùng; không phải Order API v3.1.0.
- **info.version: 2.0.0** là phiên bản tài liệu/định nghĩa API do nhóm quản lý theo quy ước; cần nêu quan hệ của nó với lifecycle contract.
- **server URL /v2** là **đường dẫn endpoint được công bố** trong ví dụ.

Không có trường nào trong ba nơi trên tự cho biết **container release R38** hay **database schema S42**. Một API có thể có nhiều tài liệu OpenAPI (v1/v2), mỗi bản được regenerate trong nhiều release mà không phải sinh ra contract version mới.

### 11.1. Phiên bản tài liệu và contract có thể lệch nhịp hợp lý

Một bản sửa lỗi chính tả trong mô tả OpenAPI có thể đổi **document revision** nhưng không đổi API contract hành vi. Ngược lại, một thay đổi semantics chưa được phản ánh trong OpenAPI là **documentation drift**, cần sửa và kiểm thử. Do đó nên có cả:

- Nguồn contract chính thức, có version và changelog.
- Quy trình kiểm tra tài liệu với endpoint đang triển khai.
- Dấu vết build/release nào đã triển khai contract nào.
- Lịch thông báo deprecation/sunset và ngày hiệu lực.

Client không nên suy “OpenAPI file mới được tạo hôm nay nghĩa là API đã đổi major”; phải xem nội dung contract và quy ước phiên bản tài liệu.

## 12. Vòng đời hợp đồng: giới thiệu, duy trì, ngừng hỗ trợ

Một contract v1 có thể tồn tại nhiều năm trong khi server có hàng chục hoặc hàng trăm build mới. Để chuyển v1 sang v2 mà không cắt đứt client, cần quản lý **vòng đời hợp đồng** riêng với **vòng đời phát hành phần mềm**.

| Giai đoạn | Ý nghĩa dành cho caller | Trách nhiệm của provider |
| --- | --- | --- |
| **Draft/preview** | Chưa phải hợp đồng ổn định hoặc có hạn chế sử dụng | Công bố phạm vi thử nghiệm và điều kiện thay đổi |
| **Active/supported** | Được dùng theo hợp đồng và mức hỗ trợ công bố | Giữ tương thích, sửa lỗi, bảo mật và vận hành |
| **Deprecated** | Còn hoạt động nhưng được khuyến nghị chuyển sang phiên bản mới | Cung cấp lộ trình, tài liệu migration, thời hạn dự kiến |
| **Sunsetting** | Sắp kết thúc hỗ trợ/khả dụng theo lịch được công bố | Gửi cảnh báo và hướng dẫn hành động cuối |
| **Retired** | Không còn được hỗ trợ hoặc xử lý theo chính sách | Trả lỗi/redirect theo hợp đồng; không tự trả dữ liệu v2 dưới tên v1 |

Các tên trạng thái là ví dụ quy trình sản phẩm, không phải enum HTTP bắt buộc. Việc **deprecated** không đồng nghĩa ngay lập tức **không hoạt động**. Một API v1 có thể deprecated nhưng vẫn nhận request trong thời gian chuyển đổi đã công bố. Thời hạn hỗ trợ có thể phụ thuộc hợp đồng thương mại, an ninh và khả năng vận hành.

### 12.1. Migration guide cần mô tả hơn việc thay URL

Giả sử v1:

~~~json
{
  "total_amount": 500000,
  "status": "confirmed"
}
~~~

và v2:

~~~json
{
  "total": {
    "amount_minor_units": 500000,
    "currency": "VND"
  },
  "status": "confirmed"
}
~~~

Một guide không nên chỉ ghi “đổi **/v1** sang **/v2**”. Cần chỉ ra:

- Trường nào bị đổi tên, đổi kiểu, chuyển cấu trúc hoặc bị loại bỏ.
- Các trường request bắt buộc/tùy chọn, null và giá trị mặc định thay đổi ra sao.
- Đơn vị tiền và phép chuyển đổi dữ liệu: khi nào chuyển đổi **chính xác**, khi nào không thể tự động.
- Các enum/error code/status HTTP mới và chính sách unknown value.
- Cách dùng pagination, ETag/If-Match, idempotency key và retry.
- Các thay đổi xác thực/phân quyền, webhook/event và callback.
- Tài liệu thử nghiệm, ví dụ request/response, kiểm thử hồi quy và thời hạn hoàn tất.

**Migration API contract** là việc client thay đổi cách giao tiếp. **Migration database schema** là việc provider thay đổi cấu trúc lưu trữ. Hai việc này có thể cùng một chương trình nhưng **không bắt buộc xảy ra cùng một ngày hoặc cùng một version number**.

### 12.2. Hỗ trợ client cũ như thế nào?

| Cách tiếp cận | Phù hợp khi | Điều phải bảo vệ |
| --- | --- | --- |
| **Hai adapter v1/v2 trong cùng service** | Domain chung, khác biệt hợp đồng quản lý được | Cả hai version phải được test độc lập |
| **Gateway routing tới implementation riêng** | Hợp đồng khác nhau lớn hoặc cần tách rủi ro | Tránh dữ liệu hoặc nghiệp vụ bị phân kỳ |
| **Lớp chuyển đổi tương thích** | V2 nội bộ biểu diễn đủ semantics v1 | Không giả vờ chuyển được dữ liệu không biểu diễn được |
| **Client upgrade đồng loạt theo lịch** | Caller nội bộ hoặc ít đối tác có thể phối hợp | Kiểm soát cutover, rollback, downtime và version pinning |

Không nên tạo **v1 adapter** chỉ để trả JSON có hình dáng cũ nhưng semantics không còn đúng. Ví dụ nếu v2 cho phép thanh toán nhiều loại tiền tệ, một yêu cầu v1 không biểu diễn được tiền USD phải có chính sách rõ, không lặng lẽ làm mất currency.

### 12.3. Deprecation và sunset thông báo bằng nhiều kênh

Tùy hệ sinh thái, provider có thể sử dụng tài liệu, changelog, email kỹ thuật, dashboard đối tác hoặc metadata HTTP dành cho việc deprecation/sunset. **Bất kỳ tín hiệu nào cũng cần được công bố rõ về ngữ nghĩa và lịch thực tế**; client không nên phụ thuộc vào một header tùy biến không được hỗ trợ rộng rãi.

Những thông tin tối thiểu hữu ích:

1. **Phiên bản nào bị ảnh hưởng**, endpoint/media type/event type nào?
2. **Ngày ngừng khuyến nghị** và **ngày dự kiến ngừng hỗ trợ**, nếu đã quyết định.
3. Phiên bản thay thế và migration guide.
4. Những khác biệt hành vi có thể phá client.
5. Môi trường thử nghiệm và cách đối soát kết quả.
6. Ai cần liên hệ khi việc chuyển đổi bị chặn.

Nếu phát hiện lỗ hổng khẩn cấp cần tắt API sớm hơn lịch, phải quản lý ngoại lệ và thông báo theo chính sách an ninh, thay vì coi timeline thông thường bất biến trong mọi trường hợp.

## 13. Khả năng tương thích của dữ liệu truyền qua event, webhook và file

HTTP API v1/v2 không phải hợp đồng duy nhất trong một hệ thống tích hợp. Event consumer, webhook receiver và job nhập/xuất file cũng giải mã dữ liệu theo **format/schema version**. Đội phát triển có thể triển khai publisher mới mà consumer cũ vẫn chạy.

### 13.1. Producer–consumer compatibility

| Thay đổi event schema | Rủi ro consumer | Cách đánh giá |
| --- | --- | --- |
| Thêm trường tùy chọn | Consumer strict có thể từ chối field lạ | Kiểm tra quy tắc đọc unknown field và schema format |
| Xóa trường đã công bố | Consumer cũ thiếu giá trị bắt buộc | Thường cần hỗ trợ version cũ hoặc nâng consumer |
| Đổi tên trường | Có thể làm mất dữ liệu khi deserialize | Dùng adapter/alias có thời hạn hoặc version mới |
| Đổi kiểu từ number sang string | Consumer cũ không parse hoặc xử lý sai | Đánh giá breaking, test các ngôn ngữ |
| Thêm event type mới | Consumer có thể gặp loại sự kiện lạ | Cần chính sách xử lý event unknown mà không đánh dấu sai |
| Đổi ý nghĩa event hiện có | Consumer có thể tạo tác dụng phụ sai | Xem như thay đổi semantics nghiêm trọng |
| Đổi key partition/ordering | Thứ tự event có thể đổi dù schema giống | Kiểm thử state machine, dedup và ordering |
| Thay schema registry compatibility mode | Có thể chặn hoặc cho phép định dạng không an toàn | Hiểu rõ backward/forward/full và giới hạn cơ chế |

**Backward/forward compatibility** phải nói rõ **ai là reader và ai là writer**. Một cách diễn giải thường dùng:

- **Backward-compatible reader:** chương trình **mới** đọc được dữ liệu **cũ**.
- **Forward-compatible reader:** chương trình **cũ** đọc được dữ liệu **mới**.

Thuật ngữ có thể được dùng theo góc nhìn schema hoặc registry của từng công nghệ; khi viết hợp đồng và test, tốt nhất ghi tường minh **new reader/old writer** hoặc **old reader/new writer**. Trong rolling deployment và message replay, thường cần kiểm tra **cả hai chiều** hoặc xây adapter tương ứng.

### 13.2. Reader mới phải đọc được dữ liệu lịch sử

Với event sourcing hoặc kho file lưu lâu dài, dữ liệu có thể tồn tại nhiều năm sau khi code phát hành thay đổi. Ví dụ:

~~~text
2019: order.created event schema v1
2023: order.created event schema v2
2026: order.created event schema v3
~~~

Nếu consumer chạy build R40 muốn **replay lịch sử từ năm 2019**, nó không thể chỉ hiểu v3 trừ khi dữ liệu cũ đã được migration an toàn. Có thể:

1. Giữ decoder cho v1/v2/v3 và chuyển về **canonical internal model**.
2. Dùng **upcaster** chuyển event payload cũ sang model mới trước khi xử lý.
3. Thực hiện migration lưu trữ có kiểm chứng, giữ audit/checkpoint và kế hoạch phục hồi.

Ví dụ adapter xử lý format mà không trộn với HTTP version:

~~~typescript
type StoredEvent =
  | {
      schema_version: 1;
      order_id: string;
      amount_vnd: number;
    }
  | {
      schema_version: 2;
      order_id: string;
      total: { amount: number; currency: string };
    };

type NormalizedEvent = {
  orderId: string;
  amount: number;
  currency: string;
};

function normalizeEvent(event: StoredEvent): NormalizedEvent {
  if (event.schema_version === 1) {
    return {
      orderId: event.order_id,
      amount: event.amount_vnd,
      currency: "VND"
    };
  }
  return {
    orderId: event.order_id,
    amount: event.total.amount,
    currency: event.total.currency
  };
}
~~~

Đoạn TypeScript minh họa việc **chuyển định dạng event** từ v1/v2 sang model nội bộ thống nhất. Trong thực tế, input là dữ liệu runtime không tin cậy hoặc ít nhất cần được kiểm tra, nên phải parse/validate trước khi coi nó là union type. Khi dữ liệu cũ không đủ thông tin để chuyển đổi chính xác, **không tự bịa giá trị mới**; cần chính sách xử lý record không thể chuyển.

### 13.3. Event version không giải quyết tính trùng và sai thứ tự

Một consumer có thể đọc đúng event schema v2 nhưng vẫn xử lý **order.confirmed** hai lần vì delivery at-least-once, hoặc xử lý event cũ sau event mới. Cần thêm:

- **event_id** cho dedup.
- **aggregate_id/tenant_id** và kiểm tra quyền/phạm vi.
- **aggregate_revision/sequence** nếu hệ thống công bố ordering phù hợp.
- **Idempotent side effect** và quy tắc state transition.
- Cơ chế retry, dead-letter và đối soát.

**schema_version = 2 không phải event sequence = 2.** Schema có thể giữ v2 trong hàng triệu event với các sequence khác nhau. Cùng lúc đó, một bản ghi order revision 17 có thể phát một event format v2; hai số không cần liên quan.

### 13.4. File import/export cũng có phiên bản định dạng

Một file CSV có header **order_id,amount_vnd** khác với file sau này có **order_id,amount,currency**. Dù API tạo export vẫn ở **/v1/exports**, file trả về đã thay đổi format; nếu file format là một phần hợp đồng, thay đổi đó cần version hoặc tham số lựa chọn định dạng, và kiểm thử reader cũ.

Một response 202 khi tạo export chỉ xác nhận tác vụ được tiếp nhận; nó không cho biết file sẽ dùng schema nào nếu hợp đồng không ghi. Nên để **format_version** trong yêu cầu hoặc metadata của kết quả khi có nhu cầu hỗ trợ nhiều định dạng.

## 14. Quan sát và xử lý lỗi khi các phiên bản không tương thích

Một client gọi API v1 trong lúc rollout R40 có thể gặp **404**, **406**, **415**, **400**, **409** hoặc lỗi 5xx tùy vấn đề. Không nên gộp mọi trường hợp thành **“version mismatch”**: thông điệp đó không đủ để caller quyết định sửa request hay liên hệ phía cung cấp.

| Tình huống | Lớp gặp lỗi | Phản hồi hoặc hành động nên cân nhắc |
| --- | --- | --- |
| Client yêu cầu URI /v3 chưa hỗ trợ | Contract/routing | 404 hoặc lỗi phiên bản không hỗ trợ theo hợp đồng, kèm chỉ dẫn version hiện có |
| Client gửi Accept cho media type không được cung cấp | Content negotiation | **406 Not Acceptable** nếu không có representation phù hợp |
| Client gửi Content-Type request body không được hỗ trợ | Contract/request format | **415 Unsupported Media Type** khi phù hợp |
| Client thiếu field bắt buộc theo contract được chọn | Validation | 400/422 theo quy tắc API, không tự nâng version |
| Client dùng enum value mới nhưng server cũ không hỗ trợ | Version rollout hoặc validation | Phải ngăn lỗi bất định qua nhiều pod; phản hồi rõ nếu thuộc giới hạn hợp đồng |
| PATCH với ETag cũ | Data revision / HTTP precondition | **412 Precondition Failed** theo If-Match, không nhất thiết là sai API version |
| Thao tác bị cấm bởi trạng thái đơn hàng | Business state | **409 Conflict** hoặc lỗi phù hợp theo hợp đồng |
| Pod mới không đọc được record cũ | Data compatibility / implementation | **Lỗi phía provider** cần sửa migration/adapter, không đẩy trách nhiệm cho client |
| Consumer không đọc được event schema v1 lịch sử | Data/event compatibility | Đưa vào quy trình khôi phục/adapter; không đánh dấu event đã xử lý thành công |

Các status trên chỉ minh họa quyết định theo ngữ cảnh; API cần công bố **error contract nhất quán**. Đặc biệt, **409/412 không nói về “phiên bản API sai”** trong ví dụ cập nhật đơn: đó là xung đột trạng thái hoặc HTTP precondition của một tài nguyên.

### 14.1. Problem Details cho lỗi contract version

Ví dụ một API có policy version rõ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-api-version",
  "title": "Unsupported API version",
  "status": 400,
  "code": "UNSUPPORTED_API_VERSION",
  "detail": "Phiên bản yêu cầu không được hỗ trợ tại endpoint này.",
  "supported_versions": ["1", "2"]
}
~~~

**400** chỉ là một lựa chọn thiết kế trong trường hợp version được truyền qua tham số/header do API định nghĩa; nếu version nằm trong path không tồn tại, hoặc Accept chọn media type, cần áp dụng semantics routing/negotiation phù hợp. **code** và **supported_versions** là extension của API ví dụ, không phải trường bắt buộc của Problem Details (RFC 9457).

Không nên trả lại danh sách build nội bộ, trạng thái DB schema hoặc bảng migration trong response public chỉ để giải thích lỗi API version. Caller cần biết **giao diện hợp lệ**, còn thông tin triển khai chi tiết thuộc telemetry/hỗ trợ theo quyền.

### 14.2. Telemetry cần ghi đủ trục mà không lộ dữ liệu nhạy cảm

Một log nội bộ minh họa:

~~~json
{
  "request_id": "req_301",
  "route": "GET /v1/orders/{id}",
  "api_contract_version": "v1",
  "deployment_release": "R38",
  "database_schema_revision": "S42",
  "operation": "order.read",
  "status": 200,
  "timestamp": "2026-11-27T08:12:00Z"
}
~~~

Với sự cố cụ thể, có thể bổ sung **config revision**, **feature flag cohort**, **region/pod**, loại payload event, migration phase hoặc record revision đã được phép ghi vào log. Tuy nhiên:

- Không ghi bearer token, access key, mật khẩu, raw request chứa dữ liệu cá nhân.
- Hạn chế quyền đọc telemetry giữa các tenant và đội vận hành.
- Không biến **request_id, order_id hoặc user_id** thành metric label làm cardinality tăng vô hạn.
- Không coi log là nguồn xác nhận nghiệp vụ cuối; cần đối chiếu database/trạng thái có thẩm quyền.

Nếu 5xx chỉ xuất hiện ở **build R38, API v1, schema S42** nhưng không xuất hiện ở R37, các trục riêng cho phép khoanh vùng sự cố nhanh hơn so với chỉ có “version=2” mơ hồ.

## 15. Ma trận kiểm thử: hợp đồng, build và dữ liệu phải được xét chéo

Kiểm thử nên kiểm tra **tương thích tại những điểm giao nhau**, không chỉ test mỗi build mới với database mới, mỗi contract mới với client mới.

### 15.1. Ma trận theo loại thay đổi

| Tình huống kiểm thử | Mong đợi |
| --- | --- |
| Build R38 trả API v1 và API v2 | Mỗi route/representation đúng contract riêng, cùng domain state |
| Build R37 và R38 cùng phục vụ /v1 | Client thấy hành vi tương thích dù request tới pod khác |
| Deploy bản vá nội bộ chỉ thay hiệu năng | Không tăng /v1 thành /v2 khi contract không đổi |
| DB thêm cột tùy chọn | Build cũ không crash, build mới hiểu null/dữ liệu cũ |
| Backfill dở dang | Không trả 500 hoặc đổi sai tiền tệ khi gặp hàng chưa migrate |
| Build mới ghi rồi build cũ đọc | Không mất dữ liệu hoặc diễn giải sai record trong giai đoạn cùng tồn tại |
| Build cũ ghi rồi build mới đọc | Fallback/adapter hoạt động đúng, không giả dữ liệu không có |
| Rollback binary sau khi bật tính năng mới | Có đường đọc an toàn hoặc rollout được chặn trước khi dữ liệu không tương thích xuất hiện |
| Bỏ cột DB sau migration | Không còn build/worker/script cần cột cũ |
| Thêm trường response v1 | Client tolerant bỏ qua trường lạ; strict client được phát hiện và xử lý |
| Thêm enum mới | Client unknown handling an toàn; không tự hiểu unknown là thành công |
| Đổi đơn vị tiền trên v2 | v1 vẫn giữ đúng đơn vị/semantics đã cam kết |
| Parser /v1 và /v2 dùng field khác nhau | Cả hai từ chối trường ngoài quyền và giữ invariant |
| GET rồi PATCH với If-Match cũ | 412 đúng HTTP precondition; không bị nhầm với unsupported API version |
| Tạo mới API v2 nhưng không nâng event contract | Event consumer không tự nhận format HTTP v2 như event v2 |
| Publisher event v2, consumer cũ còn chạy | Có adapter/compatibility đã kiểm chứng hoặc rollout theo thứ tự phù hợp |
| Consumer mới replay event lịch sử v1 | Decoder/upcaster đọc được; không làm sai tiền hoặc thời gian |
| Webhook retry trong rolling deployment | Dedup và chữ ký vẫn đúng trên các build cùng nhận |
| CDN nhận version qua Accept/API-Version | Cache không trả nhầm representation v1/v2 |
| Deprecated v1 còn trong thời gian hỗ trợ | V1 vẫn xử lý theo contract, không âm thầm trả v2 |
| Client yêu cầu version chưa hỗ trợ | Lỗi có cấu trúc/HTTP status đúng negotiation hoặc routing |

### 15.2. Consumer-driven contract testing

Với những client có vai trò quan trọng, **consumer-driven contract tests** có thể giúp phát hiện provider thay đổi response hoặc semantics mà consumer dựa vào. Tuy nhiên:

- Test phải phản ánh **hợp đồng thực sự**, không hợp thức hóa việc client phụ thuộc một hành vi chưa công bố.
- Một test JSON schema có thể không bắt được thay đổi **đơn vị tiền, quyền hoặc trạng thái nghiệp vụ**.
- Mỗi contract v1/v2 được hỗ trợ cần bộ test riêng.
- Cần test **client cũ với provider mới** và **client mới với provider mới**, trong phạm vi các client được cam kết hỗ trợ.
- Khi rollout nhiều build, test kết hợp **build cũ/mới, schema trung gian, dữ liệu lịch sử**.

Một pipeline chỉ chạy unit tests cho code R38 trên database sạch mới tạo không phát hiện được lỗi của bản ghi migration thiếu cột, event lịch sử hoặc client v1 được phát hành từ lâu.

### 15.3. Kiểm thử dữ liệu bằng mẫu cũ và mới

Nên chuẩn bị fixture mô phỏng:

~~~text
order A: record theo schema cũ, chưa backfill, revision 3
order B: record theo schema mới, VND, revision 17
order C: record theo schema mới, USD, revision 4
order D: dữ liệu biên (null, missing field, enum chưa nhận diện)
event E: schema v1 từ lịch sử
event F: schema v2 mới phát
~~~

Kiểm tra **mọi lớp adapter** trên các fixture này. Với order C, nếu contract API v1 không thể biểu diễn USD, expected behavior phải là quy tắc đã công bố, **không ép sai thành một con số VND**. Với event E, consumer mới phải có decoder hoặc chính sách migration theo mục tiêu hỗ trợ.

### 15.4. Kiểm thử failover, rollback và race condition

Thử các thời điểm:

~~~text
T0: Deploy migration expand S41
T1: Deploy 5% build R38
T2: Bắt đầu dual-write và backfill
T3: Deploy 100% R38
T4: Bật chức năng mới ghi dữ liệu chỉ R38 hiểu
T5: Chạy migration contract S43
~~~

Tại **mỗi mốc**, hỏi:

1. Có thể rollback ứng dụng về build nào **mà không hỏng dữ liệu**?
2. Các writer cũ có thể ghi mà không làm mất field mới không?
3. Worker và consumer nào còn dùng schema cũ?
4. API v1 đang được phục vụ có đáp ứng đầy đủ contract không?
5. Khi hai request đồng thời cập nhật cùng record, version/ETag/transaction có bảo vệ được không?
6. Nếu publish event thất bại hoặc event được redeliver, có mất/trùng dữ liệu không?

Khi chưa chứng minh được bước nào, cần dừng ở trạng thái có khả năng phục hồi, không tiếp tục drop cột hoặc bật cờ phá tương thích.

## 16. Quy trình ra quyết định khi muốn thay đổi API

Trước một yêu cầu tính năng mới, nhóm thiết kế có thể dùng quy trình sau:

1. **Liệt kê thay đổi nhìn thấy từ ngoài:** URL, field, enum, error, auth, thứ tự, quota, event, webhook, file format, semantics.
2. **Phân loại tác động hợp đồng:** chỉ nội bộ, tương thích theo contract hiện hành, hay breaking.
3. **Xác định contract versions đang hỗ trợ và caller hiện hữu:** client nào cần nâng, có client không được kiểm soát trực tiếp không?
4. **Thiết kế biểu diễn mới và adapter cũ:** tránh để database entity rò thẳng vào response.
5. **Lập bản đồ data schema và mọi reader/writer:** service, cron job, worker, report, event consumer và hệ thống đối tác.
6. **Thiết kế migration theo trạng thái chuyển tiếp:** expand, backfill, đọc/ghi song song, kiểm tra dữ liệu, contract.
7. **Viết bảng tương thích giữa build và data schema**, bao gồm đường rollback/roll forward.
8. **Thực thi kiểm thử đa trục:** old/new client, old/new build, dữ liệu cũ/mới, event cũ/mới.
9. **Triển khai theo giai đoạn:** migration an toàn, canary, metrics và feature flag với điều kiện kích hoạt rõ.
10. **Công bố API contract mới nếu cần**, tài liệu migration, timeline hỗ trợ và hành vi lỗi.
11. **Giám sát sau rollout:** tỷ lệ lỗi theo contract/build/schema, sai dữ liệu, field usage, client chưa migrate và replay event.
12. **Chỉ dọn phần cũ khi không còn phụ thuộc**, có bằng chứng quan sát và thỏa thuận lifecycle.

### 16.1. Một tài liệu phát hành tốt có hai phần riêng

**Phần dành cho caller** nêu những điều họ phải làm:

~~~text
Order API contract v2
- Endpoint: /v2/orders
- total_amount (v1) được thay bằng total.amount_minor_units + currency
- Unknown status: client phải xử lý theo chính sách an toàn
- Thời hạn hỗ trợ v1: theo thông báo chính thức
- Migration guide, sandbox, ví dụ lỗi và trạng thái
~~~

**Phần nội bộ triển khai** nêu những điều SRE và database cần:

~~~text
Application release R38
- Supports API contracts v1 and v2
- Requires DB schema S41 or S42
- Backfill may be incomplete; read fallback enabled
- Compatible with R37 during rolling deployment
- Do not enable USD writes until old readers are removed
- Rollback to R37 only while no incompatible records exist
~~~

Hai phần có đối tượng độc giả khác nhau. Không bắt client phải hiểu SQL migration để biết cách gọi v2, và không để nhóm vận hành đánh giá rollback chỉ bằng việc “API vẫn tên v1”.

## 17. Tình huống vận dụng: từ một API đơn tiền tệ sang nhiều tiền tệ

Một doanh nghiệp có API đơn hàng **/v1/orders** đã phục vụ nhiều đối tác trong hai năm. Hợp đồng v1 quy định:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "id": "ord_901",
  "status": "confirmed",
  "total_amount": 500000
}
~~~

Theo tài liệu v1, **total_amount** là số đồng VND. Có những client Java/TypeScript đã biên dịch schema v1 thành kiểu dữ liệu đóng. Sau đó doanh nghiệp muốn hỗ trợ đơn **USD** và tạo hợp đồng v2:

~~~http
GET /v2/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "id": "ord_901",
  "status": "confirmed",
  "total": {
    "amount_minor_units": 500000,
    "currency": "VND"
  }
}
~~~

Nhóm kỹ thuật đề xuất:

1. Chạy migration **S42** bổ sung **amount_minor_units** và **currency**, sau đó backfill dữ liệu VND lịch sử.
2. Triển khai build **R38** có thể trả cả v1/v2; build cũ **R37** chỉ hiểu v1.
3. Canary R38 ở 10% traffic rồi tăng lên 100%.
4. Bật tính năng tạo đơn USD khi thấy R38 hoạt động ổn định.
5. Xóa cột **total_amount** và rollback R37 nếu bất kỳ vấn đề nào xuất hiện.
6. Một webhook mới phát **order.confirmed** với **schema_version: 2**.

Trong quá trình thử, phát hiện:

- **Client A** vẫn gọi /v1 và không hiểu trường response lạ.
- **Client B** thử /v2, nhưng không có policy rõ khi gặp currency chưa hỗ trợ.
- **Pod R37** vẫn còn chạy một phần nhỏ và đọc được một số record mới nhưng không đọc được đơn USD.
- **Worker thanh toán** phát event schema v2, trong khi consumer kế toán chỉ hiểu event schema v1.
- Có yêu cầu **PATCH /v1/orders/ord_901** mang If-Match của revision 17, nhưng order đã sang revision 18.
- Đội vận hành định rollback binary xuống R37 sau khi dữ liệu USD đã được ghi.

### 17.1. Câu hỏi phân tích

1. Trong tình huống, **v1/v2**, **R37/R38**, **S42**, **schema_version 2** của event và **order revision 17/18** tương ứng với những loại phiên bản nào?
2. Tại sao thêm cột currency vào database **không buộc** client A phải đổi URL sang v2?
3. Có thể trả thêm trường currency trong response v1 không? Điều kiện nào quyết định việc đó có tương thích?
4. R38 có thể phục vụ v1/v2 từ cùng một bảng orders không? Cần adapter và bất biến nào?
5. Khi còn R37, có nên cho phép R38 ghi đơn USD ngay không? Vì sao?
6. Khi client PATCH với **If-Match** cũ, response nên thể hiện vấn đề gì? Có phải unsupported API v1 không?
7. Event schema v2 có đồng nghĩa HTTP API v2 không? Làm sao để consumer kế toán không hỏng?
8. Tại sao đề xuất **xóa cột total_amount rồi rollback R37** có thể không an toàn?
9. Nếu một đối tác dùng client strict từ chối field lạ, nhóm cung cấp nên xử lý thay đổi response v1 như thế nào?
10. Hãy lập tối thiểu tám ca kiểm thử ở các tổ hợp build, schema, dữ liệu VND/USD và contract v1/v2.
11. Nếu cần ngừng hỗ trợ v1, thông báo chuyển đổi phải nêu những nội dung nào?
12. Có cần tăng API version mỗi lần order revision tăng không? Giải thích.

### 17.2. Hướng giải tham khảo

**Câu 1 — Phân loại đúng các trục:**

| Giá trị | Ý nghĩa |
| --- | --- |
| **/v1, /v2** | Contract version của HTTP Order API |
| **R37, R38** | Phiên bản implementation/deployment |
| **S42** | Database schema version/migration stage |
| **event schema_version 2** | Data format version và hợp đồng sự kiện tương ứng với consumer |
| **order revision 17, 18** | Phiên bản trạng thái của bản ghi/tài nguyên phục vụ concurrency |

**Câu 2–4 — Duy trì API v1:** Service có thể đọc dữ liệu từ S42 rồi dùng adapter để trả **total_amount** theo đúng nghĩa VND của v1. Client A không cần biết tên cột mới. Có thể thêm field vào v1 **chỉ nếu hợp đồng và hệ sinh thái client cho phép**; với client A strict, cách an toàn hơn là giữ nguyên shape v1 hoặc có lộ trình tương thích rõ. R38 có thể phục vụ cả v1 và v2 từ cùng bảng nếu mọi request/response được validate và ánh xạ đúng, không lộ field nội bộ hay mất quyền tenant.

**Câu 5 — Đơn USD và build cũ:** Không bật ghi dữ liệu R37 không thể hiểu khi R37 vẫn đọc được record đó, trừ khi có cách cách ly/đọc tương thích được kiểm chứng. Cần chuyển toàn bộ reader/writer liên quan sang đường hiểu dữ liệu mới, không chỉ nâng phần lớn API pod.

**Câu 6 — Revision và ETag:** Nếu **If-Match** dùng ETag cũ cho cùng tài nguyên thì HTTP precondition không còn thỏa; **412 Precondition Failed** phù hợp. Đây là **xung đột điều kiện cập nhật của một tài nguyên**, không liên quan tới việc client dùng contract v1 hay v2.

**Câu 7 — Event:** HTTP API v2 và event schema v2 có lifecycle riêng. Có thể giữ publisher ở event schema v1 cho consumer cũ, chạy chuyển đổi tại adapter hoặc nâng consumer để đọc v1/v2 trước khi chuyển publisher. Nếu có event lịch sử, phải kiểm thử replay.

**Câu 8 — Rollback:** R37 có thể phụ thuộc cột total_amount đã bị xóa hoặc không hiểu các đơn USD mới. Rollback binary **không rollback data schema và những record đã ghi**. Giữ cột cũ cho đến khi kết thúc chuyển đổi, và chỉ hứa rollback trong phạm vi đã kiểm chứng; sau bước phá dữ liệu cũ có thể cần roll forward.

**Câu 9 — Client strict:** Cần xác định contract v1 đã quy định schema mở hay đóng; kiểm tra consumer-driven tests và thông báo chính thức. Không áp đặt quan điểm “thêm field chắc chắn không breaking” khi những caller được cam kết hỗ trợ sẽ hỏng.

**Câu 10 — Ví dụ test:** R37+S42 đọc VND chưa backfill; R38+S42 đọc VND cũ và mới; R38 trả /v1 đúng shape cũ; R38 trả /v2 có currency; R37 nhận dữ liệu mới do R38 ghi theo giới hạn cho phép; tạo USD sau khi reader cũ được thay; consumer v1 nhận event từ publisher mới; R38 replay event v1; PATCH If-Match cũ nhận 412; rollback về build tương thích khi feature USD chưa bật; kiểm tra tenant và quyền ở cả hai API version.

**Câu 11–12 — Lifecycle:** Thông báo ngừng v1 cần timeline, endpoints bị ảnh hưởng, khác biệt contract, migration guide, môi trường thử và cách hỗ trợ. **Order revision tăng chỉ là thay đổi trạng thái của tài nguyên**; nó không phải lý do tăng /v1 lên /v2.

## 18. Tổng kết và checklist phân biệt phiên bản

Khi thấy một giá trị tên **version**, hãy hỏi:

| Câu hỏi nhanh | Nếu câu trả lời là... | Đó thường là |
| --- | --- | --- |
| Caller đang chọn hình dạng/hành vi giao diện nào? | /v1, /v2, media type v2 | **Contract version** |
| Hệ thống đang chạy artifact nào? | Git SHA, build R38, deployment release | **Implementation version** |
| Database đang có những bảng/cột/constraint nào? | Migration 42, schema S42 | **Data schema version** |
| Bản ghi đã thay đổi kể từ lần caller đọc chưa? | revision 17/18, ETag/If-Match | **Record revision / validator** |
| Event hoặc file được giải mã theo định dạng nào? | schema_version 2 | **Data format version / event contract** |
| Truy vấn đang thấy ảnh chụp dữ liệu tại mốc nào? | snapshot_id, as_of, sequence | **Snapshot/checkpoint** |

Những nguyên tắc quan trọng nhất:

1. **Đừng đánh đồng API contract version với build release.** Sửa bug hoặc tối ưu server thường không cần tăng API major nếu caller vẫn nhận đúng hợp đồng.
2. **Đừng đánh đồng API contract với database schema.** API là giao diện bên ngoài; persistence có thể được thay bằng adapter mà không đổi contract.
3. **Đừng đánh đồng record revision với version của API.** ETag/If-Match kiểm soát cập nhật có điều kiện của tài nguyên, không chỉ định JSON v1 hay v2.
4. **Event schema có phiên bản riêng.** Nó là định dạng dữ liệu và hợp đồng dành cho consumer của kênh event, không tự đi cùng HTTP API version.
5. **Breaking change là thay đổi kỳ vọng quan sát được**, có thể xảy ra ở semantics, quyền, lỗi, enum và thời gian xử lý chứ không chỉ ở field JSON.
6. **Một build có thể phục vụ nhiều contract**, một database schema có thể được nhiều build dùng đồng thời; kiểm thử phải bao phủ các tổ hợp này.
7. **Migration an toàn cần trạng thái trung gian tương thích.** Expand, backfill/adapter, kiểm chứng và chỉ contract/remove khi không còn phụ thuộc.
8. **Rollback code không kéo dữ liệu trở lại quá khứ.** Phải kiểm tra mọi dữ liệu đã được code mới ghi trước khi quay về build cũ.
9. **Hỗ trợ client cũ là một cam kết lifecycle có thời hạn và chính sách rõ**; khi ngừng hỗ trợ cần thông báo, hướng dẫn và kiểm thử migration.
10. **Bảng tương thích và telemetry theo từng trục** giúp phát hiện lỗi trong rolling deployment, dữ liệu lịch sử và sự kiện bất đồng bộ.

**Nguyên tắc thiết kế:** Với mỗi thay đổi, hãy viết riêng ba dòng: **“Caller nhìn thấy hợp đồng gì?”**, **“Build nào đang thực thi?”** và **“Dữ liệu/schema nào phải đọc và ghi được?”**. Khi ba câu hỏi có đáp án độc lập và được kiểm thử chéo, hệ thống có thể phát triển nhanh hơn mà vẫn giữ hợp đồng tích hợp ổn định.
