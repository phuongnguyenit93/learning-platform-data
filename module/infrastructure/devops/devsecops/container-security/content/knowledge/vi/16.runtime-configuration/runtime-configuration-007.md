# Giới hạn truy cập thiết bị cùng thao tác mount

## 1. Bối cảnh và mục tiêu

Một container có thể chạy với image đã được quét lỗ hổng, ký số và lấy từ registry tin cậy nhưng vẫn đặt cả host vào rủi ro nếu lúc khởi chạy được cấp quá nhiều thiết bị hoặc mount nhầm thư mục hệ thống. Ví dụ, một ứng dụng chỉ cần đọc tệp cấu hình lại được mount toàn bộ **/** của host, hoặc container cần GPU lại chạy **--privileged** thay vì chỉ được cấp thiết bị và quyền cần thiết. Khi tiến trình trong container bị khai thác, các quyền dư thừa này trở thành đường đi để đọc dữ liệu, sửa host hoặc kiểm soát runtime.

Trong chương **Cấu hình runtime** của module **DEVSECOPS_CONTAINER_SECURITY**, bài học **Giới hạn truy cập thiết bị cùng thao tác mount** giải thích cách giới hạn bề mặt truy cập của container ở lúc chạy. Đây là một lớp phòng vệ bổ sung cho bảo mật image, SBOM, registry, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.

**Mục tiêu học tập:**

1. Nhận diện ranh giới giữa image, filesystem của container, filesystem host và các thiết bị Linux ở **/dev**.
2. Phân biệt **--device**, device cgroup, **--privileged**, Linux capabilities và các tùy chọn mount.
3. Chọn bind mount, named volume hoặc tmpfs theo nhu cầu dữ liệu, giới hạn quyền đọc/ghi và mount propagation.
4. Cấu hình Docker và Kubernetes để chỉ cấp đúng path/thiết bị thực sự cần, hạn chế **hostPath** và container runtime socket.
5. Kiểm tra bằng lệnh inspect, kiểm thử âm và quan sát mount để biết quyền đã được giới hạn thật hay chưa.
6. Thiết kế ngoại lệ cho workload cần GPU, TUN, FUSE hoặc thiết bị đặc thù, có chủ sở hữu và theo dõi.

**Phạm vi:** Bài dùng Docker Engine trên Linux và Kubernetes chạy container runtime Linux làm ví dụ. Trong Docker Desktop, rootless Docker, Kubernetes managed service hoặc môi trường dùng user namespaces, kết quả thao tác thiết bị/SELinux có thể khác. Những điểm phụ thuộc kernel, cgroup, driver và chính sách cluster phải được xác minh trên node test trước khi triển khai.

## 2. Hai loại ranh giới quyền phải hiểu

Container sử dụng cơ chế isolation của Linux: mount namespace, device cgroup, capabilities, seccomp, LSM (AppArmor/SELinux) và user namespace (nếu cấu hình). **Các cơ chế này bổ sung nhau, không phải công tắc tương đương.**

| Ranh giới | Ví dụ | Câu hỏi bảo mật |
| --- | --- | --- |
| **Thiết bị** | **/dev/kvm**, **/dev/dri**, **/dev/net/tun**, **/dev/fuse** | Tiến trình được mở, đọc, ghi hoặc tạo device node nào? |
| **Filesystem mount** | **/etc/config**, **/data**, **/run**, **/var/run/docker.sock** | Container thấy path nào của host hoặc volume, có thể sửa không? |
| **Linux capabilities** | **CAP_SYS_ADMIN**, **CAP_MKNOD**, **CAP_NET_ADMIN** | Tiến trình được thực hiện thao tác kernel đặc quyền nào? |
| **Seccomp/LSM** | **RuntimeDefault**, AppArmor, SELinux | Syscall và đối tượng nào bị chặn dù process đã thấy thiết bị/path? |
| **Danh tính Unix** | UID/GID, user namespaces | Ai có quyền đọc/ghi theo DAC trên inode? |
| **Kubernetes policy** | Pod Security Admission, Kyverno/Gatekeeper | Pod có được khai báo đặc quyền/mount vi phạm tiêu chuẩn không? |

Mô hình minh họa:

~~~mermaid
flowchart TD
    A["Ứng dụng trong container"] --> B["Mount namespace: path nào nhìn thấy"]
    A --> C["Device cgroup: thiết bị nào được truy cập"]
    A --> D["Capabilities / seccomp / LSM"]
    B --> E["Filesystem host, volume, tmpfs"]
    C --> F["Driver, kernel, thiết bị /dev"]
    D --> E
    D --> F
    E --> G["Tài nguyên thật trên node"]
    F --> G
~~~

**Điểm phân biệt quan trọng:**

- Có file đặc biệt như **/dev/something** trong container **không tự đảm bảo** tiến trình được phép sử dụng thiết bị: device cgroup, quyền file, driver và LSM vẫn có thể từ chối.
- Được phép truy cập một device major/minor **không tự làm path thiết bị xuất hiện** trong container. Runtime hoặc device manager còn phải cung cấp device node.
- Một bind mount chỉ định path và quyền filesystem; **không thay thế chính sách device cgroup** khi path là device node.
- **--read-only** bảo vệ root filesystem của container theo cách riêng, **không tự biến mọi volume hoặc bind mount thành read-only**.
- Chạy với UID không phải root là cần thiết nhưng **không bù được** việc mount nhầm thư mục chứa dữ liệu mà UID đó đã được phép đọc.

## 3. Hiểu truy cập thiết bị Linux

### 3.1. Device node, major/minor và quyền r/w/m

Linux biểu diễn thiết bị qua block device hoặc character device. Mỗi device node có **major** chỉ driver/nhóm thiết bị và **minor** xác định thiết bị cụ thể. Trên host Linux, có thể xem thông tin thiết bị:

~~~bash
ls -l /dev/null /dev/zero /dev/urandom

# Quan sát loại file và major/minor nếu công cụ stat hỗ trợ.
stat /dev/null
~~~

Các path này là thiết bị cơ bản, thường đã có sẵn trong container bình thường. **Không suy luận mọi path trong /dev đều an toàn để cấp thêm.**

Với Docker **--device**, nhóm quyền thường được biểu diễn bằng:

| Ký tự | Ý nghĩa | Ví dụ tác động |
| --- | --- | --- |
| **r** | Cho phép đọc qua device cgroup | Đọc dữ liệu từ thiết bị được cấp |
| **w** | Cho phép ghi qua device cgroup | Gửi dữ liệu/lệnh tới thiết bị |
| **m** | Cho phép tạo device node (mknod) cho major/minor tương ứng | Mở rộng khả năng tạo node nếu quyền kernel/filesystem cho phép |

Quyền **rwm** của device cgroup **không đồng nghĩa** với mount filesystem **:ro/:rw**. Mỗi loại áp dụng ở một lớp khác nhau.

### 3.2. Cấp đúng một thiết bị bằng Docker --device

Một workload được phép sử dụng đúng một thiết bị có thể khởi chạy với:

~~~bash
# Minh họa cho host Linux có /dev/dri/renderD128 và ứng dụng đủ quyền.
docker run --rm \
  --device=/dev/dri/renderD128:/dev/dri/renderD128:rw \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  registry.example.com/team/renderer:approved
~~~

Đường dẫn và image là placeholder; không chạy khi chưa xác định thiết bị, driver, UID/GID và tài liệu của workload. Tùy bản Docker, **rwm** được dùng mặc định nếu không ghi mode. Ngay cả khi device cgroup cho đọc/ghi, user trong container cần quyền DAC/LSM tương ứng; nhiều GPU device yêu cầu group ID hoặc runtime/device plugin thiết lập bổ sung.

**Giảm quyền khi có thể:** Nếu workload chỉ cần đọc, thử **:r** trên thiết bị thực sự hỗ trợ thao tác đọc. Không tự suy luận thiết bị xử lý video/GPU hoạt động đầy đủ với quyền chỉ đọc: giao tiếp driver có thể dùng ioctl và yêu cầu mở ghi. Hãy xác định yêu cầu từ driver, đo và kiểm thử.

### 3.3. Vì sao không dùng --privileged làm phương án mặc định?

~~~bash
# VÍ DỤ CẤU HÌNH NGUY HIỂM, KHÔNG DÙNG CHO APP THÔNG THƯỜNG:
docker run --privileged \
  --device=/dev/kvm \
  registry.example.com/team/app:tag
~~~

**--privileged** mở rộng đáng kể quyền container, trong đó có cấp nhiều capabilities, truy cập thiết bị và nới các giới hạn bảo mật runtime. Nó khiến mô hình least privilege mất ý nghĩa và có thể tăng nguy cơ ảnh hưởng host. Một thiết bị không hoạt động với **--device** có thể do UID/GID, LSM, seccomp hoặc driver; bật **--privileged** chỉ che giấu nguyên nhân và mở thêm quyền ngoài nhu cầu.

Thứ tự điều tra hợp lý:

1. Kiểm tra device node trên host và trong container; path có tồn tại không?
2. Kiểm tra UID/GID và permission của device node.
3. Kiểm tra danh sách **HostConfig.Devices**, **DeviceCgroupRules**, capabilities và seccomp/LSM.
4. Đọc log runtime/driver để xác định thao tác bị từ chối.
5. Bổ sung **đúng** quyền/thiết bị cần thiết, ghi nhận lý do; thử nghiệm lại với cấu hình không privileged.

### 3.4. Device cgroup rule và thiết bị động

Docker có tùy chọn **--device-cgroup-rule** cho trường hợp ứng dụng cần major/minor mà device node xuất hiện động:

~~~bash
# CHỈ MINH HỌA CÚ PHÁP, KHÔNG CHẠY TRÊN HOST CHƯA KIỂM TRA:
docker run \
  --device-cgroup-rule='c 189:* rm' \
  registry.example.com/team/device-agent:approved
~~~

Rule trên minh họa character device major **189**, các minor tương ứng và quyền **r/m**. Đây **không phải cấu hình USB an toàn mặc định**: wildcard có thể cho phép nhiều thiết bị hơn dự kiến và device node vẫn cần được tạo/cấp vào container. Thiết kế thực tế phải gắn với danh tính thiết bị, lifecycle và phạm vi quyền. Trên cgroup v2, cơ chế thực thi quyền thiết bị có khác cgroup v1; rootless runtime có thể không hỗ trợ mọi thao tác.

Trong Kubernetes, ưu tiên **device plugin** hoặc mô hình phân bổ thiết bị mà nền tảng hỗ trợ thay vì xây một rule wildcard rộng, vì device plugin phối hợp thông tin thiết bị với kubelet và việc lập lịch.

## 4. Thao tác mount: chọn đúng kiểu và quyền

### 4.1. Bind mount, named volume và tmpfs

| Loại | Đặc điểm | Rủi ro chính | Ví dụ nên dùng |
| --- | --- | --- | --- |
| **Bind mount** | Ánh xạ một path host vào container | Đọc/sửa dữ liệu host, lộ secrets, tác động file hệ thống | Thư mục input chỉ đọc, path cấu hình rõ ràng |
| **Named volume** | Docker quản lý vị trí lưu dữ liệu theo volume | Chia sẻ nhầm volume, quyền ghi quá rộng, retention sai | Dữ liệu ứng dụng cần giữ qua container |
| **tmpfs** | Mount trong bộ nhớ, tồn tại theo vòng đời mount/container | Dùng RAM quá mức, dữ liệu nhạy cảm còn trong process/swap tùy hạ tầng | Tệp tạm và scratch data |
| **Root filesystem của image** | Layer image cộng với writable layer khi runtime cho phép | Mã độc tạo file, persistence tạm hoặc sửa nội dung app | Nên bật root filesystem read-only khi khả thi |
| **hostPath (Kubernetes)** | Đưa path của node vào Pod | Phụ thuộc node, vượt ranh giới tenant, lộ host | Ngoại lệ hẹp của agent hệ thống tin cậy |

Ví dụ Docker với bind mount chỉ đọc:

~~~bash
# Cần tạo thư mục /srv/app-config với quyền truy cập đúng trước khi chạy.
docker run --rm \
  --mount type=bind,source=/srv/app-config,target=/etc/app-config,readonly \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --user 10001:10001 \
  registry.example.com/team/app:approved
~~~

Image và path chỉ để minh họa; chạy thành công còn phụ thuộc ứng dụng có thể hoạt động với UID **10001**, filesystem read-only và các path cần ghi. **--tmpfs** cho phép tiến trình ghi file tạm mà không mở quyền ghi root filesystem. Tùy môi trường, dữ liệu tmpfs có thể liên quan tới memory accounting và swap, nên không mặc định coi tmpfs là kho lưu bí mật tuyệt đối.

### 4.2. Read-only không giống “không thể đọc”

