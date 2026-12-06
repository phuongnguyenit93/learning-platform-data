# Nâng cấp gói hoặc image và kiểm tra thay đổi tương thích

## 1. Vì sao nâng cấp Nginx cần kiểm tra tương thích?

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Hệ thống có thể mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Nâng cấp Nginx vì vậy ảnh hưởng tới nhiều thành phần cùng lúc: binary, dynamic modules, thư viện hệ điều hành, cấu hình, chứng thư TLS, container image và hành vi kết nối tới upstream.

Một bản nâng cấp có thể cài thành công nhưng làm một tính năng đang dùng ngừng hoạt động. Ví dụ:

- Dynamic module được build cho Nginx version cũ không còn tương thích với binary mới.
- Directive đã deprecated bị loại bỏ hoặc thay đổi cách dùng.
- OpenSSL hoặc thư viện hệ điều hành thay đổi khiến TLS handshake khác trước.
- Image mới thay đổi user chạy process, filesystem layout hoặc entrypoint.
- Upstream keepalive, HTTP/2, WebSocket hoặc gRPC hoạt động khác sau thay đổi.
- Package manager thay thế binary nhưng service vẫn đang chạy process cũ cho tới khi được restart.

Quy trình nâng cấp tốt phải biết chính xác đang thay đổi artifact nào, kiểm tra tương thích trước khi đưa traffic vào, triển khai theo từng nhóm node và giữ được đường rollback.

```text
                 Change request
                       |
                       v
             Inventory current release
                       |
                       v
          Review release notes and support
                       |
                       v
          Build compatibility/test matrix
                       |
                       v
          Upgrade package or image in staging
                       |
                       v
            Config + module + traffic tests
                       |
                       v
              Canary / rolling rollout
                       |
                       v
             Observe and compare metrics
                  /            \
               PASS            FAIL
                |                |
                v                v
          Complete rollout    Rollback
```

Bài học tập trung vào nâng cấp package trên máy ảo/bare metal và nâng cấp container image. Các phần kiểm tra cũng áp dụng cho Nginx trong Kubernetes hoặc nền tảng orchestration khác.

Sau bài học, người học có thể:

1. Lập inventory phiên bản Nginx, package source, module, OpenSSL, OS và image đang chạy.
2. Phân biệt nâng cấp package với thay đổi cấu hình và thay đổi image.
3. Đọc release notes và nhận diện directive, default hoặc module có thể thay đổi.
4. Kiểm tra dynamic module, ABI, architecture và shared-library dependencies.
5. Kiểm thử TLS, HTTP/2, WebSocket, gRPC, cache, auth và rate limit sau nâng cấp.
6. Pin package/image theo phiên bản và artifact digest có thể tái tạo.
7. Triển khai staging, canary và rolling update với health checks.
8. Phân biệt reload cấu hình với restart để kích hoạt binary mới.
9. Lập rollback cho package, image, module và configuration.
10. Dùng metrics, logs và traces để quyết định tiếp tục rollout hay dừng lại.

## 2. Xác định chính xác thứ đang chạy

### 2.1. Thu thập phiên bản Nginx

Trước khi nâng cấp, lưu lại kết quả:

```bash
nginx -v
nginx -V 2>&1
nginx -t
nginx -T
```

Ý nghĩa:

- **nginx -v:** phiên bản Nginx mà binary được gọi báo cáo.
- **nginx -V:** configure arguments, compiler và thông tin thư viện OpenSSL khi build/runtime.
- **nginx -t:** kiểm tra cấu hình và việc nạp module.
- **nginx -T:** in toàn bộ cấu hình sau khi include.

Kết quả nginx -T có thể chứa hostname, internal address, đường dẫn chứng thư, header hoặc thông tin nhạy cảm. Chỉ lưu ở nơi có quyền truy cập phù hợp và redact trước khi chia sẻ.

### 2.2. Kiểm tra binary và service process

Nâng cấp package không nhất thiết làm process đang chạy lập tức chuyển sang binary mới. Package manager có thể thay file executable trên filesystem trong khi master/worker cũ vẫn chạy cho tới khi service được restart hoặc thực hiện binary upgrade theo quy trình riêng.

Kiểm tra:

```bash
command -v nginx
ps -eo pid,ppid,args | grep '[n]ginx'
systemctl status nginx
systemctl cat nginx
```

Ghi nhận:

- Đường dẫn binary mà service sử dụng.
- PID master process.
- Số worker process.
- Unit file và ExecStart/ExecReload.
- User/group chạy Nginx.
- PID file và log path.
- Cách package manager xử lý service khi nâng cấp.

Không kết luận process đang chạy dùng binary mới chỉ vì lệnh nginx -v trên shell đã hiển thị version mới. Cần xác nhận service đã kích hoạt binary mới theo quy trình của hệ thống.

### 2.3. Xác định nguồn package

Các bản Nginx có thể đến từ repository của hệ điều hành, repository chính thức NGINX, repository NGINX Plus hoặc một bản build nội bộ. Những nguồn này có thể khác về patch, configure options, module package và vòng đời hỗ trợ.

Trên Debian/Ubuntu:

```bash
dpkg-query -W 'nginx*'
apt-cache policy nginx
apt-cache madison nginx
```

Trên hệ RPM:

```bash
rpm -qa | grep '^nginx'
dnf info nginx
dnf list --showduplicates nginx
```

Tên package cụ thể có thể là nginx, nginx-core, nginx-full, nginx-extras hoặc package module riêng tùy repository. Xác định package đang cài và nguồn phát hành trước khi nâng cấp.

### 2.4. Inventory module

Ghi lại các module đang sử dụng:

- Module built-in/static.
- Dynamic module do package cung cấp.
- Module bên thứ ba.
- Module WAF hoặc security.
- Module tracing/observability.
- Module stream hoặc mail nếu có.
- Module do tổ chức tự build.

Lệnh nginx -V hiển thị configure arguments của binary, nhưng không phải lúc nào cũng liệt kê đầy đủ mọi dynamic module đang được nạp. Kiểm tra cấu hình load_module và package metadata:

```bash
nginx -T
dpkg-query -W 'nginx-module-*'
rpm -qa | grep -E 'nginx.*module'
```

Không đọc cấu hình từ một môi trường khác để suy ra module đang dùng. Inventory phải phản ánh chính node hoặc image được nâng cấp.

### 2.5. Inventory thư viện và hệ điều hành

Ghi lại:

