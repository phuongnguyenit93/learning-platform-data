# Chính sách retention, dọn dữ liệu và theo dõi tăng trưởng dung lượng

Retention xác định trace được giữ lại trong bao lâu; quy trình dọn dữ liệu biến thời hạn đó thành việc giải phóng tài nguyên thực tế. Với Jaeger v2, hai việc này cần được thiết kế cùng đường ingest OTLP, pipeline xử lý và backend lưu trữ. Nếu chỉ cấu hình thời gian lưu mà không theo dõi tác vụ xóa, dung lượng vẫn có thể tăng đến mức ảnh hưởng khả năng ghi trace mới. Ngược lại, xóa dữ liệu quá sớm có thể làm mất bằng chứng cần thiết để điều tra sự cố.

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Receiver tiếp nhận span, processor có thể lọc hoặc lấy mẫu, exporter chuyển dữ liệu đến backend và thành phần truy vấn đọc trace từ kho đã cấu hình. Chính sách retention thường được thực thi bởi backend lưu trữ hoặc cơ chế quản lý vòng đời của backend. Vì vậy, cần xác định rõ nơi đặt chính sách, cách dữ liệu hết hạn được xóa và thời điểm dung lượng vật lý thực sự giảm. Tên thành phần, tùy chọn cấu hình và khả năng retention thay đổi theo backend, phiên bản và bản phân phối Jaeger.

## 1. Phân biệt sampling, retention và dọn dữ liệu

Ba cơ chế này tác động đến dữ liệu ở các giai đoạn khác nhau:

| Cơ chế | Thời điểm tác động | Mục đích | Câu hỏi cần trả lời |
|---|---|---|---|
| Sampling | Trước hoặc trong pipeline xử lý trace | Quyết định trace/span nào được lưu | Trace nào cần giữ để quan sát và điều tra? |
| Retention | Sau khi dữ liệu đã được ghi | Xác định thời gian dữ liệu còn được giữ và truy vấn | Dữ liệu được giữ trong bao lâu? |
| Dọn dữ liệu | Khi dữ liệu hết hạn hoặc được chọn xóa | Xóa dữ liệu cũ và thu hồi tài nguyên | Dữ liệu đã hết hạn có được xóa và dung lượng có được thu hồi chưa? |

Sampling giảm lượng dữ liệu đi vào kho. Retention giới hạn thời gian tích lũy dữ liệu. Dọn dữ liệu thực hiện việc loại bỏ dữ liệu hết hạn theo cơ chế của backend. Không nên dùng sampling thay cho retention: giảm tỷ lệ sampling không xóa các trace cũ đã lưu. Cũng không nên coi việc đặt retention là bằng chứng dữ liệu đã được xóa ngay lập tức.

Một vòng đời điển hình:

```mermaid
flowchart LR
    A["Ứng dụng gửi OTLP"] --> B["Collector: receiver và processor"]
    B --> C["Exporter ghi trace"]
    C --> D[("Backend lưu trữ")]
    D --> E["Giai đoạn còn retention"]
    E --> F["Dữ liệu hết hạn"]
    F --> G["Tác vụ xóa / TTL / lifecycle"]
    G --> H["Thu hồi dung lượng vật lý"]
    D --> I["Jaeger Query"]
    E --> I
```

Có thể xảy ra khoảng trễ giữa thời điểm dữ liệu hết hạn về mặt logic và thời điểm backend giải phóng dung lượng. Ví dụ, TTL có thể đánh dấu dữ liệu hết hạn nhưng file dữ liệu vẫn còn cho đến khi compaction chạy. Một index đã chuyển sang trạng thái chờ xóa cũng có thể chưa được xóa nếu tác vụ lifecycle bị lỗi hoặc đang chờ lịch chạy.

## 2. Xác định chính sách retention

Một chính sách tốt cần xuất phát từ mục tiêu vận hành và yêu cầu sử dụng trace. Không nên chọn thời gian lưu chỉ dựa trên dung lượng hiện tại.

