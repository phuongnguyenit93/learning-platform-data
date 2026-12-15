# Chẩn đoán runner ngoại tuyến, hết tài nguyên hoặc không khớp nhãn trong Bitbucket Cloud

Một step trong **Bitbucket Pipelines** có thể chờ rất lâu dù mã nguồn và YAML không có lỗi. Một lần chạy khác thất bại ngay với thông báo `Currently no online runner available that matches the required labels`. Cũng có trường hợp step bắt đầu được nhưng bị hủy vì hết RAM hoặc dung lượng đĩa. Cả ba tình huống đều liên quan đến **self-hosted runner**, nhưng nguyên nhân và cách khắc phục khác nhau.

Bài thuộc chương **Runner** của mô-đun **COLLABORATION_BITBUCKET**. Trong quy trình làm việc với workspace, Git repository, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook và bảo mật phát hành, runner là nơi thực thi một phần kiểm thử hoặc đóng gói trên hạ tầng của tổ chức. Khả năng chẩn đoán runner giúp nhóm phân biệt **sự cố điều phối**, **sự cố máy chủ** và **lỗi thật của mã** để không sửa nhầm cấu hình hoặc bỏ qua bước kiểm tra chất lượng.

> **Phạm vi:** Nội dung áp dụng cho **Bitbucket Cloud self-hosted runners**. Linux Docker, Linux Docker ARM, Linux Shell, Windows PowerShell và macOS Shell có đặc điểm khác nhau. Các tên, UUID, log và số liệu trong ví dụ đều giả định. Chỉ thực hiện lệnh kiểm tra trên máy được phép quản trị; không dừng/xóa container hoặc thay đổi quyền hệ thống production khi chưa có phê duyệt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trạng thái **Unregistered, Online, Offline, Disabled**, và nhận ra runner **Online nhưng đang bận**.
2. Kiểm tra runner ở **cấp repository** hoặc **cấp workspace** và xác định runner có thuộc phạm vi sử dụng của pipeline không.
3. Đọc `runs-on`, đối chiếu nhãn mặc định theo nền tảng và nhãn tùy chỉnh theo phép **khớp tất cả điều kiện**.
4. Giải thích khác biệt giữa step **chờ một runner phù hợp đang bận** và step **không có runner online nào khớp nhãn**.
5. Chẩn đoán host ngừng chạy, runner process/container dừng, lỗi Docker daemon, DNS, proxy, firewall và TLS.
6. Nhận diện thiếu **CPU, RAM, dung lượng đĩa**, tràn bộ nhớ của service/container và tranh chấp tài nguyên trên shell runner.
7. Tìm đúng **runner.log**, **Build Setup logs** và **step logs** để khoanh vùng lỗi.
8. Xây dựng checklist khắc phục, kiểm chứng sau thay đổi và cơ chế theo dõi phòng ngừa.
9. Bảo vệ token đăng ký runner, biến môi trường, thông tin từ logs và quyền triển khai.

## 2. Ba lớp của một lần chạy trên self-hosted runner

Khi pipeline có `runs-on`, Bitbucket cần tìm một runner trong phạm vi phù hợp có **đủ nhãn** và đang sẵn sàng nhận step; sau đó runner mới tiến hành chạy job trên máy host.

```mermaid
flowchart TD
    A["Pipeline commit/PR cần chạy step"] --> B["Bitbucket Pipelines scheduler"]
    B --> C{"Đúng phạm vi + mọi runs-on labels?"}
    C -->|"Không có runner tương ứng"| D["Không có runner phù hợp"]
    C -->|"Có"| E{"Runner online và còn slot?"}
    E -->|"Offline/Disabled"| F["Không thể giao step"]
    E -->|"Online nhưng bận"| G["Chờ trong step queue"]
    E -->|"Sẵn sàng"| H["Runner nhận step"]
    H --> I{"Host, Docker/OS, CPU/RAM/disk và mạng ổn?"}
    I -->|"Không"| J["Build Setup hoặc step lỗi"]
    I -->|"Có"| K["Chạy test/build"]
    K --> L["Build logs, test results, artifacts"]
    L --> M["Review PR và merge checks"]
```

| Lớp | Câu hỏi chẩn đoán | Nguồn bằng chứng |
| --- | --- | --- |
| **Điều phối / scheduling** | Runner thuộc workspace/repo nào? `runs-on` có khớp tất cả nhãn? Còn slot chạy không? | YAML của đúng commit, trang Runners, hàng đợi workspace. |
| **Runner/host** | Process hoặc container runner có chạy và kết nối Bitbucket không? Docker/Java/OS có sẵn sàng? | Runner status, runner.log, Docker/host logs, mạng, proxy. |
| **Thực thi step** | Test, build hay service container thực sự lỗi vì logic, thiếu RAM, ổ đĩa hoặc dependency? | Build Setup, step logs, service logs, metrics, test reports. |

**Đừng coi mọi lỗi là “runner offline”.** Một runner có thể Online và được chọn chính xác nhưng job chết sau 2 phút do `npm test`; ngược lại, YAML có thể sai nhãn khiến job chưa bao giờ được trao cho runner.

## 3. Kiểm tra trạng thái runner trên giao diện Bitbucket

Theo Atlassian, danh sách runner và trạng thái được xem tại:

- **Workspace runner:** chọn workspace → **Workspace settings → Pipelines → Workspace runners**.
- **Repository runner:** mở repository → **Repository settings → Pipelines → Runners**.

Người kiểm tra thường cần **quyền quản trị workspace/repository tương ứng** để xem và thay đổi runner. Nếu bạn chỉ được quyền developer, hãy ghi nhận lỗi pipeline, commit và nhãn rồi nhờ quản trị viên xem trạng thái; không yêu cầu chia sẻ token đăng ký runner.