| Thành phần | Thông tin cần lưu |
| --- | --- |
| Nginx | Version, edition, package source, configure arguments |
| OS | Distribution, release, kernel và architecture |
| OpenSSL | Version build/runtime và package source |
| Dynamic modules | Tên, version, source và dependency |
| Runtime libraries | Shared libraries mà binary/module cần |
| TLS | Protocol, cipher policy, certificate chain |
| Container | Image tag, digest, base image, entrypoint |
| Configuration | Commit/version, checksum và include paths |
| Service | User, systemd unit, PID, file descriptor limits |

Đây là baseline để so sánh sau nâng cấp và để tái tạo phiên bản cũ khi rollback.

## 3. Đọc release notes và xác định phạm vi thay đổi

### 3.1. Kiểm tra phiên bản đích

Trước khi chọn bản nâng cấp, xác định:

- Phiên bản hiện tại và phiên bản đích.
- Phiên bản có còn được hỗ trợ không.
- Release notes của tất cả các phiên bản nằm giữa nếu nhảy qua nhiều minor release.
- Security advisories và CVE liên quan.
- Module nào có support matrix riêng.
- Yêu cầu OS, compiler, OpenSSL hoặc thư viện mới.
- Thay đổi default, directive deprecated hoặc directive bị loại bỏ.

Không chỉ đọc release notes của bản đích nếu nâng cấp qua nhiều release. Một thay đổi xuất hiện ở minor release trung gian vẫn có thể ảnh hưởng cấu hình hiện tại.

### 3.2. Phân loại thay đổi

| Nhóm | Câu hỏi cần trả lời |
| --- | --- |
| Breaking changes | Cấu hình hoặc API nào không còn tương thích? |
| Deprecated directives | Directive nào cần thay trước khi nâng cấp? |
| Default changes | Timeout, TLS, HTTP/2, buffering hoặc logging có đổi mặc định? |
| Module changes | Module nào được thêm/bỏ, đổi tên hoặc đổi ABI? |
| Security changes | TLS defaults, certificate validation hoặc request parsing có thay đổi? |
| OS dependencies | Có thay đổi OpenSSL, PCRE, zlib hoặc runtime library? |
| Container changes | User, path, entrypoint, signal handling hoặc base image có đổi? |
| Performance | Worker, connection handling, cache hoặc upstream behavior có đổi? |

Tạo danh sách test cho từng thay đổi. Không xem một bản release là tương thích chỉ vì nginx -t thành công.

### 3.3. Kiểm tra directive deprecated và default

Dùng nginx -T trên môi trường hiện tại để lưu cấu hình hiệu lực. Đối chiếu từng directive với tài liệu của phiên bản đích.

Ví dụ, cú pháp bật HTTP/2 trên listener đã thay đổi qua các phiên bản Nginx. Ở các bản mới, directive http2 on được hỗ trợ và tham số http2 trong listen đã được đánh dấu deprecated từ Nginx 1.25.1. Cấu hình cần theo tài liệu của phiên bản đích thay vì giữ cú pháp cũ vô thời hạn.

Các thay đổi khác có thể liên quan:

- SSL/TLS protocol và cipher defaults.
- Proxy buffering và request body limits.
- Upstream keepalive và connection reuse.
- Resolver và DNS behavior.
- Cache locking, stale response và cache key.
- Header forwarding và real IP handling.
- HTTP/3/QUIC support tùy build.
- Logging variables và module-specific variables.

### 3.4. Phân biệt thay đổi binary với thay đổi config

Một lần triển khai có thể bao gồm nhiều loại thay đổi:

1. Nâng cấp Nginx binary.
2. Nâng cấp dynamic modules.
3. Thay đổi nginx.conf hoặc file include.
4. Nâng cấp OS/OpenSSL.
5. Thay đổi container base image.
6. Thay đổi application upstream.

Nếu thay tất cả cùng lúc, khi lỗi xảy ra sẽ khó xác định nguyên nhân. Tách thay đổi theo nhóm có thể kiểm thử và rollback độc lập, trừ khi dependency buộc phải nâng cấp đồng thời.

### 3.5. Xây dựng compatibility matrix

Ví dụ mẫu:

| Hạng mục | Bản hiện tại | Bản đích | Bằng chứng kiểm tra |
| --- | --- | --- | --- |
| Nginx | Version A | Version B | nginx -v, release notes |
| OS | Distribution A | Distribution B | Vendor support matrix |
| OpenSSL | Version A | Version B | nginx -V, package metadata |
| WAF module | Connector A | Connector B | Module compatibility matrix |
| OTel module | Module A | Module B | NGINX module documentation |
| HTTP/2 | Config syntax A | Config syntax B | nginx -t, protocol test |
| TLS | Cipher policy A | Cipher policy B | openssl s_client |
| Container | Image digest A | Image digest B | Registry metadata |
| Upstream | Protocol A | Protocol B | Synthetic request tests |

Mọi ô chưa có bằng chứng phải được đánh dấu pending thay vì tự giả định tương thích.

## 4. Kiểm tra dynamic module và ABI

### 4.1. Vì sao dynamic module dễ bị mismatch?

Dynamic module được nạp vào Nginx process và phụ thuộc vào module API/ABI của binary cùng các shared libraries liên quan. Module build cho một version hoặc configure set khác có thể không load được sau khi Nginx nâng cấp.

Các lỗi thường gặp:

- module is not binary compatible.
- undefined symbol.
- cannot open shared object file.
- error while loading shared libraries.
- unknown directive do module chưa được nạp.

Một module có file .so tồn tại chưa chứng minh nó tương thích.

### 4.2. Kiểm tra module file

Ví dụ:

```bash
file /usr/lib/nginx/modules/ngx_http_example_module.so
ldd /usr/lib/nginx/modules/ngx_http_example_module.so
```

Thay đường dẫn bằng vị trí thực tế. Kiểm tra:

- Kiến trúc module khớp Nginx binary.
- Shared libraries đều được tìm thấy.
- Module được build cho đúng Nginx target.
- Package module đến từ repository phù hợp.
- Không có file module cũ bị sót trong thư mục được include.

### 4.3. --with-compat không bảo đảm tương thích mọi phiên bản

Tùy chọn --with-compat giúp hỗ trợ một số trường hợp tương thích dynamic module giữa các build configuration. Nó không biến module build cho mọi Nginx version thành tương thích với binary bất kỳ.

Ưu tiên:

1. Cài module package được cung cấp cùng repository với Nginx.
2. Dùng package version phù hợp với đúng Nginx version.
3. Nếu tự build, dùng source version và configure arguments khớp binary đích.
4. Kiểm tra compiler, architecture và dependencies.
5. Nạp module trong staging và chạy test.

### 4.4. Kiểm tra load_module

Chỉ thị load_module phải nằm trong main context:

```nginx
load_module modules/ngx_http_example_module.so;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration
}
```

Không đặt load_module trong http, server hoặc location. Đường dẫn tương đối phụ thuộc prefix Nginx; xác minh path trên host hoặc image thực tế.

### 4.5. Kiểm tra module directive

Một module có thể load thành công nhưng directive hoặc behavior của module đã thay đổi. Kiểm tra:

- Directive có còn tồn tại không?
- Context của directive có thay đổi không?
- Default có đổi không?
- Module có yêu cầu file config hoặc dependency mới không?
- Có biến log mới/mất đi không?
- Có thay đổi performance hoặc security behavior không?

Chạy nginx -t trên cấu hình mục tiêu và test request thật qua module. nginx -t không xác nhận mọi policy hoặc behavior của module là đúng.

## 5. Nâng cấp Nginx bằng package manager

### 5.1. Chuẩn bị trước khi cài

Trước khi nâng cấp:

- Ghi lại version và package source.
- Lưu nginx -V và nginx -T đã redact.
- Backup cấu hình và file include.
- Lưu package version hiện tại.
- Lưu danh sách dynamic modules.
- Kiểm tra chứng thư và private key vẫn ở đúng vị trí, quyền truy cập.
- Xác nhận log, PID và runtime directories.
- Xác nhận có thể quay lại package/artifact cũ.
- Có staging node hoặc một node canary.

Không backup private key vào vị trí không được bảo vệ. Backup cần giữ quyền file và ACL phù hợp.

### 5.2. Mô phỏng thay đổi package

Trên Debian/Ubuntu, kiểm tra candidate và mô phỏng:

```bash
apt-cache policy nginx
apt-get -s install --only-upgrade nginx
```

Trên hệ RPM:

```bash
dnf info nginx
dnf upgrade --assumeno nginx
```

Tên package trong ví dụ có thể khác theo repository. Nếu Nginx được chia thành nhiều package, mô phỏng tất cả package liên quan, bao gồm dynamic modules.

Đọc danh sách package sẽ nâng cấp, downgrade hoặc bị remove. Không xác nhận giao dịch nếu package manager định gỡ một module đang được cấu hình load.

### 5.3. Nâng cấp package

Sau khi staging và compatibility tests đạt, nâng cấp theo package manager của hệ điều hành.

Debian/Ubuntu:

```bash
sudo apt-get update
sudo apt-get install --only-upgrade nginx
```

RPM-based:

```bash
sudo dnf upgrade nginx
```

Đây là ví dụ cho package tên nginx. Dùng đúng package/version/repository của hệ thống, đặc biệt nếu có nginx-core, nginx-full, nginx-module-* hoặc NGINX Plus.

### 5.4. Kiểm tra package scripts và service action

Package maintainer scripts có thể reload hoặc restart service trong quá trình nâng cấp. Hành vi tùy distribution và package source.

Sau giao dịch:

1. Kiểm tra package version đã cài.
2. Kiểm tra service status.
3. Kiểm tra error log.
4. Xác nhận process mới đã được kích hoạt.
5. Chạy nginx -t.
6. Gửi synthetic requests.
7. Xác nhận các module được nạp.

Nếu package mới đã thay binary nhưng service vẫn chạy process cũ, cần kích hoạt binary mới theo quy trình service đã được phê duyệt. Không giả định reload cấu hình sẽ thay executable đang chạy.

### 5.5. Reload và restart khác nhau

- **Reload:** master process đọc lại cấu hình và tạo worker mới theo binary đang chạy; worker cũ hoàn tất request đang xử lý theo cơ chế graceful.
- **Restart:** service manager dừng/khởi động service theo unit policy, thường kích hoạt executable mới vừa được cài.
- **Binary upgrade:** Nginx có quy trình signal-based riêng để thay binary trong một số trường hợp cần giảm gián đoạn; chỉ dùng khi đã hiểu PID/old master và runbook tương ứng.

Lệnh kiểm tra và reload cấu hình:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Lệnh này chỉ reload cấu hình cho master đang chạy. Nó không phải cách chắc chắn để thay binary mới vừa cài. Với package upgrade, dùng restart hoặc quy trình binary upgrade phù hợp, tốt nhất trong rolling deployment để tránh gián đoạn.

### 5.6. Xác minh sau nâng cấp

```bash
nginx -v
nginx -V 2>&1
nginx -t
systemctl status nginx
journalctl -u nginx --since "10 minutes ago"
```

Kiểm tra cả package database và process/service state. Đừng chỉ dựa vào version string của lệnh nginx trên PATH.

## 6. Nâng cấp container image

### 6.1. Tag và digest

Container image cần được pin rõ ràng:

- Tag cố định giúp con người nhận diện version.
- Digest xác định chính xác content bất biến của image.
- Tag như latest hoặc stable có thể trỏ tới content khác theo thời gian.
- Image mới có thể thay đổi base OS, OpenSSL, user, filesystem hoặc entrypoint.

Ví dụ khai báo image theo version và digest đã xác minh:

```yaml
services:
  nginx:
    image: nginx:1.28.0@sha256:<digest-da-xac-minh>
    ports:
      - "8080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

Digest trong ví dụ là placeholder. Phải lấy digest thật từ registry và kiểm tra provenance/signature theo chính sách tổ chức.

### 6.2. Kiểm tra image trước khi deploy

Tải image đích vào môi trường staging:

```bash
docker pull nginx:1.28.0
docker image inspect nginx:1.28.0
docker run --rm nginx:1.28.0 nginx -v
docker run --rm nginx:1.28.0 nginx -V
```

Các lệnh này dùng tag minh họa. Trong pipeline production, dùng image đã pin digest.

Kiểm tra:

- Nginx version và configure arguments.
- OS/base image.
- CPU architecture.
- User mặc định.
- Entrypoint và command.
- Module directory.
- Shared libraries.
- Port và filesystem layout.
- Healthcheck và signal handling.

### 6.3. Kiểm tra cấu hình gắn vào image

Nếu config được mount từ host hoặc ConfigMap, test bằng đúng image đích và đúng các volume cần thiết:

```bash
docker run --rm \
  -v "$PWD/nginx.conf:/etc/nginx/nginx.conf:ro" \
  nginx:1.28.0 nginx -t
