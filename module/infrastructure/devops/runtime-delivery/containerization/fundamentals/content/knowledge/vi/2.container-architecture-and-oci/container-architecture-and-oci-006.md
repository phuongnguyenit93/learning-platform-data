# Kiến trúc hệ sinh thái container và các chuẩn OCI

## OCI Runtime Specification và cấu hình tiến trình container

OCI Runtime Specification (OCI Runtime Spec) định nghĩa hợp đồng giữa một công cụ quản lý container và runtime cấp thấp chịu trách nhiệm tạo, khởi chạy, theo dõi và kết thúc container. Hợp đồng này mô tả bundle, file cấu hình `config.json`, tiến trình cần chạy, filesystem gốc, các thiết lập cô lập và tài nguyên. Nhờ có chuẩn chung, những công cụ tạo bundle và các runtime tương thích có thể phối hợp mà không phải phụ thuộc vào một giao diện riêng của từng nhà cung cấp.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu image, layer, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. OCI Runtime Spec kết nối các phần đó ở thời điểm chạy: nó cho biết runtime cần thiết lập môi trường và tiến trình container ra sao. Hiểu cấu hình này giúp xác định rõ ứng dụng sẽ chạy với người dùng nào, lệnh nào, biến môi trường nào, filesystem nào và giới hạn tài nguyên nào.

### 1. OCI Runtime Spec nằm ở đâu trong hệ sinh thái OCI?

Open Container Initiative (OCI) duy trì các đặc tả mở để chuẩn hóa những phần quan trọng của hệ sinh thái container. Ba đặc tả thường được nhắc đến giải quyết các lớp công việc khác nhau:

| Đặc tả | Phạm vi chính | Câu hỏi được trả lời |
|---|---|---|
| OCI Image Specification | Cấu trúc image, manifest, config và layer | Image được đóng gói và mô tả như thế nào? |
| OCI Distribution Specification | Giao thức phân phối image qua registry | Client trao đổi manifest và blob với registry ra sao? |
| OCI Runtime Specification | Bundle và hành vi runtime khi tạo, chạy, kết thúc container | Runtime phải thiết lập container và tiến trình như thế nào? |

Một quy trình điển hình bắt đầu bằng việc build image theo Image Spec và đẩy image lên registry theo Distribution Spec. Công cụ cấp cao như container engine hoặc trình quản lý workload tải image, chuẩn bị filesystem gốc, nhận cấu hình triển khai rồi tạo một OCI bundle. Runtime tương thích OCI đọc bundle và thực hiện vòng đời container.

`runc` là một ví dụ về runtime cấp thấp triển khai OCI Runtime Spec. Các công cụ cấp cao như Docker Engine, containerd hoặc CRI-O đảm nhiệm thêm công việc quản lý image, vòng đời workload, mạng, lưu trữ và tích hợp nền tảng. Tùy kiến trúc, chúng có thể gọi runtime trực tiếp hoặc thông qua một lớp shim. OCI Runtime Spec không quy định một CLI bắt buộc và cũng không định nghĩa toàn bộ cách registry, bộ lập lịch hay plugin mạng hoạt động.

### 2. Bundle: đầu vào của runtime

Theo OCI Runtime Spec, một *runtime bundle* là thư mục chứa ít nhất file `config.json` và filesystem gốc của container. Cấu trúc minh họa:

```text
api-bundle/
├── config.json
└── rootfs/
    ├── app/
    │   └── api
    ├── etc/
    ├── proc/
    ├── dev/
    └── usr/
```

`rootfs` chứa cây filesystem mà tiến trình container nhìn thấy sau khi runtime thiết lập root filesystem. Thư mục này thường được tạo từ các layer của image. `config.json` mô tả phiên bản đặc tả, tiến trình, root filesystem, mount, hostname và các thiết lập phụ thuộc nền tảng. Đường dẫn `root.path` được diễn giải tương đối với bundle nếu dùng đường dẫn tương đối, vì vậy runtime cần được gọi với đúng bundle.

Hai thành phần này có vai trò khác nhau:

- `rootfs` cung cấp chương trình, thư viện, file cấu hình mặc định và các thư mục mà tiến trình sử dụng.
- `config.json` hướng dẫn runtime cách dựng môi trường chạy từ rootfs và cách khởi chạy tiến trình.

