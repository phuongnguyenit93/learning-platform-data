# Kiểm tra dung lượng đĩa, inode và tài nguyên dùng chung

Trước khi đưa một dịch vụ vào production, nhóm cần xác minh rằng hạ tầng có đủ dung lượng lưu trữ và tài nguyên để duy trì hoạt động trong điều kiện bình thường, giờ cao điểm và khi xảy ra sự cố. Việc kiểm tra không dừng ở câu hỏi “ổ đĩa còn bao nhiêu GB”. Một filesystem có thể hết inode dù vẫn còn nhiều dung lượng byte; một volume có thể còn trống nhưng bị giới hạn IOPS hoặc throughput; một node có thể còn CPU và bộ nhớ nhưng nhiều workload dùng chung storage khiến độ trễ I/O tăng cao.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, kiểm tra dung lượng đĩa, inode và tài nguyên dùng chung giúp nhóm phát hiện sớm nguy cơ đầy filesystem, cạn metadata, nghẽn I/O, vượt quota hoặc tranh chấp tài nguyên. Kết quả cần được ghi thành bằng chứng cho Operational Readiness Review (ORR), gắn với ngưỡng cảnh báo, kế hoạch tăng dung lượng, người chịu trách nhiệm và runbook xử lý.

## Những loại tài nguyên cần kiểm tra

Một dịch vụ thường sử dụng nhiều lớp tài nguyên cùng lúc. Cần xác định lớp nào có giới hạn riêng và lớp nào được chia sẻ với workload khác.

| Tài nguyên | Cần kiểm tra | Rủi ro khi cạn hoặc quá tải |
|---|---|---|
| Dung lượng filesystem (bytes/blocks) | Tổng dung lượng, đã dùng, còn trống, phần trăm sử dụng và tốc độ tăng | Không ghi được dữ liệu, log, file tạm hoặc dữ liệu giao dịch |
| Inode | Tổng inode, inode đã dùng, inode còn trống và tốc độ tạo file | Không tạo được file mới dù filesystem còn dung lượng byte |
| Dung lượng volume và quota | Kích thước volume, giới hạn quota theo người dùng/nhóm/thư mục/project | Workload vượt quota dù filesystem hoặc storage pool còn chỗ |
| IOPS và throughput lưu trữ | Số thao tác đọc/ghi mỗi giây, MB/s, latency và queue depth | Request chậm, timeout, backlog tăng hoặc batch kéo dài |
| Tài nguyên node/container | Ephemeral storage, image layers, writable layer, log container và volume mount | Pod bị eviction, node vào trạng thái DiskPressure hoặc workload không ghi được |
| Storage dùng chung | Năng lực backend, giới hạn tenant, metadata operations, network và mức tranh chấp | Một workload ảnh hưởng các dịch vụ khác cùng dùng backend |
| Tài nguyên dùng chung khác | CPU, memory, network bandwidth, file descriptors, connection pool và quota nền tảng | Tranh chấp tài nguyên, từ chối kết nối hoặc suy giảm diện rộng |

Không phải mọi loại tài nguyên đều được đo bằng cùng một công cụ. `df` có thể cho biết dung lượng và inode của filesystem, nhưng không cho biết volume còn bao nhiêu IOPS. Bảng điều khiển của nhà cung cấp storage có thể cho biết giới hạn và độ trễ volume, trong khi metrics của hệ điều hành cho thấy hàng đợi thiết bị và tiến trình đang tạo I/O. Cần kết hợp các góc nhìn đó.

## Phân biệt dung lượng đĩa và inode

### Dung lượng byte/block

Filesystem lưu nội dung file trong các block. Khi file lớn được ghi, dung lượng block đã cấp phát tăng lên. Nếu không còn block khả dụng, thao tác ghi có thể thất bại với lỗi như `No space left on device`, ứng dụng không thể tạo file mới hoặc cập nhật dữ liệu.

Các nguồn tiêu thụ thường gặp:

- Log ứng dụng, log hệ điều hành và log audit.
- File upload, tài liệu, ảnh, video hoặc dữ liệu người dùng.
- Database data files, transaction log, WAL, journal và temporary files.
- File cache, artifact, bản tải xuống và package.
- Snapshot, backup cục bộ và bản sao tạm trong quá trình triển khai.
- Container image, writable layer và ephemeral storage.

