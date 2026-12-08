# Đánh giá tổng chi phí lấy mẫu, truyền dữ liệu, xử lý và lưu trữ

Chi phí của Jaeger không chỉ là dung lượng Elasticsearch hoặc OpenSearch. Mỗi trace được giữ lại đều tiêu thụ tài nguyên ở nhiều chặng: SDK tạo span, collector nhận OTLP, mạng truyền dữ liệu, processor xử lý và sampling, Kafka có thể giữ bản đệm, storage lập chỉ mục và nhân bản dữ liệu, còn Query service phải đọc và trả kết quả cho người điều tra.

Muốn tối ưu tổng chi phí, cần đo lượng span thực tế, kích thước span, tỷ lệ trace được giữ, thời gian retention, hệ số index/replica và lưu lượng truy vấn. Chỉ giảm sampling rate có thể làm giảm chi phí storage nhưng cũng làm giảm khả năng tìm nguyên nhân của lỗi hiếm. Chỉ tăng queue hoặc replica có thể xử lý burst nhưng làm tăng bộ nhớ, broker và dung lượng lưu trữ. Quyết định tốt phải cân bằng chi phí với chất lượng điều tra.

## 1. Những thành phần tạo nên tổng chi phí

Một triển khai Jaeger v2 thường có các nhóm chi phí:

| Thành phần | Tài nguyên tiêu thụ | Yếu tố làm chi phí tăng |
| --- | --- | --- |
| Instrumentation và SDK | CPU, bộ nhớ, batch queue của ứng dụng | Nhiều span trên mỗi request, attribute/event lớn, sampling ở phía ứng dụng thấp hiệu quả |
| Ingest/Collector | vCPU, RAM, network, số Pod | Số span/giây, kích thước payload, processor nặng, tail sampling |
| Truyền dữ liệu | Băng thông, lưu lượng liên vùng hoặc liên vùng cloud | OTLP qua nhiều hop, Kafka replication, collector đặt xa ứng dụng |
| Kafka buffer (nếu có) | Broker, disk, network, replication và retention | Lưu lượng đỉnh, outage budget dài, nhiều partition, replication factor cao |
| Storage backend | Primary index, replica, IOPS, RAM, CPU và disk | Span được giữ, document lớn, index overhead, retention dài, replica |
| Query/UI | CPU, RAM, search I/O, cache | Time range rộng, nhiều người dùng, query cardinality cao, dashboard refresh dày |
| Vận hành | Backup, snapshot, monitoring và nhân lực | Nhiều cluster, nhiều môi trường, quy trình nâng cấp và khôi phục phức tạp |

Tổng chi phí nên được nhìn như một ngân sách gồm nhiều phần:

\[
C_{\text{total}} =
C_{\text{ingest}} +
C_{\text{network}} +
C_{\text{processing}} +
C_{\text{buffer}} +
C_{\text{storage}} +
C_{\text{query}} +
C_{\text{operations}}
\]

Mỗi nhà cung cấp cloud hoặc hệ thống on-premise tính giá theo đơn vị khác nhau. Hãy dùng đơn giá thực tế của môi trường để quy đổi CPU-hour, GB-month, IOPS, network egress và broker-hour thành tiền. Không có một giá cố định đúng cho mọi cụm Jaeger.

## 2. Đo lưu lượng span trước khi lập ngân sách

Đầu vào cơ bản là số request, số span trung bình trên mỗi trace và kích thước dữ liệu:

- \(R\): số request hoặc trace được tạo trong một ngày.
- \(S\): số span trung bình trên mỗi trace.
- \(p\): tỷ lệ trace được giữ lại, từ 0 đến 1.
- \(B_s\): kích thước span trung bình trên storage, tính bằng byte.
- \(B_w\): kích thước span trung bình trên đường truyền, tính bằng byte.
- \(D\): số ngày retention.

Số span được tạo mỗi ngày:

\[
N_{\text{created}} = R \times S
\]

Số span dự kiến được giữ:

\[
N_{\text{kept}} = R \times S \times p
\]

Nếu một trace có nhiều span và sampling được quyết định theo trace, các span trong trace thường được giữ hoặc loại cùng nhau. Khi tính toán, không nên lấy tỷ lệ sampling của từng span độc lập nếu cấu hình thực tế là trace-based sampling.

Đừng chỉ dùng số request làm đại diện cho lượng trace. Một request đơn giản có thể chỉ tạo 2–3 span; một request đi qua gateway, service, cache, database và message broker có thể tạo hàng chục span. Hãy đo số span trung bình và phân vị cao trên dữ liệu thực tế.

## 3. Ước tính dung lượng lưu trữ

Lượng dữ liệu logic được ghi mỗi ngày:

\[
V_{\text{daily}} = N_{\text{kept}} \times B_s
\]

Dung lượng primary index trong thời gian retention:

\[
V_{\text{primary}} =
V_{\text{daily}} \times D \times F_{\text{index}}
\]

Trong đó \(F_{\text{index}}\) là hệ số ước lượng cho mapping, inverted index, doc values và metadata. Hệ số này phải được đo từ cluster thực tế; không mặc định bằng 1 vì dung lượng trên đĩa thường khác tổng kích thước payload span.

Nếu storage có \(r\) replica cho mỗi primary shard, dung lượng vật lý ước tính:

\[
V_{\text{physical}} =
V_{\text{primary}} \times (1+r)
\]

Công thức này chưa bao gồm snapshot/backup, segment merge tạm thời, free-space headroom và dữ liệu phụ trợ như service, dependency hoặc sampling index. Hãy cộng thêm ngân sách cho các thành phần đó khi lập capacity plan.

Ví dụ:

- 100.000 trace/ngày.
- Trung bình 8 span/trace.
- Giữ lại 10% trace.
- Mỗi span chiếm trung bình 2 KiB trong storage.
- Retention 7 ngày.
- Hệ số index 1,5.
- Một replica cho mỗi primary shard.

Tính:

\[
N_{\text{created}} = 100.000 \times 8 = 800.000
\]

\[
N_{\text{kept}} = 800.000 \times 0,1 = 80.000
\]

Dung lượng logic mỗi ngày xấp xỉ 160 MiB. Trong 7 ngày là khoảng 1.120 MiB. Sau hệ số index 1,5 và một replica, dung lượng trace index vật lý xấp xỉ 3.360 MiB, chưa gồm snapshot và headroom.

Đây là mô hình ước tính, không phải sizing cuối cùng. Kích thước span thay đổi theo số attributes, events, links, resource attributes và kiểu dữ liệu. Hãy đo dung lượng index sau khi ingest một mẫu đại diện rồi cập nhật \(B_s\) và \(F_{\text{index}}\).

## 4. Tính chi phí truyền dữ liệu

Sampling ở đâu quyết định dữ liệu phải đi qua mạng tới đâu. Nếu SDK thực hiện head sampling, trace bị loại có thể không được export khỏi ứng dụng. Nếu tail sampling đặt ở collector, collector phải nhận các span trước khi biết trace có được giữ hay không.

Ước tính băng thông trung bình cho một đường truyền:

\[
BW_{\text{avg}} =
\frac{N_{\text{sent}} \times B_w}{86.400}
\]

Trong đó \(N_{\text{sent}}\) là số span thực sự đi qua đường truyền đó trong ngày. Chia cho 86.400 để đổi byte/ngày thành byte/giây. Khi tính network billing, cần dùng kích thước wire thực tế sau serialization và compression, không dùng kích thước document đã lập chỉ mục.

Ví dụ với 800.000 span/ngày, mỗi span trung bình 1,5 KiB trên wire:

- Không sampling ở SDK: khoảng 1,2 GB/ngày đi tới collector.
- Head sampling 10% ở SDK: khoảng 120 MB/ngày đi tới collector.
- Tail sampling giữ 10% tại collector: vẫn cần nhận khoảng 1,2 GB/ngày trước khi loại trace.

