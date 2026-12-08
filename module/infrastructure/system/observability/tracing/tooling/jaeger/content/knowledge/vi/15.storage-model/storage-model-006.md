# Cassandra và các đặc điểm cần đánh giá khi dùng với Jaeger

Jaeger cần một kho lưu trữ có thể ghi lượng lớn span liên tục, truy xuất trace theo ID và tìm trace theo các điều kiện như service, operation, thời gian, duration hoặc tag. Cassandra là cơ sở dữ liệu phân tán dạng wide-column, được thiết kế để mở rộng theo chiều ngang và xử lý workload ghi/đọc trên nhiều node. Đây có thể là lựa chọn cho hệ thống Jaeger cần phân tán dữ liệu trên nhiều máy hoặc nhiều trung tâm dữ liệu, nhưng việc vận hành đòi hỏi hiểu rõ data model, replication, consistency, compaction và bảo trì cluster.

Không nên chọn Cassandra chỉ vì nó có thể lưu lượng dữ liệu lớn. Cần đánh giá cách Jaeger truy vấn, tốc độ ingest, retention, kích thước span, số lượng service, cardinality của tag, khả năng phục hồi và năng lực đội vận hành. Cassandra tối ưu cho các truy vấn đã được thiết kế theo partition key; nó không phải kho tìm kiếm tùy ý giống search engine. Jaeger storage schema phải được tạo và nâng cấp theo đúng phiên bản, đồng thời phù hợp với truy vấn mà Jaeger hỗ trợ.

Bài viết này trình bày cách Cassandra hoạt động, vị trí của nó trong Jaeger v2, các yếu tố cần đánh giá trước khi triển khai, cách kiểm soát retention và dung lượng, cùng quy trình vận hành và chẩn đoán khi ghi hoặc tìm trace gặp vấn đề.

## 1. Cassandra nằm ở đâu trong kiến trúc Jaeger v2?

Jaeger v2 nhận trace qua pipeline dựa trên OpenTelemetry Collector. Ứng dụng gửi OTLP tới receiver; processor có thể chuẩn hóa, lọc hoặc lấy mẫu; exporter ghi span vào backend được cấu hình. Với bản phân phối Jaeger v2 có storage extension hỗ trợ Cassandra, Cassandra là nơi lưu trữ trace và dữ liệu phụ trợ mà Query service cần để tìm kiếm.

~~~text
Ứng dụng / OpenTelemetry SDK
            |
            | OTLP
            v
       Jaeger v2
            |
            v
    Receiver / Processors
            |
            v
    Jaeger storage exporter
            |
            v
       Cassandra cluster
       /       |        \
    Node A   Node B    Node C
            |
            v
       Query service
            |
            v
         Jaeger UI
~~~

Sơ đồ mô tả vai trò logic. Trong triển khai thực tế, query service có thể chạy trong tiến trình Jaeger khác với collector/ingester; nhiều replica có thể cùng truy cập Cassandra. Không giả định mọi Jaeger v2 image đều đóng gói cùng storage extension hoặc cùng schema Cassandra. Hãy xác minh component có trong image, cấu hình đúng release và tài liệu migration tương ứng.

Cassandra không thay thế receiver, processor hay Query service. Nó lưu dữ liệu để Jaeger truy vấn. Nếu Cassandra khỏe nhưng OTLP receiver không nhận span, trace vẫn không xuất hiện. Nếu exporter ghi thành công nhưng Query service dùng sai keyspace hoặc schema, dữ liệu có thể tồn tại mà không tìm thấy qua UI.

## 2. Cassandra là cơ sở dữ liệu wide-column

Cassandra tổ chức dữ liệu thành keyspace, table, partition và row. Khác với cơ sở dữ liệu quan hệ truyền thống, mô hình dữ liệu Cassandra được thiết kế quanh các truy vấn cần phục vụ. Partition key xác định dữ liệu được phân phối tới replica nào; clustering columns xác định cách sắp xếp row trong một partition.

Một cluster Cassandra thường có các đặc điểm:

- Nhiều node cùng tham gia lưu trữ và phục vụ request.
- Dữ liệu được phân phối theo token range dựa trên partition key.
- Replication factor xác định số bản sao dữ liệu.
- Coordinator node nhận request và điều phối đọc/ghi tới replica.
- Commit log và memtable hỗ trợ ghi; SSTable lưu dữ liệu bền vững trên đĩa.
- Compaction hợp nhất SSTable và xử lý các phiên bản dữ liệu cũ.
- Repair đồng bộ các bản sao để phát hiện và khắc phục replica lệch dữ liệu.

