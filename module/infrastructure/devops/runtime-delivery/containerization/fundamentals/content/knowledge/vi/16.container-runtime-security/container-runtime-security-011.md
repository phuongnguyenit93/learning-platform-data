# Rủi ro của privileged, host namespace và truy cập thiết bị host

Container dựa vào namespaces, cgroups, capabilities, seccomp và các cơ chế bảo mật của Linux để giới hạn những gì tiến trình bên trong có thể nhìn thấy và thực hiện trên host. Ba lựa chọn cấu hình có thể làm suy yếu ranh giới này đáng kể là chạy container ở chế độ **privileged**, chia sẻ **host namespace** và cấp quyền truy cập **thiết bị host**. Chúng thường xuất hiện trong workload cần quản trị hệ thống, giám sát host, truy cập GPU, thiết bị USB hoặc xử lý storage, nhưng cũng có thể biến một lỗi trong ứng dụng thành sự cố trên toàn máy.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này giải thích quyền mà các tùy chọn privileged, host PID/network/IPC/UTS/cgroup/user namespace và device mapping cung cấp, các kịch bản tấn công có thể xảy ra, cách kiểm tra cấu hình và cách thiết kế workload theo nguyên tắc quyền tối thiểu.

## 1. Ranh giới bảo mật của container

Container không phải máy ảo có kernel riêng. Các container trên cùng host thường dùng chung kernel Linux. Runtime tạo môi trường tiến trình được cô lập bằng nhiều cơ chế phối hợp:

- **Namespaces:** giới hạn góc nhìn về process, network, mount, IPC, hostname, user và cgroup.
- **Cgroups:** nhóm tiến trình và kiểm soát việc sử dụng CPU, memory, I/O cùng một số tài nguyên khác.
- **Linux capabilities:** chia quyền quản trị truyền thống thành các quyền nhỏ hơn.
- **Seccomp:** lọc system call mà tiến trình được phép gọi.
- **AppArmor/SELinux:** áp dụng chính sách kiểm soát truy cập bắt buộc khi host bật và cấu hình chúng.
- **Filesystem permissions:** kiểm soát quyền đọc, ghi và thực thi đối với file, thư mục và device node.

Các cơ chế này tạo thành nhiều lớp bảo vệ. Một container thông thường chạy với một tập capabilities giới hạn, namespace riêng, device access được kiểm soát và chính sách seccomp/LSM phù hợp. Khi bật privileged, chia sẻ namespace của host hoặc gắn thiết bị host, một hay nhiều lớp cô lập bị nới lỏng.

~~~text
Ứng dụng trong container
       |
       +-- namespaces: góc nhìn tài nguyên
       +-- capabilities: quyền kernel
       +-- seccomp / AppArmor / SELinux: syscall và truy cập
       +-- device policy: thiết bị được phép
       +-- cgroups: giới hạn tài nguyên
       |
       v
Linux kernel dùng chung với host
       |
       v
CPU / memory / filesystem / network / devices
~~~

Không có một tùy chọn đơn lẻ nào thay thế toàn bộ các lớp trên. Rủi ro tăng mạnh khi nhiều quyền rộng được kết hợp.

## 2. Chế độ privileged làm thay đổi điều gì?

Docker bật chế độ đặc quyền bằng:

~~~bash
docker run --privileged example/admin-tool:1.0
~~~

Container privileged được cấp quyền rộng hơn đáng kể so với container thông thường. Trên Docker Engine Linux, chế độ này thường:

- Cấp gần như toàn bộ Linux capabilities thay vì tập mặc định bị giới hạn.
- Cho phép truy cập rộng tới các thiết bị host thay vì device allowlist thông thường.
- Nới lỏng hoặc vô hiệu hóa một số lớp bảo vệ mặc định như seccomp và các hạn chế LSM tùy cấu hình/runtime.
- Cho phép thao tác với một số filesystem hoặc giao diện kernel mà container thường không được phép sử dụng.
- Làm tăng khả năng mount, quản trị network, quan sát tiến trình và tác động tới tài nguyên host nếu các quyền liên quan có hiệu lực.

Chi tiết chính xác phụ thuộc Docker Engine, container runtime, kernel và cấu hình AppArmor/SELinux/seccomp của host. Vì vậy, không nên suy ra mọi host đều có hành vi giống hệt nhau; hãy kiểm tra cấu hình thực tế.

Điểm quan trọng là privileged không chỉ thêm một capability cụ thể. Nó mở rộng nhiều quyền cùng lúc, khiến việc xác định quyền tối thiểu trở nên khó khăn. Một tiến trình bị khai thác trong container có thể có thêm công cụ để dò kernel, truy cập thiết bị, thay đổi cấu hình hệ thống hoặc tìm đường vượt qua ranh giới container.

## 3. Privileged không tự động có nghĩa là mọi host namespace đều được chia sẻ