Dung lượng “đã dùng” cần được xem trong đúng filesystem và mount point. Một thư mục có thể nằm trên filesystem riêng; mount bên dưới một thư mục khác có thể che khuất dữ liệu cũ; container có thể nhìn thấy filesystem hoặc volume khác với host. Vì vậy, luôn xác định mount point và ranh giới filesystem trước khi kết luận.

### Inode

Inode là cấu trúc metadata mà filesystem dùng để quản lý file và thư mục. Mỗi đối tượng filesystem thường cần inode, vì vậy một số lượng lớn file nhỏ có thể làm cạn inode trước khi dung lượng byte được sử dụng hết.

Ví dụ, một thư mục cache chứa hàng triệu file vài trăm byte có thể tiêu thụ rất ít GB nhưng dùng gần hết inode. Khi inode cạn, ứng dụng không thể tạo file hoặc thư mục mới dù `df -h` vẫn cho thấy còn nhiều dung lượng.

Những nguồn tạo nhiều inode thường gặp:

- Cache tạo file nhỏ theo từng request hoặc từng người dùng.
- Session files, temporary files và file lock.
- Queue hoặc spool lưu mỗi message thành một file.
- Thư mục build, package cache và artifact có nhiều file nhỏ.
- Log dạng file riêng theo request, tenant hoặc ngày.
- Thư mục upload không có chính sách giới hạn số lượng file.

Do đó, cần theo dõi cả phần trăm block đã dùng và phần trăm inode đã dùng. Không thể suy ra inode còn nhiều chỉ từ số GB trống.

## Xác định đúng filesystem, mount point và volume

Trước khi đo, hãy lập danh sách nơi dịch vụ đọc và ghi dữ liệu:

- Root filesystem và các mount point như `/var`, `/var/log`, `/tmp`, `/opt` hoặc thư mục dữ liệu ứng dụng.
- Data directory, transaction log và thư mục backup của database.
- Volume được mount từ block storage, network file system hoặc persistent volume.
- Thư mục ghi log và writable layer của container.
- Ephemeral storage của node, pod và thư mục image/container runtime.
- Thư mục tạm được tạo trong quá trình build, deploy, restore hoặc batch.

Sơ đồ mount giúp tránh bỏ sót một volume riêng hoặc nhầm dung lượng host với dung lượng bên trong container. Với storage mạng, cần xác định filesystem mount, quota theo tenant và giới hạn backend do nhà cung cấp áp dụng.

Trên Linux, các lệnh sau cung cấp góc nhìn ban đầu:

~~~bash
# Xem filesystem, loại filesystem, dung lượng và mount point
df -hT

# Xem mức sử dụng inode theo filesystem
df -i

# Xem thiết bị, filesystem và quan hệ mount
lsblk -f
findmnt

# Xem mount của một đường dẫn cụ thể
findmnt /var/lib/my-service
~~~

`df -hT` hiển thị dung lượng theo đơn vị dễ đọc và loại filesystem; `df -i` hiển thị số inode. `lsblk -f` giúp nhận diện thiết bị block và filesystem, còn `findmnt` cho biết đường dẫn đang nằm trên mount nào. Đây là dữ liệu ở cấp filesystem; quota, giới hạn volume và năng lực storage backend cần được kiểm tra riêng.

Kết quả cần được lưu cùng thời điểm, host/node, môi trường, mount point và phiên bản workload. Một ảnh chụp `df` không đủ để dự báo xu hướng nếu không có dữ liệu lịch sử.

## Kiểm tra nguồn tiêu thụ dung lượng và inode

Khi thấy filesystem tăng nhanh, bước tiếp theo là xác định thư mục hoặc workload tạo ra mức tăng đó. Không nên chạy một lệnh quét đệ quy nặng trên filesystem production lớn trong giờ cao điểm nếu chưa đánh giá tác động.

### Tìm thư mục chiếm nhiều dung lượng

Với GNU `du`, có thể xem mức dùng theo thư mục trên cùng một filesystem:

~~~bash
# Tổng dung lượng từng thư mục cấp một dưới /var
sudo du -xhd1 /var

# Xem các thư mục lớn nhất trong một cây thư mục đã xác định
sudo du -xhd1 /var/lib/my-service | sort -h
~~~