Cassandra không có một master node duy nhất điều phối toàn bộ thao tác. Mô hình phân tán này giúp tránh một điểm điều khiển trung tâm, nhưng yêu cầu thiết kế partition, replication và consistency cẩn thận.

## 3. Vì sao Cassandra có thể phù hợp với Jaeger?

Workload tracing thường có tỷ lệ ghi cao: mỗi request có thể tạo nhiều span và mỗi span được gửi sau khi kết thúc. Hệ thống cũng cần đọc theo trace ID và tìm kiếm trace trong một cửa sổ thời gian. Cassandra có thể phù hợp khi:

- Lượng span ingest lớn và cần phân phối tải ghi trên nhiều node.
- Dữ liệu cần replication để tăng khả năng chịu lỗi node.
- Hệ thống vận hành nhiều node và có năng lực quản trị Cassandra.
- Workload truy vấn phù hợp với schema Cassandra mà Jaeger hỗ trợ.
- Retention và dung lượng có thể dự báo, lập kế hoạch và kiểm soát.
- Cần triển khai trên nhiều rack hoặc data center theo chính sách sẵn sàng.

Các ưu điểm này không tự động bảo đảm latency thấp hoặc chi phí thấp. Khi số span tăng, dữ liệu index, compaction, repair và truy vấn tìm kiếm cũng tăng. Cassandra cần tài nguyên CPU, RAM, disk IOPS, network và dung lượng dự phòng cho compaction. Đánh giá bằng workload đại diện thay vì chỉ dùng số request/giây.

## 4. Mô hình truy vấn của Jaeger phải phù hợp với schema

Jaeger thường cần hai nhóm thao tác:

1. **Đọc trace theo trace ID:** lấy các span thuộc một trace cụ thể để hiển thị timeline và quan hệ parent-child.
2. **Tìm trace:** lọc theo service, operation, khoảng thời gian, duration và tag/attribute được hỗ trợ.

Cassandra hoạt động tốt khi truy vấn có thể ánh xạ tới partition key và clustering columns đã thiết kế. Truy vấn tùy ý trên mọi thuộc tính không phải thế mạnh mặc định của Cassandra. Do đó, storage schema của Jaeger có thể duy trì dữ liệu trace và các bảng/index phục vụ tìm kiếm theo những chiều được hỗ trợ.

Điều này dẫn tới một số hệ quả:

- Truy vấn theo trace ID thường có đường truy cập khác với truy vấn tìm trace theo service/tag.
- Tìm kiếm nhiều chiều hoặc khoảng thời gian rộng có thể tốn tài nguyên hơn đọc một trace cụ thể.
- Không phải mọi span attribute đều trở thành điều kiện tìm kiếm hiệu quả.
- Tag có cardinality cao có thể làm index lớn và tăng chi phí ghi.
- Thay đổi schema cần theo quy trình migration của Jaeger release, không tự thêm index tùy ý.

Trước khi triển khai, liệt kê các truy vấn mà đội vận hành thực sự dùng: service/operation, time range, duration, error/status, HTTP route, tenant hoặc các tag nghiệp vụ được phép. Đối chiếu với tính năng tìm kiếm và schema được hỗ trợ trong phiên bản Jaeger cụ thể.

## 5. Replication factor và topology cluster

Replication factor (RF) xác định số replica mà Cassandra duy trì cho mỗi partition trong một keyspace. RF cao hơn tăng khả năng chịu lỗi nhưng làm tăng dung lượng lưu trữ và lượng dữ liệu phải ghi.

Ví dụ, keyspace production có thể dùng NetworkTopologyStrategy và chỉ định RF theo từng data center:

~~~sql
CREATE KEYSPACE jaeger_v1
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3,
  'dc2': 3
}
AND durable_writes = true;
~~~

Đây là ví dụ minh họa cho keyspace do người triển khai quản lý. Không chạy lệnh này nếu Jaeger schema tool đã tạo keyspace hoặc nếu tên keyspace/replication policy khác. Hãy dùng schema migration và cấu hình của release Jaeger đang triển khai.

