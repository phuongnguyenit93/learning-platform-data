# Thiết kế thời gian lưu và khả năng đọc dữ liệu lịch sử

## 1. Vì sao “lưu được dữ liệu” chưa có nghĩa là “đọc lại lịch sử được”?

Một ứng dụng Java có thể lưu đơn hàng vào MongoDB, cache trạng thái hiện tại ở Redis, ghi sự kiện sang Cassandra và đồng bộ quan hệ khách hàng–sản phẩm vào Neo4j. Tất cả đều có thể chạy tốt hôm nay, nhưng sau sáu tháng nảy sinh những câu hỏi khó:

- Khách hàng cần xem **đơn hàng tại thời điểm thanh toán** chứ không phải trạng thái hiện tại.
- Bộ phận vận hành muốn tái hiện vì sao một sản phẩm từng có giá 120.000 đồng vào ngày đã qua.
- Một bảng sự kiện Cassandra tăng liên tục và quá lớn; phải giới hạn dữ liệu online mà vẫn truy vấn lịch sử một năm.
- Cache Redis hết TTL; người dùng lại tưởng dữ liệu gốc đã bị xóa.
- Một yêu cầu xóa dữ liệu đến, nhưng bản sao trong backup, archive, log hoặc graph vẫn còn.

Các tình huống này thuộc chương **Độ bền và vòng đời** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, nơi Java truy cập các mô hình NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j. Thiết kế đọc/ghi, chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi phải đi cùng một **hợp đồng thời gian lưu (retention contract)** và một **đường đọc lịch sử (historical read path)** có thể kiểm chứng.

Sau bài học, bạn cần:

1. Phân biệt dữ liệu hiện tại, dữ liệu lịch sử, sự kiện, snapshot, cache, archive và backup.
2. Thiết kế chính sách thời gian lưu theo loại dữ liệu, mục đích sử dụng và phạm vi tenant.
3. Giải thích **TTL không tự tạo lịch sử** và **backup không thay thế API tra cứu lịch sử**.
4. Xây dựng truy vấn `as-of` (trạng thái tại thời điểm T) hoặc truy vấn sự kiện theo khoảng thời gian.
5. Chọn cách lưu và xóa theo đặc tính MongoDB, Redis, Cassandra và Neo4j, kể cả ảnh hưởng đến index/partition/compaction.
6. Định nghĩa quy trình archive, khôi phục, xóa, kiểm thử và giám sát độ bền dữ liệu.

> **Nguyên tắc:** Phải quyết định *dữ liệu nào còn cần đọc*, *đọc bằng truy vấn nào*, *trong bao lâu*, *sau khi hết hạn xử lý thế nào* **trước khi** đặt TTL hoặc chạy job xóa.

## 2. Tách sáu khái niệm dễ bị nhầm

| Khái niệm | Mục đích | Có đủ để đọc trạng thái quá khứ không? |
|---|---|---|
| **Current state** | Phục vụ hoạt động hiện tại, thường một bản ghi mới nhất cho mỗi thực thể | **Không** nếu cập nhật ghi đè không lưu phiên bản cũ |
| **History / audit record** | Giữ thay đổi hoặc trạng thái đã xảy ra và ngữ cảnh của chúng | **Có thể**, nếu lưu đủ thông tin, thứ tự, thời gian và quyền truy cập |
| **Event log** | Lưu sự kiện bất biến theo định danh, phiên bản hoặc offset | **Có thể**, nếu các sự kiện đủ để tái tạo và không có khoảng trống |
| **Snapshot** | Ghi trạng thái tại một mốc để tăng tốc khôi phục/đọc | Chỉ phản ánh mốc snapshot; muốn đọc giữa các mốc cần delta/event |
| **Cache / projection** | Tối ưu đọc theo một access pattern; thường có thể tạo lại | Không nên coi là lịch sử có thẩm quyền nếu thiếu hợp đồng bảo toàn |
| **Backup** | Khôi phục sau mất dữ liệu/sự cố, với RPO/RTO và chính sách lưu bản sao | Thường **không** hỗ trợ tra cứu lịch sử trực tiếp như API sản phẩm |
| **Archive** | Lưu dữ liệu ít truy cập lâu dài với chi phí thích hợp | Có thể, nếu có catalog, định dạng, chỉ mục, quyền và quy trình truy vấn/khôi phục |

**Durability** (độ bền) trả lời câu hỏi “sau khi ghi được xác nhận và xảy ra lỗi, dữ liệu được bảo toàn tới mức nào?”. **Retention** (thời gian lưu) trả lời “dữ liệu được phép/phải tồn tại tới khi nào?”. **Historical readability** trả lời “người có quyền có thể tìm và giải thích dữ liệu quá khứ bằng cách nào?”. Ba thuộc tính này liên quan nhưng không đồng nhất.

Ví dụ: `UPDATE orders SET status="PAID"` được xác nhận bền vững nhưng ghi đè `PENDING`; thao tác bền vững không tự giữ lại trạng thái `PENDING`. Ngược lại, một log có đủ lịch sử nhưng đã hết thời gian retention vẫn có thể bị xóa theo chính sách.

## 3. Bắt đầu từ hợp đồng retention và truy vấn lịch sử

### 3.1. Chính sách được định nghĩa theo loại dữ liệu

Một bảng chính sách minh họa cho dịch vụ bán hàng:

| Loại dữ liệu | Nguồn có thẩm quyền | Dữ liệu online | Đường đọc lịch sử | Khi hết hạn online |
|---|---|---|---|---|
| Hồ sơ đơn hàng hiện hành | MongoDB `orders` | Trong vòng đời đơn, theo nghiệp vụ | Đọc current + revision/event store | Không tự xóa nếu vẫn cần phục vụ nghiệp vụ |
| Sự kiện thay đổi đơn | Event store có thẩm quyền | Ví dụ 90 ngày để tra cứu nhanh | Archive theo `tenantId, orderId, occurredAt` | Chỉ xóa bản online sau khi xác nhận archive hoàn chỉnh |
| Cache chi tiết đơn | Redis | Ví dụ TTL 5 phút | **Không dùng cache để trả lịch sử** | Expire và nạp lại từ nguồn khi cần |
| Sự kiện cảm biến | Cassandra | Ví dụ 30 ngày theo bucket | Archive/sự kiện theo khoảng thời gian | TTL/retention phù hợp và theo dõi tombstone |
| Quan hệ mua hàng trong graph | Neo4j | Theo mục đích truy vấn, có thể chỉ current | Temporal graph hoặc dữ liệu sự kiện nguồn | Gỡ quan hệ/projection theo chính sách; vẫn tái tạo nếu còn nguồn |
| Backup | Cơ chế backup độc lập | Theo RPO/RTO và chính sách vận hành | Khôi phục vào môi trường cô lập khi cần | Hết vòng đời backup theo quy trình được kiểm soát |

**Những con số 5 phút, 30 ngày, 90 ngày chỉ là giả định đào tạo**, không phải thời hạn chung được khuyến nghị. Thời gian lưu thực tế phải dựa trên nghiệp vụ, yêu cầu pháp lý/hợp đồng, bảo mật, chi phí, khả năng khôi phục và chính sách xóa được phê duyệt.

