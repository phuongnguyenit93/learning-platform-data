# Độ sâu hàng đợi, gộp thao tác và lập lịch yêu cầu thiết bị

Khi một chương trình đọc hoặc ghi dữ liệu, yêu cầu I/O không nhất thiết được thiết bị xử lý ngay theo đúng thứ tự chương trình phát ra. Hệ điều hành, driver và controller có thể giữ nhiều yêu cầu đang chờ, gộp các yêu cầu liền kề, sắp xếp lại thứ tự hoặc gửi nhiều yêu cầu đến thiết bị cùng lúc.

**Độ sâu hàng đợi (queue depth)** mô tả số yêu cầu I/O đang tồn tại trong một hàng đợi hoặc số yêu cầu chưa hoàn tất tại một tầng của đường đi I/O. Queue depth đủ lớn giúp thiết bị có nhiều việc để xử lý và khai thác song song. Nhưng queue depth quá lớn có thể làm yêu cầu phải chờ lâu hơn, tăng latency p95/p99, chiếm bộ nhớ và gây cạnh tranh tài nguyên.

**Gộp yêu cầu (request merging)** kết hợp những yêu cầu có vùng dữ liệu liền kề hoặc tương thích thành yêu cầu lớn hơn. Việc này giảm số lệnh I/O, chi phí quản lý và có thể cải thiện throughput. **Lập lịch yêu cầu thiết bị (I/O scheduling)** quyết định thứ tự các yêu cầu được gửi đi, nhằm cân bằng throughput, latency, fairness và yêu cầu về thứ tự dữ liệu.

Bài học này mô tả đường đi của một yêu cầu từ ứng dụng đến thiết bị; phân biệt queue ở ứng dụng, kernel, driver và controller; giải thích Little's Law, batching và merging; so sánh HDD, SATA SSD và NVMe; rồi trình bày các thuật toán FCFS, SSTF, SCAN, deadline và các scheduler hiện đại. Người học sẽ biết đọc IOPS, throughput, latency và queue depth, đồng thời thiết kế benchmark để tìm cấu hình phù hợp với workload.

## 1. Đường đi của một yêu cầu I/O

Một lời gọi đọc tệp có thể đi qua nhiều tầng trước khi thiết bị thực sự nhận lệnh:

    Ứng dụng
       |
       v
    read() / pread() / write() / async I/O
       |
       v
    VFS và filesystem
       |
       +----> Page cache (nếu có cache hit)
       |
       v
    Block layer / I/O scheduler
       |
       v
    Device driver
       |
       v
    Controller / device queue
       |
       v
    SSD / HDD / NVMe device

Sơ đồ là mô hình khái quát cho block storage. Thiết bị mạng, terminal, audio và nhiều thiết bị khác có đường đi I/O riêng. Với file I/O, cache hit trong page cache có thể hoàn tất yêu cầu mà không cần gửi lệnh đọc xuống thiết bị.

### 1.1. Từ system call đến block request

Ứng dụng gọi read(), pread(), write() hoặc một API bất đồng bộ. Kernel kiểm tra descriptor, quyền, offset và vùng dữ liệu. Filesystem xác định các block hoặc extent tương ứng với offset tệp.

Nếu dữ liệu chưa có trong page cache, kernel có thể tạo các yêu cầu đọc block. Với buffered I/O, dữ liệu được đưa qua page cache; với direct I/O, đường đi tránh page cache theo các điều kiện căn chỉnh và semantics của filesystem.

Trong Linux, block layer thường làm việc với các cấu trúc như bio và request:

- **bio:** mô tả một phần thao tác I/O trên các vùng bộ nhớ và sector/block.
- **request:** đơn vị yêu cầu mà block layer và driver có thể lập lịch, gộp hoặc gửi xuống thiết bị.

Đây là cách mô tả ở mức khái niệm; chi tiết nội bộ phụ thuộc phiên bản kernel và loại thiết bị.

### 1.2. Vì sao có nhiều hàng đợi?

Một yêu cầu có thể chờ ở nhiều nơi:

- Hàng đợi trong ứng dụng hoặc runtime.
- Hàng đợi của filesystem hoặc block layer.
- Hàng đợi trong driver.
- Submission queue của controller.
- Hàng đợi nội bộ của thiết bị.

Queue depth phải gắn với một tầng cụ thể. Khi công cụ benchmark nói iodepth=32, điều đó thường mô tả số I/O outstanding mà job cố gắng duy trì ở tầng I/O engine; nó không bảo đảm thiết bị vật lý luôn có đúng 32 lệnh đang thực thi.

## 2. Queue depth là gì?

**Queue depth (QD)** là số yêu cầu đang chờ hoặc đang được xử lý trong một hàng đợi. Trong đo hiệu năng storage, QD thường được dùng để chỉ số I/O outstanding tại một tầng hoặc số lệnh có thể đồng thời được gửi đến thiết bị.

Ví dụ:

    Producer gửi request
          |
          v
    +----------------------+
    | I/O queue             |
    | [R1][R2][R3][R4]      |  QD = 4
    +----------------------+
          |
          v
       Device
          |
          v
    Completion / result

Khi R1 hoàn tất, slot có thể được tái sử dụng cho request mới. QD không nhất thiết là số yêu cầu đang nằm chờ hoàn toàn; nó có thể bao gồm yêu cầu đang được controller hoặc thiết bị xử lý.

### 2.1. Queue depth khác queue length

Trong một số công cụ, queue length là số yêu cầu đang chờ tại một hàng đợi cụ thể; queue depth có thể được dùng cho tổng số outstanding hoặc giới hạn tối đa của hàng đợi. Tên trường không thống nhất giữa mọi hệ thống.

Khi đọc metric, cần xác định:

- Đo hàng đợi ở ứng dụng, kernel, driver hay thiết bị?
- Giá trị là trung bình, tức thời hay giới hạn cấu hình?
- Có tính yêu cầu đang active không?
- Đếm request, command, bio hay I/O operation ở tầng ứng dụng?

Không nên so sánh hai giá trị QD nếu chúng được đo ở hai tầng hoặc theo hai định nghĩa khác nhau.

### 2.2. Queue depth tĩnh và queue depth thực tế

Benchmark có thể cấu hình số I/O outstanding mục tiêu. Nhưng QD thực tế có thể thấp hơn vì:

- Ứng dụng chưa tạo đủ request.
- I/O engine hoặc API đang dùng là đồng bộ.
- Một request phụ thuộc kết quả request trước.
- Kernel hoặc driver áp giới hạn.
- Thiết bị đã báo queue full hoặc giới hạn command.
- Một số request bị gộp thành request lớn hơn.
- Completion được xử lý chậm hoặc job không phát request mới kịp.

Do đó, cần phân biệt **QD cấu hình** với **QD quan sát được**.

## 3. Vì sao cần nhiều I/O outstanding?

Thiết bị lưu trữ có latency hữu hạn. Nếu ứng dụng chỉ gửi một request rồi chờ hoàn tất mới gửi request tiếp theo, thiết bị có thể không có đủ việc để khai thác khả năng xử lý song song.

Ví dụ, một SSD có thể xử lý nhiều lệnh đọc độc lập thông qua nhiều channel, die và queue. Nếu chỉ có một lệnh outstanding, nhiều tài nguyên có thể chưa được sử dụng.

Nhiều I/O outstanding giúp:

- Giữ thiết bị có công việc trong khi một lệnh đang chờ.
- Khai thác song song giữa channel/die hoặc nhiều thành phần controller.
- Gom và sắp xếp yêu cầu để tăng hiệu quả.
- Tăng throughput khi workload có đủ request độc lập.

Tuy nhiên, QD cao không phải mục tiêu tự thân. Nó chỉ hữu ích khi thiết bị hoặc đường I/O còn khả năng xử lý thêm yêu cầu và ứng dụng chấp nhận độ trễ tương ứng.

## 4. Little's Law và quan hệ giữa QD, throughput, latency

Little's Law mô tả quan hệ giữa số phần tử trung bình trong hệ thống, tốc độ đến và thời gian lưu lại:

\[
L = \lambda W
\]

Trong bối cảnh I/O:

- \(L\): số I/O outstanding trung bình.
- \(\lambda\): throughput theo số I/O hoàn tất mỗi giây (IOPS).
- \(W\): thời gian trung bình một I/O ở trong hệ thống (latency tính bằng giây).

Suy ra:

\[
\text{Average QD} \approx \text{IOPS} \times \text{Average latency}
\]

Ví dụ, nếu thiết bị hoàn tất 20.000 IOPS với latency trung bình 1 ms:

\[
L \approx 20{,}000 \times 0.001 = 20
\]

Hệ thống có trung bình khoảng 20 I/O outstanding trên phạm vi được đo.