Trong production nhiều rack hoặc data center, NetworkTopologyStrategy thường phù hợp hơn SimpleStrategy vì cho phép đặt replica theo topology. SimpleStrategy chỉ phù hợp với môi trường thử nghiệm hoặc topology rất đơn giản; không nên dùng nó như cấu hình mặc định cho cluster production nhiều rack.

Khi chọn RF:

- Xác định số node và số rack trong mỗi data center.
- Đảm bảo replica được phân bố qua các rack để giảm rủi ro lỗi cùng miền.
- Tính dung lượng theo dữ liệu gốc nhân với RF, cộng overhead.
- Chọn consistency level phù hợp với RF và yêu cầu latency.
- Kiểm tra chính sách failover và khả năng phục vụ khi mất một node/rack.

RF không phải số node cần thiết để đạt mọi mức sẵn sàng. Một cluster có RF=3 vẫn cần đủ node và topology hợp lý để đặt ba bản sao trên các failure domain khác nhau.

## 6. Consistency level và đánh đổi đọc/ghi

Cassandra cho phép chọn consistency level theo request. Mức consistency xác định bao nhiêu replica cần phản hồi trước khi coordinator coi thao tác thành công. Các mức thường gặp gồm ONE, LOCAL_ONE, QUORUM, LOCAL_QUORUM và ALL.

Với RF=3 trong một data center:

- ONE cần một replica phản hồi.
- QUORUM thường cần hai replica phản hồi.
- ALL cần cả ba replica phản hồi.

Nếu số replica ghi xác nhận là W và số replica đọc cần xác nhận là R, điều kiện W + R > RF giúp bảo đảm giao nhau giữa tập replica đọc và ghi trong mô hình quorum tương ứng. Đây là cách suy luận cơ bản; multi-DC, local consistency, hinted handoff và repair cần được xem xét riêng.

| Consistency level | Đặc điểm | Đánh đổi |
|---|---|---|
| ONE / LOCAL_ONE | Ít replica phải phản hồi | Latency thấp hơn, có thể đọc dữ liệu chưa mới nhất |
| QUORUM | Đợi đa số replica | Cân bằng consistency và khả năng chịu lỗi |
| LOCAL_QUORUM | Đợi quorum trong DC cục bộ | Hữu ích cho workload ưu tiên locality, cần hiểu dữ liệu liên DC |
| ALL | Đợi mọi replica | Mức xác nhận chặt hơn nhưng dễ thất bại khi một replica không khả dụng |

Không chọn consistency level chỉ để làm benchmark nhanh. Cần xác định hậu quả khi span vừa ghi chưa thể đọc ngay, khi node mất kết nối hoặc khi có lỗi liên DC. Cấu hình consistency mà Jaeger storage extension sử dụng phụ thuộc phiên bản và driver; kiểm tra cấu hình chính thức của release thay vì suy ra từ ví dụ CQL.

## 7. Partition key, phân phối tải và hot partition

Partition key quyết định dữ liệu được phân phối trong Cassandra. Nếu nhiều ghi tập trung vào một số partition, một node hoặc token range có thể trở thành điểm nóng. Jaeger schema cần cân bằng giữa việc đọc trace theo ID và tìm trace theo service/time/tag.

Những yếu tố cần đánh giá:

- Trace ID có phân phối đủ đều hay không.
- Index theo service/operation có bị tập trung vào một partition lớn không.
- Bucket thời gian có chia nhỏ dữ liệu theo cửa sổ phù hợp không.
- Một service có lưu lượng vượt trội có tạo hot partition hoặc hot node không.
- Kích thước partition có tăng quá lớn theo retention không.
- Truy vấn time range rộng có quét nhiều partition không.

Không tự sửa partition key trong schema Jaeger chỉ để xử lý một hot node. Schema là một phần của storage implementation; thay đổi có thể khiến query service không đọc được dữ liệu cũ hoặc làm migration phức tạp. Trước tiên thu thập metric theo node, partition size, latency, compaction và workload query; sau đó đánh giá schema/version và hướng xử lý được Jaeger hỗ trợ.

## 8. Retention và TTL

Trace thường có giá trị cao trong một khoảng thời gian phục vụ điều tra, sau đó có thể được loại bỏ theo retention policy. Cassandra hỗ trợ TTL (time to live) ở mức dữ liệu. Khi TTL hết hạn, dữ liệu trở thành tombstone và sẽ được loại bỏ vật lý sau quá trình compaction phù hợp; nó không nhất thiết biến mất khỏi đĩa ngay tại thời điểm hết hạn.

