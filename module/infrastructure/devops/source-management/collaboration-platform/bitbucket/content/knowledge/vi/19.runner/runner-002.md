# Chọn runner theo hệ điều hành, Docker hoặc shell trong Bitbucket Cloud

> **Chương:** Runner  
> **Module:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác trên Bitbucket với workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật.  
> **Phạm vi:** Lựa chọn môi trường thực thi của **Bitbucket Pipelines trên Bitbucket Cloud**: Cloud-hosted Linux Docker, self-hosted Linux Docker, Linux Shell, Windows và macOS. Phần Linux Docker ARM64 được trình bày riêng vì có khác biệt kiến trúc và trạng thái hỗ trợ. Tên workspace, repository, runner label và máy chủ trong ví dụ đều là giả định.

Một nhóm phát triển ba thành phần: dịch vụ Java cần kiểm thử với PostgreSQL container, ứng dụng .NET cần công cụ Windows, và ứng dụng iOS cần Xcode trên macOS. Nếu mọi pipeline đều chạy trên runner Linux Docker mặc định, các bài kiểm thử chỉ dùng Linux container có thể hoạt động, nhưng việc build ứng dụng iOS bằng Xcode hoặc kiểm thử API Windows đặc thù sẽ không đáp ứng yêu cầu. Ngược lại, nếu đưa tất cả công việc lên một máy Windows tự quản, nhóm có thể làm mất khả năng cách ly container, tăng chi phí vận hành và tạo nguy cơ mã pull request chưa được tin cậy truy cập hạ tầng nội bộ.

**Runner** là môi trường thực tế mà một **step** trong Bitbucket Pipelines chạy. **Chọn runner là quyết định về hệ điều hành, khả năng Docker, toolchain, mạng, bảo mật, tài nguyên và trách nhiệm vận hành**, không đơn thuần là chọn máy nhanh nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò điều phối của Bitbucket Cloud với nơi thực thi step là **Cloud-hosted runner** hoặc **self-hosted runner**.
2. So sánh Linux Docker, Linux Shell, Windows và macOS theo môi trường thực thi, cách ly, Docker services/Pipes, networking, tài nguyên và rủi ro.
3. Chọn runner từ nhu cầu thực tế của toolchain: Node/Java/Python, Docker integration test, .NET Windows hoặc Xcode.
4. Giải thích vì sao `image` trong YAML **không biến Linux Shell/Windows/macOS thành container**, và vì sao Linux Docker hỗ trợ tập tính năng khác.
5. Sử dụng `runs-on` với các platform labels `self.hosted`, `linux`, `linux.shell`, `windows`, `macos`; biết sử dụng custom labels.
6. Phân biệt **repository runners** và **workspace runners**, và hiểu cơ chế matching khi lập lịch step.
7. Tạo các ví dụ YAML an toàn cho Cloud Linux Docker và từng loại runner tự quản.
8. Nhận diện trường hợp không có runner online, thiếu nhãn, runner đang bận, OS sai hoặc feature không được hỗ trợ.
9. Đánh giá tác động của self-hosted runner tới secret, mạng nội bộ, file tồn lưu, build minutes và chi phí máy chủ.
10. Lập một bảng lựa chọn runner có thể kiểm chứng bằng sandbox, thay vì dựa vào cảm tính.

**Điều kiện thực hành:** Biết Git và cấu trúc `bitbucket-pipelines.yml`; có quyền xem Pipelines trong Bitbucket Cloud. Để đăng ký self-hosted runner cần quyền quản trị tương ứng ở repository/workspace và một máy thử nghiệm đáp ứng yêu cầu nền tảng. Bài chỉ trình bày quy trình học tập; không cài dịch vụ hoặc thay đổi firewall máy production.

## 2. Sơ đồ kiến trúc: Bitbucket điều phối, runner thực thi

```text
Git push / Pull request / Tag / Manual trigger
                      │
                      ▼
               Bitbucket Cloud
        ┌─────────────────────────────┐
        │ Đọc bitbucket-pipelines.yml │
        │ Chọn pipeline + step        │
        │ Xem runs-on + labels        │
        │ Lập lịch / hiển thị status  │
        └─────────────┬───────────────┘
                      │
         ┌────────────┴─────────────────────┐
         ▼                                  ▼
  Không có runs-on                      Có runs-on:
  chọn self-hosted                      self.hosted + labels
         │                                  │
         ▼                       ┌──────────┼──────────┐
  Cloud-hosted Linux             ▼          ▼          ▼
  Docker/container           Linux Docker  Shell    Windows/macOS
         │                       │          │          │
         └───────────────────────┴──────────┴──────────┘
                                 │
                                 ▼
                    Script / tests / build / artifact
                                 │
                                 ▼
                         Build status + logs
                                 │
                                 ▼
                      PR review / merge checks
```

Bitbucket Cloud nhận sự kiện, chọn pipeline và quản lý run; **runner** thực thi lệnh. Việc chạy thành công chỉ là **bằng chứng CI**. Nó không tự cấp quyền merge, không thay thế reviewer và không tự đảm bảo mã an toàn.

### 2.1. Từ `pipeline` đến `step`

| Khái niệm | Vai trò |
| --- | --- |
| Repository | Chứa code và `bitbucket-pipelines.yml` |
| Pipeline run | Một lần chạy gắn với commit/ref và điều kiện kích hoạt |
| Step | Đơn vị công việc, có script, image/runner và trạng thái riêng |
| Cloud-hosted execution | Hạ tầng do Atlassian cung cấp để chạy step |
| Self-hosted runner | Agent/hạ tầng do tổ chức tự vận hành, nhận step phù hợp labels |
| `runs-on` | Khai báo các nhãn runner mà step yêu cầu |
| Platform label | Xác định loại môi trường: `linux`, `linux.shell`, `windows`, `macos` |
| Custom label | Chọn thêm nhóm runner có đặc điểm cụ thể, ví dụ `ci.internal` |

**Không nhầm runner với webhook:** webhook gửi thông báo HTTP tới hệ thống khác; runner là nơi Bitbucket Pipelines thực thi bước build/test/deploy.

### 2.2. Chọn ở cấp step, không phải đổi toàn bộ repository

Một pipeline có thể trộn các bước ở nhiều môi trường:

```text
Step A: Cloud Linux Docker       → kiểm tra source
Step B: Self-hosted Windows      → build ứng dụng Windows
Step C: Self-hosted macOS        → build thành phần Apple
Step D: Cloud Linux Docker       → tổng hợp kết quả
```

Khi trộn nền tảng, cần bảo đảm artifact, quyền và shell syntax phù hợp từng step. **Không giả định filesystem hoặc biến môi trường của một runner tồn tại trên runner khác.**

## 3. Bảng lựa chọn các nhóm runner chính

| Lựa chọn | OS thực thi | Cách chạy step | Docker service/Pipes | Điểm mạnh | Cần lưu ý |
| --- | --- | --- | --- | --- | --- |
| **Cloud-hosted Linux Docker** | Linux | Container do Atlassian quản lý | Có, theo giới hạn sản phẩm | Bắt đầu nhanh, ít vận hành | Build minutes, mạng nội bộ không tự truy cập |
| **Self-hosted Linux Docker** | Linux host | Build trong Docker containers trên host tự quản | Có | Kết hợp container isolation với hạ tầng riêng | Phải quản lý Docker/host/security |
| **Self-hosted Linux Shell** | Linux host | Script Bash trên host | Không hỗ trợ các tính năng container/Pipes tương ứng | Dùng toolchain/thiết bị cài sẵn trên host | Tác dụng phụ có thể tồn lưu; cách ly kém |
| **Self-hosted Windows** | Windows host | Script PowerShell trên host | Không có Pipelines service containers/Pipes | Build/kiểm thử bằng Windows-native tools | PowerShell, quyền host, dọn dẹp state |
| **Self-hosted macOS** | macOS host | Script Bash trên host | Không có Pipelines service containers/Pipes | Xcode, Apple SDK, ứng dụng macOS/iOS | Yêu cầu máy Mac, bảo trì toolchain và signing |
| **Linux Docker ARM64** | Linux/ARM64 | Docker ARM64; trạng thái hỗ trợ riêng | Theo hỗ trợ tương ứng | Xây dựng/test binary ARM | Image đa kiến trúc, platform label, trạng thái beta |

