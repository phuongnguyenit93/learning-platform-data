# Elasticsearch như mô hình đọc và vai trò của nguồn dữ liệu gốc

Trong nhiều hệ thống, Elasticsearch được dùng để tìm kiếm nhanh, lọc dữ liệu, xếp hạng kết quả và tổng hợp thông tin. Tuy nhiên, dữ liệu trong Elasticsearch thường được đồng bộ từ một hệ thống khác như PostgreSQL, MySQL, hệ thống đơn hàng hoặc nền tảng nghiệp vụ. Khi đó, cần xác định rõ hệ thống nào là **nguồn dữ liệu gốc (source of truth)** và Elasticsearch đang giữ **mô hình đọc (read model/projection)** phục vụ truy vấn.

Nếu không phân biệt hai vai trò này, ứng dụng dễ gặp các lỗi như ghi dữ liệu vào Elasticsearch rồi quên cập nhật cơ sở dữ liệu, dữ liệu tìm kiếm bị ghi đè bởi một sự kiện cũ, document đã xóa xuất hiện trở lại sau khi replay, hoặc một đợt rebuild làm mất các cập nhật mới. Thiết kế đồng bộ tốt phải xác định nơi sở hữu dữ liệu, cách phát sự kiện, cách áp dụng thay đổi theo thứ tự, cách phát hiện sai lệch và cách dựng lại read model khi cần.

## 1. Source of truth và read model là gì?

**Source of truth** là hệ thống có thẩm quyền đối với trạng thái nghiệp vụ. Nó chịu trách nhiệm xác nhận và lưu các thay đổi chính thức, ví dụ trạng thái thanh toán, số dư, quyền sở hữu đơn hàng hoặc hồ sơ khách hàng. Với một ứng dụng thương mại điện tử, cơ sở dữ liệu giao dịch thường là nguồn dữ liệu gốc của đơn hàng và thanh toán.

**Read model** là cấu trúc dữ liệu được tạo ra để phục vụ cách đọc cụ thể. Nó có thể tổng hợp nhiều bảng, sao chép một phần dữ liệu, làm phẳng quan hệ hoặc bổ sung trường phục vụ search. Elasticsearch thường đóng vai trò này: document được tối ưu cho truy vấn và có thể được xây dựng lại từ nguồn dữ liệu gốc cùng các sự kiện cần thiết.

Ví dụ, cơ sở dữ liệu giao dịch có các bảng `orders`, `order_items`, `customers` và `payments`. Ứng dụng tìm kiếm đơn hàng có thể cần một document chứa tên khách hàng, trạng thái thanh toán, tổng tiền, danh sách sản phẩm và thời điểm đặt hàng. Một projection trong Elasticsearch gom các thông tin đó thành một document để truy vấn bằng một request.

| Khía cạnh | Nguồn dữ liệu gốc | Elasticsearch read model |
| --- | --- | --- |
| Vai trò | Sở hữu trạng thái nghiệp vụ chính thức | Phục vụ tìm kiếm, lọc, xếp hạng và tổng hợp |
| Quyết định ghi | Xác nhận command và quy tắc nghiệp vụ | Nhận projection từ luồng đồng bộ |
| Mô hình dữ liệu | Chuẩn hóa theo transaction và quan hệ | Thường denormalize theo truy vấn |
| Tính nhất quán | Transaction theo khả năng của nguồn | Thường eventual consistency và near-real-time search |
| Khi có sai lệch | Là căn cứ để xác định trạng thái đúng | Có thể rebuild hoặc replay để sửa |
| Vòng đời | Được bảo vệ như dữ liệu nghiệp vụ gốc | Có thể tạo lại nếu giữ đủ nguồn và lịch sử cần thiết |

Không phải mọi hệ thống đều dùng relational database làm source of truth. Nguồn gốc có thể là một service sở hữu dữ liệu, event store, object storage hoặc một nền tảng nghiệp vụ khác. Điều quan trọng là phải chỉ rõ chủ sở hữu của từng loại dữ liệu và quy trình nào có quyền thay đổi trạng thái chính thức.

## 2. Vì sao Elasticsearch thường là read model?

Elasticsearch được thiết kế để lập chỉ mục và tìm kiếm document trên nhiều shard. Nó hỗ trợ full-text search, filter, scoring, aggregation, vector search và các kiểu truy vấn phục vụ phân tích. Những đặc tính này phù hợp với read-heavy workload, nhưng không tự biến Elasticsearch thành nơi thích hợp để quản lý mọi transaction nghiệp vụ.

Một read model trong Elasticsearch có các lợi ích:

- **Tối ưu theo truy vấn:** document có thể chứa dữ liệu đã ghép từ nhiều nguồn, giảm số bước đọc khi phục vụ một màn hình hoặc API.
- **Tách tải đọc khỏi hệ thống ghi:** search traffic không cần truy vấn trực tiếp cơ sở dữ liệu transaction.
- **Tìm kiếm toàn văn:** analyzer, inverted index, relevance scoring và synonym phục vụ tìm kiếm văn bản.
- **Tổng hợp nhanh:** bucket/metric aggregations hỗ trợ dashboard và phân tích.
- **Nhiều projection:** cùng một nguồn có thể phát sinh read model riêng cho catalog, đơn hàng, khách hàng hoặc báo cáo.
- **Có thể rebuild:** khi mapping hoặc cấu trúc document thay đổi, có thể tạo index mới từ nguồn dữ liệu và chuyển alias sau khi kiểm tra.

Đổi lại, read model có thể trễ so với nguồn, nhận sự kiện trùng, sự kiện đến sai thứ tự hoặc thiếu một phần dữ liệu trong lúc pipeline gặp sự cố. Ứng dụng phải xác định độ trễ chấp nhận được và không dùng kết quả search cũ làm căn cứ duy nhất cho quyết định cần tính đúng tức thời.

## 3. Kiến trúc đồng bộ tổng quát

Một luồng đồng bộ phổ biến gồm hệ thống ghi, cơ chế phát thay đổi, bộ xử lý projection và Elasticsearch:

```mermaid
flowchart LR
    A[Command / Domain Service] --> B[(Source Database)]
    A --> C[(Outbox Table)]
    B --> C
    C --> D[CDC Connector]
    D --> E[Event Broker]
    E --> F[Projection Consumer]
    F --> G[Bulk / Index API]
    G --> H[(Elasticsearch Read Model)]
    H --> I[Search API / Read Service]
    B --> J[Reconciliation / Backfill]
    J --> F
```

