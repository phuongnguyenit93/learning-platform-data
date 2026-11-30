# Đọc thống kê thiết bị, độ trễ I/O và dung lượng hệ thống tệp

## 1. Vì sao cần quan sát I/O và dung lượng lưu trữ?

Một máy chủ có thể chậm dù CPU chưa bận và RAM vẫn còn. Ứng dụng có thể phải chờ đọc một block từ ổ đĩa, chờ ghi log xuống thiết bị hoặc chờ filesystem cấp phát thêm block. Khi dung lượng lưu trữ gần cạn, thao tác tạo tệp, ghi dữ liệu và cập nhật metadata cũng có thể thất bại.

Để chẩn đoán đúng, cần quan sát ít nhất ba nhóm tín hiệu:

- **Hoạt động thiết bị (device activity)**: số thao tác đọc/ghi, lượng dữ liệu truyền, hàng đợi và mức bận của thiết bị block.
- **Độ trễ I/O (I/O latency)**: thời gian một yêu cầu đọc hoặc ghi phải chờ và hoàn tất.
- **Dung lượng hệ thống tệp (filesystem capacity)**: block, inode, quota và không gian thực sự còn có thể cấp phát.

Ba nhóm này có liên quan nhưng không thay thế nhau. Thiết bị có thể có thông lượng cao nhưng độ trễ vẫn lớn do hàng đợi; filesystem có thể báo còn nhiều byte nhưng hết inode; thiết bị block có thể còn dung lượng trong khi filesystem đã đầy.

Chủ đề thuộc chương Quan sát hệ thống của Computer Science System Foundations. Nó kết nối hệ điều hành, thiết bị lưu trữ, filesystem, container và hiệu năng ứng dụng để giúp đọc số liệu đúng ngữ cảnh, tìm điểm nghẽn và tránh kết luận vội từ một chỉ số đơn lẻ.

## 2. Mô hình đường đi của I/O

Một thao tác đọc hoặc ghi tệp thường đi qua nhiều lớp trước khi tới thiết bị:

~~~mermaid
flowchart TD
    A["Ứng dụng: read / write / fsync"] --> B["Thư viện và system call"]
    B --> C["Page cache / filesystem"]
    C --> D["Block layer và I/O scheduler"]
    D --> E["Driver và controller"]
    E --> F["Thiết bị: SSD / HDD / SAN / virtual disk"]
    F --> G["Phương tiện lưu trữ"]
    C <--> H["RAM"]
~~~

Không phải mọi lần đọc đều chạm thiết bị. Nếu dữ liệu có trong page cache, kernel có thể trả dữ liệu từ RAM. Ghi cũng có thể được giữ trong page cache và writeback xuống thiết bị sau đó. Vì vậy, thống kê block device không phản ánh đầy đủ mọi thao tác I/O mà ứng dụng đã gọi.

Một lần ghi có thể được ghi nhận ở nhiều thời điểm:

1. Ứng dụng gửi dữ liệu vào kernel.
2. Kernel đánh dấu page cache là dirty.
3. Filesystem tạo hoặc cập nhật metadata.
4. Block layer gửi request đến thiết bị.
5. Thiết bị hoàn tất request theo hợp đồng lưu trữ.

Khi đọc số liệu, cần biết đang quan sát lớp nào. Ví dụ, số byte mà ứng dụng ghi có thể khác số byte được gửi đến block device do buffering, batching, metadata, journaling, compression hoặc write amplification.

## 3. Các chỉ số cơ bản của thiết bị block

### 3.1. IOPS

**IOPS (Input/Output Operations Per Second)** là số yêu cầu I/O hoàn tất hoặc được ghi nhận mỗi giây theo định nghĩa của công cụ đo. Cần kiểm tra công cụ đang đếm request ở lớp nào và có gộp request hay không.

IOPS cho biết tần suất thao tác, không cho biết mỗi thao tác lớn bao nhiêu. Một thiết bị có thể thực hiện:

- Nhiều thao tác nhỏ, ví dụ 4 KiB mỗi request.
- Ít thao tác lớn, ví dụ 1 MiB mỗi request.

Hai workload có cùng IOPS có thể tạo thông lượng rất khác nhau.