Tùy phiên bản hệ điều hành, cú pháp `du` có thể khác. Tùy chọn `-x` tránh đi xuyên sang filesystem khác; điều này giúp không cộng nhầm dữ liệu của volume được mount bên dưới. Trên thư mục lớn, nên giới hạn phạm vi, chọn thời điểm phù hợp và cân nhắc công cụ telemetry hoặc index đã có.

### Tìm cây thư mục có nhiều file

Để kiểm tra inode, có thể đếm file trong một phạm vi đã biết:

~~~bash
# Đếm số file trên cùng filesystem trong thư mục ứng dụng
sudo find /var/lib/my-service -xdev -type f | wc -l

# Xem một số thư mục con có khả năng chứa cache hoặc file tạm
sudo find /var/lib/my-service -xdev -maxdepth 2 -type d
~~~

Việc quét toàn bộ cây thư mục có thể tạo I/O và CPU đáng kể. Với hàng triệu hoặc hàng tỷ file, nên dùng metrics có sẵn, công cụ kiểm kê chuyên dụng hoặc chạy theo phạm vi nhỏ và có kiểm soát. Không nên xóa file chỉ vì chúng nhiều hoặc cũ; cần xác định owner, chính sách retention và cách ứng dụng sử dụng chúng.

### Kiểm tra file đã xóa nhưng vẫn chiếm dung lượng

Một trường hợp thường gây nhầm lẫn là file đã bị xóa khỏi thư mục nhưng tiến trình vẫn giữ file descriptor đang mở. Khi đó `du` không còn nhìn thấy tên file, nhưng block vẫn chưa được giải phóng và `df` tiếp tục báo dung lượng đã dùng.

~~~bash
# Liệt kê file đã bị xóa nhưng vẫn đang được tiến trình mở
sudo lsof +L1
~~~

Nếu phát hiện file lớn ở trạng thái deleted nhưng còn mở, cần xác định tiến trình và owner. Việc restart hoặc yêu cầu tiến trình đóng file có thể giải phóng dung lượng, nhưng phải theo runbook và đánh giá ảnh hưởng; không tự ý kill process production.

### Đối chiếu df và du

`df` đo mức sử dụng ở cấp filesystem, còn `du` cộng dung lượng các file mà nó có thể truy cập. Hai kết quả có thể khác nhau do file đã xóa nhưng còn mở, block dự trữ cho root, metadata filesystem, snapshot, mount point, sparse file hoặc quyền truy cập. Chênh lệch lớn cần được giải thích trước khi kết luận có rò rỉ dung lượng.

## Kiểm tra IOPS, throughput và độ trễ I/O

Dung lượng còn trống không chứng minh storage có thể phục vụ workload. Một volume có thể còn 70% dung lượng nhưng đã chạm giới hạn IOPS, throughput hoặc năng lực của storage backend. Hệ quả thường thấy là thời gian đọc/ghi tăng, request chờ lâu, database checkpoint kéo dài hoặc queue backlog tích tụ.

Các chỉ số nên xem cùng nhau:

- **IOPS:** số thao tác đọc/ghi mỗi giây.
- **Throughput:** lượng dữ liệu đọc/ghi mỗi giây, thường tính MB/s.
- **Latency:** thời gian hoàn thành thao tác I/O; cần xem phân vị nếu hệ thống hỗ trợ.
- **Queue depth:** số yêu cầu I/O đang chờ hoặc đang được xử lý.
- **Read/write mix:** tỷ lệ và kích thước thao tác đọc so với ghi.
- **Burst credits hoặc giới hạn chia sẻ:** một số loại volume hoặc nền tảng có cơ chế burst, quota hoặc giới hạn tổng theo instance/backend.

Trên Linux, `iostat` có thể giúp quan sát hoạt động thiết bị:

~~~bash
# Cài sysstat trước nếu hệ điều hành chưa có công cụ này
iostat -xz 1

# Quan sát áp lực I/O tổng thể và hàng đợi hệ thống
vmstat 1
~~~

Tên cột và cách diễn giải phụ thuộc phiên bản kernel, thiết bị và công cụ. Ví dụ, `%util` của thiết bị không phải lúc nào cũng thể hiện đầy đủ mức bão hòa trên thiết bị lưu trữ song song hoặc backend cloud. Cần đối chiếu với latency, queue depth và metrics từ nhà cung cấp.