Luồng này có thể triển khai bằng Debezium, Kafka Connect, Kafka hoặc một message broker khác. Với hệ thống nhỏ, có thể dùng transactional outbox kết hợp worker đọc bảng outbox. Với hệ thống có log-based CDC, connector đọc transaction log của database và phát change event.

Điểm quan trọng là thay đổi nghiệp vụ và thông điệp cần đồng bộ phải được ghi nhận một cách nguyên tử tại nguồn. Nếu ứng dụng commit database rồi gọi Elasticsearch trực tiếp, hai thao tác không nằm trong cùng transaction; một bên thành công và bên kia thất bại sẽ tạo sai lệch.

## 4. Quy tắc sở hữu dữ liệu và đường đi của command/query

Nên tách hai luồng:

- **Command/write path:** ứng dụng gửi command đến service sở hữu dữ liệu. Service xác thực quyền, kiểm tra quy tắc nghiệp vụ, ghi transaction vào source of truth và phát sự kiện thay đổi.
- **Query/read path:** ứng dụng tìm kiếm hoặc đọc dữ liệu đã được projection vào Elasticsearch. Read service có thể chấp nhận độ trễ đồng bộ theo freshness SLO.

Ví dụ người dùng đổi địa chỉ giao hàng:

1. API gọi Order Service hoặc Customer Service sở hữu địa chỉ.
2. Service kiểm tra các quy tắc nghiệp vụ thuộc phạm vi sở hữu và quyền thay đổi.
3. Database cập nhật địa chỉ cùng một bản ghi outbox trong cùng transaction.
4. CDC phát sự kiện `CustomerAddressChanged`.
5. Projection consumer cập nhật các document đơn hàng/catalog cần hiển thị địa chỉ mới.
6. Search API trả dữ liệu mới sau khi Elasticsearch refresh.

Nếu người dùng ngay lập tức cần xác nhận địa chỉ vừa lưu, write API nên trả kết quả từ source of truth hoặc trạng thái command. Không nên đọc lại Elasticsearch rồi giả định projection đã cập nhật ngay lập tức.

Chỉ cập nhật địa chỉ hiện tại trong các projection có ý nghĩa hiển thị địa chỉ hiện tại. Địa chỉ giao hàng đã chốt trong một đơn hàng lịch sử thường là snapshot nghiệp vụ tại thời điểm đặt hàng; không nên ghi đè nó chỉ vì hồ sơ khách hàng vừa đổi địa chỉ.

Với quyết định nhạy cảm như trừ tiền, giới hạn tồn kho, cấp quyền hoặc xác nhận thanh toán, service sở hữu dữ liệu phải kiểm tra source of truth. Elasticsearch có thể hỗ trợ tìm kiếm và hiển thị, nhưng projection trễ không đủ để bảo đảm invariant nghiệp vụ.

## 5. Mô hình document cho read model

Read model được thiết kế theo câu hỏi cần trả lời. Một document có thể gom nhiều thông tin để tránh join ở thời điểm search.

Ví dụ document đơn hàng:

```json
{
  "order_id": "ORD-2026-00125",
  "tenant_id": "shop-42",
  "customer": {
    "customer_id": "CUS-1008",
    "name": "Nguyen An"
  },
  "status": "PAID",
  "payment_status": "CAPTURED",
  "items": [
    {
      "product_id": "PRD-88",
      "name": "Wireless Keyboard",
      "quantity": 1,
      "unit_price": 850000
    }
  ],
  "total_amount": 850000,
  "currency": "VND",
  "created_at": "2026-11-29T08:30:00Z",
  "updated_at": "2026-11-29T09:02:15Z",
  "source_version": 17,
  "projection_version": 3
}
```

Một số nguyên tắc thiết kế:

- Dùng `_id` ổn định, thường lấy từ primary key hoặc business key đã được chuẩn hóa ở nguồn.
- Lưu `tenant_id` hoặc scope cần thiết để filter và bảo vệ dữ liệu đa tenant.
- Có timestamp nghiệp vụ và timestamp đồng bộ riêng nếu cần phân tích độ trễ.
- Lưu `source_version`, sequence hoặc revision đơn điệu để chống ghi đè bằng sự kiện cũ.
- Có `projection_version` hoặc schema version để phân biệt phiên bản cấu trúc document.
- Denormalize các trường thường được đọc cùng nhau, nhưng xác định rõ nguồn sở hữu từng trường.
- Chỉ đưa vào document dữ liệu cần cho use case; tránh sao chép bí mật hoặc dữ liệu cá nhân không cần thiết.

Một read model có thể chứa thông tin từ nhiều service. Khi đó, cần định nghĩa cách xử lý nếu một phần nguồn cập nhật trước phần còn lại. Có thể chấp nhận trạng thái kết hợp trong thời gian ngắn, dùng version theo từng aggregate hoặc tạo projection chỉ công bố khi đã nhận đủ các dependency cần thiết.

## 6. Chọn cơ chế đồng bộ

Không có một cơ chế phù hợp cho mọi workload. Chọn dựa trên độ trễ yêu cầu, volume, khả năng replay, độ phức tạp vận hành và yêu cầu audit.

| Cơ chế | Cách hoạt động | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| Dual write trực tiếp | Ứng dụng ghi DB rồi ghi Elasticsearch trong cùng request | Dễ bắt đầu, ít thành phần | Không nguyên tử giữa hai hệ thống; timeout/retry có thể gây lệch dữ liệu |
| Polling | Worker định kỳ đọc các row thay đổi theo `updated_at` hoặc watermark | Dễ triển khai, phù hợp volume nhỏ | Có thể bỏ sót nếu watermark không ổn định; polling tạo tải và cần xử lý overlap |
| Transactional outbox | Ghi domain state và event vào cùng transaction; worker/CDC phát event | Tránh mất event giữa commit và publish | Cần quản lý outbox, cleanup, retry và schema event |
| Log-based CDC | Đọc transaction log/binlog/WAL của database | Độ trễ thấp, lấy thay đổi ở tầng database | Cần connector, quyền replication, quản lý offset và schema evolution |
| Batch snapshot | Đọc toàn bộ hoặc một phần nguồn theo lịch và nạp lại | Hữu ích cho bootstrap, reconciliation và rebuild | Không phù hợp làm luồng duy nhất nếu cần freshness thấp |
| Event sourcing | Event log là nguồn trạng thái chính thức; projection consume event | Replay và tạo nhiều read model thuận tiện | Yêu cầu thiết kế event store và domain event ngay từ đầu |

