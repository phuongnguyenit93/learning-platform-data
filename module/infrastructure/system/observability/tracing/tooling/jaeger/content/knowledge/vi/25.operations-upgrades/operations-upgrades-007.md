# Thay đổi schema kho dữ liệu, chỉ mục và các bước chuẩn bị

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này hướng dẫn chuẩn bị và thực hiện thay đổi schema của kho trace, mapping/index và cấu trúc dữ liệu liên quan khi vận hành Jaeger v2. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý span trong pipeline Collector rồi ghi vào storage được cấu hình. Khi backend thay đổi phiên bản, cần bổ sung thuộc tính để tìm kiếm, đổi kiểu trường, điều chỉnh index template hoặc chuyển sang storage cluster mới, thay đổi phải được lập kế hoạch như một migration dữ liệu có rủi ro về tính tương thích, độ sẵn sàng, dung lượng và khả năng rollback.

Không có một schema duy nhất áp dụng cho mọi Jaeger v2 deployment. Cấu trúc index, table, template, alias, partition và cách migration phụ thuộc storage backend, extension/plugin, phiên bản Jaeger, cấu hình và lịch sử nâng cấp. Không sao chép tên index hoặc lệnh migration từ một môi trường khác rồi mặc định chúng phù hợp. Trước khi thay đổi, phải xác định chính xác backend đang dùng, schema hiện tại, phiên bản writer/reader và cách Jaeger v2 truy cập dữ liệu.

## 1. Phân biệt các lớp schema trong hệ thống truy vết

Từ "schema" có thể chỉ nhiều lớp khác nhau. Cần xác định lớp nào thực sự thay đổi:

| Lớp | Thành phần | Ví dụ thay đổi |
|---|---|---|
| Telemetry data model | Resource, span, event, link và attributes theo OpenTelemetry | Bổ sung service.version, đổi semantic convention, thêm attribute |
| Storage schema | Document/table/record mà storage backend dùng để lưu trace | Thay cấu trúc document, column hoặc quan hệ dữ liệu |
| Index mapping/template | Kiểu field, analyzer, index settings và template | Đổi field từ text sang keyword, thêm mapping, thay shard/replica |
| Query schema/contract | Cách Query service tìm kiếm và đọc dữ liệu | Thay field được index, filter hoặc metadata cần thiết |
| Lifecycle/retention | Quy tắc rollover, TTL, deletion và tiering | Đổi index lifecycle policy hoặc thời gian lưu |
| Integration contract | Schema/protocol giữa Jaeger và storage adapter | Nâng version plugin, gRPC contract hoặc format record |

Thay đổi telemetry data model không tự động có nghĩa cần migration storage. Một attribute mới có thể được lưu trong span mà không cần index riêng; chỉ khi muốn tìm kiếm hoặc aggregate theo attribute đó, backend có thể cần mapping/index phù hợp. Ngược lại, đổi mapping của một field đã có dữ liệu có thể cần tạo index mới và reindex ngay cả khi ứng dụng không đổi payload.

Phân biệt ba thao tác:

- **Schema evolution:** producer bắt đầu phát thêm hoặc thay đổi trường dữ liệu.
- **Index evolution:** backend thay cách lưu, phân tích hoặc tìm kiếm trường.
- **Data migration:** dữ liệu cũ được chuyển đổi hoặc sao chép sang cấu trúc mới.

Một release có thể cần một, hai hoặc cả ba thao tác. Hãy ghi rõ phạm vi để không chạy migration dữ liệu khi chỉ cần thay cấu hình query, hoặc bỏ qua reindex khi mapping cũ không thể đáp ứng truy vấn mới.

## 2. Kiểm kê storage backend và đường ghi/đọc

Trước khi chuẩn bị migration, vẽ đường đi thực tế từ Jaeger v2 tới storage:

~~~text
OpenTelemetry SDK
       |
       | OTLP
       v
Jaeger v2 Collector pipeline
       |
       v
Trace exporter / storage adapter
       |
       +--> Elasticsearch / OpenSearch
       |
       +--> Cassandra hoặc backend khác
       |
       v
Jaeger Query service
       |
       v
Search, trace detail, service/operation metadata
~~~

