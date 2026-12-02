# IOPS, throughput, latency và giới hạn ở phía instance trên Alibaba Cloud

## 1. Bối cảnh: hiệu năng lưu trữ không chỉ là dung lượng

Trong chương **Lưu trữ khối và tệp** của module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud với ECS, VPC, OSS, cơ sở dữ liệu, container và các dịch vụ tích hợp khác. Khi chọn một ổ đĩa hoặc hệ thống tệp, câu hỏi đầu tiên thường là **cần bao nhiêu GiB/TiB?**. Tuy nhiên, một ổ có đủ dung lượng vẫn có thể làm ứng dụng chậm vì không đáp ứng được **IOPS**, **throughput** hoặc **latency**, hoặc vì **ECS instance giới hạn tốc độ I/O trước khi đĩa đạt mức tối đa**.

Một số tình huống tiêu biểu:

- Một cơ sở dữ liệu trên ECS có hàng nghìn thao tác đọc ngẫu nhiên nhỏ, khiến IOPS hoặc độ trễ trở thành giới hạn chính.
- Một worker xử lý ảnh tải lên OSS và ghi file tạm cần throughput cao cho các luồng ghi/đọc tuần tự.
- Một cụm ECS chia sẻ file qua Apsara File Storage NAS cần tính cả hiệu năng dịch vụ NAS, kết nối mạng và metadata operation.
- Một ứng dụng Spring Boot lưu log vào cloud disk thấy latency tăng khi backup chạy cùng lúc.
- Đội vận hành mua cloud disk với thông số rất cao nhưng chỉ đo được một phần tốc độ vì instance ECS hoặc hệ điều hành không tạo đủ tải.

Bài học này giúp bạn:

1. Phân biệt chính xác **IOPS**, **throughput**, **latency**, **I/O size**, **queue depth** và **concurrency**.
2. Giải thích vì sao hiệu năng thực tế bị chặn bởi nhiều giới hạn nối tiếp: ứng dụng, OS, instance, đĩa, mạng hoặc hệ thống file.
3. Tính toán các quan hệ gần đúng và nhận biết khi nào không thể suy IOPS ra throughput chỉ từ một con số.
4. Đọc thông số Alibaba Cloud **ESSD/cloud disk**, chọn mức hiệu năng dựa trên workload; nhận diện những điểm khác khi dùng **NAS**.
5. Thiết kế benchmark **fio** an toàn, diễn giải kết quả, tìm nguyên nhân latency cao và lập kế hoạch mở rộng.
6. Cân bằng SLO, độ tin cậy, tính khả dụng, chi phí và khả năng mở rộng mà không chọn sai tài nguyên.

**Phạm vi:** Bài ưu tiên các mô hình lưu trữ khối và tệp của Alibaba Cloud sử dụng với ECS. Số liệu công bố phụ thuộc loại ESSD, size, mức hiệu năng, ECS family/size, region, AZ và cấu hình sản phẩm. Mọi ví dụ số ở đây đều là **số giả định để tính toán**, không phải bảng giá, quota hay cam kết hiệu năng chính thức. Khi triển khai phải kiểm tra tài liệu và thông số đang hiển thị trong Console/API.

## 2. Sơ đồ đường đi của một thao tác I/O

Trước khi thay loại đĩa, cần xác định toàn bộ những chặng mà một lần đọc/ghi đi qua.

~~~mermaid
flowchart LR
    APP["Ứng dụng / database / JVM"] --> FS["Filesystem hoặc DB engine"]
    FS --> OS["Kernel page cache và I/O scheduler"]
    OS --> DEVICE["Block device / driver"]
    DEVICE --> ECS["Giới hạn I/O của ECS instance"]
    ECS --> DISK["Cloud disk ESSD"]
    DISK --> STORE["Hạ tầng lưu trữ Alibaba Cloud"]
~~~

Đây là **sơ đồ logic**, không phải khẳng định thứ tự nội bộ hoặc việc mọi thao tác luôn chạm tới cloud disk. Nếu dữ liệu đã nằm trong **page cache** của hệ điều hành, thao tác đọc có thể hoàn tất mà không cần đọc từ cloud disk. Nếu ứng dụng dùng **NAS**, đường I/O khác:

~~~mermaid
flowchart LR
    APP["Ứng dụng"] --> FS["Client NFS/SMB và cache"]
    FS --> NET["ENI / giới hạn network ECS"]
    NET --> VPC["VPC, vSwitch, route, security"]
    VPC --> NAS["Apsara File Storage NAS"]
    NAS --> SERVER["Dịch vụ file/metadata/storage backend"]
~~~

Vì vậy, cùng một ứng dụng có thể nhanh khi đọc từ cache, chậm khi đọc cold data từ đĩa, và chậm hơn nữa khi truy cập file share qua mạng. Đọc đúng **điểm đo** là bước đầu tiên của đánh giá hiệu năng.

## 3. IOPS: số thao tác I/O mỗi giây

**IOPS (Input/Output Operations Per Second)** là số lượng thao tác đọc/ghi I/O được hoàn tất trong một giây ở một lớp đo cụ thể.

Ví dụ:

- Một ổ xử lý 8.000 thao tác đọc kích thước 4 KiB mỗi giây → kết quả benchmark khoảng **8.000 IOPS** cho kiểu tải đó.
- Một database phát sinh 20.000 thao tác I/O kích thước 8 KiB/giây → nhu cầu IOPS của workload cao, nhưng chưa cho biết disk type nào đủ.
- Một tác vụ copy file kích thước lớn tạo 400 thao tác I/O 1 MiB mỗi giây → IOPS chỉ 400 nhưng lượng dữ liệu truyền rất lớn.

**IOPS phải đi kèm điều kiện đo**:

| Thuộc tính | Ví dụ và tác động |
| --- | --- |
| Read/write mix | 100% read, 100% write hoặc 70/30 |
| I/O size | 4 KiB, 16 KiB, 64 KiB, 1 MiB |
| Access pattern | Random, sequential, mixed |
| Queue depth | Có bao nhiêu I/O đang chờ/chạy đồng thời |
| Concurrency | Bao nhiêu thread/process thực hiện I/O |
| Cache | Cached hay direct I/O |
| Data layout | Filesystem, raw device, filesystem metadata, database |
| Độ dài phép đo | Spike vài giây hay chạy ổn định nhiều phút |
| Đơn vị quan sát | IOPS ứng dụng, OS, cloud disk hay NAS |

### 3.1. IOPS ứng dụng không luôn bằng IOPS physical disk

Một lệnh ghi nhỏ của ứng dụng có thể được gộp thành nhiều lần ghi lớn hoặc ngược lại. Filesystem journal, copy-on-write, database write-ahead log, page cache, RAID và các cơ chế bên dưới có thể làm số thao tác physical khác số lời gọi read/write của ứng dụng.

Ví dụ một ứng dụng ghi 1.000 record mỗi giây không nhất thiết tạo đúng 1.000 I/O trên cloud disk. Database có thể gom nhiều record vào page rồi flush tuần tự, đồng thời ghi WAL.

Khi phân tích, cần phân biệt:

- **Application logical operations:** giao dịch, truy vấn, lần gọi API.
- **OS block I/O:** thao tác kernel báo cho block device.
- **Cloud disk IOPS:** thao tác tại lớp đĩa được dịch vụ giám sát.
- **Backend physical I/O:** nội bộ hệ thống lưu trữ, thường không nhìn thấy trực tiếp.

### 3.2. IOPS cao có luôn tốt?

Không. Đối với workload tuần tự cần throughput, IOPS cao có thể không phải mục tiêu. Một hệ thống đạt 100.000 IOPS nhưng latency p99 cao vẫn có thể khiến giao dịch thanh toán chậm. Một hệ thống NAS được tối ưu truy xuất file lớn lại nên đo throughput và metadata latency hơn là lấy một số IOPS khối làm đại diện.

## 4. Throughput: lượng dữ liệu truyền trong một giây

**Throughput** là lượng dữ liệu hoàn tất truyền đọc/ghi theo thời gian, thường biểu diễn bằng **MB/s, MiB/s, GB/s hoặc GiB/s**. Với storage, throughput liên quan đến lượng dữ liệu được đọc/ghi thực tế, không phải kích thước tổng ổ đĩa.

Các công thức gần đúng khi kích thước I/O tương đối đồng nhất:

\[
Throughput \approx IOPS \times AverageIOSize
\]

Nếu tính size bằng **KiB** và throughput bằng **MiB/s**:

\[
Throughput_{\text{MiB/s}}\approx\frac{IOPS\times IOSize_{\text{KiB}}}{1024}
\]

Ví dụ cùng **8.000 IOPS**:

| Kích thước mỗi I/O | Throughput xấp xỉ |
| --- | ---: |
| 4 KiB | 31,25 MiB/s |
| 8 KiB | 62,5 MiB/s |
| 16 KiB | 125 MiB/s |
| 64 KiB | 500 MiB/s |
| 1 MiB | 8.000 MiB/s theo phép nhân, **không có nghĩa đĩa có thể đạt được** |