**readonly** cho bind mount ngăn ghi qua mount đó nhưng vẫn cho phép tiến trình đọc nội dung. Nếu mount **/home**, **/etc**, **/root** hoặc thư mục chứa secrets ở chế độ read-only, dữ liệu nhạy cảm vẫn có thể bị đọc và rò rỉ ra mạng hoặc log.

Cần đồng thời giảm phạm vi path và quyền Unix:

~~~bash
# Phạm vi hẹp: chỉ mount đúng thư mục cấu hình đã duyệt.
--mount type=bind,source=/srv/myapp/public-config,target=/config,readonly

# Rủi ro cao: mount cả /etc của host, dù readonly vẫn lộ nhiều file.
--mount type=bind,source=/etc,target=/host-etc,readonly
~~~

Hai dòng là tham số minh họa, không phải câu lệnh shell độc lập. **Không dùng mount cả thư mục host chỉ để lấy một file nhỏ.**

### 4.3. Thao tác -v và --mount

Docker cho phép biểu diễn bind mount qua **-v host:container:ro** hoặc **--mount type=bind,...**. Với đường dẫn nguồn bind không tồn tại, cách dùng **-v** trong nhiều trường hợp có thể tạo thư mục mới trên host, gây cấu hình nhầm; **--mount type=bind** thường báo lỗi nếu source path không tồn tại. Với hệ thống quản trị cần tính rõ ràng, ưu tiên **--mount** và xác minh source trước khi chạy.

Named volume:

~~~bash
docker volume create app-data-007

docker run --rm \
  --mount type=volume,source=app-data-007,target=/var/lib/app \
  registry.example.com/team/app:approved

# Sau khi xác định không có container sử dụng và không còn dữ liệu cần giữ:
# docker volume rm app-data-007
~~~

**--read-only** trên root filesystem không tự làm named volume read-only. Nếu ứng dụng chỉ cần đọc volume, khai báo **readonly** riêng cho volume mount.

### 4.4. Mount propagation và các mount lồng nhau

Linux hỗ trợ các kiểu propagation như **private**, **shared** và **slave** cùng biến thể recursive. Trong Docker, bind mount thường có propagation mặc định **rprivate**. Khi bật **rshared**, sự kiện mount ở một bên có thể được lan truyền sang phía bên kia theo cấu hình và điều kiện của host.

| Loại | Hành vi khái quát | Đánh giá |
| --- | --- | --- |
| **rprivate** | Không lan truyền mount event sang phía còn lại | Phù hợp mặc định cho phần lớn ứng dụng |
| **rslave** | Nhận một chiều mount event từ phía master theo quan hệ propagation | Chỉ dùng nếu workload thật sự cần |
| **rshared** | Có thể truyền mount event hai chiều | Đặc quyền cao hơn, cần review kỹ |

~~~bash
# Cú pháp minh họa; chỉ sử dụng trong lab quản lý mount chuyên biệt.
docker run --rm \
  --mount type=bind,source=/mnt/source,target=/mnt/inside,bind-propagation=rprivate \
  registry.example.com/team/app:approved
~~~

Cài **read-only** không thay thế kiểm soát **mount propagation**. Quyền thao tác mount còn phụ thuộc capabilities như **CAP_SYS_ADMIN**, LSM, mount namespace và chính sách kernel. Không cấp **CAP_SYS_ADMIN** chỉ để “sửa nhanh” lỗi ghi file hoặc mount ứng dụng thông thường.

### 4.5. SELinux/AppArmor và đường dẫn host

Trên host dùng SELinux, bind mount có thể gặp lỗi vì label không cho container truy cập. Docker có hậu tố volume **:z**/**:Z** cho một số trường hợp relabel bind path theo cách chia sẻ/riêng; **relabel có thể tác động nhãn bảo mật của file host**. Không áp dụng bừa lên **/etc**, **/home**, thư mục hệ thống hoặc dữ liệu của nhiều workload. Ưu tiên đường dẫn riêng cho ứng dụng, cấu hình nhãn bằng quy trình quản trị và hiểu hành vi runtime đang sử dụng.

AppArmor/seccomp và SELinux thực thi quyền ở những lớp khác nhau. Bật **--security-opt seccomp=unconfined** hoặc tắt AppArmor để tránh lỗi mount thường làm tăng đáng kể bề mặt tấn công. Cần biết syscall bị chặn trước khi đề xuất ngoại lệ.

## 5. Các mount đặc biệt nguy hiểm

### 5.1. Container runtime socket

Mount **/var/run/docker.sock** hay containerd socket có thể cho tiến trình trong container điều khiển daemon/container runtime trên host. Với Docker daemon có quyền cao, kẻ tấn công có thể tạo container mới, mount đường dẫn host và chiếm quyền rộng hơn nhiều so với chức năng ứng dụng.

~~~bash
# CẤU HÌNH RỦI RO CAO, chỉ để nhận diện:
docker run \
  -v /var/run/docker.sock:/var/run/docker.sock \
  registry.example.com/tools/helper:tag
~~~

Thay thế phù hợp tùy trường hợp:

- CI cần build image: dùng builder/runner chuyên trách, BuildKit remote với xác thực/ủy quyền và phạm vi token rõ ràng.
- Agent chỉ cần metrics: dùng API/proxy read-only có allowlist endpoint thay vì cấp daemon socket đầy đủ.
- Workload cần thao tác Kubernetes: cấp Kubernetes API qua ServiceAccount với RBAC tối thiểu, không mount socket của container runtime.
- Tác vụ build trong cluster: đánh giá Kaniko/BuildKit rootless hoặc dịch vụ build đã được quản trị, không mặc định yêu cầu quyền node.

### 5.2. Các path nhạy cảm khác

| Path hoặc thiết bị | Rủi ro điển hình |
| --- | --- |
| **/**, **/etc**, **/home**, **/root**, **/var/lib/** của host | Đọc/sửa cấu hình và dữ liệu tenant khác |
| **/proc**, **/sys** của host | Lộ thông tin kernel/process, có thể cho phép thao tác nhạy cảm nếu quá quyền |
| **/dev/kvm** | Tiếp xúc giao diện ảo hóa kernel; yêu cầu driver và quyền riêng |
| **/dev/dri/** | Truy cập GPU/video device, vùng dữ liệu hoặc driver có lỗ hổng |
| **/dev/net/tun** | Tạo giao diện mạng ảo khi kết hợp quyền phù hợp; tăng bề mặt mạng |
| **/dev/fuse** | Có thể cho phép filesystem userspace nếu được cấp thiết bị và thao tác mount phù hợp |
| **/dev/mem**, thiết bị block disk của host | Nguy cơ rất cao với dữ liệu và host |
| **/var/run/secrets/kubernetes.io/serviceaccount** | Token truy cập Kubernetes API, quyền tùy ServiceAccount |