### 2.1. Các căn cứ để chọn thời gian lưu

- **Thời gian phát hiện sự cố:** cần giữ trace đủ lâu để nhóm vận hành phát hiện, phân loại và bắt đầu điều tra sự cố.
- **Chu kỳ phát hành:** hệ thống có chu kỳ release dài hoặc cần so sánh hành vi trước/sau triển khai có thể cần thời gian lưu dài hơn.
- **Đặc điểm tải:** dịch vụ có lưu lượng cao tạo dữ liệu nhanh; cùng một thời gian retention có thể tiêu tốn dung lượng rất khác nhau giữa các môi trường.
- **Mục tiêu truy vấn:** trace gần đây thường được truy vấn thường xuyên; dữ liệu cũ có thể chỉ cần giữ để điều tra theo yêu cầu.
- **Chi phí và năng lực backend:** thời gian lưu phải phù hợp với dung lượng, throughput ghi, khả năng truy vấn và chi phí bản sao.
- **Yêu cầu quản trị dữ liệu:** xác định yêu cầu nội bộ về lưu trữ, quyền truy cập, dữ liệu nhạy cảm và quy trình xóa khi cần.

Nên phân biệt retention theo môi trường và mức độ quan trọng của dịch vụ. Môi trường development hoặc test thường không cần giữ trace lâu như production. Nếu backend hỗ trợ phân vùng theo tenant, index hoặc nhóm dữ liệu, có thể áp dụng chính sách khác nhau, nhưng phải bảo đảm truy vấn Jaeger và cơ chế xóa hiểu đúng phạm vi đó.

### 2.2. Định nghĩa chính sách thành các thuộc tính có thể kiểm tra

Mỗi chính sách nên ghi rõ:

| Thuộc tính | Nội dung cần xác định |
|---|---|
| Phạm vi | Cluster, tenant, service, môi trường, index hoặc keyspace áp dụng |
| Thời gian lưu | Số ngày/giờ tính từ mốc thời gian nào |
| Cơ chế hết hạn | TTL, lifecycle policy, xóa partition/index hoặc cơ chế backend tương ứng |
| Lịch thực thi | Liên tục, theo chu kỳ hay theo lịch |
| Thời gian thu hồi | Khoảng trễ chấp nhận được từ hết hạn đến khi dung lượng được giải phóng |
| Ngoại lệ | Dữ liệu cần giữ lâu hơn theo quy trình được phê duyệt |
| Xác minh | Cách chứng minh dữ liệu cũ đã hết hạn và dung lượng giảm |
| Chủ sở hữu | Nhóm chịu trách nhiệm cấu hình, theo dõi và xử lý lỗi |

Phải xác định mốc tuổi của dữ liệu. Thông thường, retention dựa trên thời điểm span hoặc index được ghi, nhưng hai mốc này không luôn giống nhau. Trace đến trễ, dữ liệu được nạp lại hoặc đồng hồ hệ thống sai có thể làm kết quả xóa khác với kỳ vọng. Với index theo ngày, cần tính đến thời điểm tạo index và thời điểm span thực sự phát sinh.

### 2.3. Ví dụ chọn retention theo mục tiêu

Giả sử nhóm vận hành muốn tìm trace để điều tra sự cố trong vòng hai tuần sau khi phát sinh. Một chính sách 14 ngày có thể là điểm bắt đầu để tính dung lượng. Tuy nhiên, trước khi áp dụng, cần kiểm tra:

1. Sự cố có thể được phát hiện sau hơn 14 ngày hay không.
2. Có quy trình điều tra cần đối chiếu với release cũ hơn hay không.
3. Dung lượng tăng mỗi ngày có cho phép giữ dữ liệu trong khoảng đó không.
4. Backend có thể xóa đúng hạn và vẫn phục vụ truy vấn ổn định hay không.
5. Có nhóm dữ liệu hoặc môi trường cần thời gian lưu khác hay không.

