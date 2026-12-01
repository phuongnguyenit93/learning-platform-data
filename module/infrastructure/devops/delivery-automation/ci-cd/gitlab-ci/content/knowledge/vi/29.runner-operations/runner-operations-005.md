# Mạng, proxy, DNS và chứng chỉ nội bộ của runner

## Mục tiêu

Sau bài này, bạn có thể chẩn đoán kết nối của GitLab Runner qua mạng nội bộ, cấu hình proxy cho đúng thành phần, kiểm tra phân giải DNS và cài CA nội bộ vào đúng trust store. Bạn sẽ biết cách phân biệt lỗi kết nối của runner manager, Docker daemon, helper container và job container; kiểm tra TLS/SNI; và xử lý các endpoint GitLab, registry, artifact storage cùng dịch vụ nội bộ mà không tắt xác minh chứng chỉ.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Runner thường hoạt động trong mạng doanh nghiệp có proxy, DNS riêng, firewall và CA nội bộ. Một cấu hình chỉ đúng ở máy host chưa chắc đúng bên trong container hoặc pod chạy job.

## Xác định các thành phần cần kết nối

Trước khi thay đổi proxy hay DNS, hãy xác định request được gửi từ thành phần nào. Với Docker executor, luồng thường gồm:

```mermaid
flowchart TD
    A[GitLab Runner manager] -->|Poll API / nhận job| B[GitLab instance]
    A -->|Yêu cầu tạo container| C[Docker daemon]
    C -->|Pull image| D[Container registry]
    A --> E[Helper container]
    E -->|Clone source / tải artifact| B
    E --> F[Job container]
    F -->|Dependency / API / deploy| G[External services]
    F -->|Upload artifact / cache| B
```

Những luồng này có thể đi qua proxy và trust store khác nhau:

| Thành phần | Kết nối thường gặp | Cấu hình cần xem |
| --- | --- | --- |
| Runner manager/service | GitLab API, long polling, API endpoints | Proxy và CA của tiến trình `gitlab-runner`; DNS/firewall trên host. |
| Docker daemon | Registry để pull job/helper/service images | Proxy và CA của daemon/host; registry trust. |
| Helper container | Git clone/fetch, artifact, cache, GitLab endpoints | DNS, proxy và CA mà helper image sử dụng. |
| Job container | Package registry, dependency mirrors, API, deploy targets | Biến proxy, DNS và trust store trong image của job. |
| Service container | Database, message broker hoặc dịch vụ phụ trợ | Network alias, DNS và cấu hình TLS của service. |
| Kubernetes executor | Kubernetes API, node registry, pod egress | Kết nối runner manager tới cluster, container runtime trên node và DNS/network policy của pod. |

Đừng mặc định proxy được đặt cho runner service sẽ tự động áp dụng cho Docker daemon hoặc mọi job container. Mỗi thành phần có thể là một tiến trình hoặc network namespace riêng.

## Lập bản đồ endpoint và luồng mạng

Liệt kê hostname, port, giao thức và thành phần gọi trước khi cấu hình firewall hoặc proxy. Một bảng tối thiểu có thể gồm:

| Endpoint | Mục đích | Nơi phát sinh kết nối |
| --- | --- | --- |
| `gitlab.example.internal:443` | Runner poll API, clone source, tải/upload artifact | Runner manager, helper và job tùy thao tác. |
| `registry.example.internal:443` | Pull job/helper image hoặc tải package | Docker daemon, job container. |
| `packages.example.internal:443` | Tải dependency hoặc publish package | Job container. |
| `object-storage.example.internal:443` | Artifact/cache object storage nếu GitLab redirect tới storage | Helper hoặc job tùy luồng. |
| `deploy.example.internal:443` | Triển khai vào môi trường nội bộ | Job container. |
| `proxy.example.internal:3128` | Proxy HTTP CONNECT/forward proxy | Các thành phần được cấu hình dùng proxy. |