Hàng cuối cố tình minh họa tính giới hạn của công thức: nếu cloud disk, ECS, mạng hoặc phần mềm chỉ hỗ trợ **mức throughput thấp hơn**, hệ thống không thể giữ cùng 8.000 IOPS khi I/O size tăng lên 1 MiB.

### 4.1. MB và MiB không hoàn toàn giống nhau

- **1 MB = 1.000.000 byte**, thường dùng trong mô tả băng thông thập phân.
- **1 MiB = 1.048.576 byte**, thường xuất hiện trong công cụ Linux.
- **1 GB = 1.000.000.000 byte**, khác **1 GiB = 1.073.741.824 byte**.

Cần chuẩn hóa đơn vị trước khi so benchmark fio, CloudMonitor và bảng thông số sản phẩm. Chênh lệch đơn vị không giải thích mọi sai khác, nhưng có thể gây nhầm lẫn khi đang gần quota.

### 4.2. Sequential throughput và random I/O

**Sequential read/write** đọc/ghi các vùng dữ liệu liên tiếp, thường hiệu quả cho copy, backup, scan, xử lý media. **Random read/write** truy cập các vùng phân tán, thường gặp ở database/index và một số workload nhiều file nhỏ.

Hai workload có cùng lượng GB/ngày không nhất thiết cần cùng loại đĩa:

- Copy một file 100 GiB ưu tiên throughput và tốc độ truyền liên tục.
- Database đọc ngẫu nhiên hàng triệu page 4 KiB ưu tiên IOPS và latency.
- Một pipeline ML đọc nhiều file nhỏ cần cả khả năng xử lý metadata và read-ahead/cache.

### 4.3. Không nhầm storage throughput với network throughput

Khi copy file từ ECS sang OSS hoặc NAS, kết quả có thể bị giới hạn bởi **network bandwidth** hoặc cơ chế protocol/SDK. Cloud disk 1 GiB/s trên giấy không bảo đảm upload OSS đạt 1 GiB/s. Phải kiểm tra cả ENI/network limit, số kết nối, TLS, packet loss, congestion và giới hạn của dịch vụ đích.

## 5. Latency: thời gian hoàn thành một yêu cầu I/O

**Latency** là thời gian từ lúc một yêu cầu I/O được gửi tại điểm đo tới lúc nhận kết quả. Thường biểu diễn theo **millisecond (ms)** hoặc **microsecond (µs)**.

- **Average latency:** trung bình, hữu ích nhưng có thể che khuất các đợt chậm.
- **p50:** trung vị; 50% request có latency không vượt giá trị này.
- **p95/p99:** độ trễ ở các phân vị cao, quan trọng với API nhạy thời gian.
- **Read/write latency:** thường khác nhau; fsync và ghi bền vững có thể đắt hơn ghi vào cache.

Ví dụ:

| Metric benchmark | Giá trị minh họa |
| --- | ---: |
| Read latency p50 | 0,8 ms |
| Read latency p95 | 2,3 ms |
| Read latency p99 | 12,0 ms |
| Average latency | 1,4 ms |

Dù average 1,4 ms trông ổn, một chuỗi truy cập phụ thuộc tuần tự 20 lần I/O mà gặp tail latency vẫn có thể khiến request API chậm rõ rệt.

### 5.1. Tổng latency ở ứng dụng gồm nhiều phần

Một request database có thể mất thời gian:

\[
T_{\text{app}}=T_{\text{queue}}+T_{\text{CPU}}+T_{\text{network}}+T_{\text{storage}}+T_{\text{locks}}+\dots
\]

Vì vậy **query latency cao không đồng nghĩa disk latency cao**. Query có thể bị lock wait, GC, network timeout, lỗi index hoặc overload của database connection pool.

### 5.2. Độ trễ tăng mạnh khi hàng đợi bão hòa

Khi lượng request I/O tiến gần năng lực xử lý tối đa, hàng đợi dài lên và tail latency có thể tăng mạnh, kể cả khi throughput tăng rất ít. Điều này giải thích vì sao một cloud disk có throughput cao chưa chắc xử lý giao dịch ngẫu nhiên ổn định ở p99.

Sơ đồ đơn giản:

~~~mermaid
flowchart LR
    A["I/O requests"] --> Q["Hàng đợi"]
    Q --> S["Disk / instance capacity"]
    S --> DONE["Completed I/O"]
    Q -. "Khi tốc độ đến vượt tốc độ xử lý" .-> LAT["Queue time và p99 tăng"]
~~~

### 5.3. Queue depth và định luật Little

**Queue depth (QD)** là số thao tác I/O đồng thời đang chờ hoặc đang xử lý tại điểm đo. Nó có quan hệ gần đúng với IOPS hoàn tất và latency:

\[
L=\lambda W
\]

Trong đó:

- **L**: số I/O trung bình đang ở trong hệ thống/hàng đợi theo phạm vi đo.
- **\(\lambda\)**: throughput theo số **I/O hoàn tất/giây**.
- **W**: thời gian trung bình một I/O ở trong phạm vi đang đo, đơn vị giây.

Ví dụ, nếu hoàn tất **10.000 IOPS**, average latency **2 ms = 0,002 s**, số request đồng thời bình quân tương ứng:

\[
L\approx10.000\times0,002=20
\]

Đây là **mối quan hệ đo lường**, không phải lời khuyên cố định cấu hình QD=20. QD trong fio, số job, khả năng song song, cache và độ dài phép đo đều ảnh hưởng kết quả. QD quá thấp có thể không khai thác hết throughput; QD quá cao có thể khiến latency p99 xấu dù IOPS không tăng.

## 6. Ba chỉ số liên hệ với nhau thế nào?

**Không thể tối ưu IOPS, throughput và latency bằng một nút duy nhất.** Cần hiểu workload và giới hạn tương ứng.

Giả sử một tài nguyên có:

- Trần IOPS theo điều kiện: 20.000 IOPS.
- Trần throughput: 250 MiB/s.
- Một giới hạn khác từ ECS hoặc ứng dụng chưa được tính đến.

Với I/O 4 KiB:

\[
20.000 \times 4/1024 \approx78,125\ \text{MiB/s}
\]

Đây là mức theo trần IOPS với I/O nhỏ; throughput 250 MiB/s chưa bị chạm.

Với I/O 64 KiB:

\[
250\times1024/64=4.000\ \text{IOPS}
\]

Ở 64 KiB, mức 250 MiB/s tương ứng khoảng 4.000 IOPS. Nếu trần throughput có hiệu lực, không thể đồng thời duy trì 20.000 IOPS × 64 KiB.

### 6.1. Mô hình giới hạn đơn giản

Với một loại I/O tương đối đồng nhất:

\[
IOPS_{\text{effective}}\le
\min\left(IOPS_{\text{disk}},\frac{BW_{\text{disk}}}{IOSize},
IOPS_{\text{instance}},\frac{BW_{\text{instance}}}{IOSize},IOPS_{\text{workload}}\right)
\]

Biểu thức giả định các tham số đang dùng **cùng đơn vị**, cùng kiểu tải và khoảng thời gian đo. Đây là mô hình **giới hạn trên**, không phải công thức đảm bảo IOPS: latency, queue depth, CPU, cache, filesystem, network và từng tính năng dịch vụ có thể khiến hiệu năng thực thấp hơn.

Nói cách khác, **mua cloud disk nhanh hơn chỉ có ích nếu phần khác của đường I/O đủ năng lực và workload có thể sử dụng**.

## 7. Alibaba Cloud block storage: các loại cloud disk và hiệu năng

Cloud disk là lưu trữ khối gắn vào ECS, được hệ điều hành nhận dưới dạng block device. Alibaba Cloud cung cấp nhiều thế hệ và loại disk, gồm các họ **ESSD** và các biến thể tối ưu chi phí hoặc cơ chế tự điều chỉnh; loại được hỗ trợ phụ thuộc region, AZ, instance family và điều kiện dịch vụ.

Các khái niệm thường gặp:

| Thuộc tính | Ý nghĩa khi chọn cloud disk |
| --- | --- |
| **Capacity (GiB)** | Dung lượng logic của disk |
| **Disk category** | Loại cloud disk, ví dụ ESSD hoặc biến thể |
| **Performance level (PL)** | Mức hiệu năng của các loại ESSD hỗ trợ PL |
| **Baseline IOPS** | Năng lực thao tác cơ sở theo loại/size/PL |
| **Baseline throughput** | Tốc độ truyền cơ sở theo loại/size/PL |
| **Provisioned performance** | Phần năng lực cấu hình thêm khi disk type hỗ trợ |
| **Burst performance** | Khả năng vượt baseline trong điều kiện/thời gian được phép |
| **Instance-level limitation** | Trần theo ECS áp dụng ngoài trần riêng của disk |
| **IOPS/throughput metrics** | Hiệu năng thực tế đang dùng, cần so với công bố |
| **Encryption / snapshots** | Kiểm soát an toàn và phục hồi dữ liệu |

**Không mặc định mọi loại disk đều có cùng công thức tính IOPS hoặc cách mua PL.** Một số ESSD có thông số hiệu năng phụ thuộc dung lượng và PL; những biến thể AutoPL/Entry có cách tính baseline, provisioning, burst và giá khác nhau.