Nếu nhiều dịch vụ cùng dùng một volume hoặc storage pool, cần phân tích theo workload hoặc tenant nếu nền tảng cung cấp metrics đó. Tổng IOPS toàn thiết bị có thể che giấu một workload tạo phần lớn tải và ảnh hưởng các dịch vụ còn lại. Khi cần, áp dụng quota, QoS, tách workload, giới hạn batch hoặc chuyển dữ liệu ít quan trọng sang storage phù hợp hơn.

## Tài nguyên dùng chung và nguy cơ tranh chấp

Tài nguyên dùng chung là những giới hạn mà nhiều tiến trình, container, pod, VM hoặc dịch vụ cùng tiêu thụ. Một dịch vụ có thể hoạt động tốt khi chạy độc lập nhưng suy giảm khi workload khác tăng tải. ORR cần xác định các ranh giới chia sẻ và bằng chứng cho thấy dịch vụ vẫn đáp ứng mục tiêu trong điều kiện cạnh tranh dự kiến.

### Shared storage và network file system

Với NFS hoặc dịch vụ file storage dùng chung, cần kiểm tra:

- Quota theo filesystem, thư mục, user, group hoặc tenant.
- Tổng dung lượng và inode ở cả phía client lẫn backend khi được cung cấp.
- Throughput, IOPS hoặc metadata operation rate theo giới hạn dịch vụ.
- Latency mount, lỗi kết nối, retry và hành vi khi backend tạm thời không sẵn sàng.
- Mức sử dụng của các workload khác cùng backend và khả năng gây noisy neighbor.
- Chính sách snapshot, backup, retention và thời gian khôi phục.

Một filesystem mạng có thể còn dung lượng nhưng thao tác tạo, liệt kê hoặc xóa file nhỏ bị chậm do giới hạn metadata operations. Với workload chứa nhiều file nhỏ, cần kiểm thử thao tác metadata cùng với đọc/ghi dữ liệu tuần tự.

### Block storage và giới hạn theo volume/instance

Với block storage, dung lượng, IOPS và throughput có thể phụ thuộc vào loại volume, kích thước volume, cấu hình provisioned performance, instance hoặc giới hạn tổng của tài khoản. Kiểm tra riêng:

- Dung lượng provisioned và dung lượng filesystem thực tế.
- IOPS/throughput tối đa và hiệu năng hiện tại.
- Burst credits, quota và giới hạn theo instance hoặc host.
- Snapshot, resize, attach/detach và thời gian hoàn tất thao tác.
- Khả năng tăng dung lượng trực tuyến, điều kiện mở rộng partition/filesystem và quy trình rollback.

Việc tăng kích thước volume ở lớp cloud không phải lúc nào cũng tự động làm filesystem bên trong tăng theo. Cần kiểm tra quy trình mở rộng thiết bị, partition và filesystem theo loại hệ thống, đồng thời có backup và runbook phù hợp.

### Tài nguyên ở node và container

Trong môi trường container, cần phân biệt:

- **Persistent volume:** dữ liệu cần tồn tại qua vòng đời pod, chẳng hạn dữ liệu ứng dụng hoặc database.
- **Ephemeral storage:** dữ liệu tạm trên node, như writable layer, log container, image cache và thư mục tạm.
- **Node filesystem:** filesystem của hệ điều hành và container runtime; nhiều pod có thể cùng tiêu thụ.
- **Volume mount:** filesystem hoặc volume được gắn vào container, có quota và giới hạn riêng.

Với Kubernetes, node có thể vào trạng thái `DiskPressure` khi dung lượng hoặc inode trên các filesystem liên quan xuống dưới ngưỡng eviction. Pod có thể bị eviction nếu vượt giới hạn ephemeral storage hoặc node cần giải phóng tài nguyên. Các tín hiệu như `nodefs.available`, `nodefs.inodesFree`, `imagefs.available` và `imagefs.inodesFree` thường được dùng trong cơ chế quản lý dung lượng; tên và cách tách filesystem có thể thay đổi theo phiên bản Kubernetes và container runtime.

Các lệnh kiểm tra cơ bản:

~~~bash
# Xem node và trạng thái điều kiện
kubectl get nodes
kubectl describe node <node-name>

