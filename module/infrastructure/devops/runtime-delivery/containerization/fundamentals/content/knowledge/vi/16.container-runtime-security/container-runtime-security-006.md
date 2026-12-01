# Linux capabilities và cách giữ tập quyền tối thiểu cần thiết

## Bối cảnh và mục tiêu

Trong Linux, quyền quản trị truyền thống thường được gắn với user root. Một tiến trình chạy với UID 0 có thể thực hiện nhiều thao tác đặc quyền như thay đổi cấu hình mạng, sửa quyền file, thay đổi owner hoặc quản lý tiến trình. Khi đưa ứng dụng vào container, việc chạy mọi tiến trình bằng root và giữ nguyên toàn bộ quyền mặc định làm tăng tác động nếu ứng dụng bị khai thác hoặc cấu hình sai.

Linux capabilities chia một phần quyền quản trị lớn thành các quyền nhỏ hơn. Thay vì trao toàn bộ quyền root, hệ thống có thể cấp cho tiến trình đúng capability cần thiết, ví dụ chỉ cho phép bind vào port đặc quyền, thay đổi owner file hoặc quản lý một số cấu hình mạng. Container runtime như Docker và Podman cho phép loại bỏ capability mặc định và thêm lại những quyền cần thiết.

Nguyên tắc quan trọng là **least privilege**: tiến trình chỉ nhận những quyền cần cho chức năng đang thực hiện. Cần kiểm tra cả UID/GID, capability sets, file capabilities, user namespace, seccomp và các cơ chế kiểm soát khác để hiểu quyền thực tế của container.

Bài học thuộc chương **Bảo mật runtime và giảm quyền của container** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích vì sao Linux chia quyền quản trị thành capabilities.
- Phân biệt UID 0 với tập capability mà tiến trình thực sự có.
- Hiểu permitted, effective, inheritable, bounding và ambient capability sets.
- Nhận diện các capability thường gặp trong container.
- Loại bỏ capability bằng cap-drop và chỉ thêm quyền cần thiết bằng cap-add.
- Kiểm tra capability thực tế qua procfs và công cụ như capsh.
- Phân biệt capability của tiến trình với file capabilities.
- Kết hợp capabilities với non-root user, user namespace, seccomp và LSM.
- Cấu hình capabilities trong Docker, Podman và Kubernetes.
- Xây dựng quy trình thử nghiệm để xác định capability tối thiểu mà ứng dụng cần.

## Linux capabilities giải quyết vấn đề gì?

### Từ quyền root toàn phần đến quyền nhỏ

Trước đây, nhiều thao tác đặc quyền trong Linux được kiểm tra dựa trên việc tiến trình có UID 0 hay không. Cách tiếp cận này đơn giản nhưng trao phạm vi quyền rất rộng cho chương trình chỉ cần một chức năng quản trị nhỏ.

Capabilities phân rã các quyền đặc biệt thành những nhóm quyền độc lập hơn. Ví dụ:

- CAP_NET_BIND_SERVICE cho phép bind vào cổng Internet đặc quyền, thường là port nhỏ hơn 1024.
- CAP_CHOWN cho phép thay đổi owner hoặc group của file theo quy tắc kernel.
- CAP_SETUID và CAP_SETGID cho phép thay đổi UID/GID của tiến trình.
- CAP_NET_RAW cho phép sử dụng raw và packet socket trong phạm vi được kiểm soát.
- CAP_SYS_CHROOT cho phép thay đổi root directory của tiến trình bằng chroot.
- CAP_SYS_ADMIN bao gồm nhiều thao tác quản trị rộng và thường được xem là capability rất mạnh.

Một tiến trình có thể có một số capability mà không có toàn bộ quyền quản trị. Điều này giúp giảm tác động khi ứng dụng bị xâm nhập.

### UID 0 không đồng nghĩa với toàn bộ quyền root

UID 0 vẫn có ý nghĩa đặc biệt trong Linux, nhưng capability sets quyết định nhiều thao tác đặc quyền cụ thể. Trong container, runtime thường tạo một tập capability giới hạn cho tiến trình chạy với root trong container.

Vì vậy, hai câu hỏi sau khác nhau:

- Tiến trình chạy với UID/GID nào?
- Tiến trình có những capability nào trong namespace và ngữ cảnh hiện tại?

Một tiến trình UID 0 nhưng đã bị loại bỏ CAP_SYS_ADMIN, CAP_SYS_MODULE hoặc các quyền khác vẫn không có toàn bộ quyền mà root trên host có. Ngược lại, một tiến trình non-root có thể được cấp một số capability cụ thể nếu runtime và kernel cho phép.

Capabilities cũng không thay thế user namespace. User namespace ánh xạ UID/GID giữa container và host, giúp UID 0 bên trong container có thể tương ứng với một UID không đặc quyền trên host. Phạm vi hiệu lực của capability phụ thuộc user namespace sở hữu tài nguyên được thao tác.

## Các capability sets của Linux

Linux theo dõi capability theo tiến trình/luồng với một số tập quyền. Trên Linux, các trường này có thể quan sát qua procfs trong file status của tiến trình.

### Permitted set

Permitted set (CapPrm) là tập capability mà tiến trình được phép đưa vào effective set. Tiến trình không thể tự đưa một capability bất kỳ vào permitted set nếu không có quyền hợp lệ từ trạng thái hiện tại, file capability hoặc cơ chế cấp quyền của kernel.

Có thể hiểu permitted là giới hạn những quyền tiến trình có thể kích hoạt để thực hiện thao tác đặc quyền.

### Effective set

Effective set (CapEff) là tập capability đang có hiệu lực khi kernel kiểm tra quyền cho thao tác của tiến trình.

Nếu một capability nằm trong permitted nhưng không nằm trong effective, tiến trình có thể chưa sử dụng quyền đó cho đến khi chuyển nó vào effective theo các quy tắc kernel cho phép.

Trong nhiều container, effective set là tập quyền quan trọng để hiểu tiến trình hiện có thể thực hiện thao tác đặc quyền nào.

### Inheritable set

Inheritable set (CapInh) là tập capability có thể tham gia quá trình kế thừa qua execve khi kết hợp với file inheritable capabilities và các điều kiện chuyển đổi capability.

Inheritable không có nghĩa mọi tiến trình con tự động nhận mọi quyền từ tiến trình cha. Việc chuyển quyền qua execve còn phụ thuộc permitted, bounding, file capabilities, securebits và trạng thái ambient.

### Bounding set

Bounding set (CapBnd) là giới hạn các capability có thể được cấp trong một số chuyển đổi quyền, đặc biệt liên quan file capabilities khi execve. Khi một capability bị loại khỏi bounding set, tiến trình không thể khôi phục nó bằng cách chỉ gọi capset hoặc dựa vào file capability thông thường.

Bounding set là một lớp giới hạn quan trọng khi thiết kế container. Runtime có thể loại bỏ capability khỏi bounding set để ngăn tiến trình hoặc chương trình con nhận lại quyền đó qua các cơ chế execve.

### Ambient set

Ambient set (CapAmb) cho phép một số capability được duy trì qua execve đối với executable không có file capability đặc biệt, khi các điều kiện kernel được đáp ứng. Ambient capabilities được thiết kế để hỗ trợ truyền một tập quyền có kiểm soát cho chương trình con mà không cần chạy executable có file capability.

Ambient set phải là tập con phù hợp của permitted và inheritable; capability trong ambient cũng chịu ảnh hưởng bởi bounding set. Khi execve một file có set-user-ID/set-group-ID hoặc file capabilities, ambient set có thể bị xóa theo quy tắc kernel.

### Bảng tổng hợp

| Tập quyền | Tên trong /proc/PID/status | Vai trò khái quát |
|---|---|---|
| Permitted | CapPrm | Quyền tiến trình được phép kích hoạt |
| Effective | CapEff | Quyền đang có hiệu lực khi kiểm tra thao tác |
| Inheritable | CapInh | Quyền có thể tham gia quá trình kế thừa qua execve |
| Bounding | CapBnd | Giới hạn capability có thể được cấp trong các chuyển đổi nhất định |
| Ambient | CapAmb | Quyền được duy trì qua execve trong những điều kiện cụ thể |