```

Nếu cấu hình include file khác, certificate hoặc dynamic module, mount các file đó giống môi trường chạy thật. Một lần nginx -t chỉ với nginx.conf chính nhưng thiếu include/module không phải test đầy đủ.

### 6.4. Docker Compose rollout

Trước khi thay image:

```bash
docker compose config
docker compose pull
docker compose ps
```

Sau khi kiểm thử, cập nhật image trong Compose và triển khai service:

```bash
docker compose up -d --no-deps nginx
docker compose ps
docker compose logs --tail=100 nginx
```

Đảm bảo service có healthcheck và load balancer chỉ gửi traffic tới container khỏe. Với một replica duy nhất, recreate container có thể tạo khoảng gián đoạn; production thường cần nhiều replica hoặc một chiến lược chuyển traffic riêng.

### 6.5. Không lưu trạng thái quan trọng trong container writable layer

Container nên có thể thay thế. Lưu cấu hình, certificate, log hoặc state cần giữ ở volume/secret store phù hợp. Không phụ thuộc vào file được tạo thủ công trong writable layer vì file đó có thể mất khi recreate.

Không bake private key vào image. Dùng secret mount hoặc cơ chế secret management phù hợp.

### 6.6. Kiểm tra image mới so với image cũ

Chạy cùng một test suite trên hai image:

- nginx -t với cùng config.
- Module load và dependency.
- TLS handshake.
- HTTP/2, WebSocket, gRPC nếu đang dùng.
- Upstream connect và timeout.
- Cache behavior.
- Auth và rate limit.
- Access/error log format.
- User permissions và read-only filesystem.
- Healthcheck và graceful termination.

So sánh output, status và latency; không chỉ xác nhận container chuyển sang trạng thái running.

## 7. Nâng cấp trong Kubernetes hoặc môi trường nhiều replica

### 7.1. Rolling update

Với Deployment có nhiều replica, rolling update cho phép thay Pod theo từng đợt. Một cấu hình chiến lược ví dụ:

```yaml
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
```

Các giá trị chỉ là ví dụ. maxUnavailable: 0 yêu cầu đủ capacity để tạo Pod mới trước khi loại Pod cũ. Kiểm tra quota, node capacity và PodDisruptionBudget.

### 7.2. Readiness và liveness

Readiness probe xác định Pod có thể nhận traffic hay chưa. Liveness probe xác định process có cần được khởi động lại hay không.

Với Nginx:

- Readiness nên kiểm tra Nginx đã khởi động và endpoint cần thiết phục vụ được.
- Liveness nên phát hiện process bị treo, không biến một dependency tạm thời thành vòng restart vô hạn.
- Startup probe có thể cần nếu image khởi động chậm.
- Không dùng endpoint phụ thuộc backend ngoài nếu mục tiêu là kiểm tra riêng process Nginx.

Một Pod chỉ nên nhận traffic sau khi config được nạp, listener sẵn sàng và các điều kiện readiness đạt.

### 7.3. Drain connection trước khi thay Pod

Nginx có thể giữ connection lâu như WebSocket, gRPC streaming hoặc keepalive. Khi rollout:

- Đưa Pod cũ ra khỏi endpoint/service trước khi terminate.
- Dùng preStop hook hoặc cơ chế drain theo nền tảng.
- Cho thời gian để connection đang hoạt động hoàn tất.
- Đặt terminationGracePeriodSeconds đủ dài theo workload.
- Kiểm tra signal handling của image/entrypoint.
- Theo dõi 499, reset và client reconnect.

Nếu force kill ngay, WebSocket và gRPC stream có thể bị ngắt. Client cần retry/reconnect logic phù hợp.

### 7.4. Rollback Deployment

Theo dõi rollout:

```bash
kubectl rollout status deployment/nginx-gateway
kubectl get pods -l app=nginx-gateway
kubectl describe deployment nginx-gateway
```

Nếu rollout không đạt health/readiness hoặc metric xấu, dừng rollout và khôi phục revision/image đã biết hoạt động:

```bash
kubectl rollout undo deployment/nginx-gateway
kubectl rollout status deployment/nginx-gateway
```

Lệnh undo chỉ khôi phục revision theo lịch sử Deployment. Nếu image tag mutable hoặc ConfigMap/Secret đã thay đổi riêng, cần khôi phục cả digest và config tương ứng.

## 8. Kiểm tra tương thích các tính năng Nginx

### 8.1. TLS và OpenSSL

Sau nâng cấp, kiểm tra:

- OpenSSL version/build/runtime.
- TLS 1.2 và TLS 1.3 theo policy.
- Cipher suites.
- Certificate chain và private key permissions.
- SNI và virtual host.
- OCSP stapling nếu dùng.
- TLS tới upstream nếu proxy_pass dùng HTTPS.
- Certificate verification và trusted CA.

Ví dụ kiểm tra handshake:

```bash
openssl s_client -connect 127.0.0.1:443 -servername app.example.test
```

Địa chỉ và hostname chỉ là ví dụ. Kiểm tra cả client-to-Nginx và Nginx-to-upstream TLS. Một TLS policy mới có thể từ chối client hoặc upstream cũ dù Nginx vẫn khởi động thành công.

### 8.2. HTTP/2 và HTTP/3

Nếu đang dùng HTTP/2 hoặc HTTP/3, xác nhận:

- Module/build có hỗ trợ.
- Listener syntax tương thích.
- ALPN negotiation.
- TLS version/cipher.
- UDP listener và firewall nếu dùng HTTP/3.
- Client compatibility.
- Upstream protocol và buffering.

Không suy ra HTTP/2 hoạt động chỉ vì cổng 443 trả 200 qua HTTP/1.1. Dùng client có hỗ trợ protocol và kiểm tra negotiated protocol.

### 8.3. WebSocket

WebSocket cần HTTP Upgrade/Connection forwarding và connection timeout phù hợp:

```nginx
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 3600s;

    proxy_pass http://websocket_backend;
}
```

Đây là cấu hình mẫu; timeout cần phù hợp với heartbeat và policy. Sau nâng cấp, kiểm tra handshake 101, idle timeout, reconnect và drain connection. Không chỉ kiểm tra một request HTTP thông thường.

### 8.4. gRPC

Nếu có gRPC, kiểm tra:

- Module gRPC được build/hỗ trợ.
- Directive grpc_pass.
- HTTP/2 giữa client/proxy hoặc proxy/upstream theo kiến trúc.
- TLS/mTLS và certificate validation.
- gRPC status và deadline.
- Streaming và long-lived connections.
- Retry semantics.

Ví dụ route:

```nginx
location / {
    grpc_pass grpc://grpc_backend;
}
```

Nếu dùng TLS tới upstream, cấu hình scheme và certificate verification theo tài liệu grpc module. Test unary RPC và streaming RPC nếu hệ thống dùng cả hai.

### 8.5. Upstream và load balancing

Kiểm tra:

- Tên upstream và DNS resolver.
- Round-robin, least_conn, hash hoặc policy hiện có.
- Keepalive và proxy_http_version.
- Health check nếu dùng NGINX Plus hoặc giải pháp riêng.
- proxy_next_upstream và retry.
- Timeout connect/send/read.
- Behavior khi một backend down.
- Status và latency từng upstream.

Sau nâng cấp, một thay đổi keepalive hoặc resolver có thể làm số connection tới backend tăng. Theo dõi cả Nginx và backend.

### 8.6. Cache

Kiểm tra:

- Cache path và permission.
- Cache key.
- Inactive/valid time.
- Cache lock và background update.
- Bypass/no-cache rules.
- Stale behavior.
- Disk capacity và inode.
- Cache HIT/MISS/BYPASS ratio.

Không xóa cache production chỉ để xác nhận upgrade. Dùng staging hoặc một cache namespace riêng để kiểm thử.

### 8.7. Auth, rate limit và WAF

Kiểm tra:

- auth_request subrequest và status 2xx/401/403.
- Header identity được ghi đè từ nguồn tin cậy.
- limit_req/limit_conn zone được nạp.
- Key và burst giữ đúng behavior.
- Dynamic WAF module và ruleset tương thích.
- DetectionOnly/blocking mode đúng như dự kiến.
- Không có location vô tình bypass policy.

Một request trả 200 không đủ chứng minh security policy vẫn hoạt động. Phải test cả allow và deny cases.

### 8.8. Logging và observability

Kiểm tra:

- Access log format và JSON validity.
- Error log path/level.
- Request ID hoặc trace context propagation.
- OpenTelemetry module và exporter.
- Metrics exporter/stub_status/Plus API.
- Log rotation và permissions.
- Không log token, cookie hoặc query nhạy cảm.
- Dashboard/alert không mất series do đổi label/schema.

Nếu module tracing không load, log format tham chiếu biến của module có thể làm nginx -t thất bại.

## 9. Ma trận kiểm thử sau nâng cấp

### 9.1. Functional smoke tests

| Tính năng | Test | Kết quả mong đợi |
| --- | --- | --- |
| Static web | GET asset | 200, đúng content type |
| Virtual host | Gửi Host khác nhau | Chọn đúng server block |
| Location | Gọi route exact/prefix/regex | Chọn đúng handler |
| Reverse proxy | Gọi API backend | Response đúng từ upstream |
| Load balancing | Gửi nhiều request | Request phân phối theo policy |
| TLS | Handshake với hostname | Chain hợp lệ, protocol đúng |
| HTTP/2 | Client negotiate h2 | ALPN chọn h2 |
| WebSocket | Upgrade handshake | 101 và giữ connection |
| gRPC | Unary/streaming RPC | RPC status đúng |
| Cache | Gọi lại cacheable resource | HIT/MISS theo policy |
| Auth | Token hợp lệ/không hợp lệ | Allow/401/403 đúng |
| Rate limit | Gửi burst | 429/delay đúng policy |
| WAF | Benign và payload test | Allow/block đúng mode |
| Logging | Gửi request có ID | Log có field đúng, không lộ secret |
| Observability | Gửi traceable request | Trace/metric/log xuất hiện |
| Health | Gọi readiness endpoint | Instance chỉ nhận traffic khi sẵn sàng |

### 9.2. Performance tests

Đo trước và sau nâng cấp bằng workload tương đương:

- Requests per second.
- p50/p95/p99 latency.
- 4xx/5xx/429 rate.
- Upstream connect/header/response time.
- Active connections.
- CPU và memory.
- File descriptor usage.
- TLS handshake latency.
- Cache hit ratio.
- Worker restart/crash.
- Dropped logs/spans.

Không so sánh hai lần test có traffic mix hoặc concurrency khác nhau rồi kết luận do Nginx version.

### 9.3. Failure tests

Trong staging, thử:

- Một upstream không khả dụng.
- DNS upstream đổi địa chỉ.
- TLS certificate upstream không hợp lệ.
- Collector/metrics endpoint không khả dụng.
- WAF/rate-limit service chậm.
- Backend trả 500 hoặc timeout.
- Nginx reload với config lỗi.
- Container nhận SIGTERM khi đang có request.
- Node bị drain khỏi load balancer.

Xác nhận failure behavior, alert và rollback trước khi rollout production.

### 9.4. Tiêu chí go/no-go

Định nghĩa trước ngưỡng:

- nginx -t phải thành công.
- Tất cả dynamic modules cần thiết phải load.
- Không có lỗi khởi động hoặc worker crash mới.
- Smoke tests cho các route chính phải đạt.
- TLS/protocol negotiation đạt policy.
- 5xx/latency không vượt ngưỡng cho phép.
- Upstream pool khỏe.
- Logs/metrics/traces vẫn đến đúng nơi.
- Rollback artifact và config đã sẵn sàng.

Nếu một tiêu chí quan trọng thất bại, dừng rollout và điều tra.

## 10. Chiến lược rollout

### 10.1. Staging trước production

Staging cần mô phỏng càng sát production càng tốt:

- Cùng Nginx edition/version đích.
- Cùng module packages.
- Cùng config và include files.
- Cùng TLS policy và upstream protocol.
- Traffic/test data đại diện.
- Metrics/logging/tracing pipeline tương tự.

Một staging thiếu WAF hoặc OTel module không thể xác nhận các module đó tương thích.

### 10.2. Canary một node

Nếu có nhiều Nginx node:

1. Chọn một node có thể tách khỏi traffic chính.
2. Drain node khỏi load balancer.
3. Nâng cấp package/image và module.
4. Chạy config và smoke tests.
5. Đưa node vào canary traffic nhỏ.
6. Theo dõi latency, error, connection và backend health.
7. Tăng traffic dần nếu đạt ngưỡng.
8. Giữ node cũ làm fallback cho tới khi quyết định hoàn tất.

Không canary một node duy nhất nếu nó đang là single point of failure hoặc không đủ capacity khi bị drain.

### 10.3. Rolling upgrade

Với N node, thay từng nhóm nhỏ:

- Drain node trước khi nâng cấp.
- Nâng cấp và xác nhận readiness.
- Đưa node trở lại pool.
- Chờ đủ thời gian quan sát.
- Tiếp tục nhóm kế tiếp.

Bảo đảm capacity còn lại chịu được traffic. Nếu Nginx Plus zone sync, session affinity hoặc local rate limit được dùng, xem xét tác động khi node rời/nhập cluster.

### 10.4. Một node duy nhất

Nếu hệ thống chỉ có một Nginx instance, cần maintenance window hoặc kiến trúc blue/green tạm thời. Kiểm tra khả năng chạy hai version song song trên port/IP khác nhau và chuyển traffic qua load balancer/DNS có kiểm soát.

Không hứa zero downtime chỉ bằng việc dùng systemctl restart. Thời gian gián đoạn phụ thuộc service unit, connection drain và topology.

### 10.5. Theo dõi sau mỗi đợt

Theo dõi ít nhất:

- Nginx process/worker health.
- 4xx/5xx/429.
- 499, 502, 503, 504.
- Request latency và upstream latency.
- TLS handshake failures.
- Connection resets.
- Cache behavior.
- WAF/rate-limit decisions.
- Logs, metrics và trace ingestion.
- CPU/memory/disk.
- Backend saturation.

Đặt khoảng quan sát dựa trên traffic và chu kỳ tải; không chuyển toàn bộ node chỉ vì một vài request smoke test thành công.

## 11. Rollback package, image và configuration

### 11.1. Chuẩn bị rollback trước khi nâng cấp

Lưu một bộ release record:

- Nginx package name/version/source.
- Image tag và digest.
- Module package/version hoặc artifact checksum.
- OpenSSL/OS dependency versions.
- Nginx config commit/checksum.
- Certificate reference và secret version.
- Unit file/container command.
- Kết quả test và metric baseline.
- Hướng dẫn khôi phục.

Không chỉ backup nginx.conf. Một binary cũ có thể cần module cũ và shared libraries cũ.

### 11.2. Rollback package

Nếu package mới lỗi:

1. Dừng rollout.
2. Drain node khỏi traffic.
3. Khôi phục package version đã biết hoạt động từ repository/artifact cache tin cậy.
4. Khôi phục dynamic modules tương thích.
5. Khôi phục config và dependencies nếu đã thay đổi.
6. Chạy nginx -t.
7. Restart service để kích hoạt binary đã khôi phục.
8. Kiểm tra process, logs, TLS và upstream.
9. Chạy smoke tests.
10. Đưa node trở lại traffic khi health đạt.

Downgrade package có thể không được hỗ trợ nếu dependency đã thay đổi. Phải kiểm tra package manager transaction trước khi thực hiện.

### 11.3. Rollback image

Với container, khôi phục image digest cũ và config tương ứng. Không dùng tag mutable như latest để rollback vì tag có thể đã trỏ sang image khác.

Ví dụ:

```yaml
services:
  nginx:
    image: nginx:1.27.5@sha256:<digest-cu-da-xac-minh>