### 7.1. ESSD và performance level

Với những loại **Enhanced SSD (ESSD)** sử dụng **Performance Level (PL)**, các mức như **PL0, PL1, PL2, PL3** biểu thị các nhóm hiệu năng khác nhau. Giới hạn IOPS/throughput có thể được xác định theo:

- Dung lượng disk.
- Performance level.
- Công thức giới hạn hoặc bảng thông số của loại disk.
- Khả năng tương thích với instance type.
- Các quy định sản phẩm tại region và thời điểm mua.

Một disk PL cao **không tự bảo đảm** benchmark sẽ chạm hiệu năng quảng bá nếu workload không đủ QD, dùng sai I/O pattern hoặc instance ECS có trần thấp hơn.

### 7.2. ESSD AutoPL và hiệu năng tự động/đặt trước

**ESSD AutoPL** là lựa chọn liên quan đến việc linh hoạt sử dụng hiệu năng theo cơ chế baseline, provisioned performance và burst được sản phẩm hỗ trợ. Khi đánh giá cần hiểu:

- Baseline performance của disk theo size/loại.
- Quyền cấu hình **provisioned IOPS** hoặc mức năng lực thêm theo chính sách sản phẩm.
- Điều kiện dùng **burst** và chi phí liên quan.
- Hiệu năng quan sát được là burst ngắn hay bền vững.
- Khả năng ECS instance đáp ứng mức provisioned của disk.

Không được hiểu “AutoPL” đồng nghĩa hiệu năng không giới hạn hoặc luôn không tính phí burst. Kiểm tra bảng giá, hạn mức provisioned/burst và trạng thái thực tế trên Console.

### 7.3. Dung lượng và hiệu năng có thể liên hệ

Một số loại cloud disk dùng công thức trong đó IOPS/throughput tăng theo dung lượng, đến một giới hạn trần. Vì vậy tăng dung lượng **có thể** tăng baseline performance ở loại disk đó, nhưng không phải mọi loại disk và mọi PL đều hành xử giống nhau.

**Ví dụ giả định minh họa công thức**, không phải công thức chính thức ESSD:

~~~text
Giả sử một disk type có:
  baseline IOPS = min(2.000 + 20 × capacity_GiB, 12.000)

Khi capacity = 100 GiB:
  min(2.000 + 20 × 100, 12.000) = 4.000 IOPS

Khi capacity = 600 GiB:
  min(2.000 + 20 × 600, 12.000) = 12.000 IOPS
~~~

Khi thiết kế thực tế, **phải thay toàn bộ công thức trên** bằng tài liệu/Console của disk type định mua. Không nên tăng capacity chỉ để đổi lấy IOPS khi dịch vụ có khả năng provision IOPS trực tiếp phù hợp hơn, hoặc khi instance ECS mới là giới hạn.

## 8. Giới hạn ở phía ECS instance là gì?

Đây là trọng tâm của bài học. ECS instance có các chỉ tiêu về **cloud disk I/O** và **network throughput**, ngoài thông số của riêng đĩa. Những chỉ tiêu này phụ thuộc **instance family, instance size và tính năng**.

Ví dụ tổng quát:

~~~text
Cloud disk A: tối đa giả định 50.000 IOPS
Cloud disk B: tối đa giả định 50.000 IOPS

ECS instance: khả năng cloud disk I/O tổng giả định 60.000 IOPS

Tổng lý thuyết theo hai disk: 100.000 IOPS
Mức chịu được theo ECS: tối đa khoảng 60.000 IOPS
Trước khi xét workload, queue depth, CPU và những giới hạn khác
~~~

Con số chỉ để học cách suy luận. Dù từng disk quảng bá 50.000 IOPS, việc gắn hai disk không có nghĩa cộng được 100.000 IOPS nếu ECS chỉ cấp 60.000 IOPS cho đường I/O liên quan.

### 8.1. Trần riêng của disk và trần tổng của instance

Cần phân biệt:

1. **Per-disk IOPS limit:** một disk riêng tối đa bao nhiêu thao tác mỗi giây.
2. **Per-disk throughput limit:** một disk riêng tối đa bao nhiêu dữ liệu mỗi giây.
3. **Instance disk IOPS limit:** các disk gắn vào ECS cạnh tranh năng lực I/O theo thông số ECS.
4. **Instance storage bandwidth/throughput limit:** tốc độ truyền tổng được ECS hỗ trợ cho cloud disk.
5. **Per-volume/per-device queue, driver và OS bottleneck:** giới hạn phía khách hàng.
6. **Burst vs baseline:** trần ngắn hạn có thể khác khả năng duy trì.

Một hệ thống có thể đồng thời chạm hai giới hạn: disk đạt trần IOPS và ECS đạt trần throughput. Phải dựa trên **kết quả benchmark và các metric đo cùng thời điểm**.

### 8.2. Mô hình nút cổ chai

~~~mermaid
flowchart TD
    APP["Workload và cấu hình fio / ứng dụng"] --> OS["OS, filesystem, block queue"]
    OS --> INST{"Instance-level limits\nIOPS và storage bandwidth"}
    INST --> VOL{"Disk limits\nIOPS và throughput"}
    VOL --> RESULT["Hiệu năng quan sát được"]
    INST -. "Nếu thấp hơn" .-> CAP1["ECS chặn trước"]
    VOL -. "Nếu thấp hơn" .-> CAP2["Disk chặn trước"]
~~~

Một benchmark dưới thông số quảng bá không tự chứng minh disk có lỗi. Nếu thiếu dữ liệu ở điểm đo instance, cần đọc chi tiết hiệu năng ECS và kiểm tra điều kiện workload/queue depth.

### 8.3. Kích thước instance có thể làm đổi trần I/O

Trong cùng một family, **ecs.g*.large** và **ecs.g*.8xlarge** có thể có mức cloud disk IOPS và bandwidth khác nhau. Càng nhiều vCPU/RAM không phải lúc nào cũng tỷ lệ chính xác với I/O, nhưng size có thể ảnh hưởng network, số ENI, queue và storage I/O.

Do đó khi chọn size, cần đối chiếu cả:

- vCPU, RAM và architecture.
- **Cloud disk IOPS baseline/burst và storage bandwidth.**
- Network bandwidth/PPS.
- Số disk/ENI/địa chỉ IP có thể gắn.
- Loại ESSD và những tính năng nâng cao ECS hỗ trợ.
- Khả năng cung cấp type ở region/AZ.

Nếu ứng dụng chạm trần disk throughput nhưng CPU chỉ 15%, tăng instance có thể là một hướng **nếu trần instance đang nhỏ hơn disk**. Nếu disk đã là giới hạn, tăng vCPU/RAM không tự làm disk nhanh hơn.

### 8.4. Một số ECS chia sẻ/nghiêng ngân sách network và storage

Một số instance family/size mới có tùy chọn điều chỉnh **network và storage bandwidth**, cho phép ưu tiên năng lực mạng hoặc cloud disk trong một ngân sách tài nguyên có giới hạn. Khả năng này phụ thuộc family/type; không được giả định mọi ECS đều có tùy chọn.

Với ứng dụng vừa đọc file từ ESSD vừa upload OSS hoặc gửi dữ liệu qua VPC, cần đánh giá **đánh đổi** giữa bandwidth storage và network. Nếu tối ưu storage khiến network bottleneck, kết quả end-to-end có thể tệ hơn.

### 8.5. Khi gắn nhiều cloud disk có tăng tốc không?

Có thể tăng tổng throughput/IOPS nếu ứng dụng phân phối I/O trên nhiều disk và instance còn headroom. Nhưng cần cân nhắc:

- Chạy nhiều volume độc lập hay ghép RAID/LVM trên Linux?
- Workload có thể tách data, WAL, temp và logs để giảm tranh chấp không?
- ECS đang chạm trần tổng I/O chưa?
- RAID0 không tăng độ tin cậy; lỗi một thành phần có thể làm mất toàn bộ tập dữ liệu.
- Backup/snapshot và consistency group/khôi phục được thiết kế thế nào?

**Nhiều disk không phải giải pháp mặc định cho mọi I/O bottleneck.** Trước tiên hãy biết limit của từng volume và instance.

## 9. NAS/file storage: IOPS không phải toàn bộ câu chuyện

**Apsara File Storage NAS** cung cấp hệ thống tệp được chia sẻ qua mạng, thường dùng với NFS và một số giao thức/khả năng khác theo loại dịch vụ. Các ECS ở nhiều vSwitch/AZ có thể truy cập NAS theo điều kiện mạng, mount target và thiết kế dịch vụ được hỗ trợ.

Khác cloud disk, NAS có các lớp:

- NFS/SMB client và network stack của OS.
- Mount target, VPC route, Security Group/ACL.
- Network bandwidth và latency phía ECS.
- Năng lực dịch vụ NAS và cơ chế phân phối file/metadata.
- Concurrent clients, số request tới mỗi file/directory, file locking.
- Cache, read-ahead, writeback, attribute cache và consistency semantics.

### 9.1. Thông số nên đo cho NAS