Các tập này tương tác với nhau. Không nên đọc một trường đơn lẻ rồi suy ra toàn bộ quyền của tiến trình. Để điều tra, cần xem CapEff, CapPrm, CapBnd, CapInh và CapAmb cùng trạng thái UID/GID, user namespace và file capabilities.

## Cách kernel xử lý capabilities khi execve

Khi tiến trình gọi execve để thay chương trình đang chạy bằng một executable khác, kernel tính toán lại capability sets dựa trên trạng thái hiện tại và metadata của file thực thi.

Mô hình khái quát:

    Trạng thái capability của tiến trình
                  |
                  v
             execve(file)
                  |
        +---------+---------+
        |                   |
        v                   v
    File capabilities   UID/GID và securebits
        |                   |
        +---------+---------+
                  |
                  v
       Bounding / inheritable / ambient
                  |
                  v
        Capability sets mới của tiến trình

Quy tắc thực tế có nhiều nhánh. Một công thức khái quát thường được dùng để hiểu chuyển đổi là:

- File permitted capabilities có thể đóng góp vào permitted mới, nhưng bị giới hạn bởi bounding set.
- File inheritable capabilities kết hợp với inheritable set của tiến trình để tạo quyền kế thừa.
- Ambient capabilities có thể được cộng vào permitted mới khi executable không có file capability và các điều kiện khác thỏa mãn.
- Effective mới phụ thuộc cờ effective của file capability hoặc ambient transition.
- Thay đổi UID/GID, set-user-ID, securebits và no_new_privs có thể ảnh hưởng kết quả.

Điểm thực hành: không giả định tiến trình con luôn có cùng capability set với tiến trình cha. Khi một ứng dụng gọi shell, helper hoặc executable khác, hãy kiểm tra capability của đúng PID đang thực hiện thao tác cần điều tra.

## Các capability thường gặp trong container

Không phải ứng dụng nào cũng cần capability. Bảng dưới đây mô tả một số quyền có thể gặp khi phân tích container.

| Capability | Tác dụng khái quát | Ví dụ nhu cầu |
|---|---|---|
| CAP_CHOWN | Thay đổi owner/group của file | Tiến trình cần đổi ownership trong vùng dữ liệu được phép |
| CAP_DAC_OVERRIDE | Bỏ qua một số kiểm tra quyền đọc/ghi/traverse truyền thống | Công cụ quản trị file cần thao tác ngoài mode permission thông thường |
| CAP_FOWNER | Bỏ qua một số kiểm tra owner của file | Thao tác metadata yêu cầu không phải owner |
| CAP_SETUID | Thay đổi UID của tiến trình | Entrypoint hạ quyền từ root xuống user ứng dụng |
| CAP_SETGID | Thay đổi GID của tiến trình | Entrypoint thiết lập group trước khi hạ quyền |
| CAP_NET_BIND_SERVICE | Bind port đặc quyền | Service cần lắng nghe port dưới ngưỡng unprivileged port |
| CAP_NET_RAW | Raw/packet socket | Một số công cụ network diagnostic hoặc ping |
| CAP_NET_ADMIN | Quản trị network interface, route và cấu hình mạng | Tiến trình chuyên quản trị network namespace |
| CAP_SYS_CHROOT | Gọi chroot | Một số runtime hoặc công cụ cô lập filesystem |
| CAP_KILL | Gửi signal đến tiến trình ngoài phạm vi quyền thông thường | Supervisor quản lý tiến trình thuộc UID khác trong phạm vi được phép |
| CAP_SYS_PTRACE | Tracing/debug tiến trình | Debugger hoặc profiler cần attach tiến trình khác |
| CAP_SYS_ADMIN | Nhiều thao tác quản trị hệ thống | Một số workload hạ tầng đặc biệt; cần đánh giá rất kỹ |

Tên capability không mô tả đầy đủ mọi kiểm tra kernel liên quan. Quyền thực tế còn phụ thuộc user namespace, namespace đích, LSM, seccomp và các điều kiện khác.

### Vì sao CAP_SYS_ADMIN cần được tránh nếu không thực sự cần?

CAP_SYS_ADMIN bao gồm nhiều thao tác quản trị, trong đó có mount và các hành động hệ thống khác. Trong thực tế, capability này thường bị xem như một nhóm quyền rất rộng và có thể làm suy giảm đáng kể mức cô lập của container.

