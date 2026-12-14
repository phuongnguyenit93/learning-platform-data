# Phân biệt rootless runtime với chạy ứng dụng bằng người dùng thường

> **Bối cảnh:** Bài thuộc chương **Chạy rootless** trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container từ thiết kế/build image, quét lỗ hổng và SBOM, bảo vệ registry, giới hạn đặc quyền Linux, quản lý secrets và chính sách Pod/Kubernetes đến giám sát runtime, ứng phó sự cố. Ở bài này, chúng ta phân biệt **danh tính của tiến trình ứng dụng**, **đặc quyền của engine/runtime** và **cách kernel ánh xạ UID/GID giữa container với host**.

Một Dockerfile khai báo `USER 10001:10001` là bước giảm đặc quyền hữu ích, nhưng **không có nghĩa Docker daemon đã chạy rootless**. Ngược lại, một daemon rootless có thể chạy container mà bên trong thấy `uid=0(root)`; UID 0 đó thường được ánh xạ sang một danh tính **không đặc quyền trên host**. Hai câu này không mâu thuẫn: chúng mô tả **hai ranh giới bảo mật khác nhau**. Cấu hình đúng có thể kết hợp cả hai.

## 1. Mục tiêu học tập

Kết thúc bài, người học có thể:

1. Giải thích sự khác nhau giữa **rootful engine**, **rootless engine/runtime**, **non-root application process** và **user namespace remapping**.
2. Đọc `id`, `/proc/self/uid_map`, `/proc/self/gid_map` và một số thông tin engine để phân biệt **UID trong container** với **UID trên host** mà không dựa vào username.
3. Mô tả vai trò của `/etc/subuid`, `/etc/subgid`, `newuidmap`/`newgidmap`, rootless networking, cgroup delegation và storage khi triển khai rootless.
4. So sánh Docker rootless, Docker rootful với `--user`, rootful với `userns-remap`, Podman rootless và user namespace của Pod Kubernetes.
5. Chẩn đoán những lỗi thông dụng về bind mount, cổng đặc quyền, cgroup và quyền tới runtime socket theo bằng chứng.
6. Chọn biện pháp phòng vệ phù hợp, nhận diện những **giới hạn** của rootless và xây dựng bài kiểm thử chức năng lẫn bảo mật.

## 2. Tình huống mở đầu: “Chúng ta đã đặt USER rồi, sao vẫn có nguy cơ?”

Đội DevSecOps vận hành một máy CI để build và thử container. Dockerfile của dịch vụ `orders-api` có:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /opt/orders
COPY . .
USER 10001:10001
CMD ["python", "app.py"]
~~~

Khi chạy `docker exec ... id`, người học thấy `uid=10001 gid=10001` nên kết luận: “CI runner không thể đụng tới host với quyền root.”

Tuy nhiên, trên máy CI, Docker Engine có thể vẫn sử dụng daemon rootful. Nếu tài khoản CI có quyền truy cập không hạn chế tới Docker daemon socket, tài khoản đó có thể đưa ra các yêu cầu quản lý container qua **daemon có quyền cao**, kể cả khi container ứng dụng đang chạy non-root.

Đây là hai câu hỏi cần trả lời riêng:

- **Ứng dụng bên trong container có UID/GID nào?** Kiểm tra `USER`, `--user` hoặc `runAsUser` và danh tính thực tế.
- **Thành phần cung cấp API tạo và quản lý container trên host đang chạy với quyền nào?** Kiểm tra daemon/engine, socket, user namespace và thông tin runtime.

> **Kết luận ban đầu:** `USER 10001` giảm quyền của tiến trình ứng dụng. **Rootless mode** hướng đến giảm đặc quyền host của engine và các thành phần liên quan. Không được suy ra một thuộc tính từ thuộc tính kia.

## 3. Tách ba lớp danh tính để không nhầm root

### 3.1. Lớp A — Danh tính bên trong container

Tiến trình Linux có UID, GID, các nhóm bổ sung và capability. UID 0 **trong namespace tương ứng** được gọi là root. UID 10001 thường là danh tính ứng dụng non-root; username `app`, `node` hoặc `www-data` chỉ là tên ánh xạ và không nhất thiết có cùng số UID giữa các image.

Các cách đặt danh tính ứng dụng:

~~~dockerfile
# Dockerfile: giá trị mặc định khi chạy image.
USER 10001:10001
~~~

~~~bash
# Docker: ghi đè người dùng mặc định của image cho container lab.
docker run --rm --user 10001:10001 <image-lab> id
~~~

~~~yaml
# Trích đoạn Kubernetes securityContext.
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
~~~

Ba phương án trên chủ yếu nói **process chạy với danh tính nào**. Không tự sửa ownership của image/volume, không đổi quyền Kubernetes service account và **không cho biết daemon runtime có chạy dưới root của host hay không**.

### 3.2. Lớp B — Danh tính của engine/daemon trên host

Docker Engine truyền thống thường có một `dockerd` chạy với quyền cao trên host; daemon điều khiển việc tạo container thông qua runtime. **Rootless Docker** cho phép daemon và các thành phần liên quan chạy dưới tài khoản host không phải UID 0, với sự hỗ trợ của user namespaces và các công cụ phụ trợ.

Podman có kiến trúc khác Docker daemon truyền thống: nhiều tác vụ có thể được chạy không cần một daemon quản lý liên tục. **Rootless Podman** thực thi công việc dưới danh tính người dùng host không đặc quyền. Nếu bật Podman API service/socket thì **socket của user** vẫn phải được quản lý an toàn; “daemonless” không có nghĩa không tồn tại bất kỳ API nào trong hệ thống.

### 3.3. Lớp C — Ánh xạ UID/GID do kernel thực hiện

**User namespace** cung cấp ánh xạ từ UID/GID bên trong namespace sang những UID/GID bên ngoài. Ví dụ, UID 0 trong container có thể ánh xạ sang UID 1000 của tài khoản người dùng trên host.

~~~text
Không dùng user namespace riêng (minh họa):
  Container UID 0     -> host UID 0
  Container UID 10001 -> host UID 10001

Rootless engine với ánh xạ UID (ví dụ minh họa):
  Container UID 0     -> host UID 1000 (tài khoản vận hành engine)
  Container UID 1     -> một UID được cấp trong dải subordinate
  Container UID 10001 -> một UID khác thuộc dải subordinate
~~~

Trong thực tế, số cụ thể phụ thuộc mapping, nested namespaces, cấu hình engine, các tùy chọn giữ UID và kernel. Không lấy ví dụ trên làm kết quả mặc định bắt buộc của mọi Docker/Podman hoặc mọi volume.

### 3.4. Sơ đồ hai ranh giới

~~~mermaid
flowchart TB
  subgraph R["Host dùng runtime rootful"]
    A["Tài khoản CI không phải root"] --> B["API/socket của daemon"]
    B --> C["Daemon rootful trên host"]
    C --> D["Container app: UID 10001"]
  end
  subgraph L["Host dùng runtime rootless"]
    E["Tài khoản host UID 1000"] --> F["Engine / daemon rootless"]
    F --> G["Container: UID 0 hoặc UID 10001 trong user namespace"]
    G --> H["Ánh xạ thành UID không đặc quyền trên host"]
  end
~~~

Sơ đồ mô tả **khác biệt về mô hình quyền**; không có ý nói rootless tự ngăn mọi cách tấn công vào kernel, mọi mount hoặc mọi credential.

## 4. Bảng so sánh: bốn cơ chế không đồng nghĩa