Tài liệu **Bitbucket Runners Comparison** của Atlassian liệt kê Linux Docker ARM64 là lựa chọn **Beta** tại thời điểm biên soạn. Trước khi dùng cho release quan trọng, kiểm tra trạng thái hỗ trợ, image compatibility và điều kiện gói mới nhất.

### 3.1. Khi nào chọn Cloud trước?

**Ưu tiên Cloud-hosted Linux Docker** nếu:

- Lệnh chạy tốt trên Linux containers.
- Không cần tài nguyên riêng hoặc mạng nội bộ.
- Không có yêu cầu Windows/macOS/Xcode.
- Tổ chức muốn giảm chi phí quản trị máy runner.
- Sử dụng Pipelines Pipes, services và image thông dụng.
- Mức build minutes và giới hạn tài nguyên đáp ứng nhu cầu.

Đây là một điểm khởi đầu phổ biến cho unit tests Node.js, Python, Java và một số integration tests bằng container.

### 3.2. Khi nào cân nhắc self-hosted?

Chỉ nên trả giá vận hành self-hosted khi có nhu cầu rõ:

- Toolchain phụ thuộc host OS, phiên bản SDK hoặc thiết bị đặc biệt.
- Build cần network tới hệ thống nội bộ mà Cloud không được phép truy cập.
- Cần Linux Docker tự quản với tài nguyên/môi trường đặc thù.
- Muốn chủ động quản trị hạ tầng, runner scheduling, hệ điều hành và logging.
- Khối lượng CI lớn khiến bài toán tổng chi phí có lợi, sau khi tính cả máy, bảo trì, điện, storage, công sức và bảo mật.

**Self-hosted không mặc nhiên nhanh hơn, rẻ hơn tổng thể hoặc an toàn hơn Cloud-hosted.** Chọn theo nhu cầu được đo lường.

## 4. Cây quyết định chọn runner

```text
Bắt đầu: step cần chạy công cụ gì?
               │
               ▼
Có cần macOS/Xcode/Apple SDK thật?
       ├── Có ──► self-hosted macOS
       └── Không
               │
               ▼
Có yêu cầu Windows-only API/toolchain?
       ├── Có ──► self-hosted Windows
       └── Không
               │
               ▼
Có bắt buộc dùng Linux host trực tiếp,
thiết bị gắn host hoặc công cụ không containerize?
       ├── Có ──► self-hosted Linux Shell
       └── Không
               │
               ▼
Có cần Docker containers/services/Pipes?
       ├── Có ──► Cloud Linux Docker hoặc
       │           self-hosted Linux Docker
       └── Không → vẫn có thể dùng Linux Docker
               │
               ▼
Có bắt buộc truy cập mạng nội bộ/tài nguyên riêng?
       ├── Có ──► self-hosted phù hợp trust boundary
       └── Không ──► Cloud-hosted Linux Docker
               │
               ▼
Cần ARM64 native?
       └── Có ──► xác minh Linux Docker ARM64,
                   runner/image compatibility và trạng thái Beta
```

Đây là **quy trình lựa chọn** chứ không phải quy tắc không có ngoại lệ. Ví dụ một ứng dụng .NET chạy trên Linux có thể build trên Linux Docker; chỉ khi cần Windows-only dependencies mới cần Windows runner.

### 4.1. Bộ câu hỏi trước khi quyết định

1. Build yêu cầu **hệ điều hành nào**, hay chỉ một toolchain có container image?
2. Có yêu cầu **CPU architecture** như x86_64, ARM64, Apple Silicon không?
3. Build có dùng **Pipes, Docker services, Docker-in-Docker** hoặc image riêng không?
4. Có cần tài nguyên **private network**, thiết bị USB, HSM hoặc license server?
5. Mã từ PR có thể được đóng góp bởi **người chưa tin cậy** không?
6. Cần giữ bí mật credentials nào, và runner nào được phép nhìn chúng?
7. Chịu trách nhiệm **vá OS, cleanup, logs, monitoring, capacity** là nhóm nào?
8. Workload có cần chạy song song và có thời hạn hoàn thành không?
9. Có cần chứng minh artifact xuất phát từ commit SHA và runner hợp lệ không?
10. Tổng chi phí trong 3–12 tháng có phù hợp không?

## 5. Cloud-hosted Linux Docker: điểm khởi đầu phổ biến

### 5.1. Cách hoạt động

Nếu step không yêu cầu self-hosted qua `runs-on`, Bitbucket có thể chạy bước đó trên hạ tầng Cloud-hosted thông thường. Container image xác định toolchain:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Linux CI on Atlassian infrastructure
        script:
          - node --version
          - npm --version
          - uname -s
          - echo "No self-hosted runner selected"
```

Với repository Node.js thực tế có package/lockfile, lệnh kiểm thử có thể là `npm ci` và `npm test`. Ví dụ trên không cần dependency để học chọn runner.

### 5.2. Vì sao tiện cho CI cơ bản?

- Không cần quản lý máy agent hoặc đăng ký runner.
- Có Docker image phục vụ nhiều ngôn ngữ.
- Khởi chạy theo push/PR/tag/manual triggers của Pipelines.
- Có logs, caches, artifacts, services và tích hợp commit status.
- Bước chạy trong môi trường container tương đối dễ lặp lại.

**Container không phải sandbox tuyệt đối**. Script của project vẫn có thể đọc biến môi trường/secret được cấp cho step và kết nối network theo quyền; phải kiểm soát mã chưa được tin cậy.

### 5.3. Những giới hạn

- Hạ tầng Cloud không tự có đường vào máy chủ nội bộ.
- Bộ công cụ Windows/macOS đặc thù không được tạo ra chỉ bằng image Linux.
- Dung lượng RAM/CPU và thời gian chạy chịu giới hạn theo plan/step size.
- Hosted build minutes được tính vào quota/gói tương ứng.
- Một số mạng/driver/thiết bị đặc biệt không sẵn.

**Đừng dùng self-hosted chỉ vì một package install chậm**. Trước tiên xem dependency caches, parallelism, image version và đo thời gian.

## 6. Self-hosted Linux Docker: container trên hạ tầng riêng

### 6.1. Đặc điểm

Self-hosted Linux Docker runner chạy trên máy Linux có Docker, và Bitbucket điều phối để step chạy trong môi trường container tương ứng.

```text
Bitbucket Cloud scheduler
           │
           ▼
Self-hosted runner agent on Linux
           │
           ▼
Docker on organization-managed host
           │
           ├── Step container: build/test
           ├── Service container: database
           └── Artifacts/caches via Pipelines mechanisms
```

Bạn vẫn có **Docker image**, **Pipelines services** và **Pipes** theo tập tính năng được Atlassian hỗ trợ, nhưng phải bảo vệ Docker daemon, runner token, filesystem host và mạng nội bộ.

### 6.2. Ví dụ YAML cho Linux Docker tự quản

Giả định runner đã được đăng ký với labels mặc định `self.hosted`, `linux` và custom label `ci.linux`.

```yaml
image: node:22

pipelines:
  custom:
    test-on-internal-linux-docker:
      - step:
          name: Run Node CI on self-hosted Linux Docker
          runs-on:
            - self.hosted
            - linux
            - ci.linux
          script:
            - node --version
            - uname -a
            - echo "Containerized build on internal Linux runner"
```

`runs-on` là **yêu cầu nhãn**, không phải tên máy chính xác. Bitbucket chọn một runner có **tất cả nhãn** yêu cầu, đang được cấp quyền cho repository và sẵn sàng nhận việc.

### 6.3. Khi dùng Docker services

Nếu bước integration test cần PostgreSQL hoặc một Docker service, Linux Docker runner là lựa chọn phù hợp hơn Shell runner. Ví dụ minh họa cấu trúc:

```yaml
image: node:22

definitions:
  services:
    postgres:
      image: postgres:16
      variables:
        POSTGRES_DB: training
        POSTGRES_USER: training
        POSTGRES_PASSWORD: training-only-not-production

