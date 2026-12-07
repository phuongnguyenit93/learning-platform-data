# Bộ đệm bền vững, tràn ra đĩa và giới hạn sử dụng trong Dataflow

Trong một pipeline dataflow, tốc độ producer và consumer hiếm khi luôn bằng nhau. Producer có thể phát dữ liệu thành burst, trong khi consumer xử lý chậm hơn do CPU, I/O, dịch vụ ngoài hoặc tải tăng đột ngột. Bộ đệm giúp hấp thụ chênh lệch này. Nhưng nếu chỉ giữ dữ liệu trong RAM, tiến trình có thể mất dữ liệu khi crash; nếu cho buffer tăng không giới hạn, hệ thống có thể cạn bộ nhớ. Khi đó cần **bộ đệm bền vững (persistent buffer)**, **tràn dữ liệu ra đĩa (spill-to-disk)** và **giới hạn sử dụng (usage limits/quotas)**.

Bài thuộc chương **Điều tiết luồng** của module **DATAFLOW_PROGRAMMING**. Ta sẽ thiết kế buffer nhiều tầng, phân biệt ghi vào page cache với xác nhận bền vững, tổ chức log/segment trên đĩa, phục hồi và xác nhận tiêu thụ, đồng thời giới hạn dung lượng theo workflow, tenant và toàn hệ thống. Các ví dụ liên hệ với backpressure, scheduler, xử lý phân tán, Java 17 và Reactive Streams.

## 1. Vì sao pipeline cần buffer?

Một pipeline đơn giản có producer, queue và consumer:

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Buffer"]
    Q --> C["Consumer"]
~~~

Producer có thể phát 8.000 event/giây trong một đợt, trong khi consumer chỉ xử lý 5.000 event/giây. Buffer giữ phần chênh lệch để consumer tiếp tục làm việc sau khi burst kết thúc.

Buffer thường đảm nhiệm nhiều mục tiêu:

- **Tách tốc độ:** producer không phải chờ consumer xử lý từng record.
- **Hấp thụ burst:** giữ phần dữ liệu tạm thời vượt quá tốc độ tiêu thụ.
- **Điều tiết:** giới hạn số record hoặc byte đang chờ để tránh cạn tài nguyên.
- **Khôi phục:** giữ dữ liệu đã được chấp nhận qua restart hoặc crash theo mức durability đã cam kết.
- **Cách ly:** tách producer và consumer theo thời gian, tiến trình hoặc máy khác nhau.

Một buffer hữu ích phải trả lời được ba câu hỏi: dữ liệu đang ở đâu, khi nào hệ thống được phép xác nhận đã nhận dữ liệu, và điều gì xảy ra khi không còn chỗ chứa.

### 1.1. Buffer không làm tăng công suất xử lý lâu dài

Giả sử producer phát trung bình 6.000 record/giây, consumer chỉ xử lý được 4.000 record/giây. Backlog tăng khoảng 2.000 record/giây. Buffer lớn hơn chỉ trì hoãn lúc đầy; nó không làm consumer xử lý nhanh hơn.

Nếu tải vượt công suất trong thời gian dài, hệ thống phải:
- Tăng năng lực consumer nếu có thể.
- Giảm tốc hoặc tạm dừng producer.
- Từ chối công việc mới.
- Hạ mức dữ liệu hoặc bỏ dữ liệu nếu nghiệp vụ cho phép.
- Đưa backlog vào hệ thống lưu trữ có dung lượng và chính sách rõ ràng.

**Spill-to-disk là cách mở rộng khả năng hấp thụ backlog trong giới hạn, không phải giải pháp thay thế backpressure.**

## 2. Phân biệt queue trong RAM, spill-to-disk và persistent buffer

Ba khái niệm liên quan nhưng không đồng nghĩa.

| Cơ chế | Dữ liệu nằm ở đâu? | Khi process crash | Mục đích chính |
| --- | --- | --- | --- |
| In-memory queue | RAM của process | Thường mất dữ liệu chưa xử lý | Trao đổi nhanh giữa các stage |
| Spill-to-disk | RAM kết hợp file/segment trên đĩa khi cần | Chỉ phục hồi được nếu format và trạng thái được ghi bền vững | Giảm áp lực RAM, hấp thụ burst lớn |
| Persistent buffer/queue | Log hoặc storage bền vững, thường có index/cache RAM | Có thể phục hồi record chưa ack theo durability contract | Tách producer/consumer và chịu được restart |
| Replicated durable queue | Storage bền vững trên nhiều node | Có thể chịu được một số lỗi node theo cấu hình | Độ bền và khả năng phục hồi ở cấp cluster |

Một queue spill-to-disk có thể chỉ dùng file tạm để giảm RAM; nếu process restart không biết file nào còn hợp lệ hoặc file chưa được flush, nó không nhất thiết là persistent queue.

Ngược lại, một persistent queue có thể ghi mọi record vào log bền vững ngay từ đầu rồi dùng RAM làm cache/index. Nó không cần đợi RAM đầy mới ghi xuống đĩa.

### 2.1. Kiến trúc buffer nhiều tầng

~~~mermaid
flowchart LR
    P["Producer"] --> A["Admission control"]
    A --> M["Memory buffer"]
    M --> C["Consumer"]
    M -->|"đạt ngưỡng spill"| D["Disk segments / durable log"]
    D --> R["Replay / read"]
    R --> C
    C --> K["Ack / checkpoint"]
    K --> G["Segment cleanup"]