Số liệu trên bỏ qua OTLP framing, batch overhead, retry và compression. Đo traffic ở network interface hoặc proxy để hiệu chỉnh.

Nếu collector, Kafka và storage nằm ở các vùng mạng khác nhau, cùng một span có thể tạo nhiều lần truyền: ứng dụng tới collector, collector tới broker, broker replication giữa node và ingester tới storage. Tính riêng từng hop để không bỏ sót network egress và cross-zone traffic.

## 5. Head sampling và tail sampling có cấu trúc chi phí khác nhau

| Tiêu chí | Head sampling | Tail sampling |
| --- | --- | --- |
| Thời điểm quyết định | Khi bắt đầu trace hoặc ở SDK/đầu pipeline | Sau khi collector đã nhận một phần hoặc toàn bộ trace |
| Network tới collector | Chỉ gửi trace được chọn nếu sampling ở SDK | Gửi các span cần thiết để collector ra quyết định |
| Khả năng giữ trace lỗi/chậm | Có thể bỏ lỡ lỗi phát sinh sau quyết định sampling | Có thể ưu tiên trace có error hoặc latency cao |
| Tài nguyên collector | Thấp hơn khi tỷ lệ head sampling nhỏ | Cần bộ nhớ, CPU và quản lý trạng thái trace |
| Độ phức tạp | Đơn giản, quyết định sớm | Cần gom span cùng trace và chờ quyết định |
| Ảnh hưởng tới chi phí storage | Giảm trực tiếp số trace ghi storage | Giảm số trace lưu, nhưng không giảm toàn bộ chi phí ingest trước sampler |

Head sampling phù hợp khi cần kiểm soát băng thông và ingest ở quy mô lớn. Tail sampling phù hợp khi cần giữ trace lỗi, trace chậm hoặc một nhóm nghiệp vụ quan trọng mà không phải lưu mọi trace.

Tail sampling không phải lúc nào cũng đắt hơn về tổng chi phí. Nếu nó cho phép giảm tỷ lệ lưu trace mạnh mà vẫn giữ được dữ liệu có giá trị, chi phí storage có thể giảm đáng kể. Tuy nhiên, phần ingest, network và compute trước quyết định sampling vẫn tồn tại. Phải tính cả bộ nhớ giữ trace chờ quyết định và khả năng định tuyến span cùng trace tới cùng một sampler instance.

## 6. Ước tính bộ nhớ cho tail sampling

Tail sampling phải giữ span trong bộ nhớ trong thời gian chờ đủ dữ liệu hoặc hết cửa sổ quyết định. Mức bộ nhớ phụ thuộc tốc độ ingest, kích thước span, thời gian chờ và overhead cấu trúc dữ liệu.

Ước tính thô:

\[
M_{\text{tail}} \approx
R_{\text{bytes}} \times T_{\text{decision}} \times F_{\text{memory}}
\]

Trong đó:

- \(R_{\text{bytes}}\): tốc độ byte/giây đi vào sampler.
- \(T_{\text{decision}}\): cửa sổ chờ quyết định, tính bằng giây.
- \(F_{\text{memory}}\): hệ số overhead của map, object, trace state và buffer.

Ví dụ collector nhận 4 MiB/s, giữ trace trong 30 giây và dùng hệ số overhead giả định 2,5:

\[
M_{\text{tail}} \approx 4 \times 30 \times 2,5 = 300\text{ MiB}
\]

Đây là ước lượng sơ bộ. Khi triển khai, cần cộng headroom cho burst, GC, batch, queue, metadata và các pipeline khác trong cùng tiến trình. Đo heap/RSS khi tải thực tế thay vì cấp RAM đúng bằng kết quả công thức.

Nếu trace có nhiều span đến trễ hoặc service gửi dữ liệu không đồng đều, cửa sổ chờ dài hơn có thể cần thiết nhưng làm tăng memory và latency. Nếu cửa sổ quá ngắn, tail sampler có thể quyết định trước khi nhận đủ span và làm trace không đầy đủ.

