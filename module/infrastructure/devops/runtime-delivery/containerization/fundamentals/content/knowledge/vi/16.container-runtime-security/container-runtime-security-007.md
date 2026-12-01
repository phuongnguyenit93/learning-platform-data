# No-new-privileges và ngăn tiến trình tăng đặc quyền

## 1. Mục tiêu và phạm vi

Một container có thể chạy bằng user không phải root nhưng vẫn có nguy cơ tăng đặc quyền khi thực thi chương trình khác. Trên Linux, một executable có bit set-user-ID (setuid), set-group-ID (setgid) hoặc file capabilities có thể làm thay đổi credential hay tập capability của tiến trình sau lời gọi execve. Nếu workload có thể ghi file vào vị trí được thực thi hoặc gọi một chương trình có metadata đặc quyền, ranh giới giữa quyền hiện tại và quyền sau khi chạy executable có thể trở thành điểm tấn công.

Linux cung cấp cơ chế **no-new-privileges** để ngăn tiến trình nhận thêm đặc quyền thông qua các chuyển đổi đặc quyền khi thực thi chương trình mới. Docker và các runtime container có thể bật cơ chế này cho tiến trình trong container. Đây là một lớp bảo vệ hữu ích khi chạy ứng dụng với quyền tối thiểu.

Bài học thuộc chương **Bảo mật runtime và giảm quyền của container** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. No-new-privileges bổ sung một kiểm soát ở cấp tiến trình để giảm khả năng workload tăng quyền khi chạy executable khác.

Sau bài học, người học có thể:

- Giải thích cơ chế tăng đặc quyền qua setuid, setgid và file capabilities.
- Mô tả cờ Linux no_new_privs và tác động của nó khi gọi execve.
- Bật no-new-privileges bằng Docker CLI và Docker Compose.
- Cấu hình allowPrivilegeEscalation: false trong Kubernetes.
- Phân biệt no-new-privileges với drop capabilities, non-root user, seccomp và rootless container.
- Xác minh trạng thái qua /proc và cấu hình runtime.
- Nhận diện giới hạn của cơ chế và kết hợp nó với các kiểm soát bảo mật khác.

## 2. Vì sao tiến trình có thể tăng đặc quyền?

### 2.1. Credential của tiến trình Linux

Kernel duy trì thông tin credential cho mỗi tiến trình, bao gồm user ID, group ID và các tập Linux capabilities. Các thông tin này quyết định tiến trình có thể thực hiện những thao tác nào.

Một chương trình có thể bắt đầu bằng một UID/GID và tập capability nhất định. Khi thực thi executable khác qua execve, kernel có thể áp dụng quy tắc đặc biệt dựa trên metadata của file và trạng thái tiến trình.

Các cơ chế phổ biến gồm:

- **setuid bit:** executable có thể chạy với effective UID của chủ sở hữu file, thường gặp ở một số công cụ hệ thống.
- **setgid bit:** executable có thể chạy với effective GID của nhóm sở hữu file.
- **File capabilities:** file có thể mang capability để tiến trình nhận một số quyền kernel cụ thể khi thực thi.
- **Linux Security Modules (LSM):** các module như AppArmor, SELinux hoặc cơ chế bảo mật khác có thể áp dụng chính sách khi tiến trình thực thi file.

Những cơ chế này có mục đích hợp lệ trên hệ thống nhiều người dùng. Trong container, chúng cần được xem xét vì executable có thể được cung cấp bởi image, package hoặc dữ liệu được mount.

### 2.2. Ví dụ setuid

Một executable có bit setuid và thuộc sở hữu root có thể được hiển thị với ký tự s ở vị trí quyền thực thi của owner:

~~~text
-rwsr-xr-x 1 root root 12345 /usr/bin/example-tool
~~~

Khi một user thường thực thi file này, effective UID của tiến trình có thể chuyển thành UID của chủ sở hữu file nếu các điều kiện kernel cho phép. Điều đó giúp chương trình thực hiện một thao tác cần quyền cao hơn mà không phải chạy toàn bộ phiên làm việc của user bằng root.