~~~

Một thiết kế hybrid có thể:
1. Nhận record và kiểm tra quota.
2. Gán ID hoặc sequence.
3. Ghi record vào durable log nếu cần bảo đảm không mất dữ liệu.
4. Giữ một phần record hoặc index nóng trong RAM.
5. Consumer đọc theo thứ tự contract.
6. Consumer xác nhận record đã được xử lý/commit.
7. Hệ thống cập nhật checkpoint và chỉ xóa segment khi không còn record cần giữ.

Với hệ thống ưu tiên tốc độ và chấp nhận mất dữ liệu khi crash, memory-first rồi spill khi gần đầy có thể phù hợp. Với dữ liệu quan trọng, phải xác định ranh giới durability trước khi trả lời producer rằng record đã được chấp nhận an toàn.

## 3. Durability: ghi xong chưa chắc đã bền vững

Khi một record được ghi, nó có thể đang ở các tầng khác nhau:

1. Buffer của ứng dụng.
2. Page cache của hệ điều hành.
3. Bộ điều khiển hoặc cache của thiết bị lưu trữ.
4. Media lưu trữ thực tế.
5. Bản sao trên node khác nếu có replication.

Một lời gọi ghi file thành công không tự động có nghĩa dữ liệu đã sống sót qua mất điện. Trên Java, `FileChannel.force(true)` yêu cầu hệ điều hành ghi cập nhật của file xuống thiết bị lưu trữ theo hợp đồng API và nền tảng. Mức bảo đảm cuối cùng còn phụ thuộc filesystem, thiết bị, cache và cấu hình phần cứng.

### 3.1. Các mức xác nhận thường gặp

| Mức | Điều kiện trả ACK | Đánh đổi |
| --- | --- | --- |
| Enqueued in memory | Record đã vào RAM | Nhanh, mất khi process crash |
| Written to OS cache | Lệnh ghi đã hoàn tất vào tầng hệ điều hành | Có thể mất khi hệ thống mất điện |
| Local durable append | Đã force/flush theo chính sách local storage | Tăng latency ghi |
| Replicated durable | Đủ replica đã xác nhận theo quorum/policy | Tốn network và tài nguyên |
| Processed/committed | Consumer đã hoàn tất side effect và commit theo contract | Chậm hơn, cần phối hợp với sink |

Producer ACK và consumer ACK là hai mốc khác nhau:

- **Producer ACK:** hệ thống buffer đã chấp nhận record theo durability level công bố.
- **Consumer ACK:** record đã được xử lý tới ranh giới commit được quy định.

Không được dùng một tín hiệu ACK chung nếu hai bên cần hiểu hai điều khác nhau.

### 3.2. Batch flush

Gọi force cho mọi record có thể tạo chi phí I/O cao. Một số hệ thống gom nhiều record thành batch rồi force cùng lúc:
- Tăng throughput ghi.
- Giảm số lần flush.
- Tăng khoảng thời gian record mới ghi chưa được force.
- Cần xác định ACK chỉ trả sau khi batch đã đạt durability level yêu cầu.

Có thể dùng chính sách theo số byte, số record hoặc thời gian, ví dụ flush khi đạt 1 MiB hoặc sau tối đa 20 ms. Đây chỉ là cấu hình minh họa; chọn giá trị dựa trên latency và mức mất dữ liệu tối đa được phép.

## 4. Cấu trúc durable log và segment

Một cách triển khai phổ biến là **append-only log**: record mới được ghi nối tiếp vào cuối file thay vì cập nhật ngẫu nhiên nhiều vị trí.

~~~mermaid
flowchart LR
    A["Append record 101"] --> S1["Segment 0001"]
    B["Append record 102"] --> S1
    C["Append record 103"] --> S1
    D["Segment đầy"] --> S2["Segment 0002"]
    S1 --> I["Index / checkpoint"]
    S2 --> I
~~~

Record trong log có thể chứa:
- Độ dài payload.
- Loại record hoặc version format.
- Sequence/offset.
- Payload đã serialize.
- Checksum để phát hiện hỏng dữ liệu.

Ví dụ cấu trúc frame:

~~~text
+----------------+----------------+------------------+----------------+
| length (4 byte)| sequence (8 B) | payload (N byte) | checksum (4 B) |
+----------------+----------------+------------------+----------------+
~~~

Một segment là file chứa nhiều frame liên tiếp. Khi segment đạt kích thước hoặc số record giới hạn, writer tạo segment mới. Segment giúp:
- Đọc tuần tự hiệu quả.
- Phục hồi từ offset.
- Xóa theo nhóm sau khi record đã được xác nhận.
- Giới hạn phạm vi compaction và kiểm tra lỗi.
- Quản lý retention theo thời gian hoặc dung lượng.

### 4.1. Sequence và offset

Mỗi record nên có định danh ổn định:
- `queueId`: buffer hoặc partition.
- `sequence`/`offset`: vị trí trong log.
- `recordId`: ID nghiệp vụ hoặc idempotency key.
- `createdAt`: thời điểm tạo.
- `schemaVersion`: version payload.
- `checksum`: kiểm tra toàn vẹn dữ liệu.

Offset tăng dần trong một partition giúp consumer biết record tiếp theo cần đọc và checkpoint đã commit tới đâu. Không nên giả định offset của hai partition khác nhau tạo thành một thứ tự toàn cục.