Không mount **/dev** của host nguyên cây vào container. Nếu cần thiết bị, cấp đúng device được quản trị và xác nhận quyền driver. Nếu workload không cần Kubernetes API, cấu hình **automountServiceAccountToken: false** để giảm token được tự động đưa vào Pod.

## 6. Phòng vệ theo lớp trong Docker

Một cấu hình runtime có xu hướng an toàn cho ứng dụng không cần thiết bị host:

~~~bash
docker run --rm \
  --name app-hardened \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --pids-limit=128 \
  --memory=256m \
  --network=none \
  --mount type=bind,source=/srv/app-config,target=/config,readonly \
  registry.example.com/team/app@sha256:REPLACE_WITH_REVIEWED_DIGEST
~~~

**Thay các placeholder trước khi chạy:** image digest phải là 64 ký tự hex thật và host source phải tồn tại. **--network=none** chỉ phù hợp workload không cần mạng; thay bằng network được giới hạn thích hợp khi ứng dụng cần kết nối. UID/GID phải tương thích file và tiến trình. Đây là *baseline tư duy*, không phải bảo đảm mọi ứng dụng có thể chạy nguyên xi.

Tác dụng từng lớp:

1. **--read-only** hạn chế sửa root filesystem.
2. **--tmpfs /tmp** tạo vùng ghi có kích thước giới hạn; noexec/nosuid giảm một số hành vi trên path đó.
3. **--user** tránh chạy tiến trình dưới UID 0.
4. **--cap-drop=ALL** bỏ Linux capabilities mặc định; chỉ bổ sung capability đã chứng minh cần.
5. **no-new-privileges** ngăn tiến trình có thêm quyền qua cơ chế exec thông thường.
6. **--mount ... readonly** chỉ cho phép đọc đúng thư mục cấu hình được chọn.
7. Không dùng **--privileged**, không mount host socket và không thêm **--device** khi ứng dụng không cần.
8. Giới hạn network, process và memory để giảm tác động khi bị khai thác.

Nếu image yêu cầu ghi vào **/run** hoặc **/var/cache**, xác định đúng path và cấp **tmpfs**/**volume** riêng, thay vì bỏ hẳn read-only root filesystem.

## 7. Lab A — kiểm chứng bind mount chỉ đọc và root filesystem chỉ đọc

**Mục đích:** Chạy một container Alpine đơn giản chỉ đọc thư mục đầu vào của host, ghi file tạm trên tmpfs, và chứng minh thao tác ghi lên bind mount hoặc root filesystem bị chặn.

**Yêu cầu:** Docker Engine Linux/daemon tương thích và shell Bash. Lab chỉ tạo một thư mục riêng **runtime-007-lab** tại thư mục hiện hành và một container tên **runtime007-lab**. **Không thực hiện tại thư mục sản xuất**; hãy chọn thư mục trống thuộc quyền của bạn. Những lệnh có sửa file chỉ nhắm vào thư mục lab.

### 7.1. Chuẩn bị dữ liệu

~~~bash
mkdir -p "$PWD/runtime-007-lab/input"
printf 'input-approved\n' > "$PWD/runtime-007-lab/input/message.txt"

# Đủ quyền đọc đối với người dùng không phải root trong container.
chmod 755 "$PWD/runtime-007-lab" "$PWD/runtime-007-lab/input"
chmod 644 "$PWD/runtime-007-lab/input/message.txt"
~~~

### 7.2. Chạy container với quyền tối thiểu

~~~bash
docker run -d \
  --name runtime007-lab \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=8m \
  --mount "type=bind,source=$PWD/runtime-007-lab/input,target=/input,readonly" \
  alpine:3.21 \
  sleep 600
~~~

Alpine tag phục vụ lab; với production, pin digest đã được quét và xác minh. Nếu tên container đã tồn tại, kiểm tra chủ sở hữu và chọn tên mới, không xóa container của người khác.

### 7.3. Kiểm tra trường hợp được phép

~~~bash
docker exec runtime007-lab sh -eu -c '
  test -r /input/message.txt
  cat /input/message.txt
  printf "scratch-ok\n" > /tmp/result.txt
  cat /tmp/result.txt
'
~~~

**Kết quả mong đợi:** In **input-approved** và **scratch-ok**. Lệnh ghi vào **/tmp** thành công vì vùng này được mount tmpfs riêng.

### 7.4. Kiểm thử âm: ghi bị từ chối

~~~bash
# Phải FAIL: bind mount input ở chế độ readonly.
if docker exec runtime007-lab sh -c \
  'printf "tampered\n" > /input/message.txt'; then
  echo "FAIL: container ghi được vào input"
else
  echo "PASS: container không thể sửa input"
fi

# Phải FAIL: root filesystem của container đặt readonly.
if docker exec runtime007-lab sh -c \
  'touch /etc/runtime007-should-not-exist'; then
  echo "FAIL: container ghi được lên rootfs"
else
  echo "PASS: container không thể ghi vào rootfs"
fi
~~~

Khi hai phép thử trả lỗi permission denied hoặc read-only filesystem, đây là **kết quả được mong đợi**. Tuy nhiên, lỗi có thể do UID/GID hoặc file mode. Để quy kết đúng cho mount, cần kiểm tra trạng thái mount theo bước tiếp theo, không chỉ xem exit code.

### 7.5. Đọc cấu hình runtime thực tế

~~~bash
docker inspect runtime007-lab \
  --format 'Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker inspect runtime007-lab \
  --format '{{json .HostConfig.Devices}}'

docker inspect runtime007-lab \
  --format '{{json .HostConfig.CapDrop}}'

docker inspect runtime007-lab \
  --format '{{json .Mounts}}'

# Bên trong container: xem mount namespace thực tế.
docker exec runtime007-lab sh -c 'cat /proc/self/mountinfo'
~~~

**Kỳ vọng:** **Privileged=false**, **ReadonlyRootfs=true**, danh sách thiết bị host được cấp bổ sung rỗng, bind mount **/input** có **RW=false**, **/tmp** là tmpfs. Mountinfo giúp xem mount option thực tế trên Linux. Đọc **Mounts** là bước then chốt: lỗi ghi do file permission đơn thuần không chứng minh mount readonly nếu cấu hình inspect cho **RW=true**.

