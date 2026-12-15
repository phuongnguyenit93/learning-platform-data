# Đăng ký runner ở phạm vi repository hoặc workspace

Trong **Bitbucket Pipelines Cloud**, các bước build, kiểm thử và triển khai có thể chạy trên hạ tầng do Atlassian quản lý. Tuy nhiên, một nhóm có thể cần CPU/kiến trúc riêng, công cụ cài trên máy nội bộ, đường mạng tới dịch vụ thử nghiệm hoặc chính sách giữ quá trình build trong hạ tầng do tổ chức kiểm soát. **Self-hosted runner** cho phép Bitbucket điều phối một bước Pipelines tới **máy chủ do tổ chức vận hành**.

Điểm thiết kế đầu tiên không phải lệnh Docker, mà là **chọn phạm vi đăng ký**: runner chỉ dành cho **một repository**, hay runner thuộc **workspace** và có thể phục vụ **nhiều repositories**? Lựa chọn này ảnh hưởng quản trị, điều phối bằng nhãn, khả năng tái sử dụng, cách ly workload và rủi ro khi người dùng thay đổi mã pipeline.

Bài học thuộc chương **Runner** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung gắn việc quản lý runner với workspace/repository Git, quyền truy cập, branch, pull request, code review, merge checks, Pipelines, webhook và bảo mật trong quy trình phát triển/phát hành theo nhóm.

> **Nguyên tắc quan trọng:** **Repository runner** thuộc một repository; **workspace runner** có thể nhận bước Pipelines từ những repository trong cùng workspace. Cả hai đều cần được **đăng ký trên Bitbucket Cloud**, **khởi động agent trên máy thực**, rồi **được chọn bằng `runs-on`** trong `bitbucket-pipelines.yml`. Tạo bản ghi runner trong giao diện **chưa có nghĩa runner đang Online hoặc pipeline đã chạy trên máy đó**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mối quan hệ giữa **Pipelines control plane**, **self-hosted runner**, **repository**, **workspace**, **build step** và **nhãn điều phối**.
2. Phân biệt phạm vi **repository runner** với **workspace runner** theo khả năng dùng lại, vận hành, quyền và cách ly.
3. Chọn đúng loại runner: **Linux Docker x86_64/ARM64**, **Linux Shell**, **Windows** hoặc **macOS**.
4. Kiểm tra host, Docker/Java/Git, RAM, kết nối HTTPS và quyền admin trước khi đăng ký.
5. Đăng ký runner từ **Repository settings → Pipelines → Runners → Add runner**.
6. Đăng ký runner từ **Workspace settings → Pipelines → Workspace runners → Add runner**.
7. Sử dụng lệnh cài/khởi động **do Bitbucket tạo riêng cho runner**, xử lý token như bí mật và xác minh trạng thái **Online**.
8. Dùng `runs-on` với **`self.hosted` + nhãn nền tảng + nhãn tùy chỉnh** để chọn đúng runner/pool.
9. Thiết kế smoke test, giám sát, cập nhật và thu hồi runner mà không để lộ credential.
10. Giải thích các vấn đề bảo mật, queue/concurrency, runner offline, labels không khớp, sai loại runtime và việc CI ảnh hưởng tới PR/merge checks.

## 2. Self-hosted runner là gì?

Runner là **agent** chạy trên hạ tầng của nhóm, kết nối với Bitbucket Cloud để nhận và thực thi những **Pipelines steps được gán cho nó**. Bitbucket tiếp tục quản lý định nghĩa pipeline, điều phối, thông tin trạng thái/log và liên hệ với commit/PR; máy runner thực thi workload theo runtime đã chọn.

~~~mermaid
flowchart TD
    W["Bitbucket Cloud workspace"] --> A["Repository A: checkout-api"]
    W --> B["Repository B: inventory-api"]
    W --> C["Repository C: mobile-app"]
    A --> P["Pipelines scheduler: so khớp runs-on labels"]
    B --> P
    C --> P
    P --> R["Repository runner A: chỉ repo A"]
    P --> S["Workspace runner pool: repo A/B/C trong workspace"]
    R --> H1["Host Linux riêng cho checkout"]
    S --> H2["Host/VM do platform team quản lý"]
    H1 --> T["Build / test / CI status"]
    H2 --> T
    T --> PR["Pull request review và merge checks"]
~~~

Sơ đồ mô tả **khả năng phạm vi**, không có nghĩa mọi step tự động chạy trên runner. Nếu một step **không có `runs-on`** yêu cầu self-hosted, nó thường chạy theo lựa chọn infrastructure mặc định của Pipelines. Nếu step có `runs-on` nhưng **không có runner online khớp tất cả nhãn**, nó sẽ chờ hoặc thất bại theo cơ chế scheduler/queue hiện hành.

### Khác nhau giữa runner và những thành phần lân cận

| Thành phần | Nó làm gì? | Nó **không** phải là gì? |
| --- | --- | --- |
| **Runner** | Nhận và chạy step trên host của bạn | Không phải repository Git, webhook hay merge check |
| **Runner registration** | Tạo danh tính/phạm vi/labels và credential đăng ký trên Cloud | Không tự xây host/khởi động daemon |
| **`runs-on`** | Chọn runner khớp nhãn cho từng step | Không phải cơ chế phân quyền dữ liệu |
| **Build image** | Môi trường chứa công cụ được chạy trong Linux Docker step | Không phải bản thân runner agent |
| **Service container** | PostgreSQL/Redis/MySQL phụ trợ của step Docker | Không phải runner, không luôn khả dụng trên Shell runner |
| **Pipelines trigger** | Chọn khi nào chạy step: push, PR, tag, manual | Không quyết định host nếu không có `runs-on` |
| **Webhook** | Thông báo sự kiện ra hệ thống bên ngoài | Không bắt buộc để Pipelines chạy trên runner |
| **Merge checks** | Đánh giá build/approvals/tasks trước merge | Không thay thế runner hoặc tự chạy build |

## 3. Chọn phạm vi: repository hay workspace?

### 3.1. Repository runner

**Repository runner** được thêm trong phần **Settings của một repository**, chỉ phục vụ build của **repository đó**. Phù hợp khi nhóm muốn runner riêng cho một ứng dụng, môi trường kiểm thử đặc biệt, quyền mạng hạn chế hoặc chi phí vận hành thuộc một nhóm.

Ví dụ:

~~~text
Workspace        : commerce
Repository       : checkout-api
Runner name      : checkout-ci-docker-01
Platform         : Linux Docker x86_64
Custom label     : repo.checkout
Mục đích         : integration tests chỉ cho checkout-api
Không dùng bởi   : inventory-api và các repository khác
~~~

### 3.2. Workspace runner

**Workspace runner** được thêm tại **Workspace settings**. Các repositories trong **cùng workspace** có thể chọn runner này khi cấu hình `runs-on` khớp, giúp dùng chung một pool máy cho nhiều team.

Ví dụ:

~~~text
Workspace        : commerce
Runner name      : shared-linux-ci-01
Platform         : Linux Docker x86_64
Custom label     : pool.integration
Repository có thể sử dụng:
  - checkout-api
  - inventory-api
  - pricing-service
Không tự dùng được:
  - repository ở workspace khác
~~~

Không nhầm **workspace runner** với **runner có quyền tự động đọc toàn bộ repository**. Bitbucket điều phối step thuộc những repositories hợp lệ; code thực thi trong step vẫn chịu quyền, credentials và khả năng truy cập host/network thực tế. Đặc biệt, một workspace runner có thể chạy **code do nhiều nhóm sửa**, nên cần kế hoạch cách ly và quản trị chặt hơn.

### 3.3. Bảng so sánh

| Tiêu chí | Repository runner | Workspace runner |
| --- | --- | --- |
| Nơi đăng ký | **Repository settings → Pipelines → Runners** | **Workspace settings → Pipelines → Workspace runners** |
| Phạm vi dùng | **Một repository** | **Nhiều repositories trong cùng workspace** |
| Quyền quản trị cấu hình | Repository admin được ủy quyền | Workspace admin được ủy quyền |
| Đơn vị chịu trách nhiệm | Nhóm sở hữu repository | Platform/DevOps/workspace owner |
| Tái sử dụng cho repository mới | Phải đăng ký runner khác hoặc chuyển thiết kế | Repo mới trong workspace có thể chọn bằng labels |
| Mức cách ly logic | Hẹp theo repository | Pool dùng chung, cần kiểm soát workload |
| Tắc nghẽn tài nguyên | Chủ yếu do các step từ cùng repo được gán | Nhiều repos cạnh tranh cùng pool/queue |
| Quản lý labels | Nhãn của runner repo | Nhãn của runner workspace |
| Cách khai báo trong YAML | `runs-on` | **Cùng cú pháp `runs-on`**, khác scope runner đã đăng ký |
| Có cần agent chạy trên host? | **Có** | **Có** |
| Có tự thỏa merge checks? | **Không** | **Không** |