Endpoint thực tế phụ thuộc cấu hình GitLab, registry, object storage và hệ thống triển khai. Nếu GitLab redirect artifact tới object storage hoặc CDN, chỉ allowlist hostname GitLab có thể chưa đủ. Hãy dùng log/network trace để xác định hostname cuối cùng mà client cần truy cập.

Phân biệt kết nối outbound từ runner với inbound tới runner. Runner thường chủ động kết nối GitLab để nhận job; không mở inbound port công khai chỉ vì muốn runner nhận job. Với Kubernetes executor, runner manager cần truy cập Kubernetes API theo cấu hình cluster.

## Cấu hình proxy cho runner manager

Runner manager cần truy cập GitLab để xác thực, polling và cập nhật trạng thái job. Nếu host nằm sau forward proxy, cấu hình biến môi trường cho service `gitlab-runner`.

Trên hệ thống dùng systemd, có thể tạo override:

```ini
# sudo systemctl edit gitlab-runner
[Service]
Environment="HTTP_PROXY=http://proxy.example.internal:3128"
Environment="HTTPS_PROXY=http://proxy.example.internal:3128"
Environment="NO_PROXY=localhost,127.0.0.1,gitlab.example.internal,.example.internal"
```

Áp dụng cấu hình:

```sh
sudo systemctl daemon-reload
sudo systemctl restart gitlab-runner
sudo systemctl status gitlab-runner
```

Đường dẫn và tên service có thể khác tùy cách cài runner. Kiểm tra unit thực tế trước khi tạo override. Nếu proxy yêu cầu xác thực, không đặt username/password trực tiếp trong file cấu hình có quyền đọc rộng; dùng cơ chế credential được quản trị trên host và giới hạn quyền đọc.

Biến proxy của service chỉ ảnh hưởng tiến trình runner manager. Nó không tự cấu hình proxy cho Docker daemon hoặc mọi container được tạo. Hãy kiểm tra log service sau khi restart và xác nhận runner vẫn liên lạc được với GitLab.

## Cấu hình proxy cho Docker daemon

Docker daemon thực hiện pull image trước khi job container bắt đầu. Vì vậy, nếu daemon không truy cập được registry qua proxy, job có thể fail ở bước `Pulling docker image` dù script trong job có proxy đúng.

Trên host dùng systemd, Docker daemon có thể nhận proxy qua service override riêng:

```ini
# sudo systemctl edit docker
[Service]
Environment="HTTP_PROXY=http://proxy.example.internal:3128"
Environment="HTTPS_PROXY=http://proxy.example.internal:3128"
Environment="NO_PROXY=localhost,127.0.0.1,registry.example.internal,.example.internal"
```

Áp dụng và kiểm tra:

```sh
sudo systemctl daemon-reload
sudo systemctl restart docker
docker info
docker pull registry.example.internal/ci/base-image:1.2
```

Đây là ví dụ cho Docker Engine cài trên Linux với systemd. Docker Desktop, Windows service, containerd hoặc môi trường Kubernetes có cơ chế cấu hình proxy riêng. Hãy cấu hình ở runtime thực sự thực hiện image pull.

## Cấu hình proxy cho job container

Job container cần proxy khi tải package, gọi API ngoài hoặc truy cập hệ thống qua forward proxy. Có thể khai báo proxy trong CI/CD variables hoặc cấu hình runner theo chính sách tổ chức.

Ví dụ ở mức job:

```yaml
variables:
  HTTP_PROXY: "http://proxy.example.internal:3128"
  HTTPS_PROXY: "http://proxy.example.internal:3128"
  NO_PROXY: "localhost,127.0.0.1,gitlab.example.internal,registry.example.internal,.example.internal"

dependency_check:
  image: alpine:3.21
  script:
    - apk add --no-cache curl
    - curl --fail --show-error --connect-timeout 10 https://packages.example.internal/health
```

