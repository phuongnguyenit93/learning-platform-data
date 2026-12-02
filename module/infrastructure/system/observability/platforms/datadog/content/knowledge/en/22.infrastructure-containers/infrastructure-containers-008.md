# Cấu hình volume, socket và quyền truy cập host

## 1. Mục tiêu học tập

Datadog Agent chạy trong container vẫn phải đọc một số nguồn bên ngoài container để quan sát host và các workload khác. Một đường dẫn tồn tại trên host chưa chắc xuất hiện trong Agent. Một socket đã được mount chưa chắc process có quyền kết nối. Một mount read-only cũng không tự biến giao thức phía sau socket thành giao thức chỉ đọc.

Cấu hình tốt bắt đầu từ tính năng cần thu, xác định nguồn dữ liệu và cấp đúng quyền cho đúng thành phần. Điều này vừa giúp dữ liệu chính xác, vừa làm việc chẩn đoán dễ hơn khi một phần metrics, logs hoặc traces bị thiếu.

Sau bài này, bạn có thể:

- Phân biệt bind mount, volume, namespace, quyền filesystem và quyền của API.
- Lập bảng nguồn host → đường dẫn trong container → thành phần sử dụng.
- Tách runtime socket khỏi APM/DogStatsD socket và xác định chiều kết nối.
- Kiểm tra UID/GID, quyền thư mục, cgroup/proc visibility và chính sách nền tảng.
- Nhận ra lỗi đường dẫn, socket không có listener, cấu hình read-only hoặc mount che mất dữ liệu.
- Kiểm chứng cấu hình trong lab mà không mở rộng quyền một cách mù quáng.

Ví dụ tập trung vào Linux Docker Engine. Windows named pipes, rootless runtime, Kubernetes, Docker Desktop và nền tảng được quản lý cần phương án tương thích riêng. Đối chiếu cấu hình theo Agent/runtime/version thực tế.

## 2. Đi từ capability tới quyền cần thiết

```mermaid
flowchart LR
    A[Tính năng cần quan sát] --> B[Nguồn dữ liệu hoặc endpoint]
    B --> C[Mount và namespace phù hợp]
    C --> D[Quyền của process và chính sách nền tảng]
    D --> E[Thành phần thu hoặc nhận dữ liệu]
    E --> F[Bằng chứng dữ liệu đúng]
```

Ví dụ:

| Mục tiêu | Nguồn hoặc endpoint cần xác định |
|---|---|
| Container inventory/metadata | Runtime API hoặc cơ chế nền tảng |
| CPU/memory container | Runtime/kernel/cgroup theo integration |
| Process/host visibility | Proc view và namespaces theo khả năng cần dùng |
| Logs dạng file | Đường log thật, symlink và quyền đọc |
| Traces qua UDS | Socket nhận traces do Agent tạo |
| DogStatsD qua UDS | Socket nhận metrics do thành phần tương ứng tạo |
| Tính năng kernel/network chuyên sâu | Component, kernel support và quyền riêng theo tính năng |

Không phải hàng nào cũng cần bật. Chọn chức năng trước, sau đó ghi vì sao từng mount hoặc quyền tồn tại.

## 3. Bind mount, volume và namespace

| Khái niệm | Vai trò | Điều nó không tự giải quyết |
|---|---|---|
| Bind mount | Đưa một file/thư mục từ máy chạy daemon vào container | Không tự cấp UID/GID hoặc API authorization |
| Docker volume | Cung cấp vùng lưu do runtime quản lý | Không tự là nội dung host proc/cgroup cần đọc |
| PID namespace | Phạm vi nhìn thấy tiến trình | Không thay thế mount cần thiết hoặc quyền đọc |
| Cgroup namespace/view | Phạm vi nhìn thấy cấu trúc cgroup | Không tự bảo đảm đủ dữ liệu mọi controller |
| Network namespace | Phạm vi interface, route và listener | Không thay thế đường UDS shared filesystem |