**Điểm cần nhớ:** `runs-on` không có khóa `scope: repository` hoặc `scope: workspace` để biến một runner thành loại kia. **Phạm vi được quyết định tại nơi đăng ký runner trong giao diện Bitbucket**, còn labels quyết định sự phù hợp để scheduler chọn máy trong phạm vi đó.

### 3.4. Quy tắc lựa chọn thực tế

Chọn **repository runner** khi:

- Repository có yêu cầu cách ly hoặc xử lý mã/secret nhạy cảm đặc thù.
- Máy có công cụ đặc biệt chỉ một nhóm dùng, như compiler phần cứng hoặc license riêng.
- Muốn nhóm ứng dụng tự chịu trách nhiệm tài nguyên và sự cố build.
- Không muốn repo khác cùng workspace có khả năng đặt step lên pool này.

Chọn **workspace runner** khi:

- Nhiều repository cùng stack, cùng yêu cầu Linux Docker, lint, test hoặc build chuẩn.
- Platform team chịu trách nhiệm cập nhật runner image, network và giám sát.
- Muốn tránh máy riêng rỗi ở từng repo và cân bằng tải trên pool.
- Đã có chính sách **phân vùng workloads/secret/network theo mức tin cậy** và đủ năng lực vận hành.

**Không nên dùng chung một workspace runner có kết nối production rộng rãi cho mọi PR** chỉ vì tiết kiệm máy. Labels là bộ lọc scheduler, không phải rào chắn bảo mật trước người có quyền sửa pipeline.

## 4. Chọn đúng loại runner trước khi đăng ký

Các runner thuộc **Bitbucket Pipelines Cloud**, dù host nằm ở hạ tầng riêng. Bitbucket Data Center là sản phẩm khác, thường dùng Jenkins/Bamboo hoặc hệ thống CI do tổ chức triển khai; **không sao chép đường dẫn Workspace runners Cloud vào giao diện Data Center**.

| Loại runner | Host/runtime | Nhãn nền tảng | Phù hợp | Lưu ý |
| --- | --- | --- | --- | --- |
| **Linux Docker x86_64** | Linux 64-bit, Docker | `self.hosted`, `linux` | Build/test container, service containers, Pipes | Cần Docker daemon và tài nguyên phù hợp |
| **Linux Docker ARM64** | Linux ARM64 và Docker hỗ trợ | `self.hosted`, `linux.arm64` | Build native ARM, image multi-arch | Kiểm tra image architecture; một số tính năng có điều kiện |
| **Linux Shell** | Script chạy trực tiếp trên Linux host | `self.hosted`, `linux.shell` | Build cần công cụ cài sẵn trên Linux | Không có isolation như mỗi Docker step; không hỗ trợ Pipelines service containers |
| **Windows runner** | PowerShell trên Windows host | `self.hosted`, `windows` | .NET/Windows tooling hoặc test Windows thật | Shell chạy trên host, quản lý state/cleanup cẩn thận |
| **macOS runner** | Shell trên macOS host | `self.hosted`, `macos` | Xcode/iOS/macOS build theo license | Cần quản lý toolchain/chứng chỉ/sandbox host |

**Không dùng `linux` thay cho `linux.shell` hoặc `linux.arm64`.** Nếu runner là Windows/macOS/Linux Shell nhưng step chỉ khai báo `self.hosted`, scheduler có thể tìm nhầm **Linux Docker** runner. Đặt cả **nền tảng** và **nhãn tùy chỉnh**, nhất là khi workspace có nhiều hệ điều hành.

### 4.1. Các giới hạn tính năng đáng chú ý

Theo bảng đối chiếu Atlassian cập nhật **11/2026**:

- **Service containers và Pipes** được hỗ trợ trên Cloud Linux Docker và self-hosted Linux Docker/ARM64; **không hỗ trợ tương đương** trên Linux Shell, Windows hoặc macOS shell runners.
- Cache/artifacts có thể được hỗ trợ trên nhiều loại runner, nhưng cache Docker chuyên dụng không có trên các shell runners.
- Các script chạy trực tiếp trên host **không có môi trường container sạch mặc định**, nên phải dọn workspace/temporary files và giới hạn quyền tài khoản chạy.
- Host kiến trúc ARM phải có **image phù hợp**, không giả định image x86_64 sẽ chạy native.

Nếu bài test cần **PostgreSQL service** trong `definitions.services`, **Linux Docker runner** là lựa chọn thông thường, không phải Linux Shell runner.

## 5. Điều kiện tiên quyết trước khi đăng ký

### 5.1. Quyền và cấu hình Bitbucket

1. Workspace và repository đã được tạo; **Pipelines** được bật cho repository dự kiến chạy.
2. Người đăng ký repository runner có **quyền quản trị repository**; người đăng ký workspace runner có **quyền quản trị workspace** tương ứng.
3. Người sửa `bitbucket-pipelines.yml` có quyền commit/PR theo chính sách, không mặc nhiên được quyền thay cấu hình runner.
4. Người vận hành máy runner được phép cài Docker/agent, cấu hình firewall và xem logs.
5. Tài khoản dịch vụ/nhóm vận hành được phân công xử lý token, cập nhật phiên bản và thu hồi runner khi cần.

**Quyền admin Bitbucket không đồng nghĩa có quyền root/Administrator trên host**, và ngược lại. Cần cả quyền cấu hình Cloud và quyền triển khai agent trên máy, theo quy trình tổ chức.

### 5.2. Host Linux Docker — ví dụ được ưu tiên trong bài

Tài liệu Atlassian nêu những điều kiện tối thiểu:

| Thành phần | Yêu cầu/kiểm tra |
| --- | --- |
| Hệ điều hành | Linux 64-bit tương thích, kiến trúc đúng x86_64 hoặc ARM64 |
| RAM host | **Ít nhất 8 GB**; có thể cần nhiều hơn khi build step lớn hoặc có services |
| Docker Engine | **Docker 19.03 trở lên**, kiểm tra yêu cầu phiên bản runner hiện hành |
| RAM cho runner container | Dự trù **ít nhất 512 MB** cho tiến trình runner; build containers cần bộ nhớ riêng |
| Disk | Đủ chỗ pull images, checkout code, caches, build logs, artifacts tạm |
| Network | Truy cập HTTPS outbound tới các endpoint Bitbucket/Atlassian và registry cần thiết |
| Quyền | Chỉ người quản trị host được phép truy cập Docker daemon và credential runner |
| Thời gian/đồng hồ | NTP/clock đồng bộ để TLS, token và log hoạt động ổn định |

Kiểm tra **trên máy được chỉ định làm runner**, không phải chỉ trên laptop người viết pipeline:

~~~bash
uname -m
free -h
df -h
docker version
docker info
~~~

Các lệnh kiểm tra không đăng ký runner. **Không chạy Docker với quyền root cho mọi người dùng** chỉ để cho tiện; Docker daemon/socket có quyền rất cao đối với host. Nếu tổ chức yêu cầu, quản trị viên thiết kế tài khoản và nhóm Docker theo nguyên tắc tối thiểu.

### 5.3. Host Shell runners

Các runner Linux Shell, Windows và macOS yêu cầu bộ công cụ phù hợp với **phiên bản runner**: Git, shell/PowerShell, Java và các dependency của dự án. Tài liệu Atlassian hiện phân biệt **OpenJDK 11 cho các phiên bản cũ** và **OpenJDK 25 cho runner mới**; không áp một mức JDK cố định cho mọi bản agent.

- **Linux Shell**: Linux 64-bit, Bash, Git, JDK phù hợp và RAM host đủ.
- **Windows**: Windows 10+/Windows Server 2019+, PowerShell, Git và JDK phù hợp.
- **macOS**: macOS tương thích, Git, JDK phù hợp, Xcode/toolchain nếu build Apple apps.

Với Shell runner, scripts chạy **trực tiếp trên host**, vì thế user profile, PATH, thư mục và công cụ cài sẵn có thể làm build **khác nhau giữa các máy**. Muốn tái hiện tốt, cần chuẩn hóa host bằng image/automation quản lý cấu hình, dọn state và kiểm tra versions định kỳ.

### 5.4. Kiểm tra mạng và proxy

Runner phải liên lạc với **Bitbucket Cloud qua HTTPS**, đồng thời pull runner/build images và có thể gọi các dịch vụ CI cần thiết. Nếu host nằm sau firewall/proxy:

1. Kiểm tra DNS, HTTPS/TLS, đường egress và chính sách allowlist các domain/IP Atlassian **hiện hành**.
2. Dùng tài liệu **Configure a runner to use a proxy** cho Linux Docker.
3. Đừng tự giả định proxy của **runner process** sẽ tự truyền sang **build container, service container hoặc pipe**.
4. Không tắt kiểm tra chứng chỉ TLS để chữa lỗi CA; cài CA/trust chain đúng.
5. Với CI truy cập dịch vụ nội bộ, chỉ cho phép network segment được phê duyệt; không cho mọi PR nối thẳng vào production.

**Không cần mở một inbound HTTP webhook vào host chỉ để agent biết có pipeline mới**; kiểm tra mô hình giao tiếp outbound mà runner của phiên bản đó sử dụng. Nếu dự án còn dùng webhook tới Jenkins hoặc bộ điều phối khác, đó là một kiến trúc riêng, không phải điều kiện mặc định để đăng ký Bitbucket Runner.

## 6. Đăng ký **repository runner** từng bước

**Bối cảnh:** Nhóm Checkout sở hữu repository `commerce/checkout-api` và muốn runner chỉ dành cho integration tests của repo đó.

### 6.1. Tạo bản ghi runner trong Bitbucket Cloud

1. Đăng nhập Bitbucket Cloud bằng tài khoản **repository admin**.
2. Chọn đúng **workspace** rồi mở repository `checkout-api`.
3. Bên cạnh tên repository, chọn **More actions (…) → Settings**.
4. Trong thanh bên **Pipelines**, chọn **Runners**.
5. Chọn **Add runner**.
6. Trong hộp **Runner installation**, chọn **System and architecture** tương ứng host, ví dụ **Linux Docker (x86_64)**. Đừng chọn Linux Shell nếu mục đích là dùng service containers.
7. Đặt tên mô tả rõ host/chủ sở hữu, ví dụ `checkout-ci-docker-01`.
8. Ở **Runner labels**, thêm nhãn tùy chỉnh `repo.checkout`; hệ thống thêm nhãn mặc định `self.hosted` và `linux` cho Linux Docker x86_64.
9. Chọn **Next** để xem hướng dẫn tải/khởi động và **lệnh được tạo riêng cho runner**.
10. Lưu lệnh cài đặt vào nơi quản lý bí mật/chạy lệnh an toàn được phê duyệt. **Không gửi vào PR, chat công khai, screenshot hay tài liệu trong Git**.
11. Chọn **Next → Finish** theo giao diện. Runner xuất hiện trong danh sách nhưng ban đầu có thể **Unregistered**.
12. Chuyển sang máy host để thực thi đúng lệnh đăng ký do Bitbucket cấp, sau đó quay lại kiểm tra trạng thái **Online**.

Atlassian tài liệu hóa tối đa **10 custom labels** cho mỗi runner; nhãn tùy chỉnh gồm **chữ thường, chữ số và dấu chấm**. `repo.checkout` hợp lệ, nhưng `Repo-Checkout` không tuân theo quy tắc này. Không cần custom label nếu không phân nhóm, song trong workspace có nhiều runner nên thêm nhãn rõ mục đích để tránh chọn nhầm.

### 6.2. Lệnh khởi động thuộc về từng runner

Bitbucket hiển thị một **lệnh Docker được điền sẵn** cho Linux Docker. Nó chứa **thông tin nhận diện và đăng ký** tương ứng runner; không nên tự đoán các biến environment/credential hay dùng lệnh mẫu của người khác.

**Đúng cách:**

~~~text
1. Trong UI Add runner, chọn Linux Docker + labels.
2. Nhận command do Bitbucket sinh cho runner vừa tạo.
3. Trên host được phê duyệt, kiểm tra Docker/HTTPS.
4. Thực thi đúng command từ UI bằng kênh bảo mật.
5. Quan sát tiến trình runner/runner logs.
6. Quay về Repository settings → Runners, xác nhận Online.
~~~

**Sai cách:** tìm một lệnh `docker run` trên diễn đàn có token thật của người khác rồi sửa vài ký tự. Mỗi runner phải có danh tính riêng, và thông tin xác thực trong command **không phải chuỗi có thể chia sẻ**.

### 6.3. Xác minh sau khi khởi động

Trên host Linux Docker, có thể dùng các lệnh **chỉ đọc**:

~~~bash
docker container ls
docker image ls
docker info
~~~

Xem logs của **đúng container runner** theo tên/ID thực tế, không giả định mọi host có container tên `runner`:

~~~bash
# Thay RUNNER_CONTAINER_NAME bằng tên/ID đã xác minh từ docker container ls.
docker container logs --tail=100 RUNNER_CONTAINER_NAME
~~~

**Không đưa output `docker inspect` nguyên vẹn vào ticket/chat**, bởi thông tin môi trường của runner có thể chứa **OAuth credentials**. Chỉ chia sẻ các thông tin đã redacted như runner name, image version, timestamp và mã lỗi.

Trong UI, runner cần có trạng thái **Online** trước khi bạn mong Pipelines chạy trên đó. **Unregistered** thường nghĩa là đã tạo bản ghi Cloud nhưng agent chưa kết nối thành công; **Offline** có thể do process dừng hoặc mạng.

## 7. Đăng ký **workspace runner** từng bước

**Bối cảnh:** Platform team quản lý một pool Linux Docker để nhiều repository trong workspace `commerce` dùng chung.

### 7.1. Tạo runner tại workspace

1. Đăng nhập với quyền **workspace admin**.
2. Mở **workspace `commerce`** (không đứng tại repository con).
3. Chọn biểu tượng **Settings (bánh răng) → Workspace settings**.
4. Trong phần **Pipelines**, chọn **Workspace runners**.
5. Chọn **Add runner**.
6. Chọn **System and architecture** tương ứng host, ví dụ Linux Docker x86_64.
7. Đặt tên như `shared-integration-linux-01`.
8. Thêm nhãn tùy chỉnh, ví dụ `pool.integration`. Nhãn mặc định do UI gán cho nền tảng.
9. Chọn **Next** để nhận lệnh cài/khởi động được tạo riêng.
10. Lưu lệnh chứa credential vào kho bí mật/quy trình máy chủ có kiểm soát; không paste vào tài liệu nội bộ công khai.
11. Hoàn tất **Next → Finish**.
12. Chạy agent trên host có tài nguyên/mạng phù hợp.
13. Trở về **Workspace settings → Workspace runners** và xác nhận trạng thái **Online**.
14. Dùng một repository thử trong **cùng workspace** để chạy step `runs-on` với `pool.integration`.

Nếu tổ chức dùng **nhiều host**, mỗi host runner là một **bản ghi runner/credential riêng**. Không nên sao chép nguyên cấu hình/thông tin xác thực của một runner đang hoạt động cho nhiều tiến trình mà không có hướng dẫn triển khai/scale chính thức.

### 7.2. Khác biệt thực sự so với repository runner

Các bước **chọn platform, tên, labels, nhận lệnh cài, khởi động và kiểm tra Online** hầu như giống nhau. Khác biệt nằm ở:

- **Điểm bắt đầu:** Workspace settings, không phải Repository settings.
- **Phạm vi:** có thể xử lý steps của **nhiều repository** trong workspace.
- **Quản trị:** platform/workspace admin thường sở hữu pool, không chỉ một repo admin.
- **Bảo mật:** workload từ nhiều nhóm có thể chia sẻ host/pool, cần chính sách cô lập.
- **Vận hành:** nhiều repository cùng cạnh tranh capacity và queue; cần quan sát tải.

Không có bước “chuyển repository runner thành workspace runner” bằng cách sửa mỗi nhãn. Nếu muốn thay scope, cần **tạo runner đúng phạm vi mới**, chuyển `runs-on`/workloads có kiểm soát và thu hồi bản ghi cũ sau khi xác minh. Không sửa bừa credentials của runner cũ để ép nó thuộc workspace.

## 8. Cách xử lý **lệnh đăng ký** và credential

Atlassian cho biết **lệnh setup runner chỉ hiển thị trong thời điểm tạo**. Sau khi kết thúc, người dùng **không thể truy xuất lại nguyên lệnh qua giao diện**. Cần thiết kế quy trình cẩn trọng:

1. Giới hạn người có quyền tạo runner.
2. Đăng ký đúng scope và lấy lệnh **trong phiên đã được phê duyệt**.
3. Chạy lệnh trên host đích thông qua quản trị hạ tầng/secret manager.
4. Không ghi lệnh vào `README.md`, `bitbucket-pipelines.yml`, PR comment, CI stdout hay hệ thống chat mở.
5. Không gửi ảnh chụp màn hình có token trong tài liệu hướng dẫn.
6. Không cho mọi người truy cập container metadata hoặc shell history của host.
7. Nếu mất thông tin/credentials hoặc nghi lộ, sử dụng quy trình **thu hồi/đăng ký runner mới** và cập nhật cách lưu secret.

### 8.1. Chạy trên Linux Docker với bước chuẩn bị an toàn