```

Digest là placeholder. Dùng đúng digest đã ghi trong release record. Sau khi thay image, kiểm tra container mới được tạo và healthcheck đạt.

### 11.4. Rollback config riêng

Nếu binary mới vẫn tốt nhưng config thay đổi gây lỗi:

- Revert config commit.
- Chạy nginx -t bằng binary đang triển khai.
- Reload cấu hình.
- Xác nhận route, upstream và policy.
- Theo dõi metric.

Không downgrade binary nếu lỗi chỉ nằm ở một directive/config change và bản binary hiện tại hỗ trợ cấu hình cũ.

### 11.5. Rollback database hoặc application contract

Nginx thường không sở hữu schema database, nhưng có thể proxy tới backend vừa thay API contract. Nếu backend rollback không tương thích với route/header mới, cần phối hợp rollback app contract hoặc giữ backward compatibility.

Không coi việc khôi phục Nginx image là đủ nếu upstream API đã thay đổi.

### 11.6. Khi rollback cũng thất bại

Nếu package cũ không cài được hoặc image cũ không chạy:

- Giữ node ở trạng thái drain.
- Khôi phục từ artifact đã kiểm chứng.
- Dùng node dự phòng hoặc blue/green pool nếu có.
- Giữ log và bằng chứng lỗi.
- Không xóa package cache/image cũ trước khi sự cố kết thúc.
- Chỉ đưa traffic trở lại khi readiness và smoke tests đạt.

## 12. Lab: nâng cấp image Nginx qua hai phiên bản

Lab dùng Docker Compose để so sánh hai image Nginx trên cùng cấu hình và kiểm tra hành vi sau khi đổi image. Thực hiện trong môi trường local hoặc staging.

### 12.1. Tạo thư mục lab

```bash
mkdir -p nginx-upgrade-lab
cd nginx-upgrade-lab
```

Tạo các file compose.yaml và nginx.conf trong thư mục này.

### 12.2. Tạo cấu hình Nginx

```nginx
worker_processes auto;