### 7.6. Dọn tài nguyên lab

~~~bash
# Chỉ dừng/xóa đúng container đã được tạo trong lab.
docker rm -f runtime007-lab

# Dữ liệu lab vẫn nằm trong thư mục runtime-007-lab/input.
# Chỉ xóa thủ công sau khi đã xác nhận không còn cần bài thực hành.
~~~

Không chạy lệnh xóa rộng trên toàn host. Nếu cần bảo đảm lab không để tệp tạm chứa dữ liệu nhạy cảm, chỉ dùng dữ liệu giả như trên và thu hồi đúng path có chủ sở hữu rõ.

## 8. Lab B — cấp riêng một pseudo-device để học cơ chế --device

Bài này **không yêu cầu thiết bị GPU hoặc USB thật**. Dùng **/dev/zero**, một character device cơ bản của Linux, để minh họa cách cấp thêm một device node vào vị trí tùy chọn trong container.

**Điều kiện:** Docker Engine Linux cho phép device mapping; ở rootless Docker hoặc Docker Desktop, việc dùng device host có thể bị giới hạn hoặc device thuộc VM chứ không phải host vật lý.

### 8.1. Kiểm tra trạng thái không được cấp thêm

~~~bash
docker run --rm \
  --network none \
  --cap-drop ALL \
  alpine:3.21 \
  sh -c 'test ! -e /dev/lab-zero && echo "PASS: khong co device lab"'
~~~

Đường dẫn **/dev/lab-zero** là tên tùy ý trong container; **/dev/zero** mặc định có thể đã tồn tại. Bài kiểm chứng *mapping bổ sung*, không khẳng định mọi device mặc định của container đều biến mất.

### 8.2. Chỉ cấp đường dẫn cần dùng

~~~bash
docker run --rm \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --device=/dev/zero:/dev/lab-zero:r \
  alpine:3.21 \
  sh -ec '
    test -c /dev/lab-zero
    head -c 8 /dev/lab-zero | od -An -t u1
  '
~~~

**Kỳ vọng:** **/dev/lab-zero** là character device, 8 byte được đọc có giá trị **0**. Mode **:r** minh họa hạn quyền thiết bị ở device cgroup; nó không là mount filesystem read-only và không tự ngăn mọi syscall của driver.

Nếu runtime từ chối thiết bị dù host có path, điều tra quyền Docker daemon, cgroup version, rootless mode, security profile và đường dẫn host. Không thêm **--privileged** để ép bài lab chạy.

### 8.3. Điều phải rút ra

- **--device** cấp device node và quyền theo device cgroup; không cần mount cả **/dev** của host.
- Một thiết bị có thể yêu cầu thêm group, capability hoặc cấu hình driver; ngoại lệ phải có bằng chứng.
- Pseudo-device chỉ để minh họa. Các thiết bị thực như GPU, USB, **/dev/kvm** cần đánh giá threat model khác và không nên được thử bằng quyền mở rộng trên host production.
- Không dùng **--device-cgroup-rule** với wildcard như cách thay thế mặc định cho phân bổ thiết bị.

## 9. Kubernetes: giới hạn mount và thiết bị đúng mô hình

Trong Kubernetes, Pod khai báo **volumes** và **volumeMounts** thay vì tham số **docker run**. Container vẫn chịu cơ chế kernel/runtime Linux trên node, nhưng còn có kubelet, ServiceAccount, admission controller và Pod Security Standards.

### 9.1. Dùng ConfigMap read-only và emptyDir làm vùng ghi

Mẫu Pod sau không mount host path, không cấp thiết bị host, chạy UID không phải root, để root filesystem read-only và chỉ ghi vào vùng tạm có giới hạn:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime007-safe
  labels:
    app: runtime007-safe
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          cat /config/app.conf
          echo "runtime-ok" > /tmp/result.txt
          sleep 3600
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: config
          mountPath: /config
          readOnly: true
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: config
      configMap:
        name: runtime007-config
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
~~~

**Tạo ConfigMap trong namespace lab trước khi tạo Pod:**

~~~bash
kubectl create configmap runtime007-config \
  --from-literal=app.conf=approved-config

kubectl apply -f runtime007-safe-pod.yml

kubectl logs runtime007-safe

kubectl exec runtime007-safe -- sh -c \
  'test -r /config/app.conf && test -f /tmp/result.txt'

# Phép thử âm: không được ghi vào ConfigMap mount.
kubectl exec runtime007-safe -- sh -c \
  'echo changed > /config/app.conf'
~~~

Lệnh cuối **được kỳ vọng thất bại**. File **runtime007-safe-pod.yml** trong lệnh thực hành là nơi bạn lưu YAML phía trên khi thực hiện lab, không phải file được tự động tạo từ nội dung này.

**Lưu ý:**

- **ConfigMap** không dùng để lưu mật khẩu; dùng Kubernetes Secret hoặc hệ thống quản lý secrets theo chính sách riêng. Dù mount Secret dưới dạng file, ai có quyền đọc trong Pod vẫn có thể lấy nội dung.
- **emptyDir.medium: Memory** thường được cung cấp bằng tmpfs và dữ liệu bị mất khi Pod bị xóa; cần quản lý quota/memory. Không dùng nó làm kho lưu bền vững.
- Với production, thay tag BusyBox bằng digest đã xác minh, chỉ rõ **resources.requests/limits**, phù hợp Pod Security Admission và network policy.
- UID/GID, yêu cầu ghi tệp và syscall của ứng dụng thật phải được kiểm thử trước khi bật readonly rootfs.
- Admission policy cần kiểm tra cả **initContainers** và **ephemeralContainers**, không chỉ container đầu tiên.

### 9.2. hostPath không phải cách cấp thiết bị mặc định

Kubernetes **hostPath** đưa path trên node vào Pod và có thể cho Pod tiếp cận filesystem hoặc device node của host. Ví dụ sau chỉ để nhận diện cấu hình cần review:

~~~yaml
# VÍ DỤ NGUY CƠ CAO - KHÔNG ÁP DỤNG CHO ỨNG DỤNG THÔNG THƯỜNG
volumes:
  - name: host-data
    hostPath:
      path: /var/lib
      type: Directory
containers:
  - name: demo
    volumeMounts:
      - name: host-data
        mountPath: /host-var-lib
        readOnly: false