Sơ đồ là khái quát; chỉ một số nhánh tương ứng với backend thực tế của deployment. Không phải mọi Jaeger v2 distribution đều đóng gói hoặc bật mọi storage extension. Một số kiến trúc còn có Kafka hoặc queue trung gian trước storage. Queue đó không thay thế schema của backend cuối cùng.

Ghi lại tối thiểu:

- Jaeger v2 version, image digest và distribution đang chạy.
- Storage backend, phiên bản server, topology và extension/plugin tương ứng.
- Cấu hình endpoint, database/index prefix, namespace và credential reference.
- Các index/table hiện có, template, mapping, alias, shard/replica hoặc partition.
- Thành phần nào ghi dữ liệu và thành phần nào đọc dữ liệu.
- Query service có dùng cùng storage adapter/version với writer không.
- Retention, rollover, snapshot, backup và lifecycle policy.
- Có consumer Kafka, persistent queue hoặc dual-write path nào không.

Đừng suy ra schema chỉ từ tên database hoặc index. Đọc cấu hình đang chạy và metadata trực tiếp từ backend theo quyền read-only trước khi lập kế hoạch.

## 3. Xác định vì sao cần thay đổi schema hoặc index

Mỗi migration cần một lý do có thể kiểm chứng. Các tình huống thường gặp:

- Nâng Jaeger hoặc storage integration lên phiên bản có schema yêu cầu mới.
- Bổ sung trường cần tìm kiếm, chẳng hạn service version hoặc thuộc tính vận hành đã chuẩn hóa.
- Sửa mapping sai kiểu khiến query/filter không hoạt động.
- Điều chỉnh analyzer, index settings, shard hoặc replica để đáp ứng tải.
- Thay đổi index naming, alias hoặc lifecycle để quản lý retention.
- Chuyển cluster, region hoặc storage backend.
- Loại bỏ field không còn được dùng hoặc chứa dữ liệu không nên lưu.
- Cập nhật schema table/column cho backend dạng wide-column/database.

Không nên migration chỉ vì một field mới xuất hiện trong span. Nếu field chỉ cần hiển thị khi mở trace, có thể lưu như attribute mà không cần index hóa. Index mọi attribute có thể làm tăng cardinality, mapping size và chi phí ghi/tìm kiếm.

Trước khi quyết định, mô tả rõ truy vấn hoặc lỗi hiện tại, kết quả mong muốn, dữ liệu cũ có cần chuyển đổi không và thành phần nào sẽ bị ảnh hưởng. Một migration không có tiêu chí thành công cụ thể rất khó xác nhận hoàn tất.

## 4. Kiểm tra tương thích giữa Jaeger v2, writer, reader và backend

Một thay đổi schema phải tương thích với mọi thành phần cùng đọc hoặc ghi dữ liệu trong thời gian chuyển tiếp. Trong rolling deployment, phiên bản cũ và mới có thể chạy đồng thời. Nếu phiên bản mới ghi field hoặc document mà reader cũ không hiểu, Query có thể lỗi hoặc trả kết quả không đầy đủ.

Lập ma trận tương thích:

| Thành phần | Phiên bản hiện tại | Phiên bản đích | Câu hỏi cần trả lời |
|---|---|---|---|
| Jaeger v2 Collector/writer | Ghi schema nào? | Ghi schema nào? | Payload và storage contract có thay đổi không? |
| Jaeger Query/reader | Đọc schema nào? | Đọc schema nào? | Reader mới có đọc được dữ liệu cũ không? |
| Storage extension/plugin | Contract/schema version | Contract/schema version | Client và server có tương thích không? |
| Backend cluster | Engine/version hiện tại | Engine/version đích | Mapping, index template hoặc CQL có thay đổi không? |
| Ingest buffer/consumer | Record format hiện tại | Record format đích | Message cũ có còn được consumer mới đọc không? |

Với Jaeger v2, cấu hình component và storage extension phụ thuộc distribution/release. Đọc release notes và hướng dẫn migration của đúng phiên bản; không mặc định migration từ Jaeger v1 sang v2 chỉ là đổi image. Nếu plugin hoặc schema có công cụ migration chính thức, ưu tiên quy trình được tài liệu của phiên bản đó hỗ trợ.

