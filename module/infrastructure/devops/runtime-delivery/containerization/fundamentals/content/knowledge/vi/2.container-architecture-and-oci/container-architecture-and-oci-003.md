# Vai trò của containerd, shim và runtime cấp thấp như runc hoặc crun

Trong chương **Kiến trúc hệ sinh thái container và các chuẩn OCI**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Để hiểu một container được khởi chạy như thế nào, cần phân biệt vai trò của container engine, containerd, shim và runtime cấp thấp.

Trong một kiến trúc phổ biến trên Linux, **containerd** quản lý vòng đời container và các tài nguyên liên quan; **containerd-shim** giữ vai trò trung gian gắn với tiến trình container, giúp tiến trình tiếp tục hoạt động khi daemon containerd cần khởi động lại; còn **runc** hoặc **crun** thực hiện các bước tạo môi trường cô lập theo cấu hình OCI và yêu cầu kernel khởi chạy tiến trình. Các thành phần này phối hợp để biến image cùng cấu hình thành một tiến trình đang chạy.

## 1. Nhìn tổng thể kiến trúc thực thi container

Một lệnh như `docker run` hoặc một yêu cầu từ Kubernetes không trực tiếp tự tạo namespaces, mount filesystem và khởi chạy tiến trình. Yêu cầu đi qua các lớp quản lý, mỗi lớp đảm nhận một nhóm trách nhiệm. Sơ đồ dưới đây minh họa một đường đi thường gặp khi Docker Engine sử dụng containerd trên Linux:

```mermaid
flowchart TD
    A[Người vận hành / Docker CLI] --> B[Docker Engine API]
    B --> C[containerd]
    C --> D[containerd-shim]
    D --> E[runc hoặc crun]
    E --> F[Linux kernel]
    F --> G[Tiến trình ứng dụng trong container]
    C --> H[Image store và content store]
    C --> I[Snapshotter và root filesystem]
    C --> J[Network / volume qua thành phần tích hợp]
```

Trong sơ đồ này, containerd điều phối công việc và lưu trạng thái quản lý; shim duy trì kết nối quản lý với tiến trình container; runtime cấp thấp thiết lập môi trường ban đầu; kernel thực thi tiến trình và cung cấp các cơ chế cô lập. Chi tiết triển khai có thể khác nhau tùy container engine, runtime, phiên bản và hệ điều hành. Sơ đồ tập trung vào mô hình Linux với containerd và OCI runtime.

Khi sử dụng Kubernetes, đường đi thường bắt đầu từ kubelet. Kubelet gửi yêu cầu qua Container Runtime Interface (CRI) tới CRI plugin của containerd. Plugin này chuyển yêu cầu thành thao tác containerd, sau đó containerd và shim phối hợp với runtime cấp thấp để chạy workload. Như vậy, Kubernetes không cần gọi trực tiếp `runc` cho từng container; nó làm việc thông qua giao diện runtime đã cấu hình.

```mermaid
flowchart TD
    A[Kubelet] --> B[CRI: RunPodSandbox / CreateContainer / StartContainer]
    B --> C[containerd CRI plugin]
    C --> D[containerd task và snapshot]
    D --> E[containerd-shim]
    E --> F[runc hoặc crun]
    F --> G[Linux kernel]
    G --> H[Container process]
```

## 2. containerd là gì và đảm nhận những việc nào?

`containerd` là một container runtime cấp cao, tập trung quản lý vòng đời container và những thành phần cần thiết để phân phối, chuẩn bị và chạy container. Nó được thiết kế như một dịch vụ nền (daemon) có API để các hệ thống khác tích hợp. Docker Engine và Kubernetes có thể sử dụng containerd làm thành phần quản lý thực thi.

containerd đảm nhiệm các nhóm công việc chính sau:

- **Quản lý image và nội dung:** tiếp nhận image, lưu metadata, quản lý content-addressed blobs và chuẩn bị các lớp filesystem để tạo root filesystem cho container.
- **Quản lý snapshot:** phối hợp snapshotter để tạo, mount và quản lý các snapshot filesystem. Snapshotter có thể sử dụng overlay filesystem hoặc một cơ chế lưu trữ phù hợp khác.
- **Quản lý container và task:** lưu cấu hình, metadata và trạng thái quản lý; tạo task để đại diện cho tiến trình hoặc nhóm tiến trình đang được thực thi.
- **Điều phối runtime:** chọn runtime handler, tạo shim và yêu cầu runtime cấp thấp thực hiện thao tác theo đặc tả OCI.
- **Quản lý vòng đời:** cung cấp thao tác tạo, khởi chạy, tạm dừng, tiếp tục, kết thúc và xóa task/container theo khả năng của runtime và nền tảng.
- **Tích hợp nền tảng:** cung cấp API và plugin để các hệ thống như Docker Engine hoặc CRI plugin của Kubernetes sử dụng.

containerd không đồng nghĩa với toàn bộ nền tảng Docker. Docker Engine cung cấp thêm API và trải nghiệm người dùng, bao gồm lệnh `docker`, các tính năng quản lý ở cấp sản phẩm và những thành phần tích hợp khác. containerd tập trung vào quản lý vòng đời container ở lớp nền. Một hệ thống có thể dùng containerd mà không cần Docker Engine.

### Container record và task

Trong containerd, cần phân biệt đối tượng **container** với **task**:

| Khái niệm | Ý nghĩa | Ví dụ trạng thái |
| --- | --- | --- |
| Container | Metadata mô tả container: image, snapshot/root filesystem, cấu hình runtime và thông tin quản lý | Có thể tồn tại dù chưa có tiến trình chạy |
| Task | Thực thể thực thi gắn với container, đại diện cho tiến trình được runtime khởi chạy | Created, Running, Paused, Stopped tùy trạng thái |

Sự tách biệt này hữu ích vì cấu hình và filesystem của container có thể được chuẩn bị trước, trong khi task được tạo và khởi chạy ở thời điểm khác. Khi task kết thúc, metadata container có thể vẫn còn để người vận hành kiểm tra hoặc xóa theo quy trình. Vì thế, một container record còn tồn tại không nhất thiết có nghĩa là ứng dụng đang chạy.

### API và plugin

containerd cung cấp API cho client và các thành phần tích hợp. Kiến trúc plugin cho phép bổ sung hoặc lựa chọn các khả năng như snapshotter, content service, runtime và các thành phần khác. Ví dụ, một hệ thống có thể sử dụng snapshotter overlayfs để quản lý filesystem trên Linux; cấu hình khác có thể sử dụng snapshotter phù hợp với storage backend của môi trường.

Khi triển khai thực tế, lựa chọn snapshotter và runtime handler ảnh hưởng đến cách filesystem được tạo, cách workload được khởi chạy và những tính năng nền tảng có thể sử dụng. Người vận hành nên kiểm tra cấu hình containerd của chính môi trường thay vì giả định mọi máy đều có cùng plugin hoặc cùng đường dẫn socket.

## 3. Shim là gì và vì sao cần shim?

**Shim** là tiến trình trung gian tồn tại giữa containerd và tiến trình container. Với kiến trúc containerd runtime v2, containerd khởi chạy một shim phù hợp với runtime handler. Shim giao tiếp với containerd qua giao thức nội bộ, thường là ttrpc, và làm việc với runtime cấp thấp để tạo hoặc quản lý tiến trình container.

Shim giải quyết một vấn đề vòng đời quan trọng: daemon quản lý không nên trở thành tiến trình cha duy nhất mà sự tồn tại của nó quyết định trực tiếp việc container còn chạy hay không. Khi containerd phải khởi động lại hoặc được nâng cấp, shim có thể tiếp tục giữ vai trò quản lý tiến trình container và kết nối trạng thái thực thi trở lại khi containerd hoạt động. Nhờ đó, một lần khởi động lại daemon containerd không mặc nhiên buộc tất cả container đang chạy phải dừng.

Shim thường đảm nhận các trách nhiệm sau:

- Duy trì tiến trình quản lý gắn với container hoặc workload theo runtime handler.
- Giao tiếp với containerd để nhận yêu cầu và báo cáo trạng thái task.
- Theo dõi tiến trình container, thu nhận trạng thái kết thúc và hỗ trợ thu hồi tiến trình con (reaping) khi cần.
- Quản lý hoặc chuyển tiếp các luồng standard input, standard output và standard error theo cấu hình.
- Gọi runtime cấp thấp để tạo, khởi chạy hoặc thực hiện các thao tác vòng đời ban đầu.
- Duy trì khả năng quản lý tiến trình container trong thời gian daemon containerd tạm thời không hoạt động.

Không nên hiểu shim là một container khác hay là một runtime thay thế hoàn toàn runc/crun. Shim là lớp điều phối và duy trì vòng đời; runtime cấp thấp thực hiện các bước thiết lập môi trường theo OCI. Cách tổ chức tiến trình shim có thể thay đổi theo runtime handler: mô hình runc phổ biến dùng shim cho từng container, trong khi một số runtime chuyên biệt có thể tổ chức shim theo sandbox hoặc nhóm workload.

### Shim khác gì với dockershim?

Hai tên gọi dễ gây nhầm lẫn:

- **containerd-shim** là thành phần của kiến trúc containerd, nằm giữa containerd và tiến trình container.
- **dockershim** là lớp tích hợp lịch sử từng cho phép kubelet giao tiếp với Docker Engine thông qua CRI. Kubernetes đã loại bỏ dockershim tích hợp khỏi kubelet từ phiên bản 1.24; điều đó không có nghĩa containerd-shim bị loại bỏ. Đây là hai thành phần ở hai vị trí kiến trúc khác nhau.

Khi đọc tài liệu hoặc log, cần xác định đang nói về shim nào. Việc nhầm dockershim với containerd-shim có thể dẫn đến chẩn đoán sai đường đi của yêu cầu tạo container.

## 4. Runtime cấp thấp: runc và crun

Runtime cấp thấp (low-level runtime) nhận cấu hình container theo đặc tả OCI Runtime Specification và thực hiện các thao tác cần thiết để tạo tiến trình trong môi trường cô lập. Trên Linux, các thao tác thường bao gồm thiết lập namespaces, cgroups, mount, root filesystem, credentials, capabilities, bộ lọc system call và cấu hình tiến trình trước khi `exec` chương trình cần chạy.

Hai runtime thường gặp là `runc` và `crun`.

### runc

`runc` là một triển khai runtime theo OCI Runtime Specification, được sử dụng rộng rãi trong hệ sinh thái container. Nó thực hiện các thao tác tạo, khởi chạy, kết thúc và xóa container theo cấu hình runtime. Nhiều nền tảng dựa vào runc thông qua containerd hoặc các lớp quản lý khác.

Trong mô hình thường gặp, runc được gọi để thực hiện các thao tác vòng đời ban đầu rồi kết thúc; shim tiếp tục tồn tại để theo dõi tiến trình container và giao tiếp với containerd. Vì vậy, không nên mặc định rằng có một tiến trình `runc` thường trực cho toàn bộ thời gian container chạy.

### crun

`crun` cũng là một triển khai OCI runtime, được viết bằng C. Nó có thể được dùng thay cho runc trong những môi trường và runtime handler hỗ trợ. crun được thiết kế gọn nhẹ và có thể có thời gian khởi chạy hoặc mức tiêu thụ bộ nhớ thấp trong một số tình huống; kết quả thực tế phụ thuộc workload, cấu hình kernel, storage và cách tích hợp.

crun không phải một container engine. Nó không thay thế toàn bộ chức năng quản lý image, content store, snapshot và vòng đời cấp cao của containerd. Nó thực hiện vai trò runtime cấp thấp theo OCI, tương tự vị trí mà runc đảm nhiệm.

### So sánh vai trò