| Phương án | Engine/daemon trên host | UID của app trong container | User namespace / host mapping | Điều chủ yếu được cải thiện |
|---|---|---|---|---|
| **Rootful Docker, app mặc định root** | Daemon thường root | Có thể UID 0 | Thường không remap nếu chưa cấu hình | Không có lợi ích non-root; nên tránh khi không cần |
| **Rootful Docker + `USER`/`--user`** | Daemon **vẫn root** | UID không phải 0 | Không tự đổi mapping | Giảm quyền trực tiếp của tiến trình ứng dụng |
| **Rootful Docker + `userns-remap`** | Daemon **vẫn root** | Có thể UID 0 trong namespace | UID được remap sang dải không đặc quyền trên host | Hạn chế một số tác động lên host filesystem của tiến trình container |
| **Rootless Docker** | Daemon dưới host user không phải root | Có thể UID 0 **trong container** hoặc UID khác | User namespace/rootless mapping | Giảm quyền host của daemon và container so với rootful mặc định |
| **Rootless Podman** | Chạy bằng host user không đặc quyền; thường không có daemon liên tục | Có thể UID 0 trong container | User namespace; có thể hỗ trợ `keep-id` theo cấu hình | Giảm quyền host của quá trình tạo/chạy container |
| **Kubernetes Pod `runAsNonRoot`** | **Không xác định từ Pod field này** | Non-root theo chính sách Pod | Không tự bật user namespace | Giảm quyền process ứng dụng ở cấp Pod |
| **Kubernetes Pod user namespace** | Kubelet/CRI do node quản lý; không tự rootless | Tùy `runAsUser`/image | Kernel remap theo cấu hình và hỗ trợ runtime | Cô lập UID/GID của Pod khỏi danh tính host |

Các tình huống có thể **kết hợp**. Ví dụ Docker rootless + `USER 10001:10001`, hoặc Kubernetes user namespaces + `runAsNonRoot: true`. Ngược lại, chỉ gọi `docker run --user 10001` không phải cách “bật rootless Docker”.

**Từ khóa khi review kiến trúc:** Hỏi chính xác “*rootless của thành phần nào?*” — daemon, tiến trình container, namespace của Pod hay một công cụ build — thay vì chỉ hỏi “có rootless không?”.

## 5. User namespace: chìa khóa để hiểu rootless

### 5.1. Hai bảng ánh xạ

Linux công bố ánh xạ UID/GID của một tiến trình qua:

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Mỗi dòng thường có ba cột:

~~~text
ID bắt đầu ở namespace này    ID bắt đầu ở namespace cha    số lượng ID
~~~

Ví dụ **minh họa**, không phải kết quả mặc định:

~~~text
# uid_map quan sát từ một namespace giả định
         0       1000          1
         1     231072      65536
~~~

Diễn giải:

- UID 0 trong namespace ánh xạ đến UID 1000 ở namespace cha.
- UID từ 1 trở đi trong khoảng được định nghĩa ánh xạ vào dải subordinate từ 231072.
- Bảng ánh xạ trong các namespace **lồng nhau** có thể cần xét nhiều cấp để tìm UID ở host ban đầu.

Không có một quy tắc rằng UID 10001 trong mọi container rootless chắc chắn là 241072. Cần xem mapping thực của **đúng container/process**.

### 5.2. Subordinate IDs là gì?

Các file `/etc/subuid` và `/etc/subgid` trên nhiều Linux distribution quản lý những dải UID/GID **được cấp để ánh xạ** cho user namespaces. Ví dụ minh họa:

~~~text
# /etc/subuid
devops:231072:65536

# /etc/subgid
devops:231072:65536
~~~

Điều này biểu diễn user `devops` có một dải subordinate theo cơ chế quản trị của host. Các dải phải được cấp **không chồng lấn ngoài ý muốn**, theo chính sách hệ thống. Cần kiểm tra user/host/engine thực tế; không tự sao chép con số trong ví dụ sang production.

Lưu ý:

- Các entry có thể dùng username hoặc UID số tùy công cụ/cấu hình.
- Việc có entry **không tự bật** rootless mode.
- Tài khoản bị cấp quyền quá rộng hoặc dải map chồng chéo tạo vấn đề quản trị; dùng công cụ cấp phát user/subid được hỗ trợ.
- Khi xóa tài khoản, rotate host image hoặc di chuyển dữ liệu, phải xét ownership của file được tạo dưới subordinate UID/GID.

### 5.3. Vì sao cần `newuidmap` và `newgidmap`?

Trên nhiều hệ Linux, các tiện ích từ gói hỗ trợ UID mapping như `newuidmap` và `newgidmap` giúp cấu hình ánh xạ UID/GID trong những điều kiện mà tiến trình không đặc quyền không thể tự thiết lập dải rộng. Các helper này có cơ chế đặc quyền riêng và phải được cung cấp từ **gói tin cậy**.

**Không có nghĩa** rootless hoàn toàn không sử dụng bất kỳ binary setuid nào trong hệ thống. Rootless Docker có thể dựa vào các helper setuid được kiểm soát để khởi tạo namespace, nhưng daemon/containers sau đó vẫn chạy với quyền bị giới hạn theo thiết kế.

Đừng tự thay mode/helper hoặc cấp quyền vào `/etc/subuid`/`/etc/subgid` theo hướng dẫn không rõ nguồn gốc. Sai cấu hình mapping có thể gây lỗi tạo namespace, sai quyền volume hoặc mở rộng bề mặt đặc quyền của host.

### 5.4. Bản chất giới hạn của UID 0 trong user namespace

Nếu container rootless báo:

~~~text
uid=0(root) gid=0(root)
~~~

… thì **đó là root trong namespace được cấp**, không tự biến nó thành host root. Các capability, mount, network và quyền kernel được kiểm tra theo **namespace và tài nguyên liên quan**. Đối với nhiều tài nguyên host, tiến trình chỉ có quyền của host UID không đặc quyền hoặc UID subordinate được map tới.

Nhưng đây **không phải bảo đảm an toàn tuyệt đối**:

- Một số thao tác trong namespace vẫn đủ gây hại cho dữ liệu mà user host có quyền.
- Kernel user-namespace implementation và các subsystem có thể có lỗ hổng.
- Host user chạy engine có thể sở hữu credential riêng như SSH keys, cloud token hoặc registry credential.
- Shared mounts, file ACL, thiết bị, socket hoặc dịch vụ ngoài có thể mở thêm đường tác động.

Đánh giá an ninh phải xét **principal host, phạm vi dữ liệu và quyền bên ngoài namespace**, không chỉ so UID 0/10001 trên màn hình.

## 6. Rootless Docker không giống `userns-remap`

Hai cơ chế đều liên quan user namespaces, nhưng phạm vi đặc quyền của **daemon** khác nhau:

| Thuộc tính | Docker rootful + `userns-remap` | Docker rootless mode |
|---|---|---|
| `dockerd` trên host | Vẫn là daemon rootful | Chạy dưới user host không đặc quyền |
| User namespace của container | Các UID/GID được remap | Engine/containers hoạt động dưới cơ chế rootless user namespaces |
| API/socket của daemon | Thường là API daemon rootful, quyền truy cập rất nhạy cảm | Thường là socket trong runtime directory của user host |
| Tác động nếu user gọi API daemon bị chiếm | Có thể rất mạnh do daemon rootful | Bị giới hạn hơn bởi quyền host user, nhưng vẫn có thể đọc/sửa tài sản của user đó |
| Cổng thấp, storage, cgroups | Thường gần rootful mặc định, với các ràng buộc remap | Có thể cần giải pháp rootless networking/storage/delegation |
| Mục tiêu chính | Cách ly UID/GID của workload khỏi host | Giảm quyền của cả engine/daemon và tiến trình quản lý |

**Quan trọng:** `userns-remap` không làm Docker daemon chạy với UID không đặc quyền. Nếu CI account có quyền không hạn chế tới socket của một daemon rootful dùng `userns-remap`, rủi ro API daemon vẫn cần được đánh giá riêng.

Trong Docker rootless, daemon và storage có thể chạy dưới người dùng host nên cần quản lý **quyền của chính tài khoản đó**. Tài khoản rootless engine không nên là tài khoản nhân viên hàng ngày có nhiều credential/cloud privileges nếu engine chạy workload không tin cậy.

## 7. Các điều kiện để một môi trường hỗ trợ rootless

### 7.1. Kiểm tra trước khi chuyển đổi