Khi không có cam kết tương thích, giả định writer mới và reader cũ có thể không tương thích cho tới khi kiểm thử chứng minh điều ngược lại. Dùng staging với dữ liệu đại diện và cùng phiên bản backend để kiểm tra trước.

## 5. Thu thập baseline trước khi thay đổi

Baseline giúp phân biệt lỗi do migration với biến động tải bình thường. Trước khi chạy, lưu lại:

- Số lượng index/table/partition và kích thước dữ liệu.
- Số trace/span hoặc ước lượng record theo khoảng thời gian.
- Mapping/template hiện tại và schema version nếu có.
- Shard/replica, cluster health, disk usage và compaction/indexing backlog.
- Ingest rate, write latency, write failures và rejected items.
- Query latency p50/p95/p99, error rate và kết quả của truy vấn mẫu.
- Consumer lag, queue depth và tuổi record cũ nhất nếu có buffer.
- Retention policy, index rollover state và thời gian lưu thực tế.

Chọn một tập truy vấn đại diện:

1. Liệt kê service và operation.
2. Tìm trace theo Trace ID.
3. Tìm trace theo service và time range.
4. Lọc theo một số tags/attributes đang được sử dụng.
5. Đọc trace có nhiều span, event và link.
6. Truy vấn dependency data nếu backend và cấu hình hỗ trợ.

Lưu kết quả, thời gian và số lượng record trả về. Sau migration, chạy lại cùng truy vấn để so sánh. Chỉ kiểm tra cluster health là chưa đủ; backend có thể xanh nhưng mapping mới làm Query không tìm được dữ liệu cũ.

## 6. Backup, snapshot và kiểm tra khả năng restore

Backup là điều kiện chuẩn bị trước migration có thể thay đổi hoặc xóa dữ liệu. Snapshot phải nhất quán với cơ chế backup của backend và bao gồm đúng index/table cần thiết. Với hệ thống có nhiều index liên quan, backup thiếu một nhóm metadata có thể khiến trace detail còn nhưng service/operation search hoặc dependency query không hoạt động đầy đủ.

Checklist backup:

- Xác định phạm vi index/table và metadata liên quan.
- Kiểm tra snapshot repository, quyền ghi và dung lượng.
- Chạy snapshot theo cơ chế được backend hỗ trợ.
- Xác nhận snapshot trạng thái hoàn tất và không có shard/partition bị bỏ qua.
- Ghi lại thời điểm, backend version, schema/template và retention policy.
- Thử restore vào môi trường cô lập.
- Chạy truy vấn mẫu trên dữ liệu đã restore.
- Xác định thời gian khôi phục (RTO) và lượng dữ liệu có thể mất (RPO).

Với Elasticsearch/OpenSearch, snapshot repository và trạng thái snapshot cần được kiểm tra theo API/version của cluster. Không copy trực tiếp thư mục data của node đang chạy như một phương pháp backup thông thường. Với Cassandra hoặc backend dạng database khác, dùng snapshot/backup theo công cụ và consistency model của chính backend.

Một snapshot "thành công" chưa đủ nếu chưa thử restore. Diễn tập khôi phục giúp phát hiện thiếu quyền, repository sai, version incompatibility hoặc thiếu schema metadata trước khi migration thật xảy ra.

## 7. Chuẩn bị thay đổi mapping và index template

Với Elasticsearch/OpenSearch, index mapping quy định kiểu dữ liệu và cách backend index/search field. Một số thay đổi mapping có thể thêm field mới, nhưng đổi kiểu của field đã có dữ liệu thường không thể thực hiện trực tiếp trên index hiện tại. Khi cần đổi kiểu hoặc analyzer, phương án thường là tạo index mới với mapping/template đúng rồi reindex dữ liệu.

Index template có thể áp dụng settings và mappings cho index mới. Trước khi thay template, kiểm tra:

- Template nào đang match index của Jaeger.
- Có template khác với priority/order cao hơn ghi đè không.
- Mapping mới có tương thích với document mà writer phát ra không.
- Field nào cần keyword, text, numeric, date hoặc nested/object mapping.
- Analyzer/normalizer có ảnh hưởng truy vấn hiện tại không.
- Shard/replica và refresh interval có phù hợp tải không.
- Index lifecycle policy có tiếp tục áp dụng cho index mới không.

