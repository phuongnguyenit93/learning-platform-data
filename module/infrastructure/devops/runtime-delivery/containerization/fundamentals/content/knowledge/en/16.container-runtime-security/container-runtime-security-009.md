# AppArmor hoặc SELinux trong kiểm soát truy cập bắt buộc

Container dùng chung kernel với host nên việc tách filesystem, process và network namespace chưa đủ để giới hạn mọi hành động mà tiến trình có thể thực hiện. Một tiến trình chạy trong container vẫn có thể cố đọc file không được phép, ghi vào vùng nhạy cảm, nạp module kernel hoặc thực hiện system call nguy hiểm nếu các lớp bảo vệ khác không ngăn chặn. AppArmor và SELinux bổ sung kiểm soát truy cập bắt buộc (Mandatory Access Control - MAC) ở cấp kernel để giới hạn hành vi theo policy.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container được cô lập bởi namespace, cgroups và các cơ chế bảo mật của Linux. Bài học này giải thích vai trò của AppArmor và SELinux, cách Docker áp dụng profile, cách xử lý nhãn SELinux cho bind mount và cách điều tra một thao tác bị policy từ chối.

## 1. DAC và MAC khác nhau thế nào?

Linux có nhiều lớp kiểm soát truy cập. Quyền Unix truyền thống thường được gọi là Discretionary Access Control (DAC): chủ sở hữu file hoặc quản trị viên quyết định quyền đọc, ghi và thực thi dựa trên UID, GID, mode bit và ACL. MAC bổ sung policy do hệ thống quản lý; tiến trình không thể tự nâng quyền chỉ bằng cách đổi owner hoặc chmod file.

| Cơ chế | Câu hỏi chính | Ví dụ |
|---|---|---|
| DAC | UID/GID của tiến trình có quyền đọc file không? | File mode là `0640`, process thuộc group phù hợp |
| Linux capabilities | Tiến trình có capability đặc biệt nào? | `CAP_NET_BIND_SERVICE` cho phép bind port thấp |
| Seccomp | System call nào được phép gọi? | Chặn một số syscall ít dùng hoặc nguy hiểm |
| AppArmor | Profile gắn với process cho phép truy cập path và hành vi nào? | Cho phép đọc `/etc/app/config.yaml`, chặn ghi vào `/etc` |
| SELinux | Subject với security context nào được phép tác động lên object có label nào? | Domain của container chỉ được truy cập file mang type phù hợp |

MAC hoạt động cùng DAC, capabilities, seccomp, namespace và cgroups. Một thao tác thường chỉ thành công khi vượt qua tất cả các lớp kiểm tra liên quan. Nếu DAC cho phép nhưng AppArmor hoặc SELinux từ chối, kernel vẫn có thể trả về `Permission denied`.

## 2. AppArmor và SELinux là gì?

AppArmor và SELinux là các Linux Security Module (LSM) cung cấp MAC. Cả hai cho phép quản trị viên định nghĩa policy để giới hạn tiến trình theo danh tính bảo mật.

**AppArmor** gắn profile với chương trình hoặc tiến trình. Profile mô tả những đường dẫn file được đọc/ghi/thực thi và một số quyền hoặc khả năng khác. AppArmor thường được quản lý bằng profile dạng văn bản, có thể chuyển giữa chế độ enforce và complain.

**SELinux** gắn security context cho subject (thường là process/domain) và object (file, socket, port...). Policy quyết định domain nào được phép thực hiện thao tác nào trên object mang type hoặc label cụ thể. SELinux thường dùng mô hình type enforcement, kết hợp user, role và sensitivity level tùy policy.

| Tiêu chí | AppArmor | SELinux |
|---|---|---|
| Mô hình phổ biến | Profile gắn với executable/process | Context gắn với subject và object |
| Cách biểu diễn policy | Quy tắc path và quyền truy cập | Domain, type, class và permission |
| Công cụ thường gặp | `aa-status`, `aa-enforce`, `aa-complain`, `apparmor_parser` | `getenforce`, `sestatus`, `ls -Z`, `restorecon`, `ausearch` |
| Chẩn đoán | Log AppArmor trong kernel/journal | AVC denial trong audit log |
| Tích hợp Docker | Có thể áp dụng profile AppArmor cho container | Có thể áp dụng label/domain và label volume theo policy nền tảng |