| Thành phần | Lớp kiến trúc | Trách nhiệm chính | Vòng đời điển hình |
| --- | --- | --- | --- |
| containerd | Runtime cấp cao | Quản lý image, snapshot, metadata, task và điều phối runtime | Dịch vụ nền lâu dài |
| containerd-shim | Lớp trung gian theo runtime handler | Giữ liên kết quản lý với tiến trình container, theo dõi trạng thái và I/O | Tồn tại cùng vòng đời task/container theo thiết kế runtime |
| runc | Runtime cấp thấp | Thực thi OCI lifecycle, thiết lập môi trường cô lập và khởi chạy tiến trình | Thường được gọi cho thao tác rồi kết thúc |
| crun | Runtime cấp thấp | Thực thi OCI lifecycle như một lựa chọn thay thế runc | Thường được gọi cho thao tác rồi kết thúc |

## 5. OCI Runtime Specification kết nối các thành phần ra sao?

Open Container Initiative (OCI) công bố các đặc tả giúp những công cụ khác nhau có thể trao đổi image và thực thi container theo một hợp đồng chung. Với chủ đề này, đặc tả quan trọng là **OCI Runtime Specification**.

Một OCI runtime bundle thường gồm:

- `config.json`: mô tả cấu hình runtime, bao gồm process, root filesystem, mounts, namespaces, cgroups, hooks, Linux capabilities và các thiết lập liên quan.
- Thư mục `rootfs`: hệ thống tệp gốc mà tiến trình container sử dụng.

Runtime nhận bundle và thực hiện các thao tác theo vòng đời OCI. Một số thao tác thường gặp là:

1. `create`: tạo container runtime và chuẩn bị tiến trình theo cấu hình, nhưng chưa thực thi chương trình chính.
2. `start`: cho phép tiến trình đã tạo bắt đầu thực thi.
3. `state`: truy vấn trạng thái container runtime.
4. `kill`: gửi tín hiệu đến tiến trình trong container.
5. `delete`: xóa trạng thái runtime sau khi container đã dừng theo yêu cầu.

Runtime cấp thấp không cần biết người dùng đã gõ `docker run`, Kubernetes đã tạo Pod hay một hệ thống điều phối khác đã gửi yêu cầu. Nó nhận cấu hình theo hợp đồng OCI và thực hiện phần việc của mình. Lớp quản lý cấp cao chịu trách nhiệm chuẩn bị image, filesystem, cấu hình và gọi runtime đúng trình tự.

Ví dụ, một bundle có thể chứa cấu hình rút gọn minh họa như sau. Đây chỉ là đoạn trích để cho thấy cấu trúc; một `config.json` thực tế cần các trường bắt buộc và giá trị phù hợp với môi trường:

```json
{
  "ociVersion": "1.0.2",
  "process": {
    "terminal": false,
    "args": ["/usr/bin/my-service"],
    "cwd": "/",
    "env": ["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin"]
  },
  "root": {
    "path": "rootfs",
    "readonly": true
  },
  "linux": {
    "namespaces": [
      {"type": "pid"},
      {"type": "mount"},
      {"type": "network"},
      {"type": "uts"},
      {"type": "ipc"}
    ]
  }
}
```

Runtime chuyển các trường cấu hình thành thao tác hệ thống. Ví dụ, `process.args` xác định chương trình và đối số sẽ chạy; `root.path` chỉ tới root filesystem; các namespace yêu cầu runtime tạo góc nhìn cô lập tương ứng. Runtime có thể thiết lập thêm user, capabilities, seccomp, cgroups và mounts theo cấu hình đầy đủ.

## 6. Trình tự tạo và chạy container qua containerd

Một luồng thực thi tổng quát có thể chia thành các giai đoạn dưới đây. Chi tiết nội bộ thay đổi theo phiên bản và runtime handler, nhưng trách nhiệm giữa các lớp tương đối ổn định.

```mermaid
sequenceDiagram
    participant Client as Docker Engine / CRI plugin
    participant C as containerd
    participant S as containerd-shim
    participant R as runc / crun
    participant K as Linux kernel
    Client->>C: Yêu cầu tạo container và task
    C->>C: Chuẩn bị image, snapshot, rootfs và metadata
    C->>S: Khởi chạy shim và gửi cấu hình task
    S->>R: create theo OCI bundle
    R->>K: Thiết lập namespace, mount, cgroup, credentials
    K-->>R: Môi trường tiến trình đã được chuẩn bị
    R-->>S: Trả kết quả create
    S->>R: start
    R->>K: Cho tiến trình ứng dụng thực thi
    K-->>S: Theo dõi tiến trình và trạng thái thoát
    S-->>C: Báo cáo trạng thái task
    C-->>Client: Trả kết quả thao tác
```