Với dữ liệu cá nhân hoặc đối tượng đang tranh chấp, một yêu cầu xóa thông thường, thời hạn lưu bắt buộc và tình trạng tạm ngừng xóa (*legal hold*) có thể xung đột. Hệ thống phải có chính sách phê duyệt và kiểm soát quyền tương ứng; không tự áp dụng một TTL máy móc cho mọi hồ sơ.

### 3.2. Một hợp đồng lịch sử phải trả lời đủ câu hỏi

Giả sử API là `GET /orders/{id}/history?from=...&to=...` hoặc `GET /orders/{id}/as-of?at=...`:

1. **Đối tượng:** chỉ lịch sử của một đơn, của tất cả đơn trong tenant, hay lịch sử quan hệ trên graph?
2. **Khoảng thời gian:** gần nhất 24 giờ, 90 ngày, hay bất kỳ ngày nào trong 7 năm?
3. **Độ chính xác:** trạng thái tại thời điểm T cần chính xác theo thời gian nghiệp vụ hay theo thời điểm hệ thống biết thay đổi?
4. **Thứ tự:** nếu hai sự kiện có cùng timestamp, lấy `sequence` hay `eventId` để phá hòa?
5. **Độ đầy đủ:** API có chứng minh không thiếu sự kiện do projection chậm, retention đã xóa hoặc ingestion bị lỗi không?
6. **Độ trễ truy vấn:** người dùng chấp nhận dưới 300 ms hay một tác vụ tìm kiếm archive kéo dài hơn?
7. **Quyền:** có kiểm tra tenant, vai trò và chính sách truy cập dữ liệu lịch sử không?
8. **Kết quả khi không còn dữ liệu:** phân biệt không có sự kiện, ngoài cửa sổ retention, đã bị xóa theo yêu cầu và archive chưa khả dụng như thế nào?

Một endpoint có quyền trả “lịch sử chỉ khả dụng từ ngày X” sẽ đáng tin cậy hơn endpoint im lặng trả danh sách rỗng khiến người dùng tưởng thực thể chưa từng thay đổi.

## 4. Chọn đúng loại thời gian và định danh

### 4.1. Event time, ingest time và thời gian hết hạn

| Trường | Nghĩa | Lưu ý |
|---|---|---|
| `occurredAt` / event time | Khi sự kiện thực sự xảy ra trong nghiệp vụ | Có thể do producer cấp, trễ hoặc bị sửa khi đồng hồ lệch |
| `recordedAt` / ingest time | Khi nguồn có thẩm quyền ghi nhận sự kiện | Hữu ích để truy vết sự kiện đến muộn và chỉnh sửa |
| `effectiveFrom` / valid time | Từ thời điểm nào một trạng thái có hiệu lực | Có thể được sửa ngược thời gian khi nhập dữ liệu hiệu chỉnh |
| `effectiveTo` | Thời điểm kết thúc hiệu lực của một phiên bản | Nên dùng nửa khoảng mở `[from, to)` để tránh trùng ở ranh giới |
| `expiresAt` | Mốc được phép bắt đầu xóa dữ liệu online | Không chứng minh dữ liệu đã bị xóa vật lý đúng tại thời điểm ấy |
| `archivedAt` | Khi bản sao archive được ghi thành công theo quy trình | Không chứng minh archive đọc được nếu chưa kiểm tra checksum/catalog |

**Đừng dùng `createdAt` một cách mơ hồ** cho cả ba nhiệm vụ: xếp thứ tự event, tính retention và trả lời “trạng thái đúng ở quá khứ”. Mỗi trường phải có định nghĩa.

Ví dụ sự kiện thanh toán được tạo trên điện thoại lúc 10:02, đến server lúc 10:10; nếu chính sách giữ 30 ngày tính từ thời điểm ghi nhận, `expiresAt` phải có cách tính ổn định dựa trên `recordedAt`, không ngẫu nhiên dùng thời gian của điện thoại.

### 4.2. Thời gian nghiệp vụ và thời gian hệ thống: bitemporal

Có hai câu hỏi lịch sử khác nhau:

- **Valid-time:** “Theo tri thức hiện tại, giá sản phẩm có hiệu lực vào ngày 01/10 là bao nhiêu?”
- **Transaction/recorded-time:** “Vào ngày 02/10, hệ thống *đã biết và ghi nhận* giá nào?”

Giả sử ngày 05/10 quản trị viên nhập bản sửa có hiệu lực hồi tố từ 01/10. Một truy vấn chỉ lọc `effectiveFrom <= 01/10` có thể trả giá trị đã được sửa hồi tố, còn truy vấn “hệ thống biết gì vào 02/10” phải loại bản ghi chưa được nhập vào thời điểm đó. Khi cần cả hai, mô hình **bitemporal** giữ khoảng hiệu lực nghiệp vụ và khoảng thời gian ghi nhận hệ thống.

Không cần thiết kế bitemporal phức tạp cho mọi sản phẩm; nhưng trước khi hứa “as-of chính xác”, hãy chốt đang nói đến loại thời gian nào.

### 4.3. UTC, precision và thứ tự có thể tái tạo

- API nhận timestamp có offset hoặc chuẩn ISO-8601, chuẩn hóa thành `Instant` ở Java; tránh nhầm `LocalDateTime` không có múi giờ là thời điểm tuyệt đối.
- Tính bucket Cassandra theo **UTC** hoặc một quy tắc timezone đã thống nhất. Mọi writer và reader phải dùng cùng phép tính.
- MongoDB BSON Date lưu đến mili giây, trong khi `Instant` có thể chứa nano giây; phải kiểm soát độ chính xác khi lưu/truy vấn.
- Timestamp có thể trùng. Dùng `(eventTime, sequence)` hoặc `(eventTime, eventId)` với quy tắc sort/cursor nhất quán.
- Với event log cần thứ tự nghiệp vụ tuyệt đối **trên từng thực thể**, một `aggregateVersion` tăng theo điều kiện cập nhật tại nguồn thường đáng tin hơn timestamp từ các producer độc lập.

## 5. Mô hình dữ liệu phục vụ lịch sử: snapshot, revision và event

### 5.1. Chỉ lưu bản hiện tại

~~~json
{
  "orderId": "O-108",
  "status": "PAID",
  "totalMinor": 150000,
  "updatedAt": "2026-11-29T10:02:00Z"
}
~~~

Mô hình này tối ưu đọc trạng thái hiện tại, nhưng không cho biết trạng thái trước đó, ai thay đổi và vì sao. **Không thể khôi phục một lịch sử chưa từng được ghi lại** từ tài liệu hiện tại.

### 5.2. Revision chứa trạng thái đầy đủ

~~~json
{
  "tenantId": "TENANT-A",
  "orderId": "O-108",
  "revision": 8,
  "effectiveAt": "2026-11-29T10:02:00Z",
  "recordedAt": "2026-11-29T10:02:01Z",
  "state": {
    "status": "PAID",
    "totalMinor": 150000
  }
}
~~~

