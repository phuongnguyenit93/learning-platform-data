# Phân biệt môi trường chạy do Atlassian cung cấp và self-hosted runner

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, một nhóm phát triển có thể dùng Bitbucket Pipelines để biên dịch ứng dụng, chạy unit test, phân tích mã và chuẩn bị phát hành từ branch hoặc pull request (PR). **Một pipeline được định nghĩa trên Bitbucket nhưng từng step phải được thực thi ở đâu đó**. Hai lựa chọn chính là **môi trường chạy do Atlassian cung cấp (cloud-hosted)** và **self-hosted runner trên hạ tầng của tổ chức**.

Bài thuộc chương **Runner** trong module cộng tác Bitbucket Cloud. Sau khi học, bạn có thể:

- Phân biệt **Bitbucket Pipelines**, **pipeline step**, **cloud-hosted execution environment** và **self-hosted runner**.
- Giải thích môi trường cloud-hosted được quản lý khác thế nào với máy/VM do doanh nghiệp tự quản lý.
- Nhận diện các kiểu self-hosted: **Linux Docker, Linux Shell, Windows và macOS**, cùng những giới hạn khác nhau.
- So sánh tính cô lập, tài nguyên, mạng nội bộ, build minutes, chi phí vận hành và trách nhiệm bảo mật.
- Viết `bitbucket-pipelines.yml` chọn cloud hoặc self-hosted bằng thuộc tính **`runs-on`** và runner labels.
- Phân biệt **repository runner** với **workspace runner** và biết cách đăng ký runner trên Bitbucket Cloud.
- Xác định bước nào cần đặt trên cloud và bước nào thực sự cần mạng/hardware nội bộ.
- Xử lý tình huống không tìm thấy runner, runner offline, job chờ lâu, không có Docker hoặc thiếu công cụ.
- Đặt ranh giới quyền an toàn khi CI chạy mã từ PR, sử dụng secured variables, cache, artifacts và merge checks.

> **Phạm vi:** **Bitbucket Cloud Pipelines**. Ví dụ workspace/repository và lệnh chỉ có tác dụng minh họa. Không tự cài runner trên máy production, thay đổi firewall, nối mạng nội bộ hay chạy script PR không tin cậy với đặc quyền cao khi chưa được người quản trị phê duyệt. Các giá trị version/giới hạn/quyền trong tài liệu Atlassian có thể đổi theo thời điểm, gói dịch vụ và runner version.

## 2. Runner là gì? Phân biệt nền tảng điều phối với nơi chạy lệnh

**Bitbucket Pipelines** là hệ thống CI/CD gắn với repository Bitbucket Cloud. File `bitbucket-pipelines.yml` tại gốc repository mô tả pipeline được kích hoạt khi nào và mỗi step thực thi script gì.

Một **runner** là thành phần hoặc tài nguyên chịu trách nhiệm **chạy step** được Bitbucket điều phối. Với cách chạy mặc định, Atlassian quản lý tài nguyên thực thi ở cloud. Với self-hosted runner, tổ chức tự bố trí máy chạy tác vụ, cài tác nhân runner và cho phép nó kết nối Bitbucket để nhận step phù hợp.

```text
Developer push commit / tạo pull request
                    |
                    v
         Repository Bitbucket Cloud
           bitbucket-pipelines.yml
                    |
           Chọn pipeline / step
                    |
        +-----------+------------+
        |                        |
   Không có runs-on         Có runs-on:
      tự quản lý            self.hosted + labels
        |                        |
        v                        v
 Atlassian-hosted            Self-hosted runner
 Linux Docker                trên máy/VM doanh nghiệp
        |                        |
        |                 +------+-------+
        |                 |              |
    Container CI       Linux Docker   Shell host
        |                 |          Linux/Windows/macOS
        +-----------------+--------------+
                          |
                       CI logs
                    step status / test
                    artifacts / caches
                          |
                          v
               Bitbucket Pipelines UI
               PR Builds / merge checks
```

**Điều không đổi khi chọn runner:** Repository vẫn ở Bitbucket Cloud, file YAML vẫn quyết định script/trigger, Pipelines vẫn thể hiện trạng thái build theo commit để reviewer xem. Điều thay đổi là **step thực sự chạy trên hạ tầng nào**, nền tảng chạy lệnh, quyền truy cập mạng, hệ điều hành và ai vận hành môi trường.

**Không nhầm:** Runner không phải Git repository, cũng không phải webhook. Webhook gửi sự kiện HTTP sang ứng dụng khác; runner thực thi **Bitbucket Pipelines step** theo cấu hình. Runner cũng không thay thế quyền repository, branch permissions hoặc merge checks.

## 3. Môi trường do Atlassian cung cấp: mặc định khi không khai báo `runs-on`

### 3.1. Luồng hoạt động

Với Linux Docker cloud-hosted Pipelines thông thường:

1. Người phát triển push commit vào branch hoặc mở/cập nhật PR.
2. Bitbucket chọn pipeline theo `default`, `branches` hoặc `pull-requests`.
3. Với step **không có `runs-on`**, Bitbucket cấp tài nguyên thực thi trên hạ tầng Atlassian.
4. Step sử dụng Docker image được cấu hình trong `image` hoặc image mặc định phù hợp.
5. Mã được clone vào môi trường build; shell chạy `script`.
6. Bitbucket thu thập logs/status, caches/artifacts theo YAML rồi giải phóng môi trường step.

Điều này phù hợp với dự án dùng Java/Maven, Gradle, Node.js, Python, lint và unit test mà các dependencies có thể tải từ những nguồn mạng được môi trường cloud cho phép.

### 3.2. Ví dụ pipeline cloud-hosted

Ví dụ `bitbucket-pipelines.yml` cho dự án Maven có `pom.xml` ở root:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Maven test on Atlassian infrastructure
        caches:
          - maven
        script:
          - java -version
          - mvn -version
          - mvn -B -ntp clean verify
        artifacts:
          - "target/surefire-reports/**"