Đây là quan hệ đo lường trong trạng thái ổn định, với cùng phạm vi hệ thống và định nghĩa thời gian. Không được nhân IOPS ở tầng ứng dụng với latency ở tầng thiết bị nếu hai metric không mô tả cùng một đường đi.

### 4.1. Queue depth có thể tăng throughput đến một điểm

Ở QD thấp, thêm request độc lập có thể tăng số lệnh thiết bị xử lý song song. Throughput tăng dần khi thiết bị được khai thác tốt hơn.

Khi tài nguyên đã bão hòa, tăng QD thường không làm throughput tăng đáng kể. Các request bổ sung chủ yếu chờ lâu hơn trong queue.

    Throughput
       ^
       |                 _________
       |             ___/
       |          __/
       |       __/
       |_____/
       +--------------------------> Queue depth
               saturation

Đồ thị chỉ mang tính khái niệm. Hình dạng thực tế tùy thiết bị, request size, read/write mix và workload.

### 4.2. Queue depth và latency

Khi QD tăng:

- Latency có thể giảm lúc đầu nếu thiết bị hoạt động hiệu quả hơn và hàng đợi ban đầu chưa đủ việc.
- Latency thường tăng khi thiết bị gần bão hòa vì request phải chờ lâu hơn.
- p95/p99 có thể tăng mạnh hơn latency trung bình khi queue có lúc bị dồn tải.
- QD quá cao có thể làm timeout, retry hoặc tail latency vượt SLO.

Vì vậy, cấu hình tốt thường là điểm đáp ứng mục tiêu throughput trong giới hạn latency, chứ không phải QD lớn nhất.

## 5. IOPS, throughput và kích thước request

Hai đơn vị thường gặp:

- **IOPS:** số thao tác I/O hoàn tất trong một giây.
- **Throughput:** lượng dữ liệu truyền trong một giây, thường tính MB/s hoặc GB/s.

Quan hệ gần đúng:

\[
\text{Throughput} \approx \text{IOPS} \times \text{Average I/O size}
\]

Ví dụ:

- 100.000 IOPS với request 4 KiB tương đương khoảng 410 MB/s, tức khoảng 391 MiB/s.
- 10.000 IOPS với request 1 MiB tương đương khoảng 10 GiB/s, nếu thiết bị và đường truyền có thể đạt mức đó.

Các con số chỉ minh họa đơn vị và không phải cam kết hiệu năng thiết bị. Throughput thực tế còn bị giới hạn bởi bus, controller, filesystem, CPU và workload.

### 5.1. Random I/O và sequential I/O

Random I/O thường dùng request nhỏ, địa chỉ phân tán. Sequential I/O thường truy cập các vùng liền kề với request lớn hoặc có thể được gộp.

Một HDD thường bị ảnh hưởng mạnh bởi seek và rotational latency. SSD không có đầu đọc cơ học, nhưng vẫn có giới hạn về channel, die, controller, FTL và garbage collection.

### 5.2. Read và write

Read và write có chi phí khác nhau:

- Read có thể phải chờ dữ liệu được tìm hoặc đọc từ media.
- Write có thể được xác nhận sau khi dữ liệu vào volatile write cache, tùy chế độ và yêu cầu durability.
- Write nhỏ có thể được gom thành batch hoặc writeback.
- Flush/FUA có thể yêu cầu thiết bị bảo đảm thứ tự hoặc độ bền dữ liệu.

Benchmark cần nêu rõ read/write mix và semantics đồng bộ; không thể so sánh hai kết quả nếu một bên chờ dữ liệu bền vững còn bên kia chỉ đo thời gian ghi vào cache.

## 6. Queue depth ở các loại thiết bị

### 6.1. HDD

HDD có đầu đọc cơ học, đĩa quay và thời gian định vị. Nhiều request outstanding giúp controller hoặc OS chọn thứ tự giảm chuyển động đầu đọc.

Tuy nhiên, queue quá sâu có thể khiến request quan trọng chờ lâu. Với workload latency-sensitive, scheduler có thể ưu tiên request đọc hoặc request đã chờ lâu.

### 6.2. SATA SSD và NCQ

SATA hỗ trợ Native Command Queuing (NCQ), cho phép thiết bị nhận nhiều lệnh outstanding và lựa chọn thứ tự thực hiện trong giới hạn giao thức. Mức queue depth tối đa theo giao thức SATA NCQ thường là 32 lệnh cho một thiết bị, nhưng QD thực tế còn phụ thuộc driver, controller và workload.

SSD có thể dùng nhiều channel và die nội bộ để xử lý song song. Nhiều request độc lập giúp khai thác mức song song đó, nhưng số lệnh nhiều hơn không bảo đảm throughput tăng tuyến tính.

### 6.3. NVMe

NVMe được thiết kế cho thiết bị non-volatile memory kết nối qua PCIe. Giao thức hỗ trợ nhiều submission queue và completion queue, cho phép host và controller xử lý nhiều lệnh song song.

Một số đặc điểm:

- Nhiều queue có thể phục vụ nhiều CPU core hoặc worker.
- Submission queue chứa lệnh host gửi cho controller.
- Completion queue chứa thông báo hoàn tất.
- Queue có thể được ánh xạ vào bộ nhớ host và cập nhật qua cơ chế doorbell.
- Interrupt hoặc polling có thể được dùng để nhận completion, tùy cấu hình.

NVMe hỗ trợ queue depth lớn hơn nhiều so với SATA NCQ, nhưng giá trị tối đa của giao thức không đồng nghĩa một workload nên dùng QD tối đa. Firmware, controller, namespace, driver và ứng dụng đều ảnh hưởng.

### 6.4. So sánh khái quát

| Thiết bị | Nguồn latency nổi bật | Lợi ích của queue | Giới hạn cần lưu ý |
|---|---|---|---|
| HDD | Seek và rotational delay | Cho phép sắp xếp thứ tự để giảm seek | Cơ học và fairness |
| SATA SSD | Controller, NAND, FTL | Khai thác channel/die song song | NCQ và controller limits |
| NVMe SSD | Controller, NAND, PCIe, FTL | Multi-queue và nhiều lệnh outstanding | CPU, PCIe, firmware, NAND và tail latency |

Không thể kết luận NVMe luôn cần QD cao hoặc HDD luôn cần queue càng sâu càng tốt. Chọn QD theo loại workload và mục tiêu latency.

## 7. Gộp yêu cầu I/O (request merging)

Request merging kết hợp các yêu cầu có vùng dữ liệu liền kề hoặc tương thích thành một yêu cầu lớn hơn. Mục tiêu là giảm số command, giảm chi phí xử lý trên CPU và tăng hiệu quả truyền dữ liệu.

Ví dụ, ứng dụng hoặc filesystem tạo hai yêu cầu:

    Request A: đọc sector 100-107
    Request B: đọc sector 108-115

Nếu hai yêu cầu tương thích, block layer có thể gộp thành:

    Request AB: đọc sector 100-115

Thiết bị nhận một yêu cầu lớn thay vì hai yêu cầu nhỏ.

### 7.1. Vì sao gộp request có lợi?

- Giảm số command và completion cần quản lý.
- Giảm chi phí đi qua block layer, driver và controller.
- Giảm số lần chuyển trạng thái hoặc interrupt trong một số trường hợp.
- Tạo request lớn hơn, có thể tăng hiệu quả DMA và truyền dữ liệu.
- Với HDD, đọc/ghi vùng liền kề giúp giảm seek giữa các request.
- Với SSD, request lớn có thể giảm overhead và tận dụng đường truyền hiệu quả hơn.

Gộp request không nhất thiết giảm tổng số byte phải đọc hoặc ghi. Nó chủ yếu thay đổi cách tổ chức và gửi các thao tác.

### 7.2. Back merge và front merge

Hai kiểu gộp phổ biến:

- **Back merge:** request mới nằm ngay sau vùng dữ liệu của request đang có.
- **Front merge:** request mới nằm ngay trước vùng dữ liệu của request đang có.

Ví dụ:

    Request đang có: [100 ........ 107]

    Back merge:
       request mới [108 .... 115]
       kết quả      [100 ............ 115]

    Front merge:
       request mới [92 ....... 99]
       kết quả     [92 .............. 107]

Tên gọi mô tả vị trí request mới được ghép vào đầu hay cuối vùng request hiện tại.

### 7.3. Điều kiện để gộp

Hai request thường cần:

- Cùng thiết bị hoặc cùng vùng block device phù hợp.
- Có sector/offset liền kề hoặc vùng có thể hợp nhất.
- Cùng loại thao tác tương thích, chẳng hạn read với read hoặc write với write.
- Tương thích về flags, priority, integrity, encryption và thuộc tính I/O liên quan.
- Không vượt giới hạn kích thước request hoặc giới hạn segment của driver/device.
- Không vi phạm ranh giới đặc biệt như zone, alignment hoặc quy tắc của thiết bị.