Atlassian có thể yêu cầu pull runner image trước khi dùng:

~~~bash
# Chạy trên runner host đã được quản trị viên phê duyệt:
docker version
docker info
docker image pull docker-public.packages.atlassian.com/sox/atlassian/bitbucket-pipelines-runner
~~~

Sau đó chạy **lệnh `docker container run ...` có các tham số xác thực do Bitbucket tạo trong Runner installation dialog**. Bài này **cố ý không chép một command `docker run` giả với token mẫu**, vì cách đó dễ khiến người học chạy sai scope hoặc vô tình đưa credential vào file.

Nếu cần thay **working directory/log path**, cấu hình theo hướng dẫn Linux Docker và chính sách host; không gắn cả thư mục hệ thống nhạy cảm vào build container chỉ để tiện debug.

### 8.2. Cấp phát, quyền và nhật ký

- Runner credential **không phải** một Git repository access key, Jira API token hoặc user password. Không dùng thay thế cho các loại token đó.
- Quyền tạo runner từ UI và **quyền sử dụng runner trong pipeline** là hai tầng khác nhau; nhãn chỉ điều phối.
- Runner agent cần lưu config/secret tại nơi host operator quản lý, tránh world-readable files.
- Shell history, process environment, Docker inspect, backup host và log collection có thể tiết lộ credential; áp retention/redaction.
- Khi hủy runner, làm sạch cấu hình, credentials và dữ liệu tạm liên quan theo runbook, không chỉ xóa dòng YAML.

### 8.3. Windows, macOS và Linux Shell

Với loại runner không dùng Docker, Bitbucket cung cấp **lệnh tải package agent và khởi động** phù hợp (Bash hoặc PowerShell). Tải đúng file `tar.gz`/`zip` như UI hướng dẫn, cài trên host được phê duyệt, rồi chạy đúng command với credential riêng:

~~~text
Linux Shell/macOS:
  Tải gói do UI cung cấp → giải nén → chạy lệnh Bash được sinh → kiểm tra Online.

Windows:
  Tải ZIP do UI cung cấp → giải nén → dùng PowerShell theo hướng dẫn UI
  → chạy tiến trình/Windows service theo policy → kiểm tra Online.
~~~

Không áp lệnh Docker Linux cho Windows runner; không áp lệnh PowerShell Windows cho Linux Shell runner. Đừng yêu cầu người sử dụng tắt kiểm soát bảo mật hệ điều hành chỉ để hoàn tất bài tập; chính sách script execution, JDK và antivirus cần được đánh giá bởi host admin.

## 9. Cấu hình `runs-on` để sử dụng runner

Runner **Online** mới là điều kiện về hạ tầng. Để một bước Pipelines thực sự chạy trên runner đó, cần chỉnh **`bitbucket-pipelines.yml` tại root repository** và yêu cầu runner bằng nhãn.

### 9.1. Các nhãn mặc định

| Runner | `runs-on` tối thiểu nên dùng |
| --- | --- |
| Linux Docker x86_64 | `self.hosted` + `linux` |
| Linux Docker ARM64 | `self.hosted` + `linux.arm64` |
| Linux Shell | `self.hosted` + `linux.shell` |
| Windows | `self.hosted` + `windows` |
| macOS | `self.hosted` + `macos` |

Nhãn tùy chỉnh **bổ sung**, không thay thế nhãn loại runner. Một step được chọn cho **runner phù hợp với tất cả nhãn** trong `runs-on`, không chỉ một nhãn trùng bất kỳ.

### 9.2. Chạy repository runner đã tạo

Ví dụ repo `commerce/checkout-api` có repository runner Linux Docker với nhãn `repo.checkout`:

~~~yaml
image: atlassian/default-image:4

pipelines:
  custom:
    smoke-repo-runner:
      - step:
          name: Check checkout repository runner
          runs-on:
            - self.hosted
            - linux
            - repo.checkout
          script:
            - echo "Smoke test - checkout repository runner"
            - uname -s
            - git rev-parse --short HEAD
            - test -f bitbucket-pipelines.yml
~~~

Đây là **một pipeline custom phải chạy thủ công** từ giao diện Pipelines (hoặc API có quyền). Nó **không tự động chạy khi push** vì nằm dưới `pipelines.custom`. Các lệnh chỉ kiểm tra môi trường; không cần secret ngoài credential runner đăng ký và không tạo deployment.

### 9.3. Dùng workspace runner từ nhiều repository

Một workspace runner có label `pool.integration`. Trong **mỗi repository được phép sử dụng**, có thể khai báo bước:

~~~yaml
image: atlassian/default-image:4

pipelines:
  custom:
    smoke-workspace-runner:
      - step:
          name: Check shared workspace runner
          runs-on:
            - self.hosted
            - linux
            - pool.integration
          script:
            - echo "Smoke test - shared workspace runner"
            - git rev-parse --short HEAD
            - echo "No deployment or privileged commands"
~~~

Nếu `checkout-api` và `inventory-api` cùng workspace có YAML này, mỗi repo có thể tạo **job riêng** và chọn runner phù hợp từ workspace pool. **Nó không làm cho Git checkout của repo A biến thành repo B**; mỗi step gắn với repository/pipeline đã kích hoạt.

### 9.4. Khi workspace có nhiều runner cùng nhãn

Giả sử:

~~~text
Runner 1: self.hosted, linux, pool.integration
Runner 2: self.hosted, linux, pool.integration
Runner 3: self.hosted, linux, pool.deploy
Repo runner: self.hosted, linux, repo.checkout
~~~

Step yêu cầu `self.hosted, linux, pool.integration` có thể được scheduler giao cho **Runner 1 hoặc Runner 2** đang sẵn sàng. Đừng giả định nó luôn chạy trên host có tên đứng đầu danh sách. Nếu cần đích riêng biệt, dùng **nhãn phân biệt** và kiểm tra môi trường/scheduler; đồng thời kiểm soát quyền mạng của host.

**Nhãn `env.prod` không phải cơ chế cấp quyền production.** Một người có quyền sửa YAML có thể thử chọn nhãn; bảo vệ deployment phải dựa vào deployment permissions, quyền CI variables, policy/approval và cô lập host/network thực tế.

## 10. Minh họa các nền tảng khác trong YAML

### 10.1. Linux Shell

~~~yaml
pipelines:
  custom:
    shell-host-check:
      - step:
          name: Shell runner check
          runs-on:
            - self.hosted
            - linux.shell
            - pool.legacybuild
          script:
            - echo "Linux Shell step"
            - git --version
            - bash --version
~~~

Script được chạy trên Linux host bởi runner shell, **không phải trong một Docker build image được tạo mới**. Những tools trong PATH là tools trên host. Nếu cần Postgres service container, chuyển sang loại Linux Docker runner hoặc thiết kế quản lý dependency riêng.

### 10.2. Windows

~~~yaml
pipelines:
  custom:
    windows-host-check:
      - step:
          name: Windows runner check
          runs-on:
            - self.hosted
            - windows
            - pool.winbuild
          script:
            - Write-Host "Windows runner smoke test"
            - git --version
~~~

Không dùng các lệnh `bash`/`uname` bắt buộc trong Windows PowerShell step nếu host chưa cài công cụ tương thích. Với scripts PowerShell có ký tự đặc biệt, Atlassian khuyến nghị dùng YAML folded block hoặc tách thành file script được review.

### 10.3. Linux Docker ARM64

~~~yaml
image: atlassian/default-image:4

pipelines:
  custom:
    arm64-host-check:
      - step:
          name: Linux ARM64 runner check
          runs-on:
            - self.hosted
            - linux.arm64
            - pool.armtest
          script:
            - uname -m
            - git rev-parse --short HEAD
~~~

Kiểm tra image `atlassian/default-image:4` hoặc image tự chọn có hỗ trợ ARM64. Không thêm `linux` nếu runner được nhận diện bằng `linux.arm64`; khớp nhãn phải theo chính xác cấu hình runner thực tế.

### 10.4. Hai bước: cloud-hosted và self-hosted

~~~yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    '**':
      - step:
          name: Unit tests on Atlassian infrastructure
          script:
            - npm ci
            - npm test
      - step:
          name: Integration tests on internal runner
          runs-on:
            - self.hosted
            - linux
            - pool.integration
          script:
            - npm ci
            - npm run test:integration
~~~

Bước thứ nhất không chỉ định `runs-on`, nên chạy trên hạ tầng mặc định theo cấu hình workspace/Pipelines. Bước thứ hai yêu cầu runner tương thích. Nếu integration test cần PostgreSQL/Redis, phải **khai báo services đúng step** trên Linux Docker hoặc chuẩn bị dependency tương đương; không giả định có sẵn database trên host.

