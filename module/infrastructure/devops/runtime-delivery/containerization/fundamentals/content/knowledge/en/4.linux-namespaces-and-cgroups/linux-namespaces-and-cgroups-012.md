# Tài nguyên kernel vẫn dùng chung và giới hạn bảo mật của sự cô lập

Trong chương **Cơ chế cô lập bằng Linux namespaces và cgroups**, bài học này làm rõ một giới hạn quan trọng của container: mỗi container có thể nhìn thấy một tập tiến trình, filesystem, network và định danh riêng, nhưng các container Linux trên cùng host vẫn dùng chung kernel. Namespaces tạo các góc nhìn cô lập; cgroups quản lý mức sử dụng tài nguyên; các cơ chế như capabilities, seccomp và Linux Security Modules (LSM) giảm quyền và giới hạn hành vi. Những lớp này phối hợp để giảm rủi ro, nhưng không biến container thành một máy ảo có kernel riêng.

Đây là kiến thức cốt lõi trong module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS`, nơi người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành build, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu rõ phần tài nguyên còn dùng chung giúp thiết kế cấu hình bảo mật phù hợp với mức độ tin cậy của workload.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao các container Linux trên cùng host vẫn dùng chung kernel và bề mặt tấn công của kernel.
- Phân biệt phần tài nguyên được namespaces cô lập với phần được cgroups quản lý hoặc giới hạn.
- Nhận diện rủi ro từ kernel dùng chung, cấu hình đặc quyền, host namespace, bind mount và Docker socket.
- Giải thích vai trò của user namespace, capabilities, seccomp và LSM trong việc giảm quyền.
- Áp dụng các nguyên tắc hardening cơ bản cho container và kiểm tra cấu hình runtime.
- Xác định khi nào workload cần ranh giới cô lập mạnh hơn, chẳng hạn máy ảo hoặc microVM.

## 1. Container cô lập tiến trình nhưng dùng chung kernel

Container Linux là một hoặc nhiều tiến trình được chạy với cấu hình filesystem, namespace, cgroup và quyền truy cập riêng. Tiến trình container vẫn được kernel của host lập lịch, cấp phát bộ nhớ, xử lý system call và quản lý I/O. Container runtime chuẩn bị các cơ chế cô lập trước khi khởi chạy tiến trình, nhưng không khởi động một kernel Linux mới cho mỗi container.

Khi hai container chạy trên cùng host:

- Chúng có thể có PID namespace khác nhau, nên mỗi container nhìn thấy PID riêng.
- Chúng có thể có network namespace riêng, với interface, route và port riêng.
- Chúng có thể có mount namespace và root filesystem riêng.
- Chúng có thể chạy dưới user namespace hoặc UID/GID khác nhau.
- Chúng có thể thuộc các cgroup khác nhau để đo lường và giới hạn tài nguyên.
- Tuy vậy, các system call cuối cùng vẫn được xử lý bởi cùng kernel host.

Điều đó có nghĩa lỗi bảo mật nghiêm trọng trong kernel có thể ảnh hưởng đến nhiều container cùng host. Nếu tiến trình trong container khai thác được lỗ hổng kernel để vượt quyền hoặc thoát khỏi ranh giới namespace, nó có thể tác động đến host và workload khác tùy điều kiện khai thác, quyền và cấu hình bảo vệ.

Máy ảo truyền thống có một kernel guest riêng. Hypervisor phân phối tài nguyên phần cứng ảo và tạo ranh giới giữa guest với host. Máy ảo vẫn dùng chung phần cứng vật lý và hypervisor, nên không tuyệt đối an toàn; tuy nhiên kernel của một guest không phải kernel đang trực tiếp phục vụ tiến trình trong guest khác. Đây là khác biệt quan trọng khi lựa chọn mức cô lập cho workload không cùng mức độ tin cậy.

## 2. Tài nguyên nào được cô lập và tài nguyên nào vẫn dùng chung?

Không nên xem “container có môi trường riêng” là tất cả tài nguyên đều độc lập. Mỗi cơ chế chỉ tác động đến một nhóm tài nguyên hoặc góc nhìn cụ thể.

| Thành phần | Cơ chế liên quan | Ranh giới và giới hạn |
|---|---|---|
| PID và cây tiến trình | PID namespace | Tạo góc nhìn PID riêng; kernel vẫn quản lý mọi tiến trình trên host |
| Network interface, route, port | Network namespace | Tách stack network ở mức namespace; mã network của kernel vẫn dùng chung |
| Mount và root filesystem | Mount namespace, overlay filesystem | Tạo cây mount riêng; dữ liệu có thể vẫn nằm trên cùng filesystem hoặc thiết bị host |
| UID/GID | User namespace | Ánh xạ danh tính; mức bảo vệ phụ thuộc mapping và quyền được cấp |
| IPC | IPC namespace | Tách một số đối tượng IPC; kernel vẫn triển khai và quản lý chúng |
| Hostname và domain name | UTS namespace | Tạo tên host riêng trong namespace; không tạo kernel riêng |
| CPU | Cgroups CPU controller | Phân bổ hoặc giới hạn thời gian CPU; CPU vật lý và scheduler vẫn dùng chung |
| Memory | Cgroups memory controller | Giới hạn và theo dõi memory của nhóm; kernel và các cấu trúc kernel vẫn dùng chung |
| I/O | Cgroups I/O controller và storage policy | Có thể kiểm soát băng thông hoặc mức ưu tiên I/O; thiết bị và hạ tầng lưu trữ vẫn dùng chung |
| Kernel, system call, module | Kernel host | Dùng chung kernel, phiên bản, cấu hình và bề mặt tấn công |
| Thiết bị vật lý | Device cgroup, quyền device, driver | Truy cập phụ thuộc policy; driver và kernel host vẫn là thành phần dùng chung |

Ví dụ, hai container có network namespace riêng sẽ có interface và bảng định tuyến riêng. Tuy nhiên, cả hai vẫn sử dụng cùng triển khai network stack của kernel host. Nếu kernel có lỗi trong xử lý một loại packet mà container được phép gửi, lỗi đó có thể trở thành bề mặt tấn công chung.

Tương tự, hai container có root filesystem khác nhau vẫn có thể lưu các layer trên cùng thiết bị vật lý. Mount namespace không đồng nghĩa dữ liệu đã được mã hóa riêng, có quota riêng hoặc được bảo vệ khỏi lỗi của filesystem host.

## 3. Namespaces giới hạn góc nhìn, không tạo kernel riêng

Linux cung cấp nhiều loại namespace. Chúng giúp một nhóm tiến trình có góc nhìn riêng đối với tài nguyên hệ thống.

| Namespace | Góc nhìn được tách | Ví dụ trong container |
|---|---|---|
| PID | Process ID và cây tiến trình | Tiến trình chính thường nhìn thấy mình là PID 1 |
| Network | Network device, địa chỉ, route, firewall rules và socket namespace | Container có `eth0` và địa chỉ IP riêng |
| Mount | Cây mount và điểm gắn filesystem | Container có root filesystem riêng |
| User | UID/GID và quyền theo namespace | UID 0 trong container có thể được ánh xạ thành UID không đặc quyền trên host |
| IPC | Một số đối tượng IPC như System V IPC và POSIX message queues | Tiến trình trong container có không gian IPC riêng |
| UTS | Hostname và NIS domain name | Container có hostname riêng |
| Cgroup | Góc nhìn về cgroup hierarchy | Tiến trình có thể nhìn thấy hierarchy được giới hạn theo cấu hình |
| Time | Một số clock như monotonic và boot-time offset | Có thể điều chỉnh góc nhìn clock cho workload trong trường hợp hỗ trợ |

Namespaces không phải một bộ lọc system call tổng quát. Chúng không tự động ngăn tiến trình gọi mọi API kernel, không vá lỗ hổng kernel và không giới hạn CPU hoặc memory. Một tiến trình có thể ở trong PID namespace riêng nhưng vẫn gọi system call trên kernel host; quyền và policy khác mới quyết định lời gọi nào được chấp nhận.

Việc sử dụng host namespace làm giảm ranh giới cô lập. Ví dụ `--pid=host`, `--network=host` hoặc chia sẻ namespace khác có thể làm container nhìn thấy hoặc tương tác với tài nguyên host rộng hơn. Những lựa chọn này chỉ nên dùng khi workload thực sự cần và đã đánh giá tác động bảo mật.

## 4. Cgroups giới hạn tài nguyên, không thay thế cơ chế bảo mật

Cgroups (control groups) tổ chức tiến trình thành nhóm để kernel theo dõi, đo lường và giới hạn việc sử dụng tài nguyên. Runtime thường đặt tiến trình container vào cgroup tương ứng.

Các controller thường gặp:

- **CPU:** giới hạn quota hoặc phân bổ trọng số CPU để một container không chiếm hết thời gian xử lý của host.
- **Memory:** đặt giới hạn bộ nhớ, theo dõi mức dùng và áp dụng hành vi OOM khi vượt giới hạn.
- **PIDs:** giới hạn số lượng task/process trong nhóm để tránh fork bomb hoặc tạo quá nhiều tiến trình.
- **I/O:** kiểm soát hoặc ưu tiên băng thông I/O trên các thiết bị được hỗ trợ.
- **CPU accounting và memory accounting:** cung cấp số liệu sử dụng để giám sát và lập kế hoạch tài nguyên.

Ví dụ chạy container với giới hạn tài nguyên bằng Docker:

```bash
docker run -d --name worker \
  --cpus="1.5" \
  --memory="512m" \
  --pids-limit=128 \
  alpine:3.20 sleep 3600