| Metric | Ý nghĩa |
| --- | --- |
| Read/write throughput | MiB/s đọc/ghi ứng dụng nhận được |
| File operation latency | Thời gian của open/read/write/close hoặc fsync, theo kiểu workload |
| Metadata operations | create, stat, lookup, rename, delete, directory listing |
| Concurrent clients/requests | Bao nhiêu ECS/process đang truy cập |
| NFS retransmissions/timeouts | Có lỗi network hoặc dịch vụ gây chờ không |
| Client network throughput | ECS ENI có là giới hạn không |
| Cache hit/miss | Client có đang đo cache thay vì truy xuất NAS không |
| Capacity/quota/file count | Giới hạn dung lượng, số file, mount target và loại NAS |

Một hệ thống xử lý một triệu file rất nhỏ có thể nghẽn **metadata** dù tổng GiB đọc/ghi thấp. Một hệ thống media đọc vài file lớn thường phụ thuộc throughput; một hệ thống dùng lock chung có thể phụ thuộc latency và concurrency.

### 9.2. Cloud disk và NAS khác về điểm gắn

| Thuộc tính | Cloud disk (ESSD) | NAS |
| --- | --- | --- |
| Mô hình | Block device gắn vào instance theo khả năng | Shared filesystem qua mạng |
| Filesystem | Được OS tạo trên block device | Được dịch vụ NAS cung cấp |
| Chia sẻ đa máy | Phụ thuộc khả năng attach, filesystem cluster và điều kiện sản phẩm; không mặc định mount RW đồng thời | Mục đích chính là chia sẻ file nhiều client |
| Giới hạn hiệu năng | Disk + ECS instance I/O + OS | NAS service + client network + NFS/SMB + OS |
| Trường hợp điển hình | OS disk, database disk, temp/data một máy | Dữ liệu file dùng chung, nội dung phục vụ đa ECS |
| Consistency/locking | Theo filesystem và mô hình đĩa | Theo giao thức và cấu hình client/server |
| Rủi ro | Mất dữ liệu nếu thao tác nhầm volume/partition; snapshot không phải backup tự động | Lỗi route/mount/lock/retransmit hoặc truy cập sai quyền |

Đừng mặc định có thể mount cùng một cloud disk read-write trên nhiều ECS bằng filesystem thông thường. Việc multi-attach, cluster filesystem và tính nhất quán cần hỗ trợ chuyên biệt và thiết kế riêng.

### 9.3. OSS không phải ổ POSIX thông thường

**Object Storage Service (OSS)** lưu object qua API và quyền bucket/object. Nó không phải network filesystem POSIX hay cloud disk để thay tương đương trong mọi workload. Dùng OSS cho ảnh, backup, static content, data lake hoặc artifact khi mô hình object phù hợp.

Một lớp FUSE/gateway có thể trình bày OSS như thư mục, nhưng semantics của rename, append, locking, listing, consistency và hiệu năng thao tác file nhỏ có thể khác filesystem thực. Database cần đồng bộ fsync/locking không nên tự đặt trực tiếp lên một mount giả POSIX từ OSS mà chưa có kiến trúc chính thức hỗ trợ.

## 10. Năm kịch bản benchmark và cách diễn giải

Giả sử có một ECS gắn disk và một NAS mount. Thay vì hỏi “đĩa đạt bao nhiêu IOPS?”, đặt các câu hỏi theo ứng dụng:

| Bài thử | Pattern | Chỉ số chính | Tại sao |
| --- | --- | --- | --- |
| Random read nhỏ | 4 KiB, random, nhiều job/QD | Read IOPS, p95/p99 latency | DB index/OLTP-like |
| Random write nhỏ | 4–16 KiB, random, direct I/O | Write IOPS, p99 latency | WAL/temp hoặc ứng dụng random write |
| Sequential read/write | 1 MiB, tuần tự | Throughput MiB/s, latency | Backup, scan, media |
| NAS nhiều file nhỏ | create/stat/open/close/rename | Metadata ops/s, latency | Artifact repository, web assets |
| NAS file lớn | đọc/ghi file lớn song song | Throughput aggregate và client network | Dữ liệu dùng chung nhiều ECS |

Các bài thử không hoàn toàn thay thế workload thật. Fio có thể cho biết giới hạn storage I/O, nhưng database thực chịu ảnh hưởng SQL, index, buffer cache, locks và transaction commits.

### 10.1. Khi nào một kết quả benchmark có ý nghĩa?

Chỉ nên so hai phương án khi đồng nhất:

- ECS family/type và architecture (trừ khi đang chủ đích so chúng).
- Loại disk, capacity/PL/provisioned configuration, filesystem, mount options.
- File thử, I/O size, access pattern, read/write ratio, QD, số job.
- Nhiệt độ tải: warmup, duration, caching và background activities.
- Khu vực region/AZ, đường mạng, thời điểm đo.
- Thông số CPU/RAM, application runtime/DB settings khi đo application-level.

**Đo một lần rồi kết luận thường thiếu tin cậy.** Lặp lại và báo cả average/p95/p99; ghi chú nếu có burst/credit làm kết quả đầu thử khác phần chạy bền vững.

## 11. Cách kiểm tra thiết bị và mount trên Linux ECS

Dưới đây là các lệnh **chỉ đọc thông tin** hoặc xem thống kê. Chúng giúp xác định đúng disk, filesystem và tình trạng I/O trước khi thử tải.

~~~bash
# Xem block devices, kích thước, filesystem và mountpoints
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS

# Dung lượng và kiểu filesystem
df -hT

# Kiểm tra kiểu mount và tùy chọn (gồm NFS nếu có)
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS

# Kiến trúc và thông số CPU của instance
lscpu

# Thống kê I/O nếu có bộ công cụ sysstat
iostat -xz 1 5

# Tình trạng memory, cache và swap
free -h

# Theo dõi tiến trình
top -b -n 1
~~~

Nếu hệ điều hành dùng phiên bản tiện ích khác, trường **MOUNTPOINTS** có thể không được hỗ trợ trong lsblk; dùng **MOUNTPOINT** hoặc xem help của lệnh. Không suy ra cloud disk nào là system/data disk chỉ từ tên thiết bị **/dev/vdb**; tên thiết bị có thể thay đổi theo image, driver và instance type. Sử dụng ID/serial, mapping từ Console và mountpoint để xác nhận.

### 11.1. Các con số trong iostat nói gì?

Một số trường phổ biến:

- **r/s, w/s:** số I/O đọc/ghi mỗi giây ở lớp thiết bị OS.
- **rMB/s, wMB/s:** lượng dữ liệu/giây; tên cột có thể khác theo phiên bản.
- **r_await, w_await:** độ trễ chờ/hoàn tất I/O trung bình từ góc độ hệ điều hành.
- **aqu-sz:** độ sâu hàng đợi trung bình (tên cột có thể khác).
- **%util:** phần thời gian thiết bị được quan sát bận; với thiết bị song song/NVMe hiện đại, không diễn giải %util=100 là công suất vật lý tối đa chắc chắn.

Các chỉ số OS không tự nói rõ phần trễ phát sinh ở filesystem, driver, ECS, mạng hay dịch vụ cloud disk. Cần kết hợp metric cloud và application trace.

## 12. Benchmark bằng fio mà không làm hỏng dữ liệu

**fio (Flexible I/O Tester)** là công cụ phổ biến để tạo các pattern I/O có kiểm soát. Tuy nhiên, fio **có thể ghi đè dữ liệu** nếu chọn nhầm block device hoặc file; benchmark tạo tải cao còn có thể gây chậm production. Bài này chỉ minh họa benchmark trên **file thử nghiệm riêng** trong một filesystem test đã được cấp phép.

**Quy tắc an toàn bắt buộc:**

1. Chỉ thử trên **sandbox hoặc data disk riêng**, được phép tạo và xóa dữ liệu thử.
2. Kiểm tra mountpoint, filesystem, free space, owner và quota trước khi ghi.
3. **Không chạy fio write trực tiếp vào /dev/vda, /dev/vdb, partition hoặc device đang lưu dữ liệu có giá trị.**
4. Không nhắm vào root filesystem sản xuất hay thư mục database đang hoạt động.
5. Phải hiểu rằng file benchmark có thể chiếm nhiều GiB, gây IOPS/bandwidth cao và phát sinh phí.
6. Không mở benchmark quá nhiều client trên NAS mà không xác định mức tải được phép.
7. Ghi lại disk type, instance type, PL, provisioned performance, mount options và thời gian đo.

### 12.1. Tiền kiểm trước khi dùng fio

Các lệnh dưới đây chỉ để xem trạng thái và xác nhận mountpoint:

~~~bash
findmnt /mnt/bench
df -h /mnt/bench
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
command -v fio
~~~

Nếu **/mnt/bench** không phải filesystem kiểm thử hoặc không có đủ dung lượng trống, **không chạy** ví dụ dưới đây. Người học chỉ được thay nó bằng mountpoint đã được kiểm tra và phê duyệt. **Không tự tạo file trên root disk khi mountpoint test không tồn tại.**

### 12.2. Chuẩn bị file thử riêng