# Xem pod đang chạy trên node và các pod có trạng thái bất thường
kubectl get pods -A -o wide

# Xem persistent volume và claim
kubectl get pv
kubectl get pvc -A

# Xem cấu hình request/limit ephemeral storage của workload
kubectl describe pod <pod-name> -n <namespace>
~~~

Nếu có quyền và container có công cụ phù hợp, có thể kiểm tra filesystem từ bên trong pod:

~~~bash
kubectl exec -n <namespace> <pod-name> -- df -h
kubectl exec -n <namespace> <pod-name> -- df -i
~~~

`kubectl describe node` giúp xem condition, allocatable và sự kiện liên quan; `describe pod` cho biết request/limit cùng trạng thái eviction nếu có. `df` bên trong container chỉ phản ánh các filesystem nhìn thấy từ mount namespace của container, không thay thế kiểm tra node và storage backend.

Ví dụ khai báo giới hạn ephemeral storage trong một container:

~~~yaml
resources:
  requests:
    ephemeral-storage: "2Gi"
  limits:
    ephemeral-storage: "5Gi"
~~~

Request giúp scheduler tính đến nhu cầu lưu trữ tạm khi đặt pod; limit giúp giới hạn mức tiêu thụ của container theo cơ chế nền tảng. Cần xác định request/limit phù hợp với log, cache và file tạm thực tế. Nếu ứng dụng ghi dữ liệu quan trọng vào writable layer thay vì persistent volume, dữ liệu có thể mất khi pod bị thay thế.

### Các tài nguyên dùng chung khác

Kiểm tra dung lượng đĩa thường làm lộ ra các điểm tranh chấp rộng hơn:

- CPU và memory của node hoặc VM, đặc biệt khi batch, backup và workload trực tuyến chạy cùng lúc.
- Network bandwidth và packet rate giữa node với storage backend.
- File descriptors, process/thread limits và connection pools.
- Quota API, số kết nối database, số worker và giới hạn dịch vụ của nhà cung cấp.
- Tài nguyên theo namespace, project, tenant hoặc tài khoản cloud.

Khi một workload tăng đột biến, nó có thể chiếm connection pool hoặc băng thông dùng chung khiến dịch vụ khác timeout dù filesystem còn trống. Service profile và capacity plan cần mô tả các giới hạn này theo từng tầng, thay vì chỉ cộng tổng tài nguyên được cấp.

## Xây dựng ngưỡng cảnh báo và dự báo thời điểm cạn tài nguyên

Ngưỡng cảnh báo cần dựa trên tốc độ tăng, thời gian phản ứng và thời gian mở rộng tài nguyên. Một ngưỡng cố định như “cảnh báo khi đĩa đạt 90%” có thể quá muộn với filesystem tăng 20 GB mỗi giờ, hoặc quá nhạy với một volume lớn có dữ liệu ổn định.

Nên theo dõi ít nhất:

- Dung lượng còn trống theo bytes và phần trăm.
- Inode còn trống theo số lượng và phần trăm.
- Tốc độ tăng dung lượng và inode theo giờ/ngày.
- Dự báo thời gian đến ngưỡng cảnh báo hoặc ngưỡng đầy.
- IOPS, throughput, latency và queue depth.
- Quota còn lại và trạng thái snapshot/backup.
- DiskPressure, eviction, volume errors và các sự kiện storage.

### Ước lượng thời gian còn lại

Nếu mức sử dụng tăng tương đối đều, có thể ước lượng:

~~~text
Thời gian đến khi đầy =
  dung lượng còn trống / tốc độ tăng dung lượng
~~~

Ví dụ, một filesystem còn 200 GB và tăng trung bình 20 GB/ngày sẽ có khoảng 10 ngày trước khi đầy nếu tốc độ tăng không đổi. Nếu quy trình cấp thêm storage mất 3 ngày làm việc, nhóm không nên chờ đến ngày thứ 9 mới bắt đầu xử lý. Cần tính thêm headroom cho giờ cao điểm, batch, snapshot và mức biến động.

Phép tính tương tự áp dụng cho inode:

~~~text
Thời gian đến khi hết inode =
  inode còn trống / tốc độ tạo inode
~~~

Hai dự báo cần được tính độc lập. Một filesystem có thể chạm ngưỡng inode trước ngưỡng dung lượng byte hoặc ngược lại.