```

Vì step **không có `runs-on`**, nó được lập lịch trên hạ tầng Atlassian theo mô hình cloud-hosted thông thường. Tag image chỉ là **ví dụ** và cần kiểm tra tag còn được registry cung cấp, JDK 21 tương thích dự án và Maven plugins có thực sự chạy test mong muốn.

Đối với branch/PR, Bitbucket thể hiện kết quả **SUCCESSFUL/FAILED/đang chạy** của commit. Step xanh chỉ chứng minh những lệnh đã cấu hình hoàn thành, không đồng nghĩa test đầy đủ, bảo mật đạt chuẩn hoặc được phép merge.

### 3.3. Điểm mạnh và giới hạn

**Ưu điểm:**

- Không cần tự mua/cài/giám sát host runner và Docker daemon.
- Dễ dùng, hợp với nhiều repository có cùng công cụ build phổ biến.
- Mỗi Docker step có môi trường tách biệt theo cơ chế Atlassian quản lý.
- Có hỗ trợ các tính năng Pipelines Docker như **service containers**, **Pipes**, **artifacts** và **caches** theo điều kiện tài liệu.
- Phù hợp với build PR cần chạy sớm mà không cần kết nối tới dịch vụ private.

**Cần cân nhắc:**

- Sử dụng **build minutes** từ gói/dịch vụ tương ứng; mức tính có thể phụ thuộc step size và chính sách billing hiện hành.
- Tài nguyên và thời gian step bị giới hạn theo gói/cấu hình Atlassian.
- Build phải truy cập được dependencies qua mạng khả dụng; **không tự vào được mạng riêng** hoặc database nội bộ chỉ vì repository Bitbucket có quyền đọc.
- Môi trường được Atlassian quản lý nên không có toàn quyền cấu hình host, phần cứng hoặc network policy của hạ tầng đó.
- Job cần macOS/Xcode, Windows PowerShell hoặc một thiết bị phần cứng riêng thường phải chọn cơ chế runner khác.

**Không nên kết luận** “cloud-hosted luôn kém an toàn”. Với bài test từ PR không tin cậy, môi trường cô lập và giới hạn secret phù hợp có thể tốt hơn việc chạy trực tiếp trên máy nội bộ mang nhiều đặc quyền.

## 4. Self-hosted runner: Bitbucket điều phối, tổ chức vận hành máy chạy

Với **self-hosted runner**, nhóm cài runner agent trên một host Linux, Windows hoặc macOS do mình quản trị. Runner đăng ký với repository/workspace Bitbucket và nhận những step mà nhãn `runs-on` khớp.

Lợi ích thường thấy:

- Build có thể tiếp cận **private package registry**, service kiểm thử nội bộ hoặc tài nguyên mạng chỉ tổ chức truy cập được, khi policy/network cho phép.
- Có thể dùng **Windows/macOS**, thiết bị/SDK đặc thù hoặc nhiều CPU/RAM/disk trên máy được cấp.
- Kiểm soát host OS, phiên bản toolchain, network routing, proxy, storage và lịch bảo trì.
- Theo tài liệu Bitbucket Cloud, **self-hosted build minutes không bị trừ vào build minutes của Pipelines cloud**. Tuy vậy vẫn có chi phí **máy, điện, lưu trữ, nhân sự vận hành, an toàn thông tin**, và những tính năng **Premium runners/concurrency** có thể phát sinh phí riêng theo cấu hình/billing.

Trách nhiệm đi kèm:

- Cung cấp, cập nhật và vá lỗi runner agent, hệ điều hành, Docker và các công cụ build.
- Bảo vệ credentials đăng ký runner, secrets CI, dữ liệu checkout, artifacts và logs.
- Cấu hình network/proxy/registry đúng mức cần thiết.
- Giám sát runner **online/offline**, dung lượng đĩa, RAM, thời gian chờ và job lỗi.
- Đảm bảo runner không cho mã PR không tin cậy tiếp cận tài nguyên nội bộ/production trái phép.

**Self-hosted không có nghĩa “Bitbucket tự cài runner giúp doanh nghiệp”**. Atlassian cung cấp phần mềm, tài liệu và cơ chế lập lịch; tổ chức chịu trách nhiệm cho host, kết nối và an toàn của mã được chạy trên host đó.

## 5. Các kiểu self-hosted runner không giống nhau

Atlassian công bố nhiều nền tảng self-hosted. Điểm khác biệt quan trọng nhất là **Linux Docker có môi trường build theo container**, còn **Linux Shell / Windows / macOS** thực thi lệnh trực tiếp trên host qua shell tương ứng.

| Loại | Nơi chạy script | Tình huống phù hợp | Hạn chế cần nhớ |
| --- | --- | --- | --- |
| **Linux Docker** (x64) | Docker build container trên host Linux doanh nghiệp | Build/test Linux trong container, registry/mạng nội bộ có kiểm soát | Cần Docker/host đủ tài nguyên; không mặc nhiên đọc được file host. |
| **Linux Docker ARM64** | Docker container trên host ARM tương thích | Kiểm tra ứng dụng ARM, build container ARM | Kiểm tra hỗ trợ kiến trúc, image và trạng thái beta/GA hiện hành. |
| **Linux Shell** | **Bash trực tiếp trên Linux host** | Toolchain có sẵn, cần truy cập host/thiết bị chuyên dụng | Không có cô lập container cho từng step; không hỗ trợ Pipelines Pipes/service containers như Linux Docker. |
| **Windows** | **PowerShell trên Windows host** | Build .NET/Windows-only tools hoặc phần mềm yêu cầu Windows | Không dùng Linux Docker image, không có Pipes/service containers. |
| **macOS** | **Shell trên macOS host** | Toolchain macOS/Xcode/codesign được cấp quyền | Host chia sẻ giữa các job; quản lý SDK, signing material và cleanup. |

Tài liệu so sánh Runner của Atlassian (cập nhật ngày **3/11/2026**) nêu **Pipes, service containers và Bitbucket Pipelines SSH keys** được hỗ trợ trên mô hình Docker, **không** trên các runner shell. Cache và artifacts có hỗ trợ nhưng các loại cache phụ thuộc hệ điều hành có thể không dùng chung được. Những khả năng phát triển mới cần tra cứu phiên bản runtime thực tế.

### 5.1. Linux Docker: mức cô lập tương đối

Linux Docker self-hosted dùng Docker để chạy step theo `image`. Đa phần hành vi quen thuộc từ cloud Docker như `services`, `caches`, `artifacts` và `pipe` vẫn có thể áp dụng khi cấu hình đúng và runner/runtime hỗ trợ.

Tuy nhiên:

- Docker engine nằm trên máy doanh nghiệp; người quản trị phải duy trì và bảo vệ host.
- **Build container không tự nhìn thấy mọi file host**: truy cập host mounts là năng lực cần được xem xét riêng; một số tính năng nâng cao có thể cho mount volume khi được bật theo gói/version.
- Docker socket hoặc cấu hình container đặc quyền có thể cho khả năng tác động sâu lên host; không cấp cho untrusted PR.
- Runner host có thể chứa logs, cache và image đã tải; cần chính sách dọn dẹp an toàn, không xóa nhầm dữ liệu của job khác.

### 5.2. Linux Shell, Windows và macOS: chạy trực tiếp

Với shell runner, script dùng trực tiếp môi trường host:

- **Linux Shell:** dùng Bash; phải có JDK/Gradle/Maven/Git hoặc công cụ phù hợp **đã cài trên host**.
- **Windows:** dùng PowerShell; lệnh shell Linux như `apt` hoặc `chmod` không thể bê nguyên.
- **macOS:** dùng shell trên macOS; toolchain Xcode và quyền code signing cần quản lý trên host.

Những thay đổi ngoài thư mục build, ví dụ cài package toàn hệ thống, tạo tài khoản, sửa PATH hoặc giữ process chạy nền, **có thể ảnh hưởng các step/lượt build tiếp theo**. Bitbucket có thể dọn thư mục làm việc theo cơ chế runner nhưng không thể xem host shell là VM mới hoàn toàn mỗi lần.

**Vì vậy:** Với build từ mã không tin cậy, shell runner có rủi ro cao hơn Docker container; ưu tiên máy cô lập/ephemeral, tài khoản không đặc quyền, runner dành riêng theo nhóm tin cậy và kiểm soát đầu vào PR.

## 6. Bảng so sánh cloud-hosted và self-hosted theo tiêu chí thực tế

| Tiêu chí | Atlassian-hosted | Self-hosted |
| --- | --- | --- |
| **Ai cung cấp compute?** | Atlassian | Tổ chức tự cấp host/VM/máy vật lý |
| **Ai cập nhật host?** | Atlassian vận hành tài nguyên nền | Nhóm vận hành OS, agent, runtime và dependencies |
| **Kiểu chạy phổ biến** | Linux Docker | Linux Docker, Linux Shell, Windows, macOS |
| **Chọn bằng YAML** | Step không khai báo `runs-on` | Step có `runs-on` khớp labels |
| **Truy cập mạng nội bộ** | Không mặc nhiên; cần thiết kế kết nối an toàn riêng | Có thể nếu host/network policy cho phép |
| **Cô lập bước chạy** | Container quản lý bởi Atlassian | Container trên Linux Docker; shell chạy trực tiếp trên host |
| **Pipes/service containers** | Có theo hỗ trợ của Docker Pipelines | Có với Linux Docker; thường **không** với shell runner |
| **Build minutes** | Tiêu thụ build minutes theo gói và step size | Không tiêu thụ build minutes theo tài liệu runner |
| **Chi phí khác** | Có thể phải mua thêm build minutes/tier | Host, storage, monitoring, nhân sự; tùy chọn Premium runners/concurrency có thể tính phí |
| **Mở rộng năng lực** | Do Atlassian lập lịch/quản lý, theo quotas | Tổ chức tăng số máy/runner; vẫn theo giới hạn queue/scheduler |
| **Hardware đặc thù** | Giới hạn theo cloud image/runtime | Có thể dùng host có SDK, GPU, thiết bị hoặc kiến trúc đặc thù nếu runner hỗ trợ |
| **Trách nhiệm secrets** | Vẫn phải bảo mật token của pipeline | Vừa phải bảo mật token **vừa** bảo vệ host và credentials runner |
| **Khả năng tái lập** | Docker image và config chuẩn hóa | Tốt khi Linux Docker pin image; shell cần quản trị toolchain chặt chẽ |

### 6.1. Không so giá chỉ bằng build minutes

Ví dụ nhóm có 20 repository cùng chạy test. Cloud build minutes có thể tăng nhanh khi mỗi PR chạy nhiều job. Self-hosted không tính những minutes đó vào build-minute quota, nhưng nếu mua hai máy chạy 24/7, duy trì Docker, vá lỗi, backup logs và giám sát bảo mật, **tổng chi phí có thể vẫn cao**.

Tính toán nên xét **TCO (total cost of ownership)**:

```text
TCO cloud-hosted
  = phí gói + build minutes vượt định mức + chi phí tích hợp/quản trị

