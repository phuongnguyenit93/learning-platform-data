# Kiểm soát I/O khi driver, thiết bị và cgroup controller hỗ trợ

Container có thể tạo ra nhiều thao tác đọc và ghi trên storage dùng chung của host. Một workload ghi log, xử lý batch hoặc truy vấn database có thể chiếm phần lớn băng thông đĩa và làm tăng độ trễ của các ứng dụng khác. Trên Linux, cgroups có thể giới hạn hoặc phân bổ tương đối block I/O cho nhóm tiến trình khi kernel, controller, thiết bị và driver hỗ trợ. Docker cung cấp các tùy chọn để đặt giới hạn theo byte mỗi giây (BPS), số thao tác mỗi giây (IOPS) hoặc trọng số tương đối. Cần hiểu rõ phạm vi của các cơ chế này vì không phải mọi filesystem, storage backend hay thiết bị đều hỗ trợ giống nhau.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào block I/O control: phân biệt giới hạn băng thông và IOPS, phân biệt hard limit với weight, đọc cấu hình cgroup v1/v2, ánh xạ Docker option tới thiết bị lưu trữ thực tế và kiểm tra tác động lên workload.

## 1. I/O của container đi qua đâu?

Container không có ổ đĩa vật lý riêng. Tiến trình trong container đọc/ghi file thông qua filesystem mà container nhìn thấy; dữ liệu cuối cùng có thể nằm trong writable layer, named volume, bind mount hoặc storage bên ngoài. Với local filesystem trên Linux, các thao tác block I/O cuối cùng đi qua block layer và thiết bị lưu trữ phía dưới.

Mô hình khái quát:

~~~text
Ứng dụng trong container
          |
          v
Filesystem trong mount namespace
          |
          +---- writable layer / overlay filesystem
          |
          +---- named volume / bind mount
          |
          v
Filesystem trên host
          |
          v
Block layer của Linux
          |
          v
Thiết bị block và driver
          |
          v
SSD / HDD / virtual disk / storage backend
~~~

Cgroup I/O controller áp dụng chính sách ở tầng block I/O. Nó không phải bộ giới hạn chung cho mọi thao tác đọc/ghi của ứng dụng. Ví dụ:

- Request được phục vụ từ page cache có thể không tạo block I/O tương ứng tại thời điểm ứng dụng đọc.
- Ghi buffered có thể được kernel gom và writeback xuống thiết bị sau đó.
- Network filesystem, object storage, FUSE hoặc storage plugin có đường xử lý riêng và có thể không chịu cùng cơ chế block I/O.
- Writable layer của container thường dùng overlay filesystem; block I/O phát sinh có thể đi tới thiết bị chứa Docker data root chứ không phải một thiết bị riêng của container.

Vì vậy, cần xác định filesystem và thiết bị backing trước khi cấu hình giới hạn.

## 2. Block I/O control là gì?

Block I/O control là cơ chế kernel điều tiết hoạt động đọc/ghi ở tầng block device cho một cgroup. Chính sách thường có hai nhóm:

1. **Giới hạn tuyệt đối (throttling):** đặt mức tối đa cho tốc độ đọc/ghi theo byte mỗi giây hoặc số thao tác mỗi giây.
2. **Trọng số tương đối (weight):** phân chia tỷ lệ phục vụ giữa các cgroup khi cùng tranh chấp một thiết bị.

Các chính sách có thể đặt riêng cho đọc và ghi. Khi thiết bị hoặc controller hỗ trợ, có thể áp dụng theo từng device major:minor.

Không phải mọi Docker host đều hỗ trợ mọi chính sách. Kết quả phụ thuộc:

- Kernel Linux và phiên bản cgroup.
- Controller blkio của cgroup v1 hoặc io của cgroup v2.
- Cgroup driver và cách Docker Engine tổ chức hierarchy.
- Block device, driver và I/O scheduler.
- Loại filesystem hoặc storage backend chứa dữ liệu.
- Phiên bản Docker Engine và cách engine ánh xạ tùy chọn sang cgroup.

Nếu một lớp không hỗ trợ, Docker có thể từ chối cấu hình, không áp dụng giới hạn hoặc chỉ áp dụng được một phần. Luôn xác minh ở cgroup và đo trên workload thật.

## 3. BPS và IOPS đo hai khía cạnh khác nhau

**BPS (bytes per second)** giới hạn số byte đọc hoặc ghi trong một giây. Nó kiểm soát băng thông dữ liệu.

**IOPS (I/O operations per second)** giới hạn số request I/O trong một giây. Nó kiểm soát số lượng thao tác.