Sau khi áp dụng, theo dõi dữ liệu thực tế trong nhiều chu kỳ retention. Nếu dung lượng không ổn định quanh mức dự kiến, kiểm tra ingestion, index overhead, replication và tiến độ xóa trước khi thay đổi thời gian lưu.

## 3. Triển khai retention theo backend

Jaeger v2 không nên được xem là một bộ đếm thời gian lưu chung cho mọi loại kho dữ liệu. Cơ chế thực thi phụ thuộc backend được cấu hình. Hãy quản lý chính sách ở đúng lớp chịu trách nhiệm và xác minh rằng cấu hình đó áp dụng cho các index, bảng hoặc partition mà Jaeger thực sự sử dụng.

### 3.1. Elasticsearch và OpenSearch

Với Elasticsearch hoặc OpenSearch, dữ liệu Jaeger thường được lưu trong các index theo cấu trúc do storage implementation hoặc cấu hình triển khai quy định. Có thể sử dụng cơ chế quản lý vòng đời index như ILM của Elasticsearch hoặc ISM của OpenSearch nếu backend và cách tổ chức index hỗ trợ.

Một lifecycle policy thường có các giai đoạn:

- **Hot:** index nhận ghi và phục vụ truy vấn thường xuyên.
- **Warm:** dữ liệu ít được ghi hơn; có thể giảm tài nguyên hoặc tối ưu cấu trúc tùy khả năng backend.
- **Cold hoặc giai đoạn lưu trữ chi phí thấp:** chỉ dùng khi kiến trúc và yêu cầu truy vấn cho phép.
- **Delete:** xóa index khi đạt điều kiện hết hạn.

Các điểm cần kiểm tra:

1. Policy đã được tạo và gắn vào đúng index template hoặc index cần quản lý chưa.
2. Index mới có tự nhận policy sau rollover không.
3. Điều kiện rollover dựa trên tuổi, kích thước hay số lượng tài liệu; có phù hợp với tốc độ ingest không.
4. Giai đoạn delete có điều kiện thời gian đúng và không xóa nhầm index đang hoạt động không.
5. Alias, template và quy tắc đặt tên index có còn phù hợp sau rollover không.
6. Tác vụ lifecycle có bị lỗi, bị retry kéo dài hoặc bị dừng do thiếu dung lượng không.

Không giả định một policy gắn vào index hiện tại sẽ tự động áp dụng cho mọi index tương lai. Cần kiểm tra template và index mới sau rollover. Cũng cần xác minh cách backend tính tuổi index: một index được tạo theo ngày có thể chứa span đến muộn hoặc dữ liệu có timestamp khác ngày tạo.

Trước khi xóa index, xác định chính xác index thuộc Jaeger, phạm vi thời gian chứa trong đó và vai trò của index trong alias hoặc truy vấn. Không dùng thao tác xóa thủ công theo wildcard rộng khi chưa xác minh tập index mục tiêu. Với dữ liệu production, quy trình thay đổi policy cần có bước xem trước danh sách index chịu tác động và phương án khôi phục phù hợp.

### 3.2. Cassandra

Cassandra thường dùng TTL để xác định thời gian sống của dữ liệu. Khi ghi, dữ liệu có thể được gắn thời hạn theo cấu hình bảng hoặc thao tác ghi. Hãy kiểm tra cấu hình của storage implementation Jaeger đang dùng để biết TTL được áp dụng cho bảng span, dependency và dữ liệu phụ trợ như thế nào.

TTL hết hạn không đồng nghĩa dung lượng đĩa được thu hồi ngay. Cassandra đánh dấu dữ liệu hết hạn bằng tombstone; việc loại bỏ vật lý phụ thuộc compaction, thời gian giữ tombstone và trạng thái các replica. Vì vậy, cần theo dõi:

- TTL thực tế của từng loại dữ liệu mà Jaeger ghi.
- Số tombstone, SSTable và áp lực compaction.
- Compaction backlog và tốc độ xử lý.
- Dung lượng theo node và mức phân bố dữ liệu.
- Trạng thái repair và tính nhất quán giữa các replica.
- Cấu hình liên quan đến tombstone và thời gian giữ tombstone của cluster.

Không rút ngắn thời gian giữ tombstone hoặc thay đổi compaction chỉ để làm dung lượng giảm nhanh nếu chưa hiểu ảnh hưởng đến replica chưa đồng bộ. Với Cassandra, cần giữ quy trình repair và compaction phù hợp để tránh loại bỏ dữ liệu không an toàn hoặc làm tăng chi phí đọc.

### 3.3. Backend khác

Nếu Jaeger triển khai với một backend khác, hãy tìm cơ chế retention chính thức của backend đó. Một số hệ thống quản lý vòng đời theo partition hoặc bảng; một số dùng TTL theo bản ghi; một số cần tác vụ xóa riêng. Cần xác định liệu thao tác hết hạn có diễn ra tự động, có thể quan sát và có giải phóng dung lượng vật lý hay không.

Không sao chép nguyên cấu hình ILM, ISM hoặc TTL từ backend này sang backend khác. Cùng một khái niệm retention nhưng thời điểm tính tuổi, phạm vi áp dụng, cách xóa và độ trễ thu hồi có thể khác nhau.

## 4. Tổ chức dọn dữ liệu an toàn

Dọn dữ liệu cần có ranh giới rõ ràng để tránh xóa nhầm trace còn trong thời hạn lưu hoặc ảnh hưởng dữ liệu đang được ghi.

### 4.1. Xác định tập dữ liệu hết hạn

Trước khi xóa, xác định:

- Backend, cluster, index/table/partition và tenant liên quan.
- Mốc thời gian hết hạn và múi giờ dùng để tính.
- Dữ liệu đến trễ hoặc được nạp lại có nằm trong tập bị xóa không.
- Index đang nhận ghi hoặc đang được alias trỏ tới.
- Các bản sao, snapshot và bản lưu trữ cần thiết theo quy trình của hệ thống.

Nếu dùng index theo ngày, cần làm rõ retention tính theo ngày tạo index hay timestamp span. Nếu dùng TTL, cần xác nhận TTL thực tế trên dữ liệu mới và dữ liệu cũ. Không kết luận chính sách hoạt động chỉ từ cấu hình được khai báo; hãy kiểm tra metadata hoặc hành vi thực tế của backend.

### 4.2. Thực hiện theo từng bước

1. **Xem trước:** liệt kê các index, bảng hoặc partition dự kiến hết hạn; xác nhận phạm vi và mốc thời gian.
2. **Kiểm tra trạng thái:** bảo đảm backend khỏe, replication và tác vụ nền không ở trạng thái bất thường.
3. **Xác nhận policy:** kiểm tra policy đã gắn đúng và không ảnh hưởng index đang ghi.
4. **Thực thi:** để lifecycle hoặc TTL thực hiện theo cơ chế được hỗ trợ; nếu phải xóa thủ công, dùng quy trình có giới hạn rõ ràng và kiểm tra mục tiêu trước khi chạy.
5. **Theo dõi:** quan sát lỗi xóa, retry, tombstone, compaction, shard và dung lượng.
6. **Xác minh:** kiểm tra dữ liệu cũ không còn truy vấn được theo phạm vi cần xóa và dung lượng vật lý giảm theo độ trễ dự kiến.
7. **Ghi nhận:** lưu thời điểm, phạm vi, kết quả, ngoại lệ và người chịu trách nhiệm.

Với thay đổi có phạm vi lớn, nên thử trên môi trường staging hoặc một tập dữ liệu nhỏ trước. Nếu backend hỗ trợ snapshot hoặc backup, kiểm tra khả năng khôi phục theo chính sách trước khi xóa dữ liệu production.