pipelines:
  custom:
    integration-test-sandbox:
      - step:
          name: Integration tests with service container
          runs-on:
            - self.hosted
            - linux
            - ci.linux
          services:
            - postgres
          script:
            - echo "Project-specific integration tests belong here"
```

Giá trị database password chỉ dùng trong lab; trên production cần quản lý theo chính sách secret, không dùng password mẫu. Ví dụ này chỉ xác nhận **khả năng khai báo service**, chưa chạy integration tests thực.

### 6.4. Trách nhiệm của tổ chức

- Cài/kiểm soát Docker và phiên bản tương thích.
- Cập nhật runner agent, OS và host packages.
- Bảo vệ quyền truy cập Docker socket: quyền Docker có thể dẫn tới quyền cao trên host.
- Kiểm soát việc mount host volumes và cấp secrets.
- Giới hạn repo/branch được chạy trên runner có quyền nội bộ.
- Theo dõi CPU, RAM, disk, disk pressure và container cleanup.

**Docker isolation giảm một số rủi ro, không tự cho phép chạy untrusted PR code trên host chứa production credentials.**

## 7. Self-hosted Linux Shell: Bash trực tiếp trên Linux host

### 7.1. Mô hình thực thi

Linux Shell runner **không dùng Docker** để chạy step. Theo hướng dẫn Atlassian, runner sử dụng **Bash trên máy Linux host**. Vì vậy, `apt`, toolchain, Git, runtime hoặc compiler cần thiết phải được **cài trước hoặc được quản lý trên host** theo quyền được phép.

```text
Bitbucket step
     │
     ▼
Linux Shell runner agent
     │
     ▼
Bash trên Linux host
     ├── Đọc source trong build directory
     ├── Gọi compiler có trên host
     └── Có thể ảnh hưởng file/process ngoài build directory
```

Runner cố dọn build directory, nhưng không thể tự bảo đảm xóa mọi side effect như package được cài hệ thống, file trong HOME, background process hoặc thay đổi service. Đây là khác biệt bảo mật lớn so với Docker step.

### 7.2. Ví dụ YAML đúng nhãn

```yaml
pipelines:
  custom:
    test-linux-shell:
      - step:
          name: Verify Linux Shell runner
          runs-on:
            - self.hosted
            - linux.shell
            - internal.shell
          script:
            - uname -a
            - bash --version
            - git --version
            - echo "Runs as a shell job on the host"
```

**Lưu ý bắt buộc:** có `self.hosted` nhưng thiếu **`linux.shell`** có thể khiến scheduler hiểu bước là **Linux Docker**, do đó không khớp Shell runner. Custom label `internal.shell` chỉ là bộ lọc bổ sung; runner thật phải được đăng ký với label đó.

### 7.3. Khi nào Shell có lý do chính đáng?

- Tác vụ dùng thiết bị driver hoặc toolchain chỉ hoạt động khi chạy trên host.
- Cần Bash script liên kết với môi trường được quản trị cụ thể.
- Có phần mềm có license/điều kiện cài đặt khó containerize.
- Đội vận hành chấp nhận được rủi ro về state tồn lưu và có biện pháp làm sạch.

Nếu một lệnh vẫn chạy tốt trong Docker, **ưu tiên Linux Docker** vì có thể kiểm soát toolchain qua image và giảm ảnh hưởng tới host.

### 7.4. Những tính năng không hỗ trợ trên Shell runner

Theo tài liệu Atlassian, Linux Shell runner **không hỗ trợ** các cơ chế gắn chặt với Docker step sau theo cách mà Pipelines cung cấp:

- **Pipes**.
- **Service containers**.
- **Pipelines SSH keys** tự động.
- **Docker-in-Docker** và predefined Docker cache.
- **Custom build images** như bước Docker.
- **Override default user** và ý nghĩa `size` Docker-style.

Khi cần database service, hãy tự cung cấp một dịch vụ test được quản trị trên host/network hoặc đổi sang Linux Docker runner. Không chỉ thêm `services: - docker` trong YAML Shell rồi mong tính năng được bật.

## 8. Self-hosted Windows: PowerShell trên Windows host

### 8.1. Lý do chọn Windows

Windows runner phù hợp khi công việc **thật sự yêu cầu Windows**: .NET Framework cũ, MSBuild/Visual Studio Build Tools, Windows SDK, API Windows-only hoặc chương trình cần chạy/kiểm thử trên Windows.

**Không phải mọi dự án .NET đều cần Windows.** Các ứng dụng .NET hiện đại tương thích Linux có thể build trên Linux Docker với image .NET SDK phù hợp. Hãy xác minh đặc tính Windows-only trước khi tự quản lý Windows runner.

### 8.2. Môi trường chạy

Windows runner thực thi script bằng **PowerShell trên Windows host**, không phải một Windows container tự động. Tài liệu Atlassian mô tả yêu cầu Git, PowerShell, Java theo runner version và Windows host được hỗ trợ.

Trong YAML:

```yaml
pipelines:
  custom:
    inspect-windows-runner:
      - step:
          name: Run Windows-native tools
          runs-on:
            - self.hosted
            - windows
            - build.windows
          script:
            - >
              Write-Host "Windows self-hosted runner"
            - >
              Write-Host "PowerShell version $($PSVersionTable.PSVersion)"
            - >
              git --version
```

Dùng YAML **folded block (`>`)** giúp giảm lỗi do ký tự đặc biệt trong PowerShell. Các labels và cú pháp là minh họa; cần đăng ký runner `build.windows` trước khi chạy.

### 8.3. Các giới hạn quan trọng

Windows runner cũng là **shell-based**, nên không có những tính năng Pipelines gắn với Docker như **Pipes**, **service containers**, **predefined Docker cache** và **Pipelines SSH keys** tự động. Việc cài một chương trình lên host trong step có thể ảnh hưởng các lần chạy sau.

Ngoài ra:

- Script dùng `PowerShell`, không mặc định hiểu `export`, `ls -la`, `apt-get` của Bash.
- Biến môi trường PowerShell dùng `$env:NAME`, ví dụ `$env:BITBUCKET_COMMIT`.
- Công cụ build cần được cài trên Windows host.
- Việc dọn working directory không thay thế snapshot/restore hệ thống.
- Runner và job cần được cấp quyền host tối thiểu để tránh thay đổi hệ thống ngoài ý muốn.

### 8.4. Ví dụ step kiểm tra .NET

Nếu host đã có .NET SDK:

```yaml
pipelines:
  custom:
    dotnet-windows-tests:
      - step:
          name: Run dotnet tests on Windows
          runs-on:
            - self.hosted
            - windows
            - build.windows
          script:
            - >
              dotnet --info
            - >
              dotnet test --no-restore
```

`dotnet test --no-restore` chỉ phù hợp khi dependencies đã được restore trong workflow/host. Trong lab mới, có thể dùng `dotnet restore` trước, hoặc `dotnet test` để trình điều khiển thực hiện restore theo cấu hình. Không copy máy móc `--no-restore` vào dự án chưa tải packages.

## 9. Self-hosted macOS: Bash và toolchain Apple

### 9.1. Khi nào cần macOS?

Các trường hợp thường gặp:

- Build iOS/macOS bằng **Xcode** và Apple SDK.
- Kiểm thử ứng dụng phụ thuộc API hoặc framework macOS.
- Công đoạn signing/notarization cần công cụ Apple và quyền được quản trị.
- Có nhu cầu thử trên kiến trúc Apple Silicon/Intel tương ứng.

Một Linux Docker image không biến thành macOS. Nếu cần Xcode thật, nên dùng macOS runner được hỗ trợ.

### 9.2. Cách chạy

macOS runner dùng **Bash** trên máy Mac tự quản. Cần cài công cụ và SDK phù hợp. Ví dụ kiểm tra môi trường sandbox:

```yaml
pipelines:
  custom:
    inspect-macos:
      - step:
          name: Inspect macOS toolchain
          runs-on:
            - self.hosted
            - macos
            - apple.build
          script:
            - sw_vers
            - xcodebuild -version
            - uname -m