Mỗi revision là **ảnh trạng thái** bất biến có thứ tự. Đọc `as-of(T)` có thể lấy revision mới nhất có `effectiveAt <= T` nếu hợp đồng quy định lịch sử tuyến tính theo hiệu lực, không có chỉnh sửa hồi tố phức tạp và các revision đã đủ đầy. Cần xử lý timestamp trùng, dữ liệu xóa, quyền và schema version.

Đánh đổi: mỗi revision chứa trạng thái đầy đủ khiến chi phí lưu tăng. Với thực thể lớn, cân nhắc snapshot định kỳ + event delta.

### 5.3. Event log bất biến

~~~json
{
  "eventId": "evt-8f04",
  "tenantId": "TENANT-A",
  "orderId": "O-108",
  "aggregateVersion": 8,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-29T10:02:00Z",
  "recordedAt": "2026-11-29T10:02:01Z",
  "payload": {
    "paymentId": "PAY-51"
  },
  "schemaVersion": 2
}
~~~

Event log ghi **điều đã xảy ra** chứ không chỉ giá trị hiện tại. Có thể tái dựng trạng thái bằng cách phát lại theo `aggregateVersion`. Một event phải có ID ổn định để retry/redelivery không tạo hai tác dụng phụ; payload versioned giúp đọc dữ liệu cũ qua các lần thay đổi schema.

Không tự coi một tập log kỹ thuật là event log nghiệp vụ: log có thể thiếu mốc thứ tự, không có hợp đồng retention, không chứa đủ dữ liệu, hoặc bị xóa khi xoay vòng.

### 5.4. Snapshot + delta để tránh phát lại vô hạn

~~~mermaid
flowchart LR
    E1["Events v1 ... v99"]
    S["Snapshot v100"]
    E2["Events v101 ... v130"]
    R["Khôi phục trạng thái v130"]
    E1 --> S
    S --> R
    E2 --> R
~~~

Để đọc trạng thái ở revision 130:

1. Chọn snapshot gần nhất **không vượt quá** revision mục tiêu.
2. Tải các event có version lớn hơn snapshot và không vượt quá mục tiêu.
3. Kiểm tra event liên tục, không trùng, không thiếu; áp dụng đúng schema/upcaster.
4. Kiểm tra checksum hoặc trạng thái đầu ra nếu hệ thống có cơ chế đối chiếu.

Nếu snapshot v100 còn nhưng event v101–v105 đã bị xóa, không thể suy ra trạng thái v130 chính xác nếu chúng cần thiết để tái dựng. **Retention của snapshot và delta phải phối hợp**; không TTL sự kiện gốc trước khi tạo đủ snapshot/archive có thể đọc được.

## 6. Kiến trúc hot–warm–cold cho lịch sử

~~~mermaid
flowchart TB
    API["Java API / authorized history query"]
    C["Hot: current state + recent events\nMongoDB / Cassandra / cache Redis"]
    W["Warm: partitions / collections\nđọc lịch sử thường xuyên"]
    A["Cold archive: object storage / file store\nmanifest, schema, checksum, encryption"]
    L["Catalog: tenant, entity, time range,\narchive location, retention class"]
    J["Retention + archive worker\nidempotent, có checkpoint"]
    R["Historical reader / restore job"]
    API -->|"current & recent"| C
    API -->|"history window"| W
    API -->|"older history"| R
    J -->|"copy/verify"| A
    J -->|"index metadata"| L
    R --> L
    R --> A
    C -->|"eligible batches"| J
    W -->|"eligible batches"| J
~~~

**Hot** phục vụ thao tác thường xuyên với latency thấp. **Warm** ưu tiên truy vấn lịch sử qua index/partition. **Cold** giảm chi phí lưu trữ, thường cần khôi phục hoặc đọc theo lô và có thể có độ trễ cao.

Lớp cold chỉ hữu ích nếu có **catalog/manifest và quy trình truy xuất**. Lưu một file không đặt tên nhất quán theo tenant/khoảng thời gian rồi xóa nguồn online khiến dữ liệu dù còn tồn tại vẫn không tra cứu được.

Một manifest ví dụ:

~~~json
{
  "archiveId": "orders-TENANT-A-2026-09",
  "dataClass": "order-events",
  "tenantId": "TENANT-A",
  "fromInclusive": "2026-09-01T00:00:00Z",
  "toExclusive": "2026-10-01T00:00:00Z",
  "schemaVersion": 2,
  "format": "parquet-or-jsonl",
  "objectLocation": "archive/location/from-catalog",
  "recordCount": 128400,
  "checksumSha256": "...",
  "verifiedAt": "2026-11-01T00:00:00Z"
}
~~~

Đây là **cấu trúc khái niệm**, không phải một API chuẩn của MongoDB/Cassandra/Redis/Neo4j. Địa chỉ archive và khóa mã hóa phải được quản lý an toàn, không phơi bày trực tiếp cho client.

## 7. MongoDB: giữ revision và sử dụng TTL đúng mục đích

### 7.1. Collection riêng cho lịch sử

Để đọc từng phiên bản của đơn hàng, có thể tách:

~~~javascript
// orders: trạng thái hiện tại, một document mỗi đơn
{
  _id: "O-108",
  tenantId: "TENANT-A",
  status: "PAID",
  version: 8
}

// order_revisions: mỗi phiên bản là một document
{
  tenantId: "TENANT-A",
  orderId: "O-108",
  revision: 8,
  effectiveAt: ISODate("2026-11-29T10:02:00Z"),
  recordedAt: ISODate("2026-11-29T10:02:01Z"),
  state: { status: "PAID", totalMinor: 150000 },
  expiresAt: ISODate("2027-02-27T10:02:01Z")
}
~~~

Tạo index theo truy vấn chính:

~~~javascript
db.order_revisions.createIndex(
  { tenantId: 1, orderId: 1, revision: 1 },
  { unique: true }
);

db.order_revisions.createIndex(
  { tenantId: 1, orderId: 1, effectiveAt: -1, revision: -1 }
);
~~~

Với nghiệp vụ **không chỉnh sửa hiệu lực hồi tố**, trạng thái `as-of` có thể được đọc:

~~~javascript
db.order_revisions.find({
  tenantId: "TENANT-A",
  orderId: "O-108",
  effectiveAt: { $lte: ISODate("2026-11-29T12:00:00Z") }
}).sort({ effectiveAt: -1, revision: -1 }).limit(1);
~~~

Nếu cần câu hỏi “đến 10:00 hệ thống đã biết bản nào”, bổ sung `recordedAt` và quy tắc bitemporal; truy vấn chỉ theo `effectiveAt` chưa đủ để loại bản sửa được ghi vào ngày hôm sau.

**Mỗi revision phải có nguồn gốc bảo đảm đầy đủ.** Nếu current và revision được ghi bằng hai lệnh độc lập, có thể current cập nhật thành công nhưng revision thất bại. Khi buộc cả hai cùng tồn tại, dùng transaction MongoDB trên triển khai hỗ trợ, hoặc transactional outbox và consumer có cơ chế idempotent, giám sát khoảng trống. Mô hình read-as-of cần xác định xử lý revision đến trễ.

### 7.2. TTL index chỉ giải quyết hết hạn online