Không phải mọi request liền kề đều được gộp. Một khác biệt về semantics hoặc ràng buộc thiết bị có thể khiến block layer phải giữ chúng tách biệt.

### 7.4. Merging và batching khác nhau

**Batching** là gom nhiều thao tác để submit hoặc xử lý trong một đợt. Các thao tác có thể vẫn là các command riêng.

**Merging** là kết hợp nhiều vùng I/O tương thích thành một request lớn hơn.

Ví dụ, ứng dụng có thể submit 16 lệnh đọc cùng lúc để tăng queue depth; đó là batching/outstanding concurrency. Block layer có thể gộp hai lệnh đọc liền kề thành một request; đó là merging.

Hai kỹ thuật có thể cùng xuất hiện trong một đường đi I/O.

### 7.5. Khi merging không phù hợp

- Request nằm ở các vùng dữ liệu không liền kề.
- Các request có flags hoặc semantics khác nhau.
- Kích thước request sau khi gộp vượt giới hạn.
- Thiết bị có ranh giới zone hoặc yêu cầu alignment.
- Request phải giữ thứ tự hoặc điểm đồng bộ riêng.
- Việc chờ thêm request để gộp làm tăng latency nhiều hơn lợi ích thu được.

Một hệ thống có thể đặt giới hạn thời gian hoặc điều kiện để không trì hoãn request chỉ nhằm chờ cơ hội merge.

## 8. I/O scheduling là gì?

I/O scheduler quyết định thứ tự request được gửi đến thiết bị khi có nhiều request đang chờ. Scheduler có thể xét:

- Vị trí dữ liệu hoặc thứ tự sector.
- Thời gian request đã chờ.
- Read hay write.
- Priority hoặc lớp I/O.
- Deadline hoặc latency target.
- Fairness giữa tiến trình hoặc nhóm người dùng.
- Khả năng gộp request.

Mục tiêu phụ thuộc thiết bị và workload. Với HDD, giảm seek có thể rất quan trọng. Với SSD/NVMe, giảm latency, duy trì song song và fairness có thể quan trọng hơn việc sắp xếp theo vị trí vật lý.

### 8.1. FCFS (First Come, First Served)

FCFS phục vụ request theo thứ tự đến.

Ưu điểm:

- Dễ triển khai và dễ hiểu.
- Có tính công bằng theo thứ tự đến ở mức cơ bản.
- Không cần biết vị trí dữ liệu hoặc ước lượng chi phí.

Hạn chế:

- Có thể tạo nhiều chuyển động đầu đọc trên HDD.
- Không tối ưu throughput nếu request nằm ở các vùng xa nhau.
- Một request dài hoặc chậm có thể làm các request sau chờ.

FCFS là điểm tham chiếu hữu ích, nhưng không phải lúc nào cũng đạt hiệu năng cao nhất.

### 8.2. SSTF (Shortest Seek Time First)

SSTF chọn request có vị trí gần đầu đọc hiện tại nhất, nhằm giảm tổng khoảng di chuyển của đầu đọc HDD.

Ví dụ, đầu đọc đang ở cylinder 50 và có request tại 20, 52, 90. SSTF chọn 52 trước vì gần nhất.

Ưu điểm:

- Giảm seek distance trung bình so với FCFS trong nhiều workload.
- Có thể tăng throughput HDD.

Hạn chế:

- Request ở xa có thể bị chờ rất lâu nếu liên tục có request gần hơn.
- Không bảo đảm fairness.
- Khái niệm seek distance không áp dụng trực tiếp cho SSD như với HDD cơ học.

### 8.3. SCAN (Elevator algorithm)

SCAN di chuyển đầu đọc theo một hướng, phục vụ các request gặp trên đường đi. Khi đến cuối vùng, nó đổi hướng và tiếp tục.

    Cylinder: 0 ------------------------ 199
                         Head ->
    Requests:      20   55   80      140  180

    Hướng đi:      0 -> 20 -> 55 -> 80 -> 140 -> 180 -> 199
    Sau đó đảo chiều để phục vụ các request còn lại.

SCAN thường được gọi là elevator algorithm vì chuyển động giống thang máy đi qua các tầng.

Ưu điểm:

- Giảm seek so với thứ tự đến ngẫu nhiên.
- Tránh một số trường hợp starvation của SSTF.
- Có hành vi dễ dự đoán hơn khi tải ổn định.

Hạn chế:

- Request vừa đến ngay sau khi đầu đọc đi qua vị trí có thể phải chờ gần hết một lượt.
- Di chuyển đến tận cuối vùng có thể không cần thiết nếu không có request ở đó.

### 8.4. C-SCAN (Circular SCAN)

C-SCAN chỉ phục vụ request theo một hướng. Khi đến cuối vùng, đầu đọc quay về đầu vùng rồi tiếp tục cùng hướng.

Ưu điểm:

- Thời gian chờ có thể đồng đều hơn theo vị trí so với SCAN trong một số mô hình.
- Tránh việc một vùng được ưu tiên liên tục do đổi hướng.

Hạn chế:

- Hành trình quay về có thể không phục vụ request.
- Chi phí chuyển động phụ thuộc phân bố request và hình học HDD.

### 8.5. LOOK và C-LOOK

LOOK giống SCAN nhưng chỉ đi đến request cuối cùng đang chờ theo hướng hiện tại rồi đảo chiều, thay vì đi đến tận biên vật lý.

C-LOOK giống C-SCAN nhưng chỉ quay về vị trí request xa nhất ở đầu kia, không đi hết vùng nếu không có request.

Các thuật toán SCAN/LOOK là mô hình giáo trình cho HDD. Firmware HDD thực tế có thể dùng thuật toán phức tạp hơn và có thêm thông tin về cache, geometry và command.

## 9. Deadline scheduling và fairness

Một scheduler có thể ưu tiên throughput nhưng làm một số request chờ lâu. Với workload tương tác hoặc nhiều tenant, cần quan tâm đến thời gian chờ tối đa và fairness.

### 9.1. Deadline scheduler

Deadline scheduler gắn thời hạn hoặc giới hạn thời gian chờ cho request. Nó có thể gom và sắp xếp request theo sector để tăng hiệu quả, đồng thời bảo đảm request đã chờ lâu được phục vụ trước khi vượt ngưỡng.

Một mô hình khái niệm:

- Duy trì hàng đợi theo vị trí sector để dễ sắp xếp.
- Theo dõi thời điểm request đến.
- Ưu tiên phục vụ request có deadline gần hoặc đã chờ lâu.
- Xen kẽ đọc và ghi để tránh một nhóm bị đói.

Deadline không nhất thiết có nghĩa request hoàn tất trước một thời điểm tuyệt đối. Nó thường là chính sách giới hạn thời gian chờ hoặc ưu tiên trong scheduler, không phải hệ thống hard real-time.

### 9.2. Read và write fairness

Một workload writeback lớn có thể tạo nhiều write request, trong khi ứng dụng tương tác cần read nhỏ có latency thấp. Scheduler có thể ưu tiên đọc hoặc giới hạn thời gian write batch để tránh read starvation.

Nếu ưu tiên read quá mạnh, write có thể bị trì hoãn và dirty page tích tụ. Cần cân bằng:

- Read latency.
- Write throughput.
- Thời gian chờ của request cũ.
- Dung lượng writeback và cache dirty.
- Yêu cầu durability.

### 9.3. Fairness giữa process hoặc cgroup

Nhiều tiến trình có thể cùng dùng một thiết bị. Nếu một tiến trình gửi queue rất sâu, nó có thể chiếm phần lớn queue và làm tiến trình khác chờ.

Scheduler hoặc cơ chế control I/O có thể phân phối thời gian/tài nguyên theo process, cgroup hoặc lớp I/O. Fairness có thể được đo theo IOPS, bandwidth, latency hoặc share; chọn metric nào phụ thuộc mục tiêu.

## 10. Vì sao thuật toán HDD không chuyển nguyên xi sang SSD?

SSTF, SCAN và C-SCAN được thiết kế quanh chi phí seek cơ học của HDD. SSD không có đầu đọc di chuyển trên cylinder, nên việc sắp xếp theo sector không mang lại cùng lợi ích.

SSD vẫn có nội bộ phức tạp:

- Logical block address được ánh xạ qua Flash Translation Layer (FTL).
- NAND được chia thành channel, die, plane và block/page.
- Ghi có thể cần garbage collection và wear leveling.
- Controller có thể xử lý nhiều command song song.
- Một số request có thể tranh chấp cùng channel hoặc die.

Scheduler ở host không nhất thiết biết mapping vật lý trong FTL. Nó cần cân bằng fairness, latency, queueing và request merging mà không giả định sector gần nhau luôn nằm cạnh nhau trên NAND.

## 11. Multi-Queue Block I/O trong Linux