### 3.2. Throughput

**Throughput** là lượng dữ liệu đọc hoặc ghi trong một đơn vị thời gian, thường biểu diễn bằng MB/s hoặc MiB/s.

Trong trường hợp đơn giản:

\[
Throughput \approx IOPS \times Average\ I/O\ size
\]

Ví dụ, 5.000 IOPS với kích thước trung bình 16 KiB tạo ra khoảng:

~~~text
5.000 × 16 KiB = 80.000 KiB/s ≈ 78,1 MiB/s
~~~

Đây là phép ước lượng. Công cụ có thể dùng MB thập phân (1 MB = 1.000.000 byte) hoặc MiB nhị phân (1 MiB = 1.048.576 byte), và kích thước request thực tế có thể thay đổi.

### 3.3. Read/write operations và read/write bytes

Nên xem riêng:

- Số request đọc mỗi giây.
- Số request ghi mỗi giây.
- Byte đọc mỗi giây.
- Byte ghi mỗi giây.

Workload đọc tuần tự thường có request lớn và throughput cao. Workload truy cập ngẫu nhiên có thể tạo nhiều request nhỏ, IOPS cao nhưng throughput thấp hơn. Ghi đồng bộ thường nhạy với latency hơn ghi bất đồng bộ có thể gom nhóm.

### 3.4. Queue depth

**Queue depth** là số request I/O đang chờ hoặc đang được xử lý tại một thời điểm ở một lớp của đường I/O. Queue depth cao có thể giúp thiết bị xử lý song song và tăng throughput, nhưng nếu vượt khả năng phục vụ, nó cũng làm thời gian chờ tăng.

Queue depth không phải chỉ số “càng cao càng tốt”. Một thiết bị NVMe có thể xử lý nhiều request song song; một ổ HDD có đặc tính cơ học khác. Cần đối chiếu queue depth với latency, throughput và yêu cầu của ứng dụng.

## 4. Đọc độ trễ I/O

### 4.1. Latency trung bình

Latency I/O là thời gian từ lúc một request được phát ra ở điểm đo đến khi request hoàn tất ở điểm đo đó. Tùy công cụ, số đo có thể bao gồm thời gian chờ trong hàng đợi và thời gian thiết bị phục vụ.

Một số liệu trung bình hữu ích để theo dõi xu hướng, nhưng có thể che giấu các request rất chậm. Ví dụ, phần lớn request hoàn tất trong 2 ms nhưng một số ít mất 500 ms vẫn có thể làm ứng dụng gặp timeout.

### 4.2. Percentile và tail latency

Nên quan sát các percentile:

- **p50**: một nửa request có latency không vượt quá giá trị này.
- **p95**: 95% request có latency không vượt quá giá trị này.
- **p99**: 99% request có latency không vượt quá giá trị này.
- **p99.9**: thể hiện phần đuôi chậm hơn nữa khi số mẫu đủ lớn.

Ví dụ:

| Chỉ số | Latency |
|---|---:|
| p50 | 1,5 ms |
| p95 | 8 ms |
| p99 | 75 ms |
| p99.9 | 420 ms |

Median thấp nhưng p99 cao cho thấy một phần nhỏ thao tác bị chậm đáng kể. Với ứng dụng phục vụ request trực tuyến, tail latency có thể quyết định trải nghiệm người dùng và timeout.

Các công cụ hệ thống như iostat thường cung cấp latency trung bình theo request hoặc thời gian chờ trung bình. Để có p95/p99 đáng tin cậy, thường cần telemetry ở tầng ứng dụng, tracing hoặc công cụ đo phân phối latency chuyên dụng.

### 4.3. await và aqu-sz trong iostat

Trên Linux, iostat có thể hiển thị:

- **await**: thời gian trung bình một I/O request hoàn tất, thường bao gồm cả thời gian chờ trong hàng đợi và thời gian phục vụ theo cách kernel ghi nhận.
- **r_await / w_await**: thời gian trung bình của request đọc và ghi.
- **aqu-sz**: độ dài hàng đợi trung bình trong khoảng lấy mẫu.
- **svctm**: trường từng xuất hiện trong các phiên bản/sysstat cũ; không nên dùng làm chỉ số latency thiết bị đáng tin cậy trên hệ thống hiện đại.