Ví dụ cấu trúc mapping minh họa, không phải template mặc định của Jaeger:

~~~json
{
  "mappings": {
    "properties": {
      "service_name": { "type": "keyword" },
      "operation_name": { "type": "keyword" },
      "start_time": { "type": "date" },
      "duration_us": { "type": "long" },
      "attributes": { "type": "object", "enabled": false }
    }
  }
}
~~~

Field names và kiểu trong ví dụ chỉ minh họa nguyên tắc. Hãy dùng mapping do Jaeger storage integration của phiên bản đang chạy yêu cầu. Không áp dụng mapping mẫu này lên index thực nếu chưa đối chiếu document shape và query behavior.

Thay template thường chỉ ảnh hưởng index được tạo sau đó; nó không tự sửa mapping của index cũ. Do đó, phải xác định rõ migration chỉ áp dụng cho index tương lai hay cần chuyển dữ liệu lịch sử.

## 8. Reindex và chuyển đổi index an toàn

Khi mapping cũ không thể thay đổi tại chỗ, có thể tạo index đích rồi chuyển dữ liệu. Quy trình phổ biến với Elasticsearch/OpenSearch là:

1. Tạo index mới với mapping/settings đã kiểm tra.
2. Reindex dữ liệu cũ sang index mới.
3. Kiểm tra số document, lỗi chuyển đổi và field mapping.
4. Đồng bộ phần dữ liệu phát sinh trong thời gian reindex nếu cần.
5. Chuyển alias hoặc cấu hình reader/writer sang đích mới.
6. Theo dõi ingest và query sau chuyển đổi.
7. Chỉ xóa index cũ sau thời gian rollback đã định.

Ví dụ API reindex ở dạng khái niệm:

~~~json
POST /_reindex
{
  "source": { "index": "<source-index>" },
  "dest":   { "index": "<target-index>" }
}
~~~

Đây là payload minh họa; cần kiểm tra API, quyền và tùy chọn theo phiên bản backend. Reindex có thể tốn CPU, disk I/O và network, đồng thời cạnh tranh tài nguyên với ingest/query production. Thực hiện trong cửa sổ đã đánh giá tải, dùng throttling/slicing nếu backend hỗ trợ và theo dõi task cho tới khi hoàn tất.

Nếu ingest tiếp tục trong khi reindex, dữ liệu mới có thể không có trong index đích. Có thể tạm dừng ingest, dùng dual-write có kiểm soát, hoặc chạy một vòng catch-up theo timestamp/sequence nếu backend và integration hỗ trợ. Chọn cách nào phải dựa trên khả năng replay và semantics của writer; không giả định reindex tự đồng bộ các write phát sinh sau khi bắt đầu.

Alias swap có thể giúp chuyển reader sang index mới nhanh hơn, nhưng chỉ khi Jaeger storage integration được cấu hình dùng alias đó và writer/reader cùng hiểu quy ước alias. Không tự đổi alias nội bộ mà Jaeger không sử dụng. Kiểm tra alias hiện tại và hành vi rollover trước khi thay.

## 9. Thay đổi schema với Cassandra hoặc backend dạng bảng

Không áp dụng quy trình Elasticsearch reindex cho Cassandra. Với Cassandra, thay đổi thường liên quan CQL schema: tạo keyspace/table, thêm column, thay cấu trúc partition hoặc chuyển dữ liệu sang table mới. Những thay đổi có thể ảnh hưởng partition key, clustering key, write path và query pattern.

Các nguyên tắc:

- Kiểm tra CQL schema hiện tại và replication strategy.
- Xác định thay đổi có tương thích với writer/reader cũ không.
- Thêm schema theo hướng mở rộng trước nếu có thể.
- Không đổi partition key như thể đó là một thao tác ALTER đơn giản.
- Nếu cần cấu trúc table mới, lập kế hoạch backfill/dual-write hoặc replay.
- Theo dõi consistency level, compaction, tombstone, repair và disk usage.
- Kiểm tra từng node đã nhận schema change trước khi chuyển traffic.
- Chỉ bỏ table cũ sau khi xác minh dữ liệu và cửa sổ rollback.

