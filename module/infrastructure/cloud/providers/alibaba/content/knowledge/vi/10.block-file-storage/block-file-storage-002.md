# Cloud disk và các tiêu chí lựa chọn hiệu năng

## 1. Vì sao chọn cloud disk không chỉ là chọn số GiB?

Một máy chủ ECS có thể đủ CPU và RAM nhưng ứng dụng vẫn chậm: truy vấn cơ sở dữ liệu tăng độ trễ, tiến trình xử lý log bị nghẽn, sao lưu kéo dài hoặc các request phải đợi đọc/ghi ổ đĩa. Thêm dung lượng không giải quyết được mọi trường hợp, vì hiệu năng storage còn phụ thuộc **IOPS, throughput, latency, kích thước thao tác I/O, mức song song, loại đĩa và giới hạn của ECS**.

**Alibaba Cloud Elastic Block Storage (EBS)** cung cấp các **cloud disk** dạng lưu trữ khối cho ECS. Máy nhìn thấy một thiết bị block, sau đó có thể phân vùng, tạo file system, mount và cho ứng dụng đọc/ghi. Các dòng disk được thiết kế cho nhu cầu từ đĩa hệ thống giá hợp lý đến workload database và phân tích dữ liệu có lưu lượng I/O cao. Nếu dùng sai loại, có thể gặp độ trễ lớn hoặc phải trả phí cho hiệu năng mà workload không bao giờ sử dụng.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu việc xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu tới container, serverless, tích hợp sự kiện, giám sát và tối ưu chi phí. Bài thuộc chương **Lưu trữ khối và tệp** này tập trung vào **Cloud disk và các tiêu chí lựa chọn hiệu năng**, với ví dụ thực hành cho ECS chạy Java/Spring Boot, cơ sở dữ liệu và tác vụ xử lý file.

Sau bài học, người học có thể:

- Phân biệt **block storage**, **file storage**, **object storage** và local disk; quyết định khi nào nên dùng cloud disk.
- Giải thích IOPS, throughput, latency, p95/p99, I/O size, read/write ratio, queue depth và dữ liệu burst.
- Nhận biết các loại **ESSD PL0/PL1/PL2/PL3**, **ESSD AutoPL**, **ESSD Entry** và những lựa chọn kế thừa.
- Ước lượng hiệu năng của ESSD theo dung lượng, đồng thời kiểm tra giới hạn I/O của ECS.
- Đề xuất disk phù hợp workload thực tế, quan sát và benchmark bằng fio trên **đĩa thử nghiệm**, không làm hỏng dữ liệu.
- Chuẩn bị gắn/mount, mở rộng dung lượng, snapshots, backup, độ sẵn sàng, mã hóa và ngân sách.

## 2. Cloud disk là lưu trữ khối, không phải OSS hay NAS

| Loại lưu trữ | Ứng dụng thấy gì? | Truy cập thường gặp | Trường hợp sử dụng |
|---|---|---|---|
**Cloud disk (EBS)** | Block device gắn ECS, ví dụ `/dev/vdb` hoặc NVMe device | I/O block qua hệ điều hành; file system do OS quản lý | OS disk, database tự vận hành trên ECS, thư mục làm việc, journal |
**File Storage NAS** | File system mạng, đường dẫn mount chia sẻ | Giao thức tệp được sản phẩm hỗ trợ | Nhiều máy cần đọc/ghi cây thư mục dùng chung, ứng dụng shared files |
**Object Storage Service (OSS)** | Object trong bucket và key | API HTTP/SDK, upload/download object | Ảnh/video, tài liệu, backup artifact, dữ liệu tĩnh, data lake |
**Local disk / instance store** | Đĩa lưu trữ gắn với phần cứng ECS tương ứng | Local I/O, hiệu năng phụ thuộc instance | Scratch, cache, dữ liệu có khả năng tái tạo; cần kế hoạch mất instance |

**Cloud disk không mặc định cho phép nhiều ECS gắn cùng một filesystem để ghi đồng thời.** Hầu hết disk được gắn một ECS ở một thời điểm; một số ESSD hỗ trợ **multi-attach** nhưng cần điều kiện instance/zone và cluster file system hoặc application điều phối ghi phù hợp. Nếu dùng ext4/XFS thông thường ở chế độ đọc-ghi đồng thời trên nhiều máy có thể hỏng metadata và dữ liệu.

**Cloud disk cũng không phải object storage.** Một ECS có thể mount XFS trên ESSD và mở các file như `/var/lib/mysql`; một ứng dụng upload ảnh lên OSS bằng SDK thì không cần format hay mount cloud disk cho ảnh. Nếu nhiều pod hoặc nhiều ECS cần cùng một cây thư mục, hãy đánh giá NAS hoặc kiến trúc ứng dụng thay vì cố giải quyết bằng một data disk duy nhất.

## 3. Cloud disk nằm ở đâu trong đường I/O của ECS?

```mermaid
flowchart TB
    USER["Client / job / request"]
    APP["Ứng dụng: Spring Boot, DB, worker"]
    OS["OS: page cache, filesystem, block I/O scheduler"]
    EC["Giới hạn storage I/O của ECS instance"]
    DISK["Alibaba Cloud ESSD / AutoPL"]
    SNAP["Snapshot / backup policy"]
    USER --> APP --> OS --> EC --> DISK
    DISK -. "Bản sao điểm thời gian được lên lịch" .-> SNAP
```

Một request có thể được phục vụ từ **RAM/page cache** mà không chạm cloud disk. Khi phải đọc/ghi đĩa, Linux file system, bộ lập lịch I/O, queue và driver sẽ phát lệnh xuống thiết bị. Lệnh tới EBS phải tuân theo **giới hạn disk** và **giới hạn storage I/O của instance type**. Một disk quảng cáo mức tối đa cao không bảo đảm ECS nhỏ đạt được mức đó.

Nút nghẽn có thể xuất hiện ở:

1. Ứng dụng: lock, query SQL, transaction, đồng bộ ghi `fsync`.
2. Filesystem/OS: journal, cache miss, I/O scheduler, quá nhiều thao tác nhỏ.
3. ECS host: giới hạn IOPS/throughput của instance family hoặc số đĩa gắn.
4. Cloud disk: mức IOPS/throughput/latency của loại đĩa và dung lượng.
5. Workload: queue depth thấp, truy cập ngẫu nhiên, burst hoặc nhiều tác vụ cùng dùng disk.

Vì vậy, trước khi nâng PL, hãy tìm xem **disk đang nghẽn thật hay chỉ đang chờ ứng dụng/database**.

## 4. Bộ chỉ số hiệu năng phải xem cùng nhau

| Chỉ số | Đơn vị | Ý nghĩa | Dễ hiểu nhầm |
|---|---|---|---|
**IOPS** | Operations/second | Số lệnh đọc/ghi hoàn thành mỗi giây | Không nói mỗi lệnh bao nhiêu byte hoặc có bao nhiêu request chậm |
**Throughput** | MiB/s hoặc MB/s | Tổng dữ liệu chuyển mỗi giây | Cao không nhất thiết đồng nghĩa IOPS cao |
**Latency** | ms hoặc μs / I/O | Thời gian hoàn tất một thao tác | Average đẹp vẫn có thể có p99 rất xấu |
**I/O block size** | 4 KiB, 16 KiB, 128 KiB, 1 MiB… | Kích thước mỗi lệnh | IOPS tối đa ở 4 KiB không dự đoán throughput tuần tự lớn |
**Read/write ratio** | %, ví dụ 70/30 | Tỷ lệ lệnh đọc và ghi | Hai workload cùng IOPS có áp lực khác nhau |
**Random/sequential** | Kiểu truy cập | Rải khắp block hay liên tục trên disk | Benchmark tuần tự không đại diện OLTP |
**Queue depth / concurrency** | Số lệnh đang chờ | Số I/O có thể được pipeline song song | Đẩy queue quá cao có thể làm tail latency tăng |
**p95/p99 latency** | ms | 95%/99% I/O thấp hơn ngưỡng đo | Một số ít I/O chậm có thể kéo dài request end-to-end |
**Utilization/await** | %, ms | Tín hiệu OS về hoạt động và chờ I/O | Cần giải thích theo driver, kernel và parallel queue |

### 4.1. Mối quan hệ IOPS, block size và throughput

Trong tình huống lý tưởng, với block size ổn định:

```text
Throughput (MiB/s) ≈ IOPS × I/O_size (KiB) / 1024

Ví dụ với 4 KiB:
  10.000 IOPS × 4 KiB / 1024 ≈ 39,1 MiB/s

Ví dụ với 128 KiB:
  10.000 IOPS × 128 KiB / 1024 ≈ 1.250 MiB/s
  Nhưng kết quả thực tế vẫn bị giới hạn bởi throughput cap của disk/ECS.
```