```

Ví dụ trên giới hạn mức CPU theo quota, bộ nhớ và số task trong phạm vi container. Tùy kernel, runtime và cgroups version, cách thể hiện trong hierarchy có thể khác nhau. Các giới hạn này bảo vệ tính sẵn sàng của host và workload khác trước một số kiểu tiêu thụ tài nguyên quá mức.

Nhưng cgroups không ngăn một tiến trình khai thác lỗ hổng kernel. Chúng cũng không tự giới hạn mọi loại dung lượng lưu trữ hoặc mọi tài nguyên phần cứng. Ví dụ, giới hạn memory không phải quota dung lượng filesystem; quota dung lượng image, writable layer hoặc volume cần cơ chế storage phù hợp. Giới hạn I/O không đồng nghĩa thiết bị vật lý tách biệt.

Nếu container vượt memory limit, kernel có thể kích hoạt OOM handling và kết thúc một hoặc nhiều tiến trình trong cgroup. Điều này có thể làm container dừng hoặc ứng dụng mất một worker. Cần theo dõi metric và thiết kế ứng dụng để xử lý thiếu tài nguyên, thay vì chỉ đặt giới hạn rồi coi như đã giải quyết vấn đề.

## 5. Kernel dùng chung tạo ra những rủi ro nào?

### Lỗ hổng kernel và container escape

Tiến trình container gọi system call trên kernel host. Nếu kernel có lỗ hổng trong xử lý system call, filesystem, network, namespace, cgroup hoặc driver, kẻ tấn công có thể tìm cách vượt qua kiểm soát quyền. Trong một số trường hợp, khai thác thành công có thể dẫn đến container escape: tiến trình vượt khỏi ranh giới dự kiến và tác động đến host.

Rủi ro phụ thuộc vào phiên bản kernel, cấu hình, quyền của tiến trình, syscall có thể gọi, driver đang bật và các lớp bảo vệ. Không phải mọi lỗ hổng kernel đều khai thác được từ container; nhưng kernel dùng chung khiến cập nhật kernel và giảm bề mặt tấn công trở thành trách nhiệm quan trọng của vận hành host.

### Tấn công từ chối dịch vụ

Một container không có giới hạn phù hợp có thể tiêu thụ CPU, memory, process, file descriptor hoặc I/O đến mức làm workload khác chậm hoặc không hoạt động. Cgroups giúp giới hạn một số tài nguyên, nhưng cần cấu hình đầy đủ và giám sát. Một số tài nguyên kernel hoặc giới hạn toàn hệ thống có thể vẫn bị ảnh hưởng nếu policy không bao phủ chúng.

### Tấn công qua driver và thiết bị

Nếu container được cấp quyền truy cập thiết bị host hoặc driver kernel, bề mặt tương tác với kernel tăng lên. Container đặc quyền hoặc cấu hình device rộng có thể cho phép truy cập thiết bị không cần thiết. Chỉ cấp đúng thiết bị và quyền cần dùng; tránh expose toàn bộ `/dev` hoặc bật privileged mode nếu không có lý do rõ ràng.

### Tấn công qua filesystem và socket của host

Bind mount các thư mục nhạy cảm như `/`, `/etc`, `/var/run` hoặc socket quản lý container có thể làm workload tác động trực tiếp đến host. Đặc biệt, mount Docker socket thường cho phép điều khiển daemon, tạo container mới với quyền rộng và từ đó truy cập host. Socket quản lý container nên được coi là credential có quyền rất cao.

### Rủi ro từ workload không đáng tin cậy

Nếu nhiều nhóm hoặc khách hàng không tin cậy chạy workload trên cùng kernel, lỗi cấu hình hoặc lỗ hổng kernel có thể trở thành rủi ro xuyên tenant. Mức độ cô lập cần được lựa chọn theo mô hình đe dọa, không chỉ theo sự tiện lợi của công cụ.

## 6. Các lớp bảo vệ bổ sung

Không có một tùy chọn duy nhất bảo đảm container an toàn. Cần kết hợp giảm quyền, lọc system call, kiểm soát tài nguyên, policy LSM, cấu hình filesystem và cập nhật host.

### Chạy bằng user không đặc quyền và user namespace

Tránh chạy ứng dụng bằng root nếu không cần. Dùng `USER` trong Dockerfile hoặc `--user` khi chạy container để tiến trình có UID/GID không đặc quyền.

User namespace ánh xạ UID/GID bên trong container sang UID/GID khác trên host. Trong cấu hình rootless hoặc user namespace remapping, UID 0 trong container có thể không phải UID 0 thực trên host. Điều này giảm hậu quả nếu tiến trình container bị chiếm quyền, nhưng cần kiểm tra mapping, quyền file, volume và các giới hạn của rootless networking/storage.

Ví dụ khai báo user trong Dockerfile:

```dockerfile
FROM alpine:3.20
RUN adduser -D -u 10001 app
USER 10001:10001
CMD ["/app/server"]
```

Ứng dụng phải có quyền đọc file và ghi đúng các thư mục cần thiết. Nếu ứng dụng yêu cầu ghi dữ liệu, hãy cấp quyền cho volume hoặc thư mục dữ liệu cụ thể thay vì chạy toàn bộ container bằng root.

### Linux capabilities

Linux capabilities chia quyền root truyền thống thành các nhóm quyền nhỏ. Container runtime thường chỉ cấp một tập capability giới hạn mặc định; người vận hành có thể loại bỏ thêm quyền không cần thiết.

Một số capability cần chú ý:

| Capability | Quyền liên quan | Rủi ro nếu cấp quá rộng |
|---|---|---|
| `CAP_SYS_ADMIN` | Nhiều thao tác quản trị hệ thống, mount và namespace | Phạm vi rất rộng, có thể làm suy yếu ranh giới container |
| `CAP_NET_ADMIN` | Thay đổi cấu hình network | Có thể chỉnh route, interface hoặc firewall trong phạm vi được phép |
| `CAP_SYS_PTRACE` | Trace và kiểm tra tiến trình | Có thể đọc hoặc tác động tiến trình khác tùy namespace và policy |
| `CAP_NET_RAW` | Tạo raw/packet socket | Mở khả năng tạo một số loại packet đặc biệt |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền file | Có thể đọc/ghi file mà user thông thường không được phép |

Chỉ thêm capability cụ thể khi ứng dụng cần. Ví dụ:

```bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  my-service:1.0
```

Ví dụ này loại bỏ toàn bộ capability rồi cấp lại quyền bind cổng đặc quyền nếu ứng dụng cần. Tập capability thực tế phải được kiểm tra theo chức năng và môi trường triển khai.

### Seccomp

Seccomp (secure computing mode) cho phép lọc system call mà tiến trình được gọi. Docker và nhiều runtime cung cấp profile seccomp mặc định để chặn một số system call nguy hiểm hoặc ít cần thiết. Có thể dùng profile riêng để thu hẹp tập system call cho workload cụ thể.

Seccomp giảm bề mặt tấn công bằng cách giới hạn API kernel mà tiến trình có thể gọi. Nó không thay thế cập nhật kernel, user namespace, capabilities hay LSM; profile quá rộng làm giảm hiệu quả, còn profile quá chặt có thể khiến ứng dụng lỗi khi khởi chạy hoặc xử lý request.

Ví dụ chỉ định profile mặc định của Docker một cách tường minh:

```bash
docker run --security-opt seccomp=default my-service:1.0
```

Tùy phiên bản runtime, từ khóa profile và cách chỉ định profile có thể khác. Hãy kiểm tra tài liệu của engine đang dùng trước khi triển khai policy riêng.

### Linux Security Modules: AppArmor và SELinux

LSM cung cấp cơ chế kiểm soát truy cập bắt buộc (MAC) ở cấp kernel. AppArmor thường áp dụng policy dựa trên profile và đường dẫn; SELinux dùng nhãn và policy để kiểm soát đối tượng, tiến trình và thao tác. Container runtime có thể gắn profile hoặc label phù hợp cho tiến trình container.

LSM tạo thêm lớp kiểm soát ngay cả khi tiến trình có UID 0 trong container. Tuy nhiên, policy cần được cấu hình và kiểm tra đúng. Tắt AppArmor/SELinux để xử lý lỗi tạm thời có thể mở rộng quyền ngoài dự kiến; hãy điều chỉnh policy theo nhu cầu thay vì vô hiệu hóa toàn hệ thống.

### Giảm quyền ghi của filesystem và kiểm soát mount

Filesystem gốc chỉ đọc giúp hạn chế việc sửa binary hoặc cấu hình trong container khi ứng dụng bị xâm nhập. Những thư mục cần ghi có thể được mount riêng với quyền và dung lượng phù hợp.

```bash
docker run -d --name app \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=128 \
  --memory=256m \
  --cpus=0.5 \
  --user=10001:10001 \
  alpine:3.20 sleep 3600
