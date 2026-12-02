# Vai trò nhãn SELinux khi chia sẻ thư mục host trên hệ thống có bật SELinux

Trong chương **Lưu trữ dữ liệu với volume, bind mount và tmpfs**, bài học này giải thích vì sao container có thể gặp lỗi `Permission denied` khi bind mount một thư mục host trên máy Linux đang bật SELinux, dù quyền Unix và owner của file trông có vẻ đúng. Trọng tâm là nhãn bảo mật SELinux, cách Docker gắn nhãn cho thư mục được chia sẻ và ý nghĩa của hai tùy chọn `:z` và `:Z`.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Khi sử dụng volume và bind mount, ngoài quyền truy cập filesystem thông thường, người vận hành cần hiểu cơ chế kiểm soát truy cập bắt buộc của host. SELinux label giúp giới hạn dữ liệu mà tiến trình container có thể truy cập, kể cả khi tiến trình chạy với UID 0 bên trong container.

## 1. Vì sao bind mount có thể bị SELinux từ chối?

Bind mount gắn một đường dẫn cụ thể trên host vào một đường dẫn trong container. Container nhìn thấy nội dung của đường dẫn host tại mount point, nhưng tiến trình trong container vẫn chịu các chính sách bảo mật của kernel host.

Trên hệ thống bật SELinux ở chế độ enforcing, quyền truy cập được kiểm tra theo hai lớp chính:

- **DAC (Discretionary Access Control):** quyền Unix như owner, group, mode bits, ACL và danh tính UID/GID của tiến trình.
- **MAC (Mandatory Access Control):** chính sách SELinux dựa trên security context, type enforcement và các ràng buộc khác.

Vì vậy, một lệnh `chmod` hoặc `chown` có thể làm cho DAC cho phép truy cập nhưng SELinux vẫn từ chối. Root bên trong container cũng không tự động vượt qua SELinux policy của host.

Ví dụ, thư mục `/srv/orders-data` có quyền `755` và file thuộc sở hữu root. Container chạy tiến trình với UID 0 nhưng vẫn không đọc được file. Nguyên nhân có thể là file đang mang SELinux type dành cho nội dung host, trong khi tiến trình container chỉ được phép truy cập những type được policy container cho phép.

```mermaid
flowchart TD
    P[Tiến trình trong container yêu cầu đọc file]
    DAC[Kiểm tra DAC<br/>UID/GID, mode, ACL]
    MAC[Kiểm tra SELinux MAC<br/>process context và file context]
    ALLOW[Cho phép truy cập]
    DENY[Từ chối truy cập<br/>Permission denied / AVC]
    P --> DAC
    DAC -->|DAC cho phép| MAC
    DAC -->|DAC từ chối| DENY
    MAC -->|Policy cho phép| ALLOW
    MAC -->|Policy từ chối| DENY
```

Để container đọc/ghi bind mount được, cả quyền DAC và chính sách SELinux đều phải cho phép thao tác đó. Nhãn SELinux không thay thế quyền Unix; hai cơ chế cùng được áp dụng.

## 2. SELinux security context gồm những gì?

SELinux gắn security context cho tiến trình và đối tượng như file, thư mục, socket. Dạng hiển thị thường có bốn thành phần:

```text
user:role:type:level
```

Ví dụ minh họa:

```text
system_u:object_r:container_file_t:s0
system_u:system_r:container_t:s0:c123,c456
```

| Thành phần | Ý nghĩa |
|---|---|
| `user` | SELinux user gắn với đối tượng |
| `role` | Role trong mô hình SELinux |
| `type` | Type được dùng trong quy tắc type enforcement |
| `level` | MLS/MCS level hoặc sensitivity và category |

Trong môi trường container phổ biến, một tiến trình có thể chạy với type `container_t`. File được chuẩn bị để container truy cập thường có type `container_file_t`. Tên type cụ thể và chính sách có thể phụ thuộc bản phân phối Linux và gói policy container đã cài.

### 2.1. Type enforcement

SELinux policy quyết định type của tiến trình nào được phép thực hiện hành động nào trên type của đối tượng. Một tiến trình container mang type `container_t` không được mặc định truy cập mọi file trên host. Policy có thể cho phép nó đọc hoặc ghi file mang type phù hợp, chẳng hạn `container_file_t`, đồng thời từ chối các type nhạy cảm khác.