Privileged và host namespace là hai nhóm cấu hình khác nhau:

- **Privileged** mở rộng capabilities, device access và các hạn chế bảo mật.
- **Host namespace** cho container dùng chung một namespace cụ thể với host, ví dụ PID hoặc network.

Một container có thể dùng host network mà không bật privileged. Một container privileged cũng không nhất thiết tự động dùng chung mọi namespace của host. Tuy nhiên, kết hợp hai nhóm này làm tăng đáng kể phạm vi tài nguyên mà tiến trình có thể nhìn thấy và tác động.

Không dùng privileged như cách sửa lỗi chung cho thông báo permission denied. Trước tiên cần xác định system call, capability, device hoặc mount cụ thể đang bị từ chối.

## 4. Rủi ro khi chia sẻ host PID namespace

Chạy container với host PID namespace:

~~~bash
docker run --rm --pid=host example/diagnostic:1.0
~~~

Container nhìn thấy process ID trong PID namespace của host thay vì chỉ nhìn thấy tiến trình thuộc namespace riêng. Điều này có thể cần cho một số công cụ giám sát host, nhưng làm giảm khả năng che giấu tiến trình giữa các workload.

Rủi ro gồm:

- Công cụ trong container có thể liệt kê tên tiến trình, PID, command line và một phần thông tin tiến trình host tùy quyền truy cập.
- Thông tin command line hoặc môi trường của process có thể vô tình chứa đường dẫn, tham số hoặc dữ liệu nhạy cảm.
- Nếu có quyền phù hợp như capabilities liên quan và quyền DAC/LSM cho phép, tiến trình có thể gửi signal, đọc thông tin hoặc tương tác sâu hơn với process host.
- Kết hợp host PID với CAP_SYS_PTRACE hoặc privileged làm tăng nguy cơ quan sát bộ nhớ và hoạt động của tiến trình khác.
- Một công cụ lỗi hoặc bị xâm nhập có thể tác động đến tiến trình ngoài container.

Host PID không tự động cấp quyền đọc mọi bộ nhớ hay kill mọi process. Kernel vẫn kiểm tra credentials, capabilities, ptrace access mode, LSM và các chính sách khác. Tuy nhiên, chia sẻ PID namespace làm lộ thêm đối tượng có thể bị nhắm tới và khiến sai cấu hình quyền nguy hiểm hơn.

Nếu chỉ cần theo dõi một ứng dụng, ưu tiên metrics endpoint, log, Docker API được giới hạn quyền hoặc agent chạy với quyền hẹp. Chỉ dùng host PID khi công cụ thực sự cần quan sát process trên host.

## 5. Rủi ro khi chia sẻ host network namespace

Chạy container với host network:

~~~bash
docker run --rm --network host example/network-tool:1.0
~~~

Container dùng network namespace của host. Trên Linux, container không có network stack riêng theo cách bridge network thông thường:

- Interface, địa chỉ IP, route và một số cấu hình network được chia sẻ với host.
- Tiến trình bind port trực tiếp trên network stack của host.
- Cổng publish bằng -p không có ý nghĩa như trong bridge mode và có thể bị bỏ qua.
- Xung đột port giữa container và tiến trình host có thể xảy ra.
- Tiến trình có thể quan sát nhiều thông tin network của host hơn.

Nếu container còn có CAP_NET_ADMIN hoặc privileged, tiến trình có thể có khả năng thay đổi interface, route, firewall hoặc cấu hình network host tùy quyền và chính sách kernel. Host network một mình không tự cấp CAP_NET_ADMIN, nhưng nó đặt tiến trình vào cùng network namespace nên capability bổ sung có thể tác động trực tiếp tới host.

Ví dụ, một ứng dụng bị xâm nhập có thể mở listener trên địa chỉ host, dò dịch vụ chỉ lắng nghe trên loopback hoặc gây xung đột cổng. Với network namespace riêng, các hành động này thường bị giới hạn trong network stack của container.

Ưu tiên bridge network, user-defined network, port publishing có chọn lọc hoặc macvlan/ipvlan khi kiến trúc thực sự yêu cầu địa chỉ riêng. Chỉ dùng host network khi lợi ích kỹ thuật rõ ràng và đã đánh giá tác động tới host.

## 6. Rủi ro khi chia sẻ host IPC namespace

Chạy container với host IPC:

~~~bash
docker run --rm --ipc=host example/worker:1.0
~~~

IPC namespace cô lập một số cơ chế giao tiếp liên tiến trình như System V IPC và POSIX message queue. Khi chia sẻ host IPC namespace, container có thể nhìn thấy hoặc tương tác với các đối tượng IPC của host theo quyền truy cập của chúng.

Rủi ro gồm:

- Lộ metadata hoặc dữ liệu trong shared memory segment mà tiến trình host cho phép truy cập.
- Tác động tới semaphore hoặc message queue dùng chung.
- Làm gián đoạn ứng dụng khác nếu tiến trình có quyền xóa hoặc sửa đối tượng IPC.
- Tạo xung đột tên hoặc tài nguyên IPC.

