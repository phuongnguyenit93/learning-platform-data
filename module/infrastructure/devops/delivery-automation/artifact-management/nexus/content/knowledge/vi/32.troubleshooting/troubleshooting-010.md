# Xử lý đầy đĩa, quyền thư mục và blob store không sẵn sàng

Sonatype Nexus Repository lưu metadata và các binary artifact trong những vùng lưu trữ khác nhau. Với module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`, người vận hành cần xác định đúng filesystem, tài khoản hệ điều hành và backend đang phục vụ blob store trước khi khôi phục dịch vụ. Lỗi đầy đĩa, thiếu quyền hoặc storage không truy cập được có thể khiến publish thất bại, repository chuyển sang chỉ đọc hoặc Nexus không khởi tạo được blob store.

Các thông báo như `No space left on device`, `Permission denied`, `Read-only file system`, `Input/output error`, `AccessDenied` và trạng thái blob store `Failed` có thể xuất hiện trong các tình huống khác nhau. Hãy ghép thông báo trong log với đường dẫn blob store, trạng thái mount, quyền của tiến trình Nexus và loại storage thực tế trước khi thực hiện thay đổi.

## 1. Hiểu các vùng lưu trữ của Nexus

Nexus Repository dùng **blob store** để lưu nội dung binary của component và asset. Blob store cũng chứa metadata, hash và index do repository tạo ra. Nexus đổi tên và làm mờ tên file blob để tránh xung đột tên và giới hạn của filesystem. Không chỉnh sửa, di chuyển hoặc xóa các file bên trong blob store bằng công cụ hệ điều hành.

Một repository có thể dùng một blob store hoặc một blob store group. Nhiều repository có thể cùng dùng một blob store. Blob store group phân phối thao tác tới các blob store thành viên theo fill policy; nếu một thành viên không truy cập được, group có thể bị đánh dấu unhealthy.

| Vùng dữ liệu | Vai trò | Dấu hiệu cần theo dõi |
|---|---|---|
| Application directory | Chứa binary và thư viện của bản cài Nexus. | Dung lượng cài đặt và các thư mục phiên bản còn lại sau nâng cấp. |
| Data/work directory | Chứa cấu hình, dữ liệu làm việc và thành phần dữ liệu nhúng tùy kiến trúc. | Dung lượng, quyền truy cập, độ trễ và tình trạng filesystem. |
| File-based blob store | Chứa binary artifact trên filesystem hoặc network filesystem được hỗ trợ. | Free space, inode, mount, quyền đọc/ghi và lỗi I/O. |
| Cloud object blob store | Chứa blob dưới dạng object trong dịch vụ lưu trữ được hỗ trợ như S3, Azure Blob hoặc Google Cloud Storage. | IAM/credential, bucket/container, region, endpoint, network và quyền mã hóa. |
| Database | Lưu metadata và trạng thái repository; có thể nhúng hoặc dùng PostgreSQL bên ngoài tùy phiên bản và kiến trúc. | Dung lượng riêng của database host/volume, khả năng ghi, kết nối và log database. |

Sonatype khuyến nghị tách blob store khỏi data directory trong triển khai self-hosted để dung lượng artifact không làm cạn vùng lưu trữ phục vụ chính instance. Đường dẫn blob store file-based phải được tài khoản hệ điều hành chạy Nexus truy cập đầy đủ. Đường dẫn của mỗi file blob store cần duy nhất và không được đặt lồng bên trong một blob store khác.

**Ngưỡng dung lượng tối thiểu:** tài liệu System Requirements của Sonatype yêu cầu luôn duy trì ít nhất 4 GB dung lượng đĩa khả dụng. Khi dung lượng khả dụng giảm dưới 4 GB, database của Nexus chuyển sang read-only mode. Đây là ngưỡng tối thiểu để tránh tình trạng nguy hiểm, không phải mức dung lượng nên dùng làm kế hoạch capacity. Hãy theo dõi filesystem chứa data directory/database của Nexus; nếu dùng PostgreSQL bên ngoài, theo dõi thêm dung lượng của database host và volume riêng.

## 2. Nhận diện triệu chứng và phạm vi lỗi

| Triệu chứng hoặc thông báo | Khả năng cần kiểm tra đầu tiên |
|---|---|
| `No space left on device` | Filesystem hết block, hết inode hoặc quota của user/project đã đạt giới hạn. |
| Database chuyển sang read-only hoặc thao tác ghi metadata thất bại | Dung lượng khả dụng trên vùng dữ liệu liên quan xuống dưới ngưỡng; nếu dùng PostgreSQL bên ngoài, kiểm tra cả volume và WAL của database. |
| `Permission denied` khi mở hoặc tạo blob | Owner/group, quyền traverse trên thư mục cha, ACL, SELinux/AppArmor hoặc ánh xạ UID/GID của NFS. |
| `Read-only file system` | Filesystem được mount với tùy chọn `ro`, bị remount read-only sau lỗi I/O hoặc storage phía dưới đang có sự cố. |
| `Input/output error`, timeout hoặc `Stale file handle` | Disk, controller, network filesystem, NFS mount hoặc storage backend không phản hồi ổn định. |
| Blob store có trạng thái `Failed` khi khởi động | Cấu hình sai, path không tồn tại/không truy cập được, credential cloud sai hoặc backend không thể khởi tạo. |
| Blob store hiển thị `Started` nhưng request hiện tại thất bại | Storage có thể đã mất kết nối sau lúc khởi động; trạng thái và metric trên UI không cập nhật tức thời theo mọi sự cố runtime. |
| Dung lượng chưa giảm sau khi xóa component | Component mới chỉ được soft-delete; cần compact blob store hoặc xử lý lifecycle tương ứng với backend. |

Trước khi sửa, ghi lại thời điểm bắt đầu lỗi, repository và blob store liên quan, node gặp lỗi, request ID nếu có, log Nexus và trạng thái storage. Trong môi trường HA, so sánh log của các node và kiểm tra xem tất cả node hay chỉ một node bị ảnh hưởng.

## 3. Chẩn đoán dung lượng filesystem và inode

Trên máy Linux chạy Nexus, bắt đầu bằng việc kiểm tra dung lượng ở đúng các đường dẫn cấu hình. Ví dụ dưới đây dùng `/nexus-data` làm data directory và `/srv/nexus-blobs` làm file blob store; thay bằng đường dẫn thật của môi trường:

```bash
# Kiểm tra loại filesystem, dung lượng và phần trăm đã dùng
df -hT /nexus-data /srv/nexus-blobs /tmp