Độ trễ cao có thể đến từ thiết bị chậm, queueing, giới hạn IOPS/throughput, tầng ảo hóa hoặc contention từ workload khác. Chỉ nhìn await chưa đủ để xác định nguyên nhân.

### 4.4. Little's Law và quan hệ queue/latency

Trong một hệ thống ổn định, định luật Little mô tả:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\) là số request trung bình trong hệ thống hoặc hàng đợi.
- \(\lambda\) là tốc độ request trung bình (request/giây).
- \(W\) là thời gian trung bình một request ở trong hệ thống.

Ví dụ, nếu hệ thống xử lý 2.000 IOPS và trung bình có 20 request đang chờ/được phục vụ:

~~~text
W ≈ L / λ = 20 / 2.000 giây = 0,01 giây = 10 ms
~~~

Đây là quan hệ trung bình trong điều kiện ổn định và phải dùng các đại lượng cùng phạm vi đo. Nó giúp hiểu vì sao queue tăng trong khi throughput không tăng có thể kéo latency lên.

## 5. %util và giới hạn khi đọc mức bận

Trong iostat, `%util` biểu thị tỷ lệ thời gian thiết bị có ít nhất một I/O đang hoạt động trong khoảng lấy mẫu theo cách thống kê của block device.

Với thiết bị tuần tự như một số HDD, `%util` gần 100% thường là dấu hiệu thiết bị bận liên tục. Nhưng với SSD, NVMe hoặc thiết bị có khả năng xử lý song song cao, `%util` 100% không nhất thiết có nghĩa thiết bị đã đạt giới hạn throughput hoặc IOPS.

Không nên kết luận “disk full capacity” chỉ từ `%util`. Hãy kết hợp:

- IOPS và throughput có tăng khi tải tăng không?
- await/r_await/w_await có tăng không?
- aqu-sz có tăng kéo dài không?
- p95/p99 latency ở tầng ứng dụng có xấu đi không?
- Có giới hạn IOPS hoặc throughput từ cloud volume, hypervisor hay storage backend không?

## 6. Dùng iostat để quan sát thiết bị

`iostat` thuộc gói sysstat trên nhiều bản phân phối Linux. Lệnh sau hiển thị thống kê mở rộng theo thiết bị mỗi giây:

~~~bash
iostat -xz 1
~~~

Ý nghĩa:

- `-x`: hiển thị thông tin mở rộng.
- `-z`: bỏ qua thiết bị không có hoạt động trong khoảng đo.
- `1`: lấy mẫu mỗi giây.

Nên để lệnh chạy đủ lâu để quan sát xu hướng thay vì kết luận từ một dòng. Dòng đầu tiên của một số chế độ hiển thị có thể là trung bình từ lúc khởi động; các dòng tiếp theo thể hiện khoảng lấy mẫu vừa qua.

### 6.1. Các cột thường gặp

| Cột | Ý nghĩa |
|---|---|
| `r/s`, `w/s` | Số request đọc/ghi mỗi giây |
| `rkB/s`, `wkB/s` | Lượng dữ liệu đọc/ghi mỗi giây |
| `r_await`, `w_await` | Latency trung bình của request đọc/ghi |
| `aqu-sz` | Queue depth trung bình |
| `%util` | Tỷ lệ thời gian thiết bị có I/O đang hoạt động |
| `rareq-sz`, `wareq-sz` | Kích thước request đọc/ghi trung bình trong các phiên bản hỗ trợ |

Tên cột và đơn vị có thể khác theo phiên bản sysstat. Hãy dùng `man iostat` trên máy đang đo để xác nhận định nghĩa cụ thể.

### 6.2. Ví dụ đọc số liệu

Giả sử một khoảng đo cho thấy:

~~~text
Device    r/s    w/s    rkB/s    wkB/s   r_await  w_await  aqu-sz  %util
nvme0n1  1200    800    48000    32000      2.1      3.5     6.2   100.0
~~~

Có thể rút ra:

- Thiết bị đang xử lý nhiều request đọc và ghi.
- Throughput đọc khoảng 48.000 kB/s, ghi khoảng 32.000 kB/s theo đơn vị công cụ báo cáo.
- Latency ghi cao hơn latency đọc trong mẫu này.
- Queue depth trung bình khoảng 6,2 request.
- `%util` là 100%, nhưng với NVMe không thể chỉ từ đó kết luận thiết bị đã hết khả năng phục vụ.

Bước tiếp theo là xem latency có tăng theo tải không, đối chiếu giới hạn volume và đo p95/p99 ở tầng ứng dụng.

## 7. Các công cụ bổ trợ trên Linux

### 7.1. vmstat

`vmstat` cho cái nhìn tổng quan về tiến trình, bộ nhớ, swap, CPU và I/O:

~~~bash
vmstat 1
~~~

Một số trường:

- `r`: số tiến trình runnable hoặc đang chờ CPU.
- `b`: số tiến trình bị chặn, thường chờ I/O không thể ngắt.
- `si`, `so`: lượng swap-in và swap-out mỗi giây.
- `bi`, `bo`: block nhận vào/gửi ra mỗi giây theo đơn vị của công cụ.
- `wa`: phần thời gian CPU idle nhưng có I/O đang chờ trong cách thống kê của Linux.

`wa` cao có thể đi cùng I/O chậm, nhưng không phải phép đo trực tiếp latency của một thiết bị. Nên đối chiếu với iostat và metric ứng dụng.

Với `vmstat 1`, dòng đầu tiên thường phản ánh trung bình kể từ lúc khởi động; các dòng tiếp theo mới phản ánh từng khoảng một giây. Khi phân tích sự cố ngắn, hãy chú ý ranh giới lấy mẫu này.

### 7.2. sar

`sar` có thể ghi và xem thống kê lịch sử:

~~~bash
sar -d 1 5
~~~

Lệnh trên lấy thống kê thiết bị theo khoảng một giây trong năm lần lấy mẫu, tùy cấu hình sysstat. Khi sysstat được cấu hình thu thập định kỳ, `sar` còn giúp xem tải I/O tại thời điểm trước đó để so sánh với lúc sự cố.

### 7.3. pidstat

`pidstat` giúp xác định tiến trình nào đang phát sinh I/O:

~~~bash
pidstat -d 1
~~~

Thông tin theo tiến trình có thể cho thấy tốc độ đọc/ghi và một số số liệu delay/accounting tùy phiên bản. Đây là bước nối giữa triệu chứng ở thiết bị và workload tạo tải.

### 7.4. lsblk, findmnt và blkid

~~~bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
findmnt
blkid
~~~

- `lsblk` hiển thị cây thiết bị block, partition, filesystem type và mountpoint.
- `findmnt` hiển thị quan hệ mount và nguồn filesystem.
- `blkid` nhận diện metadata filesystem trên thiết bị.

Các lệnh này giúp tránh nhầm tên thiết bị vật lý với partition, logical volume, device mapper hoặc volume ảo.

## 8. Đọc dung lượng filesystem bằng df

`df` hiển thị dung lượng đã dùng và còn trống ở cấp filesystem:

~~~bash
df -hT
~~~

- `-h`: hiển thị đơn vị dễ đọc.
- `-T`: hiển thị filesystem type.

Các cột thường gồm:

- `Size`: tổng dung lượng filesystem mà công cụ báo cáo.
- `Used`: dung lượng đã dùng theo accounting của filesystem.
- `Avail`: dung lượng còn khả dụng cho người dùng gọi lệnh, có thể khác phần trống tổng do reserved blocks hoặc quota.
- `Use%`: tỷ lệ sử dụng.
- `Mounted on`: điểm mount.

Không nên chỉ nhìn `Size - Used` để suy ra chính xác dung lượng ứng dụng còn ghi được. `Avail` thường là con số thực tế hữu ích hơn cho người dùng không có đặc quyền, nhưng quota và giới hạn riêng vẫn có thể làm một tiến trình ghi thất bại sớm hơn.

### 8.1. Block và đơn vị dung lượng

Filesystem cấp phát không gian theo block hoặc extent. Một tệp nhỏ vẫn có thể chiếm ít nhất một đơn vị cấp phát, tùy filesystem và cách lưu metadata.