Trong project thực tế, đặt giá trị proxy ở group/project variables nếu nhiều job cần dùng chung. Tránh lặp lại cấu hình trong nhiều file YAML. Một số công cụ chỉ đọc biến chữ thường `http_proxy`, `https_proxy`, `no_proxy`; nếu cần, cấu hình cả dạng chữ hoa và chữ thường theo tài liệu của client.

Không ghi credential proxy vào YAML hoặc commit. Nếu proxy dùng authentication, lưu secret trong CI/CD variables được bảo vệ hoặc secret manager. Lưu ý URL credential cần percent-encode ký tự đặc biệt; tốt hơn là dùng cơ chế xác thực mà tổ chức quản lý tập trung.

## Sử dụng `NO_PROXY` đúng cách

`NO_PROXY` chỉ định các host/domain/IP mà client nên truy cập trực tiếp thay vì qua proxy. Những đích nội bộ thường cần xem xét:

- GitLab instance và các endpoint nội bộ liên quan.
- Container registry và package registry nội bộ.
- Object storage nội bộ nếu không cần proxy.
- Kubernetes API hoặc service nội bộ.
- Database, message broker và deployment target trong mạng private.
- `localhost` và `127.0.0.1` cho dịch vụ local.

Ví dụ:

```text
NO_PROXY=localhost,127.0.0.1,gitlab.example.internal,registry.example.internal,.example.internal,10.20.0.0/16
```

Cú pháp hỗ trợ domain suffix, port và CIDR khác nhau giữa các client/runtime. Không giả định mọi công cụ hiểu CIDR hoặc dấu chấm đầu domain giống nhau. Kiểm tra tài liệu của curl, Go, Java, Node.js hoặc package manager đang dùng và thử kết nối từ đúng container.

Không đặt `NO_PROXY=*` như một cách sửa nhanh nếu job vẫn cần proxy cho internet. Danh sách quá rộng có thể khiến request đi trực tiếp qua firewall, còn danh sách thiếu endpoint có thể làm artifact hoặc registry request bị chuyển qua proxy không phù hợp.

## DNS: kiểm tra từ đúng network namespace

DNS của host, Docker daemon, helper container, job container và Kubernetes pod có thể khác nhau. Một hostname phân giải được trên host không chứng minh job container cũng phân giải được.

Kiểm tra theo từng lớp:

1. Runner host: kiểm tra resolver, search domain và DNS server của máy.
2. Docker daemon/node: kiểm tra DNS mà runtime dùng để pull image.
3. Helper/job container: chạy truy vấn DNS từ container thực tế.
4. Kubernetes pod: kiểm tra cluster DNS, namespace, DNS policy và network policy.

Ví dụ trong job diagnostic:

```yaml
network_diagnostics:
  stage: validate
  image: alpine:3.21
  script:
    - apk add --no-cache bind-tools curl ca-certificates
    - nslookup gitlab.example.internal
    - nslookup registry.example.internal
    - curl --fail --show-error --connect-timeout 10 --head https://gitlab.example.internal/
    - curl --fail --show-error --connect-timeout 10 --head https://registry.example.internal/v2/
```

Job này chỉ kiểm tra DNS và HTTPS reachability; endpoint registry có thể trả về `401 Unauthorized` nếu yêu cầu xác thực. Nếu dùng lệnh `curl --fail`, phản hồi 401 sẽ làm job fail dù DNS và TLS đã hoạt động. Trong trường hợp đó, kiểm tra response code có chủ đích hoặc dùng endpoint health không yêu cầu đăng nhập.

Nếu DNS fail, kiểm tra hostname đầy đủ, DNS server, search domain, route tới DNS server, UDP/TCP port 53 và chính sách network. Với Kubernetes, kiểm tra `dnsPolicy`, CoreDNS và NetworkPolicy; pod có thể phân giải service nội bộ nhưng không phân giải hostname ngoài cluster nếu upstream resolver chưa được cấu hình.

## Chứng chỉ TLS và CA nội bộ