Linux có block layer hỗ trợ kiến trúc multi-queue, thường được gọi là blk-mq. Mục tiêu là giảm contention trong đường gửi I/O và tận dụng nhiều CPU core cùng nhiều hardware queue của thiết bị.

### 11.1. Vì sao cần multi-queue?

Trong hệ thống nhiều core, một hàng đợi dùng chung có thể trở thành điểm tranh chấp:

- Nhiều CPU cùng khóa để đưa request vào một queue.
- Nhiều worker tranh quyền lấy request.
- Một luồng xử lý queue có thể trở thành bottleneck.
- Thiết bị NVMe có nhiều hardware queue nhưng host không khai thác được song song nếu chỉ dùng một đường gửi lệnh.

blk-mq tổ chức nhiều software submission queue và ánh xạ chúng đến một hoặc nhiều hardware dispatch queue tùy driver/device.

### 11.2. Software queue và hardware queue

Mô hình khái quát:

    CPU 0 --> Software queue 0 --+
    CPU 1 --> Software queue 1 --+--> Hardware queue 0 --> Device
    CPU 2 --> Software queue 2 --+--> Hardware queue 1 --> Device
    CPU 3 --> Software queue 3 --+

Ánh xạ thực tế phụ thuộc số CPU, số hardware queue, driver và topology. Nhiều software queue có thể ánh xạ vào ít hardware queue hơn; một hardware queue có thể phục vụ nhiều CPU.

### 11.3. Lợi ích

- Giảm tranh chấp khóa giữa CPU core.
- Tăng khả năng submit I/O song song.
- Tận dụng multi-queue của NVMe.
- Cải thiện scalability khi số CPU và số I/O worker tăng.
- Hỗ trợ affinity giữa CPU và queue để giảm chi phí di chuyển dữ liệu hoặc xử lý completion.

### 11.4. Multi-queue không loại bỏ mọi queue

blk-mq vẫn có queue, giới hạn request và scheduler. Controller và thiết bị cũng có queue nội bộ. Multi-queue thay đổi cách tổ chức và phân phối request, không làm hệ thống không còn queueing.

## 12. Các I/O scheduler thường gặp trong Linux

Scheduler khả dụng phụ thuộc phiên bản kernel, cấu hình build, loại block device và driver. Không phải mọi máy đều có tất cả scheduler.

### 12.1. none

none không áp dụng một I/O scheduling policy phức tạp trong block layer. Request được dispatch theo đường đi và thứ tự mà tầng trên/driver đưa đến.

Điều này không có nghĩa thiết bị không lập lịch. Controller và firmware vẫn có thể sắp xếp hoặc thực hiện nhiều command theo cách riêng.

none có thể phù hợp với thiết bị nhanh, multi-queue như NVMe khi chi phí scheduler host không đem lại lợi ích rõ ràng hoặc khi workload/driver đã quản lý queue phù hợp.

### 12.2. mq-deadline

mq-deadline là scheduler cho block multi-queue. Nó cố gắng giữ hiệu quả sắp xếp request, đồng thời kiểm soát thời gian chờ bằng deadline cho các nhóm request, thường phân biệt read và write.

Đặc điểm khái quát:

- Có thể sắp xếp request theo sector để tăng locality.
- Theo dõi tuổi hoặc deadline của request.
- Tránh để read hoặc write bị trì hoãn quá lâu.
- Có thể batch request để giảm overhead.

mq-deadline có thể hữu ích khi cần giới hạn starvation và cân bằng latency/read-write trên thiết bị block. Nó không phải hard real-time scheduler.

### 12.3. Kyber

Kyber là scheduler multi-queue hướng đến kiểm soát latency. Nó sử dụng cơ chế điều tiết số request đang outstanding theo các lớp I/O và mục tiêu latency.

Ý tưởng là giữ đủ request để khai thác thiết bị nhưng tránh đẩy queue sâu đến mức latency tăng quá cao. Khả năng và chi tiết cấu hình phụ thuộc kernel.

### 12.4. BFQ (Budget Fair Queueing)

BFQ tập trung vào fairness và phân bổ băng thông giữa các tiến trình hoặc nhóm I/O. Scheduler có thể cấp budget cho từng queue để một tiến trình gửi quá nhiều request không chiếm hết thiết bị.

BFQ thường được quan tâm trên desktop hoặc workload có nhiều tiến trình cạnh tranh, nơi khả năng phản hồi tương tác quan trọng. Mức phù hợp tùy thiết bị và kernel; không phải mọi thiết bị NVMe đều cần BFQ.

### 12.5. CFQ và lịch sử

CFQ (Completely Fair Queuing) là scheduler Linux cũ, từng được dùng để chia sẻ công bằng I/O giữa process. Nó thuộc kiến trúc block layer cũ và không còn là lựa chọn mặc định trên nhiều kernel hiện đại dùng blk-mq.

Khi đọc tài liệu hoặc cấu hình cũ, cần phân biệt CFQ với BFQ. BFQ là scheduler khác, có thiết kế và đường triển khai riêng.

### 12.6. So sánh khái quát

| Scheduler | Trọng tâm | Có thể phù hợp khi |
|---|---|---|
| none | Giảm scheduling overhead ở host | Thiết bị nhanh, driver/device xử lý queue tốt |
| mq-deadline | Deadline, giảm starvation, sắp xếp request | Cần cân bằng read/write và giới hạn thời gian chờ |
| kyber | Điều tiết queue theo latency target | Workload cần kiểm soát latency trên thiết bị multi-queue |
| BFQ | Fairness và phân bổ budget | Nhiều process cạnh tranh, cần responsiveness |
| CFQ | Scheduler công bằng đời cũ | Chủ yếu gặp trong tài liệu/kernel cũ |

Không có scheduler tốt nhất cho mọi workload. Cần đo trên thiết bị và kernel thực tế, với read/write mix, request size và QD giống môi trường triển khai.

## 13. Quan sát và thay đổi scheduler trên Linux

Linux thường cung cấp danh sách scheduler qua sysfs. Ví dụ:

~~~sh
cat /sys/block/nvme0n1/queue/scheduler
~~~

Kết quả có thể hiển thị scheduler đang hoạt động trong dấu ngoặc vuông:

~~~text
[none] mq-deadline kyber bfq
~~~

Danh sách chỉ là ví dụ. Thiết bị khác có thể có lựa chọn khác hoặc chỉ có một scheduler.

Có thể thay đổi scheduler bằng cách ghi tên scheduler vào file tương ứng, nếu kernel và quyền hệ thống cho phép:

~~~sh
echo mq-deadline | sudo tee /sys/block/sda/queue/scheduler
~~~

Lệnh minh họa có thể thay đổi hành vi I/O ngay trên thiết bị. Chỉ thử trong môi trường lab hoặc sau khi đánh giá tác động; không thay đổi tùy tiện trên production vì có thể làm latency/throughput xấu đi hoặc ảnh hưởng workload đang chạy.

### 13.1. Một số queue parameter

Tùy thiết bị và kernel, sysfs có thể cung cấp:

- nr_requests: giới hạn hoặc tham số số request được quản lý trong một số queue.
- max_sectors_kb: giới hạn kích thước request theo đơn vị sector/kilobyte ở một tầng.
- read_ahead_kb: kích thước read-ahead cho block device.
- nomerges: điều khiển một số dạng request merging.
- rq_affinity: ảnh hưởng cách gắn xử lý completion với CPU.

Ý nghĩa chính xác và phạm vi áp dụng có thể thay đổi theo kernel. Không nên chỉnh các tham số này nếu chưa biết driver, thiết bị và tầng queue mà chúng tác động.

## 14. Queue depth và NVMe multi-queue

NVMe định nghĩa submission queue (SQ) và completion queue (CQ). Host đặt command vào SQ rồi thông báo cho controller qua doorbell. Controller xử lý lệnh và đặt completion vào CQ.

    Host memory
    +--------------------+
    | Submission Queue   | -- doorbell --> Controller
    +--------------------+                    |
                                               v
                                         NAND / media
                                               |
    +--------------------+                    |
    | Completion Queue   | <-- completion ----+
    +--------------------+

### 14.1. Submission queue

SQ chứa các command descriptor do host chuẩn bị. Mỗi command có thông tin như opcode, namespace, logical block address và số block, cùng các trường cần thiết khác.

### 14.2. Completion queue

Controller ghi completion entry khi command hoàn tất hoặc gặp trạng thái cần thông báo. Host xử lý completion rồi giải phóng slot để dùng lại.

### 14.3. Nhiều queue và CPU affinity

NVMe có thể hỗ trợ nhiều I/O queue để các CPU core submit và nhận completion độc lập hơn. Driver thường ánh xạ CPU hoặc hardware context đến queue theo topology.

Điều này giảm contention so với một queue dùng chung, nhưng số queue và độ sâu mỗi queue vẫn cần phù hợp với controller, CPU và workload.