Runtime không nhất thiết tự tải image từ registry hoặc giải nén layer. Đó thường là nhiệm vụ của engine hay thành phần quản lý image trước khi gọi runtime. Vì vậy, một bundle phải trỏ đến rootfs đã được chuẩn bị sẵn và phải có những mount point cần thiết cho cấu hình.

### 3. Cấu hình tiến trình trong `config.json`

Trường `process` mô tả chương trình mà runtime phải chạy và môi trường của chương trình đó. Các trường thường gặp gồm:

| Trường | Ý nghĩa | Lưu ý khi cấu hình |
|---|---|---|
| `terminal` | Có cấp pseudo-terminal cho tiến trình hay không | Dịch vụ nền thường không cần terminal; shell tương tác có thể cần |
| `user` | UID, GID và các group bổ sung của tiến trình | Ưu tiên tài khoản không phải root và bảo đảm quyền đọc/ghi phù hợp trong rootfs |
| `args` | Mảng đối số truyền cho chương trình, phần tử đầu là chương trình cần thực thi | Dùng dạng mảng để tránh phụ thuộc vào cách shell phân tích chuỗi |
| `env` | Danh sách biến môi trường dạng `KEY=VALUE` | Không đưa secret cố định vào image hoặc file cấu hình được lưu công khai |
| `cwd` | Thư mục làm việc hiện tại | Thư mục phải tồn tại và có quyền truy cập trong rootfs |
| `capabilities` | Các Linux capabilities được cấp cho tiến trình | Chỉ cấp những quyền thực sự cần thiết |
| `rlimits` | Giới hạn tài nguyên theo cơ chế resource limit của tiến trình | Chọn giá trị phù hợp với số file mở, số tiến trình và workload |
| `noNewPrivileges` | Ngăn tiến trình nhận thêm đặc quyền qua các lần thực thi tiếp theo | Thường nên bật nếu ứng dụng tương thích |

Ví dụ dưới đây minh họa phần cấu hình chính cho một API chạy bằng UID/GID 10001 trong `/app`. Đây là cấu hình học tập rút gọn; một bundle thực tế còn phải bảo đảm rootfs, mount point, thiết bị, quyền và các thiết lập nền tảng phù hợp.

```json
{
  "ociVersion": "1.0.2",
  "process": {
    "terminal": false,
    "user": {
      "uid": 10001,
      "gid": 10001,
      "additionalGids": []
    },
    "args": ["/app/api", "--port", "8080"],
    "env": [
      "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
      "APP_ENV=production"
    ],
    "cwd": "/app",
    "noNewPrivileges": true,
    "capabilities": {
      "bounding": [],
      "effective": [],
      "inheritable": [],
      "permitted": [],
      "ambient": []
    },
    "rlimits": [
      {
        "type": "RLIMIT_NOFILE",
        "hard": 1024,
        "soft": 1024
      }
    ]
  },
  "root": {
    "path": "rootfs",
    "readonly": true
  },
  "hostname": "api-container",
  "mounts": [
    {
      "destination": "/proc",
      "type": "proc",
      "source": "proc",
      "options": ["nosuid", "noexec", "nodev"]
    },
    {
      "destination": "/dev",
      "type": "tmpfs",
      "source": "tmpfs",
      "options": ["nosuid", "strictatime", "mode=755", "size=65536k"]
    }
  ],
  "linux": {
    "namespaces": [
      { "type": "pid" },
      { "type": "network" },
      { "type": "ipc" },
      { "type": "uts" },
      { "type": "mount" },
      { "type": "cgroup" }
    ],
    "resources": {
      "memory": { "limit": 268435456 },
      "cpu": { "shares": 512 },
      "pids": { "limit": 128 }
    },
    "maskedPaths": ["/proc/kcore", "/proc/keys"],
    "readonlyPaths": ["/proc/sys", "/proc/sysrq-trigger"]
  }
}
```

Một vài điểm cần đọc đúng trong ví dụ:

- `ociVersion` khai báo phiên bản Runtime Spec mà bundle sử dụng. Phiên bản phải được runtime hỗ trợ; không nên sao chép một giá trị phiên bản mà không kiểm tra runtime đích.
- `args` là mảng đối số theo dạng thực thi tiến trình. Nếu cần shell, phải khai báo shell và lệnh như các đối số riêng; runtime không mặc định diễn giải `args` như một chuỗi shell.
- `env` là môi trường tiến trình nhận khi khởi chạy. Giá trị nhạy cảm nên được cấp qua cơ chế secret hoặc môi trường triển khai được kiểm soát.
- `root.readonly` yêu cầu root filesystem ở chế độ chỉ đọc. Ứng dụng cần ghi dữ liệu phải có mount ghi được dành riêng cho đúng đường dẫn đó.
- Các mount `/proc` và `/dev` là một phần của môi trường filesystem. Mount point đích cần tồn tại trong rootfs và tùy workload có thể cần thêm thiết bị hoặc mount khác.
- Các mảng capability rỗng thể hiện ví dụ không cấp Linux capability bổ sung cho tiến trình. Nếu ứng dụng cần một quyền cụ thể, hãy thêm đúng capability cần thiết và xem xét cả các tập bounding, effective, permitted, inheritable và ambient.
- `resources` là cấu hình giới hạn tài nguyên theo nền tảng Linux. Các giá trị trong ví dụ là minh họa; cần đo tải và kiểm tra cách runtime ánh xạ chúng sang cgroups trên host.

### 4. Cô lập tiến trình bằng namespaces

Phần `linux.namespaces` chỉ định những namespace mà runtime cần tạo hoặc tham gia cho container. Namespace cung cấp góc nhìn cô lập đối với một nhóm tài nguyên của kernel. Các loại thường gặp gồm:

| Namespace | Phạm vi được cô lập | Tác động tới tiến trình |
|---|---|---|
| `pid` | Không gian định danh tiến trình | Tiến trình trong container có cây PID riêng; tiến trình đầu tiên thường thấy mình là PID 1 |
| `network` | Thiết bị mạng, địa chỉ, route và socket network namespace | Container có thể có network stack riêng; cần thành phần khác cấu hình interface và kết nối |
| `mount` | Danh sách mount point | Container có cây mount riêng theo cấu hình runtime |
| `uts` | Hostname và domain name | Có thể đặt hostname riêng cho container |
| `ipc` | Cơ chế giao tiếp liên tiến trình System V IPC và POSIX message queue | Giảm chia sẻ IPC ngoài phạm vi được cấu hình |
| `user` | Ánh xạ UID/GID giữa bên trong và bên ngoài namespace | Có thể cho tiến trình thấy UID 0 bên trong nhưng ánh xạ thành UID không đặc quyền ở host |
| `cgroup` | Góc nhìn về phân cấp cgroup | Tiến trình có góc nhìn cgroup theo namespace được thiết lập |
| `time` | Một số đồng hồ thời gian của kernel | Cho phép cấu hình góc nhìn thời gian riêng trong các trường hợp được hỗ trợ |

Không phải mọi container đều cần tự tạo mọi namespace. Nếu một namespace không được khai báo, hành vi phụ thuộc vào mặc định và cách runtime gọi hệ điều hành; cần đọc cấu hình đầy đủ và tài liệu runtime để biết container chia sẻ tài nguyên nào với host hoặc container khác. Việc dùng chung namespace có thể là chủ đích, ví dụ chia sẻ network namespace giữa các container liên quan, nhưng làm giảm mức cô lập ở phạm vi đó.

Với user namespace, các trường `uidMappings` và `gidMappings` trong cấu hình Linux ánh xạ ID bên trong container sang ID trên host. Kỹ thuật này hỗ trợ rootless container và giảm quyền của tiến trình khi nhìn từ host. Việc sử dụng cần tương thích với kernel, runtime, quyền subordinate UID/GID và cấu hình filesystem.

Namespace tạo ranh giới về góc nhìn tài nguyên, nhưng không tự nó đặt giới hạn CPU hay bộ nhớ. Đó là nhiệm vụ của cgroups và các cấu hình tài nguyên liên quan.

### 5. Giới hạn tài nguyên bằng cgroups

OCI Runtime Spec mô tả các yêu cầu tài nguyên trong `linux.resources`. Runtime chuyển các giá trị này thành cấu hình cgroup phù hợp với hệ thống host. Những nhóm giới hạn thường gặp gồm:

- **CPU:** `shares` biểu diễn trọng số tương đối khi các workload cạnh tranh CPU; `quota` và `period` có thể giới hạn thời lượng CPU trong một chu kỳ. Trọng số tương đối không phải cam kết một lượng CPU cố định.
- **Memory:** `limit` đặt ngưỡng bộ nhớ. Nếu container vượt ngưỡng, kernel có thể kích hoạt cơ chế xử lý thiếu bộ nhớ và kết thúc tiến trình phù hợp với chính sách hệ thống.
- **PIDs:** `limit` giới hạn số tiến trình hoặc task mà workload có thể tạo, giúp kiểm soát lỗi sinh tiến trình không giới hạn.
- **Block I/O:** Có thể đặt giới hạn hoặc trọng số I/O theo thiết bị khi runtime và kernel hỗ trợ cấu hình tương ứng.
- **HugeTLB và các tài nguyên khác:** Có thể được cấu hình khi ứng dụng và nền tảng có nhu cầu cụ thể.

Ví dụ trong `config.json` đặt giới hạn bộ nhớ khoảng 256 MiB, CPU shares bằng 512 và tối đa 128 PID. CPU shares là trọng số tương đối, vì vậy không thể kết luận container được cấp một nửa CPU chỉ từ giá trị này. Các giới hạn cần được thiết kế dựa trên số liệu tải, mức tăng đột biến và yêu cầu độ trễ.

Nếu đặt memory limit quá thấp, ứng dụng có thể bị OOM kill trong khi host vẫn còn bộ nhớ. Nếu đặt CPU quota quá chặt, tiến trình có thể bị throttling và tăng độ trễ. Giới hạn PID quá thấp có thể làm worker hoặc subprocess không khởi chạy được. Vì vậy, cấu hình tài nguyên cần đi cùng metric, cảnh báo và kiểm thử dưới tải.

### 6. Mount, filesystem và các ranh giới bảo mật

`mounts` mô tả những filesystem cần gắn vào container. Mỗi mục thường có `destination`, `type`, `source` và `options`. Runtime sử dụng các thông tin này để thiết lập mount trong mount namespace.

Các lựa chọn mount có thể thay đổi đáng kể quyền của tiến trình:

- `ro` làm mount chỉ đọc; `rw` cho phép ghi nếu filesystem và quyền truy cập hỗ trợ.
- `nosuid` ngăn áp dụng hiệu lực set-user-ID/set-group-ID qua mount.
- `nodev` không cho diễn giải thiết bị đặc biệt trên mount như device node.
- `noexec` ngăn thực thi trực tiếp file từ mount theo cơ chế mount của Linux.
- `rbind` gắn cả các mount con trong một bind mount theo ngữ nghĩa recursive bind.

Không nên bind mount toàn bộ thư mục nhạy cảm của host vào container. Chỉ đưa vào những đường dẫn cần thiết, giới hạn quyền ghi và ưu tiên mount chỉ đọc. Với root filesystem, chế độ chỉ đọc giúp giảm thay đổi ngoài dự kiến; thư mục tạm, cache hoặc dữ liệu cần lưu phải được cấp qua mount riêng và có chính sách lưu trữ rõ ràng.

Các trường `maskedPaths` và `readonlyPaths` trong phần Linux cho phép che hoặc đặt chỉ đọc một số đường dẫn nhạy cảm trong rootfs. Cấu hình này bổ sung cho namespace và mount; nó không thay thế việc chạy bằng người dùng ít quyền, giới hạn capability, seccomp và cơ chế kiểm soát truy cập như SELinux hoặc AppArmor khi nền tảng hỗ trợ.

### 7. Vòng đời container theo runtime

OCI Runtime Spec mô tả các thao tác vòng đời để công cụ gọi runtime có thể quản lý container theo một trình tự rõ ràng. Với runtime như `runc`, các lệnh thường dùng tương ứng với các giai đoạn sau:

1. **Chuẩn bị bundle:** engine chuẩn bị `rootfs` và `config.json` trong một thư mục bundle.
2. **Create:** runtime tạo trạng thái container, thiết lập các tài nguyên cần thiết và chuẩn bị tiến trình nhưng chưa bắt đầu tiến trình ứng dụng.
3. **Start:** runtime bắt đầu tiến trình đã khai báo trong `process.args`.
4. **State:** công cụ có thể truy vấn trạng thái container để biết container đang ở trạng thái tạo, chạy hay đã dừng.
5. **Kill:** gửi tín hiệu tới tiến trình container, chẳng hạn `TERM`, để yêu cầu kết thúc có trật tự; có thể dùng tín hiệu mạnh hơn khi cần.
6. **Delete:** xóa trạng thái runtime của container sau khi tiến trình đã kết thúc và các điều kiện dọn dẹp được đáp ứng.