Khi GitLab, proxy hoặc registry dùng CA nội bộ, client cần tin CA đó. Cài CA ở một nơi không có nghĩa mọi thành phần đều tin nó.

Các trust store thường độc lập:

| Thành phần | Trust store cần kiểm tra |
| --- | --- |
| Runner manager | Trust store hệ điều hành của host hoặc `tls-ca-file` trong cấu hình runner. |
| Docker daemon/runtime | CA mà daemon dùng để xác minh registry hoặc proxy TLS. |
| Helper container | CA trong helper image hoặc CA được runner cung cấp theo cấu hình/version. |
| Job container | CA trong image của job, ví dụ `/etc/ssl/certs/ca-certificates.crt`. |
| Java/Node/custom client | Trust store hoặc cấu hình TLS riêng của runtime/client nếu không dùng OS trust store. |

Với runner manager, có thể khai báo CA file trong `config.toml`:

```toml
[[runners]]
  name = "internal-linux-runner"
  url = "https://gitlab.example.internal/"
  tls-ca-file = "/etc/gitlab-runner/certs/internal-root-ca.crt"
```

Đường dẫn phải tồn tại và runner service user phải đọc được. Certificate cần chứa CA root/intermediate phù hợp ở định dạng PEM. Đảm bảo certificate có chain hợp lệ, còn hạn và server certificate có SAN khớp hostname được gọi.

Với job image dựa trên Alpine, có thể cài CA nội bộ vào trust store của container:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
COPY internal-root-ca.crt /usr/local/share/ca-certificates/internal-root-ca.crt
RUN update-ca-certificates
```

Trong production, nên duy trì base image nội bộ đã tích hợp CA được phê duyệt. Không copy private key vào image; chỉ CA certificate công khai mới cần cho xác minh TLS. Khi CA được rotate, cập nhật image và host trust store theo lịch.

## Cấp CA vào Docker executor

Nếu không thể xây image riêng cho mọi job, có thể mount CA certificate vào build container theo cấu hình Docker executor. Ví dụ minh họa:

```toml
[[runners]]
  name = "internal-docker-runner"
  url = "https://gitlab.example.internal/"
  tls-ca-file = "/etc/gitlab-runner/certs/internal-root-ca.crt"

  [runners.docker]
    image = "alpine:3.21"
    volumes = [
      "/cache",
      "/etc/gitlab-runner/certs/internal-root-ca.crt:/usr/local/share/ca-certificates/internal-root-ca.crt:ro"
    ]
```

Job image vẫn cần cài `ca-certificates` và chạy `update-ca-certificates` trước khi gọi endpoint nội bộ. Mount path cần tồn tại trên host runner; xác nhận cấu hình volume được áp dụng cho đúng executor và loại container. Helper/service container có thể cần cách cấp CA riêng tùy runner version và image.

Đối với registry mà Docker daemon dùng để pull image, trust CA phải được cài ở phía daemon/runtime theo quy tắc của nền tảng đó. CA mount vào job container không sửa được lỗi pull image xảy ra trước khi job bắt đầu.

## Kiểm tra TLS, certificate chain và SNI

TLS lỗi có thể do CA chưa được tin, certificate hết hạn, hostname không khớp SAN, thiếu intermediate certificate hoặc client gửi SNI không đúng.

Kiểm tra bằng OpenSSL từ đúng môi trường:

```sh
openssl s_client \
  -connect gitlab.example.internal:443 \
  -servername gitlab.example.internal \
  -CAfile /usr/local/share/ca-certificates/internal-root-ca.crt \
  -verify_return_error </dev/null
```

`-servername` gửi SNI để server/proxy chọn đúng certificate. `-CAfile` chỉ định CA dùng để xác minh; `-verify_return_error` yêu cầu báo lỗi xác minh. Nếu hệ thống dùng intermediate CA, bảo đảm server gửi đủ chain hoặc trust store có chain phù hợp.

Kiểm tra bằng curl:

```sh
curl --fail --show-error --connect-timeout 10 \
  --cacert /usr/local/share/ca-certificates/internal-root-ca.crt \
  https://gitlab.example.internal/