Có thể diễn giải từng giai đoạn như sau:

**Tiếp nhận yêu cầu.** Docker Engine hoặc CRI plugin gửi yêu cầu tạo workload tới containerd. Yêu cầu có thể chỉ định image, command, biến môi trường, mount, giới hạn tài nguyên và runtime handler.

**Chuẩn bị image và filesystem.** containerd kiểm tra image đã có trong content store hay chưa; nếu cần, lớp phía trên thực hiện việc pull image. Snapshotter chuẩn bị root filesystem từ các lớp image. Cấu hình container được lưu trong metadata.

**Tạo shim và task.** containerd chọn runtime handler và khởi chạy shim phù hợp. Shim nhận thông tin về task, bundle và các thiết lập I/O cần thiết.

**Thực thi runtime cấp thấp.** Shim gọi runc hoặc crun để thực hiện các thao tác OCI. Runtime thiết lập root filesystem, mount, namespaces, cgroups và thông tin bảo mật trước khi khởi chạy tiến trình ứng dụng.

**Theo dõi tiến trình.** Sau khi tiến trình chính bắt đầu, shim theo dõi trạng thái, nhận biết khi tiến trình kết thúc và báo cáo lại cho containerd. containerd cập nhật trạng thái quản lý và phản hồi cho client.

**Dừng và dọn dẹp.** Khi nhận yêu cầu dừng, lớp quản lý gửi tín hiệu thông qua shim/runtime. Sau khi tiến trình kết thúc, runtime và shim hoàn tất các thao tác dọn dẹp; metadata và snapshot được xóa theo yêu cầu và chính sách của lớp quản lý.

## 7. Điều gì xảy ra khi containerd khởi động lại?

Một lợi ích quan trọng của shim là tách vòng đời tiến trình container khỏi vòng đời daemon containerd. Nếu containerd bị dừng để nâng cấp hoặc khởi động lại, shim có thể tiếp tục giữ tiến trình container hoạt động. Khi containerd chạy lại, nó có thể kết nối tới shim còn tồn tại và khôi phục thông tin trạng thái cần thiết.

Điều này không có nghĩa mọi lỗi của containerd đều không ảnh hưởng đến workload. Kernel, shim, tiến trình ứng dụng, filesystem, mạng và các dịch vụ phụ thuộc vẫn có thể gặp sự cố riêng. Cơ chế shim chỉ giúp giảm sự phụ thuộc trực tiếp giữa tiến trình container và daemon quản lý.

Ví dụ, giả sử container `orders-api` đang phục vụ yêu cầu. Người vận hành khởi động lại dịch vụ containerd để áp dụng cấu hình. Trong một triển khai containerd-shim phù hợp, shim của container vẫn tồn tại và tiến trình `orders-api` tiếp tục chạy. Sau khi containerd khởi động lại, daemon có thể kết nối lại và tiếp tục quản lý task. Thời gian gián đoạn API không nhất thiết xảy ra chỉ vì daemon containerd được khởi động lại, dù các thao tác quản lý trong khoảng thời gian đó có thể tạm thời không khả dụng.

Đây là lý do khi điều tra sự cố cần phân biệt trạng thái daemon containerd với trạng thái tiến trình container. `containerd` không hoạt động không tự động chứng minh rằng tất cả tiến trình container đã dừng; cần kiểm tra trạng thái thực tế và log của các thành phần liên quan.

## 8. Chọn runc hay crun?

Với ứng dụng thông thường, người vận hành thường không cần chọn runtime cấp thấp cho từng lệnh chạy container. Lựa chọn được cấu hình ở container engine hoặc runtime handler. Việc thay đổi cần dựa trên yêu cầu tương thích và kết quả kiểm thử trong môi trường mục tiêu.

Một số tiêu chí để cân nhắc:

- **Tương thích:** kiểm tra phiên bản runtime, kernel, containerd, đặc tả OCI và tính năng mà workload yêu cầu.
- **Hiệu năng:** đo thời gian tạo container, mức sử dụng CPU/bộ nhớ và hành vi khi có nhiều container khởi chạy đồng thời. Không suy ra hiệu năng chỉ từ ngôn ngữ triển khai.
- **Tính năng Linux:** xác minh hỗ trợ namespaces, cgroups v1/v2, rootless, seccomp, SELinux, AppArmor, hooks và các yêu cầu bảo mật liên quan.
- **Hỗ trợ của nền tảng:** bảo đảm Docker Engine, containerd, Kubernetes CRI plugin hoặc bản phân phối đang dùng có runtime handler tương ứng.
- **Vận hành:** xem xét log, công cụ chẩn đoán, tài liệu, quy trình cập nhật và năng lực của đội ngũ.

runc là lựa chọn phổ biến và được hỗ trợ rộng trong nhiều hệ sinh thái. crun có thể phù hợp khi nền tảng hỗ trợ và các phép đo cho thấy lợi ích về tài nguyên hoặc thời gian khởi chạy. Cả hai đều phải được cấu hình an toàn và cập nhật theo quy trình quản lý phần mềm của môi trường.

## 9. Quan sát và chẩn đoán từng lớp

Khi container không khởi chạy, cần xác định lỗi phát sinh ở lớp nào. Một số dấu hiệu thường gặp:

| Dấu hiệu | Lớp cần kiểm tra trước | Hướng kiểm tra |
| --- | --- | --- |
| Client không kết nối được tới daemon | Docker Engine hoặc containerd API/socket | Kiểm tra dịch vụ, socket, quyền truy cập và endpoint cấu hình |
| Không tìm thấy image hoặc pull thất bại | Image/content store và registry | Kiểm tra tên image, tag, xác thực registry, DNS và kết nối mạng |
| Không tạo được root filesystem | Snapshotter và storage | Kiểm tra plugin snapshotter, dung lượng, filesystem và mount |
| Task không được tạo | containerd, shim hoặc runtime handler | Kiểm tra cấu hình runtime, log daemon và log shim |
| Lỗi namespace, mount hoặc cgroup | Runtime cấp thấp và kernel | Kiểm tra kernel, quyền, cgroups, cấu hình mount và chính sách bảo mật |
| Container chạy rồi thoát ngay | Tiến trình ứng dụng và cấu hình process | Xem exit code, command, entrypoint, biến môi trường và log ứng dụng |
| Không thể truy cập dịch vụ | Network và ứng dụng | Kiểm tra network namespace, port mapping, route, DNS và trạng thái lắng nghe |

Trên máy dùng Docker Engine, một số lệnh cơ bản giúp kiểm tra ở lớp engine:

```bash
# Kiểm tra trạng thái Docker Engine và containerd
docker info
systemctl status docker
systemctl status containerd

# Liệt kê container và xem log ứng dụng
docker ps -a
docker logs <container-name>
docker inspect <container-name>
```

Trên môi trường sử dụng containerd trực tiếp, `ctr` là CLI mức thấp hữu ích để chẩn đoán và kiểm tra đối tượng containerd:

```bash
# Liệt kê plugin đã được nạp
sudo ctr plugins ls

# Liệt kê image, container record và task
sudo ctr images ls
sudo ctr containers ls
sudo ctr tasks ls
```

`ctr` chủ yếu phục vụ thao tác và chẩn đoán ở mức containerd; giao diện và trải nghiệm của nó không được thiết kế như một CLI thân thiện tương đương Docker cho mọi quy trình vận hành. Trong môi trường Kubernetes, `crictl` thường phù hợp hơn để kiểm tra đối tượng theo CRI, còn `kubectl` cung cấp góc nhìn ở lớp Kubernetes.

Log của daemon containerd có thể được xem qua hệ thống quản lý dịch vụ, chẳng hạn:

```bash
sudo journalctl -u containerd --since "15 minutes ago"
```

Đường dẫn log, tên service và quyền truy cập thay đổi theo bản phân phối Linux. Trước khi kết luận runtime bị lỗi, hãy xác định chính xác daemon, shim, runtime handler và workload nào đang liên quan.

