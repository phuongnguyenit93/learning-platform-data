# Cấu hình mạng, proxy và truy cập tài nguyên nội bộ

> **Mô-đun:** `COLLABORATION_BITBUCKET` — cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, pull request, code review; ứng dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Runner  
> **Phạm vi:** **Bitbucket Cloud self-hosted Pipelines runners**, đặc biệt Linux Docker và các biến thể Linux Shell, Windows và macOS. Không áp dụng máy móc cho Bitbucket Data Center. Mọi hostname, subnet, repository, certificate và command có giá trị thử nghiệm là **giả định**; không thay firewall, Docker daemon hoặc proxy production khi chưa được phê duyệt.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích luồng kết nối giữa **Bitbucket Cloud**, runner host, runner agent, build container, service container, pipe và tài nguyên nội bộ.
2. Phân biệt lỗi runner **Offline/không nhận job** với lỗi **container đã chạy nhưng không truy cập được API, database, artifact registry hay Git server nội bộ**.
3. Liệt kê nhóm kết nối outbound cần kiểm tra: Bitbucket/Pipelines, các image registry, dependency repositories, secrets/deployment services và private endpoints.
4. Cấu hình `HTTP_PROXY`, `HTTPS_PROXY` và `NO_PROXY` đúng phạm vi; hiểu giới hạn **proxy authentication không được hỗ trợ** trong cấu hình Linux Docker runner Atlassian mô tả.
5. Xác định khác biệt giữa proxy của **runner container**, **Docker daemon trên host**, **build container**, **Docker service/DinD** và **pipes**.
6. Kiểm tra DNS, IP route, firewall/ACL, VPN, proxy, TLS certificate chain và HTTP response từ **đúng ngữ cảnh đang thất bại**.
7. Viết `bitbucket-pipelines.yml` sử dụng `runs-on` với labels phù hợp để chạy kiểm tra kết nối trên runner thực.
8. Nhận biết xung đột subnet Docker bridge và nguyên tắc thay dải IP một cách có kiểm soát.
9. Thiết kế quyền truy cập tài nguyên nội bộ theo **least privilege**, không coi self-hosted runner là nơi an toàn cho mọi branch/PR.
10. Ghi lại bằng chứng mạng đã redact, xây dựng runbook chẩn đoán và thực hành trên môi trường lab mà không ảnh hưởng production.

## 1. Vì sao dùng self-hosted runner để truy cập nội bộ?

Self-hosted runner cho phép Bitbucket Pipelines thực thi công việc **trên hạ tầng do tổ chức quản lý**, thay vì chỉ ở môi trường thực thi do Atlassian cung cấp. Ví dụ:

- Job integration test cần gọi API `https://api.staging.corp.example`, chỉ có trên VPN/LAN.
- Build cần tải dependency từ `https://packages.corp.example`.
- Deploy staging cần kết nối Kubernetes API hoặc máy chủ được phép.
- Security scan cần dữ liệu nội bộ nhưng không được mở public endpoint.
- Một job phải dùng công cụ hoặc môi trường máy chủ do tổ chức kiểm soát.

**Lợi ích mạng không tự động đi kèm khi đăng ký runner.** Runner host có route đến nội bộ **chưa bảo đảm** build container nhận được DNS, route, trust store và quyền tương ứng.

### Hai luồng mạng độc lập

```mermaid
flowchart LR
    BB["Bitbucket Cloud\nPipelines/API/Git"] <-->|"Outbound HTTPS / proxy"| H["Runner host / agent"]
    H -->|"Docker runtime"| C["Build container"]
    H -->|"Docker service"| D["Docker-in-Docker"]
    C -->|"LAN / VPN / proxy / firewall"| I["Internal API / DB / registry"]
    D -->|"Registry pull/push"| R["Image registry"]
    C -->|"External dependencies"| E["Package mirrors / services"]
```

Trong hệ thống thực có nhiều đường egress và gateway khác nhau. Một cách đơn giản để nhớ:

- **Control plane:** runner agent liên hệ Bitbucket Cloud để đăng ký/nhận công việc/gửi trạng thái.
- **Execution/data plane:** job tải source, image, dependencies, gọi nội bộ và ghi artifacts.
- **Destination services:** API/DB/registry kiểm tra network ACL, TLS, tài khoản/role và business authorization.

Một đường control plane thông suốt chỉ cho biết runner có thể kết nối với Bitbucket; **không xác nhận đường data plane tới internal API đã hoạt động**.

## 2. Chọn runner và hiểu nơi script thực thi

Bitbucket Cloud có runner scope **repository** và **workspace**. Runner một repository chỉ phục vụ phạm vi được cấu hình; workspace runner có thể phục vụ nhiều repo trong cùng workspace theo quyền và labels.

| Loại runner | Nơi script chạy | Cấu hình mạng cần quan tâm | Đặc điểm bảo mật |
| --- | --- | --- | --- |
| **Linux Docker (x64)** | Build container do Docker runtime điều phối | Host, runner container, Docker daemon, build/service/pipe networking | Tách container nhưng vẫn cần kiểm soát quyền Docker host |
| **Linux Docker ARM64** | Docker container trên host ARM64 | Tương tự Linux Docker, chú ý kiến trúc image | Phải chọn image hỗ trợ ARM |
| **Linux Shell** | Shell trực tiếp trên host | Host DNS, proxy, route, user/service environment | Script có quyền theo OS user trên host |
| **Windows Shell** | PowerShell trên Windows host | WinHTTP/WinINET/Git/JVM proxy theo client, Windows firewall | Credential store và quyền tài khoản chạy service |
| **macOS Shell** | Shell trên macOS host | Network/proxy theo host và process environment | Cần chính sách runner host, keychain và quyền OS |

Tài liệu Atlassian **Configure a runner to use a proxy** chỉ áp dụng trực tiếp cho **Linux Docker runner**. Với **shell runner**, phải cấu hình proxy theo **host và tiến trình runner**. Không sao chép nguyên lệnh `docker container run -e ...` để “cấu hình” Windows/Linux Shell.

### 2.1. Runner không đồng nghĩa build container

Khi thử:

```text
Host OS:
  DNS api.staging.corp.example -> OK
Runner container:
  curl https://api.staging.corp.example -> OK
Build container:
  curl https://api.staging.corp.example -> FAIL
Docker service/DinD:
  docker pull registry.corp.example/... -> FAIL
```

Đây là chuỗi quan sát **có thể xảy ra**, không phải kết quả mẫu bắt buộc. Runner **Online** và host truy cập tốt không loại trừ lỗi riêng của build hoặc Docker service.

### 2.2. Labels và scheduler

Mỗi step sử dụng `runs-on` phải khớp **tất cả labels** của ít nhất một runner có quyền nhận job.

| Loại | Labels nền tảng thường dùng |
| --- | --- |
| Linux Docker | `self.hosted`, `linux` |
| Linux Shell | `self.hosted`, `linux.shell` |
| Windows | `self.hosted`, `windows` |
| macOS | `self.hosted`, `macos` |
| Linux Docker ARM64 | `self.hosted`, `linux.arm64` |

Có thể thêm nhãn tùy chọn, ví dụ `corp.network`, để chọn pool truy cập LAN/VPN. **Nhãn chỉ hỗ trợ chọn runner, không phải network ACL hay cơ chế bảo mật thay firewall**.

Ví dụ Linux Docker:

```yaml
pipelines:
  custom:
    internal-network-check:
      - step:
          name: Check private service from build container
          runs-on:
            - self.hosted
            - linux
            - corp.network
          script:
            - ./scripts/check-internal-network.sh
```

Trong ví dụ, `scripts/check-internal-network.sh` là file dự án **phải tự tạo, review và cấp quyền thực thi**. Runner phải thật sự có custom label `corp.network`; nếu không có, step sẽ chờ hoặc thất bại theo trạng thái scheduler.

### 2.3. Kiểm tra trạng thái trước khi debug network của job

Bitbucket Cloud: **Repository settings → Pipelines → Runners**, hoặc **Workspace settings → Pipelines → Workspace runners**.

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Unregistered** | Đã tạo runner nhưng chưa từng đăng ký/chạy thành công |
| **Online** | Runner agent hoạt động và có thể sẵn sàng nhận job |
| **Offline** | Runner tắt, mất kết nối hoặc không hoạt động |
| **Disabled** | Đã vô hiệu hóa, scheduler không giao step |
| **Unhealthy** | Runner có tình trạng cần can thiệp (theo UI/loại runner) |