Đây là lớp cô lập bổ sung: dù container có quyền Unix rộng, SELinux vẫn có thể ngăn tiến trình đọc file host không được cấp quyền theo policy.

### 2.2. MCS category và cô lập giữa các container

Docker trên host có SELinux thường kết hợp type enforcement với MCS (Multi-Category Security) để cô lập container với nhau. Process label có thể chứa các category riêng, ví dụ `s0:c123,c456`. Mount label tương ứng có thể được đặt để chỉ container được gán category đó truy cập dữ liệu riêng.

MCS giúp hạn chế trường hợp một container truy cập dữ liệu mà container khác đang sử dụng. Hai container cùng chạy bằng UID 0 vẫn có thể bị SELinux phân biệt dựa trên category.

## 3. Nhãn SELinux của thư mục host khi bind mount

Một thư mục trên host có thể đang mang type như `default_t`, `var_t`, `home_root_t` hoặc type khác theo chính sách của hệ thống. Các type này không nhất thiết được policy cho phép tiến trình container truy cập.

Kiểm tra nhãn của thư mục:

```bash
ls -Zd /srv/orders-data
ls -Z /srv/orders-data
```

`-Z` hiển thị SELinux context; `-d` yêu cầu `ls` hiển thị chính thư mục thay vì liệt kê nội dung. Ví dụ output có thể giống:

```text
system_u:object_r:var_t:s0 /srv/orders-data
```

Đây chỉ là ví dụ minh họa; context thực tế phụ thuộc hệ thống. Nếu container process không được phép truy cập type `var_t`, thao tác đọc/ghi có thể bị từ chối dù mode bits cho phép.

Docker cung cấp hai tùy chọn relabel thường dùng trong cú pháp bind mount ngắn:

- `:z`: gắn nhãn theo chế độ **shared**, dành cho dữ liệu có thể được nhiều container cùng truy cập.
- `:Z`: gắn nhãn theo chế độ **private/unshared**, dành cho dữ liệu riêng của một container.

Hai tùy chọn này yêu cầu Docker Engine và SELinux policy trên host hỗ trợ relabel. Docker thay đổi SELinux label trên nội dung đường dẫn host để phù hợp với cách container sử dụng mount.

## 4. Tùy chọn :z — chia sẻ thư mục cho nhiều container

Chữ `z` viết thường biểu thị chế độ shared. Docker relabel đường dẫn để nhiều container phù hợp policy có thể cùng truy cập dữ liệu đó.

Ví dụ hai container web và worker cùng đọc thư mục asset:

```bash
docker run -d \
  --name web \
  -v /srv/shared-assets:/usr/share/nginx/html:ro,z \
  nginx:alpine

docker run -d \
  --name asset-checker \
  -v /srv/shared-assets:/data:ro,z \
  alpine:3.21 sleep infinity
```

Trong ví dụ:

- `/srv/shared-assets` là thư mục trên host.
- Container `web` nhìn thấy thư mục tại `/usr/share/nginx/html`.
- Container `asset-checker` nhìn thấy cùng nội dung tại `/data`.
- `ro` giới hạn mount ở chế độ chỉ đọc.
- `z` cho biết nội dung được chia sẻ giữa nhiều container theo SELinux policy.

`z` không có nghĩa là dữ liệu được mở cho mọi tiến trình trên host hoặc mọi container bất kỳ. DAC, SELinux type enforcement, MCS policy và cấu hình mount vẫn được áp dụng. Chỉ những tiến trình có context phù hợp mới được phép truy cập.

## 5. Tùy chọn :Z — thư mục riêng cho một container

Chữ `Z` viết hoa biểu thị chế độ private/unshared. Docker đặt nhãn riêng cho mount để container được gán MCS category tương ứng có thể truy cập dữ liệu.

Ví dụ container xử lý dữ liệu riêng:

```bash
docker run -d \
  --name orders-worker \
  -v /srv/orders-private:/var/lib/orders:Z \
  example/orders-worker:1.0
```

Trong ví dụ, `/srv/orders-private` được relabel theo chế độ riêng cho container `orders-worker`. Đây là lựa chọn phù hợp khi dữ liệu không cần được chia sẻ với container khác.

### 5.1. Không dùng :Z cho thư mục cần chia sẻ

Nếu hai container cùng mount một thư mục bằng `:Z`, lần relabel của container sau có thể thay MCS category của thư mục. Container đầu tiên khi đó có thể không còn quyền truy cập.

Ví dụ không phù hợp:

```bash
docker run -d --name app-a \
  -v /srv/shared:/data:Z example/app-a:1.0

docker run -d --name app-b \
  -v /srv/shared:/data:Z example/app-b:1.0
```

Nếu cả hai container cần dùng chung dữ liệu, hãy cân nhắc `:z` và kiểm tra quyền truy cập theo policy. Nếu mỗi container cần dữ liệu riêng, tạo thư mục riêng và dùng `:Z` cho từng thư mục.

### 5.2. Phân biệt shared và private

| Tình huống | Tùy chọn thường phù hợp |
|---|---|
| Một container dùng thư mục dữ liệu riêng | `:Z` |
| Nhiều container cùng truy cập một thư mục | `:z` |
| Một container chỉ đọc cấu hình riêng | `:ro,Z` |
| Nhiều container cùng đọc thư mục cấu hình | `:ro,z` |

Các ví dụ trên giả định host có SELinux enforcing và Docker Engine hỗ trợ SELinux relabel. Hãy xác nhận đúng phạm vi chia sẻ trước khi chạy vì relabel tác động trực tiếp đến label trên host.

## 6. Kết hợp SELinux label với quyền read-only

SELinux relabel và chế độ read-only giải quyết hai vấn đề khác nhau:

- `:z` hoặc `:Z` thay đổi SELinux label để policy có thể cho phép container truy cập.
- `:ro` giới hạn mount ở chế độ chỉ đọc, ngăn container ghi qua mount đó.

Ví dụ gắn thư mục cấu hình riêng ở chế độ chỉ đọc:

```bash
docker run -d \
  --name config-reader \
  -v /srv/app-config:/etc/app:ro,Z \
  example/app:1.0
```

Container được phép đọc theo SELinux label phù hợp, nhưng mount không cho phép ghi vào thư mục đó. Nếu ứng dụng cần ghi dữ liệu, hãy dùng một volume hoặc bind mount riêng cho dữ liệu ghi thay vì chuyển toàn bộ cấu hình sang read-write.

Read-only mount không ngăn ứng dụng ghi vào những đường dẫn khác trong container. Tương tự, relabel không tự cấp quyền DAC; owner, group, mode và ACL vẫn cần phù hợp với UID/GID của tiến trình.

## 7. Cách Docker relabel đường dẫn host

Khi dùng `:z` hoặc `:Z` trong bind mount, Docker thực hiện thao tác relabel trên nội dung đường dẫn nguồn để phù hợp chế độ chia sẻ được yêu cầu. Đây là thay đổi trên filesystem host, không chỉ là metadata tạm bên trong container.

Các hệ quả cần hiểu:

- Label của file và thư mục host có thể thay đổi sau khi container được tạo.
- Việc relabel thường áp dụng đệ quy cho nội dung trong thư mục mount.
- Dịch vụ host khác đang truy cập cùng file có thể bị ảnh hưởng nếu policy của chúng yêu cầu label cũ.
- `:Z` có thể thay MCS category của thư mục khi container khác được tạo với cùng đường dẫn.
- Xóa container không đồng nghĩa Docker tự khôi phục label ban đầu của host.

Vì vậy, chỉ relabel thư mục dữ liệu được dành riêng cho ứng dụng. Không gắn `:z` hoặc `:Z` lên những đường dẫn rộng hoặc nhạy cảm như `/`, `/etc`, `/var`, `/home` hay thư mục chứa dữ liệu hệ thống dùng chung. Hãy tạo một thư mục con chuyên biệt, ví dụ `/srv/orders-data`, và xác định rõ container nào cần truy cập.

## 8. Cú pháp Docker và Docker Compose

### 8.1. Docker CLI

Tùy chọn `z` và `Z` thường được truyền qua cú pháp `-v`/`--volume`:

```bash
docker run -d \
  --name orders-api \
  -v /srv/orders-data:/var/lib/orders:Z \
  example/orders-api:1.0
```

Với bind mount dùng cú pháp `--mount`, Docker CLI có các trường đặt tên như `type`, `src` và `dst`, nhưng cú pháp relabel `z`/`Z` được tài liệu hóa qua dạng `-v`. Khi cần SELinux relabel, dùng cú pháp được Docker Engine đang triển khai hỗ trợ và kiểm tra tài liệu đúng phiên bản.

### 8.2. Docker Compose

Compose short syntax có thể truyền các tùy chọn mount sau dấu `:`:

```yaml
services:
  api:
    image: example/orders-api:1.0
    volumes:
      - /srv/orders-data:/var/lib/orders:Z
      - /srv/shared-config:/etc/orders:ro,z
```

Trong ví dụ:

- `/srv/orders-data` được gắn riêng cho service `api` bằng `Z`.
- `/srv/shared-config` được gắn chỉ đọc và đánh dấu shared bằng `ro,z`.

Trước khi dùng cùng một host path cho nhiều service, cần quyết định nó là dữ liệu riêng hay dữ liệu chia sẻ. Không nên dùng `Z` cho một thư mục được nhiều container cùng truy cập.

### 8.3. Named volume và bind mount

Chủ đề `:z`/`:Z` thường xuất hiện khi bind mount đường dẫn host cần Docker relabel. Named volume do Docker quản lý có vòng đời và vị trí khác bind mount; Docker có thể quản lý nhãn volume theo cơ chế riêng của engine và policy. Không nên áp dụng máy móc cú pháp relabel của bind mount cho mọi loại storage. Hãy xác định loại mount và kiểm tra hành vi của Docker Engine cụ thể.

## 9. Kiểm tra SELinux trước và sau khi mount

### 9.1. Xác định chế độ SELinux

```bash
getenforce
sestatus
```

Các trạng thái thường gặp:

| Trạng thái | Hành vi |
|---|---|
| `Enforcing` | Policy được thực thi; truy cập vi phạm bị từ chối và thường có audit record |
| `Permissive` | Policy được đánh giá và ghi nhận vi phạm nhưng không chặn thao tác |
| `Disabled` | SELinux không thực thi policy |

Nếu host đang `Disabled`, lỗi truy cập không đến từ SELinux enforcement. Nếu `Permissive`, log AVC vẫn có thể giúp phát hiện policy mismatch dù thao tác chưa bị chặn.

### 9.2. Xem label của thư mục và tiến trình

```bash
ls -Zd /srv/orders-data
ls -Z /srv/orders-data
ps -eZ | grep container
```

`ls -Z` hiển thị context của file/thư mục. `ps -eZ` hiển thị context của tiến trình; khi container đang chạy, có thể kiểm tra process label và so sánh với mount label.

Docker inspect cũng cung cấp thông tin label và mount:

```bash
docker inspect orders-api \
  --format 'ProcessLabel={{.ProcessLabel}} MountLabel={{.MountLabel}}'

docker inspect orders-api \
  --format '{{json .Mounts}}'
```

Các trường có thể trống hoặc khác nhau theo cấu hình và phiên bản engine. Hãy dùng chúng cùng `ls -Z` và audit log, không chỉ dựa vào một giá trị đơn lẻ.

### 9.3. Kiểm tra AVC denial

Trên host có auditd và quyền quản trị phù hợp:

```bash
sudo ausearch -m AVC -ts recent
```

Có thể lọc theo thời gian, process hoặc đường dẫn để tìm sự kiện liên quan. Một số hệ thống hỗ trợ `sealert` để giải thích audit event:

```bash
sudo sealert -a /var/log/audit/audit.log
```

AVC denial cho biết SELinux đã từ chối một thao tác cụ thể, thường kèm source context, target context, class và permission. Đọc các trường này để xác định đúng file, tiến trình và hành động bị từ chối.

## 10. Quy trình xử lý lỗi Permission denied

Khi container không đọc hoặc ghi được bind mount trên host có SELinux, thực hiện theo trình tự:

1. **Xác nhận đúng đường dẫn:** kiểm tra source trên host và destination trong container.
2. **Kiểm tra container mount:** dùng `docker inspect` để xác nhận source, destination, chế độ RW và container thực sự dùng mount đó.
3. **Kiểm tra DAC:** xem owner, group, mode và ACL bằng `ls -l`, `stat` hoặc `getfacl`.
4. **Kiểm tra SELinux mode:** dùng `getenforce` để xác định enforcing, permissive hay disabled.
5. **Kiểm tra file label:** dùng `ls -Zd` và `ls -Z` trên thư mục/file host.
6. **Kiểm tra process label:** xem `docker inspect` và `ps -eZ`.
7. **Đọc audit log:** tìm AVC denial tại thời điểm tái hiện lỗi.
8. **Chọn chế độ chia sẻ:** dùng `:Z` cho dữ liệu riêng một container hoặc `:z` nếu nhiều container cần chia sẻ.
9. **Kiểm tra lại DAC và ứng dụng:** xác minh user trong container có quyền cần thiết và ứng dụng không gặp lỗi khác.

