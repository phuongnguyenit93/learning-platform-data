# Tiêu chí chọn backend theo quy mô, tìm kiếm, chi phí và vận hành

Backend lưu trữ quyết định Jaeger có thể giữ bao nhiêu trace, truy vấn nhanh đến đâu, chi phí mỗi ngày là bao nhiêu và nhóm vận hành phải quản lý bao nhiêu thành phần. Một backend phù hợp cho môi trường local hoặc hệ thống nhỏ có thể trở thành điểm nghẽn khi lưu lượng tăng, thời gian retention dài hơn hoặc nhiều nhóm cùng tìm kiếm trace.

Với Jaeger v2, dữ liệu truy vết thường được tiếp nhận qua OpenTelemetry/OTLP, đi qua traces pipeline rồi được ghi bởi storage exporter vào backend đã cấu hình. Query Service đọc dữ liệu từ backend để hỗ trợ tìm theo trace ID, service, operation, thời gian và các thuộc tính được lập chỉ mục. Vì vậy, chọn backend cần xét đồng thời đường ghi, đường đọc, cách lập chỉ mục, khả năng mở rộng và cách vận hành.

Không có một backend tốt nhất cho mọi hệ thống. Quyết định nên bắt đầu từ workload và cách người dùng tìm trace, sau đó mới so sánh chi phí, độ sẵn sàng, bảo mật và năng lực vận hành. Các storage extension và tính năng cụ thể có thể khác nhau giữa các Jaeger v2 distribution; luôn xác minh component có trong image và cấu hình được hỗ trợ ở phiên bản đang triển khai.

## 1. Bắt đầu từ workload thực tế

Trước khi chọn backend, hãy mô tả lượng dữ liệu mà hệ thống tạo ra. Các con số quan trọng gồm:

- Số trace mới mỗi giây sau sampling.
- Số span trung bình và phân vị cao trên mỗi trace.
- Kích thước span trung bình sau khi serialize.
- Tỷ lệ trace được giữ bởi head sampling hoặc tail sampling.
- Số ngày retention.
- Tốc độ tăng lưu lượng theo giờ cao điểm và khi có burst.
- Số người dùng đồng thời truy vấn.
- Tỷ lệ truy vấn theo trace ID so với truy vấn theo service, operation, tag và time range.

Đừng chỉ dùng request per second của ứng dụng để ước lượng storage. Một request có thể tạo một span, nhưng cũng có thể tạo hàng chục hoặc hàng trăm span qua nhiều service, database và message broker. Một trace có nhiều events và attributes cũng có thể lớn hơn đáng kể trace đơn giản.

### Các đơn vị cần phân biệt

| Đơn vị | Ý nghĩa | Ví dụ |
|---|---|---|
| Request rate | Số request nghiệp vụ mỗi giây | 2.000 request/s |
| Trace rate | Số trace mới mỗi giây được gửi/lưu | 400 trace/s |
| Span rate | Số span mỗi giây | 8.000 span/s |
| Average spans per trace | Số span trung bình trong một trace | 20 span/trace |
| Stored bytes per span | Dung lượng lưu thực tế cho mỗi span, gồm phần overhead đo được | 1,5 KB/span |
| Retention | Thời gian backend giữ dữ liệu | 7 ngày |

Các con số phải có cùng phạm vi. Nếu trace rate được đo trước sampling còn span rate được đo sau sampling, phép tính sẽ sai. Hãy xác định rõ mỗi metric được lấy ở SDK, collector receiver, processor hay storage exporter.

## 2. Ước lượng dung lượng ban đầu

Một ước lượng đơn giản giúp loại bỏ lựa chọn backend quá nhỏ trước khi benchmark.

~~~text
spans_per_day =
  traces_per_second × average_spans_per_trace × 86.400

raw_data_per_day =
  spans_per_day × measured_stored_bytes_per_span

capacity_estimate =
  raw_data_per_day × retention_days
  × index_overhead_factor
  × replication_factor
~~~

Đây là mô hình lập kế hoạch, không phải công thức sizing chính xác cho mọi storage. Stored bytes per span nên được đo trên dữ liệu đại diện sau khi serialize và áp dụng compression nếu backend thực hiện compression. Index overhead và replication factor phải lấy từ benchmark hoặc tài liệu của backend, không dùng một hệ số chung cho mọi hệ thống.

### Ví dụ tính nháp

Giả sử pipeline dự kiến lưu 400 trace/s, mỗi trace có trung bình 20 span và dung lượng lưu đo được là 1,5 KB/span:

~~~text
spans_per_day = 400 × 20 × 86.400
              = 691.200.000 span/day

raw_data_per_day = 691.200.000 × 1,5 KB
                 ≈ 1,04 TB/day (đơn vị thập phân)