Sau khi xác nhận môi trường test có đủ chỗ và hỗ trợ direct I/O:

~~~bash
fio \
  --name=prepare \
  --filename=/mnt/bench/fixture.bin \
  --rw=write \
  --bs=1M \
  --size=2G \
  --ioengine=libaio \
  --direct=1 \
  --iodepth=4 \
  --group_reporting
~~~

Lệnh tạo hoặc ghi vào **fixture.bin** trong vùng thử nghiệm. **Nó sẽ ghi đè nội dung file cùng tên nếu đã tồn tại**: chỉ chạy khi file đó thuộc dữ liệu thử và không chứa dữ liệu cần giữ. Tệp kích thước 2 GiB ở đây là ví dụ, phải điều chỉnh theo free space và giới hạn của môi trường.

Một file test quá nhỏ so với bộ nhớ/cache hay workload có thể khiến kết quả không đại diện. Thử nghiệm có **direct=1** nhằm giảm ảnh hưởng page cache thông thường nhưng không loại bỏ mọi cache hoặc tối ưu của hạ tầng lưu trữ.

### 12.3. Đo random read 4 KiB

Trên **file thử đã được chuẩn bị**, không chạy trên device thật:

~~~bash
fio \
  --name=randread-4k \
  --filename=/mnt/bench/fixture.bin \
  --rw=randread \
  --readonly \
  --bs=4k \
  --size=2G \
  --ioengine=libaio \
  --direct=1 \
  --iodepth=32 \
  --numjobs=4 \
  --runtime=60 \
  --time_based \
  --group_reporting
~~~

Ý nghĩa:

- **rw=randread:** đọc ngẫu nhiên.
- **bs=4k:** mỗi I/O kích thước 4 KiB.
- **readonly:** bảo vệ tránh tác vụ fio vô tình ghi trong phép thử đọc.
- **direct=1:** cố gắng bỏ qua page cache thông thường.
- **iodepth=32:** mức queue depth mục tiêu cho mỗi job; đạt được bao nhiêu còn tùy I/O engine và kernel.
- **numjobs=4:** bốn job thử tải.
- **runtime=60, time_based:** chạy trong khoảng thời gian giới hạn.
- **group_reporting:** gom báo cáo các job.

Với các tùy chọn trên, tổng số I/O đồng thời lý thuyết có thể lớn hơn 32 vì có bốn job. Vì vậy **phải ghi cả iodepth và numjobs** khi so kết quả; chỉ ghi “fio 4K random” là không đủ.

### 12.4. Đo sequential read throughput

~~~bash
fio \
  --name=seqread-1m \
  --filename=/mnt/bench/fixture.bin \
  --rw=read \
  --readonly \
  --bs=1M \
  --size=2G \
  --ioengine=libaio \
  --direct=1 \
  --iodepth=8 \
  --runtime=60 \
  --time_based \
  --group_reporting
~~~

Phép thử này ưu tiên quan sát **read bandwidth (MiB/s)**. So với phép thử 4 KiB random, nó có thể có IOPS thấp hơn nhưng throughput cao hơn nhiều.

### 12.5. Khi nào cần đo write?

Đo **write IOPS** hoặc **sequential write throughput** chỉ khi có môi trường thử độc lập và được phép ghi. Dùng một file benchmark chuyên dụng; không thay **filename** thành tên block device. Kiểm tra filesystem, quota, snapshot/backup, mức độ ảnh hưởng tới NAS/client khác và hệ thống đo phí. Nếu dữ liệu thử bị mất, phải có khả năng tái tạo hoàn toàn.

Không chạy **randwrite** lên file của database còn sống để “kiểm tra sức chịu tải”. Tải ghi ngẫu nhiên có thể phá cấu trúc hoặc gây corruption, kể cả khi bạn không chủ ý ghi dữ liệu ứng dụng.

### 12.6. Đọc báo cáo fio đúng cách

Một kết quả có thể hiển thị:

~~~text
read: IOPS=..., BW=...MiB/s
slat (usec): ...
clat (usec): ...
lat (usec): ...
percentile: 95.00th=..., 99.00th=...
iodepth distribution: ...
Disk stats: ...
~~~

- **IOPS:** số thao tác hoàn tất mỗi giây.
- **BW:** bandwidth/throughput.
- **slat:** thời gian submit I/O tại client.
- **clat:** completion latency sau submit I/O theo ngữ cảnh fio.
- **lat:** tổng latency mà fio quan sát theo cách đo của nó.
- **Percentiles:** tail latency; quan trọng với database/API.
- **Iodepth distribution:** queue depth thực tế theo fio, giúp xem engine có tạo đủ đồng thời không.

Không diễn giải **clat** là độ trễ “chỉ riêng đĩa vật lý”. Nó có thể bao gồm chờ ở những lớp bên dưới điểm submit, và không phản ánh thời gian của toàn bộ request ứng dụng.

## 13. Benchmark NAS: file lớn, nhiều file nhỏ và metadata

Khi đo NAS, ngoài read/write bandwidth còn phải đánh giá **metadata và network**. Một ứng dụng tạo hàng nghìn file ảnh nhỏ trong các thư mục khác nhau có workload rất khác ứng dụng đọc một file video lớn.

### 13.1. Những điều cần ghi trước benchmark NAS

- Loại NAS, filesystem và mount target.
- ECS type, region/AZ/vSwitch, số client và đường mạng.
- NFS protocol version, mount options như read/write size, cache và timeout theo tài liệu dịch vụ.
- File size, số file, độ sâu thư mục, phần trăm create/delete/rename/list.
- Độ nóng của cache (warm/cold), local page cache và thư mục metadata.
- Total bytes, ops/s, p95 latency, retransmissions và error rate.

Không tùy tiện thay mount options như **sync/async**, cache hoặc timeouts trên một NAS đang phục vụ production, vì có thể tác động đến consistency, dữ liệu và độ ổn định.

### 13.2. I/O tuần tự trên NAS

Có thể dùng fio trên **file thử** nằm trong thư mục mount NAS được cấp phép, nhưng phải ghi rõ đó là phép đo **NFS/client path**, không phải cloud disk ESSD. Khi nhiều ECS cùng benchmark NAS, throughput được chia theo chính sách dịch vụ; tổng throughput NAS và giới hạn network từng client đều quan trọng.

Ví dụ giả định:

~~~text
NAS service có throughput tổng đủ cao.
Client A (ECS nhỏ): network hiệu dụng 200 MiB/s.
Client B (ECS lớn): network hiệu dụng 800 MiB/s.

Cùng đọc file lớn:
Client A có thể bị ECS network giới hạn ở khoảng 200 MiB/s.
Client B có thể đạt cao hơn nếu NAS và workload đáp ứng.
~~~

Các mức 200/800 MiB/s chỉ để minh họa mô hình giới hạn, **không phải thông số của một loại ECS hay NAS cụ thể**.

### 13.3. Metadata-heavy workload

Đối với hàng triệu file rất nhỏ, một phép thử phù hợp có thể tạo nhiều file trong thư mục sandbox, đo **create/stat/open/read/close/rename/delete** và tính p95 latency. Có thể dùng công cụ phù hợp như fs_mark hoặc ứng dụng mô phỏng, miễn môi trường cho phép và dữ liệu thử được cô lập.

Một phép thử fio duy nhất với file 2 GiB **không đo được** mọi giới hạn metadata hoặc cách xử lý lock của NAS. Nếu ứng dụng dùng file locking, thêm bài thử concurrency/locking đúng giao thức, không suy kết quả từ bulk throughput.

### 13.4. Kiểm tra lỗi NFS từ client

Các công cụ Linux có thể hỗ trợ:

~~~bash
# Liệt kê mount NFS nếu hệ điều hành có nfs-utils
mount -t nfs,nfs4

# Client-side NFS statistics khi có công cụ
nfsstat -c

# Một số hệ thống cung cấp nfsiostat
nfsiostat 1 5

# Kiểm tra đường IP và network interface
ip addr
ip route
~~~

Các lệnh phụ thuộc distro và package đã cài. Khi NAS timeout, phải kiểm tra **route, VPC, Security Group, port/protocol, mount target và dịch vụ NAS**, không tự động tăng PL của cloud disk ECS.

## 14. Bài toán số 1: disk IOPS cao nhưng instance thấp

Giả sử một ECS có hai cloud disk:

| Thành phần | IOPS tối đa giả định | Throughput tối đa giả định |
| --- | ---: | ---: |
| Disk A | 50.000 | 250 MiB/s |
| Disk B | 50.000 | 250 MiB/s |
| ECS instance (aggregate) | 65.000 | 300 MiB/s |

Đây là **các con số hoàn toàn giả định**, không phải tên type hoặc quota thật.

### 14.1. Nếu I/O size là 4 KiB

Tổng IOPS tối đa riêng của hai disk là **100.000**, nhưng ECS có trần **65.000**. Nếu workload phân tán tốt và có đủ concurrency:

\[
IOPS_{\text{aggregate}}\leq\min(50.000+50.000,\ 65.000)=65.000
\]

Throughput tại 65.000 IOPS × 4 KiB:

\[
65.000\times4/1024\approx253,9\ \text{MiB/s}
\]

Mức này dưới trần throughput ECS giả định 300 MiB/s. Với pattern 4 KiB, **IOPS instance** có thể là giới hạn chính.

### 14.2. Nếu I/O size là 1 MiB

Tổng trần throughput riêng của hai disk là 500 MiB/s, nhưng ECS chỉ có 300 MiB/s:

\[
BW_{\text{aggregate}}\leq\min(250+250,\ 300)=300\ \text{MiB/s}
\]

Với I/O size 1 MiB, throughput 300 MiB/s tương ứng tối đa khoảng **300 IOPS**, nếu không có overhead hoặc giới hạn khác. Khi I/O lớn, **storage bandwidth của ECS** có thể quyết định, không phải IOPS.

### 14.3. Ý nghĩa kiến trúc

- Thêm disk thứ ba không chắc tăng tốc nếu ECS đã chạm trần 65.000 IOPS hoặc 300 MiB/s.
- Tăng performance level của từng disk có thể không giúp nếu nút cổ chai là phía ECS.
- Thay ECS instance type có storage I/O limit cao hơn có thể giúp **khi disk/workload chưa bị giới hạn khác**.
- Cần đo cả read/write latency và p99, không chỉ hai con số IOPS/throughput.

## 15. Bài toán số 2: chọn cấu hình cho database trên ECS

Một ứng dụng OLTP có khoảng **2.000 giao dịch/giây** ở giờ cao điểm. Giả định rất đơn giản, mỗi giao dịch thực hiện trung bình:

- 4 I/O đọc ngẫu nhiên 8 KiB thực sự chạm disk.
- 1 I/O ghi log 8 KiB chạm disk.
- Chưa tính checkpoint, background compaction, replication và các I/O khác.

Số I/O tính toán:

\[
IOPS_{\text{demand}}=2.000\times(4+1)=10.000
\]

Nếu thêm dự phòng 30% để thiết kế:

\[
IOPS_{\text{planned}}\approx10.000\times1,30=13.000
\]

Nếu mọi I/O đều 8 KiB thì throughput gần đúng:

\[
10.000\times8/1024\approx78,125\ \text{MiB/s}
\]

**Những giả định này không tự phản ánh database thật**: buffer cache làm giảm số read I/O vật lý, WAL có tính tuần tự, checkpoint làm tăng burst write, replication và backup thay đổi lưu lượng. Một giao dịch có thể chờ nhiều I/O tuần tự; vì vậy **p99 latency và fsync durability** có thể quan trọng hơn việc disk đáp ứng 13.000 IOPS trên giấy.

### 15.1. Quy trình sizing thực tế

1. Đo DB buffer hit ratio, read/write IOPS, transaction commit latency và p95/p99 query latency.
2. Đọc thông số storage IOPS/throughput của **ECS instance type** đang dùng.
3. Đọc thông số ESSD/PL và giới hạn theo capacity.
4. Kiểm tra filesystem, database configuration, WAL log, checkpoint và queue depth.
5. Benchmark random read/write hỗn hợp, cùng workload database thật trên sandbox.
6. Chọn disk/type đáp ứng peak có dự phòng và giá phù hợp, có kế hoạch tăng capacity.
7. Kiểm tra HA, backup, snapshot consistency và recovery.

Với database production, cân nhắc **ApsaraDB RDS** nếu mong giảm gánh quản trị backup, HA, patching và năng lực lưu trữ theo dịch vụ managed. Không dùng kết quả benchmark một cloud disk ECS để suy ra thông số của RDS.

## 16. Bài toán số 3: chuyển dữ liệu tuần tự hoặc xử lý media

Một worker cần đọc hoặc ghi **600 GiB** trong vòng một giờ. Nếu bỏ qua overhead, throughput tối thiểu:

\[
BW_{\text{required}}=\frac{600\times1024}{3600}\approx170,7\ \text{MiB/s}
\]

Tuy nhiên, một hệ thống chỉ đáp ứng đúng 170,7 MiB/s trên lý thuyết rất dễ trễ deadline vì:

- File metadata, fsync, compression, checksums và overhead filesystem.
- Tải đồng thời từ ứng dụng khác.
- Thời gian khởi động/đóng file.
- Network bottleneck nếu copy tới OSS/NAS hoặc region khác.
- Sự khác biệt giữa baseline và burst performance.

Một phương án thử nghiệm có thể đặt mục tiêu **250 MiB/s bền vững** để có buffer, nhưng đó là **quyết định kỹ thuật giả định** cần kiểm tra bằng benchmark trên hạ tầng thật.

### 16.1. Khi nào chia workload ra nhiều ECS?

Nếu 600 GiB gồm nhiều file độc lập, có thể dùng nhiều worker ECS đọc các file riêng từ OSS/NAS, nhưng throughput tổng còn phụ thuộc dịch vụ nguồn, network, concurrent connections, chi phí data transfer và cơ chế đồng bộ. Nếu chỉ có một file lớn trên một volume có giới hạn throughput cụ thể, thêm worker không tự làm volume đó nhanh hơn.

## 17. Khi hiệu năng thấp: xác định nút cổ chai theo lớp

Một quy trình điều tra tốt đi từ **symptom và dữ liệu đo** đến từng giới hạn.

### 17.1. Bảng triệu chứng

| Triệu chứng | Giả thuyết | Cách kiểm tra |
| --- | --- | --- |
| IOPS luôn gần mức trần disk | Disk-level IOPS limit | Đọc metric disk và thông số ESSD đúng type/PL |
| Hai disk tổng IOPS không vượt một mức thấp | Instance-level aggregate IOPS limit | Đối chiếu ECS IOPS limit và quan sát cả disk |
| Throughput kẹt ở một ngưỡng với I/O lớn | Disk hoặc ECS bandwidth cap | So thông số throughput và I/O size |
| QD cao, p99 tăng nhưng IOPS không tăng | Saturation, lock/driver limit hoặc storage bottleneck | iostat, fio distribution, latency histogram |
| CPU cao, storage IOPS thấp | Ứng dụng/CPU không tạo đủ I/O | CPU profile, run queue, thread contention |
| fio nhanh nhưng DB chậm | DB locks, cache, checkpoint, connection pool | Tracing, DB metrics, query plan, fsync |
| fio đọc nhanh bất thường | Đọc từ cache hoặc file test quá nhỏ | Kiểm tra direct I/O, file size, cold/warm test |
| NAS chậm trên một ECS nhưng máy khác nhanh | ECS network, NFS client/mount, route hoặc cache | So instance type, network metrics, NFS stats |
| NAS tạo nhiều file nhỏ chậm | Metadata/locking/namespace contention | Đo ops/s và p95 metadata latency |
| Ứng dụng chậm khi backup chạy | I/O contention, snapshot/export load | So thời điểm backup, disk metrics và queue |
| Chỉ sau khi nâng ECS vẫn chậm | Disk-level limit hoặc bottleneck khác | Kiểm tra lại cả chuỗi |
| Chỉ lỗi một AZ | Capacity, network path, mount target hoặc config | So cấu hình theo AZ và region |
| Latency p99 cao ngắt quãng | Burst limit, GC, noisy neighbor, queueing | Dùng histogram theo thời gian, so với events |

### 17.2. Sơ đồ điều tra

~~~mermaid
flowchart TD
    START["Ứng dụng chậm / I/O timeout"] --> MEASURE{"Đã đo ứng dụng, OS, cloud metrics?"}
    MEASURE -->|Chưa| GET["Thu thập RPS/latency, iostat, disk/instance metrics"]
    MEASURE -->|Rồi| TYPE{"Block disk hay NAS?"}
    TYPE -->|ESSD| DISK{"Chạm disk IOPS/throughput?"}
    DISK -->|Có| UPDISK["Đánh giá disk PL, type hoặc provisioned IOPS"]
    DISK -->|Không| INST{"Chạm ECS instance I/O limits?"}
    INST -->|Có| UPINST["Đánh giá ECS size/family hoặc phân tải"]
    INST -->|Không| APP["Kiểm tra QD, cache, filesystem, CPU, DB, GC"]
    TYPE -->|NAS| NAS{"Network ECS hay NAS/mount/metadata?"}
    NAS --> NET["Đo ENI, NFS stats, client concurrency, file pattern"]
~~~

Một hệ thống có thể có **nhiều giới hạn đồng thời**. Chẳng hạn ECS chạm network bandwidth trong lúc NAS service đang có metadata contention; phải xử lý từng nút cổ chai theo thứ tự ảnh hưởng tới SLO.

### 17.3. Thử giả thuyết một biến tại một thời điểm

Nếu nghi ECS instance limit:

1. Đo cùng workload trên disk và ECS hiện tại.
2. Chọn một instance type có cloud disk I/O cao hơn nhưng tương thích OS và disk.
3. Giữ disk type, dung lượng, fio pattern, QD và các yếu tố khác càng giống càng tốt.
4. So kết quả bền vững và latency, ghi cả giá.
5. Nếu gần như không đổi, xem lại disk-level limit, CPU/OS, network hoặc phương pháp thử.