### 14.4. Interrupt và polling

Completion có thể được báo qua interrupt, chẳng hạn MSI-X, hoặc được host polling trong một số chế độ.

- Interrupt giúp CPU không phải liên tục kiểm tra queue khi I/O thưa.
- Polling có thể giảm độ trễ thông báo trong workload liên tục nhưng tiêu thụ CPU.
- Polling không miễn phí; nếu QD thấp hoặc I/O ít, CPU có thể bận kiểm tra mà không có completion mới.

Lựa chọn phụ thuộc latency target, CPU budget và mức tải.

## 15. Đồng bộ, bất đồng bộ và tạo concurrency ở tầng ứng dụng

Queue depth chỉ có thể tăng nếu ứng dụng hoặc runtime tạo được nhiều I/O outstanding. Cách gọi API ảnh hưởng trực tiếp đến mức concurrency.

### 15.1. Synchronous I/O

Với I/O đồng bộ, luồng gọi thường chờ kết quả thao tác trước khi tiếp tục:

    submit read A
         |
         v
      wait A
         |
         v
    submit read B
         |
         v
      wait B

Một luồng gọi theo cách này thường chỉ có một request outstanding tại một thời điểm. Nhiều thread đồng bộ có thể tạo concurrency, nhưng sẽ tăng số thread và chi phí scheduling.

### 15.2. Asynchronous I/O

Với I/O bất đồng bộ, ứng dụng submit một hoặc nhiều request rồi tiếp tục công việc khác. Khi request hoàn tất, ứng dụng nhận completion qua event, callback hoặc completion queue.

    submit A ----+
    submit B ----+----> I/O engine / kernel / device
    submit C ----+                 |
                                  v
                         completion A/B/C

Async I/O giúp một thread duy trì nhiều request outstanding mà không cần tạo một thread cho mỗi request.

### 15.3. io_uring và Linux AIO

Linux cung cấp nhiều cơ chế asynchronous I/O, trong đó có Linux AIO và io_uring. io_uring dùng submission queue và completion queue giữa ứng dụng với kernel để submit thao tác và nhận kết quả.

io_uring có thể giảm syscall và hỗ trợ batching, nhưng hiệu quả phụ thuộc loại I/O, kernel version, file system, direct/buffered I/O và cách ứng dụng sử dụng API. Không nên giả định mọi thao tác được thực hiện hoàn toàn không cần vào kernel hoặc mọi I/O đều có cùng semantics.

### 15.4. Queue depth trong fio

Trong fio, tham số iodepth đặt mục tiêu số I/O outstanding cho mỗi job. Hiệu quả của tham số phụ thuộc ioengine:

- Một số engine đồng bộ không thể duy trì nhiều request outstanding trong một job, dù iodepth được đặt lớn.
- Các engine bất đồng bộ như io_uring hoặc libaio có thể duy trì nhiều request hơn nếu hệ thống hỗ trợ.
- Tổng QD có thể gần bằng iodepth nhân số job, nhưng request merging, giới hạn driver và scheduling làm QD ở thiết bị khác đi.

Khi benchmark, cần đọc báo cáo fio để kiểm tra mức độ queue depth thực tế, không chỉ nhìn tham số đã cấu hình.

## 16. Batching và submission/completion amortization

Batching gom nhiều thao tác vào một đợt submit hoặc completion. Mục tiêu là giảm overhead cố định cho mỗi thao tác.

Ví dụ, thay vì gọi submit một lần cho từng request:

    submit(R1)
    submit(R2)
    submit(R3)
    submit(R4)

Ứng dụng có thể gom:

    submit_batch(R1, R2, R3, R4)

Nếu API hỗ trợ, một lần gọi có thể submit nhiều request. Tuy nhiên, các request vẫn có thể là command riêng ở thiết bị.

### 16.1. Lợi ích

- Giảm số lần system call hoặc chuyển chế độ.
- Giảm chi phí thức dậy và xử lý event.
- Tăng số I/O outstanding.
- Tận dụng DMA và queue của controller.
- Giảm overhead trên mỗi I/O khi request nhỏ.

### 16.2. Đánh đổi latency

Ứng dụng có thể chờ đủ một batch trước khi submit. Nếu batch size quá lớn hoặc timeout gom batch quá dài, request đầu tiên phải chờ lâu hơn.

Với hệ thống tương tác, batch nhỏ hoặc flush theo thời gian có thể giữ latency thấp. Với xử lý nền throughput cao, batch lớn hơn có thể hiệu quả.

### 16.3. Batching và merging ở đâu?

Batching thường do ứng dụng, runtime hoặc API submit điều phối. Merging có thể xảy ra ở block layer hoặc tầng khác khi phát hiện vùng I/O tương thích. Hai cơ chế có thể bổ sung nhau:

1. Ứng dụng submit nhiều request độc lập.
2. Kernel gom chúng thành các batch để xử lý.
3. Block layer gộp các vùng liền kề nếu điều kiện cho phép.
4. Driver gửi command đến thiết bị.

## 17. Backpressure và giới hạn queue

Nếu producer tạo request nhanh hơn thiết bị xử lý trong thời gian dài, queue sẽ tăng. Không có queue depth hữu hạn nào làm thiết bị xử lý vô hạn tải.

**Backpressure** giới hạn tốc độ tạo hoặc submit I/O khi queue đã đầy hoặc latency vượt ngưỡng.

Một số cách:

- Giới hạn số request outstanding trên mỗi worker.
- Dùng semaphore hoặc bounded queue ở ứng dụng.
- Giảm số batch đang in-flight.
- Tạm dừng producer khi completion chậm.
- Áp dụng quota theo process hoặc cgroup.
- Từ chối hoặc trì hoãn công việc nền khi thiết bị quá tải.

### 17.1. Vì sao queue không giới hạn nguy hiểm?

- Bộ nhớ cho request và buffer tăng.
- Latency tăng do request phải chờ lâu.
- Request tương tác bị chặn sau workload nền.
- Hệ thống khó phục hồi sau burst vì backlog còn tồn tại.
- Timeout ở ứng dụng có thể tạo retry, làm queue tăng thêm.

Một queue hữu hạn tạo điểm kiểm soát tải. Khi đầy, producer phải chờ hoặc xử lý lỗi thay vì tiếp tục tăng backlog.

### 17.2. Queueing và tail latency

Latency trung bình có thể trông chấp nhận được trong khi một phần request phải chờ rất lâu. Vì vậy cần theo dõi p95/p99 và queue wait, đặc biệt với dịch vụ có SLO.

Nếu QD cao chỉ làm throughput tăng rất ít nhưng p99 tăng mạnh, có thể nên giảm concurrency hoặc tách workload theo lớp ưu tiên.

## 18. Thứ tự ghi, flush, FUA và durability

I/O scheduler có thể thay đổi thứ tự request để tối ưu, nhưng không được phá vỡ các ràng buộc về thứ tự và độ bền dữ liệu mà ứng dụng/filesystem yêu cầu.

### 18.1. Volatile write cache

Nhiều thiết bị có write cache. Khi lệnh write hoàn tất, dữ liệu có thể mới nằm trong cache dễ mất khi mất điện, chưa được ghi bền vững vào media.

Nếu ứng dụng cần durability, nó cần dùng API và cơ chế đồng bộ phù hợp như fsync/fdatasync hoặc semantics của filesystem/database. Chi tiết phụ thuộc hệ điều hành và thiết bị.

### 18.2. Flush

Flush command yêu cầu thiết bị đẩy dữ liệu trong volatile write cache xuống vùng lưu trữ bền vững theo hợp đồng của thiết bị. Filesystem hoặc block layer có thể phát flush ở những điểm cần bảo đảm thứ tự dữ liệu.

Flush có thể làm giảm throughput vì thiết bị phải hoàn tất một nhóm ghi trước khi xác nhận. Không nên bỏ flush chỉ để tăng benchmark nếu ứng dụng cần bảo đảm dữ liệu.

### 18.3. FUA (Force Unit Access)

FUA là thuộc tính hoặc cơ chế yêu cầu ghi dữ liệu đến media bền vững trước khi command được báo hoàn tất, theo semantics của giao thức/thiết bị hỗ trợ.

Flush và FUA có cách sử dụng khác nhau. Filesystem/driver quyết định cách ánh xạ yêu cầu durability sang command cụ thể.

### 18.4. Barrier và ordering

Một số thao tác cần bảo đảm thứ tự: dữ liệu phải được ghi trước metadata hoặc commit record. Kernel và thiết bị có cơ chế ordering, flush hoặc FUA để bảo vệ ranh giới đó.

Scheduler không thể tùy ý đảo thứ tự qua các ràng buộc ordering này. Tối ưu I/O phải bảo toàn semantics về dữ liệu, không chỉ tối đa IOPS.