Các scripts `npm test` và `npm run test:integration` phải tồn tại trong repo; đây là ví dụ cấu trúc, không phải cấu hình chạy được cho mọi dự án. Với PR từ fork hoặc build từ nguồn không tin cậy, phải áp chính sách bảo vệ secret và runner riêng.

## 11. Kiểm chứng một runner đã đăng ký thực sự hoạt động

### 11.1. Trạng thái cần kiểm tra ở hai nơi

**Trên Bitbucket Cloud:**

1. Mở **Repository settings → Runners** hoặc **Workspace settings → Workspace runners** tùy nơi tạo.
2. Tìm runner theo **name**, scope, platform và labels.
3. Kiểm tra đã chuyển từ **Unregistered** sang **Online**.
4. Mở repository có smoke test và chạy custom pipeline.
5. Xem step được scheduler gán, log bắt đầu và kết quả **Successful** hoặc lỗi cụ thể.

**Trên runner host:**

1. Tiến trình agent/container còn chạy không?
2. Host có đủ RAM/disk, Docker daemon hoặc Java/shell đã sẵn sàng?
3. Runner logs có lỗi auth, TLS, DNS, proxy hay phiên bản không?
4. Có lỗi pull build image, checkout Git, cài dependency không?
5. Step đã hoàn thành và cleanup workspace/temp files chưa?

**Online** chỉ xác nhận agent đăng ký và đang kết nối với Cloud; **chưa chứng minh** một job thật có thể pull image, checkout repository, chạy script và báo build status thành công.

### 11.2. Kết quả smoke test kỳ vọng

~~~text
Scope            : Repository hoặc Workspace (đúng nơi đăng ký)
Runner name      : tên máy/bản ghi dự kiến
Platform labels  : self.hosted + linux (hoặc hệ tương ứng)
Custom label     : repo.checkout hoặc pool.integration
Runner state     : Online
Pipelines config : custom: smoke-... có runs-on phù hợp
Step scheduling  : một runner tương thích đã nhận
Build result     : Successful (ví dụ chạy lệnh read-only)
Evidence         : Pipeline URL, step ID, commit SHA, runner name (không lộ token)
~~~

Không được coi “Runner Online nhưng không có job” là lỗi runner; có thể repository chưa có bước `runs-on` hoặc chưa chạy pipeline custom thủ công.

### 11.3. Quan sát logs

- Build logs xem trong **Pipelines UI** và các API/log facilities do Atlassian hỗ trợ.
- Runner process logs giúp phân biệt lỗi host/agent/registration.
- Không in token, `docker inspect` chứa secrets, private repo payload hoặc dump biến môi trường.
- Với thiết lập log nâng cao, tài liệu Atlassian có cảnh báo rằng tự cấu hình logging phức tạp **không phải chức năng được hỗ trợ trực tiếp đầy đủ**; chỉ áp dụng khi nhóm có năng lực vận hành.

## 12. Nhãn, phạm vi và bảo mật: ba lớp khác nhau

Một lỗi thiết kế phổ biến là tin rằng nhãn `pool.secure` tự bảo vệ runner khỏi các repo khác.

### 12.1. Ba lớp cần đánh giá

| Lớp | Do ai kiểm soát? | Ví dụ | Nó bảo vệ điều gì? |
| --- | --- | --- | --- |
| **Runner scope** | Repository/workspace admin lúc đăng ký | Repo runner chỉ cho `checkout-api` | Phạm vi scheduler được phép tìm runner |
| **Scheduling labels** | Người đăng ký runner; YAML của repository | `self.hosted, linux, pool.integration` | Định tuyến tới runner phù hợp, **không phải ACL** |
| **Host/network/secret policy** | Platform/security/CI owners | VM cô lập, token scopes, egress restrictions | Giảm tác động khi code CI không tin cậy |

Với workspace runner, repository có khả năng đặt step lên pool cần được xem là **nguồn workload có thể thực thi code trên máy**. Người có quyền chỉnh pipeline trong repository có thể chạy scripts khi pipeline được kích hoạt, tùy điều kiện review/branch restrictions. Do đó:

- Không cài runner chia sẻ trên host chứa credentials production không được cô lập.
- Không gắn Docker socket/host filesystem nhạy cảm vào container build vô điều kiện.
- Tách runner pools theo mức độ tin cậy, không chỉ theo CPU.
- Bảo vệ thay đổi `bitbucket-pipelines.yml` qua PR review và branch permissions.
- Không đưa deployment credentials vào mọi PR build, nhất là từ fork/người đóng góp bên ngoài.
- Không dùng repo runner nhưng để network host có quyền truy cập sản xuất không kiểm soát.

### 12.2. Ví dụ phân tách trust zone

~~~text
Workspace: commerce

Shared CI pool:
  Label: pool.integration
  Host: network test, không có production credentials
  Workload: lint/test/build thông thường

Restricted release pool:
  Label: pool.release
  Host: subnet được kiểm soát
  Workload: deployment qua deployment permissions/approval
  Secret: cấp theo môi trường, không cấp cho PR tùy ý

Isolated repo runner:
  Label: repo.paymentsecure
  Scope: repository payment-core
  Host: tách workload, audit chặt, secret riêng
~~~

**Nhãn `pool.release` không cho phép deploy production**. Quyền truy cập bí mật, môi trường deployment và các cổng mạng vẫn phải độc lập với nhãn; cần kiểm tra chính sách trên cả Bitbucket lẫn hạ tầng.

## 13. Capacity, queue và chi phí runner

### 13.1. Không tính build minutes kiểu hạ tầng Cloud

Theo Atlassian, **build minutes chạy trên self-hosted runners không tính vào nhóm build minutes dùng trên hạ tầng Atlassian**. Tuy nhiên, tổ chức vẫn trả **máy, CPU/RAM, disk, mạng, bảo mật, license/công cụ**, công vận hành và có thể có **phí Premium Runners/concurrency** theo gói hiện hành.

Vì vậy “không bị tính build minutes” **không đồng nghĩa hoàn toàn miễn phí** và không đồng nghĩa tự động có số bước chạy song song không giới hạn.

### 13.2. Limits và concurrency

Tài liệu **Runners** cập nhật năm 2026 mô tả:

- Self-hosted step có giới hạn thời gian **120 phút/step**.
- Thời gian ở **step queue** có giới hạn; tài liệu nêu khoảng **2,5 giờ** và **tối đa 1.000 steps trong queue**.
- Với loại **Free Runners**, tài liệu mô tả tối đa **100 runner** và các tính năng cơ bản.
- **Premium Runners** có thể nâng tới **1.000 runner** và bổ sung những chức năng như groups/concurrency/storage theo khả năng workspace.
- Với **Premium Runners**, concurrency được cấu hình theo workspace và có thể dẫn tới chi phí; số lượng runner đăng ký **khác** số build steps được phép chạy đồng thời.
- Những giới hạn theo gói/phiên bản có thể thay đổi và các trang tài liệu cũ có thể còn ghi số lượng 100 cho mỗi scope; cần kiểm tra trang **Runners/Workspace runners** và hợp đồng/gói đang áp dụng.

**Không đăng ký 20 runner rồi mặc định 20 pipeline steps sẽ luôn chạy đồng thời**. Scheduler còn xét labels, trạng thái runner, giới hạn concurrency, queue và tài nguyên host.

### 13.3. Dòng chờ workspace

~~~mermaid
flowchart LR
    A["Repo A: step cần pool.integration"] --> Q["Workspace global runner step queue"]
    B["Repo B: step cần pool.integration"] --> Q
    C["Repo C: step cần repo.checkout"] --> Q
    Q --> S{"Runner labels, availability, concurrency"}
    S -->|"Có runner phù hợp"| R["Chạy trên host được chọn"]
    S -->|"Bận/không phù hợp"| W["Chờ hoặc lỗi theo giới hạn"]
~~~

Workspace queue quản lý các steps self-hosted của workspace; **đổi runner từ repository scope sang workspace scope** không tự làm queue biến mất. Hãy quan sát **Queue analytics / Steps in queue** nếu workspace hỗ trợ và tính năng được bật.

### 13.4. Khi nào mở rộng pool?

Quan sát:

- Thời gian chờ queue ở giờ cao điểm.
- Tỷ lệ runner **Online/Offline**, mức CPU/RAM/disk và thời gian pull image.
- Workload từ nhiều repo có cạnh tranh một nhãn `pool.integration` không.
- Số build thất bại do thiếu tài nguyên, OOM hoặc timeout.
- Giới hạn runner/concurrency của gói và ngân sách.
- Nguy cơ runner duy nhất là **single point of failure** cho PR gates.

Chỉ thêm host khi **nút thắt thật sự là capacity**. Nếu job fail vì `runs-on` ghi sai nhãn hoặc runner chưa Online, thêm máy không xử lý lỗi căn bản.

## 14. Runner và pull request, merge checks, Pipelines