```

Ví dụ yêu cầu host đã cài Xcode và chấp thuận license cần thiết. Nếu tổ chức không có Xcode trên máy, step sẽ fail dù runner được kết nối đúng.

### 9.3. Đừng nhầm shell runner với macOS container

macOS runner **không** tạo container sạch tương đương Docker cho mỗi step. Những thay đổi về global package, file user, keychain hoặc provisioning profile có thể ảnh hưởng các job khác.

Các giới hạn shell tương tự Windows/Linux Shell: không có Pipes, Pipelines service containers, Docker-in-Docker, predefined Docker cache và Pipelines SSH keys tự động. Thêm nữa cần quản trị:

- Xcode và toolchain versions.
- Apple signing certificates/provisioning profiles.
- Keychain access và thời hạn chứng chỉ.
- Quyền của account chạy runner.
- Kiến trúc Apple Silicon hoặc Intel.
- Cleanup và phân tách dữ liệu giữa các builds.

Không để private signing key trong repository hoặc artifacts. Dùng cơ chế quản lý secret/chứng chỉ được duyệt, và giới hạn runner dành cho công đoạn ký/phát hành.

## 10. Linux Docker ARM64: kiến trúc cũng là tiêu chí

**OS Linux** không đồng nghĩa CPU architecture là x86_64. Nếu cần build/test ARM64 native hoặc container image ARM64, kiểm tra tùy chọn **Linux Docker ARM64 runner** và trạng thái hỗ trợ hiện hành.

Theo tài liệu Atlassian, runner này sử dụng platform label `linux.arm64` và được liệt kê là **Beta** trong bảng so sánh hiện tại.

```yaml
image: arm64v8/alpine:3.20

pipelines:
  custom:
    inspect-arm64:
      - step:
          name: ARM64 sandbox verification
          runs-on:
            - self.hosted
            - linux.arm64
            - ci.arm64
          script:
            - uname -m
```

**Cần xác minh trước khi chạy:** image có kiến trúc tương ứng, runner hỗ trợ phiên bản/runtime hiện hành, labels đã đăng ký, các dependencies/native binaries tương thích. Với image do Atlassian cung cấp, tài liệu yêu cầu `atlassian/default-image:4` trở lên cho ARM runner.

Không coi một job `linux` trên x86_64 là tự động tương đương `linux.arm64`. Nếu không có nhu cầu ARM native, không thêm độ phức tạp chỉ vì đây là một lựa chọn mới.

## 11. `runs-on`: Bitbucket chọn runner theo tất cả labels

### 11.1. Các nhãn nền tảng

Các labels mặc định khi đăng ký runner:

| Runner | Labels nền tảng |
| --- | --- |
| Linux Docker (x86_64) | `self.hosted`, `linux` |
| Linux Shell | `self.hosted`, `linux.shell` |
| Windows | `self.hosted`, `windows` |
| macOS | `self.hosted`, `macos` |
| Linux Docker ARM64 | `self.hosted`, `linux.arm64` |

`runs-on` với nhiều nhãn có nghĩa **AND**: runner được chọn phải mang **tất cả** nhãn được khai báo, không phải chỉ một nhãn bất kỳ.

```yaml
runs-on:
  - self.hosted
  - linux
  - ci.linux
```

Bitbucket có thể chọn bất cứ Linux Docker runner nào phù hợp ba labels. `ci.linux` là **nhãn tùy chỉnh**, không phải một hệ điều hành mới.

### 11.2. Custom labels phải đúng cách đặt tên

Atlassian quy định runner labels tùy chỉnh chỉ chứa **chữ thường**, **chữ số** và **dấu chấm**; tối đa **10 custom labels** trên một runner theo trang đăng ký runner hiện hành.

Ví dụ hợp lệ:

```text
team.platform
ci.internal
windows.build
apple.build
gpu.lab
```

Không dùng ký tự viết hoa, khoảng trắng, ký tự phân cách không được hỗ trợ hoặc các nhãn không có trên runner thật.

### 11.3. Thiếu runner phù hợp dẫn đến điều gì?

- Nếu **tất cả runner phù hợp đang bận**, step **chờ trong hàng đợi** tới khi có runner sẵn sàng hoặc chạm giới hạn.
- Nếu **không có runner online phù hợp tất cả labels** trong phạm vi repo/workspace, step có thể **fail** với thông báo không có runner.
- Tài liệu Atlassian hiện ghi giới hạn thực thi **120 phút mỗi step**; theo dõi quota và timeout của workspace/runner thực tế.
- Nếu bỏ quên nhãn `linux.shell`, `windows`, `macos` hoặc `linux.arm64`, scheduler có thể chọn cách hiểu Linux Docker mặc định cho self-hosted step thay vì đúng nền tảng mong muốn.

Đừng sửa bằng cách tùy tiện xóa nhãn hệ điều hành: một step PowerShell không thể chạy tương đương trên Bash Linux.

### 11.4. Cùng labels nhưng khác khả năng thực tế

Hai runner đều mang `self.hosted`, `windows`, `build.windows` có thể khác:

- Visual Studio/.NET SDK version.
- CPU architecture, RAM, disk.
- Firewall/network access.
- License và môi trường test.
- Secret deployment permission.

Nếu khác biệt ảnh hưởng kết quả, **gắn nhãn cụ thể hơn** hoặc quản lý toolchain nhất quán. Scheduler chỉ đối chiếu nhãn, **không tự kiểm tra** Xcode/.NET/Java phiên bản bạn mong muốn trên host.

## 12. Repository runners và workspace runners

Runner có thể được quản lý ở hai phạm vi:

| Scope | Đăng ký tại | Repository nào có thể dùng? | Use case |
| --- | --- | --- | --- |
| **Repository runner** | Repository Settings → Pipelines → Runners | Repository cụ thể theo quyền/cấu hình | Runner riêng cho repo nhạy cảm hoặc toolchain độc lập |
| **Workspace runner** | Workspace Settings → Pipelines → Workspace runners | Các repository thuộc workspace theo khả năng/phân quyền áp dụng | Nhóm CI dùng chung cho nhiều repo |

Atlassian hiện nêu tối đa **100 runner mỗi repository** hoặc **100 runner mỗi workspace** trong tài liệu đăng ký. Những giới hạn và khả năng quản trị khác có thể thay đổi theo gói.

### 12.1. Khi nào nên dùng repository runner?

- Một repo có build cần quyền truy cập dữ liệu đặc thù.
- Tài nguyên chuyên dụng không muốn chia sẻ với repo khác.
- Nhu cầu cách ly thay đổi của project.
- Nhóm sở hữu muốn tự chịu trách nhiệm vận hành runner này.

**Không có nghĩa repo runner tuyệt đối an toàn:** mọi branch/script được phép chạy trên repo vẫn cần phân quyền và kiểm soát secret.

### 12.2. Khi nào workspace runner hợp lý?

- Nhiều repository có bộ toolchain tương tự.
- Nhóm Platform tập trung bảo trì, cập nhật agent và capacity.
- Không có dữ liệu cần cách ly riêng biệt giữa các repo.
- Có cơ chế labels và quyền cho các trust zones tương ứng.

Nếu một workspace có cả repo nội bộ tin cậy và repo nhận contributions ngoài tổ chức, không nên tự động chia sẻ cùng runner có network tới production cho mọi PR.

### 12.3. Không nhầm runner visibility với quyền Git

Một người có quyền sửa `bitbucket-pipelines.yml` có thể làm workflow chạy trên runner nếu các điều kiện và labels cho phép; **runner access** không giống quyền push/merge vào `main`. Phải kết hợp repository permissions, branch restrictions, deployment permissions và bí mật ở đúng scope.

## 13. Đăng ký runner: tổng quan quy trình quản trị

Việc đăng ký runner **không nên sao chép lệnh có token** từ một bài học. Lệnh/credential cụ thể được giao diện Atlassian sinh theo runner và nền tảng; xem nó như secret.

### 13.1. Trên giao diện Bitbucket Cloud

Người có quyền phù hợp:

1. Mở repository → **Settings → Pipelines → Runners**, hoặc workspace → **Workspace settings → Pipelines → Workspace runners**.
2. Chọn **Add runner**.
3. Chọn **System and architecture** đúng với host dự định dùng: Linux Docker, Linux Shell, Windows, macOS hoặc loại được hỗ trợ.
4. Đặt tên runner dễ nhận biết nhưng không chứa credential.
5. Đặt custom labels theo mục đích, ví dụ `ci.linux` hoặc `apple.build`.
6. Đọc hướng dẫn prerequisites và command **do Bitbucket cấp riêng**.
7. Cài/khởi động runner trên host có quyền và được đội hạ tầng phê duyệt.
8. Kiểm tra trạng thái runner chuyển từ **Unregistered/Offline** sang **Online**.
9. Tạo **custom pipeline sandbox** có `runs-on` đúng nhãn để thử.
10. Xem log, trạng thái/metrics và phân quyền trước khi cho chạy workload thật.

Tài liệu Atlassian nêu host thông thường cần **ít nhất 8 GB RAM** tùy runner type; các yêu cầu về Java/Git/Docker/Bash/PowerShell và phiên bản có thể thay đổi theo runner agent version. Luôn dùng trang cài đặt **đúng nền tảng**.

### 13.2. Phân biệt prerequisites theo nền tảng

| Loại runner | Công cụ/host cốt lõi | Kiểm tra ban đầu |
| --- | --- | --- |
| Linux Docker | Linux 64-bit, Docker, tài nguyên runner container | `docker version`, host RAM/disk |
| Linux Shell | Linux, Bash, Java/Git theo phiên bản runner | `bash --version`, `git --version`, Java |
| Windows | Windows host, PowerShell, Git/Java | PowerShell version, SDK Windows cần thiết |
| macOS | Mac host, Bash, Git/Java, Xcode nếu build Apple | `sw_vers`, Xcode version, architecture |
| Linux ARM64 | ARM64 host/image, Docker và phiên bản hỗ trợ | `uname -m`, Docker/image architecture |

Trên các Shell runners, có thể cần cấu hình chính sách thực thi script hoặc quyền host. Chỉ thay đổi với sự chấp thuận của owner, không hướng dẫn tắt kiểm soát bảo mật diện rộng để "cho build chạy".

### 13.3. Bảo vệ thông tin đăng ký

- Không commit runner registration command/token vào repository.
- Không gửi token vào issue/comment PR, screenshot hoặc log công khai.
- Dùng máy/tài khoản runner chuyên dụng, quyền tối thiểu.
- Khi runner bị lộ token hoặc host bị xâm nhập, thu hồi/re-register và kiểm tra tác động.
- Không vận hành agent bằng tài khoản admin hệ điều hành nếu không thực sự cần.

## 14. Ví dụ YAML kết hợp các loại runner

Giả định team đã đăng ký sẵn ba self-hosted runners với custom labels `ci.linux`, `build.windows`, `apple.build`. Pipeline **custom** sau dùng để kiểm thử an toàn, không thực hiện deployment:

```yaml
image: alpine:3.20