## 19. Writeback, dirty pages và I/O burst

Với buffered write, ứng dụng có thể ghi dữ liệu vào page cache và nhận kết quả trước khi dữ liệu được ghi xuống thiết bị. Kernel đánh dấu trang dirty rồi ghi lại sau theo chính sách writeback.

Điều này tạo ra hai tốc độ khác nhau:

- Tốc độ ứng dụng đưa dữ liệu vào page cache.
- Tốc độ thiết bị ghi dữ liệu bền vững xuống storage.

Nếu ứng dụng ghi nhanh hơn tốc độ writeback trong thời gian dài, dirty pages tích tụ. Kernel có thể throttling tiến trình ghi để điều tiết tốc độ.

### 19.1. Writeback batching

Kernel có thể gom nhiều dirty page thành các request lớn hơn hoặc nhóm request theo vùng dữ liệu. Điều này giảm overhead và cải thiện sequential write.

### 19.2. Burst và latency

Một đợt writeback lớn có thể chiếm queue và làm read latency tăng. I/O scheduler, cgroup control và writeback policy có thể giúp cân bằng, nhưng cấu hình phụ thuộc workload.

Benchmark write cần phân biệt:

- Thời gian write system call hoàn tất.
- Thời gian dữ liệu được đẩy khỏi page cache.
- Thời gian flush/fsync hoàn tất và durability được xác nhận.

Ba phép đo này trả lời các câu hỏi hiệu năng khác nhau.

## 20. Đo hiệu năng I/O

Không nên chỉ nhìn một con số IOPS. Cần đo cả throughput, latency, queue depth và tỷ lệ lỗi trong cùng workload.

### 20.1. IOPS

IOPS là số I/O operation hoàn tất mỗi giây. IOPS phụ thuộc:

- Request size.
- Random hay sequential.
- Read/write mix.
- Queue depth.
- Số job và mức concurrency.
- Direct hay buffered I/O.
- Cache state và semantics durability.

Một thiết bị có thể đạt IOPS cao với request 4 KiB nhưng throughput thấp hơn workload request 1 MiB.

### 20.2. Throughput

Throughput đo lượng dữ liệu đọc/ghi mỗi giây. Nó hữu ích với streaming workload, backup, media processing và sequential transfer.

Khi so sánh, cần nêu đơn vị rõ ràng:

- MB/s theo hệ thập phân: 1 MB = 1.000.000 byte.
- MiB/s theo hệ nhị phân: 1 MiB = 1.048.576 byte.

Một số công cụ dùng MB/s nhưng cách hiển thị có thể khác. Tránh so sánh số liệu nếu đơn vị không thống nhất.

### 20.3. Latency

Latency là thời gian từ lúc request được phát ra tại điểm đo đến khi hoàn tất tại điểm đo đó. Các tầng khác nhau có thể có latency khác nhau:

- Application latency: thời gian ứng dụng chờ API.
- Filesystem/block latency: thời gian yêu cầu đi qua kernel/block layer.
- Device service latency: thời gian thiết bị xử lý command theo cách công cụ đo.

Latency cần được báo cáo bằng phân vị:

- p50: một nửa request có latency không vượt giá trị này.
- p95: 95% request có latency không vượt giá trị này.
- p99: 99% request có latency không vượt giá trị này.
- Maximum: request chậm nhất trong mẫu, rất nhạy với outlier.

Latency trung bình có thể che giấu một nhóm nhỏ request rất chậm. Với dịch vụ tương tác, p95/p99 thường quan trọng hơn average.

### 20.4. Queue depth và queue wait

QD trung bình cho biết mức concurrency của hệ thống. Queue wait cho biết request chờ bao lâu trước khi được thiết bị hoặc tầng tiếp theo xử lý.

Nếu QD tăng nhưng throughput gần như không đổi, còn latency tăng, hệ thống có thể đã bão hòa. Nếu QD thấp và throughput thấp, ứng dụng có thể chưa tạo đủ concurrency hoặc workload phụ thuộc tuần tự.

### 20.5. Utilization

%util trong một số công cụ Linux biểu thị khoảng thời gian thiết bị có I/O đang hoạt động theo định nghĩa của công cụ/kernel. Trên thiết bị multi-queue hoặc NVMe, %util gần 100% không nhất thiết có nghĩa toàn bộ năng lực thiết bị đã bão hòa.

Nên kết hợp utilization với IOPS, throughput, await/latency, queue size và hardware counters nếu có.

## 21. Công cụ quan sát trên Linux

### 21.1. iostat

Lệnh:

~~~sh
iostat -x 1
~~~

Một số trường thường quan tâm:

- r/s, w/s: số read/write request mỗi giây theo cách công cụ tổng hợp.
- rkB/s, wkB/s: lượng dữ liệu đọc/ghi mỗi giây.
- await: thời gian chờ trung bình của request theo định nghĩa iostat.
- aqu-sz: độ dài hàng đợi trung bình trong khoảng đo.
- %util: thời gian thiết bị có I/O hoạt động theo định nghĩa công cụ.

Tên cột và ý nghĩa chi tiết phụ thuộc phiên bản sysstat và kernel. Với NVMe multi-queue, không nên diễn giải %util như tỷ lệ bão hòa chính xác duy nhất.

### 21.2. /proc/diskstats

~~~sh
cat /proc/diskstats
~~~

Kernel xuất số liệu I/O theo block device. Các trường bao gồm số lần đọc/ghi hoàn tất, sector, thời gian I/O và một số số liệu queueing. Cần đọc tài liệu kernel tương ứng để giải mã đúng thứ tự trường.

### 21.3. fio

fio là công cụ tạo workload I/O có thể cấu hình request size, read/write mix, access pattern, job count, engine và queue depth.

Ví dụ benchmark đọc ngẫu nhiên 4 KiB trên một file thử nghiệm đã được tạo sẵn:

~~~sh
fio --name=randread-q16 \
  --filename=./fio-testfile \
  --size=1G \
  --rw=randread \
  --bs=4k \
  --ioengine=io_uring \
  --direct=1 \
  --iodepth=16 \
  --numjobs=1 \
  --runtime=60 \
  --time_based \
  --group_reporting
~~~

Trong ví dụ:

- randread tạo truy cập đọc ngẫu nhiên.
- bs=4k chọn block size 4 KiB.
- io_uring yêu cầu engine bất đồng bộ trên Linux có hỗ trợ.
- direct=1 dùng direct I/O, tránh page cache theo điều kiện O_DIRECT của filesystem.
- iodepth=16 đặt mục tiêu 16 I/O outstanding cho job.
- runtime=60 chạy workload theo thời gian.

Nếu io_uring không khả dụng, cần chọn engine được hệ thống hỗ trợ và ghi rõ engine khi so sánh. Với engine đồng bộ, tăng iodepth có thể không tạo concurrency như mong muốn.

### 21.4. Tạo file thử nghiệm an toàn

Nếu chưa có file thử nghiệm, có thể tạo một file riêng trong thư mục lab bằng fio:

~~~sh
fio --name=prepare-testfile \
  --filename=./fio-testfile \
  --size=1G \
  --rw=write \
  --bs=1M \
  --ioengine=io_uring \
  --direct=1 \
  --iodepth=8 \
  --numjobs=1 \
  --group_reporting
~~~

Lệnh trên ghi vào file fio-testfile trong thư mục hiện tại và có thể thay thế nội dung file cùng tên. Chỉ dùng trong thư mục thử nghiệm có thể xóa bỏ. Không thay filename thành thiết bị block như /dev/sda hoặc /dev/nvme0n1; ghi trực tiếp vào thiết bị có thể phá hủy filesystem và dữ liệu.

### 21.5. Sweep queue depth

Có thể chạy cùng workload với QD 1, 2, 4, 8, 16 và 32, giữ nguyên các tham số khác:

~~~sh
fio --name=randread-q1  --filename=./fio-testfile --size=1G --rw=randread --bs=4k --ioengine=io_uring --direct=1 --iodepth=1  --numjobs=1 --runtime=60 --time_based --group_reporting
fio --name=randread-q4  --filename=./fio-testfile --size=1G --rw=randread --bs=4k --ioengine=io_uring --direct=1 --iodepth=4  --numjobs=1 --runtime=60 --time_based --group_reporting
fio --name=randread-q16 --filename=./fio-testfile --size=1G --rw=randread --bs=4k --ioengine=io_uring --direct=1 --iodepth=16 --numjobs=1 --runtime=60 --time_based --group_reporting
fio --name=randread-q32 --filename=./fio-testfile --size=1G --rw=randread --bs=4k --ioengine=io_uring --direct=1 --iodepth=32 --numjobs=1 --runtime=60 --time_based --group_reporting
~~~