TCO self-hosted
  = compute + lưu trữ + mạng + điện/năng lượng + vận hành
    + giám sát/bảo mật + khả năng phí Premium runner/concurrency
```

Không gán một số tiền cố định nếu chưa kiểm tra giá Bitbucket hiện hành, gói dịch vụ, concurrency và sử dụng thật. **Premium runners** là một phạm trù tính năng/billing cần tách riêng khỏi khái niệm “tự vận hành host”.

### 6.2. Không so bảo mật chỉ bằng vị trí máy chủ

“Dữ liệu ở mạng nội bộ” chưa đủ để gọi self-hosted an toàn hơn. Nếu mã từ fork/PR bên ngoài được chạy bằng quyền của user có thể đọc private key hoặc deploy production, đặt runner trong mạng công ty có thể tăng rủi ro.

Ngược lại, cloud-hosted có thể không vào được internal test DB hoặc hardware. Chọn môi trường dựa trên **danh tính, dữ liệu được xử lý, quyền cần dùng và mức cô lập** chứ không chỉ nhãn cloud/on-premises.

## 7. Cách Bitbucket chọn runner bằng `runs-on` và labels

Bitbucket Cloud sử dụng thuộc tính **`runs-on` ở cấp `step`** để yêu cầu runner có **tất cả nhãn** được liệt kê. Khi **không có `runs-on`**, step chạy trên hạ tầng Atlassian theo cách cloud-hosted thông thường.

Các labels mặc định thường gặp:

| Label | Ý nghĩa |
| --- | --- |
| `self.hosted` | Yêu cầu step chạy trên **self-hosted runner** |
| `linux` | Linux Docker runner x64 |
| `linux.arm64` | Linux Docker ARM64 runner |
| `linux.shell` | Linux Shell runner |
| `windows` | Windows runner |
| `macos` | macOS runner |
| `ci.private` / `jdk21` | **Custom label minh họa** do admin gán cho runner phù hợp |

Khi tạo runner, Bitbucket thêm label phù hợp nền tảng. Custom labels được quản trị trong giao diện; ví dụ `ci.private` **không** tự tạo mạng riêng hoặc phân quyền truy cập. Nhãn chỉ giúp **lập lịch**, không phải ACL bảo mật.

### 7.1. Cloud-hosted step — không có `runs-on`

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Unit tests on Atlassian cloud
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify
```

