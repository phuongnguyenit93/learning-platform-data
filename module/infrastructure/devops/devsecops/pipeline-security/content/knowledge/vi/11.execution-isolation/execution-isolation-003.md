# Giảm quyền root, capabilities và truy cập thiết bị

Runner CI/CD thường phải biên dịch mã, cài dependency, chạy test và đóng gói artifact. Những tác vụ này có thể cần ghi file, tạo tiến trình con hoặc sử dụng compiler, nhưng hiếm khi cần quyền quản trị toàn bộ máy chủ. Nếu job chạy bằng `root`, được cấp Linux capabilities rộng hoặc nhìn thấy thiết bị của host, một lỗi trong script hay dependency có thể trở thành đường chiếm quyền runner, đọc dữ liệu của job khác hoặc tác động đến kernel và phần cứng.

Nguyên tắc thiết kế là cấp đúng quyền cho đúng tác vụ: chạy tiến trình bằng UID/GID không đặc quyền; bỏ capabilities mặc định rồi chỉ thêm quyền thật sự cần; giới hạn syscall bằng seccomp và chính sách AppArmor/SELinux; chỉ cấp thiết bị theo allowlist; và tách các job cần quyền đặc biệt khỏi job xử lý mã chưa tin cậy. Một container không tự tạo ra ranh giới an toàn nếu nó vẫn chạy privileged, dùng host namespace hoặc có quyền điều khiển runtime.

## 1. Xác định quyền mà job thực sự cần

Trước khi chọn cấu hình runner, hãy mô tả thao tác của job. Một job lint thường chỉ cần đọc source và ghi file tạm. Job build có thể cần compiler, linker và cache riêng. Một số test tích hợp cần mở cổng mạng trong namespace của job. Chỉ một nhóm nhỏ tác vụ đặc biệt mới cần truy cập thiết bị như KVM, GPU hoặc USB.

Không suy ra nhu cầu đặc quyền từ việc công cụ báo lỗi khi chạy non-root. Lỗi có thể đến từ quyền sở hữu workspace sai, thư mục cache không ghi được, cổng mạng bị giới hạn hoặc một thao tác đang dựa vào cấu hình host không phù hợp. Hãy xác định syscall, file, socket, capability hoặc thiết bị cụ thể gây lỗi rồi cấp quyền hẹp nhất cần thiết.

| Loại job | Quyền thường cần | Quyền cần tránh mặc định |
|---|---|---|
| Lint, unit test, static analysis | Đọc source, chạy tiến trình, ghi workspace và `/tmp` riêng | Root, host mount, device, Docker socket |
| Build ứng dụng | Compiler, linker, ghi output/cache riêng, tải dependency theo allowlist | `--privileged`, `CAP_SYS_ADMIN`, host network |
| Build container image | Builder cô lập, quyền ghi artifact/registry theo phạm vi | Điều khiển Docker daemon của host từ job không tin cậy |
| Integration test | Network namespace riêng, cổng và service test được giới hạn | `CAP_NET_ADMIN` hoặc host network nếu không thật sự cần |
| Kiểm thử phần cứng | Thiết bị cụ thể được phê duyệt và runner riêng | Truy cập toàn bộ `/dev`, thiết bị block hoặc thiết bị quản trị host |
| Ký và phát hành | Danh tính ký hoặc credential ngắn hạn cho đúng artifact | Private key có thể đọc được từ workspace hoặc quyền root trên runner dùng chung |

Đánh giá theo job và theo từng step khi nền tảng hỗ trợ. Một workflow có thể chứa bước kiểm thử không tin cậy và bước phát hành có quyền cao; không nên để chúng chia sẻ cùng một môi trường thực thi hoặc cùng quyền hệ điều hành.

## 2. Vì sao chạy container bằng root làm tăng rủi ro

Trong container, UID `0` thường được gọi là root. Nếu container dùng user namespace riêng, UID root bên trong có thể được ánh xạ thành UID không đặc quyền trên host. Nếu không có user namespace hoặc cấu hình ánh xạ phù hợp, root trong container có thể có quyền đáng kể đối với tài nguyên host mà container được cấp. Dù có user namespace, tiến trình vẫn dùng chung kernel với host trong mô hình container thông thường.

Root trong container có thể làm tăng khả năng:

- Thay đổi quyền file hoặc sở hữu file trong các volume được mount.
- Tạo file đặc biệt hoặc thay đổi cấu hình bên trong vùng filesystem được cấp.
- Dùng capabilities để thực hiện thao tác hệ thống mà tiến trình thường không được phép.
- Tác động đến tiến trình hoặc namespace khác nếu cấu hình container mở rộng quyền.
- Khai thác lỗi kernel hoặc runtime với bề mặt tấn công lớn hơn.
- Làm nhiễm cache, workspace dùng chung hoặc artifact trung gian.

Chạy non-root không thay thế việc cách ly. Một tiến trình UID thường vẫn có thể đọc mọi file mà quyền filesystem cho phép, gửi dữ liệu qua network được cấp hoặc khai thác lỗ hổng ứng dụng. Vì vậy, cần kết hợp non-root với filesystem riêng, quyền mount tối thiểu, network egress hạn chế, seccomp, LSM và runner tạm thời.

## 3. Chạy bằng UID/GID không đặc quyền

Đặt UID/GID riêng cho tiến trình job. User này chỉ nên có quyền đọc source được checkout, ghi workspace của job, dùng thư mục tạm và chạy toolchain được phê duyệt. Không thêm user vào các nhóm quản trị host hoặc nhóm có quyền truy cập Docker socket, thiết bị block, thiết bị debug hay credential của runner agent.

Các thực hành nên áp dụng:

- Tạo user job riêng, không dùng tài khoản quản trị hoặc tài khoản chạy runner agent.
- Chỉ cấp quyền sở hữu/ghi cho workspace và cache thuộc job đó.
- Giữ thư mục hệ thống, cấu hình host và credential directory ở chế độ chỉ đọc hoặc không mount vào job.
- Không cho phép job tự đổi UID/GID hoặc nâng quyền qua setuid binary nếu không cần.
- Kiểm tra supplementary groups; một UID không đặc quyền nhưng thuộc nhóm `docker`, `disk` hoặc nhóm thiết bị vẫn có thể có quyền rất lớn.
- Dùng workspace mới cho mỗi job và loại bỏ dữ liệu theo vòng đời runner.

Ví dụ kiểm tra danh tính tiến trình:

```sh
id
id -u
id -g
```

Trong container hoặc VM, kết quả cần khớp với user dự kiến. Không chỉ nhìn tên user trong Dockerfile: runtime có thể ghi đè bằng `--user`, Kubernetes `runAsUser` hoặc cấu hình runner khác. Hãy xác minh danh tính thật ở lúc job chạy.

## 4. User namespace và rootless container

User namespace cho phép ánh xạ UID/GID bên trong namespace sang UID/GID khác trên host. Root trong user namespace có thể quản trị một số tài nguyên thuộc namespace của nó mà không có quyền root tương ứng trên host. Cơ chế này giúp giảm tác động của một số thao tác, nhưng không biến container thành VM và không loại bỏ rủi ro từ kernel dùng chung.

Rootless container runtime chạy daemon hoặc container dưới tài khoản người dùng không đặc quyền, tránh yêu cầu daemon có quyền root trên host. Rootless mode có thể giảm hậu quả khi job điều khiển runtime, nhưng vẫn cần kiểm soát filesystem, network, cgroup, device và quyền của user host. Khả năng sử dụng thiết bị, network hoặc một số tính năng kernel có thể bị giới hạn tùy hệ điều hành và cấu hình.

Khi áp dụng:

- Bật user namespace remapping hoặc rootless mode theo hướng dẫn của runtime.
- Xác minh UID/GID mapping và quyền trên bind mount; tránh tạo workspace mà user job có thể ghi ra vùng host không dự kiến.
- Không cấp cho user runner quyền truy cập socket daemon rootful khác.
- Kiểm tra runtime có fallback sang chế độ đặc quyền khi cấu hình rootless thất bại hay không.
- Dùng runner/VM tạm thời cho mã không tin cậy và vá kernel/runtime thường xuyên.

Rootless mode là một lớp giảm quyền. Nếu job cần thiết bị phần cứng hoặc thao tác kernel, hãy đánh giá riêng cách cấp thiết bị và tác động của quyền đó thay vì bật privileged mode để vượt qua giới hạn.

## 5. Linux capabilities là gì

Linux capabilities chia một số quyền quản trị truyền thống của root thành các quyền nhỏ hơn. Thay vì cấp toàn bộ quyền của root, runtime có thể cấp một tập capabilities cụ thể cho tiến trình. Ví dụ, `CAP_NET_BIND_SERVICE` cho phép bind cổng đặc quyền; `CAP_CHOWN` cho phép thay đổi owner của file; `CAP_NET_RAW` liên quan đến socket raw.