pipelines:
  custom:
    compare-runner-platforms:
      - step:
          name: Cloud-hosted Linux Docker
          script:
            - uname -s
            - echo "Cloud Linux container"

      - step:
          name: Self-hosted Linux Docker
          runs-on:
            - self.hosted
            - linux
            - ci.linux
          script:
            - uname -s
            - echo "Self-hosted Docker container"

      - step:
          name: Self-hosted Windows
          runs-on:
            - self.hosted
            - windows
            - build.windows
          script:
            - >
              Write-Host "Windows PowerShell runner"
            - >
              Write-Host "OS: $env:OS"

      - step:
          name: Self-hosted macOS
          runs-on:
            - self.hosted
            - macos
            - apple.build
          script:
            - sw_vers
            - echo "macOS Bash runner"
```

**Cần hiểu đúng:**

- `image: alpine:3.20` có ý nghĩa cho **Docker steps**, không khiến Windows hoặc macOS chạy Alpine.
- Những Shell runners không có tính năng Docker image-based step như Linux Docker.
- Nếu một trong ba runner tự quản chưa đăng ký hoặc offline, pipeline có thể chờ/fail ở bước đó; vì vậy bài lab ban đầu nên chạy **mỗi nền tảng trong custom pipeline riêng** để dễ chẩn đoán.
- Các bước trên chỉ kiểm tra hệ điều hành; chưa có artifact để bàn giao output qua các OS.
- `custom` được chạy theo yêu cầu, tránh tự kích hoạt Windows/macOS runner chỉ vì developer push một commit.

### 14.1. Pipeline kết hợp Linux Docker và Linux Shell

```yaml
image: alpine:3.20

pipelines:
  custom:
    compare-linux-execution:
      - step:
          name: Cloud Linux Docker
          script:
            - uname -a

      - step:
          name: Linux Docker on internal runner
          runs-on:
            - self.hosted
            - linux
            - ci.linux
          script:
            - uname -a

      - step:
          name: Linux Shell on dedicated host
          runs-on:
            - self.hosted
            - linux.shell
            - internal.shell
          script:
            - uname -a
            - echo "This runs in host Bash, not in the Alpine image"