Nếu một ESSD có IOPS cap 10.000 và throughput cap 180 MB/s, phép tính 1.250 MiB/s **không có nghĩa** đạt 1.250 MiB/s. Giới hạn throughput sẽ chặn trước. Ngược lại, truy cập 4 KiB ngẫu nhiên có thể chạm IOPS limit khi lượng MB/s còn thấp.

**Phân biệt MB và MiB:** 1 MiB = 1.048.576 byte; 1 MB theo hệ thập phân = 1.000.000 byte. Bảng sản phẩm có thể ghi MB/s hoặc GB/s; khi so với `fio`/`iostat` cần đổi đơn vị đúng.

### 4.2. Queue depth và latency

Một cách ước lượng trong hệ thống ổn định dựa trên Little's Law:

```text
Số I/O đang xử lý trung bình ≈ IOPS × latency trung bình (giây)

Ví dụ:
  20.000 IOPS × 0,001 giây ≈ 20 I/O đồng thời
```

Đây là **mô hình tư duy**, không phải công thức đạt IOPS theo cấu hình một chiều. Nếu workload chỉ cho phép một I/O đang chờ, có thể không đạt IOPS tối đa của disk. Tăng `iodepth` hoặc `numjobs` giúp dùng hết năng lực trong benchmark nhưng cũng có thể đẩy p99 lên cao. Với database cần đọc/ghi đồng bộ, **p95/p99** thường quan trọng không kém thông lượng trung bình.

## 5. Những loại cloud disk hiện có

Tài liệu ECS tháng 8–9/2026 phân biệt nhóm ESSD mới và một số dòng trước đây. Các mức dưới đây là **giới hạn tối đa theo sản phẩm**, không phải cam kết cho mỗi disk có dung lượng bất kỳ:

| Loại | Dung lượng tham khảo mỗi disk | Max IOPS/disk | Max throughput/disk | Hướng chọn |
|---|---|---|---|---|
**ESSD Entry** | 10–32.768 GiB | 6.000 | 150 MB/s | ECS phổ thông/giá hợp lý được hỗ trợ; workload nhẹ |
**ESSD PL0** | 1–65.536 GiB | 10.000 | 180 MB/s | Disk hệ thống và ứng dụng vừa/nhẹ |
**ESSD PL1** | 20–65.536 GiB | 50.000 | 350 MB/s | Database/ứng dụng SMB, workload ổn định |
**ESSD PL2** | 461–65.536 GiB | 100.000 | 750 MB/s | Database/log processing tải cao hơn |
**ESSD PL3** | 1.261–65.536 GiB | 1.000.000 | 4.000 MB/s | Workload I/O rất cao và ECS đủ năng lực |
**ESSD AutoPL** | 1–65.536 GiB | Tới 1.000.000 với burst phù hợp | Tới khoảng 4 GB/s với burst | Cần tách dung lượng và hiệu năng, tải biến thiên |
**ESSD zone-redundant (Regional ESSD)** | 10–65.536 GiB theo hỗ trợ | 50.000 | 350 MB/s | Bảo vệ dữ liệu trước lỗi một zone khi dùng vùng hỗ trợ |
**Standard SSD, Ultra, Basic** | Theo giới hạn sản phẩm cũ | Phụ thuộc loại | Phụ thuộc loại | Dòng thế hệ trước, cân nhắc nâng/đổi theo quy trình |

**Lưu ý khác biệt:** ESSD Entry không hỗ trợ mọi instance family; thường dành cho instance kinh tế hoặc nhóm được phép. ESSD Regional/zone-redundant có phạm vi region, zone, loại disk và điều kiện attach khác ESSD một zone. Các giới hạn trên cần xem lại khi mua vì khả năng có thể thay đổi theo region, instance và thời điểm.

### 5.1. ESSD PL0–PL3: dung lượng và hiệu năng gắn nhau

Với ESSD truyền thống, IOPS và throughput tính theo dung lượng `C` (GiB), có giới hạn theo PL:

| Mức | IOPS tối đa theo `C` | Throughput tối đa theo `C` (MB/s) |
|---|---|---|
PL0 | `min(1800 + 12 × C, 10000)` | `min(100 + 0,25 × C, 180)` |
PL1 | `min(1800 + 50 × C, 50000)` | `min(120 + 0,5 × C, 350)` |
PL2 | `min(1800 + 50 × C, 100000)` | `min(120 + 0,5 × C, 750)` |
PL3 | `min(1800 + 50 × C, 1000000)` | `min(120 + 0,5 × C, 4000)` |

Đây là công thức của **trần hiệu năng disk**, chưa xét giới hạn ECS, độ trễ mục tiêu, QD hoặc đặc điểm đọc/ghi. PL2/PL3 còn có **dung lượng tối thiểu tương ứng**, nên không thể chỉ chọn “PL3 40 GiB” vì muốn 1 triệu IOPS.

Ví dụ **PL0 200 GiB**:

```text
IOPS cap       = min(1.800 + 12 × 200, 10.000)
               = 4.200 IOPS
Throughput cap = min(100 + 0,25 × 200, 180)
               = 150 MB/s
```

Ví dụ **PL1 500 GiB**:

```text
IOPS cap       = min(1.800 + 50 × 500, 50.000)
               = 26.800 IOPS
Throughput cap = min(120 + 0,5 × 500, 350)
               = 350 MB/s
```

Các con số phải được đọc cùng nhu cầu: nếu Spring Boot đọc 700 IOPS và p99 thấp, trả tiền nâng PL1 → PL2 chưa chắc cải thiện trải nghiệm. Nếu một database cần 20.000 random write IOPS, PL0 200 GiB rõ ràng không đủ về trần disk và phải chọn phương án khác.

### 5.2. ESSD AutoPL: tách hiệu năng và dung lượng

ESSD AutoPL có ba thành phần:

1. **Baseline performance:** gồm trong mức dung lượng đã mua, tăng theo GiB tới giới hạn.
2. **Provisioned performance:** mua thêm IOPS mà không cần tăng dung lượng; có giới hạn của loại disk.
3. **Performance burst:** tăng hiệu năng tạm thời khi tải tăng, có thể phát sinh khoản phí tùy cách dùng.

Theo tài liệu tháng 8/2026, baseline AutoPL có:

```text
Baseline IOPS
  = max(min(1.800 + 50 × C, 50.000), 3.000)

Baseline throughput (MB/s)
  = max(min(120 + 0,5 × C, 350), 125)

Với C = 200 GiB:
  baseline IOPS       = 11.800
  baseline throughput = 220 MB/s
```

**Provisioned IOPS** tăng khả năng đáp ứng ổn định khi capacity tương đối nhỏ, còn **burst** có thể đáp ứng spike ngắn nhưng cần quan sát mức tiêu thụ và hóa đơn. Tài liệu mô tả với từng 1 IOPS provisioned có lượng throughput tương đương 16 KiB; không suy ra mọi workload 128 KiB đều có thể duy trì max IOPS. Các giới hạn provisioned/burst, mật độ IOPS/GiB và phí theo thời gian/khối lượng sử dụng phải kiểm tra theo instance/disk thực.

Điểm đáng giá của AutoPL là **không phải tăng capacity vô ích chỉ để có IOPS cao hơn**. Điểm cần trả giá là khả năng có thêm các dòng phí provisioned performance và burst, nên đặt budget và theo dõi peak.

## 6. Giới hạn của ECS có thể thấp hơn trần disk

Một cloud disk đạt mức quảng cáo chỉ khi:

- ECS instance family đủ **storage IOPS/bandwidth**, có protocol và quota tương thích.
- Workload tạo đủ concurrent I/O, I/O size phù hợp và không bị bottleneck ở app/OS.
- Disk type, capacity, provisioned level/burst đúng mục tiêu.
- Các disk khác cùng trên ECS không tranh nhau tài nguyên I/O instance.

```mermaid
flowchart LR
    W["Workload I/O: size, concurrency, read/write"]
    FS["Filesystem, cache, block driver"]
    EC["ECS storage IOPS / bandwidth limit"]
    D["Disk IOPS / throughput limit"]
    REAL["Hiệu năng quan sát được"]
    W --> FS --> EC --> D --> REAL
    NOTE["Giới hạn thực tế: disk, ECS và workload - yếu tố nào chạm trước"]
    EC -.-> NOTE
    D -.-> NOTE
```

Ví dụ: một disk có throughput cap 750 MB/s nhưng ECS instance chỉ hỗ trợ **400 MB/s storage I/O** thì việc chuyển lên disk có cap 4.000 MB/s **không làm** tăng throughput thực tới 4.000. Ngược lại, nếu instance đủ lớn nhưng workload I/O 4 KiB QD1, thông lượng cũng thấp do độ trễ/queue depth.