### 14.1. Runner không tự kích hoạt build

Runner nhận step khi Pipelines có trigger như:

- Push branch/default.
- Tạo hoặc cập nhật PR có pipeline `pull-requests`.
- Pipeline custom được khởi động thủ công.
- Tag/cron/schedule theo cấu hình.

Webhook Bitbucket có thể kích hoạt hệ thống CI ngoài, nhưng runner **không cần webhook tùy chỉnh** chỉ để nhận step được scheduler phân công từ Pipelines.

### 14.2. Build status của commit và PR

Luồng cộng tác:

~~~mermaid
flowchart TD
    A["Developer push feature branch"] --> B["Bitbucket Pipelines trigger"]
    B --> C["Step runs-on: self.hosted + labels"]
    C --> D["Runner thực thi test/build"]
    D --> E["Build status gắn commit/PR"]
    E --> F["Reviewer xem diff, tasks, approvals"]
    F --> G{"Merge checks đạt?"}
    G -->|"Không"| H["Sửa code/CI hoặc chờ runner"]
    H --> D
    G -->|"Có"| I["Người có quyền Merge"]
~~~

Một runner **Online** không có nghĩa tests đã chạy; một step **Successful** cũng không có nghĩa PR đã có đủ approvals. Với Bitbucket Cloud:

- **Free/Standard:** built-in merge checks có thể chỉ **cảnh báo**.
- **Premium:** muốn bắt buộc chặn merge khi checks chưa đạt cần bật **Prevent a merge with unresolved merge checks**, tùy chính sách đang áp dụng.
- Runner không được dùng để tự **vượt qua** kiểm tra build, reviewer, branch restriction hoặc policy bảo mật.

Nếu runner offline làm integration test chưa chạy, kết quả CI của **source commit hiện tại** có thể thiếu. Không dùng kết quả build của **commit cũ** để tuyên bố PR mới đủ điều kiện.

### 14.3. Lỗi kép do trigger chồng lấn

Nếu repo có cả branch pipeline và PR pipeline, một push có thể tạo hai builds. Nếu cả hai chọn cùng shared runner pool:

- Thời gian queue tăng.
- Image được pull nhiều lần, tốn CPU/bandwidth.
- Có thể xuất hiện nhiều build statuses với ý nghĩa khác nhau.
- Một external webhook/Jenkins job chạy thêm có thể lặp lại cùng kiểm thử.

Thiết kế trigger và labels có chủ đích, ghi rõ **test nào là điều kiện bắt buộc cho last commit**. Không giải quyết bằng cách bỏ qua test fail hoặc xóa merge checks.

## 15. Vận hành runner sau khi đăng ký

### 15.1. Theo dõi trách nhiệm vận hành

| Việc cần quản lý | Repository runner | Workspace runner |
| --- | --- | --- |
| Chủ sở hữu | Repo/dev team | Platform/DevOps team |
| Runner image/agent updates | Theo lịch repo và chính sách OS | Một lịch quản lý pool chung |
| CPU/RAM/disk monitoring | Theo workload của repo | Theo workload và queue nhiều repo |
| Log và incident | Repo owner + host operator | Platform team + repo gây lỗi |
| Credential rotation/replacement | Phạm vi runner repo | Phạm vi runner workspace |
| Security review | Code/secret của repository | Cross-repo trust boundaries |
| Capacity planning | Throughput riêng repo | Fairness/capacity tổng workspace |

### 15.2. Cập nhật phiên bản runner

Atlassian khuyến nghị luôn cập nhật runner để nhận bản vá và tính năng mới. Với Linux Docker:

1. Kiểm tra trạng thái job; **không chủ động làm chết build đang chạy** nếu không có change window.
2. Thông báo/đặt lịch bảo trì hoặc chuyển job sang runner khác trong pool.
3. Dừng container runner **đúng ID/name** theo quy trình.
4. Pull bản runner image được Atlassian hỗ trợ và đã được phê duyệt.
5. Khởi động lại bằng **cấu hình/command riêng của runner** được lưu an toàn.
6. Kiểm tra runner trở lại **Online**.
7. Chạy smoke test, theo dõi lỗi mới và khả năng rollback nếu có.

Không tự tạo thêm runner song song bằng cách dùng **cùng credential** từ lệnh cũ để “scale nhanh”. Với nhiều host, tạo danh tính mới theo quy trình.

### 15.3. Dừng, disable và thu hồi runner

**Dừng process trên host** khác **disable/delete bản ghi runner trên Cloud**:

- Dừng container/agent có thể khiến runner **Offline**; Cloud vẫn còn thông tin runner.
- Disable runner qua UI/API phù hợp có thể ngăn nhận job mới, nhưng vẫn cần xem đang có step nào thực thi.
- Delete runner là hành động quản trị có tác động tới pipeline steps còn tham chiếu nhãn.
- Khi thu hồi runner vì sự cố credential, cần **vô hiệu hóa/thu hồi credential**, dọn host và xem audit, không chỉ xóa tên trong YAML.

Trước khi xóa runner:

1. Kiểm kê những repositories và `runs-on` đang dùng nhãn của runner.
2. Chuyển workload sang pool thay thế hoặc có kế hoạch downtime.
3. Xác nhận không còn job quan trọng đang chạy.
4. Disable/delete theo đúng quyền và giao diện.
5. Dọn secrets, image/cache chứa dữ liệu nhạy cảm, log và host access theo runbook.
6. Cập nhật tài liệu vận hành và thông báo nhóm sở hữu.

## 16. Tình huống lựa chọn runner trong doanh nghiệp

### 16.1. Tình huống A: một repo cần database private

Nhóm Checkout có repository `checkout-api`, integration test cần PostgreSQL trong network test. Tổ chức muốn hạn chế môi trường này với duy nhất team Checkout.

**Lựa chọn:** một **repository runner** Linux Docker với label `repo.checkout`. Đăng ký từ `Repository settings → Runners`. Host chỉ có network access tới **test DB**, không phải production. PR pipeline chọn runner theo labels và dùng service container nếu phù hợp. Không cấp secret production cho test step.

**Vì sao không chọn workspace runner?** Vì yêu cầu cách ly rõ theo repo, trong khi dùng shared runner tăng phạm vi workload có thể tiếp xúc host.

### 16.2. Tình huống B: mười microservices cùng chạy unit test

Workspace `commerce` có nhiều repositories Node.js/Java. Mỗi team tự quản một runner sẽ tạo nhiều host nhàn rỗi và khó cập nhật bản vá đồng đều.

**Lựa chọn:** pool **workspace runners** Linux Docker, label `pool.integration`. Đăng ký từ `Workspace settings → Workspace runners`, phân công platform team giám sát/cập nhật, thêm host khi queue và concurrency thực tế là nút thắt.

**Điều kiện:** phải kiểm soát pull request scripts, secrets, quotas, cache và network host vì nhiều repo dùng chung tài nguyên.

### 16.3. Tình huống C: dự án iOS và Windows desktop

Repository mobile cần build bằng Xcode; repository desktop cần test PowerShell/Windows. Dù cùng workspace, **một Linux Docker runner không thay thế được hai hệ điều hành**.

**Lựa chọn:** tạo runner macOS với label `pool.ios` và Windows với label `pool.winbuild`, thuộc repository hoặc workspace tùy yêu cầu chia sẻ. Mỗi step dùng **`self.hosted` + đúng nhãn platform + custom label**, không bỏ qua loại runner.

### 16.4. Tình huống D: cần đổi runner repo sang runner workspace

Ban đầu `checkout-api` đăng ký riêng `repo.checkout`. Sau khi nhiều repo có nhu cầu tương tự, platform team muốn dùng chung.

~~~text
1. Đánh giá trust boundaries và secrets của repo cũ.
2. Chuẩn bị host/pool workspace độc lập.
3. Đăng ký workspace runner từ Workspace settings.
4. Đợi runner Online và chạy smoke test.
5. Thêm runs-on pool.integration vào một PR thử của checkout-api.
6. Xác minh build đúng commit/runner và CI status.
7. Chuyển các repo khác theo từng đợt.
8. Chỉ sau khi ổn định, disable/delete repo runner cũ và thu hồi credential.
~~~

Không “chuyển” bằng cách sửa field metadata của runner tại filesystem host, và không **xóa runner repo trước** khi chứng minh runner workspace đã chạy đúng.