| Status | Ý nghĩa | Hướng kiểm tra trước |
| --- | --- | --- |
| **Unregistered** | Đã tạo runner trên Bitbucket nhưng tiến trình chưa đăng ký/chạy thành công. | Kiểm tra lệnh bootstrap, máy host, token đăng ký và nhật ký khởi động. |
| **Online** | Runner đang kết nối và đủ điều kiện được scheduler xem xét. | Kiểm tra nhãn, phạm vi và runner có đang bận/thiếu tài nguyên không. |
| **Offline** | Runner hiện không khả dụng; process có thể đã dừng hoặc mất kết nối. | Kiểm tra host, tiến trình/container, mạng và runner.log. |
| **Disabled** | Runner đã bị tạm vô hiệu hóa, Bitbucket không giao step mới. | Xác nhận người quản trị có chủ đích disable hay không; chỉ enable lại theo quy trình. |

**Online không bảo đảm đang rảnh.** Một runner vẫn có thể được nhìn thấy là Online nhưng đang chạy một build khác; step mới cần chờ đến khi có runner tương thích nhận được việc. Ngược lại, tình trạng **Disabled** không thể được chữa bằng cách tăng `max-time` của step.

### Thu thập dữ kiện tối thiểu

```text
Workspace / repository:
Pipeline URL và build number:
Commit SHA, branch / PR / tag:
Thời gian lỗi và múi giờ:
Runner name, runner UUID, runner scope:
Runner status trong UI:
Runner platform (linux, linux.shell, linux.arm64, windows, macos):
Labels được gán:
runs-on của step:
Step status (queued / failed / running):
Runner/Build Setup logs liên quan (đã che secret):
```

**UUID runner** khác UUID repository/pipeline. Không dựa vào một tên runner trùng nhau để kết luận đang điều tra đúng máy host.

## 4. Đọc `runs-on` và nguyên tắc khớp nhãn

Trong `bitbucket-pipelines.yml`, `runs-on` có thể khai báo **danh sách nhãn** mà runner bắt buộc phải có. Scheduler chọn một runner Online trong phạm vi hỗ trợ có **tất cả** nhãn đã yêu cầu, chứ không phải khớp một trong số đó.

### Nhãn nền tảng mặc định

| Kiểu runner | Nhãn cần xuất hiện trong lựa chọn | Đặc điểm |
| --- | --- | --- |
| Linux Docker x86_64 | `self.hosted`, `linux` | Step dùng container Docker trên host Linux. |
| Linux Docker ARM64 | `self.hosted`, `linux.arm64` | Cần image và công cụ tương thích kiến trúc ARM. |
| Linux Shell | `self.hosted`, `linux.shell` | Script chạy qua shell trên host, không phải Linux Docker step. |
| Windows PowerShell | `self.hosted`, `windows` | Script chạy trên host Windows bằng PowerShell. |
| macOS Shell | `self.hosted`, `macos` | Script chạy trên máy macOS. |

Atlassian có thể tự suy `linux` cho một số step self-hosted thiếu nhãn nền tảng, nhưng **đừng dựa vào suy đoán**: khai báo rõ `self.hosted` và nhãn OS/runner type. Nếu quên `linux.shell` cho Linux Shell, scheduler có thể tìm Linux Docker và báo không có runner khớp. Nhãn hệ điều hành không được dùng thay nhau chỉ vì cả hai đều là Linux.

### Ví dụ Linux Docker

```yaml
pipelines:
  custom:
    check-linux-docker:
      - step:
          name: Linux Docker diagnostic
          runs-on:
            - self.hosted
            - linux
            - ci.backend
          script:
            - uname -a
            - echo "Check that the runner matches all requested labels"
```

Runner chỉ được chọn khi nằm trong phạm vi hợp lệ và có đủ `self.hosted`, `linux`, `ci.backend`. `ci.backend` là **nhãn tùy chỉnh ví dụ** phải được thêm trên runner trong phần quản trị; YAML không tự tạo nhãn cho máy.

### Ví dụ Linux Shell

```yaml
pipelines:
  custom:
    check-linux-shell:
      - step:
          name: Linux Shell diagnostic
          runs-on:
            - self.hosted
            - linux.shell
            - ci.backend
          script:
            - uname -a
            - echo "Runs on a Linux shell host"
```

Chỉ định `linux.shell` thay cho `linux`. Đối với Windows, dùng `windows` và lệnh PowerShell; với macOS, dùng `macos`. Đừng sao chép một script Bash nhiều lệnh sang Windows runner mà không xem lại syntax và công cụ được cài trên host.

### Quy ước nhãn tùy chỉnh

Theo giao diện đăng ký Atlassian, nhãn tùy chỉnh sử dụng **chữ thường, chữ số và dấu chấm**; có tối đa **10 custom labels** trên một runner. Chọn tên gợi khả năng thực sự, ví dụ `ci.backend`, `tool.android`, `zone.lab`. Tránh nhãn sai kiểu `CI-Backend` nếu giao diện không chấp nhận chữ hoa/dấu gạch nối.

**Nhãn là tiêu chí điều phối, không phải hàng rào bảo mật hoàn chỉnh.** Không gắn nhãn `env.prod` rồi mặc định mọi code được giao lên runner đó đều có quyền production; còn phải dùng deployment permissions, kiểm soát secret và chính sách cho nguồn PR.

## 5. Chẩn đoán lỗi `Currently no online runner available that matches the required labels`

Lỗi này có hai nhóm nguyên nhân chủ đạo:

1. **Không có runner Online trong phạm vi sử dụng:** chưa khởi động, offline, disabled, đăng ký chưa xong hoặc runner đặt ở repository/workspace khác.
2. **Có runner Online nhưng thiếu nhãn bắt buộc:** sai `linux`/`linux.shell`, sai custom label, viết nhầm, đăng ký runner ở scope không phù hợp.

### Bảng đối chiếu nhanh

| Runner | Status | Labels | Step yêu cầu | Có thể nhận step? |
| --- | --- | --- | --- | --- |
| `runner-a` | Online, rảnh | `self.hosted`, `linux`, `ci.backend` | `self.hosted`, `linux`, `ci.backend` | **Có**. |
| `runner-b` | Offline | `self.hosted`, `linux`, `ci.backend` | Cùng ba nhãn | **Không**, vì Offline. |
| `runner-c` | Online | `self.hosted`, `linux.shell`, `ci.backend` | `self.hosted`, `linux`, `ci.backend` | **Không**, khác platform label. |
| `runner-d` | Online | `self.hosted`, `linux` | `self.hosted`, `linux`, `ci.backend` | **Không**, thiếu custom label. |
| `runner-e` | Online, đang bận | `self.hosted`, `linux`, `ci.backend` | Cùng ba nhãn | **Khớp nhưng phải chờ** slot. |