### 7.2. Linux Docker self-hosted — có `self.hosted` và `linux`

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  custom:
    verify-on-internal-runner:
      - step:
          name: Maven checks on Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - ci.private
          caches:
            - maven
          script:
            - java -version
            - mvn -B -ntp clean verify
```

Cấu hình này yêu cầu **runner online có đồng thời cả ba labels** `self.hosted`, `linux` và `ci.private`. Nếu chưa có custom label `ci.private` trên runner, step sẽ không tự chuyển sang cloud hoặc một runner tùy ý.

Ví dụ dùng **custom pipeline** để tránh tự động chạy script trên máy nội bộ mỗi khi có PR. Người dùng chỉ nên chạy khi được phép và runner đã được kiểm tra an toàn.

### 7.3. Linux Shell — nhãn khác Linux Docker, không dùng `image` để cài JDK

```yaml
pipelines:
  custom:
    verify-on-linux-shell:
      - step:
          name: Check host Java toolchain
          runs-on:
            - self.hosted
            - linux.shell
          script:
            - java -version
            - git --version
            - echo "Running on Linux Shell host"
```

Runner Linux Shell chạy trực tiếp trên host. `java` và `git` phải **có sẵn trên host**; chỉ thêm `image: maven:...` không biến Linux Shell step thành Docker container.

### 7.4. Windows runner và macOS runner

Windows sử dụng PowerShell:

```yaml
pipelines:
  custom:
    inspect-windows:
      - step:
          name: Inspect Windows host
          runs-on:
            - self.hosted
            - windows
          script:
            - Write-Output "Windows runner step"
            - Write-Output $env:COMPUTERNAME
```

macOS sử dụng shell của host:

```yaml
pipelines:
  custom:
    inspect-macos:
      - step:
          name: Inspect macOS host
          runs-on:
            - self.hosted
            - macos
          script:
            - sw_vers
            - xcodebuild -version
```

Ví dụ macOS giả định **Xcode command-line tools** đã được cài và sử dụng hợp lệ; nếu chưa có, lệnh cuối sẽ thất bại. Không dùng các ví dụ này để thực hiện deploy, codesign hoặc truy cập keychain sản xuất.

### 7.5. Một pipeline có thể dùng cả hai môi trường

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  custom:
    mixed-environments:
      - step:
          name: Public unit tests on Atlassian cloud
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
          artifacts:
            - "target/*.jar"

      - step:
          name: Inspect artifact on internal Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - ci.private
          script:
            - ls -la target
            - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"
```

**Ý nghĩa:** `runs-on` ở **từng step**, không tự áp dụng cho toàn bộ pipeline. Step thứ nhất chạy cloud-hosted; step thứ hai chạy self-hosted. File JAR chỉ có thể dùng ở step sau nếu step trước xuất bản **artifacts** đúng đường dẫn.

Với dự án Maven multi-module, artifact có thể nằm ở `service/target/*.jar`; không giữ nguyên `target/*.jar` nếu nó không tồn tại. Step tiếp theo không thể dựa vào filesystem của container trước.

## 8. Repository runner và workspace runner khác nhau thế nào?

### 8.1. Repository runner

**Repository runner** được quản lý tại repository và phục vụ step của repository đó theo scope/labels hợp lệ. Đây thường là lựa chọn dễ giới hạn rủi ro trong giai đoạn thử nghiệm:

- Chỉ một repository được giao sử dụng runner.
- Tài nguyên ít bị cạnh tranh bởi các nhóm không liên quan.
- Dễ liên kết sự cố runner với repository/số bước chạy cụ thể.
- Có thể áp dụng quyền và kiểm toán theo phạm vi nhỏ.

Đường dẫn UI thường dùng:

**Repository → More actions (…) → Settings → Pipelines → Runners → Add runner**.

### 8.2. Workspace runner

**Workspace runner** được cấu hình ở **Workspace settings → Pipelines → Workspace runners** và có thể được chia sẻ cho nhiều repository trong workspace theo cơ chế phân quyền/labels tương ứng.

Ưu điểm: dùng chung máy build, cân bằng tải, dễ duy trì một bộ image/toolchain. Rủi ro: một runner nhận code từ **nhiều repository hoặc nhóm tin cậy khác nhau**, dẫn tới phạm vi ảnh hưởng và yêu cầu cô lập cao hơn.

**Lưu ý bảo mật:** Dùng workspace runner không có nghĩa mọi repository đều nên chạy job có quyền production. Cần phân tách runner groups/labels, tài khoản hệ điều hành, mạng, quyền đọc secrets và cơ chế phê duyệt deployment.

| Câu hỏi | Repository runner | Workspace runner |
| --- | --- | --- |
| Phạm vi | Một repository | Nhiều repository trong workspace |
| Vị trí quản lý | Repository settings | Workspace settings |
| Ai thường chọn? | Nhóm nhỏ hoặc repo nhạy cảm cần cô lập | Tổ chức có nhiều repository với toolchain chung |
| Rủi ro chia sẻ host | Giới hạn trong scope repo (vẫn có nhiều branch/PR) | Có thể trộn tác vụ nhiều nhóm nếu không phân loại |
| Điều cần kiểm soát | Quyền repo, secrets, labels, host | Thêm nhóm repo, phân quyền, fairness, cô lập và auditing |