| Yếu tố | Câu hỏi kiểm tra | Hậu quả nếu bỏ qua |
|---|---|---|
| Kernel/user namespace | Unprivileged user namespaces có được hỗ trợ/cho phép theo chính sách OS không? | Engine không tạo được namespace hoặc policy host từ chối |
| UID/GID ranges | User host có subuid/subgid phù hợp, không chồng lấn ngoài ý muốn? | Mapping không hoàn chỉnh, volume ownership lỗi |
| Helper mapping | Các tiện ích/khả năng mapping có phiên bản tin cậy? | Lỗi khởi tạo hoặc rủi ro từ helper đặc quyền |
| Cgroups | Có cgroup v2, delegation/systemd user session phù hợp không? | Giới hạn CPU/memory/pids có thể không áp được như kỳ vọng |
| Storage | Filesystem và driver có hỗ trợ overlayfs/rootless hoặc giải pháp như fuse-overlayfs khi cần? | Image/volume chậm hoặc lỗi permission/operation |
| Networking | RootlessKit, slirp4netns, pasta hoặc backend mạng được runtime hỗ trợ theo version? | Khác NAT/port publishing, DNS và performance |
| Runtime socket | Socket của user có đúng mode, owner, path và lifetime? | Không kết nối được engine hoặc lộ quyền điều khiển |
| Service lifecycle | Docker rootless daemon/systemd user hoặc Podman service có cơ chế khởi động cần thiết? | Engine chỉ sống trong login session hoặc khó vận hành |
| Quan sát và phục hồi | Có log, audit, metric, cập nhật và backup phù hợp tài khoản rootless? | Phát hiện/khôi phục sự cố kém |
| Khả năng chạy workload | Ứng dụng có yêu cầu port thấp, device, host networking, mount hay kernel feature đặc biệt? | Rootless không đạt yêu cầu nếu chưa thiết kế lại |

**Quy tắc:** Xem tài liệu tương ứng với **phiên bản Docker/Podman, kernel, distro và môi trường máy ảo**. Một tính năng đang hoạt động ở laptop không chứng minh nó được hỗ trợ và phù hợp trên mọi node cluster.

### 7.2. User namespaces có chi phí quản trị và rủi ro riêng

Cho phép unprivileged user namespaces mở rộng khả năng chạy container không root, nhưng cũng làm kernel user-namespace functionality có thể bị sử dụng nhiều hơn. Một số hệ thống hardening khóa tính năng này vì threat model đặc thù.

Không gạt bỏ chính sách OS chỉ để bật rootless. Nếu yêu cầu cho phép user namespace mâu thuẫn với baseline host, cần đánh giá khả năng hỗ trợ, CVE/kernel cập nhật, chính sách LSM/seccomp và quyết định rủi ro chính thức.

### 7.3. Rootless không xóa nhu cầu patch kernel

Tất cả container vẫn chia sẻ kernel của host. Rootless có thể giảm tác động của nhiều sai cấu hình hoặc lạm dụng quyền daemon, nhưng **không bảo đảm cô lập khỏi mọi lỗi kernel**, không thay thế update, LSM, seccomp hoặc network policy.

## 8. Kiểm tra môi trường Docker: rootless hay chỉ non-root?

Các lệnh dưới đây dùng cho **host/lab có Docker client** mà người học được phép truy vấn. Chúng chủ yếu đọc thông tin cấu hình; không đổi trạng thái engine.

### 8.1. Kiểm tra client đang kết nối đến engine nào

~~~bash
docker context ls
docker context show

# Trên engine mà context hiện tại trỏ tới:
docker info --format '{{json .SecurityOptions}}'
~~~

Docker có thể có nhiều context: rootful local, rootless local, remote hoặc managed. Chỉ nhìn tên context “rootless” **không đủ** để kết luận server đằng sau thực sự rootless; cần xác minh thông tin từ server/daemon.

Thông thường `docker info` trên Docker rootless sẽ báo security option liên quan `rootless`, nhưng field và cách biểu diễn phụ thuộc phiên bản. Không dùng một chuỗi format duy nhất làm bằng chứng bất biến trên mọi Docker release.

**Lưu ý quyền riêng tư:** `docker context inspect` hoặc output CLI có thể lộ endpoint, host name hay đường dẫn socket. Khi chia sẻ bằng chứng, loại bỏ thông tin kết nối nhạy cảm và không đăng token/key.

### 8.2. Kiểm tra socket của daemon

Với Docker Engine rootful trên Linux, socket thường ở `/var/run/docker.sock` (thường là symlink tới `/run/docker.sock`). Với Docker rootless, socket thường ở `$XDG_RUNTIME_DIR/docker.sock`, ví dụ:

~~~text
/run/user/1000/docker.sock
~~~

Chỉ kiểm tra metadata của socket thực tồn tại, không tự mở quyền:

~~~bash
id
printf 'XDG_RUNTIME_DIR=%s\n' "$XDG_RUNTIME_DIR"

# Chỉ dùng nếu XDG_RUNTIME_DIR đã có và file này tồn tại.
stat -c '%F %a %u:%g %n' "$XDG_RUNTIME_DIR/docker.sock"
~~~

Không suy ra mọi socket dưới `/run/user/1000` là an toàn. **Bất kỳ process nào được quyền kết nối** tới daemon rootless đều có thể tác động đến các container, volume, image và tài sản mà **tài khoản host ấy** có thể điều khiển.

### 8.3. Kiểm tra danh tính ứng dụng bên trong container

Giả sử có image lab được phê duyệt, đã tải sẵn và chứa `id` cùng `cat`:

~~~bash
# Thay <image-lab> bằng image/digest của lab; không chạy workload lạ.
docker run --rm --pull=never --user 10001:10001 \
  <image-lab> id

# Đọc mapping từ môi trường container lab, nếu có lệnh cat.
docker run --rm --pull=never <image-lab> \
  cat /proc/self/uid_map
~~~

`--user 10001:10001` chứng minh bạn **đã yêu cầu** process non-root. Để biết engine có rootless hay không, vẫn phải đọc `docker info` và xác minh socket/process phía host. Container có thể ở user namespace do rootful userns-remap dù app non-root.

**Phép thử tư duy:** Nếu `id` ra UID 10001 còn daemon `dockerd` là root trên host, môi trường này **không phải Docker rootless**.

## 9. Bài lab Docker rootless: cấu hình và xác minh có kiểm soát

### 9.1. Chuẩn bị môi trường được phép

Thực hành trên VM Linux riêng hoặc môi trường lab đã có Docker rootless được người quản trị phê duyệt. Cần:

- Tài khoản host không phải UID 0 dành riêng cho workload lab.
- User namespaces, subuid/subgid và helper được cấu hình đúng theo tài liệu của bản Docker đang dùng.
- Đường cập nhật và cấu hình rootless daemon phù hợp systemd/user services hoặc cơ chế startup của OS.
- Image nhỏ đã được kiểm tra và pin theo digest nếu tải từ registry.

**Không chạy script cài đặt tải từ nguồn không xác minh**, không tắt policy user namespace của host production và không sửa `/etc/subuid` chỉ để ép ví dụ hoạt động.

### 9.2. Thông tin cài đặt Docker rootless

Theo tài liệu Docker, một môi trường Linux hỗ trợ có thể sử dụng công cụ `dockerd-rootless-setuptool.sh` để cài đặt/chạy daemon trong user session. Việc cài đặt **thay đổi cấu hình host/user**, nên bài lab chỉ mô tả khung kiểm tra:

~~~bash
# Chạy dưới tài khoản không phải root, trên VM lab đã chuẩn bị,
# chỉ sau khi đối chiếu yêu cầu của phiên bản Docker.
command -v dockerd-rootless-setuptool.sh
command -v newuidmap
command -v newgidmap

# Chỉ quan sát user services khi OS dùng systemd.
systemctl --user status docker.service
~~~

Các bản Docker có thể hướng dẫn:

~~~text
dockerd-rootless-setuptool.sh install
docker context use rootless
systemctl --user enable --now docker
~~~

Đây là **tên các thao tác có khả năng thay cấu hình hoặc khởi động dịch vụ**, không phải bước bắt buộc được đề nghị chạy trên máy hiện tại. `docker context use` chỉ thay context client mặc định; tự nó không làm daemon rootful trở thành rootless. Những hệ không dùng systemd hoặc có rootless daemon đã được tổ chức provision có luồng vận hành khác.