# Kiểm tra inode; filesystem có thể hết inode dù vẫn còn nhiều GB trống
df -i /nexus-data /srv/nexus-blobs /tmp

# Xác định filesystem và mount đang phục vụ đường dẫn
findmnt -T /srv/nexus-blobs

# Kiểm tra các thư mục con lớn trên cùng filesystem
sudo du -xhd1 /srv/nexus-blobs | sort -h
sudo du -xhd1 /nexus-data | sort -h

# Kiểm tra quota nếu hệ thống có bật quota
quota -s
```

Diễn giải kết quả:

- `Use%` gần 100% trong `df -h` cho thấy filesystem sắp hoặc đã hết block. `df -i` cho biết số inode còn lại; rất nhiều file nhỏ có thể làm hết inode trước khi hết dung lượng byte.
- `du` chỉ ước lượng dữ liệu có thể nhìn thấy trong cây thư mục. Nếu `df` báo đã dùng nhiều hơn đáng kể so với `du`, kiểm tra file đã bị xóa nhưng tiến trình vẫn mở, snapshot filesystem, reserved blocks và dữ liệu nằm ngoài thư mục đang đo.
- Nếu `quota -s` báo user hoặc group vượt quota, mở rộng quota hoặc sửa chính sách cấp phát theo quy trình quản trị storage.
- Nếu blob store nằm trên mount riêng, `df` phải chỉ ra đúng thiết bị hoặc network filesystem dự kiến. Nếu đường dẫn bất ngờ trỏ về root filesystem, kiểm tra mount có bị mất hay chưa được gắn lại.

Kiểm tra file đã bị xóa nhưng vẫn được tiến trình giữ mở:

```bash
# Liệt kê file đã unlink nhưng vẫn có process giữ file descriptor
sudo lsof +L1