## 7. Chi phí xử lý trong collector

CPU collector phụ thuộc số span đi qua pipeline và độ phức tạp của processor:

- Attributes/resource processor thực hiện thao tác trên từng span hoặc resource.
- Transform/filter đánh giá biểu thức và có thể duyệt attributes/events.
- Tail sampling giữ trace state, đánh giá policy và quản lý timeout.
- Batch processor gom dữ liệu nhưng tiêu thụ memory và có thể thay đổi thời điểm flush.
- Exporter serialization, compression, retry và bulk preparation tiêu thụ CPU.

Mô hình CPU đơn giản:

\[
CPU_{\text{hours}} \approx
\frac{N_{\text{processed}} \times C_{\text{span}}}
{3.600 \times U}
\]

Trong đó \(C_{\text{span}}\) là CPU time trung bình trên mỗi span, tính bằng giây CPU; \(U\) là tỷ lệ sử dụng CPU mục tiêu (ví dụ 0,6 để giữ headroom). Đây là mô hình lập ngân sách, không phải công thức sizing thay thế benchmark.

Đo CPU theo span/second dưới tải đại diện. So sánh cùng một workload khi bật/tắt processor hoặc sampling policy để xác định chi phí tăng thêm. Không loại bỏ redaction hoặc validation chỉ để tiết kiệm CPU nếu chúng bảo vệ dữ liệu nhạy cảm.

## 8. Chi phí Kafka buffer

Kafka giúp tách tốc độ ingest khỏi tốc độ ghi storage và giữ record qua thời gian ingester/storage gián đoạn. Đổi lại, Kafka thêm broker, disk, network, replication, partition và vận hành.

Dung lượng topic ước tính:

\[
V_{\text{Kafka}} \approx
R_{\text{wire}} \times T_{\text{retention}} \times RF
\]

Trong đó \(R_{\text{wire}}\) là byte/giây ghi vào topic, \(T_{\text{retention}}\) là thời gian retention tính bằng giây, và \(RF\) là replication factor. Công thức chưa tính segment/index overhead, compression, compaction hoặc headroom.

Kafka cost tăng khi:

- Tỷ lệ sampling trước Kafka cao hoặc không sampling.
- Payload span lớn, có nhiều attributes/events.
- Retention cần đủ dài để chịu outage.
- Replication factor cao hoặc broker phân bố qua nhiều zone.
- Số partition tăng, kéo theo file handle, metadata và chi phí vận hành.
- Consumer không theo kịp, khiến lag và disk usage tăng.

Nếu dữ liệu nhạy cảm cần được loại bỏ, phải đặt sanitizer trước Kafka exporter. Làm sạch ở ingester không giảm dữ liệu đã được lưu trong topic.

Không coi Kafka là storage trace dài hạn mặc định. Kafka retention chủ yếu phục vụ buffer/replay; trace backend vẫn cần index và query phù hợp với nhu cầu điều tra.

## 9. Chi phí storage và retention

Storage thường là phần chi phí lớn và dễ dự đoán nhất vì tăng theo số span được giữ và số ngày retention. Với Elasticsearch/OpenSearch, cần tính:

- Primary shard data.
- Replica shard data.
- Inverted index, doc values và mapping overhead.
- Segment merge và disk headroom.
- Snapshot/backup.
- Index phụ trợ cho service, operation, dependency và sampling nếu có.
- CPU/RAM/IOPS để ghi và tìm kiếm.

Retention dài hơn tuyến tính làm tăng dung lượng trace chính nếu lưu lượng ổn định. Ví dụ tăng retention từ 7 lên 14 ngày gần như nhân đôi phần dữ liệu trace đang giữ, chưa kể snapshot và overhead.

Không chỉ giảm retention để tiết kiệm. Hãy chia dữ liệu theo giá trị:

- Trace thông thường có thể giữ thời gian ngắn hơn.
- Trace lỗi hoặc giao dịch quan trọng có thể cần chính sách lưu giữ riêng nếu kiến trúc hỗ trợ.
- Archive có thể dùng cho trace cần lưu dài hạn nhưng ít truy vấn.
- Snapshot hỗ trợ khôi phục nhưng không thay thế retention/query policy.

Jaeger archive không đồng nghĩa tự động chuyển toàn bộ trace cũ sang tier rẻ hơn. Thiết kế archive và storage lifecycle theo backend thực tế, đồng thời kiểm tra cách truy xuất trace archived.

## 10. Chi phí truy vấn và trải nghiệm điều tra

Lưu trace rẻ hơn không có ích nếu Query service không thể trả kết quả trong thời gian chấp nhận được. Chi phí truy vấn phụ thuộc:

- Số index và shard cần tìm.
- Time range của query.
- Cardinality của service, operation và tags.
- Số trace/span trả về.
- Số người dùng và dashboard refresh rate.
- Cache, heap, CPU và storage IOPS.

Các biện pháp giảm tải:

1. Đặt lookback phù hợp với retention và nhu cầu vận hành.
2. Khuyến khích lọc theo service/operation trước khi mở rộng điều kiện.
3. Giới hạn search depth và kết quả trả về.
4. Tránh attribute cardinality rất cao nếu không cần truy vấn.
5. Không refresh dashboard quá thường xuyên khi dữ liệu ít thay đổi.
6. Tách Query workload khỏi ingest workload khi cần scale độc lập.

Giảm attributes có thể làm giảm dung lượng index và cardinality, nhưng đừng xóa các trường quan trọng cho điều tra như service, operation, status, error type hoặc route template.

## 11. So sánh ba vị trí sampling

Sampling có thể được đặt ở nhiều vị trí; vị trí quyết định phần chi phí nào được tiết kiệm:

| Vị trí | Giảm network trước collector? | Giảm collector compute? | Giảm Kafka/storage? | Lưu ý |
| --- | --- | --- | --- | --- |
| SDK head sampling | Có | Có | Có | Quyết định sớm; có thể bỏ trace lỗi phát sinh sau đó |
| Collector head/probabilistic sampling | Không giảm network ứng dụng → collector | Giảm các bước sau sampler | Có | Collector vẫn nhận và xử lý đến sampler |
| Collector tail sampling | Không | Không giảm chi phí nhận/giữ trace trước quyết định | Có | Cần memory, trace affinity và decision window |

Nếu dùng head sampling tại SDK và tail sampling ở collector, cần hiểu rõ hai tầng quyết định. Tail sampler không thể khôi phục trace đã bị SDK loại trước khi gửi.

Để giữ trace nhất quán, sampling phải hoạt động ở cấp trace và truyền sampling decision qua W3C Trace Context. Nếu các service độc lập tự chọn sampling không theo parent context, một trace có thể bị thiếu span ở một số service.

## 12. Chất lượng quan sát cũng là một phần của bài toán chi phí

Chi phí thấp nhất không đồng nghĩa hệ thống tốt nhất. Tỷ lệ sampling quá thấp có thể khiến:

- Không còn đủ trace để tái hiện lỗi hiếm.
- Không quan sát được dependency chỉ xuất hiện trong luồng ít traffic.
- Mẫu trace không đại diện cho các nhóm người dùng hoặc vùng triển khai.
- Người trực sự cố không thể xác định span gây latency.

Đánh giá sampling bằng cả chi phí và coverage:

- Tỷ lệ trace lỗi được giữ lại.
- Tỷ lệ trace chậm được giữ lại.
- Coverage theo service, operation và environment.
- Khả năng tái dựng trace end-to-end.
- Tỷ lệ span bị loại do queue/memory pressure ngoài sampling policy.