Trước khi chọn PL2/PL3, xác minh ở **ECS instance family specification**: max IOPS, storage bandwidth, số disk cho phép, NVMe support và các giới hạn được cấu hình theo instance size. Không dùng thông số “max của cả dòng sản phẩm” thay cho thông số của máy thực.

## 7. Chọn disk theo đặc tính workload

| Workload | I/O profile cần đo | Ưu tiên | Gợi ý khởi đầu có điều kiện |
|---|---|---|---|
OS disk cho API nhỏ | Boot, thư viện, log nhẹ, đọc tuần tự nhỏ | Giá/capacity, độ ổn định | ESSD PL0 hoặc Entry nếu instance hỗ trợ |
Spring Boot đọc config và ghi log | Nhiều I/O nhỏ, đọc code từ page cache | Latency, log burst | PL0/PL1; ưu tiên log rotation/đẩy log đi |
MySQL/PostgreSQL tự quản lý trên ECS | Random reads/writes, fsync, WAL, p99 | IOPS và tail latency, dữ liệu an toàn | PL1/AutoPL; PL2/PL3 sau đo tải |
Redis/cache trong memory có AOF | Chủ yếu RAM, flush/snapshot có spike | Write latency theo chu kỳ | PL0/PL1 hoặc AutoPL tùy persistence |
Elasticsearch, index/search | Random I/O, ghi tuần tự segment, compaction | IOPS, throughput, disk capacity | PL1/PL2/AutoPL với ECS đủ mạnh |
Batch ETL/đọc file lớn | Sequential I/O 128 KiB–1 MiB | Throughput MB/s và CPU | Disk có throughput đủ; xem AutoPL nếu spike |
Media transcoding / scratch | Đọc/ghi file lớn, có thể tái tạo | Throughput, capacity, cost | Cloud disk hoặc local disk theo yêu cầu mất dữ liệu |
Shared files giữa nhiều ECS | File operation, locking, nhiều writer | File semantics, concurrency | Ưu tiên NAS, không gắn ext4 RW nhiều host |
Ảnh sản phẩm/tài liệu công khai | Object, HTTP GET, nhiều client | Distribution/CDN và storage cost | OSS thay vì tăng cloud disk cho ECS |

**Tách workload khi cần:** database, log, temporary file và backup chung một disk có thể gây cạnh tranh I/O. Một cách thiết kế là đặt data/WAL/log trên data disk riêng hoặc dùng dịch vụ database quản lý. Tuy nhiên, nhiều disk **không tự giúp** nếu ECS đã chạm giới hạn storage I/O tổng.

Không nhầm ESSD dùng cho **ECS tự cài MySQL** với cấu hình storage của **ApsaraDB RDS**: dịch vụ managed database có cơ chế, giới hạn và bảng giá riêng; không tạo một ECS data disk rồi gắn trực tiếp vào RDS managed service.

## 8. Quy trình sizing có thể giải thích và đo được

### 8.1. Thu thập dữ liệu trước khi mua

Ghi tối thiểu trong giờ thường và cao điểm:

- Dung lượng đã dùng và tăng trưởng dữ liệu theo tháng, retention/snapshot.
- Read/write IOPS, throughput, p50/p95/p99 latency, QD và percentiles load.
- I/O size distribution: 4–16 KiB random hay 128 KiB–1 MiB tuần tự.
- Peak kéo dài bao lâu, có theo đợt campaign/sale hay ổn định 24/7.
- Các disk đang chia cùng ECS instance, CPU, RAM/page cache và network utilization.
- Mục tiêu nghiệp vụ: p99 checkout, thời gian backup/restore, RTO/RPO, ngân sách.

### 8.2. Ví dụ sizing database nhỏ

Giả định một database được chạy **trên ECS** (không phải RDS managed):

```text
Dung lượng dữ liệu hôm nay:                280 GiB
Tăng trưởng dự kiến 12 tháng:               100 GiB
Dung lượng tạm/maintenance cần dự phòng:    80 GiB
Kích thước disk đề xuất ban đầu:           500 GiB (làm tròn)

Tải đo thực tế:
  peak random IOPS:                       15.000
  peak throughput:                        200 MB/s
  p99 latency mục tiêu:                   do nhóm SRE/DBA đặt theo SLO
```

Với **PL1 500 GiB**, giới hạn tính được là khoảng 26.800 IOPS và 350 MB/s, **về mặt trần disk** đủ so với peak nêu trên. Nhưng vẫn cần chọn ECS có giới hạn tương ứng và thử p99 ở workload đọc/ghi thật. ESSD AutoPL 500 GiB cũng là ứng viên nếu tải có spike hoặc cần provisioned performance; không mặc định nó rẻ hơn PL1.

Ngược lại, một database có 15.000 IOPS nhưng thường chỉ cần 5.000 IOPS, peak 2 phút mỗi giờ có thể cân nhắc AutoPL burst theo chi phí/độ ổn định đo được. Nếu peak giữ 12 giờ/ngày, trả phí burst liên tục có thể không phải phương án tốt; xem provisioned performance hoặc loại disk có baseline đủ.

### 8.3. Capacity planning không đồng nghĩa chỉ cộng file size

Khi tính dung lượng cần xét index, transaction log, WAL/binlog, compaction, temp sort, backup tạm, replication, dữ liệu bị xóa chưa reclaim và headroom. Disk 99% đầy có thể làm file system/database lỗi dù IOPS vẫn còn dư. Xác định ngưỡng cảnh báo **used% và tốc độ tăng**; việc tăng cloud disk capacity có thể cần thao tác mở rộng partition/filesystem sau đó.

## 9. System disk, data disk và vòng đời tài nguyên

### 9.1. Vai trò và liên kết tới ECS

| Thuộc tính | System disk | Data disk |
|---|---|---|
Vai trò | Hệ điều hành, boot, thư viện và config hệ thống | Database, file ứng dụng, log, dữ liệu |
Cách tạo | Gắn với ECS/image khi tạo máy | Tạo cùng ECS hoặc tạo riêng rồi attach |
Khởi tạo | Thường đã được cấu hình từ image | Disk trống cần khởi tạo; disk từ snapshot thường đã có dữ liệu |
Thay đổi | Có thể liên quan reboot/OS, yêu cầu cẩn trọng | Thường tách được khỏi ECS trong điều kiện cho phép |
Xóa ECS | Chính sách release system disk gắn với vòng đời ECS | Data disk có lựa chọn release with instance cần kiểm tra |
Snapshot | Có thể snapshot; restore ảnh hưởng OS | Snapshot/restore dữ liệu, phải xét consistency ứng dụng |

**Một data disk không đồng nghĩa một database có HA.** Nếu chạy MySQL trên đúng một ECS và một data disk, lỗi ECS, lỗi ứng dụng hoặc sai thao tác vẫn có thể làm gián đoạn. Disk durability và khả năng khôi phục là các đặc tính khác nhau.

### 9.2. Availability Zone và điều kiện attach

Cloud disk ESSD thông thường có dữ liệu dự phòng **bên trong một Availability Zone** (locally redundant); disk có thể chỉ attach vào ECS đáp ứng cùng zone và điều kiện instance type. **Regional ESSD / zone-redundant ESSD** là loại riêng có lưu dữ liệu đa zone trong phạm vi hỗ trợ, không thể suy ra mọi ESSD thông thường đều phục hồi một zone bị mất mà không cần replication.

Nếu muốn một dịch vụ thật sự chịu được mất zone, cần thiết kế cả:

- Compute ở nhiều zone; triển khai ứng dụng theo mô hình HA.
- Dữ liệu có replication/failover hoặc storage loại zone-redundant được hỗ trợ.
- Network, DNS/load balancer, authentication, secrets và routing phù hợp.
- Kiểm thử failover và xác nhận RTO/RPO thay vì chỉ đọc SLA của disk.

### 9.3. Multi-attach không dành cho mọi filesystem

Theo tài liệu ECS, multi-attach là khả năng riêng của những ESSD/instance/NVMe được hỗ trợ. **Gắn được cùng một block device lên nhiều ECS không cung cấp distributed locking hoặc coherent filesystem**. Nếu hai ECS mount ext4/XFS đọc-ghi độc lập, có thể gây hỏng dữ liệu. Chỉ triển khai multi-attach khi ứng dụng/file system đã được thiết kế để phối hợp ghi, có cơ chế fencing và failover. Nếu nhu cầu chỉ là chia sẻ file thông thường giữa ECS, NAS thường rõ ràng hơn.

## 10. Đo hiệu năng đúng cách trước khi nâng cấp

### 10.1. Ba tầng quan sát