Nếu chương trình setuid có lỗ hổng hoặc xử lý đầu vào không an toàn, kẻ tấn công có thể tìm cách sử dụng nó để đạt quyền cao hơn. Cơ chế no-new-privileges làm cho các chuyển đổi tăng quyền qua execve bị vô hiệu hóa đối với tiến trình đã bật cờ này.

### 2.3. File capabilities

Linux capabilities chia một phần quyền vốn gắn với root thành các quyền nhỏ hơn. File capability có thể được gắn lên executable, ví dụ cap_net_bind_service cho phép bind một số cổng đặc quyền mà không cần chạy toàn bộ chương trình bằng root.

Có thể xem file capability bằng:

~~~bash
getcap /usr/bin/example-tool
~~~

Ví dụ kết quả:

~~~text
/usr/bin/example-tool cap_net_bind_service=ep
~~~

Khi executable được chạy, kernel có thể tính toán lại capability set theo file metadata và credential của tiến trình. Điều này tạo ra một con đường tăng quyền cần được kiểm soát, đặc biệt khi container chứa nhiều binary hoặc package không cần thiết.

## 3. No-new-privileges là gì?

### 3.1. Ý nghĩa của cờ no_new_privs

Linux cung cấp cờ no_new_privs, được đặt bằng prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0). Khi cờ đã được bật, tiến trình cam kết rằng các lần execve tiếp theo sẽ không tạo ra một chuyển đổi làm tiến trình nhận thêm đặc quyền so với trạng thái trước đó.

Các hệ quả quan trọng:

- Kernel không áp dụng hiệu lực tăng quyền của setuid và setgid bit khi executable được thực thi.
- File capabilities không được dùng để cấp thêm capability cho tiến trình qua lần thực thi đó.
- Các chuyển đổi đặc quyền dựa trên execve bị giới hạn theo cam kết no-new-privileges.
- Một số thay đổi chính sách LSM qua exec không được phép làm nới lỏng ràng buộc bảo mật của tiến trình.

Cơ chế này không xóa quyền mà tiến trình đang có. Nếu tiến trình đã chạy bằng UID 0 hoặc đang giữ capability, bật no-new-privileges không tự động biến nó thành user thường và cũng không tự thu hồi các capability hiện hữu.

### 3.2. Cờ có tính một chiều

Khi no_new_privs được đặt thành 1:

- Tiến trình không thể xóa hoặc đặt lại cờ về 0.
- Cờ được kế thừa qua fork và clone bởi tiến trình/luồng con.
- Cờ được giữ nguyên qua execve.
- Cờ tồn tại trong suốt vòng đời của tiến trình đó.

Đây là thuộc tính quan trọng: một tiến trình không thể bật cờ trước khi chạy chương trình rồi tự tắt nó sau đó để lấy lại con đường tăng quyền qua executable.

Cờ này gắn với task/thread trong Linux. Nếu ứng dụng tự đặt cờ sau khi đã tạo nhiều thread, cần hiểu rằng việc đặt từ một thread không tự động thay đổi trạng thái của mọi thread đang tồn tại. Runtime container thường thiết lập no-new-privileges trước khi khởi chạy tiến trình ứng dụng để các tiến trình và thread được tạo sau đó kế thừa trạng thái bảo vệ.

### 3.3. Mô hình trước và sau khi bật

~~~mermaid
flowchart TD
    A["Ứng dụng chạy với credential hiện tại"] --> B{"no_new_privs đã bật?"}
    B -->|Chưa| C["execve executable"]
    C --> D["Kernel xét setuid/setgid/file capabilities"]
    D --> E["Có thể phát sinh chuyển đổi đặc quyền"]
    B -->|Đã bật| F["execve executable"]
    F --> G["Kernel không cấp đặc quyền mới qua file metadata"]
    G --> H["Tiến trình giữ mức quyền hiện tại hoặc thấp hơn"]
~~~

Sơ đồ thể hiện mục tiêu chính của cờ. Kết quả thực tế vẫn phụ thuộc credential, capability set, mount option, user namespace, LSM và chính sách runtime.

## 4. Linux API: PR_SET_NO_NEW_PRIVS