~~~

Nếu retention là 7 ngày, dữ liệu span thô đã xấp xỉ 7,26 TB trước khi tính index, replication, compaction overhead, snapshot và phần dung lượng dự phòng. Con số thực tế có thể thấp hoặc cao hơn tùy compression, schema, backend và kích thước attributes/events.

Ví dụ này cho thấy cần đo kích thước span và tỷ lệ sampling trước khi quyết định. Một thay đổi nhỏ về spans per trace hoặc retention có thể làm dung lượng tăng rất nhanh.

### Dự phòng cho burst và tăng trưởng

Không sizing chỉ theo trung bình ngày. Hãy đo:

- Peak span rate trong giờ cao điểm.
- Burst khi một dependency lỗi làm retry tăng.
- Lưu lượng sau rollout hoặc khi sampling policy thay đổi.
- Tăng trưởng service và số lượng attributes theo thời gian.
- Dung lượng cần cho shard relocation, compaction, repair hoặc index rebuild.

Backend cần đủ tài nguyên để tiếp nhận peak ingest mà không làm query latency tăng ngoài mục tiêu. Nếu chỉ có đủ dung lượng lưu trung bình nhưng không có headroom cho hoạt động bảo trì, hệ thống có thể mất khả năng phục hồi khi node gặp sự cố.

## 3. Xác định kiểu truy vấn cần hỗ trợ

Storage cho trace thường phục vụ nhiều kiểu truy vấn khác nhau. Một backend có tốc độ ghi cao chưa chắc tìm kiếm theo tag hoặc service/operation tốt. Ngược lại, backend có khả năng tìm kiếm phong phú có thể cần nhiều RAM, CPU và dung lượng index.

| Kiểu truy vấn | Mục đích | Yếu tố backend cần hỗ trợ |
|---|---|---|
| Trace ID lookup | Mở một trace đã biết ID | Tra cứu khóa chính xác nhanh |
| Service + time range | Tìm trace của service trong khoảng thời gian | Index service và timestamp |
| Service + operation | Thu hẹp theo thao tác | Metadata operation có thể truy vấn |
| Tag/attribute search | Tìm theo status, route, error hoặc thuộc tính | Index các key cần thiết và kiểu dữ liệu phù hợp |
| Duration filter | Tìm trace chậm | Truy vấn duration hiệu quả hoặc lọc trong phạm vi hợp lý |
| Trace detail read | Tải toàn bộ span của trace | Đọc dữ liệu theo trace ID với độ trễ ổn định |
| Aggregation/analytics | Tổng hợp xu hướng hoặc phân vị | Khả năng aggregation hoặc tích hợp với hệ thống metrics/analytics |

Hãy thu thập truy vấn thực tế từ người vận hành thay vì chỉ hỏi backend có hỗ trợ search hay không. Cần biết họ thường tìm trace bằng ID từ log, tìm request lỗi theo service, tìm endpoint chậm hay khám phá một thuộc tính ít dùng.

### Trace ID lookup và tìm kiếm khám phá

Truy vấn theo trace ID thường là một thao tác đọc có khóa rõ ràng. Tìm kiếm khám phá theo service, operation, duration và tags có thể cần index nhiều metadata và quét một phạm vi thời gian lớn hơn.

Nếu phần lớn điều tra bắt đầu từ trace ID trong log, backend có thể ưu tiên tối ưu point lookup và giữ index gọn. Nếu người dùng thường tìm theo tag tùy ý hoặc cần truy vấn nhiều chiều, cần đánh giá khả năng index và chi phí cardinality của backend.

Không nên index mọi attribute chỉ vì có thể. Một số attributes thay đổi theo từng request như user ID, order ID hoặc URL chứa mã riêng có thể tạo cardinality rất cao. Chỉ index các trường phục vụ truy vấn thường xuyên và có chính sách dữ liệu rõ ràng.

## 4. Nhóm backend và đặc điểm cần đánh giá

Jaeger v2 sử dụng storage extension/exporter tương thích với bản phân phối. Các nhóm backend dưới đây là cách phân loại để đánh giá kiến trúc; không có nghĩa mọi loại hoặc mọi component đều được tích hợp sẵn trong mọi Jaeger v2 image.

### Backend thiên về tìm kiếm và lập chỉ mục

Các hệ thống search/index như Elasticsearch hoặc OpenSearch thường được cân nhắc khi người dùng cần tìm theo service, thời gian, operation và các trường đã index. Chúng có thể cung cấp khả năng phân mảnh, replica, truy vấn metadata và quản lý index lifecycle.

Điểm cần đánh giá:

- Dung lượng index có thể lớn hơn dữ liệu span thô.
- RAM, heap, CPU và storage I/O ảnh hưởng mạnh đến ingest lẫn query.
- Mapping/schema và cardinality của attributes cần được kiểm soát.
- Shard count, replica và index rollover ảnh hưởng hiệu năng cũng như chi phí.
- Nâng cấp cluster và thay đổi mapping cần quy trình rõ ràng.
- Query rộng theo time range hoặc tag có thể tốn tài nguyên.

Nhóm backend này phù hợp khi yêu cầu tìm kiếm khám phá là quan trọng và tổ chức có khả năng vận hành cụm search. Hãy benchmark cả ingest và query trên cùng workload; không đánh giá chỉ bằng tốc độ ghi.

### Backend thiên về lưu trữ phân tán theo khóa và thời gian

Các hệ thống wide-column hoặc distributed database như Cassandra thường được cân nhắc khi cần phân tán dữ liệu và mở rộng dung lượng theo node. Cách tổ chức schema, partition key và clustering key quyết định những truy vấn nào hiệu quả.

Điểm cần đánh giá:

- Mô hình dữ liệu có phù hợp với trace ID lookup và các truy vấn Jaeger cần thực hiện không.
- Partition có bị quá lớn hoặc phân bố không đều không.
- Replication, consistency level và topology ảnh hưởng độ trễ/độ bền ra sao.
- Compaction, repair, tombstone và node replacement có tạo tải vận hành lớn không.
- Tăng node có cải thiện ingest và query trong workload thực tế không.
- Khả năng tìm kiếm tùy ý có thể hạn chế hơn backend search/index.

Nhóm này phù hợp khi mô hình truy vấn tương thích với schema và đội ngũ có kinh nghiệm vận hành distributed database. Không nên chọn chỉ vì backend được quảng bá là mở rộng ngang; phải kiểm tra truy vấn Jaeger thực tế và chi phí repair/compaction.

### Backend đơn giản hoặc in-memory

Storage in-memory có thể hữu ích cho demo, phát triển local và kiểm thử nhanh. Nó giảm số thành phần cần cài đặt, nhưng dữ liệu thường mất khi process restart và dung lượng bị giới hạn bởi RAM.

Không dùng storage tạm thời làm backend production nếu yêu cầu cần giữ trace sau restart, HA, retention dài hoặc nhiều người dùng truy vấn. Hãy ghi rõ trong môi trường demo rằng dữ liệu không có bảo đảm độ bền như storage production.

### Queue hoặc log trung gian

Một message broker hoặc log bền vững có thể giúp tách producer và consumer, hấp thụ burst hoặc hỗ trợ replay khi downstream tạm thời không sẵn sàng. Tuy nhiên, queue không tự thay thế backend truy vấn trace của Jaeger. Cần một consumer/pipeline tiếp tục xử lý và ghi dữ liệu vào storage mà Query Service có thể đọc.

Khi thêm queue, tính cả retention của queue, lag, retry, dead-letter, ordering, duplicate delivery và dung lượng replay. Queue giúp tăng khả năng chống burst nhưng cũng tạo thêm thành phần phải vận hành.

### Object storage và archive

Object storage có thể phù hợp cho snapshot, backup hoặc archive dài hạn với chi phí trên mỗi GB thấp. Tuy nhiên, archive không đồng nghĩa dữ liệu có thể được tìm kiếm trực tiếp bằng Jaeger UI. Cần xác định cách khôi phục, rehydrate hoặc xây dựng lớp truy vấn riêng nếu muốn điều tra trace cũ.

Tách dữ liệu nóng phục vụ tìm kiếm thường xuyên khỏi dữ liệu archive có thể giảm chi phí, nhưng quy trình khôi phục phải được thử nghiệm. Một bản backup chưa từng được restore thử chưa phải bằng chứng về khả năng phục hồi.

## 5. Ma trận so sánh theo yêu cầu

Ma trận sau là khung đánh giá, không phải xếp hạng tuyệt đối. Tính năng cụ thể phụ thuộc phiên bản, cấu hình và storage extension được hỗ trợ.