**Tầng sản phẩm cloud disk:** quan sát IOPS, throughput, latency, queue hoặc các metric được ECS/EBS/CloudMonitor hỗ trợ. Gắn đúng disk ID, instance ID, zone và loại disk vào dashboard. Alibaba Cloud mô tả khả năng xem IOPS/throughput/latency ở ECS console, EBS console hoặc CloudMonitor.

**Tầng OS/filesystem:** `iostat`, `lsblk`, `df`, `pidstat`, metrics của Prometheus/node exporter khi có. Chỉ số `await` cao có thể phản ánh cả queueing và thời gian phục vụ; không so nó 1:1 với một latency metric cloud không cùng cách đo.

**Tầng ứng dụng:** MySQL slow query/WAL fsync, Elasticsearch search/index latency, Spring Boot request p95/p99, log backlog và thời gian batch. Đây mới là lớp xác định **ảnh hưởng người dùng**.

| Tình huống | Dấu hiệu | Việc nên kiểm tra |
|---|---|---|
Disk chạm IOPS cap | IOPS gần giới hạn, throughput còn thấp, latency tăng | Random I/O size nhỏ, QD, loại disk/PL |
Disk chạm throughput cap | MB/s gần trần, IOPS chưa cao | Sequential I/O lớn, giới hạn MB/s |
ECS chạm host bandwidth | Nhiều disk đều chậm, tổng throughput gần giới hạn instance | ECS family, storage bandwidth, contention |
Ứng dụng QD thấp | Disk metric chưa tới cap, response chậm | Synchronous I/O, blocking thread, query path |
Cache làm sai số đo | Lần 2 nhanh do page cache, disk IOPS gần 0 | Direct I/O, file size, cache behavior |
Disk gần đầy | Write errors, app log về ENOSPC, compaction/backup thất bại | Filesystem capacity, inode, temp space |
Tải burst không lường trước | Spike IOPS khi campaign/backup, thời điểm khác bình thường | AutoPL burst, billing, cron/backup scheduling |

### 10.2. Benchmark phải đại diện workload

Một kết quả như “disk đạt 50.000 IOPS” chỉ có nghĩa trong điều kiện test rõ:

| Tham số | Ví dụ profile OLTP | Ví dụ profile batch |
|---|---|---|
Read/write | 70% read / 30% write | 100% sequential read hoặc write |
Block size | 4 KiB hoặc 16 KiB | 128 KiB – 1 MiB |
Access pattern | Random | Sequential |
Concurrency | Nhiều job/queue depth vừa phải | Một hoặc nhiều luồng stream |
Test size | Lớn hơn vùng RAM cache nếu đo I/O thật | Đủ lớn để duy trì tải |
Metrics | IOPS, p95/p99 latency, write stall | MiB/s, CPU, thời gian hoàn thành |
Điều kiện đo | Disk và host đã ổn định, không có tải lạ | Theo thời gian batch thực tế |

Không chọn loại disk chỉ từ một bài benchmark 4K random read khi workload chính là stream file lớn. Và không đánh giá p99 write latency bằng một phép đo chỉ có read.

## 11. Dùng fio an toàn trong môi trường thử nghiệm

**fio (Flexible I/O Tester)** là công cụ phổ biến để mô phỏng random/sequential I/O. Alibaba Cloud có hướng dẫn đo ESSD bằng fio trên raw disk để ít bị tác động bởi file system. Tuy nhiên, **fio có thể ghi đè hoặc phá hủy dữ liệu**, nhất là khi dùng `--filename=/dev/...` với `rw=write/randwrite`.

Trong bài học, để giảm rủi ro, chỉ benchmark trên **ECS test với một data disk trống riêng** và **file được tạo riêng cho phép thử**, không dùng production, không dùng block device đang chứa dữ liệu. Nếu cần đo raw-disk performance, thực hiện theo runbook nhà cung cấp trên thiết bị hoàn toàn trống với xác nhận disk ID/serial; không tự chạy mẫu raw write trong môi trường dùng chung.

### 11.1. Kiểm tra nhận diện disk trước khi thử

```bash
# Chỉ đọc thông tin; không thay đổi dữ liệu.
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINT,MODEL,SERIAL
blkid
findmnt
df -hT

# Nếu có sysstat, xem I/O thiết bị trong thời gian ngắn.
iostat -x 1 5
```

**Không giả định** disk mới luôn là `/dev/vdb`: tên có thể là `/dev/vd*`, `/dev/xvd*` hoặc `/dev/nvme*n*` tùy instance/driver. Đối chiếu **disk ID trên console, serial, kích thước và cấu trúc file system**. Không format hoặc tạo filesystem mới trên disk đã chứa backup, snapshot hay ứng dụng thật.

### 11.2. Benchmark trên file riêng

Giả định:

- ECS test có disk đã được initialize và mount riêng tại `/mnt/bench-disk`.
- Thư mục mount này **không chứa dữ liệu cần giữ**, không nằm chung disk production.
- Còn ít nhất vài GiB dung lượng trống; test ảnh hưởng latency của mọi process dùng cùng disk.
- `fio` đã được cài từ nguồn tin cậy.

```bash
# Chạy trên ECS test đã xác minh mount riêng.
mkdir -p /mnt/bench-disk/benchmark-only

# 1) Tạo file THỬ NGHIỆM 2 GiB; lệnh này GHI dữ liệu vào file test.
fio --name=prepare-file \
  --filename=/mnt/bench-disk/benchmark-only/fio-test.dat \
  --rw=write --bs=1m --size=2G \
  --ioengine=libaio --direct=1 \
  --group_reporting=1

# 2) Đo random read 4 KiB trên chính file test.
fio --name=randread-4k \
  --filename=/mnt/bench-disk/benchmark-only/fio-test.dat \
  --rw=randread --bs=4k --size=2G \
  --ioengine=libaio --direct=1 \
  --iodepth=16 --numjobs=4 \
  --time_based=1 --runtime=60 \
  --group_reporting=1

# 3) Đo sequential read 1 MiB.
fio --name=seqread-1m \
  --filename=/mnt/bench-disk/benchmark-only/fio-test.dat \
  --rw=read --bs=1m --size=2G \
  --ioengine=libaio --direct=1 \
  --iodepth=8 --numjobs=1 \
  --time_based=1 --runtime=60 \
  --group_reporting=1
```

Các kết quả phụ thuộc loại disk, instance size, driver, filesystem và test size. Vì file 2 GiB có thể nhỏ hơn dung lượng cache của hệ thống, `direct=1` giúp hạn chế ảnh hưởng OS page cache, nhưng vẫn phải đọc điều kiện test đầy đủ. Không đưa số IOPS quan sát được thành SLA cho mọi workload.

### 11.3. Đọc fio output

- `read: IOPS=...` hoặc `write: IOPS=...`: số thao tác I/O mỗi giây.
- `BW=...MiB/s`: lượng byte truyền mỗi giây.
- `clat`, percentiles: độ trễ hoàn tất I/O, cần xem p95/p99 bên cạnh average.
- `IO depths`: mức concurrency thực tế mà fio đã duy trì.
- `Disk stats`: hoạt động block device và thông số gần kề.

Nếu đạt IOPS cao nhưng p99 tăng mạnh, benchmark chưa chắc đại diện ứng dụng có SLO chặt. Nếu tăng `iodepth` liên tục cho đến khi số IOPS đẹp hơn nhưng response time xấu hơn, không nên coi đó là tối ưu.

**Sau thử nghiệm:** xóa **đúng file và thư mục test** khi chắc chắn không cần kết quả; không dùng lệnh dọn rộng như `rm -rf /mnt` hay format lại disk gắn nhầm. Ghi loại disk, dung lượng, ECS instance type, zone, kernel, command, phiên bản fio và thời gian đo vào báo cáo.

## 12. Gắn disk mới, filesystem và mount trên Linux

Sau khi tạo data disk và attach ECS, một **disk trống** phải được khởi tạo trước khi dùng làm file system. Disk tạo từ snapshot đã có dữ liệu **không cần và không được** format lại nếu muốn giữ dữ liệu. Disk dùng trực tiếp bởi database/raw I/O cũng có thể không cần file system.

### 12.1. Quy trình an toàn

1. Kiểm tra disk ID/serial/size trên console và `lsblk`; xác nhận device **thật sự trống**.
2. Chọn layout: một file system trực tiếp trên raw device hoặc phân vùng GPT; với disk lớn hơn 2 TiB, tài liệu ECS khuyến nghị **GPT** khi phân vùng.
3. Tạo XFS hoặc ext4 theo nhu cầu, chỉ trên device/partition được xác minh trống.
4. Mount vào thư mục ứng dụng, kiểm tra ownership/permission, không mount chồng lên thư mục đang có dữ liệu quan trọng.
5. Dùng **UUID** trong `/etc/fstab` thay vì chỉ gõ tên `/dev/vdb` hoặc `/dev/nvme...`, vì tên thiết bị có thể đổi sau detach/attach.
6. Kiểm tra `mount -a`, `findmnt`, reboot trong lab và alarm cho filesystem.