### 6.1. Vì sao dual write dễ gây sai lệch?

Ví dụ ứng dụng thực hiện:

1. Commit cập nhật đơn hàng trong database.
2. Gọi Elasticsearch để cập nhật document.

Nếu bước 1 thành công nhưng bước 2 timeout, database đã đổi còn Elasticsearch chưa đổi. Nếu ứng dụng retry toàn bộ request, có thể lặp lại nghiệp vụ hoặc tạo một lần ghi khác. Nếu ghi Elasticsearch trước rồi database rollback, read model lại hiển thị trạng thái chưa được xác nhận.

Một distributed transaction có thể phối hợp nhiều hệ thống trong một số kiến trúc, nhưng thường phức tạp và không phải lựa chọn mặc định cho đồng bộ read model. Transactional outbox là cách phổ biến để bảo đảm sự kiện được lưu cùng transaction nguồn, sau đó publish bất đồng bộ.

## 7. Transactional outbox và CDC

Transactional outbox dùng một bảng event nằm trong cùng database với dữ liệu nghiệp vụ. Trong một transaction, service cập nhật aggregate và insert event vào outbox. Nếu transaction rollback, cả hai thay đổi đều rollback. Nếu commit, event vẫn tồn tại để worker hoặc CDC phát đi sau đó.

Ví dụ schema outbox đơn giản dưới đây dùng kiểu dữ liệu PostgreSQL (`UUID`, `JSONB`):

```sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(150) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMP NULL
);
```

Ví dụ transaction cập nhật đơn hàng và ghi event:

```sql
BEGIN;

WITH changed AS (
    UPDATE orders
    SET status = 'PAID',
        version = version + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE order_id = 'ORD-2026-00125'
    RETURNING order_id, version, total_amount
)
INSERT INTO outbox_event (
    event_id,
    aggregate_type,
    aggregate_id,
    aggregate_version,
    event_type,
    occurred_at,
    schema_version,
    payload
)
SELECT
    gen_random_uuid(),
    'Order',
    order_id,
    version,
    'OrderPaid',
    CURRENT_TIMESTAMP,
    1,
    jsonb_build_object(
        'order_id', order_id,
        'status', 'PAID',
        'total_amount', total_amount
    )
FROM changed;

COMMIT;
```

CTE `changed` trả về version vừa được tăng từ database và dùng chính version đó trong outbox event. Nếu câu `UPDATE` không tìm thấy order, `changed` không có dòng và không tạo event giả. Trong hệ thống thực tế, chỉ phát `OrderPaid` sau khi transaction đã xác nhận đủ điều kiện thanh toán theo quy tắc nghiệp vụ.

Worker hoặc CDC connector đọc outbox rồi publish event đến broker. Với Debezium, Outbox Event Router có thể dùng `event_id` làm message header để hỗ trợ deduplication, `aggregate_id` làm message key để các event cùng aggregate đi vào cùng Kafka partition, từ đó giữ thứ tự trong partition. Cần kiểm tra cấu hình connector, topic partitioning và consumer concurrency để không phá thứ tự sau khi nhận message.

### 7.1. Event contract cần có gì?

Một event nên chứa đủ metadata để consumer xử lý độc lập:

```json
{
  "event_id": "7d3c5e1c-4d27-4df7-9a0a-3f72d75b8a11",
  "event_type": "OrderPaid",
  "aggregate_type": "Order",
  "aggregate_id": "ORD-2026-00125",
  "aggregate_version": 17,
  "schema_version": 1,
  "occurred_at": "2026-11-29T09:02:15Z",
  "tenant_id": "shop-42",
  "payload": {
    "order_id": "ORD-2026-00125",
    "status": "PAID",
    "payment_status": "CAPTURED",
    "total_amount": 850000,
    "currency": "VND"
  }
}
```

Ý nghĩa của các trường:

- `event_id`: định danh duy nhất để nhận diện event và hỗ trợ deduplication.
- `aggregate_id`: khóa của đối tượng nghiệp vụ; thường dùng làm message key để giữ thứ tự theo aggregate.
- `aggregate_version`: version đơn điệu của trạng thái aggregate hoặc projection; dùng để từ chối sự kiện cũ.
- `schema_version`: phiên bản contract để consumer xử lý thay đổi schema.
- `occurred_at`: thời điểm nghiệp vụ xảy ra, không nhất thiết là thời điểm consumer nhận được event.
- `tenant_id`: phạm vi sở hữu dữ liệu nếu hệ thống multi-tenant.
- `payload`: dữ liệu hoặc thông tin đủ để dựng projection.

Không dùng timestamp đơn thuần làm version nếu đồng hồ có thể lệch hoặc nhiều event có cùng độ phân giải thời gian. Sequence/version do nguồn dữ liệu tạo ra đáng tin cậy hơn.

### 7.2. Event đầy đủ hay event chỉ chứa ID?

Hai kiểu event thường gặp:

- **State-carrying event:** chứa các trường cần để cập nhật projection. Consumer có thể xử lý mà không phải đọc lại source database.
- **Notification event:** chỉ thông báo entity thay đổi và mang ID/version. Consumer phải đọc lại nguồn để lấy trạng thái mới nhất.

State-carrying event giảm số lần gọi nguồn nhưng cần quản lý payload, schema và quyền riêng tư. Notification event giữ payload nhỏ và giảm sao chép dữ liệu, nhưng tạo thêm tải đọc và có thể gặp race nếu consumer đọc trạng thái mới hơn event đang xử lý. Có thể kết hợp cả hai tùy use case.

## 8. Bootstrap: nạp dữ liệu ban đầu trước khi chạy CDC

Khi tạo read model mới, cần nạp dữ liệu hiện có và tiếp tục nhận thay đổi mới mà không tạo khoảng trống. Một quy trình bootstrap an toàn cần có checkpoint/offset xác định ranh giới giữa snapshot ban đầu và event stream.

Một cách triển khai tổng quát:

1. Chọn một snapshot nhất quán của source database và ghi nhận log position/CDC offset tương ứng.
2. Nạp các record từ snapshot vào Elasticsearch bằng bulk indexing.
3. Consumer bắt đầu xử lý các event sau checkpoint đã xác định.
4. Nếu snapshot và CDC có vùng overlap, dùng aggregate version để event cũ không ghi đè projection mới.
5. Đối chiếu số lượng record, watermark và một tập ID đại diện.
6. Chỉ mở read traffic sau khi lag và chất lượng dữ liệu đạt tiêu chí.

Với connector hỗ trợ initial snapshot cùng log-based CDC, dùng cơ chế snapshot/offset do connector quản lý thay vì tự ghép hai luồng không có checkpoint. Nếu tự xây dựng, cần chứng minh rằng không có thay đổi nào bị mất giữa thời điểm đọc snapshot và thời điểm bắt đầu stream.

## 9. Idempotency: xử lý event trùng an toàn

Message broker và CDC pipeline thường được thiết kế để có thể giao lại event khi consumer restart, mất acknowledgement hoặc retry. Vì vậy, hãy giả định một event có thể được nhận nhiều lần. Không dựa vào giả định “mỗi event chỉ đến đúng một lần” cho tính đúng của projection.

Các cách xây dựng idempotency:

- Dùng document `_id` ổn định từ source primary key hoặc aggregate ID.
- Lưu `event_id` đã xử lý nếu cần deduplicate ở consumer hoặc side effect khác.
- Dùng `aggregate_version`/source version để loại event cũ.
- Xây projection theo kiểu replace-state khi event mang trạng thái đầy đủ, thay vì cộng/trừ mù quáng.
- Với phép cộng dồn, cần lưu event ID hoặc sequence đã áp dụng để không cộng cùng event hai lần.

Ví dụ hai lần nhận cùng event `OrderPaid` với aggregate version 17 không được tạo hai document hoặc tăng tổng doanh thu hai lần. Nếu projection chỉ index trạng thái hiện tại của order theo `_id = order_id`, việc ghi lại cùng state/version có thể được xử lý bằng version check.

## 10. Thứ tự sự kiện và chống ghi đè dữ liệu cũ

Các event có thể đến sai thứ tự do retry, consumer concurrency, rebalance, nhiều partition hoặc các luồng xử lý song song. Nếu không có version guard, event `OrderUpdated` version 16 có thể ghi sau version 17 và làm read model lùi về trạng thái cũ.

Elasticsearch hỗ trợ external versioning. Khi gửi `version_type=external`, request chỉ được chấp nhận nếu version mới lớn hơn version đang lưu. Cơ chế này phù hợp khi source database quản lý một version/sequence đơn điệu cho mỗi entity.

Ví dụ index một projection theo source version:

```http
PUT orders-read-v1/_doc/ORD-2026-00125?version=17&version_type=external
{
  "order_id": "ORD-2026-00125",
  "status": "PAID",
  "total_amount": 850000,
  "source_version": 17
}
```

Nếu version 16 đến sau, Elasticsearch trả version conflict thay vì ghi đè version 17. Consumer cần phân biệt conflict do event cũ (có thể bỏ qua sau khi xác minh) với conflict do hai event cùng version nhưng payload khác nhau (cần cảnh báo hoặc điều tra contract).

`external_gte` cho phép version bằng hoặc lớn hơn version đang lưu. Chỉ dùng khi payload của cùng một version chắc chắn giống nhau hoặc khi semantics của pipeline yêu cầu ghi lại cùng version. Dùng sai có thể làm mất dữ liệu vì một payload cũ nhưng cùng version vẫn ghi đè payload mới.

### 10.1. Version phải đại diện cho điều gì?

Version cần tăng đơn điệu cho cùng một document/projection. Nếu một order phát ra nhiều event nhưng mỗi event dùng cùng `aggregate_version`, external versioning sẽ xem chúng là cùng một revision. Có thể dùng:

- Version trạng thái aggregate tăng sau mỗi transaction làm thay đổi projection.
- Source sequence hoặc commit sequence nếu phù hợp với phạm vi document.
- Một projection sequence riêng được tạo bởi service sở hữu read model.

Không dùng offset Kafka toàn topic làm version cho từng document nếu các event của nhiều aggregate xen kẽ và không cùng một thứ tự nghiệp vụ. Message key và partition giữ thứ tự tương đối theo aggregate; version guard bảo vệ thêm khi có replay hoặc nhiều đường ghi.

## 11. Delete, tombstone và nguy cơ document xuất hiện trở lại

Xóa dữ liệu cần được biểu diễn rõ trong event contract. Nếu consumer chỉ xử lý create/update mà bỏ qua delete, document đã xóa ở nguồn vẫn tồn tại trong Elasticsearch.

Ví dụ event xóa:

```json
{
  "event_id": "e4c55c43-5c3b-42a9-bba1-11d2d3d6e789",
  "event_type": "OrderDeleted",
  "aggregate_id": "ORD-2026-00125",
  "aggregate_version": 18,
  "occurred_at": "2026-11-29T10:00:00Z",
  "payload": {
    "order_id": "ORD-2026-00125",
    "deleted": true
  }
}
```

Có hai chiến lược thường dùng:

1. **Hard delete:** gửi Delete API với version/điều kiện phù hợp để loại document khỏi index.
2. **Soft delete/tombstone projection:** index một document trạng thái đã xóa với version mới, sau đó filter khỏi truy vấn thông thường hoặc cleanup theo chính sách.

Nếu document hiện có source version 17 và event xóa mang version 18, có thể dùng external versioning cho Delete API:

```http
DELETE orders-read-v1/_doc/ORD-2026-00125?version=18&version_type=external
```

Thao tác chỉ được chấp nhận khi version nguồn mới hơn version đang lưu. Nếu dùng custom routing khi index document, phải truyền cùng routing value khi xóa.

Hard delete đơn giản cho search nhưng Elasticsearch chỉ giữ thông tin version của deleted document trong khoảng thời gian `index.gc_deletes`. Nếu một event upsert cũ được replay sau khi delete tombstone đã hết thời gian giữ, document có thể được tạo lại nếu không còn cơ chế version guard khác. Với yêu cầu chống resurrection dài hạn, cân nhắc soft-delete/tombstone hoặc deletion ledger lưu version đã xóa ở nguồn/consumer.