Với Jaeger, cần phân biệt:

- Dữ liệu span/trace.
- Dữ liệu index phục vụ tìm kiếm.
- Dữ liệu dependency hoặc metadata bổ trợ nếu schema sử dụng.
- Dữ liệu phục vụ archive hoặc các chức năng khác.

Retention của các bảng liên quan cần được thiết kế đồng bộ. Nếu index hết hạn trước span, trace có thể còn trong storage nhưng không được tìm thấy qua truy vấn tìm kiếm. Nếu span hết hạn trước index, index có thể trỏ tới dữ liệu không còn. Cách cấu hình TTL cụ thể phụ thuộc schema và storage extension của Jaeger release.

Hãy xác định:

1. Retention mong muốn theo yêu cầu điều tra và chính sách dữ liệu.
2. TTL cho span và các bảng/index liên quan theo schema được hỗ trợ.
3. Thời gian dự phòng cho compaction và việc loại tombstone.
4. Tốc độ ingest trung bình và peak để ước lượng dung lượng.
5. Cách xử lý trace archive hoặc dữ liệu cần giữ lâu hơn.

Không đặt TTL trực tiếp bằng CQL trên bảng Jaeger khi chưa hiểu tác động tới schema và index. Dùng cấu hình storage/schema tool của phiên bản tương ứng, rồi kiểm tra dữ liệu tìm kiếm sau khi TTL bắt đầu có hiệu lực.

## 9. Ước lượng dung lượng

Dung lượng Cassandra phụ thuộc số span, kích thước span, số bản sao, index, compaction và retention. Một phép ước lượng ban đầu:

\[
\text{Dung lượng thô} \approx
\text{span/giây} \times
\text{byte/span} \times
\text{retention (giây)}
\]

Dung lượng cluster cần nhân thêm replication factor và cộng overhead của index, metadata, SSTable, tombstone, compaction và khoảng trống vận hành. Đây chỉ là ước lượng sơ bộ; đo kích thước thực trên dữ liệu mẫu để lập capacity plan.

Ví dụ minh họa:

| Tham số | Giá trị giả định |
|---|---:|
| Tốc độ ingest | 5.000 span/giây |
| Kích thước dữ liệu trung bình mỗi span | 1,5 KB |
| Retention | 7 ngày |
| Replication factor | 3 |

Số span trong 7 ngày:

\[
5.000 \times 86.400 \times 7
= 3.024.000.000\ \text{span}
\]

Dung lượng dữ liệu span chưa nhân replica xấp xỉ 4,54 TB theo đơn vị thập phân nếu mỗi span thực sự chiếm trung bình 1,5 KB. Nhân RF=3 thành khoảng 13,6 TB trước khi cộng index, metadata, compaction overhead và khoảng trống dự phòng. Con số thực tế có thể khác đáng kể do compression, schema, tag và kích thước span.

Không dùng ví dụ này làm sizing production. Lấy mẫu dữ liệu thật, đo SSTable growth theo thời gian, benchmark write/read và giữ dung lượng trống đủ cho compaction, repair, node replacement và tăng trưởng lưu lượng.

## 10. Compaction, SSTable và tombstone

Cassandra ghi dữ liệu mới vào commit log và memtable, sau đó flush memtable thành SSTable bất biến. Khi dữ liệu được cập nhật hoặc hết TTL, nhiều phiên bản có thể tồn tại trong các SSTable khác nhau. Compaction hợp nhất SSTable, loại bỏ dữ liệu cũ và tombstone khi đủ điều kiện.

Workload trace có đặc điểm ghi liên tục và dữ liệu hết hạn theo retention. TimeWindowCompactionStrategy (TWCS) thường được cân nhắc cho bảng time-series có TTL vì gom dữ liệu theo cửa sổ thời gian, nhưng chiến lược đúng phải dựa trên schema, pattern ghi và khuyến nghị Cassandra/Jaeger của phiên bản đang dùng. Không áp dụng cùng một compaction strategy cho mọi bảng chỉ vì chúng thuộc cùng keyspace.

Tombstone là marker cho biết dữ liệu đã bị xóa hoặc hết hạn. Quá nhiều tombstone trong một partition có thể làm truy vấn chậm và tăng công việc đọc. Tombstone cũng cần được giữ đủ lâu để replica không phục hồi dữ liệu cũ trong quá trình repair.