## 9. Đăng ký runner: quy trình quản trị an toàn

### 9.1. Chuẩn bị trước khi thêm runner

Quản trị viên nên xác minh:

1. **Mục tiêu**: Vì sao cloud không phù hợp? Private network, toolchain hệ điều hành, hardware hay vấn đề capacity?
2. **Phạm vi**: Chỉ một repository hay nhiều repo cần dùng chung?
3. **Kiểu runtime**: Linux Docker, Linux Shell, Windows hay macOS.
4. **Host**: OS/kiến trúc được hỗ trợ, RAM/disk/CPU, Docker (nếu Linux Docker), account/permissions.
5. **Network**: Máy có thể kết nối tới dịch vụ Bitbucket qua HTTPS, image registry/registry phụ thuộc và endpoint nội bộ cần thiết.
6. **Security**: Ai có quyền push code được chạy, secrets nào có thể có mặt, dữ liệu/log lưu ở đâu?
7. **Vận hành**: Ai cập nhật runner agent, giám sát offline, xử lý queue và khôi phục host?
8. **Chi phí**: Compute/VM, storage, network, runner Premium/concurrency nếu áp dụng.

Ví dụ tài liệu Atlassian hiện nêu **host Linux Docker x64 tối thiểu khoảng 8 GB RAM** và **Docker 19.03+**, cùng bộ yêu cầu cho các shell runner. **Đây là yêu cầu host**, không phải lượng RAM mặc định của một step và không thay thế bảng điều kiện/version mới nhất.

### 9.2. Tạo runner trong giao diện

Các bước khái quát:

1. Mở đúng **Repository settings → Pipelines → Runners** hoặc **Workspace settings → Pipelines → Workspace runners**.
2. Chọn **Add runner**.
3. Chọn **System and architecture** đúng host (ví dụ Linux Docker x64 hoặc Linux Shell).
4. Đặt tên runner có ý nghĩa, ví dụ `ci-linux-docker-lab`.
5. Thêm custom label nếu cần, ví dụ `ci.private`, với nhãn đúng chính sách đặt tên.
6. Chọn **Next** để xem lệnh cài/khởi động do chính Bitbucket cung cấp.
7. **Chỉ chạy lệnh đó trên host được cấp phép**. Nó có thể chứa runner UUID và OAuth/registration credentials; **không sao chép lên PR, log công khai, bài học, ticket hoặc chat không được phép**.
8. Hoàn tất wizard, khởi động runner và xác nhận trạng thái **online** trong giao diện.
9. Chỉ sau khi online mới đưa `runs-on` vào YAML của repository/branch thử nghiệm.
10. Ghi quy trình rotate credentials và cập nhật runner agent theo hướng dẫn tổ chức.

**Tại sao bài không đưa một lệnh `docker run` “điền token vào chỗ trống”?** Atlassian tạo **lệnh cấu hình cụ thể** theo runner/host, chứa danh tính và credentials không được công khai. Dùng lệnh chính thức từ wizard, không lấy UUID/OAuth secret từ ví dụ mạng hoặc đồng nghiệp.

### 9.3. Môi trường Linux Docker và Linux Shell được chuẩn bị khác nhau

**Linux Docker:**
- Cần Docker engine trên host, tải runner image Atlassian và chạy runner container theo lệnh wizard.
- Build step dùng image, như `maven:3.9-eclipse-temurin-21`.
- Cần đảm bảo Docker socket/container runtime không bị mã PR sử dụng quá quyền.

**Linux Shell:**
- Cần hệ điều hành, Git, Bash và Java runtime theo phiên bản **runner agent** hiện hành.
- Bài build Java riêng có thể cần một **JDK khác** (ví dụ JDK 21) trên host: **JDK để runner agent hoạt động không nhất thiết là JDK để compile dự án**.
- Runner script/agent chạy trực tiếp trên host, có thể được vận hành dạng service theo tài liệu Atlassian.
- Không mong `services: - docker` hay `pipe: ...` hoạt động như trong Linux Docker Pipelines.

Nếu là Windows/macOS, làm theo trang cài đặt riêng của Atlassian; không tự chuyển lệnh Linux sang PowerShell mà bỏ qua khác biệt environment.

## 10. Network, permissions và cô lập bảo mật

### 10.1. Self-hosted kết nối private network nhưng không tự được cấp quyền

Ví dụ nhóm cần tải Maven dependency từ registry nội bộ `registry.corp.example`. Cloud-hosted có thể không route tới registry này. Một Linux Docker runner nằm trong mạng doanh nghiệp **có thể** truy cập registry nếu firewall, DNS, proxy, TLS và credential đều cho phép.

Nhưng **ở trong mạng nội bộ ≠ được cấp quyền registry**. Build vẫn cần xác thực đúng, scope tối thiểu và không lưu password trong mã hoặc cache. Nếu traffic phải qua proxy, cấu hình proxy cho runner/host/Docker theo hướng dẫn loại runner đang dùng.

### 10.2. Code PR là đầu vào có thể không tin cậy

`bitbucket-pipelines.yml`, `pom.xml`, `build.gradle`, shell scripts và dependencies có thể thực thi lệnh. Nếu một người có quyền sửa branch/PR làm thay đổi script rồi Pipeline chạy trên self-hosted host có quyền nội bộ, mã đó có thể đọc env vars, gọi mạng hoặc ghi file trong quyền process.

Rủi ro đặc biệt cao với:
- Fork/PR từ nguồn không được tin cậy.
- Shell runner dùng chung cho nhiều repository.
- Runner có Docker socket, đặc quyền admin/root hoặc private deployment credentials.
- Host nằm cùng mạng với database, hệ thống sản xuất hoặc secret manager.
- Các bước tự động triển khai chạy chỉ vì có push trên branch bất kỳ.

**Biện pháp phòng ngừa:**