Capabilities không phải là danh sách quyền ứng dụng tùy ý. Chúng là cơ chế kernel, có thể tương tác với user namespace, file capabilities, bounding set, ambient set và cơ chế thực thi khác. Việc một capability xuất hiện trong container config không có nghĩa nó luôn hoạt động trong mọi namespace hoặc mọi kernel. Cần xác minh quyền hiệu lực của tiến trình tại runtime.

Các nhóm quyền cần chú ý:

| Capability | Tác động khái quát | Cách xử lý trong job CI |
|---|---|---|
| `CAP_SYS_ADMIN` | Bao phủ nhiều thao tác quản trị namespace, mount và hệ thống | Tránh cấp; thường là dấu hiệu cấu hình cần thiết kế lại |
| `CAP_SYS_MODULE` | Nạp/gỡ kernel module | Không cấp cho job build/test thông thường |
| `CAP_SYS_RAWIO` | Một số thao tác I/O thô với thiết bị | Không cấp cho mã không tin cậy |
| `CAP_SYS_PTRACE` | Debug/trace tiến trình ngoài phạm vi thông thường | Không cấp nếu job không có nhu cầu debug được phê duyệt |
| `CAP_NET_ADMIN` | Thay đổi cấu hình network trong namespace được phép | Chỉ cấp cho job network chuyên biệt và đã cách ly |
| `CAP_NET_RAW` | Tạo socket raw/packet trong phạm vi được phép | Tắt nếu không cần ping hoặc công cụ chẩn đoán tương ứng |
| `CAP_MKNOD` | Tạo device node trong điều kiện kernel cho phép | Thường không cần; không dùng để thay thế policy thiết bị |
| `CAP_DAC_OVERRIDE` / `CAP_DAC_READ_SEARCH` | Bỏ qua một số kiểm tra quyền file | Không cấp cho job thông thường |
| `CAP_SETUID` / `CAP_SETGID` | Thay đổi UID/GID tiến trình | Tránh để job tự chuyển sang danh tính khác |
| `CAP_SYS_CHROOT` | Thay đổi root directory của tiến trình | Không cấp trừ khi runtime/tool đã được đánh giá |

Danh sách này không bao quát mọi capability. Hãy kiểm tra tài liệu kernel và runtime cho phiên bản đang dùng, đồng thời xem cả file capabilities trên binary và quyền được thêm từ cấu hình host.

## 6. Bỏ capabilities mặc định rồi chỉ thêm quyền cần thiết

Một mẫu cấu hình dễ review là drop toàn bộ capabilities rồi chỉ add lại quyền được chứng minh là cần. Điều này giảm nguy cơ một image hoặc runtime kế thừa tập quyền mặc định rộng hơn yêu cầu của job.

Ví dụ Docker:

```sh
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --pids-limit 256 \
  --memory 4g \
  --cpus 2 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=512m \
  --mount type=bind,src="$JOB_WORKSPACE",dst=/workspace,rw \
  ci-job@sha256:APPROVED_DIGEST
```

Mẫu này chạy non-root, bỏ capabilities, ngăn nâng quyền qua một số cơ chế thực thi, dùng root filesystem chỉ đọc và giới hạn tài nguyên. Cần bảo đảm `$JOB_WORKSPACE` là thư mục riêng của job, image được ghim theo digest và các đường network/device được kiểm soát ở runtime. `no-new-privileges` không thu hồi quyền đã có; nó ngăn tiến trình có được quyền mới qua một số cơ chế như setuid hoặc file capabilities.

Nếu một công cụ thật sự cần capability, hãy thêm đúng capability đó và ghi rõ lý do, owner, phạm vi job cùng ngày xem xét lại. Không bật một tập capabilities lớn chỉ để làm cho một image cũ chạy được. Nếu công cụ cần quyền quản trị sâu, cân nhắc chạy nó trong VM/builder chuyên dụng.

## 7. Không dùng privileged mode để sửa lỗi build

`--privileged` của Docker hoặc `privileged: true` trong Kubernetes làm giảm mạnh các ranh giới bảo vệ. Tùy runtime, chế độ này có thể cấp nhiều capabilities, mở quyền thiết bị và nới lỏng các hạn chế mặc định. Nó thường biến một job container thành tiến trình có khả năng tác động sâu đến host.

Không dùng privileged mode cho lint, unit test, build ứng dụng hoặc scan dependency thông thường. Khi một công cụ yêu cầu privileged mode, hãy hỏi:

1. Nó cần syscall, capability, mount hay device nào cụ thể?
2. Có thể thay bằng rootless mode, user namespace, API hẹp hoặc builder từ xa không?
3. Có thể chạy trong VM tạm thời riêng thay vì container dùng chung kernel không?
4. Có thể tách tác vụ đặc quyền khỏi job chạy mã pull request không?
5. Quyền đó có bị giới hạn theo thời gian và bị thu hồi sau job không?

Nếu privileged mode là yêu cầu không thể tránh, chỉ dùng trên runner chuyên dụng, ephemeral, không chạy mã không tin cậy, không chia sẻ host với job khác và có network/identity giới hạn. Ngoại lệ cần được chủ sở hữu nền tảng và bảo mật phê duyệt theo quy trình của tổ chức.

## 8. Giới hạn syscall bằng seccomp và chính sách LSM

Capabilities kiểm soát một số quyền kernel; seccomp giới hạn syscall mà tiến trình được phép gọi. AppArmor và SELinux bổ sung kiểm soát truy cập bắt buộc trên file, process, socket và tài nguyên khác. Các lớp này có mục tiêu khác nhau và nên được kết hợp.

- **Seccomp:** giảm bề mặt syscall bằng cách cho phép tập syscall cần thiết và từ chối hoặc ghi nhận các syscall khác. Ưu tiên profile mặc định được runtime duy trì hoặc profile đã kiểm thử cho workload.
- **AppArmor:** giới hạn hành vi tiến trình theo profile, ví dụ đường dẫn file, quyền thực thi và khả năng truy cập tài nguyên.
- **SELinux:** áp dụng nhãn và policy để giới hạn tương tác giữa process, file, port và đối tượng hệ thống.
- **no-new-privileges:** ngăn tiến trình nhận thêm quyền qua một số đường nâng quyền khi thực thi file.

Không tắt seccomp, AppArmor hoặc SELinux trên toàn host chỉ vì một test gặp lỗi. Nếu cần điều chỉnh, xác định syscall hoặc quyền cụ thể, cập nhật profile hẹp và kiểm thử lại. Profile quá rộng hoặc chạy ở chế độ permissive lâu dài có thể làm mất hiệu quả kiểm soát.

## 9. Phân biệt quyền truy cập thiết bị với quyền tạo device node

Linux biểu diễn nhiều thiết bị dưới dạng file trong `/dev`. Có hai vấn đề riêng:

- **Device node có hiện diện và được mount vào môi trường job hay không?**
- **Tiến trình có quyền mở và thao tác với device node đó hay không?**

Chỉ tạo một file node bằng `mknod` không nhất thiết cấp quyền sử dụng thiết bị. Kernel và runtime còn có thể kiểm tra quyền truy cập, device cgroup hoặc cơ chế lọc tương đương. Ngược lại, nếu thiết bị host được đưa vào container và chính sách cho phép truy cập, tiến trình có thể gọi ioctl hoặc giao tiếp với driver, mở rộng bề mặt tấn công ngoài filesystem thông thường.

Không mount toàn bộ `/dev` của host vào job. Hãy cấp danh sách thiết bị cụ thể, với quyền đọc/ghi cần thiết và chỉ trong runner pool dành riêng. Không cấp thiết bị chỉ vì nó tồn tại trên host hoặc vì một image mặc định mong đợi nó.

## 10. Các loại thiết bị cần kiểm soát

Một số thiết bị thường xuất hiện trên runner:

| Thiết bị/nhóm | Mục đích thường gặp | Rủi ro và chính sách |
|---|---|---|
| `/dev/null`, `/dev/zero`, `/dev/random`, `/dev/urandom` | I/O cơ bản, nguồn dữ liệu giả hoặc ngẫu nhiên | Cấp các thiết bị chuẩn mà runtime cần; không suy rộng sang toàn bộ `/dev` |
| `/dev/tty`, pseudo-terminal | Tương tác terminal | Chỉ cấp TTY riêng của container/job; tránh truy cập terminal host |
| `/dev/kvm` | Tăng tốc máy ảo hoặc test cần virtualization | Chỉ cấp cho job cần chạy VM, trên runner riêng và có quyền hạn chế |
| `/dev/dri/renderD*`, `/dev/nvidia*` | GPU compute hoặc render | Chỉ cấp GPU đã phân bổ, giới hạn device và nhóm; không cấp quyền quản trị driver |
| `/dev/fuse` | Filesystem userspace | Chỉ cấp cho tác vụ cần FUSE; đánh giá capability và profile bổ sung |
| `/dev/bus/usb/*` | Kiểm thử hoặc nạp firmware thiết bị USB | Giới hạn đúng thiết bị/port, dùng runner vật lý riêng và kiểm soát reset |
| Thiết bị block như `/dev/sd*`, `/dev/nvme*` | Truy cập ổ đĩa hoặc volume | Không cấp cho job build thông thường; có thể đọc/ghi dữ liệu host hoặc volume khác |
| Thiết bị debug/kernel như `/dev/mem`, `/dev/kmsg` | Chẩn đoán hệ thống đặc quyền | Không cấp cho job không tin cậy; có thể tiết lộ hoặc thay đổi trạng thái host |