Không xóa vĩnh viễn tombstone ngay khi vừa xử lý nếu pipeline còn khả năng replay event cũ. Thời gian giữ tombstone phải dài hơn khoảng replay/retention có thể xảy ra, hoặc consumer phải đối chiếu trạng thái xóa mới nhất từ source of truth.

### 11.1. Data stream có phù hợp cho entity mutable không?

Data stream được thiết kế chủ yếu cho dữ liệu time-series append-only như log, metric và event. Không thể gửi update/delete trực tiếp tới tên data stream như với index thông thường; thao tác thay đổi document phải nhắm backing index. Nếu thường xuyên cập nhật cùng một `_id` theo semantics last-write-wins, Elastic khuyến nghị cân nhắc index alias với write index.

Với projection của order/customer/product thường xuyên thay đổi, regular index hoặc index alias thường phù hợp hơn data stream. Với audit event, clickstream hoặc event history bất biến, data stream là lựa chọn tự nhiên hơn.

## 12. Bulk indexing và xử lý lỗi từng item

Projection consumer thường xử lý nhiều event theo batch để giảm overhead. Bulk API cho phép gửi nhiều thao tác trong một request, nhưng kết quả được trả riêng cho từng item. HTTP request có thể thành công trong khi một số item bên trong bị lỗi.

Ví dụ Bulk NDJSON có external version:

```http
POST _bulk
Content-Type: application/x-ndjson

{ "index": { "_index": "orders-read-v1", "_id": "ORD-2026-00125", "version": 17, "version_type": "external" } }
{ "order_id": "ORD-2026-00125", "status": "PAID", "source_version": 17 }
{ "index": { "_index": "orders-read-v1", "_id": "ORD-2026-00126", "version": 9, "version_type": "external" } }
{ "order_id": "ORD-2026-00126", "status": "PENDING", "source_version": 9 }
```

Consumer phải kiểm tra trường `errors` và kết quả từng item:

- `2xx`: thao tác đã được chấp nhận.
- `409 version_conflict_engine_exception`: có thể là event cũ hoặc cạnh tranh version; chỉ bỏ qua nếu đã xác minh version đang lưu mới hơn.
- `429` hoặc lỗi quá tải tạm thời: retry với exponential backoff và jitter.
- `400` mapping/parsing error: thường là lỗi dữ liệu hoặc schema; chuyển vào dead-letter queue sau khi ghi đủ context.
- `401/403`: lỗi credential hoặc privilege; cần xử lý cấu hình, không retry liên tục.
- `5xx`/network timeout: kết quả có thể chưa rõ; retry phải idempotent và có version guard.

Không đánh dấu cả batch thành công chỉ vì HTTP status là `200`. Cũng không retry vô hạn một item sai mapping vì nó có thể làm consumer kẹt tại cùng offset.

## 13. Retry, dead-letter queue và replay

Một pipeline cần phân biệt lỗi tạm thời và lỗi vĩnh viễn:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Transient | 429, node unavailable, network reset, timeout | Retry có giới hạn, exponential backoff và jitter |
| Version conflict cũ | Event version 15 đến sau version 17 | Xác minh version hiện tại rồi đánh dấu event stale đã xử lý |
| Schema/data error | Field sai kiểu, thiếu required field, parse lỗi | Gửi DLQ, lưu event gốc và lỗi, sửa projection/contract rồi replay |
| Authorization/config | 401/403, alias sai, index chưa tồn tại | Dừng hoặc pause consumer, sửa cấu hình, sau đó resume |
| Permanent business error | Entity bị loại theo chính sách hoặc event không hợp lệ | Đưa vào quarantine/DLQ và có owner quyết định xử lý |

Dead-letter record nên giữ event ID, aggregate ID, version, topic/partition/offset, thời điểm, lỗi Elasticsearch, số lần retry và payload gốc theo chính sách bảo mật. Cần có công cụ replay có kiểm soát, tránh gửi lại một lượng lớn event sai vào production mà không giới hạn tốc độ.

Offset chỉ nên được commit sau khi event đã được áp dụng thành công hoặc được đưa vào một trạng thái xử lý lỗi bền vững có thể khôi phục. Nếu commit offset trước khi ghi Elasticsearch và consumer crash, event có thể bị mất khỏi luồng xử lý. Nếu ghi Elasticsearch xong nhưng chưa commit offset, event có thể được giao lại; idempotency/versioning xử lý trường hợp này.

## 14. Eventual consistency và freshness contract

Sau khi source transaction commit, event phải đi qua outbox/CDC, broker, consumer, Bulk API và refresh cycle trước khi search nhìn thấy document mới. Vì vậy, thời điểm write API trả thành công không đồng nghĩa search index đã phản ánh thay đổi.

Độ trễ end-to-end có thể gồm:

`source commit → CDC capture → broker lag → consumer queue → bulk request → shard indexing → refresh → searchable`

Ứng dụng nên công bố freshness contract. Ví dụ: “95% thay đổi xuất hiện trong search trong vòng 5 giây; 99,9% trong vòng 30 giây”. Các con số cần dựa trên đo đạc và SLO của hệ thống.

### 14.1. Khi nào cần read-after-write?

Nếu một luồng người dùng vừa cập nhật dữ liệu rồi ngay lập tức mở trang tìm kiếm, có thể cần một cách xử lý rõ ràng:

- Trả trạng thái vừa lưu từ source service trong response write.
- Hiển thị trạng thái “đang đồng bộ” dựa trên event/projection watermark.
- Chờ consumer xử lý event cụ thể rồi mới báo projection đã sẵn sàng.
- Với request ghi Elasticsearch trực tiếp, có thể dùng refresh policy phù hợp như `wait_for` khi thật sự cần visibility, nhưng không bật refresh immediate cho mọi thao tác vì ảnh hưởng throughput.

Không dùng polling liên tục vào Elasticsearch để chờ một document xuất hiện mà không có timeout hoặc backoff. Nếu cần xác nhận projection theo event, nên có cơ chế acknowledgement/watermark rõ ràng.

### 14.2. Không dùng read model để quyết định invariant tức thời

Một đơn hàng có thể vừa chuyển sang `CANCELLED` ở database nhưng projection vẫn hiển thị `PAID` trong vài giây. Nếu luồng nghiệp vụ cho phép hoàn tiền hoặc giao hàng dựa trên trạng thái đó, service sở hữu order phải đọc trạng thái gốc và kiểm tra version/transaction trước khi hành động.

