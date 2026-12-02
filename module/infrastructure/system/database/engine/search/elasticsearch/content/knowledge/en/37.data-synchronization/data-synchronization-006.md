# Đồng bộ thao tác xóa, tombstone và retention của sự kiện

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bạn học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Bài học thuộc chương **Đồng bộ dữ liệu**, tập trung vào việc truyền thao tác xóa từ hệ thống nguồn sang Elasticsearch, biểu diễn tombstone trong luồng CDC và thiết kế thời gian lưu sự kiện để hệ thống không giữ dữ liệu thừa hoặc vô tình làm sống lại document đã xóa.

Đồng bộ thao tác tạo và cập nhật thường được mô tả bằng cách ghi document mới vào index. Xóa phức tạp hơn: nếu nguồn xóa một hàng nhưng pipeline chỉ chuyển các bản ghi còn tồn tại, document cũ vẫn nằm trong Elasticsearch. Nếu pipeline gửi lệnh xóa nhưng sự kiện đó bị hết hạn, bị bỏ qua hoặc đến sai thứ tự, một bản cập nhật cũ có thể ghi lại document đã bị xóa.

Trong bài học này, cần phân biệt bốn khái niệm:

1. **Delete event:** sự kiện nghiệp vụ/CDC cho biết một bản ghi nguồn đã bị xóa, thường chứa khóa và metadata nguồn.
2. **Kafka tombstone:** record có key và value null, được Kafka dùng để đánh dấu xóa một key trong topic compacted.
3. **Elasticsearch soft delete:** cơ chế nội bộ giữ lịch sử thao tác xóa gần đây để replica và cross-cluster replication có thể phát lại.
4. **Projection tombstone:** marker do ứng dụng lưu để ghi nhớ entity đã bị xóa và version nguồn, nhằm chặn event cũ làm document xuất hiện trở lại.

Các cơ chế này có mục đích và thời gian lưu khác nhau. Không thể dùng thời hạn của một cơ chế làm bảo đảm cho các cơ chế còn lại.

## 1. Vì sao thao tác xóa cần được đồng bộ riêng?

Giả sử bảng nguồn orders có đơn hàng O-1001. CDC đã gửi sự kiện tạo và cập nhật sang Kafka, consumer đã index document vào Elasticsearch. Sau đó người dùng xóa đơn hàng ở cơ sở dữ liệu.

Nếu connector không phát sự kiện xóa hoặc sink không xử lý sự kiện đó, Elasticsearch vẫn trả về O-1001 dù bản ghi nguồn không còn tồn tại. Đây là dữ liệu mồ côi trong projection.

~~~mermaid
flowchart LR
    DB["Cơ sở dữ liệu nguồn"] -->|"INSERT / UPDATE / DELETE"| CDC["CDC connector"]
    CDC --> K["Kafka topic"]
    K --> S["Sink consumer"]
    S --> ES["Elasticsearch index"]
    ES --> Q["Search API"]
~~~

Các tình huống thường gặp:

- Nguồn xóa hàng nhưng connector không capture delete.
- Delete event không có primary key nên sink không xác định được document ID.
- Sink bỏ qua record có value null vì serializer hoặc connector không hỗ trợ tombstone.
- Consumer đã ghi document nhưng chưa commit Kafka offset; sau restart, event được xử lý lại.
- Delete event đến trước một update cũ do pipeline xử lý song song.
- Kafka compacted topic đã loại tombstone trước khi consumer đang giữ state kịp đọc.
- CDC connector ngừng lâu hơn thời gian giữ WAL/binlog hoặc topic retention.
- Một lần reindex/snapshot chạy sau delete event nhưng chứa bản ghi cũ, làm document xuất hiện trở lại.

Thiết kế phải bảo đảm thao tác xóa có khóa ổn định, có thứ tự nguồn, được áp dụng idempotent và có thời gian lưu đủ cho mọi consumer cần xử lý.

## 2. Delete event trong CDC

CDC đọc transaction log của cơ sở dữ liệu để phát hiện thay đổi đã commit. Khi một hàng bị xóa, connector phát một change event với operation type dành cho delete.

Một event CDC thường cần các thông tin:

| Trường | Vai trò |
|---|---|
| op | Loại thao tác, ví dụ c, u, d, r trong Debezium |
| before | Giá trị hàng trước khi thay đổi; với delete thường chứa ít nhất primary key nếu cấu hình cho phép |
| after | Giá trị sau thay đổi; với delete là null |
| key | Khóa record trong Kafka, thường được tạo từ primary key |
| source | Metadata nguồn như connector, database, table, transaction và vị trí log |
| source.lsn, binlog position, GTID hoặc SCN | Vị trí/thứ tự thao tác trong transaction log, tùy connector và database |
| ts_ms hoặc timestamp tương ứng | Thời gian sự kiện, hữu ích để đo độ trễ nhưng không thay thế thứ tự log |

Tên trường và định dạng cụ thể phụ thuộc connector. Không giả định mọi database đều có lsn; MySQL có binlog file/position hoặc GTID, Oracle có SCN, còn PostgreSQL sử dụng LSN.

### 2.1. Ví dụ delete event của Debezium

Với PostgreSQL, một delete event có thể có cấu trúc rút gọn như sau:

~~~json
{
  "before": {
    "id": 1001
  },
  "after": null,
  "source": {
    "connector": "postgresql",
    "db": "commerce",
    "schema": "public",
    "table": "orders",
    "lsn": 46523128,
    "txId": 556,
    "ts_ms": 1559033904863
  },
  "op": "d",
  "ts_ms": 1559033904961
}
~~~

op có giá trị d biểu thị delete. after bằng null cho biết sau thao tác không còn hàng. before.id cung cấp khóa để sink xác định document cần xóa. source.lsn là metadata vị trí thay đổi trong WAL; source.ts_ms biểu thị thời điểm thay đổi ở database, còn payload.ts_ms là thời điểm connector xử lý event.

Nếu bảng không có primary key, cấu hình replica identity của PostgreSQL quyết định dữ liệu before có sẵn hay không. Với REPLICA IDENTITY DEFAULT, delete event có thể chỉ có primary key; với NOTHING, event có thể không có dữ liệu before. Nếu sink cần xác định document ID, phải thiết kế khóa phù hợp trước khi triển khai CDC.

### 2.2. Khóa event phải ổn định

Kafka partitioning thường dựa trên key. Với CDC, key nên biểu diễn định danh ổn định của hàng nguồn:

~~~json
{
  "id": 1001
}
~~~

Sink dùng cùng khóa để tạo Elasticsearch document ID:

~~~text
source primary key  -> Kafka record key -> Elasticsearch document ID
orders.id=1001      -> {"id":1001}      -> "1001"
~~~

Nếu create/update dùng một quy tắc ID còn delete dùng quy tắc khác, sink sẽ xóa nhầm document hoặc không xóa được document. Nếu dùng custom routing khi index, delete phải dùng đúng routing để đi tới shard chứa document.

### 2.3. Primary key thay đổi

Khi primary key của một hàng thay đổi, về mặt projection đây là hai thao tác:

1. Xóa document theo khóa cũ.
2. Tạo document theo khóa mới.