## 17. Những lỗi thường gặp khi đăng ký và sử dụng

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Không thấy menu **Runners** trong repository | Chưa đủ quyền, chọn sai repository hoặc Pipelines chưa cấu hình | Kiểm tra Repository settings, admin permission và trạng thái Pipelines |
| Không thấy **Workspace runners** | Không ở Workspace settings hoặc thiếu workspace admin | Chuyển sang đúng workspace và xin quyền quản trị phù hợp |
| Đã tạo runner nhưng hiện **Unregistered** | Chưa chạy lệnh agent/token trên host hoặc agent chưa kết nối | Chạy đúng lệnh từ Runner installation, xem logs |
| Runner **Offline** | Process Docker/Java dừng, máy tắt, mất Internet | Kiểm tra host, service/container và HTTPS egress |
| Runner Online nhưng pipeline vẫn chạy Cloud | Step không có `runs-on` yêu cầu self-hosted | Thêm `runs-on` ở đúng step và commit YAML |
| `Currently no online runner available that matches...` | Nhãn không khớp, runner offline hoặc sai scope | Kiểm tra tất cả labels, online status, runner scope |
| Có `self.hosted` nhưng scheduler chọn sai loại | Thiếu `linux.shell`/`windows`/`macos`/`linux.arm64` | Chỉ định nhãn nền tảng đúng |
| `Docker feature is not supported on this runner` | Chọn Shell runner nhưng step yêu cầu Docker/Pipes/services | Dùng Linux Docker runner hoặc sửa pipeline theo runtime |
| Workspace runner Online nhưng repo không chọn được | Repo thuộc workspace khác, labels sai hoặc quyền/cấu hình không hợp lệ | Kiểm tra workspace ID, nhãn và pipeline target |
| Repo runner không dùng được bởi repo khác | Repository runner chỉ thuộc một repo | Đăng ký workspace runner mới nếu muốn dùng chung |
| Lệnh setup runner đã mất | Lệnh chỉ hiển thị lúc đăng ký | Theo runbook: dùng thông tin lưu an toàn hoặc tạo runner mới; không đoán token |
| Host thiếu Docker daemon | Chọn Linux Docker nhưng Docker không chạy/có quyền | Khởi động/cấu hình Docker theo host admin |
| Image pull thất bại | DNS, proxy, registry auth hoặc kiến trúc image sai | Kiểm tra outbound, registry access, architecture |
| Agent auth thất bại | Token sai/hết hạn/đã thu hồi hoặc đăng ký nhầm scope | Kiểm tra credentials an toàn, đăng ký lại khi cần |
| Runner chỉ kết nối sau khi tắt firewall | Outbound HTTPS bị chặn hoặc proxy chưa cấu hình | Sửa allowlist/CA/proxy, không tắt firewall toàn bộ |
| Build step treo ở queue dù runner Online | Runner bận, concurrency limit, nhãn không khớp | Xem queue analytics, steps in queue và giới hạn gói |
| Shared runner thường xuyên OOM | Nhiều workload, RAM/step size không phù hợp | Monitor host/containers; tăng capacity có kế hoạch |
| Linux Shell build lặp lại cho kết quả khác nhau | State/files/tool versions từ build cũ trên host | Clean working dir, chuẩn hóa toolchain, cô lập workloads |
| Runner Linux ARM không pull được build image | Image không có ARM64 manifest | Chọn image multi-arch/ARM64 phù hợp |
| Test cần Redis/Postgres services nhưng không khởi chạy | Chọn runner Shell hoặc thiếu `services` trong step | Chuyển Linux Docker, cấu hình service/readiness |
| Windows script báo Bash command not found | Step PowerShell dùng lệnh Linux | Viết script PowerShell hoặc cài tool đúng policy |
| PR có build fail nhưng vẫn merge | Cloud Free/Standard checks chỉ warning, Premium chưa enforce | Xem merge checks, branch restrictions và gói |
| PR không có build của commit mới | Runner offline/queue, trigger không chạy hoặc build status cũ | Chạy lại CI của SHA mới, không dùng status cũ |
| Có nghi ngờ credential lộ trong log | Lệnh đăng ký hoặc `docker inspect` bị chia sẻ | Thu hồi/đăng ký lại, kiểm tra audit và cleanup |
| Runner được xóa, nhiều pipelines fail | `runs-on` vẫn trỏ label/pool đã mất | Cập nhật YAML hoặc đăng ký pool thay thế trước khi xóa |

### Quy trình gỡ lỗi theo thứ tự

1. **Scope:** Runner thuộc repository hay workspace nào? Job bắt nguồn từ repo nào?
2. **Status:** Runner hiện Unregistered, Online, Offline hay disabled?
3. **Labels:** Có đủ `self.hosted`, platform label và custom label chính xác không?
4. **Host:** Docker/Java/Git/PowerShell/Bash và RAM/disk có đủ không?
5. **Network:** DNS/HTTPS/registry/firewall/proxy và TLS certificate có hoạt động không?
6. **Credential:** Agent dùng token đăng ký còn hợp lệ và gắn đúng runner?
7. **Queue:** Runner có rảnh không, concurrency/gói có giới hạn không?
8. **Pipeline:** YAML ở root repo và đúng branch/PR; `runs-on` nằm đúng step?
9. **Execution:** Image pull, clone, scripts, services, logs có lỗi riêng không?
10. **Security/CI:** Job có vượt quyền host/secret không và build status trên SHA hiện tại ra sao?

## 18. Bài thực hành: đăng ký từng phạm vi và kiểm tra điều phối

**Yêu cầu môi trường:** dùng workspace/repositories **sandbox** và máy host được cấp quyền. Không đăng ký runner thật vào hạ tầng production chỉ để học cú pháp. Người học có thể mô phỏng phần thiết kế/đọc YAML nếu chưa có quyền admin.

### Phần A — Repository runner

1. Mở repo sandbox `commerce/checkout-api-lab`.
2. Vào **Repository settings → Pipelines → Runners → Add runner**.
3. Chọn **Linux Docker x86_64**, tên `checkout-lab-runner` và custom label `repo.checkoutlab`.
4. Ghi lại **tên, scope, nhãn, platform** vào biên bản; không chụp token.
5. Thực thi lệnh đăng ký do Bitbucket cấp trên host sandbox.
6. Quan sát runner **Online** và chạy pipeline `smoke-repo-runner` (đổi nhãn trong YAML cho khớp `repo.checkoutlab`).
7. Xem log lệnh `git rev-parse`, xác minh commit SHA đúng.
8. Thử chạy YAML đó từ repo khác trong workspace **mà không có workspace runner cùng nhãn**; ghi nhận không thể dùng repository runner của repo đầu.

### Phần B — Workspace runner

1. Vào **Workspace settings → Pipelines → Workspace runners → Add runner**.
2. Chọn **Linux Docker x86_64**, tên `shared-lab-runner` và custom label `pool.lab`.
3. Chạy lệnh do Bitbucket sinh trên host/pool sandbox riêng.
4. Xác nhận **Online** trong danh sách **Workspace runners**.
5. Thêm pipeline `smoke-workspace-runner` với nhãn `pool.lab` vào **hai repositories sandbox** trong workspace.
6. Kích hoạt mỗi pipeline, kiểm tra log và runner được chọn.
7. Thử label không tồn tại như `pool.notregistered` trên branch sandbox; ghi nhận lỗi scheduler **không có runner phù hợp** (không để nhánh chính bị ảnh hưởng).
8. Xác minh repository ở **workspace khác** không thể coi runner workspace này như runner của nó.

### Phần C — Đánh giá bảo mật

1. Xác định ai có thể sửa `bitbucket-pipelines.yml` và ai có thể tạo runner.
2. Kiểm tra host có secret, Docker socket, mount hoặc network production nào không.
3. Đề xuất cách phân chia **pool.integration** và **pool.release** theo trust boundary.
4. Xác nhận lệnh đăng ký không nằm trong Git/CI logs.
5. Viết kế hoạch xử lý nếu host bị xâm nhập: disable runner, revoke credentials, rebuild host và rà audit.

### Bảng bằng chứng nghiệm thu

| Kiểm tra | Repository runner | Workspace runner |
| --- | --- | --- |
| Scope UI | Repository settings | Workspace settings |
| Runner identity | Tên/ID riêng | Tên/ID riêng |
| Default labels | `self.hosted` + nền tảng | `self.hosted` + nền tảng |
| Custom label | `repo.checkoutlab` | `pool.lab` |
| Agent Online | Có | Có |
| Smoke step successful | Có, trong repo sở hữu | Có, trên các repo sandbox cùng workspace |
| Repo khác dùng được? | Không, nếu không có runner phù hợp khác | Có trong cùng workspace khi labels phù hợp |
| Credential không lộ | Đạt | Đạt |
| CI status theo SHA | Đúng | Đúng |
| Chủ sở hữu/rollback | Repo owner xác định | Workspace/platform owner xác định |

## 19. Câu hỏi tự kiểm tra