Nếu ứng dụng yêu cầu CAP_SYS_ADMIN, hãy xác định syscall và thao tác cụ thể cần quyền đó. Có thể thay bằng một thiết kế khác, chẳng hạn thực hiện thao tác quản trị ở một thành phần riêng có quyền hạn được giới hạn, hoặc dùng interface do host chuẩn bị sẵn.

Không thêm CAP_SYS_ADMIN chỉ để làm một lỗi permission biến mất. Hãy xác định thao tác thất bại và tìm capability nhỏ nhất đáp ứng đúng nhu cầu.

## Capability mặc định của container runtime

Docker thường cấp cho container một tập capability mặc định nhằm cân bằng khả năng chạy ứng dụng phổ biến với mức cô lập. Tập mặc định có thể thay đổi theo phiên bản engine, nền tảng và cấu hình daemon.

Một số quyền có mức tác động cao như SYS_ADMIN, SYS_MODULE, SYS_RAWIO, SYS_PTRACE, SYS_BOOT và nhiều capability khác thường không nằm trong tập mặc định thông thường. Tuy nhiên, cần kiểm tra chính runtime đang sử dụng thay vì dựa vào danh sách nhớ sẵn.

Có thể xem capability thực tế từ bên trong container:

    grep '^Cap' /proc/self/status

Hoặc xem tiến trình trên host:

    cat /proc/CONTAINER_PID/status

Các giá trị capability trong procfs được biểu diễn dưới dạng hexadecimal bitmask. Dùng công cụ như capsh để giải mã nếu đã cài đặt:

    capsh --decode=00000000a80425fb

Giá trị trên chỉ là ví dụ minh họa, không phải một danh sách mặc định áp dụng cho mọi runtime.

Không nên mặc định Docker và Podman có tập capability giống nhau trong mọi cấu hình. Rootless, user namespace, runtime version và security options có thể làm thay đổi quyền thực tế.

## Giảm capability trong Docker

### Loại bỏ toàn bộ rồi thêm quyền cần thiết

Docker hỗ trợ:

- --cap-drop để loại bỏ capability.
- --cap-add để thêm capability.
- --privileged để cấp một tập quyền rất rộng và nới nhiều ranh giới cô lập.

Một mẫu cấu hình theo least privilege:

    docker run -d \
      --name web \
      --cap-drop=ALL \
      --cap-add=NET_BIND_SERVICE \
      --user 10001:10001 \
      nginx:alpine

Ví dụ này chỉ phù hợp nếu ứng dụng thực sự cần CAP_NET_BIND_SERVICE và image có thể chạy với UID/GID đã chọn. Nhiều image web server được thiết kế để khởi động bằng root rồi hạ quyền, hoặc cần ghi vào một số thư mục; khi chuyển sang non-root, cần cấu hình port, filesystem và runtime phù hợp.

Nếu ứng dụng không cần capability nào, có thể thử:

    docker run -d \
      --name app \
      --cap-drop=ALL \
      --user 10001:10001 \
      my-app:1.0

Sau đó kiểm tra startup, network, file access và các thao tác ứng dụng. Nếu có lỗi, tìm syscall hoặc thao tác cụ thể bị từ chối trước khi thêm capability.

### Thêm từng capability có chủ đích

Ví dụ một ứng dụng cần tạo file và thay owner trong thư mục dữ liệu đã mount:

    docker run -d \
      --name file-worker \
      --cap-drop=ALL \
      --cap-add=CHOWN \
      --user 10001:10001 \
      my-worker:1.0

Tuy nhiên, CAP_CHOWN không đảm bảo ứng dụng có thể đổi owner của mọi file trên host. Quyền vẫn bị giới hạn bởi namespace, mount, filesystem và các chính sách bảo mật. Nếu volume được mount với owner/mode phù hợp ngay từ đầu, ứng dụng có thể không cần CAP_CHOWN.

### Không dùng --privileged để sửa lỗi quyền

Lệnh:

    docker run --privileged ...