Không có lựa chọn chung đúng cho mọi host. Ubuntu và một số bản phân phối Debian thường dùng AppArmor; RHEL, Fedora và các hệ thống tương tự thường dùng SELinux. Hãy kiểm tra cơ chế đang hoạt động trên host trước khi chọn hướng cấu hình.

## 3. Kiểm tra MAC trên Linux host

Trước khi chạy container, xác định host có AppArmor hoặc SELinux:

~~~bash
cat /sys/kernel/security/lsm
~~~

Danh sách LSM được nạp có thể bao gồm `apparmor`, `selinux`, `capability`, `yama` và các module khác. Không phải host nào cũng mount securityfs tại cùng vị trí hoặc cho phép đọc file này.

Kiểm tra AppArmor:

~~~bash
sudo aa-status
~~~

Lệnh cho biết AppArmor có được bật và các profile nào đang loaded/enforce/complain. Nếu lệnh không tồn tại, cài công cụ quản trị AppArmor theo bản phân phối hoặc kiểm tra trạng thái LSM bằng công cụ của hệ điều hành.

Kiểm tra SELinux:

~~~bash
getenforce
sestatus
~~~

Các trạng thái thường gặp:

- `Enforcing`: policy được áp dụng và thao tác vi phạm bị từ chối.
- `Permissive`: policy được đánh giá và denial được ghi log nhưng thao tác thường không bị chặn.
- `Disabled`: SELinux không thực thi policy; một số hệ thống yêu cầu reboot hoặc thay đổi cấu hình boot để bật lại.

Không kết luận host không có SELinux chỉ vì `getenforce` không có trong PATH. Kiểm tra công cụ, kernel config và cấu hình bản phân phối.

## 4. AppArmor profile mặc định của Docker

Trên Linux host có AppArmor và Docker Engine hỗ trợ, Docker thường áp dụng profile mặc định tên `docker-default` cho container nếu không chỉ định profile khác. Profile này giới hạn một số hành vi và quyền truy cập phổ biến của workload container.

Kiểm tra profile đang được tiến trình sử dụng:

~~~bash
docker run -d --name aa-check alpine:3.20 sleep 3600
docker exec aa-check cat /proc/1/attr/current
~~~

Đường dẫn và kết quả phụ thuộc host, runtime và profile. Trên hệ thống có AppArmor, output thường thể hiện profile gắn với tiến trình; không nên giả định cùng một chuỗi output trên mọi bản phân phối.

Có thể xem profile Docker mặc định trên host nếu file profile được cài đặt tại vị trí tương ứng của bản phân phối. Không chỉnh sửa trực tiếp profile do Docker quản lý nếu chưa hiểu cơ chế cập nhật của package/Engine.

Docker có thể áp dụng profile AppArmor tùy chỉnh bằng tùy chọn:

~~~bash
docker run -d --name api \
  --security-opt apparmor=api-profile \
  example/api:1.0
~~~

Profile `api-profile` phải được nạp trên host trước khi tạo container. Nếu profile chưa tồn tại hoặc không hợp lệ, Docker có thể từ chối tạo container.

Tránh dùng `apparmor=unconfined` như cách xử lý lỗi Permission denied. Tùy chọn này bỏ giới hạn AppArmor cho container và làm giảm lớp bảo vệ.

## 5. Đọc và viết AppArmor profile cơ bản

Một AppArmor profile thường có tên gắn với ứng dụng và khai báo các quyền cần thiết. Ví dụ rút gọn:

~~~text
#include <tunables/global>