# Kiểm tra lỗi kernel/storage gần đây
sudo dmesg -T | tail -n 100
```

Nếu log chỉ ra log file hoặc file tạm bị giữ mở, xử lý bằng cơ chế log rotation hoặc quy trình restart có kiểm soát của dịch vụ sở hữu file. Không tự kill process hoặc xóa file dữ liệu của Nexus để lấy lại dung lượng.

Nexus có thể ghi binary lớn trong khi database, log, temporary upload và các tác vụ bảo trì cũng cần dung lượng. Vì vậy, hãy giám sát từng volume riêng và đặt cảnh báo trước ngưỡng đầy, có thời gian để mở rộng capacity hoặc điều chỉnh chính sách lưu giữ.

## 4. Khôi phục khi filesystem đầy hoặc chuyển sang read-only

Khi gặp lỗi đầy đĩa, ưu tiên ngăn thêm dữ liệu mới làm tình trạng xấu hơn và khôi phục dung lượng có kiểm soát:

1. **Tạm dừng luồng publish không thiết yếu.** Thông báo cho nhóm CI/CD và tạm dừng các job upload lớn hoặc retry liên tục. Giữ các job đọc nếu dịch vụ vẫn đáp ứng và chính sách vận hành cho phép.
2. **Xác định volume thực sự đầy.** Đối chiếu data directory, file blob store, log/temp directory và database host. Không mặc định rằng volume chứa blob là nguyên nhân duy nhất.
3. **Kiểm tra inode và quota.** Nếu block còn trống nhưng inode hết, tìm nguyên nhân tạo quá nhiều file nhỏ; nếu quota đạt giới hạn, xử lý quota thay vì xóa artifact.
4. **Ưu tiên tăng dung lượng hoặc phục hồi mount.** Mở rộng volume hoặc filesystem theo quy trình của nền tảng. Với mount bị mất, xác minh đúng thiết bị và mount point trước khi đưa dịch vụ trở lại.
5. **Thu hồi dung lượng ngoài vùng dữ liệu Nexus.** Có thể dọn log hệ điều hành đã rotate, cache hoặc file tạm không còn được tiến trình sử dụng sau khi xác định rõ chủ sở hữu. Không xóa file trong blob store, database, thư mục cấu hình hoặc `sonatype-work` bằng `rm` để chữa cháy.
6. **Xác nhận database có thể ghi.** Nếu Nexus đã vào read-only mode do thiếu dung lượng, khôi phục free space trước rồi xác minh trạng thái database theo hướng dẫn của phiên bản đang chạy. Không cố ghi liên tục hoặc restart lặp lại khi filesystem vẫn đầy.
7. **Kiểm tra blob store và log.** Xác nhận trạng thái storage, lỗi I/O và quota warning đã hết. Kiểm tra tác vụ cleanup/compact đang chạy hoặc bị lỗi trước khi bật lại tải publish.
8. **Thử nghiệm có kiểm soát.** Dùng repository kiểm thử hoặc quy trình smoke test đã phê duyệt để publish một artifact nhỏ, đọc lại qua endpoint consumer và so sánh checksum. Sau đó mới mở lại luồng phát hành.

Nếu Nexus dùng PostgreSQL bên ngoài, kiểm tra dung lượng volume database, WAL, log PostgreSQL và tình trạng failover riêng. Dung lượng blob store còn nhiều không giúp ích nếu database host hết dung lượng hoặc không ghi được metadata.

## 5. Kiểm tra quyền thư mục của tài khoản chạy Nexus

Với file-based blob store, tiến trình Nexus cần có quyền truy cập đường dẫn cấu hình. Quyền `write` trên thư mục đích phải đi kèm quyền `execute` để traverse các thư mục cha. Chỉ kiểm tra quyền trên thư mục cuối cùng có thể bỏ sót một thư mục cha không cho phép truy cập.

Trước hết xác định user/group thực tế mà service đang dùng:

```bash
# Xem user và group khai báo trong systemd unit
systemctl show nexus -p User -p Group