MongoDB hỗ trợ TTL index cho trường ngày. Ví dụ xóa các revision khi đã đến `expiresAt`:

~~~javascript
db.order_revisions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0, name: "expire_online_revisions" }
);
~~~

Ý nghĩa: các document có `expiresAt` kiểu ngày hợp lệ sẽ **đủ điều kiện xóa** khi thời điểm đến. Quá trình xóa TTL chạy nền và không bảo đảm xóa chính xác tại mili giây đó. TTL index ở MongoDB thông thường được đặt trên một trường thời gian; không trông đợi một compound index tùy ý có hiệu lực TTL. Cần kiểm tra hành vi của time-series collections, partial TTL và giới hạn theo phiên bản nếu sử dụng.

**Không tạo TTL trước khi chứng minh lịch sử đã được bảo toàn.** Nếu yêu cầu giữ lịch sử 3 năm nhưng online chỉ 90 ngày, TTL 90 ngày trên collection duy nhất sẽ xóa nguồn truy vấn lịch sử sau 90 ngày trừ khi đã có archive/nguồn khác.

TTL cũng không phải bảo đảm “xóa sạch khỏi mọi backup, replica, snapshot, log và archive”. Với yêu cầu xóa dữ liệu, cần quản lý **toàn bộ vòng đời bản sao**.

### 7.3. Java: đọc bản trạng thái gần nhất trước một thời điểm

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;
import java.util.Optional;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.lte;
import static com.mongodb.client.model.Sorts.descending;

public final class MongoOrderHistoryReader {
    private final MongoCollection<Document> revisions;

    public MongoOrderHistoryReader(MongoCollection<Document> revisions) {
        this.revisions = revisions;
    }

    public Optional<Document> findAsOf(
            String authenticatedTenantId,
            String orderId,
            Instant asOf
    ) {
        Document row = revisions.find(and(
                eq("tenantId", authenticatedTenantId),
                eq("orderId", orderId),
                lte("effectiveAt", Date.from(asOf))))
                .sort(descending("effectiveAt", "revision"))
                .limit(1)
                .first();
        return Optional.ofNullable(row);
    }
}
~~~

`authenticatedTenantId` phải xuất phát từ ngữ cảnh đã xác thực; method cũng cần giới hạn khoảng thời gian truy vấn, kiểm tra quyền đọc lịch sử và áp chính sách retention. Trả `Optional.empty()` không tự nói rõ **không có revision** hay **revision đã được archive/xóa**: service nên tra catalog/retention metadata và trả phản hồi phù hợp.

Khi có rất nhiều revision trong cùng một thực thể, kiểm tra kích thước document, cardinality, shard key, hướng index, pagination và benchmark `explain`. Đừng nhúng một mảng `history[]` tăng vô hạn trong document hiện tại.

## 8. Redis: TTL cho cache, không phải kho lịch sử bền vững mặc định

### 8.1. Key TTL khác với thời gian lưu từng phần tử

Với cache theo đơn:

~~~text
SET order:O-108 "<serialized current state>" EX 300
~~~

Lệnh này đặt thời hạn **toàn bộ key** là 300 giây; nó không ghi lại các trạng thái cũ trước khi value bị ghi đè. Mỗi lần cập nhật bằng `SET` không thể tự truy vấn trạng thái trước đó. Khi key hết hạn, API cần nạp lại từ nguồn có thẩm quyền hoặc trả cache miss theo thiết kế.

Đối với Redis Sorted Set giữ sự kiện gần đây:

~~~text
ZADD recent-events:tenant-A:order-O-108 1795946400000 evt-8f04
ZADD recent-events:tenant-A:order-O-108 1795946460000 evt-8f05
~~~

Score trong ví dụ được định nghĩa là **epoch milliseconds** của event; member là event ID, còn payload nằm ở nguồn khác. `EXPIRE` cho Sorted Set sẽ hết hạn **cả key**. Nếu muốn giữ cửa sổ trượt 7 ngày, phải xóa **những member quá cũ** theo score bằng thao tác như `ZREMRANGEBYSCORE` hoặc thiết kế bucket theo ngày rồi cho bucket hết hạn. Phải có cơ chế dọn định kỳ và giới hạn kích thước.

Redis Streams cũng có trimming theo số entry hoặc stream ID; trimming không tự thay thế archive và **không bảo đảm lưu mọi event mãi mãi**. ID của stream và thời gian nghiệp vụ cần được phân biệt, nhất là khi có sự kiện đến muộn.

### 8.2. Redis không nên tự quyết định lịch sử theo nghiệp vụ quan trọng

Redis có tùy chọn persistence và replication khác nhau theo cấu hình, nhưng dữ liệu cache hoặc bộ nhớ được thiết kế để evict/expire có thể mất khi hết TTL, eviction hoặc failover. Một hệ phải đọc lịch sử thanh toán nhiều năm không nên chỉ giữ lịch sử trong một Redis List có giới hạn.

Với Java, dùng `JedisPool` hoặc Lettuce client dùng chung theo quy tắc an toàn luồng; mỗi yêu cầu lấy dữ liệu từ nguồn phù hợp. Ví dụ một cache có **hợp đồng rõ rằng dữ liệu cũ là không có thẩm quyền**:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class CurrentStateCache {
    private final JedisPool pool;

    public CurrentStateCache(JedisPool pool) {
        this.pool = pool;
    }

    public void cacheCurrent(String tenantId, String orderId, String json) {
        String key = "order:v1:" + tenantId + ":" + orderId;
        try (Jedis jedis = pool.getResource()) {
            jedis.setex(key, 300, json);
        }
    }
}
~~~

Ví dụ `tenantId`/`orderId` đã được validate và escape theo quy tắc namespace; production cần cấu hình TLS/credentials và giới hạn kích thước cache. `cacheCurrent` phục vụ current state, **không** được gọi là API giữ lịch sử. Khi có các cập nhật tới cache từ nhiều request, còn phải kiểm tra version để tránh loader cũ ghi đè bản mới.

## 9. Cassandra: bucket thời gian, TTL và tombstones

### 9.1. Tránh partition chứa toàn bộ lịch sử của thực thể

Một bảng Cassandra có khóa partition chỉ là `(tenantId, deviceId)` có thể tích lũy hàng triệu sự kiện. `SELECT ... LIMIT 50` giới hạn hàng trả về nhưng **không giới hạn kích thước partition**, gây khó khăn khi đọc, compaction và repair.

Để giữ lịch sử online một khoảng có kiểm soát, chia theo ngày:

~~~sql
CREATE TABLE device_events_by_day (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id DESC
);
~~~

`bucket_day` phải được **tính ở ứng dụng từ event_time theo UTC** hoặc theo định nghĩa ingest time đã thống nhất. Với thiết bị quá nóng, một bucket ngày vẫn có thể lớn; có thể đổi sang giờ hoặc thêm shard, nhưng đọc nhiều shard sẽ phải merge kết quả.

Để tra cứu trong ngày đã chọn:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND event_time >= ?
  AND event_time < ?
LIMIT 100;
~~~