Debezium có thể phát delete event và tombstone cho key cũ, sau đó phát event tạo với key mới. Sink phải xử lý cả hai khóa. Không chỉ cập nhật document ID cũ nếu kiến trúc index dùng primary key làm Elasticsearch document ID.

### 2.4. Thứ tự event theo partition

Kafka bảo toàn thứ tự record trong cùng một partition, không tạo thứ tự toàn cục giữa các partition. Khi producer dùng cùng key và cùng partitioner, các event của một entity thường được gửi về cùng partition; consumer đọc partition đó theo thứ tự offset.

Không chia cùng một entity sang nhiều partition hoặc nhiều worker xử lý song song mà không có cơ chế sequence fence. Nếu thay đổi số partition của topic, phép ánh xạ key sang partition có thể thay đổi với record mới. Hãy có kế hoạch migration/drain và đối soát khi thay đổi partition count cho topic mà sink phụ thuộc vào thứ tự theo key.

## 3. Phân biệt delete event và Kafka tombstone

Một delete event có value chứa payload mô tả thao tác xóa. Kafka tombstone là một record riêng có cùng key nhưng value bằng null.

Ví dụ một chuỗi record cho orders.id=1001:

| Thứ tự | Kafka key | Kafka value | Ý nghĩa |
|---:|---|---|---|
| 1 | {"id":1001} | Payload op=c | Tạo bản ghi |
| 2 | {"id":1001} | Payload op=u | Cập nhật bản ghi |
| 3 | {"id":1001} | Payload op=d | Thông tin hàng đã bị xóa |
| 4 | {"id":1001} | null | Tombstone để compact key |

Delete event cung cấp ngữ nghĩa và metadata để ứng dụng xử lý. Tombstone null giúp Kafka log compaction xóa các record cũ có cùng key. Một sink có thể cần xử lý delete event để gọi Elasticsearch Delete API, đồng thời Kafka vẫn cần tombstone để compact state topic.

### 3.1. Debezium phát tombstone như thế nào?

Với nhiều connector Debezium, tombstones.on.delete mặc định là true. Khi nguồn xóa một hàng, connector phát delete event rồi phát tombstone có cùng key và value null.

Có thể tắt bằng cấu hình:

~~~json
{
  "tombstones.on.delete": "false"
}
~~~

Chỉ tắt khi mọi consumer và sink đã có hợp đồng xử lý delete event riêng, đồng thời topic không cần tombstone để log compaction xóa key cũ. Một số sink connector dựa vào tombstone để xóa bản ghi trong hệ thống đích. Nếu bỏ tombstone mà vẫn dùng compacted topic, các record cũ cùng key có thể không được dọn như mong muốn.

Nếu một sink không thể xử lý value null, cân nhắc dùng Single Message Transform có predicate để lọc tombstone ở đúng nhánh sink. Không tắt tombstone toàn connector chỉ vì một consumer cụ thể không chấp nhận null.

### 3.2. Tombstone không phải event nghiệp vụ đầy đủ

Tombstone không chứa before, source.lsn, transaction ID hay lý do xóa. Nó chỉ có key và null value. Nếu cần audit ai xóa, xóa lúc nào, lý do gì hoặc phải đồng bộ sang nhiều hệ thống, hãy xử lý delete event có payload trước khi tombstone bị compact.

Không dùng tombstone null làm nguồn audit hoặc lịch sử nghiệp vụ. Nếu cần lịch sử đầy đủ, lưu event trong topic append-only hoặc kho audit có retention riêng.

## 4. Log compaction và vòng đời tombstone trong Kafka

Kafka log compaction giữ lại trạng thái mới nhất của mỗi key trong một partition. Các record cũ có cùng key có thể bị loại bỏ khi log cleaner chạy. Một record có key và value null được xem là tombstone, đánh dấu key đó đã bị xóa khỏi trạng thái compacted.

~~~mermaid
flowchart TD
    A["key=1001, value=order v1"] --> B["key=1001, value=order v2"]
    B --> C["key=1001, value=delete event"]
    C --> D["key=1001, value=null"]
    D --> E["Log cleaner compact"]
    E --> F["Các value cũ của key 1001 bị loại"]
    F --> G["Tombstone được giữ tạm thời"]
    G --> H["Hết delete.retention.ms"]
    H --> I["Tombstone cũng được dọn"]
~~~

Compaction diễn ra nền và không đồng nghĩa mọi record bị xóa ngay khi producer gửi tombstone. Kafka giữ offset gốc của record; compaction loại record nhưng không đánh lại offset của các record còn lại.

### 4.1. Các cleanup policy

cleanup.policy quyết định Kafka giữ log theo thời gian/kích thước, compact theo key, hay kết hợp cả hai:

| Giá trị | Hành vi | Phù hợp |
|---|---|---|
| delete | Xóa segment cũ theo retention.ms hoặc retention.bytes | Event history có thời hạn |
| compact | Giữ trạng thái mới nhất theo key, dọn bản cũ và tombstone sau thời hạn | Topic phục vụ materialized state/cache |
| compact,delete | Vừa compact key, vừa xóa segment quá thời hạn/kích thước | State topic có giới hạn lưu trữ tổng thể |

Ví dụ tạo topic compacted:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create \
  --topic orders-state \
  --partitions 12 \
  --replication-factor 3 \
  --config cleanup.policy=compact \
  --config delete.retention.ms=172800000
~~~

Trong ví dụ, tombstone được giữ 2 ngày. Đây là cấu hình minh họa; giá trị thực tế phải dựa trên thời gian outage, tốc độ replay và thời gian một consumer cần để dựng lại state.

Kiểm tra cấu hình topic:

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders-state \
  --describe
~~~

### 4.2. delete.retention.ms

delete.retention.ms là thời gian giữ tombstone trên compacted topic. Giá trị mặc định hiện được tài liệu Kafka nêu là 86.400.000 ms, tương đương 24 giờ.

Tham số này có ý nghĩa vận hành quan trọng: một consumer đang dựng lại state từ đầu cần đi qua log đủ nhanh để nhìn thấy các tombstone trước khi chúng bị dọn. Nếu consumer stateful đã giữ document cũ và bị dừng lâu hơn thời hạn tombstone, khi chạy lại nó có thể bỏ lỡ thông báo xóa và giữ dữ liệu cũ.

Không chọn delete.retention.ms chỉ theo trung bình consumer lag. Cần tính:

- Thời gian phát hiện và khắc phục sự cố consumer.
- Thời gian khởi động lại và rebalance.
- Tốc độ đọc thực tế khi dựng state từ offset đầu.
- Kích thước topic và số partition.
- Tốc độ phát sinh event trong lúc replay.
- Thời gian dự phòng cho các lần retry hoặc snapshot chậm.

Nên đặt ngưỡng cảnh báo consumer lag thấp hơn đáng kể so với thời hạn tombstone. Khi consumer lag tiến sát ngưỡng, xử lý như một sự cố đồng bộ dữ liệu.

### 4.3. retention.ms và retention.bytes

retention.ms và retention.bytes kiểm soát việc xóa segment theo thời gian hoặc dung lượng trong policy delete. Chúng không đồng nghĩa với delete.retention.ms.