Theo dõi:

- Số lượng và dung lượng SSTable theo bảng.
- Pending compactions và thời gian compaction.
- Tombstone scanned trong truy vấn.
- Disk utilization và disk latency.
- Read latency, write latency và timeout.
- Các cảnh báo liên quan tới compaction backlog.

Không ép chạy compaction thủ công hoặc thay đổi tombstone grace period tùy tiện trong production. Những thao tác này có thể tạo I/O burst, làm cluster chậm hoặc khiến dữ liệu xóa xuất hiện lại nếu repair không đúng.

## 11. Repair, hinted handoff và tính nhất quán replica

Replication tạo nhiều bản sao nhưng không loại bỏ nhu cầu bảo trì. Node có thể offline, bỏ lỡ write hoặc giữ dữ liệu không đồng nhất. Cassandra có các cơ chế như hinted handoff và repair để giúp replica hội tụ.

Repair so sánh dữ liệu giữa replica và đồng bộ phần khác biệt. Cần lập lịch repair theo hướng dẫn phiên bản Cassandra và topology. Không để repair bị bỏ quên trong thời gian dài; đồng thời không chạy repair toàn cluster đồng loạt khi chưa đánh giá tài nguyên, vì repair tạo network và disk I/O đáng kể.

Hinted handoff có thể lưu gợi ý ghi cho replica tạm thời không khả dụng và chuyển lại khi node phục hồi, trong giới hạn cấu hình và thời gian. Đây không phải hàng đợi bền vững vô hạn và không thay thế backup hoặc repair.

Khi node trở lại sau thời gian offline dài:

1. Xác định node đã bỏ lỡ dữ liệu trong khoảng nào.
2. Kiểm tra trạng thái hinted handoff và repair.
3. Đánh giá dung lượng disk, compaction backlog và latency.
4. Thực hiện repair theo kế hoạch.
5. Theo dõi read/write consistency và lỗi timeout.

## 12. Backup, restore và nâng cấp schema

Cassandra cần chiến lược backup phù hợp với yêu cầu phục hồi. Snapshot và backup theo quy trình Cassandra có thể dùng để phục hồi dữ liệu, nhưng phải kiểm thử restore trên môi trường tương đương. Chỉ có snapshot không đủ nếu không lưu schema, topology, cấu hình keyspace và thông tin phiên bản.

Với Jaeger:

- Dùng schema tool hoặc migration mechanism đúng release để tạo/nâng cấp bảng.
- Ghi lại phiên bản Jaeger và schema version tương ứng.
- Sao lưu schema và dữ liệu theo lịch.
- Kiểm thử restore trace theo ID và tìm kiếm theo service/time/tag.
- Lập kế hoạch nâng cấp schema trước khi nâng cấp Jaeger.
- Tránh để các phiên bản query/ingester không tương thích cùng truy cập schema đang migrate.

Migration schema có thể thêm bảng, index hoặc thay đổi cách ghi. Không tự chạy file CQL từ một phiên bản khác chỉ vì keyspace có tên tương tự. Đọc hướng dẫn upgrade của Jaeger release đang dùng và xác nhận backward/forward compatibility trước rollout.

## 13. Bảo mật và kết nối

Jaeger collector/ingester và query service cần kết nối Cassandra qua mạng. Bảo vệ kết nối và quyền truy cập:

- Bật TLS giữa ứng dụng Jaeger và Cassandra khi môi trường yêu cầu.
- Dùng tài khoản Cassandra riêng cho Jaeger với quyền tối thiểu trên keyspace cần thiết.
- Quản lý username/password và trust material bằng Secret hoặc secret manager.
- Không đưa credentials vào ConfigMap, Git hoặc log.
- Giới hạn network access tới cổng Cassandra từ các workload được phép.
- Dùng mã hóa đĩa và backup theo chính sách bảo vệ dữ liệu.
- Kiểm soát truy cập query/UI vì trace có thể chứa thông tin nhạy cảm.

Cassandra authentication không thay thế network policy hoặc TLS. Cần kiểm tra cả danh tính client, quyền keyspace/table, xác thực certificate và đường mạng giữa các data center.

## 14. Theo dõi sức khỏe Cassandra

Theo dõi cluster ở cả cấp node và cấp ứng dụng Jaeger.