### 9.3. Xác minh sau khi môi trường lab đã được cấu hình

~~~bash
docker context ls
docker --context rootless info --format '{{json .SecurityOptions}}'

# Nếu image lab có sh, id và cat:
docker --context rootless run --rm --pull=never <image-lab> \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

Nếu context không tồn tại, daemon chưa chạy hoặc image chưa được tải, lệnh sẽ báo lỗi. Ghi lỗi vào báo cáo lab và kiểm tra **nguyên nhân**, không đổi socket permission thành world-writable.

### 9.4. Chạy ứng dụng non-root **trên** engine rootless

Khi rootless engine đã hoạt động, có thể kết hợp defense-in-depth:

~~~bash
docker --context rootless run --rm --pull=never \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  <image-lab> id
~~~

Đây là ví dụ kiểm tra danh tính và tùy chọn giới hạn; image lab cần có `id`. Với ứng dụng thật, phải xác minh các thư mục cần ghi, volume, secrets, quyền chạy file, liveness và hiệu suất. **Rootless + non-root + drop capability** bảo vệ nhiều lớp, nhưng vẫn cần ký/quét image, bảo vệ registry, kiểm soát credential và runtime monitoring.

## 10. Podman rootless: không phải chỉ là Docker đổi tên

Podman có thể chạy ở chế độ rootful hoặc rootless. Với rootless, người dùng host không đặc quyền thường khởi tạo container qua OCI runtime trong user namespace.

Kiểm tra lab:

~~~bash
id
podman info --format '{{.Host.Security.Rootless}}'

# Xem mapping của môi trường rootless theo công cụ Podman hỗ trợ.
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

Các lệnh `podman unshare` tạo ngữ cảnh namespace phụ trợ cho phiên lệnh, không chứng minh trực tiếp mapping của **mọi container**. Kết quả format phụ thuộc phiên bản Podman. Cần xác minh UID thực tế trong container cụ thể.

### 10.1. Vấn đề quyền file với bind mount

Podman có chế độ mapping `--userns=keep-id` trên những phiên bản/nền tảng hỗ trợ, giúp ánh xạ UID/GID của user host vào container theo ngữ nghĩa của mode đó. Nó có thể thuận tiện khi user cần chỉnh sửa file trong workspace host từ container, nhưng không đồng nghĩa mọi UID trong image đều có mapping như mong muốn.

Khái niệm:

~~~bash
# Minh họa cho Podman rootless ở VM lab với image đã duyệt.
podman run --rm --userns=keep-id \
  --volume "$PWD/lab-work:/work:Z" \
  <image-lab> id
~~~

Đoạn `:Z` là tùy chọn relabel SELinux trên môi trường hỗ trợ và có thể **thay nhãn bảo mật của đường dẫn host**. Không dùng `:Z` cho workspace chia sẻ/production hoặc OS không có SELinux khi chưa hiểu tác động. Ví dụ cần tạo `lab-work` trước và kiểm tra container có quyền thao tác dữ liệu đúng nhu cầu.

**Không áp** `--userns=keep-id` của Podman như một tùy chọn tương đương mọi engine Docker; cú pháp và semantics userns khác nhau giữa sản phẩm/phiên bản.

### 10.2. Podman service/socket

Podman thường không cần daemon root chạy liên tục cho những lệnh CLI thông thường; tuy nhiên, khi bật API service/systemd socket activation, endpoint của user có thể nằm dưới `$XDG_RUNTIME_DIR/podman/`. Người có quyền kết nối vào API service vẫn có thể điều khiển workload trong phạm vi danh tính host của Podman, nên socket cần owner/mode/ACL và isolation phù hợp.

## 11. Kubernetes: non-root Pod và user namespace của Pod là hai việc khác nhau

### 11.1. `runAsUser`/`runAsNonRoot` không làm kubelet rootless

Trong Kubernetes, một Pod Linux có thể cấu hình:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
~~~

Đây là chính sách danh tính **tiến trình trong Pod**. Nó không nói kubelet hoặc CRI runtime trên node có chạy dưới host UID 0 hay không và không tự khởi tạo user namespace cho Pod.

Mặt khác, user namespace dành cho Pod trong Kubernetes có thể được biểu diễn bằng `spec.hostUsers: false` ở các phiên bản/nền tảng hỗ trợ. Cấu hình này nhằm tách ánh xạ UID của Pod khỏi host, **không có nghĩa kubelet/containerd/CRI-O đã trở thành rootless engine**.

### 11.2. Manifest minh họa kết hợp hai lớp

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-userns-lab
  namespace: demo
spec:
  # Chỉ dùng nếu phiên bản cluster, CRI và node OS hỗ trợ user namespaces cho Pod.
  hostUsers: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.org/team/orders-api@sha256:<digest-da-duyet>
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: temporary
          mountPath: /tmp
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: temporary
      emptyDir:
        sizeLimit: 64Mi
~~~

**Giải thích:**

1. `hostUsers: false` yêu cầu user namespace cho Pod theo API và hỗ trợ của cluster đang chạy. Việc feature có sẵn, mặc định bật và tương thích volume tùy **phiên bản Kubernetes, CRI, kernel và node OS**; không dùng manifest này để tuyên bố mọi cluster đều chạy được.
2. `runAsUser: 10001` và `runAsGroup: 10001` đặt danh tính process ở **bên trong namespace**, không trực tiếp cam kết một UID host cố định.
3. `allowPrivilegeEscalation: false`, `drop: ["ALL"]` và seccomp giúp giảm quyền bổ sung; không thay thế user namespace, DAC hoặc policy network.
4. `readOnlyRootFilesystem` giới hạn ghi vào rootfs; `emptyDir` cung cấp vùng ghi tạm; data sẽ không bền vững sau khi Pod bị xóa.
5. `automountServiceAccountToken: false` hợp lý nếu app không cần Kubernetes API. Nếu cần, thiết kế RBAC riêng.

**Phân biệt chính xác:** Kubelet/CRI có thể vẫn chạy theo mô hình đặc quyền của node. User namespace của Pod **giới hạn ánh xạ danh tính của process workload**, chứ không làm toàn bộ control plane hoặc node trở thành rootless.

### 11.3. Các câu hỏi trước khi bật trên cluster thật

- Phiên bản Kubernetes hỗ trợ trường và các điều kiện feature gate/runtime nào?
- Kernel, container runtime và filesystem có khả năng mapping UID/GID phù hợp không?
- Volume types, CSI drivers, image layers, hostPath và SELinux/AppArmor có hạn chế gì?
- Có Pod đặc quyền hoặc agent cần truy cập host filesystem mà user namespace làm thay đổi behavior không?
- Các policy admission, Pod Security Standards và các thành phần giám sát có tương thích không?
- Sau rollout, UID/GID/ownership và quyền file trong Pod **thực tế** như thế nào?

Không dùng `hostUsers: false` để chữa một lỗi PVC permission mà chưa xác minh storage driver hỗ trợ và hiểu mapping.

## 12. Storage và bind mount: nơi UID mapping lộ rõ nhất

### 12.1. Vì sao image chown đúng mà rootless vẫn không ghi được volume?

Giả sử image tạo `/var/lib/orders` owner `10001:10001`. Khi bind mount một host directory vào đúng path, dữ liệu và metadata trên host **che khuất** thư mục image. Với rootless engine, ID của file trong mount có thể ánh xạ khác ID trong image, tùy namespace và filesystem.

~~~text
Trong image:
  /var/lib/orders owner 10001:10001, mode 0750

Host directory:
  /srv/lab-orders owner 1000:1000, mode 0750

Container rootless:
  /var/lib/orders -> bind mount của /srv/lab-orders
  UID 10001 bên trong chưa chắc có host mapping tương ứng owner 1000.
~~~

Vì vậy, một tiến trình trong container có thể báo `EACCES` dù trước đó chạy ổn trên filesystem của image.

### 12.2. Hướng xử lý an toàn