Elasticsearch phù hợp để tìm ứng viên hoặc hiển thị dữ liệu. Khi cần quyết định có tính ràng buộc, hãy xác nhận lại ở source of truth.

## 15. Rebuild read model khi mapping hoặc logic thay đổi

Khi mapping, analyzer, document schema hoặc business projection thay đổi, không phải lúc nào cũng có thể sửa trực tiếp index cũ. Một chiến lược phổ biến là tạo index version mới, backfill dữ liệu và chuyển alias sau khi xác minh.

Quy trình blue/green projection:

1. Tạo index mới `orders-read-v2` với mapping/settings/template mới.
2. Chọn snapshot/checkpoint nguồn và bắt đầu backfill dữ liệu vào v2.
3. Tiếp tục capture các event phát sinh sau checkpoint.
4. Áp dụng event vào v2 theo version để không ghi đè dữ liệu mới bằng snapshot cũ.
5. Đối soát document count, version, aggregate và query nghiệp vụ.
6. Chạy shadow queries hoặc so sánh kết quả giữa v1 và v2.
7. Chuyển alias đọc sang v2 bằng một thao tác aliases atomic.
8. Nếu có write alias, cập nhật đích ghi theo kế hoạch đồng bộ.
9. Theo dõi lỗi và latency sau cutover; giữ v1 trong khoảng rollback được phê duyệt.
10. Xóa index cũ sau khi hết thời gian rollback và hoàn tất kiểm tra.

Ví dụ chuyển read alias:

```http
POST _aliases?must_exist=true
{
  "actions": [
    { "remove": { "index": "orders-read-v1", "alias": "orders-read" } },
    { "add": { "index": "orders-read-v2", "alias": "orders-read" } }
  ]
}
```

Alias cho phép đổi index đích mà ứng dụng tiếp tục dùng một tên ổn định. Reindex API có thể copy document từ index/alias/data stream sang destination, nhưng không tự copy settings hoặc mappings từ nguồn; destination phải được chuẩn bị trước. Nếu backfill từ database thay vì `_reindex`, cần lưu checkpoint và replay CDC để không mất thay đổi trong lúc nạp dữ liệu.

### 15.1. Tránh khoảng trống giữa backfill và CDC

Không thực hiện “copy toàn bộ database xong rồi mới bật CDC” nếu database vẫn có ghi trong khoảng thời gian đó. Thay đổi phát sinh trong khoảng trống sẽ không có trong snapshot và cũng không nằm trong stream nếu offset bắt đầu quá muộn.

Hãy dùng một ranh giới snapshot/log position rõ ràng. Nếu không có công cụ đảm bảo snapshot và CDC liên tục, có thể tạm dừng ghi trong thời gian ngắn theo quy trình được chấp thuận, hoặc dùng watermark/overlap có version guard và reconciliation để chứng minh không mất thay đổi.

## 16. Reconciliation: phát hiện và sửa sai lệch

Event pipeline có thể báo thành công nhưng vẫn có sai lệch do bug mapping, event bị bỏ qua, DLQ chưa replay hoặc source record không phát event. Reconciliation là quá trình so sánh read model với nguồn dữ liệu gốc để phát hiện và sửa những chênh lệch đó.

Các chiến lược:

- **Count comparison:** so sánh số lượng record theo tenant, ngày hoặc trạng thái; hữu ích để phát hiện lệch lớn nhưng không chứng minh nội dung đúng.
- **Watermark comparison:** so sánh source version/sequence lớn nhất đã áp dụng với nguồn.
- **Sample verification:** chọn ngẫu nhiên hoặc theo nhóm ID, đọc source và Elasticsearch rồi so sánh field quan trọng.
- **Aggregate comparison:** so sánh tổng tiền, số đơn hàng, số lượng trạng thái hoặc checksum theo partition.
- **Full scan/rebuild:** dựng lại projection từ nguồn khi phát hiện sai lệch diện rộng.

Không chỉ so sánh `updated_at` vì đồng hồ, precision và late-arriving event có thể làm timestamp không phản ánh thứ tự chính xác. Dùng version/sequence nếu nguồn hỗ trợ.

Reconciliation phải có giới hạn tải để không làm quá tải database nguồn hoặc Elasticsearch. Có thể chạy theo tenant/date partition, rate limit và ghi nhận số record kiểm tra, mismatch, repaired và unresolved.

## 17. Schema evolution và tương thích event

Event và projection tồn tại lâu hơn một lần deploy. Producer và consumer có thể được nâng cấp ở thời điểm khác nhau; vì vậy, event contract cần chính sách tương thích.

Các nguyên tắc thường dùng:

- Thêm field optional với default rõ ràng thường dễ tương thích hơn đổi kiểu hoặc xóa field.
- Không đổi nghĩa của field hiện có mà giữ nguyên schema version.
- Consumer phải xử lý field không biết nếu contract cho phép mở rộng.
- Khi đổi cấu trúc lớn, tăng schema version và có mapper chuyển đổi.
- Giữ event cũ đủ lâu để replay hoặc lưu trữ theo chính sách audit.
- Mapping Elasticsearch phải tương thích với dữ liệu cũ và mới trong thời gian rolling deploy.
- Nếu một field đổi từ `long` sang `keyword`, tạo index mới và rebuild thay vì cố sửa type trực tiếp trên field đã có dữ liệu.

Với nhiều consumer, schema registry hoặc contract test giúp phát hiện thay đổi không tương thích trước khi publish. Producer không nên giả định mọi consumer đều deploy đồng thời.

## 18. Xử lý dữ liệu đến từ nhiều nguồn

Một projection có thể ghép order, customer, product và payment. Mỗi domain có source of truth riêng. Khi customer đổi tên, nhiều projection có thể cần cập nhật; khi product đổi giá, đơn hàng lịch sử có thể vẫn cần giữ giá tại thời điểm mua.

Trước khi đồng bộ, xác định:

- Service nào sở hữu từng field.
- Field nào là snapshot lịch sử, field nào là giá trị hiện tại.
- Event nào kích hoạt cập nhật projection.
- Có cần join dữ liệu tại consumer hay query từ nhiều read model.
- Nếu một nguồn tạm thời không khả dụng, projection giữ trạng thái cũ hay đánh dấu stale.
- Có cần version/checkpoint riêng cho từng nguồn.