### 4.1. Đặt cờ bằng prctl

Chương trình Linux có thể bật cờ bằng prctl:

~~~c
#include <sys/prctl.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == -1) {
        perror("prctl(PR_SET_NO_NEW_PRIVS)");
        return EXIT_FAILURE;
    }

    puts("no_new_privs enabled");
    return EXIT_SUCCESS;
}
~~~

Tham số đầu tiên chọn thao tác PR_SET_NO_NEW_PRIVS; tham số tiếp theo đặt giá trị 1. Khi thành công, cờ không thể được tiến trình tắt trở lại.

Một chương trình có thể bật cờ trước khi thực thi một executable khác. Tiến trình mới được tạo qua execve sẽ tiếp tục chịu trạng thái no-new-privileges.

### 4.2. Đọc trạng thái qua /proc

Linux hiển thị trạng thái trong /proc/<pid>/status. Có thể kiểm tra tiến trình hiện tại:

~~~bash
grep '^NoNewPrivs:' /proc/self/status
~~~

Kết quả:

~~~text
NoNewPrivs: 1
~~~

Giá trị 1 nghĩa là cờ đã bật; 0 nghĩa là chưa bật. Có thể kiểm tra tiến trình khác nếu quyền truy cập /proc cho phép:

~~~bash
grep '^NoNewPrivs:' /proc/1234/status
~~~

PID 1234 chỉ là ví dụ. Trong container, PID được nhìn thấy phụ thuộc PID namespace; trên host, cần xác định PID host tương ứng với container process.

### 4.3. Kiểm tra từ host

Có thể tìm PID container bằng công cụ Docker rồi đọc trạng thái tiến trình trên host:

~~~bash
docker inspect --format '{{.State.Pid}}' api
~~~

Sau đó, trên Linux host:

~~~bash
grep '^NoNewPrivs:' /proc/<host-pid>/status
~~~

Thay <host-pid> bằng PID thực tế. Cách này hữu ích khi image không có shell hoặc lệnh grep. Đường dẫn /proc trên host cần quyền phù hợp và có thể chịu ảnh hưởng của procfs hidepid hoặc chính sách bảo mật.

## 5. Bật no-new-privileges bằng Docker CLI

### 5.1. Dùng security-opt

Docker cung cấp tùy chọn bảo mật:

~~~bash
docker run -d \
  --name api \
  --security-opt=no-new-privileges:true \
  --user 10001:10001 \
  registry.example.com/team/api:1.0
~~~

Ở đây:

- **--security-opt=no-new-privileges:true** yêu cầu runtime bật cờ no-new-privileges cho tiến trình container.
- **--user 10001:10001** chạy ứng dụng bằng UID/GID không phải root.
- Image được tham chiếu cần có khả năng chạy bằng user này, ví dụ thư mục dữ liệu và file cần thiết đã được cấp quyền phù hợp.

Hai tùy chọn bổ trợ nhau. Non-root user giảm quyền ban đầu; no-new-privileges hạn chế việc executable được gọi sau đó làm tăng quyền.

Có thể bật riêng no-new-privileges mà không thay đổi user, nhưng nếu container vẫn chạy bằng root thì tiến trình vẫn có quyền ban đầu rất lớn. Cần giảm quyền ban đầu cùng lúc.

### 5.2. Kiểm tra cấu hình Docker

Xem cấu hình security options của container:

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' api
~~~

Kết quả phản ánh tùy chọn cấu hình Docker. Để xác minh cờ kernel đã được áp dụng, kiểm tra NoNewPrivs trong /proc/<pid>/status. Hai cách kiểm tra trả lời hai câu hỏi khác nhau: Docker đã nhận cấu hình nào và tiến trình thực tế có cờ kernel nào.

### 5.3. Tạo container lab để xác minh

~~~bash
docker run --rm \
  --security-opt=no-new-privileges:true \
  alpine:3.21 \
  sh -c 'grep "^NoNewPrivs:" /proc/self/status'
~~~

Kết quả mong đợi trên Linux host/runtime hỗ trợ là:

~~~text
NoNewPrivs: 1
~~~