Phạm vi thời gian dùng nửa khoảng mở `[from, to)` để không trùng sự kiện ở ranh giới hai lần truy vấn. Truy vấn qua nhiều ngày phải đi qua các bucket liên quan rồi **merge theo (event_time DESC, event_id DESC)**. `LIMIT 100` chỉ áp dụng cho một truy vấn, không phải giới hạn toàn cục trên nhiều bucket.

### 9.2. TTL chỉ giữ dữ liệu sống trong cửa sổ online

Cassandra có thể đặt TTL khi ghi:

~~~sql
INSERT INTO device_events_by_day (
    tenant_id, device_id, bucket_day, event_time, event_id,
    event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
~~~

TTL ở Cassandra được tính theo **thời điểm ghi**, không tự bằng “30 ngày kể từ event_time” nếu sự kiện đến muộn. Nếu chính sách là hết hạn theo ngày sự kiện, ứng dụng phải tính TTL còn lại theo mốc expiry đã định và quyết định xử lý event đã quá hạn. Cần kiểm tra cả giới hạn TTL và độ chính xác theo phiên bản/triển khai.

Khi TTL hết hạn, các cell/row trở nên không còn hợp lệ để đọc; dữ liệu có thể tạo **tombstones** và chưa được loại khỏi SSTable cho đến khi compaction đủ điều kiện. Không nên suy luận “TTL đã hết nên disk đã giảm ngay” hoặc “đã xóa vật lý an toàn trên toàn replica”.

### 9.3. TWCS, compaction, repair và dữ liệu đến trễ

Với dữ liệu time-series có TTL và ghi chủ yếu theo thời gian, **TimeWindowCompactionStrategy (TWCS)** có thể giúp gom SSTable theo cửa sổ thời gian để quản lý dữ liệu hết hạn hiệu quả hơn khi workload phù hợp. Tuy nhiên:

- TWCS dùng **thời gian ghi/compaction** theo cơ chế của Cassandra, không tự tái phân nhóm theo `event_time` do nghiệp vụ cấp.
- Dữ liệu đến muộn hoặc cập nhật lại partition cũ có thể làm SSTable/cửa sổ chứa dữ liệu nhiều độ tuổi, ảnh hưởng khả năng loại bỏ các file đã hết hạn.
- `gc_grace_seconds`, repair, tombstone và chiến lược xóa phải được thiết kế đồng bộ để giảm nguy cơ dữ liệu bị “hồi sinh” trên replica trong các kịch bản thất bại.
- Không giảm `gc_grace_seconds` về 0 chỉ để dọn dữ liệu nhanh khi chưa hiểu các điều kiện vận hành/repair và cơ chế xóa.
- TTL quá nhiều trên hot partition có thể làm truy vấn và compaction nặng; đo tombstone warnings, read latency, partition size và disk usage.

Ví dụ cấu hình TWCS là một phần của **thiết kế bảng và vận hành**, không phải một lời hứa tự động rằng mọi dữ liệu có TTL sẽ bị xóa vật lý vào đúng thời điểm hết hạn. Cần benchmark với tỷ lệ late arrivals, kích thước bucket, TTL và lịch repair thực tế.

### 9.4. Java Driver: bind partition và khoảng thời gian

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public final class DeviceHistoryReader {
    private final CqlSession session;
    private final PreparedStatement byDay;

    public DeviceHistoryReader(CqlSession session) {
        this.session = session;
        this.byDay = session.prepare(
                "SELECT event_time, event_id, event_type, payload " +
                "FROM device_events_by_day " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND bucket_day = ? AND event_time >= ? AND event_time < ? " +
                "LIMIT 100"
        );
    }

    public ResultSet readOneDay(
            UUID authenticatedTenantId,
            UUID deviceId,
            Instant fromInclusive,
            Instant toExclusive
    ) {
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("empty/invalid time range");
        }
        LocalDate day = fromInclusive
                .atZone(ZoneOffset.UTC).toLocalDate();
        LocalDate lastDay = toExclusive.minusNanos(1)
                .atZone(ZoneOffset.UTC).toLocalDate();
        if (!day.equals(lastDay)) {
            throw new IllegalArgumentException("query must fit one UTC day");
        }
        return session.execute(byDay.bind(
                authenticatedTenantId, deviceId, day,
                fromInclusive, toExclusive));
    }
}
~~~

Đây là ví dụ **một partition trong một ngày**. Ứng dụng thực cần kiểm soát quyền thiết bị, thời hạn online, page size, số truy vấn song song, timeout và phân trang; không trả toàn bộ lịch sử vô giới hạn qua API. Với khoảng `toExclusive` là ranh giới đúng 00:00 UTC ngày hôm sau, nửa khoảng mở có thể bao phủ chính xác một bucket ngày; phép kiểm tra ở ví dụ minh họa cũng cần thống nhất với precision timestamp thực tế.

**Cần chú ý:** `ResultSet` do driver cung cấp có thể fetch thêm trang; không nên chuyển nó thành danh sách hàng triệu sự kiện mà không có giới hạn. API cần cursor/checkpoint do service quản lý, cùng hạn mức số bucket phải duyệt.

### 9.5. Hết TTL thì đọc lịch sử từ đâu?

Nếu yêu cầu truy vấn sau 30 ngày, Cassandra online TTL 30 ngày **không đủ**. Phải có sự kiện được chuyển sang archive hoặc kho history khác trước khi hết hạn, với khả năng định tuyến truy vấn theo khoảng ngày.

Với event đến muộn, archive worker phải có **cửa sổ chờ** hoặc quy tắc cập nhật delta archive, nếu không có thể chốt archive của tháng 9 rồi bỏ sót một event tháng 9 đến vào tháng 10.

## 10. Neo4j: giữ lịch sử quan hệ, không chỉ quan hệ hiện hành

### 10.1. Xóa và tạo lại cạnh làm mất thông tin quá khứ

Giả sử graph có:

~~~cypher
MATCH (u:User {id: "U-19"})-[r:MEMBER_OF]->(g:Group {id: "G-2"})
DELETE r;
~~~

Sau khi xóa, một query graph thông thường không còn biết **người dùng đã từng là thành viên**. Neo4j không tự động biến mọi node/relationship update thành một kho lịch sử nghiệp vụ có thể truy vấn `as-of`.

Nếu cần tra cứu lịch sử quyền thành viên, có thể dùng **versioned relationship**:

~~~text
(:User {id:"U-19"})
  -[:HAS_MEMBERSHIP]->
(:MembershipVersion {
   groupId:"G-2",
   validFrom: 2026-09-01T00:00:00Z,
   validTo:   2026-11-01T00:00:00Z,
   role:"EDITOR"
})
~~~

Hoặc dùng một node sự kiện `MembershipGranted`/`MembershipRevoked` bất biến và dựng projection theo hiệu lực. Mô hình nào phù hợp phụ thuộc truy vấn cần trả quan hệ tại thời điểm T, lịch sử thay đổi hay cả hai.

### 10.2. Query as-of theo khoảng hiệu lực

~~~cypher
MATCH (u:User {tenantId: $tenantId, id: $userId})
      -[:HAS_MEMBERSHIP]->(m:MembershipVersion)
WHERE m.groupId = $groupId
  AND m.validFrom <= datetime($asOf)
  AND (m.validTo IS NULL OR datetime($asOf) < m.validTo)