Các đơn vị:

- kB/MB/GB thường dùng bội số 1.000 trong ngữ cảnh thập phân.
- KiB/MiB/GiB dùng bội số 1.024.

Đầu ra `df -h` có thể làm tròn, nên tổng các số hiển thị không nhất thiết khớp tuyệt đối với phép tính từ byte thô.

### 8.2. Reserved blocks

Một số filesystem, ví dụ ext4, có thể dành một phần block cho root hoặc mục đích vận hành. Vì vậy, `Avail` đối với người dùng thông thường có thể thấp hơn dung lượng chưa dùng tổng cộng.

Reserved blocks giúp hệ thống còn không gian cho tác vụ quản trị và tránh một số tình huống filesystem bị lấp hoàn toàn. Tỷ lệ và cách cấu hình phụ thuộc filesystem.

## 9. Dung lượng inode: còn byte nhưng không tạo được tệp

Filesystem kiểu Unix thường quản lý metadata tệp qua inode. Inode lưu thông tin như quyền, chủ sở hữu, timestamp và con trỏ đến dữ liệu; tên tệp nằm trong directory entry tham chiếu inode.

Một filesystem có thể còn nhiều block trống nhưng hết inode. Khi đó, thao tác tạo tệp mới có thể thất bại dù `df -h` vẫn cho thấy còn dung lượng.

Kiểm tra inode:

~~~bash
df -i
~~~

Các cột thường gồm:

- `Inodes`: tổng số inode.
- `IUsed`: số inode đã dùng.
- `IFree`: số inode còn trống.
- `IUse%`: tỷ lệ inode đã dùng.

Workload tạo rất nhiều tệp nhỏ, cache file hoặc session file có thể cạn inode trước khi cạn byte.

## 10. So sánh df và du

`df` đo dung lượng đã dùng ở cấp filesystem. `du` cộng dung lượng các tệp mà nó duyệt được trong cây thư mục.

~~~bash
du -xhd1 /var
~~~

- `-x`: không đi sang filesystem khác.
- `-h`: đơn vị dễ đọc.
- `-d1`: chỉ hiển thị đến một cấp thư mục trên GNU du.

Hai kết quả có thể khác nhau hợp lý vì:

- Tệp đã bị xóa khỏi directory nhưng tiến trình vẫn mở file descriptor. `df` vẫn tính block cho đến khi descriptor cuối cùng đóng; `du` không còn thấy tên tệp để cộng.
- Filesystem có metadata, journal, reserved space, snapshot hoặc cấu trúc nội bộ mà `du` không tính như tệp thông thường.
- Quyền truy cập khiến `du` không duyệt được một số thư mục.
- `du` và `df` có thể nhìn các mount namespace hoặc thời điểm khác nhau.
- Sparse file có kích thước logic lớn hơn số block thực cấp phát; tùy tùy chọn, `du` thường đo block đã cấp phát còn `ls -l` thể hiện kích thước logic.

### 10.1. Tìm tệp đã xóa nhưng còn được mở

Trên Linux, có thể dùng:

~~~bash
lsof +L1
~~~

Lệnh tìm các file đã unlink nhưng vẫn còn link count thấp hơn 1 và đang được tiến trình giữ mở. Nếu một log lớn đã bị xóa nhưng dịch vụ chưa đóng file descriptor, dung lượng filesystem có thể không được giải phóng.

Không nên xóa hoặc kill tiến trình một cách tùy tiện. Hãy xác định service sở hữu file descriptor và dùng cách rotate/reopen log hoặc restart theo quy trình vận hành.

## 11. Mount point, filesystem và thiết bị bên dưới

Một đường dẫn trong Linux thuộc filesystem đang mount tại điểm gần nhất trong cây thư mục. Nhiều filesystem có thể được mount lồng nhau:

~~~text
/
├── var        -> filesystem A
│   └── log    -> filesystem B
└── data       -> filesystem C
~~~

`df -h /var/log` cho biết filesystem chứa đường dẫn đó, không nhất thiết là filesystem gốc `/`. `findmnt -T /var/log` giúp xác định chính xác nguồn mount của một đường dẫn.