Ví dụ **khung lệnh, KHÔNG chạy nguyên xi nếu chưa kiểm tra disk**:

```bash
# Các lệnh an toàn để kiểm tra trước khi format:
lsblk -f
lsblk -o NAME,TYPE,SIZE,MOUNTPOINT,UUID,SERIAL
blkid

# Các thao tác ghi dữ liệu sau đây là ví dụ CÓ THỂ PHÁ HỦY.
# Chỉ thực hiện khi <verified-empty-device> là thiết bị mới, trống, đã
# đối chiếu disk ID/serial và được phép khởi tạo:
#
#   sudo mkfs.xfs /dev/<verified-empty-device>
#   sudo mkdir -p /srv/data
#   sudo mount /dev/<verified-empty-device> /srv/data
#   sudo blkid /dev/<verified-empty-device>
#
# Sau đó đưa UUID thực vào /etc/fstab và kiểm tra:
#   UUID=<verified-uuid>  /srv/data  xfs  defaults,nofail  0  2
```

Không lấy lệnh `mkfs` từ một tutorial rồi chạy trên device chỉ vì thấy kích thước giống. Nếu disk từ snapshot mang dữ liệu, bước chuẩn là **đọc nhận diện filesystem và mount**, không khởi tạo lại.

### 12.2. NVMe, UUID và tính ổn định tên device

Một số instance/disk gắn qua giao thức **NVMe**, thiết bị có thể mang tên `/dev/nvme1n1` thay vì `/dev/vdb`. Tên có thể thay đổi giữa các đợt boot/attach. Dùng serial/ID, `/dev/disk/by-id` hoặc UUID theo hướng dẫn OS. Nhiều mục `/etc/fstab` sai có thể làm boot treo hoặc mất mount dữ liệu; luôn thử lại sau thay đổi.

## 13. Mở rộng dung lượng và nâng loại disk

### 13.1. Mở rộng capacity có hai lớp

Sau khi mua thêm dung lượng cloud disk:

```text
Cloud control plane:
  ResizeDisk / ECS console -> block device lớn hơn

Guest OS:
  nhận kích thước mới -> mở rộng partition nếu có
  -> mở rộng filesystem -> ứng dụng dùng được dung lượng mới
```

Việc tăng cloud capacity **không tự động** mở rộng XFS/ext4/NTFS trong mọi tình huống. Theo tài liệu ECS, cloud disk không được thu nhỏ trực tiếp; chọn dung lượng và kế hoạch quản trị hợp lý. Trước resize, tạo snapshot và xác nhận khả năng khôi phục. Một số kernel/filesystem/instance cũ có ràng buộc online resize, vì vậy không áp cách làm Linux mới cho mọi image.

| Tình huống | Điều cần xác minh | Hướng xử lý |
|---|---|---|
Disk đã tăng nhưng `df -h` giữ nguyên | Partition/file system chưa mở rộng | Mở rộng đúng partition và filesystem |
XFS đã mount | Lệnh phát triển XFS trên mountpoint | Xác minh device, dùng công cụ tương ứng |
ext4 | Partition và `resize2fs`; hỗ trợ online/offline | Xác minh kernel/file system trước |
Disk có MBR > 2 TiB | Giới hạn partition layout | Lên kế hoạch GPT theo tài liệu |
Disk gắn từ snapshot | Dữ liệu/filesystem đã tồn tại | Không format lại; mount/migrate hợp lệ |
Muốn giảm dung lượng | Cloud disk không shrink trực tiếp | Tạo disk mới/migrate dữ liệu theo runbook |

**Không chạy các lệnh `growpart`/`xfs_growfs`/`resize2fs` trên volume production nếu chưa biết chắc partition, mountpoint và bản sao lưu.** Với nhiều volume, snapshot theo consistency group nếu cần bảo đảm write ordering.

### 13.2. Đổi disk category/PL không phải lúc nào cũng tùy ý

Alibaba Cloud có hỗ trợ đổi loại disk hoặc nâng PL trực tiếp trong các điều kiện nhất định, nhưng khác nhau theo **subscription/pay-as-you-go**, disk cũ/mới, zone, dung lượng tối thiểu và trạng thái gắn. Một số chuyển đổi thế hệ cũ cần snapshot rồi tạo disk mới. Việc thay đổi loại có thể gây ảnh hưởng I/O trong quá trình chuyển đổi; thử nghiệm tại giờ ít tải và có snapshot/rollback.

Ví dụ:

- Muốn chuyển từ PL1 sang PL2 nhưng disk chỉ 100 GiB: **PL2 yêu cầu tối thiểu 461 GiB** trong bảng thông số hiện hành; phải xét cả tăng capacity và ngân sách.
- Muốn nâng AutoPL provisioned IOPS: có thể điều chỉnh riêng performance trong phạm vi sản phẩm mà không đổi dung lượng, nhưng có quy tắc tần suất thay đổi và phí.
- Muốn zone redundancy: xem điều kiện **Regional ESSD** và các bước chuyển đổi, không xem đây là thay đổi label đơn giản.

**Hiệu năng sau nâng loại vẫn bị giới hạn bởi ECS.** Nâng disk có thể không mang lại kết quả nếu instance chạm host I/O cap; khi đó xem tăng instance type hoặc tách workload.

## 14. Snapshot, backup và tính nhất quán dữ liệu

Cloud disk có độ bền dữ liệu cao theo thiết kế storage, nhưng không ngăn **xóa nhầm file, mã độc mã hóa dữ liệu, lỗi script, ứng dụng ghi sai hoặc sự cố logic**. ECS không tự bảo đảm mọi disk được backup chỉ vì có cloud disk. Cần có chiến lược snapshots, lưu giữ và diễn tập khôi phục.

### 14.1. Crash-consistent khác application-consistent

| Kiểu | Bảo đảm chính | Khi nào phù hợp |
|---|---|---|
**Crash-consistent snapshot** | Dữ liệu block đã ghi tới disk tại thời điểm snapshot; tương tự máy bị mất điện | Workload có khả năng crash recovery, đã kiểm thử |
**Application-consistent snapshot** | Phối hợp flush/quiesce ứng dụng/file system để tăng tính nhất quán | Database, nhiều file/WAL cần bảo toàn quan hệ |
**Snapshot consistency group** | Đồng bộ snapshot nhiều disk theo cơ chế hỗ trợ | Volume chứa dữ liệu và log tách riêng, RAID/LVM |
**Application-level backup** | Backup logical/physical DB có quy trình phục hồi | Khôi phục từng database/table, bảo đảm điểm nhất quán |

Theo tài liệu ECS cập nhật 10/2026, snapshot disk thông thường mặc định là **crash-consistent** và không bao gồm dữ liệu vẫn đang nằm trong RAM. Nếu transaction DB đã ghi vào memory nhưng chưa fsync, snapshot có thể không chứa nó. Với MySQL/PostgreSQL, cần xem công cụ backup/flush và chiến lược WAL/binlog tương ứng.

### 14.2. Chiến lược khả dụng thực tế

1. Đặt **RPO** (chấp nhận mất dữ liệu tối đa) và **RTO** (thời gian khôi phục) với chủ nghiệp vụ.
2. Chọn tự động snapshot theo lịch và retention phù hợp; xác minh chính sách có áp lên **đúng disk**.
3. Với nhiều disk dữ liệu, dùng consistency group hoặc backup ứng dụng khi cần.
4. Bảo vệ quyền xóa snapshot và disk; tách trách nhiệm quản trị backup khi có yêu cầu.
5. Diễn tập restore sang ECS test, xác minh database/file content và đo thời gian.
6. Theo dõi phí snapshot, số bản và quota; không giữ vô hạn nếu không có retention policy.

**Snapshot không thay thế replication/failover.** Có snapshot nhưng chưa có máy dự phòng/restore drill vẫn có thể mất hàng giờ để phục hồi ứng dụng. Nếu cần RPO rất thấp, cân nhắc transaction log shipping, database replication hoặc managed database HA.

## 15. Độ bền, tính sẵn sàng và giới hạn cloud disk

Trên các dòng ESSD, Alibaba Cloud công bố mức độ bền dữ liệu cao, nhưng **durability** là xác suất bảo toàn dữ liệu, còn **availability** là khả năng dịch vụ đọc/ghi được đúng lúc. Một disk có nhiều bản sao nội bộ vẫn không tự khiến ứng dụng multi-zone; nó cũng không bảo vệ trước lỗi logic dữ liệu do ứng dụng.