1. Tách **runner CI thường** khỏi **runner deployment đặc quyền**.
2. Chỉ cho phép pipeline/branch được phê duyệt dùng runners có quyền nội bộ; review `bitbucket-pipelines.yml` như mã nguồn.
3. Dùng **repository/branch permissions**, **PR approvals** và **merge checks** để bảo vệ cấu hình trên nhánh đích.
4. Dùng **deployment permissions** để hạn chế môi trường phát hành; không coi custom label là permission enforcement.
5. Giữ runner host ở phân đoạn mạng tối thiểu, hạn chế truy cập database và secrets.
6. Với shell runner, tạo user ít quyền, cô lập máy và dọn dẹp state; lý tưởng dùng host ngắn hạn nếu quy trình cho phép.
7. Kiểm tra image tag/digest và dependencies, vá OS/Docker/runner định kỳ.
8. Log đúng những gì cần kiểm toán mà không lộ token hoặc dữ liệu khách hàng.

### 10.3. Secrets vẫn phải được quản lý riêng

Các cấp biến Pipelines thông dụng là workspace, repository và deployment. Khi có giá trị nhạy cảm, dùng **secured variables** hoặc secret manager được tổ chức hỗ trợ. Tránh:

- Commit API token, SSH private key, mật khẩu, certificate vào repository.
- In toàn bộ `env` hoặc bật shell tracing `set -x` khi có secrets.
- Truyền production token vào job test PR từ nguồn không tin cậy.
- Đặt secret trong `image` URL, build artifact, cache hoặc log.

**Lưu ý về runner shell:** Bitbucket Pipelines SSH keys, Pipes và service containers **không được hỗ trợ tương tự Linux Docker**; nếu cần SSH trong một shell job, phải thiết kế cơ chế cấp/thu hồi key riêng và kiểm soát file được tạo trên host.

### 10.4. Runner labels không phải quyền bảo mật

Nếu người dùng có quyền sửa YAML từ PR của họ và chọn `runs-on: [self.hosted, linux, ci.private]`, khả năng được lập lịch vẫn phụ thuộc runner/permissions/policy của tổ chức. **Nhãn `ci.private` không kiểm tra người dùng có đủ quyền xem dữ liệu nhạy cảm không**.

Đừng dựa duy nhất vào nhãn kiểu `env.prod` để bảo vệ triển khai. Hãy kết hợp quyền truy cập repository, kiểm soát PR, deployment permissions, giới hạn network và tài khoản service.

## 11. Quản lý tài nguyên, concurrency, queue và chi phí

### 11.1. Cloud-hosted step size

Ở cloud-hosted, step size quy định mức compute/memory được cấp và có thể ảnh hưởng build minutes. Build lớn cần thêm RAM có thể dùng `size` theo khả năng và gói dịch vụ hiện hành, ví dụ:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Verify with more cloud memory
        size: 2x
        script:
          - mvn -B -ntp clean verify