Image lab có sh và grep. Với distroless hoặc scratch, dùng host-side /proc hoặc một binary chẩn đoán được đóng gói riêng.

### 5.4. Khả năng hỗ trợ theo môi trường

No-new-privileges là tính năng của Linux kernel. Cần xác nhận Docker Engine, container runtime, kernel và nền tảng thực thi hỗ trợ tùy chọn này. Docker Desktop chạy Linux container trong một môi trường Linux ảo; trạng thái kernel được áp dụng bên trong môi trường đó. Không nên suy ra hành vi Linux trực tiếp từ Windows container hoặc một runtime không dùng Linux.

## 6. Cấu hình trong Docker Compose

### 6.1. Dùng security_opt

Compose hỗ trợ khai báo security option ở cấp service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    user: "10001:10001"
    security_opt:
      - no-new-privileges:true
~~~

Cấu hình này yêu cầu Compose chuyển security option đến runtime khi tạo container. Có thể kết hợp với các cấu hình khác như read-only root filesystem, cap_drop và giới hạn tài nguyên.

### 6.2. Ví dụ service nhiều lớp

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    user: "10001:10001"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    tmpfs:
      - /tmp
    pids_limit: 200
~~~

Ý nghĩa:

- user chạy tiến trình bằng UID/GID không phải root.
- read_only làm root filesystem của container ở chế độ chỉ đọc.
- no-new-privileges:true ngăn tiến trình tăng quyền qua exec.
- cap_drop: ALL loại bỏ Linux capabilities khỏi cấu hình container; chỉ thêm lại capability thật sự cần thiết nếu có lý do.
- tmpfs cung cấp vùng tạm có thể ghi cho ứng dụng.
- pids_limit giới hạn số task.

Đây là baseline minh họa, không phải cấu hình có thể áp dụng nguyên trạng cho mọi image. Một ứng dụng có thể cần ghi vào thư mục cụ thể, bind port hoặc dùng capability nhất định; cần thiết kế mount và quyền phù hợp thay vì bỏ các kiểm soát một cách tùy tiện.

### 6.3. Kiểm tra cấu hình Compose

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker inspect --format '{{json .HostConfig.SecurityOpt}}' "$(docker compose ps -q api)"
~~~

Sau khi container được tạo, kiểm tra NoNewPrivs trong /proc của tiến trình trên host hoặc từ trong container nếu image có công cụ. Không chỉ dựa vào việc YAML hợp lệ để kết luận kernel đã áp dụng cờ.

## 7. Kubernetes: allowPrivilegeEscalation

Kubernetes cung cấp trường allowPrivilegeEscalation trong securityContext của container. Đặt trường này thành false yêu cầu runtime bật no-new-privileges cho tiến trình container.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api
spec:
  containers:
    - name: api
      image: registry.example.com/team/api:1.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
~~~

Các trường có ý nghĩa riêng:

- runAsNonRoot: yêu cầu container chạy bằng user không phải root.
- runAsUser và runAsGroup: chỉ định UID/GID.
- allowPrivilegeEscalation: false: bật no-new-privileges cho tiến trình.
- capabilities.drop: ALL: loại bỏ capability được cấp theo cấu hình mặc định, sau đó chỉ thêm lại quyền cần thiết.
- seccompProfile: áp dụng profile lọc syscall.

Kubernetes luôn cho phép privilege escalation khi container được cấu hình privileged hoặc có capability CAP_SYS_ADMIN, theo quy tắc của trường này. Vì vậy, không nên kết hợp allowPrivilegeEscalation: false với cấu hình privileged hoặc quyền quản trị rộng rồi kỳ vọng vẫn có được ranh giới bảo vệ như mong muốn.

Khi dùng Deployment, đặt securityContext trong từng container của Pod template. Chính sách admission hoặc Pod Security Standards có thể yêu cầu trường này phải được đặt rõ ràng.

## 8. No-new-privileges và các lớp bảo mật khác

### 8.1. Không thay thế non-root user

No-new-privileges không tự chuyển UID 0 thành UID thường. Nếu tiến trình khởi chạy bằng root, nó vẫn có quyền root hiện tại trong phạm vi namespace và capability được cấp.