```

**Đừng copy ví dụ vào production trước khi kiểm tra labels, runner online, quyền host và ranh giới trust.**

## 15. Docker vs Shell: mức cách ly là điểm quyết định

### 15.1. Linux Docker runner

Một Docker-based step dùng **container image** và có cơ chế cách ly nhất định:

- Toolchain tương đối xác định qua image tag/digest.
- Môi trường container cho một step được chuẩn bị theo workflow.
- Tương thích với Docker services và Pipes theo runner/runtime.
- Dễ kiểm thử cùng image ở môi trường phát triển.

Nhưng host vẫn có Docker daemon, file system, network và runner token. Quyền mount volumes hoặc chạy container đặc quyền có thể làm hỏng hàng rào cách ly.

### 15.2. Shell-based runners

Linux Shell, Windows và macOS chạy script **trực tiếp trên host**:

- Không có container mới tự động cho mỗi step.
- Thư mục ngoài working directory có thể giữ file.
- Toolchain/version được cài trên host và có thể bị thay đổi.
- Process/background service có thể tồn lưu.
- Các job sau có nguy cơ bị ảnh hưởng nếu script trước làm thay đổi môi trường.

**Không chạy mã từ PR chưa tin cậy trên Shell runner có quyền tới secrets hoặc mạng production** chỉ vì cần một toolchain cụ thể. Nếu buộc phải chạy, cần cách ly máy/VM, account, network và workflow phù hợp, kể cả cơ chế làm sạch hoặc tái tạo host.

### 15.3. Feature comparison theo tài liệu Atlassian

| Tính năng | Cloud/ Self-hosted Linux Docker | Linux Shell | Windows | macOS |
| --- | --- | --- | --- | --- |
| Step chạy trong Docker image | Có | Không | Không | Không |
| Service containers | Có | Không | Không | Không |
| Pipes | Có | Không | Không | Không |
| Artifacts | Có | Có | Có | Có |
| Dependency caches | Có | Có, có giới hạn | Có, có giới hạn | Có, có giới hạn |
| Built-in Pipelines SSH keys | Có | Không | Không | Không |
| Predefined Docker cache | Tùy runtime, Runtime v3 có thay đổi | Không | Không | Không |
| Custom Docker-in-Docker setup | Theo điều kiện Linux Docker self-hosted | Không | Không | Không |
| Host toolchain trực tiếp | Không phải mục tiêu chính | Có | Có | Có |

Bảng mang tính so sánh phương thức thực thi và feature set **Bitbucket Pipelines**, không có nghĩa một Windows host không thể cài Docker cho mục đích khác. **Việc tự cài Docker trên Windows không tự bật Pipelines `services: - docker` cho Windows runner.**

## 16. Mạng nội bộ, proxy và yêu cầu truy cập

### 16.1. Cloud-hosted không tự kết nối private network

Một test cần PostgreSQL nội bộ `10.x.x.x` hoặc license server chỉ có trong doanh nghiệp có thể không chạy trên Cloud-hosted nếu không có đường mạng được phép. Các lựa chọn:

- Dùng service container test thay vì chạm DB production.
- Dựng mock/service thử nghiệm được truy cập an toàn.
- Chọn self-hosted Linux Docker trong mạng kiểm thử đã phân tách.
- Tạo network route/gateway có chính sách rõ, không mở public database tùy tiện.

**Đừng đưa runner có quyền production vào cùng trust zone với mã PR chưa kiểm tra** chỉ để giải quyết lỗi kết nối.

### 16.2. Self-hosted cần đường ra tới Bitbucket

Runner agent phải liên lạc với dịch vụ Bitbucket Cloud để nhận/ghi thông tin build. Nếu host nằm sau proxy/firewall:

- Cấu hình proxy theo hướng dẫn Atlassian.
- Cho phép các host/port cần thiết theo tài liệu chính thức.
- Đừng tắt TLS verification để nhanh chóng qua lỗi chứng chỉ.
- Kiểm tra DNS, outbound HTTPS và hệ thống proxy có làm thay đổi request không.
- Ghi nhận cấu hình mạng thuộc đội sở hữu và có kế hoạch khi Atlassian cập nhật endpoints/IP ranges.

### 16.3. Dùng môi trường thử nghiệm

Một runner có network tới test DB nên dùng credential **chỉ truy cập dữ liệu giả lập**. Không tự suy ra vì runner cùng subnet với production thì nó được phép đọc mọi hệ thống ở đó.

## 17. Bảo mật runner: phân vùng mức tin cậy

### 17.1. Tại sao runner là tài sản nhạy cảm?

Runner thực thi các lệnh do YAML và repository chỉ định. Người sửa được script hoặc dependency có thể ảnh hưởng:

- File trên host.
- Biến môi trường/secrets được cấp.
- Network endpoints mà host truy cập.
- Cached artifacts và state còn lại.
- Package registry hoặc tài nguyên cloud.

**Secured variables che giá trị trong UI theo cơ chế sản phẩm nhưng không làm code đang chạy trở nên đáng tin.** Một script có đủ quyền có thể tìm cách sử dụng hoặc gửi dữ liệu bí mật.

### 17.2. Mô hình trust zones

| Zone | Loại mã | Runner đề xuất | Secret |
| --- | --- | --- | --- |
| Public/PR contribution | Mã chưa review, có thể do bên ngoài gửi | Cloud-hosted Linux Docker hoặc runner cô lập chặt | Không có prod secrets |
| Internal CI | Branch do nhóm kiểm soát, đã có review/quy tắc | Cloud hoặc self-hosted Linux Docker | Chỉ credential thử nghiệm cần thiết |
| Windows/macOS build | Công việc OS-specific | Self-hosted runner chuyên dụng | Chỉ quyền build/signing phù hợp |
| Release signing/deploy | Mã/artifact đã được phê duyệt | Runner riêng, quyền môi trường giới hạn | Short-lived hoặc narrowly scoped credentials |
| Infrastructure operation | Thay đổi hệ thống có tác động cao | Runner quản trị đặc biệt, approval và audit | Không dùng từ PR chưa tin cậy |

### 17.3. Những biện pháp cần có

1. Bảo vệ `bitbucket-pipelines.yml` và các scripts CI bằng PR review/branch restrictions.
2. Giới hạn ai được thay runner settings, labels và deployment permissions.
3. Dùng service account/credential có thể thu hồi, tránh token người dùng cá nhân.
4. Phân tách runner cho PR code và production release.
5. Không tái sử dụng key signing hoặc cloud administrator credential trên runner phổ thông.
6. Giới hạn network egress và access tới internal services.
7. Cập nhật agent, OS, Docker, Git, Java/toolchain theo vòng đời được hỗ trợ.
8. Có log, cảnh báo và quy trình xử lý sự cố runner compromise.
9. Với Shell runner, giảm các side effects giữa builds; cân nhắc tái tạo VM/host hoặc runner ephemeral theo kiến trúc được chấp thuận.
10. Đánh giá PR từ fork và khả năng CI tự động được kích hoạt trước khi cấp quyền.

### 17.4. Không nhầm runner permissions với merge permissions

Runner online và build xanh không tự có nghĩa PR được phép merge. Merge checks, approvals và quyền nhánh vẫn được đánh giá độc lập. Một build job có thể có credential deploy nhưng điều đó **không hợp thức hóa bypass** qua direct push hoặc bỏ qua review.

## 18. Artifacts, caches và tính tương thích giữa hệ điều hành

### 18.1. Không có shared filesystem mặc định

Một step Linux Docker có thể tạo `dist/app.tar.gz`. Step Windows chạy sau đó không tự thấy file nếu không có artifact.

```text
Step A: Linux Docker
  Build dist/app.tar.gz
  Upload shared artifact
        │
        ▼
Step B: Windows PowerShell
  Download shared artifact
  Kiểm tra file
```

### 18.2. Đường dẫn và shell syntax

| Vấn đề | Linux/macOS Bash | Windows PowerShell |
| --- | --- | --- |
| Biến môi trường | `$BITBUCKET_COMMIT` | `$env:BITBUCKET_COMMIT` |
| In giá trị | `echo "$BITBUCKET_COMMIT"` | `Write-Host $env:BITBUCKET_COMMIT` |
| Liệt kê file | `ls -la` | `Get-ChildItem` |
| Kiểm tra file | `test -f path` | `Test-Path path` |
| Path separator trên host | `/` | `\`, PowerShell cũng chấp nhận một số `/` |
| Công cụ package | Cài trong image/host | Cài trên Windows host |

Không copy lệnh Bash `export PATH=...` vào Windows script mà kỳ vọng PowerShell tự hiểu.

### 18.3. Cache theo nền tảng

Cache có thể chứa binary hoặc package biên dịch dành riêng OS/architecture:

- Không dùng chung cache Node native modules giữa Windows và Linux.
- Không trộn thư viện x86_64 với ARM64.
- Phân loại cache theo OS/toolchain và lockfile.
- Không sử dụng cache làm nguồn dữ liệu release có tính xác thực.
- Khi đổi runtime host, cân nhắc clear/rotate cache đúng scope.

### 18.4. Artifact và release provenance

Nếu build Linux tạo artifact, rồi Windows hoặc macOS tiêu thụ, phải kiểm tra:

1. File đúng của **pipeline run và commit SHA** hiện tại.
2. Shared artifact được upload và step sau download.
3. Định dạng file tương thích OS người tiêu thụ.
4. Checksum/signature nếu policy yêu cầu.
5. Không có secret hoặc dữ liệu nhạy cảm trong artifact.
6. Đầu ra production được đưa vào registry có version/digest, không phụ thuộc artifact tạm thời.

## 19. Tài nguyên, queue và tổng chi phí

### 19.1. Hosted build minutes khác chi phí tự quản

Atlassian cho biết các step trên **self-hosted runners không bị tính hosted build minutes** của workspace. Tuy nhiên self-hosted vẫn có chi phí:

- Máy vật lý/VM/cloud host.
- CPU/RAM/disk và network.
- Quản lý licenses, OS, Apple hardware nếu macOS.
- Cập nhật Docker/Java/Git/runner.
- Monitoring và backup/restore chính sách.
- Vận hành security, credentials và xử lý sự cố.

Vì vậy đừng báo "self-hosted là miễn phí". Đúng hơn: **không tính phí hosted build minutes**, nhưng **không miễn chi phí hạ tầng**.

### 19.2. Mức tài nguyên không giống nhau

Với Docker runners, step sizes/capacity phụ thuộc runner version, gói và runtime. Với Shell-based runners, tài liệu so sánh nêu không áp dụng cơ chế hạn chế bộ nhớ container theo `size` tương tự; nguồn lực bị giới hạn bởi **host thực tế**.

Một step dùng `size: 8x` không tạo thêm RAM vật lý trên host Windows/macOS đã quá tải.

### 19.3. Queue khi runner bận

```text
3 steps cần labels [self.hosted, windows, build.windows]
                           │
                           ▼
               Chỉ có 1 Windows runner
                           │
             ┌─────────────┼──────────────┐
             ▼             ▼              ▼
          Running       Queued          Queued