Không nên giải quyết mọi lỗi bằng cách tắt SELinux hoặc gắn nhãn rộng toàn bộ filesystem. Trước tiên cần xác định chính xác source path, process context, file context và thao tác bị từ chối.

## 11. Ví dụ thực hành: một thư mục riêng và một thư mục chia sẻ

Các ví dụ dưới đây dành cho Linux host đã cài Docker Engine với SELinux policy container. Thực hiện trên thư mục lab riêng, không dùng thư mục dữ liệu production.

### 11.1. Chuẩn bị thư mục riêng

```bash
sudo mkdir -p /srv/selinux-lab/private
sudo mkdir -p /srv/selinux-lab/shared
echo 'private data' | sudo tee /srv/selinux-lab/private/message.txt
echo 'shared data' | sudo tee /srv/selinux-lab/shared/message.txt
```

### 11.2. Gắn thư mục riêng bằng :Z

```bash
docker run --rm \
  --name private-reader \
  -v /srv/selinux-lab/private:/data:ro,Z \
  alpine:3.21 cat /data/message.txt
```

Docker relabel thư mục private theo chế độ riêng cho container. `ro` chỉ cho phép đọc qua mount. Có thể kiểm tra label trên host sau khi chạy:

```bash
ls -Zd /srv/selinux-lab/private
```

### 11.3. Hai container cùng đọc thư mục shared bằng :z

```bash
docker run --rm \
  --name shared-reader-a \
  -v /srv/selinux-lab/shared:/data:ro,z \
  alpine:3.21 cat /data/message.txt

docker run --rm \
  --name shared-reader-b \
  -v /srv/selinux-lab/shared:/data:ro,z \
  alpine:3.21 cat /data/message.txt
```

`z` đánh dấu nội dung là shared cho các container phù hợp policy. Cả hai container có thể đọc cùng file mà không thay MCS label riêng theo từng container như chế độ `:Z`.

### 11.4. Quan sát và dọn dẹp

```bash
ls -Zd /srv/selinux-lab/private /srv/selinux-lab/shared
```

Sau khi hoàn tất, xóa dữ liệu lab nếu không cần giữ:

```bash
sudo rm -rf /srv/selinux-lab
```

Việc xóa thư mục lab không tự khôi phục label của thư mục khác. Trong thực tế, nếu cần khôi phục nhãn mặc định của một đường dẫn đã relabel, hãy dùng quy trình quản trị SELinux phù hợp cho đúng đường dẫn và policy của host.

## 12. Khôi phục hoặc thiết lập label lâu dài

Docker relabel có thể thay đổi label host và thay đổi đó có thể còn sau khi container dừng hoặc bị xóa. Vì vậy, cần biết cách kiểm tra và khôi phục label theo chính sách của host.

### 12.1. Khôi phục context mặc định

`restorecon` đặt lại SELinux context theo file-context policy hiện hành:

```bash
sudo restorecon -Rv /srv/orders-data
```

Lệnh này có thể đưa thư mục về label mặc định của policy, label đó có thể không còn phù hợp cho container. Sau khi restorecon, nếu container cần truy cập lại, phải thiết lập label hoặc chính sách mount phù hợp và kiểm tra bằng `ls -Z`.

### 12.2. Quy tắc file-context lâu dài

Trên hệ thống quản lý bằng SELinux policy, quản trị viên có thể định nghĩa file-context rule cho một thư mục ứng dụng bằng `semanage fcontext`, sau đó áp dụng bằng `restorecon`. Ví dụ minh họa cho một thư mục dữ liệu container dùng chung:

```bash
sudo semanage fcontext -a -t container_file_t '/srv/orders-data(/.*)?'
sudo restorecon -Rv /srv/orders-data
```

Quy tắc này gán type `container_file_t` cho đường dẫn theo policy đã khai báo. Nó phù hợp với tình huống cần quản lý label lâu dài theo chính sách host, nhưng không tự tạo MCS category riêng như `:Z`. Với private MCS labeling, hãy dùng cơ chế relabel do runtime hỗ trợ hoặc chính sách SELinux được quản trị viên thiết kế cụ thể.