Đây là các cấu hình minh họa, không phải khuyến nghị dùng QD 32. Cần kiểm tra QD thực tế trong báo cáo fio và không thay đổi đồng thời block size, job count hoặc engine trong cùng phép so sánh.

### 21.6. Latency log và JSON

fio có thể xuất kết quả JSON hoặc histogram latency để phân tích:

~~~sh
fio --name=randread \
  --filename=./fio-testfile \
  --size=1G \
  --rw=randread \
  --bs=4k \
  --ioengine=io_uring \
  --direct=1 \
  --iodepth=16 \
  --numjobs=1 \
  --runtime=60 \
  --time_based \
  --group_reporting \
  --output-format=json \
  --output=randread-q16.json
~~~

Khi lưu output, dùng tên file khác nhau cho từng cấu hình để không ghi đè kết quả cần so sánh.

## 22. Thiết kế benchmark có kiểm soát

Benchmark I/O dễ bị sai lệch bởi cache, writeback, queue depth thực tế và tải nền. Một quy trình nên gồm:

1. Ghi rõ thiết bị, filesystem, kernel, driver, firmware và dung lượng còn trống.
2. Chọn workload đại diện cho ứng dụng thật.
3. Xác định buffered hay direct I/O.
4. Chọn block size và random/sequential pattern.
5. Xác định read/write mix và yêu cầu durability.
6. Chạy warm-up hoặc chuẩn bị dữ liệu theo cùng một quy trình.
7. Thay đổi một yếu tố mỗi lần, chẳng hạn queue depth.
8. Đo đủ lâu để thiết bị đạt trạng thái ổn định.
9. Lặp nhiều lần và so sánh median, p95/p99.
10. Ghi throughput, IOPS, latency, QD và utilization cùng nhau.
11. Kiểm tra CPU utilization, context switch và memory pressure.
12. Lưu cấu hình benchmark và kết quả để có thể lặp lại.

### 22.1. Buffered I/O và direct I/O

Buffered I/O có thể hoàn tất đọc từ page cache mà không chạm thiết bị, hoặc ghi vào page cache trước khi writeback. Nó phản ánh đường đi ứng dụng thực tế trong nhiều trường hợp, nhưng không phải lúc nào cũng đo riêng storage.

Direct I/O thường bỏ qua page cache, nhưng vẫn đi qua filesystem/block layer và có yêu cầu alignment. Nó không đồng nghĩa bypass mọi cache của controller hoặc thiết bị.

Hai chế độ trả lời câu hỏi khác nhau. Chọn theo mục tiêu benchmark và ghi rõ chế độ.

### 22.2. Cache state và dữ liệu thử nghiệm

Nếu dữ liệu nhỏ hơn RAM, benchmark buffered read có thể đo chủ yếu page cache sau lần chạy đầu. Nếu muốn đo thiết bị, phải thiết kế working set và chế độ I/O phù hợp.

Không dùng lệnh xóa cache hệ thống trên máy đang phục vụ người dùng chỉ để làm benchmark. Hãy dùng môi trường lab hoặc direct I/O nếu mục tiêu phù hợp.

### 22.3. Kiểm tra write durability

Nếu workload thật gọi fsync hoặc yêu cầu commit bền vững, benchmark phải mô phỏng semantics đó. Một phép đo write không flush có thể báo throughput cao nhưng không đo thời điểm dữ liệu bền vững.

## 23. Diễn giải kết quả queue depth

| Kết quả quan sát | Giả thuyết cần kiểm tra |
|---|---|
| QD tăng, IOPS tăng, latency gần ổn định | Thiết bị đang khai thác thêm song song |
| QD tăng, IOPS gần như không đổi, latency tăng | Thiết bị hoặc đường I/O đã bão hòa |
| QD cấu hình cao nhưng QD thực tế thấp | Engine đồng bộ, dependency hoặc giới hạn tầng dưới |
| Sequential throughput cao hơn random | Locality, request size và merge có lợi |
| QD cao làm p99 tăng mạnh | Queue wait và tail latency tăng |
| Nhiều job tăng IOPS nhưng một job không tăng | Cần thêm concurrency hoặc ứng dụng chưa submit đủ I/O |
| CPU cao nhưng thiết bị chưa bận | Overhead submit/completion, copy, filesystem hoặc lock contention |
| Thiết bị bận nhưng throughput thấp | Request nhỏ, random, media bottleneck hoặc write amplification |

Các mẫu này tạo giả thuyết chẩn đoán, không tự chứng minh nguyên nhân. Cần kết hợp metrics ở tầng ứng dụng, kernel và thiết bị.

## 24. Ví dụ tính queue depth theo mục tiêu

Giả sử một workload có latency trung bình 2 ms và mục tiêu throughput 15.000 IOPS. Theo Little's Law:

\[
QD_{\text{average}} \approx 15{,}000 \times 0.002 = 30
\]

Trong trạng thái ổn định, hệ thống cần trung bình khoảng 30 I/O outstanding trên cùng phạm vi đo để duy trì mức throughput và latency đó.

Ví dụ khác, nếu QD trung bình đo được là 16 và latency trung bình là 4 ms:

\[
IOPS \approx \frac{16}{0.004} = 4{,}000
\]

### 24.1. Không dùng công thức để đặt QD mù quáng

Little's Law mô tả quan hệ của một hệ thống đang vận hành ổn định. Nó không nói rằng tăng QD lên 30 sẽ tự động tạo ra 15.000 IOPS với latency 2 ms.

Nếu thiết bị chỉ xử lý được 8.000 IOPS ở workload đó, thêm request sẽ làm queue wait tăng. Khi đó throughput không đạt mục tiêu nhưng latency lại xấu hơn.

Hãy dùng công thức để kiểm tra tính nhất quán giữa QD, IOPS và latency đã đo; dùng benchmark để tìm điểm vận hành thực tế.

## 25. Ví dụ lập lịch request trên HDD

Giả sử đầu đọc HDD đang ở cylinder 50 và các request đang chờ tại:

    82, 170, 43, 140, 24, 16, 190

### 25.1. FCFS

FCFS phục vụ theo thứ tự đến:

    50 -> 82 -> 170 -> 43 -> 140 -> 24 -> 16 -> 190

Tổng seek distance trong mô hình cylinder đơn giản:

\[
32 + 88 + 127 + 97 + 116 + 8 + 174 = 642
\]

### 25.2. SSTF

SSTF luôn chọn request gần đầu đọc hiện tại nhất:

    50 -> 43 -> 24 -> 16 -> 82 -> 140 -> 170 -> 190

Tổng seek distance:

\[
7 + 19 + 8 + 66 + 58 + 30 + 20 = 208
\]

Trong ví dụ này, SSTF giảm tổng seek distance đáng kể so với FCFS. Nhưng nếu liên tục có request gần đầu đọc, request ở cylinder xa có thể bị trì hoãn lâu.

### 25.3. SCAN

Giả sử đầu đọc đang đi theo hướng tăng cylinder và vùng đĩa được mô hình hóa từ 0 đến 199. SCAN phục vụ các request phía trước, đi đến biên rồi đảo chiều:

    50 -> 82 -> 140 -> 170 -> 190 -> 199
       -> 43 -> 24 -> 16

Tổng quãng đường trong mô hình này là 332 cylinder. Kết quả phụ thuộc hướng ban đầu và biên đĩa được giả định.

### 25.4. Giới hạn của ví dụ

Các phép tính trên dùng cylinder như một trục tuyến tính để minh họa. HDD hiện đại có logical block addressing, firmware remapping, cache và geometry nội bộ không nhất thiết công khai. Thuật toán thực tế có thể dùng thông tin khác với cylinder vật lý trong mô hình giáo trình.

## 26. Chọn queue depth và scheduler theo workload

| Workload | Đặc điểm | Điều cần ưu tiên |
|---|---|---|
| Desktop tương tác | Nhiều request nhỏ, latency nhạy | p95/p99, fairness, tránh queue sâu |
| Database OLTP | Random I/O nhỏ, nhiều request độc lập | IOPS, tail latency, durability và concurrency |
| Data warehouse | Sequential scan lớn | Throughput, request size và read-ahead |
| Backup/restore | Luồng đọc/ghi dài, throughput cao | Batch, sequential merging và giới hạn ảnh hưởng workload khác |
| VM host nhiều guest | Nhiều queue cạnh tranh | Fairness giữa VM, latency isolation và quota |
| Log writer | Ghi tuần tự, cần commit bền vững | Batching có kiểm soát, flush/FUA và latency commit |
| HDD nhiều process | Seek cơ học và request phân tán | Sắp xếp request, fairness và hạn chế starvation |
| NVMe multi-tenant | Nhiều core và nhiều queue | Multi-queue, CPU affinity, QD phù hợp và tail latency |

### 26.1. Database OLTP