Host IPC thường không cần thiết cho ứng dụng web hoặc worker thông thường. Nếu cần chia sẻ IPC giữa một nhóm container, cân nhắc cơ chế chia sẻ IPC trong phạm vi project hoặc container được chọn thay vì dùng IPC namespace của toàn host.

## 7. Rủi ro khi chia sẻ host UTS namespace

UTS namespace cung cấp hostname và domain name riêng cho một nhóm tiến trình. Chạy:

~~~bash
docker run --rm --uts=host example/diagnostic:1.0
~~~

Container nhìn thấy hostname/domain name của host thay vì danh tính riêng. Điều này có thể làm lộ tên máy, quy ước đặt tên hoặc thông tin môi trường. Việc thay đổi hostname trong namespace dùng chung còn có thể ảnh hưởng các tiến trình khác nếu tiến trình có đủ quyền cần thiết.

Đa số ứng dụng chỉ cần hostname riêng hoặc DNS service discovery, không cần host UTS. Dùng hostname của container hoặc service name trong Docker network để giữ danh tính tách biệt.

## 8. Rủi ro khi chia sẻ host cgroup namespace

Docker có thể chạy container trong cgroup namespace của host:

~~~bash
docker run --rm --cgroupns=host example/monitor:1.0
~~~

Với cgroup namespace riêng, tiến trình thường thấy một góc nhìn được giới hạn tương ứng với cgroup của container. Với host cgroup namespace, tiến trình có thể nhìn thấy hierarchy cgroup rộng hơn của host.

Rủi ro gồm:

- Lộ cấu trúc workload, tên service và phân cấp tài nguyên trên host.
- Công cụ quản trị có thể nhắm tới cgroup ngoài phạm vi container nếu có quyền filesystem và quyền kernel tương ứng.
- Kết hợp mount cgroup filesystem ở chế độ ghi và capabilities phù hợp có thể làm thay đổi giới hạn tài nguyên hoặc ảnh hưởng workload khác.

Chia sẻ cgroup namespace không tự động cấp quyền ghi vào mọi cgroup. Quyền thực tế còn phụ thuộc mount, ownership, delegation, cgroup controller và capabilities. Dù vậy, không nên cấp host cgroup namespace cho ứng dụng chỉ để đọc một vài chỉ số. Ưu tiên metrics hoặc giao diện giám sát được giới hạn.

## 9. Rủi ro khi dùng host user namespace

Docker hỗ trợ tùy chọn:

~~~bash
docker run --rm --userns=host example/tool:1.0
~~~

Tùy chọn này yêu cầu container dùng user namespace của host thay vì user namespace được remap riêng cho container. Nếu host không dùng user namespace remapping, UID 0 trong container có thể tương ứng trực tiếp với root của host về mặt UID. Điều đó làm giảm một lớp bảo vệ quan trọng khi tiến trình trong container có lỗ hổng.

Phải phân biệt:

- **UID 0 trong container với user namespace riêng:** có thể được ánh xạ sang UID không đặc quyền trên host.
- **UID 0 trong host user namespace:** có danh tính root trong user namespace ban đầu của host; quyền thực tế vẫn bị giới hạn bởi capabilities, seccomp, LSM và các lớp khác.
- **Rootless Docker:** daemon và container chạy trong user namespace không đặc quyền, giảm quyền của runtime đối với host.

Không bật userns=host chỉ để khắc phục permission cho volume. Thay vào đó, thiết kế ownership UID/GID phù hợp, dùng user namespace remapping hoặc rootless mode nếu workload tương thích.

## 10. Host namespace không đồng nghĩa với quyền quản trị

Chia sẻ namespace làm tăng khả năng nhìn thấy và tương tác với tài nguyên, nhưng quyền thực hiện hành động vẫn chịu kiểm soát của kernel:

| Namespace chia sẻ | Tài nguyên được nhìn thấy/chia sẻ | Quyền bổ sung vẫn cần xem xét |
|---|---|---|
| PID | Process tree và PID của host | Signal, ptrace, đọc proc và quyền process |
| Network | Interface, route, socket và port của host | CAP_NET_ADMIN, quyền bind port và policy |
| IPC | Shared memory, semaphore, message queue | DAC, ownership và quyền IPC |
| UTS | Hostname/domain name | Quyền thay đổi UTS và capability phù hợp |
| Cgroup | Góc nhìn hierarchy cgroup của host | Quyền ghi cgroup, delegation và mount |
| User | Cùng user namespace với host | UID/GID, capabilities và quyền trong user namespace |

Một cấu hình có thể chia sẻ namespace nhưng vẫn không cho phép thao tác quản trị. Ngược lại, khi chia sẻ namespace cùng privileged, host path hoặc capability nhạy cảm, mức độ tác động có thể rất lớn.