1. Kiểm tra `id` trong container, `uid_map`/`gid_map` của đúng process.
2. Kiểm tra owner/mode/ACL của **directory host và các thư mục cha**.
3. Xác định bind mount, managed volume hay CSI/PVC; filesystem có hỗ trợ idmapped mount hoặc điều chỉnh ownership phù hợp không.
4. Nếu cần shared writable data, thiết kế nhóm/ACL/mapping ổn định thay vì mở mode `0777`.
5. Với Podman, xem xét `keep-id`/các tùy chọn user namespace do phiên bản hỗ trợ; với Docker/rootless khác, sử dụng cơ chế storage/ID mapping được tài liệu chính thức mô tả.
6. Sau sửa, kiểm tra **quyền đọc/ghi hợp lệ và quyền phải bị từ chối**, đồng thời kiểm tra ứng dụng qua restart/upgrade.

### 12.3. Tránh `chown -R` lên dữ liệu ngoài phạm vi

Đổi toàn bộ ownership của mount bền vững sang dải subordinate IDs có thể phá quyền của người dùng host, backup agent, dịch vụ khác hoặc container rootful đang dùng dữ liệu đó. Không chạy `sudo chown -R` trên workspace đa người dùng hoặc PVC production để “cho rootless hoạt động”.

Ở môi trường doanh nghiệp, tốt hơn là chuẩn hóa provisioning/storage ownership, UID strategy và cơ chế thay đổi có review/rollback.

### 12.4. Rootless storage cũng có dữ liệu cần bảo vệ

Docker rootless thường lưu daemon state trong dữ liệu của user host (ví dụ `~/.local/share/docker` với các cấu hình mặc định thích hợp), còn runtime socket/PID trong `$XDG_RUNTIME_DIR`. Podman rootless có các đường dữ liệu/config riêng theo `XDG` và cấu hình.

**Không coi thư mục user là vùng ít quan trọng**:

- Image/layer có thể chứa artifact private hoặc secret nhúng sai.
- Named volumes có thể chứa dữ liệu nghiệp vụ.
- Credential registry có thể nằm ở client config, credential helper hoặc kho đăng nhập của user.
- Xóa home directory, thay UID/GID, cleanup job hoặc quota có thể làm mất image/volume/daemon state.

Nên dùng **tài khoản dịch vụ riêng cho rootless runtime**, hạn chế credential được cấp, có quota/backup/retention và quy trình thay host rõ ràng.

## 13. Networking: rootless không sở hữu mọi đặc quyền mạng host

### 13.1. Cách xử lý network có thể khác rootful

Engine rootless thường dùng user-mode networking hoặc các helper như **RootlessKit**, **slirp4netns** hoặc **pasta** tùy engine, phiên bản và cấu hình. Điều này tác động đến:

- Port publishing từ host đến container.
- DNS resolution, MTU, routing, latency và throughput.
- Khả năng nhìn địa chỉ IP nguồn thực của client.
- Semantics của một số tùy chọn network mode, kể cả `host`, trên rootless stack.
- Kết nối tới dịch vụ chỉ bind trên loopback, IPv4/IPv6, UDP và proxy/VPN.

Không sao chép thiết kế network rootful sang rootless mà không kiểm thử. **Rootless không thay thế firewall và NetworkPolicy**; ứng dụng vẫn có thể kết nối ra ngoài theo phạm vi mạng được cấp.

### 13.2. Cổng đặc quyền dưới 1024

Trên Linux, bind các cổng thấp như 80/443 có thể chịu các giới hạn liên quan `CAP_NET_BIND_SERVICE` và sysctl về ngưỡng cổng không đặc quyền. Với rootless port forwarding, khả năng publish cổng thấp phụ thuộc helper/kernel/config.

**Lựa chọn ưu tiên cho ứng dụng web:** Lắng nghe cổng cao như 8080/8443 bên trong container, đưa TLS/port 443 ra một reverse proxy/ingress/gateway được quản lý có quyền phù hợp.

Không tự nâng quyền helper, mở rộng `net.ipv4.ip_unprivileged_port_start` trên host hoặc chạy daemon root chỉ để chuyển từ 8080 sang 80; các cách ấy thay đổi bề mặt đặc quyền hệ thống và cần threat model riêng.

### 13.3. Quan sát cổng mạng và người dùng host

Trong VM lab, khi có quyền:

~~~bash
# Quan sát port đang được mở trên host; cần phù hợp với OS.
ss -lntup

# Kiểm tra ID user vận hành daemon rootless.
id
~~~

Đọc kết quả cùng network backend của engine. Không kết luận rằng port của rootless container không thể truy cập từ mạng ngoài chỉ vì daemon không chạy root — một port được publish có thể vẫn mở trên host và bị các máy khác kết nối.

## 14. Cgroup, tài nguyên và vòng đời dịch vụ

Rootless không chỉ liên quan UID. Một engine được chạy bởi user thường có thể bị hạn chế quyền ghi/cấu hình cgroups khi host không cấp **cgroup v2 delegation** phù hợp. Hậu quả:

- Một số limit CPU, memory hoặc pids không được áp như khi dùng rootful, hoặc engine cảnh báo không hỗ trợ.
- Metrics/accounting có thể khác giữa OS dùng systemd và OS khác.
- Daemon rootless có thể bị dừng theo login session nếu service lifecycle không được tổ chức quản lý đúng.

### 14.1. Kiểm tra cgroup mà không sửa host

~~~bash
cat /proc/self/cgroup

# Nếu host có systemd:
systemctl --user status

# Docker daemon thông báo thông tin cgroup trên engine được chọn.
docker info --format 'CgroupVersion={{.CgroupVersion}} Driver={{.CgroupDriver}}'
~~~

Output của client/daemon phụ thuộc phiên bản và quyền; không giả định một warning là lỗi bảo mật, cũng không bỏ qua việc limit không có hiệu lực. Khi triển khai workload có tài nguyên nhạy cảm, cần **kiểm chứng thực** hiệu lực giới hạn và cảnh báo của engine.

### 14.2. Rootless daemon trong systemd user session

Nhiều triển khai Docker rootless quản lý daemon bằng `systemctl --user`. Nếu cần dịch vụ chạy sau khi logout và sau boot, có thể phải dùng cơ chế service lifecycle như user lingering theo hướng dẫn OS.

**Lưu ý:** Bật lingering làm service của user tồn tại ngoài phiên đăng nhập, thay đổi trạng thái vận hành của host. Chỉ thực hiện cho tài khoản service có owner, giám sát và quyền đã được phê duyệt; không dùng tài khoản cá nhân có credential nhạy cảm như một rootless runner lâu dài.

### 14.3. Thiết kế giới hạn tài nguyên

Rootless **không đồng nghĩa** tài nguyên được giới hạn chặt. Container dù non-root vẫn có thể tiêu thụ CPU, RAM, disk, I/O, network làm ảnh hưởng user host hoặc workload cùng máy.

Theo dõi cgroup effective, quota, disk usage của image/volume, process count và log; dùng CI timeouts, concurrency limits, namespace/resource isolation khi phù hợp.

## 15. Bảo mật rootless theo mô hình defense-in-depth

### 15.1. Rootless giảm những rủi ro nào?

Trong tình huống daemon rootful, tài khoản được phép điều khiển daemon có thể có ảnh hưởng rất lớn lên host. Chuyển engine sang rootless có thể **giảm quyền mà daemon và các container do daemon tạo nắm giữ trên host**, đặc biệt khi user namespace cô lập UID 0 của container khỏi UID 0 host.

Đây là giảm **blast radius** so với rootful ở nhiều trường hợp, không phải cơ chế đảm bảo tiến trình không thể gây hại.

### 15.2. Những rủi ro rootless chưa giải quyết