```

Đây là ví dụ minh họa các lớp hardening: root filesystem chỉ đọc, `/tmp` là vùng tạm có giới hạn, bỏ capabilities, ngăn tiến trình có thêm quyền qua setuid/setgid, giới hạn process, memory, CPU và chạy dưới UID không đặc quyền. Một workload thực tế có thể cần thêm volume, network policy, seccomp profile và LSM profile; lệnh này không phải cấu hình dùng nguyên trạng cho mọi ứng dụng.

### Giới hạn thiết bị và namespace

Chỉ cấp thiết bị cần thiết qua tùy chọn device phù hợp; tránh `--privileged`. Không dùng host PID, host network hoặc host IPC nếu không cần. Không mount Docker socket hay thư mục host nhạy cảm vào workload không đáng tin cậy.

## 7. Cấu hình nào làm suy yếu ranh giới container?

Một số tùy chọn tiện lợi có thể mở rộng quyền rất đáng kể:

| Cấu hình | Tác động | Hướng xử lý |
|---|---|---|
| `--privileged` | Cấp quyền rộng, mở thiết bị và nới nhiều hạn chế bảo mật | Tránh dùng; cấp capability và device tối thiểu cần thiết |
| `--pid=host` | Chia sẻ PID namespace host | Dùng PID namespace riêng trừ khi có yêu cầu giám sát đặc biệt |
| `--network=host` | Chia sẻ network namespace host | Dùng bridge hoặc network namespace riêng khi phù hợp |
| `--ipc=host` | Chia sẻ IPC namespace host | Tạo IPC namespace riêng |
| Bind mount `/` hoặc thư mục nhạy cảm | Cho phép đọc/ghi dữ liệu host tùy mount mode | Mount đúng thư mục dữ liệu, ưu tiên read-only nếu có thể |
| Mount `/var/run/docker.sock` | Có thể cho phép điều khiển Docker daemon | Không cấp cho workload thông thường; dùng API proxy có kiểm soát nếu bắt buộc |
| Chạy rootful với quyền root | Tăng tác động nếu ứng dụng bị chiếm quyền | Dùng user không đặc quyền và user namespace/rootless khi phù hợp |
| Tắt seccomp hoặc LSM | Mở rộng system call hoặc quyền truy cập kernel | Giữ profile mặc định và bổ sung policy có chủ đích |
| Không đặt resource limits | Workload có thể tiêu thụ tài nguyên host quá mức | Đặt CPU, memory, PIDs và giới hạn storage phù hợp |

`--privileged` không chỉ là “thêm một quyền”. Tùy runtime, nó có thể cấp gần như toàn bộ Linux capabilities, mở quyền truy cập thiết bị và vô hiệu hóa hoặc nới nhiều lớp bảo vệ. Nếu một workload yêu cầu privileged, cần xác định chính xác thao tác cần thực hiện và cân nhắc tách workload sang máy chủ hoặc môi trường chuyên dụng.

## 8. Mô hình đe dọa và lựa chọn ranh giới cô lập

Trước khi chọn cách chạy workload, cần xác định ai có thể kiểm soát mã, dữ liệu và cấu hình. Các câu hỏi hữu ích:

- Image đến từ pipeline nội bộ đã kiểm soát hay từ nguồn bên ngoài?
- Ai có quyền đẩy image lên registry và thay đổi tag?
- Workload có chạy mã do người dùng cuối cung cấp không?
- Các container có cùng mức độ tin cậy và cùng chủ sở hữu không?
- Container có cần truy cập thiết bị, filesystem host, kernel interface hoặc socket quản trị không?
- Host có chạy workload quan trọng khác và có yêu cầu sẵn sàng cao không?
- Nếu container bị chiếm quyền, phạm vi thiệt hại tối đa chấp nhận được là gì?

Với các dịch vụ nội bộ có cùng mức độ tin cậy, container hardening trên một host có thể phù hợp. Với mã tùy ý do khách hàng gửi, workload nhiều tenant hoặc tác vụ xử lý file không tin cậy, cần cân nhắc ranh giới mạnh hơn như máy ảo riêng, microVM hoặc worker host riêng. Cũng có thể kết hợp container bên trong VM để giữ lợi ích đóng gói trong khi bổ sung ranh giới kernel giữa các nhóm workload.

```mermaid
flowchart TD
    A[Danh gia muc do tin cay cua workload] --> B{Ma va tenant co tin cay?}
    B -->|Co| C[Container tren host da harden]
    B -->|Khong| D{Can ranh gioi kernel rieng?}
    D -->|Co| E[VM hoac microVM rieng]
    D -->|Can danh gia them| F[Host rieng hoac sandbox runtime]
    C --> G[Namespaces + cgroups + capabilities + seccomp + LSM]
    E --> H[Kernel guest rieng va policy hypervisor]
    F --> I[Thu hep quyen va kiem thu threat model]