Không cập nhật toàn bộ document bằng payload từ một nguồn nếu payload đó chỉ chứa một phần field. Có thể tạo projection consumer đọc lại trạng thái hợp nhất từ các source service, hoặc áp dụng patch có kiểm soát theo field ownership. Tránh việc event customer cũ ghi đè trạng thái order mới.

## 19. Monitoring cho data synchronization

Theo dõi cả pipeline và chất lượng read model. Một consumer không có lỗi nhưng bị lag 20 phút vẫn có thể vi phạm freshness SLO.

| Chỉ số | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| CDC capture lag | Độ trễ từ source commit đến lúc connector phát event | Tăng liên tục hoặc vượt ngưỡng freshness |
| Broker consumer lag | Khoảng cách giữa offset mới nhất và offset đã xử lý | Không giảm sau khi tải bình thường trở lại |
| Event age | Tuổi event khi consumer bắt đầu xử lý | p95/p99 vượt freshness SLO |
| Bulk latency | Thời gian ghi batch vào Elasticsearch | Tăng kéo dài hoặc có timeout |
| Item failure rate | Tỷ lệ bulk item thất bại | Tăng theo mapping, permission hoặc overload |
| Version conflict rate | Tỷ lệ event bị từ chối do version | Tăng bất thường hoặc có conflict cùng version |
| DLQ size/age | Số event lỗi chưa replay | Tăng hoặc event cũ vượt thời hạn xử lý |
| Projection freshness | Thời điểm/version mới nhất đã áp dụng | Chậm hơn nguồn quá giới hạn |
| Reconciliation mismatch | Số record hoặc aggregate lệch | Tăng theo partition/tenant |
| Document count drift | Chênh lệch số document giữa nguồn và read model | Tăng liên tục hoặc vượt tolerance |

Nên gắn `event_id`, `aggregate_id`, `aggregate_version`, topic/partition/offset, projection index và consumer instance vào log/tracing. Không ghi payload chứa dữ liệu nhạy cảm đầy đủ vào log nếu không cần thiết.

## 20. Bảo mật và quyền riêng tư khi tạo read model

Read model thường chứa bản sao dữ liệu từ nhiều hệ thống. Quyền đọc Elasticsearch vì vậy có thể mở ra nhiều dữ liệu hơn một màn hình hoặc API cụ thể cần.

- Chỉ index các field cần thiết cho truy vấn.
- Dùng role/index privilege, document-level security hoặc application-level tenant filter theo mô hình bảo mật đã thiết kế.
- Không coi filter do client tự gửi là ranh giới bảo mật; tenant scope phải được áp dụng ở server.
- Bảo vệ event broker, outbox, CDC connector và DLQ vì chúng có thể chứa payload nhạy cảm.
- Dùng TLS, secret manager và service account riêng cho từng consumer.
- Có quy trình xóa/ẩn dữ liệu cá nhân ở mọi projection liên quan khi nguồn phát lệnh xóa hợp lệ.
- Đặt retention cho outbox, event broker, DLQ và index phù hợp với nghĩa vụ pháp lý.
- Ghi audit log cho thao tác quản trị và truy cập dữ liệu nhạy cảm.

Nếu dữ liệu nguồn bị xóa vì yêu cầu pháp lý hoặc chính sách retention, cần lan truyền việc xóa đến mọi read model và bản sao có liên quan. Một snapshot Elasticsearch cũ hoặc event archive còn lưu payload có thể vẫn chứa dữ liệu đã xóa; retention và deletion policy phải bao quát cả các lớp đó.

## 21. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Ghi DB và Elasticsearch trực tiếp không có outbox | Một bên commit, bên kia thất bại | Transactional outbox hoặc CDC có checkpoint |
| Dùng Elasticsearch làm nơi xác nhận transaction nghiệp vụ | Quyết định dựa trên projection trễ hoặc thiếu dữ liệu | Command đi qua service sở hữu source of truth |
| Không có stable document ID | Retry tạo duplicate document | Dùng source primary key/aggregate ID |
| Không có version guard | Event cũ ghi đè trạng thái mới | External versioning hoặc OCC phù hợp |
| Dùng timestamp làm version duy nhất | Clock skew và precision gây sai thứ tự | Source sequence/aggregate version |
| Bỏ qua delete event | Document cũ tồn tại mãi | Tombstone/delete propagation và reconciliation |
| Commit broker offset trước khi ghi ES | Crash có thể làm mất event khỏi consumer | Commit sau khi apply hoặc lưu lỗi bền vững |
| Retry vô hạn lỗi mapping | Một event poison làm kẹt partition | DLQ, sửa contract và replay có kiểm soát |
| Rebuild không có checkpoint CDC | Mất thay đổi trong lúc backfill | Snapshot/log position và versioned replay |
| Dùng data stream cho entity update liên tục | Update/delete phức tạp qua backing indices | Regular index hoặc write alias cho mutable entity |
| Chỉ so sánh document count | Bỏ sót sai field hoặc nội dung | Version, sample, aggregate và checksum reconciliation |
| Sửa document trực tiếp trong ES | Projection lệch nguồn và bị ghi đè lần sync sau | Sửa ở source of truth rồi phát event |

## 22. Lab: xây dựng read model đơn hàng

Lab này minh họa luồng đồng bộ đơn hàng từ database sang Elasticsearch. Có thể dùng PostgreSQL, một worker đơn giản hoặc Kafka/Debezium tùy môi trường.

### Bước 1: Xác định nguồn dữ liệu gốc

Tạo bảng `orders` có `order_id`, `status`, `total_amount`, `updated_at` và `version`. Chỉ Order Service được quyền thay đổi các field nghiệp vụ của order.

### Bước 2: Tạo outbox

Tạo bảng `outbox_event` theo schema ở phần trên. Mỗi transaction thay đổi order tăng `version` và insert event cùng transaction.

### Bước 3: Tạo index read model

```http
PUT orders-read-v1
{
  "mappings": {
    "properties": {
      "order_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "total_amount": { "type": "long" },
      "updated_at": { "type": "date" },
      "source_version": { "type": "long" },
      "deleted": { "type": "boolean" }
    }
  }
}
```

### Bước 4: Áp dụng event có version

```http
PUT orders-read-v1/_doc/ORD-1001?version=4&version_type=external
{
  "order_id": "ORD-1001",
  "tenant_id": "shop-42",
  "status": "PAID",
  "total_amount": 850000,
  "updated_at": "2026-11-29T09:02:15Z",
  "source_version": 4,
  "deleted": false
}
```