## 10. Ví dụ: containerd chạy một container với runc

Giả sử một máy Linux đã cài containerd, runc và công cụ `ctr`. Người vận hành muốn tải image Nginx, tạo container record và khởi chạy task:

```bash
# Tải image vào namespace mặc định của ctr
sudo ctr images pull docker.io/library/nginx:alpine

# Tạo container record từ image
sudo ctr containers create \
  docker.io/library/nginx:alpine \
  nginx-demo

# Tạo và khởi chạy task
sudo ctr tasks start --detach nginx-demo

# Xem task đang chạy
sudo ctr tasks ls

# Dừng task và xóa task/container record
sudo ctr tasks kill nginx-demo
sudo ctr tasks delete nginx-demo
sudo ctr containers delete nginx-demo
```

Đây là ví dụ minh họa luồng containerd ở mức thấp. Nó không tự cấu hình đầy đủ việc công bố cổng, mạng ứng dụng, volume dữ liệu hoặc chính sách triển khai production. Cú pháp và yêu cầu quyền có thể thay đổi theo phiên bản containerd. Trong thực tế, Docker Engine hoặc CRI plugin thường cung cấp lớp cấu hình và trải nghiệm phù hợp hơn cho hệ thống ứng dụng.

Khi `ctr tasks start` được gọi, containerd sử dụng runtime handler mặc định hoặc handler được cấu hình, tạo shim và phối hợp runtime cấp thấp để bắt đầu tiến trình Nginx. Người vận hành nhìn thấy task qua `ctr tasks ls`; tiến trình Nginx thực tế được kernel lập lịch như một tiến trình trên máy chủ nhưng chạy trong môi trường cô lập đã cấu hình.

## 11. Những ngộ nhận thường gặp

**“containerd là runtime cấp thấp giống runc.”** containerd là runtime cấp cao, quản lý image, snapshot, metadata và task. runc hoặc crun là runtime cấp thấp thực thi cấu hình OCI để khởi chạy tiến trình.

**“Shim chỉ là một tiến trình phụ không quan trọng.”** Shim giúp duy trì vòng đời và trạng thái quản lý của tiến trình container, đặc biệt khi daemon containerd cần khởi động lại. Nó là một phần có chủ đích trong kiến trúc runtime.

**“runc luôn chạy suốt thời gian container hoạt động.”** Trong mô hình phổ biến, runc được gọi để thực hiện thao tác OCI rồi kết thúc; shim theo dõi tiến trình container trong thời gian chạy.

**“crun là một container engine khác.”** crun là một OCI runtime cấp thấp. Nó không thay thế containerd hoặc Docker Engine trong việc quản lý image, snapshot và API cấp cao.

**“Docker, containerd và Kubernetes gọi thẳng runtime theo cùng một cách.”** Các hệ thống này có lớp API và trách nhiệm khác nhau. Docker Engine có thể sử dụng containerd; kubelet giao tiếp với CRI runtime; containerd sau đó điều phối shim và runtime cấp thấp.

**“Khởi động lại containerd chắc chắn làm dừng mọi container.”** Shim có thể giữ tiến trình container tiếp tục hoạt động trong khi daemon containerd khởi động lại. Cần kiểm tra trạng thái thực tế của task và shim thay vì suy luận chỉ từ trạng thái daemon.

## Kết luận

containerd, shim và runtime cấp thấp giải quyết những phần việc khác nhau trong quá trình thực thi container. containerd quản lý image, snapshot, metadata và task; shim duy trì mối liên kết quản lý với tiến trình container và hỗ trợ vòng đời độc lập hơn với daemon; runc hoặc crun thực hiện cấu hình OCI để kernel tạo môi trường cô lập và chạy ứng dụng.

Khi hiểu đúng các lớp này, người vận hành có thể lần theo đường đi từ Docker Engine hoặc Kubernetes tới tiến trình thực tế, chọn runtime handler phù hợp, đọc trạng thái container và chẩn đoán lỗi ở đúng thành phần. Đây là nền tảng cần thiết để xây dựng, phân phối và vận hành container ổn định trong hệ thống DevOps.