Ví dụ thao tác thủ công với `runc` giả định bundle đã được chuẩn bị và `config.json` hợp lệ:

```bash
cd api-bundle

# Tạo container nhưng chưa chạy tiến trình ứng dụng
sudo runc create api-01

# Xem trạng thái container
sudo runc state api-01

# Bắt đầu tiến trình trong process.args
sudo runc start api-01

# Yêu cầu ứng dụng kết thúc có trật tự
sudo runc kill api-01 TERM

# Xóa trạng thái sau khi container đã dừng
sudo runc delete api-01
```

Trong môi trường thực tế, engine thường quản lý các bước này thay cho người vận hành. Cần tránh xóa trạng thái khi container vẫn đang chạy; phải xử lý tiến trình và tài nguyên theo đúng vòng đời. Lệnh và cờ cụ thể có thể khác theo phiên bản runtime, vì OCI Runtime Spec định nghĩa hành vi chuẩn chứ không bắt buộc một giao diện dòng lệnh duy nhất.

### 8. Hooks và tích hợp với công cụ quản lý container

Runtime Spec hỗ trợ hooks để thành phần quản lý thực hiện hành động tại những mốc nhất định trong vòng đời. Các mốc có thể gồm `createRuntime`, `createContainer`, `startContainer`, `poststart` và `poststop`; một số cấu hình cũ còn có `prestart`. Hook khai báo chương trình cần gọi cùng đối số, môi trường và thông tin liên quan theo schema của phiên bản đặc tả.

Hooks có thể được dùng cho tích hợp hệ thống hoặc thao tác phụ trợ trong những môi trường có kiểm soát. Vì hook chạy chương trình ở phía host/runtime context, đường dẫn executable, quyền truy cập và nội dung cấu hình phải được tin cậy. Một hook lỗi có thể làm thao tác vòng đời thất bại hoặc để lại trạng thái cần xử lý; không nên dùng hook để thay thế một cơ chế mạng, lưu trữ hay quản lý cấu hình đã có giao diện chuyên biệt.

Một engine thường nhận yêu cầu từ CLI, API hoặc orchestrator, sau đó chuẩn bị bundle và gọi runtime. Tùy nền tảng, network plugin có thể tạo veth pair, cấu hình bridge, địa chỉ IP và route sau khi network namespace được tạo. Runtime Spec cung cấp điểm tích hợp và mô tả namespace, nhưng không tự quy định toàn bộ cách cấp IP hoặc chính sách mạng của một cụm container.

### 9. Từ yêu cầu triển khai đến cấu hình tiến trình

Khi thiết kế `config.json`, hãy chuyển yêu cầu của ứng dụng thành các trường cụ thể. Ví dụ, với một API chạy nền:

| Yêu cầu | Quyết định cấu hình |
|---|---|
| Chạy API ở cổng 8080 | `process.args` chứa lệnh và đối số `--port 8080` |
| Không cần terminal tương tác | Đặt `process.terminal` thành `false` |
| Không chạy bằng root | Chọn UID/GID ứng dụng trong `process.user`, chuẩn bị quyền rootfs tương ứng |
| Chỉ đọc mã chương trình | Dùng root filesystem chỉ đọc và mount riêng cho dữ liệu cần ghi |
| Không cần quyền kernel bổ sung | Giới hạn các tập `process.capabilities` ở mức tối thiểu |
| Không cho tiến trình tự nâng quyền | Bật `process.noNewPrivileges` nếu tương thích |
| Tách góc nhìn tiến trình và mạng | Cấu hình `pid` và `network` namespace theo kiến trúc triển khai |
| Giới hạn bộ nhớ và số tiến trình | Đặt `linux.resources.memory` và `linux.resources.pids` |
| Thu thập log qua nền tảng | Ghi log ra stdout/stderr hoặc tích hợp theo quy ước của engine và nền tảng |