Một filesystem có thể nằm trên:

- Partition vật lý.
- Logical volume (LVM).
- RAID device.
- Device mapper hoặc dm-crypt.
- iSCSI/SAN volume.
- Virtual disk của máy ảo.
- Volume được cấp phát bởi nền tảng cloud.

Khi latency cao, cần lần theo ánh xạ từ mountpoint đến block device hoặc storage backend. Tên thiết bị mà iostat hiển thị có thể chỉ là một lớp trong chuỗi.

## 12. Dung lượng trong container và môi trường ảo hóa

Trong container, `df` có thể hiển thị filesystem của overlay hoặc volume mount. Dung lượng khả dụng mà container thấy có thể bị giới hạn bởi:

- Filesystem của host.
- Writable layer của container.
- Volume được mount riêng.
- Quota hoặc giới hạn storage driver.
- Dung lượng ephemeral storage do orchestrator quản lý.

Container có thể báo đầy dù host vẫn còn dung lượng tổng thể, vì writable layer hoặc quota riêng đã đạt giới hạn. Ngược lại, host có thể cạn dung lượng do nhiều container cùng ghi vào một filesystem dùng chung.

Trong máy ảo hoặc cloud volume, guest OS nhìn thấy thiết bị block ảo. Latency và IOPS thực tế còn phụ thuộc hypervisor, storage backend, loại volume, giới hạn cấu hình và tải của các tenant khác. Số liệu trong guest chỉ cho thấy phần mà guest quan sát được.

Khi chẩn đoán, hãy so sánh metric trong guest với metric volume ở hypervisor/cloud nếu có. Đừng mặc định tăng queue depth hoặc buffer trong guest sẽ vượt qua giới hạn IOPS do backend áp đặt.

## 13. Các mẫu triệu chứng và cách diễn giải

| Triệu chứng | Khả năng cần kiểm tra | Dữ liệu đối chiếu |
|---|---|---|
| Throughput thấp, latency thấp, queue thấp | Ứng dụng phát ít I/O hoặc workload không cần nhiều dữ liệu | pidstat, metric ứng dụng, kích thước request |
| Queue tăng và await tăng kéo dài | Thiết bị/backend không theo kịp tải | iostat, cloud volume metrics, p95/p99 |
| `%util` 100% trên HDD và await tăng | Thiết bị có thể đang bão hòa | IOPS, throughput, queue, loại workload |
| `%util` 100% trên NVMe nhưng latency thấp | Thiết bị bận liên tục nhưng vẫn xử lý song song | Throughput, IOPS, tail latency và giới hạn volume |
| `df -h` gần 100% | Filesystem gần đầy hoặc reserved space | `df -hT`, `du`, snapshot, file đã xóa còn mở |
| `df -h` còn trống nhưng tạo file thất bại | Có thể hết inode hoặc vướng quota/permission | `df -i`, quota, quyền, mount option |
| `df` cao hơn nhiều so với `du` | File đã xóa còn mở, metadata, snapshot hoặc namespace khác | `lsof +L1`, mount, snapshot và quyền duyệt |
| Guest thấy latency tăng, host storage không bận | Có thể giới hạn ở volume, hypervisor hoặc lớp mạng storage | Metric backend, throttling và cấu hình volume |

Các dòng trong bảng là giả thuyết điều tra, không phải kết luận tự động. Cần thu thập số liệu trong cùng khoảng thời gian và cùng phạm vi đo.

## 14. Quy trình chẩn đoán I/O chậm

Một quy trình thực tế:

1. Xác định ứng dụng, endpoint hoặc thao tác nào chậm; lấy latency p50/p95/p99 nếu có.
2. Kiểm tra CPU, memory pressure và swap để loại trừ các nguyên nhân đi kèm.
3. Dùng `iostat -xz 1` xem IOPS, throughput, await, aqu-sz và `%util`.
4. Dùng `pidstat -d 1` để tìm tiến trình tạo I/O.
5. Dùng `vmstat 1` và `sar -d` để xem tiến trình bị chặn và xu hướng theo thời gian.
6. Xác định mountpoint và thiết bị bên dưới bằng `findmnt -T` và `lsblk`.
7. Đối chiếu giới hạn thiết bị, volume, hypervisor hoặc cloud storage.
8. Kiểm tra kích thước request, tỷ lệ đọc/ghi, sync write, fsync và khả năng gom nhóm.
9. Thay đổi từng yếu tố, đo lại và so sánh cùng loại workload.