```

Máy ảo hoặc microVM cũng cần hardening: cập nhật hypervisor và guest kernel, giới hạn thiết bị ảo, bảo vệ metadata và network. Ranh giới mạnh hơn không có nghĩa là bỏ qua các lớp bảo vệ bên trong workload.

## 9. Bảo vệ kernel host và chuỗi cung ứng image

Vì kernel được chia sẻ, bảo mật container bắt đầu từ host:

1. **Cập nhật kernel và runtime:** áp dụng bản vá bảo mật theo chính sách, khởi động lại host khi cần để kernel mới thực sự được sử dụng.
2. **Giảm bề mặt tấn công:** tắt module, service và driver không cần thiết; hạn chế quyền truy cập kernel interface và thiết bị.
3. **Dùng cấu hình runtime an toàn:** giữ seccomp và LSM profile phù hợp, dùng user namespace/rootless khi khả thi, bỏ capability thừa và tránh privileged mode.
4. **Giới hạn tài nguyên:** đặt CPU, memory, PIDs và chính sách I/O/storage để giảm nguy cơ một workload ảnh hưởng workload khác.
5. **Kiểm soát image:** dùng image nguồn đáng tin cậy, quét lỗ hổng, ký và xác minh artifact theo quy trình, pin digest khi cần tính bất biến.
6. **Bảo vệ secret:** không nhúng credential vào image hoặc log; dùng cơ chế secret phù hợp và cấp quyền đọc tối thiểu.
7. **Giám sát:** thu thập log, metric, sự kiện runtime, thay đổi policy và dấu hiệu bất thường ở host cũng như container.
8. **Kiểm soát quyền quản trị:** giới hạn người được truy cập Docker socket, runtime socket, host namespace và quyền quản trị node.

Quét image không phát hiện mọi lỗ hổng kernel host; cập nhật kernel cũng không thay thế kiểm soát image và cấu hình container. Cần quản lý cả host, runtime, image, network và ứng dụng như một hệ thống thống nhất.

## 10. Checklist triển khai container an toàn

Trước khi đưa workload vào môi trường dùng chung, hãy kiểm tra:

- [ ] Image đến từ registry và pipeline đáng tin cậy; tag/digest được quản lý rõ ràng.
- [ ] Tiến trình chạy dưới UID/GID không đặc quyền nếu ứng dụng cho phép.
- [ ] Rootless hoặc user namespace được cân nhắc cho workload phù hợp.
- [ ] Không bật `--privileged` và không dùng host namespace nếu không có lý do được phê duyệt.
- [ ] Capabilities được giảm đến mức tối thiểu; không cấp `CAP_SYS_ADMIN` theo thói quen.
- [ ] Seccomp profile được bật; AppArmor hoặc SELinux được giữ hoạt động theo policy của host.
- [ ] Root filesystem được đặt read-only khi ứng dụng hỗ trợ; vùng ghi được mount riêng.
- [ ] Không mount Docker socket hoặc thư mục host nhạy cảm vào container không tin cậy.
- [ ] CPU, memory, PIDs và các giới hạn storage/I/O phù hợp đã được đặt.
- [ ] Secret được phân phối qua cơ chế phù hợp và không bị ghi vào image hoặc log.
- [ ] Kernel host, engine và runtime được cập nhật và giám sát.
- [ ] Mức độ cô lập phù hợp với độ tin cậy của workload và mô hình nhiều tenant.

Checklist này là điểm bắt đầu cho review cấu hình. Mỗi ứng dụng có yêu cầu riêng về port, volume, thiết bị, quyền file và hiệu năng; cần kiểm thử chức năng sau khi hardening để bảo đảm policy không chặn hoạt động hợp lệ.

## 11. Những nhầm lẫn thường gặp

### Namespace riêng đồng nghĩa kernel riêng

Namespace chỉ tạo góc nhìn riêng về một số tài nguyên. Mọi system call vẫn được xử lý bởi kernel host. Container Linux trên cùng host chia sẻ kernel.

### Cgroups là một sandbox bảo mật hoàn chỉnh

Cgroups chủ yếu theo dõi và giới hạn tài nguyên. Chúng không thay thế namespaces, capabilities, seccomp, LSM hoặc cập nhật kernel.

### Root trong container luôn là root trên host

Nếu không có user namespace remapping, UID 0 trong container có thể tương ứng UID 0 trên host trong một số cấu hình rootful. Khi dùng user namespace hoặc rootless, UID/GID có thể được ánh xạ sang danh tính không đặc quyền. Cần kiểm tra cấu hình thực tế thay vì giả định.

### Chỉ cần bỏ capability là container an toàn

Giảm capability là một lớp bảo vệ. Lỗ hổng kernel, syscall được phép, bind mount, socket quản trị, LSM policy, image độc hại và cấu hình host vẫn có thể tạo rủi ro.

### Container có resource limit thì không thể ảnh hưởng host

Giới hạn CPU, memory và PIDs giảm một số rủi ro cạn tài nguyên. Chúng không bao phủ mọi tài nguyên kernel, không ngăn khai thác kernel và không bảo vệ dữ liệu host được mount vào container.

### Máy ảo loại bỏ mọi rủi ro bảo mật

VM cung cấp kernel guest riêng và ranh giới hypervisor, nhưng vẫn có lỗ hổng guest kernel, hypervisor, thiết bị ảo và cấu hình mạng/lưu trữ. VM là một lớp cô lập bổ sung, không phải bảo đảm tuyệt đối.

## Tự kiểm tra

1. Vì sao hai container có PID namespace và network namespace riêng vẫn có thể cùng bị ảnh hưởng bởi một lỗ hổng kernel host?
2. Namespaces và cgroups khác nhau như thế nào về mục tiêu và phạm vi bảo vệ?
3. Vì sao `--privileged`, `--pid=host` và mount Docker socket làm tăng rủi ro?
4. Capabilities, seccomp và AppArmor/SELinux bổ sung những lớp bảo vệ nào?
5. Giới hạn CPU, memory và PIDs giúp giảm nguy cơ từ chối dịch vụ ra sao, và chúng không giải quyết được vấn đề gì?
6. Trong trường hợp nào nên cân nhắc VM hoặc microVM thay vì chỉ chạy container trên cùng host?
7. Hãy đề xuất cấu hình hardening tối thiểu cho một workload chỉ cần đọc cấu hình, ghi file tạm và lắng nghe trên một cổng không đặc quyền.

Khi hiểu tài nguyên kernel còn dùng chung và giới hạn của namespaces/cgroups, người học có thể thiết kế container theo nguyên tắc cấp quyền tối thiểu, kiểm soát tài nguyên và chọn ranh giới cô lập phù hợp với mức độ tin cậy của workload.