- retention.ms: thời gian tối đa lưu log segment trước khi đủ điều kiện xóa.
- retention.bytes: giới hạn kích thước log theo partition; khi vượt ngưỡng, segment cũ có thể bị xóa.
- delete.retention.ms: thời gian giữ marker tombstone trong log compacted.
- min.compaction.lag.ms: thời gian tối thiểu record phải nằm trong log trước khi đủ điều kiện compact.
- max.compaction.lag.ms: giới hạn thời gian record có thể nằm trong vùng chưa compact, chịu ảnh hưởng bởi hoạt động log cleaner.

Với compact,delete, một record có thể bị loại bởi compaction hoặc segment retention. Không dùng retention.ms làm bảo đảm rằng mọi consumer chắc chắn đã xử lý tombstone.

### 4.4. Compacted topic không phải event archive

Compaction giữ trạng thái cuối theo key, không giữ toàn bộ lịch sử. Ví dụ một key có 100 lần cập nhật, topic compacted có thể chỉ còn giá trị cuối cùng và tombstone trong thời gian giữ marker.

Nếu nghiệp vụ cần audit, phát lại toàn bộ lịch sử hoặc rebuild projection theo logic phiên bản mới, cần topic lịch sử hoặc kho archive riêng. Một thiết kế thường dùng:

| Topic | Policy | Nội dung |
|---|---|---|
| orders-events | delete với retention dài hoặc archive | Toàn bộ create/update/delete events |
| orders-state | compact | Giá trị cuối cùng theo order ID; tombstone xóa key |

Không dựa vào compacted topic để khôi phục mọi thay đổi đã xảy ra trong quá khứ.

## 5. Retention ở database nguồn và CDC connector

Kafka không phải lớp retention duy nhất. CDC connector thường đọc transaction log của database:

- PostgreSQL: WAL và logical replication slot.
- MySQL: binary log và GTID/binlog position.
- Oracle: redo log/SCN và cơ chế capture tương ứng.

Connector cần đọc được phần log bắt đầu từ offset đã lưu. Nếu nguồn xóa log trước khi connector đọc tới, connector không thể tự dựng lại các thay đổi đã mất chỉ bằng cách retry.

### 5.1. PostgreSQL WAL và replication slot

PostgreSQL logical replication slot giữ lại WAL cần thiết cho connector. Debezium lưu vị trí LSN đã xử lý và tiếp tục từ vị trí đó sau restart nếu replication slot và lịch sử vẫn còn.

Một số điểm cần theo dõi:

- confirmed_flush_lsn: vị trí connector đã xác nhận.
- restart_lsn: vị trí WAL cũ nhất mà slot có thể còn cần.
- Dung lượng WAL tăng liên tục khi connector lag hoặc không xác nhận tiến độ.
- Replication slot bị xóa hoặc mất state có thể khiến connector không thể tiếp tục từ offset cũ.

Nếu connector dừng lâu, WAL có thể tăng mạnh và làm đầy disk nguồn. Không tự ý xóa WAL hoặc replication slot để giải phóng dung lượng; thao tác đó có thể phá vỡ khả năng tiếp tục CDC.

### 5.2. Snapshot khi lịch sử nguồn không còn

Nếu connector không còn truy cập được vị trí log đã lưu, quy trình phục hồi thường cần tạo consistent snapshot mới rồi tiếp tục streaming. Snapshot phải được phối hợp với offset/LSN để không bỏ sót thay đổi phát sinh trong lúc chụp.

Trước khi snapshot lại:

1. Xác nhận database nguồn là source of truth.
2. Xác định connector offset và replication slot hiện tại.
3. Xác định projection Elasticsearch có thể dựng lại từ snapshot.
4. Xác định cách xử lý các delete đã xảy ra sau snapshot hoặc trong thời gian connector ngừng.
5. Chạy snapshot theo quy trình connector, sau đó tiếp tục streaming.
6. Đối soát số lượng và khóa document ở nguồn với Elasticsearch.

Không chỉ reset offset về earliest/latest rồi hy vọng dữ liệu tự khớp. Nếu log retention đã hết, một snapshot nhất quán hoặc quy trình rebuild là cần thiết.

## 6. Áp dụng delete event vào Elasticsearch

Sink consumer nhận event có key và op=d. Nó cần xác định index đích, document ID, routing và phiên bản nguồn nếu có.

### 6.1. Xóa một document theo ID

Ví dụ xóa đơn hàng O-1001:

~~~http
DELETE /orders/_doc/O-1001
~~~

Elasticsearch nhận delete operation trên primary shard và replicate thao tác tới các replica. Sau refresh, document không còn xuất hiện trong search. Việc document không còn searchable không có nghĩa mọi byte dữ liệu đã bị ghi đè tức thời trên disk.

Nếu document được index với custom routing, phải truyền cùng routing khi delete:

~~~http
DELETE /orders/_doc/O-1001?routing=customer-42
~~~

Nếu mapping đặt _routing là required mà request thiếu routing, Elasticsearch từ chối thao tác. Vì vậy routing là một phần của hợp đồng đồng bộ, giống như document ID.

### 6.2. Delete có optimistic concurrency control

Khi ứng dụng đọc document và sau đó xóa dựa trên trạng thái đã đọc, có thể dùng _seq_no và _primary_term để chỉ xóa nếu document chưa bị thay đổi:

~~~http
DELETE /orders/_doc/O-1001?if_seq_no=17&if_primary_term=3
~~~

Nếu document đã thay đổi sau lần đọc, Elasticsearch trả version conflict (HTTP 409). Consumer phải quyết định đọc lại, so sánh trạng thái nguồn hoặc gửi vào luồng xử lý lỗi. Không bỏ qua conflict rồi đánh dấu event đã xử lý nếu điều đó làm projection lệch nguồn.

_seq_no và _primary_term là token optimistic concurrency do Elasticsearch cấp. Chúng bảo vệ thao tác dựa trên phiên bản document tại đích; chúng không phải thứ tự event của database nguồn.

### 6.3. Versioning theo thứ tự nguồn

CDC cần ngăn event cũ ghi đè trạng thái mới. Nếu nguồn có một version tăng đơn điệu theo entity, có thể dùng external versioning của Elasticsearch:

~~~http
PUT /orders/_doc/O-1001?version=420&version_type=external
{
  "order_id": "O-1001",
  "status": "PAID",
  "source_version": 420
}
~~~

Với version_type=external, thao tác chỉ được chấp nhận khi version gửi lên cao hơn version hiện có. Đây là cách biến version nguồn thành hàng rào chống event cũ.

Delete API cũng hỗ trợ version và version type:

~~~http
DELETE /orders/_doc/O-1001?version=421&version_type=external
~~~

Chỉ sử dụng version nguồn nếu giá trị có thứ tự đáng tin cậy cho cùng một document. Timestamp hệ thống đơn thuần có thể bị lệch hoặc trùng; ưu tiên LSN/sequence/version được cấp bởi nguồn. Với nhiều partition hoặc database shard, cần xác định cách tạo thứ tự cho từng entity.

