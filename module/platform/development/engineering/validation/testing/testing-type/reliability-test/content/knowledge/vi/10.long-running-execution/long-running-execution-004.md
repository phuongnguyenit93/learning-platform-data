# Theo dõi tăng trưởng hàng đợi, cache, log và dữ liệu tạm

Trong một bài kiểm thử chạy dài hạn, hệ thống có thể vẫn xử lý request thành công nhưng dần tiêu thụ hết bộ nhớ, dung lượng đĩa hoặc năng lực xử lý nền. Hàng đợi tăng chậm, cache giữ ngày càng nhiều khóa, log sinh nhanh hơn tốc độ lưu trữ, hoặc file tạm không được dọn có thể chưa gây lỗi trong vài phút đầu. Sau nhiều giờ hoặc nhiều ngày, các dấu hiệu này có thể dẫn đến queue age vượt SLA, eviction tăng, disk full, tiến trình bị OOM hoặc thao tác nghiệp vụ không thể hoàn tất.

Vì vậy, kiểm thử độ tin cậy dài hạn cần theo dõi xu hướng tăng trưởng chứ không chỉ chụp một vài giá trị tức thời. Với hàng đợi, cần biết công việc đến nhanh hơn hay chậm hơn tốc độ xử lý. Với cache, cần biết bộ nhớ và số khóa có ổn định theo working set hay tiếp tục tăng. Với log, cần so sánh tốc độ phát sinh, tốc độ ingest, retention và dung lượng thực. Với dữ liệu tạm, cần xác minh vòng đời, TTL, cleanup và khả năng thu hồi sau khi tiến trình dừng bất thường.

Bài học này hướng dẫn cách đặt baseline, đo tốc độ tăng, dự báo thời điểm chạm giới hạn, thiết kế kịch bản soak test và xác minh cơ chế dọn dẹp. Mục tiêu là phát hiện sớm tăng trưởng không kiểm soát, phân biệt tải hợp lệ với rò rỉ tài nguyên và chứng minh hệ thống vẫn duy trì được chất lượng trong thời gian dài.

## 1. Phân biệt mức sử dụng hiện tại và xu hướng tăng trưởng

Một metric tại một thời điểm cho biết hệ thống đang dùng bao nhiêu tài nguyên. Chuỗi metric theo thời gian cho biết tài nguyên tăng, giảm hay ổn định. Hai thông tin này cần được đọc cùng nhau.

Ví dụ:

- Queue depth hiện tại là 2.000 message có thể chấp nhận được nếu consumer đang xả backlog và oldest message age vẫn thấp.
- Cache đang dùng 70% memory có thể bình thường nếu working set ổn định và eviction nằm trong dự kiến.
- Disk dùng 60% có thể đáng lo nếu log và file tạm tăng đều 5 GB mỗi giờ.
- Số file tạm hiện tại thấp không chứng minh cleanup hoạt động nếu mỗi lần chạy mới tạo file và không có lần nào xóa file cũ.

Khi theo dõi tăng trưởng, cần trả lời:

1. Giá trị hiện tại là bao nhiêu và thay đổi bao nhiêu trong một khoảng thời gian?
2. Tốc độ tăng có ổn định, theo chu kỳ hay tăng nhanh dần?
3. Tăng trưởng là hành vi dự kiến hay dấu hiệu tích tụ bất thường?
4. Cơ chế retention, TTL, eviction hoặc cleanup có đang hoạt động?
5. Nếu xu hướng tiếp tục, khi nào tài nguyên chạm ngưỡng vận hành?
6. Chất lượng người dùng và SLI/SLO thay đổi như thế nào trong cùng khoảng thời gian?

Không kết luận có memory leak chỉ vì memory tăng trong warm-up hoặc cache đang nạp working set. Cần quan sát sau khi tải ổn định, sau chu kỳ cleanup và sau khi workload giảm. Nếu mức sử dụng không trở về vùng ổn định hoặc tiếp tục tăng qua nhiều chu kỳ tương đương, cần điều tra sâu hơn.

## 2. Xây dựng cách đo tăng trưởng

Trước khi chạy soak test, hãy chọn metric, đơn vị, khoảng lấy mẫu và nguồn dữ liệu. Mỗi metric cần có phạm vi rõ: process, container, node, queue, cache instance, filesystem hay toàn cụm.

### 2.1. Đo tốc độ tăng

Với một đại lượng dạng gauge như số byte đang dùng hoặc số message đang chờ, tốc độ thay đổi trung bình trong một khoảng có thể tính:

\[
\text{Growth rate} =
\frac{\text{Giá trị cuối} - \text{Giá trị đầu}}
{\text{Thời gian đã trôi qua}}
\]