Nên cấu hình USER trong Dockerfile hoặc user khi chạy container:

~~~dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
WORKDIR /app
COPY --chown=app:app app /app/app
USER app
ENTRYPOINT ["/app/app"]
~~~

Sau đó bật no-new-privileges ở runtime. Dockerfile USER xác định user mặc định; runtime có thể ghi đè bằng --user. Cần xác minh quyền đọc/ghi của ứng dụng.

### 8.2. Không thay thế drop capabilities

Linux capabilities là các quyền kernel được chia nhỏ. no_new_privs ngăn tăng quyền qua execve, nhưng không tự xóa capability mà tiến trình đang giữ.

Docker có thể drop capability:

~~~bash
docker run -d \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --user 10001:10001 \
  registry.example.com/team/api:1.0
~~~

Nếu ứng dụng cần một capability, chỉ thêm lại capability cụ thể sau khi xác định rõ nhu cầu. Không dùng --privileged để khắc phục lỗi quyền thông thường.

### 8.3. Không thay thế seccomp

Seccomp lọc các system call mà tiến trình có thể gọi. No-new-privileges không tự chặn syscall và không phải syscall allowlist.

Một ứng dụng không có quyền cài seccomp filter theo mặc định có thể được phép cài filter khi đã đặt no-new-privileges, vì tiến trình đã cam kết không tăng đặc quyền qua exec. Đây là một lý do cơ chế này hữu ích cho sandbox và các chương trình muốn tự áp dụng seccomp.

Có thể kết hợp:

- No-new-privileges để ngăn tăng quyền qua executable.
- Seccomp để giới hạn syscall.
- AppArmor hoặc SELinux để giới hạn truy cập tài nguyên theo chính sách LSM.
- Drop capabilities để giảm quyền kernel ban đầu.
- Non-root user và user namespace để giảm quyền danh tính.

### 8.4. Không thay thế read-only filesystem và mount policy

Một tiến trình không tăng được đặc quyền vẫn có thể ghi vào mọi đường dẫn mà UID/GID và mount policy cho phép. Nếu ứng dụng có thể ghi executable hoặc script vào một thư mục được dùng về sau, cần kiểm soát quyền ghi, mount noexec khi phù hợp và quy trình cập nhật file.

Read-only root filesystem, volume mount riêng, quyền sở hữu file và nosuid trên filesystem là các lớp bảo vệ bổ sung. No-new-privileges không thay thế các thiết lập này.

### 8.5. Rootless và user namespace

Rootless Docker và user namespace ánh xạ UID/GID của container sang danh tính khác trên host, giúp giảm tác động khi tiến trình có UID 0 bên trong container. No-new-privileges tập trung vào việc ngăn tăng quyền khi thực thi executable.

Hai cơ chế có mục tiêu khác nhau và có thể bổ sung cho nhau. Một container rootless vẫn nên giảm capability, giới hạn syscall và bật no-new-privileges nếu workload tương thích.

## 9. Giới hạn và những điều no-new-privileges không làm

| Hiểu nhầm | Hành vi thực tế |
|---|---|
| Bật no-new-privileges sẽ biến root thành non-root | Không. UID/GID hiện tại không tự thay đổi |
| Cờ này xóa mọi Linux capability | Không. Capability hiện có không tự bị thu hồi |
| Mọi syscall nguy hiểm đều bị chặn | Không. Cần seccomp và các cơ chế khác |
| Container không thể bị xâm nhập | Không. Lỗ hổng ứng dụng vẫn có thể bị khai thác trong phạm vi quyền hiện tại |
| Không thể chạy executable setuid | Executable vẫn có thể chạy, nhưng setuid/setgid không tạo chuyển đổi tăng quyền qua execve |
| Không cần kiểm soát file permission | Vẫn cần kiểm soát quyền ghi, mount, file capabilities và nguồn executable |
| Cờ có thể tắt khi ứng dụng cần quyền cao | Không thể unset sau khi đã bật |
| Bật cờ sẽ sửa một cấu hình privileged | Không. Cần loại bỏ privileged và quyền quá rộng |