```

Không dùng `curl -k`, `--insecure`, `GIT_SSL_NO_VERIFY=true` hoặc tắt TLS verification như giải pháp lâu dài. Các tùy chọn đó che lỗi cấu hình và cho phép kết nối tới endpoint giả mạo.

## Proxy TLS inspection

Một số doanh nghiệp dùng proxy giải mã và ký lại TLS bằng CA nội bộ. Trong trường hợp này:

- Client nhìn thấy certificate do proxy phát hành thay cho certificate gốc của website.
- CA của proxy phải được tin bởi đúng tiến trình/client.
- Proxy phải cho phép CONNECT tới hostname và port cần thiết.
- Một số registry hoặc dịch vụ có certificate pinning có thể không tương thích với TLS inspection.
- Không đưa private signing key của proxy vào runner hoặc job container.

Nếu curl trên host thành công nhưng trong job báo `x509: certificate signed by unknown authority` hoặc `unable to get local issuer certificate`, kiểm tra trust store trong job image và helper image. Nếu Docker báo lỗi khi pull image, kiểm tra trust store của daemon thay vì sửa script trong job.

## Cấu hình DNS cho Docker executor

Trong một số môi trường, Docker executor cần DNS server hoặc search domain riêng. Có thể cấu hình dưới `[runners.docker]` theo khả năng runner version:

```toml
[runners.docker]
  dns = ["10.20.0.53", "10.20.0.54"]
  dns_search = ["example.internal"]
```

Chỉ đặt DNS server mà runner host/container có route và quyền truy cập. Nếu resolver nội bộ chỉ truy cập được qua VPN, bảo đảm network namespace của Docker daemon và container cũng có đường tới resolver. Không hardcode DNS công cộng nếu project phải phân giải hostname private.

Với Kubernetes executor, DNS pod thường được quản lý bởi cluster DNS. Kiểm tra CoreDNS, `dnsPolicy`, `dnsConfig`, namespace và NetworkPolicy thay vì sửa `/etc/resolv.conf` trong từng job như một workaround không bền.

## Một job diagnostic an toàn

Để phân biệt lỗi DNS, proxy và TLS, tạo job chẩn đoán không có secrets và chỉ kiểm tra hostname đã được allowlist:

```yaml
runner_network_check:
  stage: validate
  image: alpine:3.21
  script:
    - apk add --no-cache bind-tools curl ca-certificates
    - nslookup gitlab.example.internal
    - nslookup packages.example.internal
    - curl --fail --show-error --connect-timeout 10 --head https://gitlab.example.internal/
    - curl --fail --show-error --connect-timeout 10 --head https://packages.example.internal/health