Ví dụ, thư mục log tăng từ 12 GB lên 18 GB trong 3 giờ:

\[
\frac{18-12}{3}=2\text{ GB/giờ}
\]

Nếu còn 20 GB dung lượng khả dụng và tốc độ tăng thực sự ổn định ở 2 GB/giờ, thời gian lý thuyết đến khi hết phần dung lượng đó là 10 giờ. Đây chỉ là phép ngoại suy ngắn hạn; log có thể tăng theo traffic, retention hoặc chu kỳ batch. Cần dùng nhiều cửa sổ và kịch bản tải để hiểu độ biến động.

### 2.2. Đo tốc độ ròng

Với queue hoặc kho dữ liệu có cả luồng thêm và luồng loại bỏ, cần phân biệt tốc độ đến và tốc độ hoàn tất:

\[
\text{Net growth} =
\text{Ingress rate} - \text{Completion rate}
\]

Nếu 150 message/giây đi vào và consumer hoàn tất 140 message/giây, backlog tăng ròng khoảng 10 message/giây. Nếu completion rate cao hơn ingress rate, backlog có thể giảm. Khi đo dữ liệu tạm hoặc log, tương tự cần so sánh tốc độ tạo với tốc độ xóa, rotate, nén hoặc hết hạn.

### 2.3. Dự báo thời điểm chạm ngưỡng

Với tăng trưởng gần tuyến tính trong khoảng đo:

\[
\text{Time to threshold} =
\frac{\text{Capacity limit} - \text{Current usage}}
{\text{Growth rate}}
\]

Chỉ sử dụng phép tính này khi growth rate dương và khoảng đo đại diện. Nếu tốc độ tăng thay đổi theo giờ cao điểm, batch hoặc retry storm, hãy dự báo theo các kịch bản thay vì một con số duy nhất.

### 2.4. Chọn độ phân giải và cửa sổ

Lấy mẫu quá thưa có thể bỏ lỡ spike ngắn; lấy mẫu quá dày có thể tạo lượng telemetry lớn và làm hệ thống quan sát tốn tài nguyên. Chọn khoảng lấy mẫu theo tốc độ thay đổi và mục tiêu phát hiện. Với queue age hoặc disk growth, có thể cần dữ liệu theo phút; với tổng dung lượng log theo ngày, báo cáo theo giờ và ngày có thể hữu ích.

Giữ cùng đơn vị khi so sánh, ví dụ bytes với bytes, message với message và seconds với seconds. Ghi rõ timestamp, timezone, reset counter và thay đổi topology. Counter có thể reset khi tiến trình restart; không diễn giải một lần reset thành tăng trưởng âm thực tế.

## 3. Theo dõi hàng đợi

Queue tích tụ khi producer gửi công việc nhanh hơn consumer hoàn tất, hoặc khi một phần message liên tục thất bại. Một queue có thể tăng dù consumer vẫn chạy và không có cảnh báo process.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Queue depth | Số message đang chờ | Công việc đang tích tụ bao nhiêu? |
| Oldest message age | Tuổi message cũ nhất chưa hoàn tất | Công việc có bị trễ so với SLA không? |
| Ingress rate | Message đi vào mỗi giây | Tải mới tăng hay giảm? |
| Completion rate | Message được xử lý và commit mỗi giây | Consumer có theo kịp không? |
| Consumer lag | Khoảng cách giữa vị trí ghi và vị trí đã xử lý | Consumer đang chậm bao nhiêu? |
| In-flight count | Message đã nhận nhưng chưa ack/commit | Có công việc bị treo trong xử lý không? |
| Retry rate | Số lần giao hoặc xử lý lại | Dependency hoặc payload có lỗi lặp không? |
| Dead-letter count | Message chuyển sang vùng lỗi | Có công việc bị bỏ khỏi luồng bình thường không? |
| Drain rate | Tốc độ backlog giảm ròng | Hệ thống có xả được tồn đọng sau sự cố không? |

### 3.1. Đọc queue depth cùng oldest age

Queue depth cao chưa chắc là lỗi nếu consumer xử lý đều và message vẫn trong thời hạn. Queue depth thấp cũng chưa chắc khỏe nếu một message quan trọng bị kẹt nhiều giờ. Oldest message age phản ánh thời gian chờ của công việc gần với hợp đồng nghiệp vụ hơn.

Với queue phân vùng, theo dõi lag và oldest age theo partition hoặc key group. Tổng lag toàn hệ thống có thể che một partition bị nghẽn do hot key hoặc message lỗi.

### 3.2. Phân biệt tăng trưởng bình thường và bất thường