| Tiêu chí | Search/index backend | Distributed database | In-memory | Queue + storage đích | Object archive |
|---|---|---|---|---|---|
| Ingest throughput | Tốt nếu shard/index được sizing đúng | Tốt khi partition/schema phù hợp | Bị giới hạn bởi RAM/process | Có thể hấp thụ burst trước storage | Phụ thuộc đường ghi object |
| Trace ID lookup | Thường hỗ trợ tốt | Tốt nếu schema thiết kế cho lookup | Phụ thuộc cấu trúc lưu | Không phải truy vấn trực tiếp | Thường cần khôi phục/lớp query |
| Search theo tags | Phong phú nếu field được index | Phụ thuộc schema và index phụ | Hạn chế theo triển khai | Do storage đích quyết định | Không mặc định hỗ trợ |
| Scale ngang | Qua shard/node | Qua node/partition | Hạn chế | Queue và storage scale riêng | Dung lượng mở rộng lớn |
| Retention | Index lifecycle/rollover | TTL hoặc cơ chế dọn dữ liệu | Theo vòng đời process | Retention queue riêng và storage riêng | Lifecycle/archive policy |
| Vận hành | Quản lý shard, mapping, heap, index | Repair, compaction, topology | Đơn giản nhưng ít bền vững | Thêm queue, lag và consumer | Quản lý lifecycle và restore |
| Mục tiêu phù hợp | Truy vấn tương tác nhiều chiều | Lưu trữ phân tán theo schema | Local/dev/test | Chống burst và tách pipeline | Backup và lưu dài hạn |

Hãy thay các nhận định chung bằng kết quả benchmark, tài liệu chính thức và thử nghiệm trên phiên bản thực tế trước khi phê duyệt.

## 6. Đánh giá chi phí tổng thể

Giá license hoặc giá mỗi GB chỉ là một phần chi phí. Tổng chi phí sở hữu (TCO) nên bao gồm:

- Compute cho ingest, query và storage nodes.
- RAM/heap và chi phí máy có memory lớn.
- SSD/NVMe hoặc loại volume cần cho IOPS.
- Dung lượng dữ liệu, index, replica và snapshot.
- Network giữa Jaeger, collector, storage và query nodes.
- Egress hoặc chi phí truy xuất archive.
- Backup, restore test, compaction, repair và nâng cấp.
- Nhân lực vận hành, on-call và xử lý sự cố.
- Chi phí tăng trưởng khi traffic, retention hoặc cardinality tăng.

Một backend có giá lưu trữ thấp nhưng cần nhiều node, nhiều RAM và nhiều giờ vận hành có thể đắt hơn backend managed có giá mỗi GB cao hơn. Ngược lại, managed service có thể tạo chi phí egress, request hoặc index cao khi truy vấn rộng.

### Tách chi phí theo đường ghi và đường đọc

Đường ghi chịu ảnh hưởng bởi span rate, kích thước payload, compression, replication và index creation. Đường đọc chịu ảnh hưởng bởi số truy vấn, độ rộng time range, số field index, aggregation và concurrency.

Nếu người dùng thường xuyên tìm trace theo tag tùy ý, chi phí index có thể lớn hơn nhiều so với trường hợp chủ yếu truy vấn theo trace ID. Hãy đo tỷ lệ hai kiểu truy vấn và đưa vào dự toán.

### Sampling có tác động đến storage cost

Sampling giảm số trace được lưu, từ đó giảm ingest, index và retention footprint. Nhưng sampling quá thấp có thể làm mất bằng chứng của lỗi hiếm. Khi so sánh chi phí backend, dùng cùng sampling policy để so sánh công bằng; sau đó tính riêng các kịch bản sampling khác nhau.

Tail sampling có thể giữ trace lỗi/chậm với tỷ lệ cao hơn nhưng cần buffer và bộ nhớ ở collector. Phần chi phí này thuộc pipeline ingest, không nên bỏ khỏi TCO khi so sánh kiến trúc.

## 7. Retention và lifecycle dữ liệu

Retention nên phản ánh thời gian nhóm vận hành cần điều tra sự cố, không chỉ dựa vào dung lượng hiện tại. Các câu hỏi cần trả lời:

- Sự cố thường được phát hiện sau bao lâu?
- Ticket thường được mở lại sau mấy ngày?
- Có yêu cầu lưu dữ liệu theo quy định hoặc hợp đồng không?
- Trace lỗi có cần giữ lâu hơn trace bình thường không?
- Có thể archive dữ liệu cũ và chỉ khôi phục khi cần không?
- Backend có hỗ trợ TTL/lifecycle mà không làm query ảnh hưởng mạnh không?

Với search/index backend, cần đánh giá index rollover, lifecycle policy, shard deletion và snapshot. Với distributed database, cần đánh giá TTL, tombstone và compaction. Tên cơ chế và giới hạn phụ thuộc backend cụ thể.

Không nên coi tăng retention là thao tác không tốn chi phí. Thêm một ngày retention làm tăng dung lượng cần thiết gần tương ứng với lượng dữ liệu ngày đó, cộng index và replica. Nếu traffic tăng gấp đôi, dung lượng cũng có thể tăng gần gấp đôi khi sampling và kích thước span không đổi.

### Hot, warm và archive

Một số hệ thống chia dữ liệu theo tầng:

- **Hot:** dữ liệu mới, được truy vấn thường xuyên, đặt trên storage nhanh.
- **Warm:** dữ liệu cũ hơn, truy vấn ít hơn, có thể dùng storage rẻ hơn hoặc ít tài nguyên hơn.
- **Archive:** dữ liệu dài hạn, chi phí thấp, có thể cần restore trước khi truy vấn.

Không phải mọi Jaeger backend tự hỗ trợ hot/warm/archive theo cùng cách. Có thể cần tính năng lifecycle của storage hoặc một quy trình export riêng. Trước khi dùng, hãy xác nhận Query Service có thể đọc các tầng đó hay phải rehydrate dữ liệu.

## 8. Khả năng mở rộng và tính sẵn sàng

Một backend production cần đáp ứng cả tải bình thường và tình huống node hỏng, nâng cấp hoặc bảo trì.

### Mở rộng ingest

Kiểm tra backend có tăng throughput khi thêm node/shard hay không, và liệu bottleneck nằm ở CPU, disk I/O, network, index hoặc partition skew. Đo tốc độ ghi bền vững sau khi bật replica, không chỉ throughput khi chạy một node thử nghiệm.

### Mở rộng query

Đo query latency khi nhiều người dùng tìm kiếm đồng thời. Truy vấn trace ID và truy vấn rộng theo service/time range có thể có đặc tính tải rất khác nhau. Kiểm tra p50, p95, p99, timeout và tỷ lệ lỗi khi backend đang ingest ở peak.

### High availability

Đánh giá:

- Số replica và failure domain.
- Hành vi khi mất một node hoặc một zone.
- Khả năng tiếp tục ghi và đọc khi replica không sẵn sàng.
- RPO/RTO của backend và quy trình restore.
- Cách rolling upgrade và shard/partition movement ảnh hưởng truy vấn.
- Hệ thống có thể phục hồi sau burst hoặc disk full không.

HA không chỉ là có nhiều replica. Cần kiểm tra liệu dữ liệu đã được xác nhận ghi có còn tồn tại sau khi mất node, và Query Service có thể tiếp tục phục vụ trong thời gian phục hồi hay không.

## 9. Các yêu cầu vận hành cần tính trước

Backend dễ triển khai ban đầu nhưng khó nâng cấp hoặc phục hồi sẽ tạo gánh nặng dài hạn. Trước khi chọn, hãy xác định ai chịu trách nhiệm:

| Hoạt động | Câu hỏi vận hành |
|---|---|
| Provisioning | Ai tạo cluster, volume, network và credential? |
| Scaling | Ai quyết định thêm node, shard hoặc partition? |
| Monitoring | Có metric cho ingest, query, disk, heap, queue và replication không? |
| Backup | Backup bao lâu một lần và lưu ở đâu? |
| Restore | Đã thử khôi phục toàn bộ hoặc một phần dữ liệu chưa? |
| Upgrade | Có quy trình nâng phiên bản không downtime hoặc downtime được chấp nhận? |
| Schema/index | Ai quản lý mapping, migration và rollover? |
| Retention | Ai xác nhận TTL/lifecycle chạy đúng? |
| Security | Ai quản lý auth, TLS, encryption và quyền đọc/ghi? |
| Incident response | Ai trực và có runbook cho disk full, lag, node failure? |

Nếu dùng managed backend, một phần hoạt động do nhà cung cấp đảm nhiệm nhưng trách nhiệm về schema, quyền, retention, chi phí và kiểm thử restore vẫn thuộc nhóm sử dụng dịch vụ. Đọc rõ ranh giới trách nhiệm thay vì giả định managed nghĩa là không cần vận hành.

## 10. Bảo mật và phân tách dữ liệu

Trace có thể chứa endpoint nội bộ, tên service, lỗi, SQL metadata và attributes nghiệp vụ. Backend cần được bảo vệ như dữ liệu vận hành nhạy cảm.

Các tiêu chí:

- TLS giữa Jaeger và storage khi giao tiếp qua mạng.
- Authentication riêng cho writer và reader.
- Quyền tối thiểu cho collector/Jaeger ghi dữ liệu và Query Service đọc dữ liệu.
- Encryption at rest nếu môi trường yêu cầu.
- Kiểm soát tenant/project khi nhiều nhóm dùng chung backend.
- Network policy hoặc firewall giới hạn truy cập trực tiếp.
- Quản lý secret qua secret store, không commit credential vào YAML.
- Chính sách xóa dữ liệu và backup phù hợp yêu cầu bảo mật.

Không giả định Jaeger v2 tự cung cấp RBAC hoặc multi-tenancy cho mọi backend. Một số mô hình cần gateway, proxy hoặc lớp authorization riêng. Phải kiểm tra cả UI, Query API và quyền truy cập trực tiếp storage.