Không nên dùng `chcon` như cách quản lý lâu dài duy nhất. `chcon` thay đổi context trực tiếp nhưng thay đổi có thể bị `restorecon` ghi đè khi hệ thống áp dụng lại file-context policy. `semanage fcontext` kết hợp `restorecon` là cách quản lý rule bền vững hơn trên các bản phân phối hỗ trợ công cụ này.

### 12.3. Không tắt SELinux để né lỗi

Tắt SELinux hoặc chạy container với tùy chọn vô hiệu hóa label separation có thể làm mất lớp bảo vệ mà host đang dựa vào. Chỉ quản trị viên có thẩm quyền mới nên thay đổi chính sách bảo mật, và thay đổi phải dựa trên phân tích AVC cùng yêu cầu triển khai. Với lỗi bind mount thông thường, hãy sửa label đúng phạm vi và giữ SELinux enforcing.

## 13. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container báo `Permission denied` dù file có mode `755` | SELinux type hoặc MCS label không cho phép truy cập | Kiểm tra `getenforce`, `ls -Z`, process label và AVC; chọn `:z`/`:Z` phù hợp |
| Container đầu tiên mất quyền sau khi chạy container thứ hai | Cùng thư mục bị relabel bằng `:Z` cho container thứ hai | Dùng `:z` nếu cần chia sẻ hoặc tách thư mục riêng cho từng container |
| Host service khác không truy cập được thư mục sau relabel | Label host đã chuyển sang type/category dành cho container | Đánh giá tác động, khôi phục hoặc định nghĩa file-context policy phù hợp |
| `:Z` không giải quyết được lỗi | Sai đường dẫn, DAC từ chối, SELinux policy chưa cài/hỗ trợ hoặc AVC khác | Kiểm tra mount thực tế, UID/GID, mode, audit log và Docker SELinux support |
| `restorecon` làm container lại bị từ chối | Label mặc định được khôi phục không phải label container cần | Thiết lập policy file-context phù hợp hoặc dùng relabel runtime đúng mục đích |
| Container chỉ cần đọc nhưng vẫn ghi được | Mount chưa đặt `ro` | Thêm `:ro` bên cạnh `z` hoặc `Z` |
| Thư mục chia sẻ quá rộng | Relabel cả cây thư mục có dữ liệu host không liên quan | Tạo thư mục con chuyên biệt và chỉ mount/relabel đúng thư mục đó |
| Root trong container vẫn bị từ chối | SELinux MAC độc lập với UID 0 trong container | Kiểm tra source/target context và policy, không chỉ chmod/chown |

## 14. Nguyên tắc vận hành an toàn

- Xác nhận host đang dùng SELinux và policy container được cài, bật đúng cách.
- Chọn `:Z` cho thư mục riêng của một container; chọn `:z` cho thư mục thật sự cần chia sẻ giữa nhiều container.
- Kết hợp `:ro` khi container chỉ cần đọc dữ liệu.
- Chỉ relabel thư mục chuyên biệt dành cho ứng dụng, tránh đường dẫn hệ thống hoặc thư mục rộng.
- Kiểm tra tác động đến dịch vụ host khác trước khi relabel dữ liệu đang được chia sẻ.
- Giữ SELinux ở chế độ enforcing và xử lý AVC theo nguyên nhân.
- Duy trì DAC permission phù hợp với UID/GID của tiến trình container.
- Quản lý label lâu dài bằng file-context policy khi cần, đồng thời hiểu khác biệt giữa label shared và MCS private.
- Kiểm thử mount, restart, recreate và backup/restore trong môi trường tương tự production.

## 15. Kết luận

SELinux label quyết định tiến trình container có được phép truy cập file host hay không, bên cạnh quyền Unix thông thường. Khi bind mount thư mục trên host có SELinux, `:z` yêu cầu nhãn shared để nhiều container phù hợp policy có thể dùng chung; `:Z` yêu cầu nhãn private/unshared gắn với MCS category của một container. Có thể kết hợp các tùy chọn này với `:ro` để giới hạn mount ở chế độ chỉ đọc.

Vì Docker relabel có thể thay đổi context trực tiếp trên host, cần chọn đúng thư mục, hiểu phạm vi chia sẻ và kiểm tra tác động đến tiến trình khác. Khi gặp lỗi, hãy đối chiếu DAC permissions, SELinux process/file context và AVC audit log. Giữ SELinux enforcing, áp dụng label tối thiểu cần thiết và kiểm thử vòng đời dữ liệu giúp bind mount hoạt động an toàn trên hệ thống Linux có SELinux.