### 4.2. Checksum và format version

Checksum giúp phát hiện frame bị ghi thiếu hoặc hỏng. Version giúp reader hiểu schema/format cũ sau khi triển khai phiên bản mới.

Khi thay đổi format:
- Giữ khả năng đọc các segment cũ trong thời gian retention.
- Version hóa header hoặc frame.
- Có migration hoặc compaction nếu format cũ không thể đọc lâu dài.
- Không đổi cách diễn giải byte cũ mà không có version marker.

## 5. Spill-to-disk: khi nào và ghi theo cách nào?

Spill-to-disk chuyển một phần dữ liệu từ RAM xuống storage khi memory buffer đạt ngưỡng. Có nhiều chiến lược.

### 5.1. Memory-first với spill khi đạt ngưỡng

~~~mermaid
flowchart TD
    I["Record mới"] --> Q{"RAM dưới soft limit?"}
    Q -->|"Có"| M["Đưa vào RAM"]
    Q -->|"Không"| D["Ghi spill segment"]
    M --> C["Consumer"]
    D --> C
~~~

Ưu điểm:
- Record thường xuyên được tiêu thụ nhanh vẫn ở RAM.
- Burst ngắn có thể được hấp thụ mà không ghi toàn bộ xuống đĩa.
- Giảm I/O khi tải bình thường.

Đánh đổi:
- Khi crash, record còn trong RAM có thể mất.
- Khi chuyển từ RAM sang disk phải giữ thứ tự.
- Cần quản lý segment và cleanup.
- Nếu spill chậm hơn tốc độ producer, queue vẫn đầy.

### 5.2. Disk-first với memory cache

Record được append vào durable log trước; RAM chỉ giữ index hoặc một số record gần đầu queue.

Ưu điểm:
- Ranh giới durability đơn giản hơn.
- Phục hồi có thể replay log.
- Memory không tăng tuyến tính theo backlog.

Đánh đổi:
- I/O trên đường ghi chính.
- Cần cache/index để đọc hiệu quả.
- Phải thiết kế compaction, checkpoint và segment deletion.

### 5.3. Hybrid theo tầng

Một số hệ thống dùng:
- RAM cho record đang xử lý hoặc record mới nhất.
- SSD/local disk cho backlog ngắn hạn.
- Broker hoặc object storage cho backlog dài hạn.
- Database/data lake cho archive.

Không nên để mỗi tầng có quy tắc order khác nhau. Nếu record cũ ở disk nhưng record mới ở RAM, consumer cần biết record nào phải đọc trước. Có thể giữ offset toàn cục/partition và chỉ chuyển vị trí lưu trữ, không thay đổi sequence logic.

### 5.4. Không spill tùy tiện theo record bất kỳ

Nếu buffer có FIFO semantics, việc chọn record để spill cần giữ đúng thứ tự. Ví dụ record 100 đã spill xuống disk nhưng record 101 vẫn nằm RAM; nếu consumer đọc 101 trước 100, contract FIFO bị vi phạm.

Một số lựa chọn:
- Spill theo segment liên tục, không đảo thứ tự.
- Dùng index sequence và merge đọc theo offset.
- Chỉ spill các segment đã đóng, không thay đổi record đang được consumer xử lý.
- Định nghĩa rõ nếu hệ thống cho phép priority queue thay vì FIFO.

## 6. Giới hạn sử dụng: quota và watermarks

Buffer cần giới hạn theo nhiều chiều. Chỉ đặt một giới hạn RAM là chưa đủ nếu spill có thể lấp đầy ổ đĩa.

### 6.1. Các loại quota

| Quota | Giới hạn điều gì? | Lý do |
| --- | --- | --- |
| Memory bytes | RAM dành cho record/index | Tránh OOM |
| Disk bytes | Tổng dung lượng segment | Bảo vệ storage |
| Record count | Số record chưa xử lý | Chặn queue phình do record nhỏ |
| Max record size | Kích thước một payload | Chặn payload bất thường |
| Per-queue quota | Dung lượng mỗi queue | Tránh một queue chiếm hết |
| Per-tenant quota | Dung lượng một tenant | Cô lập tải giữa tenant |
| Global quota | Tổng tài nguyên toàn node/cluster | Bảo vệ hệ thống |
| Max age / retention | Tuổi record được giữ | Chặn dữ liệu cũ tồn tại vô hạn |
| In-flight limit | Số record đang xử lý | Giới hạn công việc đồng thời |

Nên kiểm tra cả byte và record count. Một triệu record nhỏ có thể tạo overhead index lớn; một record đơn lẻ rất lớn có thể vượt memory hoặc giới hạn serialization.

### 6.2. Soft, high và hard watermark

Một chính sách ba ngưỡng thường dễ vận hành:

| Ngưỡng | Ví dụ minh họa | Hành vi |
| --- | ---: | --- |
| Soft watermark | 70% quota | Cảnh báo, giảm tốc, ưu tiên consumer |
| High watermark | 85% quota | Tạm dừng producer hoặc hạn chế admission |
| Hard limit | 100% quota | Không nhận thêm dữ liệu theo policy |

Các tỷ lệ không phải chuẩn chung; chúng cần được điều chỉnh theo tốc độ ghi, thời gian phản ứng, dung lượng reserve và SLA. Nếu chờ tới 100% mới hành động, hệ thống có thể không còn đủ chỗ cho metadata, checkpoint hoặc thao tác cleanup.