Backlog có thể tăng ngắn hạn khi producer tạo burst, trong khi consumer có đủ năng lực xả sau đó. Đây là hành vi có thể chấp nhận nếu queue có giới hạn, message không quá hạn và thời gian drain nằm trong mục tiêu.

Tăng trưởng đáng lo khi:

- Ingress rate liên tục cao hơn completion rate.
- Oldest message age tăng qua nhiều cửa sổ.
- Retry tăng khiến cùng một message chiếm năng lực consumer nhiều lần.
- Một partition tăng nhanh hơn các partition còn lại.
- Dead-letter tăng nhưng không có quy trình xử lý.
- Backlog không giảm sau khi tải mới đã trở về mức nền.

### 3.3. Ước tính thời gian xả backlog

Nếu backlog là 36.000 message, producer tiếp tục gửi 80 message/giây và consumer hoàn tất 200 message/giây, tốc độ giảm ròng là 120 message/giây. Thời gian lý thuyết để xả:

\[
\frac{36.000}{200-80}=300\text{ giây}
\]

Nếu completion rate nhỏ hơn hoặc bằng ingress rate, backlog không thể giảm trong điều kiện hiện tại. Kiểm thử recovery cần đo tốc độ thực tế, tuổi message cũ nhất, retry và số message trong dead-letter thay vì chỉ dựa vào công thức.

## 4. Theo dõi cache

Cache thường được thiết kế để giữ working set trong giới hạn bộ nhớ. Mức sử dụng có thể tăng trong giai đoạn warm-up rồi ổn định. Nếu số key, memory hoặc metadata tiếp tục tăng dù workload và working set không đổi, có thể có key không hết hạn, invalidation lỗi hoặc cardinality tăng ngoài dự kiến.

Các chỉ số hữu ích:

- Memory used và memory limit.
- Số key hiện có và tốc độ tăng/giảm key.
- Cache hit ratio và miss rate.
- Eviction rate và expiration rate.
- TTL còn lại hoặc phân bố tuổi key nếu nền tảng hỗ trợ.
- Số kết nối, client và lệnh mỗi giây.
- Memory fragmentation hoặc overhead theo engine.
- Kích thước value và phân bố kích thước key/value.
- Tốc độ invalidation, refresh và lỗi làm mới.

### 4.1. Warm-up và trạng thái ổn định

Sau khi cache mới khởi động, memory và số key có thể tăng khi ứng dụng nạp working set. Không nên đánh giá xu hướng dài hạn chỉ từ giai đoạn này. Ghi riêng warm-up, giai đoạn đo ổn định và giai đoạn workload giảm.

Nếu workload không đổi nhưng memory tiếp tục tăng sau warm-up, hãy kiểm tra:

- Key có TTL hay không.
- TTL có được đặt đúng cho mọi đường ghi không.
- Key có chứa ID hoặc timestamp làm số lượng khóa tăng không giới hạn không.
- Invalidation có thất bại hoặc chỉ chạy trên một instance không.
- Value có lớn dần hoặc lưu thêm metadata không.
- Client có tạo connection hoặc subscription không được đóng không.

### 4.2. Hit ratio không đủ để đánh giá cache

Hit ratio cao có thể đi cùng dữ liệu stale hoặc memory gần chạm giới hạn. Eviction cao có thể cho thấy working set lớn hơn capacity, TTL quá ngắn hoặc key churn mạnh. Cần đọc hit ratio cùng freshness, eviction, memory và latency nguồn chính.

Ví dụ, cache hit ratio giảm từ 95% xuống 60%, database QPS tăng và p95 đọc tăng. Có thể cache đang eviction quá nhiều hoặc invalidation làm mất các key nóng. Nếu hit ratio vẫn 95% nhưng version dữ liệu cũ vượt stale limit, vấn đề nằm ở tính đúng đắn và invalidation.

### 4.3. Hot key và cardinality

Một số key có thể nhận lượng truy cập rất lớn, trong khi một số khác chỉ được đọc một lần. Hot key gây contention hoặc tải tập trung; cardinality quá cao có thể làm cache giữ nhiều key ít được tái sử dụng.

Trong soak test, theo dõi số key theo namespace hoặc loại dữ liệu, kích thước value, TTL và tốc độ tạo key. Không đưa từng key hoặc user ID vào label metric nếu làm cardinality telemetry tăng mạnh; dùng log hoặc mẫu trace có kiểm soát để điều tra key cụ thể.

## 5. Theo dõi log và dung lượng lưu trữ

Log là bằng chứng quan trọng khi điều tra sự cố, nhưng bản thân log cũng tiêu thụ tài nguyên. Một retry storm hoặc exception lặp có thể tạo log nhanh hơn tốc độ ingest và lưu trữ. Nếu không có rotation, retention và giới hạn dung lượng, log có thể làm đầy filesystem của ứng dụng hoặc node.