## 11. Truy cập thiết bị host là gì?

Linux biểu diễn nhiều thiết bị bằng device node trong /dev. Hai nhóm chính:

- **Character device:** cung cấp luồng thao tác theo byte hoặc giao diện thiết bị, ví dụ một số thiết bị serial, terminal và GPU interface.
- **Block device:** cung cấp truy cập theo block, ví dụ ổ đĩa và một số thiết bị lưu trữ.

Mỗi device node có major/minor number, owner, group và permission. Tiến trình cần có quyền truy cập file device node và phải được kernel/device policy cho phép thực hiện thao tác tương ứng.

Một số ví dụ:

| Device node | Chức năng thường gặp | Rủi ro khi cấp quyền |
|---|---|---|
| /dev/sda | Block device lưu trữ | Có thể đọc/ghi trực tiếp dữ liệu trên ổ đĩa nếu được cấp quyền |
| /dev/ttyUSB0 | Thiết bị serial/USB | Có thể gửi lệnh hoặc đọc dữ liệu từ thiết bị nối ngoài |
| /dev/dri/* | GPU/DRM interface | Có thể truy cập tài nguyên GPU và bề mặt driver |
| /dev/kvm | KVM virtualization interface | Có thể tạo và điều khiển workload ảo hóa theo quyền được cấp |
| /dev/fuse | FUSE filesystem interface | Có thể tạo filesystem userspace và mở rộng bề mặt kernel/userspace |
| /dev/video* | Thiết bị video/camera | Có thể đọc dữ liệu hình ảnh hoặc luồng camera |

Tên và khả năng của device phụ thuộc phần cứng, driver và host. Không phải mọi host đều có các node trên.

## 12. Cấp một thiết bị bằng --device

Docker có thể gắn một device node cụ thể vào container:

~~~bash
docker run --rm \
  --device=/dev/ttyUSB0:/dev/ttyUSB0:r \
  example/serial-reader:1.0
~~~

Cú pháp tổng quát:

~~~text
--device=HOST_DEVICE:CONTAINER_DEVICE:PERMISSIONS
~~~

Các quyền truy cập thường dùng:

- **r:** cho phép đọc.
- **w:** cho phép ghi.
- **m:** cho phép tạo device node tương ứng trong phạm vi policy được hỗ trợ.

Nếu không chỉ rõ permission, Docker thường cấp quyền đọc, ghi và mknod theo mặc định của tùy chọn. Chỉ cấp quyền cần thiết. Ví dụ, ứng dụng chỉ đọc dữ liệu từ thiết bị serial thì không nên được cấp quyền ghi nếu driver/workflow không cần.

Ví dụ cấp quyền đọc/ghi cho một thiết bị:

~~~bash
docker run --rm \
  --device=/dev/ttyUSB0:/dev/ttyUSB0:rw \
  example/serial-controller:1.0
~~~

--device không biến container thành privileged. Nó cấp quyền với device cụ thể, còn capabilities, namespace, seccomp và LSM vẫn được quản lý riêng. Tuy nhiên, quyền đọc/ghi một thiết bị nhạy cảm vẫn có thể gây hậu quả nghiêm trọng.

## 13. Device cgroup rule và thiết bị xuất hiện động

Một số thiết bị được tạo sau khi container khởi động hoặc có nhiều node cùng major number. Docker hỗ trợ --device-cgroup-rule để bổ sung rule cho device controller:

~~~bash
docker run -d --name device-agent \
  --device-cgroup-rule='c 188:* rmw' \
  example/device-agent:1.0
~~~

Trong ví dụ, c chỉ character device, 188:* chỉ major 188 với mọi minor và rmw là các quyền đọc, ghi, tạo node. Đây là rule rộng cho một nhóm device; chỉ dùng khi thực sự cần và đã xác minh major number thuộc đúng loại thiết bị.

Device cgroup rule không tự tạo device node, không tự gắn node vào container và không tự cấp quyền Unix file permission. Nếu thiết bị được tạo động, runtime hoặc tiến trình quản lý thiết bị còn phải cung cấp node theo cách phù hợp.

Không dùng wildcard major/minor rộng nếu chỉ cần một thiết bị. Rule quá rộng có thể cho phép truy cập thiết bị khác được tạo sau này.

## 14. Rủi ro khi mount toàn bộ /dev

Một cách cấp quyền nguy hiểm là bind mount thư mục thiết bị của host:

~~~bash
docker run --rm \
  --mount type=bind,source=/dev,target=/dev \
  example/tool:1.0
~~~

Mount toàn bộ /dev có thể làm container nhìn thấy nhiều device node hơn nhu cầu. Kết hợp với quyền file, capabilities và device policy phù hợp, tiến trình bị xâm nhập có thể thử truy cập ổ đĩa, thiết bị đầu vào, GPU, thiết bị kernel hoặc các giao diện nhạy cảm khác.

Một số node như /dev/null, /dev/zero, /dev/random là thiết bị cơ bản thường được runtime cung cấp riêng. Không cần mount toàn bộ /dev chỉ để có các node tiêu chuẩn này.

Hãy dùng --device cho từng thiết bị cụ thể và giới hạn quyền r, w, m. Với ứng dụng cần truy cập GPU, dùng hướng dẫn của runtime/driver tương ứng để cấp đúng node và thư viện cần thiết.

## 15. Thiết bị block và nguy cơ tác động dữ liệu host

Cấp quyền ghi vào block device như /dev/sda có thể cho phép tiến trình gửi thao tác trực tiếp tới thiết bị lưu trữ. Tùy quyền và giao diện được expose, tiến trình có thể:

- Đọc dữ liệu ngoài filesystem của container.
- Ghi đè block, làm hỏng partition hoặc filesystem.
- Bỏ qua một số kiểm soát ở tầng ứng dụng và filesystem.
- Truy cập dữ liệu còn sót lại trên thiết bị.

Đây là quyền có mức rủi ro rất cao. Không cấp block device host cho ứng dụng thông thường, kể cả khi ứng dụng chỉ cần ghi file. Dùng volume, bind mount với quyền phù hợp hoặc storage service thay thế.

Nếu workload quản trị storage thực sự cần device, hãy cô lập trên host/VM riêng, giới hạn device và quyền, dùng dữ liệu thử nghiệm, có backup và quy trình phê duyệt vận hành.

## 16. Quyền truy cập thiết bị cần nhiều lớp cùng cho phép

Một device node xuất hiện trong container chưa đủ để bảo đảm ứng dụng có thể sử dụng nó. Cần xem xét đồng thời:

1. Device node có được gắn hoặc tạo trong container không?
2. Owner, group và mode của node có cho user trong container truy cập không?
3. Device cgroup có cho phép major/minor và thao tác r/w/m không?
4. Capabilities của tiến trình có đáp ứng yêu cầu của driver hoặc system call không?
5. Seccomp có chặn system call cần thiết không?
6. AppArmor/SELinux có cho phép truy cập node và ioctl tương ứng không?
7. Driver và thiết bị có hỗ trợ thao tác được yêu cầu không?

Ví dụ, thêm --device nhưng chạy ứng dụng bằng UID không thuộc group của thiết bị có thể vẫn gặp Permission denied. Khắc phục đúng là điều chỉnh group/ownership theo chính sách, không bật privileged ngay lập tức.

## 17. Rủi ro khi kết hợp nhiều quyền rộng

~~~text
Container thông thường
  |
  +-- capability giới hạn
  +-- namespace riêng
  +-- seccomp / LSM
  +-- device allowlist
  |
  v
Một host namespace được chia sẻ
  |
  v
Thêm host device hoặc capability nhạy cảm
  |
  v
Privileged + host namespace + host device
  |
  v
Tiến trình bị xâm nhập có nhiều đường tác động tới host
~~~

Một số kịch bản:

- Container chạy host PID, được CAP_SYS_PTRACE và bị khai thác: attacker có thể tìm cách quan sát hoặc tương tác với tiến trình host trong phạm vi kernel cho phép.
- Container chạy host network và có CAP_NET_ADMIN: lỗi trong ứng dụng có thể dẫn tới thay đổi network host.
- Container privileged, mount host filesystem ở chế độ ghi: attacker có thể sửa file cấu hình hoặc nội dung trên host nếu các lớp quyền còn lại cho phép.
- Container có quyền ghi block device: lỗi hoặc lệnh độc hại có thể phá hủy dữ liệu trên thiết bị.
- Container có host cgroup namespace và quyền ghi cgroup: tiến trình có thể làm thay đổi giới hạn hoặc trạng thái tài nguyên của workload khác nếu hierarchy cho phép.

Đây là các kịch bản rủi ro, không phải kết quả tự động của từng flag riêng lẻ. Hành động cuối cùng còn phụ thuộc capability, UID mapping, LSM, device policy và kernel.

## 18. Ví dụ cấu hình nguy hiểm

~~~bash
docker run -d --name system-agent \
  --privileged \
  --pid=host \
  --network=host \
  --ipc=host \
  --cgroupns=host \
  --userns=host \
  --volume /:/host \
  example/system-agent:latest
~~~

Cấu hình này kết hợp privileged, nhiều host namespace, host user namespace và mount toàn bộ filesystem host. Nếu tiến trình trong container bị xâm nhập, attacker có thể có bề mặt tác động rất rộng tới host. Đây không phải cấu hình mặc định phù hợp cho agent giám sát hay ứng dụng production.

Việc mount / vào /host cũng tạo quyền truy cập filesystem host riêng biệt với việc chia sẻ mount namespace. Chỉ cần một trong các cơ chế rộng này đã có thể tạo rủi ro; kết hợp tất cả làm giảm mạnh hiệu quả của lớp cô lập.

## 19. Thay privileged bằng capabilities tối thiểu

Nếu ứng dụng cần một quyền kernel cụ thể, hãy xác định capability cần thiết rồi chỉ thêm quyền đó:

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  example/web:1.0
~~~

Ví dụ này bỏ toàn bộ capabilities mặc định rồi thêm NET_BIND_SERVICE để bind cổng đặc quyền trong phạm vi network namespace của container. Đây chỉ là minh họa; ứng dụng thực tế có thể cần một tập quyền khác.

Một số capability nhạy cảm:

| Capability | Khả năng chính | Lưu ý |
|---|---|---|
| CAP_SYS_ADMIN | Nhiều thao tác quản trị kernel, mount và namespace | Rất rộng, thường cần đánh giá như quyền đặc biệt nguy hiểm |
| CAP_SYS_PTRACE | Ptrace/quan sát tiến trình theo policy | Đặc biệt nhạy khi kết hợp host PID |
| CAP_NET_ADMIN | Quản trị network interface, route và firewall trong network namespace áp dụng | Nguy hiểm khi dùng host network |
| CAP_SYS_MODULE | Nạp/gỡ kernel module trong phạm vi quyền kernel cho phép | Có thể tác động toàn host |
| CAP_MKNOD | Tạo device node | Còn phụ thuộc device cgroup và các kiểm soát khác |
| CAP_DAC_OVERRIDE | Bỏ qua một số kiểm tra permission DAC | Có thể mở rộng khả năng đọc/ghi file |

Không thêm CAP_SYS_ADMIN như giải pháp chung cho lỗi mount hoặc permission. Tìm capability hẹp hơn hoặc chuyển tác vụ đặc quyền sang một thành phần host riêng có API giới hạn.

## 20. Kết hợp no-new-privileges, seccomp và LSM

Có thể tăng cường container bằng các tùy chọn:

~~~bash
docker run -d --name api \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --read-only \
  --pids-limit=100 \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --user=10001:10001 \
  example/api:1.0
~~~

Ý nghĩa:

- Bỏ capabilities không cần thiết.
- Ngăn tiến trình đạt thêm privilege qua một số cơ chế như setuid/setgid hoặc file capabilities.
- Dùng root filesystem chỉ đọc.
- Giới hạn số process.
- Cấp filesystem tạm riêng cho /tmp.
- Chạy bằng UID/GID không đặc quyền.

Giữ seccomp profile mặc định hoặc dùng profile hẹp theo ứng dụng. Trên host bật AppArmor/SELinux, giữ policy phù hợp và chỉ tạo ngoại lệ có phạm vi nhỏ. Không dùng seccomp=unconfined, apparmor=unconfined hoặc tắt SELinux để xử lý lỗi khi chưa xác định nguyên nhân.

## 21. Cấu hình device tối thiểu thay cho privileged

Giả sử ứng dụng cần đọc dữ liệu từ một thiết bị serial cụ thể. Có thể cấp đúng device và quyền chỉ đọc:

~~~bash
docker run --rm \
  --user=10001:20 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --device=/dev/ttyUSB0:/dev/ttyUSB0:r \
  example/serial-reader:1.0
~~~

UID/GID ví dụ cần được điều chỉnh theo owner/group thật của thiết bị trên host. Nếu ứng dụng cần ghi, cấp rw sau khi xác nhận nhu cầu. Không cấp m nếu ứng dụng không cần tạo device node.

Nếu thiết bị xuất hiện động, dùng device manager hoặc runtime integration phù hợp để cung cấp node mới. Chỉ thêm device cgroup rule với major/minor cụ thể khi cần, tránh wildcard rộng.

## 22. Dùng user namespace remapping hoặc rootless

User namespace giúp ánh xạ UID/GID trong container sang UID/GID khác trên host. Khi root trong container được ánh xạ thành một UID không đặc quyền trên host, một số tác động nếu container bị xâm nhập sẽ được giới hạn.

Docker có thể hỗ trợ user namespace remapping qua cấu hình daemon hoặc rootless mode. Cần xem xét:

- UID/GID của bind mount và named volume.
- Khả năng truy cập device node.
- Các ứng dụng cần bind port thấp hoặc thao tác kernel.
- Storage driver và plugin tương thích.
- Quy trình backup/restore giữ ownership.

Rootless mode chạy daemon/container trong user namespace không đặc quyền, giúp giảm quyền quản trị của daemon trên host. Nó không loại bỏ mọi rủi ro và có một số giới hạn về network, storage, cgroup và thiết bị.

Không tắt user namespace chỉ để tránh xử lý permission. Hãy xác định mapping và cấp quyền trên thư mục/thiết bị đúng cách.

## 23. Ví dụ Docker Compose với quyền tối thiểu

Một service API thông thường không cần privileged hoặc host namespace:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 100
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
~~~

Nếu một service thực sự cần device, khai báo riêng:

~~~yaml
services:
  serial-reader:
    image: example/serial-reader:1.0
    user: "10001:20"
    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:r"
~~~

Compose field và mức hỗ trợ có thể khác theo phiên bản/platform. Render cấu hình bằng docker compose config, sau đó inspect container thực tế để xác nhận quyền, namespace và device mapping.

## 24. Khi nào có thể cần host namespace hoặc privileged?

Một số workload hệ thống có nhu cầu đặc biệt:

| Nhu cầu | Cơ chế có thể cần | Hướng giới hạn |
|---|---|---|
| Agent giám sát process host | Host PID hoặc giao diện metrics host | Chỉ bật PID nếu không có API metrics phù hợp; bỏ capabilities không cần |
| Công cụ quản trị network host | Host network và có thể CAP_NET_ADMIN | Tách thành service quản trị riêng, giới hạn quyền và thời gian chạy |
| Ứng dụng cần thiết bị serial | Một device cụ thể | Dùng --device với quyền r/w tối thiểu |
| Workload GPU | Các device node GPU và thư viện runtime tương ứng | Dùng GPU runtime/toolkit, không bật privileged chỉ để GPU hoạt động |
| Công cụ filesystem userspace | /dev/fuse và capability phù hợp theo use case | Chỉ cấp FUSE device và quyền tối thiểu |
| Công cụ kiểm tra cgroup host | Có thể cần góc nhìn cgroup rộng | Ưu tiên metrics; chỉ cấp cgroup namespace/mount đọc khi cần |

Nếu không thể tránh host namespace hoặc quyền đặc biệt, hãy cô lập workload trên host/VM chuyên dụng, dùng image tin cậy, giảm network exposure, giới hạn thời gian chạy, giám sát hành vi và có quy trình thu hồi quyền.

## 25. Kiểm tra cấu hình container đang chạy

Không chỉ đọc Dockerfile hoặc Compose YAML. Kiểm tra cấu hình thực tế mà Docker đã tạo:

~~~bash
docker inspect system-agent
~~~

Các trường cần chú ý trong HostConfig và cấu hình container:

| Trường | Điều cần xác minh |
|---|---|
| Privileged | Có bật chế độ privileged không |
| PidMode | Có dùng host PID namespace không |
| NetworkMode | Có dùng host network không |
| IpcMode | Có dùng host IPC namespace không |
| UTSMode | Có dùng host UTS namespace không |
| CgroupnsMode | Có dùng host cgroup namespace không |
| UsernsMode | Có dùng host user namespace không |
| Devices | Những device node nào được cấp |
| DeviceCgroupRules | Có rule device rộng không |
| CapAdd / CapDrop | Capabilities nào được thêm/bỏ |
| SecurityOpt | Seccomp, AppArmor, SELinux và no-new-privileges |
| ReadonlyRootfs | Root filesystem có read-only không |
| Binds / Mounts | Host path nào được mount và có read-only không |

Có thể lọc một số trường bằng Go template:

~~~bash
docker inspect --format \
  'privileged={{.HostConfig.Privileged}} pid={{.HostConfig.PidMode}} network={{.HostConfig.NetworkMode}} ipc={{.HostConfig.IpcMode}} cgroupns={{.HostConfig.CgroupnsMode}} userns={{.HostConfig.UsernsMode}}' \
  system-agent
~~~

Tên field và khả năng hiển thị phụ thuộc Docker API version. Nếu template không hỗ trợ field, kiểm tra output inspect của phiên bản đang chạy. Không chia sẻ toàn bộ inspect output công khai nếu có environment hoặc mount path nhạy cảm.

## 26. Kiểm tra process và namespace từ Linux host

Trên Linux host, có thể xem namespace của PID:

~~~bash
readlink /proc/1/ns/pid
readlink /proc/CONTAINER_PID/ns/pid
readlink /proc/CONTAINER_PID/ns/net
readlink /proc/CONTAINER_PID/ns/ipc
~~~

Thay CONTAINER_PID bằng PID init của container trên host. Nếu inode namespace trùng với namespace host tương ứng, container có thể đang chia sẻ namespace đó. Cần xác định đúng PID và namespace, đặc biệt khi dùng PID namespace lồng nhau hoặc container runtime khác.

Xem process của container:

~~~bash
docker top system-agent
~~~

Không dùng host PID chỉ vì docker top hoặc metrics chưa thuận tiện. Docker cung cấp nhiều giao diện quan sát mà không cần đưa toàn bộ process namespace của host vào container.

## 27. Quy trình xử lý khi ứng dụng yêu cầu privileged

Khi đội phát triển yêu cầu bật privileged, hãy thu thập bằng chứng cụ thể:

1. Xác định thao tác thất bại: mount, ioctl, bind port, đọc device, signal process hay system call nào.
2. Đọc lỗi và log kernel/runtime để xác định lớp từ chối.
3. Kiểm tra UID/GID, file permission, device node và mount options.
4. Xác định capability hoặc system call thật sự cần thiết.
5. Kiểm tra seccomp, AppArmor/SELinux và device cgroup policy.
6. Thử thêm đúng capability hoặc device trong môi trường lab.
7. Xác nhận ứng dụng vẫn hoạt động khi giữ namespace riêng.
8. Ghi cấu hình tối thiểu vào nguồn triển khai và kiểm tra bằng inspect.
9. Chạy thử theo workload thực tế, quan sát host và có phương án rollback.

Nếu yêu cầu vẫn cần privileged, cần ghi rõ lý do kỹ thuật, tài nguyên host mà workload sẽ truy cập, tác động nếu tiến trình bị xâm nhập và biện pháp cô lập bổ sung.

## 28. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Ứng dụng báo Permission denied với device | UID/GID, mode hoặc LSM không cho phép | Kiểm tra owner/group, ACL, SELinux/AppArmor và device mapping |
| Device node có trong container nhưng open thất bại | Device cgroup hoặc policy khác chặn | Kiểm tra r/w/m, major/minor và runtime |
| Host network không bind được port | Port đã được host process khác sử dụng hoặc thiếu quyền | Kiểm tra socket/port và quyền bind |
| Không thấy process host | Container vẫn dùng PID namespace riêng | Xác định có thực sự cần host PID hay dùng metrics |
| Process host hiện ra nhưng không đọc được thông tin | DAC, ptrace policy, LSM hoặc capability giới hạn | Cấp giao diện metrics hoặc quyền hẹp đúng nhu cầu |
| Bật privileged mới hết lỗi | Có một hoặc nhiều lớp bảo vệ đang chặn | Tìm chính xác capability, syscall, device hoặc LSM rule cần thiết |
| GPU không hoạt động | Thiếu device node, driver/library hoặc runtime integration | Dùng GPU toolkit/runtime và cấp device cụ thể |
| Container sửa được file host ngoài dự kiến | Bind mount host path có quyền ghi hoặc privileged | Thu hẹp mount, chuyển read-only và giảm quyền |
| Thay đổi network ảnh hưởng host | Host network kết hợp quyền quản trị network | Bỏ host network hoặc loại CAP_NET_ADMIN |
| Cấu hình YAML có vẻ an toàn nhưng container vẫn privileged | File override hoặc runtime option đã bật quyền rộng | Render Compose và inspect container cuối cùng |

## 29. Checklist bảo mật trước khi triển khai

Trước khi đưa container lên host dùng chung, xác nhận:

- Không bật privileged nếu chưa có yêu cầu kỹ thuật cụ thể.
- Không chia sẻ host PID, network, IPC, UTS, cgroup hoặc user namespace theo mặc định.
- Không mount toàn bộ /dev hoặc / của host.
- Chỉ cấp device node thực sự cần và quyền r/w/m tối thiểu.
- Không cấp quyền ghi vào block device host cho ứng dụng thông thường.
- Capabilities được drop trước, sau đó chỉ add quyền cần thiết.
- no-new-privileges được bật nếu tương thích.
- Seccomp và AppArmor/SELinux vẫn được áp dụng phù hợp.
- Root filesystem read-only khi ứng dụng cho phép.
- Ứng dụng chạy bằng UID/GID không đặc quyền.
- User namespace remapping hoặc rootless mode được cân nhắc.
- Host path mount được thu hẹp và read-only khi có thể.
- Port và network exposure được giới hạn.
- Device cgroup rules không dùng wildcard rộng ngoài nhu cầu.
- Docker inspect đã được kiểm tra sau khi triển khai.
- Có giám sát hành vi, log và quy trình thu hồi quyền.
- Workload cần quyền cao được cô lập trên host/VM chuyên dụng khi phù hợp.

## Kết luận

Privileged, host namespace và host device access đều có thể làm giảm đáng kể ranh giới cô lập của container. Privileged mở rộng capabilities, device access và nới lỏng một số lớp bảo vệ; host PID/network/IPC/UTS/cgroup/user namespace làm tiến trình nhìn thấy hoặc dùng chung tài nguyên host; còn device mapping có thể trao quyền trực tiếp lên phần cứng hoặc storage. Các quyền này không tự động tương đương quyền root toàn host trong mọi cấu hình, nhưng khi kết hợp với capabilities, host path và lỗi ứng dụng, hậu quả có thể lan ra ngoài container. Hãy xác định nhu cầu cụ thể, cấp đúng capability hoặc device tối thiểu, giữ namespace riêng khi có thể, kiểm tra cấu hình bằng docker inspect và cô lập riêng workload thực sự cần quyền đặc biệt.