## 11. Benchmark backend bằng workload đại diện

Không chọn backend chỉ từ bảng tính hoặc kết quả benchmark chung trên Internet. Tạo một bài thử có dữ liệu và truy vấn gần với production.

### Chuẩn bị dữ liệu

- Dùng trace đại diện cho request bình thường, request lỗi và request chậm.
- Giữ tỷ lệ span/trace gần với hệ thống thật.
- Có attributes/events với kích thước và cardinality tương tự production.
- Dùng cùng sampling policy và resource attributes.
- Nạp dữ liệu ở tốc độ trung bình và peak dự kiến.

### Đo đường ghi

Ghi nhận:

- Accepted spans và refused spans.
- Export success/failure, retry và queue lag.
- Ingest throughput bền vững.
- CPU, RAM, disk IOPS, network và dung lượng tăng.
- Thời gian từ export đến khi trace truy vấn được.

### Đo đường đọc

Chạy các truy vấn đại diện:

1. Tra cứu theo trace ID.
2. Tìm theo service và time range.
3. Tìm theo service và operation.
4. Tìm theo tag/attribute thường dùng.
5. Tìm trace chậm theo duration.
6. Mở trace có số span lớn và nhiều events.
7. Chạy nhiều truy vấn đồng thời trong lúc ingest peak.

Ghi p50/p95/p99 latency, timeout, error rate và tài nguyên tiêu thụ. Đừng chỉ ghi thời gian trung bình vì tail latency mới thường làm trải nghiệm tìm trace kém.

### Đo phục hồi và retention

- Mô phỏng mất một node hoặc một replica.
- Thực hiện rolling upgrade nếu môi trường hỗ trợ.
- Kiểm tra backup và restore.
- Xác nhận retention xóa đúng dữ liệu hết hạn.
- Kiểm tra query trong lúc shard/partition movement hoặc compaction.

Một backend chỉ nên được chấp nhận khi đạt cả mục tiêu ghi, đọc, độ bền và vận hành.

## 12. Ma trận quyết định theo tình huống

| Tình huống | Hướng lựa chọn cần ưu tiên | Điều cần kiểm chứng |
|---|---|---|
| Local learning hoặc demo | In-memory hoặc cấu hình đơn giản | Dữ liệu mất khi restart có chấp nhận được không |
| Production nhỏ, ít người truy vấn | Backend có đường triển khai và vận hành đơn giản | Retention, backup, trace ID lookup và giới hạn dung lượng |
| Nhiều truy vấn khám phá theo tags | Search/index backend | Index cost, cardinality, query p95/p99 và shard sizing |
| Lưu lượng lớn, schema truy vấn ổn định | Distributed database có schema phù hợp | Partitioning, repair, compaction và truy vấn Jaeger thực tế |
| Ingest có burst lớn | Queue/buffer trước storage đích nếu pipeline hỗ trợ | Queue lag, replay, duplicate và độ trễ xuất hiện trace |
| Lưu dữ liệu dài hạn với chi phí thấp | Storage nóng kết hợp archive | Cách restore/rehydrate và thời gian truy xuất |
| Nhiều team hoặc tenant | Backend và lớp query có mô hình phân tách phù hợp | Authorization, isolation và không rò dữ liệu chéo tenant |

Đây là định hướng để lập shortlist. Nếu một backend không được Jaeger v2 distribution đang dùng hỗ trợ, không thể chọn nó chỉ vì phù hợp về mặt lý thuyết; cần xác minh extension/exporter hoặc kiến trúc tích hợp được hỗ trợ.

## 13. Ví dụ chọn backend cho ba quy mô

### Môi trường phát triển cá nhân

Mục tiêu là học OTLP, xem trace và thử cấu hình pipeline. Lưu lượng thấp, dữ liệu không cần giữ lâu và có thể tái tạo. Storage in-memory hoặc lựa chọn local đơn giản có thể đủ.

Điều kiện chấp nhận:

- Người học hiểu dữ liệu có thể mất khi restart.
- Không dùng làm nơi lưu trace production.
- Không cần HA hoặc retention dài.
- Có thể thay storage khi chuyển sang môi trường dùng chung.

### Production vừa với nhu cầu tìm kiếm thường xuyên

Hệ thống có vài trăm trace mỗi giây sau sampling, retention một tuần và nhóm vận hành thường tìm theo service, operation, duration và error attributes. Search/index backend có thể là ứng viên phù hợp nếu nhóm có năng lực vận hành và benchmark chứng minh query đạt mục tiêu.