### Quy trình sửa an toàn

1. Mở pipeline của **đúng commit SHA**, tìm `runs-on` chính xác của step thất bại.
2. Xem trang **Workspace runners** hoặc **Repository runners**, ghi trạng thái, type, scope và labels từng runner.
3. Đối chiếu **từng nhãn**. Nếu chỉ định `linux` cho máy Linux Shell, sửa YAML thành `linux.shell` sau khi xác nhận chính xác type.
4. Nếu custom label thiếu, yêu cầu quản trị viên thêm nhãn phù hợp hoặc sửa `runs-on` theo khả năng thực tế; không gán nhãn đánh lừa scheduler.
5. Nếu runner ở workspace khác hoặc repo không được phép dùng runner đó, phải thiết kế lại phạm vi hoặc tạo runner mới theo quyền được cấp.
6. Nếu runner Offline, tiếp tục kiểm tra host ở phần 7; đừng sửa nhãn để né Offline.
7. Push thay đổi YAML bằng branch/PR và kiểm tra **một lần chạy mới**. Không khẳng định đã sửa chỉ vì nhìn YAML hợp lý.

**Không có fallback tự động sang Bitbucket cloud-hosted** nếu một step đã được gắn `runs-on` tới runner self-hosted nhưng không có máy phù hợp. Muốn chọn môi trường chạy khác, nhóm phải thiết kế step/pipeline riêng với quyền, công cụ và dữ liệu phù hợp.

## 6. Phân biệt runner bận, step chờ queue và runner không khớp

Một step có đủ nhãn nhưng tất cả runner tương thích đều **đang bận** có thể tiếp tục chờ. Tuy nhiên, khi **không có runner Online phù hợp**, Bitbucket có thể báo lỗi không tìm thấy runner thay vì chờ mãi. Không nên chẩn đoán chỉ bằng chữ `Pending`; hãy xem status/labels của runner và queue.

Theo Atlassian, các workspace có **step queue toàn cục** cho self-hosted runner, với các chỉ số về số step, thời gian chờ và concurrency. Tài liệu ghi **giới hạn tới 1.000 step trong queue** theo cơ chế được hỗ trợ; số step chạy cùng lúc còn bị chi phối bởi hạn mức concurrency của workspace và số runner thực tế.

### Cách kiểm tra hàng đợi

1. Mở **Workspace settings → Pipelines → Workspace runners**.
2. Nếu giao diện có **Queue analytics** và **Steps in queue**, xem số step chờ, số đang build, thời gian chờ trung bình/tối đa và repository liên quan.
3. So sánh với số runner **Online**, nhãn phù hợp và công việc đang chạy.
4. Nếu mọi runner phù hợp đều bận, ghi nhận **queueing do thiếu năng lực xử lý**.
5. Nếu runner rảnh nhưng step vẫn không được nhận, kiểm tra lại labels, scope, trạng thái và lỗi điều phối.

### Concurrency không phải nút sửa cho mọi trường hợp

Thay đổi giới hạn concurrency có thể đòi workspace trên gói **Standard/Premium**, liên kết Atlassian organization và chế độ **Premium Runners** theo tài liệu hiện hành. Ngay cả khi tăng limit, việc có thêm slot logic **không tạo thêm CPU/RAM trên máy host**. Nếu chỉ có một host cấu hình yếu, cho quá nhiều step chạy song song có thể gây OOM và lỗi đĩa.

**Không giải quyết queue bằng cách hủy tùy tiện các build của nhóm khác.** Hãy thảo luận ưu tiên, sắp xếp build quan trọng, giới hạn số step đồng thời hoặc bổ sung runner đúng năng lực theo chính sách.

## 7. Runner Offline: kiểm tra host và tiến trình trước khi sửa YAML

Runner Offline có thể bắt nguồn từ máy tắt, process/container dừng, Docker daemon lỗi, không ra Internet, proxy sai hoặc thành phần runner không tương thích. Kiểm tra theo hướng **ít xâm lấn trước**.

### 7.1. Kiểm tra host

- Máy host/VM có đang chạy và được monitoring báo khỏe không?
- Có vừa khởi động lại, nâng cấp hệ điều hành, đổi firewall, proxy hay chứng chỉ không?
- Dung lượng đĩa, RAM và CPU có cạn làm tiến trình runner bị kill không?
- Nếu chạy dưới service manager, service có đang hoạt động và có crash loop không?
- Có sự kiện mạng/đứt DNS/TLS tại thời điểm runner chuyển Offline không?

### 7.2. Linux Docker runner: lệnh **chỉ đọc**

Chạy trên **đúng máy host runner**, với quyền quản trị phù hợp:

```bash
# Xem Docker có sẵn và daemon có trả lời không.
docker version
docker info

# Xem các container có tên phù hợp; KHÔNG xóa/restart ở bước này.
docker container ls --all --filter "name=runner"

# Thay <runner-container> bằng container đã xác minh thực sự.
docker container inspect <runner-container>
docker container logs --tail 100 <runner-container>

# Đọc sức khỏe máy host và mức sử dụng Docker.
uptime
free -h
df -h
docker system df
```

Những lệnh trên có thể tạo lượng log lớn, nên hạn chế khi chia sẻ và **che token/URL có credential**. `docker container inspect` có thể chứa biến môi trường nhạy cảm: **không dán nguyên output vào PR/ticket**. Kiểm tra trạng thái, thời gian restart và lỗi một cách có chọn lọc.

**Tình huống hay gặp:**

- `docker version` không truy cập được daemon → xử lý Docker service/permissions trước.
- Runner container ở trạng thái `Exited` hoặc `Restarting` → xem log, exit code và nguyên nhân.
- Runner container đang chạy nhưng Bitbucket báo Offline → xem runner.log, kết nối outbound, DNS/TLS/proxy và thông tin đăng ký.
- Host hết đĩa → Docker có thể không tạo container, ghi log hoặc tải image; cần xử lý dung lượng có kiểm soát.