Ví dụ:

| Giới hạn | Ý nghĩa |
|---|---|
| Read BPS = 10 MiB/s | Tổng dữ liệu đọc từ thiết bị bị giới hạn khoảng 10 MiB mỗi giây |
| Write BPS = 5 MiB/s | Tổng dữ liệu ghi xuống thiết bị bị giới hạn khoảng 5 MiB mỗi giây |
| Read IOPS = 500 | Tối đa khoảng 500 thao tác đọc mỗi giây |
| Write IOPS = 200 | Tối đa khoảng 200 thao tác ghi mỗi giây |

BPS và IOPS không thay thế nhau. Với request nhỏ, giới hạn IOPS có thể đạt trước giới hạn BPS. Với request lớn, giới hạn BPS có thể đạt trước.

Ví dụ, nếu workload đọc các block 4 KiB và đạt 1.000 IOPS, lượng dữ liệu lý thuyết khoảng 4.000 KiB mỗi giây. Nếu workload đọc block 1 MiB ở cùng 1.000 IOPS, lượng dữ liệu lý thuyết lớn hơn rất nhiều. Kích thước request, queue depth và độ trễ thiết bị quyết định throughput thực tế.

## 4. Read và write có giới hạn riêng

Kernel và Docker cho phép đặt giới hạn đọc và ghi riêng khi cơ chế tương ứng được hỗ trợ:

- Read BPS: giới hạn byte đọc mỗi giây.
- Write BPS: giới hạn byte ghi mỗi giây.
- Read IOPS: giới hạn số request đọc mỗi giây.
- Write IOPS: giới hạn số request ghi mỗi giây.

Một workload có thể cần đọc nhanh nhưng ghi chậm, chẳng hạn ứng dụng truy vấn dữ liệu lớn nhưng chỉ ghi log nhỏ. Một workload khác có thể tạo nhiều write nhỏ, chẳng hạn database hoặc queue.

Nếu đặt cả BPS và IOPS cho cùng một chiều, request có thể bị điều tiết khi chạm một trong các giới hạn đang áp dụng. Khi đánh giá, phải quan sát cả byte rate, operation rate, latency và queue depth.

## 5. Hard limit khác weight như thế nào?

Hard limit đặt mức tối đa. Khi cgroup sử dụng hết ngân sách được phép trong khoảng điều tiết, I/O có thể bị trì hoãn cho đến khi có ngân sách mới.

Weight đặt mức ưu tiên tương đối giữa các nhóm cùng cạnh tranh một thiết bị. Weight không bảo đảm một mức throughput tuyệt đối và không nhất thiết hạn chế một workload khi thiết bị đang rảnh.

| Tiêu chí | BPS/IOPS limit | I/O weight |
|---|---|---|
| Loại chính sách | Hard cap | Tỷ lệ tương đối |
| Mục đích | Ngăn workload vượt mức I/O đã định | Chia sẻ thiết bị khi có tranh chấp |
| Khi thiết bị rảnh | Workload vẫn bị giới hạn bởi cap | Workload có thể dùng phần năng lực còn rảnh |
| Đơn vị | Byte/s hoặc operation/s | Giá trị trọng số |
| Kết quả | Có thể dự đoán trần tốc độ gần đúng | Phụ thuộc workload và mức tranh chấp |

Có thể kết hợp hai cơ chế: dùng weight để ưu tiên workload quan trọng và dùng hard limit để ngăn workload nền chiếm quá nhiều băng thông. Phải kiểm tra thứ tự và cách các chính sách tương tác trên kernel/driver cụ thể.

## 6. Giới hạn I/O bằng Docker CLI

Docker có các tùy chọn block I/O sau trên môi trường Linux và khi backend hỗ trợ:

| Tùy chọn | Chức năng |
|---|---|
| **--device-read-bps** | Giới hạn byte đọc mỗi giây trên device |
| **--device-write-bps** | Giới hạn byte ghi mỗi giây trên device |
| **--device-read-iops** | Giới hạn số thao tác đọc mỗi giây trên device |
| **--device-write-iops** | Giới hạn số thao tác ghi mỗi giây trên device |
| **--blkio-weight** | Đặt trọng số I/O tương đối của container |
| **--blkio-weight-device** | Đặt trọng số riêng cho một device |

Ví dụ giới hạn đọc và ghi theo băng thông:

~~~bash
docker run -d --name batch-worker \
  --device-read-bps /dev/sda:10mb \
  --device-write-bps /dev/sda:5mb \
  example/worker:1.0
~~~