external_gte chấp nhận version bằng hoặc cao hơn. Đây là lựa chọn cho trường hợp đặc biệt; phải bảo đảm hai payload có cùng version là tương đương, nếu không payload đến sau có thể ghi đè dữ liệu đúng.

### 6.4. Bulk delete cho nhiều event

Nếu consumer xử lý nhiều delete event, dùng Bulk API để giảm round-trip:

~~~http
POST /_bulk
{"delete":{"_index":"orders","_id":"O-1001","version":421,"version_type":"external"}}
{"delete":{"_index":"orders","_id":"O-1002","version":308,"version_type":"external"}}
~~~

Bulk request dùng NDJSON: mỗi action nằm trên một dòng riêng. Với action delete, không có dòng source tiếp theo. Response bulk có items cho từng thao tác; HTTP 200 không có nghĩa mọi item đều thành công.

Consumer phải kiểm tra từng item:

- Thành công: ghi nhận event đã áp dụng.
- Version conflict: xác định event cũ, event cạnh tranh hoặc lỗi thứ tự.
- Lỗi mapping/authorization/index: chuyển sang retry có giới hạn hoặc dead-letter queue.
- Lỗi tạm thời/429: retry với exponential backoff và jitter.

Không commit offset cho cả batch nếu có item thất bại mà không có cơ chế lưu lại event lỗi. Nếu đã commit offset trước khi ghi Elasticsearch, lỗi có thể làm mất delete event.

## 7. Xóa bằng query và các giới hạn

Khi cần xóa nhiều document theo điều kiện, có thể dùng Delete By Query:

~~~http
POST /orders/_delete_by_query
{
  "query": {
    "term": {
      "customer_id": "C-42"
    }
  }
}
~~~

Delete By Query lấy snapshot index/data stream lúc bắt đầu, sau đó tìm các document khớp và xóa theo internal versioning. Nếu document thay đổi giữa snapshot và lúc delete, thao tác có thể gặp version conflict.

Các điểm cần biết:

- Delete By Query thực hiện nhiều search và bulk delete theo batch.
- Các batch đã xóa thành công vẫn giữ nguyên nếu batch sau lỗi; toàn bộ operation không rollback như transaction database.
- conflicts=abort dừng khi có version conflict; conflicts=proceed tiếp tục và đếm conflict.
- Có thể dùng requests_per_second để throttle.
- Có thể chạy bất đồng bộ với wait_for_completion=false, nhận task ID để theo dõi/cancel.
- Response cần được kiểm tra deleted, version_conflicts, failures và timed_out.

Không dùng Delete By Query cho mỗi delete event nếu đã biết document ID; Delete API theo ID thường đơn giản và hiệu quả hơn. Delete By Query phù hợp cho cleanup theo điều kiện hoặc xóa hàng loạt có kiểm soát.

## 8. Xóa document trong data stream

Elasticsearch data stream được thiết kế cho workload append-only. API không cho gửi DELETE-by-ID trực tiếp vào tên data stream. Nếu cần xóa một document:

1. Tìm document trong data stream.
2. Lấy tên backing index chứa document và document ID.
3. Gửi Delete API trực tiếp vào backing index; hoặc dùng Delete By Query trên data stream cho một tập document.

Ví dụ tìm document và lấy thông tin định danh:

~~~http
GET /orders-events/_search
{
  "seq_no_primary_term": true,
  "query": {
    "term": {
      "order_id": "O-1001"
    }
  }
}
~~~

Sau đó xóa ở backing index được trả về trong hit:

~~~http
DELETE /.ds-orders-events-2026.11.29-000001/_doc/O-1001
~~~

Tên backing index trên chỉ là ví dụ. Không tự dựng tên backing index từ timestamp; phải lấy _index thực tế từ search hit hoặc metadata của data stream.

Nếu dữ liệu là event log bất biến, cân nhắc giữ event delete như một record mới thay vì xóa event lịch sử. Data stream append-only phù hợp với event history; projection dạng current state thường phù hợp hơn với index/alias có khả năng update/delete theo ID.

## 9. Elasticsearch soft deletes và delete version metadata

Elasticsearch có hai cơ chế nội bộ dễ bị nhầm với tombstone CDC:

1. index.gc_deletes: thời gian giữ version metadata của document đã xóa để hỗ trợ các thao tác versioned/concurrent trong một khoảng ngắn.
2. Soft deletes và shard history retention leases: giữ operation history cần thiết để replica hoặc CCR có thể phát lại những thao tác đã bỏ lỡ.

### 9.1. index.gc_deletes

index.gc_deletes xác định thời gian version của document đã xóa còn khả dụng cho các thao tác versioned. Giá trị mặc định hiện được tài liệu Elasticsearch nêu là 60s.

Kiểm tra setting:

~~~http
GET /orders/_settings?include_defaults=true&filter_path=*.settings.index.gc_deletes,*.defaults.index.gc_deletes
~~~

Khoảng thời gian này không phải retention của Kafka tombstone, không phải thời gian lưu audit event và cũng không phải bảo đảm chống stale event vô thời hạn. Nếu một update cũ được phát lại sau khi metadata xóa đã bị dọn, document có thể được tạo lại nếu sink không có hàng rào version bền vững khác.

Không tăng index.gc_deletes một cách tùy tiện để thay thế event ledger. Hãy thiết kế version/tombstone ở tầng đồng bộ theo thời gian replay thực tế.

### 9.2. Soft deletes và retention lease

Ở tầng Lucene, Elasticsearch chỉ có thao tác index document hoặc delete document; update được thực hiện như xóa document cũ rồi index document mới. Để replica và CCR có thể replay các thao tác xóa, Elasticsearch giữ một số deletion history dưới dạng soft deletes.

Shard history retention lease theo dõi sequence number đầu tiên mà một shard copy còn cần. Khi replica/follower nhận operation, lease được tiến lên. Elasticsearch có thể dọn soft-deleted history khi không còn lease nào cần nó.

index.soft_deletes.retention_lease.period mặc định là 12h. Nếu một shard copy ngừng quá lâu và lease hết hạn, khi quay lại nó có thể phải recover bằng cách copy shard đầy đủ thay vì replay operation history.

Soft delete là chi tiết nội bộ của Elasticsearch. Nó không phải document tombstone để ứng dụng query, và không giữ nội dung xóa vô thời hạn.

## 10. Tránh hồi sinh document do event đến sai thứ tự

Một lỗi nghiêm trọng là stale update đến sau delete:

| Thứ tự nguồn | Event | Version |
|---|---|---:|
| 1 | Tạo đơn hàng | 40 |
| 2 | Cập nhật trạng thái | 41 |
| 3 | Xóa đơn hàng | 42 |

Nếu consumer áp dụng delete version 42 trước, sau đó nhận lại update version 41 do retry hoặc replay, update cũ có thể tạo lại document nếu sink không còn giữ version xóa.

### 10.1. Hàng rào version theo entity

Mỗi event cần có source version/position so sánh được cho cùng entity. Consumer chỉ áp dụng event có version mới hơn trạng thái đã ghi nhận.

~~~text
current_version = 42 (deleted)

incoming event v41 -> reject as stale
incoming event v42 -> duplicate; handle idempotently
incoming event v43 -> apply if source says entity exists again
~~~