```

Đừng tăng `size` chỉ để che memory leak, test treo hoặc dependency tải quá lớn. Giám sát CPU, memory, thời gian và số lượng parallel steps.

### 11.2. Self-hosted capacity

Với runner riêng:

- Host 8 GB RAM không thể đáp ứng mọi loại job Docker/step size; còn overhead của OS, runner agent và service containers.
- Một runner chỉ nhận những step khớp labels; thiếu runner phù hợp có thể làm step **chờ hoặc thất bại**.
- Các runner online khác có labels giống nhau giúp tăng năng lực xử lý theo giới hạn scheduler.
- Job lớn chiếm CPU/RAM/disk có thể khiến các job khác chậm hoặc thất bại.
- Cần dọn Docker images, build artifacts/cache lâu ngày theo chính sách để tránh hết disk.
- Shell runner có thể để lại state trên host; log/artifact và cache phải có retention và quyền file thích hợp.

Theo tài liệu Runner của Atlassian, step thường có giới hạn thời gian và queue riêng, ví dụ mức **120 phút/step** và thời gian chờ tối đa **2,5 giờ** tại thời điểm tài liệu được tham chiếu. Không xây SLA chỉ dựa trên con số đó; kiểm tra quotas, gói và phiên bản hiện hành.

### 11.3. Premium runners là tính năng/billing bổ sung

Trong năm 2026, Atlassian mô tả **Premium runners** với những khả năng như priority queue, runner groups, custom storage, cập nhật tự động, quản lý concurrency và giới hạn tài nguyên mở rộng. Một số tính năng yêu cầu runner agent phiên bản mới và có thể tính phí dựa trên **concurrency limit**.

Vì thế có ba khái niệm cần tách:

1. **Cloud-hosted build minutes** — thời gian step chạy trên hạ tầng Atlassian theo mô hình tính phí.
2. **Self-hosted runner build minutes** — không bị trừ vào build-minute quota theo tài liệu.
3. **Chi phí host và Premium runner/concurrency** — vẫn có thể phát sinh, dù không bị trừ cloud minutes.

## 12. Dùng chung một pipeline hay chia step theo môi trường?

Không bắt buộc **cả pipeline** chạy trên cùng loại runner. Vì `runs-on` là thuộc tính **step**, có thể kết hợp:

| Công việc | Môi trường thường phù hợp | Lý do |
| --- | --- | --- |
| Lint/format + unit tests không cần private service | Cloud-hosted | Dễ duy trì, môi trường lặp lại. |
| Build Java/Maven sử dụng public dependencies | Cloud-hosted hoặc Linux Docker self-hosted | Chọn theo build minutes/capacity và policy. |
| Integration test cần private service chỉ trong VPC | Linux Docker self-hosted ở mạng được phép | Kết nối nội bộ khi có firewall/DNS/credential phù hợp. |
| Test PowerShell/Windows toolchain | Windows self-hosted | Cần runtime Windows. |
| Build macOS/Xcode | macOS self-hosted | Cần SDK macOS/Xcode. |
| Tạo Linux Docker image với Pipes/service containers | Cloud-hosted hoặc Linux Docker self-hosted | Shell runners không có cùng Docker features. |
| Deploy production | Step/môi trường được kiểm soát riêng | Cần deployment permissions, review và xác minh commit. |
| PR từ bên ngoài/chưa tin cậy | Ưu tiên môi trường có cô lập và ít quyền | Không đặt PR code trực tiếp lên host nhạy cảm. |

**Ví dụ chiến lược:** PR chạy test độc lập trên cloud; chỉ sau khi PR được review và merge theo quy trình, một **custom/deployment step** được phép trên self-hosted runner truy cập registry nội bộ. Cần xác minh trigger, quyền, commit và kết quả trước khi triển khai, không mặc định một merge luôn đồng nghĩa được phép deploy.

## 13. Chẩn đoán lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không có runner nào online | Agent chưa start, bị crash, mạng/proxy không kết nối Bitbucket | Mở Runners UI, kiểm tra host service, logs và kết nối HTTPS. |
| Step báo không tìm thấy compatible runner | `runs-on` sai label, nhầm `linux` và `linux.shell`, dùng runner khác scope | So sánh từng label với runner online ở repository/workspace thực. |
| Step luôn chạy trên Atlassian cloud | Thiếu `runs-on` tại step cần self-hosted | Đặt `runs-on` **đúng cấp step**; xem pipeline selector. |
| Step chờ lâu | Mọi matching runner đang bận, concurrency/queue hạn chế | Xem tình trạng busy/queued, tài nguyên host và quotas. |
| Step chạy sai OS | Gán nhãn nền tảng thiếu/sai; không phân biệt runtime | Chọn `linux`, `linux.shell`, `windows` hoặc `macos` chính xác. |
| `mvn: command not found` trên Linux Shell | Maven không có trên host/PATH | Cài toolchain được phê duyệt hoặc dùng Docker runner với Maven image. |
| `java: command not found` trên shell runner | JDK build chưa cài trên host | Phân biệt runtime runner agent và Java của ứng dụng; kiểm tra PATH/toolchain. |
| `image` không cài được tool trên Windows | Windows shell không dùng Linux Docker image | Cài công cụ trực tiếp trên Windows host và sửa script PowerShell. |
| Pipes hoặc service container lỗi trên shell | Những tính năng Docker không được hỗ trợ trên shell runner | Chuyển step sang Linux Docker hoặc thay thiết kế bằng dịch vụ host có kiểm soát. |
| Docker build container không đọc được file host | Container cô lập, file chưa mount/copy | Dùng artifacts hoặc cách chuyển file được phép; không mở tràn Docker socket. |
| Docker image pull lỗi | Registry chặn, proxy, TLS hoặc thiếu credential | Kiểm tra host proxy/registry access và token ít quyền. |
| Build trên self-hosted fail do disk đầy | Cache, image hoặc logs tích tụ | Dọn dẹp theo kế hoạch được quản trị, không xóa file job đang chạy. |
| Job shell này làm job tiếp theo lỗi | Tool/global state bị chỉnh, process nền tồn tại | Phân tách host, giới hạn quyền và vệ sinh môi trường sau step. |
| Build trên cloud không kết nối private DB | Cloud không tự route vào mạng doanh nghiệp | Chọn self-hosted có mạng đúng hoặc tích hợp kết nối an toàn được phê duyệt. |
| Repo có runner online nhưng step của repo khác không chạy | Runner chỉ đăng ký cấp repository hoặc scope không phù hợp | Kiểm tra repository runner vs workspace runner. |
| Job cloud thành công nhưng job self-hosted lỗi | Image/toolchain/network/cache/OS khác nhau | So sánh version, DNS, auth, biến, filesystem và runner logs. |
| PR build xanh nhưng merge vẫn bị chặn | Thiếu approvals, task hoặc merge checks khác; người dùng thiếu quyền merge | Xem PR checklist, branch restrictions và policy enforcement. |
| Self-hosted không trừ build minutes nhưng hóa đơn tăng | Phí compute hoặc Premium runners/concurrency | Kiểm tra billing settings và usage riêng từng loại. |

**Quy trình xử lý:** Đầu tiên xác định **step này lẽ ra chạy ở đâu**; tiếp theo xem **runner labels/scope/online**; sau đó kiểm tra **runtime, toolchain, network, permissions**; cuối cùng đọc logs build và merge checklist. Không phản ứng bằng cách bật Admin hoặc vô hiệu hóa TLS chỉ để “cho chạy được”.

## 14. Bài thực hành: chọn môi trường cho từng step

### 14.1. Bối cảnh

Nhóm giả định có private repository `nhom-san-pham/api-service-lab` sử dụng Java 21/Maven. Có hai môi trường:

- **Atlassian-hosted** cho unit tests không cần hệ thống nội bộ.
- **Linux Docker self-hosted** dùng trong phòng lab, có labels `self.hosted`, `linux`, `ci.private` và kết nối được một registry nội bộ thử nghiệm (nếu đã được quản trị viên cho phép).

Mục tiêu: chứng minh hai step có thể chạy trên **hai loại hạ tầng khác nhau** mà cùng được Bitbucket Pipelines hiển thị.

### 14.2. Phần A — Chuẩn bị và đọc YAML

1. Xác nhận đã được giao quyền dùng repository lab.
2. Mở **Repository settings → Pipelines → Runners**, kiểm tra runner lab online và labels thực tế.
3. Nếu chưa có runner, không tự cài trên host production; yêu cầu quản trị viên cung cấp một môi trường lab.
4. Đặt YAML từ **mục 7.5** lên feature branch thử nghiệm sau khi xác nhận Maven project tạo JAR.
5. Trong PR, reviewer cần thấy rõ step một **không có `runs-on`**, step hai có đủ labels.
6. Không thêm token production hoặc lệnh truy cập private DB vào bài thực hành.

### 14.3. Phần B — Quan sát kết quả

1. Chạy custom pipeline `mixed-environments` khi được cho phép.
2. Xem **Pipelines run**: Step 1 chạy unit test trên hạ tầng Atlassian.
3. Xem Step 2: đối chiếu runner được dùng với trang **Runners** (runner name/labels/status).
4. Xác nhận artifact được chuyển từ step một sang step hai; nếu không có JAR, kiểm tra `target` path.
5. Ghi lại thời gian queue, logs, exit status và sự khác biệt về network/toolchain.
6. Nếu runner offline hoặc không có label phù hợp, ghi tình huống và giải thích, **không sửa label giả để bỏ kiểm soát**.
7. Quan sát rằng build status vẫn gắn với commit cho reviewer xem, dù hai step chạy hai hạ tầng.

### 14.4. Phần C — Thử tình huống lựa chọn

| Tình huống | Nên dùng gì? | Lý do |
| --- | --- | --- |
| PR Java chỉ cần JDK và Maven public registry | Cloud-hosted | Không cần tự quản lý host. |
| Integration test cần private package service | Linux Docker self-hosted có network policy đúng | Có thể truy cập nội bộ khi được cấp phép. |
| Build ứng dụng Windows desktop | Windows self-hosted | Yêu cầu Windows tools/PowerShell. |
| Test iOS/macOS bằng Xcode | macOS self-hosted | Cần môi trường macOS và SDK. |
| Pipeline dùng Docker service và Bitbucket Pipe | Cloud-hosted hoặc Linux Docker self-hosted | Shell runner không có tính năng Docker tương đương. |
| PR từ fork chưa tin cậy, runner có production secret | **Không** chạy trực tiếp trên runner đặc quyền | Tách CI không đặc quyền và phê duyệt sau review. |

### 14.5. Biên bản đánh giá

```text
Repository / PR: [tên và ID lab]
Step 1:
  - runs-on: [không có]
  - execution: Atlassian-hosted
  - image / JDK: [tag, java -version]
  - build result: [PASS/FAIL]