Ví dụ giới hạn theo IOPS:

~~~bash
docker run -d --name image-processor \
  --device-read-iops /dev/sda:500 \
  --device-write-iops /dev/sda:200 \
  example/processor:1.0
~~~

Đơn vị tốc độ được Docker CLI chấp nhận theo định dạng của tùy chọn, ví dụ 10mb; cần đối chiếu cách parser của phiên bản Docker đang sử dụng. IOPS là số nguyên thao tác mỗi giây.

Các tham số trên nhận đường dẫn thiết bị block và mức giới hạn. Đường dẫn phải đại diện cho device mà kernel/controller có thể điều tiết. Không truyền đường dẫn mount point như /var/lib/app/data thay cho thiết bị block.

## 7. Đặt I/O weight bằng Docker

Docker cung cấp trọng số tổng thể cho container:

~~~bash
docker run -d --name api \
  --blkio-weight 700 \
  example/api:1.0
~~~

Trọng số CLI thường nằm trong khoảng 10 đến 1000; giá trị mặc định thường là 500. Giá trị cao hơn thể hiện mức ưu tiên tương đối cao hơn khi có tranh chấp, không có nghĩa container nhận một tỷ lệ throughput cố định trong mọi tình huống.

Có thể đặt weight riêng cho device:

~~~bash
docker run -d --name database \
  --blkio-weight-device /dev/sda:800 \
  example/database:1.0
~~~

Khả năng thực thi weight phụ thuộc controller và I/O scheduler. Trên một số cấu hình kernel, chính sách weight truyền thống của cgroup v1 phụ thuộc scheduler hỗ trợ proportional I/O; trên cgroup v2, controller io và device cũng phải hỗ trợ phân phối weight. Nếu thiết bị không hỗ trợ chính sách này, thay đổi weight có thể không tạo ra kết quả mong đợi.

Không thể quy đổi --blkio-weight=700 thành 70% băng thông thiết bị. Weight chỉ có ý nghĩa tương đối so với các cgroup cạnh tranh trên cùng thiết bị và trong cùng điều kiện.

## 8. Xác định thiết bị chứa dữ liệu container

Trước khi đặt giới hạn, cần xác định dữ liệu đang nằm trên thiết bị nào.

Trên Linux, xem block device và major:minor:

~~~bash
lsblk -o NAME,MAJ:MIN,TYPE,SIZE,FSTYPE,MOUNTPOINTS
~~~

Xác định filesystem chứa Docker data root:

~~~bash
docker info
findmnt -T /var/lib/docker
~~~

Docker data root có thể được cấu hình sang vị trí khác. Dùng docker info để xem Docker Root Dir rồi kiểm tra filesystem thực tế chứa đường dẫn đó.

Xác định filesystem của một thư mục dữ liệu:

~~~bash
findmnt -T /srv/app-data
df -T /srv/app-data
~~~

Các lệnh này giúp tìm filesystem và source device. Nếu filesystem nằm trên LVM, device-mapper, RAID, multipath hoặc virtual disk, cần lần tiếp xuống các block device bên dưới để hiểu điểm áp dụng throttle.

Không giả định mọi volume đều nằm trên /dev/sda. Named volume thường được lưu dưới Docker data root, bind mount nằm trên filesystem của source path, còn volume plugin có thể dùng storage backend riêng.

## 9. Major:minor và device identity

Cgroup I/O controller thường nhận diện block device bằng cặp **major:minor**, ví dụ 8:0. Đây là định danh kernel cho device, không phải tên mount point.

Trên cgroup v2, io.max và io.weight dùng major:minor để áp dụng chính sách theo device. Docker CLI thường nhận đường dẫn thiết bị, sau đó engine/kernel ánh xạ sang device identity tương ứng.

Kiểm tra:

~~~bash
lsblk -o NAME,MAJ:MIN,TYPE,MOUNTPOINTS
ls -l /dev/sda
~~~

Thiết bị có thể xuất hiện dưới tên khác sau reboot, thay đổi cấu hình storage hoặc trên host khác. Trong script triển khai, không nên ghi cứng tên /dev/sda nếu môi trường không bảo đảm tên đó ổn định. Xác minh thiết bị trên từng host hoặc dùng lớp quản lý storage có định danh ổn định.

## 10. Cgroup v1: blkio controller

Trên cgroup v1, controller block I/O có tên **blkio**. Tùy chính sách và kernel, các file thường gặp gồm:

| File | Vai trò |
|---|---|
| blkio.weight | Trọng số I/O chung của cgroup |
| blkio.weight_device | Trọng số theo device |
| blkio.throttle.read_bps_device | Giới hạn byte đọc mỗi giây theo device |
| blkio.throttle.write_bps_device | Giới hạn byte ghi mỗi giây theo device |
| blkio.throttle.read_iops_device | Giới hạn số thao tác đọc mỗi giây |
| blkio.throttle.write_iops_device | Giới hạn số thao tác ghi mỗi giây |
| blkio.throttle.io_service_bytes | Số byte I/O được phục vụ theo device và loại thao tác |
| blkio.throttle.io_serviced | Số thao tác I/O được phục vụ |

Ví dụ định dạng file giới hạn theo device:

~~~text
8:0 10485760
~~~

Giá trị ví dụ biểu thị mức byte/s cho device major:minor 8:0. File cấu hình weight hoặc thống kê có thể dùng định dạng khác; đọc đúng tài liệu controller thay vì áp dụng chung một cú pháp cho mọi file.

Trên cgroup v1, chính sách weight và throttle có lịch sử hỗ trợ khác nhau. Weight phụ thuộc scheduler/block layer có hỗ trợ proportional weight; các interface throttle BPS/IOPS cũng phụ thuộc device và kernel. Không suy ra rằng sự hiện diện của thư mục blkio đồng nghĩa mọi chính sách đều có hiệu lực.

## 11. Cgroup v2: io controller

Trên cgroup v2, controller block I/O có tên **io**. Một số file chính:

| File | Vai trò |
|---|---|
| io.max | Đặt giới hạn BPS và IOPS theo device |
| io.weight | Đặt trọng số I/O tương đối |
| io.stat | Thống kê byte và số thao tác theo device |
| io.pressure | Thông tin áp lực I/O (PSI) khi kernel hỗ trợ |
| io.latency | Cơ chế điều khiển độ trễ trên cấu hình/kernel hỗ trợ |

io.max dùng định dạng một dòng cho mỗi device:

~~~text
MAJOR:MINOR rbps=VALUE wbps=VALUE riops=VALUE wiops=VALUE
~~~

Ví dụ:

~~~text
8:0 rbps=10485760 wbps=5242880 riops=500 wiops=200
~~~

Ý nghĩa:

- rbps: giới hạn byte đọc mỗi giây.
- wbps: giới hạn byte ghi mỗi giây.
- riops: giới hạn số thao tác đọc mỗi giây.
- wiops: giới hạn số thao tác ghi mỗi giây.

Có thể đặt một số trường là max để không giới hạn theo chiều đó, ví dụ:

~~~text
8:0 rbps=max wbps=5242880 riops=max wiops=200
~~~

io.weight dùng giá trị mặc định và các override theo device. Trên cgroup v2, dải weight của kernel khác với dải --blkio-weight mà Docker CLI công bố; Docker Engine chịu trách nhiệm ánh xạ cấu hình phù hợp với phiên bản. Không chuyển trực tiếp giá trị weight từ cgroup v1 sang v2 mà không kiểm tra semantics và mapping.

## 12. Kiểm tra controller io có được bật không

Trên cgroup v2, controller có thể không được bật ở mọi cấp hierarchy. Có thể kiểm tra các file:

~~~bash
cat /sys/fs/cgroup/cgroup.controllers
cat /sys/fs/cgroup/cgroup.subtree_control
~~~

Nếu io không xuất hiện trong controller khả dụng hoặc chưa được bật ở hierarchy liên quan, các file và chính sách I/O có thể không xuất hiện ở cgroup của container.

Không tự ý ghi vào cgroup.subtree_control trên host production. Controller delegation và hierarchy thường do systemd hoặc container runtime quản lý. Thay đổi sai cấp có thể ảnh hưởng workload khác hoặc xung đột với service manager.

Kiểm tra Docker:

~~~bash
docker info
~~~

Đối chiếu Cgroup Driver và Cgroup Version, sau đó xác định cgroup path của container qua /proc/self/cgroup hoặc thông tin runtime phù hợp. Đường dẫn thực tế phụ thuộc cgroup driver và systemd; tránh giả định luôn nằm ở một thư mục cố định.

## 13. Device và driver có thể không hỗ trợ giống nhau

Khả năng áp dụng I/O control phụ thuộc nơi I/O được phát ra và đường đi của request:

- Thiết bị block vật lý như SSD/HDD thường có thể tham gia cơ chế block I/O control nếu kernel và driver hỗ trợ.
- Virtual disk trong máy ảo có thể được điều tiết ở guest, host hoặc cả hai tầng; giới hạn ở một tầng không bảo đảm throughput cuối cùng.
- Device-mapper, LVM, RAID và multipath có thể tạo nhiều lớp block device; phải xác định tầng đang nhận request và tầng cần áp chính sách.
- Network filesystem, FUSE và object storage không nhất thiết đi qua block device cục bộ theo cách controller mong đợi.
- Một số I/O được phục vụ từ cache không đi xuống thiết bị tại thời điểm truy cập, nên không phản ánh đầy đủ hoạt động ứng dụng.

Trên thiết bị đa hàng đợi (multi-queue), scheduler và driver có thể ảnh hưởng cách weight được thực thi. Các chính sách cgroup vẫn có thể hoạt động ở block layer nhưng không phải mọi scheduler đều cung cấp cùng mức kiểm soát hoặc fairness.

Nếu driver/backend không hỗ trợ, không thể buộc cgroup tạo ra hard cap chính xác chỉ bằng cách thêm Docker flag. Hãy kiểm tra kernel documentation, trạng thái controller và số liệu thực nghiệm.

## 14. Writable layer, volume và bind mount chịu giới hạn nào?

Một container có thể ghi dữ liệu vào nhiều nơi:

| Vùng dữ liệu | Thiết bị có thể chịu I/O |
|---|---|
| Writable layer | Thiết bị chứa Docker data root hoặc backing filesystem của overlay |
| Named volume local | Thiết bị chứa volume data root, trừ khi volume dùng driver khác |
| Bind mount | Thiết bị chứa source path trên host |
| Volume plugin | Backend và thiết bị do plugin/storage system quản lý |
| tmpfs | Bộ nhớ; không phải block device lưu trữ thông thường |

Nếu writable layer và named volume cùng nằm trên một block device, giới hạn theo device có thể ảnh hưởng cả hai đường dữ liệu. Nếu volume nằm trên device khác, giới hạn đặt cho device của Docker data root có thể không kiểm soát volume đó.

Bind mount trỏ tới /srv/data không có nghĩa /srv/data là device. Phải tìm filesystem chứa nó bằng findmnt -T, rồi xác định block device backing nếu có.

Với Docker Desktop, Docker Engine chạy trong môi trường Linux ảo hóa. Thiết bị mà cgroup bên trong VM nhìn thấy có thể là virtual disk, không phải SSD vật lý của máy Windows/macOS. Giới hạn trong guest không tương đương trực tiếp giới hạn trên thiết bị vật lý của host.

## 15. Cấu hình I/O trong Docker Compose

Compose hỗ trợ nhóm cấu hình **blkio_config** trên nền tảng và engine có hỗ trợ. Ví dụ:

~~~yaml
services:
  batch:
    image: example/batch:1.0
    blkio_config:
      weight: 300
      weight_device:
        - path: /dev/sda
          weight: 400
      device_read_bps:
        - path: /dev/sda
          rate: "10mb"
      device_write_bps:
        - path: /dev/sda
          rate: "5mb"
      device_read_iops:
        - path: /dev/sda
          rate: 500
      device_write_iops:
        - path: /dev/sda
          rate: 200
~~~

Trong ví dụ:

- weight đặt trọng số chung.
- weight_device đặt trọng số cho một device.
- device_read_bps và device_write_bps đặt giới hạn byte/s.
- device_read_iops và device_write_iops đặt giới hạn thao tác/s.

Các trường và kiểu dữ liệu cần được xác nhận với Compose Specification và phiên bản Docker Compose đang dùng. Một cấu hình YAML hợp lệ chưa chứng minh Docker Engine có thể thực thi chính sách trên thiết bị đó.

Kiểm tra cấu hình đã render:

~~~bash
docker compose config
~~~

Sau khi triển khai, kiểm tra container và cgroup thực tế. Nếu thuộc tính không được hỗ trợ trên nền tảng hiện tại, Compose/Engine có thể cảnh báo, từ chối hoặc không áp dụng như mong muốn.

## 16. Xem cấu hình Docker đã nhận

Inspect container để xem các giá trị được gửi qua Docker API:

~~~bash
docker inspect --format \
  'weight={{.HostConfig.BlkioWeight}} readBps={{json .HostConfig.BlkioDeviceReadBps}} writeBps={{json .HostConfig.BlkioDeviceWriteBps}} readIops={{json .HostConfig.BlkioDeviceReadIOps}} writeIops={{json .HostConfig.BlkioDeviceWriteIOps}}' \
  batch
~~~