RETURN m.role AS role, m.validFrom AS validFrom
ORDER BY m.validFrom DESC
LIMIT 1;
~~~

Query dựa trên **nửa khoảng mở `[validFrom, validTo)`**. Phải bảo vệ invariant “cùng một người, cùng nhóm, tại một thời điểm chỉ có một phiên bản vai trò có hiệu lực” bằng thiết kế transaction/điều kiện ghi có thẩm quyền. Chỉ tạo index trên `validFrom` **không tự ngăn các khoảng chồng nhau**.

Để mở rộng, có thể lưu `tenantId, userId, groupId` ngay trên version node, tạo index phù hợp truy vấn và kiểm tra bằng `PROFILE`. Với supernode có hàng triệu quan hệ, không duyệt toàn graph rồi lọc ở Java; đẩy điều kiện thời gian/định danh vào Cypher và xây đường truy vấn phù hợp.

### 10.3. Retention và xóa quyền trong graph

Phân biệt yêu cầu:

- **Ẩn trạng thái hiện hành:** kết thúc quan hệ bằng `validTo` hoặc thay projection hiện tại.
- **Giữ nhật ký lịch sử quyền:** chỉ người có quyền audit mới xem được và chỉ trong retention được phê duyệt.
- **Xóa dữ liệu sau khi hết hạn:** cần xóa version node/relationship và projection liên quan theo batch, có idempotency, checkpoint và đối soát.

Không coi graph là nơi lưu lịch sử vĩnh viễn chỉ vì traversal thuận tiện. Nếu nguồn event đã hết hạn hoặc bị xóa, graph projection còn lại có thể trở thành một bản sao dữ liệu không còn được phép giữ.

## 11. Archive an toàn: copy → verify → expose → delete

Một pipeline đúng không được xóa nguồn ngay sau khi upload bắt đầu:

~~~mermaid
flowchart TD
    A["Chọn bucket/partition đủ điều kiện\nretention + legal-hold checks"]
    B["Xuất dữ liệu theo batch\ncó checkpoint"]
    C["Ghi archive tạm thời\nvà manifest"]
    D["Kiểm tra record count,\nchecksum, schema, thử đọc mẫu"]
    E{"Đã xác minh đầy đủ?"}
    F["Công bố catalog / archive READY"]
    G["Cho phép truy vấn lịch sử từ archive"]
    H["Xóa online theo policy\nvà xác nhận tiến độ"]
    I["Giữ online / retry idempotent\nkhông xóa dữ liệu nguồn"]
    A --> B --> C --> D --> E
    E -->|"Có"| F --> G --> H
    E -->|"Không"| I --> B
~~~

### 11.1. Quy trình chi tiết

1. **Chọn đơn vị archive có ranh giới rõ:** bucket tháng/ngày hoặc partition đã đóng theo hợp đồng dữ liệu đến muộn. Không dùng “mọi dữ liệu cũ hơn now” mà thiếu mốc checkpoint ổn định.
2. **Đọc nguồn với snapshot/độ nhất quán phù hợp:** tránh một export bỏ sót dữ liệu đang thay đổi giữa các trang; nếu nguồn tiếp tục ghi, cần high-watermark hoặc cơ chế delta.
3. **Ghi file và manifest có định danh idempotent:** retry cùng batch không tạo hai bản archive mâu thuẫn; ghi vào đường dẫn tạm trước khi publish.
4. **Verify:** kiểm tra số record, checksum trên dữ liệu lưu, schema version, tính giải mã, sample lookup và quyền truy cập.
5. **Publish catalog có điều kiện:** chỉ trạng thái `READY` mới cho phép API chuyển đường đọc. Thao tác cập nhật catalog cần có quy tắc chống ghi đè version.
6. **Grace period rồi xóa online:** bảo đảm mọi reader đã chuyển sang archive hoặc đã có chính sách fallback.
7. **Đối soát định kỳ:** phát hiện bucket bị thiếu, dữ liệu archive hỏng, khóa giải mã không còn, event đến muộn và manifest không khớp.

Đừng giả định việc xuất thành công ra một file đã bảo đảm dữ liệu đọc được năm năm sau. Phải quản lý **định dạng, version schema/upcaster, khóa mã hóa, quyền, catalog và bài kiểm thử khôi phục định kỳ**.

### 11.2. Đường đọc thống nhất qua hot và cold

Một history API có thể phân luồng theo retention boundary:

~~~text
GET /devices/D-19/events?from=2026-08-01&to=2026-11-01

1. Validate tenant, device, range và số ngày tối đa.
2. Tách range thành:
   - Khoảng còn online: Cassandra hoặc MongoDB history.
   - Khoảng đã archive: catalog + batch/object reader.
3. Đọc từng nguồn với cursor/page size.
4. Merge theo (eventTime, eventId), deduplicate theo eventId nếu có vùng giao.
5. Trả trang kết quả và cursor có version/catalog boundary ổn định.
6. Nếu archive chưa READY hoặc có khoảng trống, trả lỗi/partial status
   theo hợp đồng; không âm thầm trả danh sách thiếu.
~~~

Cursor cần chứa đủ ngữ cảnh (phạm vi, vị trí nguồn, thứ tự, version catalog) và được ký/xác thực nếu đưa cho client. Không expose đường dẫn archive nội bộ hoặc cho người dùng lựa chọn tùy ý tenant khác.

## 12. Độ bền, backup và disaster recovery khác với truy vấn as-of

**RPO (Recovery Point Objective)** chỉ lượng dữ liệu có thể mất tối đa chấp nhận khi khôi phục; **RTO (Recovery Time Objective)** chỉ thời gian khôi phục mục tiêu. Cả hai cần được kiểm thử, không tự suy ra từ việc “database có replication”.

| Kỹ thuật | Chủ yếu giải quyết | Không tự giải quyết |
|---|---|---|
| Replication | Khả dụng/chịu lỗi theo mô hình và cấu hình | Lỗi xóa nhầm có thể nhân sang replica; không tự lưu version nghiệp vụ |
| Snapshot/backup | Khôi phục khi hỏng/mất dữ liệu | API tìm trạng thái tại bất kỳ thời điểm T; quyền truy cập lịch sử |
| Point-in-time recovery | Khôi phục về một mốc được hỗ trợ trong retention backup/log | Tra cứu nhanh nhiều mốc đồng thời; tái hiện ngữ nghĩa nghiệp vụ |
| Event/revision store | Đọc/tái dựng quá khứ theo hợp đồng | RPO/RTO của toàn hệ nếu bản thân store không được bảo vệ |
| Archive đã kiểm chứng | Retention dài hạn và đường truy xuất ít nóng | Query latency như database online; mã hóa/quyền tự động đúng |

Ví dụ MongoDB replica set có nhiều bản sao vẫn có thể đồng bộ một thao tác xóa nhầm; Cassandra RF=3 không bảo đảm hồi phục lịch sử đã hết TTL; Redis replication không biến cache thành audit log. Cần hệ backup/restore, kiểm tra độ bền và thiết kế lưu history **riêng nhưng phối hợp**.

### 12.1. RPO/RTO của lịch sử cũng cần đo