Theo dõi:

- Log bytes được tạo mỗi giây/phút/giờ.
- Log bytes được ingest và index.
- Kích thước file log đang mở và tổng dung lượng thư mục.
- Số file, tốc độ tạo file và file cũ chưa rotate.
- Tỷ lệ nén và dung lượng sau nén.
- Retention thực tế và số ngày dữ liệu còn giữ.
- Dropped logs, ingest errors và queue nội bộ của log collector.
- Disk free, inode usage và dung lượng theo mount point.

### 5.1. Ước tính dung lượng log

Dung lượng log thô trong một khoảng có thể ước tính:

\[
\text{Log volume} =
\text{Events per second}
\times \text{Average bytes per event}
\times \text{Seconds}
\]

Ví dụ, 500 event/giây, trung bình 800 byte/event, trong một ngày:

\[
500 \times 800 \times 86.400
=34.560.000.000\text{ bytes}
\]

Tức khoảng 34,56 GB thập phân log thô mỗi ngày trước khi tính nén, index, replica và metadata. Dung lượng thực tế của nền tảng lưu trữ có thể lớn hơn đáng kể.

Khi ước tính retention, cần tính cả tốc độ ingest, hệ số nén, bản sao lưu, index overhead và khoảng thời gian giữ dữ liệu. Không giả định log đã được nén thì chi phí lưu trữ giảm theo cùng một tỷ lệ ở mọi loại log.

### 5.2. Rotation và retention

Rotation chia log thành các file hoặc segment theo kích thước hay thời gian. Retention xác định thời gian hoặc số lượng dữ liệu được giữ trước khi xóa. Cần kiểm tra:

- Rotation có diễn ra đúng ngưỡng không?
- Process có tiếp tục ghi vào file cũ sau rotation không?
- File nén có được tạo và file nguồn có được xóa đúng lúc không?
- Retention có xóa đúng nhóm dữ liệu và đúng thời hạn không?
- Log collector có giữ bản sao cục bộ ngoài ý muốn không?
- Có giới hạn dung lượng khi ingest hoặc index bị gián đoạn không?

Retention quá ngắn có thể làm mất bằng chứng cần thiết cho điều tra; retention quá dài có thể làm tăng chi phí và rủi ro cạn dung lượng. Cần chọn theo yêu cầu vận hành, kiểm toán và chính sách dữ liệu.

### 5.3. Log storm và chất lượng log

Một lỗi lặp có thể tạo một log error cho mỗi request hoặc mỗi retry. Trong tải cao, log storm vừa làm tăng dung lượng vừa tiêu thụ CPU, network và năng lực collector. Có thể cần rate limit hoặc sampling cho log lặp, nhưng không được làm mất các sự kiện cần thiết để đối soát hoặc cảnh báo.

Theo dõi dropped log và collector lag. Nếu log không được ingest, dashboard có thể trông yên tĩnh dù service đang lỗi. Cần metric độc lập về sức khỏe pipeline logging.

## 6. Theo dõi dữ liệu tạm và tài nguyên có vòng đời ngắn

Dữ liệu tạm có thể xuất hiện ở nhiều nơi:

- File trong thư mục **/tmp** hoặc thư mục scratch.
- File export, import và báo cáo trung gian.
- Upload multipart chưa hoàn tất.
- Temporary table, staging table và bảng batch.
- Session, token cache và lock tạm.
- Checkpoint, snapshot trung gian và file replay.
- Artifact của test runner hoặc CI.
- Buffer ghi, spool file và dữ liệu chờ retry.
- Object storage có prefix tạm hoặc multipart upload còn dở.

Một file tạm có thể được tạo đúng cách nhưng không được xóa khi worker crash. Một job có thể hoàn tất nhưng không xóa staging table. Một lần upload bị hủy có thể để lại multipart parts. Những phần tử này có thể tích tụ qua nhiều lần chạy.

### 6.1. Xác định owner và TTL

Mỗi loại dữ liệu tạm nên có:

- Chủ sở hữu hoặc thành phần tạo ra.
- Mục đích sử dụng và trạng thái vòng đời.
- Thời điểm tạo và thời điểm hết hạn.
- Điều kiện được xóa an toàn.
- Cơ chế cleanup khi hoàn tất bình thường.
- Cơ chế thu hồi khi tiến trình bị dừng hoặc crash.
- Metric để theo dõi số lượng và dung lượng còn tồn.

Không xóa dữ liệu chỉ dựa trên tuổi nếu nó có thể thuộc một workflow đang chạy. Có thể dùng trạng thái job, lease, owner ID hoặc marker hoàn tất để xác định dữ liệu nào đã mồ côi.