### 14.1. Quy trình kiểm tra filesystem gần đầy

1. Chạy `df -hT` để xác định filesystem và phần trăm block đã dùng.
2. Chạy `df -i` để kiểm tra inode.
3. Dùng `du -xhd1` tại mountpoint để tìm thư mục chiếm dung lượng.
4. Nếu `df` và `du` lệch nhiều, kiểm tra `lsof +L1`.
5. Kiểm tra quota, snapshot, reserved blocks và mount lồng nhau.
6. Xác định chủ sở hữu dữ liệu trước khi xóa, rotate hoặc di chuyển.
7. Xác minh lại `df` sau khi tài nguyên được giải phóng.

## 15. Đo I/O có kiểm soát

Khi cần đo hiệu năng thiết bị, có thể dùng fio trong môi trường thử nghiệm:

~~~bash
fio --name=randread --filename=/mnt/testfile --size=2G \
    --rw=randread --bs=4k --ioengine=libaio --iodepth=16 --numjobs=1 \
    --runtime=60 --time_based --direct=1 --group_reporting
~~~

Ví dụ này tạo workload đọc ngẫu nhiên 4 KiB với I/O engine bất đồng bộ `libaio` và queue depth mục tiêu 16 trong 60 giây. `iodepth` lớn hơn 1 không có tác dụng tương đương với mọi I/O engine; nếu hệ thống dùng engine khác, cần kiểm tra khả năng hỗ trợ và queue depth thực tế trong kết quả. Kết quả có thể gồm IOPS, bandwidth và latency distribution.

Lưu ý:

- Chỉ chạy trên file hoặc thiết bị thử nghiệm được phép ghi/đọc; không dùng nhầm thiết bị chứa dữ liệu thật.
- `--direct=1` yêu cầu I/O trực tiếp theo khả năng nền tảng, giúp giảm ảnh hưởng page cache nhưng không loại bỏ mọi cache ở controller hoặc thiết bị.
- Queue depth được yêu cầu không đảm bảo thiết bị luôn duy trì đúng độ sâu đó.
- Kết quả phụ thuộc filesystem, thiết bị, runtime, nhiệt độ, cache, firmware và tải đồng thời.
- Benchmark tổng hợp không thay thế workload thực tế của ứng dụng.

Không nên chạy benchmark ghi phá hủy trên thiết bị đang chứa dữ liệu quan trọng. Với hệ thống production, ưu tiên metric sẵn có và kế hoạch kiểm thử có kiểm soát.

## 16. Những lỗi hiểu và quan sát thường gặp

| Cách hiểu sai | Vì sao sai | Cách tiếp cận tốt hơn |
|---|---|---|
| `%util` 100% luôn có nghĩa thiết bị đã bão hòa | SSD/NVMe có thể xử lý song song nhiều request | Kết hợp latency, queue, throughput và giới hạn backend |
| Throughput cao nghĩa là ứng dụng nhanh | Tail latency có thể rất cao dù thông lượng lớn | Xem p95/p99 ở tầng ứng dụng |
| `df` và `du` phải bằng nhau | Hai công cụ đo ở phạm vi và cách accounting khác nhau | Kiểm tra deleted-open file, metadata, snapshot và mount namespace |
| Còn byte thì chắc chắn tạo được file | Có thể hết inode hoặc quota | Kiểm tra `df -i`, quota và quyền |
| iostat cho biết chính xác tiến trình gây tải | iostat chủ yếu thống kê thiết bị | Kết hợp pidstat, tracing và metric ứng dụng |
| await là latency ở mọi lớp | await là số liệu theo cách đo của block layer | Gắn rõ điểm đo và đối chiếu app latency |
| Tăng buffer luôn giải quyết I/O chậm | Có thể chỉ tăng queue và RAM sử dụng | Xác định bottleneck và đo trước/sau |
| Thiết bị guest là thiết bị vật lý | Máy ảo/container có nhiều lớp ánh xạ | Lần theo volume, hypervisor và storage backend |