| Rủi ro | Vì sao vẫn tồn tại | Biện pháp bổ sung |
|---|---|---|
| Mã độc trong image/dependency | Rootless chỉ giới hạn một số đặc quyền, không đánh giá độ tin cậy mã | Ký/verify, pin digest, scan CVE/SBOM, build provenance |
| Đánh cắp secret trong container | Ứng dụng phải đọc secret để hoạt động | Secret scope tối thiểu, rotation, không nhúng image/log |
| Quyền tới daemon rootless socket | Bất kỳ actor có quyền socket có thể thao tác workload trong phạm vi user host | Đúng owner/mode/ACL, không chia sẻ socket bừa, audit |
| Lộ credential của host user | Daemon/containers hoạt động dưới principal host cụ thể, principal có thể có credential | Dùng service account riêng, giới hạn cloud/registry creds |
| Lỗ hổng kernel/user namespace | Tất cả container dùng kernel host | Vá kernel/runtime, seccomp/LSM, giảm bề mặt kernel |
| Mở cổng mạng hoặc egress tùy ý | Non-root không ngăn ứng dụng gửi dữ liệu trên đường mạng hợp lệ | Firewall, network policy, proxy/egress controls |
| Quyền file/volume sai | User namespace và bind mount có thể map ID không khớp | Owner/GID/ACL đúng phạm vi, ID strategy và mount policy |
| Cạn tài nguyên | Process không root vẫn có thể chiếm CPU, RAM, I/O | cgroup limits thực sự hiệu lực, quotas/monitoring |
| Quyền API Kubernetes/cloud quá rộng | RBAC và identity độc lập với host UID | ServiceAccount/role tối thiểu, admission, audit |
| Rủi ro từ cùng một host user | Nhiều workload rootless của cùng user có thể cùng đọc tài sản user đó | Tách principal hoặc node nếu cần ranh giới tenant mạnh hơn |

### 15.3. Không đánh đồng rootless với sandbox nhiều tenant mạnh

Rootless là một thành phần bảo vệ hữu ích, nhưng **không tự tạo ranh giới bảo mật đủ mạnh giữa những tenant thù địch** nếu tất cả workload chia sẻ cùng user host, dữ liệu, socket, network và kernel. Với workload không tin nhau ở mức cao, cần đánh giá node isolation, virtual machine/sandboxed runtime hoặc mô hình tách tenant bổ sung.

### 15.4. `privileged` và rootless

Trong engine rootless, các tùy chọn như `--privileged` có thể thay đổi đáng kể quyền bên trong ngữ cảnh container/namespace và bỏ một số hạn chế mặc định, nhưng **không tự cấp UID 0 của host** nếu cơ chế rootless hoạt động đúng. Không vì vậy mà xem `--privileged` an toàn khi chạy rootless; nó làm suy yếu nhiều lớp kiểm soát và có thể mở rộng bề mặt kernel hoặc dữ liệu được mount.

Đối với workload thông thường, ưu tiên **không privileged**, drop capabilities, `no_new_privileges`, rootfs read-only, giới hạn device/mount và chính sách network.

## 16. Chẩn đoán lỗi rootless theo bằng chứng

Không sửa bằng `sudo chmod -R 777`, thêm user vào nhóm `docker` hoặc chạy rootful để “bỏ lỗi” mà chưa hiểu nguyên nhân.

| Triệu chứng | Giả thuyết phù hợp | Bằng chứng cần xem | Hướng khắc phục đúng |
|---|---|---|---|
| Không tạo được user namespace, lỗi `Operation not permitted` | Kernel/LSM/sysctl chặn hoặc rootless prerequisites chưa đạt | Kernel, userns support, audit denial, engine logs | Kiểm tra chính sách OS; triển khai trên host được hỗ trợ và đã phê duyệt |
| Lỗi `newuidmap`/`newgidmap` hoặc mapping range | Thiếu helper/subuid/subgid hoặc dải không phù hợp | UID user, mapping entries, version helper | Cấp phát subids đúng qua quy trình quản trị |
| Không kết nối được Docker daemon | Sai context/`DOCKER_HOST`, socket thiếu, user service dừng | `docker context ls`, socket path/owner, user service status | Kết nối đúng daemon, khởi động theo quy trình, không mở mode socket |
| App thấy UID 0 nhưng host file không đọc được | User namespace mapping/ACL/mount khác | `id`, `uid_map`, `stat` file trên host | Thiết kế mapping và volume permissions |
| App non-root không ghi được bind mount | Owner/GID/subuid mapping lệch, mount RO hoặc LSM | File/dir mode, mount, ACL, errno | Provision quyền tối thiểu tại đúng path |
| Không publish được cổng 80 | Cổng đặc quyền/port forward hạn chế | Port config, helper/runtime logs, host sysctl | Dùng 8080 + ingress/reverse proxy, không mở host privilege đại trà |
| Không dùng được storage overlayfs | Kernel/FS/driver chưa hỗ trợ rootless như yêu cầu | Storage driver, filesystem, kernel, logs | Dùng driver được hỗ trợ hoặc host/node OS phù hợp |
| Cgroup limit không có hiệu lực | Thiếu cgroup v2 delegation/driver phù hợp | Docker/Podman info, systemd user/cgroup, metrics | Cấu hình delegation chính thức, kiểm thử limit |
| Container không chạy khi user logout | User service lifecycle phụ thuộc session | systemd user state, logs, login/session policy | Dùng service account/lifecycle được quản lý |
| `permission denied` khi đọc secret | Secret owner/group/mount khác ID mapped | Process ID map, mode, mount policy | Cấp secret đúng identity; tránh mở others/world-readable |

### 16.1. Phân biệt lỗi bằng errno

- `EACCES`/`EPERM`: có thể do DAC/ACL, LSM, capability, namespace hoặc API policy — cần xác minh.
- `EROFS`: filesystem hoặc mount read-only; đổi `chmod` không tự làm mount ghi được.
- `ENOENT`: đường dẫn/socket không tồn tại, context sai hoặc helper chưa được cài; không mặc định là thiếu quyền.
- `ENOSPC`: hết dung lượng/inode/quota; rootless user storage có thể gặp vấn đề này dù quyền file đúng.

### 16.2. Bộ lệnh kiểm tra tối thiểu

~~~bash
# Host: danh tính và vùng dữ liệu user.
id
printf 'HOME=%s XDG_RUNTIME_DIR=%s\n' "$HOME" "$XDG_RUNTIME_DIR"

# Docker: engine thực đang được dùng.
docker context show
docker info --format '{{json .SecurityOptions}}'

# Kernel mapping của process hiện tại (trên host hoặc container).
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Lệnh chạy **ở host** có thể thấy mapping khác lệnh chạy **trong container**. Chú thích rõ ngữ cảnh xuất lệnh trong báo cáo, nếu không người đọc rất dễ kết luận sai.

## 17. Tình huống thiết kế: CI runner nhiều dự án

### 17.1. Yêu cầu và tài sản

Tổ chức muốn xây runner để kiểm thử image của nhiều dự án. Runner cần:

- Build/pull image từ registry được duyệt, có xác thực với scope phù hợp.
- Chạy test không dùng host devices hoặc privileged mode.
- Ghi artifact build trong workspace riêng rồi xóa đúng lịch.
- Thu log/audit, giới hạn CPU/memory/disk và mạng.

Nếu tất cả dự án được quyền gửi lệnh không giới hạn tới **một Docker daemon rootful**, quyền điều khiển daemon có thể vượt xa nhu cầu test và tác động lên host.

### 17.2. Các lựa chọn

| Phương án | Lợi ích | Đánh đổi cần xử lý |
|---|---|---|
| Rootful Docker daemon chia sẻ | Khả năng tương thích cao trong môi trường quen thuộc | API quyền mạnh, nguy cơ các job ảnh hưởng host/nhau; không phù hợp khi job không tin cậy |
| Docker rootless với host service user riêng | Giảm quyền host của daemon, thuận lợi cho một số job | Storage/network/cgroup, socket scope, quyền credential host user, multi-tenant isolation |
| Podman rootless per-user | Không bắt buộc daemon root liên tục; quyền host giới hạn | Tương thích CLI/build workflow, volume/network, service lifecycle |
| Ephemeral VM/node chạy rootless hoặc runtime sandbox | Tách tốt hơn giữa jobs/tenant và có thể hủy node sau tác vụ | Chi phí tài nguyên, bootstrap, caching, quản lý image/credential |
| Kubernetes Job non-root + user namespace khi được hỗ trợ | Policy Pod/namespace, quota, admission, scheduling | Kubelet/CRI vẫn theo mô hình node; hostUsers hỗ trợ tùy cluster, rủi ro từ node/tenant còn tồn tại |