### 6.2. Cleanup bình thường và cleanup sau crash

Cleanup trong nhánh thành công không chứng minh hệ thống xử lý được crash. Cần thử dừng worker tại các thời điểm khác nhau: trước khi tạo file, sau khi tạo file, giữa lúc ghi, sau khi hoàn tất side effect nhưng trước khi đánh dấu hoàn tất và trong lúc xóa.

Sau restart, kiểm tra:

- File hoặc record mồ côi có được phát hiện không?
- Cleanup có xóa nhầm dữ liệu của job đang hoạt động không?
- Lease hoặc lock có hết hạn và được thu hồi không?
- Multipart upload có được abort theo chính sách không?
- Job có thể tiếp tục hoặc chạy lại an toàn không?

### 6.3. Dữ liệu tạm trong database

Temporary table và staging table có thể tăng theo batch hoặc lần import. Theo dõi số bảng, số bản ghi, dung lượng, tuổi bản ghi và trạng thái job. Cần kiểm tra cả transaction rollback và cleanup sau lỗi.

Nếu staging table được dùng chung, phải có partition hoặc run ID để một job không xóa dữ liệu của job khác. Với bảng tạm theo session, cần xác minh connection pool không giữ session hoặc transaction lâu hơn dự kiến.

## 7. Theo dõi filesystem, inode và memory

Tăng trưởng của queue, cache, log và dữ liệu tạm cuối cùng có thể biểu hiện ở tài nguyên nền tảng. Theo dõi theo từng filesystem hoặc container mount:

- Tổng dung lượng, dung lượng đã dùng và dung lượng còn trống.
- Tốc độ tăng dung lượng theo thời gian.
- Inode đã dùng và còn lại.
- Số file và tốc độ tạo file.
- I/O throughput, IOPS và I/O wait.
- Dung lượng ephemeral storage của container.
- Memory working set, heap, RSS và memory limit.
- OOM kill, restart count và thời gian GC pause.

Filesystem có thể hết inode dù còn dung lượng byte nếu tạo quá nhiều file nhỏ. Container có thể bị eviction khi ephemeral storage vượt limit dù host còn dung lượng. Vì vậy, không chỉ theo dõi disk usage ở cấp host.

Memory cache và memory process cũng cần tách biệt. Cache tăng có thể là hành vi dự kiến; heap tăng sau mỗi chu kỳ xử lý có thể là dấu hiệu giữ object hoặc buffer. Đọc cả memory của process, cache engine, container limit và host.

## 8. Liên kết các nguồn tăng trưởng

Các loại tăng trưởng thường liên quan nhau. Một dependency chậm có thể làm consumer xử lý chậm; queue backlog tăng; retry tạo thêm log; dữ liệu pending và file spool tăng; cache giữ thêm trạng thái tạm. Nếu chỉ nhìn từng dashboard riêng, nhóm có thể bỏ lỡ chuỗi nguyên nhân.

Ví dụ:

~~~mermaid
flowchart TD
    A[Dependency chậm] --> B[Consumer completion giảm]
    B --> C[Queue backlog và oldest age tăng]
    C --> D[Retry và log volume tăng]
    C --> E[Pending state và file tạm tăng]
    D --> F[Disk và collector pressure]
    E --> F
    F --> G[Latency và error rate tăng]
    G --> H[Phục hồi chậm hơn]
~~~

Khi thấy nhiều metric cùng tăng, hãy dựng timeline và đối chiếu:

1. Metric nào bắt đầu thay đổi đầu tiên?
2. Ingress có tăng hay completion giảm?
3. Retry hoặc log volume có tăng sau lỗi ban đầu không?
4. Cache hoặc dữ liệu tạm tăng vì tải mới, backlog hay cleanup thất bại?
5. Tài nguyên nào chạm ngưỡng trước?
6. SLI đầu cuối bắt đầu suy giảm ở thời điểm nào?
7. Sau khi fault được gỡ, các chỉ số có trở lại vùng ổn định không?

Correlation không tự chứng minh quan hệ nhân quả. Dùng trace, log, event ID và thao tác thử có thời điểm xác định để kiểm tra giả thuyết.

## 9. Thiết lập baseline cho bài kiểm thử chạy dài hạn

Trước khi chạy soak test, cần biết mức tăng trưởng bình thường của từng thành phần. Một baseline hữu ích nên bao gồm:

- Phiên bản ứng dụng và dependency.
- Topology, số instance, giới hạn CPU/memory/disk.
- Operation mix, arrival rate và data mix.
- Queue ingress/completion, depth và oldest age.
- Cache memory, key count, hit/miss, eviction và expiration.
- Log generation/ingest rate, dung lượng và retention.
- Dung lượng file tạm, staging data và số job đang hoạt động.
- SLI/SLO, latency và error rate đầu cuối.