Trước khi chọn, đo bytes/span, index overhead, shard sizing, heap, ingest peak và p95 query. Kiểm tra lifecycle/rollover và restore. Nếu query chủ yếu theo trace ID, đánh giá xem một backend đơn giản hơn có đáp ứng với chi phí thấp hơn hay không.

### Hệ thống lớn, nhiều cluster và nhiều nhóm

Hệ thống có hàng nghìn span mỗi giây, nhiều môi trường, retention dài và nhiều người dùng đồng thời. Cần thiết kế riêng ingest gateway, routing, storage cluster, Query Service, tenant/security và archive.

Ở quy mô này, quyết định không còn là chọn một database đơn lẻ. Cần benchmark nhiều backend theo cùng workload, đo chi phí toàn hệ thống, xác định ownership vận hành và kiểm thử failure/restore. Có thể cần tách dữ liệu theo môi trường hoặc tenant để kiểm soát noisy neighbor và quyền truy cập.

## 14. Tác động của schema và cardinality

Schema quyết định backend phải lưu và index những trường nào. Resource attributes như service.name, service.version và deployment.environment.name thường hữu ích cho truy vấn và phân loại. Span attributes như HTTP method, route và response status có thể hỗ trợ tìm kiếm theo thao tác.

Cardinality cao xuất hiện khi một key có rất nhiều giá trị khác nhau, ví dụ user ID, order ID, session ID hoặc URL chứa mã riêng. Index mọi giá trị có thể làm tăng số term, kích thước index, memory footprint và thời gian truy vấn.

Một chính sách thực tế:

- Xác định allowlist attribute cần tìm kiếm thường xuyên.
- Giữ các trường định danh service và môi trường nhất quán.
- Chuẩn hóa route để tránh URL động tạo hàng triệu giá trị.
- Giữ trace ID và span ID cho correlation nhưng không index tùy tiện nếu backend không cần.
- Loại bỏ hoặc làm sạch dữ liệu nhạy cảm trước khi lưu.
- Đo tác động khi thêm field mới vào schema/index.

Không nên xóa mọi attribute cardinality cao nếu chúng cần cho điều tra. Hãy đánh giá giá trị vận hành, cách truy vấn và chi phí trước khi quyết định index, lưu nhưng không index, hash hoặc loại bỏ.

## 15. Tích hợp với Jaeger v2: kiểm tra đúng storage component

Jaeger v2 dùng cấu hình theo mô hình OpenTelemetry Collector và các component/extension được đóng gói trong distribution. Trước khi chọn backend, xác minh:

1. Image Jaeger v2 đang dùng có storage extension/exporter cần thiết không.
2. Tên component và schema cấu hình có khớp phiên bản không.
3. Storage exporter được nối vào traces pipeline đúng cách.
4. Query Service được cấu hình đọc cùng backend mà ingest đang ghi.
5. Credential, TLS, endpoint và network policy phù hợp.
6. Health check, metric và log của backend được thu thập.
7. Retention và lifecycle được cấu hình ở đúng lớp chịu trách nhiệm.

Không sao chép một cấu hình từ Collector Contrib hoặc Jaeger phiên bản khác mà không xác minh component có trong image. Một YAML hợp lệ về cú pháp chưa chắc component được build hoặc cấu hình được Jaeger v2 distribution hỗ trợ.

### Sơ đồ logic ingest và query

~~~text
OpenTelemetry SDKs
       |
       | OTLP
       v
Jaeger v2 / Collector pipeline
  receiver -> processors -> storage exporter
                              |
                              v
                        Trace backend
                              ^
                              |
                        Query Service
                              |
                              v
                         Jaeger UI
~~~

Ingest và query là hai đường riêng nhưng phải trỏ đến cùng dữ liệu và cùng phạm vi tenant. Nếu exporter ghi vào backend A trong khi Query Service đọc backend B, trace có thể được ingest thành công nhưng không xuất hiện trong UI.

## 16. Di chuyển hoặc thay backend

Thay storage backend có thể ảnh hưởng dữ liệu lịch sử, query, retention và vận hành. Trước khi chuyển:

1. Xác định dữ liệu nào cần giữ và thời gian lưu trữ bắt buộc.
2. Kiểm tra khả năng export, snapshot hoặc chuyển đổi schema từ backend cũ.
3. Xác minh backend mới hỗ trợ truy vấn cần thiết và tương thích với Jaeger v2.
4. Nạp thử một tập trace đại diện và so sánh kết quả tìm kiếm.
5. Đo ingest/query latency và dung lượng sau index.
6. Thử backup/restore và kiểm tra dữ liệu sau khi phục hồi.
7. Lập kế hoạch cutover, rollback và khoảng thời gian có thể tồn tại dữ liệu ở hai backend.
8. Xác nhận UI/Query Service đọc đúng backend sau cutover.