cấp quyền rộng hơn nhiều so với việc thêm một capability cụ thể và thường mở rộng quyền truy cập thiết bị, kernel interface cùng các cơ chế cô lập khác. Đây không phải lựa chọn thay thế cho phân tích capability.

Nếu một container chỉ cần NET_BIND_SERVICE, hãy cấp đúng capability đó. Nếu cần truy cập một thiết bị, đánh giá riêng device mapping và quyền liên quan thay vì bật privileged.

### Kiểm tra cấu hình đã áp dụng

Sau khi chạy container:

    docker inspect --format '{{json .HostConfig.CapAdd}}' web
    docker inspect --format '{{json .HostConfig.CapDrop}}' web

Kiểm tra capability của tiến trình thực tế:

    docker exec web sh -c 'grep "^Cap" /proc/1/status'

Nếu PID 1 không phải ứng dụng cần kiểm tra, xác định PID đúng và đọc /proc/PID/status tương ứng. Capability có thể thay đổi sau khi entrypoint gọi setuid hoặc exec chương trình khác.

## Quản lý capabilities với Podman

Podman có các tùy chọn tương tự:

    podman run -d \
      --name web \
      --cap-drop=all \
      --cap-add=net_bind_service \
      --user 10001:10001 \
      nginx:alpine

Tên capability thường được chấp nhận theo dạng chữ thường hoặc tên tương ứng mà CLI hỗ trợ. Xem podman run --help để xác nhận cú pháp phiên bản.

Rootless Podman chạy container trong user namespace và có giới hạn riêng. Một capability bên trong user namespace không tương đương quyền quản trị host. Một số thao tác yêu cầu quyền đối với tài nguyên thuộc user namespace khác sẽ không thành công dù capability bit xuất hiện trong container.

Kiểm tra cấu hình và trạng thái thực tế:

    podman inspect web
    podman exec web sh -c 'grep "^Cap" /proc/1/status'

Đừng suy luận quyền host chỉ từ CapEff bên trong container; cần hiểu user namespace mapping và namespace sở hữu tài nguyên đích.

## Dùng capabilities trong Kubernetes

Kubernetes khai báo capability trong securityContext của container. Ví dụ:

    apiVersion: v1
    kind: Pod
    metadata:
      name: api
    spec:
      containers:
        - name: api
          image: example/api:1.0
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            runAsGroup: 10001
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
              add:
                - NET_BIND_SERVICE

Ví dụ này yêu cầu tiến trình chạy non-root và loại bỏ toàn bộ capability trước khi thêm NET_BIND_SERVICE. Hãy xác nhận image có thể chạy bằng UID/GID này và capability đó thực sự cần thiết.

Kubernetes có thể áp dụng thêm Pod-level securityContext, seccomp profile, AppArmor hoặc SELinux policy tùy cluster. Một số thiết lập được quản lý ở Pod-level, trong khi capabilities được đặt trong container securityContext.

### Kiểm tra Pod đang chạy

Dùng:

    kubectl get pod api -o yaml
    kubectl describe pod api

Để xem trạng thái và security context, có thể dùng:

    kubectl get pod api -o jsonpath='{.spec.containers[*].securityContext}'

Tuy nhiên, Pod spec cho biết cấu hình yêu cầu, không phải lúc nào cũng đủ để chứng minh capability set thực tế của tiến trình sau entrypoint. Khi cần, exec vào container và đọc:

    kubectl exec api -- sh -c 'grep "^Cap" /proc/1/status'

Nếu image không có shell hoặc grep, cần dùng công cụ quan sát phù hợp hoặc kiểm tra từ node. Không thay đổi quyền production chỉ để chạy lệnh chẩn đoán.

### allowPrivilegeEscalation và no_new_privs

Kubernetes:

    allowPrivilegeEscalation: false

yêu cầu runtime bật cơ chế no_new_privs cho tiến trình. Cơ chế này ngăn tiến trình tăng quyền qua một số đường như set-user-ID executable hoặc file capabilities khi execve. Nó không tự loại bỏ capability hiện có; vì vậy vẫn cần cấu hình capabilities drop/add.

Hai thiết lập bổ trợ nhau:

- capabilities.drop/add giới hạn capability được cấp.
- allowPrivilegeEscalation false hạn chế việc tiến trình tăng quyền qua exec.