Nếu archive worker chạy mỗi đêm và dữ liệu online bị mất vào chiều tối trước khi batch được export, có thể mất phần lịch sử mới. Thiết kế phải chỉ ra dữ liệu đang nằm ở đâu trong cửa sổ này và backup/replication nào bảo vệ nó.

Test restore cần bảo đảm có thể dựng một snapshot cộng delta đầy đủ đến mốc yêu cầu. Đọc chỉ được sau khi khôi phục hàng giờ có thể chấp nhận cho kiểm toán offline, nhưng không đáp ứng API cần trả lịch sử trong 200 ms.

## 13. Xóa dữ liệu và quyền truy cập: retention không chỉ là TTL

### 13.1. Đường đi của một dữ liệu

Một bản ghi cá nhân có thể xuất hiện trong:

~~~text
MongoDB current + revisions
  -> Redis cache
  -> Cassandra query projection
  -> Neo4j relationships
  -> search index / object archive
  -> backups / snapshots / logs / traces
~~~

Khi thời hạn lưu kết thúc hoặc có yêu cầu xóa hợp lệ, chính sách phải quyết định cách xử lý **mỗi bản sao** và những ngoại lệ đã được phê duyệt. Việc xóa MongoDB document không tự xóa cache, graph, log hay archive. Cũng không được xóa dữ liệu đang phải giữ theo một nghĩa vụ áp dụng mà chưa có quyết định phù hợp.

### 13.2. Dọn dẹp phải có chứng cứ

Một job retention nên ghi:

- `policyVersion`, `dataClass`, `tenantId` hoặc phân vùng được phép xử lý.
- Ranh giới thời gian và lý do chọn bản ghi; trạng thái hold/exception.
- Số bản ghi được chọn, xuất archive, xác minh, xóa online, lỗi và số lần retry.
- Catalog archive và checksum/manifest liên quan.
- Checkpoint, thời điểm hoàn tất và bằng chứng đối soát theo chính sách log riêng.

**Không ghi lại toàn bộ nội dung nhạy cảm vào “log chứng minh xóa”**, vì làm vậy lại tạo bản sao cần xóa mới. Dùng định danh và metadata tối thiểu, có giới hạn lưu phù hợp.

Với xóa trên database có replication, compaction, TTL hoặc backup rotation, việc dữ liệu không còn trả về ở query không phải luôn đồng nghĩa byte đã được xóa vật lý khỏi mọi lớp. Lời hứa xóa phải mô tả đúng khả năng hệ thống và chu kỳ xử lý.

### 13.3. Archive phải giữ khả năng giải mã và thay đổi schema

Một file lưu lâu có thể không đọc được nếu:

- Key mã hóa bị hủy quá sớm hoặc không còn quyền giải mã.
- Định dạng cũ không còn thư viện reader tương thích.
- Enum/trường được đổi tên nhưng không có upcaster/migration.
- Data dictionary không định nghĩa đơn vị tiền, timezone hoặc phiên bản schema.
- Catalog bị xóa hoặc không biết partition nào chứa ID được truy vấn.

Vì vậy bài kiểm thử restore định kỳ phải **thực sự đọc và đối chiếu nội dung**, không chỉ kiểm tra file tồn tại.

## 14. Kiểm thử retention và khả năng đọc lịch sử

### 14.1. Ma trận thử nghiệm

| Kịch bản | Cách thử | Kết quả mong muốn |
|---|---|---|
| Ranh giới retention | Event trước/sau `expiresAt` một giây | Quyết định đủ điều kiện đúng theo policy; không kỳ vọng TTL xóa tức thời |
| MongoDB revision | Ghi version 7, 8; truy vấn `as-of` ở hai thời điểm | Đúng phiên bản tương ứng trong khoảng còn lưu |
| Bitemporal correction | Ngày sau ghi bản sửa hiệu lực từ ngày trước | Truy vấn “valid at” và “known at” trả khác nhau đúng hợp đồng |
| Redis cache expiry | Hết TTL toàn bộ key | API đọc lại nguồn gốc, không suy ra lịch sử biến mất |
| Cassandra bucket | Truy vấn xuyên 23:59:59–00:00:01 UTC | Không thiếu/nhân đôi event ở ranh giới |
| Cassandra late event | Event tháng 9 đến vào tháng 10 | Writer chọn đúng bucket và archive/cập nhật delta theo policy |
| Tombstone/compaction | Hết TTL trên lượng dữ liệu lớn | Quan sát disk/latency/repair; không giả định xóa vật lý ngay |
| Neo4j temporal | Role A có hiệu lực đến T, role B từ T | Truy vấn `as-of(T)` có đúng một role theo nửa khoảng mở |
| Archive giữa chừng lỗi | Upload thành công nhưng verify checksum fail | Không xóa nguồn online, batch retry idempotent |
| Xóa sau archive | Catalog READY, data online bị xóa | Query lịch sử định tuyến archive và vẫn trả dữ liệu đủ |
| Checkpoint bị thiếu | Một event giữa snapshot và mục tiêu bị thiếu | Báo lỗi tính toàn vẹn, không âm thầm trả trạng thái giả |
| Quyền & xóa | Tenant khác truy vấn lịch sử; yêu cầu xóa hợp lệ | Không lộ thông tin và quy trình xóa lan đến các bản sao thuộc phạm vi |
| Khôi phục | Dùng backup/manifest/reader cũ đã nâng cấp schema | Đọc được dữ liệu mẫu, đối chiếu checksum và số bản ghi |

### 14.2. Sử dụng đồng hồ kiểm soát trong test Java

Không nên làm test TTL bằng `Thread.sleep(30 ngày)`. Đối với logic tính `expiresAt` do ứng dụng sở hữu, inject `Clock` và kiểm tra thời điểm biên:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RetentionCalculator {
    private final Clock clock;
    private final Duration onlineRetention;

    public RetentionCalculator(Clock clock, Duration onlineRetention) {
        this.clock = Objects.requireNonNull(clock);
        if (onlineRetention == null || onlineRetention.isZero()
                || onlineRetention.isNegative()) {
            throw new IllegalArgumentException("retention must be positive");
        }
        this.onlineRetention = onlineRetention;
    }

    public Instant expiresAtForNewRecord() {
        return Instant.now(clock).plus(onlineRetention);
    }
}
~~~

Trong test, dùng `Clock.fixed(...)`, xác minh phép tính và mốc biên. Riêng các hành vi TTL/background expiration, compaction, restore và replica cần **integration test với database thật**; mock clock Java không thay đổi đồng hồ của MongoDB/Cassandra/Redis.

### 14.3. Theo dõi các chỉ số nào?

- Số event/document theo ngày, tenant và data class; tốc độ tăng dữ liệu online.
- Lag giữa `recordedAt` và `archivedAt`; số bucket chưa được archive trước khi đủ điều kiện TTL.
- Archive success/failure, checksum mismatch, số bản ghi thiếu/trùng và độ bao phủ catalog.
- `historical_query_latency` p95/p99, phần trăm truy vấn đi tới cold tier, số trang/bucket phải scan.
- Redis cache miss/eviction, Mongo TTL deletes/index health, Cassandra tombstone/compaction/partition size, Neo4j traversal/query plan.
- Dung lượng backup, kết quả kiểm thử restore, RPO/RTO thực đo và khả năng giải mã dữ liệu cũ.
- Số yêu cầu xóa, thời gian hoàn tất qua các bản sao và exception/hold theo quy trình phê duyệt.