Danh sách trên chỉ là ví dụ. Tên thiết bị và cách phân bổ phụ thuộc kernel, driver, runtime và nền tảng. Hãy kiểm tra major/minor number, quyền file, nhóm sở hữu và policy device controller thay vì chỉ dựa vào tên hiển thị.

## 11. Device cgroup và allowlist thiết bị

Container runtime có thể dùng device controller để giới hạn thiết bị mà container được phép mở. Trên cgroup v1, device controller cung cấp quy tắc cho thiết bị theo loại, major/minor và quyền `r`, `w`, `m`. Trên cgroup v2, việc kiểm soát thiết bị thường được triển khai qua chương trình BPF gắn với cgroup thay vì một file controller đơn giản như v1.

Hãy dùng cấu hình do runtime/orchestrator hỗ trợ để khai báo allowlist. Không tự sửa cgroup host từ job. Khi cấp thiết bị, giới hạn:

- Loại thiết bị và major/minor hoặc định danh mà nền tảng hỗ trợ.
- Quyền đọc, ghi và tạo node; chỉ cấp quyền cần thiết.
- Đường dẫn device node được đưa vào container.
- Nhóm sở hữu và mode của node trong môi trường job.
- Thời gian cấp quyền và job/runner được phép nhận thiết bị.

Device cgroup không thay thế DAC permission, namespace, seccomp hoặc LSM. Việc mở thiết bị còn có thể phụ thuộc driver và ioctl. Một container nhìn thấy node nhưng không có quyền mở có thể thất bại; một container có quyền mở vẫn cần giới hạn những thao tác mà driver cho phép.

## 12. Cấp GPU, KVM và thiết bị chuyên dụng theo job

Một số pipeline cần thiết bị thật để test hiệu năng, biên dịch có tăng tốc, kiểm thử firmware hoặc chạy máy ảo. Những job này nên được xếp vào runner pool riêng, có lịch phân bổ thiết bị và quyền được giới hạn.

Với GPU:

- Dùng cơ chế device plugin hoặc cơ chế phân bổ GPU được nền tảng hỗ trợ.
- Chỉ cấp số lượng và loại GPU cần cho job; không mount toàn bộ `/dev` hoặc driver host tùy ý.
- Giới hạn quyền nhóm và device node; không cấp `CAP_SYS_ADMIN` chỉ để truy cập GPU nếu driver/runtime không yêu cầu và chưa được đánh giá.
- Giữ job GPU tách khỏi job xử lý pull request không tin cậy.
- Làm sạch bộ nhớ, workspace và trạng thái thiết bị theo khả năng của nền tảng sau job.

Với KVM hoặc USB, chỉ cấp thiết bị cụ thể trên runner chuyên dụng. Job chạy VM lồng nhau hoặc nạp firmware có thể tác động đến kernel interface, thiết bị vật lý và dữ liệu của máy. Nên dùng runner tạm thời hoặc reset thiết bị giữa các job; không tái sử dụng một thiết bị đã tiếp xúc với mã không tin cậy mà chưa có bước làm sạch đáng tin.

## 13. Ví dụ Docker cấp thiết bị có giới hạn

Nếu một job thực sự cần KVM, runtime có thể cấp riêng device node thay vì bật privileged mode:

```sh
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --device=/dev/kvm:/dev/kvm:rw \
  --pids-limit 256 \
  --memory 8g \
  --mount type=bind,src="$JOB_WORKSPACE",dst=/workspace,rw \
  vm-test@sha256:APPROVED_DIGEST
```

Ví dụ này chỉ minh họa việc cấp một device cụ thể. Nó không có nghĩa mọi runner đều nên cấp `/dev/kvm`; host cần có KVM, user trong container cần quyền phù hợp và runtime phải áp dụng device access policy. Cần xác minh quyền ioctl, kernel, runner pool và cách làm sạch. Nếu job không cần KVM, bỏ hoàn toàn tùy chọn `--device`.