```mermaid
flowchart TB
    USER["Người dùng"]
    LB["ALB/NLB"]
    A["ECS Zone A + Cloud disk A"]
    B["ECS Zone B + Cloud disk B"]
    DATA["Replica/backup hoặc managed DB có HA"]
    USER --> LB
    LB --> A
    LB --> B
    A --> DATA
    B --> DATA
```

Sơ đồ mô tả hai instance phục vụ ứng dụng, không có nghĩa hai disk tự chia sẻ dữ liệu. Nếu ứng dụng cần persistence chung, phải thiết kế lớp database/replication hoặc NAS/OSS phù hợp. Khi sử dụng Regional ESSD cho khả năng zone redundancy, vẫn kiểm tra những ràng buộc về attach, filesystem, ECS và failover; đừng giả định một máy có thể đọc tiếp từ zone khác mà không có kịch bản vận hành.

Đối với disk gắn một ECS, giới hạn phần cứng, zone và điều kiện gắn khiến khôi phục ở một zone khác có thể cần **snapshot/replication/data migration** và tạo tài nguyên mới. Kịch bản DR cần được kiểm thử ở cấp ứng dụng, không chỉ cấp storage.

## 16. Mã hóa và phân quyền: hiệu năng không đánh đổi an toàn

Cloud disk thường lưu database, token hoặc dữ liệu người dùng. Chọn loại ESSD không thay thế thiết kế **mã hóa khi lưu, phân quyền RAM, kiểm soát truy cập hệ điều hành và backup**.

| Lớp | Biện pháp | Lưu ý |
|---|---|---|
Data-at-rest | Bật encryption của cloud disk được hỗ trợ | Kiểm tra thời điểm bật, KMS key và điều kiện tạo disk/snapshot |
Key management | Sử dụng KMS/khóa do tổ chức quản trị theo nhu cầu | Rủi ro mất quyền khóa có thể khiến dữ liệu không đọc được |
In-transit | TLS tới dịch vụ/database, cơ chế bảo vệ của sản phẩm | Mã hóa disk không tự mã hóa mọi kết nối ứng dụng |
RAM/IAM | Chỉ role cụ thể được tạo/attach/resize/delete disk và snapshot | Người vận hành app không cần quyền xóa snapshot |
OS/file permissions | User riêng cho database, filesystem permissions | Quyền cloud không thay thế quyền OS |
Audit | ActionTrail và log thay đổi disk, KMS, backup | Phát hiện thao tác ngoài change window |
Backup | Snapshot/app-level backup có retention và restore test | Encryption/durability không bảo vệ lỗi xóa nhầm |

Với dữ liệu nhạy cảm, cần phân biệt quyền **đọc thông qua ECS đã mount** và quyền **tạo snapshot/clone disk**. Một principal không có quyền đọc file bằng SSH vẫn có thể làm lộ dữ liệu nếu được quyền tạo snapshot rồi gắn bản sao vào ECS khác. Cấu hình RAM và chính sách snapshots phải xét đường truy cập vòng này.

### 16.1. Kiểm soát trên ECS

- Không cho tất cả ứng dụng dùng chung user `root` hay cùng filesystem khi không cần.
- Với MySQL/PostgreSQL tự quản lý, chọn user và mount option theo tài liệu database/OS; tránh chạy I/O benchmark ghi ngẫu nhiên trên volume của DB.
- Khi backup hoặc xuất dump, dùng đường được mã hóa, giữ secret trong secret manager, không đưa password vào lệnh shell có thể bị log.
- Nếu disk không còn dùng, xác nhận chính sách xóa/retain và yêu cầu xử lý dữ liệu. Không coi thao tác `umount` là xóa dữ liệu.
- Trên container/ACK, **PersistentVolume (PV)** gắn cloud disk có lifecycle, access mode và zone affinity riêng; không để workload test gắn nhầm disk production.

### 16.2. Data disk và nguy cơ xóa theo instance

Khi tạo data disk cùng ECS, kiểm tra lựa chọn **Release with Instance**. Nếu bật, việc xóa ECS có thể làm giải phóng cả disk; nếu tắt, disk có thể còn lại và tiếp tục tính phí. Với cả hai hướng, cần lifecycle policy, tag owner, snapshot/retention và xác minh trước khi release. Không dựa vào tên mountpoint hay Kubernetes PVC name để suy chắc disk được giữ lại.

## 17. Quan sát hiệu năng và cảnh báo production

Trên Alibaba Cloud, có thể theo dõi storage IOPS, throughput và latency bằng ECS/EBS console hoặc **CloudMonitor** trong phạm vi metric được hỗ trợ. Tại OS, dùng `iostat`/node exporter; tại ứng dụng dùng APM, DB metrics và tracing. Đọc số liệu **cùng khung thời gian**, tránh ghép “IOPS trung bình 5 phút” với “p99 latency 1 giây” không cùng workload.

### 17.1. Dashboard gợi ý

| Chỉ số | Nguồn | Hành động khi bất thường |
|---|---|---|
Read/write IOPS và tỷ lệ read/write | ECS/EBS/CloudMonitor | Xác định random workload hoặc ghi đột biến |
Read/write throughput | Cloud disk + OS | Kiểm tra trần MB/s của disk hoặc instance |
p95/p99 disk latency | OS/fio/app và metric cloud phù hợp | Liên hệ với SLO request, transaction |
Queue depth, `await`, utilization | `iostat -x` / metrics OS | Phát hiện queueing, throttling hoặc sync writes |
Filesystem used%, free bytes, inode | `df -h`, `df -i` | Ngăn ENOSPC, đặt ngưỡng cảnh báo tăng trưởng |
Snapshot success, age, retention | ECS snapshot policy/CloudMonitor nếu hỗ trợ | Backup thất bại hoặc bản mới nhất quá cũ |
STS/RAM và disk configuration changes | ActionTrail | Thay disk category, resize, detach/delete ngoài kế hoạch |
AutoPL provisioned/burst usage | EBS/CloudLens for EBS nếu hỗ trợ | Burst liên tục, phí vượt dự kiến |
ECS storage utilization | ECS instance spec + host metric | Xác định bottleneck host chứ không phải disk |
DB query/WAL/fsync p99 | Database/APM | Phân biệt lỗi I/O và lỗi query/application |

### 17.2. Cảnh báo theo hành vi, không chỉ theo một ngưỡng

Ví dụ minh họa, cần hiệu chỉnh bằng dữ liệu baseline:

- **Disk free dưới 15%** và tốc độ tăng khiến disk đầy trong 72 giờ: ưu tiên mở rộng hoặc dọn dữ liệu có kiểm soát.
- **Disk latency p99 tăng cùng DB transaction p99** nhưng IOPS gần cap: xem loại disk/PL và queueing.
- **Burst IOPS chiếm phần lớn tải liên tục** trong nhiều ngày: rà soát AutoPL provisioned performance và ngân sách.
- **Snapshot mới nhất quá tuổi RPO** hoặc restore drill thất bại: cảnh báo backup dù ứng dụng vẫn đang phục vụ.
- **ECS storage cap gần ngưỡng** trên nhiều disk: cân nhắc nâng ECS instance thay vì nâng từng disk.

Một số hệ đo cloud chỉ cung cấp latency trung bình hoặc độ phân giải theo phút; để có p99 thực tế cần bổ sung benchmark/workload telemetry hoặc theo dõi tại ứng dụng. Không tự suy p99 từ số trung bình.

## 18. Chi phí: tổng sở hữu quan trọng hơn giá/GiB

Chi phí cloud disk không chỉ là dung lượng × đơn giá. ESSD AutoPL có thể thêm provisioned performance và burst, snapshots có phí theo dữ liệu lưu, ECS mạnh hơn để khai thác disk cũng có phí, đồng thời backup, log và dữ liệu dự phòng có chi phí riêng.

| Thành phần | Yếu tố chi phí | Hướng kiểm soát |
|---|---|---|
Disk capacity | GiB, loại disk, billing method, thời gian tồn tại | Sizing theo tăng trưởng thật, không mua PL cao không dùng |
PL0/1/2/3 | Chênh lệch giá theo performance level | Đo trước khi nâng, tránh PL2/3 chỉ vì muốn số IOPS lớn |
AutoPL provisioned IOPS | Số IOPS mua thêm và thời gian duy trì | Đặt baseline/provisioned đủ cho tải ổn định |
AutoPL burst | Lượng hiệu năng bùng nổ và cách tính phí theo sản phẩm | Theo dõi burst cost, test campaign |
Snapshots | Dung lượng snapshot thực và thời gian lưu | Retention policy, không giữ bản thừa |
ECS instance | CPU/RAM, storage bandwidth/IOPS, NVMe support | Chọn máy đủ khai thác disk nhưng không overprovision |
Replication/HA | Disk thứ hai, zone khác, DB replication, failover | Đối chiếu RTO/RPO và giá trị nghiệp vụ |
Operations | Monitoring, fio lab, restore test, thay đổi cấu hình | Tự động hóa có kiểm soát và gắn owner |