Nếu nguồn tái tạo một entity cùng ID sau khi xóa, version mới phải lớn hơn tombstone version. Nếu ID có thể được tái sử dụng nhưng version reset về 1, cần thêm generation ID hoặc incarnation key để phân biệt entity cũ và mới.

### 10.2. Lưu tombstone bền vững ở projection

Khi cần chống replay dài hạn, có thể giữ một document tombstone riêng hoặc một version ledger:

~~~json
{
  "order_id": "O-1001",
  "deleted": true,
  "source_version": 421,
  "source_position": "0000002D/01A4F320",
  "deleted_at": "2026-11-29T10:15:00Z"
}
~~~

Tombstone này không phải document đơn hàng đang phục vụ truy vấn. Nó là marker tối thiểu để consumer biết entity đã bị xóa ở version nào. Có thể đặt trong index quản lý trạng thái xóa riêng hoặc giữ trong cùng index nhưng loại khỏi mọi query nghiệp vụ bằng filter.

Khi event cũ đến, so sánh source version với tombstone version và từ chối event cũ. Khi tombstone được purge, phải chắc chắn không còn nguồn replay nào có thể phát event cũ hơn; nếu replay từ archive không có giới hạn, cần giữ version ledger lâu dài hoặc có quy trình rebuild có snapshot.

### 10.3. Không nhầm _seq_no với source version

_seq_no và _primary_term do Elasticsearch cấp, dùng cho optimistic concurrency control ở index đích. Chúng không phản ánh thứ tự transaction trong database nguồn.

Nếu cần thứ tự CDC, dùng LSN/GTID/SCN hoặc source row version. Có thể dùng external versioning để đưa version nguồn vào Elasticsearch. Không lấy _seq_no của document cũ rồi coi nó là version mới của database.

## 11. Idempotency và xử lý at-least-once

Nhiều pipeline Kafka hoạt động theo at-least-once: một event có thể được gửi lại nếu consumer xử lý xong nhưng chưa commit offset. Vì vậy, sink phải idempotent.

Một delete event idempotent khi:

- Xóa cùng document ID nhiều lần vẫn đưa projection về trạng thái không tồn tại.
- Version cũ không thể ghi đè delete mới hơn.
- Event trùng được nhận diện bằng event ID/offset hoặc version.
- Consumer chỉ commit offset sau khi Elasticsearch đã xác nhận kết quả cần thiết.

Ví dụ thứ tự xử lý:

1. Đọc Kafka record.
2. Xác định key, operation và source version.
3. Kiểm tra event có cũ hơn trạng thái hiện tại không.
4. Gửi delete hoặc ghi tombstone/version ledger vào Elasticsearch.
5. Kiểm tra kết quả từng item.
6. Chỉ commit offset khi event đã được áp dụng hoặc được lưu vào cơ chế retry/DLQ có bảo đảm.

Không có transaction phân tán mặc định bao trùm Kafka offset và Elasticsearch write. Nếu Elasticsearch đã ghi thành công nhưng offset chưa commit, event có thể chạy lại. Đây là lý do idempotency và version fence quan trọng.

### 11.1. Retry có phân loại

| Kết quả sink | Xử lý |
|---|---|
| Delete thành công | Ghi nhận event đã áp dụng |
| Document đã không tồn tại | Có thể xem là trạng thái đích đã đạt nếu version fence không bị bỏ qua |
| Version conflict do event cũ | Ghi nhận stale event và bỏ qua theo chính sách |
| HTTP 429 hoặc lỗi mạng tạm thời | Retry exponential backoff, có jitter |
| Mapping/authorization/index sai | Dừng retry vô hạn; chuyển DLQ và cảnh báo |
| Bulk response có item lỗi | Chỉ retry item lỗi; không coi toàn batch thành công |

Một delete trả về not_found không nhất thiết là lỗi nghiệp vụ nếu mục tiêu là bảo đảm document không còn tồn tại. Tuy nhiên, không được dùng quy tắc này để bỏ qua version conflict hoặc ghi nhận event mới hơn sai thứ tự.

## 12. Retention cần được thiết kế theo từng lớp

Một pipeline CDC thường có nhiều lớp lưu trữ và thời hạn khác nhau:

| Lớp | Dữ liệu được giữ | Thời hạn cần tính |
|---|---|---|
| Database WAL/binlog/redo | Lịch sử nguồn chưa được connector xác nhận | Outage connector và thời gian bắt kịp |
| Kafka event topic | Lịch sử event hoặc state theo key | Thời gian replay/audit và tốc độ consumer |
| Kafka tombstone | Marker xóa key trong compacted topic | Thời gian consumer cần để nhận marker |
| Consumer offset | Vị trí đã xử lý theo partition | Phù hợp với chính sách replay |
| Elasticsearch soft-delete history | Operation history cho replica/CCR | Recovery window của shard copy |
| Elasticsearch delete version metadata | Version của document đã xóa | Cửa sổ concurrency ngắn |
| Projection tombstone/version ledger | Trạng thái đã xóa và source version | Max replay age hoặc thời hạn chống hồi sinh |
| Elasticsearch document/index | Dữ liệu đang phục vụ tìm kiếm | ILM/retention nghiệp vụ |
| Snapshot/backup | Bản sao phục hồi | Chính sách backup, legal hold và compliance |

Không nên có một giá trị retention 7 ngày áp dụng cho mọi lớp. Mỗi lớp bảo vệ một rủi ro khác nhau.

### 12.1. Tính cửa sổ replay

Một cách lập kế hoạch là xác định thời gian tối đa từ lúc event được ghi ở nguồn tới khi sink có thể áp dụng lại event cũ nhất:

~~~text
max_replay_window =
    max_source_outage
  + max_consumer_outage
  + snapshot_or_rebuild_time
  + operational_recovery_margin
~~~

Các retention cần liên quan:

- Source log phải giữ đủ lịch sử để CDC connector tiếp tục.
- Kafka event topic phải giữ đủ event cho consumer cần replay.
- Kafka tombstone phải còn tồn tại đủ lâu cho stateful consumer xử lý xóa.
- Projection tombstone/version ledger phải sống lâu hơn mọi đường replay có thể phát lại event cũ.

Đây là mô hình lập kế hoạch, không phải công thức SLA được hệ thống tự bảo đảm. Cần đo bằng thời gian recovery thực tế và tốc độ dữ liệu production.

### 12.2. Event history và current-state projection

Một topic lưu event history và một topic lưu trạng thái cuối có mục đích khác nhau:

- Event history ưu tiên khả năng audit/replay theo thời gian; retention thường dựa trên thời gian, dung lượng hoặc archive.
- Current-state topic ưu tiên dựng lại trạng thái cuối của từng key; compaction phù hợp, nhưng tombstone chỉ được giữ tạm thời.
- Elasticsearch search index thường là projection phục vụ đọc; có thể rebuild từ event history hoặc snapshot nguồn.

Nếu chỉ có compacted state topic, đừng giả định có thể khôi phục mọi event đã xảy ra trước đó. Nếu chỉ có event history với retention ngắn, đừng giả định có thể rebuild index sau outage dài.

## 13. Soft delete nghiệp vụ và hard delete