## 14. Ví dụ Kubernetes SecurityContext và thiết bị

Với job thông thường, Pod nên chạy non-root, không cho phép nâng quyền, drop capabilities, dùng seccomp và không gắn hostPath. Ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ci-build-job
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  containers:
    - name: build
      image: build-image@sha256:APPROVED_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: "1"
          memory: 1Gi
        limits:
          cpu: "2"
          memory: 4Gi
```

Kubernetes không có trường `devices` chung trong Pod spec để tùy ý map mọi host device. Với phần cứng như GPU, dùng device plugin hoặc cơ chế phân bổ thiết bị được runtime hỗ trợ; khai báo resource limit theo tài nguyên plugin cung cấp. Không dùng `hostPath: /dev` hoặc `privileged: true` như cách thay thế device allocation. Nếu workload cần thiết bị đặc biệt, đặt nó trong namespace/node pool riêng và áp dụng admission policy để chỉ workload được phê duyệt mới có thể yêu cầu.

Các trường trong ví dụ cần được kiểm tra theo phiên bản Kubernetes, admission controller và cấu hình cluster. `runAsNonRoot` cần image có user phù hợp; workspace ghi được phải được mount riêng với quyền sở hữu đúng. Pod security context không thay thế node hardening hoặc chính sách thiết bị ở runtime.

## 15. Xây dựng container image mà không cần quyền root trên host

Build image thường là lý do phổ biến khiến job được cấp Docker socket hoặc chạy privileged. Điều này có thể trao quyền điều khiển host cho mã trong pipeline. Hãy cân nhắc builder được thiết kế cho rootless hoặc dịch vụ build từ xa có ranh giới riêng.

Các lựa chọn cần đánh giá:

- **Rootless BuildKit/Buildah:** chạy builder dưới user không đặc quyền, với giới hạn filesystem, network và cache phù hợp.
- **Remote builder cô lập:** job gửi source hoặc build context đến builder tạm thời, không nhận quyền điều khiển daemon của runner.
- **VM builder riêng:** mỗi build chạy trong VM tạm thời có quyền và network riêng.
- **Build service được quản lý:** sử dụng dịch vụ có kiểm soát danh tính, provenance, cache và quyền truy cập.

Dù chọn cách nào, builder vẫn thực thi Dockerfile hoặc build script có thể do repository điều khiển. Hãy coi build definition là mã cần review; giới hạn secret, egress và quyền truy cập registry; không chia sẻ cache có thể bị job không tin cậy đầu độc; và gắn output với commit, workflow cùng digest.

Không dùng `CAP_SYS_ADMIN` hoặc privileged mode chỉ vì một builder không hoạt động ở chế độ hiện tại. Xác định tính năng kernel cụ thể mà builder cần và chọn runner/VM phù hợp. Nếu cần builder có quyền cao, không chạy build từ fork hoặc pull request không tin cậy trên cùng host.

## 16. Tách quyền đặc biệt khỏi job không tin cậy

Nếu một quy trình thật sự cần root, capability hoặc thiết bị, hãy đặt nó trong một job riêng có điều kiện trigger chặt. Job kiểm tra pull request chỉ tạo báo cáo; job đặc quyền chạy sau khi mã đã qua review, commit đã vào nhánh bảo vệ và các gate cần thiết đã đạt.

Một pipeline có thể chia như sau:

```text
Untrusted validation job
  - ephemeral runner
  - non-root, cap-drop ALL
  - no host devices, no host socket, no production secret
  - limited network egress

Protected build job
  - verified commit from protected ref
  - isolated builder and per-job workspace
  - only required build permissions

Hardware integration job (when required)
  - dedicated device runner pool
  - explicit device allocation and time limit
  - no shared state with untrusted PR jobs
  - reset/cleanup device after execution

Release/deploy job
  - separate identity and runner boundary
  - verified artifact digest and provenance
  - approval and environment-scoped permission