## 17. Checklist quan sát định kỳ

Với một máy chủ hoặc workload lưu trữ, nên theo dõi:

- IOPS đọc và ghi.
- Throughput đọc và ghi.
- Kích thước request trung bình.
- await đọc/ghi và queue depth.
- `%util` cùng loại thiết bị.
- p50/p95/p99 latency ở ứng dụng hoặc storage service.
- Dung lượng filesystem và tỷ lệ sử dụng.
- Inode đã dùng và còn trống.
- Quota, snapshot và dung lượng volume.
- Số file đã xóa nhưng còn được tiến trình mở khi có dấu hiệu lệch `df`/`du`.
- Lỗi I/O, timeout, reset thiết bị và retransmission nếu storage qua mạng.

Nên đặt cảnh báo theo cả mức và tốc độ thay đổi. Ví dụ, filesystem 85% có thể bình thường với phân vùng dữ liệu có kế hoạch tăng trưởng, nhưng tăng từ 60% lên 90% trong một giờ là tín hiệu cần điều tra. Với latency, cảnh báo p99 kéo dài thường hữu ích hơn một spike ngắn đơn lẻ.

## 18. Tự kiểm tra

1. IOPS và throughput khác nhau thế nào?
2. Vì sao cùng IOPS nhưng hai workload có thể có throughput khác nhau?
3. await và aqu-sz trong iostat cho biết điều gì?
4. Vì sao `%util` 100% trên NVMe không đủ để kết luận thiết bị bão hòa?
5. Vì sao cần p95/p99 thay vì chỉ nhìn latency trung bình?
6. Định luật Little liên hệ queue depth, throughput và latency ra sao?
7. `df -hT` và `df -i` kiểm tra hai loại tài nguyên nào?
8. Vì sao filesystem có thể hết inode khi vẫn còn nhiều byte?
9. Vì sao `df` có thể báo dùng nhiều hơn `du`?
10. Làm thế nào tìm tệp đã xóa nhưng còn được tiến trình mở?
11. Vì sao cần dùng `findmnt -T` khi điều tra một đường dẫn?
12. Container có thể hết dung lượng dù host còn trống vì những giới hạn nào?
13. Khi nào dùng iostat, vmstat, sar và pidstat?
14. Vì sao benchmark fio cần được chạy trong môi trường kiểm soát?

**Gợi ý trả lời:** IOPS đếm request còn throughput đo byte mỗi giây; kích thước request làm thay đổi byte truyền trên mỗi I/O; await đo thời gian trung bình request còn aqu-sz đo queue; NVMe có song song nên `%util` không trực tiếp biểu thị bão hòa; percentile thể hiện tail latency; Little's Law là L = λ × W; df -hT kiểm tra block còn df -i kiểm tra inode; hết inode ngăn tạo file; df tính cả block không còn tên hoặc metadata/snapshot trong khi du duyệt file; lsof +L1 tìm file đã unlink còn mở; findmnt xác định filesystem chứa path; container có writable layer, volume và quota riêng; mỗi công cụ quan sát một lớp khác nhau; fio có thể tạo tải và thay đổi dữ liệu nên cần kiểm soát.

## 19. Kết luận

Quan sát lưu trữ cần kết hợp hoạt động thiết bị, độ trễ I/O và dung lượng filesystem. IOPS cho biết tần suất request, throughput cho biết lượng dữ liệu, còn await, queue depth và percentile latency cho biết chi phí chờ ở các lớp khác nhau. `%util` cần được diễn giải theo loại thiết bị và khả năng xử lý song song. `df`, `du` và `df -i` trả lời các câu hỏi khác nhau về block, tệp và inode; chênh lệch giữa chúng có thể đến từ file đã xóa còn mở, metadata, snapshot hoặc mount namespace. Quy trình chẩn đoán tốt lần theo đường đi từ ứng dụng qua filesystem đến thiết bị và storage backend, đo các tín hiệu trong cùng khoảng thời gian rồi kiểm chứng nguyên nhân trước khi thay đổi cấu hình.