**Không tự dùng** `docker system prune -a --volumes`, `docker rm -f` hay xóa `/var/lib/docker` để “dọn nhanh” trên máy chung. Các lệnh đó có thể xóa image/volume của ứng dụng khác. Cần xác minh tài nguyên thuộc pipeline nào và có phương án khôi phục.

### 7.3. Shell runner trên Linux/macOS và Windows

**Linux/macOS Shell:**

```bash
# Chỉ đọc: tiến trình, RAM, dung lượng và số liệu tải máy.
ps aux | grep -i '[r]unner'
uptime
df -h

# Linux thường có:
free -h
```

`free -h` không có sẵn trên mọi hệ điều hành (ví dụ macOS); dùng công cụ giám sát của nền tảng đó thay thế. Nếu runner được quản lý bằng `systemd`, kiểm tra `systemctl status <actual-service-name>` và `journalctl -u <actual-service-name>` sau khi biết đúng tên service; đừng giả định luôn tồn tại service tên `bitbucket-runner`.

**Windows PowerShell:**

```powershell
# Chạy bởi người được cấp quyền trên chính Windows runner host.
Get-Process | Where-Object { $_.ProcessName -match 'java|runner' }
Get-PSDrive -PSProvider FileSystem
Get-CimInstance Win32_OperatingSystem |
  Select-Object TotalVisibleMemorySize, FreePhysicalMemory
```

Các lệnh chỉ giúp quan sát, không chứng minh tiến trình nào là runner nếu máy có nhiều Java process. Đối chiếu PID, thư mục cài đặt, thời điểm log và cách runner được khởi động. Với Windows/macOS/Linux Shell, script chạy trên **host** thay vì container cô lập mặc định; cài package hoặc chỉnh hệ thống có thể ảnh hưởng các step sau.

## 8. Tìm đúng logs: `runner.log` khác `Build logs`

Đây là bước quan trọng nhất khi không tìm thấy nguyên nhân từ trang status:

| Nguồn | Phản ánh điều gì? | Dùng khi nào? |
| --- | --- | --- |
| **Runner system log** (`runner.log`) | Khởi động agent, kết nối, đăng ký, nhận step, lỗi runner/host. | Offline, không nhận việc, mất kết nối, lỗi khởi động. |
| **Build Setup** của pipeline step | Chuẩn bị image/container, clone repo, cấu hình service và runner metadata. | Step được giao nhưng không vào lệnh `script`. |
| **Step Build log** | stdout/stderr từ `script`, mã lỗi lệnh test/build. | Test fail, dependency lỗi, lệnh thiếu, timeout. |
| **Service logs** | PostgreSQL, Docker service hoặc container phụ nếu được hỗ trợ. | Database không lên, service OOM, port bị chiếm. |
| **Host/OS/Docker logs** | Kernel OOM, lỗi disk, daemon restart, sự kiện mạng. | Runner chết bất thường, exit 137, Docker không tạo container. |

### Xác định runner UUID

Trong **Pipelines → chọn lần chạy → step**, phần metadata/log của runner có thể cho biết **Runner name**, **Runner UUID**, **Runner labels** và **Runner version**. Đối chiếu UUID với máy host trước khi mở tệp. Không nhầm runner UUID với pipeline UUID hoặc repository UUID.

### Vị trí `runner.log` theo Atlassian

| Runner type | Nơi thường tìm |
| --- | --- |
| **Linux Docker** | `<runner_working_directory>/<runnerUuid>/runner.log` (working dir mặc định thường là `/tmp`). |
| **Linux/macOS Shell** | `<runner_installation>/temp/<runnerUuid>/runner.log`, tùy working dir khi khởi chạy. |
| **Windows PowerShell** | `<runner_installation>\temp\<runnerUuid>\runner.log`, tùy nơi cài đặt/khởi chạy. |

Đường dẫn có thể được cấu hình khác; đừng tự kết luận “log không tồn tại” nếu chưa xác định working directory thực của runner. Nếu cần logging nâng cao, Atlassian có tài liệu về `LOGBACK_CONFIGURATION_FILE` và `BITBUCKET_PIPELINES_RUNNER_BUILD_LOG_ENABLED`, nhưng ghi rõ các cấu hình này **không thuộc phạm vi hỗ trợ thông thường** và chỉ nên triển khai khi đội vận hành hiểu rõ tác động/bảo mật.

### Đọc log theo thời điểm thay vì gửi toàn bộ

```bash
# Linux/macOS ví dụ: thay bằng đường dẫn runner.log đã xác minh.
tail -n 100 /path/to/runner.log
```

```powershell
# Windows: thay bằng đường dẫn thực và xóa thông tin nhạy cảm trước khi chia sẻ.
Get-Content -LiteralPath 'C:\path\to\runner.log' -Tail 100
```

Lưu **timestamp có múi giờ**, runner UUID, step/build ID và đoạn log liên quan; không công khai token đăng ký, biến môi trường, URL chứa credential hay toàn bộ log của hệ thống khác.

## 9. Kết nối mạng, proxy và lỗi xác thực

Runner cần giao tiếp với Bitbucket Cloud và những dịch vụ mà build sử dụng (Git, registry, API, artifact storage). Một host có Internet **không bảo đảm** container runner hoặc Docker daemon có cùng proxy/DNS/TLS.

### Chẩn đoán theo lớp

| Lớp | Dấu hiệu | Cách xác minh |
| --- | --- | --- |
| **DNS** | Không phân giải được hostname Atlassian/registry. | Xem DNS trên host, container, cấu hình mạng của tổ chức. |
| **Outbound HTTPS** | Timeout/kết nối bị từ chối. | Kiểm tra firewall/proxy và khả năng ra cổng 443 theo chính sách. |
| **Proxy** | Host truy cập được nhưng runner không, hoặc pull image thất bại. | Đối chiếu proxy của host, runner Docker và Docker daemon. |
| **TLS / chứng chỉ** | `certificate verify failed`, handshake lỗi. | Kiểm tra certificate chain/CA nội bộ, thời gian hệ thống, proxy TLS inspection. |
| **Runner credentials** | Runner bị từ chối đăng ký hoặc token không hợp lệ. | Đối chiếu thông báo trong runner.log; quản trị viên kiểm tra lại quy trình đăng ký. |
| **Container registry** | Không pull được image từ registry công ty/Atlassian. | Kiểm tra DNS/proxy, credential/permission và kiến trúc image. |