Nếu chưa có runner Online khớp labels, **đừng vội sửa DNS nội bộ của build container** vì build có thể chưa từng khởi chạy. Bắt đầu từ trạng thái runner, labels, runner logs và scheduler.

## 3. Lập ma trận kết nối trước khi chỉnh firewall/proxy

Một sơ đồ kết nối tốt ghi rõ **nguồn**, **đích**, **port**, **chủ sở hữu**, **cách xác thực** và **môi trường**.

| Nguồn | Đích minh họa | Hướng/port phổ biến | Cần kiểm tra |
| --- | --- | --- | --- |
| Runner agent/host | `bitbucket.org` và các endpoints Atlassian | Outbound HTTPS/TCP 443, tùy endpoint | DNS, egress firewall, TLS, proxy |
| Runner host/Docker daemon | Atlassian image registries | Outbound HTTPS/TCP 443 | Docker pull, proxy daemon, certificate |
| Build container | Bitbucket clone/API | Outbound HTTPS/TCP 443 hoặc SSH/TCP 22 nếu dùng SSH | Git proxy/credentials/CA |
| Build container | `api.staging.corp.example` | HTTPS/TCP 443 nội bộ | Split DNS, route/VPN, network policy |
| Build container | `db-test.corp.example` | TCP/5432 ví dụ | ACL, user, TLS, DB permission |
| Build container | `packages.corp.example` | HTTPS/TCP 443 | Proxy/NO_PROXY, CA, authentication |
| Docker service/DinD | `registry.corp.example` | HTTPS/TCP 443 | DinD DNS, registry CA, auth |
| Windows/Linux Shell process | Internal API | Theo ứng dụng | Host network và identity của service user |

**Không phải tất cả dịch vụ đều cần mở inbound từ internet vào runner.** Với mô hình runner liên hệ Bitbucket, đầu tiên kiểm tra các kết nối **outbound từ nơi chạy**; nếu triển khai có webhook/callback hoặc reverse proxy riêng thì chúng có yêu cầu khác và phải được đánh giá riêng.

### 3.1. Allowlist không phải bảng IP tĩnh mãi mãi