Docker cũng có tùy chọn:

    --security-opt=no-new-privileges:true

Kết hợp với --cap-drop=ALL và user non-root, đây là nền tảng tốt cho container ứng dụng thông thường.

## File capabilities và capability của tiến trình

Linux cho phép gắn file capabilities vào executable bằng extended attributes. Ví dụ, một chương trình có thể được cấp CAP_NET_BIND_SERVICE qua file metadata:

    sudo setcap cap_net_bind_service=+ep /usr/local/bin/server

Kiểm tra:

    getcap /usr/local/bin/server

File capability có thể ảnh hưởng đến capability sets của tiến trình khi executable được chạy, theo quy tắc execve, bounding set và securebits.

Điều này không có nghĩa file capability luôn vượt qua cấu hình container. Nếu capability đã bị loại khỏi bounding set, file capability không thể tự khôi phục quyền đó. no_new_privs cũng có thể ngăn việc tăng quyền qua file capabilities. Filesystem, user namespace và runtime policy có thể ảnh hưởng khả năng áp dụng extended attributes.

Không nên đặt file capability vào image một cách tùy tiện. Cần biết executable nào được cấp quyền, tại sao cần quyền đó và liệu runtime có giữ lại metadata sau khi copy/build hay không.

## Kết hợp capabilities với các lớp bảo vệ khác

Capabilities là một lớp trong mô hình bảo mật container, không phải toàn bộ sandbox.

### Chạy non-root

Dùng USER trong Dockerfile hoặc --user khi chạy để tránh ứng dụng hoạt động với UID 0 nếu không cần. Khi chạy non-root, cần chuẩn bị quyền thư mục dữ liệu, log, cache và file tạm cho đúng UID/GID.

### User namespace

User namespace ánh xạ UID/GID container sang UID/GID host. Root trong container có thể bị giới hạn thành một UID không đặc quyền trên host. Điều này bổ sung một lớp bảo vệ nếu tiến trình bị xâm nhập.

### Seccomp

Seccomp filter giới hạn syscall mà tiến trình có thể gọi. Một capability cho phép một nhóm thao tác không có nghĩa mọi syscall liên quan đều được seccomp cho phép. Ngược lại, seccomp có thể chặn syscall dù tiến trình có capability tương ứng.

### AppArmor và SELinux

LSM như AppArmor và SELinux áp dụng policy trên file, process, socket và tài nguyên khác. Capability không tự bỏ qua policy LSM. Một thao tác có thể bị từ chối bởi SELinux/AppArmor dù CapEff có bit tương ứng.

### Read-only filesystem và mount

Filesystem read-only, mount propagation, bind mount và device access giới hạn những đối tượng mà tiến trình có thể thay đổi. Capability CHOWN không cho phép sửa một mount read-only; quyền Linux DAC và mount policy vẫn được áp dụng theo quy tắc kernel.

### No new privileges

no_new_privs hạn chế đường tăng quyền qua execve. Kết hợp với drop capabilities giúp giảm khả năng một tiến trình con nhận thêm quyền ngoài dự kiến.

Mô hình tổng hợp:

    Container process
       |
       +-- UID/GID và user namespace
       |
       +-- Capability sets
       |
       +-- Seccomp syscall filter
       |
       +-- AppArmor / SELinux
       |
       +-- Mount, filesystem và device policy
       |
       +-- no_new_privs
       |
       v
    Kernel authorization checks

Một thao tác chỉ thành công khi các lớp kiểm soát liên quan đều cho phép.

## Quy trình tìm tập capability tối thiểu

Không nên chọn capability bằng cách thử thêm nhiều quyền cùng lúc. Hãy bắt đầu từ cấu hình bị giới hạn, quan sát thao tác thất bại và thêm quyền nhỏ nhất có căn cứ.

### Bước 1: Xác định chức năng ứng dụng

Liệt kê các thao tác đặc biệt ứng dụng cần thực hiện:

- Bind port thấp hơn ngưỡng unprivileged port.
- Thay owner file.
- Tạo raw socket.
- Thay đổi route hoặc interface.
- Thực hiện tracing/debug.
- Chuyển UID/GID trong entrypoint.