Không xóa backend cũ ngay sau khi chuyển writer. Có thể còn trace lịch sử, liên kết từ log/ticket và nhu cầu điều tra trong thời gian retention. Nếu không thể migrate toàn bộ dữ liệu, ghi rõ phạm vi lịch sử còn truy cập được và thời điểm chuyển đổi.

## 17. Các lỗi chọn backend thường gặp

| Lựa chọn hoặc giả định | Rủi ro | Cách kiểm tra |
|---|---|---|
| Chọn theo giá mỗi GB | Bỏ qua index, replica, compute và nhân lực | Tính TCO trên workload thực |
| Chỉ benchmark ingest | Search có thể chậm hoặc timeout | Benchmark đồng thời ingest và query |
| Dùng trung bình thay cho peak | Burst làm queue đầy hoặc storage từ chối ghi | Đo peak và headroom |
| Index mọi attribute | Cardinality và chi phí tăng nhanh | Allowlist field và đo index size |
| Chọn backend chỉ vì scale ngang | Schema/query pattern có thể không phù hợp | Benchmark truy vấn Jaeger cụ thể |
| Dùng in-memory cho production | Mất dữ liệu khi restart, thiếu HA | Xác định durability và failure requirements |
| Coi queue là trace storage | Query Service không đọc được dữ liệu từ queue đơn thuần | Bổ sung consumer và storage đích |
| Coi archive là searchable | Trace cũ không xuất hiện trong UI | Thử restore/rehydrate và đo thời gian |
| Tăng retention mà không dự toán | Hết disk hoặc tăng chi phí | Tính dung lượng theo ngày và replication |
| Không thử restore | Backup có thể không dùng được | Thực hiện restore test định kỳ |

## 18. Checklist ra quyết định

Trước khi phê duyệt backend, trả lời:

- Lưu lượng trace và span sau sampling là bao nhiêu ở trung bình và peak?
- Số span/trace và bytes/span đã được đo trên dữ liệu đại diện chưa?
- Retention và mức tăng trưởng một năm là bao nhiêu?
- Người dùng thường tìm theo trace ID hay khám phá theo service, operation và tags?
- Những attributes nào cần index và cardinality của chúng ra sao?
- Mục tiêu ingest throughput, query p95/p99 và availability là gì?
- Backend có được Jaeger v2 distribution hiện tại hỗ trợ không?
- Chi phí gồm compute, RAM, disk, index, replica, network, backup và nhân lực là bao nhiêu?
- Ai chịu trách nhiệm scaling, upgrade, repair, retention và incident response?
- Backup/restore, node failure và rolling upgrade đã được thử chưa?
- Có cần phân tách môi trường/tenant và quyền đọc không?
- Có kế hoạch archive, migration và rollback không?

Nếu chưa có dữ liệu workload hoặc benchmark, hãy ghi quyết định là lựa chọn tạm thời và xác định điều kiện cần đo trước khi mở rộng production. Tránh biến một giả định sizing ban đầu thành cam kết năng lực lâu dài.

## 19. Nguyên tắc cần nhớ

- Chọn backend từ trace rate, span rate, bytes/span, retention và kiểu truy vấn thực tế.
- Ước lượng cả dữ liệu span, index, replica, snapshot và headroom cho peak/bảo trì.
- Backend search/index phù hợp với tìm kiếm nhiều chiều khi index và vận hành được sizing đúng.
- Distributed database chỉ phù hợp khi schema và truy vấn Jaeger tương thích, đồng thời nhóm có năng lực vận hành.
- In-memory phù hợp cho demo/local; queue hỗ trợ buffering; archive phục vụ lưu dài hạn nhưng không mặc nhiên searchable.
- So sánh TCO thay vì chỉ so giá lưu trữ trên mỗi GB.
- Benchmark đồng thời ingest, query, retention, failure và restore bằng workload đại diện.
- Kiểm soát cardinality và chỉ index những thuộc tính có giá trị truy vấn rõ ràng.
- Xác minh storage component có trong Jaeger v2 image và Query Service đọc đúng backend.
- Kiểm tra bảo mật, tenant isolation, backup, restore và ownership vận hành trước khi đưa vào production.

Backend phù hợp là backend đáp ứng được tải ghi, kiểu tìm kiếm, thời gian lưu trữ và mục tiêu sẵn sàng với chi phí vận hành mà tổ chức có thể duy trì. Hãy đo workload trước, benchmark trên dữ liệu đại diện, xác minh component tương thích với Jaeger v2 và tính cả chi phí backup, index, replica cùng nhân lực. Quyết định dựa trên những phép đo đó sẽ bền vững hơn việc chọn theo một nhãn hiệu hoặc một con số dung lượng đơn lẻ.