Tail sampling có thể ưu tiên trace lỗi hoặc latency cao, nhưng phải tính bộ nhớ, thời gian chờ và nguy cơ mất trace khi sampler quá tải. Policy nên có tỷ lệ giữ mặc định cho traffic bình thường và quy tắc ưu tiên cho nhóm trace quan trọng.

## 13. Lập mô hình chi phí theo kịch bản

Không chọn một sampling rate duy nhất rồi triển khai ngay. Hãy lập ít nhất ba kịch bản:

| Kịch bản | Sampling/retention | Mục tiêu |
| --- | --- | --- |
| Baseline | Sampling hiện tại, retention hiện tại | Làm mốc chi phí và coverage |
| Tiết kiệm | Head sampling thấp hơn, retention ngắn hơn | Xác định mức giảm chi phí có thể chấp nhận |
| Ưu tiên lỗi | Tail sampling giữ error/slow trace, retention theo tier | Giữ trace quan trọng trong giới hạn ngân sách |

Với từng kịch bản, tính:

- Span/ngày được tạo và được giữ.
- GB/ngày qua từng network hop.
- CPU-hour và RAM cho collector/sampler.
- Kafka broker/disk/retention nếu có.
- Primary và replica storage theo retention.
- Snapshot/backup.
- Query latency và số trace trả về.
- Tỷ lệ lỗi/chậm được giữ trong tập trace.

Ghi rõ giả định về kích thước span, hệ số index, compression, replica và burst. Nếu một giả định chưa được đo, đánh dấu là ước lượng để tránh xem số dự báo như hóa đơn chính xác.

## 14. Ví dụ so sánh head sampling và tail sampling

Giả sử hệ thống tạo 800.000 span/ngày, trung bình 1,5 KiB/span trên đường truyền và 2 KiB/span trong storage. Mục tiêu giữ 10% trace, retention 7 ngày.

| Chỉ số | Head sampling 10% tại SDK | Tail sampling 10% tại collector |
| --- | ---: | ---: |
| Span gửi tới collector | Khoảng 80.000/ngày | Khoảng 800.000/ngày |
| Dữ liệu wire tới collector | Khoảng 120 MiB/ngày | Khoảng 1.200 MiB/ngày |
| Span lưu storage | Khoảng 80.000/ngày | Khoảng 80.000/ngày |
| Dữ liệu storage logic/ngày | Khoảng 160 MiB | Khoảng 160 MiB |
| Chi phí xử lý trước quyết định | Thấp hơn | Cao hơn |
| Bộ nhớ giữ trace chờ quyết định | Không cần ở SDK head sampler | Cần tại tail sampler |
| Khả năng ưu tiên lỗi/trace chậm | Hạn chế nếu quyết định đã đưa ra ở đầu trace | Có thể áp dụng policy theo nội dung trace |

Các con số là ví dụ minh họa, không phải benchmark. Với head sampling, trace bị loại ở SDK không đi tới collector. Với tail sampling, collector nhận toàn bộ span trước khi quyết định giữ 10%, do đó network và ingest compute cao hơn dù dung lượng storage cuối cùng tương đương.

Nếu tail sampling giúp giữ hầu hết trace lỗi trong khi head sampling bỏ lỡ nhiều lỗi hiếm, chi phí cao hơn ở ingest có thể đáng giá. Hãy đánh giá theo mục tiêu phát hiện và điều tra sự cố, không chỉ theo GB lưu trữ.

## 15. Quy trình đo và tối ưu trong môi trường thực tế

1. Thu thập baseline trong một khoảng thời gian đại diện, bao gồm giờ cao điểm và thấp điểm.
2. Đo request/trace mỗi giây, span mỗi trace, kích thước OTLP trên wire và kích thước document trong storage.
3. Ghi sampling decision và tỷ lệ trace được giữ theo service/operation.
4. Đo CPU/RAM của SDK, collector, tail sampler, Kafka, ingester và storage.
5. Đo queue occupancy, Kafka lag, retry, dropped/refused spans và storage write latency.
6. Đo dung lượng primary/replica, index overhead, snapshot và tốc độ tăng GB/ngày.
7. Đo Query latency và tỷ lệ tìm thấy trace lỗi/chậm trong tập thử nghiệm.
8. Thay đổi một biến mỗi lần: sampling, processor, batch, queue, retention hoặc replica.
9. Chạy lại cùng workload và so sánh cả chi phí lẫn coverage.
10. Chọn cấu hình có headroom cho burst, outage và tăng trưởng traffic.