### 4.3. Phân biệt xóa logic và thu hồi vật lý

Đây là điểm quan trọng khi đánh giá hiệu quả retention:

- **Xóa logic:** dữ liệu đã hết hạn hoặc không còn được trả về qua truy vấn.
- **Xóa cấu trúc:** index hoặc partition đã được loại bỏ khỏi metadata của backend.
- **Thu hồi vật lý:** block, segment hoặc file dữ liệu được giải phóng để dung lượng trống tăng lên.

Ba trạng thái có thể xảy ra ở các thời điểm khác nhau. Một query không tìm thấy trace chưa đủ chứng minh đĩa đã được giải phóng. Ngược lại, dung lượng chưa giảm ngay sau khi TTL hết hạn chưa chắc là lỗi nếu backend cần compaction hoặc garbage collection.

Không dùng dung lượng filesystem đơn lẻ để kết luận retention thất bại. Hãy kết hợp số liệu logic của backend, trạng thái tác vụ nền và dung lượng thực tế theo node hoặc volume.

## 5. Theo dõi tăng trưởng dung lượng

Mục tiêu của giám sát tăng trưởng là biết dữ liệu đang tăng với tốc độ nào, còn bao lâu trước khi chạm giới hạn và retention có giữ dung lượng trong phạm vi dự kiến hay không.

### 5.1. Các chỉ số cần thu thập

| Nhóm | Chỉ số | Cách sử dụng |
|---|---|---|
| Ingestion | Span nhận, span gửi thành công, lỗi gửi | Giải thích biến động dữ liệu đầu vào |
| Dữ liệu | Số bản ghi/span, kích thước index/table | Đo tốc độ tăng dữ liệu logic |
| Dung lượng | Bytes theo index, node, volume hoặc PVC | Theo dõi mức sử dụng vật lý |
| Retention | Tuổi dữ liệu cũ nhất, số index quá hạn, số bản ghi hết TTL | Xác nhận thời hạn lưu có được thực thi |
| Cleanup | Lifecycle action, TTL expiration, compaction backlog, lỗi xóa | Phát hiện dọn dữ liệu bị chậm |
| Backend | Disk I/O, CPU, heap, shard/partition, tombstone | Giải thích chi phí ghi và xóa |
| Query | Độ trễ và lỗi truy vấn trace cũ/mới | Xác nhận retention không làm suy giảm khả năng truy vấn |

Thu thập số liệu theo node và index/tenant nếu backend hỗ trợ. Tổng dung lượng toàn cluster có thể che giấu một node đầy đĩa hoặc một shard nóng. Với Kubernetes, theo dõi cả dung lượng filesystem trong container, dung lượng PersistentVolume/PVC và dung lượng còn lại trên node lưu trữ; ba mức này có thể có giới hạn khác nhau.

### 5.2. Tính tốc độ tăng và thời gian còn lại

Có thể ước lượng tốc độ tăng từ số liệu dung lượng thực tế:

\[
G = \frac{B_{t2} - B_{t1}}{t2 - t1}
\]

Trong đó \(B_{t1}\) và \(B_{t2}\) là dung lượng đo ở hai thời điểm, còn \(G\) là tốc độ tăng trung bình theo đơn vị thời gian. Chọn khoảng đo đủ dài để giảm ảnh hưởng của đợt tải ngắn, rollover hoặc compaction.

Nếu dung lượng có thể sử dụng là \(C\), dung lượng hiện tại là \(B\) và tốc độ tăng dương là \(G\), thời gian ước lượng đến ngưỡng là:

\[
T_{remaining} = \frac{C - B}{G}
\]

Ví dụ, một cluster có 4 TB dung lượng sử dụng được, hiện dùng 2,8 TB và tăng trung bình 60 GB/ngày. Thời gian đến giới hạn theo phép tính tuyến tính xấp xỉ:

\[
\frac{4.000 - 2.800}{60} = 20\ \text{ngày}
\]

Các con số trên chỉ minh họa. Trong thực tế, dung lượng có thể tăng theo đợt, replication, index overhead và compaction. Dùng dung lượng vật lý đo được để dự báo và tính cả ngưỡng vận hành an toàn; không đợi đến khi filesystem đạt 100% mới xử lý.

### 5.3. Kiểm tra retention bằng dữ liệu thực tế

Một retention policy đang hoạt động tốt thường thể hiện qua các dấu hiệu:

- Tuổi dữ liệu cũ nhất không vượt xa thời hạn lưu cộng độ trễ cleanup được chấp nhận.
- Số index hoặc partition quá hạn không tăng liên tục.
- Lifecycle action hoặc tác vụ TTL hoàn thành theo lịch.
- Dung lượng tăng ổn định quanh mức dự báo khi tải tương đối ổn định.
- Sau chu kỳ xóa, dung lượng giảm hoặc tốc độ tăng chậm lại theo đặc tính backend.
- Truy vấn trong khoảng thời gian còn retention vẫn trả về trace bình thường.

Không kỳ vọng đường biểu diễn dung lượng luôn giảm ngay sau mỗi lần xóa. Rollover có thể tạo thêm index trước khi index cũ bị xóa; compaction có thể tạm thời cần thêm dung lượng; dữ liệu mới vẫn tiếp tục được ghi trong lúc dọn dữ liệu cũ.

## 6. Cảnh báo và dashboard cho retention

Dashboard nên kết hợp dữ liệu ingest, dung lượng và tiến độ dọn dữ liệu. Chỉ theo dõi phần trăm đĩa còn trống sẽ không cho biết retention có hoạt động hay không.

Một dashboard vận hành có thể gồm:

| Khu vực | Biểu đồ hoặc thông tin |
|---|---|
| Ingestion | Span rate theo service/environment, số span gửi lỗi |
| Storage growth | Bytes theo node/index/PVC, tốc độ tăng theo ngày |
| Retention age | Tuổi dữ liệu cũ nhất, khoảng thời gian dữ liệu đang được giữ |
| Lifecycle | Index/partition đến hạn, action thành công/thất bại, retry |
| Cleanup | Compaction backlog, tombstone hoặc tác vụ xóa đang chờ |
| Capacity forecast | Thời gian dự kiến chạm ngưỡng, dung lượng dự phòng |
| Query verification | Truy vấn kiểm tra dữ liệu trong và ngoài cửa sổ retention |

Nên tạo cảnh báo cho các tình huống sau:

- Dung lượng theo node hoặc volume tiến gần ngưỡng an toàn.
- Tốc độ tăng dung lượng cao hơn baseline trong nhiều cửa sổ liên tiếp.
- Thời gian dự kiến hết dung lượng ngắn hơn thời gian cần để mở rộng hoặc xử lý sự cố.
- Tuổi dữ liệu cũ nhất vượt thời hạn retention cộng khoảng trễ được chấp nhận.
- Index/partition đã quá hạn nhưng lifecycle action không hoàn thành.
- Lỗi xóa, retry hoặc compaction backlog tăng kéo dài.
- PVC gần đầy hoặc node lưu trữ thiếu dung lượng.
- Truy vấn kiểm tra phát hiện dữ liệu đã hết hạn vẫn còn truy cập được, hoặc dữ liệu trong cửa sổ retention bị mất ngoài dự kiến.

Ngưỡng cảnh báo cần dựa trên baseline, SLO và thời gian phản ứng của đội vận hành. Có thể dùng hai cấp: cảnh báo sớm khi tốc độ tăng hoặc cleanup lag vượt baseline; cảnh báo nghiêm trọng khi dung lượng còn lại không đủ cho thời gian xử lý hoặc backend bắt đầu từ chối ghi.

## 7. Vận hành retention trên Kubernetes