# Xem user của tiến trình Java Nexus đang chạy
ps -eo user,group,pid,args | grep '[o]rg.sonatype.nexus'

# Xem owner, group và mode của từng thành phần đường dẫn
namei -l /srv/nexus-blobs

# Xem ACL của thư mục blob store
getfacl -p /srv/nexus-blobs
```

Thay `nexus` trong ví dụ sau bằng service account vừa xác định:

```bash
# Kiểm tra danh tính tài khoản dịch vụ
id nexus

# Kiểm tra quyền đọc và ghi theo danh tính tiến trình Nexus
sudo -u nexus test -r /srv/nexus-blobs
sudo -u nexus test -w /srv/nexus-blobs
```

Nếu lệnh trả mã thoát khác 0, kiểm tra owner/group, mode, ACL và quyền traverse ở từng thư mục cha. Cũng cần kiểm tra mount có bị `ro`, SELinux/AppArmor có chặn truy cập hay không và UID/GID có khớp giữa client với NFS server không. Với NFS có root squash, việc `chown` từ client có thể không thay đổi owner như mong đợi; quản trị viên storage cần xử lý ánh xạ UID/GID ở phía server.

### Sửa quyền có kiểm soát

1. Xác nhận đường dẫn blob store trong **Settings → Blob Stores** đúng với mount đang hoạt động.
2. Xác nhận user/group dịch vụ thực tế từ systemd hoặc tiến trình; không mặc định mọi cài đặt đều chạy bằng user tên `nexus`.
3. So sánh owner/group với chính sách quyền của thư mục. Chỉ thay đổi owner hoặc ACL trên đúng path đã xác minh.
4. Cấp quyền đọc/ghi/traverse tối thiểu cho service account và quyền cần thiết cho nhóm quản trị. Tránh dùng `chmod -R 777` hoặc đổi owner toàn bộ filesystem.
5. Với NFS, kiểm tra export, mount option, server-side permissions, UID/GID và trạng thái kết nối. Sonatype yêu cầu NFS v4; không dùng NFS v3 cho blob store Nexus.
6. Với SELinux/AppArmor, đọc audit log để xác định policy block; cập nhật policy đúng ngữ cảnh thay vì tắt cơ chế bảo vệ toàn máy.
7. Kiểm tra lại quyền dưới danh tính service account, sau đó khởi động lại dịch vụ chỉ khi thay đổi yêu cầu restart và theo quy trình bảo trì.

Không chạy lệnh `chown -R` trên một đường dẫn chưa xác minh. Nếu blob store nằm trên mount dùng chung hoặc chứa dữ liệu của nhiều dịch vụ, thay owner đệ quy có thể phá quyền của các ứng dụng khác.

## 6. Khắc phục blob store không sẵn sàng

### File-based blob store

Trong **Settings → Blob Stores**, chọn blob store cần kiểm tra và xác nhận:

- **Path** có đúng với đường dẫn dự kiến trên máy chủ.
- **Type** là file-based hay loại storage khác.
- **State** có phải `Started` hay `Failed`.
- **Used Size**, **Available Space** và Blob Count có hợp lý so với filesystem.
- Nếu là blob store group, từng member có đang truy cập được và fill policy có thể ghi vào member nào.

`Started` cho biết blob store đã khởi động thành công. `Failed` thường phản ánh cấu hình hoặc backend khiến blob store không khởi tạo được. Lưu ý UI và metric trạng thái blob store không cập nhật reactive; khi storage mất kết nối sau lúc Nexus khởi động, trạng thái hiển thị có thể vẫn là trạng thái lúc startup. Vì vậy, cần kiểm tra mount và log hiện tại thay vì chỉ dựa vào icon màu xanh.

Kiểm tra mount và path:

```bash
# Đường dẫn phải được mount trên đúng filesystem dự kiến
findmnt -T /srv/nexus-blobs