OLTP thường có nhiều thao tác nhỏ, random và phụ thuộc transaction. QD đủ lớn giúp database giữ nhiều request outstanding, nhưng queue quá sâu có thể làm commit latency tăng và transaction giữ lock lâu hơn.

Benchmark cần mô phỏng read/write mix, fsync hoặc durability semantics tương tự cấu hình database thật.

### 26.2. Backup và streaming

Backup thường đọc hoặc ghi tuần tự với request lớn. Request merging và batching có thể tăng throughput, nhưng một job backup có QD quá sâu có thể chiếm thiết bị và làm latency của database hoặc ứng dụng tương tác tăng.

Giới hạn concurrency, I/O priority hoặc chạy backup vào khung giờ phù hợp có thể hữu ích hơn việc tối đa throughput riêng của backup.

### 26.3. Virtualization

Một host có nhiều VM có thể có nhiều hàng đợi ở guest, host filesystem, block layer và thiết bị. Queue depth của guest không bằng queue depth của thiết bị vật lý.

Hypervisor và host cần phân phối I/O giữa VM, tránh một guest gửi quá nhiều request chiếm tài nguyên. Cần quan sát cả latency trong guest và latency ở host.

## 27. Thực hành: tìm điểm queue depth phù hợp

Mục tiêu là đo quan hệ giữa QD, IOPS, throughput và latency trên một file thử nghiệm.

### Phần A — Chuẩn bị

1. Dùng máy lab hoặc thiết bị thử nghiệm không chứa dữ liệu quan trọng.
2. Tạo một file riêng trong thư mục thử nghiệm, không dùng raw block device.
3. Ghi filesystem, kernel, driver, thiết bị và dung lượng trống.
4. Chọn một workload đọc ngẫu nhiên 4 KiB hoặc sequential read 128 KiB.
5. Chọn direct I/O hoặc buffered I/O và giữ nguyên trong toàn bộ lượt so sánh.

### Phần B — Sweep QD

1. Chạy QD 1 để lấy baseline.
2. Chạy QD 2, 4, 8, 16 và 32.
3. Giữ nguyên job count, block size, engine và thời gian chạy.
4. Ghi IOPS, throughput, average latency, p95/p99 và achieved depth.
5. Lặp lại các lượt đo trong điều kiện tải nền tương đương.

### Phần C — So sánh scheduler

Nếu thiết bị và kernel có nhiều scheduler:

1. Ghi scheduler hiện tại.
2. Chạy workload với cấu hình hiện tại.
3. Trong môi trường lab, thử một scheduler khác có sẵn.
4. Giữ nguyên toàn bộ tham số workload.
5. So sánh throughput, latency, fairness và CPU overhead.
6. Khôi phục cấu hình ban đầu sau khi thử.

Không thay scheduler trên hệ thống production chỉ dựa vào kết quả benchmark ngắn.

### Phần D — Quan sát merging

1. Chạy sequential read với block size nhỏ.
2. Quan sát request size hoặc merge counters nếu công cụ/kernel cung cấp.
3. Chạy random read với cùng block size.
4. So sánh mức merge và throughput.
5. Giải thích vì sao các vùng liền kề có nhiều cơ hội gộp hơn.

Mức độ quan sát merging phụ thuộc tracepoint, kernel và công cụ. Không có một metric portable duy nhất trên mọi hệ thống.

### Phần E — Phân tích

Trả lời:

- QD nào bắt đầu làm throughput tăng chậm lại?
- QD nào làm p99 latency vượt mục tiêu?
- QD cấu hình có gần QD thực tế không?
- Sequential và random khác nhau ở merging và request size thế nào?
- Scheduler nào phù hợp với mục tiêu workload?
- Có dấu hiệu CPU, PCIe, memory hoặc thiết bị là bottleneck không?

## 28. Quy trình xử lý khi I/O chậm

Khi một ứng dụng báo I/O chậm, không nên tăng QD ngay. Có thể điều tra theo thứ tự:

1. Xác định thời gian chậm nằm ở ứng dụng, filesystem, block layer hay thiết bị.
2. Kiểm tra cache hit/miss và buffered/direct I/O.
3. Đo IOPS, throughput, average latency và p95/p99.
4. Quan sát queue depth, queue wait và số request outstanding.
5. Kiểm tra request size, random/sequential và read/write mix.
6. Xác định có thể gộp request hay không.
7. Kiểm tra CPU overhead, interrupt, context switch và driver.
8. Kiểm tra device utilization, bandwidth, health và lỗi thiết bị.
9. Xem có workload khác đang chiếm queue hoặc bandwidth không.
10. Thử QD và scheduler trong môi trường kiểm soát, thay đổi từng yếu tố.

Nếu throughput thấp nhưng QD cũng thấp, ứng dụng có thể chưa tạo đủ request hoặc đang chờ dependency. Nếu QD cao, latency cao và throughput không tăng, thiết bị hoặc một tầng trung gian có thể đã bão hòa.

## 29. Những nhầm lẫn thường gặp

- **Queue depth cấu hình không phải queue depth thực tế.** Engine, kernel, driver và thiết bị có thể giới hạn hoặc thay đổi số request outstanding.
- **QD càng cao không phải lúc nào càng nhanh.** Sau saturation, request thường chỉ chờ lâu hơn.
- **IOPS và throughput không giống nhau.** Request size quyết định lượng dữ liệu truyền trên mỗi I/O.
- **Average latency không thể hiện đầy đủ tail latency.** Cần xem p95/p99.
- **Queue depth phải gắn với tầng đo.** QD của ứng dụng không nhất thiết bằng QD của controller.
- **Batching không giống merging.** Batching gom thời điểm submit; merging kết hợp vùng I/O tương thích.
- **Mọi request liền kề không nhất thiết gộp được.** Flags, alignment, giới hạn và ordering có thể ngăn merge.
- **SSTF có thể gây starvation.** Request ở xa có thể liên tục bị bỏ qua.
- **SCAN/LOOK chủ yếu là mô hình HDD.** SSD không có seek cơ học tương tự.
- **NVMe multi-queue không có nghĩa mọi queue luôn đầy.** Ứng dụng, driver và controller quyết định concurrency thực tế.
- **none không có nghĩa thiết bị không lập lịch.** Controller và firmware vẫn có thể sắp xếp command.
- **%util gần 100% không luôn chứng minh NVMe đã bão hòa.** Cần kết hợp throughput, latency và queue metrics.
- **Direct I/O không bypass mọi cache.** Nó chủ yếu tránh page cache theo semantics của nền tảng.
- **Write completion không luôn đồng nghĩa dữ liệu bền vững.** Cần xét write cache, flush, FUA và fsync.
- **Retry có thể làm queue tăng thêm.** Cần giới hạn retry và deadline.
- **Benchmark buffered read có thể đo page cache thay vì storage.** Cần thiết kế working set và I/O mode phù hợp.

## 30. Tự kiểm tra

1. Queue depth là gì? Vì sao cần chỉ rõ queue ở tầng nào?
2. Queue depth cấu hình và queue depth thực tế khác nhau ra sao?
3. Little's Law liên hệ QD, IOPS và latency như thế nào?
4. Vì sao tăng QD có thể tăng throughput lúc đầu nhưng làm latency tăng khi thiết bị bão hòa?
5. IOPS khác throughput như thế nào và request size ảnh hưởng ra sao?
6. HDD, SATA NCQ và NVMe khác nhau về khả năng queueing thế nào?
7. Request merging là gì? Back merge và front merge khác nhau ra sao?
8. Điều kiện nào có thể ngăn hai request liền kề được gộp?
9. Batching khác merging ở điểm nào?
10. FCFS, SSTF, SCAN, C-SCAN và LOOK khác nhau thế nào?
11. Vì sao SSTF có thể gây starvation?
12. Deadline scheduler cân bằng throughput và thời gian chờ ra sao?
13. blk-mq dùng software queue và hardware queue để giải quyết vấn đề nào?
14. none, mq-deadline, kyber và BFQ có mục tiêu khác nhau thế nào?
15. NVMe submission queue và completion queue hoạt động ra sao?
16. Async I/O giúp tạo nhiều I/O outstanding mà không cần một thread cho mỗi request như thế nào?
17. Vì sao queue không giới hạn có thể gây latency tăng và cạn tài nguyên?
18. Flush, FUA và fsync liên quan đến durability thế nào?
19. Vì sao benchmark cần phân biệt buffered I/O và direct I/O?
20. Khi QD tăng nhưng IOPS không tăng còn p99 tăng, nên kiểm tra điều gì?

Khi hoàn thành bài học và thực hành, người học có thể mô tả đường đi của request I/O, giải thích queue depth bằng Little's Law, phân biệt batching với request merging, lựa chọn thuật toán/scheduler theo thiết bị và workload, đồng thời đo IOPS, throughput, latency và queueing để tìm điểm vận hành cân bằng giữa hiệu năng, fairness và độ bền dữ liệu.