### 6.3. Quota theo tenant và fairness

Giả sử ba tenant dùng chung buffer 100 GB. Nếu tenant A chiếm 95 GB, tenant B và C có thể không còn chỗ dù họ có tải bình thường.

Các cách phân bổ:
- Hard quota cho từng tenant.
- Soft quota cho phép mượn dung lượng rảnh.
- Reservation cho workload quan trọng.
- Fair scheduling để consumer của tenant nhỏ vẫn được cấp tài nguyên.
- Admission control theo priority hoặc SLA.

Quota phải được tính trên tổng dữ liệu thực lưu, gồm payload, header, index, segment overhead, replication và bản sao tạm thời khi compaction.

## 7. Tính dung lượng buffer cần thiết

Buffer nên được sizing theo tốc độ đến, tốc độ xử lý, kích thước record và thời gian cần hấp thụ burst.

Nếu:
- \(\lambda_p\): tốc độ producer (record/s).
- \(\lambda_c\): tốc độ consumer (record/s).
- \(t\): thời gian burst hoặc thời gian cần chịu tải vượt công suất.
- \(s\): kích thước trung bình record (byte).

Khi \(\lambda_p > \lambda_c\), backlog tăng xấp xỉ:

\[
B_{\mathrm{records}} = (\lambda_p - \lambda_c)t
\]

Dung lượng payload tối thiểu:

\[
B_{\mathrm{bytes}} = (\lambda_p - \lambda_c)t \cdot s
\]

Thực tế cần nhân thêm overhead factor cho header, index, alignment, checksum, replication và khoảng trống an toàn.

### 7.1. Ví dụ tính nhanh

Producer phát 5.000 record/s, consumer xử lý 4.000 record/s, cần hấp thụ chênh lệch trong 10 phút; record trung bình 2 KiB:

\[
(5000-4000)\times600 = 600{,}000 \text{ record}
\]

\[
600{,}000\times2048
=1{,}228{,}800{,}000 \text{ byte}
\approx 1.14 \text{ GiB}
\]

Đây mới là payload thô. Nếu cộng header, index, replication, compaction và safety reserve, dung lượng cần cấp sẽ lớn hơn. Nếu producer tiếp tục nhanh hơn consumer sau 10 phút, backlog vẫn tăng.

### 7.2. Dự báo thời gian tới hard limit

Nếu hiện có \(Q\) byte backlog, quota còn \(D\) byte, tốc độ ghi là \(w\) byte/s và tốc độ tiêu thụ tương đương \(r\) byte/s, khi \(w>r\):

\[
T_{\mathrm{full}} = \frac{D}{w-r}
\]

Đây là ước lượng trong điều kiện tốc độ ổn định. Hệ thống thực cần dùng tốc độ theo cửa sổ, dự báo burst, disk free và tốc độ cleanup. Khi thời gian tới hard limit thấp hơn thời gian cần để giảm tải hoặc mở rộng storage, cần hành động sớm.

## 8. Backpressure và chính sách khi buffer đầy

Khi buffer gần đầy, producer cần nhận tín hiệu điều tiết. Nếu producer không thể giảm tốc, hệ thống phải chọn cách xử lý dữ liệu mới.

| Chính sách | Hành vi | Phù hợp khi |
| --- | --- | --- |
| Block producer | Ghi chờ tới khi có chỗ | Producer có thể chờ và không giữ lock/tài nguyên nguy hiểm |
| Reactive demand | Chỉ yêu cầu thêm khi còn capacity | Pipeline hỗ trợ backpressure |
| Pause/flow control | Yêu cầu nguồn tạm dừng | Broker hoặc source hỗ trợ pause |
| Reject | Từ chối record mới có lỗi/quy tắc rõ | Caller có thể retry hoặc xử lý lỗi |
| Drop newest | Bỏ record mới | Dữ liệu telemetry có thể bỏ theo contract |
| Drop oldest | Xóa record cũ để giữ dữ liệu mới | Chỉ khi nghiệp vụ ưu tiên freshness |
| Coalesce | Gộp nhiều cập nhật thành trạng thái mới nhất | Dữ liệu dạng state snapshot |
| Spill to durable storage | Chuyển backlog sang disk/broker | Còn quota và storage đáp ứng |

**Không có một policy đúng cho mọi loại dữ liệu.** Với giao dịch, thanh toán, audit hoặc lệnh điều khiển, drop có thể phá nghiệp vụ. Với telemetry cập nhật liên tục, có thể chấp nhận coalesce hoặc drop nếu hợp đồng nói rõ.

### 8.1. Backpressure với Reactive Streams

Reactive Streams dùng demand: subscriber gọi `request(n)` để yêu cầu tối đa n phần tử. Một operator có thể chỉ request thêm khi còn slot trong memory/disk budget.

~~~text
available = maxInFlight - inFlight

if memoryBelowSoftLimit and diskBelowHighWatermark:
    request(min(available, batchSize))
else:
    stop requesting upstream

onRecordConsumed:
    release slot
    if below resumeWatermark:
        request more
~~~

Nếu upstream không hỗ trợ backpressure hoặc source là callback không kiểm soát được, adapter cần bounded queue và một policy khi queue đầy. Không nên giả định gọi request sẽ tự giới hạn mọi nguồn ngoài.

### 8.2. Hysteresis tránh bật/tắt liên tục