# Xác nhận mount point đang tồn tại và có đúng thiết bị
mountpoint /srv/nexus-blobs

# Kiểm tra quyền và trạng thái mount
namei -l /srv/nexus-blobs
df -hT /srv/nexus-blobs
```

Nếu mount bị mất, dừng thao tác ghi và phối hợp với nhóm storage để phục hồi đúng filesystem. Kiểm tra mount point trước khi start Nexus. Nếu service khởi động khi mount chưa gắn, ứng dụng có thể nhìn thấy thư mục nền trên root filesystem thay vì volume blob store dự kiến; không tiếp tục ghi dữ liệu trong tình trạng đường dẫn trỏ sai.

Đối với NFS, Sonatype hỗ trợ NFS v4 và khuyến nghị NFS v4.1 trở lên cho mount được hỗ trợ. Kiểm tra NFS server, export, mount option, network route, timeout, file handle và quyền UID/GID. `Stale file handle`, timeout hoặc I/O error thường cần nhóm storage xử lý phía server hoặc mount.

### Cloud object blob store

Với S3, Azure Blob hoặc Google Cloud Storage, kiểm tra theo danh tính mà Nexus dùng để gọi dịch vụ:

1. Bucket/container và region/project có tồn tại, đúng tên và đúng môi trường.
2. IAM role, service account, SAS/token hoặc credential còn hiệu lực và có quyền thao tác object cần thiết.
3. Nếu bật mã hóa bằng KMS/customer-managed key, principal có quyền mã hóa/giải mã và key còn hoạt động.
4. Endpoint, DNS, route mạng, TLS và proxy egress từ node Nexus tới dịch vụ lưu trữ hoạt động.
5. Kiểm tra quota, billing, policy lifecycle, object lock/retention và các giới hạn của nhà cung cấp cloud.
6. Đối chiếu lỗi `AccessDenied`, `403`, `NoSuchBucket`, lỗi chữ ký, timeout hoặc TLS trong log để xác định lớp từ chối.

Sonatype khuyến nghị chỉ sử dụng cloud object blob store khi Nexus chạy trong cùng môi trường cloud tương ứng. Không tự mount object storage qua FUSE hoặc cấu hình instance on-premises trỏ vào object store cloud cho production nếu mô hình đó không được Sonatype hỗ trợ. Với cấu hình mã hóa, hãy kiểm tra quyền KMS của đúng service account.

### Blob store group

Blob store group có thể chứa nhiều loại storage. Khi group unhealthy, kiểm tra từng member, trạng thái read-only và fill policy. Ví dụ, fill policy `Write to First` gửi blob mới vào member writable đầu tiên và bỏ qua member đã ở trạng thái read-only. Không giả định dung lượng đầy tự động khiến member chuyển sang read-only hoặc bảo đảm ghi sẽ tự chuyển sang member kế tiếp; phải xác minh state và hành vi của backend. Đừng xóa hoặc loại bỏ member bằng thao tác filesystem; dùng task quản trị blob store group để di chuyển dữ liệu và giữ liên kết component.

## 7. Phân biệt Soft Quota, cleanup và dung lượng thật

Soft Quota của Nexus là cơ chế giám sát và cảnh báo. Hai loại constraint phổ biến là:

| Constraint | Cảnh báo khi |
|---|---|
| `Space Used` | Tổng dung lượng đã sử dụng vượt ngưỡng cấu hình. |
| `Space Remaining` | Dung lượng còn lại thấp hơn ngưỡng cấu hình, nếu backend hỗ trợ đo metric này. |

Khi vượt Soft Quota, Nexus ghi `WARN` vào log và tổng hợp trạng thái trong **Settings → Status**. Soft Quota không chặn thao tác đọc hoặc ghi. Do đó, đặt Soft Quota không thay thế việc cấp capacity, giám sát `df` hoặc thiết lập cảnh báo ở storage provider. Sonatype cảnh báo hết dung lượng khi đang ghi blob có thể làm blob bị hỏng.

Xóa component qua cleanup policy cũng không lập tức trả lại dung lượng vật lý. Nexus soft-delete component bằng cách đánh dấu metadata; blob vẫn tồn tại và tiếp tục chiếm storage cho tới khi được hard-delete. Với file-based blob store, task `Admin - Compact blob store` dùng để thu hồi dung lượng từ các blob đã soft-delete. Tạo và lập lịch task cho từng blob store cần cleanup; với object storage, kiểm tra hướng dẫn lifecycle/garbage collection tương ứng vì thời điểm thu hồi vật lý phụ thuộc backend.

Quy trình cleanup an toàn:

1. Xác định retention và cleanup policy được chủ sở hữu repository phê duyệt.
2. Kiểm tra component sắp bị xóa, repository, version, tag và ảnh hưởng tới consumer. Với Docker, cần hiểu quan hệ tag, manifest và layer dùng chung.
3. Chạy task cleanup policy trên đúng repository và xem kết quả task log.
4. Xác nhận component đã soft-delete và không còn cần phục hồi.
5. Chạy `Admin - Compact blob store` cho blob store tương ứng nếu backend yêu cầu. Có thể cấu hình `Blobs Older Than` để giữ blob đã xóa thêm một khoảng thời gian trước khi hard-delete ở phiên bản hỗ trợ thuộc tính này.
6. Theo dõi task log, trạng thái blob store và dung lượng thực tế trên storage provider. Đừng kết luận compact thất bại chỉ vì metric chưa giảm ngay với object store có lifecycle riêng.

Với Docker, quy trình có thể cần các task xóa upload chưa hoàn tất, cleanup tag theo policy, xóa manifest/layer không còn tham chiếu rồi compact blob store. Cẩn trọng với image được consumer tham chiếu bằng digest thay vì tag; thao tác cleanup manifest không phù hợp có thể làm mất image mà workload vẫn cần.

## 8. Lệnh và log phục vụ điều tra

Các lệnh sau chỉ phục vụ kiểm tra. Thay đường dẫn và service name bằng cấu hình thực tế; không chạy lệnh xóa hoặc thay đổi quyền cho tới khi xác định rõ đối tượng:

```bash
# Trạng thái service và user/group của systemd unit
systemctl status nexus
systemctl show nexus -p User -p Group