Lệnh kiểm tra cơ bản từ host Linux (không bao gồm token):

```bash
# Mã HTTP 401/403 ở endpoint không công khai có thể vẫn chứng minh đã qua DNS/TLS;
# điều quan trọng là phân biệt lỗi mạng với lỗi quyền.
curl --head --silent --show-error --max-time 10 https://api.bitbucket.org/

# Nếu có proxy chính thức, kiểm tra cấu hình qua quản trị hệ thống.
date -u
```

Không in giá trị `HTTPS_PROXY` nếu proxy URL chứa mật khẩu. Theo tài liệu Atlassian, trên **Linux Docker runner** có thể cần cấu hình `HTTP_PROXY`/`HTTPS_PROXY` khi khởi chạy runner; với **shell runner**, proxy thường phải cấu hình ở host. Proxy của runner không nhất thiết được tự động đưa vào build/service containers.

**Không sửa lỗi TLS bằng cách tắt xác minh chứng chỉ**, đặt proxy không rõ nguồn hoặc mở firewall cho toàn bộ Internet. Thay vào đó, phối hợp nhóm mạng/bảo mật để cho phép đúng kết nối và CA đáng tin cậy.

## 10. Runner Online nhưng step lỗi vì hết tài nguyên

Một máy được đánh dấu Online vẫn có thể không đủ RAM, CPU hoặc dung lượng đĩa cho workload. Kiểm tra **đúng thành phần tiêu thụ tài nguyên**:

| Thành phần | Dấu hiệu thiếu tài nguyên | Cần kiểm tra |
| --- | --- | --- |
| **Runner agent** | Container/process bị kill hoặc khởi động lại. | Runner logs, OS OOM, container state, host memory. |
| **Build container** | Process Node/Java/Python exit 137 hoặc báo OOM. | Cgroup/container limits, heap, step size và host capacity. |
| **Service container** | Database/Docker service ngừng, lỗi `exceeded memory limit`. | Service memory, log riêng, tổng RAM cấp cho step. |
| **Host CPU** | Build kéo dài, hệ thống tải cao, queue/backlog tăng. | CPU utilization/load, concurrent jobs, I/O và contention. |
| **Host disk** | `No space left on device`, pull image/lưu log/cache lỗi. | `df -h`, `docker system df`, inode và nơi chứa workspace. |
| **Host I/O** | Clone/build chậm bất thường dù CPU rảnh. | Ổ đĩa và mạng storage, I/O wait, tình trạng registry/cache. |

### Kiểm tra tài nguyên Linux/Docker không phá hủy

```bash
# Chỉ đọc số liệu tổng quát; tránh in cấu hình chứa secret.
free -h
df -h
df -i
uptime
docker stats --no-stream
docker system df
```

Ví dụ `exit code 137` thường gợi ý tiến trình bị **SIGKILL**, có thể do OOM nhưng **không đủ để khẳng định**. Cần đối chiếu `OOMKilled` của container, log kernel/host, bộ nhớ còn lại và dữ liệu runner. Nếu container mất vì quản trị viên dừng chủ động, việc chỉ tăng RAM sẽ không sửa vấn đề.

### Phân bổ RAM giữa build và services

Trong **Linux Docker runner**, step có build container và có thể dùng service containers. Bộ nhớ của build và service chịu giới hạn cấu hình và tài nguyên host; tăng `size`/memory nếu loại runner hỗ trợ phải được đánh giá cùng service memory. Nếu log nêu rõ:

```text
Container 'docker' exceeded memory limit
```

thì cần kiểm tra RAM **Docker service**, không chỉ nhìn heap của chương trình build. Với **shell runner**, `size` trong YAML không cấp thêm RAM/CPU vật lý cho host; nếu máy có 8 GB RAM thì viết `size: 4x` không biến nó thành máy 16 GB.

### Điều kiện tối thiểu và bẫy dung lượng

Tài liệu Atlassian về Linux Docker runner nêu host Linux 64-bit có **ít nhất 8 GB RAM** và runner container cần được cấp **ít nhất 512 MB**; build nặng, nhiều service hoặc nhiều runner đồng thời có thể cần nhiều hơn. Đừng coi 8 GB là cam kết đủ cho mọi build.

Ổ đĩa có thể bị lấp bởi **Docker images/layers, cache, log, workspace còn sót, artifacts tạm**. Trước khi dọn, xác định mục nào thuộc runner và mục nào thuộc ứng dụng khác; dùng chính sách retention, log rotation và kế hoạch bảo trì. **Không xóa Docker volumes hoặc cache toàn host** chỉ để giảm một lỗi tạm thời.

## 11. Đặc điểm khác nhau giữa Docker runner và shell runner

| Khía cạnh | Linux Docker / ARM Docker | Linux/Windows/macOS Shell |
| --- | --- | --- |
| Nơi chạy script | Thường trong container cho step. | Trực tiếp trên host qua Bash/PowerShell. |
| `runs-on` | `self.hosted + linux` hoặc `linux.arm64`. | `self.hosted + linux.shell/windows/macos`. |
| Image runtime | Docker image và kiến trúc image quan trọng. | Công cụ phải được cài trên host; `image` không tạo container như Linux Docker. |
| Tài nguyên | Giới hạn container, dịch vụ và khả năng host. | CPU/RAM/disk host, process và công việc dùng chung. |
| Dọn môi trường | Có phân tách container nhưng host vẫn tích lũy image/cache/log. | Thay đổi hệ thống/đường dẫn ngoài build directory có thể còn giữa các lần chạy. |
| Sự cố thường thấy | Docker daemon, image pull, cgroup OOM, service memory. | Thiếu Java/Git/PowerShell/Bash, biến PATH, quyền host, process xung đột. |