### Chọn ngưỡng phù hợp

Các mức 70%, 80% hoặc 90% có thể dùng làm điểm khởi đầu để thảo luận, nhưng không phải tiêu chuẩn chung. Ngưỡng cần phụ thuộc vào:

- Tốc độ tăng bình thường và tốc độ tăng trong kỳ cao điểm.
- Mức biến động và khả năng xuất hiện burst.
- Thời gian cần để điều tra, dọn dẹp an toàn, tăng volume hoặc chuyển workload.
- Mức độ quan trọng của dịch vụ và hậu quả khi ghi thất bại.
- Dung lượng dự phòng bắt buộc cho database, filesystem metadata, backup và hoạt động khôi phục.
- Khả năng tự động mở rộng và giới hạn quota của nền tảng.

Một thiết kế cảnh báo có thể gồm Warning khi thời gian dự báo đến ngưỡng còn 14 ngày, Critical khi còn 3 ngày hoặc khi inode/dung lượng vượt ngưỡng vận hành đã phê duyệt. Những con số này chỉ là ví dụ; cần hiệu chỉnh theo tốc độ tăng và thời gian xử lý thực tế. Cảnh báo nên gửi đến owner có khả năng hành động và có runbook đi kèm.

## Quy trình kiểm tra trước khi đưa vào production

Một lượt kiểm tra có thể thực hiện theo trình tự sau:

### 1. Lập bản đồ nơi dịch vụ đọc và ghi

Liệt kê mount point, volume, PVC, thư mục log, data directory, cache, thư mục tạm, image storage và nơi lưu backup. Ghi rõ loại storage, owner, môi trường và dữ liệu có cần tồn tại qua vòng đời instance/pod hay không.

### 2. Đo dung lượng và inode hiện tại

Thu thập `df -hT`, `df -i`, dung lượng volume và quota. Ghi lại thời điểm, mount point, node, pod hoặc workload. Xác định filesystem riêng cho dữ liệu quan trọng và các giới hạn ở lớp backend.

### 3. Xác định nguồn tiêu thụ và xu hướng

Phân tích thư mục lớn, cây thư mục nhiều file, file log, cache, temporary files, database logs và file đã xóa nhưng còn mở. So sánh dữ liệu theo thời gian để phân biệt tăng trưởng bình thường với bất thường.

### 4. Kiểm tra hiệu năng và tranh chấp

Quan sát IOPS, throughput, latency, queue depth và metrics backend. Kiểm thử khi workload trực tuyến chạy cùng batch, backup, restore hoặc tác vụ bảo trì. Xác định quota, noisy neighbor và giới hạn theo node/instance.

### 5. Dự báo và kiểm thử tình huống biên

Ước lượng dung lượng và inode trong thời gian dự báo phù hợp với vòng đời dịch vụ. Kiểm tra hành vi khi gần đầy, khi quota bị chạm, storage chậm hoặc mount bị mất trong môi trường an toàn. Xác nhận ứng dụng trả lỗi có kiểm soát, không làm hỏng dữ liệu và có thể phục hồi.

### 6. Xác nhận biện pháp vận hành

Kiểm tra cảnh báo, tuyến gửi, runbook, quyền truy cập, quy trình tăng volume, retention, backup và restore. Bảo đảm đội trực biết cách xác định workload gây tăng, cách giảm tải và khi nào cần chuyển cấp.

### 7. Ghi nhận kết quả và owner

Lưu bằng chứng đo, giả định dự báo, giới hạn chưa xác minh, phát hiện, mức độ, hành động, người phụ trách và thời hạn. Các phát hiện có nguy cơ làm dịch vụ không thể ghi dữ liệu hoặc không thể phục hồi cần được đánh giá theo tiêu chí Go/Conditional Go/No-Go.

## Runbook khi dung lượng hoặc inode tăng bất thường

Khi cảnh báo kích hoạt, người trực cần xử lý có kiểm soát để tránh làm gián đoạn dịch vụ hoặc xóa dữ liệu cần thiết.

### Bước 1: Xác nhận phạm vi và tác động