Tên field trong Go template phụ thuộc Docker API/Engine version. Nếu template không nhận field hoặc trả về giá trị rỗng, xem toàn bộ phần HostConfig đã lọc an toàn hoặc kiểm tra API schema của phiên bản đang chạy.

Inspect xác nhận cấu hình container mà Docker lưu, nhưng chưa chứng minh kernel đã áp dụng giới hạn vào device thực tế. Bước tiếp theo là đọc cgroup file phù hợp và đo I/O.

## 17. Quan sát thống kê I/O trong cgroup

Trên cgroup v2, file io.stat thường có dạng:

~~~text
8:0 rbytes=104857600 wbytes=52428800 rios=12000 wios=6000
~~~

Các trường phổ biến:

- rbytes: số byte đọc.
- wbytes: số byte ghi.
- rios: số thao tác đọc.
- wios: số thao tác ghi.
- dbytes và dios: discard bytes/operations nếu thiết bị và kernel cung cấp.

Đây là bộ đếm tích lũy, không phải tốc độ tức thời. Muốn tính tốc độ trung bình, lấy chênh lệch hai lần đọc counter chia cho khoảng thời gian giữa hai lần lấy mẫu.

Trên cgroup v1, các file như blkio.io_service_bytes, blkio.io_serviced hoặc biến thể blkio.throttle.* cung cấp thống kê theo device và loại thao tác. Trường sẵn có phụ thuộc kernel và policy.

io.pressure trên cgroup v2 cung cấp Pressure Stall Information cho I/O khi được hỗ trợ. PSI giúp quan sát thời gian tiến trình bị stall do áp lực I/O; nó không thay thế counter bytes/operations và không tự cho biết nguyên nhân là giới hạn cgroup hay thiết bị quá tải.

## 18. Công cụ quan sát ở cấp host

Một số công cụ hữu ích:

~~~bash
iostat -xz 1
~~~

iostat hiển thị utilization, throughput, IOPS, queue và latency theo thiết bị. Công cụ này quan sát device ở cấp host, không tự tách chính xác mức tiêu thụ theo từng container.

~~~bash
pidstat -d 1
~~~

pidstat -d hiển thị hoạt động I/O theo process khi kernel và sysstat cung cấp dữ liệu tương ứng.

~~~bash
iotop
~~~

iotop hỗ trợ xem process đang tạo I/O. Quyền và độ chính xác phụ thuộc kernel, cgroup, quyền truy cập và cấu hình hệ thống.

docker stats chủ yếu hiển thị tổng BLOCK I/O đọc/ghi tích lũy cho container theo cách Docker cung cấp. Nó không phải biểu đồ throttling đầy đủ và không chứng minh hard limit đang hoạt động.

Khi đánh giá, kết hợp counter cgroup, số liệu thiết bị, latency ứng dụng và queue. Một container có thể bị chậm vì thiết bị đang quá tải dù không chạm quota; ngược lại, thiết bị có thể còn nhàn rỗi nhưng container vẫn bị throttle bởi giới hạn riêng.

## 19. Thử nghiệm giới hạn trong môi trường lab

Thử nghiệm trên thiết bị lab hoặc filesystem riêng, không chạy benchmark gây tải lớn trên volume production. Trước tiên xác định device backing thư mục thử nghiệm:

~~~bash
mkdir -p /srv/io-lab
findmnt -T /srv/io-lab
lsblk -o NAME,MAJ:MIN,TYPE,MOUNTPOINTS
~~~

Nếu /srv/io-lab nằm trên /dev/sdb, có thể thử một container ghi file với giới hạn BPS:

~~~bash
docker run --rm --name io-test \
  --device-write-bps /dev/sdb:5mb \
  --mount type=bind,source=/srv/io-lab,target=/data \
  alpine:3.20 \
  sh -c 'dd if=/dev/zero of=/data/test.bin bs=1M count=100 conv=fdatasync'
~~~

Lệnh dd tạo dữ liệu thử và đồng bộ ghi cuối. Thời gian hoàn tất phụ thuộc cache, filesystem, thiết bị, giới hạn và các tác nhân khác. Một lần chạy đơn lẻ không đủ chứng minh hard limit; cần đo nhiều lần và đọc counter cgroup/device.

Thử giới hạn đọc:

~~~bash
docker run --rm --name io-read-test \
  --device-read-bps /dev/sdb:5mb \
  --mount type=bind,source=/srv/io-lab,target=/data,readonly \
  alpine:3.20 \
  sh -c 'dd if=/data/test.bin of=/dev/null bs=1M'
~~~