No-new-privileges làm giảm một con đường tăng quyền cụ thể. Nó không phải sandbox hoàn chỉnh và không bảo đảm tiến trình không thể khai thác lỗ hổng kernel, daemon đặc quyền hoặc socket quản trị được mount vào container.

## 10. Những tình huống cần lưu ý

### 10.1. Ứng dụng phụ thuộc executable setuid

Một số công cụ hệ thống có thể dựa vào setuid để thực hiện thao tác đặc quyền. Khi bật no-new-privileges, executable vẫn được gọi nhưng không nhận chuyển đổi effective UID/GID theo setuid bit. Ứng dụng có thể thất bại hoặc hoạt động khác với dự kiến.

Trước khi bật trên production, kiểm kê binary setuid/setgid và kiểm thử các luồng khởi động, xác thực, bind port hoặc thao tác hệ thống mà ứng dụng sử dụng.

### 10.2. Ứng dụng dựa vào file capabilities

Một binary có file capability có thể mất khả năng nhận capability đó qua exec khi no-new-privileges đã bật. Ví dụ ứng dụng trông đợi file capability để bind cổng thấp có thể không còn hoạt động theo cách cũ.

Hãy cấp capability ở cấp runtime một cách tường minh nếu thật sự cần, sau đó kiểm tra cách capability set được giữ và áp dụng. Không dựa vào file capability của executable như một cách âm thầm nâng quyền.

### 10.3. Tiến trình đã có quyền trước khi bật cờ

Nếu ứng dụng tự gọi prctl sau khi đã khởi động với quyền cao, cờ không thu hồi quyền hiện có. Tiến trình vẫn có thể thực hiện những thao tác mà credential và capability hiện tại cho phép.

Vì vậy, nên để runtime bật no-new-privileges trước khi chạy ứng dụng, đồng thời cấu hình user và capability tối thiểu ngay từ đầu.

### 10.4. Thread đã tồn tại trước khi đặt cờ

Cờ no-new-privileges là trạng thái của task. Nếu ứng dụng tự đặt cờ muộn trong một tiến trình đa luồng, các thread đã tồn tại cần được xem xét riêng. Cách triển khai container phổ biến là runtime đặt cờ trước khi exec tiến trình ứng dụng, giúp toàn bộ cây tiến trình được tạo sau đó kế thừa trạng thái.

## 11. Kiểm tra binary setuid và file capabilities

### 11.1. Liệt kê setuid/setgid executable

Trên Linux host hoặc image có công cụ find:

~~~bash
find / -xdev -type f -perm /6000 -print 2>/dev/null
~~~

Lệnh tìm file có setuid hoặc setgid bit trong filesystem được quét. Kết quả có thể khác giữa image và host; mount riêng, procfs, sysfs hoặc filesystem khác có thể không được quét do -xdev.

Không nên xóa setuid/setgid bit hàng loạt mà chưa hiểu vai trò của file. Một số package cần chúng cho hành vi hệ thống hợp lệ; hãy loại bỏ package hoặc quyền không cần thiết theo cách được hỗ trợ.

### 11.2. Liệt kê file capabilities

~~~bash
getcap -r / 2>/dev/null
~~~

getcap thuộc package libcap hoặc công cụ tương ứng, có thể không có trong image tối giản. Kết quả giúp xác định executable nào được gắn capability.

Cần kiểm tra cả image layer, volume được mount và filesystem runtime nếu workload có thể thực thi file từ các nguồn đó.

### 11.3. Xác minh trạng thái tiến trình

~~~bash
grep -E '^(Uid|Gid|CapInh|CapPrm|CapEff|CapBnd|NoNewPrivs):' /proc/self/status
~~~

Các trường:

- Uid, Gid: real/effective/saved/filesystem IDs.
- CapInh: inherited capability set.
- CapPrm: permitted capability set.
- CapEff: effective capability set.
- CapBnd: bounding capability set.
- NoNewPrivs: trạng thái cờ no-new-privileges.