| Nhóm | Chỉ số cần quan sát | Ý nghĩa |
|---|---|---|
| Availability | Node up/down, gossip, pending tasks | Cluster có đủ replica phục vụ không |
| Write path | Write latency, timeout, dropped mutations | Ingest có bị chậm hoặc từ chối không |
| Read path | Read latency, timeout, tombstone scans | Query trace/search có bị chậm không |
| Storage | Disk usage, SSTable count/size, growth rate | Có đủ dung lượng và compaction hoạt động không |
| Compaction | Pending compactions, compaction throughput | Dữ liệu cũ có được hợp nhất đúng tốc độ không |
| Repair | Repair status, unrepaired data, failures | Replica có hội tụ không |
| Network | Inter-node traffic, dropped packets, latency | Replica communication có ổn định không |
| Jaeger | Export failures, storage errors, query latency | Ứng dụng tracing có dùng backend thành công không |

Metric và tên dashboard cụ thể phụ thuộc Cassandra version, driver và cách triển khai. Theo dõi xu hướng thay vì chỉ một snapshot. Disk usage tăng đều có thể là tăng ingest hoặc retention; pending compaction tăng liên tục có thể báo hiệu node không theo kịp write workload.

## 15. Chẩn đoán khi Jaeger không ghi được trace

Nếu trace không xuất hiện, phân tích theo từng tầng:

1. **SDK:** xác nhận ứng dụng tạo span và exporter gửi OTLP.
2. **Receiver:** kiểm tra Jaeger nhận span và không từ chối payload.
3. **Processor:** xác định filter hoặc sampling có loại span không.
4. **Storage exporter:** kiểm tra kết nối Cassandra, auth, TLS và lỗi ghi.
5. **Cassandra coordinator:** kiểm tra write timeout, unavailable exception và consistency level.
6. **Replica:** kiểm tra node down, hinted handoff, repair và disk.
7. **Query:** tìm theo trace ID, sau đó thử service/time/tag search.

Nếu trace ID đọc được nhưng tìm kiếm theo service không thấy, vấn đề có thể nằm ở index/search tables, retention hoặc điều kiện query chứ không nhất thiết ở bảng trace. Nếu cả trace ID lẫn search đều thất bại, kiểm tra exporter write và backend trước.

### Một số triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Exporter write timeout | Cassandra quá tải, network chậm hoặc consistency level không đạt | Kiểm tra coordinator latency, replica health và network |
| Unavailable exception | Không đủ replica khả dụng cho consistency level | Kiểm tra RF, node status và topology |
| Ghi thành công nhưng query chậm | Read path, index, compaction hoặc tombstone | Kiểm tra bảng search, read latency và tombstone scans |
| Trace ID có nhưng search theo service rỗng | Index không cập nhật, TTL lệch hoặc query filter sai | Kiểm tra index data, retention và query parameters |
| Disk đầy | Ingest vượt capacity, retention/TTL chưa phù hợp hoặc compaction backlog | Kiểm tra growth, SSTable, TTL và kế hoạch mở rộng |
| Một node quá nóng | Hot partition hoặc phân bố token/workload không đều | So sánh node metrics, partition size và query pattern |
| Sau restart thiếu dữ liệu gần nhất | Write chưa được xác nhận hoặc replica chưa hội tụ | Kiểm tra commit log, consistency, hints và repair |

Không tăng timeout vô hạn để che write latency. Nếu backend quá tải, timeout dài hơn chỉ làm request tồn tại lâu hơn và tăng số thao tác đang chờ. Tìm nút thắt ở CPU, disk, network, compaction, partition và consistency trước khi đổi timeout.

## 16. Chọn Cassandra hay backend khác?

Cassandra là một lựa chọn trong số các backend Jaeger có thể hỗ trợ tùy release và distribution. Quyết định cần dựa trên workload và năng lực vận hành.

| Tiêu chí | Cassandra | Backend search/document hoặc relational |
|---|---|---|
| Mở rộng ghi | Phân tán theo node và partition | Phụ thuộc kiến trúc shard/cluster của backend |
| Mô hình truy vấn | Cần thiết kế theo partition key | Có thể hỗ trợ truy vấn/filter linh hoạt hơn tùy sản phẩm |
| Vận hành | Cần quản trị replication, repair, compaction và topology | Có hệ thống vận hành và failure mode riêng |
| Retention | TTL và compaction cần được thiết kế kỹ | Có thể dùng ILM/retention policy hoặc cơ chế tương đương |
| Tìm kiếm | Hiệu quả với truy vấn được schema hỗ trợ | Search engine thường mạnh hơn ở truy vấn nhiều chiều |
| Độ phức tạp | Cao nếu đội chưa có kinh nghiệm Cassandra | Phụ thuộc kỹ năng và quy mô backend khác |