events {
    worker_connections 256;
}

http {
    log_format upgrade
        '$time_iso8601 request_id=$request_id '
        'status=$status request_time=$request_time '
        'upstream=$upstream_addr upstream_status=$upstream_status';

    access_log /var/log/nginx/access.log upgrade;

    server {
        listen 80;
        server_name upgrade.lab.test;

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            default_type text/plain;
            add_header X-Request-ID $request_id always;
            return 200 "nginx upgrade lab\n";
        }
    }
}
```

### 12.3. Pin image hiện tại

Trong compose.yaml, khai báo image version hiện tại đã chọn:

```yaml
services:
  nginx:
    image: nginx:1.27.5
    ports:
      - "18091:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

Tag là ví dụ minh họa; trong môi trường production cần pin digest đã xác minh.

### 12.4. Kiểm tra cấu hình và khởi động

```bash
docker compose config
docker compose pull
docker compose run --rm nginx nginx -t
docker compose up -d
docker compose ps
```

Gửi request baseline:

```bash
curl --noproxy '*' -i http://127.0.0.1:18091/healthz
curl --noproxy '*' -i http://127.0.0.1:18091/
```

Ghi status, response header, image ID và log.

### 12.5. Nâng cấp image

Đổi image trong compose.yaml sang version đích đã chọn, ví dụ:

```yaml
services:
  nginx:
    image: nginx:1.28.0
    ports:
      - "18091:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

Trước khi recreate, kiểm tra release notes và test config bằng image đích:

```bash
docker compose pull
docker compose run --rm nginx nginx -v
docker compose run --rm nginx nginx -V
docker compose run --rm nginx nginx -t
```

Nếu các file include, module hoặc certificate khác cũng cần mount, đưa chúng vào lệnh test giống môi trường thật.

### 12.6. Recreate container và kiểm tra

```bash
docker compose up -d --no-deps nginx
docker compose ps
docker compose logs --tail=100 nginx
```

Gửi lại các request baseline và so sánh:

- Status và response body.
- X-Request-ID.
- Access log.
- Container image ID.
- Nginx version.
- Health status.
- Error log.

### 12.7. Mô phỏng rollback image

Nếu image mới không đạt test, khôi phục version cũ trong compose.yaml, rồi:

```bash
docker compose pull
docker compose up -d --no-deps nginx
docker compose ps
```

Gửi lại request /healthz và /. Xác nhận container đang chạy image cũ và service phục hồi.

### 12.8. Dọn lab

```bash
docker compose down
cd ..
```

Chỉ xóa thư mục nginx-upgrade-lab nếu không còn cần file log/test. Không dùng docker system prune trên máy dùng chung vì có thể xóa image/cache của workload khác.

## 13. Chẩn đoán lỗi thường gặp sau nâng cấp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nginx không start | Cấu hình không tương thích hoặc module lỗi | nginx -t, error log, systemd journal |
| unknown directive | Dynamic module chưa load hoặc directive bị đổi | load_module, release notes, package list |
| module is not binary compatible | Module build cho binary khác | nginx -V, package source, module metadata |
| undefined symbol | Shared library hoặc ABI mismatch | ldd, file, package versions |
| Service vẫn dùng binary cũ | Package đã thay file nhưng process chưa restart | PID/process, systemctl status, service unit |
| nginx -t pass nhưng request lỗi | Runtime behavior, upstream hoặc TLS thay đổi | Smoke tests, access/error logs |
| TLS handshake fail | OpenSSL/default/certificate/protocol thay đổi | openssl s_client, error log |
| HTTP/2 không negotiate | Listener syntax, ALPN hoặc build support | curl --http2, openssl, nginx -V |
| WebSocket disconnect | Upgrade headers, timeout hoặc termination | Handshake 101, connection logs, drain |
| gRPC unavailable | grpc module, HTTP/2, TLS hoặc deadline | grpc client test, upstream log |
| Upstream 502/504 tăng | DNS, keepalive, timeout hoặc backend compatibility | upstream timings/status, resolver |
| Cache HIT/MISS thay đổi | Cache path/key/default hoặc permission | upstream_cache_status, cache logs |
| WAF không hoạt động | Module/ruleset mismatch hoặc context sai | module load, audit log, test payload |
| Rate limit thay đổi | Zone/key/default hoặc module behavior | 429 rate, limit status, config diff |
| Log JSON parse lỗi | Schema/escape hoặc variable module mất | log parser, nginx -t, sample line |
| Metrics mất dữ liệu | Exporter/module/API endpoint đổi | Scrape target, agent logs, endpoint |
| Container crash loop | Entrypoint, user, permission hoặc config | docker logs, inspect, healthcheck |
| Container không bind port | Port mapping, listen address hoặc privilege | docker inspect, ss, container logs |
| Readiness fail | Probe path hoặc service chưa sẵn sàng | Pod events, probe logs, endpoint |
| Latency tăng sau rollout | TLS, worker, buffering, module hoặc upstream change | p95/p99, CPU, upstream time |

### 13.1. Quy trình điều tra

1. Xác định node/image/package vừa thay đổi.
2. Ghi version và image digest thực tế.
3. Kiểm tra service process có dùng binary mới.
4. Chạy nginx -t bằng đúng binary/config.
5. Kiểm tra dynamic modules và dependencies.
6. Đọc error log và systemd/container events.
7. Gửi smoke request tới từng virtual host.
8. Kiểm tra TLS và protocol negotiation.
9. Đối chiếu upstream status/time và backend health.
10. Kiểm tra cache, auth, rate limit và WAF.
11. So sánh metrics/logs/traces với baseline.
12. Nếu vượt ngưỡng go/no-go, dừng rollout và rollback.

### 13.2. Lệnh kiểm tra thường dùng

```bash
nginx -v
nginx -V 2>&1
nginx -t
nginx -T
systemctl status nginx
journalctl -u nginx --since "10 minutes ago"
docker compose ps
docker compose logs --tail=100 nginx
```

Chỉ chạy lệnh phù hợp môi trường. nginx -T, logs và container inspect có thể chứa dữ liệu nội bộ; redact trước khi chia sẻ.

## 14. Checklist nâng cấp production

### Trước nâng cấp

- [ ] Xác nhận version hiện tại, version đích và package/image source.
- [ ] Đọc release notes, security advisories và compatibility matrix.
- [ ] Lưu Nginx configure arguments và module inventory.
- [ ] Kiểm tra OS, architecture, OpenSSL và shared libraries.
- [ ] Kiểm tra directive deprecated/removed và default changes.
- [ ] Backup config, package/image reference và module artifacts.
- [ ] Chuẩn bị staging và test matrix.
- [ ] Xác định canary, health checks và rollback thresholds.
- [ ] Bảo đảm capacity khi drain node.

### Trong nâng cấp

- [ ] Nâng cấp một node hoặc staging environment trước.
- [ ] Cài đúng dynamic modules tương thích.
- [ ] Chạy nginx -t bằng binary/image đích.
- [ ] Xác nhận service thực sự dùng binary mới.
- [ ] Chạy smoke tests cho virtual host, location và upstream.
- [ ] Kiểm tra TLS, HTTP/2, WebSocket và gRPC nếu sử dụng.
- [ ] Kiểm tra cache, WAF, auth và rate limit.
- [ ] Kiểm tra logs, metrics và traces.
- [ ] Theo dõi 4xx/5xx, latency, connection và resource usage.

### Sau nâng cấp

- [ ] Xác nhận tất cả node/image chạy đúng version/digest.
- [ ] So sánh metric với baseline.
- [ ] Kiểm tra error logs và worker restarts.
- [ ] Kiểm tra backend health và retry rate.
- [ ] Kiểm tra certificate/TLS và protocol negotiation.
- [ ] Xác nhận observability pipeline không mất dữ liệu.
- [ ] Lưu release record và bằng chứng kiểm thử.
- [ ] Giữ package/image/module cũ trong thời hạn rollback.
- [ ] Hoàn tất rollout chỉ khi tiêu chí go/no-go đạt.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| nginx -v cho biết chắc binary mà process đang chạy dùng | Nó báo version của executable được gọi; process cũ có thể vẫn chạy |
| nginx -t pass nghĩa là upgrade hoàn toàn an toàn | Nó kiểm tra syntax/load config, không thay thế runtime tests |
| Reload cấu hình sẽ kích hoạt binary mới | Reload thường dùng master process đang chạy; cần restart hoặc binary upgrade procedure |
| Dynamic module cũ luôn dùng được với Nginx mới | Cần kiểm tra ABI, build options, architecture và dependencies |
| --with-compat bảo đảm mọi module tương thích | Nó không bảo đảm tương thích mọi version/build |
| Image tag cố định luôn bất biến | Tag có thể bị registry thay đổi; digest mới xác định content |
| Container running nghĩa là ứng dụng khỏe | Cần health/readiness và request tests |
| Rollback chỉ cần quay lại nginx.conf | Có thể phải khôi phục package, module, library, image và config đồng bộ |
| TLS hoạt động trước nâng cấp sẽ luôn hoạt động sau | OpenSSL/default/certificate behavior có thể thay đổi |
| HTTP 200 chứng minh mọi tính năng Nginx hoạt động | Cần test WebSocket, gRPC, cache, auth, WAF và rate limit riêng |
| Một canary request thành công đủ để rollout | Cần quan sát traffic, latency, errors và nhiều loại request |
| Restart Nginx luôn zero downtime | Gián đoạn phụ thuộc topology, service unit và connection drain |
| NGINX Open Source và Plus có cùng module package | Package, feature và support matrix có thể khác |
| Downgrade package luôn đơn giản | Dependency hoặc data/config mới có thể không tương thích với bản cũ |
| Docker compose down là cách rollback | Nó dừng stack; rollback cần image/config cũ và chiến lược traffic phù hợp |

## 16. Bài tập thực hành

### Bài 1 — Lập inventory

Thu thập Nginx version, configure arguments, package source, OS, OpenSSL, module list, service unit và image digest. Tạo baseline trước nâng cấp.

### Bài 2 — Đọc release notes

Chọn một bản Nginx đích. Liệt kê breaking changes, deprecated directives, default changes, security fixes và module compatibility cần kiểm tra.

### Bài 3 — Dynamic module

Một node báo module is not binary compatible sau khi nâng cấp. Viết thứ tự kiểm tra package source, Nginx version, configure args, ABI, architecture, ldd và module package.

### Bài 4 — Package upgrade

Thiết kế quy trình nâng cấp trên Debian/Ubuntu hoặc RPM-based gồm mô phỏng transaction, backup, staging, nginx -t, kích hoạt binary mới và kiểm tra service.

### Bài 5 — Image upgrade

Pin image theo tag và digest. Viết Docker Compose deployment, test config bằng image đích, healthcheck, recreate và rollback về digest cũ.

### Bài 6 — Kiểm tra TLS và HTTP/2

Thiết kế test handshake, SNI, certificate chain, TLS versions và ALPN sau nâng cấp. Giải thích vì sao một response HTTP 200 qua HTTP/1.1 chưa chứng minh HTTP/2 hoạt động.

### Bài 7 — WebSocket và gRPC

Thiết kế smoke tests cho WebSocket handshake/long-lived connection và gRPC unary/streaming RPC. Nêu các timeout và protocol cần kiểm tra.

### Bài 8 — Canary và rolling upgrade

Một cụm có bốn Nginx node. Lập kế hoạch drain, nâng cấp, readiness, canary traffic, metric thresholds và thứ tự rollout.

### Bài 9 — Phân tích regression

Sau nâng cấp, p99 tăng 30%, 502 tăng và WAF module không load. Nêu cách xác định quan hệ giữa module failure, upstream latency và status.

### Bài 10 — Rollback

Thiết kế rollback đầy đủ cho package upgrade và image upgrade. Liệt kê artifact phải giữ và điều kiện đưa node trở lại traffic.

### Bài 11 — Observability

Chọn metrics/logs/traces để so sánh trước và sau nâng cấp. Thiết kế dashboard phân biệt lỗi do edge, upstream, TLS và application.

### Bài 12 — Go/no-go review

Tạo bảng tiêu chí bắt buộc trước khi rollout toàn bộ: config, modules, TLS, HTTP/2, WebSocket, gRPC, cache, security policy, performance, logs và rollback readiness.

### Tiêu chí nghiệm thu

- Lập được inventory chính xác của package/image và Nginx process.
- Đọc release notes và xác định breaking/default changes.
- Kiểm tra module compatibility, ABI và dependencies.
- Phân biệt reload cấu hình với restart/binary upgrade.
- Nâng cấp package hoặc image có pin version/digest.
- Kiểm thử các tính năng đang sử dụng và runtime behavior.
- Thực hiện canary/rolling update với health checks.
- Đọc metrics/logs/traces để phát hiện regression.
- Rollback được package, image, module và config.
- Có release record đủ để tái tạo bản trước và bản sau.

## 17. Tài liệu tham khảo chính thức

- [NGINX — Changes](https://nginx.org/en/CHANGES): lịch sử thay đổi và release notes của Nginx.
- [NGINX — Installing NGINX Open Source](https://docs.nginx.com/nginx/admin-guide/installing-nginx/installing-nginx-open-source/): package repository và cài đặt Nginx.
- [NGINX — Building dynamic modules](https://nginx.org/en/docs/dev/development_guide.html#modules): build và tương thích module.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): load_module, process và cấu hình core.
- [NGINX HTTP/2 Module](https://nginx.org/en/docs/http/ngx_http_v2_module.html): cấu hình HTTP/2.
- [NGINX WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade/Connection và proxy WebSocket.
- [NGINX gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): grpc_pass và gRPC upstream.
- [NGINX SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS và certificate configuration.
- [Docker — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): pin image theo digest.
- [Docker Compose — Updating containers](https://docs.docker.com/compose/how-tos/production/): triển khai Compose trong môi trường production.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling update và rollback Deployment.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): readiness, liveness và startup probes.