1. **Repository runner khác workspace runner ở đâu?** Ở nơi đăng ký và phạm vi các repositories có thể chọn; repo runner chỉ thuộc một repo, workspace runner thuộc toàn workspace.
2. **Runner Online có nghĩa PR tự động chạy test không?** Không; pipeline trigger và `runs-on` phải được cấu hình đúng.
3. **Menu tạo repo runner nằm ở đâu?** `Repository settings → Pipelines → Runners → Add runner`.
4. **Menu tạo workspace runner nằm ở đâu?** `Workspace settings → Pipelines → Workspace runners → Add runner`.
5. **Nhãn tối thiểu cho Linux Docker x86_64?** `self.hosted` và `linux`.
6. **Nhãn dành cho Linux Shell?** `self.hosted` và `linux.shell`.
7. **Nhãn dành cho Linux Docker ARM64?** `self.hosted` và `linux.arm64`.
8. **Runner của repo A có thể dùng trực tiếp cho repo B cùng workspace không?** Không; chỉ workspace runner mới có phạm vi dùng chung theo mô hình này.
9. **Có nên ghi nguyên command runner setup vào README không?** Không; có credential đăng ký, chỉ hiện một lần trên UI.
10. **Runner Linux Docker cần gì về RAM host?** Atlassian nêu ít nhất **8GB**, cao hơn nếu workload lớn.
11. **Một runner có bao nhiêu custom labels theo hướng dẫn đăng ký?** Tối đa **10**, dùng lowercase alphanumerical và dấu chấm.
12. **Tại sao phải dùng thêm custom label khi nhiều runner cùng nền tảng?** Để chọn đúng pool/capability, tránh scheduler chọn bất kỳ runner nào cùng nhãn mặc định.
13. **Custom label có thay thế firewall hoặc quyền xem secret không?** Không, chỉ là scheduling filter.
14. **Linux Shell có hỗ trợ database service containers như Linux Docker không?** Không theo bảng so sánh runner.
15. **Có thể cho Windows runner chạy image Docker Linux theo cấu hình `image` thông thường không?** Không; Windows runner là PowerShell host runtime, phải dùng công cụ/script đúng nền tảng.
16. **Runner self-hosted không bị tính build minutes có nghĩa miễn phí hoàn toàn không?** Không; còn hạ tầng, vận hành và có thể có phí Premium Runners.
17. **Nếu có 10 runners, có chắc 10 steps chạy song song không?** Không; còn runner concurrency, queue, labels, tài nguyên host và gói.
18. **Vì sao repository runner nên được chọn khi có yêu cầu cách ly đặc biệt?** Thu hẹp phạm vi repo có thể đặt workload lên runner đó.
19. **Sau khi tạo runner trong giao diện nhưng chưa chạy command, thường ở trạng thái nào?** Unregistered, chưa Online.
20. **Nếu command bị lộ qua `docker inspect`, nên làm gì?** Coi là sự cố credential, thu hồi/đăng ký lại theo quy trình và rà host/log/audit.
21. **Runner Online nhưng `runs-on` có label khác thì sao?** Job không được chọn runner đó, có thể chờ rồi thất bại.
22. **Thay nhãn trong YAML có tự nâng quyền deploy không?** Không; deployment/secret/host permissions phải được kiểm soát riêng.

## 20. Checklist trước khi đưa runner vào sử dụng

**Quyết định và quyền**

- [ ] Đã chọn **repository** hay **workspace scope** theo nhu cầu sử dụng và cách ly.
- [ ] Xác định runner owner, host owner, runbook, ngân sách và nhóm chịu sự cố.
- [ ] Có repository/workspace admin được ủy quyền thực hiện đăng ký.
- [ ] Repository đã bật Pipelines và có `bitbucket-pipelines.yml` phù hợp.
- [ ] Đã xác định platform/runtime đúng loại workload.

**Host và đăng ký**

- [ ] Linux Docker host đủ RAM/Docker/disk và architecture tương thích (hoặc đủ prereqs Shell).
- [ ] HTTPS egress, DNS, TLS, proxy/registry được kiểm tra.
- [ ] Runner name và labels hợp lệ, không trùng ý nghĩa gây chọn sai pool.
- [ ] Lệnh setup do Bitbucket sinh đã được chạy **chỉ trên host được phê duyệt**.
- [ ] Lệnh chứa credential không ở Git/chat/screenshot/log chia sẻ.
- [ ] Runner **Online** ở đúng **Repository Runners** hoặc **Workspace Runners**.

**Điều phối và smoke test**

- [ ] `runs-on` chứa `self.hosted` + nhãn platform chính xác.
- [ ] Custom label phân biệt đúng repo/pool nếu cần.
- [ ] Custom smoke test đã chạy thành công trên runner mong muốn.
- [ ] Đã xác minh commit SHA và log step, không chỉ dựa vào trạng thái Online.
- [ ] Thử trường hợp no-match để hiểu hành vi scheduler ở sandbox.
- [ ] Khi có nhiều runners, hiểu scheduler có thể chọn **bất kỳ máy nào khớp**.

**Vận hành, bảo mật và CI/CD**

- [ ] Tách workloads nhạy cảm, không coi custom labels là security boundaries.
- [ ] Không cấp secrets production cho PR/untrusted build tùy ý.
- [ ] Cấu hình branch restrictions, PR review, merge checks và approvals theo policy.
- [ ] Có lịch cập nhật runner image/Java/Docker/OS và quét CVE.
- [ ] Giám sát host CPU/RAM/disk, runner status, queue và failed builds.
- [ ] Đã hiểu limits/concurrency và chi phí Free/Premium Runners hiện hành.
- [ ] Có kế hoạch disable/delete, thu hồi credential và migration khi đổi scope.

## 21. Tổng kết và tài liệu tham khảo

**Đăng ký runner đúng không chỉ là tạo một agent Online.** Bạn cần chọn đúng phạm vi, giữ an toàn credential, đặt labels chính xác, kích hoạt bằng `runs-on` và xác minh một bước Pipelines **thực sự chạy đúng host và commit**.

1. **Repository runner**: đăng ký trong **Repository settings → Pipelines → Runners**, chỉ phục vụ repository đó.
2. **Workspace runner**: đăng ký trong **Workspace settings → Pipelines → Workspace runners**, có thể phục vụ nhiều repositories cùng workspace.
3. Với cả hai, chọn **platform/architecture → name → labels → nhận command → chạy trên host → kiểm tra Online**.
4. **`runs-on`** dùng `self.hosted` và nhãn platform/custom; không sửa scope bằng cách chỉ đổi label.
5. **Credential setup chỉ hiện khi tạo** và phải được bảo vệ như secret.
6. **Runner Online ≠ build thành công ≠ PR được merge**; kết quả còn phụ thuộc Pipelines trigger, test scripts, code review, merge checks và quyền branch.
7. Workspace runner giúp tái sử dụng nhưng cần quản trị **cross-repository trust** chặt hơn; labels không thay thế security permissions.

**Nguồn Atlassian chính thức đã đối chiếu:**

1. [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/) — đường dẫn GUI repository/workspace, Add runner, tên, labels, lệnh cài và trạng thái Unregistered/Online.
2. [Runners — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — các nền tảng, phạm vi, hardware, queue, quota, Premium Runners và vận hành.
3. [Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/) — `runs-on`, labels cho Linux Docker/Shell/ARM64/Windows/macOS, size và Premium features.
4. [Set up runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/) — Docker command được sinh, host requirements, image pull và working directory.
5. [Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/) — JDK/Git/Bash, khởi động và giới hạn Shell runtime.
6. [Set up runners for Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/) — package, PowerShell và host prerequisites.
7. [Set up runners for macOS](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/) — agent trên macOS và toolchain.
8. [Bitbucket Runners Comparison — Atlassian KB, cập nhật 03/11/2026](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/) — Docker vs Shell, service containers, Pipes, architectures.
9. [Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/) — queue workspace, concurrency và giới hạn.
10. [Configure a runner to use a proxy](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/) — HTTPS proxy, Docker host/service và giới hạn truyền biến.
11. [Updating a runner version — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/updating-a-runner-version/) — dừng, cập nhật image/agent và khởi động lại.
12. [Troubleshoot Bitbucket Cloud runners — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/) — status, logs, cấu hình runner và image compatibility.
13. [No online runner matches required labels — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/) — chẩn đoán nhãn `self.hosted`, platform và custom label.
14. [Step options — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `runs-on` ở step, `size`, caches và runtime options.
15. [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — build status và khả năng enforce theo gói Cloud.

*Lưu ý phiên bản:* Bài được xây dựng theo tài liệu Atlassian cập nhật và đối chiếu trong **tháng 12/2026**. Số lượng runner, phí Premium Runners, phiên bản Java/Docker và tên menu có thể khác theo gói, tổ chức hoặc đợt triển khai. Đăng ký runner trên host thật, thêm credentials hoặc đổi quyền pipeline phải được chủ sở hữu hạ tầng cho phép; hãy thực hành trên **workspace/repository sandbox** trước khi đưa runner vào quy trình phát hành.