- Xác định host, node, pod, filesystem, mount point hoặc volume bị ảnh hưởng.
- Kiểm tra dung lượng byte và inode bằng công cụ phù hợp.
- Xem log ứng dụng, sự kiện kernel, cảnh báo storage và trạng thái pod/node.
- Xác định thao tác nào đang lỗi: ghi log, upload, tạo file tạm, ghi database hay xử lý queue.
- Đánh giá dịch vụ nào khác cùng dùng filesystem hoặc backend.

### Bước 2: Tìm nguồn tiêu thụ

- So sánh mức sử dụng theo thư mục trong phạm vi an toàn.
- Kiểm tra log rotation, cache, temporary files, batch output và backup cục bộ.
- Kiểm tra file deleted nhưng còn mở nếu `df` và `du` chênh lệch lớn.
- Với Kubernetes, xem pod nào dùng nhiều ephemeral storage và node có DiskPressure hay không.
- Với storage dùng chung, kiểm tra quota, tenant và metrics backend.

### Bước 3: Giảm tốc độ tăng và khôi phục headroom

Ưu tiên biện pháp đã được phê duyệt trong runbook, ví dụ tạm hoãn batch không thiết yếu, giới hạn tốc độ ghi, giảm log verbosity theo chính sách, mở rộng volume hoặc chuyển dữ liệu theo quy trình. Nếu cần dọn dẹp, chỉ xử lý file đã được xác nhận là có thể loại bỏ và tuân thủ retention. Không xóa trực tiếp file database, WAL, journal, queue hoặc log audit để giải phóng chỗ.

### Bước 4: Khôi phục và xác minh

Sau khi xử lý, xác minh block và inode đã có headroom, ứng dụng ghi được, database hoạt động bình thường, queue backlog giảm và cảnh báo đã trở về trạng thái ổn định. Nếu đã restart process hoặc pod, xác nhận dữ liệu và giao dịch không bị mất hoặc xử lý trùng.

### Bước 5: Ghi nhận nguyên nhân và phòng ngừa

Lưu mốc thời gian, mức sử dụng trước/sau, workload gây tăng, hành động đã thực hiện và tác động người dùng. Tạo follow-up để điều chỉnh retention, quota, capacity, autoscaling, cảnh báo hoặc kiến trúc nếu nguyên nhân có thể tái diễn.

## Ví dụ: dịch vụ xử lý tệp trên Kubernetes

Giả sử một dịch vụ nhận tệp người dùng, ghi metadata vào database và xử lý tệp bằng worker. Pod API ghi tệp tạm vào ephemeral storage trước khi chuyển sang persistent volume; worker tạo nhiều file nhỏ để theo dõi từng tác vụ. Các pod khác trên cùng node cũng ghi log vào node filesystem.

Trong kiểm tra trước production, nhóm ghi nhận:

| Thành phần | Quan sát minh họa | Rủi ro cần xem xét |
|---|---|---|
| Ephemeral storage của API pod | 2 GiB request, 5 GiB limit | Upload lớn đồng thời có thể làm vượt limit |
| Node filesystem | Cùng chứa image cache, container logs và writable layers | Nhiều pod có thể gây DiskPressure |
| Worker temp directory | Tạo nhiều file nhỏ theo từng tác vụ | Inode có thể cạn trước dung lượng byte |
| Persistent volume | Còn dung lượng nhưng IOPS tăng cao trong batch | Worker có thể làm chậm thao tác ghi của API |
| Shared storage backend | Nhiều dịch vụ cùng sử dụng quota và throughput | Một tenant có thể gây noisy neighbor |

Nhóm chạy thử với số lượng upload đồng thời dự kiến, kiểm tra dung lượng và inode trong suốt quá trình, đồng thời chạy batch worker ở tải cao điểm. Họ xác nhận cảnh báo node filesystem, ephemeral storage và inode được gửi đến đúng kênh; kiểm tra hành vi khi worker tạm dừng và queue backlog tăng.

Kết quả cho thấy worker tạo file tạm nhưng chỉ xóa khi tác vụ hoàn tất. Khi có lỗi kéo dài, file tồn đọng làm inode tăng nhanh. Nhóm cập nhật worker để áp dụng retention cho file tạm đã hoàn tất, giới hạn số tác vụ đồng thời và bổ sung cảnh báo theo tốc độ tăng inode. Runbook mô tả cách xác định file thuộc tác vụ nào và quy trình dọn dẹp an toàn. ORR lưu kết quả kiểm thử, cấu hình request/limit, dashboard và owner của từng biện pháp.