Nếu pause ở 85% quota và resume ngay khi giảm xuống 84%, producer có thể liên tục pause/resume khi tải dao động quanh ngưỡng.

Dùng hai ngưỡng:
- Pause khi vượt high watermark, ví dụ 85%.
- Resume khi xuống dưới low watermark, ví dụ 65%.

Khoảng cách tạo hysteresis, giúp hệ thống ổn định hơn. Giá trị thực tế tùy thời gian phản ứng và độ biến động tải.

## 9. Chính sách khi disk đầy hoặc storage lỗi

Spill-to-disk tạo thêm một failure domain. Các trường hợp cần xử lý:

- Disk hết dung lượng.
- Filesystem chuyển read-only.
- Lỗi I/O hoặc latency tăng đột biến.
- Segment bị hỏng checksum.
- Permission hoặc mount biến mất.
- File descriptor cạn.
- Checkpoint không ghi được.
- Compaction tạm thời cần thêm dung lượng nhưng quota đã đầy.

### 9.1. Không chờ disk đạt 100%

Nên giữ reserve cho:
- Checkpoint và metadata.
- File tạm khi compaction/rotation.
- Log vận hành và crash report.
- Dữ liệu đang được xác nhận/cleanup.
- Recovery sau restart.

Nếu queue dùng hết toàn bộ volume, chính thao tác cần để giải phóng hoặc phục hồi queue có thể không ghi được.

### 9.2. Khi write thất bại

Quy trình nên:
1. Không trả producer ACK cho record chưa đạt durability contract.
2. Giữ hoặc hoàn tác trạng thái admission phù hợp.
3. Phát cảnh báo disk/quota.
4. Pause hoặc reject theo policy.
5. Không xóa record chưa được consumer xác nhận chỉ để lấy chỗ, trừ khi contract cho phép drop.
6. Cho phép resume khi dung lượng và health trở lại mức an toàn.

Nếu producer đã được ACK trước khi record bền vững, lỗi ghi sau đó có thể gây mất dữ liệu. Vì vậy phải đặt ACK tại ranh giới đã cam kết.

## 10. Consumer ACK, checkpoint và dọn segment

Một persistent buffer không thể xóa record chỉ vì consumer đã đọc nó khỏi file. Consumer có thể crash sau khi đọc nhưng trước khi ghi kết quả vào sink.

Phân biệt:
- **Read position:** consumer đã lấy record ra để xử lý.
- **Processed position:** logic xử lý đã hoàn tất.
- **Committed position:** side effect đã được ghi bền vững theo contract.
- **Acknowledged position:** buffer được phép xem record đã hoàn thành.
- **Reclaimable segment:** mọi record trong segment đã được ack và không còn cần replay.

~~~mermaid
sequenceDiagram
    participant Q as Durable buffer
    participant C as Consumer
    participant S as Sink
    Q->>C: Record offset 120
    C->>S: Ghi kết quả
    S-->>C: Commit thành công
    C->>Q: ACK offset 120
    Q->>Q: Cập nhật checkpoint
    Q->>Q: Xóa segment khi toàn bộ record đã ack
~~~

Nếu ACK trước khi sink commit, crash có thể làm mất kết quả. Nếu sink commit rồi consumer crash trước ACK, record có thể được phát lại và side effect có thể lặp. Cần idempotency hoặc transaction phù hợp.

### 10.1. Checkpoint theo offset

Với một partition FIFO, checkpoint có thể là offset lớn nhất đã commit liên tục. Nếu offset 120 và 122 đã xong nhưng 121 chưa xong, không thể checkpoint tới 122 nếu muốn replay chính xác theo thứ tự. Khi 121 hoàn tất, checkpoint mới có thể tiến qua 122.

### 10.2. Segment cleanup và compaction

Chỉ xóa segment khi:
- Tất cả record trong segment đã được xác nhận.
- Không consumer group nào còn cần đọc lại segment.
- Checkpoint đã được lưu bền vững.
- Không có snapshot/backup hoặc recovery policy cần segment đó.

Nếu segment chứa record đã ack và chưa ack xen kẽ, cần giữ lại hoặc compaction sang segment mới. Compaction cần dung lượng tạm; hãy tính phần dung lượng đó trong quota.

## 11. Ví dụ Java 17: append-only disk spool có checksum

Đoạn code sau minh họa phần cốt lõi của một spool file đơn tiến trình: ghi frame nối tiếp, force file và quét lại record khi khởi động. Nó giúp thấy vì sao record cần length và checksum.

Ví dụ **không phải một durable queue production hoàn chỉnh**: chưa triển khai consumer checkpoint, multi-process locking, segment rotation, compaction, encryption, replication hoặc transaction với sink. Những phần đó phải được bổ sung trước khi dùng cho dữ liệu quan trọng.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.CRC32C;

public class DiskSpool implements AutoCloseable {
    private static final int MAX_RECORD_BYTES = 4 * 1024 * 1024;

    record Entry(long offset, byte[] payload, long nextOffset) {}

    private final FileChannel channel;