Atlassian hướng dẫn kiểm tra **[IP ranges](https://ip-ranges.atlassian.com/)** và **[IP addresses for runners behind corporate firewalls](https://support.atlassian.com/bitbucket-cloud/docs/ip-addresses-for-runners-behind-corporate-firewalls/)**. IP/domain có thể thay đổi; DNS và tài liệu chính thức phải được rà soát định kỳ.

Không copy danh sách IP từ một bài hướng dẫn cũ rồi mở toàn bộ firewall. Xác định:

1. Ai là nguồn thực sự (runner host/build container/Atlassian infrastructure)?
2. Loại luồng nào cần allowlist (outbound host tới Cloud, hoặc inbound server nếu có yêu cầu)?
3. Đích tên miền nào và domain nào dùng để tải images?
4. Proxy doanh nghiệp có DNS, TLS inspection hay access policy không?
5. Có quy trình giám sát/thay đổi allowlist theo cập nhật Atlassian không?

**Không nhầm** IP ranges của cloud-hosted Pipelines với **IP nguồn egress của self-hosted runner**, thường do NAT/proxy của mạng doanh nghiệp quyết định khi đi đến internal services.

### 3.2. Phụ thuộc image registry

Một Linux Docker runner có thể cần pull images như runner image, pause/auth-proxy/clone helpers và image build. Atlassian liệt kê các domain registry liên quan như `docker-public.packages.atlassian.com`, `docker-hub.packages.atlassian.com` và `k8s-docker.packages.atlassian.com` (theo runtime/cấu hình).

Không hard-code một danh sách rồi coi vĩnh viễn; kiểm tra các domain **thực sự xuất hiện trong logs** cùng tài liệu **[Artifactory domains to allow](https://support.atlassian.com/bitbucket-cloud/kb/artifactory-domains-to-allow-when-running-self-hosted-runners-under-a-firewall/)**.

## 4. Cấu hình proxy cho Linux Docker runner

Khi runner host ở mạng doanh nghiệp chỉ cho phép egress qua HTTP forward proxy, phải tách **proxy của agent** khỏi proxy của các tiến trình khác.

Theo [Configure a runner to use a proxy](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/), runner container có thể nhận `HTTP_PROXY` và `HTTPS_PROXY` thông qua `docker container run`. Agent liên hệ Bitbucket bằng HTTPS nên **ít nhất cần `HTTPS_PROXY`** trong mạng bắt buộc proxy HTTPS.

### 4.1. Minh họa bổ sung vào lệnh cài runner được Bitbucket sinh

```bash
# ĐÂY LÀ CÁC TÙY CHỌN BỔ SUNG, KHÔNG PHẢI LỆNH RUNNER ĐẦY ĐỦ.
# Chèn vào docker container run được Bitbucket tạo cho runner của bạn.
-e HTTP_PROXY="http://proxy.corp.example:3128" \
-e HTTPS_PROXY="http://proxy.corp.example:3128" \
-e NO_PROXY="localhost,127.0.0.1,.corp.example"
```

**Không chạy ba dòng `-e` đơn lẻ.** Lệnh khởi tạo đầy đủ cần các biến registration, tên container, volumes và image theo UI chính thức. Lệnh Bitbucket sinh có thể chứa **OAuth runner credentials**, phải giữ kín. Không paste lệnh đăng ký đầy đủ lên PR, chat hoặc tài liệu công khai.

**Chú ý URL proxy:** `HTTPS_PROXY=http://proxy...` là mẫu thông thường cho HTTP forward proxy dùng phương thức **CONNECT** để chuyển TLS tới đích; chuỗi URL proxy bắt đầu bằng `http://` không có nghĩa kết nối ứng dụng tới `https://bitbucket.org` không được mã hóa. Quy định chính xác phụ thuộc hạ tầng proxy.

### 4.2. Proxy requiring authentication

Tài liệu cấu hình proxy của **Linux Docker runner** ghi rõ **“Proxies requiring authentication are not supported.”** Vì vậy:

- Không giả định runner agent hỗ trợ proxy Basic/NTLM/Kerberos chỉ bằng URL `http://user:password@proxy`.
- Không hard-code user/password trong lệnh `docker run -e`: lệnh có thể lộ qua process arguments, shell history và Docker inspect.
- Khi mạng chỉ có proxy cần xác thực, phối hợp với quản trị mạng xây dựng đường egress **được phê duyệt**, ví dụ proxy upstream cho phép identity của runner qua ACL riêng, thay vì tự tắt xác thực.
- Cần phân biệt **HTTP client trong build** có hỗ trợ auth proxy hay không với **runner agent** do Atlassian quản lý; khả năng của công cụ một không bảo đảm hỗ trợ của công cụ kia.

### 4.3. Không đưa runner OAuth credentials vào log

Các tham số `ACCOUNT_UUID`, `REPOSITORY_UUID`, `RUNNER_UUID`, `OAUTH_CLIENT_ID` và `OAUTH_CLIENT_SECRET` được cấp qua workflow đăng ký. Đặc biệt `OAUTH_CLIENT_SECRET` là bí mật để kết nối runner, không được đưa vào file Markdown, artifact, CI log, screenshot hoặc lệnh debug gửi cho mọi người.

Nếu đã lộ, thực hiện quy trình **thu hồi/recreate/rotate runner credentials** theo hướng dẫn Bitbucket và security team; xóa text khỏi tài liệu không xóa mọi bản sao đã phát tán.

## 5. Proxy có nhiều lớp: vì sao runner Online nhưng job không ra internet?

### 5.1. Năm bối cảnh cần phân biệt

| Bối cảnh | Ai dùng mạng? | Cấu hình điển hình | Kết quả dễ nhầm |
| --- | --- | --- | --- |
| **Host OS** | Docker daemon, Git/apt trên host | Systemd/Docker daemon proxy, DNS/CA host | Host `curl` tốt nhưng build không tốt |
| **Runner container/agent** | Agent liên hệ Bitbucket | `HTTP_PROXY`/`HTTPS_PROXY` lúc start runner | Runner Online, job vẫn không có proxy |
| **Build container** | `script`/`git`/npm/Maven/Gradle | Workspace/repo/deployment variables hoặc image/env phù hợp | `npm ci` fail, agent vẫn Online |
| **Service containers/pipe** | PostgreSQL/Redis/DinD, pipes | Service config/client variables theo support | App step tốt, Docker pull hoặc pipe fail |
| **Remote destination** | Registry/internal API/DB | ACL, trust store, listener, authentication | Có HTTP 403/401 dù route tốt |

### 5.2. Runner-start proxy không tự lan sang build

Atlassian nêu giới hạn rõ: `HTTP_PROXY` và `HTTPS_PROXY` đặt **lúc start runner container** **không tự truyền** vào build container hoặc các pipes/other service containers. Do đó:

```text
Runner:
  HTTPS_PROXY=http://proxy.corp.example:3128
  --> agent kết nối Bitbucket được

Build:
  HTTPS_PROXY không có
  --> curl/npx/npm/maven truy cập public dependency có thể thất bại
```

Nếu build cần proxy, cấu hình **đúng scope pipeline variable** (workspace/repository/deployment) hoặc cấu hình client được hỗ trợ.

- Chỉ dùng workspace proxy variable nếu toàn bộ repos thực sự dùng cùng đường egress.
- Với repo cần nội bộ/private, repository variables giúp tránh ảnh hưởng repo khác.
- Với deployment secrets, áp dụng môi trường phù hợp; **không dùng proxy URL chứa password** như variable non-secured.
- `NO_PROXY` chỉ ảnh hưởng client **có hỗ trợ chuẩn này**; kiểm tra thực tế của cURL/Git/Java/npm/Docker.

### 5.3. Docker service có cơ chế kế thừa đặc biệt

Atlassian mô tả Docker service có thể nhận proxy runner làm mặc định nhưng các biến proxy cấp workspace/repository/service **có thể ghi đè** cấu hình đó. Một Docker service/DinD do bạn tùy chỉnh cũng có môi trường riêng.

Điều này không mâu thuẫn với nguyên tắc **không truyền tự động vào mọi build container và pipe**. Khi Docker image pull thất bại, xác định **ai thực hiện pull**: host Docker daemon, Docker service hoặc build script. Chỉnh `HTTPS_PROXY` cho runner agent mà không chẩn đoán đường pull thực tế thường không đủ.

### 5.4. Host Docker daemon không dùng cấu hình proxy của build

Docker daemon có network stack và process environment riêng. Nếu runner host không thể pull runner/helper images, kiểm tra cấu hình proxy Docker Engine theo tài liệu Docker chính thức.

Ví dụ chẩn đoán trên host lab (không in credentials):

```bash
docker version
docker info
docker image ls

# Thử chỉ khi registry/domain được quản trị mạng cho phép.
# RUNNER_IMAGE là image:tag CHÍNH XÁC từ lệnh cài do Bitbucket sinh.
test -n "$RUNNER_IMAGE" || { echo "RUNNER_IMAGE is not configured" >&2; exit 1; }
docker pull "$RUNNER_IMAGE"
```

**Không tự suy đoán tag `latest` hoặc giá trị `RUNNER_IMAGE`.** Trong thực tế lấy image:tag chính xác từ lệnh cài runner của Bitbucket và đặt vào biến trước khi thực hiện; không copy runner registration credentials vào lệnh kiểm tra. Nếu image pull lỗi, đọc hostname thật trong error rồi kiểm tra DNS/firewall/proxy/TLS **của Docker daemon**, không kết luận do Bitbucket Pipelines YAML.

## 6. NO_PROXY và đường đi trực tiếp tới tài nguyên nội bộ

Nhiều tổ chức yêu cầu Internet đi qua proxy nhưng **dịch vụ nội bộ** cần đi trực tiếp qua LAN/VPN. Các HTTP clients thông dụng có thể hỗ trợ `NO_PROXY` hoặc `no_proxy` để bypass proxy đối với host/domain nhất định.

```text
HTTP_PROXY=http://proxy.corp.example:3128
HTTPS_PROXY=http://proxy.corp.example:3128
NO_PROXY=localhost,127.0.0.1,api.staging.corp.example,.corp.example
```

**Đây là ví dụ theo thông lệ client**, không phải cam kết rằng mọi công cụ và runner runtime đều hiểu đồng nhất ký tự `.corp.example`, wildcard, cổng hoặc CIDR.

### 6.1. Cách thiết kế NO_PROXY an toàn

1. Ưu tiên hostname/FQDN cụ thể như `api.staging.corp.example` thay vì mở bypass cho mọi domain.
2. Nếu dùng domain suffix, thử chính xác behavior của cURL, Git, JVM và Docker Engine đang sử dụng.
3. Không mặc định tất cả clients hỗ trợ CIDR hoặc wildcard `*` theo cùng cách.
4. Không thêm `bitbucket.org` vào NO_PROXY nếu đường ra Bitbucket **bắt buộc** phải qua proxy.
5. Không thêm `localhost` với ý nghĩ rằng nó trỏ tới host runner; bên trong container nó thường chỉ **chính container đó**.
6. Đừng coi `NO_PROXY` là firewall rule: dù client bypass proxy, route và ACL vẫn phải được cấu hình.
7. Có kiểm soát thay đổi khi proxy/domain nội bộ đổi tên.

### 6.2. So sánh có và không proxy bằng cURL

Chỉ thử với endpoint lab được cấp phép:

```bash
# Kiểm tra DNS trước
getent hosts api.staging.corp.example || true

# Thử với proxy theo environment (nếu có)
curl --silent --show-error --head --max-time 10 \
  https://api.staging.corp.example/health

# Thử bypass proxy cho đúng host lab để khoanh vùng
curl --silent --show-error --head --noproxy api.staging.corp.example \
  --max-time 10 https://api.staging.corp.example/health
```

Dùng `--head` chỉ khi endpoint có hỗ trợ phương thức **HEAD**. Một endpoint trả HTTP 405 có thể vẫn phục vụ GET bình thường; khi đó sử dụng GET nhẹ phù hợp và tránh tạo side effect.

**Không** tự in response body của health API nếu chứa thông tin nhạy cảm. Khi log debug, chỉ cần DNS result, IP đã được cho phép báo cáo, HTTP status, thời gian và lỗi TLS/network đã redact.

## 7. Kiểm tra DNS, route, TCP và HTTP theo đúng lớp mạng

Một lỗi “không kết nối được” có ít nhất bốn lớp khác nhau:

1. **DNS:** hostname có phân giải được sang địa chỉ được phê duyệt?
2. **Route/TCP:** có đường đi qua VPN/LAN và ACL cho port đích?
3. **TLS:** kết nối HTTPS xác minh được certificate chain và hostname?
4. **Ứng dụng:** nhận HTTP 200/401/403/404 hay lỗi nghiệp vụ?

Kiểm tra **theo thứ tự từ thấp lên cao**, và thực hiện từ **đúng nơi đang bị lỗi**.

### 7.1. Ma trận chẩn đoán theo nơi chạy

| Vị trí thử | Lệnh hoặc công cụ | Ý nghĩa |
| --- | --- | --- |
| Runner host Linux | `getent hosts`, `ip route`, `curl` | Baseline mạng của host |
| Runner container | `docker exec`, công cụ có sẵn trong image | Mạng agent, không đồng nhất với build |
| Build container | Lệnh bên trong `script` của step Pipelines | Kết quả quan trọng cho job |
| Docker service/DinD | Docker client/service logs | Khả năng pull/push registry từ service |
| Runner Windows | `Resolve-DnsName`, `Test-NetConnection`, `Invoke-WebRequest` | Mạng theo tài khoản/process Windows |
| Internal API/DB | Access/firewall/application logs | Server có nhận request không, lỗi auth nào? |

Không giải quyết vấn đề bằng cách chỉ chạy `curl` trên laptop developer rồi nói “mạng runner ổn”. Máy developer có thể dùng VPN khác, DNS khác và quyền mạng khác.

### 7.2. DNS trên Linux build container

Ví dụ lab:

```bash
# Nếu image có getent hoặc nslookup
getent hosts api.staging.corp.example || true
nslookup api.staging.corp.example || true

# Xem route nội bộ ở môi trường có lệnh ip (không phải image nào cũng có)
ip route || true
```

`|| true` trong **bài chẩn đoán** cho phép thu thập thêm kết quả ngay cả khi một tiện ích chưa được cài; không nên dùng mẫu này với **bước kiểm tra bắt buộc** trong CI vì có thể che lỗi thật.

Các tình huống:

- `NXDOMAIN`: hostname không có trong DNS view của container, hoặc dùng sai domain.
- `SERVFAIL` / `timeout`: DNS resolver không truy cập được hoặc server không xử lý.
- Trả IP public thay vì IP nội bộ: khả năng split-horizon DNS chưa đúng.
- Trả IP nội bộ nhưng TCP không đi: kiểm tra route, proxy, network policy/ACL.
- Host resolve được nhưng build container không resolve: DNS Docker container khác host; xem `/etc/resolv.conf` có được tạo đúng và Docker DNS forwarding.

Không tự thay DNS của host sang public resolver nếu hệ thống dùng **private DNS zones**; làm vậy có thể khiến các domain nội bộ càng không resolve.

### 7.3. TCP/HTTPS

```bash
# Kiểm tra HTTPS trong container; thất bại phải được ghi nhận
curl --silent --show-error --head \
  --connect-timeout 5 --max-time 15 \
  https://api.staging.corp.example/health
```

Nếu health endpoint chỉ hỗ trợ GET, dùng GET nhẹ, không tác động dữ liệu. Phân biệt kết quả:

| Kết quả | Tầng gợi ý lỗi |
| --- | --- |
| `Could not resolve host` | DNS |
| `Connection refused` | Đích có thể không lắng nghe port hoặc chặn chủ động |
| `No route to host` | Routing/subnet/firewall |
| `Connection timed out` | Đường mạng/ACL hoặc service không phản hồi |
| `SSL certificate problem` | CA/trust/hostname/chain/TLS inspection |
| HTTP `401/403` | Đường HTTP đã tới server/proxy, vấn đề auth/authorization/policy |
| HTTP `404` | Đã có HTTP response, path hoặc route có thể sai |
| HTTP `502/503/504` | Reverse proxy/upstream/service đang lỗi |

**HTTP 401 không chứng minh DNS/proxy “hỏng”**; thường nghĩa là lớp mạng và HTTP đã đủ tốt để server từ chối truy cập. Tìm hiểu ai trả 401 (proxy hay internal service) qua response headers/logs đã được phép xem.

### 7.4. Đối chiếu server-side

Nếu client báo `timeout`, kiểm tra server access log xem có request đến chưa:

- **Không có access log:** lỗi có thể nằm trước web server (DNS, route, firewall, proxy, load balancer).
- **Có access log và HTTP 403:** kiểm tra authentication, client certificate, WAF/ACL.
- **Có access log 200 nhưng pipeline thất bại:** kiểm tra response parser, shell exit code và bước tiếp theo.
- **Có access log nhưng response rất chậm:** xem ứng dụng, DB, thread pool và network latency.

Không mặc định “không có access log” nghĩa là Bitbucket Cloud không khởi chạy pipeline; hãy đối chiếu runner/step logs.

## 8. Proxy và TLS inspection: tin cậy CA nội bộ đúng cách

Doanh nghiệp có thể dùng proxy TLS inspection hoặc internal CA phát hành chứng chỉ cho `https://packages.corp.example`. Khi container không tin cậy CA đó, log có thể xuất hiện:

```text
curl: (60) SSL certificate problem: unable to get local issuer certificate
fatal: unable to access 'https://bitbucket.org/...': SSL certificate problem
x509: certificate signed by unknown authority
PKIX path building failed
```

Từ khóa lỗi khác nhau theo cURL, Git, Go hoặc Java. Một lỗi có `x509` không tự khẳng định server bị tấn công; cũng có thể trust store thiếu CA cần thiết.

### 8.1. Kiểm tra chứng chỉ an toàn

Từ máy lab được phép truy cập, không đưa chứng chỉ client hoặc private key vào log:

```bash
# Kiểm tra chuỗi chứng chỉ mà endpoint cung cấp.
openssl s_client \
  -connect api.staging.corp.example:443 \
  -servername api.staging.corp.example \
  -showcerts </dev/null
```

Kiểm tra SAN/hostname, issuer, hạn sử dụng và chain. Lệnh trên hiển thị certificate metadata; nếu hệ thống cần qua forward proxy thì công cụ và cách truyền CONNECT phải điều chỉnh theo policy.

### 8.2. Giải pháp đúng: tin cậy CA được phê duyệt

Tùy môi trường:

- **Linux host:** cài corporate root/intermediate CA vào trust store OS theo hướng dẫn distribution.
- **Linux build image:** chuẩn bị base image có CA hợp lệ, không dựa vào host đã cài CA.
- **Git client:** có thể cấu hình `http.sslCAInfo` trỏ tới CA bundle được phê duyệt.
- **Java/Gradle/Maven:** JVM có thể dùng truststore khác OS; kiểm tra cấu hình `javax.net.ssl.trustStore` hoặc CA của runtime.
- **Docker daemon:** Docker registry CA được cấu hình **riêng** theo tài liệu Docker Engine.
- **Windows:** cấu hình root CA trong Windows certificate store; Git for Windows có thể sử dụng `schannel` phù hợp.

Ví dụ **chỉ cho môi trường đã được cấp certificate**:

```bash
git -c http.sslCAInfo=/etc/ssl/certs/corp-approved-ca.pem \
  ls-remote https://bitbucket.org/acme-engineering/checkout-api-training.git HEAD
```

CA path minh họa, file phải thực sự tồn tại trong **nơi chạy lệnh**. Request Git tới repo private còn cần credentials hợp lệ; một lỗi 401/403 sau khi hết lỗi TLS chứng tỏ phải kiểm tra thêm authentication.

### 8.3. Không “chữa” TLS bằng cách tắt xác minh

Không dùng các mẫu dưới đây như cách sửa lâu dài:

```bash
# CÁC CÁCH LÀM KHÔNG AN TOÀN — KHÔNG THỰC HIỆN:
# curl -k https://internal.example
# GIT_SSL_NO_VERIFY=1 git clone ...
# git config --global http.sslVerify false
```

Tắt TLS verification có thể tạo khả năng man-in-the-middle, đặc biệt khi qua proxy. Atlassian có nhắc một số tùy chọn bỏ xác minh nhằm xử lý lỗi chứng chỉ, nhưng cách đáng tin cậy là **sửa chain, hostname và CA store** theo chính sách.

## 9. Docker bridge, localhost và truy cập host nội bộ

### 9.1. Localhost là một namespace riêng

Trong build container:

- `localhost` / `127.0.0.1` thường trỏ về **chính container đó**.
- `localhost` của một DinD container trỏ về DinD container, không phải runner host.
- Host OS có thể chạy API trên `127.0.0.1:8080` nhưng build container không tự truy cập được.
- Các service containers có network topology riêng; dùng service hostname hoặc tài liệu network của runtime phù hợp thay vì đoán.

Đừng cấu hình `API_BASE_URL=http://localhost:8080` để gọi một server trên runner host nếu chưa xác minh network namespace. Dùng một **hostname nội bộ được DNS doanh nghiệp quản lý** hoặc thiết kế service discovery rõ ràng.

### 9.2. host.docker.internal

Một số môi trường Docker hỗ trợ hostname `host.docker.internal` và cơ chế `host-gateway`; Atlassian có KB cho trường hợp **container lồng nhau** cần nói chuyện với Docker host và tùy chọn `--add-host=host.docker.internal:host-gateway`.

Tuy nhiên:

- Không mặc định Bitbucket tự cấu hình hostname này cho **mọi** loại runner/build/pipe.
- Không trông chờ `host.docker.internal` truy cập được từ máy khác trong LAN.
- Mở kết nối từ build tới runner host có rủi ro vượt ranh giới isolation; cần thiết kế ACL rõ.
- Với Docker Shell runner không có container, dùng cách cấu hình OS host thích hợp.

### 9.3. Xung đột địa chỉ Docker bridge và corporate LAN

Một nguyên nhân khó nhận biết: dải IP Docker bridge trùng với subnet doanh nghiệp.

Ví dụ:

```text
Corporate network: 172.17.10.0/24
Docker bridge:     172.17.0.0/16

Build container route tới 172.17.10.50:
  -> route nhầm vào Docker bridge
  -> không đến LAN service mong muốn
```

Đây là ví dụ mạng **giả định**. Theo KB Atlassian [Docker in Docker is unable to connect to local hostnames](https://support.atlassian.com/bitbucket-cloud/kb/docker-in-docker-is-unable-to-connect-to-local-hostnames/), trùng dải Docker bridge có thể gây lỗi `No route to host` dù runner container có mạng.

### 9.4. Điều tra trước khi đổi subnet

Trên **host lab** (người có quyền OS):

```bash
ip route
docker network ls
docker network inspect bridge
```

Trong **build container** có tiện ích phù hợp:

```bash
ip route || true
getent hosts api.staging.corp.example || true
```

So sánh các route với CIDR mạng nội bộ thật từ network team. Nếu trùng, quản trị viên có thể lập kế hoạch đổi Docker bridge subnet sang dải **không xung đột** theo Docker Engine documentation; Atlassian nêu ví dụ cấu hình `bip` trong `daemon.json`.

**Không thay ngay `/etc/docker/daemon.json` hoặc restart Docker daemon trên production** chỉ vì thấy `172.17`. Việc thay bridge làm gián đoạn container và ảnh hưởng nhiều workload; cần inventory toàn bộ Docker networks, maintenance window, backup cấu hình và kế hoạch rollback. Nếu host không bị overlap, chỉnh `bip` không giải quyết DNS/TLS.

## 10. Registry, Git và dependency mirrors cần đường mạng riêng

Một job có thể chạy được `curl https://bitbucket.org` mà vẫn fail ở các bước khác.

### 10.1. Pull image lúc runner bắt đầu

Với Linux Docker runner, hệ thống cần tải images của runner/helpers và image `image:` của bước build. Docker daemon trên host hoặc Docker service có thể truy cập registry khác nhau.

| Lỗi | Nơi nên kiểm tra |
| --- | --- |
| `docker pull` trên host bị timeout | Host Docker daemon proxy/CA/DNS/firewall |
| Runner container start nhưng không được `Online` | Registration/agent proxy/runner logs |
| Build `Unable to pull image` | Image registry access, daemon/container runtime |
| Dockerfile `FROM registry.corp.example/...` fail | Docker service/DinD registry network/auth/CA |
| Maven/npm/Gradle dependency timeout | Build container proxy, package mirror, HTTP client |
| Git clone fail vì certificate | Clone context, Git trust store, TLS inspection |
| Git push fail 401/403 | Credentials/permissions, không chỉ network |

### 10.2. Private Docker registry

Nếu cần pull/push image qua registry nội bộ:

1. Runner host hoặc Docker service phải resolve registry hostname.
2. Có route tới port đúng, thường HTTPS 443.
3. Tin cậy **CA đúng** cho registry.
4. Có registry credentials ở secret store có quyền tối thiểu.
5. Docker client/daemon thực thi pull có quyền và môi trường được cấu hình.
6. Không ghi password trong Dockerfile, `bitbucket-pipelines.yml` hoặc `docker inspect` log.
7. Tránh dùng `--insecure-registry` để bỏ xác minh TLS, trừ ngoại lệ được security phê duyệt và giới hạn lab.

Atlassian có cơ chế cấu hình custom registry cho helper images, với các biến như `PAUSE_IMAGE`, `AUTH_PROXY_IMAGE`, `CLONE_IMAGE`; đây là **tính năng cụ thể cho Linux Docker runner**, không thay thế tùy ý bằng image lưu local host.

### 10.3. Git clone và push-back

Runner có thể clone qua HTTPS từ Bitbucket theo workflow riêng, trong khi script tự `git push` cần cơ chế proxy và **credentials riêng** phù hợp. Atlassian nêu rằng push-back qua Git HTTP không hỗ trợ khi thiếu cấu hình authentication; phải cấu hình Git proxy/HTTPS auth theo hướng dẫn hoặc dùng SSH khi mạng cho phép.

Với SSH:

- Port tiêu chuẩn thường là **22/TCP**, nhưng có thể bị chặn bởi firewall.
- Host key verification phải bật; lưu known hosts đúng, không tự bật `StrictHostKeyChecking=no` cho mọi kết nối.
- SSH key phải được cấp quyền hẹp, lưu ở cơ chế được Bitbucket hỗ trợ và rotate theo quy trình.
- Không trông chờ `HTTPS_PROXY` của cURL cũng giúp SSH đi qua proxy.

### 10.4. Khi dùng repository dependency mirror

Ví dụ job chạy `npm ci` ở mạng chỉ cho phép registry nội bộ:

- Cấu hình npm registry URL trong scope thích hợp, có DNS/CA phù hợp.
- Nếu registry dùng proxy, xác định proxy config ở npm/node process.
- Không đưa token registry vào `.npmrc` được commit; dùng secure variable hoặc secret manager.
- Kiểm tra lockfile và integrity theo policy; proxy/mirror không thay quy trình supply-chain security.

## 11. Viết pipeline chẩn đoán mạng chỉ chạy trên runner lab

Đây là ví dụ không thực hiện deploy, không sửa firewall, không cần credential production. Runner phải được đăng ký với labels `self.hosted`, `linux` và custom `corp.network`.

### 11.1. Custom pipeline thử HTTPS tới nội bộ

```yaml
image: atlassian/default-image:4

pipelines:
  custom:
    network-diagnostics:
      - step:
          name: Check internal staging from self-hosted Docker build
          runs-on:
            - self.hosted
            - linux
            - corp.network
          script:
            - echo "Checking DNS and HTTPS from the build container"
            - getent hosts api.staging.corp.example
            - curl --silent --show-error --head --connect-timeout 5 --max-time 15 https://api.staging.corp.example/health
```

**Giới hạn của ví dụ:** image phải có `getent` và `curl`; nếu không, chọn image kiểm thử được team phê duyệt và đã chứa sẵn công cụ. Endpoint `/health` phải cho phép phương thức HEAD hoặc đổi sang GET nhẹ được duyệt. Một HTTP 401/403 được trả về có thể là **bằng chứng mạng đã thông** nhưng lệnh pipeline vẫn bị coi là không đạt tùy cách kiểm tra kết quả; không sửa thành “thành công” khi yêu cầu nghiệp vụ chưa được đáp ứng.

### 11.2. Cần phân biệt lỗi ở step nào

Tạo các step **riêng hoặc điều kiện an toàn** cho:

1. DNS/public egress tới Bitbucket.
2. Internal DNS theo split-horizon.
3. TCP/HTTPS tới API staging.
4. Package mirror test.
5. Docker registry pull (chỉ khi runner hỗ trợ Docker service và có quyền).
6. Ứng dụng integration test có xác thực.

Một pipeline có `curl` thành công ở step A trên Atlassian-hosted infrastructure **không** kiểm chứng step B dùng self-hosted runner có đường mạng giống nhau. Mỗi step phải có `runs-on` phù hợp và kiểm tra ngay trong execution environment thực.

### 11.3. Tính an toàn của custom pipeline

Đừng cho một người bất kỳ chạy diagnostics từ branch chứa script chưa được review trên runner có quyền nội bộ rộng. Với repository nhạy cảm:

- Chỉ cho phép code đã review điều khiển runner có access nội bộ.
- Dùng nhãn riêng cho pool staging, không dùng cùng pool production nếu không cần.
- Không lưu `DEPLOY_TOKEN` production trong workspace/repository variables.
- Hạn chế lệnh chẩn đoán đọc secrets hoặc liệt kê nội bộ quá mức.
- Ghi log tối thiểu, không gửi raw response từ endpoint nhạy cảm vào Bitbucket logs.

## 12. Shell runner và Windows: proxy cấu hình trên host

### 12.1. Linux Shell

Linux Shell runner thực thi script trên **host OS**, vì vậy proxy, CA, DNS, route và `PATH` của **process runner và shell build** mới là cơ sở.

Ví dụ **chỉ minh họa biến cho một tiến trình** trên máy lab:

```bash
export HTTP_PROXY="http://proxy.corp.example:3128"
export HTTPS_PROXY="http://proxy.corp.example:3128"
export NO_PROXY="localhost,127.0.0.1,.corp.example"

# Bước kiểm tra không có secrets
curl --silent --show-error --head --max-time 10 https://bitbucket.org
```

Các biến chạy trong **terminal tương tác** có thể khác biến của runner được khởi chạy bởi **systemd/service user**. Nếu shell runner chạy dưới service, kiểm tra service unit/environment và cách propagate biến vào process. Không yêu cầu mọi máy Linux phải dùng Docker.

### 12.2. Windows PowerShell runner

Proxy có thể được cấu hình ở Windows OS/service hoặc theo client. Ví dụ kiểm tra trong PowerShell session **lab**:

```powershell
Resolve-DnsName api.staging.corp.example
Test-NetConnection api.staging.corp.example -Port 443

# Chỉ cấu hình cho tiến trình PowerShell hiện tại; không phải cấu hình runner service vĩnh viễn.
$env:HTTPS_PROXY = "http://proxy.corp.example:3128"
$env:NO_PROXY = "localhost,127.0.0.1,.corp.example"

Invoke-WebRequest -Uri "https://api.staging.corp.example/health" -Method Head
```

`Invoke-WebRequest` là ví dụ của PowerShell và behavior proxy/TLS khác theo Windows PowerShell 5.x vs PowerShell 7+, .NET và OS. Với runner chạy như Windows service, cấu hình proxy cần đúng identity/process, không suy từ profile của tài khoản quản trị viên. Không chạy `netsh winhttp reset proxy` trên production để thử khi chưa có change approval.

### 12.3. macOS Shell

Tương tự Linux Shell, xác minh network settings/profile, service account, DNS resolver và CA trust. Không áp dụng cờ `-e HTTPS_PROXY` của Docker runner như cấu hình cho macOS Shell.

### 12.4. Không trộn Docker services vào shell runner

Atlassian ghi rõ các **service containers** như Docker service trong Pipelines không được shell runners hỗ trợ theo cùng cách Linux Docker runner. Nếu YAML có `services: - docker` nhưng dùng `linux.shell` hoặc `windows`, kiểm tra feature compatibility, không coi đó là network error đơn thuần.

Cần Docker commands trên shell host thì phải xem cơ chế Docker Engine do host tự quản lý và quyền tương ứng; đừng mở Docker daemon qua TCP không TLS chỉ để “cho lệnh chạy được”.

## 13. Giảm rủi ro khi runner có quyền vào mạng nội bộ

Runner đặt trong LAN/VPN là một **điểm thực thi mã**. Nếu repository cho phép sửa pipeline hoặc script tùy tiện, người có quyền chạy CI có thể khiến job gọi các endpoint mà runner truy cập được. Vì vậy “runner trong intranet” không tự đồng nghĩa “runner an toàn”.

### 13.1. Các lớp kiểm soát cần có

| Lớp | Biện pháp nên áp dụng |
| --- | --- |
| **Repository và branch** | Branch restrictions, PR review, merge checks, tránh chạy script chưa tin cậy trên runner nhạy cảm |
| **Runner scope/labels** | Tách runner test và production; labels phản ánh chức năng, không được coi là ACL |
| **Host/container** | OS cập nhật, tách tài khoản runner, giảm privileged access và Docker socket khi có thể |
| **Network egress** | Firewall/ACL chỉ đến host/port cần thiết, không mở toàn bộ VPC/LAN |
| **Destination auth** | mTLS/IAM/token scope tối thiểu; mạng thông không đồng nghĩa có quyền ứng dụng |
| **Secrets** | Secured variables theo deployment, secret manager hoặc OIDC khi phù hợp |
| **Logs/artifacts** | Không in credential, response body nhạy cảm; có retention và phân quyền |
| **Giám sát** | Theo dõi runner Online, job queue, TLS/network errors, truy cập bất thường |
| **Incident** | Thu hồi runner credential, isolate máy, rotate service account khi nghi xâm nhập |

Một cấu hình runner có quyền Docker socket hoặc chạy shell trên host có thể cho script phạm vi rất rộng. **Đừng chạy pull request từ fork không tin cậy trên cùng runner có quyền kết nối production**. Tách nhóm runner, tài khoản cloud và vùng mạng theo độ tin cậy của mã.

### 13.2. Network ACL nên dựa vào đích cụ thể

Không mở `0.0.0.0/0` tới database nội bộ chỉ để một pipeline test chạy. Nên giới hạn:

- Source zone/runner subnet hoặc security group được quản trị.
- Destination service FQDN/IP được xác nhận.
- Port cần dùng (ví dụ HTTPS 443 tới staging API; DB 5432 chỉ khi thật sự cần).
- Ingress/egress theo hướng kết nối.
- Môi trường (test/staging/production), account và thời hạn.
- Audit log và owner của rule.

`NO_PROXY` không thay firewall; user có quyền chạy code vẫn có thể tạo traffic trực tiếp nếu network ACL cho phép. Cần kiểm soát từ tầng mạng.

### 13.3. Secrets, proxy và credential trong log

Không in:

```bash
# Các lệnh sau được liệt kê để NHẬN DIỆN RỦI RO; KHÔNG chạy khi có secrets.
# env
# printenv
# set -x
# docker inspect <runner-container>    # Có thể chứa environment/credential
# curl -v -H "Authorization: Bearer ACTUAL_TOKEN" ...
```

Khi cần đưa kết quả cho nhóm network hoặc Atlassian Support, redaction `Authorization`, `Proxy-Authorization`, cookies, runner OAuth credentials, private DNS zones và response body nhạy cảm. Một screenshot cấu hình runner có thể chứa thông tin access không nên xuất hiện trong Jira ticket mở rộng.

### 13.4. Khi cần máy chủ nội bộ có độ tin cậy cao

Nếu runner chỉ cần gọi **một API staging**, đừng đặt runner trong mạng có đường tới toàn bộ production. Nên cấp một **service identity** chỉ có quyền đọc/ghi tài nguyên cần thiết. Khi cần deploy production, phân luồng qua deployment steps có kiểm soát và IAM/OIDC/approval thay vì cấp permanent admin token cho mọi CI job.

## 14. Chẩn đoán nhanh theo triệu chứng

| Hiện tượng | Khả năng cao | Bước kiểm tra đầu |
| --- | --- | --- |
| Runner **Offline** | Agent tắt, registration/network/proxy tới Atlassian | Runner status + runner.log + HTTPS outbound |
| Runner **Unregistered** | Chưa start/đăng ký thành công | Lệnh khởi tạo chính thức và credential |
| Runner **Disabled** | Bị quản trị viên vô hiệu hóa | Runner settings, không sửa firewall |
| “No online runner matches labels” | Không có runner đúng scope/labels Online | `runs-on` vs labels trong UI |
| Step chờ rất lâu | Runner bận, queue, concurrency limit | Scheduler queue + runner status |
| Runner Online, `curl internal` fail | Build container route/DNS/proxy/CA | Test trong **build step**, không chỉ host |
| Docker pull timeout khi start | Docker daemon không đến registry | Host Docker proxy, DNS, registry hostname |
| Image pull `401/403` | Registry auth hoặc policy | Registry credential, permission |
| Image pull `toomanyrequests` | Registry rate limit | Registry quota/auth/mirror được phép |
| `Could not resolve host` | DNS view sai/không truy cập resolver | DNS trong build container và host |
| DNS ra IP public thay vì private | Split-horizon DNS/VPN | Resolver và chính sách nội bộ |
| `No route to host` | Route/ACL hoặc trùng Docker bridge subnet | So `ip route`/bridge CIDR |
| `Connection timed out` | Firewall/proxy/route/service quá chậm | Access log bên đích, TCP route |
| `Connection refused` | Port không lắng nghe hoặc chặn chủ động | Port/listener, proxy upstream |
| `407 Proxy Authentication Required` | Proxy đòi xác thực | Network team, khả năng hỗ trợ runner |
| `403 Forbidden` từ proxy | ACL/policy egress | Proxy logs và policy |
| HTTP `401/403` từ API | Application authentication/authorization | Xác định ai trả code và scope |
| HTTPS `certificate verify failed` | CA thiếu, hostname mismatch, TLS interception | Certificate chain + trust store |
| Git clone TLS lỗi nhưng cURL tốt | Git CA bundle riêng | Git config/OS CA, không tắt verify |
| Java test PKIX error | JVM truststore khác hệ điều hành | Java truststore, image CA |
| `npm ci` timeout | Build proxy/registry DNS/CA | npm registry và build env |
| `docker build` không pull base image | Docker service/DinD proxy/registry | Service logs, proxy override |
| Pipe không đến `localhost` của build | Pipe là container khác | Kiểm tra topology và service discovery |
| API trên runner host không đến được từ build | Loopback namespace khác | Internal hostname hoặc host-gateway được duyệt |
| Docker dind chỉ không đến một subnet | Overlapping bridge CIDR | Network routes, Docker networks |
| Windows host đến được, Windows runner fail | Service account/process proxy và trust khác user login | Runner service context |
| SSH `Permission denied` | Git SSH key/access, không chỉ mạng | Known hosts, key scope/rights |
| Runner bật nhưng deployment 403 | Cloud IAM/secret/deployment permission | Vai trò người chạy và service account |
| Đổi proxy nhưng runner vẫn dùng giá trị cũ | Container/service chưa restart theo change | Kiểm tra process env, restart có kế hoạch |
| Build có proxy nhưng nội bộ chậm | `NO_PROXY` không đúng hoặc proxy đi vòng | So thử proxied/direct và proxy logs |

### 14.1. Thứ tự chẩn đoán giúp tránh sửa sai tầng

```mermaid
flowchart TD
    START["Pipeline step thất bại"] --> RUNNER{"Runner Online và khớp labels?"}
    RUNNER -- "Không" --> CONTROL["Kiểm tra registration / agent logs / proxy tới Bitbucket"]
    RUNNER -- "Có" --> CONTEXT{"Lỗi ở đâu?"}
    CONTEXT -- "Pull image/clone" --> REG["Kiểm tra host Docker daemon, registry, Git auth/CA"]
    CONTEXT -- "Build script" --> DNS{"DNS nội bộ resolve?"}
    DNS -- "Không" --> FIXDNS["Kiểm tra Docker DNS/split-horizon"]
    DNS -- "Có" --> TCP{"TCP/port có kết nối?"}
    TCP -- "Không" --> ROUTE["Firewall/route/VPN/Docker CIDR/proxy"]
    TCP -- "Có" --> TLS{"TLS verify?"}
    TLS -- "Không" --> CA["Chứng chỉ/CA/trust store"]
    TLS -- "Có" --> AUTH["HTTP status, auth và business behavior"]
    CONTEXT -- "Docker service/pipe" --> SERVICE["Kiểm tra network context riêng của service/pipe"]
```

Bước kiểm tra phải thu thập bằng chứng **từ context bị lỗi**, không thay đổi DNS, firewall, credential và routing cùng lúc khiến không biết sửa nào tạo ra kết quả.

## 15. Case study: runner Online nhưng không gọi được staging API

### 15.1. Bối cảnh

Nhóm Commerce dùng Bitbucket Cloud repository `checkout-api-training`, runner Linux Docker trong mạng nội bộ:

```text
Workspace: acme-engineering
Repository: checkout-api-training
Runner type: Linux Docker
Runner labels: self.hosted, linux, corp.network
Internal endpoint: https://api.staging.corp.example/health
Corporate proxy: http://proxy.corp.example:3128
Expected result: HTTP 200 from health endpoint (lab)
```

Lúc 10:00, UI hiển thị runner **Online**. Pipeline thực thi tới step smoke test, nhưng `curl` báo `Could not resolve host: api.staging.corp.example`.

### 15.2. Phân tích từng lớp

| Bằng chứng giả định | Ý nghĩa |
| --- | --- |
| Runner Online | Control plane tới Bitbucket đã hoạt động |
| Host `getent hosts` trả IP private | Host nhìn được DNS nội bộ |
| Build `getent hosts` không resolve | Vấn đề nằm ở resolver/network của build |
| Proxy variables chỉ có trên runner container | Build không tự kế thừa proxy và DNS của agent |
| Internal DNS zone chỉ được corporate resolver biết | Build cần DNS setup phù hợp |
| Chưa có request ở API access log | Lỗi xảy ra trước khi tới service |

Kết luận hợp lý: **không nên thay `DEPLOY_TOKEN` hoặc cấp quyền API**, vì lỗi xảy ra **trước authentication**. Network admin kiểm tra Docker DNS forwarding/split DNS, route tới resolver và chính sách DNS cho container, rồi xác minh lại từ step.

### 15.3. Sau khi sửa DNS: xuất hiện lỗi khác

Giả sử `getent` đã resolve đúng `10.20.30.40` (IP minh họa), nhưng `curl` báo certificate unknown CA.

Lúc này **không quay lại sửa DNS** vì phân giải đã đạt. Chuyển tới kiểm tra TLS:

1. Kiểm tra issuer và chain của `api.staging.corp.example`.
2. Xác nhận CA nội bộ được tổ chức cấp và tin cậy.
3. Thêm CA đã duyệt vào **build image** (không chỉ runner host).
4. Khởi chạy lại step và xác nhận TLS thành công.
5. Nếu nhận HTTP 401, kiểm tra application auth theo contract health API.

### 15.4. Giả sử sau cùng nhận HTTP 200

Một lần `curl` trả HTTP 200 chỉ xác nhận **health endpoint đang phục vụ request hiện tại**. Bài test integration còn phải chạy, kiểm tra CI artifacts và nếu là deployment thì kiểm tra trạng thái dịch vụ và quyền. **Không đánh đồng “mạng hoạt động” với “ứng dụng đã phát hành an toàn”.**

### 15.5. Mẫu báo cáo incident

```text
Date/time (UTC and local timezone):
Workspace / repository (redact if sensitive):
Pipeline run / step:
Runner UUID (redacted/authorized):
Runner type + version:
Runner labels and scope:
Failing execution context (host / agent / build / DinD / pipe):
Destination hostname and port:
Expected behavior:
Observed error category (DNS / TCP / TLS / HTTP / auth):
Proxy and NO_PROXY presence (never print credentials):
DNS answer (redacted if private):
Route/firewall evidence:
HTTP status / latency:
Relevant sanitized runner/build/service logs:
Root cause:
Change approved by:
Fix deployed:
Readback/verification step:
Rollback and next monitoring:
```

Không gửi full `docker inspect` hoặc raw process environment vào issue tracker công khai; runner registration secrets và proxy credentials có thể lộ.

## 16. Bài thực hành tổng hợp

### 16.1. Điều kiện thực hành

Chỉ sử dụng **Bitbucket Cloud repository lab** có quyền hợp lệ và **runner lab** tách khỏi production. Network admin cung cấp các endpoint kiểm tra đã được phê duyệt. Không tự tạo route, firewall rule hoặc DNS zone trên hạ tầng thật.

Chuẩn bị:

- Một runner Linux Docker có label riêng `corp.network`; hoặc Linux Shell/Windows tùy hạ tầng lab.
- Repository chứa `bitbucket-pipelines.yml`, branch không nhạy cảm.
- Endpoint lab `https://api.staging.corp.example/health` được phép truy cập.
- Optional corporate proxy lab `http://proxy.corp.example:3128` không dùng thông tin xác thực thật.
- Các công cụ `curl` và DNS lookup trong image được phê duyệt.
- Quyền xem Runner settings, pipeline step logs và network logs đã redact.

### 16.2. Nhiệm vụ A — Bản đồ kết nối

1. Vẽ ít nhất năm thành phần: Bitbucket Cloud, runner host, runner agent, build container và internal endpoint.
2. Thêm Docker daemon/service nếu dùng Linux Docker.
3. Xác định connection nào **outbound** và connection nào **private LAN/VPN**.
4. Ghi hostname/port/protocol/owner cho từng kết nối, không dùng dữ liệu thật nhạy cảm.
5. Chỉ ra vì sao runner Online chưa chứng minh build kết nối được nội bộ.

### 16.3. Nhiệm vụ B — Runner labels và scheduling

1. Ghi scope runner: repository hay workspace.
2. Xác nhận type Linux Docker/Linux Shell/Windows.
3. So labels trong UI với `runs-on`; ví dụ Linux Docker: `self.hosted` + `linux` + `corp.network`.
4. Chạy một custom pipeline lab; xác nhận step đã chạy trên runner đúng.
5. Nếu runner không Online, đọc runner logs đã redact trước khi sửa YAML network test.

### 16.4. Nhiệm vụ C — Proxy theo lớp

1. Ghi **có/không** cấu hình `HTTPS_PROXY` trên runner container; không ghi giá trị có password.
2. Xác minh Docker daemon host có cần proxy để pull image không.
3. Kiểm tra build container có biến proxy theo scope phù hợp không.
4. So route qua proxy và bypass với internal endpoint bằng cách an toàn.
5. Tìm hiểu điều kiện cần `NO_PROXY`, đồng thời nhận biết nó không thay firewall.
6. Nếu proxy đòi xác thực, giải thích hạn chế chính thức của Linux Docker runner và đề xuất giải pháp với network admin.

### 16.5. Nhiệm vụ D — DNS, route và TLS

1. Chạy `getent hosts` hoặc `Resolve-DnsName` **từ môi trường phù hợp**.
2. Thử HTTPS HEAD/GET nhẹ theo API contract.
3. Phân biệt lỗi DNS, TCP timeout, TLS unknown CA và HTTP 401.
4. Nếu host resolve nhưng build không resolve, điều tra Docker DNS/split-horizon.
5. So dải Docker bridge với nội bộ trên host lab, không tự đổi dải IP.
6. Xác định cách đưa CA nội bộ đã phê duyệt vào trust store của **đúng client**.
7. Không dùng `curl -k` hoặc `git sslVerify=false` như cách sửa production.

### 16.6. Nhiệm vụ E — Registry và bảo mật

1. Kiểm tra hostname registry mà Docker đang cần pull.
2. Phân biệt host daemon pull với Docker service/DinD pull.
3. Chọn token/credential có phạm vi thấp nhất để registry auth.
4. Không in `Authorization`, `Proxy-Authorization` hay runner OAuth secret.
5. Đề xuất ACL chỉ cho phép runner lab truy cập API staging, không mở production DB.
6. Nêu cách thu hồi runner credentials khi nghi đã bị lộ.

### 16.7. Rubric đánh giá

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Chọn runner đúng | Type, scope, labels và trạng thái phù hợp |
| Phân tích mạng | Sơ đồ host/agent/build/service/internal endpoint |
| Proxy | Phân biệt rõ runner, Docker daemon và build container |
| NO_PROXY | Có thử proxied/direct và hiểu giới hạn client |
| DNS | Xác định resolver tại context thật |
| TCP/route | Chẩn đoán đúng timeout, refused, no route |
| TLS | Kiểm tra CA/hostname, không bỏ certificate verification |
| Registry | Xác định bên thực hiện pull và auth tương ứng |
| Bảo mật | Không lộ secret, không mở firewall rộng |
| Troubleshooting | Có thứ tự, log đã redact và root cause |
| Khả năng xác minh | Chạy lại step lab và ghi kết quả sau sửa |
| Tính chính xác | Không kết luận runner Online = nội bộ OK |

### 16.8. Câu hỏi tự kiểm tra

1. Control plane và execution/data plane của runner khác nhau ở đâu?
2. Vì sao runner Online vẫn có thể thất bại khi gọi API staging?
3. `runs-on` cần khớp những nhãn nào cho Linux Docker? Linux Shell?
4. Phân biệt repository runner và workspace runner về phạm vi.
5. Proxy cấu hình trên runner container có tự truyền tới build container không?
6. Docker daemon trên host nhận proxy từ workspace variables của Pipelines không?
7. Docker service/DinD có thể bị proxy variables khác ghi đè không?
8. Atlassian nói gì về proxy yêu cầu authentication đối với Linux Docker runner?
9. Với shell runner, proxy nên cấu hình ở đâu?
10. Vì sao `NO_PROXY` không thay thế route và firewall?
11. Vì sao `localhost` của build container thường không trỏ tới runner host?
12. `host.docker.internal` có được mặc định bảo đảm trên mọi runner không?
13. Xung đột Docker bridge CIDR với LAN gây triệu chứng gì?
14. Vì sao không nên sửa `daemon.json` trên production khi chưa có change window?
15. Một lỗi `Could not resolve host` thuộc lớp nào?
16. Khi đã có HTTP 401, bạn cần điều tra network hay authorization?
17. Khi `curl` pass nhưng Git clone báo TLS error, cần kiểm tra gì?
18. Vì sao Java truststore có thể khác CA trên OS?
19. Tại sao nên trust corporate CA thay vì dùng `curl -k`?
20. Khi Docker image pull thất bại, phải xem host daemon hay DinD?
21. Tại sao không nên hard-code địa chỉ IP Atlassian vào firewall vĩnh viễn?
22. Runner cần truy cập private API có nhất thiết phải mở inbound từ Internet tới runner không?
23. Vì sao pipeline code từ fork không tin cậy không nên chạy trên runner có quyền production?
24. Những trường nào cần redact khi gửi incident report?
25. HTTP 200 từ health API đã chứng minh deploy thành công chưa?
26. Bạn sẽ kiểm chứng một thay đổi proxy mà không in secret bằng những bước nào?

## 17. Tài liệu tham khảo chính thức

Các nguồn dưới đây dành cho **Bitbucket Cloud**, cùng tài liệu Docker/Git cho những lớp mạng tương ứng:

- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): loại runner, phạm vi workspace/repository, giới hạn và môi trường thực thi.
- [Atlassian — Configure a runner to use a proxy](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/): Linux Docker runner `HTTP_PROXY`/`HTTPS_PROXY`, Docker daemon, Docker service, hạn chế build/pipe propagation và proxy requiring authentication.
- [Atlassian — IP addresses for runners behind corporate firewalls](https://support.atlassian.com/bitbucket-cloud/docs/ip-addresses-for-runners-behind-corporate-firewalls/): IP ranges, DNS và firewall khi runner kết nối Bitbucket.
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, labels, Linux Docker/Shell/Windows/macOS, runner options.
- [Atlassian — Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/): đăng ký runner, chọn nền tảng, runner labels và phạm vi.
- [Atlassian — Troubleshoot Bitbucket Cloud runners](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-runners/): Online/Offline, runner logs, clone, Docker image pull, SSL và lỗi network.
- [Atlassian — Docker in Docker is unable to connect to local hostnames](https://support.atlassian.com/bitbucket-cloud/kb/docker-in-docker-is-unable-to-connect-to-local-hostnames/): trùng Docker bridge subnet, triệu chứng `No route to host` và quy trình đánh giá network.
- [Atlassian — Use your Docker images in self-hosted runners](https://support.atlassian.com/bitbucket-cloud/docs/use-your-docker-images-in-self-hosted-runners/): helper images, custom registries, domains và giới hạn.
- [Atlassian — Artifactory domains to allow when running self-hosted runners under a firewall](https://support.atlassian.com/bitbucket-cloud/kb/artifactory-domains-to-allow-when-running-self-hosted-runners-under-a-firewall/): các image registry hosts có thể cần allowlist.
- [Atlassian — SSL certificate problem: self-signed certificate in certificate chain](https://support.atlassian.com/bitbucket-cloud/kb/ssl-certificate-problem-self-signed-certificate-in-certificate-chain-error-in-git/): Git CA bundle, Windows schannel và TLS inspection.
- [Atlassian — Linux Shell runner service](https://support.atlassian.com/bitbucket-cloud/kb/setup-linux-shell-runners-as-a-service/): tiến trình runner service và môi trường host.
- [Atlassian — Docker feature not supported on shell runners](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-the-docker-feature-is-not-supported-on-this-self/): giới hạn service containers theo platform.
- [Docker — Configure the daemon with a proxy](https://docs.docker.com/engine/daemon/proxy/): proxy theo Docker Engine, tách với proxy của build script.
- [Docker — Networking overview](https://docs.docker.com/engine/network/): bridge/container network, DNS và định tuyến.
- [Git — git-config](https://git-scm.com/docs/git-config): proxy và CA/TLS trong Git client.

> **Ghi nhớ:** Self-hosted runner **Online** chỉ nói lên runner agent đã sẵn sàng, không có nghĩa job có thể chạm được mọi tài nguyên nội bộ. Kiểm tra kết nối từ **đúng tầng** (host, agent, build, DinD/service, pipe), cấu hình proxy theo phạm vi hỗ trợ, phân biệt `NO_PROXY` với firewall, xác minh DNS → TCP → TLS → HTTP và kiểm soát quyền vào LAN theo **least privilege**. Không tắt xác minh chứng chỉ hoặc đưa runner secrets vào logs để “sửa nhanh”.