Ví dụ này cho thấy kiểm tra dung lượng byte đơn thuần sẽ bỏ sót nguy cơ inode và tranh chấp storage. Cần đánh giá toàn bộ đường đi dữ liệu từ lúc nhận request đến khi hoàn tất xử lý.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên yêu cầu các bằng chứng có thể xác minh:

- Danh sách filesystem, mount point, volume, PVC, quota và owner của dữ liệu.
- Kết quả đo dung lượng byte, inode và xu hướng tăng trong khoảng thời gian phù hợp.
- Phân tích nguồn tiêu thụ lớn và cây thư mục có nhiều file.
- Giới hạn IOPS, throughput, latency và quota của storage backend.
- Metrics node/container cho ephemeral storage, image cache, writable layer và trạng thái DiskPressure nếu sử dụng Kubernetes.
- Kết quả kiểm thử khi workload cao điểm chạy cùng batch, backup hoặc workload dùng chung.
- Cảnh báo đã được thử nghiệm, tuyến gửi và runbook xử lý.
- Chính sách retention, log rotation, backup, restore và quy trình mở rộng volume.
- Rủi ro còn lại, người sở hữu, thời hạn và người có thẩm quyền chấp nhận nếu cần.

Một dịch vụ chưa chứng minh được headroom trong chu kỳ tăng trưởng dự kiến, không có cách phát hiện inode cạn hoặc không có quy trình xử lý khi storage đầy có thể chưa sẵn sàng vận hành. Nếu rủi ro ảnh hưởng đến khả năng ghi dữ liệu quan trọng hoặc phục hồi, cần xác định rõ điều kiện chặn triển khai.

## Những sai lầm thường gặp

- **Chỉ kiểm tra `df -h`:** bỏ qua inode, quota, volume riêng và ephemeral storage.
- **Nhầm dung lượng filesystem với hiệu năng volume:** còn GB trống không có nghĩa còn IOPS hoặc throughput.
- **Chỉ xem host:** container có mount namespace, writable layer và giới hạn riêng.
- **Bỏ qua file nhỏ:** cache hoặc queue tạo hàng triệu file có thể làm cạn inode.
- **Không phân biệt `df` và `du`:** file đã xóa nhưng còn mở hoặc metadata có thể làm số liệu chênh lệch.
- **Dùng ngưỡng phần trăm cố định:** không tính tốc độ tăng và thời gian cần để mở rộng tài nguyên.
- **Không kiểm thử tranh chấp:** batch hoặc workload khác có thể làm storage latency tăng dù tải riêng của dịch vụ bình thường.
- **Dọn dẹp không có owner:** xóa nhầm dữ liệu, log audit, WAL hoặc file đang được tiến trình sử dụng.
- **Không xác minh sau khi khắc phục:** dung lượng đã tăng nhưng ứng dụng, queue hoặc database vẫn ở trạng thái lỗi.

## Duy trì kiểm soát sau khi triển khai

Service owner cần duy trì danh mục storage và tài nguyên dùng chung cùng với owner của dữ liệu. SRE/operations theo dõi xu hướng, cảnh báo, quota và hiệu năng; nhóm phát triển kiểm soát cách ứng dụng tạo log, cache và file tạm; platform team quản lý node, volume và backend; nhóm database xác nhận nhu cầu data, WAL, backup và restore.

Rà soát lại sau khi tăng lưu lượng, thêm tenant, thay đổi retention, chuyển storage backend, thay loại volume, tăng số worker hoặc thay đổi lịch batch. Sau mỗi đợt cao điểm, so sánh mức tăng thực tế với dự báo và điều chỉnh headroom. Sau incident liên quan đến storage, cập nhật runbook, cảnh báo và giả định capacity.

Kiểm tra dung lượng đĩa, inode và tài nguyên dùng chung là một phần của việc chứng minh dịch vụ có thể vận hành ổn định trong production. Khi nhóm biết dữ liệu được ghi ở đâu, giới hạn nằm ở lớp nào, tốc độ tiêu thụ ra sao và ai sẽ hành động khi có nguy cơ cạn tài nguyên, ORR có cơ sở rõ ràng để đánh giá mức sẵn sàng và bàn giao trách nhiệm.