Schema agreement và khả năng đọc/ghi phải được kiểm tra trên cluster, không chỉ tại một node. Thêm column không tự backfill giá trị cho dữ liệu cũ. Query mới cần xử lý null/missing field hoặc migration phải bổ sung dữ liệu lịch sử theo cách được kiểm soát.

Nếu Jaeger storage extension có yêu cầu CQL schema cụ thể theo release, dùng migration script và version tương ứng của extension. Không tự đặt tên table/column dựa trên giả định về schema nội bộ.

## 10. Migration khi có Kafka hoặc queue trung gian

Nếu pipeline dùng Kafka để buffer trace trước storage, thay đổi schema storage và thay đổi message schema là hai công việc riêng. Consumer có thể đọc record cũ rồi ghi sang storage mới; tuy nhiên điều này chỉ an toàn nếu format message, serializer và consumer version tương thích.

Trước migration, xác định:

- Topic nào chứa trace record và retention hiện tại.
- Record là một span, batch hay envelope chứa nhiều span.
- Serializer/schema registry có được sử dụng không.
- Consumer group, committed offsets và replay strategy.
- Có thể chạy consumer phiên bản mới song song không.
- Backfill/replay có thể tạo duplicate hay ghi đè không.
- Offset chỉ được commit sau khi storage write đạt điều kiện nào.

Nếu consumer mới cần schema message khác, cân nhắc versioned topic hoặc schema evolution tương thích. Không đổi serializer trong khi producer cũ vẫn ghi format cũ nếu consumer mới không thể đọc cả hai. Cũng không commit offset chỉ vì message đã được lấy khỏi Kafka; cần tuân thủ ranh giới xác nhận ghi storage mà hệ thống yêu cầu.

Replay từ Kafka có thể giúp backfill index mới, nhưng phải tính tới retention topic, tốc độ consumer và idempotency của storage writer. Replay không thể khôi phục record đã hết retention hoặc bị drop trước khi vào broker.

## 11. Chiến lược expand-contract để giảm downtime

Một migration ít gián đoạn thường tách thành hai pha:

- **Expand:** tạo schema/index mới theo cách reader/writer hiện tại có thể cùng tồn tại; thêm field hoặc table mới mà không xóa cấu trúc cũ.
- **Contract:** sau khi mọi writer/reader đã chuyển và dữ liệu được xác minh, loại bỏ field/index/table cũ.

Ví dụ:

~~~text
Giai đoạn 1: Backend cũ
  Writer cũ ---> Schema A <--- Reader cũ

Giai đoạn 2: Expand
  Writer mới ---> Schema A + Schema B
  Reader cũ ---> Schema A
  Reader mới ---> Schema A/B (nếu tương thích)

Giai đoạn 3: Backfill và chuyển đổi
  Dữ liệu A ---> B
  Kiểm tra completeness và query parity

Giai đoạn 4: Contract
  Writer mới ---> Schema B
  Reader mới ---> Schema B
  Schema A được giữ trong cửa sổ rollback rồi mới retire
~~~

Sơ đồ chỉ minh họa ý tưởng. Không phải mọi Jaeger storage plugin hỗ trợ dual-write hoặc reader có thể đọc song song hai schema. Nếu không hỗ trợ, có thể cần maintenance window hoặc một adapter/migration service riêng.

Expand-contract giảm nguy cơ writer mới làm reader cũ lỗi, nhưng không loại bỏ yêu cầu kiểm thử. Cần xác minh cả write path và query path trong thời gian hai schema cùng tồn tại. Chỉ contract khi không còn process cũ, backlog cũ đã xử lý và truy vấn quan trọng hoạt động trên schema đích.

## 12. Kế hoạch downtime, freeze và cutover

Không phải migration nào cũng zero-downtime. Hãy xác định thời gian gián đoạn chấp nhận được và lựa chọn phương án phù hợp:

| Phương án | Khi phù hợp | Đánh đổi |
|---|---|---|
| Online migration | Backend hỗ trợ reindex/dual-write và reader tương thích | Phức tạp, tốn tài nguyên và cần catch-up |
| Maintenance window | Không có cơ chế tương thích an toàn | Dễ kiểm soát hơn nhưng ingest/query có thể gián đoạn |
| Blue/green storage | Có thể dựng cluster đích và chuyển traffic | Tốn dung lượng kép, cần đồng bộ và cutover |
| Rolling schema evolution | Thay đổi tương thích ngược và tiến về phía trước | Phải kiểm soát version skew giữa pod |