### Bước 5: Gửi lại event cũ

Thử gửi cùng document với `version=3`. Elasticsearch phải từ chối vì version 3 nhỏ hơn version 4. Consumer cần ghi nhận đây là event stale sau khi xác nhận trạng thái hiện tại.

### Bước 6: Gửi event trùng

Gửi lại event version 4 với `version_type=external`. Request sẽ conflict vì version phải lớn hơn version hiện tại. Kiểm tra consumer không coi conflict stale này là lỗi cần retry vô hạn.

### Bước 7: Kiểm thử delete

Phát event `OrderDeleted` version 5. Thử hard delete có version hoặc index tombstone version 5. Sau đó replay event upsert version 4 và xác nhận document không quay lại trạng thái cũ.

### Bước 8: Kiểm tra freshness

Ghi timestamp source commit, event publish, consumer start, bulk completion và thời điểm document search được. Tính p50/p95/p99 end-to-end lag và so sánh với freshness SLO.

### Bước 9: Rebuild v2

Tạo `orders-read-v2`, backfill source state theo checkpoint, replay CDC mới hơn checkpoint, đối chiếu count/version và query mẫu.

### Bước 10: Cutover alias

Tạo alias `orders-read` trỏ v1, chạy test trên v2 rồi đổi alias bằng `_aliases` atomic action. Xác nhận ứng dụng không cần đổi tên index và rollback vẫn có thể thực hiện trong thời hạn đã thống nhất.

## 23. Troubleshooting

### Elasticsearch có document cũ dù database đã cập nhật

Kiểm tra CDC lag, consumer lag, DLQ, bulk item errors và refresh visibility. Tìm event theo aggregate ID/version. Nếu event mới đã được xử lý nhưng projection vẫn cũ, kiểm tra mapping, routing, index đích và version conflict.

### Document bị ghi lùi trạng thái

Kiểm tra consumer có xử lý song song cùng aggregate, event có aggregate version đơn điệu và Bulk action có external version hay không. Xác minh nguồn tạo version, không dùng timestamp không đáng tin cậy.

### Document đã xóa xuất hiện lại

Kiểm tra delete event, tombstone retention, DLQ/replay và các consumer khác còn gửi upsert không. Nếu hard-delete tombstone đã hết `index.gc_deletes`, cần đối chiếu deletion ledger hoặc source state trước khi chấp nhận upsert cũ.

### Số lượng document giữa source và Elasticsearch khác nhau

Phân nhóm theo tenant/time/status, so sánh source version và watermark, kiểm tra event bị lọt vào DLQ hoặc bị bỏ qua do filter. Count khác nhau không luôn là lỗi nếu projection cố ý lọc record; cần đối chiếu theo đúng projection contract.

### Bulk API trả HTTP 200 nhưng có document lỗi

Đọc `errors` và từng phần tử trong `items`. Retry chỉ item có lỗi tạm thời; lỗi mapping hoặc dữ liệu cần DLQ. Không retry cả batch nếu đã có item thành công mà không có idempotency/version guard.

### Rebuild v2 thiếu cập nhật mới

Kiểm tra snapshot/log checkpoint, consumer offset, thời điểm bắt đầu CDC và khoảng overlap. Dùng version guard để xử lý event overlap, chạy reconciliation trước cutover và không xóa v1 cho đến khi v2 được xác minh.

## 24. Checklist production

- [ ] Xác định source of truth và owner của từng field nghiệp vụ.
- [ ] Tách command/write path khỏi query/read path.
- [ ] Thiết kế document theo truy vấn, dùng stable `_id` và mapping có chủ đích.
- [ ] Chọn polling, outbox, CDC hoặc event sourcing theo yêu cầu freshness và khả năng vận hành.
- [ ] Nếu dùng outbox, ghi domain change và event trong cùng transaction.
- [ ] Event có event ID, aggregate ID, version/sequence, schema version và timestamp.
- [ ] Partition/key giữ thứ tự theo aggregate khi cần; consumer vẫn có version guard.
- [ ] Xử lý event trùng idempotent và không giả định exactly-once end-to-end.
- [ ] Dùng external versioning/OCC để ngăn event cũ ghi đè trạng thái mới.
- [ ] Có chiến lược delete/tombstone và chống resurrection khi replay.
- [ ] Kiểm tra từng bulk item; retry 429/network có backoff; lỗi vĩnh viễn vào DLQ.
- [ ] Commit offset sau khi apply hoặc lưu lỗi bền vững.
- [ ] Có bootstrap snapshot + CDC checkpoint không tạo khoảng trống.
- [ ] Định nghĩa eventual consistency và freshness SLO.
- [ ] Có reconciliation theo version, sample, aggregate hoặc checksum.
- [ ] Rebuild index mới và cutover alias có kế hoạch rollback.
- [ ] Theo dõi CDC lag, consumer lag, event age, bulk failures, DLQ và mismatch.
- [ ] Bảo vệ tenant scope, payload, secrets và yêu cầu xóa dữ liệu cá nhân.
- [ ] Không dùng Elasticsearch làm nơi xác nhận invariant nghiệp vụ cần tính đúng tức thời.

## Tài liệu tham khảo

- [Elastic Docs: The Elasticsearch data store](https://www.elastic.co/docs/manage-data/data-store)
- [Elastic Docs: Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams)
- [Elastic Docs: Manage time-series data without data streams](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/tutorial-time-series-without-data-streams)
- [Elastic API: Index a document and external versioning](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Elastic Docs: Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic API: Delete a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete)
- [Elastic Docs: Aliases and zero-downtime reindexing](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [Elastic API: Reindex documents](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-reindex)
- [Elastic Docs: Transform checkpoints](https://www.elastic.co/docs/explore-analyze/transforms/transform-checkpoints)
- [Debezium Docs: Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)

Elasticsearch read model có thể được tối ưu mạnh cho search, nhưng trạng thái nghiệp vụ chính thức vẫn phải có một chủ sở hữu rõ ràng. Khi thiết kế pipeline dựa trên outbox/CDC, version, idempotency, delete propagation, replay và reconciliation, đội ngũ có thể chấp nhận eventual consistency mà vẫn kiểm soát được tính đúng, khả năng phục hồi và độ mới của dữ liệu.