```

Nếu runner offline, job có thể không được xếp lịch thực thi. Kiểm tra số lượng runners, trạng thái online, labels và concurrency policies thay vì liên tục retry một build không có tài nguyên.

### 19.4. Không chọn runner chỉ từ giá mỗi phút

Một quyết định hợp lý phải tính tổng: **thời gian chờ CI, năng lực bảo trì, rủi ro bảo mật, chi phí hạ tầng, khả năng audit và độ tin cậy sản phẩm**. Ví dụ Mac runner có thể đắt hơn Linux nhưng bắt buộc nếu cần Xcode; Linux Shell rẻ hơn việc containerize có thể không bù được rủi ro host contamination.

## 20. Ma trận chọn runner cho dự án thực tế

| Yêu cầu | Lựa chọn ưu tiên | Lý do | Điều phải xác minh |
| --- | --- | --- | --- |
| Node.js lint/unit tests | Cloud Linux Docker | Image/toolchain sẵn, ít vận hành | Quota, image version |
| Java service cần PostgreSQL container | Cloud hoặc self-hosted Linux Docker | Hỗ trợ service containers | Runtime, memory, DB test isolation |
| Build Docker image đặc thù, cần network nội bộ | Self-hosted Linux Docker | Docker + private network | Docker daemon permissions, registry, runner isolation |
| .NET Framework Windows-only | Self-hosted Windows | PowerShell và Windows toolchain | SDK/VS Build Tools, quyền host |
| .NET hiện đại chạy Linux | Cloud Linux Docker | Không cần Windows nếu tương thích | SDK image, native dependencies |
| Xcode iOS archive/test | Self-hosted macOS | Toolchain Apple | Xcode/signing/keychain/architecture |
| Hardware-in-loop trên Linux host | Self-hosted Linux Shell **chuyên dụng** | Truy cập thiết bị/driver | Host isolation, cleanup, rủi ro untrusted code |
| Build ARM64 Linux native | Linux Docker ARM64 nếu hỗ trợ | Kiến trúc CPU cần thiết | Beta status, images, dependencies |
| Kiểm tra PR chưa tin cậy | Cloud Linux Docker hoặc runner cô lập | Giảm quyền tiếp xúc hạ tầng | Secrets, fork constraints, egress |
| Production signing/deploy | Runner/zone chuyên biệt | Kiểm soát credentials | Deployment approval, artifact provenance |
| Dashboard gửi notification đơn giản | Cloud Linux Docker | Không cần host riêng | Credentials và quotas |

**Không có runner “tốt nhất cho mọi job”.** Lựa chọn phải dựa trên điều kiện thực thi thật và mức tin cậy của mã.

## 21. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| `Currently no online runner available that matches the required labels` | Không có runner online mang đủ labels | Runner Settings, `runs-on` | Bật runner đúng scope; sửa labels |
| Linux Shell job bị chọn như Linux Docker | Quên `linux.shell` | `runs-on` | Thêm `self.hosted`, `linux.shell` |
| Windows job không chạy | Thiếu `windows` hoặc host offline | Runner status/labels | Khởi động host/agent, sửa labels |
| macOS build báo `xcodebuild: command not found` | Xcode chưa cài/chưa chọn developer directory | macOS host toolchain | Cài/cấu hình Xcode theo chính sách |
| PowerShell báo lỗi với `export` | Copy lệnh Bash vào Windows | Step script và runner type | Dùng `$env:NAME`, PowerShell syntax |
| Docker service unsupported | Dùng Linux Shell/Windows/macOS | Runner type và YAML services | Chuyển sang Linux Docker hoặc thiết kế service ngoài |
| Pipes không hoạt động | Shell-based runner không hỗ trợ | Runner comparison | Dùng Linux Docker hoặc lệnh tích hợp thay thế |
| Custom image không ảnh hưởng Shell | Shell chạy trên host | Runner type | Cài toolchain trên host hoặc dùng Docker runner |
| Build Linux pass, Windows fail | OS/path/native library khác | OS logs, file paths | Chọn toolchain/cache/artifact theo OS |
| Build trên ARM bị `exec format error` | Image binary sai architecture | `uname -m`, image manifest | Dùng image đúng kiến trúc |
| Self-hosted runner `PENDING` lâu | Runner busy, concurrency hoặc capacity | Queue/runner health | Tăng capacity/giảm job trùng |
| Host Shell bị bẩn sau build | Script tạo side effects ngoài build dir | File/process/service audit | Cleanup/rebuild host, giảm quyền |
| Cache sau đổi runner gây lỗi native module | Cache khác OS/arch/toolchain | Cache keys, runner labels | Phân loại/xóa cache, cài sạch |
| Không tải được artifact trên Windows | Thiếu upload hoặc download/selective setting | Pipeline artifact config | Shared artifact và path đúng |
| Runner không kết nối Bitbucket | DNS/proxy/firewall/TLS/agent lỗi | Runner logs, outbound connectivity | Sửa mạng theo tài liệu |
| Agent version không phù hợp | Toolchain/prerequisites đã thay đổi | Runner version/docs | Nâng agent và prerequisites phù hợp |
| CI xuất hiện status xanh nhưng merge bị chặn | Review/tasks/merge checks khác chưa đạt | PR checks | Xử lý policy, không bypass |
| Self-hosted build dùng secret production trong PR | Trust boundary sai | Variables, deployment permissions, YAML | Cô lập runner, thu hồi secret nếu lộ |

### 21.1. Thứ tự điều tra tối ưu

1. Xác định **pipeline run, step và commit SHA**.
2. Xem step đó có `runs-on` không; nếu có, ghi đầy đủ labels.
3. Mở repository/workspace Runner Settings, kiểm tra **Online** và quyền scope.
4. So labels yêu cầu với labels đăng ký, không đoán qua tên runner.
5. Kiểm tra đúng nền tảng và shell: Docker, Bash, PowerShell.
6. Kiểm tra dependencies/toolchain trên **image hoặc host** tương ứng.
7. Kiểm tra tính năng YAML đang dùng có được runner đó hỗ trợ không.
8. Kiểm tra network/proxy, RAM/disk và concurrency.
9. Đọc runner logs và Bitbucket step logs; lọc bỏ secrets.
10. Xác minh lại bằng **custom pipeline sandbox** trước khi đổi production workflow.

## 22. Bài thực hành lựa chọn runner

### Bài A — Chọn runner từ yêu cầu

Với mỗi tình huống, chọn loại runner và giải thích ít nhất hai tiêu chí:

1. Unit tests Python không cần private network.
2. Java integration test cần PostgreSQL service container.
3. Build .NET Framework chỉ chạy Windows.
4. Archive ứng dụng iOS bằng Xcode.
5. Test với thiết bị Linux USB chuyên dụng.
6. CI từ PR có mã chưa được tin cậy.
7. Build ARM64 native.
8. Đóng gói artifact release với quyền ký.

**Gợi ý:** phân biệt yêu cầu OS thật với mong muốn dùng Docker image; kiểm tra trust boundary, không chỉ phần mềm.

### Bài B — Thử Cloud Linux Docker

Trên repo sandbox, tạo `bitbucket-pipelines.yml`:

```yaml
image: alpine:3.20

pipelines:
  custom:
    cloud-runner-lab:
      - step:
          name: Inspect Cloud environment
          script:
            - uname -a
            - echo "Cloud Linux step"
```

Chạy thủ công từ Pipelines UI, ghi log OS, commit SHA và trạng thái. Không cần tự cài runner.

### Bài C — Thử Linux Shell đúng platform label

Chỉ khi có một Linux Shell runner sandbox đã đăng ký/Online:

```yaml
pipelines:
  custom:
    linux-shell-lab:
      - step:
          name: Inspect a Linux Shell runner
          runs-on:
            - self.hosted
            - linux.shell
            - internal.shell
          script:
            - uname -a
            - git --version
```

Cập nhật custom label theo runner **thật**. Thử quan sát lỗi matching khi label không tồn tại rồi khôi phục đúng cấu hình. Không làm thao tác thay đổi system packages chỉ để chứng minh runner chạy trên host.

### Bài D — Đọc lỗi runner type

Đề bài: step có YAML:

```yaml
runs-on:
  - self.hosted
  - internal.shell
script:
  - bash --version