### 9.1. Các giai đoạn đo

Một lần chạy dài hạn có thể chia thành:

1. **Warm-up:** khởi tạo cache, connection pool và working set.
2. **Baseline ổn định:** workload cố định, ghi các mức tăng trưởng bình thường.
3. **Chu kỳ vận hành:** chạy job định kỳ, cleanup, rotate log và batch.
4. **Fault hoặc tải biến động:** tạo tình huống có kiểm soát nếu mục tiêu yêu cầu.
5. **Recovery:** khôi phục dependency và xử lý backlog.
6. **Post-run:** giảm tải, chờ cleanup, đối soát và xác nhận mức sử dụng ổn định.

Đừng tính warm-up vào xu hướng leak nếu đó là giai đoạn nạp working set dự kiến. Ngược lại, không loại bỏ chu kỳ cleanup khỏi phép đo vì cleanup là một phần hành vi cần xác minh.

### 9.2. Chọn thời lượng

Thời lượng cần đủ để bao phủ các chu kỳ liên quan: TTL cache, rotation log, retention job, batch, backup, compaction hoặc cleanup định kỳ. Một bài test 20 phút không thể xác minh job chạy mỗi 6 giờ.

Nếu không thể chạy đủ chu kỳ, cần mô phỏng thời gian hoặc gọi job theo cách kiểm soát và ghi rõ giới hạn. Không kết luận cleanup dài hạn hoạt động chỉ từ một lần chạy thủ công.

## 10. Thiết kế kịch bản kiểm thử tăng trưởng

Mỗi kịch bản cần có giả thuyết, tải, dữ liệu, metric, ngưỡng dừng và tiêu chí kết thúc.

| Kịch bản | Cách thực hiện | Điều cần xác minh |
|---|---|---|
| Consumer chậm | Giảm concurrency hoặc tốc độ xử lý trong khi producer giữ tải | Net backlog, oldest age và drain time |
| Consumer dừng | Tạm dừng worker trong khoảng giới hạn rồi khởi động lại | Queue durability, retry và khả năng xả |
| Cache churn | Tạo nhiều key và cập nhật key nóng theo profile | Memory, key count, TTL, eviction và freshness |
| Cache invalidation lỗi | Trì hoãn hoặc bỏ một số sự kiện invalidation trong môi trường thử | Stale duration và khả năng hội tụ |
| Log storm | Tạo lỗi lặp có kiểm soát | Log bytes, collector lag, disk và dropped logs |
| Cleanup bị lỗi | Tạm ngừng job cleanup hoặc làm worker dừng giữa vòng đời file | Số dữ liệu mồ côi và khả năng thu hồi sau restart |
| Temporary storage pressure | Tạo file hoặc staging data theo giới hạn đã định | Disk/inode growth, cảnh báo và hành vi từ chối an toàn |
| Recovery burst | Khôi phục consumer trong khi traffic mới vẫn đến | Drain rate, oldest age và thời gian hội tụ |

Chỉ tạo fault trên tài nguyên thử nghiệm đã được cô lập. Xác định giới hạn dừng trước khi chạy, đặc biệt với disk, memory và queue có thể tăng nhanh. Nếu dung lượng còn lại xuống dưới ngưỡng an toàn, dừng tạo tải và bắt đầu thu hồi theo quy trình.

## 11. Cảnh báo theo xu hướng và dự báo

Cảnh báo chỉ dựa trên ngưỡng tuyệt đối có thể phát hiện quá muộn. Ví dụ, disk alert ở 95% chỉ kích hoạt khi phần lớn dung lượng đã bị dùng. Với tăng trưởng dài hạn, nên kết hợp:

- Ngưỡng hiện tại, như disk usage hoặc cache memory.
- Tốc độ tăng trong các cửa sổ khác nhau.
- Thời gian dự báo đến ngưỡng.
- Tuổi queue hoặc thời hạn công việc.
- SLI/SLO và tác động người dùng.

Ví dụ, có thể cảnh báo khi thời gian dự báo đến disk watermark thấp hơn thời gian cần để xử lý hoặc mở rộng dung lượng. Cũng có thể cảnh báo khi oldest message age vượt thời hạn nghiệp vụ, ngay cả khi queue depth còn nhỏ.

Một số nguyên tắc:

- Dùng nhiều cửa sổ để tránh báo động do spike ngắn.
- Phân biệt ngưỡng cảnh báo sớm và ngưỡng cần hành động ngay.
- Theo dõi metric của chính pipeline logging và monitoring.
- Gắn cảnh báo với owner và hướng dẫn điều tra.
- Không dùng một ngưỡng phần trăm chung cho mọi tài nguyên.