Khi Jaeger v2 và backend chạy trên Kubernetes, dung lượng lưu trữ có thể bị giới hạn bởi PersistentVolume, StorageClass, filesystem của node hoặc quota của nền tảng lưu trữ. Việc mở rộng PVC và khả năng mở rộng filesystem phụ thuộc provisioner và cấu hình cluster.

Các điểm cần kiểm tra:

- Dung lượng yêu cầu và dung lượng thực tế của từng PVC gắn với backend.
- Tỷ lệ sử dụng volume và tốc độ tăng theo từng pod/node.
- StorageClass có hỗ trợ volume expansion không.
- Việc mở rộng PVC có cần thao tác bổ sung để filesystem nhận dung lượng mới không.
- Pod có mount đúng volume sau khi rollout hoặc reschedule không.
- StatefulSet, replica và phân bố shard có làm một volume tăng nhanh hơn các volume khác không.
- Cảnh báo node disk pressure và eviction có được theo dõi không.

Không xem việc tăng resources.requests hoặc resources.limits của container là mở rộng dung lượng đĩa. Muốn tăng dung lượng lưu trữ phải kiểm tra PersistentVolumeClaim, StorageClass và khả năng của storage provider. Cũng không xóa file trực tiếp bên trong volume backend để giải phóng dung lượng; thao tác đó có thể làm hỏng dữ liệu hoặc metadata. Hãy dùng cơ chế retention và quản trị dữ liệu được backend hỗ trợ.

Nếu backend chạy ngoài Kubernetes, vẫn cần theo dõi dung lượng thực tế của node, filesystem và hệ thống lưu trữ bên dưới. Jaeger Query và Collector có thể vẫn hoạt động trong khi volume của backend đã gần đầy.

## 8. Chẩn đoán khi retention không hoạt động

Khi dung lượng tăng vượt dự kiến hoặc trace cũ vẫn còn, kiểm tra theo thứ tự để phân biệt lỗi policy, lỗi tác vụ xóa và độ trễ thu hồi vật lý.

1. **Xác nhận chính sách đang có hiệu lực.** Đọc policy ở backend và xác nhận policy gắn đúng index, table, partition hoặc dữ liệu Jaeger.
2. **Kiểm tra mốc thời gian.** Xác định tuổi được tính từ timestamp span, thời điểm ghi hay thời điểm tạo index. Kiểm tra múi giờ và dữ liệu đến trễ.
3. **Kiểm tra dữ liệu mới và cũ.** Xác minh TTL hoặc lifecycle policy áp dụng cho dữ liệu mới; dữ liệu cũ có thể cần migration hoặc policy riêng.
4. **Kiểm tra trạng thái tác vụ.** Xem lifecycle action, lỗi delete, retry, tombstone, compaction và backlog.
5. **Kiểm tra phạm vi index/partition.** Xác nhận rollover, template, alias hoặc bảng không bỏ sót index mới.
6. **Kiểm tra dung lượng theo node.** Xác định node hoặc volume nào tăng; tránh chỉ nhìn tổng dung lượng cluster.
7. **Phân biệt xóa logic và thu hồi vật lý.** Kiểm tra dữ liệu có còn truy vấn được không, sau đó xem compaction hoặc cơ chế giải phóng file.
8. **Xác minh bằng trace kiểm thử.** Gửi trace mới, theo dõi thời điểm ghi và truy vấn; kiểm tra dữ liệu ngoài cửa sổ retention bằng truy vấn phù hợp với backend.