Không thay sampling rate, retention và queue size cùng lúc nếu chưa có baseline. Khi nhiều biến đổi xảy ra đồng thời, khó xác định nguyên nhân chi phí hoặc chất lượng trace thay đổi.

## 16. Checklist lập ngân sách và capacity plan

- [ ] Đã đo request/trace mỗi ngày và span trung bình trên mỗi trace.
- [ ] Đã đo kích thước span trên wire và document trong storage.
- [ ] Đã xác định sampling rate thực tế và vị trí sampling.
- [ ] Đã tính network cho từng hop, bao gồm Kafka replication và cross-zone.
- [ ] Đã đo CPU/RAM trên mỗi span và chi phí tail sampling.
- [ ] Đã tính queue/buffer theo burst và outage budget.
- [ ] Đã tính retention, index overhead, replica và snapshot.
- [ ] Đã đo query load, latency và giới hạn search.
- [ ] Đã kiểm tra coverage của trace lỗi, trace chậm và service ít traffic.
- [ ] Đã có headroom cho tăng trưởng, compaction và storage recovery.
- [ ] Đã lập kịch bản baseline, tiết kiệm và ưu tiên trace lỗi.
- [ ] Đã ghi rõ các giả định chưa được đo.

## 17. Bài thực hành

Triển khai Jaeger v2 với một ứng dụng demo có nhiều service và một storage backend. Tạo tải ổn định cùng một đợt burst ngắn để đo chi phí:

1. Gửi trace ở sampling 100% trong môi trường lab và ghi số span/ngày, bytes/giây, CPU/RAM, queue và dung lượng storage.
2. Chuyển sang head sampling 10% ở SDK; đo lại network tới collector, collector CPU và storage growth.
3. Thử tail sampling giữ trace lỗi và trace chậm ở collector; đo RAM sampler, CPU, ingest network và storage growth.
4. Đặt Kafka giữa collector và ingester; đo disk usage theo retention và replication factor.
5. Thay đổi retention từ 7 lên 14 ngày trong mô hình dự báo và tính dung lượng vật lý.
6. Tăng số replica storage trong mô hình và tính phần dung lượng bổ sung.
7. Gửi query trong time range ngắn rồi mở rộng time range; so sánh Query latency và I/O.
8. Đối chiếu trace lỗi/chậm được giữ giữa head và tail sampling.
9. Lập bảng chi phí theo đơn giá của môi trường và ghi rõ giả định.
10. Chọn một cấu hình cân bằng ngân sách, coverage và thời gian điều tra; giải thích trade-off.

Người học hoàn thành khi tính được span/ngày, network throughput, dung lượng storage theo retention/replica, ước tính memory tail sampler, phân biệt nơi sampling tiết kiệm tài nguyên và chứng minh được vì sao cấu hình rẻ hơn vẫn đáp ứng yêu cầu điều tra.

## 18. Tài liệu tham khảo

- [Jaeger v2.23 – Sampling](https://www.jaegertracing.io/docs/2.23/sampling/): các cơ chế sampling và cấu hình liên quan.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): các thành phần ingest, storage và query trong Jaeger.
- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): lựa chọn storage và các đặc tính backend.
- [Jaeger v2.23 – Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/): index, retention, rollover và cấu hình lưu trace.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): buffer Kafka, collector/ingester và cấu hình lưu lượng.
- [OpenTelemetry Collector – Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): policy tail sampling, decision wait và giới hạn tài nguyên.
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/): head/tail sampling và ảnh hưởng tới dữ liệu trace.