~~~

Đoạn trên là cấu trúc minh họa, không phải Pod manifest hoàn chỉnh. **hostPath** có rủi ro phụ thuộc node, vượt ranh giới tenant, đọc hoặc sửa dữ liệu host. Ngay cả **readOnly: true** cũng có thể lộ bí mật. Các profile **Pod Security Standards Baseline và Restricted** đều không cho dùng hostPath, nên khi cần ngoại lệ phải phân tích và kiểm soát ở cấp cluster/namespace và node pool.

Đừng nghĩ mount trực tiếp một device file bằng **hostPath** tương đương device plugin: device cgroup, permission và việc lập lịch tài nguyên còn phải được xử lý; workload có thể lỗi hoặc nhận quá nhiều quyền.

### 9.3. Device plugin và tài nguyên mở rộng

Với GPU, accelerator hoặc thiết bị chuyên dụng, Kubernetes thường dùng **device plugin** do nhà cung cấp hoặc platform team quản lý. Plugin quảng bá tài nguyên mở rộng trên node; kubelet phối hợp lựa chọn thiết bị và cấu hình runtime khi container được chạy.

Ví dụ khung Pod yêu cầu một thiết bị có resource name do tổ chức định nghĩa:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: device-consumer-example
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.com/team/worker@sha256:REPLACE_WITH_VERIFIED_DIGEST
      resources:
        limits:
          example.com/accelerator: 1
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
~~~

**Đây là ví dụ cấu trúc, không phải Pod chạy được trên cluster bất kỳ.** Cần có plugin quảng bá đúng **example.com/accelerator** và image phù hợp. Với một số thiết bị, plugin/driver/runtime yêu cầu permission, group hoặc syscall/capability bổ sung. Không tự bật **privileged** để chữa Pod Pending hoặc lỗi driver. Kiểm tra:

~~~bash
kubectl describe node NODE_NAME
kubectl describe pod device-consumer-example
~~~

Thay **NODE_NAME** bằng node test thực. Nếu thiết bị không được quảng bá hoặc không đủ số lượng, Pod có thể Pending; đó là vấn đề capacity/scheduling, không có nghĩa phải chuyển sang hostPath.

### 9.4. Pod Security và chính sách bổ sung

**Pod Security Admission** với profile **Restricted** giúp thực thi nhiều yêu cầu an toàn như không privileged, hạn chế capabilities và hostPath. Tuy nhiên, không nên giả định mọi nội dung mount đều được Restricted kiểm tra hết: còn cần quyền storage, cấp phát volume, RBAC, admission chuyên biệt và chính sách network.

Ví dụ điều kiện policy ở mức thiết kế, **không phải schema chạy trực tiếp của Kyverno/Gatekeeper**:

~~~yaml
runtimePolicy:
  forbidPrivileged: true
  forbidHostPath: true
  disallowHostRuntimeSockets: true
  requireReadOnlyRootFilesystem: true
  requireNoPrivilegeEscalation: true
  requireDropCapabilities: ["ALL"]
  requireSeccompRuntimeDefault: true
  allowedVolumeTypes:
    - configMap
    - secret
    - projected
    - emptyDir
    - persistentVolumeClaim
  exceptions:
    needOwner: true
    needExpiryDate: true
    requireDedicatedNodePool: true
~~~

Khi triển khai thật, chuyển các điều kiện sang engine có phiên bản cụ thể, kiểm thử cả **initContainers**, Pod ephemeral containers, CSI volumes và các ngoại lệ có điều kiện. Một số profile Pod Security chuẩn không bắt buộc **readOnlyRootFilesystem**; nếu đây là yêu cầu tổ chức, cần admission policy bổ sung.

## 10. Cơ chế mount của Kubernetes cần chú ý

### 10.1. readOnlyRootFilesystem, readOnly volume và quyền file

Ba chế độ này độc lập:

1. **securityContext.readOnlyRootFilesystem: true** giới hạn ghi vào filesystem của image/container.
2. **volumeMounts[].readOnly: true** yêu cầu mount volume vào container ở chế độ chỉ đọc.
3. Permission UNIX, fsGroup, SELinux và CSI driver xác định quyền truy cập trên volume theo cơ chế cụ thể.

**Đừng dùng readOnlyRootFilesystem làm bằng chứng mọi PVC đều read-only**. Một container có thể có readonly rootfs nhưng vẫn ghi vào PVC hoặc emptyDir được mount rw. Với dữ liệu chỉ cần đọc, cấu hình readonly tại chính volumeMount, kiểm tra quyền node/storage backend và thử ghi bằng user thực tế.

### 10.2. mountPropagation

Kubernetes có **mountPropagation** như **None** (mặc định), **HostToContainer** và **Bidirectional** ở nơi runtime hỗ trợ. **Bidirectional** có thể cho phép mount từ container lan về host; tùy nền tảng nó thường cần container đặc quyền và chỉ phù hợp hệ thống quản lý mount chuyên biệt.

Với ứng dụng thông thường, giữ propagation mặc định. Nếu CSI/node agent thật sự cần propagation, giới hạn namespace, workload, node pool và thực thi exception có review.

### 10.3. subPath và đường dẫn lồng nhau

**subPath** cho phép mount một thư mục con hoặc file từ volume; nó hữu ích nhưng tăng độ phức tạp đường dẫn, quyền và lifecycle. Không tự xây đường dẫn mount từ input không tin cậy; cập nhật kubelet/runtime đã vá các lỗi liên quan symlink và subPath. Với ConfigMap/Secret được mount bằng **subPath**, đừng kỳ vọng nhận cập nhật tự động như một projected volume thông thường. Kiểm thử cụ thể với phiên bản Kubernetes đang dùng.

### 10.4. CSI và quyền truy cập storage

PersistentVolumeClaim (PVC) có thể trỏ tới storage backend chia sẻ và có access mode khác nhau. **ReadWriteOnce**, **ReadOnlyMany** hay **ReadWriteMany** thể hiện khả năng mount theo ràng buộc backend; đó không phải là thay thế hoàn toàn cho quyền file/ACL bên trong volume hoặc **volumeMount.readOnly**. StorageClass, CSI driver, encryption và quyền truy cập phải được đánh giá cùng ứng dụng.