profile api-profile flags=(attach_disconnected,mediate_deleted) {
  #include <abstractions/base>

  /usr/local/bin/api ix,
  /etc/api/** r,
  /var/lib/api/** rwk,
  /tmp/ r,
  /tmp/** rw,
  network inet stream,
  network inet6 stream,
  deny /etc/shadow r,
  deny /proc/sys/** w,
}
~~~

Đây là ví dụ minh họa cú pháp và nguyên tắc cấp quyền tối thiểu, không phải profile hoàn chỉnh dùng ngay cho mọi ứng dụng. Các quyền phải khớp hành vi thực tế, thư viện được load, file cấu hình, thư mục dữ liệu và loại socket mà ứng dụng cần.

Một số ký hiệu thường gặp:

| Ký hiệu | Ý nghĩa khái quát |
|---|---|
| `r` | Đọc |
| `w` | Ghi |
| `k` | Khóa file |
| `x` | Thực thi theo transition profile phù hợp |
| `ix` | Thực thi và kế thừa profile hiện tại |
| `Px` | Thực thi với profile riêng theo quy tắc transition |
| `deny` | Từ chối rõ ràng một quyền |

Quy tắc AppArmor có nhiều chi tiết về glob, link, mount, capability và network. Khi viết profile thực tế, cần đọc tài liệu AppArmor của bản phân phối và kiểm thử với workload đầy đủ.

Lưu profile vào vị trí được hệ điều hành quản lý, ví dụ thư mục profile của AppArmor trên host. Sau đó nạp hoặc cập nhật profile:

~~~bash
sudo apparmor_parser -r -W /etc/apparmor.d/api-profile
sudo aa-status
~~~

Tạo container sử dụng profile:

~~~bash
docker run -d --name api \
  --security-opt apparmor=api-profile \
  example/api:1.0
~~~

Nếu thay đổi profile khi container đang chạy, hành vi áp dụng lại phụ thuộc cách profile được nạp và trạng thái tiến trình. Cần xác minh profile gắn với process; với thay đổi cấu hình container khác, tạo lại container theo quy trình triển khai.

## 6. Enforce, complain và điều tra AppArmor

AppArmor có các chế độ chính:

- **Enforce:** thao tác vi phạm bị chặn và được ghi nhận.
- **Complain:** thao tác vi phạm được ghi log nhưng thường không bị chặn bởi profile đó.
- **Unconfined:** tiến trình không bị giới hạn bởi profile AppArmor tương ứng.

Kiểm tra trạng thái:

~~~bash
sudo aa-status
~~~

Chuyển profile sang complain để thu thập hành vi trong môi trường thử nghiệm:

~~~bash
sudo aa-complain api-profile
~~~

Chuyển lại enforce sau khi hoàn thiện policy:

~~~bash
sudo aa-enforce api-profile
~~~

Không để profile ở complain trong production chỉ để tránh lỗi. Chế độ complain giúp quan sát, nhưng không ngăn hành vi bị policy đánh dấu.

Xem log kernel/journal để tìm denial:

~~~bash
sudo journalctl -k --since "10 minutes ago" | grep -i apparmor
~~~

Trên một số hệ thống, sự kiện có thể được ghi vào audit log hoặc file log riêng. Tìm các trường như profile, operation, name/path, requested mask và denied mask. Ví dụ một denial có thể cho biết profile `api-profile` bị từ chối quyền ghi vào một đường dẫn.

Khi xử lý:

1. Xác nhận denial thực sự thuộc tiến trình/container cần điều tra.
2. Xác định ứng dụng có thực sự cần quyền đó không.
3. Nếu cần, bổ sung quyền nhỏ nhất cho đúng path/operation.
4. Nạp lại profile và chạy lại test.
5. Đưa profile về enforce và xác nhận denial không còn.

Không thêm quyền rộng như cho phép ghi toàn bộ filesystem hoặc truy cập mọi capability chỉ để làm cho ứng dụng chạy được.

## 7. SELinux context và type enforcement

SELinux gắn security context cho process và object. Context thường có dạng:

~~~text
user:role:type:level
~~~

Ví dụ minh họa:

~~~text
system_u:system_r:container_t:s0:c123,c456
system_u:object_r:container_file_t:s0
~~~

Trong ví dụ, process có domain/type `container_t`, còn file có type `container_file_t`. Phần level có thể chứa MCS category để tách biệt một số container theo policy.

Kiểm tra context của tiến trình và file:

~~~bash
ps -eZ | grep container
ls -Z /var/lib/app
id -Z
~~~

Kết quả phụ thuộc policy và cách Docker/runtime khởi chạy container. Không tự gán chuỗi context trong ví dụ lên file hoặc process thật; SELinux policy quyết định type và category hợp lệ.

SELinux type enforcement trả lời liệu domain của process có được phép thực hiện thao tác trên object mang type cụ thể hay không. Một file có DAC mode cho phép ghi vẫn có thể bị SELinux từ chối nếu label không phù hợp.

## 8. SELinux và bind mount của Docker

Một vấn đề thường gặp trên host bật SELinux là container mount thư mục host nhưng không thể đọc/ghi, dù quyền Unix có vẻ đúng. Nguyên nhân có thể là label SELinux của file không cho phép domain container truy cập.

Docker hỗ trợ các hậu tố cho bind mount trên hệ thống SELinux:

- `:z`: gắn nhãn nội dung theo cách cho phép nhiều container cùng chia sẻ vùng dữ liệu.
- `:Z`: gắn nhãn riêng tư cho container cụ thể, giúp cô lập vùng dữ liệu đó với container khác theo policy.

Ví dụ dùng volume syntax:

~~~bash
docker run -d --name web \
  -v /srv/web-data:/usr/share/nginx/html:ro,Z \
  nginx:alpine
~~~

Ví dụ dùng `--mount`:

~~~bash
docker run -d --name worker \
  --mount type=bind,src=/srv/shared,dst=/data,readonly \
  example/worker:1.0
~~~

Lưu ý: cú pháp relabel `:z` và `:Z` thường được dùng với `-v/--volume`; không giả định mọi phiên bản Docker hỗ trợ cùng cú pháp relabel trong `--mount`. Hãy xác minh tài liệu Engine đang dùng. Nếu cần relabel, dùng cú pháp được hỗ trợ hoặc quản lý label trên host theo policy của bản phân phối.

Không dùng `:Z` cho thư mục hệ thống rộng hoặc thư mục đang được nhiều dịch vụ host sử dụng. Relabel riêng tư có thể thay đổi nhãn của cây thư mục và làm các dịch vụ khác mất quyền truy cập. Chỉ relabel đúng thư mục dữ liệu dành cho workload.

Với Compose trên host SELinux, volume có thể được khai báo bằng short syntax:

~~~yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - /srv/web-data:/usr/share/nginx/html:ro,Z
~~~

Với dữ liệu được chia sẻ giữa nhiều container, cân nhắc nhãn chia sẻ `:z` nếu policy và driver hỗ trợ. Khi mỗi container cần vùng riêng, `:Z` thường phù hợp hơn. Quyết định phải theo mô hình chia sẻ dữ liệu và policy thực tế.

## 9. Docker SELinux options

Trên host có SELinux, Docker có thể gắn label cho container và volume theo policy được tích hợp với runtime. Có thể xem cấu hình security options:

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' web
docker inspect --format '{{.ProcessLabel}} {{.MountLabel}}' web
~~~

Tên trường và nội dung hiển thị phụ thuộc phiên bản Docker. Process label mô tả context áp dụng cho tiến trình; mount label liên quan tới nhãn vùng mount được dùng cho container.

Docker có các tùy chọn liên quan SELinux, ví dụ:

~~~bash
docker run -d --name web \
  --security-opt label=level:s0:c100,c200 \
  nginx:alpine
~~~

Ví dụ level chỉ có ý nghĩa khi policy SELinux trên host chấp nhận category đó và runtime áp dụng đúng. Không tự chọn MCS category trùng với container khác; thông thường để Docker/runtime tự cấp category là lựa chọn an toàn hơn.

Tùy chọn `label=disable` có thể vô hiệu hóa SELinux label separation cho container trong một số cấu hình:

~~~bash
docker run --security-opt label=disable example/debug:1.0
~~~

Đây là ví dụ để nhận diện tùy chọn, không phải cách khắc phục mặc định. Tắt label separation làm giảm cô lập MAC; chỉ cân nhắc trong tình huống có lý do rõ ràng, phạm vi hẹp và đánh giá rủi ro được chấp thuận.

## 10. Phân biệt lỗi DAC với lỗi MAC

Khi ứng dụng nhận `Permission denied`, đừng lập tức chạy container bằng root hoặc tắt AppArmor/SELinux. Hãy xác định lớp nào từ chối:

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Owner/group hoặc mode không cho phép | DAC | `id`, `ls -ln`, `stat` |
| AppArmor audit có profile và denied operation | AppArmor | `aa-status`, kernel journal |
| Audit log có AVC denial | SELinux | `ausearch`, `journalctl`, `ls -Z` |
| Thiếu capability | Linux capabilities | `docker inspect`, cấu hình `cap_add/cap_drop` |
| System call bị chặn | Seccomp | Security options và syscall audit nếu có |
| Đường dẫn hoặc mount không tồn tại | Cấu hình mount/filesystem | `docker inspect`, kiểm tra path trên host/container |

Một thao tác có thể bị nhiều lớp từ chối cùng lúc. Sau khi sửa một policy, lỗi tiếp theo có thể xuất hiện ở DAC, capabilities hoặc seccomp. Chẩn đoán theo từng lớp và giữ nguyên các lớp bảo vệ không liên quan.

## 11. Điều tra SELinux AVC denial

SELinux ghi sự kiện từ chối dưới dạng AVC (Access Vector Cache) denial. Trên hệ thống có auditd, có thể tìm:

~~~bash
sudo ausearch -m AVC,USER_AVC -ts recent
~~~

Hoặc xem log kernel:

~~~bash
sudo journalctl -k --since "10 minutes ago" | grep -i 'avc:.*denied'
~~~

Một bản ghi AVC thường chứa:

- `scontext`: context của tiến trình thực hiện thao tác.
- `tcontext`: context của đối tượng bị truy cập.
- `tclass`: loại object, ví dụ file, dir, tcp_socket.
- `denied`: permission bị từ chối, ví dụ read, write, execute.
- `comm` hoặc `pid`: tên tiến trình và process ID nếu có.

Đối chiếu đường dẫn, process và container ID để chắc chắn denial thuộc workload đang xử lý. Log có thể chứa thông tin nhạy cảm về path hoặc tên ứng dụng; chỉ chia sẻ theo chính sách tổ chức.

Không chạy ngay `audit2allow` rồi cài toàn bộ module sinh ra. Công cụ có thể gợi ý rule từ log, nhưng không hiểu đầy đủ ý định bảo mật của ứng dụng. Rule sinh tự động có thể cấp quyền rộng hoặc hợp thức hóa một hành vi không nên được phép.

Quy trình an toàn:

1. Đọc AVC và xác định thao tác cần thiết của ứng dụng.
2. Kiểm tra label file bằng `ls -Z`.
3. Kiểm tra file context mong muốn bằng `matchpathcon` nếu công cụ có sẵn.
4. Khôi phục label chuẩn bằng `restorecon` khi file bị gán nhãn sai.
5. Chỉ xây dựng policy tùy chỉnh nếu label chuẩn không đáp ứng kiến trúc.
6. Kiểm thử policy trong môi trường staging rồi mới triển khai.

## 12. Khôi phục SELinux label đúng cách

Nếu file thuộc một thư mục chuẩn của hệ thống và label bị thay đổi nhầm, `restorecon` có thể khôi phục nhãn theo file context policy:

~~~bash
sudo restorecon -Rv /srv/web-data
~~~

Lệnh này chỉ nên dùng khi đường dẫn và policy mong muốn đã được xác nhận. Với thư mục dữ liệu tùy chỉnh dành cho container, cần xác định type phù hợp theo tài liệu của bản phân phối và container runtime.

`chcon` thay đổi label trực tiếp nhưng thay đổi có thể bị ghi đè khi chạy `restorecon` hoặc relabel toàn hệ thống. Nếu cần cấu hình bền vững cho path tùy chỉnh, dùng cơ chế quản lý file context của SELinux, ví dụ:

~~~bash
sudo semanage fcontext -a -t container_file_t '/srv/web-data(/.*)?'
sudo restorecon -Rv /srv/web-data
~~~

Type `container_file_t` là ví dụ thường gặp trên một số policy container; xác minh type hợp lệ trên bản phân phối và runtime của host. Không áp dụng rule này cho mọi thư mục hoặc dữ liệu cần type chuyên biệt.

Nếu nhiều container cần chia sẻ dữ liệu, cần xem xét MCS/label behavior và cơ chế relabel của Docker. Không chỉ đổi type mà bỏ qua category isolation nếu policy đang dựa vào MCS để tách container.

## 13. Chọn AppArmor hay SELinux trong triển khai

Quyết định thường phụ thuộc hệ điều hành, policy sẵn có và yêu cầu vận hành:

- Nếu host đang chuẩn hóa AppArmor, dùng profile AppArmor theo từng workload và quản lý profile cùng cấu hình host.
- Nếu host đang chuẩn hóa SELinux, giữ SELinux ở Enforcing và dùng label/container policy phù hợp.
- Không cố áp dụng cú pháp AppArmor lên host chỉ có SELinux hoặc ngược lại.
- Không tắt MAC toàn host chỉ để giải quyết một container.
- Với hệ thống đa distro, chuẩn hóa profile/policy theo từng nền tảng và kiểm tra trong CI hoặc staging tương ứng.

AppArmor thường dễ tiếp cận khi policy chủ yếu cần giới hạn đường dẫn và hành vi của một executable. SELinux cung cấp mô hình label/type enforcement sâu, phù hợp với hệ thống đã vận hành policy SELinux trên toàn host. Cả hai đều cần được thiết kế, kiểm thử và theo dõi thay đổi.

## 14. Kết hợp MAC với các lớp bảo vệ container khác

MAC là một phần trong defense in depth. Một cấu hình container nên xem xét đồng thời:

~~~bash
docker run -d --name api \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --pids-limit=128 \
  --memory=512m \
  --cpus=1.0 \
  --security-opt apparmor=api-profile \
  example/api:1.0
~~~

Ví dụ trên minh họa kết hợp filesystem read-only, bỏ capabilities, ngăn nâng quyền, giới hạn PID/CPU/RAM và profile AppArmor. Nó chỉ chạy được nếu ứng dụng thực sự không cần quyền đã bỏ và profile phù hợp. Nếu host dùng SELinux thay vì AppArmor, bỏ tùy chọn AppArmor và áp dụng policy/label SELinux tương ứng.

Một số lớp bảo vệ khác:

- Chạy process bằng non-root UID/GID.
- Bỏ toàn bộ capabilities rồi chỉ thêm capability thực sự cần.
- Dùng seccomp profile phù hợp.
- Dùng read-only root filesystem và mount riêng cho vùng ghi.
- Giới hạn CPU, memory, PID và I/O.
- Không mount Docker socket vào workload thông thường.
- Không dùng `privileged: true` nếu không có yêu cầu đặc biệt đã được đánh giá.

Một profile MAC tốt không bù được việc cấp `privileged`, mount host filesystem rộng hoặc trao Docker socket cho container. Hãy đánh giá toàn bộ cấu hình runtime.

## 15. Thực hành AppArmor trong môi trường thử nghiệm

Trên Linux host có AppArmor, quy trình lab:

1. Xác nhận AppArmor đang bật bằng `aa-status`.
2. Tạo một ứng dụng lab đọc file cấu hình và ghi vào thư mục dữ liệu riêng.
3. Xây dựng profile chỉ cho phép executable, config path và data path cần thiết.
4. Nạp profile bằng `apparmor_parser`.
5. Tạo container với `--security-opt apparmor=<profile-name>`.
6. Chạy smoke test cho các thao tác hợp lệ.
7. Thử một thao tác ngoài policy và xác nhận bị từ chối.
8. Đọc log denial, điều chỉnh quyền tối thiểu nếu ứng dụng thực sự cần.
9. Đưa profile về enforce và lặp lại test.

Không dùng thao tác đọc file hệ thống nhạy cảm hoặc ghi vào thư mục host thật để tạo tình huống thử. Dùng thư mục lab riêng và dữ liệu giả.

## 16. Thực hành SELinux với bind mount

Trên host SELinux Enforcing, tạo thư mục dữ liệu thử nghiệm:

~~~bash
sudo mkdir -p /srv/container-lab
sudo chmod 0755 /srv/container-lab
sudo sh -c 'printf "hello from host\n" > /srv/container-lab/index.html'
~~~

Chạy container web với mount read-only và private relabel:

~~~bash
docker run -d --name selinux-web \
  -p 8080:80 \
  -v /srv/container-lab:/usr/share/nginx/html:ro,Z \
  nginx:alpine
~~~

Kiểm tra response:

~~~bash
curl --fail http://localhost:8080/
~~~

Xem label trên host:

~~~bash
ls -Zd /srv/container-lab
ls -Z /srv/container-lab/index.html
~~~

Thử tạo container thứ hai với cùng vùng dữ liệu và quan sát khác biệt giữa nhãn private và shared theo policy. Không chạy các lệnh relabel trên thư mục dùng chung với dịch vụ host quan trọng.

Sau lab, dừng và xóa container:

~~~bash
docker rm -f selinux-web
~~~

Việc xóa container không tự khôi phục label ban đầu của thư mục host. Nếu cần khôi phục, dùng quy trình quản lý file context đã được xác nhận, ví dụ `restorecon` cho path có policy mặc định phù hợp.

## 17. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Container báo Permission denied dù chmod có vẻ đúng | AppArmor hoặc SELinux từ chối | Kiểm tra kernel/audit log |
| Docker không tạo container với profile AppArmor | Profile chưa loaded hoặc tên sai | `aa-status`, `apparmor_parser` |
| AppArmor profile chặn ứng dụng ghi file | Thiếu rule cho đúng data path | Xem denial và chỉ bổ sung quyền cần thiết |
| SELinux AVC khi đọc bind mount | Label host path không phù hợp | `ls -Z`, audit log, relabel đúng path |
| Container thứ hai không truy cập volume đã dùng :Z | Label private gắn với container cụ thể | Xem xét `:z` nếu cần chia sẻ và policy cho phép |
| Ứng dụng hoạt động khi SELinux permissive nhưng lỗi khi enforcing | Có denial chưa được xử lý | Đọc AVC và chỉnh policy/label |
| restorecon làm mất thay đổi chcon | Label tùy chỉnh không có file-context rule bền vững | Quản lý bằng `semanage fcontext` nếu phù hợp |
| Profile chạy ở complain nên thao tác vẫn thành công | Complain ghi log nhưng không enforce | Chuyển sang enforce sau khi hoàn thiện policy |
| Tắt label/profile làm lỗi biến mất | MAC đang chặn thao tác | Tìm đúng denial và sửa policy; không giữ cấu hình unconfined làm mặc định |

Khi chẩn đoán, ghi lại container ID, process, đường dẫn, thao tác bị từ chối và security context/profile. Điều này giúp phân biệt lỗi policy với lỗi UID/GID hoặc mount.

## 18. Checklist triển khai MAC cho container

- [ ] Xác định host đang dùng AppArmor, SELinux hay policy LSM khác.
- [ ] Xác nhận trạng thái enforce và policy đang loaded.
- [ ] Biết profile hoặc domain áp dụng cho workload.
- [ ] Liệt kê file path, network và capability ứng dụng thực sự cần.
- [ ] Chạy ứng dụng với quyền tối thiểu trong môi trường thử nghiệm.
- [ ] Thu thập denial từ kernel/audit log và phân loại theo nguyên nhân.
- [ ] Chỉ thêm quyền cần thiết, tránh rule quá rộng.
- [ ] Kiểm tra label bind mount và dùng :z/:Z đúng mô hình chia sẻ.
- [ ] Xác minh policy vẫn enforce sau khi cập nhật/recreate container.
- [ ] Kết hợp MAC với non-root, capabilities, seccomp và read-only filesystem.
- [ ] Ghi nhận profile/policy version cùng release để có thể truy vết và rollback.

## 19. Ghi nhớ

- AppArmor và SELinux cung cấp Mandatory Access Control ở cấp kernel.
- DAC dựa vào UID/GID, mode và ACL; MAC áp dụng policy hệ thống mà tiến trình không thể tự thay đổi để vượt quyền.
- AppArmor gắn profile với tiến trình và thường mô tả quyền theo path/hành vi.
- SELinux dùng security context, domain và type để kiểm soát subject truy cập object.
- Docker thường áp dụng profile AppArmor mặc định trên host có hỗ trợ; profile tùy chỉnh được chỉ định bằng `--security-opt apparmor=<profile>`.
- SELinux có thể kiểm soát bind mount bằng label; `:z` phục vụ chia sẻ, `:Z` dùng label riêng tư theo container.
- AVC denial và AppArmor audit log giúp xác định chính xác thao tác bị chặn.
- Chỉ cấp quyền tối thiểu; không tắt MAC hoặc dùng unconfined như cách sửa lỗi mặc định.
- Kết hợp MAC với non-root, capabilities, seccomp, read-only filesystem và resource limits.
- Kiểm thử policy trong staging và xác minh lại sau mỗi thay đổi runtime.

AppArmor và SELinux giúp thu hẹp những gì tiến trình container được phép làm ngay cả khi tiến trình đã chạy bên trong namespace riêng. Khi đọc đúng profile, security context và audit denial, người vận hành có thể sửa policy ở phạm vi nhỏ, giữ MAC ở chế độ enforce và duy trì lớp cô lập của host.