# Kiểm tra dung lượng, inode và mount của các vùng liên quan
df -hT /nexus-data /srv/nexus-blobs /tmp
df -i /nexus-data /srv/nexus-blobs /tmp
findmnt -T /srv/nexus-blobs

# Kiểm tra quyền đường dẫn
namei -l /srv/nexus-blobs
getfacl -p /srv/nexus-blobs

# Lọc log service theo các lỗi storage phổ biến
sudo journalctl -u nexus --since '2 hours ago' | grep -Ei \
  'No space left|Permission denied|Read-only file system|Input/output error|AccessDenied|blob store|quota|stale file handle'

# Nếu Nexus ghi log ra file riêng, tìm trong log directory cấu hình của instance
grep -Ei 'No space left|Permission denied|Read-only file system|Input/output error|AccessDenied|blob store|quota' \
  /nexus-data/log/nexus.log
```

Tên service, log directory và vị trí data directory có thể khác nhau theo cách cài đặt. Trong Kubernetes, kiểm tra pod events, PVC/PV capacity, mount state, securityContext (`runAsUser`, `runAsGroup`, `fsGroup`), node disk pressure và log container. Đừng giả định quyền trên host giống quyền trong container; hãy kiểm tra UID/GID mà container thực sự chạy.

### Bảng phân loại lỗi và hướng xử lý

| Lỗi | Kiểm tra xác nhận | Hành động phù hợp |
|---|---|---|
| Hết block | `df -hT` cho thấy volume gần 100%. | Mở rộng volume hoặc dọn dữ liệu không thuộc Nexus; sau đó xác minh database và blob store có thể ghi. |
| Hết inode | `df -i` cho thấy inode gần 100%. | Tìm nguyên nhân tạo nhiều file nhỏ, xử lý đúng thư mục và quota; không xóa blob tùy tiện. |
| Vượt quota | `quota -s` hoặc storage provider báo quota. | Điều chỉnh quota hoặc dung lượng được cấp theo chính sách. |
| Thiếu quyền | `namei`, `getfacl`, `id` hoặc kiểm tra dưới service account cho thấy thiếu quyền. | Sửa owner/group/ACL đúng path và UID/GID; giữ quyền tối thiểu. |
| Filesystem read-only | `findmnt` cho thấy `ro`, kernel log có lỗi I/O hoặc filesystem remount. | Phối hợp quản trị storage/filesystem, khôi phục volume và xác minh integrity trước khi mở ghi. |
| Blob store Failed | Blob Stores UI, status checks hoặc startup log báo lỗi khởi tạo. | Sửa path, mount, credential hoặc cấu hình backend; xác nhận sau startup. |
| Object store AccessDenied | Log provider trả 403/AccessDenied hoặc lỗi KMS. | Cấp đúng quyền cho service identity và kiểm tra key policy. |
| Soft Quota warning | Settings → Status và log có cảnh báo quota. | Mở rộng storage hoặc giảm tăng trưởng theo retention; nhớ rằng Soft Quota không tự chặn ghi. |
| Xóa rồi nhưng disk không giảm | Component đã soft-delete, compact chưa chạy hoặc backend chưa hard-delete. | Chạy task compact/lifecycle được hỗ trợ và theo dõi task log. |

## 9. Checklist sau khi khôi phục

- [ ] Filesystem chứa data directory và file blob store có đủ dung lượng trống; duy trì tối thiểu 4 GB theo yêu cầu của Sonatype và có headroom theo tốc độ tăng trưởng.
- [ ] Inode và quota còn đủ; không có mount sai hoặc filesystem bị remount read-only.
- [ ] Service account Nexus có quyền đọc/ghi/traverse đúng đường dẫn; ACL, SELinux/AppArmor và UID/GID NFS đã được kiểm tra.
- [ ] Blob store có path đúng, trạng thái khởi tạo bình thường và member của blob store group đều được đánh giá.
- [ ] Với object storage, credential, IAM/KMS, bucket/container, network và lifecycle đã được xác nhận.
- [ ] Database có thể ghi; nếu dùng PostgreSQL ngoài, dung lượng và trạng thái database host đã được xác minh riêng.
- [ ] Các task cleanup/compact được kiểm tra; không còn task lỗi hoặc xung đột chưa xử lý.
- [ ] Smoke test publish và resolve qua endpoint dự kiến thành công; checksum của artifact khớp.
- [ ] Cảnh báo capacity được thiết lập trước khi chạm ngưỡng đầy; có người nhận cảnh báo và runbook mở rộng storage.
- [ ] Đã ghi lại nguyên nhân gốc, thời gian gián đoạn, thao tác khôi phục, dung lượng trước/sau và hành động phòng ngừa.

## Tài liệu tham khảo

- [Sonatype: Blob Stores](https://help.sonatype.com/en/blob-stores.html) — trạng thái blob store, path, Soft Quota, quyền truy cập, NFS và cloud object storage.
- [Sonatype: Storage Guide](https://help.sonatype.com/en/storage-guide.html) — quan hệ repository/blob store, soft delete, hard delete và nguyên tắc không sửa blob ngoài Nexus.
- [Sonatype: Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — yêu cầu dung lượng tối thiểu, filesystem và loại storage được hỗ trợ.
- [Sonatype: Status Checks](https://help.sonatype.com/en/status-checks.html) — Blob Stores Ready, Blob Stores Quota, File Blob Stores Path và các kiểm tra vận hành.
- [Sonatype: Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — soft delete, compact blob store, retention và cleanup Docker.
- [Sonatype: Tasks](https://help.sonatype.com/en/tasks.html) — `Admin - Compact blob store` và các task bảo trì liên quan.
- [Sonatype: Blob Store API](https://help.sonatype.com/en/blob-store-api.html) — REST API để liệt kê, đọc cấu hình và xem quota status của blob store.