### 18.1. So sánh hai phương án bằng TCO

Giả định hai phương án cho một workload data 200 GiB:

```text
Phương án A: ESSD PL1 với capacity đủ nhu cầu
  = capacity fee theo disk type và billing period

Phương án B: ESSD AutoPL 200 GiB
  = capacity fee
  + provisioned performance fee (nếu bật)
  + performance burst fee (theo mức sử dụng/quy định)

Tổng TCO phải cộng:
  ECS + disk + snapshots + observability + HA/DR + chi phí vận hành
```

**Không thể kết luận B rẻ hơn A** chỉ vì AutoPL cho tách dung lượng và hiệu năng. Với tải cao liên tục, tổng phí provisioned/burst có thể khác hẳn tải spike ngắn. Dùng billing/pricing calculator và dữ liệu quan sát thực tế theo **region, thời điểm, billing method, instance và quota**.

### 18.2. Những cách lãng phí thường thấy

- Disk lớn nhưng chỉ dùng 10%, không có kế hoạch thu hồi.
- Mua PL3 khi ECS nhỏ không thể khai thác trần I/O.
- Bật AutoPL burst cho workload liên tục cao mà không theo dõi hóa đơn.
- Snapshot không có retention, giữ các bản không còn giá trị.
- Data disk tách khỏi ECS nhưng không được gắn owner, tiếp tục tính phí.
- Chuyển tất cả ảnh/sản phẩm vào ECS disk và phục vụ trực tiếp thay vì cân nhắc OSS + CDN.
- Dùng nhiều disk để tăng tổng IOPS trong khi host ECS đã chạm giới hạn.

## 19. Runbook chẩn đoán và điều chỉnh

| Triệu chứng | Kiểm tra | Hướng xử lý |
|---|---|---|
`df -h` không tăng sau resize | Disk device và partition đã lớn chưa? | Extend partition/filesystem đúng loại |
`lsblk` có disk mới nhưng chưa mount | Disk trống hay tạo từ snapshot? | Chỉ initialize disk thật sự trống; disk snapshot mount lại |
Database p99 tăng | SQL query, DB lock, fsync, disk latency, IOPS cap | Tách bottleneck trước khi nâng PL |
Random IOPS thấp hơn thông số | Disk capacity nhỏ, QD thấp, ECS cap | Tính trần theo capacity, test QD, instance specs |
Throughput thấp ở file lớn | Block size, sequential pattern, host bandwidth | Kiểm tra MB/s cap, concurrent streams |
`iostat await` cao khi backup | Backup tranh I/O với ứng dụng | Chuyển lịch, giới hạn IO hoặc tách disk |
AutoPL burst nhiều nhưng app vẫn chậm | Host cap, query bottleneck, tail latency | Theo dõi ba tầng cloud/OS/app |
Thay loại disk xong không thấy cải thiện | ECS cap, restart/reattach requirement, workload | Đối chiếu hướng dẫn thay loại và đo lại |
Mất mount sau reboot | `fstab` dùng device name thay UUID, sai mount option | Khôi phục mount và sửa entry đúng |
Snapshot có nhưng restore lỗi | Snapshot crash-consistent, thiếu WAL hoặc phụ thuộc ngoài disk | Dùng application-consistent/DB backup, restore drill |
Hai ECS cùng mount ext4 gây lỗi | Multi-attach không có clustered filesystem | Dừng ghi, phục hồi từ backup, thiết kế NAS/cluster FS |
Disk detach/delete nhầm | Quyền IAM và release policy quá rộng | Incident response, snapshot/backup và least privilege |

### 19.1. Thứ tự điều tra khi ứng dụng chậm

```mermaid
flowchart TD
    START["p95/p99 ứng dụng tăng"]
    APP{"CPU, lock, query hoặc network đang nghẽn?"}
    IO["Đọc CloudMonitor/EBS + iostat"]
    CAP{"Chạm disk IOPS/throughput cap?"}
    HOST{"Chạm ECS storage I/O cap?"}
    WORK["Xem block size, queue depth, read/write"]
    DISK["Tăng loại disk / AutoPL có đo lường"]
    EC["Nâng ECS hoặc tách workload"]
    TUNE["Tối ưu SQL, filesystem, lịch I/O"]
    START --> APP
    APP -- "Có" --> TUNE
    APP -- "Chưa rõ / Không" --> IO --> CAP
    CAP -- "Có" --> HOST
    CAP -- "Không" --> WORK --> TUNE
    HOST -- "Có" --> EC
    HOST -- "Không" --> DISK
```

Điều chỉnh một biến mỗi lần trong môi trường kiểm soát: loại disk, provisioned IOPS, ECS family, layout file system hoặc concurrency ứng dụng. Ghi trước/sau với **cùng workload** để tránh ghi nhận cải thiện giả do mức tải hoặc page cache thay đổi.

## 20. Bài thực hành: chọn cloud disk cho ba workload ECS

### 20.1. Bối cảnh

Một đội triển khai nền tảng bán hàng trên Alibaba Cloud gồm:

1. **API Spring Boot:** 2 ECS, chủ yếu đọc code/config từ RAM cache, ghi log ở mức vừa.
2. **MySQL tự quản lý cho môi trường test:** dữ liệu dự kiến 300–500 GiB, peak giả lập khoảng 15.000 random IOPS và 200 MB/s.
3. **Job xử lý file ban đêm:** đọc/ghi tuần tự file lớn, throughput quan trọng hơn số thao tác 4 KiB.

Đây là môi trường **test/lab**. Với production, cần xem xét managed RDS/PolarDB, HA, dữ liệu thật, backup, chính sách truy cập và vận hành trước khi chọn tự quản trị DB trên ECS.

### 20.2. Thiết kế sơ bộ

| Thành phần | Disk và lý do đề xuất | Điều kiện bắt buộc |
|---|---|---|
API Spring Boot system disk | PL0 hoặc ESSD Entry nếu ECS hỗ trợ, capacity theo image/log | Kiểm tra log volume, metrics và snapshots |
MySQL test data disk 500 GiB | ESSD PL1 là ứng viên từ công thức 26.800 IOPS/350 MB/s; AutoPL là phương án so sánh | ECS đủ storage I/O; test p99 random write/fsync |
Batch file processing | ESSD có throughput phù hợp hoặc AutoPL nếu burst | Đo sequential MB/s, duration, ECS cap và TCO |
Ảnh sản phẩm/tài liệu | OSS thay vì disk ECS | Chính sách bucket, CDN, lifecycle |
Nhiều ECS chia tệp | File Storage NAS | Locking, latency và quyền truy cập |

### 20.3. Bài toán tính toán

**Bài 1:** Tính hiệu năng tối đa theo công thức sản phẩm của PL0 200 GiB và PL1 500 GiB; giải thích tại sao con số không bằng tốc độ thực tế của mọi ECS.

**Bài 2:** Workload ghi file 256 KiB tuần tự, cần 250 MB/s. Một PL0 200 GiB có throughput cap 150 MB/s; cần đề xuất disk loại khác và đánh giá host bandwidth.

**Bài 3:** ESSD AutoPL 200 GiB có baseline 11.800 IOPS và 220 MB/s theo công thức. Khi spike cần 20.000 IOPS trong 3 phút, hãy giải thích lợi ích và rủi ro chi phí của burst so với provisioned performance.

**Bài 4:** Database có data disk 500 GiB, snapshot tự động mỗi ngày nhưng nhóm yêu cầu RPO 15 phút. Giải thích vì sao snapshot ngày **không đáp ứng RPO** nếu không có WAL/binlog shipping/replication hoặc giải pháp tương ứng.

### 20.4. Các bước lab

1. Chọn ECS test có instance type cho phép quan sát rõ storage I/O, tạo **data disk trống riêng** theo region/zone và ghi lại disk ID/serial.
2. Tạo nhóm ECS/disk với tag `environment=test`, `owner=learning-team` và budget phù hợp.
3. Khởi tạo/mount data disk trống qua console hoặc lệnh có kiểm tra chéo; không dùng disk từ snapshot làm đĩa benchmark ghi.
4. Chạy `fio` trên file test với random read 4 KiB và sequential read 1 MiB như phần 11. Ghi IOPS, throughput, p95/p99 latency, cấu hình workload.
5. Xem ECS/EBS/CloudMonitor và `iostat` cùng thời gian test. Tách disk cap và instance cap trong phần nhận xét.
6. Dùng công thức ước lượng PL0/PL1/AutoPL để dự đoán trước, rồi so sánh với kết quả đo thực tế.
7. Tạo snapshot thử nghiệm, dùng nó khôi phục thành một disk test khác; kiểm tra file và checksum của dữ liệu thử. Không restore đè lên dữ liệu production.
8. Mô phỏng tình huống capacity tăng: mô tả bước cloud resize và OS filesystem extension; chỉ thực hiện trên lab disk được phép.
9. Lập bảng TCO giả định cho một tháng theo giá ở region đang dùng, gồm disk/instance/snapshot/HA.
10. Dọn **đúng tài nguyên lab** sau khi đã lưu kết quả; kiểm tra disk không còn gắn vẫn bị tính phí hay không.