Phân biệt thao tác ứng dụng thực sự cần với hành vi do script khởi động hoặc image cũ để lại.

### Bước 2: Bắt đầu với non-root và drop all

Thử:

    docker run --rm \
      --cap-drop=ALL \
      --security-opt=no-new-privileges:true \
      --user 10001:10001 \
      my-app:1.0

Nếu ứng dụng hoạt động, không cần thêm capability. Nếu thất bại, ghi nhận syscall, file path, port hoặc thao tác cụ thể.

### Bước 3: Quan sát lỗi permission

Dùng application logs, audit log hoặc công cụ tracing trong môi trường lab để xác định thao tác bị từ chối. Thông báo Permission denied không đủ để chọn capability vì nguyên nhân cũng có thể là:

- UID/GID không có quyền trên file.
- Mount được đặt read-only.
- Seccomp chặn syscall.
- AppArmor/SELinux từ chối.
- Namespace không có quyền trên tài nguyên đích.
- Capability không nằm trong effective hoặc bounding set.

### Bước 4: Thêm một capability nhỏ

Nếu đã xác định ứng dụng cần bind port đặc quyền, thử thêm NET_BIND_SERVICE:

    docker run --rm \
      --cap-drop=ALL \
      --cap-add=NET_BIND_SERVICE \
      --security-opt=no-new-privileges:true \
      --user 10001:10001 \
      my-app:1.0

Chạy lại cùng bài kiểm thử và xác nhận chức năng. Không thêm NET_ADMIN hoặc SYS_ADMIN chỉ vì chúng có chữ NET/SYS trong tên.

### Bước 5: Kiểm tra tiến trình con

Nếu entrypoint gọi shell, init hoặc supervisor, kiểm tra capability của cả tiến trình chính và tiến trình thực hiện thao tác. Execve có thể làm thay đổi các tập quyền.

### Bước 6: Ghi lại chính sách

Lưu cấu hình capabilities trong Dockerfile/Compose/Kubernetes manifest hoặc deployment policy theo cách có thể review. Ghi rõ lý do mỗi capability được thêm, service nào cần và cách kiểm tra sau deploy.

### Bước 7: Kiểm tra sau cập nhật runtime

Sau khi nâng image hoặc runtime, chạy lại test chức năng và kiểm tra CapEff/CapBnd. Capability cần thiết có thể thay đổi khi entrypoint hoặc kiến trúc ứng dụng thay đổi.

## Bài thực hành: chạy service với capability tối thiểu

Mục tiêu là so sánh container có cấu hình capability mặc định với container drop-all, sau đó thêm một quyền cụ thể nếu cần.

### Bước 1: Kiểm tra capability hiện có

Chạy container chẩn đoán:

    docker run --rm alpine:3.20 sh -c 'grep "^Cap" /proc/self/status'

Nếu image có capsh, có thể giải mã CapEff:

    docker run --rm alpine:3.20 sh -c 'capsh --print'

Image Alpine cơ bản có thể không cài capsh; khi đó dùng image công cụ phù hợp hoặc chỉ đọc bitmask trong procfs.

### Bước 2: Chạy với drop-all

    docker run --rm \
      --cap-drop=ALL \
      --security-opt=no-new-privileges:true \
      --user 10001:10001 \
      alpine:3.20 \
      sh -c 'id; grep "^Cap" /proc/self/status'

Quan sát CapEff và CapBnd. Một số thao tác đặc quyền sẽ không thực hiện được.

### Bước 3: Thử capability bind service

Trên Linux, port thấp thường yêu cầu NET_BIND_SERVICE, nhưng ngưỡng port không đặc quyền có thể được thay đổi bằng sysctl net.ipv4.ip_unprivileged_port_start trong network namespace. Vì vậy, kết quả test phụ thuộc cấu hình kernel và namespace.

Có thể thử một ứng dụng demo bind port 80 với và không có capability. Khi test, kiểm tra sysctl trong đúng network namespace và dùng cùng một image/UID để so sánh.

Cấu hình có capability:

    docker run --rm \
      --cap-drop=ALL \
      --cap-add=NET_BIND_SERVICE \
      --security-opt=no-new-privileges:true \
      --user 10001:10001 \
      my-bind-demo:1.0