Với cache, ngưỡng memory cần tính đến eviction policy và headroom. Với queue, ngưỡng depth cần tính đến throughput và SLA. Với log, ngưỡng disk cần tính đến tốc độ tăng, retention và dung lượng dành cho dữ liệu khác.

## 12. Đánh giá khả năng phục hồi sau khi tăng trưởng bất thường

Khi workload giảm hoặc fault được gỡ, các chỉ số cần quay về trạng thái ổn định. Phục hồi không chỉ là error rate giảm:

- Queue backlog phải giảm và oldest age trở lại giới hạn.
- Cache phải ổn định về memory/key count, dữ liệu mới hội tụ và eviction không tăng bất thường.
- Log collector phải ingest hết phần tồn đọng theo chính sách, không mất log quan trọng.
- File tạm và staging data hết hạn phải được thu hồi.
- Disk và inode phải còn headroom đủ cho workload tiếp theo.
- SLI/SLO và latency đầu cuối phải trở lại vùng mục tiêu.

Một số tài nguyên không nhất thiết trở về đúng mức trước test. Ví dụ, cache có thể giữ working set nóng sau warm-up; log được giữ theo retention; database có thể giữ dung lượng đã cấp phát. Tiêu chí cần tập trung vào mức sử dụng ổn định, giới hạn và khả năng tiếp tục xử lý, không yêu cầu mọi con số giảm về zero.

### 12.1. Kiểm tra cleanup có thể chạy lặp

Cleanup nên idempotent hoặc có cơ chế chống chạy trùng. Chạy lại cleanup không được xóa nhầm dữ liệu đang hoạt động, tạo lỗi mới hoặc làm tăng dung lượng. Kiểm thử cả trường hợp job cleanup bị gián đoạn và chạy tiếp.

### 12.2. Đối soát sau cleanup

Sau khi cleanup, kiểm tra manifest job, file tạm, staging record, multipart upload và object có prefix tạm. Xác nhận các bản ghi nghiệp vụ chuẩn vẫn còn và không có công việc hợp lệ bị xóa. Ghi số lượng trước/sau, dung lượng thu hồi và thời gian cleanup.

## 13. Ví dụ xuyên suốt: worker xử lý đơn hàng trong soak test

Giả sử một hệ thống nhận đơn qua API, ghi sự kiện vào outbox, gửi vào broker và để worker xử lý thông báo cùng projection. Cache giữ trạng thái đơn để API tra cứu; ứng dụng và worker ghi log vào collector.

### 13.1. Baseline

- Producer tạo 100 event/giây.
- Consumer hoàn tất trung bình 110 event/giây.
- Queue depth và oldest age không có xu hướng tăng.
- Cache memory tăng trong warm-up rồi ổn định theo working set.
- Log volume tỷ lệ với request rate và nằm trong retention.
- File tạm được tạo trong export job và xóa sau khi hoàn tất.

Các con số chỉ minh họa. Baseline thực tế phải lấy từ profile và môi trường đã chọn.

### 13.2. Tạo tình huống consumer chậm

Giảm tốc độ consumer xuống 80 event/giây trong khi producer giữ 100 event/giây. Backlog tăng ròng 20 event/giây. Theo dõi queue depth, oldest age, retry, log volume và dữ liệu pending.

Nếu retry tăng mạnh, log có thể tăng nhanh hơn baseline. Nếu worker ghi file trung gian cho từng event, số file tạm cũng có thể tăng. Cần xác định tăng trưởng nào là hệ quả dự kiến của fault và cơ chế nào phải giới hạn nó.

### 13.3. Phục hồi

Khôi phục consumer lên 140 event/giây trong khi producer tiếp tục 100 event/giây. Backlog giảm ròng 40 event/giây. Đo thời gian drain, oldest age, số dead-letter và số event đã commit.

Sau khi queue ổn định, xác minh cache hội tụ theo version, log collector không còn lag bất thường và file tạm từ worker cũ được cleanup. Đối soát số đơn hàng, event ID và side effect để bảo đảm không mất hoặc xử lý trùng.

### 13.4. Tiêu chí đạt minh họa

- Queue không tăng vô hạn và drain trong thời hạn đã đặt.
- Oldest message age không vượt giới hạn nghiệp vụ sau phục hồi.
- Cache memory và key count ổn định theo working set; freshness đạt yêu cầu.
- Log volume, rotation và retention giữ disk dưới watermark.
- File tạm và staging data được cleanup sau success và crash.
- Không có event hoặc side effect bị mất/trùng ngoài hợp đồng.
- SLI đầu cuối trở lại vùng mục tiêu và telemetry vẫn đầy đủ.