Không phải mọi hệ thống đều cần xóa vật lý ngay lập tức. Có hai cách phổ biến:

### 13.1. Soft delete

Nguồn cập nhật trạng thái:

~~~json
{
  "order_id": "O-1001",
  "status": "CANCELLED",
  "deleted": true,
  "deleted_at": "2026-11-29T10:15:00Z",
  "source_version": 421
}
~~~

Ưu điểm:

- Có thể giữ metadata xóa và version.
- Dễ khôi phục trong thời gian nghiệp vụ cho phép.
- Giúp ngăn event cũ ghi đè trạng thái deleted.
- Có thể dùng để audit hoặc đồng bộ trạng thái xóa sang nhiều projection.

Nhược điểm:

- Query phải luôn lọc deleted=false.
- Dữ liệu vẫn chiếm dung lượng và có thể lộ qua query thiếu filter.
- Cần quy trình purge sau thời hạn nghiệp vụ.
- Không đáp ứng yêu cầu xóa dữ liệu cá nhân nếu dữ liệu nhạy cảm vẫn còn trong document.

### 13.2. Hard delete

Sink gọi Delete API để document không còn xuất hiện trong index. Cách này phù hợp khi projection chỉ cần current state và không cần giữ marker trong cùng index.

Tuy nhiên, hard delete không tự giải quyết stale replay. Nếu cần chống hồi sinh, lưu source version/tombstone ở một nơi khác đủ lâu.

### 13.3. Chọn mô hình theo nghiệp vụ

| Yêu cầu | Cách tiếp cận |
|---|---|
| Chỉ cần document biến mất khỏi kết quả search | Hard delete |
| Cần giữ trạng thái xóa để lọc và đối soát | Soft delete |
| Cần chống stale replay lâu dài | Durable tombstone/version ledger |
| Cần audit toàn bộ thao tác xóa | Event history riêng, có retention |
| Cần xóa dữ liệu cá nhân theo yêu cầu | Propagate delete tới mọi projection, cache, bản sao và backup theo chính sách |

Soft delete không đồng nghĩa với xóa dữ liệu theo yêu cầu riêng tư. Nếu vẫn lưu PII trong tombstone hoặc event history, dữ liệu vẫn tồn tại và phải được quản lý theo chính sách xóa tương ứng.

## 14. Xóa dữ liệu trên nhiều projection

Một entity có thể xuất hiện ở nhiều hệ thống:

- Elasticsearch search index.
- Redis/cache.
- Data warehouse.
- Search suggestion index.
- Denormalized index của ứng dụng khác.
- Object storage hoặc materialized view.

Delete event cần được áp dụng cho mọi projection liên quan. Một sink thành công không có nghĩa toàn hệ thống đã xóa xong.

Nên quản lý trạng thái theo từng consumer/projection:

| Projection | Trạng thái event | Bằng chứng |
|---|---|---|
| Elasticsearch orders | Applied | Bulk item success hoặc version stale đã xử lý |
| Redis order-cache | Applied | Key invalidated |
| Analytics warehouse | Pending | Offset/partition chưa vượt event |
| Search suggestions | Failed | DLQ record và alert |

Nếu yêu cầu nghiệp vụ cần biết “đã xóa khỏi mọi nơi”, hãy có deletion workflow/acknowledgement riêng. Không dùng Kafka offset của một consumer để đại diện cho tiến độ của tất cả consumer group.

## 15. Race giữa snapshot, replay và delete event

Một kịch bản dễ gây hồi sinh:

1. Snapshot bắt đầu đọc nguồn khi order O-1001 còn tồn tại.
2. Nguồn xóa O-1001 và CDC phát delete event.
3. Delete event được sink áp dụng vào Elasticsearch.
4. Snapshot cũ tiếp tục và gửi lại document O-1001.
5. Elasticsearch lại chứa document đã xóa.

Để tránh:

- Dùng snapshot có consistent boundary và source offset/LSN rõ ràng.
- Chỉ phát snapshot record có version/position phù hợp.
- Xử lý snapshot và streaming theo quy tắc ordering của connector.
- Dùng source version để từ chối snapshot/update cũ hơn delete.
- Không cho một job backfill không có version fence ghi đè projection đang nhận CDC mới.

Debezium có cơ chế snapshot/streaming riêng và xử lý một số tình huống collision giữa snapshot READ và UPDATE/DELETE. Dù vậy, sink và custom backfill vẫn phải tuân thủ ordering contract của connector.

## 16. Truncate và xóa toàn bảng

TRUNCATE khác với hàng loạt delete theo từng row:

- Database có thể phát một truncate event riêng.
- Truncate event có thể không có key theo row.
- Với topic nhiều partition, không thể dựa vào ordering theo key row cho truncate và các event row-level.
- Connector có thể cấu hình bỏ qua truncate event.

Nếu nguồn truncate một bảng, sink phải có chính sách riêng:

1. Xóa toàn bộ index/projection tương ứng rồi rebuild.
2. Đổi alias sang index mới rỗng.
3. Chạy delete-by-query có kiểm soát.
4. Phát một control event mang phạm vi table và generation/version mới.

Không xử lý truncate như một tombstone cho một document. Đây là thao tác phạm vi toàn bảng và có thể ảnh hưởng nhiều partition.

## 17. Theo dõi retention và deletion lag

Một pipeline có thể không báo lỗi nhưng vẫn âm thầm bỏ lỡ delete event. Monitoring nên quan sát cả tiến độ lẫn thời gian còn lại trước khi dữ liệu lịch sử bị dọn.

### 17.1. Source database/CDC

- Connector state: RUNNING, PAUSED hoặc FAILED.
- Source lag theo thời gian.
- LSN/binlog position hiện tại và position đã xác nhận.
- Replication slot lag và WAL disk usage.
- Số delete event được capture.
- Snapshot đang chạy hay đã hoàn tất.
- Số lần restart, lỗi slot hoặc mất log history.

### 17.2. Kafka

- Consumer lag theo từng partition.
- Thời gian event cũ nhất chưa xử lý.
- So sánh lag với delete.retention.ms.
- Số tombstone nhận được và số tombstone bị bỏ qua.
- Log cleaner/compaction delay và uncleanable partitions.
- Topic retention/retention bytes.
- Dead-letter queue và retry count.

### 17.3. Elasticsearch

- Số delete operation thành công/thất bại.
- Bulk item failures và version conflicts.
- Tỷ lệ document còn tồn tại sau khi nguồn đã xóa.
- Tình trạng task Delete By Query.
- Index/alias/backing index đúng với event.
- Projection tombstone/version ledger đang giữ tới version nào.
- Refresh delay nếu ứng dụng yêu cầu read-after-delete.

### 17.4. Alert theo cửa sổ retention

Ví dụ ngưỡng vận hành:

| Mức | Điều kiện minh họa | Hành động |
|---|---|---|
| Warning | Consumer lag vượt 25% delete.retention.ms | Kiểm tra throughput và backlog |
| Critical | Lag vượt 50–75% cửa sổ tombstone | Tăng consumer capacity, giảm backlog |
| Incident | Lag vượt delete.retention.ms hoặc source log không còn | Dừng replay mù, đánh giá snapshot/rebuild và đối soát |
| Data integrity | Có stale update làm sống lại document đã xóa | Fence theo source version, tìm phạm vi ảnh hưởng và rebuild |