Tiến trình chính của container cần xử lý tín hiệu dừng đúng cách. Với Linux, tiến trình đầu tiên trong PID namespace thường có PID 1 và có trách nhiệm xử lý tín hiệu cũng như thu hồi tiến trình con đã kết thúc. Nếu ứng dụng dùng shell wrapper hoặc tạo nhiều tiến trình con, hãy bảo đảm tín hiệu được chuyển tiếp và zombie process được thu hồi; có thể dùng một init process nhỏ khi workload cần chức năng đó. Ứng dụng dịch vụ thường nên chạy foreground để runtime và engine theo dõi đúng trạng thái tiến trình.

### 10. Những lỗi cấu hình thường gặp

| Biểu hiện | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| Runtime không đọc được bundle | Gọi runtime sai thư mục hoặc thiếu `config.json` | Kiểm tra bundle path, quyền đọc và cấu trúc thư mục |
| Không tìm thấy executable | `process.args[0]` sai hoặc file không tồn tại trong rootfs | Kiểm tra đường dẫn trong rootfs, quyền execute và thư viện động |
| Tiến trình không khởi chạy | `cwd` không tồn tại, UID/GID không có quyền hoặc env thiếu | Kiểm tra `cwd`, `user`, `env` và quyền filesystem |
| Ứng dụng không ghi được dữ liệu | Root filesystem hoặc mount đang chỉ đọc | Cấp mount ghi được cho đúng thư mục dữ liệu và kiểm tra owner/group |
| Không thể bind hoặc mở cổng | Network namespace chưa được cấu hình, cổng chưa publish hoặc thiếu capability cần thiết | Kiểm tra network namespace, thiết lập mạng của engine và quyền bind cổng thấp |
| Container bị dừng do thiếu bộ nhớ | Memory limit thấp hoặc ứng dụng tăng bộ nhớ đột biến | Đọc metric, log kernel và điều chỉnh limit sau khi kiểm thử |
| Không dừng sạch | PID 1 không xử lý tín hiệu hoặc wrapper không chuyển tiếp tín hiệu | Kiểm tra entrypoint, signal handling và thời gian graceful shutdown |
| Runtime từ chối cấu hình | Phiên bản `ociVersion` hoặc trường cấu hình không được hỗ trợ | Đối chiếu schema/phiên bản Runtime Spec mà runtime triển khai |

Khi xử lý lỗi, hãy tách lỗi phân tích cấu hình khỏi lỗi khởi chạy tiến trình và lỗi phát sinh sau khi ứng dụng đã chạy. Kiểm tra thông báo runtime, trạng thái container, log của tiến trình và các sự kiện trên host để xác định giai đoạn gặp lỗi.

### 11. Nguyên tắc cấu hình an toàn và dễ vận hành

- Khai báo `ociVersion` phù hợp với phiên bản runtime được triển khai; quản lý `config.json` như một phần của artifact triển khai và review thay đổi có kiểm soát.
- Chạy tiến trình bằng UID/GID không đặc quyền, cấp capability tối thiểu và bật `noNewPrivileges` khi ứng dụng hỗ trợ.
- Chỉ bind mount các đường dẫn cần thiết; dùng read-only cho rootfs và mount dữ liệu riêng theo quyền tối thiểu.
- Cấu hình namespaces để cô lập process, network, mount và các tài nguyên cần thiết; cân nhắc user namespace cho mô hình rootless.
- Đặt cgroups limit theo số liệu thực tế, theo dõi CPU, memory, PID và I/O, đồng thời kiểm thử hành vi khi chạm ngưỡng.
- Không nhúng mật khẩu, token hoặc private key vào image hay cấu hình được lưu trong kho mã nguồn; cấp secret qua cơ chế triển khai được bảo vệ.
- Bảo đảm tiến trình chính chạy foreground, xử lý tín hiệu dừng và thu hồi tiến trình con đúng cách.
- Dùng log, metric, health check và trạng thái runtime để chẩn đoán; không phụ thuộc vào việc truy cập thủ công filesystem của một container đã bị thay thế.

OCI Runtime Spec tạo ra một giao diện chuẩn để chuyển mô tả triển khai thành môi trường thực thi cụ thể. Khi đọc được `config.json`, bundle và vòng đời runtime, người vận hành có thể truy vết từ yêu cầu ứng dụng đến tiến trình, filesystem, namespace, giới hạn tài nguyên và chính sách bảo mật thực sự được áp dụng cho container.