Nếu môi trường đã cho phép non-root bind port 80 qua sysctl, capability có thể không cần thiết. Hãy ghi nhận điều kiện thực tế thay vì mặc định thêm quyền.

### Bước 4: Xem cấu hình runtime

    docker inspect --format '{{json .HostConfig.CapAdd}}' CONTAINER
    docker inspect --format '{{json .HostConfig.CapDrop}}' CONTAINER

Kiểm tra CapEff/CapBnd của PID thực tế trong container. So sánh cấu hình yêu cầu với quyền được kernel cấp.

### Bước 5: Chuyển sang Compose

Ví dụ:

    services:
      api:
        image: my-api:1.0
        user: "10001:10001"
        read_only: true
        security_opt:
          - no-new-privileges:true
        cap_drop:
          - ALL
        cap_add:
          - NET_BIND_SERVICE

Chỉ giữ cap_add nếu test chứng minh ứng dụng cần nó. Compose cấu hình capability cho service; việc ứng dụng thực sự có thể dùng quyền còn phụ thuộc user namespace, seccomp, LSM và kernel.

### Bước 6: Dọn lab

Xóa container thử nghiệm và image demo nếu không còn dùng. Không cần thay đổi cấu hình host hoặc bật privileged để hoàn tất bài thực hành.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| UID 0 luôn có toàn bộ quyền host | Container root bị giới hạn bởi capability, namespace và các lớp bảo mật khác |
| Có CapPrm nghĩa là capability đang dùng được ngay | CapEff mới biểu thị quyền đang có hiệu lực |
| Inheritable nghĩa mọi tiến trình con nhận quyền | Kế thừa qua execve phụ thuộc nhiều tập quyền và metadata file |
| CapBnd chỉ là danh sách mô tả | Bounding set giới hạn khả năng nhận capability trong các chuyển đổi nhất định |
| Drop capability thay thế user non-root | Nên kết hợp drop capability với UID/GID không đặc quyền |
| CAP_SYS_ADMIN chỉ cho phép một thao tác | Đây là capability rộng, chứa nhiều quyền quản trị |
| Thêm NET_BIND_SERVICE luôn cần để bind port 80 | Sysctl unprivileged port có thể làm thay đổi ngưỡng yêu cầu |
| Có capability thì syscall chắc chắn thành công | Seccomp, LSM, namespace, DAC và mount policy vẫn có thể từ chối |
| File capability bỏ qua cap-drop | Bounding set và no_new_privs có thể ngăn việc tăng quyền |
| --privileged tương đương thêm một capability | Privileged nới nhiều cơ chế bảo vệ và có phạm vi rộng hơn |
| CapEff trong container là quyền root trên host | Phải xét user namespace và namespace sở hữu tài nguyên đích |

## Ghi nhớ

Linux capabilities chia quyền quản trị thành những quyền nhỏ hơn. UID 0 và capability sets là hai khái niệm liên quan nhưng không đồng nhất. Permitted cho biết quyền có thể kích hoạt, effective là quyền đang có hiệu lực, inheritable tham gia kế thừa qua execve, bounding giới hạn quyền có thể được cấp trong các chuyển đổi và ambient hỗ trợ duy trì một số quyền qua execve theo điều kiện kernel.

Trong container, hãy bắt đầu bằng user non-root, drop toàn bộ capability rồi chỉ thêm quyền nhỏ nhất đã được chứng minh là cần thiết. Docker dùng cap-drop/cap-add; Podman có tùy chọn tương tự; Kubernetes khai báo capabilities trong container securityContext. Kiểm tra CapEff, CapPrm, CapBnd và các tập liên quan của đúng tiến trình thay vì chỉ tin cấu hình YAML.

Capabilities phải được kết hợp với user namespace, seccomp, AppArmor/SELinux, no_new_privs, mount và device policy. Nếu một thao tác bị từ chối, xác định lớp kiểm soát gây lỗi trước khi thêm quyền. Tránh CAP_SYS_ADMIN và privileged nếu workload không có yêu cầu quản trị đặc biệt. Ghi lại lý do cấp từng capability và kiểm thử lại sau mỗi thay đổi image hoặc runtime.