Trên **Linux Shell/Windows/macOS Shell**, các tính năng Pipelines dựa trên Docker containers như **service containers** hoặc **pipes** có giới hạn/không được hỗ trợ theo tài liệu của từng runner. Đừng sửa bằng cách gắn thêm nhãn `linux` lên Windows hoặc Linux Shell: một nhãn giả không thay đổi nền tảng thực.

**ARM Docker:** kiểm tra architecture của image và công cụ. Một image chỉ có kiến trúc `amd64` có thể không chạy đúng trên `linux.arm64`; cần image multi-arch hoặc tag hỗ trợ ARM. Chẩn đoán bằng Build Setup logs và tài liệu image trước khi thay runner.

## 12. Ví dụ pipeline chẩn đoán an toàn

Ví dụ bên dưới dành cho một repository sandbox đã có self-hosted runner và custom label `ci.backend`. Đây là **custom pipeline chạy thủ công**, không tự deploy:

```yaml
image: atlassian/default-image:4

pipelines:
  custom:
    diagnose-linux-docker-runner:
      - step:
          name: Inspect Linux Docker runner context
          runs-on:
            - self.hosted
            - linux
            - ci.backend
          script:
            - echo "Runner selection and basic environment checks"
            - uname -a
            - df -h
            - echo "Commit: $BITBUCKET_COMMIT"

    diagnose-linux-shell-runner:
      - step:
          name: Inspect Linux Shell runner context
          runs-on:
            - self.hosted
            - linux.shell
            - ci.backend
          script:
            - uname -a
            - df -h
            - echo "Shell runner diagnostic step"
```

### Sử dụng mẫu đúng cách

1. **Không chạy cả hai** nếu tổ chức chỉ có một loại runner; chọn custom pipeline ứng với nền tảng đã được đăng ký.
2. Xác minh nhãn `ci.backend` tồn tại; nếu không, đổi theo nhãn thực tế bằng PR trong sandbox.
3. Dùng các lệnh chỉ đọc, không in `env`, token, cấu hình mạng nhạy cảm hoặc nội dung hệ thống không được chia sẻ.
4. Nếu step không được scheduler giao vì **không có Online runner khớp nhãn**, `script` sẽ **không chạy**; đừng chờ `df -h` trong Build log để xác nhận nguyên nhân đó.
5. Nếu step chạy rồi fail, mở Build Setup/step logs và điều tra tài nguyên trên host.

Một custom diagnostic pipeline giúp thu bằng chứng **khi runner đã được chọn và có thể chạy**. Nó **không thay thế** việc kiểm tra runner Offline qua host log hoặc trang quản trị.

## 13. Quy trình phân loại sự cố theo triệu chứng

| Triệu chứng quan sát | Nhánh chẩn đoán đầu tiên | Bước tiếp theo |
| --- | --- | --- |
| `Currently no online runner available...` | Sai nhãn, sai scope, Offline/Disabled. | Đối chiếu `runs-on` với status, runner type và labels. |
| Runner hiển thị `Unregistered`. | Chưa bootstrap/đăng ký thành công. | Xem lệnh khởi động do UI cung cấp và runner.log, bảo vệ token. |
| Runner hiển thị `Offline`. | Host/process/network. | Kiểm tra máy, Docker/service, logs và HTTPS/proxy. |
| Runner `Disabled`. | Trạng thái do quản trị viên đặt. | Xác minh lý do, chỉ enable lại khi được duyệt. |
| Runner `Online`, step chờ queue. | Runner phù hợp bận hoặc workspace concurrency limit. | Xem Queue analytics, step đang chạy và capacity. |
| Step có runner rồi, lỗi ở Build Setup. | Clone, image, Docker/registry, disk/network. | Đọc Build Setup logs và host resources. |
| Step vào `script` rồi test fail. | Có thể là lỗi test/code/dependency, không phải điều phối. | Xem stdout/stderr, test reports và commit SHA. |
| `exit 137` / container bị kill. | OOM hoặc SIGKILL khác. | Kiểm tra OOMKilled, RAM build/service và log host. |
| `No space left on device`. | Host/container storage cạn. | `df -h`, inode, Docker usage; dọn có kiểm soát. |
| Chỉ lỗi trên ARM runner. | Image không tương thích architecture. | Xem manifest image, nền tảng runner, Build Setup logs. |
| Windows step báo lệnh Bash không tồn tại. | YAML/script không phù hợp shell. | Sửa cú pháp PowerShell hoặc chọn runner platform đúng. |
| Runner có lúc Online, lúc Offline. | Reboot, crash, CPU/RAM pressure, proxy hoặc mạng chập chờn. | So sánh runner.log timestamps với host metrics/network events. |

### Trình tự “15 phút đầu” theo mức độ ưu tiên

1. **Xác định sự kiện:** repository, commit SHA, step, runner UUID và thời điểm.
2. **Đọc lỗi:** runner chưa được chọn hay step đã chạy và thất bại?
3. **Kiểm tra status** ở đúng scope workspace/repository.
4. **So nhãn từng cái một** với `runs-on`, gồm nhãn nền tảng.
5. **Xem queue:** có runner phù hợp đang bận và slot trống không?
6. **Nếu Offline:** kiểm tra host process/container và runner.log.
7. **Nếu đã chạy:** xem Build Setup/step/service logs, CPU/RAM/disk.
8. **Xử lý đúng nguyên nhân nhỏ nhất**, ghi thay đổi và kết quả kiểm chứng bằng một run mới.

Đây là trình tự ưu tiên, **không phải cam kết xử lý xong sự cố trong 15 phút**. Một lỗi mạng/phân quyền của tổ chức có thể cần phối hợp nhiều nhóm.

## 14. Tình huống thực tế: runner Online mà PR vẫn không có build

**Bối cảnh giả định:** Nhóm `acme-dev/orders-api` có 3 runners:

```text
R-A:  Online, Linux Docker x86_64
      labels = [self.hosted, linux, ci.backend]

R-B:  Online, Linux Shell
      labels = [self.hosted, linux.shell, ci.backend]

R-C:  Offline, Linux Docker x86_64
      labels = [self.hosted, linux, ci.security]
```