Một số mẫu triệu chứng:

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Dung lượng tăng đều dù retention đã cấu hình | Policy chưa gắn đúng, index mới không nhận policy hoặc dữ liệu đến sai phạm vi |
| Index quá hạn vẫn còn tồn tại | Lifecycle action lỗi, điều kiện delete chưa đạt hoặc scheduler không chạy |
| Trace hết hạn không truy vấn được nhưng đĩa chưa giảm | Compaction, merge hoặc garbage collection chưa hoàn tất |
| Một node đầy trước các node khác | Phân bố shard/partition lệch hoặc một volume nhận tải lớn |
| PVC tăng nhanh sau rollover | Nhiều index cùng tồn tại trong thời gian chuyển giai đoạn hoặc rollover quá thường xuyên |
| Dữ liệu cũ hơn retention vẫn xuất hiện | Mốc tuổi, timezone, index naming hoặc phạm vi query chưa được xác định đúng |
| Dữ liệu trong thời hạn retention bị thiếu | Policy xóa nhầm, sampling, ingest failure hoặc backend lỗi |

Nếu policy đang xóa sai dữ liệu, ưu tiên dừng hoặc sửa policy theo quy trình kiểm soát thay đổi. Trước khi chạy thao tác xóa thủ công hoặc mở rộng dung lượng, hãy xác nhận phạm vi ảnh hưởng và tình trạng backend. Sau khắc phục, xác minh lại cả dữ liệu logic, dung lượng vật lý và khả năng ghi/đọc trace.

## 9. Quy trình rà soát định kỳ

Một lịch vận hành rõ ràng giúp phát hiện sai lệch trước khi kho dữ liệu hết dung lượng:

- **Hằng ngày:** xem dung lượng theo node/PVC, tốc độ tăng, lỗi ghi, cảnh báo lifecycle và backlog cleanup.
- **Hằng tuần:** so sánh mức tăng thực tế với dự báo, kiểm tra tuổi dữ liệu cũ nhất và xác nhận các index/partition quá hạn đã được xử lý.
- **Sau mỗi lần thay đổi:** kiểm tra lại policy, template, TTL, rollover, sampling, số replica và dashboard.
- **Trước nâng cấp:** xác minh cấu hình storage, khả năng tương thích policy và cách backend xử lý dữ liệu cũ.
- **Định kỳ theo kế hoạch:** thử quy trình phục hồi, kiểm tra truy vấn trace trong cửa sổ retention và diễn tập tình huống backend gần hết dung lượng.

Nên lưu lại baseline gồm span rate, dung lượng vật lý, tốc độ tăng, thời gian retention, cleanup lag và thời gian truy vấn. Khi lưu lượng hoặc kiến trúc thay đổi, cập nhật dự báo và kiểm tra lại thời gian lưu phù hợp.

## 10. Tiêu chí hoàn thành vận hành

Chính sách retention và dọn dữ liệu có thể được xem là vận hành ổn định khi:

- Thời gian lưu được định nghĩa rõ theo môi trường và phạm vi dữ liệu.
- Backend thực thi policy cho cả dữ liệu hiện tại lẫn dữ liệu mới sau rollover hoặc thay đổi schema.
- Dữ liệu hết hạn không còn xuất hiện trong truy vấn theo thời gian cho phép.
- Tác vụ xóa, TTL, compaction hoặc lifecycle không tồn đọng kéo dài.
- Dung lượng vật lý và tốc độ tăng nằm trong giới hạn dự báo.
- Cảnh báo được kích hoạt đủ sớm để mở rộng hoặc xử lý trước khi backend hết dung lượng.
- Trace trong cửa sổ retention vẫn được ghi và truy vấn bình thường.
- Có người chịu trách nhiệm, quy trình thay đổi và bằng chứng xác minh sau mỗi lần điều chỉnh.

Retention là một phần của vòng đời dữ liệu truy vết. Với Jaeger v2, cần nối chính sách ở backend với lưu lượng OTLP, cấu hình sampling, tốc độ tăng dung lượng và hành vi truy vấn. Khi đo được cả thời điểm dữ liệu hết hạn lẫn thời điểm dung lượng vật lý được thu hồi, đội vận hành có thể dự báo capacity, giữ trace đủ lâu để điều tra và tránh để kho lưu trữ cạn tài nguyên.