**Khuyến nghị theo điều kiện, không tuyệt đối:** Nếu dự án có **mức độ tin cậy khác nhau**, rootless engine nên là một lớp bảo vệ **trong một ranh giới cô lập job phù hợp** (ví dụ ephemeral VM/node), không phải lý do để tất cả job chia sẻ cùng tài khoản host và cùng secret lâu dài.

### 17.3. Luồng bảo mật từ source đến runtime

~~~mermaid
flowchart LR
  A["Source đã review"] --> B["Build ở runner cô lập"]
  B --> C["SBOM + scan + ký provenance"]
  C --> D["Registry quyền tối thiểu"]
  D --> E["Test non-root trong rootless engine"]
  E --> F["Runtime policy + logging"]
  F --> G["Xóa workspace/credential, recycle runner"]
~~~

Khi pipeline hỗ trợ, nên kiểm soát **cả nguồn image đầu vào lẫn daemon/socket**. Một build runner rootless không tự ngăn mã build đọc token registry được đặt trong môi trường job.

## 18. Bài thực hành: phân biệt mô hình bằng bằng chứng

Các bài lab dùng VM hoặc host lab riêng, dữ liệu giả và image được duyệt. Không thử mount socket/credential production hoặc mở quyền trên host thật để chứng minh nguy cơ.

### Lab A — Phân loại bốn tình huống

Cho dữ kiện:

| Môi trường | Dữ kiện quan sát | Câu hỏi |
|---|---|---|
| A | Dockerfile `USER 10001`, `dockerd` host UID 0, không userns-remap | Có rootless engine không? |
| B | Docker rootful bật `userns-remap`, `dockerd` host UID 0, container thấy UID 0 | Đây là rootless hay remapping của workload? |
| C | Docker daemon chạy dưới host UID 1100, container thấy UID 0 ánh xạ host UID 1100 | Engine rootless? App non-root trong container? |
| D | K8s Pod `runAsUser: 10001` và `hostUsers: false`, kubelet/node CRI vẫn chạy theo cấu hình rootful | Pod non-root? User namespace? Rootless kubelet? |

**Đáp án:**

1. A: **Không rootless**; chỉ application non-root.
2. B: **Không rootless daemon**, chỉ user namespace remapping cho container được engine rootful quản lý.
3. C: Rootless engine theo dữ kiện; ứng dụng **có thể vẫn là UID 0 trong container**. UID 0 này được ánh xạ thành host UID 1100; cần xem thêm capabilities/mount/engine info.
4. D: Pod non-root và yêu cầu user namespace nếu cluster hỗ trợ; **không đủ căn cứ gọi kubelet/CRI rootless**.

### Lab B — Đọc uid_map

Cho file giả:

~~~text
         0       1001          1
         1     300000      65536
~~~

Hỏi:

1. UID 0 trong namespace ánh xạ sang UID nào ở namespace cha?
2. UID 1 trong namespace ánh xạ sang UID nào?
3. UID 10001 ánh xạ sang UID nào nếu nó nằm trong khoảng của dòng hai?
4. Vì sao không thể chỉ từ file trên kết luận daemon có quyền host root hay không?

**Đáp án:** UID 0 → 1001; UID 1 → 300000; UID 10001 → 310000 theo phép cộng `300000 + (10001 - 1)`. Tuy nhiên, bảng mapping chỉ thuộc **tiến trình/namespace đang được quan sát**. Daemon khác có thể chạy trong namespace khác hoặc với host UID khác. Cần đối chiếu danh tính daemon, socket và engine context.

### Lab C — Kiểm tra Docker rootless và app non-root tách biệt

Trong môi trường có hai engine/context đã được quản trị:

~~~bash
docker context ls

# Đọc security options riêng theo từng context thực tồn tại.
docker --context default info --format '{{json .SecurityOptions}}'
docker --context rootless info --format '{{json .SecurityOptions}}'
~~~

Các context ở ví dụ **có thể không tồn tại** trong lab của bạn; thay bằng tên thực tế. Sau đó chạy một image lab có `id`/`cat` để ghi:

| Engine/context | UID host của daemon | UID trong container | uid_map/gid_map | Kết luận |
|---|---|---|---|---|
| `<context-A>` | `<số>` | `<số>` | `<mapping>` | Rootful/rootless? |
| `<context-B>` | `<số>` | `<số>` | `<mapping>` | Non-root app? |

Nếu không có quyền xem host process hoặc engine là remote, ghi rõ hạn chế quan sát. Không tự khẳng định UID daemon từ UID của Docker client.

### Lab D — Phân tích lỗi bind mount

Giả sử:

~~~text
Host user của rootless engine:  UID 1000, GID 1000
Container application:        UID 10001, GID 10001
Mount host directory:         owner 1000:1000, mode 0700
Container /work:              bind mount đến host directory
Lỗi:                          Permission denied khi tạo /work/output.json
~~~

Hãy liệt kê ít nhất **bốn bước kiểm chứng** trước khi đổi quyền và **hai phương án khắc phục**:

- Kiểm tra process UID/GID và `uid_map`/`gid_map`.
- Kiểm tra host directory owner, mode, ACL, thư mục cha, mount read-only và LSM.
- Xem rootless storage/mount mapping, engine và filesystem.
- Xác minh workload cần ghi cùng thư mục host hay có thể dùng volume riêng.

**Gợi ý:** Có thể thiết kế một mapped mount/group/ACL phù hợp theo khả năng engine, hoặc dùng volume dành riêng cho UID trong container; với Podman rootless, `keep-id` là một lựa chọn trong một số tình huống. **Không** mở `0777`, `chown -R` trên workspace chia sẻ hoặc chạy engine rootful chỉ để bỏ lỗi.

### Lab E — Review quyền của runner

Yêu cầu: Runner thực thi test từ dự án **không tin cậy hoàn toàn**, có token registry chỉ cho phép pull và không cần gọi Kubernetes API.

Hãy đánh giá bảng sau:

| Kiểm soát | Thiết kế X | Thiết kế Y |
|---|---|---|
| Engine | Docker rootful socket chia sẻ | Rootless engine dưới host service user riêng |
| App | `USER 10001` | `USER 10001` |
| Registry token | Token push/delete dùng chung cho mọi job | Pull-only, cấp theo job, hết hạn ngắn |
| Storage | Workspace host chia sẻ lâu dài | Workspace riêng, cleanup và giới hạn dung lượng |
| Mạng | Không có egress policy | Egress giới hạn theo nhu cầu test |
| Lifecycle | Node dùng lại vô hạn | Runner/node có thể tái tạo |

**Gợi ý:** Y giảm một số đường tấn công đáng kể, nhưng vẫn phải kiểm thử cách rootless engine/namespace hoạt động, bảo vệ socket, giới hạn cgroups và nâng cấp kernel. Với job thực sự không tin nhau, cần đánh giá **isolation ngoài rootless**.

### Lab F — Xây ma trận quyết định

Chọn một workload trong số:

1. Web API HTTP bình thường, chạy UID 10001, không cần host devices.
2. Agent điều khiển container runtime trên host theo quyền quản trị.
3. Build runner chạy mã của nhiều khách hàng/nhóm.
4. Một Pod Kubernetes cần PVC/CSI đặc thù và chạy trên node chưa xác minh user namespace.

Với từng workload, hãy điền:

| Câu hỏi | Cần ghi nhận |
|---|---|
| Rootless của **thành phần nào**? | Engine/daemon, container process, Pod namespace hay build tool |
| Quyền tối thiểu ứng dụng cần? | UID/GID, capabilities, mount, network, secret |
| Nguy cơ host principal? | Credential, socket, volume, home directory, cloud IAM |
| Phụ thuộc kỹ thuật? | Kernel/userns, subuid/subgid, CNI/CSI, storage, cgroup, port |
| Test acceptance? | App hoạt động, quyền bị từ chối như dự kiến, audit và performance |
| Rollback? | Trở về môi trường đã duyệt, không mở host privileges tùy tiện |