PR `#184` có step:

```yaml
- step:
    name: Security scan
    runs-on:
      - self.hosted
      - linux
      - ci.security
    script:
      - echo "Run scanner here"
```

Kết quả: Bitbucket báo **không có runner Online khớp nhãn**.

### Phân tích

- `R-A` đang Online và đúng Linux Docker, nhưng **không có nhãn `ci.security`**.
- `R-B` đang Online và có `ci.backend`, nhưng là **Linux Shell**, không có nhãn `linux` và cũng không có `ci.security`.
- `R-C` có đủ nhãn yêu cầu nhưng **Offline**.

Do vậy nguyên nhân ban đầu là **không có runner khả dụng thỏa đồng thời cả trạng thái lẫn nhãn**, không phải `Security scan` đã chạy rồi lỗi. Chạy `npm test` lại trên laptop không sửa điều kiện scheduling.

### Hướng xử lý phù hợp

1. Quản trị viên tìm lý do `R-C` Offline: host, Docker agent, logs, mạng và tài nguyên.
2. Nếu `R-C` có thể phục hồi an toàn, đưa runner trở lại Online và xác minh bằng step mới.
3. Nếu tổ chức muốn chuyển scanner sang `R-A`, phải xác minh **R-A thực sự có công cụ, quyền và ranh giới bảo mật cần thiết** trước khi cấp nhãn `ci.security` hoặc điều chỉnh thiết kế pipeline.
4. Không sửa `runs-on` thành một nhãn bất kỳ chỉ để build xanh, đặc biệt khi scanner cần môi trường hoặc dữ liệu được bảo vệ.
5. Khi build chạy, còn phải xem **kết quả scan**, commit SHA và các merge checks liên quan trước khi merge PR.

## 15. Khôi phục và phòng ngừa sự cố tái diễn

### Khi runner Offline

- Khôi phục host/service theo runbook đã được duyệt; **kiểm tra nguyên nhân** trước khi restart.
- Nếu cần nâng version runner, làm theo tài liệu **Updating a runner version**, ghi lại phiên bản cũ/mới và kế hoạch rollback. Không vô tình tạo hai agent dùng cùng định danh/tài nguyên.
- Với proxy/firewall, phối hợp quản trị mạng để mở đúng outbound endpoints và CA, không tắt kiểm tra TLS.
- Khi runner trở lại Online, thực hiện một **pipeline thử nghiệm không có quyền production** để xác minh nó nhận step, chạy script và báo kết quả.

### Khi runner quá tải

- Theo dõi **queue age**, running steps, host RAM/CPU/disk, OOM kills và step duration.
- Giới hạn concurrency thực tế phù hợp số host và tài nguyên; tránh đặt quá nhiều runner/process trên cùng máy.
- Cân nhắc thêm runner hoặc autoscaler khi tải có tính chu kỳ và gói hỗ trợ.
- Tách bước nhẹ và nặng theo nhãn/hạ tầng, tránh làm nghẽn mọi PR chỉ vì một scan rất dài.
- Chọn image và cache phù hợp, giảm clone/download không cần thiết nhưng không làm yếu kiểm thử.
- Xây dựng retention cho logs, images, cache và artifact; dọn dẹp có kiểm soát và đo lại dung lượng.

### Khi nhãn trở nên khó quản lý

- Duy trì danh mục nhãn theo khả năng thực tế, ví dụ `ci.backend`, `ci.security`, `tool.android`.
- Ghi rõ nhãn nào yêu cầu Docker, OS, toolchain, mạng nội bộ hoặc phần cứng.
- Khi tạo/sửa `runs-on`, reviewer kiểm tra tất cả nhãn, scope runner và rủi ro truy cập.
- Rà soát runner bị quên/Disabled lâu ngày, token cũ và các runner không còn người phụ trách.

### Bảo mật là điều kiện trong khôi phục

Lệnh đăng ký runner có thể chứa token; không paste vào ticket, wiki hoặc PR công khai. Nếu token bị lộ, thực hiện thu hồi/đăng ký lại theo hướng dẫn quản trị. Shell runner có thể giữ dấu vết trên host, vì vậy cần kiểm soát người dùng chạy script, filesystem, secret và PR từ fork/nguồn không tin cậy. **Runner có thể chạy lại** không đồng nghĩa hệ thống đã an toàn để thực thi code chưa được review trên máy có quyền nội bộ.

## 16. Checklist chẩn đoán

- [ ] Tôi đã xác định **đúng workspace, repository, build, step và commit SHA**.
- [ ] Tôi biết step **chưa được giao** hay **đã chạy và lỗi**.
- [ ] Tôi mở đúng **Workspace runners** hoặc **Repository runners** và biết scope runner.
- [ ] Tôi ghi lại trạng thái **Unregistered / Online / Offline / Disabled**.
- [ ] Tôi không nhầm runner Online đang bận với runner Offline.
- [ ] Tôi kiểm tra `runs-on` có `self.hosted` và nhãn nền tảng đúng `linux`, `linux.shell`, `linux.arm64`, `windows` hoặc `macos`.
- [ ] Tôi xác nhận **tất cả** custom labels đều thực sự tồn tại trên runner được chọn.
- [ ] Tôi kiểm tra queue/concurrency nếu runner phù hợp đang bận.
- [ ] Nếu Offline, tôi kiểm tra process/container, runner.log và kết nối outbound/proxy/TLS.
- [ ] Nếu step đã chạy, tôi mở Build Setup, step logs và service logs liên quan.
- [ ] Tôi đối chiếu CPU, RAM, disk, Docker daemon và giới hạn service/container.
- [ ] Tôi không khẳng định exit 137 chắc chắn là OOM nếu thiếu bằng chứng.
- [ ] Tôi không dùng lệnh xóa dữ liệu Docker/host khi chưa biết tác động.
- [ ] Tôi không sửa label sai hoặc bỏ scan/deploy guard chỉ để pipeline chuyển xanh.
- [ ] Tôi đã che token, secrets và thông tin nhạy cảm trước khi chia sẻ log.
- [ ] Sau sửa, tôi kiểm chứng bằng **một lần chạy mới trên đúng branch/commit**.
- [ ] Tôi đánh giá lại build status, PR review và merge checks trước khi merge.