Đọc từ page cache có thể làm tốc độ quan sát khác với tốc độ block device. Nếu cần benchmark I/O thật, dùng công cụ phù hợp như fio với cấu hình cache/direct I/O được hiểu rõ, và chỉ chạy trên dữ liệu thử nghiệm.

## 20. Vì sao kết quả đo có thể khác giới hạn đặt?

Một hard limit không nhất thiết làm mọi biểu đồ hiển thị đúng một đường phẳng ở giá trị cấu hình:

- Page cache có thể phục vụ đọc mà không phát sinh I/O thiết bị.
- Buffered write có thể được ghi xuống thiết bị muộn hơn thời điểm ứng dụng gọi write.
- Kernel có thể gom nhiều request thành request lớn hoặc merge I/O.
- Thiết bị có latency và throughput biến động theo queue, firmware, cache và workload.
- Nhiều cgroup cùng dùng một thiết bị và cùng bị giới hạn bởi thiết bị vật lý.
- I/O có thể đi qua nhiều tầng device-mapper, RAID, virtual disk hoặc network storage.
- Counter có thể tính ở các lớp khác nhau; số liệu process, cgroup và device không nhất thiết bằng nhau.

Khi so sánh BPS/IOPS, phải xác định cùng tầng đo, cùng khoảng lấy mẫu và cùng loại workload. Đừng kết luận controller không hoạt động chỉ từ một cột BLOCK I/O của docker stats.

## 21. Chọn BPS, IOPS và weight cho từng workload

| Workload | Chính sách có thể cân nhắc | Lý do |
|---|---|---|
| Batch ghi file lớn | Write BPS limit | Giới hạn băng thông ghi để giảm ảnh hưởng workload khác |
| Workload nhiều file nhỏ | Read/write IOPS limit | Kiểm soát số request nhỏ phát sinh |
| Database latency-sensitive | Weight tương đối và giới hạn thận trọng sau khi đo | Ưu tiên database khi tranh chấp; tránh throttle quá chặt gây tăng latency |
| Log hoặc xử lý nền | BPS/IOPS cap thấp hơn workload tương tác | Ngăn workload nền chiếm tài nguyên storage |
| Workload cần chia sẻ công bằng | Weight | Phân bổ tương đối khi nhiều cgroup cùng tải thiết bị |

Không có một mức weight hoặc BPS/IOPS tối ưu cho mọi host. Cần đo baseline, xác định mức tải đỉnh và đặt chính sách dựa trên SLA, latency và throughput.

Với database, I/O throttling quá thấp có thể làm tăng thời gian flush, checkpoint, WAL và query latency. Đặt giới hạn dựa trên benchmark có đại diện cho kích thước request, concurrency và pattern đọc/ghi thực tế.

## 22. Thay đổi giới hạn trên container đang chạy

Docker hỗ trợ cập nhật một số tài nguyên của container bằng docker update, nhưng khả năng cập nhật I/O cụ thể phụ thuộc phiên bản Engine và backend.

Ví dụ cập nhật weight:

~~~bash
docker update --blkio-weight 600 batch
~~~

Không phải mọi tùy chọn per-device BPS/IOPS đều có thể cập nhật trên mọi phiên bản. Kiểm tra docker update --help của Engine hiện tại và xác minh cấu hình sau thao tác. Nếu không hỗ trợ cập nhật trực tiếp, cần recreate container từ cấu hình khai báo đã sửa.

Sau thay đổi, kiểm tra:

~~~bash
docker inspect batch
~~~

Đối chiếu cgroup file và số liệu I/O. Ghi cấu hình mong muốn vào Compose hoặc hệ thống triển khai để lần recreate tiếp theo giữ đúng chính sách.

## 23. Các giới hạn và rủi ro khi áp dụng

Một số lưu ý quan trọng:

- I/O controller giới hạn block I/O, không phải mọi loại network I/O hoặc thao tác filesystem.
- Device path phải trỏ tới block device thực tế mà controller quản lý.
- Volume plugin, NFS, FUSE và object storage có thể không chịu cùng cơ chế.
- Weight chỉ có tác dụng tương đối khi có tranh chấp và khi device/scheduler hỗ trợ.
- Cache và writeback làm số liệu ứng dụng khác số liệu block device.
- Đặt hard limit quá thấp có thể làm tăng latency, queue và timeout.
- Giới hạn theo device có thể ảnh hưởng nhiều container cùng dùng device đó nếu policy áp dụng ở các cấp khác nhau.
- Cgroup cha có thể áp chính sách bổ sung, làm tổng ngân sách thấp hơn giới hạn riêng của container.
- Docker Desktop/VM có thể chỉ thấy virtual disk, không điều khiển trực tiếp thiết bị vật lý host.
- Việc expose device node bằng --device là một cấu hình khác; không cần cấp quyền truy cập device node cho ứng dụng chỉ để đặt I/O limit.