Nếu nghi disk-level limit, giữ ECS đủ mạnh và so hai loại disk/PL. **Không đổi ECS và disk cùng lúc rồi khẳng định đã xác định nguyên nhân** vì kết quả không còn cô lập biến.

## 18. Giám sát và SLO cho lưu trữ

### 18.1. Các chỉ số nên có trên dashboard

**Lớp ứng dụng:**
- p50/p95/p99 request/transaction latency.
- Throughput nghiệp vụ, error rate, timeout, retry.
- Database commit latency hoặc job completion time.
- Số request đang chờ, queue backlog.

**Lớp hệ điều hành:**
- read/write IOPS, MB/s, await, queue depth, %util.
- CPU, iowait, memory, page faults và swap.
- Filesystem free space, inode usage, IO errors.
- Kernel log nếu có disk reset, filesystem error hoặc NFS timeout.

**Lớp Alibaba Cloud:**
- Cloud disk IOPS/throughput metrics theo loại resource.
- ECS instance disk I/O, network bandwidth/PPS khi dịch vụ cung cấp.
- Tình trạng disk/capacity/ESSD PL/provisioned/burst.
- NAS throughput và các metric phù hợp loại NAS.
- CloudMonitor alarms, audit thay đổi cấu hình và backup/snapshot activity.

Tên metric trong Console và granularity có thể khác theo sản phẩm/region. Kiểm tra đơn vị **ops/s**, **bytes/s**, **MB/s**, **ms** trước khi gộp dashboard.

### 18.2. Chọn SLO có ý nghĩa

Ví dụ hệ thống giao dịch đặt:

~~~text
- p99 latency commit tại ứng dụng < 50 ms ở tải thiết kế.
- Error rate commit < 0,1% trong kỳ đo.
- Disk IOPS/throughput có headroom tại peak.
- Không có sustained queue depth khiến p99 xấu.
- Cảnh báo khi free space xuống dưới ngưỡng vận hành.
~~~

Các ngưỡng là **ví dụ học thuật**, không phải SLA của ESSD. Một vài ms disk latency không thể bảo đảm p99 commit <50 ms nếu còn network/locks/replication. Phải đo end-to-end và kiểm tra nguyên nhân khi vi phạm.

### 18.3. Cảnh báo theo headroom, không chỉ hết quota

Một hệ thống đang dùng 95% giới hạn storage IOPS có thể chưa báo lỗi nhưng không còn năng lực cho spike. Đặt cảnh báo sớm dựa trên:

- Tỷ lệ sử dụng trần disk/instance.
- Latency p95/p99 tăng trong nhiều kỳ.
- Queue depth tăng dài hạn.
- Capacity và inode còn lại.
- Thất bại backup/replication hoặc NFS retransmit tăng.
- Chi phí provisioned IOPS/burst tăng ngoài dự kiến.

Một alarm **CPU iowait cao** chỉ là tín hiệu điều tra, không đủ để khẳng định ESSD thiếu IOPS.

## 19. Độ tin cậy, snapshot, backup và an toàn dữ liệu

Hiệu năng cao không có ý nghĩa nếu đánh đổi mất dữ liệu. Khi chọn disk/NAS, cần kết hợp:

- **Durability** của loại lưu trữ và mô hình redundancy được dịch vụ công bố.
- **Availability** của ECS, AZ, disk attachment và network path.
- **Backup** có kiểm thử phục hồi.
- **Snapshot** theo khả năng cloud disk/NAS; phải hiểu point-in-time và consistency.
- **Encryption at rest/in transit** theo khả năng dịch vụ và quản lý key phù hợp.
- **RAM/SG/NAS access control**, phân quyền ứng dụng và audit.
- **Kế hoạch RPO/RTO** phù hợp hệ thống.

### 19.1. Snapshot không mặc định nhất quán với database

Một snapshot ở mức block có thể không tương đương backup giao dịch nhất quán của database nếu application buffer/cache và WAL chưa được xử lý đúng. Với database, cần kỹ thuật ứng dụng như quiesce, flush, snapshot coordination hoặc backup engine phù hợp, và **thử restore**.

### 19.2. Disk đầy và inode đầy

Một disk có throughput tốt nhưng đầy dung lượng có thể làm database/application lỗi. Với filesystem nhiều file nhỏ, **inode** hoặc quota có thể cạn trước khi hết số GiB mà người vận hành mong đợi. Đặt metric free space và inode phù hợp, cân nhắc log rotation và lifecycle policy.

### 19.3. Local disk không phải cloud disk cùng semantics

Một số ECS instance family cung cấp **local SSD/NVMe** với hiệu năng cao nhưng vòng đời dữ liệu, khả năng gắn/thay thế và độ bền khác cloud disk ESSD. Không thiết kế dữ liệu duy nhất trên local disk mà không replication/backup. Đọc chính sách vòng đời local disk khi instance bị lỗi, rebuild hoặc thay type.

## 20. Chi phí và trade-off khi tăng hiệu năng

Các khoản chi phí có thể gồm:

| Hạng mục | Yếu tố quyết định |
| --- | --- |
| Cloud disk | Disk category, size, PL, provisioned performance/burst |
| ECS compute | Family, size, architecture, hình thức thanh toán |
| NAS | Loại NAS, capacity, throughput/performance tier, traffic và yêu cầu dịch vụ |
| Snapshots/backup | Dung lượng snapshot, retention và các dịch vụ bảo vệ |
| Network | Public bandwidth, NAT/CEN/cross-region và egress nếu có |
| Monitoring/logging | Retention, sampling, metric/log volume |
| HA | Replicas, multi-AZ/region và cơ chế chuyển đổi |

### 20.1. “Mua đĩa nhanh hơn” có thể không tối ưu

Giả sử disk hiện quảng bá 50.000 IOPS, ECS chỉ cho phép 30.000 IOPS. Trả thêm tiền nâng disk lên 100.000 IOPS nhưng không đổi ECS có thể mang lại **rất ít lợi ích**. Ngược lại, tăng size ECS tốn tiền nhưng vẫn vô ích nếu disk đang bị giới hạn ở 15.000 IOPS.

Hãy lập bảng **hiệu năng hữu ích/giá** thay vì so đơn giá disk riêng lẻ.

### 20.2. Cost per workload

Một cách đo:

\[
CostPerJob=\frac{Cost_{\text{ECS}}+Cost_{\text{disk}}+Cost_{\text{network}}+\dots}{SuccessfulJobs}
\]

Hoặc:

\[
CostPerTiBProcessed=\frac{TotalCostInPeriod}{TiBProcessed}
\]

Cùng lúc phải đáp ứng SLO latency, error rate và durability. Lựa chọn rẻ hơn theo giờ nhưng chạy chậm, phải retry nhiều hoặc không đạt hạn chót có thể đắt hơn tính theo công việc hoàn tất.

### 20.3. Burst không phải miễn phí vô hạn

Với các disk type có **provisioned IOPS** hoặc **burst**, cần kiểm tra bảng phí hiện hành và cách đo sử dụng. Tải vượt baseline có thể có tính phí riêng hoặc bị giới hạn bởi chính sách sản phẩm; không dự toán bằng cách nhân mức burst tối đa với toàn bộ thời gian như một mức bảo đảm.

## 21. Bài thực hành: xác định nút cổ chai I/O của ECS và NAS

### 21.1. Bối cảnh

Một nhóm vận hành ứng dụng Java Spring Boot xử lý file và lưu metadata vào database trên ECS. Ứng dụng dùng:

- Một **ESSD data disk** để lưu dữ liệu tạm và log.
- Một **Apsara File Storage NAS** chia sẻ file kết quả giữa hai ECS.
- **OSS** để lưu bản xuất cuối cùng.
- **ALB** để nhận request web.
- CloudMonitor và hệ thống log để quan sát.

Nhóm nhận thấy thời gian xử lý một batch tăng từ 5 phút lên 12 phút khi tải tăng. Nhiệm vụ là xác định phần nghẽn do IOPS, throughput, latency, ECS instance limit, NAS network hay logic ứng dụng.

### 21.2. Dữ liệu bài tập (giả định)

| Chỉ số | Giá trị |
| --- | ---: |
| Data disk advertised max IOPS | 60.000 |
| Data disk advertised throughput | 350 MiB/s |
| ECS instance max aggregate disk IOPS | 30.000 |
| ECS instance max storage bandwidth | 200 MiB/s |
| Tải random read trung bình | 4 KiB |
| Tải sequential write | 1 MiB |
| NAS client network effective limit giả định | 150 MiB/s |
| File batch cần xử lý | 400 GiB |

Những số liệu trên được **cố ý đặt giả định** để luyện suy luận; chúng không gắn với SKU Alibaba Cloud cụ thể.

### 21.3. Phần A — Tính giới hạn

1. Với random read 4 KiB, giới hạn nào đến trước: disk IOPS hay ECS instance IOPS?
2. Throughput tại 30.000 IOPS × 4 KiB là bao nhiêu MiB/s?
3. Với sequential write 1 MiB, giới hạn throughput nào đến trước?
4. Nếu NAS chỉ cấp hiệu dụng 150 MiB/s cho client, tăng PL của ESSD có giải quyết NAS read chậm không?
5. Nếu đổi ECS có storage bandwidth 400 MiB/s nhưng disk vẫn giới hạn 350 MiB/s, nên dự đoán trần là bao nhiêu?