Bind source thuộc máy chạy Docker daemon. Nếu Docker CLI ở laptop kết nối daemon từ xa, đường source không tự lấy từ filesystem laptop. Mount cũng có thể che nội dung đã có sẵn trong image ở target. [Docker Bind Mounts](https://docs.docker.com/engine/storage/bind-mounts/).

Do đó, “mount thành công” chỉ xác nhận một phần cấu hình. Vẫn phải biết source là đúng đối tượng và process đọc nó theo đúng namespace.

## 4. Bảng mount cho container metrics cơ bản

Trong mô hình Agent container trên Linux Docker Engine, thường cần đối chiếu các nguồn sau:

| Source trên host lab | Target trong Agent | Ý nghĩa |
|---|---|---|
| `/var/run/docker.sock` | `/var/run/docker.sock` | Kết nối runtime Docker theo cách triển khai |
| `/proc` | `/host/proc` | Host proc view phục vụ khả năng thu được cấu hình |
| `/sys/fs/cgroup` | `/host/sys/fs/cgroup` | Cgroup view cho tài nguyên container |

Bản cài chuẩn Linux còn dùng host PID/cgroup namespace theo hướng dẫn. Đường mount và flags phải đi cùng topology, không chỉ copy riêng từng dòng. [Datadog Docker Agent](https://docs.datadoghq.com/containers/docker/).

Một runtime khác có thể dùng endpoint khác. Không tạo file tên `docker.sock` để làm cho một cấu hình Docker có vẻ hợp lệ trên host chỉ dùng containerd.

Nếu Agent nhìn thấy containers nhưng thiếu usage, runtime API có thể hoạt động trong khi proc/cgroup visibility chưa đủ. Nếu thấy metrics của riêng Agent, cần xem phạm vi host view và process đang được đọc.

## 5. Ví dụ lab với source rõ ràng

Giả định lab đã chọn một image Agent tương thích trong `DD_AGENT_IMAGE`; `DD_API_KEY` và `DD_SITE` đã được cấp cho môi trường chạy theo cơ chế quản lý cấu hình. Không ghi giá trị key vào source hoặc logs.

```sh
docker run --detach \
  --name dd-agent-hostlab \
  --env DD_SITE \
  --env DD_API_KEY \
  --pid=host \
  --cgroupns=host \
  --mount type=bind,source=/proc,target=/host/proc,readonly \
  --mount type=bind,source=/sys/fs/cgroup,target=/host/sys/fs/cgroup,readonly \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock,readonly \
  "$DD_AGENT_IMAGE"
```

Đây là ví dụ nền cho lab Linux rootful Docker, chưa bật mọi tính năng logs/APM hoặc kernel probe. Nếu host đã có Agent quản lý, mở rộng bản cài có chủ sở hữu rõ thay vì tạo thêm bộ thu trùng.

Dùng source tồn tại và đúng kiểu. Một typo có thể làm đường mong là socket thành thư mục trong một số cách khai báo mount. Đừng tự tạo source rỗng để bỏ qua lỗi: cần tìm endpoint thật của runtime.

Khi vận hành có kiểm soát, ghi version hoặc digest image đã chọn, cùng flags và mounts hiệu lực. Một tag image thay đổi có thể làm hành vi khác dù file cấu hình không đổi.

## 6. Mount read-only có ý nghĩa gì?

Read-only bind mount giới hạn ghi filesystem qua mount đó theo semantics của nền tảng. Nó không tự hạn chế các lệnh gửi qua một Unix domain socket.

Ví dụ, process kết nối được Docker socket vẫn tương tác với Docker API theo quyền daemon/authorization cho phép. Mount `:ro` không có nghĩa process chỉ được gọi các API đọc. Datadog cũng nêu sự khác biệt này trong hướng dẫn về [Docker socket access](https://docs.datadoghq.com/security/default_rules/j9z-sms-f3m/).

Vì vậy cần phân biệt:

```text
Quyền sửa file hoặc thư mục được mount.
Quyền kết nối vào socket.
Quyền thực hiện thao tác của giao thức phía sau socket.
```

Nếu kiến trúc dùng proxy hoặc cơ chế hạn chế API, xác nhận nó cho phép đủ thao tác Agent thực sự cần và bảo vệ endpoint theo thiết kế. Không coi mọi proxy có nhãn read-only là tương thích sẵn với tất cả integrations.

Application container gửi traces không cần runtime management socket chỉ vì Agent dùng socket đó để thu metadata.

## 7. UID, GID và quyền thư mục

Mount không tự thay chủ sở hữu file. Process vẫn có UID, primary group và supplementary groups, với mapping theo runtime/user namespace.

Khi gặp permission denied, kiểm tra:

- UID/GID thật của process truy cập.
- UID/GID và mode của source, socket hoặc file.
- Quyền đi qua từng thư mục cha.
- ACL hoặc chính sách bổ sung nếu có.
- User namespace/rootless mapping.
- Những nhóm process thực sự có lúc khởi động.

Tên group giống nhau ở host và container không bảo đảm cùng numeric GID. Thêm tên group trong image cũng chưa chứng minh process có group ID của socket host.

Không sửa bằng `chmod` mở rộng toàn bộ thư mục/socket cho mọi người. Chọn quyền nhóm hoặc cơ chế triển khai phù hợp và kiểm chứng đúng process. Một cấu hình chạy được khi đổi mọi thứ sang root chưa giải thích quyền nào thực sự cần.

Cũng không giả định UID 0 trong mọi container luôn có toàn bộ quyền host. User namespaces, capabilities và chính sách hệ thống có thể thay đổi kết quả.

## 8. Chính sách hệ thống và nền tảng

Ngay cả khi mode Unix có vẻ đủ, SELinux, AppArmor, seccomp, capabilities, mount policy hoặc chính sách orchestrator có thể ảnh hưởng thao tác.

Cách điều tra là tìm thao tác bị từ chối và component cần thực hiện nó. Ví dụ đọc một file host, truy cập socket hoặc dùng một khả năng kernel là các yêu cầu khác nhau.

Không tắt toàn bộ cơ chế bảo vệ hoặc relabel rộng các thư mục hệ thống như một bước thử mặc định. Dùng hướng dẫn của nền tảng và bản cài được hỗ trợ để điều chỉnh đúng phạm vi.

Trong Kubernetes, RBAC đọc metadata qua API khác với quyền filesystem đọc hostPath. ServiceAccount có quyền xem Pods không tự cho phép container đọc cgroup host. Ngược lại, hostPath mount có dữ liệu không tự tạo quyền truy vấn Kubernetes API.

Nếu nền tảng không cho phép host access, chọn đường tích hợp được hỗ trợ và ghi giới hạn coverage. Không cố giả lập một host đầy đủ bằng đường dẫn rỗng.

## 9. Proc và cgroup: đúng đường chưa đủ

Một target `/host/proc` cần thật sự chứa view host mong muốn. Cgroup view phải phù hợp cgroup version và cách runtime bố trí container.

Các câu hỏi cần trả lời:

```text
Source có thuộc đúng node không?
Agent có nhìn host PID/cgroup theo topology đã chọn không?
Cgroup v1/v2 và các controller cần thiết có sẵn không?
Quyền đọc có bị giới hạn ở một nhánh không?
Identity container có ghép được với nguồn metrics không?
```

Đừng thêm một mount cgroup v1 theo tên thư mục quen thuộc trên một host v2 rồi suy ra đủ dữ liệu. Đừng so Agent trong VM với host vật lý nếu chúng không cùng phạm vi.

Một số metric có thể không áp dụng với controller hoặc OS hiện tại. Thiếu metric cần được phân loại là không hỗ trợ, thiếu quyền, không có hoạt động hay dữ liệu chưa tới; không phải mọi trường hợp đều sửa bằng thêm mount.

## 10. Runtime socket và APM socket là hai endpoint khác nhau

| Socket | Bên phục vụ | Bên kết nối điển hình | Mục đích |
|---|---|---|---|
| Docker/runtime API | Runtime daemon | Agent hoặc client được cấp quyền | Metadata và thao tác runtime theo API |
| APM UDS | Agent Trace Agent theo cấu hình | Tracer ứng dụng | Gửi traces |
| DogStatsD UDS | Thành phần DogStatsD Agent | Client ứng dụng | Gửi metrics/events theo giao thức được hỗ trợ |

Tên cùng kết thúc `.socket` hoặc `.sock` không làm chúng tương đương. Không trỏ `DD_TRACE_AGENT_URL` tới Docker socket. Không mount Docker socket vào application container chỉ để nó gửi metrics/traces.

Với APM UDS, Agent cần tạo/listen endpoint, ứng dụng cần thấy cùng socket qua filesystem shared và có quyền kết nối. Với TCP, lại cần listener, network route và cấu hình endpoint; một mount UDS không sửa lỗi đường TCP mà tracer vẫn đang dùng.

## 11. Ví dụ chia sẻ thư mục APM socket

Giả định host lab có thư mục `/run/datadog-lab` được chuẩn bị với quyền phù hợp cho Agent và ứng dụng. Các fragments sau chỉ mô tả phần APM, phải ghép vào bản cài đúng cho môi trường.

Phía Agent:

```yaml
environment:
  DD_APM_ENABLED: "true"
  DD_APM_RECEIVER_SOCKET: /var/run/datadog/apm.socket
volumes:
  - type: bind
    source: /run/datadog-lab
    target: /var/run/datadog
```

Phía ứng dụng dùng tracer hỗ trợ cấu hình tương ứng:

```yaml
environment:
  DD_TRACE_AGENT_URL: unix:///var/run/datadog/apm.socket
volumes:
  - type: bind
    source: /run/datadog-lab
    target: /var/run/datadog
    read_only: true
```

Agent cần quyền tạo và quản lý socket trong thư mục. Ứng dụng cần quyền kết nối socket theo ownership/mode/policy; mount read-only không tự cấp quyền đó. Kiểm chứng cơ chế này trên runtime đang dùng. Cấu hình UDS của Datadog được mô tả tại [Tracing Docker Applications](https://docs.datadoghq.com/containers/docker/apm/).

Không mở port host cho UDS chỉ để làm socket hoạt động. Nếu chọn TCP thay thế, thiết kế listener và mạng riêng theo yêu cầu đường đó.

## 12. Mount thư mục hay mount một socket file?

Một socket do Agent tạo có vòng đời: tạo, đóng và có thể được tạo lại khi Agent restart. Bind trực tiếp vào một file socket có thể giữ tham chiếu tới đối tượng cũ trong một số bố trí, làm client không thấy endpoint mới như mong muốn.

Chia sẻ thư mục chứa socket giúp các bên thấy file mới theo đường dẫn, nhưng cần quản lý quyền thư mục và phạm vi các socket đặt trong đó. Không chia sẻ một thư mục rộng hơn cần thiết chỉ vì tiện.

Kiểm chứng sau Agent restart là một phần của bài lab:

```text
Agent tạo lại listener được không?
Ứng dụng có nhìn endpoint hiện tại không?
Client có retry/reconnect theo khả năng hỗ trợ không?
Có lỗi permission do ownership/mode mới không?
```

Không coi việc `ls` thấy một file socket là bằng chứng có process đang lắng nghe. Một path còn tồn tại có thể là endpoint cũ hoặc không đúng namespace.

## 13. Logs dạng file cần đúng source và symlinks

Thu container logs qua file cần Agent nhìn được đường log thật. Với Docker Linux, đường chuẩn thường liên quan `/var/lib/docker/containers`, nhưng data root và logging driver có thể khác.

Datadog hướng dẫn mount vùng container logs khi dùng file-based collection; ứng dụng có custom log file cần đặt file ở nơi Agent có thể truy cập. [Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

Kiểm tra:

- Ứng dụng ghi stdout/stderr hay file riêng?
- Runtime dùng logging driver nào?
- Source trên host thực sự ở đâu?
- File có xoay vòng hoặc đi qua symlink không?
- Target của symlink có còn nằm trong các paths Agent nhìn thấy không?
- Agent có quyền đọc file mới sau rotation không?

Không mount toàn bộ host root để giải quyết một đường log chưa tìm đúng. Cũng không coi mount file đơn lẻ luôn đủ khi ứng dụng rotate bằng đổi tên và tạo file mới.

Mount giúp nhìn file nhưng vẫn cần cấu hình Logs Agent, selection và parser. Metrics hoạt động không tự chứng minh logs đã bật.

## 14. Root filesystem read-only và đường ghi của Agent

Read-only root filesystem của container khác các mounts read-only từ host. Agent vẫn có một số nhu cầu ghi cho cấu hình được xử lý, runtime state, sockets hoặc chẩn đoán theo cách triển khai.

Tài liệu Datadog chỉ ra các paths như `/etc/datadog-agent`, `/opt/datadog-agent/run` và `/var/run/datadog` trong thiết kế ROFS, cùng các đường log/tmp tùy nhu cầu. Dùng cấu hình writable volumes được hỗ trợ thay vì chỉ bật rootfs read-only rồi bỏ qua lỗi. [Agent with Read-Only Root Filesystem](https://docs.datadoghq.com/containers/guide/readonly-root-filesystem/).

Nếu mount một thư mục cấu hình rỗng đè lên path có sẵn trong image, có thể che các checks mặc định. Chuẩn bị nội dung hoặc cơ chế khởi tạo theo thiết kế; đừng suy ra Agent start thành công là mọi check vẫn còn.

State của log tailing hoặc buffer cũng cần được hiểu trước khi thay volume. Xóa state để “dọn” có thể làm thay đổi việc đọc lại hoặc mất vị trí theo dõi theo cơ chế nguồn.

## 15. Tính năng cần quyền bổ sung

Một số khả năng quan sát process, kernel hoặc network có component và quyền riêng. Không coi cấu hình container metrics cơ bản là đủ cho mọi chức năng đó.

Lập một bảng yêu cầu:

```text
Tính năng cụ thể:
Component cần chạy:
OS/kernel/runtime được hỗ trợ:
Capability, mount hoặc namespace cần thêm:
Nguồn xác nhận và version:
Bằng chứng đầu ra:
Cách gỡ phần bổ sung khi không dùng:
```

Bật `privileged` có thể làm một phép thử vượt qua giới hạn nhưng không chỉ ra yêu cầu tối thiểu. Nó cũng có thể không sửa được sai endpoint, thiếu feature hoặc không tương thích kernel.

Chọn hướng dẫn của đúng tính năng và môi trường. Nếu một component phụ không chạy, không tự mở quyền của mọi application container; xác định process nào thực sự thực hiện thao tác.

## 16. Rootless, containerd, Windows và Docker Desktop

Các môi trường này không nên dùng bản cài Linux rootful nguyên trạng:

| Môi trường | Điều cần xác nhận |
|---|---|
| Rootless/user namespace | Socket theo user, UID mapping, quyền và coverage cgroup |
| containerd | Endpoint và integration tương ứng, không giả có Docker daemon |
| Windows containers | Named pipe, host paths, isolation mode và Agent support |
| Docker Desktop | Daemon và containers chạy ở lớp VM/WSL nào, bind source được cung cấp ra sao |
| Kubernetes | HostPath/node access, RBAC, security context và rollout theo chart/operator |
| Nền tảng managed/serverless | Có cho host mount không và dùng tích hợp thay thế nào |

Không hard-code socket path tìm được trên laptop cho tất cả nodes. Một path tồn tại nhưng thuộc runtime khác vẫn có thể trả về danh sách sai workload.

Ghi giới hạn dữ liệu khi nền tảng không cho access. Một đường thu ít quyền hơn có thể đáp ứng mục tiêu cụ thể, nhưng cần kiểm chứng chức năng còn lại thay vì gọi nó là tương đương toàn bộ host Agent.

## 17. Kiểm tra source, target và quyền bằng dữ liệu đọc

Một vài lệnh đọc có thể giúp lab Linux Docker, nếu các công cụ tương ứng có sẵn:

```sh
stat -c '%F %u %g %a %n' /var/run/docker.sock

docker inspect --format '{{json .Mounts}}' dd-agent-hostlab

docker exec dd-agent-hostlab id

docker exec dd-agent-hostlab agent status
```

Kết quả cần trả lời:

- Source là socket hay thư mục/file khác?
- Source/target và read-only flag hiệu lực có đúng kế hoạch không?
- Process hoặc người chạy lệnh có UID/GID nào? Thành phần con thực tế có khác không?
- Check hoặc receiver liên quan có báo lỗi cụ thể không?

Lệnh `id` trong một phiên exec chỉ là bằng chứng cho context được chạy; vẫn cần hiểu user của thành phần Agent thật. Không suy ra tất cả subprocess dùng cùng quyền nếu chưa xác nhận.

Tránh in toàn bộ `docker inspect` hoặc environment khi chỉ cần mounts, vì có thể lộ secret. Thông tin source paths cũng nên chỉ chia sẻ trong phạm vi cần điều tra.

## 18. Phân loại thông báo lỗi

| Hiện tượng | Giả thuyết cần kiểm tra |
|---|---|
| No such file or directory | Sai target/path, source chưa được mount, socket chưa được tạo |
| Source là directory thay vì socket | Typo hoặc cách mount đã tạo thư mục; endpoint runtime sai |
| Permission denied | UID/GID, thư mục cha, ACL hoặc policy |
| Connection refused | Path có nhưng listener không phục vụ tại thời điểm đó, hoặc endpoint sai |
| Read-only file system | Thành phần cần tạo state/socket nhưng path không có quyền ghi |
| Inventory có nhưng usage thiếu | Runtime access có, proc/cgroup hoặc integration còn thiếu |
| Metrics có nhưng traces không | Receiver/tracer/socket path là đường riêng |
| Hoạt động trước restart, sau đó lỗi | Socket được tạo lại, ownership đổi, mount tham chiếu cũ hoặc reconnect |
| Check biến mất sau mount config | Mount che nội dung mặc định hoặc cấu hình không được nạp |
| Chỉ một node lỗi | Source paths, GID, runtime hoặc policy khác giữa nodes |

Một thông báo có thể có nhiều nguyên nhân. Tìm bước cuối đã có bằng chứng và kiểm tra bước kế tiếp, không đổi cùng lúc path, quyền, image và endpoint.

## 19. Tình huống: socket có nhưng Agent không kết nối được

Host có `/var/run/docker.sock`; Agent cũng thấy path cùng tên nhưng báo permission denied. Người vận hành muốn đổi mode socket cho mọi user.

Điều tra có thứ tự có thể cho thấy numeric GID của socket khác nhóm mà process Agent nhận, hoặc policy nền tảng chặn thao tác. Việc thấy path không giải quyết hai lớp đó.

Hướng xử lý là xác nhận đúng process, source và cơ chế quyền được môi trường hỗ trợ. Nếu dùng supplementary group, phải gắn đúng GID theo deployment và kiểm tra hiệu lực sau khởi động; không chỉ tạo một group cùng tên trong image.

Sau sửa, kiểm chứng API cần dùng cùng metadata/metrics mong muốn. Một lần ping runtime thành công chưa chứng minh mọi thao tác thu thập hoặc cgroup visibility đều đủ.

## 20. Tình huống: APM mất sau Agent restart

Traces gửi được qua UDS trong lần chạy đầu. Sau Agent restart, ứng dụng lỗi kết nối dù socket path nhìn có vẻ vẫn tồn tại.

Các lớp cần kiểm tra:

1. Agent có tạo listener hiện tại và không báo lỗi ghi thư mục không?
2. Agent/app có thật sự chia sẻ cùng backing directory không?
3. Có bind trực tiếp socket file từ lần tồn tại cũ không?
4. Ownership/mode của socket mới có cho app process kết nối không?
5. Tracer có đang dùng UDS URL hay bị nguồn cấu hình khác đổi sang TCP?
6. Client đã thử reconnect và dữ liệu đang gửi tới đúng instance chưa?

Không xóa socket thủ công trong lúc producer còn hoạt động để thử may rủi. Sửa source/target, lifecycle hoặc quyền theo cơ chế hỗ trợ rồi kiểm chứng bằng một request lab.

## 21. Bài thực hành theo từng capability

Dùng host lab hoặc môi trường cô lập, dữ liệu giả và phạm vi quyền đã xác định.

Một trình tự:

1. Ghi runtime, cgroup, Agent version và bản mount/quyền mong muốn.
2. Bật phần container metrics cơ bản, kiểm tra inventory và usage của hai containers.
3. Ghi source/target cùng identity process để giải thích vì sao dữ liệu đọc được.
4. Nếu mục tiêu có APM UDS, thêm thư mục socket theo cấu hình riêng và gửi một request.
5. Kiểm tra listener, trace nhận được và quyền app không cần runtime management socket.
6. Restart Agent theo kế hoạch lab, xác nhận socket được tạo lại và đường gửi phục hồi.
7. Nếu mục tiêu có file logs, thêm đúng nguồn log lab cùng cấu hình thu, kiểm tra rotation có giới hạn.
8. Ghi mount/quyền nào phục vụ từng capability; loại phần lab không còn dùng theo quy trình quản lý của môi trường.

Không dùng host production để thử một quyền quá rộng rồi quan sát xem có hoạt động không. Mục tiêu bài thực hành là giải thích từng yêu cầu và bằng chứng, không phải làm mọi tính năng chạy bằng mọi quyền.

## 22. Mẫu hợp đồng truy cập host

```text
Capability và dữ liệu cần có:
OS / runtime / cgroup / Agent version:
Topology host/container/node:

Mỗi nguồn:
Source trên host hoặc endpoint nền tảng:
Target trong container:
Loại file/directory/socket:
Bên tạo/listen:
Bên đọc/connect:
Mount read-only hay read-write và lý do:
Namespace liên quan:
UID/GID/groups/policy cần thiết:
Đường cấu hình tham chiếu target:

Kiểm chứng:
Source đúng kiểu và đúng node:
Mount hiệu lực:
Quyền của process thực tế:
Check/receiver/listener hoạt động:
Dữ liệu nhận trong Datadog:
Restart/rotation/lifecycle:
Giới hạn hoặc capability chưa được xác nhận:

Vận hành:
Nguồn quản lý cấu hình:
Secret được cấp ở đâu, không ghi giá trị:
Thay đổi quyền/mount và cách quay lại:
Phạm vi cần dọn sau lab:
```

Mẫu giúp người vận hành biết một đường dẫn có mặt vì mục tiêu nào. Nó cũng ngăn việc thêm quyền để sửa một lỗi thực chất nằm ở cấu hình endpoint hoặc lifecycle.

## 23. Câu hỏi tự kiểm tra

1. Bind mount có tự cấp quyền UID/GID cho process không?
2. Source bind mount thuộc máy chạy Docker CLI hay Docker daemon?
3. Mount một thư mục rỗng lên cấu hình Agent có thể ảnh hưởng gì?
4. Read-only Docker socket mount có giới hạn mọi API call thành chỉ đọc không?
5. Vì sao numeric GID quan trọng hơn chỉ tên group giống nhau?
6. RBAC Kubernetes có thay thế hostPath filesystem permissions không?
7. Runtime socket và APM socket có bên phục vụ cùng mục đích không?
8. Vì sao app gửi traces không cần được mount Docker management socket?
9. Mount thư mục socket giúp xử lý vòng đời khác mount file socket thế nào?
10. Thấy file socket có đủ chứng minh listener đang hoạt động không?
11. Read-only root filesystem của Agent cần phối hợp writable paths ra sao?
12. Khi thiếu container usage nhưng inventory vẫn có, cần kiểm tra nguồn nào tiếp theo?

Hãy gắn mỗi mount, socket và quyền với một capability cụ thể, rồi kiểm chứng bằng process thật cùng dữ liệu nhận. Khi nguồn host, target container, namespace, UID/GID và lifecycle đều rõ, bạn có thể quan sát hạ tầng bằng Datadog mà vẫn giữ cấu hình truy cập có phạm vi và dễ chẩn đoán.