Trước cutover, quyết định:

- Có cần tạm dừng OTLP ingest hoặc chỉ chuyển writer?
- Ứng dụng SDK có queue/retry đủ lâu để chịu khoảng gián đoạn không?
- Collector có persistent queue hay Kafka buffer không?
- Query service có cần read-only mode hoặc thông báo bảo trì không?
- Ai xác nhận cutover và điều kiện rollback?
- Bao lâu giữ schema/index cũ trước khi xóa?
- Nếu cutover lỗi, dữ liệu phát sinh ở đích mới được xử lý thế nào?

Nếu dừng ingest, cần thông báo rõ cho các producer hoặc gateway và kiểm tra retry behavior. Không giả định mọi SDK sẽ giữ span vô thời hạn; queue trong process có giới hạn và có thể mất dữ liệu khi ứng dụng dừng.

## 13. Kiểm chứng dữ liệu và query sau migration

Migration chỉ hoàn tất khi cả dữ liệu lẫn chức năng đọc được xác minh. So sánh trước/sau bằng nhiều tín hiệu:

- Số document/row hoặc số trace/span theo khoảng thời gian.
- Số item lỗi trong quá trình reindex/backfill.
- Phân bố thời gian span và service.
- Tỷ lệ field null/missing và kiểu dữ liệu.
- Trace ID mẫu đã biết có đủ span và attributes.
- Danh sách service/operation.
- Truy vấn theo Trace ID, service, operation, time range và tag.
- Query latency và lỗi backend.
- Ingest write latency, queue backlog và dropped spans.

Không chỉ so sánh tổng document count. Một document có thể chứa nhiều span hoặc backend có cách lưu riêng cho metadata; số đếm khác nhau chưa chắc là mất dữ liệu. Hãy chọn một tập trace ID đã biết, kiểm tra nội dung từng trace và đối chiếu theo semantics của backend.

Với Elasticsearch/OpenSearch, kiểm tra mapping của index đích, số shard, failed shards, reindex failures, alias và lifecycle policy. Với Cassandra, kiểm tra schema agreement, consistency, read/write success và truy vấn theo partition key. Với Kafka, kiểm tra offset progress, lag và record cũ nhất chưa xử lý.

Query visibility có thể trễ sau write acknowledgement do refresh/indexing. Chờ đúng khoảng visibility đã đo trước khi kết luận dữ liệu bị mất.

## 14. Rollback và xử lý migration thất bại

Rollback cần được thiết kế trước khi bắt đầu. Một kế hoạch tốt xác định rõ điều kiện dừng, dữ liệu phát sinh trong thời gian migration và cách quay về reader/writer cũ.

Các tình huống:

- **Mapping mới sai:** giữ index cũ, sửa template/index đích và chạy lại migration có kiểm soát.
- **Reindex thiếu dữ liệu:** xác định khoảng thời gian hoặc tập record lỗi, backfill lại trước cutover.
- **Query service không đọc được index mới:** chuyển reader/alias về cấu trúc cũ nếu alias và adapter hỗ trợ.
- **Writer mới không tương thích:** rollback writer nhưng chỉ khi schema mới vẫn tương thích ngược với phiên bản cũ.
- **Backend quá tải:** giảm tốc độ reindex, pause task hoặc dừng cutover; giữ capacity cho production.
- **Schema đã contract:** có thể không rollback đơn giản; cần restore snapshot hoặc chạy forward-fix.

Không xóa index/table cũ ngay sau khi cutover. Giữ trong thời gian đủ để xác nhận ingest/query ổn định và có thể khôi phục. Nếu writer đã ghi dữ liệu mới chỉ vào schema mới, rollback reader về schema cũ có thể làm mất khả năng nhìn thấy dữ liệu mới; phải có dual-write, reverse migration hoặc chấp nhận một maintenance/replay procedure đã được chuẩn bị.