## 14. Bằng chứng cần lưu

Một báo cáo tăng trưởng nên có:

- Experiment ID, phiên bản ứng dụng, dependency và cấu hình.
- Operation mix, arrival rate, data mix và thời lượng từng giai đoạn.
- Chuỗi thời gian queue depth, oldest age, ingress, completion, retry và dead-letter.
- Cache memory, key count, hit/miss, eviction, expiration và freshness.
- Log bytes generated/ingested, file count, rotation, retention và dropped logs.
- Dữ liệu tạm theo loại, tuổi, owner, số lượng và dung lượng.
- Disk free, inode, I/O, ephemeral storage, memory và OOM/restart event.
- SLI/SLO, latency, error rate và timeline fault/recovery.
- Kết quả cleanup, dung lượng thu hồi và đối soát dữ liệu.
- Truy vấn dashboard, log, trace và phương pháp tính growth rate.

Nên lưu dữ liệu thô hoặc truy vấn có thể tái hiện biểu đồ. Ảnh dashboard đơn lẻ không đủ để xác minh tốc độ tăng, cửa sổ lấy mẫu và phép ngoại suy.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ chụp usage tại cuối test | Bỏ qua xu hướng và spike | Lưu chuỗi thời gian xuyên suốt |
| Chỉ theo dõi queue depth | Bỏ sót message cũ bị kẹt | Theo dõi oldest age, lag và completion |
| Coi cache tăng trong warm-up là leak | Kết luận sai về working set | Tách warm-up và giai đoạn ổn định |
| Chỉ theo dõi cache hit ratio | Bỏ sót stale data và memory pressure | Theo dõi freshness, memory, eviction và key count |
| Không kiểm tra log rotation | Log làm đầy disk sau nhiều giờ | Theo dõi file size, retention và disk headroom |
| Cleanup chỉ chạy khi thành công | File mồ côi sau crash tích tụ | Thử cleanup sau restart và lỗi giữa chừng |
| Chỉ xem disk bytes | Hết inode dù còn dung lượng | Theo dõi cả inode và số file |
| Ngoại suy từ một cửa sổ ngắn | Dự báo hết dung lượng sai | Dùng nhiều cửa sổ và profile tải |
| Bỏ qua pipeline telemetry | Không thấy lỗi vì log/metric bị mất | Theo dõi sức khỏe collector và missing data |
| Kết thúc test ngay khi fault được gỡ | Bỏ qua drain và cleanup | Chờ recovery và post-check hoàn tất |

## 16. Checklist trước khi kết luận

- [ ] Baseline và các giai đoạn warm-up, steady, fault, recovery được phân biệt.
- [ ] Tốc độ tăng và tốc độ ròng được tính đúng đơn vị.
- [ ] Dự báo ngưỡng dựa trên nhiều cửa sổ và có nêu giả định.
- [ ] Queue có depth, oldest age, ingress, completion, lag, retry và dead-letter.
- [ ] Cache có memory, key count, TTL, eviction, hit/miss và freshness.
- [ ] Log có generation/ingest rate, rotation, retention, dropped logs và dung lượng.
- [ ] Dữ liệu tạm có owner, TTL, trạng thái và cleanup sau success/crash.
- [ ] Filesystem theo dõi bytes, inode, file count và ephemeral storage.
- [ ] Tăng trưởng được liên kết với SLI/SLO và hành vi người dùng.
- [ ] Kịch bản dài hạn bao phủ các chu kỳ cleanup, rotation hoặc retention cần thiết.
- [ ] Có ngưỡng dừng an toàn trước khi tài nguyên chạm giới hạn.
- [ ] Sau phục hồi, backlog được drain, cache hội tụ và dữ liệu được đối soát.
- [ ] Bằng chứng và truy vấn được lưu trước khi dọn môi trường thử.

Theo dõi tăng trưởng hàng đợi, cache, log và dữ liệu tạm giúp phát hiện những vấn đề chỉ xuất hiện sau thời gian chạy dài. Queue cần được đánh giá qua tốc độ đến, tốc độ hoàn tất và tuổi công việc; cache cần được xem cùng working set, TTL, eviction và freshness; log cần được kiểm soát bằng rotation, retention và dung lượng; dữ liệu tạm cần có owner, vòng đời và cleanup cả sau crash. Khi đo được xu hướng, dự báo được ngưỡng và xác minh được phục hồi, nhóm có thể phân biệt tăng trưởng hợp lệ với tích tụ bất thường và chứng minh hệ thống duy trì được độ tin cậy qua thời gian.