Nếu archive chậm nhưng TTL tiếp tục xóa, cần có alert **trước thời điểm dữ liệu online trở thành không thể truy xuất**, hoặc dừng/điều chỉnh quy trình xóa theo chính sách được phê duyệt.

## 15. Bài tập thực hành và lời giải định hướng

### Bài tập 1 — TTL có thay thế lịch sử không?

Đơn hàng `O-108` được ghi đè trạng thái từ `PENDING` sang `PAID` trong MongoDB. Collection có TTL 90 ngày. Sau 60 ngày, API có thể truy vấn trạng thái `PENDING` ở ngày đầu không?

**Gợi ý:** Không nếu chưa từng lưu revision/event/snapshot phù hợp. TTL chỉ quyết định khả năng xóa bản ghi, không tạo phiên bản cũ. Cần thiết kế history store và giữ đủ dữ liệu để truy vấn.

### Bài tập 2 — Partition Cassandra quá lớn

Bảng `device_events` có partition key `device_id`, mỗi ngày ghi 2 triệu event, online giữ 30 ngày. `SELECT ... LIMIT 50` đã đủ để ngăn partition tăng không?

**Gợi ý:** Chưa. Chia bucket theo ngày/giờ tùy kích thước và lưu lượng thực tế, có thể thêm shard. TTL và compaction giúp retention nhưng vẫn phải đo tombstone, late arrival và khả năng đọc nhiều bucket. Giữ archive trước khi xóa nếu cần truy vấn quá 30 ngày.

### Bài tập 3 — Archive thiếu sự kiện đến muộn

Job xuất toàn bộ event có `event_time` tháng 9 vào ngày 01/10 rồi xóa Cassandra. Đến ngày 03/10, producer gửi event thực sự xảy ra ngày 30/9. Làm thế nào tránh thiếu lịch sử?

**Gợi ý:** Đặt grace window hoặc watermark dựa trên khả năng producer đến muộn; không chốt bucket khi chưa đủ điều kiện. Hoặc hỗ trợ archive delta/manifest version và đối soát late events. Tính bucket/retention dựa trên hợp đồng thống nhất.

### Bài tập 4 — Redis ZSET và retention

Mỗi người dùng có `ZSET recent-events` chứa event trong một năm. Cài `EXPIRE key 7 days` có nghĩa ZSET luôn giữ đúng “7 ngày sự kiện mới nhất” không?

**Gợi ý:** Không. `EXPIRE` xóa **toàn key** sau thời gian chờ và không tự lọc từng member theo event time. Dùng bounded time buckets hoặc `ZREMRANGEBYSCORE`/chiến lược trim riêng; lịch sử dài hạn phải nằm ở kho có thẩm quyền phù hợp.

### Bài tập 5 — Neo4j và as-of

Ứng dụng xóa cạnh `MEMBER_OF` khi người dùng rời nhóm. Một tháng sau cần trả lời “ai có quyền EDITOR lúc 10:00 ngày 01/10?”. Có thể trả lời trực tiếp từ graph hiện hành không?

**Gợi ý:** Không nếu đã xóa mọi dấu vết. Thiết kế versioned membership với `validFrom, validTo` hoặc sự kiện cấp/thu hồi quyền; giữ trong retention được phê duyệt, truy vấn theo nửa khoảng mở và bảo vệ các interval không chồng nhau.

### Bài tập 6 — Backup hay history API?

Sản phẩm yêu cầu nhân viên hỗ trợ tra trạng thái đơn tại bất kỳ ngày nào trong 2 năm với phản hồi dưới 1 giây. Hệ thống chỉ giữ backup mỗi đêm. Đã đáp ứng chưa?

**Gợi ý:** Chưa chứng minh được. Backup phục vụ phục hồi và có khoảng cách giữa các mốc; restore có thể lâu và không thuận tiện cho query tức thời. Cần history index/revision/event store hoặc archive reader đáp ứng SLA và quyền truy cập, có kiểm thử thực tế.

### Bài tập 7 — Xóa dữ liệu cá nhân

Đã xóa profile trong MongoDB, nhưng Redis, Neo4j, Cassandra và archive còn bản sao. Có thể thông báo “đã xóa hoàn toàn” không?

**Gợi ý:** Không. Phải rà soát toàn bộ hệ lưu trữ, retention/hold, replication, backup và log; thực thi xóa hoặc giới hạn theo chính sách được phê duyệt, ghi chứng cứ xử lý tối thiểu và dùng thông điệp chính xác về phạm vi/tiến độ.

## 16. Checklist thiết kế

Trước khi chốt cách lưu dữ liệu, hãy trả lời:

1. **Tại sao phải giữ?** Có nhu cầu sản phẩm, kiểm toán, đối soát hay khôi phục nào?
2. **Giữ bao lâu ở từng tầng?** Current, online history, cache, archive, backup và log có vòng đời riêng không?
3. **Lịch sử trả lời câu hỏi nào?** Danh sách event, state as-of, known-as-of, hay toàn bộ các thay đổi?
4. **Có đủ dữ liệu để dựng lại không?** Snapshot, event, schema version, thứ tự, ID và checksum có đầy đủ không?
5. **Ranh giới thời gian rõ chưa?** UTC, event vs ingest, nửa khoảng mở, dữ liệu đến muộn và thời điểm xóa?
6. **Index/partition phục vụ query nào?** Có tránh scan toàn bộ document, ZSET, Cassandra partition hoặc graph?
7. **TTL có xóa dữ liệu cần giữ không?** Chỉ đặt TTL sau khi hiểu đường archive và khả năng đọc sau khi hết hạn.
8. **Archive có đọc lại được không?** Manifest, catalog, checksum, encryption key, upcaster và test restore?
9. **Xóa và quyền có lan hết không?** Cache, projection, graph, archive, backup và log được quản lý như thế nào?
10. **Đã kiểm thử thất bại giữa copy–verify–delete chưa?** Có giữ nguồn khi archive hỏng, khôi phục idempotent và báo thiếu dữ liệu?

**Kết luận:** Thiết kế thời gian lưu không phải chỉ chọn một con số TTL. Một hệ Java/NoSQL đáng tin cậy cần tách **trạng thái hiện tại**, **lịch sử có thứ tự**, **cache/projection**, **backup** và **archive có thể đọc được**. MongoDB hỗ trợ revision/index và TTL nền; Redis phù hợp cache với giới hạn rõ ràng; Cassandra cần bucket, TTL, compaction và quản lý tombstone; Neo4j cần mô hình quan hệ theo thời gian nếu muốn hỏi “ai liên quan với ai trong quá khứ”. Khi kết hợp bốn kho, hãy luôn xác định nguồn có thẩm quyền, retention contract, lộ trình archive và kiểm chứng khả năng đọc lịch sử **trước khi cho phép xóa bản online**.