```

Không đưa token hoặc password vào job diagnostic. Tránh in toàn bộ environment vì proxy URL có thể chứa thông tin xác thực. Nếu cần xem proxy có được thiết lập, chỉ in tên biến hoặc hostname proxy đã loại bỏ credential.

Job này chạy trong cùng executor/network namespace như workload cần chẩn đoán. Nếu lỗi nằm ở runner manager hoặc Docker daemon trước khi job được tạo, job diagnostic không thể kiểm tra lớp đó; hãy dùng log service/daemon và lệnh kiểm tra trên host.

## Quy trình chẩn đoán theo triệu chứng

| Triệu chứng | Lớp cần kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Runner offline hoặc không poll được GitLab | Runner manager | Kiểm tra DNS host, proxy service, firewall outbound, CA và `tls-ca-file`. |
| Job pending dù runner online | Scheduling/tag/protected runner | Kiểm tra runner tag, project assignment, protected status và concurrency; đây có thể không phải lỗi mạng. |
| `Pulling docker image` thất bại | Docker daemon/runtime | Kiểm tra registry DNS, proxy daemon, CA registry, authentication và firewall. |
| Clone repository thất bại | Helper container | Kiểm tra GitLab endpoint, proxy/NO_PROXY, CA trong helper và DNS container. |
| Script không tải được dependency | Job container | Kiểm tra proxy variables, `NO_PROXY`, DNS, CA và package mirror. |
| `Could not resolve host` | DNS của đúng thành phần phát sinh request | Kiểm tra resolver, hostname, route tới DNS, search domain và NetworkPolicy. |
| `x509: certificate signed by unknown authority` | Trust store của client báo lỗi | Cài đúng internal CA vào runner, daemon, helper hoặc job image tương ứng. |
| `certificate is valid for ..., not ...` | Hostname/SAN/SNI | Dùng FQDN đúng với SAN, kiểm tra reverse proxy và SNI. |
| Kết nối timeout qua proxy | Proxy/firewall/NO_PROXY | Kiểm tra CONNECT, port, allowlist, route và endpoint bị loại khỏi proxy. |
| Job truy cập được GitLab nhưng không tải artifact | Object storage/redirect | Kiểm tra URL redirect, DNS, proxy và CA của object storage/CDN. |

Đọc log theo đúng lớp:

```sh
sudo journalctl -u gitlab-runner -n 100 --no-pager
sudo journalctl -u docker -n 100 --no-pager
sudo gitlab-runner verify
```

Log có thể chứa hostname, project path hoặc dữ liệu nhạy cảm. Trước khi chia sẻ, loại bỏ token, header Authorization, proxy credentials và thông tin nội bộ không cần thiết.

## Quy trình thay đổi cấu hình an toàn

1. Ghi nhận hostname, port, thành phần gọi và lỗi cụ thể.
2. Xác định lỗi xảy ra ở runner manager, daemon, helper, job hay pod.
3. Kiểm tra DNS và TCP reachability trước, sau đó mới kiểm tra proxy và TLS.
4. Cấu hình proxy ở đúng thành phần; cập nhật `NO_PROXY` tối thiểu cần thiết.
5. Cài internal CA vào trust store của đúng client, giữ TLS verification bật.
6. Thử bằng một job diagnostic không có secrets và một endpoint kiểm soát được.
7. Kiểm tra log runner/daemon sau thay đổi và xác nhận job thật hoạt động.
8. Ghi lại owner, endpoint, CA expiry/rotation và quy trình cập nhật.

Không thay đổi proxy, DNS và CA cùng lúc nếu không cần thiết. Thay từng lớp giúp xác định nguyên nhân và rollback cấu hình dễ hơn.

## Bài thực hành

1. Vẽ sơ đồ các kết nối từ runner manager, Docker daemon, helper và job container tới GitLab, registry và package mirror.
2. Cấu hình proxy cho runner service; xác nhận runner vẫn poll GitLab được.
3. Cấu hình proxy riêng cho Docker daemon; xác nhận pull được job image.
4. Thêm proxy variables cho job container và `NO_PROXY` cho các hostname nội bộ; xác nhận request đi đúng tuyến.
5. Tạo DNS record thử nghiệm trong zone nội bộ và kiểm tra từ host lẫn job container.
6. Cài CA nội bộ vào runner manager và job image; kiểm tra HTTPS với xác minh TLS bật.
7. Cố ý dùng sai CA hoặc hostname trong môi trường thử nghiệm; đọc lỗi OpenSSL/curl và khôi phục cấu hình đúng.
8. Kiểm tra một endpoint artifact/object storage nếu GitLab redirect download tới hostname riêng.
9. Ghi lại endpoint matrix, trust store tương ứng, owner và ngày hết hạn CA.

Khi hoàn thành, bạn có thể lần theo request từ runner manager tới daemon, helper và job để tìm đúng lớp gây lỗi. Cấu hình proxy, DNS và CA theo từng thành phần giúp runner kết nối ổn định với GitLab và dịch vụ nội bộ, đồng thời giữ xác minh TLS và giới hạn mạng theo chính sách tổ chức.