Step 2:
  - runs-on: [self.hosted, linux, ci.private]
  - runner scope: [repository/workspace]
  - runner name & state: [đã kiểm tra tại UI]
  - artifact received: [có/không, path]
Networking:
  - public dependencies: [truy cập được hay không]
  - private registry lab: [chỉ thử khi được phép]
Security:
  - secrets: [tên biến nếu có, không ghi giá trị]
  - runner privilege: [được hạn chế thế nào]
  - PR/branch policy: [review và merge checks]
Operations:
  - queue wait, CPU/RAM/disk: [đã ghi nhận]
  - chi phí: [minutes cloud vs self-hosted infra]
Kết luận: [chọn môi trường nào cho bước nào và vì sao]
```

## 15. Câu hỏi tự kiểm tra

1. Phân biệt Bitbucket Pipelines với môi trường thực thi từng step.
2. Khi một step không có `runs-on`, nó thường chạy ở đâu?
3. Một self-hosted runner có làm repository chuyển khỏi Bitbucket Cloud không?
4. Linux Docker và Linux Shell khác nhau về cô lập và cách cung cấp JDK?
5. Những runner nào hỗ trợ Pipes và service containers trong so sánh Atlassian?
6. `runs-on: [self.hosted, linux]` khác `runs-on: [self.hosted, linux.shell]` thế nào?
7. Tại sao runner online với label `linux` vẫn không nhận step yêu cầu thêm `ci.private`?
8. Runner ở cấp repository có tự phục vụ mọi repository trong workspace không?
9. Vì sao self-hosted không tiêu thụ cloud build minutes nhưng vẫn có chi phí?
10. Tại sao không coi runner label `env.prod` là quyền cho phép deploy?
11. Với PR từ nguồn chưa tin cậy, nguy cơ gì khi chạy trực tiếp trên shell runner trong mạng production?
12. Vì sao một pipeline có thể chạy một step trên Atlassian và step khác trên máy riêng?
13. Khi chuyển từ cloud sang Linux Shell, `image: maven:...` có tự cài Maven/JDK không?
14. Nếu chạy job Windows mà dùng lệnh Bash/Linux, sẽ có vấn đề gì?
15. Khi runner offline, nên kiểm tra các lớp nào trước khi sửa YAML?
16. Nếu các merge checks chưa đạt, chuyển sang self-hosted runner có giúp bỏ qua được không?

## 16. Checklist hoàn thành

- [ ] Tôi hiểu Pipelines điều phối công việc và runner thực thi từng step.
- [ ] Tôi phân biệt được Atlassian-hosted và self-hosted về hạ tầng, quyền và vận hành.
- [ ] Tôi nhận diện được Linux Docker, Linux Shell, Windows và macOS runner.
- [ ] Tôi biết cloud-hosted thường không có `runs-on`, self-hosted cần `runs-on` và labels.
- [ ] Tôi dùng đúng các nhãn `self.hosted`, `linux`, `linux.shell`, `windows`, `macos`.
- [ ] Tôi biết repository runner khác workspace runner về phạm vi và rủi ro.
- [ ] Tôi biết dùng Docker image trong cloud/Linux Docker nhưng không dùng nó để cài tool cho shell runner.
- [ ] Tôi biết shell runner không có cùng cơ chế cô lập/Pipes/service containers như Docker.
- [ ] Tôi phân biệt được build minutes, host TCO và Premium runner/concurrency billing.
- [ ] Tôi hiểu cách xem trạng thái online, labels và lỗi queue của runner.
- [ ] Tôi không dùng runner có quyền nội bộ cao cho mã PR không đáng tin cậy.
- [ ] Tôi quản lý secured variables, deployment permissions và network access riêng.
- [ ] Tôi biết truyền artifacts giữa các step dù chạy trên hai hạ tầng.
- [ ] Tôi biết pipeline xanh không tự thay thế code review, branch restrictions hoặc merge checks.
- [ ] Tôi giải thích được quyết định chọn runner cho ít nhất ba tình huống thực tế.

**Kết luận:** **Cloud-hosted** tối ưu khi cần CI chuẩn hóa, dễ triển khai và không muốn vận hành máy chạy. **Self-hosted** phù hợp khi cần hệ điều hành, toolchain, mạng hoặc phần cứng chuyên dụng, với điều kiện nhóm có năng lực vận hành và cô lập bảo mật. Trong Bitbucket Cloud, quyết định được đưa ra **cho từng step bằng `runs-on`**, không phải bằng cách thay đổi nơi lưu repository. Hãy chọn theo **nhu cầu thật, quyền tối thiểu, độ tin cậy và chi phí toàn phần**, đồng thời giữ PR review, merge checks và phát hành dưới kiểm soát.

## Tài liệu tham khảo chính thức

- [Runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Bitbucket Runners Comparison — Atlassian Support, 03/11/2026](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/)
- [Adding a new runner in Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/)
- [Configure your runner in bitbucket-pipelines.yml — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Set up runners for Linux Docker — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/)
- [Set up runners for Linux Shell — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/)
- [Set up runners for Windows — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/)
- [Set up runners for macOS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/)
- [Step options: runs-on — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Configure a runner to use a proxy — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