Một quyết định chỉ ghi “bật rootless” mà không giải thích ranh giới danh tính, volume và tương thích là **chưa đủ**.

## 19. Nhận diện các ngộ nhận phổ biến

| Nhận định sai | Sửa lại cho chính xác |
|---|---|
| “`USER app` trong Dockerfile nghĩa là Docker daemon rootless.” | `USER` chỉ đặt UID/GID mặc định cho process image; daemon có thể vẫn rootful. |
| “`docker run --user 10001` xóa toàn bộ rủi ro host.” | Runtime socket, daemon, kernel, mounts và credential host vẫn cần kiểm soát. |
| “Container hiện `uid=0` nên chắc chắn có host root.” | UID 0 có thể được ánh xạ sang UID host không đặc quyền trong user namespace. |
| “Rootless đồng nghĩa ứng dụng bắt buộc là non-root bên trong.” | App có thể là UID 0 trong namespace của container; nên tách hai lựa chọn. |
| “`userns-remap` làm Docker daemon không còn root.” | Daemon vẫn rootful trong phương án này. |
| “Kubernetes `runAsNonRoot` bật user namespace.” | Nó kiểm tra danh tính process, không tự thiết lập mapping UID/GID. |
| “`hostUsers: false` nghĩa là kubelet rootless.” | Nó yêu cầu user namespace của Pod khi hỗ trợ; không đổi đặc quyền daemon node. |
| “Rootless cho phép user đọc mọi file host vì container có root.” | Kernel ánh xạ danh tính và kiểm tra quyền host; root namespace không tự là host root. |
| “Rootless không cần `newuidmap`/`newgidmap` vì không dùng setuid.” | Một số triển khai dùng helper mapping được kiểm soát; phải theo requirements thực. |
| “Rootless không bị lỗi permission trên volume.” | ID mapping, DAC/ACL, mount và storage vẫn có thể từ chối. |
| “Rootless không thể mở cổng public hoặc gửi dữ liệu ra ngoài.” | Port forwarding/egress có thể hoạt động; network policy vẫn cần. |
| “Rootless tự hạn chế CPU/RAM hoàn hảo.” | Cần cgroup/delegation và kiểm chứng limit thực sự có hiệu lực. |
| “Socket rootless an toàn vì không có root daemon.” | Ai điều khiển socket có thể dùng quyền của user host vận hành engine; vẫn rất nhạy cảm. |
| “Dùng `--privileged` trong rootless hoàn toàn vô hại.” | Nó có thể bỏ nhiều hạn chế trong namespace; không nên dùng cho workload bình thường. |
| “Rootless thay thế việc ký image, SBOM, scan CVE và bảo vệ registry.” | Rootless là lớp giảm đặc quyền runtime, không đánh giá tính tin cậy của artifact. |
| “Một rootless daemon dùng chung là sandbox đủ cho mọi tenant.” | Workload cùng user/engine/socket vẫn có tài sản và kernel chia sẻ; cần thêm isolation. |

## 20. Checklist triển khai và xác minh

- [ ] Phân biệt rõ **process UID**, **daemon host UID** và **UID/GID mapping** của container.
- [ ] Xác minh engine/context thực sự rootless bằng thông tin server và trạng thái host, không chỉ tên context.
- [ ] Kiểm tra `/proc/self/uid_map`/`gid_map` ở **đúng process/namespace** và phân biệt mapping bên trong với host.
- [ ] Dùng tài khoản dịch vụ rootless riêng, hạn chế cloud/registry credentials, home directory và socket access.
- [ ] Subuid/subgid được cấp phát không chồng lấn ngoài ý muốn, helper mapping được cập nhật từ nguồn tin cậy.
- [ ] Kernel/user namespaces được cho phép theo threat model và bản vá host hiện hành.
- [ ] Storage driver, bind mount, SELinux/AppArmor, idmapped mount (nếu dùng) được thử nghiệm theo OS/runtime.
- [ ] Xác minh cgroup resource limits, disk quotas và lifecycle của daemon trên host dùng systemd hoặc cơ chế khác.
- [ ] Cổng publish, DNS, networking backend, egress và performance đã kiểm thử; không tự mở quyền bind port thấp trên host.
- [ ] Trong container, vẫn dùng non-root khi phù hợp, drop capabilities, `no-new-privileges`, rootfs read-only và volume đúng nhu cầu.
- [ ] Với Kubernetes, không nhầm `runAsNonRoot`, `hostUsers` và đặc quyền kubelet/CRI; kiểm tra version/feature/runtime/CSI.
- [ ] Không mount host runtime socket vào workload thường; audit ai có quyền kết nối tới socket rootful/rootless.
- [ ] Image được pin digest, verify provenance/chữ ký, tạo SBOM/quét CVE và có kiểm soát nguồn registry.
- [ ] Secrets/RBAC/cloud IAM ở mức tối thiểu; rootless không cho phép bỏ qua kiểm toán credential.
- [ ] Có metrics/log/alerts cho engine, container, systemd user service, namespace errors, storage và network.
- [ ] Quy trình khôi phục không phụ thuộc `chmod 777` hoặc chuyển đại trà về privileged/rootful.
- [ ] Với CI/multi-tenant, đánh giá cô lập principal/node/VM bên cạnh rootless, quản lý runner lifecycle và credential ngắn hạn.

## 21. Tổng kết

**Chạy ứng dụng bằng người dùng thường** trả lời câu hỏi *“process bên trong container mang UID/GID nào?”*. **Rootless runtime/engine** trả lời câu hỏi *“thành phần tạo/quản lý container có thể sử dụng đặc quyền host nào?”*. **User namespace** trả lời câu hỏi *“UID/GID trong container được kernel ánh xạ sang danh tính nào ở namespace cha/host?”*. Còn **userns-remap** là một cách thay mapping của container mà daemon quản lý vẫn có thể rootful.

Đây là các khái niệm **có thể kết hợp nhưng không thay thế lẫn nhau**. Cấu hình tốt cho workload thông thường có thể gồm rootless engine khi phù hợp, process non-root, giới hạn capabilities và no-new-privileges, mounts/volumes đúng quyền, cgroup và network policies hiệu lực, cùng bảo vệ secrets/registry và khả năng giám sát. Lựa chọn phải dựa trên **threat model, khả năng hỗ trợ của OS/runtime/Kubernetes và kết quả kiểm thử**, không dựa duy nhất vào dòng `USER` trong Dockerfile hoặc kết quả `id`.

## Tài liệu tham khảo để đối chiếu theo phiên bản

1. [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): kiến trúc, yêu cầu host, daemon/socket, systemd và giới hạn tính năng.
2. [Docker — Isolate containers with a user namespace](https://docs.docker.com/engine/security/userns-remap/): khác biệt giữa user namespace remapping của container và daemon rootful.
3. [Dockerfile reference — USER](https://docs.docker.com/reference/dockerfile/#user): UID/GID mặc định của image và hành vi khi build/run.
4. [Docker Engine — Running containers](https://docs.docker.com/engine/containers/run/): `--user`, capabilities, security options, mạng và mount.
5. [Podman — Official Documentation](https://docs.podman.io/): rootless, user namespaces, `keep-id`, network, storage và service/socket.
6. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping và phạm vi đặc quyền trong user namespaces.
7. [Linux man-pages — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html): các dải subordinate UID được cấp cho người dùng.
8. [Linux man-pages — subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): các dải subordinate GID.
9. [Kubernetes — User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): cách user namespace của Pod hoạt động và các điều kiện hỗ trợ theo phiên bản.
10. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `runAsNonRoot` và giảm đặc quyền Linux.
11. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container security theo vòng đời, host, runtime, image và registry.

> **Phạm vi kỹ thuật:** Ví dụ chủ yếu áp dụng cho Linux. Chi tiết user namespace, rootless networking, cgroup delegation, overlay storage, socket location và `hostUsers` có thể thay đổi theo phiên bản Docker/Podman, Kubernetes, kernel, distro và CSI/CNI. Chỉ thao tác trên hệ thống được phép; với production, xác minh tài liệu vendor, năng lực runtime, bằng chứng ở process/host và kế hoạch rollback trước khi chuyển đổi.