```

Runner thực có labels `self.hosted`, `linux.shell`, `internal.shell`. Giải thích vì sao cấu hình trên có thể không được scheduler hiểu là Linux Shell; sửa bằng cách thêm `linux.shell` vào `runs-on`.

### Bài E — Nhận diện tính năng không được hỗ trợ

Một team dùng Windows runner nhưng yêu cầu:

```yaml
services:
  - docker
script:
  - pipe: atlassian/some-pipe:1.0.0
```

Hãy giải thích vì sao không phù hợp với Windows Shell runner, rồi chọn một trong hai hướng:

- Đổi bước cần Docker/Pipes sang Linux Docker runner.
- Giữ Windows runner nhưng thay bằng PowerShell/script và dịch vụ test được quản trị riêng nếu sản phẩm cho phép.

Không sửa thành một mẫu giả chạy được chỉ bằng cách thêm `image: node:22`.

### Bài F — So sánh chi phí và mức tin cậy

Nhóm có 20 pipeline runs/ngày, phần lớn test Node.js trên Linux; mỗi quý có một release iOS cần Xcode. Hãy đề xuất:

- Cloud Linux Docker cho test Node.js thông thường.
- Self-hosted macOS chuyên dụng cho release iOS.
- Quy trình phân tách secrets/signing.
- Cách chọn label, cấp quyền deployment và tránh build trùng.
- So sánh tổng chi phí Cloud minutes với vận hành máy Mac riêng.

## 23. Câu hỏi tự đánh giá

1. Bitbucket Cloud và runner chịu trách nhiệm phần nào của pipeline?
2. Vì sao runner là quyết định về OS, toolchain và trust boundary?
3. Khi không khai báo `runs-on` self-hosted, step thường chạy ở đâu?
4. Sự khác biệt cốt lõi giữa Linux Docker và Linux Shell là gì?
5. Vì sao Windows/macOS runner không biến thành Docker step nhờ `image`?
6. Các platform labels của Linux Docker, Linux Shell, Windows và macOS là gì?
7. Tại sao `runs-on` cần `self.hosted`?
8. Khi yêu cầu nhiều labels, scheduler dùng AND hay OR?
9. Custom labels có những quy tắc ký tự nào?
10. Nếu không có runner online khớp labels, kết quả là gì?
11. Nếu runner phù hợp đang bận, step có thể chờ không?
12. Vì sao `linux.shell` không nên bị bỏ khỏi YAML?
13. Khi nào nên ưu tiên Cloud-hosted Linux Docker?
14. Khi nào nên cân nhắc self-hosted Linux Docker?
15. Use case nào cần Windows-native toolchain?
16. Use case nào thường cần macOS và Xcode?
17. Shell runner có hỗ trợ Pipelines service containers không?
18. Pipelines Pipes có được hỗ trợ trên Windows/Linux Shell/macOS không?
19. Windows step nên dùng `$env:VAR` hay `$VAR`?
20. Vì sao trạng thái host Shell có thể gây build không ổn định?
21. Vì sao cache nên được phân tách theo OS/architecture?
22. Khi nào ARM64 runner là lựa chọn cần thiết?
23. Repo runner và workspace runner khác nhau ở phạm vi nào?
24. Tại sao self-hosted không có hosted build minutes không có nghĩa miễn phí?
25. Vì sao không chạy PR chưa tin cậy trên runner có production secrets?
26. Một build xanh có thay merge checks hoặc reviewer không?
27. Khi step không tải được artifact từ OS khác, cần kiểm tra gì?
28. Làm sao phân biệt lỗi runner offline với lỗi toolchain?
29. Quy trình kiểm tra runner version/prerequisites nên dựa vào nguồn nào?
30. Những tiêu chí nào phải được phê duyệt trước khi dùng runner để deploy?

**Tiêu chí đạt:** Người học lập được bảng quyết định runner cho ít nhất bốn tình huống OS/toolchain; giải thích chính xác Docker khác Shell; viết được `runs-on` cho Linux Docker, Linux Shell, Windows, macOS; mô tả được tác động tới security, networking, artifacts, chi phí và troubleshooting.

## 24. Checklist triển khai runner thực tế

### Trước khi chọn

- [ ] Đã mô tả toolchain, OS và CPU architecture bắt buộc.
- [ ] Đã phân biệt nhu cầu container với nhu cầu chạy trực tiếp host.
- [ ] Đã kiểm tra Pipes, service containers, image/runner support.
- [ ] Đã biết có cần private network, thiết bị, license server không.
- [ ] Đã đánh giá nguồn mã PR và quyền secrets có thể bị lộ.
- [ ] Đã tính hosted minutes lẫn tổng chi phí self-hosted.
- [ ] Đã xác định owner bảo trì OS, agent và toolchain.

### Khi đăng ký

- [ ] Chọn scope repository/workspace đúng nhu cầu.
- [ ] Runner được tạo ở đúng System and architecture.
- [ ] Host đáp ứng prerequisites và được bảo vệ theo chính sách.
- [ ] Registration token/lệnh khởi động không bị công khai.
- [ ] Labels đúng platform và custom labels hợp lệ.
- [ ] Runner Online, logs và monitoring hoạt động.
- [ ] Không chạy agent với đặc quyền host cao không cần thiết.
- [ ] Network/proxy/TLS đã được kiểm tra.
- [ ] Có kế hoạch cập nhật/rotate credential khi host thay đổi.

### Khi viết YAML

- [ ] `self.hosted` có trong `runs-on` của self-hosted step.
- [ ] Platform label có mặt: `linux`, `linux.shell`, `windows`, `macos` hoặc loại hỗ trợ.
- [ ] Custom labels có tồn tại trên runner được phép dùng.
- [ ] Chỉ dùng `image`, services/Pipes trong môi trường được hỗ trợ.
- [ ] Shell syntax đúng Bash hoặc PowerShell.
- [ ] File artifacts và caches không bị giả định là shared filesystem.
- [ ] Không expose secrets cho PR chưa tin cậy.
- [ ] `bitbucket-pipelines.yml` được review và branch bảo vệ được áp dụng.

### Sau khi triển khai

- [ ] Đã chạy custom pipeline kiểm tra OS, runner và toolchain.
- [ ] Đã kiểm chứng runner matching/queue behavior.
- [ ] Đã kiểm tra logs không chứa secrets.
- [ ] Có cảnh báo offline/capacity và runbook xử lý.
- [ ] Có thể phục hồi host/runner mà không mất credentials không cần thiết.
- [ ] Build status được đối chiếu với commit SHA hiện tại.
- [ ] Merge checks và deployment permissions độc lập được kiểm tra.
- [ ] Các kết luận về bảo mật và chi phí có người chịu trách nhiệm.

## 25. Tài liệu tham khảo chính thức

Nguồn **Bitbucket Cloud** của Atlassian, không nhầm với Bitbucket Data Center/Server:

- [Runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Bitbucket Runners Comparison — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/)
- [Adding a new runner in Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/)
- [Configure your runner in bitbucket-pipelines.yml — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Set up runners for Linux Docker — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/)
- [Set up runners for Linux Shell — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/)
- [Set up runners for Windows — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/)
- [Set up runners for macOS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/)
- [Configure a runner to use a proxy — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/)
- [Runner concurrency and step queue — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/)
- [Logging in self-hosted runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-logging-in-self-hosted-runners/)
- [Runner label mismatch troubleshooting — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/)
- [Docker feature unsupported on Shell runners — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-the-docker-feature-is-not-supported-on-this-self/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Docker security documentation](https://docs.docker.com/engine/security/)

**Ghi nhớ:** Hãy **chọn runner theo OS/toolchain thật sự, nhu cầu Docker, đặc điểm mạng và mức độ tin cậy**. Cloud Linux Docker phù hợp phần lớn CI thông thường. Linux Docker self-hosted có tính năng container trên hạ tầng riêng. Linux Shell, Windows và macOS chạy trực tiếp trên host nên cần kiểm soát trạng thái và quyền chặt chẽ hơn. Cấu hình `runs-on` phải có đúng `self.hosted` và platform label; bảo vệ runner/credential, xác minh artifacts, build status và merge checks trước khi coi pipeline là một bước của quy trình phát hành an toàn.