## 17. Bài thực hành

**Bối cảnh:** Nhóm có repository sandbox `acme-dev/orders-api-sandbox` với các runner được mô phỏng theo phần 14. Nếu không có quyền quản trị, hãy thực hành bằng việc đọc bảng trạng thái/YAML và viết báo cáo trên giấy; **không cần đăng ký runner thật hoặc động chạm máy production**.

### Phần A — Phân loại lỗi

Cho các triệu chứng:

1. Runner `R-1` ở trạng thái **Offline**; log host báo Docker daemon không trả lời.
2. Runner `R-2` Online với `self.hosted`, `linux.shell`; YAML lại yêu cầu `linux`.
3. Runner `R-3` Online và có đủ nhãn, nhưng đang chạy một step dài; job mới ở queue.
4. Runner `R-4` Online, build đã chạy được 90 giây rồi báo `No space left on device`.
5. Runner `R-5` Online, step kết thúc exit 137; log host cho biết container bị OOMKilled.

Với mỗi trường hợp, hãy ghi: **lớp lỗi (scheduling/host/execution)**, bằng chứng cần tìm, **thao tác ít rủi ro nhất** để kiểm tra và cách xác nhận đã khắc phục.

### Phần B — Sửa cấu hình nhãn

Giả sử runner Linux Shell có các nhãn `self.hosted`, `linux.shell`, `ci.backend`. Hãy sửa YAML sai sau:

```yaml
pipelines:
  custom:
    quick-diagnostics:
      - step:
          runs-on:
            - self.hosted
            - linux
            - ci.backend
          script:
            - echo "diagnostic"
```

**Gợi ý:** Thay `linux` bằng `linux.shell` sau khi xác minh runner type; không thay toàn bộ script thành một lệnh cài Docker chỉ để hợp nhãn.

### Phần C — Bảng bằng chứng

| Mục | Người học ghi nhận |
| --- | --- |
| Repository / PR / commit | ... |
| Step và trạng thái | ... |
| Runner UUID / tên / scope | ... |
| `runs-on` yêu cầu | ... |
| Labels thực tế | ... |
| Runner status / slot / queue | ... |
| Log lỗi chính và timestamp | ... |
| Host CPU/RAM/disk/network | ... |
| Giả thuyết có thể kiểm chứng | ... |
| Hành động đã thực hiện | ... |
| Kết quả pipeline thử lại | ... |

### Câu hỏi tự kiểm tra

1. Runner Online có nghĩa là luôn rảnh để nhận step không?
2. `runs-on` khớp **tất cả nhãn** hay chỉ cần một nhãn đúng?
3. Vì sao `linux` không thay thế `linux.shell`?
4. Runner ở `Workspace A` có tự động phục vụ mọi repository của `Workspace B` không?
5. Một runner `Disabled` có được Bitbucket tiếp tục giao step mới không?
6. Đâu là khác biệt giữa `runner.log` và `Build logs` trong Pipeline UI?
7. Khi step chờ do mọi runner phù hợp đang bận, cần kiểm tra gì ngoài host CPU?
8. Tăng concurrency có tự tạo thêm RAM cho một host không?
9. Vì sao `exit 137` cần đối chiếu log OOM/SIGKILL?
10. Vì sao không nên chạy `docker system prune -a --volumes` ngay trên host dùng chung?
11. Nhãn `ci.security` có tự tạo ranh giới an toàn cho credential production không?
12. Sau khi runner Online trở lại, vì sao vẫn cần kiểm tra kết quả test và merge checks?

**Gợi ý:** (1) không; (2) tất cả; (3) một loại dùng Docker, loại kia chạy shell trên host; (4) không, scope rất quan trọng; (5) không; (6) trạng thái/điều phối runner so với output step; (7) queue và concurrency; (8) không; (9) SIGKILL có nhiều nguyên nhân; (10) có thể xóa image/volume của ứng dụng khác; (11) không, còn permissions/secrets/host isolation; (12) runner hoạt động không đồng nghĩa mã đã được kiểm chứng.

## 18. Tài liệu Atlassian chính thức

- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): các loại runner, nền tảng và điều kiện host tối thiểu.
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, labels và cách scheduler chọn runner.
- [Atlassian — Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/): trạng thái runner, đường dẫn runner.log và lỗi khi khởi động/chạy.
- [Atlassian — No online runner matches required labels](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/): nhãn mặc định và chẩn đoán sai nhãn.
- [Atlassian — Add a runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/): repository/workspace scope, custom labels và đăng ký runner.
- [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/): queue analytics, concurrency và giới hạn liên quan.
- [Atlassian — Set up and use runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/): Docker daemon, yêu cầu RAM/host và thiết lập runner.
- [Atlassian — Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/): hệ thống shell, cách chạy và giới hạn tính năng.
- [Atlassian — Configure a runner to use a proxy](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/): các lớp proxy của Linux Docker runner.
- [Atlassian — Updating a runner version](https://support.atlassian.com/bitbucket-cloud/kb/updating-a-runner-version/): nâng version runner theo quy trình.
- [Atlassian — Configure logging in self-hosted runners](https://support.atlassian.com/bitbucket-cloud/docs/configure-logging-in-self-hosted-runners/): cấu hình logging nâng cao và giới hạn hỗ trợ.

## Tổng kết

Khi self-hosted Bitbucket runner gặp vấn đề, hãy phân biệt **scheduling**, **trạng thái runner/host** và **lỗi step thực thi**. Bắt đầu từ **đúng repository, commit, `runs-on` và runner scope**, xác nhận runner **Online** và có **đủ tất cả nhãn**, rồi kiểm tra queue nếu runner bận. Nếu runner **Offline**, xem host process/container, runner.log, mạng và Docker; nếu step đã chạy nhưng lỗi, phân tích **CPU, RAM, disk, Build Setup, service và test logs**. Chỉ sửa phần thực sự gây lỗi, bảo vệ token/secrets, kiểm chứng bằng một lần chạy mới và không bỏ qua PR review hay merge checks chỉ để có màu xanh trên Pipeline.