Có thể so sánh trạng thái trước và sau khi bật security option trong môi trường lab. Khi đánh giá, cần xem đồng thời UID/GID và capability; chỉ nhìn NoNewPrivs: 1 chưa đủ để kết luận tiến trình đã có quyền tối thiểu.

## 12. Quy trình triển khai an toàn

Một quy trình triển khai có thể thực hiện theo thứ tự:

1. **Kiểm kê executable:** xác định binary setuid/setgid, file capabilities và các chương trình được gọi qua exec.
2. **Xác định user chạy ứng dụng:** chọn UID/GID không đặc quyền và cấp quyền file cần thiết.
3. **Loại bỏ quyền không cần:** drop capabilities, tránh privileged và hạn chế mount nhạy cảm.
4. **Bật no-new-privileges:** cấu hình qua Docker CLI, Compose hoặc Kubernetes securityContext.
5. **Áp dụng seccomp/LSM:** dùng profile phù hợp để giới hạn syscall và truy cập tài nguyên.
6. **Kiểm tra filesystem:** dùng read-only root filesystem khi có thể, giới hạn volume ghi và cân nhắc noexec/nosuid.
7. **Kiểm thử startup và luồng nghiệp vụ:** đặc biệt các chức năng từng dựa vào setuid hoặc file capabilities.
8. **Xác minh trạng thái kernel:** đọc NoNewPrivs trong /proc/<pid>/status.
9. **Theo dõi log và lỗi permission:** phân biệt lỗi do no-new-privileges với lỗi UID/GID, capability hoặc mount.
10. **Ghi nhận cấu hình chuẩn:** lưu security baseline và kiểm tra drift khi cập nhật image hoặc runtime.

## 13. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra hoặc xử lý |
|---|---|---|
| Ứng dụng không bind được cổng thấp | Binary dựa vào file capability hoặc thiếu capability runtime | Kiểm tra file capabilities và cấp quyền tối thiểu nếu cần |
| Công cụ setuid không còn hoạt động như trước | no-new-privileges chặn chuyển đổi setuid/setgid qua execve | Kiểm thử hành vi và thay bằng thiết kế quyền rõ ràng |
| NoNewPrivs: 0 | Security option chưa được chuyển đến runtime hoặc đang xem sai PID | Kiểm tra Compose/HostConfig và đúng process trong /proc |
| Docker báo tùy chọn không hỗ trợ | Engine, runtime hoặc nền tảng không hỗ trợ cấu hình | Kiểm tra phiên bản và môi trường Linux đang chạy |
| Ứng dụng vẫn chạy bằng root | Chỉ bật no-new-privileges mà chưa đặt user non-root | Cấu hình USER hoặc --user và kiểm tra UID |
| Tiến trình vẫn có capability nguy hiểm | no-new-privileges không thu hồi capability hiện hữu | Dùng cap_drop/capabilities.drop và xác minh CapEff |
| Ứng dụng không ghi được file | Read-only root filesystem hoặc quyền volume không phù hợp | Cấp đúng thư mục ghi và UID/GID |
| Seccomp filter không cài được | Thiếu điều kiện quyền hoặc no-new-privileges trong trường hợp cài filter không đặc quyền | Kiểm tra cách cài filter và capability của tiến trình |
| Kubernetes vẫn cho phép escalation | Pod/container privileged hoặc có CAP_SYS_ADMIN | Loại bỏ privileged và capability quản trị rộng |

Khi chẩn đoán, cần thu thập cấu hình runtime, trạng thái NoNewPrivs, UID/GID, capability set, log ứng dụng và mount options. Không nên tắt kiểm soát trên toàn môi trường chỉ để làm một executable cũ hoạt động; trước tiên xác định chính xác quyền mà chương trình cần.

## 14. Bài thực hành: bật và xác minh no-new-privileges

Bài thực hành dùng Docker Engine trên Linux hoặc môi trường chạy Linux container tương thích.

### Bước 1: chạy container không bật cờ

~~~bash
docker run --rm alpine:3.21 \
  sh -c 'grep "^NoNewPrivs:" /proc/self/status'
~~~

Ghi nhận trạng thái ban đầu. Trên môi trường mặc định không bật cờ, kết quả thường là NoNewPrivs: 0.