    public DiskSpool(Path path) throws IOException {
        channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE
        );
        channel.position(channel.size());
    }

    public synchronized long append(byte[] payload) throws IOException {
        if (payload.length > MAX_RECORD_BYTES) {
            throw new IllegalArgumentException("Record too large");
        }

        long offset = channel.size();

        CRC32C crc = new CRC32C();
        crc.update(payload, 0, payload.length);

        ByteBuffer frame = ByteBuffer.allocate(
            Integer.BYTES + payload.length + Integer.BYTES
        );
        frame.putInt(payload.length);
        frame.put(payload);
        frame.putInt((int) crc.getValue());
        frame.flip();

        channel.position(offset);
        while (frame.hasRemaining()) {
            channel.write(frame);
        }

        // Yêu cầu flush nội dung và metadata file theo API của JVM/OS.
        channel.force(true);
        return offset;
    }

    private static void readFully(
            FileChannel channel, ByteBuffer buffer, long position)
            throws IOException {
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer, position);
            if (count < 0) {
                throw new EOFException("Incomplete frame");
            }
            if (count == 0) {
                continue;
            }
            position += count;
        }
    }

    public synchronized List<Entry> recover() throws IOException {
        List<Entry> entries = new ArrayList<>();
        long offset = 0;
        long size = channel.size();

        while (offset < size) {
            // Một header thiếu byte ở cuối file là frame cuối chưa hoàn tất.
            if (size - offset < Integer.BYTES) {
                channel.truncate(offset);
                channel.force(true);
                break;
            }

            ByteBuffer lengthBuffer = ByteBuffer.allocate(Integer.BYTES);
            readFully(channel, lengthBuffer, offset);
            lengthBuffer.flip();
            int length = lengthBuffer.getInt();

            if (length < 0 || length > MAX_RECORD_BYTES) {
                throw new IOException("Invalid record length at " + offset);
            }

            long frameSize = Integer.BYTES + (long) length
                + Integer.BYTES;

            // Frame cuối bị ghi dở: bỏ phần đuôi chưa hoàn chỉnh.
            if (size - offset < frameSize) {
                channel.truncate(offset);
                channel.force(true);
                break;
            }

            ByteBuffer payloadBuffer = ByteBuffer.allocate(length);
            readFully(channel, payloadBuffer, offset + Integer.BYTES);
            byte[] payload = payloadBuffer.array();

            ByteBuffer crcBuffer = ByteBuffer.allocate(Integer.BYTES);
            readFully(
                channel, crcBuffer, offset + Integer.BYTES + length
            );
            crcBuffer.flip();
            int storedCrc = crcBuffer.getInt();

            CRC32C crc = new CRC32C();
            crc.update(payload, 0, payload.length);
            if ((int) crc.getValue() != storedCrc) {
                throw new IOException("Checksum mismatch at " + offset);
            }

            long nextOffset = offset + frameSize;
            entries.add(new Entry(offset, payload, nextOffset));
            offset = nextOffset;
        }

        channel.position(channel.size());
        return entries;
    }

    @Override
    public synchronized void close() throws IOException {
        channel.close();
    }

    public static void main(String[] args) throws Exception {
        Path path = Path.of("spool.log");

        try (DiskSpool spool = new DiskSpool(path)) {
            spool.append("event-A".getBytes(StandardCharsets.UTF_8));
            spool.append("event-B".getBytes(StandardCharsets.UTF_8));

            for (Entry entry : spool.recover()) {
                String value = new String(
                    entry.payload(), StandardCharsets.UTF_8
                );
                System.out.println(entry.offset() + ": " + value);
            }
        }
    }
}
~~~

Kết quả minh họa:

~~~text
0: event-A
15: event-B
~~~

Offset cụ thể phụ thuộc độ dài frame: 4 byte length + payload + 4 byte checksum. Phương thức recover quét tuần tự, kiểm tra chiều dài và checksum, rồi cắt bỏ frame cuối nếu bị ghi dở. Nếu checksum của một frame đã đầy đủ nhưng sai, code báo lỗi thay vì tự bỏ qua dữ liệu hỏng ở giữa log.

### 11.1. Điều cần bổ sung cho production

- Ghi checkpoint ACK bền vững và chỉ replay record chưa ack.
- Có sequence/record ID và idempotency.
- Dùng segment rotation và giới hạn tổng disk usage.
- Kiểm soát quyền truy cập, encryption và retention.
- Định nghĩa locking nếu có nhiều process cùng mở file.
- Bảo vệ recovery khỏi file rất lớn hoặc metadata bất thường.
- Có chiến lược backup/replication và kiểm thử filesystem/device.
- Xử lý force/close error và lỗi ghi giữa chừng.
- Dùng transaction/outbox nếu record đại diện cho một thay đổi nghiệp vụ cần commit cùng database.

Code minh họa append/recovery của một file. Nó không cung cấp bảo đảm exactly-once cho consumer và không tự xử lý ACK.

## 12. Bảo mật, retention và dữ liệu nhạy cảm

Buffer trên disk là nơi lưu dữ liệu thật, đôi khi lâu hơn thời gian dữ liệu nằm trong RAM. Vì vậy cần:
- Phân quyền file và thư mục theo service account.
- Encryption at rest nếu dữ liệu hoặc chính sách yêu cầu.
- Tránh ghi secret/token vào log payload hoặc diagnostic dump.
- Xác định retention/TTL và xóa segment theo policy.
- Xử lý secure deletion theo khả năng filesystem/storage; xóa tên file không nhất thiết ghi đè mọi bản sao vật lý.
- Áp dụng quota và access control theo tenant.
- Không để file spool tồn tại vô hạn sau khi workflow bị hủy.
- Kiểm soát backup/snapshot vì chúng có thể giữ dữ liệu sau khi segment gốc bị xóa.