## 11. Chẩn đoán khi thiết bị hoặc mount không hoạt động

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra an toàn |
| --- | --- | --- |
| **permission denied** với **/dev/...** | Device cgroup, UID/GID, SELinux/AppArmor, driver | Kiểm tra node, device mapping, identity, logs của runtime/driver |
| **operation not permitted** khi mount | Thiếu capability, seccomp/LSM chặn, mount namespace | Xác định syscall và lý do, không bật privileged vô điều kiện |
| **read-only file system** | Rootfs hoặc volume mount readonly | Kiểm tra **docker inspect Mounts/ReadonlyRootfs** hoặc Pod spec |
| **file not found** trên bind mount | Source path sai, mount đè path, node khác | Kiểm tra source thực tế và target trong container |
| Docker **-v** làm xuất hiện thư mục lạ | Source chưa tồn tại được tạo thành directory | Ưu tiên **--mount**, validate source trước khi chạy |
| Pod Pending khi yêu cầu device | Plugin chưa quảng bá extended resource, node hết thiết bị | **kubectl describe node/pod**, không thêm hostPath tùy tiện |
| Pod bị admission từ chối hostPath | Namespace áp Pod Security Baseline/Restricted | Thiết kế lại volume hoặc ngoại lệ có review, không tắt policy toàn cluster |
| Pod chạy nhưng app không ghi được **/tmp** | Rootfs readonly và chưa có scratch volume | Thêm emptyDir/tmpfs có giới hạn đúng path |
| Lỗi đọc secret sau khi bật nonroot | File mode/ownership, fsGroup hoặc CSI/secret projection | Kiểm tra UID/GID và quyền nhỏ nhất cần thiết |
| Cần chạy **--privileged** mới dùng được thiết bị | Quyền thực tế chưa được xác định hoặc driver yêu cầu đặc biệt | Tách lý do driver, capabilities, seccomp, device mapping và review exception |

Khi debug, ưu tiên **inspect**, runtime logs và node test. Không ghi token, nội dung Secret hoặc dữ liệu nhạy cảm từ host mount vào log hỗ trợ.

## 12. Kiểm toán và phát hiện vượt quyền

Thiết kế runtime security phải có kiểm tra cấu hình trước khi deploy và giám sát trong khi chạy.

### Kiểm tra cấu hình trước deploy

- Đối với Docker, kiểm tra **HostConfig.Privileged**, **HostConfig.Devices**, **HostConfig.DeviceCgroupRules**, **CapAdd**, **ReadonlyRootfs**, **SecurityOpt** và **Mounts** qua **docker inspect**.
- Đối với Kubernetes, kiểm tra Pod spec, namespace Pod Security label, hostPath/volumeMounts, seccomp/capabilities, ServiceAccount và các yêu cầu device extended resources.
- Tại CI/policy gate, từ chối mount **/**, container runtime socket, device nguy hiểm hoặc **mountPropagation: Bidirectional** khi không có ngoại lệ được phê duyệt.
- Gắn các ngoại lệ với owner, ticket, node pool, danh sách device/path, thời hạn hiệu lực và điều kiện giám sát.

### Giám sát runtime

Các dấu hiệu đáng theo dõi:

- Container đột ngột truy cập thiết bị mà baseline không sử dụng.
- Syscall **mount**, **umount2**, **mknod** hoặc thao tác ioctl đáng ngờ (tùy workload và khả năng quan sát).
- Kết nối tới **docker.sock**, containerd socket hoặc thao tác tạo container mới từ tiến trình ứng dụng.
- Container ghi vào path lẽ ra readonly, cố đọc path của host hoặc mở file bí mật.
- Pod được tạo với **privileged**, **hostPath**, capability mới hoặc device resource lạ.

Có thể dùng audit log Kubernetes, runtime security tooling (ví dụ Falco/eBPF agent nếu được triển khai), LSM audit và log container runtime. Cần điều chỉnh rule giảm false positive cho agent hệ thống, driver GPU và các thành phần vận hành hợp lệ.

## 13. Ứng phó sự cố liên quan mount hoặc thiết bị

**Tình huống:** Một container xử lý file upload bị khai thác; trong Pod spec của nó có hostPath trỏ tới thư mục dữ liệu khác và quyền ghi không cần thiết.

1. **Khoanh vùng:** Xác định Pod/container ID, image digest, node, user, device mappings, mounts, capabilities, ServiceAccount và thời gian thay đổi.
2. **Giảm phạm vi:** Ngăn Pod mới có cùng cấu hình bằng admission; hạn chế traffic và quyền truy cập tới storage liên quan. Nếu cần giữ bằng chứng, tuân thủ quy trình forensics trước khi xóa container/volume.
3. **Đánh giá tác động:** Xem file nào của host/PVC đã bị đọc/sửa, secrets nào có thể lộ, runtime socket có bị truy cập hay không; kiểm tra node lân cận nếu quyền đã lan rộng.
4. **Thu hồi quyền:** Gỡ hostPath hoặc --device không cần, đổi secret/token khi lộ, rà soát quyền registry/CI và điều chỉnh ServiceAccount RBAC.
5. **Phục hồi:** Rebuild và verify image đã vá nếu cần, triển khai Pod với readonly rootfs và chỉ volume/thiết bị cần thiết; rollout từng bước và kiểm tra health.
6. **Kiểm chứng:** Chạy lại positive/negative tests, admission tests và quan sát runtime để xác nhận truy cập cũ không còn.
7. **Phòng tái diễn:** Chuẩn hóa policy theo namespace, node pool và cơ chế cấp phát thiết bị; thiết lập cảnh báo khi có ngoại lệ.

Không chỉ xóa Pod cũ rồi kết luận an toàn: nếu hostPath đã cho ghi dữ liệu host hoặc kẻ tấn công dùng container runtime socket, có thể phải xem xét tính toàn vẹn của node, credentials và các workload khác.

## 14. Bài tập tình huống tổng hợp

**Bối cảnh:** Team có ba dịch vụ:

- **api-service** chỉ đọc cấu hình và ghi tệp tạm.
- **media-worker** cần truy cập một GPU được quản lý trên node.
- **node-monitor** cần thu thập metrics của node nhưng không cần điều khiển Docker daemon.

Dev hiện định chạy cả ba với **--privileged**, mount **/dev** và mount **/var/run/docker.sock** cho tiện.

**Yêu cầu đề xuất cấu hình thay thế:**