Không dùng I/O throttling như biện pháp duy nhất để cô lập dữ liệu hoặc bảo vệ tính toàn vẹn. Cần kết hợp filesystem permission, volume isolation, quota dung lượng, backup và kiểm soát truy cập phù hợp.

## 24. Lỗi thường gặp khi cấu hình I/O control

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Docker từ chối --device-read-bps | Device path không hợp lệ hoặc backend không hỗ trợ | Xác minh block device, kernel và Engine version |
| Flag được nhận nhưng throughput không đổi | I/O đi qua device khác hoặc controller không thực thi | Kiểm tra backing device, cgroup file và đo ở cùng tầng |
| Weight thay đổi nhưng không thấy khác biệt | Không có tranh chấp hoặc scheduler/device không hỗ trợ weight | Tạo workload cạnh tranh trong lab và xác minh scheduler |
| Container bị chậm dù device còn rảnh | Hard limit riêng đã bị chạm | Kiểm tra BPS/IOPS quota và throttling |
| IOPS thấp nhưng BPS cũng thấp | Request nhỏ hoặc IOPS cap đạt trước | Xem kích thước I/O và điều chỉnh đúng loại giới hạn |
| Đặt giới hạn trên /dev/sda nhưng volume không chịu ảnh hưởng | Volume nằm trên device khác hoặc storage backend riêng | Dùng findmnt, lsblk và xác định đường đi dữ liệu |
| Không thấy io.max | Cgroup v2 io controller chưa được bật hoặc không được delegate | Kiểm tra cgroup.controllers và hierarchy |
| Không thấy file blkio | Host dùng cgroup v2 hoặc controller không được mount | Kiểm tra docker info và cgroup version |
| docker stats không thể hiện throttle | BLOCK I/O không phải chỉ số throttle chi tiết | Đọc io.stat/blkio stats và đo latency |
| Giới hạn bị mất sau recreate | Chỉ sửa runtime, không sửa cấu hình khai báo | Cập nhật Compose/deployment source |
| Đọc file rất nhanh dù read BPS thấp | Dữ liệu được phục vụ từ page cache | Đo block I/O thật và kiểm soát cache trong lab |

## 25. Checklist trước khi bật I/O control

Trước khi áp dụng trên host vận hành, xác nhận:

- Đã xác định dữ liệu nằm trong writable layer, named volume, bind mount hay backend ngoài.
- Đã tìm được block device backing và major:minor phù hợp.
- Đã xác nhận Docker Engine dùng cgroup v1 hay v2.
- Controller blkio hoặc io có sẵn và được bật trong hierarchy liên quan.
- Kernel, driver, scheduler và thiết bị hỗ trợ loại chính sách cần dùng.
- Đã phân biệt BPS, IOPS, hard limit và relative weight.
- Đã chọn giới hạn đọc/ghi theo workload và SLA.
- Đã kiểm tra Docker CLI/Compose version hỗ trợ các thuộc tính đã khai báo.
- Đã inspect cấu hình container sau triển khai.
- Đã đọc cgroup file tương ứng và xác minh device identity.
- Đã đo throughput, IOPS, latency và queue ở môi trường thử nghiệm.
- Đã tính đến page cache, buffered write và storage nhiều tầng.
- Đã theo dõi tác động lên workload khác dùng chung thiết bị.
- Đã lưu cấu hình mong muốn trong nguồn triển khai và có cách rollback.

## Kết luận

Cgroup I/O control có thể giới hạn block I/O theo BPS hoặc IOPS và phân bổ tương đối bằng weight khi kernel, controller, driver và thiết bị hỗ trợ. Docker cung cấp các tùy chọn --device-read-bps, --device-write-bps, --device-read-iops, --device-write-iops, --blkio-weight và --blkio-weight-device; Compose có nhóm blkio_config. Cgroup v1 dùng controller blkio với các file blkio.throttle.* và weight; cgroup v2 dùng controller io với io.max, io.weight, io.stat và các chỉ số áp lực khi hỗ trợ. Trước khi đặt giới hạn, phải xác định đúng thiết bị backing, xác nhận controller thực sự được bật và kiểm tra kết quả bằng cgroup statistics cùng số liệu thiết bị. Weight không phải hard cap, còn BPS/IOPS limit không áp dụng đồng nhất cho mọi filesystem hoặc storage backend.