Nếu payload có dữ liệu cá nhân, cần biết ai có quyền đọc, thời gian lưu, mục đích sử dụng và cách xử lý yêu cầu xóa theo chính sách hệ thống.

## 13. Cấu hình tham khảo cho một buffer nhiều tầng

Ví dụ cấu hình minh họa:

~~~yaml
buffer:
  mode: hybrid
  ordering: fifo
  memory:
    softLimitBytes: 268435456       # 256 MiB
    hardLimitBytes: 536870912       # 512 MiB
  disk:
    directory: /var/lib/dataflow/spool
    segmentBytes: 67108864          # 64 MiB
    quotaBytes: 10737418240         # 10 GiB
    reserveBytes: 1073741824        # 1 GiB
    forcePolicy: batch
    flushIntervalMs: 20
  admission:
    softWatermarkPercent: 70
    pauseWatermarkPercent: 85
    resumeWatermarkPercent: 65
    hardLimitAction: reject
  limits:
    maxRecordBytes: 4194304         # 4 MiB
    maxRecords: 500000
    maxInFlight: 128
    maxAgeSeconds: 86400
  recovery:
    replayUnacked: true
    checksum: CRC32C
    checkpointIntervalRecords: 100
~~~

Các tên field và con số là ví dụ thiết kế, không phải schema chuẩn của một framework. Khi hiện thực cần xác định:
- Quota có tính cả file tạm và compaction không?
- Hard limit áp dụng trước hay sau khi serialize?
- maxAgeSeconds có xóa record chưa ack không, hay chỉ áp dụng record đã terminal?
- checkpointIntervalRecords làm tăng khả năng replay trùng tối đa bao nhiêu record?
- Flush batch có giới hạn latency ACK thế nào?
- Khi disk free thấp hơn reserve, queue pause hay reject?

Đặc biệt, không nên tự động xóa record chưa ack chỉ vì vượt TTL nếu dữ liệu cần được xử lý đầy đủ. TTL và retention phải phù hợp contract nghiệp vụ.

## 14. Quan sát vận hành và cảnh báo

Các metric nên có:

| Metric | Ý nghĩa |
| --- | --- |
| `buffer_memory_bytes` | RAM đang dùng cho buffer/index |
| `buffer_disk_bytes` | Dung lượng disk của queue |
| `buffer_records_pending` | Số record chưa được xác nhận |
| `buffer_oldest_record_age_seconds` | Tuổi record cũ nhất chưa xử lý |
| `spill_bytes_total` | Tổng byte đã spill |
| `spill_write_latency_seconds` | Độ trễ ghi spill |
| `durable_flush_latency_seconds` | Độ trễ force/flush |
| `buffer_quota_utilization` | Tỷ lệ quota đang sử dụng |
| `buffer_rejected_total` | Record bị từ chối |
| `producer_blocked_seconds` | Thời gian producer bị chặn |
| `consumer_lag_records` | Backlog theo record |
| `recovery_replayed_total` | Số record replay sau restart |
| `checksum_failure_total` | Số lỗi toàn vẹn dữ liệu |
| `disk_free_bytes` | Dung lượng đĩa còn trống |

Cảnh báo không chỉ dựa vào phần trăm disk:
- Queue utilization cao và tăng liên tục.
- Oldest record age vượt SLA.
- Disk free giảm nhanh.
- Consumer rate thấp hơn producer rate kéo dài.
- Flush latency hoặc I/O error tăng.
- Spill bytes tăng nhưng backlog không giảm.
- Recovery replay bất thường hoặc checksum fail.
- Một tenant liên tục chạm quota.

Tránh dùng `recordId`, `workflowId` hoặc `tenantId` có cardinality cao làm label metric. Dùng trace và structured log để điều tra một record cụ thể.

## 15. Kiểm thử buffer và tình huống lỗi

Một persistent buffer phải được kiểm tra cả khi tải bình thường lẫn khi process hoặc storage gặp lỗi.

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Producer burst ngắn | RAM tăng tới ngưỡng, spill hoạt động, consumer bắt kịp |
| Producer nhanh hơn consumer lâu dài | Backpressure/admission kích hoạt trước hard limit |
| Process crash sau append trước ACK producer | Recovery có record theo durability contract |
| Consumer crash sau khi đọc trước khi commit sink | Record được replay; side effect không bị mất hoặc trùng ngoài policy |
| Sink commit xong nhưng ACK buffer chưa ghi | Replay có thể xảy ra; idempotency xử lý được |
| Disk đầy | Producer không được ACK record chưa ghi bền vững |
| Frame cuối ghi dở | Recovery xử lý tail không hoàn chỉnh theo policy |
| Checksum sai ở giữa segment | Báo lỗi/quarantine, không âm thầm bỏ record |
| Compaction cần dung lượng tạm | Reserve đủ, không tự khóa đường cleanup |
| Tenant A vượt quota | Tenant khác vẫn có phần tài nguyên theo policy |
| Consumer tạm dừng | Buffer đạt watermark và upstream được điều tiết |
| Restart khi có nhiều segment | Thứ tự, offset và checkpoint được phục hồi đúng |
| Hủy workflow | Record/task được giữ hoặc dọn theo retention contract |

### 15.1. Kiểm thử crash tại ranh giới quan trọng