Mọi rollback phải ghi nhận điểm thời gian, offset/sequence, index alias, phiên bản writer/reader và dữ liệu phát sinh để tránh tạo khoảng trống hoặc duplicate không kiểm soát.

## 15. Runbook chuẩn bị và thực hiện migration

Một trình tự thực tế có thể tổ chức như sau:

**Trước thay đổi**

1. Xác định Jaeger v2 release, distribution, storage extension và backend version.
2. Thu thập schema, mapping, template, alias, index/table và lifecycle policy hiện tại.
3. Ghi lý do, phạm vi, dữ liệu cần giữ và tiêu chí thành công.
4. Kiểm tra compatibility matrix của writer, reader, plugin và backend.
5. Chạy thử migration với snapshot dữ liệu đại diện trong staging.
6. Chụp snapshot/backup và thử restore.
7. Ước lượng disk, CPU, I/O, network và thời gian reindex/backfill.
8. Chuẩn bị cutover, monitoring, rollback owner và maintenance communication.

**Trong thay đổi**

1. Tạo schema/index đích hoặc áp dụng CQL migration theo backend.
2. Cập nhật template và lifecycle policy cho index mới nếu cần.
3. Chạy reindex/backfill/dual-write theo phương án đã chọn.
4. Theo dõi lỗi từng item, task progress, queue lag và cluster health.
5. Xác minh số lượng, field mapping và trace mẫu.
6. Chuyển reader/writer hoặc alias theo thứ tự tương thích.
7. Theo dõi ingest và query trong cửa sổ canary/cutover.

**Sau thay đổi**

1. Chạy lại bộ truy vấn baseline.
2. Kiểm tra Trace ID mẫu và service/operation metadata.
3. So sánh latency, errors, queue và dropped spans.
4. Xác nhận retention/rollover và snapshot tiếp tục hoạt động.
5. Giữ schema cũ trong cửa sổ rollback đã định.
6. Ghi lại phiên bản schema, kết quả migration và quyết định retire dữ liệu cũ.

## 16. Checklist thay đổi schema kho dữ liệu và chỉ mục

- [ ] Đã xác định backend, version, Jaeger v2 distribution và storage extension thực tế.
- [ ] Đã phân biệt telemetry model, storage schema, index mapping và query contract.
- [ ] Đã ghi rõ lý do và phạm vi migration.
- [ ] Đã kiểm tra writer/reader compatibility trong thời gian rolling deployment.
- [ ] Đã lưu baseline schema, mapping, template, alias và lifecycle policy.
- [ ] Đã đo ingest, query latency, storage health, queue và dung lượng.
- [ ] Snapshot/backup hoàn tất và đã thử restore.
- [ ] Migration đã được diễn tập trên staging với dữ liệu đại diện.
- [ ] Mapping/index template mới phù hợp document shape của Jaeger storage integration.
- [ ] Reindex/backfill có kiểm soát tốc độ và theo dõi lỗi từng item.
- [ ] Dữ liệu phát sinh trong lúc migration có kế hoạch catch-up hoặc dual-write.
- [ ] Cassandra/CQL hoặc Kafka schema được xử lý theo cơ chế riêng, không dùng nhầm quy trình backend khác.
- [ ] Expand-contract hoặc maintenance window được chọn theo compatibility thực tế.
- [ ] Cutover có tiêu chí rõ và giữ schema cũ trong cửa sổ rollback.
- [ ] Trace ID mẫu, service, operation, tags và query theo time range được xác minh.
- [ ] Query visibility delay được phân biệt với write failure.
- [ ] Retention, rollover, snapshot và lifecycle policy tiếp tục hoạt động.
- [ ] Có runbook rollback, người chịu trách nhiệm và bằng chứng hoàn tất.

Thay đổi schema và index an toàn bắt đầu từ việc hiểu chính xác writer, reader và backend đang dùng. Snapshot có thể khôi phục, migration được diễn tập, compatibility được kiểm tra và tiêu chí query được xác minh giúp giảm nguy cơ mất dữ liệu hoặc làm Query service không đọc được trace. Với Jaeger v2, hãy coi mỗi thay đổi là một bước tiến có kiểm soát từ schema hiện tại sang schema đích, giữ khả năng rollback cho tới khi ingest, storage và truy vấn đều ổn định.