1. Với **api-service**, đề xuất rootfs readonly, ConfigMap/bind readonly, emptyDir/tmpfs, nonroot, no-new-privileges và drop capabilities.
2. Với **media-worker**, ưu tiên thiết bị qua device plugin, extended resource limit và quyền driver nhỏ nhất; chỉ chấp nhận ngoại lệ khi có số liệu kiểm chứng.
3. Với **node-monitor**, thay socket toàn quyền bằng collector/API/proxy giới hạn đọc hoặc endpoint metrics đã được quản lý.
4. Chỉ ra path/thiết bị nào phải cấm hoặc yêu cầu phê duyệt bằng policy Kubernetes.
5. Xây dựng ít nhất một positive test và một negative test cho mỗi dịch vụ.
6. Mô tả cách thu thập bằng chứng **docker inspect**, Pod spec, audit và runtime event khi có nghi ngờ lạm dụng.

### Bảng nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Phạm vi thiết bị | Không privileged, không mount cả /dev; thiết bị riêng được chỉ định hoặc cấp qua plugin |
| Phạm vi dữ liệu host | Chỉ bind đúng path, readonly khi không cần ghi; không mount Docker socket |
| Writable paths | Rootfs readonly, vùng ghi tạm/PVC rõ owner, dung lượng và quyền |
| Danh tính và syscall | Nonroot, drop capabilities, no-new-privileges, seccomp/LSM phù hợp |
| Kiểm chứng thực tế | Inspect/mountinfo và thử nghiệm ghi/truy cập thành công/thất bại đúng policy |
| Kubernetes policy | HostPath và privileged bị từ chối nếu không có ngoại lệ |
| Ứng phó | Có dấu vết cấu hình, giám sát và kế hoạch cô lập/revoke khi nghi lộ host |

## 15. Checklist cấu hình trước production

### Thiết bị

- [ ] Workload thực sự cần thiết bị host; có mô tả chức năng và owner.
- [ ] Không dùng **--privileged** trừ ngoại lệ hẹp đã review.
- [ ] Không mount toàn bộ **/dev**, **/proc**, **/sys** hoặc host root.
- [ ] Nếu dùng **--device**, chỉ cấp path và **r/w/m** được chứng minh cần thiết.
- [ ] Nếu trên Kubernetes, ưu tiên device plugin với resource limit và node pool tương ứng.
- [ ] Không dùng wildcard major/minor rộng nếu có thể quản lý đúng thiết bị.

### Mount

- [ ] Không mount container runtime socket hoặc thư mục chứa secret host không cần thiết.
- [ ] Chọn đúng bind/volume/tmpfs theo vòng đời dữ liệu.
- [ ] Dùng **--mount type=bind** và xác minh source tồn tại, owner phù hợp.
- [ ] Bind/ConfigMap/Secret volume chỉ đọc khi không cần ghi; kiểm tra quyền file.
- [ ] Root filesystem readonly, chỉ mở path ghi tạm/dữ liệu được phê duyệt.
- [ ] Mount propagation giữ mặc định private/None trừ khi có yêu cầu thật và review.
- [ ] Kiểm tra SELinux/AppArmor/permission; không tắt confinement để chữa lỗi tức thời.

### Policy và kiểm chứng

- [ ] Pod Security và admission policy chặn privileged/hostPath ngoài ngoại lệ.
- [ ] Nonroot, **allowPrivilegeEscalation=false**, drop capabilities và seccomp RuntimeDefault được kiểm tra.
- [ ] Đã chạy test âm: ghi vào readonly mount bị chặn; thiết bị không được cấp không xuất hiện/sử dụng được.
- [ ] Đã kiểm tra cấu hình thực tế bằng **docker inspect**, Pod spec và mountinfo.
- [ ] Có log/metrics để phát hiện mount, device access và đặc quyền bất thường.
- [ ] Nếu workload phải có ngoại lệ, lưu lý do, người phê duyệt, phạm vi và ngày rà soát.

## 16. Câu hỏi tự kiểm tra và ghi nhớ

**Câu hỏi 1.** Vì sao **--read-only** cho container không tự làm dữ liệu trong một bind mount **rw** trở thành readonly?

*Gợi ý:* Root filesystem và volume/bind mount có quyền ghi riêng biệt.

**Câu hỏi 2.** Sự khác nhau giữa **--device /dev/foo:/dev/foo:r** và **--mount type=bind,...,readonly** là gì?

*Gợi ý:* Một phía liên quan device cgroup và device node; phía còn lại quyết định filesystem path/mount.

**Câu hỏi 3.** Vì sao **--privileged** làm tăng đáng kể nguy cơ khi ứng dụng chỉ cần GPU?

*Gợi ý:* Nó mở thêm nhiều quyền kernel/device/LSM không liên quan tới thiết bị được yêu cầu.

**Câu hỏi 4.** Vì sao hostPath **readOnly: true** vẫn có rủi ro?

*Gợi ý:* Dữ liệu nhạy cảm vẫn có thể bị đọc; Pod còn phụ thuộc path thực trên node.

**Câu hỏi 5.** Cần xem những trường nào trong **docker inspect** để xác nhận cấu hình của lab A?

*Gợi ý:* **Privileged**, **ReadonlyRootfs**, **Devices**, **CapDrop**, **Mounts**, và quyền bind target.

**Câu hỏi 6.** Khi Pod yêu cầu **example.com/accelerator: 1** mà Pending, bước chẩn đoán đầu tiên là gì?

*Gợi ý:* Kiểm tra device plugin và allocatable resource trên node, không bật privileged.

**Câu hỏi 7.** Vì sao mount **docker.sock** có thể nguy hiểm hơn một file cấu hình chỉ đọc?

*Gợi ý:* Socket có thể cho phép điều khiển daemon tạo container/mount mới thay vì chỉ đọc một file.

**Ghi nhớ:**

- **Giới hạn thiết bị bằng quyền device cgroup và device mapping; giới hạn dữ liệu bằng mount scope/readonly.** Hai lớp cần được kiểm tra cùng UID/GID, capabilities, seccomp và LSM.
- **Không dùng --privileged hoặc hostPath rộng** khi có thể cấp một thiết bị, một thư mục hẹp hoặc một volume do runtime quản lý.
- **Read-only rootfs không đồng nghĩa toàn bộ mount readonly**; cần khai báo quyền cụ thể cho từng bind/volume.
- Trong Kubernetes, **device plugin + Pod Security/admission + workload identity** là hướng kiểm soát tốt hơn việc cho Pod truy cập node trực tiếp.
- Xác minh bằng cả cấu hình đã khai báo, trạng thái runtime thực tế và phép thử âm; theo dõi sự cố để kịp thời thu hồi ngoại lệ nguy hiểm.