Nên mô phỏng crash ở các thời điểm:
1. Sau khi serialize nhưng trước append.
2. Giữa lúc ghi frame.
3. Sau append nhưng trước force.
4. Sau force nhưng trước producer ACK.
5. Sau consumer read nhưng trước sink commit.
6. Sau sink commit nhưng trước consumer ACK.
7. Sau checkpoint nhưng trước segment deletion.

Mỗi điểm cần có kết quả mong đợi rõ: mất, replay, duplicate có kiểm soát hay commit thành công. Không thể đánh giá durability chỉ bằng cách restart process sau một lần ghi thành công bình thường.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Xem spill-to-disk là persistent queue | Mất record khi crash hoặc không biết replay file nào | Định nghĩa format, checkpoint, recovery và durability |
| Cho buffer tăng không giới hạn | OOM hoặc disk full | Quota, watermark và admission |
| Chỉ giới hạn RAM | Disk bị lấp đầy | Global disk quota và reserve |
| ACK ngay khi vào RAM nhưng hứa durable | Mất dữ liệu khi crash | ACK sau durability level đã công bố |
| ACK consumer trước khi sink commit | Mất side effect | ACK sau commit hoặc dùng transaction phù hợp |
| Xóa segment chỉ vì đã đọc | Mất record chưa commit | Cleanup theo committed offset |
| Spill record tùy ý làm đảo FIFO | Consumer nhận sai thứ tự | Segment/offset và resequencing |
| Chỉ đặt hard limit 100% | Không còn chỗ cho cleanup/checkpoint | Soft/high watermark và disk reserve |
| Retry vô hạn khi disk đầy | Tăng tải và log vô hạn | Retry có backoff, pause/reject |
| Nghĩ buffer giải quyết overload kéo dài | Backlog tiếp tục tăng | Tăng consumer capacity hoặc giảm admission |
| Dùng TTL để xóa record chưa ack | Mất dữ liệu nghiệp vụ | Tách retention khỏi expiry của record pending |
| Không kiểm tra checksum | Hỏng dữ liệu không được phát hiện | Frame checksum và recovery validation |
| Dùng một quota chung không fairness | Một tenant chiếm hết storage | Per-tenant quota và fair scheduling |

## 17. Bài tập tự luyện

**Bài 1 — Tính backlog.**

Producer phát 7.000 record/s, consumer xử lý 5.500 record/s. Nếu chênh lệch kéo dài 8 phút, backlog tăng thêm bao nhiêu record?

*Gợi ý:* \((7000-5500)\times480=720.000\) record.

**Bài 2 — Tính disk quota.**

Backlog dự kiến là 720.000 record, kích thước trung bình 1,5 KiB. Dung lượng payload thô cần bao nhiêu? Vì sao quota thực phải lớn hơn?

*Gợi ý:* \(720.000\times1.536=1.105.920.000\) byte, khoảng 1,03 GiB. Cần cộng header, index, segment overhead, replication và reserve.

**Bài 3 — Producer ACK.**

Một queue append record vào page cache rồi trả ACK. Sau đó máy mất điện và record biến mất. Hợp đồng ACK có vấn đề gì?

*Gợi ý:* ACK đã ngụ ý durability cao hơn mức thực tế. Phải force/replicate trước ACK hoặc công bố rõ mức chấp nhận mất dữ liệu.

**Bài 4 — Spill và FIFO.**

Record 10 đã spill xuống disk, record 11 vẫn ở RAM. Vì sao consumer không nên đọc 11 trước 10?

*Gợi ý:* Nếu contract là FIFO, việc thay đổi tầng lưu trữ không được thay đổi thứ tự logic. Dùng offset và resequencer.

**Bài 5 — Disk full.**

Disk quota đã chạm hard limit, nhưng producer vẫn gửi record mới. Hãy nêu hai policy phù hợp và điều kiện chọn.

*Gợi ý:* Pause/block nếu source hỗ trợ và có thể chờ; reject nếu caller có thể retry. Drop chỉ khi dữ liệu được phép mất theo contract.

**Bài 6 — Consumer ACK.**

Consumer đọc record, ghi database thành công rồi crash trước ACK. Điều gì có thể xảy ra sau recovery?

*Gợi ý:* Record được replay; database có thể nhận side effect trùng. Dùng idempotency key hoặc transaction/outbox phù hợp.

**Bài 7 — Buffer không giảm.**

Disk usage tăng liên tục dù spill hoạt động đúng. Những metric nào giúp xác định nguyên nhân?

*Gợi ý:* Producer/consumer rate, pending records, oldest age, quota utilization, spill bytes, flush latency, consumer lag và segment chưa reclaimable.

## Kết luận

**Bộ đệm bền vững** lưu record qua restart theo một durability contract; **spill-to-disk** chuyển backlog khỏi RAM để hấp thụ burst lớn hơn; **usage limits** đặt giới hạn RAM, disk, số record, kích thước payload, tuổi dữ liệu và tài nguyên theo tenant. Ba cơ chế phải phối hợp với admission control, backpressure và chính sách khi buffer đầy.

Một thiết kế đáng tin cậy cần xác định ranh giới producer ACK và consumer ACK, cấu trúc log/segment, checksum, checkpoint, recovery, idempotency và điều kiện xóa dữ liệu. Buffer chỉ hấp thụ chênh lệch trong một khoảng thời gian hữu hạn. Nếu producer vượt consumer kéo dài, hệ thống vẫn phải giảm tải, tăng công suất hoặc từ chối công việc trước khi chạm hard limit.