### 20.5. Bảng chấm kết quả

| Tiêu chí | Đạt khi |
|---|---|
Phân biệt storage | Chọn đúng ESSD/NAS/OSS/local disk cho từng workload |
Hiểu thông số | Tính được IOPS và MB/s cap theo dung lượng, không nhầm cap với SLA |
Host limit | Có kiểm chứng instance family, không chỉ thông số disk |
Benchmark | Dùng disk và file test riêng, không ghi lên thiết bị chứa dữ liệu |
Quan sát | Có metric disk, OS và ứng dụng cùng khoảng thời gian |
An toàn dữ liệu | Biết snapshot crash-consistency, backup/restore và RPO/RTO |
Vận hành | Mount ổn định qua UUID, biết mở rộng partition/filesystem |
Chi phí | Có TCO và đánh giá provisioned/burst, không chỉ giá/GiB |
Kết luận | Lý giải lựa chọn bằng số đo và mục tiêu nghiệp vụ |

## 21. Những sai lầm phổ biến

| Nhận định vội vàng | Điều đúng |
|---|---|
“Đĩa PL3 chắc chắn nhanh hơn PL1 trong mọi ECS.” | Host storage I/O cap và workload có thể chặn trước. |
“Mua 1.000.000 IOPS là được đúng mức này trên disk nhỏ.” | PL3 có dung lượng tối thiểu; công thức theo capacity và host cap. |
“IOPS cao đồng nghĩa throughput cao.” | Phụ thuộc I/O size và cap MB/s. |
“Average latency thấp là mọi request đều nhanh.” | Cần p95/p99 và ảnh hưởng tới nghiệp vụ. |
“Tăng queue depth luôn làm ứng dụng nhanh hơn.” | QD lớn tăng concurrency nhưng có thể làm tail latency xấu. |
“AutoPL burst miễn phí và đủ dùng liên tục.” | Có thể phát sinh phí, có hạn mức burst; cần theo dõi sustained load. |
“Disk thêm dung lượng là filesystem tự tăng.” | Phải kiểm tra partition/filesystem extension. |
“Cloud disk giống OSS bucket nên mount được trực tiếp từ mọi ECS.” | Block storage và object storage có giao diện khác nhau. |
“Gắn một ESSD lên hai ECS rồi dùng ext4 cùng lúc là HA.” | Multi-attach cần clustered filesystem hoặc điều phối ghi; có rủi ro hỏng dữ liệu. |
“Cloud disk có độ bền cao nên khỏi backup.” | Không bảo vệ xóa nhầm/lỗi logic; cần snapshots và restore drill. |
“Snapshot mặc định bảo đảm transaction database nhất quán.” | Mặc định crash-consistent; phải xét application-consistent/WAL. |
“Snapshot một lần là DR multi-zone.” | Cần compute, network, replication/restore và kiểm thử RTO. |
“Đổi tên device trong fstab không ảnh hưởng.” | NVMe/virtio name có thể đổi; dùng UUID/ID ổn định. |
“Bài fio raw write là cách test an toàn nhất.” | Có thể xóa dữ liệu; chỉ chạy trên disk hoàn toàn trống đã xác minh. |
“Không mount data disk thì không tốn phí.” | Disk đã mua và chưa release có thể vẫn tính phí. |

## 22. Câu hỏi ôn tập

1. Cloud disk khác File Storage NAS và OSS ở giao diện truy cập, khả năng chia sẻ và use case như thế nào?
2. Vì sao không nên chọn disk chỉ theo dung lượng hoặc số IOPS tối đa công bố?
3. Với PL0 200 GiB, cách tính IOPS cap và throughput cap là gì?
4. Một ECS có storage bandwidth thấp hơn disk cap: nâng disk hay ECS là bước hợp lý hơn?
5. Trong trường hợp nào AutoPL provisioned performance đáng giá hơn chỉ bật burst?
6. Vì sao random 4 KiB IOPS và sequential 1 MiB throughput phải được benchmark riêng?
7. Queue depth có tác động thế nào đến throughput và p99 latency?
8. Có thể coi `fio` chạy trên file test và `fio` chạy trên raw disk đang dùng là hai phép thử tương đương không?
9. Làm sao xác minh một disk đã attach là trống trước khi tạo filesystem?
10. Tại sao dùng UUID trong `/etc/fstab` an toàn hơn ghi trực tiếp `/dev/vdb`?
11. Sau khi mua thêm 200 GiB cloud disk, tại sao `df -h` có thể chưa thay đổi?
12. Crash-consistent snapshot khác application-consistent snapshot ra sao đối với MySQL/PostgreSQL?
13. Một disk có 9 số 9 về durability có tự bảo đảm application HA trên hai zone không?
14. Tại sao multi-attach không cho phép mount ext4 đọc-ghi đồng thời một cách tùy ý?
15. Với workload có peak lớn 5 phút mỗi giờ, cần đo và so sánh phí AutoPL burst/provisioned như thế nào?
16. Dashboard nào giúp phân biệt bottleneck ở ECS host, disk hay database?

## 23. Tài liệu tham khảo chính thức

Các tài liệu dưới đây hỗ trợ đối chiếu cấu hình, năng lực, quy tắc vận hành và giới hạn **theo region, ECS instance family, disk type và thời điểm**:

- [Alibaba Cloud ECS — Block Storage performance metrics](https://www.alibabacloud.com/help/en/ecs/user-guide/block-storage-performance)
- [Alibaba Cloud ECS — ESSDs PL0/PL1/PL2/PL3](https://www.alibabacloud.com/help/en/ecs/user-guide/essds)
- [Alibaba Cloud ECS — ESSD AutoPL disks](https://www.alibabacloud.com/help/en/ecs/user-guide/essd-autopl-disks)
- [Alibaba Cloud ECS — Cloud disk selection and purchase FAQ](https://www.alibabacloud.com/help/en/ecs/cloud-disk-selection-and-purchase-faqs)
- [Alibaba Cloud ECS — Types of block storage](https://www.alibabacloud.com/help/en/ecs/user-guide/elastic-block-storage-devices)
- [Alibaba Cloud ECS — View cloud disk monitoring data](https://www.alibabacloud.com/help/en/ecs/user-guide/view-the-monitoring-data-of-a-disk)
- [Alibaba Cloud ECS — Test ESSD IOPS with fio](https://www.alibabacloud.com/help/en/ecs/user-guide/test-the-iops-performance-of-an-essd)
- [Alibaba Cloud ECS — Create and use data disks](https://www.alibabacloud.com/help/en/ecs/user-guide/create-and-use-a-data-disk)
- [Alibaba Cloud ECS — Attach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-a-data-disk)
- [Alibaba Cloud ECS — Initialize a Linux data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/initialize-a-data-disk-whose-size-does-not-exceed-2-tib-on-a-linux-instance)
- [Alibaba Cloud ECS — Resize Linux cloud disks](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-linux-cloud-disks)
- [Alibaba Cloud ECS — Change disk category](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-category-of-a-disk)
- [Alibaba Cloud ECS — Create snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot)
- [Alibaba Cloud ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview)
- [Alibaba Cloud ECS — Disk attachment and mount FAQ](https://www.alibabacloud.com/help/en/ecs/disk-attachment-initialization-and-release-faqs)

**Thời điểm đối chiếu:** tháng 11/2026. Các bảng hiệu năng nêu giới hạn theo tài liệu, không phải cam kết đạt được trong mọi máy. Trước triển khai production phải xác minh lại giá, quota, kiểu ECS, thông số disk cụ thể, OS/kernel và điều kiện chuyển đổi loại disk.

**Thông điệp thực hành:** chọn cloud disk đúng là chọn một **tập điều kiện** phù hợp với workload chứ không phải chọn con số IOPS lớn nhất. Hãy đo dữ liệu thật và p99, ước lượng IOPS/throughput theo capacity, kiểm tra trần ECS, thử an toàn, bảo vệ backup, rồi tối ưu tổng chi phí. Với dữ liệu ứng dụng quan trọng, **disk performance, data protection và khả năng phục hồi** phải được thiết kế cùng nhau.