### Bước 2: chạy container có no-new-privileges

~~~bash
docker run --rm \
  --security-opt=no-new-privileges:true \
  alpine:3.21 \
  sh -c 'grep "^NoNewPrivs:" /proc/self/status'
~~~

Kết quả mong đợi:

~~~text
NoNewPrivs: 1
~~~

### Bước 3: kiểm tra cấu hình container chạy nền

~~~bash
docker run -d \
  --name nnp-lab \
  --security-opt=no-new-privileges:true \
  alpine:3.21 \
  sleep 300

docker inspect --format '{{json .HostConfig.SecurityOpt}}' nnp-lab
docker inspect --format '{{.State.Pid}}' nnp-lab
~~~

Dùng PID host nhận được để đọc /proc/<pid>/status trên Linux host và xác nhận NoNewPrivs: 1.

### Bước 4: kiểm tra UID và capability

~~~bash
docker exec nnp-lab sh -c 'grep -E "^(Uid|Gid|CapEff|NoNewPrivs):" /proc/1/status'
~~~

Có thể chạy lại lab với --user 10001:10001 và --cap-drop=ALL để quan sát các lớp bảo vệ bổ sung. Image Alpine mặc định cần có lệnh và quyền phù hợp cho từng thao tác; nếu command không có, chọn image chẩn đoán tương thích.

### Bước 5: dọn dẹp

~~~bash
docker rm -f nnp-lab
~~~

Bài thực hành không cần tạo executable setuid hoặc cấp file capability. Nếu muốn kiểm thử tác động lên binary đặc quyền, hãy dùng image lab cô lập và executable thử nghiệm không chứa dữ liệu hoặc quyền truy cập production.

## 15. Checklist bảo mật trước khi phát hành

- Ứng dụng chạy bằng UID/GID không đặc quyền nếu có thể.
- No-new-privileges được bật ở runtime.
- Trạng thái NoNewPrivs: 1 đã được xác minh trên tiến trình thực tế.
- Không có executable setuid/setgid không cần thiết trong image.
- File capabilities đã được kiểm kê và giới hạn.
- Linux capabilities được drop, chỉ thêm lại quyền bắt buộc.
- Container không chạy privileged nếu không có yêu cầu đặc biệt.
- Seccomp và AppArmor/SELinux được áp dụng theo chính sách.
- Root filesystem ở chế độ read-only khi ứng dụng hỗ trợ.
- Volume ghi được giới hạn theo đường dẫn và quyền cần thiết.
- Các executable setuid hoặc file-capability-dependent đã được kiểm thử.
- Kubernetes allowPrivilegeEscalation được đặt false khi phù hợp.
- Cấu hình được kiểm tra sau mỗi thay đổi image/runtime.
- Log và telemetry không tiết lộ thông tin nhạy cảm khi lỗi quyền xảy ra.

## 16. Kết luận

No-new-privileges là cờ Linux ngăn tiến trình nhận thêm đặc quyền thông qua các chuyển đổi khi thực thi chương trình mới bằng execve. Khi cờ được bật, setuid/setgid bit và file capabilities không thể cấp thêm đặc quyền cho tiến trình qua lần thực thi đó. Cờ có tính một chiều, được kế thừa qua fork/clone và giữ nguyên qua execve.

Docker bật cơ chế này bằng --security-opt=no-new-privileges:true; Docker Compose dùng security_opt; Kubernetes biểu diễn qua allowPrivilegeEscalation: false. Có thể xác minh trạng thái kernel bằng trường NoNewPrivs trong /proc/<pid>/status.

Cơ chế này không tự chuyển root thành non-root, không thu hồi capability hiện có và không lọc syscall. Để giảm quyền hiệu quả, cần kết hợp no-new-privileges với user không đặc quyền, drop capabilities, seccomp, LSM, user namespace, read-only filesystem và mount policy phù hợp. Kiểm thử executable phụ thuộc setuid hoặc file capabilities trước khi triển khai sẽ giúp phát hiện thay đổi hành vi và giữ ứng dụng tương thích với security baseline.