Không có backend tốt nhất cho mọi workload. Nếu đội đã vận hành Cassandra tốt và truy vấn Jaeger phù hợp schema, Cassandra có thể là lựa chọn hợp lý. Nếu cần tìm kiếm linh hoạt theo nhiều tag hoặc đội đã có nền tảng OpenSearch/Elasticsearch được vận hành ổn định, backend đó có thể phù hợp hơn. Hãy benchmark cùng tập trace và truy vấn thật, không so sánh chỉ bằng thông số quảng bá.

## 17. Quy trình đánh giá trước production

Một đánh giá thực tế nên có các bước:

1. **Mô tả workload:** span/s trung bình và peak, kích thước span, số service, số tag và truy vấn thường dùng.
2. **Chọn schema/release:** xác nhận Jaeger v2 storage extension và Cassandra schema version hỗ trợ.
3. **Thiết kế topology:** node, rack, data center, RF và network path.
4. **Chọn consistency:** xác định yêu cầu read-after-write, latency và behavior khi mất replica.
5. **Ước lượng dung lượng:** span volume, TTL, RF, index, compaction overhead và headroom.
6. **Kiểm thử write:** đo throughput, p95/p99 latency, timeout và dropped spans.
7. **Kiểm thử query:** trace ID, service/operation, time range, duration và tag search.
8. **Kiểm thử lỗi:** dừng node, làm chậm network, restart collector và quan sát phục hồi.
9. **Kiểm thử retention:** xác nhận span/index hết hạn đúng chính sách và compaction xử lý tombstone.
10. **Kiểm thử backup/restore:** phục hồi cluster và xác minh trace/query.
11. **Kiểm thử nâng cấp:** chạy schema migration trong môi trường staging tương đương.
12. **Lập runbook:** repair, node replacement, disk pressure, compaction backlog và incident triage.

## 18. Checklist vận hành

Trước khi đưa Jaeger dùng Cassandra vào production, xác nhận:

- Jaeger v2 image có storage component hỗ trợ Cassandra.
- Schema và migration đúng Jaeger release.
- Keyspace dùng replication strategy phù hợp topology.
- RF phù hợp số node, rack và data center.
- Consistency level được chọn theo yêu cầu đọc/ghi và khả năng chịu lỗi.
- Truy vấn trace ID và search theo service/tag đã được benchmark.
- TTL span và index được đồng bộ theo schema.
- Compaction strategy phù hợp bảng và retention; tombstone được theo dõi.
- Disk có headroom cho compaction, repair, snapshot và tăng trưởng.
- Repair được lập lịch và kiểm soát tải.
- Backup/restore đã được thử nghiệm.
- TLS, authentication, authorization và network policy đã được cấu hình.
- Dashboard theo dõi node, write/read latency, disk, compaction, repair và Jaeger exporter.
- Có runbook cho node failure, unavailable/write timeout, hot partition và disk full.

## 19. Kết luận

Cassandra có thể làm backend cho Jaeger khi cần lưu trace trên cluster phân tán và workload phù hợp với mô hình wide-column. Lợi ích về mở rộng và replication đi kèm yêu cầu thiết kế schema theo truy vấn, chọn RF/consistency, quản lý TTL, compaction, tombstone, repair và capacity. Chất lượng vận hành Cassandra ảnh hưởng trực tiếp tới khả năng ingest và tìm kiếm trace của Jaeger.

Trước khi chọn Cassandra, hãy xác minh storage extension và schema đúng Jaeger v2 release, đo workload ghi/đọc đại diện và kiểm thử các tình huống node failure, retention, backup/restore. Trong production, theo dõi cả Cassandra cluster lẫn Jaeger exporter/query để phân biệt lỗi ingest, lỗi lưu trữ và lỗi tìm kiếm. Một cluster chỉ được xem là phù hợp khi đội vận hành có thể duy trì hiệu năng, tính nhất quán và khả năng phục hồi theo yêu cầu thực tế.