Các tỷ lệ trên chỉ là ví dụ để bắt đầu. Hãy chọn ngưỡng dựa trên thời gian phục hồi đã đo, không sao chép nguyên giá trị vào production.

## 18. Runbook khi consumer chậm hơn tombstone retention

Nếu consumer stateful bị dừng lâu hơn delete.retention.ms, có khả năng nó bỏ lỡ tombstone cần thiết. Trước khi khởi động lại:

1. Xác định consumer group, partition và offset cuối cùng đã commit.
2. Xác định delete.retention.ms và thời điểm tombstone có thể đã bị dọn.
3. Xác định consumer đang giữ state bên ngoài (Elasticsearch, cache, database) hay sẽ rebuild từ đầu.
4. Kiểm tra compacted topic đã compact key liên quan chưa.
5. Nếu state hiện hữu có thể giữ dữ liệu cũ, không chỉ resume và giả định mọi delete đã được nhận.
6. Chọn một trong hai cách: dựng lại state từ snapshot/compacted topic có tính nhất quán, hoặc chạy đối soát nguồn để phát lại delete thiếu.
7. Đối chiếu số lượng và khóa đã xóa.
8. Chỉ đưa consumer trở lại trạng thái bình thường sau khi xác nhận projection khớp.

Nếu source WAL/binlog cũng đã hết lịch sử, cần snapshot nguồn. Nếu event history đã hết retention, không thể tái dựng mọi thao tác đã mất; phải dùng snapshot hiện tại và đối soát.

## 19. Runbook khi Elasticsearch có document đã xóa nhưng bị sống lại

Khi phát hiện một document đã xóa xuất hiện trở lại:

1. Ghi nhận document ID, index, routing, timestamp và source key.
2. Xác định event create/update/delete gần nhất trong CDC topic hoặc archive.
3. So sánh source LSN/GTID/SCN/version và Kafka partition/offset.
4. Kiểm tra event có cùng key và cùng partition không.
5. Kiểm tra consumer commit offset trước hay sau khi ghi Elasticsearch.
6. Kiểm tra external versioning hoặc tombstone ledger có được áp dụng không.
7. Kiểm tra snapshot/backfill/reindex có ghi đè event delete không.
8. Đặt lại trạng thái projection theo source of truth và version mới nhất.
9. Tạo durable tombstone/version fence nếu hệ thống có thể replay event cũ.
10. Xác định các projection khác có cùng lỗi không và đối soát toàn bộ.

Không chỉ xóa document sống lại rồi đóng incident. Nếu không xử lý nguyên nhân ordering/retention, event cũ có thể tiếp tục tạo lại document.

## 20. Bài thực hành: đồng bộ delete event từ Kafka sang Elasticsearch

### Mục tiêu

Mô phỏng create/update/delete event, xử lý Kafka tombstone và áp dụng delete vào Elasticsearch. Sau đó thử consumer restart, replay và event sai thứ tự để kiểm tra khả năng chống hồi sinh.

### Chuẩn bị

- Kafka có topic orders-state với cleanup.policy=compact.
- Elasticsearch có index orders.
- Consumer có thể đọc record key/value, kể cả value null.
- Dữ liệu thử nghiệm có ID ổn định và source version tăng dần.
- Công cụ kiểm tra Kafka offset/consumer lag và Elasticsearch document.

### Bước 1: tạo document

Index một đơn hàng:

~~~http
PUT /orders/_doc/O-1001
{
  "order_id": "O-1001",
  "status": "CREATED",
  "source_version": 40
}
~~~

Kiểm tra:

~~~http
GET /orders/_doc/O-1001
~~~

### Bước 2: phát delete event

Kafka record key:

~~~json
{
  "order_id": "O-1001"
}
~~~

Kafka record value:

~~~json
{
  "op": "d",
  "before": {
    "order_id": "O-1001"
  },
  "after": null,
  "source": {
    "connector": "postgresql",
    "table": "orders",
    "lsn": 421,
    "ts_ms": 1795947300000
  },
  "source_version": 421
}
~~~

Consumer nhận op=d, lấy order_id từ key hoặc before, kiểm tra source version và xóa document:

~~~http
DELETE /orders/_doc/O-1001?version=421&version_type=external
~~~

### Bước 3: phát Kafka tombstone

Producer gửi record cùng key nhưng value null. Không gửi chuỗi "null" hoặc JSON object {}; Kafka tombstone là null payload thực sự.

Consumer có thể nhận tombstone sau delete event. Nếu delete event đã được xử lý, tombstone thường chỉ phục vụ compaction; nếu sink contract dùng tombstone để xóa projection, phải bảo đảm xử lý đúng theo version/offset và không làm mất metadata cần thiết.

### Bước 4: kiểm tra Elasticsearch

~~~http
GET /orders/_doc/O-1001
~~~

Kết quả mong đợi: document không còn tồn tại. Sau refresh, search cũng không trả document đó.

### Bước 5: mô phỏng event cũ đến muộn

Gửi lại update version 40:

~~~http
PUT /orders/_doc/O-1001?version=40&version_type=external
{
  "order_id": "O-1001",
  "status": "CREATED",
  "source_version": 40
}
~~~

Nếu version metadata của delete vẫn còn, Elasticsearch có thể từ chối version cũ. Nhưng không được dựa vào index.gc_deletes mặc định như một hàng rào dài hạn. Thử lại sau khi cửa sổ version metadata hết hạn trong môi trường lab riêng; xác nhận thiết kế có durable tombstone/version ledger để chặn replay cũ.

### Bước 6: kiểm tra retention

1. Xem cleanup.policy và delete.retention.ms của topic.
2. Tạm dừng consumer trong lab.
3. Phát create/update/delete/tombstone cho cùng key.
4. Cho log cleaner compact topic.
5. Khởi động lại consumer và quan sát record còn đọc được.
6. Thử một stateful consumer giữ dữ liệu cũ và mô phỏng lag vượt thời hạn tombstone.
7. Đối soát với snapshot nguồn để xác nhận state cuối.

Không dùng giá trị retention bằng 0 trên môi trường dùng chung. Bài lab có thể giảm retention trong một topic thử nghiệm cô lập để quan sát hành vi.

### Kết quả cần xác nhận

- Delete event có khóa và source version.
- Kafka tombstone dùng cùng key và null payload thực.
- Sink xóa đúng document ID và routing.
- Bulk/API errors được kiểm tra.
- Event trùng không làm sai trạng thái.
- Update cũ không làm sống lại document sau delete.
- Consumer lag được so sánh với delete.retention.ms.
- Quy trình snapshot/rebuild được xác định khi history không còn.

## 21. Ví dụ hợp đồng event tối thiểu cho hệ thống tự xây

Nếu không dùng Debezium envelope trực tiếp, có thể định nghĩa một event contract riêng:

~~~json
{
  "event_id": "evt-01JDX9K5Z8",
  "event_type": "order.deleted",
  "entity_type": "order",
  "entity_id": "O-1001",
  "source_version": 421,
  "source_position": "0000002D/01A4F320",
  "occurred_at": "2026-11-29T10:15:00Z",
  "schema_version": 1,
  "deleted": true,
  "metadata": {
    "database": "commerce",
    "table": "orders",
    "transaction_id": "tx-556"
  }
}
~~~

Các quy tắc của contract:

- event_id duy nhất để trace và deduplicate.
- entity_id ổn định, dùng làm Kafka key và Elasticsearch document ID.
- source_version tăng đơn điệu cho từng entity.
- source_position hỗ trợ audit và đối chiếu transaction log.
- occurred_at phục vụ quan sát, không thay thế version.
- schema_version giúp nâng cấp event format.
- Event delete không cần chứa PII hoặc toàn bộ payload đã xóa.

Nếu hệ thống cần giữ lịch sử, event delete có thể nằm trong topic append-only. Nếu cần state topic compacted, sau event delete phát tombstone null cùng key.

## 22. Bảo mật và giảm dữ liệu trong tombstone

Tombstone hoặc delete ledger thường tồn tại sau khi document phục vụ tìm kiếm đã bị xóa. Vì vậy:

- Chỉ lưu ID, version và metadata tối thiểu cần cho chống replay.
- Không chép toàn bộ document cũ vào tombstone nếu không có lý do nghiệp vụ.
- Không đưa email, số điện thoại, địa chỉ hoặc token vào key nếu ID nội bộ đủ dùng.
- Giới hạn quyền đọc event history và delete ledger.
- Bảo vệ Kafka topic, offset topic và dead-letter topic.
- Đảm bảo log ứng dụng không ghi toàn bộ payload nhạy cảm.
- Định nghĩa thời hạn purge cho event history, tombstone và backup.

Nếu có yêu cầu xóa dữ liệu cá nhân, phải xem xét mọi nơi có bản sao dữ liệu: index, cache, data lake, topic history, DLQ, snapshot và backup. Xóa một document trong Elasticsearch không tự động xóa các bản sao khác.

## 23. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Document nguồn đã xóa nhưng Elasticsearch còn | Connector không phát delete hoặc sink bỏ qua op=d | Kiểm tra connector config và consumer mapping |
| Delete event không có ID | Bảng thiếu primary key hoặc replica identity không cung cấp khóa | Thiết kế khóa ổn định; cấu hình replica identity phù hợp |
| Tombstone không tới sink | SMT/serializer/connector lọc value null | Kiểm tra pipeline và cấu hình tombstone của sink |
| Kafka compaction vẫn giữ record cũ | Thiếu tombstone cùng key hoặc log cleaner chưa compact | Kiểm tra key, cleanup.policy và log cleaner |
| Consumer không thấy tombstone | Lag vượt delete.retention.ms | Snapshot/rebuild hoặc đối soát và phát lại delete |
| Document sống lại sau replay | Event cũ đến sau delete; version fence không bền | Dùng source version và durable tombstone ledger |
| Delete API trả 409 | SeqNo/PrimaryTerm hoặc version không còn khớp | Đọc trạng thái mới nhất và áp dụng conflict policy |
| Delete nhầm shard/không tìm thấy | Thiếu hoặc sai routing | Dùng đúng routing đã index document |
| Bulk trả HTTP 200 nhưng có item lỗi | Bulk API báo lỗi theo từng item | Kiểm tra items, retry item phù hợp |
| Delete By Query dừng giữa chừng | Version conflict, timeout hoặc lỗi bulk batch | Đọc failures, quyết định conflicts=proceed và chạy lại phần còn lại |
| Connector không thể tiếp tục từ offset cũ | WAL/binlog hoặc replication slot không còn lịch sử | Snapshot lại và đối soát projection |
| WAL nguồn tăng liên tục | Connector lag, slot không được xác nhận hoặc thiếu heartbeat | Kiểm tra LSN/slot và heartbeat; không xóa WAL thủ công |
| Snapshot làm sống lại document | Snapshot record cũ ghi sau delete event | Dùng snapshot boundary và source version |
| Truncate không xóa toàn bộ projection | Truncate event bị bỏ qua hoặc không có row key | Xử lý control event ở phạm vi table và rebuild index |

## 24. Checklist vận hành

- [ ] Delete event chứa primary key hoặc định danh entity ổn định.
- [ ] Key Kafka giống khóa dùng để tạo Elasticsearch document ID.
- [ ] Nếu dùng custom routing, delete giữ đúng routing.
- [ ] CDC connector phát delete event cho mọi bảng cần đồng bộ.
- [ ] Tombstone được bật nếu compacted topic hoặc sink cần nó.
- [ ] Sink xử lý delete event và value null theo hợp đồng rõ ràng.
- [ ] Event có source version/position để xử lý thứ tự.
- [ ] Consumer áp dụng idempotent và commit offset sau khi sink xác nhận.
- [ ] Bulk response được kiểm tra từng item.
- [ ] delete.retention.ms lớn hơn cửa sổ phục hồi consumer đã đo.
- [ ] Source WAL/binlog retention đủ cho connector outage.
- [ ] Projection có cơ chế chống stale update sau delete.
- [ ] index.gc_deletes không bị nhầm là retention dài hạn.
- [ ] Soft-delete history và retention lease được hiểu đúng vai trò.
- [ ] Data stream deletion nhắm backing index hoặc Delete By Query.
- [ ] Snapshot/backfill tuân thủ source version.
- [ ] Có event history/archive nếu cần audit hoặc replay dài hạn.
- [ ] Có đối soát nguồn với mọi projection.
- [ ] Có runbook khi tombstone đã hết hạn.
- [ ] Có quy trình xóa dữ liệu trên cache, backup và hệ thống downstream.

## 25. Tài liệu tham khảo

- [Debezium PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html) — delete event, before/after, source LSN, tombstone, replica identity, WAL và replication slot.
- [Debezium: Applying transformations selectively](https://debezium.io/documentation/reference/stable/transformations/applying-transformations-selectively.html) — giữ/bỏ tombstone và yêu cầu retention cho sink.
- [Apache Kafka: Log compaction](https://kafka.apache.org/43/design/design/#log_compaction) — key, null payload, tombstone, compaction và bảo đảm consumer.
- [Apache Kafka: Topic configs](https://kafka.apache.org/43/configuration/topic-configs/) — cleanup.policy, delete.retention.ms, retention.ms và retention.bytes.
- [Elasticsearch Delete API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete) — delete document, routing, versioning và optimistic concurrency.
- [Elasticsearch Delete By Query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete-by-query) — snapshot, version conflict, batch, throttle và task.
- [Elasticsearch history retention settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/history-retention) — soft deletes và shard history retention lease.
- [Elasticsearch general index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules) — index.gc_deletes và các index settings.
- [Use a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/use-data-stream) — giới hạn delete trực tiếp và cách xóa qua backing index hoặc Delete By Query.

Tên field, cấu hình và hành vi có thể thay đổi theo phiên bản database, Debezium, Kafka và Elasticsearch. Trước khi thay đổi retention hoặc bật/tắt tombstone ở production, hãy đối chiếu tài liệu đúng phiên bản và diễn tập tình huống consumer outage/replay.