**Đáp án định hướng:**

- Random 4 KiB: trần **ECS 30.000 IOPS** đến trước disk 60.000 IOPS.
- Throughput xấp xỉ **30.000 × 4 / 1024 = 117,19 MiB/s**; đây là trần tính toán, không phải số benchmark được đảm bảo.
- Sequential 1 MiB: ECS **200 MiB/s** thấp hơn disk 350 MiB/s, nên ECS là trần trên.
- NAS 150 MiB/s qua mạng: tăng ESSD PL không giải quyết một cách trực tiếp; phải kiểm tra NAS và client network.
- Khi ECS nâng lên 400 MiB/s, disk 350 MiB/s có thể trở thành trần tiếp theo, nếu không có giới hạn khác.

### 21.4. Phần B — Thiết kế benchmark

Thiết kế ít nhất ba phép đo trên **sandbox**:

| Bài đo | Môi trường | Cấu hình gợi ý | Chỉ số cần thu |
| --- | --- | --- | --- |
| B1 | ESSD test file | fio randread, 4 KiB, QD khác nhau | IOPS, clat p95/p99, queue depth |
| B2 | ESSD test file | fio sequential read, 1 MiB | MiB/s, CPU, storage bandwidth |
| B3 | NAS test directory | Đọc file lớn trên một và nhiều ECS | MiB/s, NFS stats, network và latency |
| B4 | NAS test directory | Tạo/đọc nhiều file nhỏ | Metadata ops/s, p95, retransmissions |

Yêu cầu ghi rõ test file path, không ghi vào live DB, không dùng raw device, có thời gian thử nghiệm được phê duyệt và có đủ dung lượng.

### 21.5. Phần C — Đề xuất cải thiện

Giải thích khi nào nên:

- Tăng **ESSD PL/provisioned performance**.
- Thay **ECS instance type** có I/O limit cao hơn.
- Tách WAL/data/temp lên các disk khác nhau.
- Chuyển dữ liệu dùng chung sang NAS hoặc thay loại NAS phù hợp workload.
- Chuyển object lớn sang OSS và dùng SDK/lifecycle phù hợp.
- Tối ưu batch chunk size, concurrency, cache, read-ahead và parallel upload.
- Giảm tail latency bằng cách bớt queue depth thay vì cố tăng IOPS vô hạn.

Mỗi đề xuất phải có **giả thuyết**, **metric xác minh**, **ước tính chi phí** và **phương án rollback**.

### 21.6. Tiêu chí hoàn thành

Bài thực hành đạt khi người học:

- Dùng đúng đơn vị IOPS, KiB/MiB/s, ms.
- Tính được giới hạn theo min(disk, instance, workload) và IO size.
- Tách đường **ESSD block** với đường **NAS network file**.
- Có benchmark với pattern và queue depth ghi rõ, không phá dữ liệu.
- Phân biệt latency ứng dụng, OS và disk, kiểm tra p99.
- Có dashboard/alert và kế hoạch phục hồi/backup.
- Kết luận có bằng chứng chứ không chỉ “thấy disk đang chậm thì mua PL cao hơn”.

## 22. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Disk 100.000 IOPS thì mọi ứng dụng đều đạt 100.000 IOPS” | Phụ thuộc IO size, QD, latency, read/write mix, ECS và pattern |
| “IOPS cao đồng nghĩa throughput cao” | Throughput xấp xỉ IOPS × IO size, có trần độc lập |
| “Average latency tốt là đủ” | p95/p99 có thể gây timeout trong request nhiều bước |
| “Thêm một disk là cộng đôi tốc độ” | Có thể bị ECS aggregate I/O limit hoặc ứng dụng không chia tải |
| “Tăng vCPU/RAM là tăng disk I/O vô hạn” | ECS có giới hạn I/O riêng; từng family/size khác nhau |
| “Nâng ESSD PL giải quyết mọi vấn đề” | Vô ích nếu giới hạn nằm ở ECS, network, DB logic hoặc NAS |
| “NAS và ESSD có cùng cơ chế đo IOPS” | NAS chịu network, metadata, NFS và service limits |
| “fio nhanh tức database cũng nhanh” | Query plan, WAL, lock, cache và transaction làm workload khác |
| “Cùng kết quả throughput thì latency giống nhau” | QD, concurrency và tail latency có thể hoàn toàn khác |
| “Snapshot là backup database nhất quán tức thì” | Cần ứng dụng phối hợp và kiểm thử khôi phục |
| “OSS có thể thay cloud disk POSIX cho mọi phần mềm” | Object semantics khác block/file filesystem |
| “Burst performance là khả năng liên tục và miễn phí” | Burst có điều kiện, hạn mức và billing theo sản phẩm |

## 23. Checklist vận hành trước production

- [ ] Đã xác định workload I/O: random/sequential, block size, read/write mix và concurrency.
- [ ] Đã đo **IOPS, throughput, average và p95/p99 latency** bằng cùng phương pháp.
- [ ] Đã xác định loại cloud disk/NAS, capacity, PL và provisioned/burst settings.
- [ ] Đã tra **per-disk** và **per-ECS-instance** IOPS/throughput limits.
- [ ] Đã kiểm tra disk throughput/IOPS là **baseline hay burst** và chi phí kèm theo.
- [ ] Đã kiểm tra đường NAS: mount target, NFS version, ENI/network limit, metadata và retransmits.
- [ ] Đã đo filesystem, cache, database configuration, CPU, memory và queue depth.
- [ ] Đã thử benchmark trên **file test an toàn**, không trên raw device có dữ liệu.
- [ ] Đã kiểm tra nhiều disk có cùng chạm trần ECS aggregate hay không.
- [ ] Đã kiểm tra disk free space, inode, snapshot, backup và restore.
- [ ] Đã cấu hình SG/RAM/encryption phù hợp cho storage và ứng dụng.
- [ ] Đã tính chi phí ECS + disk + NAS + snapshot + network + monitoring.
- [ ] Đã kiểm tra SLO/latency và rollback sau thay đổi disk/instance type.
- [ ] Đã lập dashboard/alerts cho saturation, capacity, tail latency và lỗi I/O.
- [ ] Đã ghi owner, phiên bản cấu hình và ngày rà soát lại performance.

## 24. Nguồn tham khảo và cách xác minh thông số chính thức

Khi cần triển khai trên Alibaba Cloud, nên đối chiếu **tài liệu phiên bản hiện hành** của các phần sau:

1. **Elastic Compute Service (ECS) — Instance families / instance type specifications:** số vCPU, RAM, disk IOPS, disk bandwidth, network bandwidth, số disk/ENI, quota theo instance.
2. **Elastic Block Storage (EBS) — Cloud disk categories / ESSD performance:** đặc tính ESSD, performance level, baseline IOPS, throughput, capacity và hiệu năng tùy loại disk.
3. **ESSD AutoPL — Baseline, provisioned IOPS and burst:** cách đặt hiệu năng, điều kiện giới hạn và billing riêng.
4. **ECS — Storage I/O performance:** giới hạn cloud disk I/O của instance family/size, đặc biệt khi gắn nhiều disk.
5. **ECS — Network and storage bandwidth configuration:** tùy chọn điều chỉnh chia sẻ bandwidth trên các type đủ điều kiện.
6. **Apsara File Storage NAS — Performance / file system types:** throughput, latency, metadata và điều kiện mount; xem các tính năng cụ thể của NAS loại đang dùng.
7. **NAS — NFS mount best practices và troubleshooting:** mount options, network path, retransmissions, concurrent client và quyền truy cập.
8. **CloudMonitor — ECS/EBS/NAS metrics:** tên metric, đơn vị, granularity và cơ chế cảnh báo.
9. **Snapshots, Backup và Data Security:** consistency, encryption, vòng đời và thử nghiệm khôi phục.
10. **Pricing Calculator và Billing:** đơn giá cloud disk theo capacity/PL/provisioned, NAS tier, snapshot, ECS và network theo region.

Trang tài liệu tổng hợp để bắt đầu tra cứu: **https://www.alibabacloud.com/help/**. Chọn đúng sản phẩm, region và loại tài nguyên thay vì sao chép thông số từ một family khác. Các giá trị minh họa trong bài **không phải giới hạn SLA hoặc giá mua được bảo đảm**.

**Kết luận:** Hiệu năng lưu trữ là kết quả của cả chuỗi **ứng dụng → filesystem/OS → giới hạn ECS instance → cloud disk**, hoặc **ứng dụng → NFS/client/network → NAS**. IOPS đo số thao tác, throughput đo lượng dữ liệu và latency đo thời gian hoàn tất; chúng liên hệ nhưng không thay thế nhau. Khi chọn ESSD, NAS và ECS, chỉ tăng tài nguyên sau khi xác định đúng nút cổ chai, kiểm thử an toàn, giữ dự phòng p99 latency và kiểm soát độ tin cậy lẫn chi phí.