```

Không truyền workspace có thể ghi từ job không tin cậy sang job đặc quyền rồi thực thi trực tiếp script trong đó. Hãy truyền artifact qua kho có kiểm soát, xác minh digest/provenance và chỉ sử dụng đúng file đã được phê duyệt. Job đặc quyền cần checkout lại commit tin cậy hoặc nhận artifact bất biến đã xác minh.

## 17. Kiểm tra quyền hiệu lực của container và thiết bị

Đọc cấu hình YAML hoặc Docker command chỉ cho biết ý định. Runtime có thể bổ sung quyền từ image, daemon, admission controller, device plugin hoặc cấu hình host. Cần kiểm tra trạng thái thực tế trong job và trên runner quản trị.

Trong container, có thể kiểm tra các thông tin không nhạy cảm sau:

```sh
id
grep -E '^(CapInh|CapPrm|CapEff|CapBnd|NoNewPrivs|Seccomp):' /proc/self/status
find /dev -maxdepth 1 -type c -o -type b
```

Các trường `Cap*` biểu diễn capability sets ở dạng bitmask; cần giải mã bằng công cụ phù hợp để biết quyền cụ thể. `NoNewPrivs` cho biết trạng thái cờ no-new-privileges và `Seccomp` cho biết trạng thái seccomp cơ bản, không chứng minh profile có đúng nội dung mong muốn. Danh sách `/dev` cho biết node nhìn thấy, không chứng minh node mở được hay thao tác nào được phép.

Ở phía quản trị, kiểm tra cấu hình container/pod, mount, user namespace, capabilities, seccomp profile, LSM, device rules, supplementary groups và runner pool. Dùng test canary không có quyền thật để xác minh job không thể mở device hoặc truy cập tài nguyên host ngoài allowlist. Không thử đọc hoặc ghi thiết bị nhạy cảm trên host production để chứng minh policy.

## 18. Các lỗi cấu hình thường gặp

| Lỗi | Tác động | Cách khắc phục |
|---|---|---|
| Chạy mọi job bằng root | Mã build có quyền rộng trên filesystem và bề mặt kernel | Dùng UID/GID riêng và quyền workspace tối thiểu |
| Thêm `--privileged` để sửa lỗi | Mở rộng capabilities, thiết bị và quyền host | Xác định capability/device cụ thể hoặc chuyển sang builder/VM riêng |
| Chỉ bỏ root nhưng giữ nhóm `docker` | Job vẫn có thể điều khiển daemon có quyền cao | Gỡ quyền socket và dùng builder tách biệt |
| Drop capabilities nhưng mount host `/dev` | Job vẫn nhìn thấy nhiều thiết bị và có thể được runtime cấp quyền mở | Không mount toàn bộ `/dev`; dùng device allowlist |
| Cấp `CAP_SYS_ADMIN` cho tiện | Tăng mạnh khả năng thao tác hệ thống và namespace | Tránh capability này; phân tích thao tác cần thiết và cô lập VM nếu cần |
| Chỉ ẩn device node mà không kiểm soát cgroup | Đường truy cập khác hoặc node được tạo lại có thể làm sai giả định | Kết hợp mount, DAC, device controller và kiểm tra runtime |
| Dùng hostPath hoặc host namespace trong Pod | Phá ranh giới giữa job và node | Cấm theo admission policy cho workload thông thường |
| Chia sẻ runner có thiết bị giữa PR và release | Mã không tin cậy có thể tiếp cận thiết bị hoặc trạng thái còn lại | Tách pool, dùng runner ephemeral và reset thiết bị |
| Dùng image build có file setuid hoặc file capability không cần | Có thể tạo đường nâng quyền trong container | Quét image, loại binary không cần và bật no-new-privileges |

## 19. Xử lý khi job cần quyền vượt chuẩn

Khi job không thể chạy với cấu hình mặc định, không mở rộng quyền trực tiếp trên runner dùng chung. Ghi nhận nhu cầu, xác định tài nguyên cần truy cập và đánh giá tác động. Nếu yêu cầu là hợp lệ, tạo runner pool hoặc profile riêng có owner, điều kiện trigger và thời hạn xem xét.

Hồ sơ ngoại lệ nên có:

- Repository, workflow và loại job được phép sử dụng.
- UID/GID, capability, syscall, mount hoặc thiết bị cụ thể cần cấp.
- Lý do kỹ thuật và bằng chứng không có phương án ít quyền hơn.
- Runner pool, network, identity và secret được phép sử dụng.
- Điều kiện không cho phép mã pull request ngoài chạy trên pool đó.
- Thời hạn, người phê duyệt và lịch rà soát.
- Kiểm tra sau job: cleanup workspace, cache, device state và credential.

Nếu job chỉ cần thao tác trong môi trường thử nghiệm, ưu tiên VM tạm thời hoặc thiết bị test chuyên dụng. Không cấp quyền tương tự cho mọi job chỉ để tránh phải duy trì một pool riêng.

## 20. Ứng phó khi phát hiện container/job có quyền quá mức

Nếu phát hiện job không tin cậy đã chạy root, privileged, có capability nguy hiểm hoặc truy cập thiết bị host, hãy đánh giá khả năng quyền đó đã bị sử dụng. Cô lập runner khỏi scheduler, xác định các job cùng host và thu hồi credential có thể đã tiếp cận.

Quy trình xử lý:

1. Ghi nhận runner ID, image digest, workflow/run ID, thời điểm và cấu hình runtime.
2. Ngăn job mới chạy trên runner/pool; cô lập máy nếu có dấu hiệu truy cập host hoặc kernel.
3. Xác định capabilities, mount, namespace, socket và device thực tế được cấp.
4. Kiểm tra log kernel, runtime, cloud, registry và dịch vụ đích để tìm hành vi bất thường.
5. Xác định artifact/cache/workspace có thể bị thay đổi hoặc đầu độc.
6. Thu hồi credential có khả năng bị lộ; đánh giá host identity và runner agent token.
7. Tái tạo runner từ image sạch với cấu hình least privilege; không chỉ sửa tại chỗ nếu tính toàn vẹn host không còn chắc chắn.
8. Kiểm thử lại bằng canary job và chỉ mở pool khi quyền hiệu lực khớp policy.

Nếu job truy cập thiết bị vật lý, đánh giá trạng thái thiết bị và khả năng dữ liệu còn sót. Nếu có khả năng ghi vào block device, firmware hoặc thiết bị dùng chung, cần kiểm tra tính toàn vẹn của host và thiết bị trước khi đưa trở lại pool.

## 21. Checklist hardening quyền root, capabilities và thiết bị

Trước khi đưa runner vào sử dụng, hãy xác nhận:

- [ ] Job chạy bằng UID/GID không đặc quyền và không thuộc nhóm quản trị host.
- [ ] Workspace, cache và thư mục tạm được cấp riêng với quyền sở hữu đúng.
- [ ] User namespace hoặc rootless mode được dùng khi phù hợp và mapping đã được kiểm tra.
- [ ] Capabilities được drop mặc định; chỉ add lại quyền có lý do và owner.
- [ ] Không dùng privileged mode cho job thông thường.
- [ ] `no-new-privileges` được bật khi tương thích với workload.
- [ ] Seccomp và AppArmor/SELinux được bật theo profile đã kiểm thử.
- [ ] Root filesystem read-only nếu có thể; chỉ mount vùng ghi cần thiết.
- [ ] Không mount Docker/containerd socket hoặc socket quản trị host vào job không tin cậy.
- [ ] Không mount toàn bộ `/dev`; device node được cấp theo allowlist và thời gian.
- [ ] Device controller, quyền file, nhóm sở hữu và mount policy được kiểm tra cùng nhau.
- [ ] Job cần GPU/KVM/USB chạy trên pool riêng, không dùng chung với PR không tin cậy.
- [ ] Build image dùng builder rootless, remote hoặc VM riêng thay vì cấp quyền host rộng.
- [ ] Job không tin cậy và job đặc quyền không chia sẻ workspace, cache hoặc process.
- [ ] Quyền hiệu lực được kiểm tra từ runtime và có canary verification.
- [ ] Có owner, audit và runbook xử lý khi phát hiện quyền vượt chuẩn.

## 22. Nguyên tắc áp dụng

Hãy bắt đầu bằng UID/GID không đặc quyền, drop toàn bộ capabilities rồi chỉ cấp quyền cần thiết, giữ root filesystem ở chế độ chỉ đọc và giới hạn vùng ghi. Không dùng privileged mode hoặc capability quản trị rộng để khắc phục lỗi build. Seccomp cùng AppArmor/SELinux giúp thu hẹp bề mặt kernel và filesystem; user namespace/rootless mode giúp giảm quyền host nhưng không thay thế cách ly runner.

Thiết bị là một phần của ranh giới tin cậy. Không mount toàn bộ `/dev` hoặc thiết bị host vào job; chỉ phân bổ thiết bị cụ thể cho workflow đã được phê duyệt, qua device controller và quyền file phù hợp. Tách job phần cứng và job đặc quyền khỏi mã pull request chưa tin cậy, kiểm tra quyền thực tế ở runtime và hủy/reset môi trường sau khi hoàn tất. Cách tiếp cận này giới hạn tác động của mã build bị xâm nhập và bảo vệ runner, host cùng chuỗi cung ứng artifact.
