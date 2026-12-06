# Quản lý chứng thư, khóa riêng và bí mật ngoài image

Trong module **NETWORK_PROXY_NGINX**, Nginx thường kết thúc TLS ở lớp edge hoặc tạo kết nối TLS tới backend. Để những kết nối này an toàn, Nginx cần chứng thư số, chuỗi chứng thư phù hợp và private key tương ứng. Một image container có thể được dùng ở nhiều môi trường, trong khi chứng thư, private key, API credential và các bí mật khác thay đổi theo môi trường và vòng đời vận hành.

Nguyên tắc quan trọng là **đóng gói phần mềm và cấu hình không bí mật trong image; cấp phát bí mật qua một kênh runtime được kiểm soát**. Không đưa private key, password, token, file .env nhạy cảm hoặc credential vào Dockerfile, build argument, source repository hay image layer. Nếu secret từng được copy vào một layer, xóa file ở layer sau không loại bỏ dữ liệu cũ khỏi image history.

Nginx cần đọc được certificate và private key khi nạp cấu hình. Vì vậy, triển khai phải xác định rõ ai cấp secret, secret xuất hiện ở đâu trong container/host, process nào có quyền đọc, cách cập nhật file, cách reload Nginx và cách rollback khi chứng thư mới không hợp lệ. Mount read-only giúp giảm nguy cơ ghi nhầm, nhưng không thay thế quản lý quyền truy cập, encryption at rest, audit và rotation.

Bài học tập trung vào **quản lý chứng thư, private key và bí mật ngoài image**, gồm TLS certificate chain, quyền file, runtime mounts, Docker secrets, Kubernetes Secrets, secret manager, tự động gia hạn, reload graceful, kiểm tra trước/sau triển khai và xử lý sự cố. Nội dung gắn với Nginx web server/reverse proxy, TLS/HTTPS, upstream TLS, container image và deployment pipeline.

Sau bài này, bạn có thể:

- Phân biệt certificate, certificate chain, public key và private key.
- Xác định chứng thư nào cần đặt ở Nginx và chứng thư nào cần tin cậy khi kết nối upstream.
- Giải thích vì sao secret không được đưa vào image, build args hoặc source control.
- Cấp phát certificate/key qua bind mount, Docker secrets, Kubernetes Secret hoặc external secret manager.
- Thiết lập owner, group, mode và read-only mount phù hợp với user chạy Nginx.
- Xử lý symlink, file rotation và volume update khi Nginx đang chạy.
- Kiểm tra certificate chain, SAN, expiry và sự tương ứng giữa certificate với private key.
- Xoay vòng chứng thư và private key mà không làm gián đoạn kết nối đang hoạt động.
- Dùng graceful reload và kiểm tra cấu hình trước khi chuyển sang certificate mới.
- Tự động gia hạn certificate bằng ACME/deploy hook theo cách có thể quan sát và rollback.
- Bảo vệ bí mật upstream, API credential và secret runtime khác.
- Dựng lab container-oriented với secret mount, Nginx TLS và quy trình rotate/reload.

## 1. Chứng thư, chuỗi chứng thư và private key

### 1.1. Certificate

TLS certificate là chứng thư số X.509 chứa public key, danh tính subject/SAN, issuer, thời hạn hiệu lực và chữ ký của CA. Với HTTPS public, certificate thường được CA ký và client kiểm tra chain về trust anchor mà nó tin cậy.

Certificate không phải secret. Nó chứa public key và có thể được gửi cho client trong TLS handshake. Tuy nhiên, certificate phải được bảo vệ khỏi thay thế trái phép vì attacker có thể gây lỗi kết nối hoặc đưa certificate không đáng tin cậy vào dịch vụ.

### 1.2. Private key

Private key là dữ liệu bí mật dùng trong hoạt động mật mã TLS. Tùy thuật toán và TLS version, nó được dùng để ký handshake hoặc thực hiện các thao tác mật mã tương ứng. Private key không được gửi cho client.

Nếu private key bị lộ, attacker có thể mạo danh dịch vụ trong những điều kiện nhất định cho tới khi certificate/key bị thu hồi hoặc hết hiệu lực. Cần xem việc lộ private key là sự cố bảo mật: cô lập, rotate/reissue certificate, thu hồi khi cần và điều tra phạm vi ảnh hưởng.

### 1.3. Certificate chain

Một file full chain thường chứa leaf/server certificate trước, sau đó là các intermediate certificate cần thiết để client xây dựng đường tin cậy tới root CA. Root CA thường đã nằm trong trust store của client và thường không cần gửi trong chain.

Trong Nginx:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /run/secrets/tls_fullchain.pem;
    ssl_certificate_key /run/secrets/tls_privkey.pem;
}
```

Tên file chỉ là ví dụ. Đảm bảo file certificate được cấu hình có leaf certificate đúng host và intermediate chain cần thiết. Thiếu intermediate có thể làm một số client báo lỗi chain dù browser hoặc thiết bị khác vẫn kết nối được nhờ cache/AIA behavior.

### 1.4. Certificate và private key phải là một cặp

Public key trong certificate phải tương ứng với private key được Nginx nạp. Nếu đặt nhầm key, Nginx có thể báo lỗi khi kiểm tra cấu hình hoặc khởi động/reload.

Không chỉ dựa vào tên file. Kiểm tra public key fingerprint hoặc modulus theo loại key và dùng công cụ phù hợp để xác nhận cặp certificate/key.

### 1.5. SAN và hostname

Client hiện đại kiểm tra Subject Alternative Name (SAN) để đối chiếu hostname. Đảm bảo certificate có DNS SAN phù hợp với virtual host. Common Name đơn lẻ không nên được coi là thay thế chắc chắn cho SAN.

Nếu phục vụ nhiều domain, dùng certificate có SAN tương ứng hoặc tách server block/certificate theo yêu cầu. Không dùng wildcard rộng hơn phạm vi cần thiết.

### 1.6. TLS cho client và TLS tới upstream

Có hai trust boundary riêng:

1. **Client → Nginx:** Nginx trình certificate/key của server cho client.
2. **Nginx → HTTPS upstream:** Nginx xác minh certificate của backend bằng CA trust store phù hợp và gửi SNI nếu cần.

Certificate server của Nginx không tự làm cho kết nối upstream an toàn. Khi proxy tới HTTPS backend, bật xác minh upstream certificate và cấu hình trusted CA:

```nginx
location /api/ {
    proxy_pass https://api_backend;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;
    proxy_ssl_verify_depth 3;
}
```

File CA public không phải private key, nhưng vẫn phải được quản lý để tránh thay trust anchor trái phép. Nếu upstream yêu cầu mutual TLS, Nginx có thể cần client certificate và private key riêng qua proxy_ssl_certificate/proxy_ssl_certificate_key; cấp phát các file đó ngoài image giống server key.

## 2. Vì sao bí mật phải nằm ngoài image?

### 2.1. Image cần dùng lại giữa môi trường

Một image Nginx có thể chạy ở development, staging và production. Nếu private key được copy vào image, cùng secret có thể xuất hiện trong mọi môi trường, registry, cache build và máy developer.

Tách secret khỏi image cho phép:

- Dùng cùng image digest ở nhiều môi trường.
- Cấp certificate riêng theo hostname/environment.
- Rotate key mà không rebuild image.
- Thu hồi quyền truy cập secret theo workload.
- Audit ai hoặc workload nào đọc secret.
- Giảm số nơi cần xử lý khi key bị lộ.

### 2.2. Dockerfile không phải secret manager

Không làm như sau:

```dockerfile
FROM nginx:stable
COPY tls/private.key /etc/nginx/tls/private.key
COPY tls/fullchain.pem /etc/nginx/tls/fullchain.pem
```

File có thể tồn tại trong image layer và được tải xuống từ registry bởi bất kỳ principal có quyền pull image. Xóa file ở một layer sau không xóa dữ liệu khỏi layer trước.

Cũng tránh:

```dockerfile
FROM nginx:stable
ARG TLS_PRIVATE_KEY
ENV API_TOKEN=secret-value
RUN printf '%s' "$TLS_PRIVATE_KEY" > /etc/nginx/tls/private.key
```

Build args, environment, build logs, cache và metadata có thể để lộ secret. Không dùng chúng làm kênh truyền private key.

### 2.3. Secret không phải config thông thường

Cấu hình Nginx như server_name, proxy_pass hoặc timeout có thể nằm trong image hoặc config deployment nếu không chứa secret. Private key, password, token, credential database và API secret cần được quản lý với quyền hạn riêng.

Một file public CA certificate có thể nằm trong image nếu phù hợp với quy trình trust management; private key thì không. Dù file không bí mật, việc thay đổi CA trust bundle vẫn là thay đổi bảo mật cần review.

### 2.4. Không commit secret vào repository

Không commit private key PEM/DER, keystore chứa private key và password, API token, bearer token, password upstream, database credential, ACME account private key hoặc file .env chứa giá trị nhạy cảm.

Dùng secret scanning, pre-commit checks và CI policy để ngăn secret bị thêm vào repository. Nếu secret đã commit, xóa khỏi working tree không đủ; phải rotate/revoke vì secret có thể còn trong Git history, fork, cache hoặc artifact.

## 3. Mô hình cấp phát secret runtime

Có nhiều cách đưa certificate và key vào container/process. Chọn theo nền tảng, threat model và quy trình vận hành.

### 3.1. Bind mount từ host

Host giữ certificate/key trong thư mục bảo vệ; container mount vào đường dẫn runtime:

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - /srv/nginx-secrets/site/fullchain.pem:/run/secrets/tls_fullchain.pem:ro
      - /srv/nginx-secrets/site/privkey.pem:/run/secrets/tls_privkey.pem:ro
```

Ưu điểm là đơn giản và dễ hiểu. Rủi ro gồm quyền host không đúng, backup không mã hóa, file bị đọc bởi user khác và secret mount nhầm vào container.

Đường dẫn host phải được tạo trước với owner/mode phù hợp. Không lưu key trong thư mục project có thể bị commit hoặc đồng bộ cloud.

### 3.2. Read-only mount

Mount read-only giảm khả năng process trong container ghi đè key:

```yaml
volumes:
  - /srv/nginx-secrets/site:/run/secrets:ro
```

Read-only không ngăn process đọc secret. Cần giới hạn ai có quyền truy cập Docker daemon, host filesystem và container exec. Người có quyền quản trị host hoặc Docker daemon thường có thể đọc mounted secret.

### 3.3. Docker secrets

Docker Swarm hỗ trợ Docker secrets cho dữ liệu nhạy cảm. Secret được cấp cho service và xuất hiện trong container ở đường dẫn thường là /run/secrets/<secret_name>. Secret được phân phối và quản lý theo cơ chế của Swarm.

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "443:443"
    secrets:
      - tls_fullchain
      - tls_privkey
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro

secrets:
  tls_fullchain:
    external: true
  tls_privkey:
    external: true
```

Nginx có thể tham chiếu:

```nginx
ssl_certificate /run/secrets/tls_fullchain;
ssl_certificate_key /run/secrets/tls_privkey;
```

Docker secrets được thiết kế để cấp dữ liệu nhạy cảm cho service, nhưng vẫn cần quản lý quyền ai được tạo, gắn, đọc và rotate secret. Không nhầm Docker Swarm secrets với mọi cơ chế file mount có tên secret.

### 3.4. Docker Compose secrets

Compose có thể khai báo secret từ file hoặc source được hỗ trợ:

```yaml
services:
  nginx:
    image: nginx:stable
    secrets:
      - tls_fullchain
      - tls_privkey

secrets:
  tls_fullchain:
    file: ./runtime-secrets/fullchain.pem
  tls_privkey:
    file: ./runtime-secrets/privkey.pem
```

Trong môi trường Compose thông thường, file secret có thể chỉ được mount từ host vào container. Đây không tự động có cùng cơ chế mã hóa/phân phối như Docker Swarm secrets. Bảo vệ file nguồn trên host, quyền truy cập Docker daemon và backup.

Không commit thư mục runtime-secrets vào repository. Dùng file ngoài workspace, permission chặt và ignore rule như lớp phòng vệ bổ sung; ignore rule không thay thế secret manager.

### 3.5. Kubernetes Secret

Kubernetes Secret có thể mount vào Pod dưới dạng volume:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx-edge
spec:
  containers:
    - name: nginx
      image: nginx:stable
      ports:
        - containerPort: 443
      volumeMounts:
        - name: tls
          mountPath: /run/secrets/tls
          readOnly: true
  volumes:
    - name: tls
      secret:
        secretName: nginx-tls
        defaultMode: 0400
```

Secret object chứa các giá trị được encode Base64 trong manifest/API representation; Base64 **không phải encryption**. Bảo vệ Kubernetes API bằng RBAC, bật encryption at rest cho Secret trong datastore theo cấu hình cluster, giới hạn node access và tránh in manifest có secret vào CI logs.

Với Nginx, có thể trỏ tới:

```nginx
ssl_certificate /run/secrets/tls/tls.crt;
ssl_certificate_key /run/secrets/tls/tls.key;
```

### 3.6. Kubernetes volume update và subPath

Kubernetes có thể cập nhật nội dung Secret volume theo cơ chế projected volume, nhưng cập nhật không nhất thiết xuất hiện tức thời. Nếu mount một file bằng subPath, container thường không nhận được các cập nhật Secret mới theo cách volume mount thông thường.

Nginx cũng không tự reload chỉ vì nội dung file mount thay đổi. Cần một controller/reloader hoặc deploy hook theo dõi thay đổi và thực hiện kiểm tra + graceful reload. Xác minh behavior trên Kubernetes version và volume type thực tế.

### 3.7. External secret manager

Các hệ thống secret manager có thể cấp secret cho workload qua agent, CSI driver, operator hoặc API được xác thực bằng workload identity. Ví dụ kiến trúc:

```mermaid
flowchart LR
    SM[Secret manager / PKI] -->|Issue or rotate certificate and key| A[Runtime agent or CSI]
    A -->|Read-only files| V[Secret volume]
    I[Immutable Nginx image] --> P[Nginx Pod or container]
    V --> P
    P -->|TLS certificate| C[Client]
```

Ưu điểm:

- Centralized access control và audit.
- Rotation theo policy.
- Workload identity thay cho credential tĩnh.
- Có thể cấp certificate ngắn hạn.
- Giảm việc phân phối file thủ công.

Cần xử lý availability, cache, renew failure, permission, API rate limit và hành vi khi secret manager không sẵn sàng. Không để Nginx phụ thuộc vào secret manager trong mỗi TLS handshake; thông thường agent/controller cấp file trước, Nginx đọc file tại startup/reload.

## 4. Quyền file và user chạy Nginx

### 4.1. Ai đọc private key?

Nginx thường có master process và worker processes. Khi nạp cấu hình, master process mở certificate/key và chuẩn bị tài nguyên cho workers. Với container chạy non-root, process có thể không có quyền đọc file nếu owner/group/mode không được thiết kế đúng.

Không giả định user Nginx giống nhau giữa mọi image/package. Kiểm tra Docker image, entrypoint, user directive, process UID/GID và cách container được khởi chạy.

### 4.2. Permission tối thiểu

Ví dụ trên Linux host:

```bash
chown root:nginx /srv/nginx-secrets/site/privkey.pem
chmod 0640 /srv/nginx-secrets/site/privkey.pem

chown root:nginx /srv/nginx-secrets/site/fullchain.pem
chmod 0644 /srv/nginx-secrets/site/fullchain.pem
```

Tên group nginx là ví dụ; thay bằng group mà process nạp cấu hình thực sự sử dụng. Nếu master chạy root và chỉ worker chạy user nginx, cần xem xét chính sách host/container cụ thể. Không mở quyền private key thành 0644 để chữa lỗi permission.

Nếu Nginx chạy non-root hoàn toàn, owner/group của key phải cho UID/GID đó quyền đọc. Thư mục cha cũng cần execute/traverse permission.

### 4.3. Read-only filesystem

Có thể chạy container với root filesystem read-only và chỉ mount writable directories cần thiết:

- /var/cache/nginx nếu cần cache.
- /var/run hoặc đường dẫn PID nếu cần.
- /var/log/nginx nếu ghi file log.
- tmp directories được cấu hình rõ.

Secret mount nên read-only. Không để process Nginx có quyền sửa certificate/key hoặc ghi vào secret volume.

### 4.4. Umask và file mới

Khi agent/renewal hook tạo file mới, kiểm soát umask, owner, group và mode. Một file key mới có thể được tạo với quyền quá rộng hoặc owner khác file cũ. Kiểm tra permission sau mỗi lần rotate, không chỉ lúc cài đặt ban đầu.

### 4.5. SELinux và AppArmor

Trên host có SELinux/AppArmor, quyền Unix mode đúng vẫn chưa chắc process được đọc file. Cần policy/label phù hợp cho mount path. Không tắt toàn bộ mandatory access control chỉ để khắc phục lỗi đọc key; xác định denial trong audit log và điều chỉnh policy tối thiểu.

## 5. Kiểm tra certificate và private key

Trước khi reload Nginx, kiểm tra file mới. Không chờ tới lúc client báo TLS handshake failure.

### 5.1. Xem thông tin certificate

```bash
openssl x509 -in fullchain.pem -noout \
  -subject -issuer -serial -dates -ext subjectAltName
```

Kiểm tra subject/SAN, issuer, notBefore/notAfter, serial number và thuật toán/key size theo policy.

### 5.2. Kiểm tra certificate chain

```bash
openssl verify -CAfile trusted-ca.pem \
  -untrusted intermediates.pem server.crt
```

Cách cung cấp CA/intermediate phụ thuộc cấu trúc file. Có thể dùng fullchain đúng định dạng cho Nginx và kiểm tra bằng client thật hoặc SSL test trong môi trường staging.

### 5.3. So khớp certificate với private key

Với RSA, có thể so modulus hash:

```bash
openssl x509 -in server.crt -noout -modulus | openssl sha256
openssl rsa -in privkey.pem -noout -modulus | openssl sha256
```

Hai hash phải trùng nhau. Với EC hoặc loại key khác, so sánh public key được trích xuất:

```bash
openssl x509 -in server.crt -pubkey -noout > cert-pubkey.pem
openssl pkey -in privkey.pem -pubout > key-pubkey.pem
diff cert-pubkey.pem key-pubkey.pem
```

Không in private key ra terminal, ticket hoặc log. Các lệnh trên chỉ xuất public key hoặc hash.

### 5.4. Kiểm tra private key có đọc được

```bash
openssl pkey -in privkey.pem -noout -check
```

Nếu key được mã hóa bằng passphrase, Nginx cần cách cung cấp passphrase theo khả năng phiên bản/build và quy trình vận hành. Không đặt passphrase trong image hoặc command line dễ lộ. Với deployment tự động, cân nhắc private key không mã hóa trong file nhưng được bảo vệ nghiêm ngặt bởi secret manager, host security và quyền truy cập; lựa chọn này cần threat model rõ.

### 5.5. Kiểm tra cấu hình Nginx

```bash
nginx -t
```

Lệnh này xác minh cú pháp và thử mở một số file được tham chiếu. Chạy bằng đúng binary, config và prefix của instance cần deploy. Nếu nginx -t thất bại, không reload.

### 5.6. Kiểm tra TLS sau reload

```bash
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts </dev/null
```

Kiểm tra leaf certificate, chain, SAN, expiry và verify result. Với môi trường production, dùng thêm client/browser hoặc synthetic monitoring từ network path thực tế.

## 6. Xoay vòng certificate và private key

Certificate có thời hạn. Cần quy trình renew/rotate trước khi hết hạn, không đợi sự cố.

### 6.1. Rotation không phải chỉ copy đè file

Một lần rotate gồm:

1. Cấp certificate/key mới từ CA hoặc PKI.
2. Kiểm tra hostname, chain, expiry và cặp key.
3. Đưa file vào secret store hoặc runtime volume.
4. Đảm bảo owner/mode và mount path đúng.
5. Kiểm tra cấu hình Nginx với file mới.
6. Graceful reload.
7. Kiểm tra certificate thực tế được phục vụ.
8. Theo dõi lỗi TLS và giữ phương án rollback.

### 6.2. Atomic file replacement

Không ghi đè file key đang được Nginx dùng theo cách để process đọc phải thấy file ghi dở. Tạo file mới trong cùng filesystem, đặt quyền, fsync nếu quy trình yêu cầu, rồi atomic rename/switch symlink theo quy trình đã kiểm thử.

Ví dụ ý tưởng:

```bash
install -o root -g nginx -m 0640 new-privkey.pem \
  /srv/nginx-secrets/site/privkey.pem.next

install -o root -g root -m 0644 new-fullchain.pem \
  /srv/nginx-secrets/site/fullchain.pem.next

mv /srv/nginx-secrets/site/privkey.pem.next \
   /srv/nginx-secrets/site/privkey.pem
mv /srv/nginx-secrets/site/fullchain.pem.next \
   /srv/nginx-secrets/site/fullchain.pem
```

Đây là ví dụ rút gọn. Nếu certificate và key được thay riêng, có một khoảng thời gian cặp file không khớp. An toàn hơn là đặt mỗi generation trong thư mục riêng và chuyển một symlink/directory pointer theo một bước atomic, sau đó reload. Kiểm tra Nginx có mở đúng target sau switch.

### 6.3. Symlink trong ACME clients

Một số ACME client lưu file thực trong thư mục archive và tạo symlink ổn định trong thư mục live. Nếu container chỉ mount file symlink nhưng không mount target của symlink, Nginx có thể thấy broken link.

Mount toàn bộ cây thư mục cần thiết hoặc copy artifact đã kiểm tra sang một secret volume runtime. Không chỉ mount riêng symlink mà bỏ mất target.

### 6.4. Graceful reload

Sau khi secret files đã được cập nhật:

```bash
nginx -t && nginx -s reload
```

Reload yêu cầu master process đọc cấu hình và file certificate/key mới, khởi tạo workers mới, rồi cho workers cũ hoàn tất request đang xử lý. Nếu cấu hình mới không hợp lệ, Nginx thường giữ cấu hình cũ và tiếp tục phục vụ; vẫn cần kiểm tra exit code/error log để xác nhận.

Trong container, có thể gửi HUP tới PID 1 nếu Nginx master là PID 1:

```bash
docker kill --signal=HUP nginx-edge
```

Dùng đúng container/service và signal theo runtime. Không gửi signal tới nhầm process hoặc instance.

### 6.5. Reload không đồng nghĩa cert đã được cập nhật ở client

Sau reload, kiểm tra endpoint từ bên ngoài. Đọc file trong container chỉ xác nhận filesystem; nó không chứng minh Nginx đã nạp file mới hoặc load balancer/CDN phía trước đã cập nhật.

Dùng openssl s_client, curl hoặc synthetic check để xác minh serial, SAN, issuer và notAfter thực tế.

### 6.6. Rollback

Giữ generation trước đó trong secret manager hoặc một thư mục có quyền truy cập hạn chế. Nếu certificate mới sai SAN/chain hoặc reload thất bại:

1. Chuyển pointer/file về generation đã biết tốt.
2. Chạy nginx -t.
3. Reload graceful.
4. Kiểm tra certificate đang được phục vụ.
5. Ghi nhận nguyên nhân và xử lý generation lỗi ngoài luồng production.

Không xóa private key cũ cho tới khi rollout mới ổn định và chính sách retention/incident response cho phép.

## 7. Tự động gia hạn với ACME

ACME giúp tự động cấp và gia hạn certificate, ví dụ bằng Let's Encrypt. Tự động hóa cần bao gồm cả việc đưa certificate mới tới Nginx và reload, không chỉ chạy lệnh renew.

### 7.1. HTTP-01 và DNS-01

- **HTTP-01:** CA kiểm tra challenge qua HTTP trên domain. Nginx cần route challenge phù hợp và public reachability.
- **DNS-01:** CA kiểm tra TXT record trong DNS. Hữu ích cho wildcard certificate hoặc môi trường không public port 80, nhưng DNS API credential phải được bảo vệ rất chặt.

Không đặt DNS provider API token trong image hoặc source repository. Dùng credential scope tối thiểu và secret manager/agent.

### 7.2. Renewal timer

ACME client thường có timer/cron kiểm tra và gia hạn khi certificate tới ngưỡng phù hợp. Kiểm tra timer thực sự hoạt động, log renewal, expiry alert và khả năng reach CA.

### 7.3. Deploy hook

Sau khi renew thành công, deploy hook có thể:

- Xác minh certificate/key mới.
- Đưa artifact vào secret volume.
- Đặt owner/mode.
- Chạy nginx -t.
- Reload graceful.
- Kiểm tra endpoint trả certificate mới.
- Gửi alert nếu bước nào thất bại.

Không reload khi renewal thất bại hoặc file mới chưa hoàn chỉnh. Hook phải chạy bằng quyền tối thiểu cần thiết và không ghi private key vào stdout/stderr.

### 7.4. Container không tự có certbot

Nginx official image không tự cấp hoặc gia hạn certificate. Có thể chạy ACME client/agent riêng trên host hoặc trong một workload riêng, rồi mount secret volume cho Nginx. Giữ trách nhiệm renew và trách nhiệm serve TLS tách biệt giúp image Nginx đơn giản hơn.

### 7.5. Alert expiry

Theo dõi ngày hết hạn certificate đang được phục vụ, không chỉ file trong secret store. Alert trước expiry đủ lâu để có thời gian xử lý CA outage, DNS lỗi, challenge lỗi hoặc deploy hook thất bại.

## 8. Quản lý các bí mật khác ngoài TLS key

### 8.1. Upstream Basic Authentication

Nếu upstream yêu cầu credential, tránh hardcode trong image hoặc public config repository. Một số directive như proxy_set_header có thể đọc biến; secret được đưa vào qua file/env/agent theo cơ chế phù hợp với deployment.

Không ghi Authorization header của upstream vào access log hoặc debug output. Ưu tiên credential riêng cho từng service và quyền tối thiểu.

### 8.2. API token và mTLS client key

Nếu Nginx gọi một service cần API token hoặc mTLS, cấp token/key riêng cho workload Nginx. Không dùng chung private key server certificate cho client authentication nếu policy yêu cầu identity khác nhau.

### 8.3. Environment variables

Environment variables dễ dùng nhưng có thể xuất hiện trong process metadata, crash dump, diagnostics hoặc tooling. Không coi ENV là secret manager. Nếu image entrypoint cần biến để tạo config, tránh render secret thành file world-readable và tránh in environment khi debug.

### 8.4. Secret file permissions

Một secret file chỉ nên được đọc bởi process/UID/GID cần nó. Tránh mount toàn bộ secret store vào mọi container. Tách secret theo workload và môi trường; thu hồi quyền khi workload không còn cần.

### 8.5. Không log secret

Không ghi private key, passphrase, bearer token, password hoặc toàn bộ environment vào access log, error log, shell history, CI output hay monitoring event. Log metadata an toàn như secret version, certificate serial, expiry và rotation outcome.

## 9. TLS termination và upstream trust

### 9.1. TLS termination tại Nginx

Trong kiến trúc phổ biến, client thiết lập HTTPS tới Nginx; Nginx giải mã request rồi proxy HTTP nội bộ tới backend. Đây là TLS termination. Cần đánh giá network nội bộ có đáng tin không; nếu không, dùng TLS/mTLS tới upstream.

### 9.2. TLS tới upstream

Khi upstream là HTTPS, bật verify:

```nginx
location /internal-api/ {
    proxy_pass https://internal_api;

    proxy_ssl_server_name on;
    proxy_ssl_name internal-api.service.local;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    proxy_ssl_verify_depth 3;
}
```

Không tắt proxy_ssl_verify trong production chỉ để vượt qua lỗi certificate. Kiểm tra SAN, issuer, CA trust, SNI và hostname upstream.

### 9.3. mTLS tới upstream

Nếu backend yêu cầu client certificate:

```nginx
location /secure-api/ {
    proxy_pass https://secure_backend;

    proxy_ssl_server_name on;
    proxy_ssl_name secure-backend.service.local;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;

    proxy_ssl_certificate /run/secrets/backend-client.crt;
    proxy_ssl_certificate_key /run/secrets/backend-client.key;
}
```

Client certificate và private key được mount từ secret store. Key này cần quyền và vòng đời riêng. Backend phải xác minh certificate chain/client identity và áp dụng authorization tương ứng.

### 9.4. Trust bundle là cấu hình nhạy cảm

CA bundle chứa public certificates, không phải private key. Tuy vậy, thêm một CA tin cậy có thể mở rộng tập server mà Nginx chấp nhận. Quản lý CA bundle bằng review, versioning và rollout có kiểm soát.

## 10. Docker deployment mẫu

Ví dụ sau giả định certificate và private key được cấp trên host ở ngoài build context/image. Image Nginx chỉ chứa binary và cấu hình không bí mật.

### 10.1. Cấu trúc thư mục runtime trên host

```text
/srv/nginx-edge/
  compose.yaml
  nginx/
    nginx.conf
  runtime-secrets/
    fullchain.pem
    privkey.pem
```

Đặt thư mục runtime-secrets ngoài repository và giới hạn quyền host.

### 10.2. Compose file

```yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-edge
    ports:
      - "443:443"
    restart: unless-stopped
    read_only: true
    tmpfs:
      - /var/cache/nginx
      - /var/run
      - /tmp
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - /srv/nginx-edge/runtime-secrets/fullchain.pem:/run/secrets/tls_fullchain.pem:ro
      - /srv/nginx-edge/runtime-secrets/privkey.pem:/run/secrets/tls_privkey.pem:ro
```

Trong ví dụ, Nginx image và cấu hình không chứa private key. Kiểm tra entrypoint/image cần ghi file ở đường dẫn nào khi bật read_only; một số image có entrypoint scripts cần writable temp path. Điều chỉnh tmpfs và PID/cache paths theo image/version.

### 10.3. Nginx config

```nginx
events {}

http {
    upstream app_backend {
        server app:8080;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /run/secrets/tls_fullchain.pem;
        ssl_certificate_key /run/secrets/tls_privkey.pem;

        ssl_protocols TLSv1.2 TLSv1.3;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;
        }
    }
}
```

Ví dụ chỉ minh họa secret paths và TLS termination. Production cần thêm HTTP-to-HTTPS redirect, cipher/session policy phù hợp release, health/observability, security headers và network policy theo kiến trúc.

### 10.4. Kiểm tra secret trong container

```bash
docker compose exec nginx \
  sh -c 'test -r /run/secrets/tls_fullchain.pem && test -r /run/secrets/tls_privkey.pem'
```

Không cat private key ra terminal. Kiểm tra owner/mode trong container bằng stat và xác nhận Nginx master có quyền đọc.

### 10.5. Không rebuild khi rotate certificate

Khi certificate thay đổi, cập nhật runtime secret volume theo quy trình đã kiểm tra, chạy config test bên trong đúng container, sau đó gửi reload tới Nginx. Không cần build image mới chỉ vì certificate renewal.

## 11. Kubernetes deployment mẫu

### 11.1. Tạo Secret từ certificate/key

Một Secret kiểu kubernetes.io/tls thường có keys tls.crt và tls.key. Trong production, quản lý Secret qua certificate controller, external secret operator hoặc quy trình được bảo vệ. Không đưa literal private key vào manifest lưu trong Git.

### 11.2. Mount vào Pod

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-edge
spec:
  replicas: 2
  selector:
    matchLabels:
      app: nginx-edge
  template:
    metadata:
      labels:
        app: nginx-edge
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: https
              containerPort: 443
          volumeMounts:
            - name: tls
              mountPath: /run/secrets/tls
              readOnly: true
      volumes:
        - name: tls
          secret:
            secretName: nginx-edge-tls
            defaultMode: 0400
```

Nginx config trỏ tới /run/secrets/tls/tls.crt và /run/secrets/tls/tls.key. Kiểm tra UID/GID thực tế; defaultMode 0400 có thể khiến non-root process không đọc được nếu owner UID không khớp.

### 11.3. Secret encryption và RBAC

Base64 encoding không bảo vệ confidentiality. Cần encryption at rest cho Kubernetes Secret trong datastore, RBAC chỉ cho service account/operator cần thiết đọc Secret, hạn chế quyền list/watch, giới hạn node access và quyền exec vào Pod, không in Secret YAML hoặc decoded values vào CI logs, và audit thao tác đọc/tạo/cập nhật/xóa.

### 11.4. Rotation và rollout

Khi Secret object đổi, volume projection có thể được cập nhật sau một khoảng trễ. Nginx không tự reload. Có thể dùng reloader controller hoặc automation phát tín hiệu sau khi xác nhận volume đã đổi.

Nếu dùng subPath, cập nhật Secret có thể không được phản ánh vào mount. Dùng projected volume mount theo directory khi cần cập nhật, rồi kiểm tra và reload.

Với nhiều replicas, rollout từng Pod hoặc reload có kiểm soát, xác minh certificate trên từng endpoint/pod trước khi kết thúc rotation.

## 12. Quy trình triển khai và rollback

Một deployment an toàn cần một trình tự có thể lặp lại.

### 12.1. Trước triển khai

- Xác định certificate mới dành cho hostname nào.
- Kiểm tra issuer, SAN, expiry, chain và cặp key.
- Kiểm tra secret manager/volume cấp đúng generation.
- Xác nhận Nginx process có quyền đọc.
- Kiểm tra mount path, symlink target và SELinux/AppArmor.
- Chạy nginx -t với đúng config path.
- Ghi lại serial/expiry hiện tại đang phục vụ.
- Chuẩn bị generation trước để rollback.

### 12.2. Triển khai

1. Cấp certificate/key mới ngoài image.
2. Đưa file vào secret volume theo atomic update.
3. Xác minh owner/mode và nội dung certificate metadata.
4. Chạy nginx -t.
5. Nếu PASS, graceful reload.
6. Kiểm tra error log và process state.
7. Gọi endpoint bằng SNI đúng.
8. Xác nhận serial, SAN, chain và expiry mới.
9. Theo dõi lỗi TLS handshake và upstream availability.

### 12.3. Rollback

Nếu Nginx không nạp được file mới hoặc client nhận chain sai:

1. Chuyển về generation trước.
2. Kiểm tra quyền và symlink.
3. Chạy nginx -t.
4. Reload graceful.
5. Xác minh certificate cũ đang phục vụ.
6. Ghi lại lỗi và xử lý generation mới ngoài production.

### 12.4. Graceful reload và availability

Graceful reload tạo worker mới với cấu hình/certificate mới rồi cho worker cũ hoàn tất request. Nó thường tránh đóng tất cả connection ngay lập tức, nhưng không loại bỏ mọi rủi ro: listener/resource conflict, cấu hình lỗi, certificate lỗi hoặc process thiếu quyền vẫn có thể gây sự cố. Luôn kiểm tra sau reload.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Nginx báo cannot load certificate | Sai path, mount thiếu, file permission | ls/stat, mount, UID/GID, parent directory |
| Permission denied với private key | Owner/group/mode hoặc SELinux/AppArmor | Process user, file mode, audit denial |
| Key values mismatch | Certificate và private key không cùng cặp | So sánh public key fingerprint |
| Certificate expired | Renewal timer/hook không chạy | notAfter, ACME logs, alert |
| Client báo incomplete chain | Thiếu intermediate certificate | fullchain order, verify chain |
| Hostname mismatch | SAN không chứa hostname | openssl x509 -ext subjectAltName |
| Nginx vẫn phục vụ cert cũ | Chưa reload hoặc reload nhầm instance | master PID, config path, endpoint serial |
| Reload thất bại | Config/key invalid hoặc file unreadable | nginx -t, error log |
| Container không thấy secret mới | Bind mount/subPath/symlink update issue | Inspect mount type and target |
| Certbot renew thành công nhưng endpoint cũ | Deploy hook không copy/reload | Hook logs, secret volume, reload |
| Broken symlink trong container | Chỉ mount symlink nhưng thiếu target archive | Mount full tree hoặc copy artifact |
| Kubernetes Secret đã đổi nhưng Nginx cũ | Volume update delay hoặc chưa reload | Projected volume, reloader, nginx reload |
| Non-root container không đọc key | UID/GID không khớp với file mode | securityContext, fsGroup, file ownership |
| Upstream TLS verify failed | CA/SAN/SNI không đúng | proxy_ssl_name, trusted CA, backend cert |
| API token lộ trong image | Secret được COPY hoặc build arg | Image history/registry scan; rotate secret |
| Secret lộ trong CI output | Print env/file hoặc shell tracing | CI logs, disable tracing, rotate |
| Disk đầy khi log/renew | Không quản lý log/cache/artifact | Disk metrics, retention, cleanup |
| Certificate mới gây lỗi client | SAN/chain/algorithm compatibility | Test trên client matrix và rollback |

### 13.1. Kiểm tra certificate đang phục vụ

```bash
openssl s_client -connect 127.0.0.1:443 \
  -servername app.example.test -showcerts </dev/null 2>/dev/null |
openssl x509 -noout -subject -issuer -serial -dates
```

Chạy từ môi trường có thể truy cập endpoint và dùng đúng SNI. Với load balancer nhiều node, kiểm tra từng node hoặc từng endpoint.

### 13.2. Kiểm tra Nginx runtime

```bash
nginx -t
nginx -T
nginx -s reload
```

Không dùng nginx -T trong kênh log công khai vì output có thể chứa cấu hình nội bộ. Cấu hình không nên chứa secret literal, nhưng vẫn có thể lộ topology, hostname hoặc đường dẫn.

### 13.3. Không khắc phục bằng cách mở quyền key

Nếu permission denied, xác định process UID/GID, mount owner, group, mode và mandatory access control. Không chmod 0644 private key hoặc tắt SELinux chỉ để làm cho reload chạy.

## 14. Lab: Nginx TLS với certificate mount ngoài image

Lab tạo certificate self-signed cho hostname thử nghiệm, mount certificate/key từ host vào container và kiểm tra TLS. Sau đó thay certificate generation mới, reload Nginx và xác minh serial thay đổi.

**Yêu cầu:** Linux host có Docker Engine/Compose plugin, OpenSSL và curl. Lab dùng self-signed certificate nên client cần chỉ định CA/certificate để tin cậy. Dùng port 18443 trên loopback. Tất cả file nằm trong /tmp/nginx-secret-lab; không sử dụng secret production.

### 14.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-secret-lab/secrets
mkdir -p /tmp/nginx-secret-lab/nginx
```

### 14.2. Tạo self-signed certificate đầu tiên

```bash
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout /tmp/nginx-secret-lab/secrets/privkey.pem \
  -out /tmp/nginx-secret-lab/secrets/fullchain.pem \
  -days 2 \
  -subj "/CN=nginx-secret-lab.local" \
  -addext "subjectAltName=DNS:nginx-secret-lab.local"
```

Đây là key không mã hóa chỉ dùng cho lab local. Trong production, private key cần được cấp bởi PKI/ACME và lưu trong secret manager/runtime volume.

### 14.3. Thiết lập quyền

```bash
chmod 0700 /tmp/nginx-secret-lab/secrets
chmod 0600 /tmp/nginx-secret-lab/secrets/privkey.pem
chmod 0644 /tmp/nginx-secret-lab/secrets/fullchain.pem
```

Nếu Docker daemon cần đọc file từ host, bảo đảm daemon/runtime có quyền đọc theo chính sách host. Không mở private key cho mọi user.

### 14.4. Tạo Nginx config

Lưu file /tmp/nginx-secret-lab/nginx/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx.pid;
error_log /dev/stderr notice;

events {
    worker_connections 256;
}

http {
    access_log /dev/stdout;

    server {
        listen 8443 ssl;
        server_name nginx-secret-lab.local;

        ssl_certificate /run/secrets/fullchain.pem;
        ssl_certificate_key /run/secrets/privkey.pem;

        ssl_protocols TLSv1.2 TLSv1.3;

        location / {
            default_type text/plain;
            return 200 "TLS secret mount is working\n";
        }
    }
}
```

### 14.5. Tạo Compose file

Lưu file /tmp/nginx-secret-lab/compose.yaml:

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "127.0.0.1:18443:8443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./secrets/fullchain.pem:/run/secrets/fullchain.pem:ro
      - ./secrets/privkey.pem:/run/secrets/privkey.pem:ro
```

Certificate/key được mount từ thư mục host vào container. Compose file và image không chứa private key bytes.

### 14.6. Kiểm tra và khởi động

```bash
docker compose -f /tmp/nginx-secret-lab/compose.yaml config
docker compose -f /tmp/nginx-secret-lab/compose.yaml up -d
```

Nếu Nginx container không khởi động, xem logs:

```bash
docker compose -f /tmp/nginx-secret-lab/compose.yaml logs nginx
```

Lỗi permission có thể phụ thuộc UID/GID của container và Docker Desktop/host filesystem. Điều chỉnh quyền theo môi trường lab, không mở key rộng hơn cần thiết.

### 14.7. Kiểm tra HTTPS

```bash
curl -k --resolve nginx-secret-lab.local:18443:127.0.0.1 \
  https://nginx-secret-lab.local:18443/
```

Tùy chọn -k bỏ qua xác minh certificate chỉ cho bài lab self-signed này. Trong production, không dùng -k; cung cấp CA trust đúng và kiểm tra hostname.

### 14.8. Ghi nhận serial hiện tại

```bash
openssl x509 \
  -in /tmp/nginx-secret-lab/secrets/fullchain.pem \
  -noout -serial -dates -subject
```

So sánh serial file với certificate endpoint đang phục vụ bằng openssl s_client.

### 14.9. Tạo generation certificate mới

Tạo cặp mới trong thư mục tạm:

```bash
mkdir -p /tmp/nginx-secret-lab/next

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout /tmp/nginx-secret-lab/next/privkey.pem \
  -out /tmp/nginx-secret-lab/next/fullchain.pem \
  -days 2 \
  -subj "/CN=nginx-secret-lab.local" \
  -addext "subjectAltName=DNS:nginx-secret-lab.local"
```

Kiểm tra certificate/key pair trước khi thay:

```bash
openssl x509 -in /tmp/nginx-secret-lab/next/fullchain.pem \
  -pubkey -noout > /tmp/nginx-secret-lab/next/cert.pub

openssl pkey -in /tmp/nginx-secret-lab/next/privkey.pem \
  -pubout > /tmp/nginx-secret-lab/next/key.pub

diff /tmp/nginx-secret-lab/next/cert.pub \
  /tmp/nginx-secret-lab/next/key.pub
```

Lệnh diff không có output và exit code 0 nghĩa là public keys trùng nhau.

### 14.10. Thay secret và reload

Lab dùng bind mount từng file. Một số runtime giữ mount theo inode/file object khi host file được rename; vì vậy việc thay file trên host có thể không xuất hiện trong container. Để lab đơn giản và rõ ràng, dừng container, thay file, rồi start lại:

```bash
docker compose -f /tmp/nginx-secret-lab/compose.yaml down

install -m 0600 /tmp/nginx-secret-lab/next/privkey.pem \
  /tmp/nginx-secret-lab/secrets/privkey.pem

install -m 0644 /tmp/nginx-secret-lab/next/fullchain.pem \
  /tmp/nginx-secret-lab/secrets/fullchain.pem

docker compose -f /tmp/nginx-secret-lab/compose.yaml up -d
```

Trong production, dùng secret volume/secret manager có semantics cập nhật rõ ràng, sau đó chạy nginx -t và graceful reload. Lab restart container để tránh giả định sai về bind mount inode update.

### 14.11. Xác minh certificate mới

```bash
openssl s_client -connect 127.0.0.1:18443 \
  -servername nginx-secret-lab.local -showcerts </dev/null 2>/dev/null |
openssl x509 -noout -serial -dates -subject
```

Serial endpoint phải khớp với generation mới. Nếu không, kiểm tra mount, Nginx container logs và endpoint mapping.

### 14.12. Dừng lab và dọn secret

```bash
docker compose -f /tmp/nginx-secret-lab/compose.yaml down
```

Dừng container trước. Chỉ xóa lab files sau khi xác nhận không còn process/container dùng chúng. Xóa file không bảo đảm dữ liệu đã biến mất khỏi snapshot/backup/filesystem journal; không dùng secret thật trong lab.

## 15. Bài tập vận dụng có đáp án

### Bài 1. Certificate hay private key?

Client có thể nhận server certificate trong TLS handshake. Có thể gửi private key cùng lúc không?

**Đáp án:** Không. Certificate chứa public key và thông tin định danh; private key phải ở phía server và được bảo vệ.

### Bài 2. Full chain

Vì sao Nginx thường cần fullchain thay vì chỉ leaf certificate?

**Đáp án:** Client cần intermediate certificates để xây dựng chain tới CA tin cậy. Thiếu intermediate có thể khiến một số client không xác minh được.

### Bài 3. SAN

Certificate có CN đúng nhưng không có DNS SAN phù hợp. Có nên coi là hợp lệ cho client hiện đại không?

**Đáp án:** Không nên dựa vào CN đơn lẻ. Kiểm tra SAN phù hợp hostname.

### Bài 4. Secret trong Dockerfile

Vì sao COPY private.key rồi xóa file ở layer sau vẫn nguy hiểm?

**Đáp án:** File có thể còn trong layer trước và image history; người có quyền pull image có thể trích xuất.

### Bài 5. Build ARG

Có thể dùng ARG TLS_PRIVATE_KEY để truyền key trong Docker build không?

**Đáp án:** Không. Build args/cache/log/metadata không phải secret channel an toàn. Cấp secret runtime ngoài image.

### Bài 6. Read-only mount

Mount private key read-only có nghĩa không ai đọc được key không?

**Đáp án:** Không. Read-only ngăn ghi qua mount, không ngăn process có quyền đọc hoặc admin host/Docker daemon đọc secret.

### Bài 7. Docker Compose secrets

Compose file secret từ file host có mặc nhiên giống cơ chế phân phối mã hóa của Docker Swarm secrets không?

**Đáp án:** Không. Compose thường mount file nguồn từ host; phải tự bảo vệ file host và quyền Docker daemon.

### Bài 8. Kubernetes Base64

Kubernetes Secret dùng Base64. Dữ liệu có được mã hóa không?

**Đáp án:** Base64 chỉ là encoding. Cần encryption at rest, RBAC và bảo vệ API/datastore.

### Bài 9. Kubernetes subPath

Secret được mount qua subPath. Có thể kỳ vọng file tự cập nhật khi Secret object đổi không?

**Đáp án:** Không. subPath mount thường không nhận cập nhật projected Secret như volume directory thông thường. Thiết kế mount/reloader phù hợp.

### Bài 10. Permission

Nginx báo permission denied khi mở private key. Có nên chmod 0644 không?

**Đáp án:** Không. Kiểm tra process UID/GID, owner/group, mode, parent directory và SELinux/AppArmor; cấp quyền đọc tối thiểu.

### Bài 11. Certificate/key mismatch

Hai file có tên tương ứng nhưng Nginx báo key values mismatch. Nguyên nhân?

**Đáp án:** Certificate và private key không phải một cặp. So sánh public key và cấp lại đúng generation.

### Bài 12. Graceful reload

Vì sao chạy nginx -t trước nginx -s reload?

**Đáp án:** Để phát hiện lỗi cấu hình, certificate hoặc key trước khi yêu cầu master nạp generation mới.

### Bài 13. Reload và endpoint

nginx -s reload trả thành công có chứng minh client đang nhận certificate mới không?

**Đáp án:** Chưa. Cần kiểm tra endpoint qua TLS/SNI, serial, SAN, chain và expiry.

### Bài 14. ACME renew

ACME client gia hạn certificate thành công. Có đủ để Nginx phục vụ certificate mới không?

**Đáp án:** Không. Cần đưa file mới vào runtime mount, kiểm tra quyền/cặp key, chạy config test và reload.

### Bài 15. Upstream TLS

Nginx proxy_pass tới HTTPS backend nhưng proxy_ssl_verify off. Rủi ro là gì?

**Đáp án:** Nginx không xác minh danh tính backend, có thể chấp nhận server giả mạo hoặc kết nối bị can thiệp. Cấu hình trusted CA, SNI và verify.

### Bài 16. mTLS client key

Nginx dùng client certificate để kết nối upstream. Có nên dùng chung server private key public-facing không?

**Đáp án:** Không mặc định. Tách identity/key theo trust boundary và policy của từng workload.

### Bài 17. Rotation atomic

Vì sao không ghi trực tiếp đè file private key đang được dùng?

**Đáp án:** Process có thể thấy file ghi dở hoặc certificate/key ở hai generation khác nhau. Tạo generation mới, xác minh rồi atomic switch và reload.

### Bài 18. Secret bị commit

Đã xóa private key khỏi Git working tree. Secret có an toàn trở lại không?

**Đáp án:** Không. Git history, clone, fork và artifact có thể còn dữ liệu. Phải rotate/reissue/revoke và xử lý lịch sử theo incident process.

## 16. Checklist quản lý certificate và secret

### Phân loại và cấp phát

- [ ] Certificate public và private key được quản lý riêng.
- [ ] Private key không nằm trong source, build context hoặc image layer.
- [ ] Không truyền secret qua Docker ARG/ENV hoặc CI command output.
- [ ] Mỗi environment/workload có secret riêng theo policy.
- [ ] Secret được cấp từ protected host path, Docker/Kubernetes secret hoặc external manager.
- [ ] Workload chỉ được đọc đúng secret cần thiết.
- [ ] Secret manager có access control và audit.

### Certificate correctness

- [ ] SAN khớp hostname.
- [ ] Issuer/chain đúng và intermediate đầy đủ.
- [ ] notBefore/notAfter hợp lệ.
- [ ] Certificate và private key là một cặp.
- [ ] Key algorithm/size phù hợp policy.
- [ ] Upstream CA trust và SNI được cấu hình nếu dùng HTTPS upstream.
- [ ] mTLS client key được tách theo workload identity.

### Runtime access

- [ ] Owner/group/mode phù hợp process thực tế.
- [ ] Private key không có quyền đọc rộng không cần thiết.
- [ ] Secret mount read-only.
- [ ] Parent directory có traversal permission đúng.
- [ ] SELinux/AppArmor policy cho phép đúng đường dẫn.
- [ ] Symlink target nằm trong mount.
- [ ] Kubernetes subPath/projected volume behavior đã được hiểu.
- [ ] Read-only root filesystem có writable paths được khai báo rõ.

### Rotation và reload

- [ ] Có lịch/automation renew trước expiry.
- [ ] Có alert cho expiry và renew failure.
- [ ] New generation được kiểm tra trước khi switch.
- [ ] File replacement có atomic strategy.
- [ ] Owner/mode được xác minh sau mỗi rotation.
- [ ] Chạy nginx -t trước reload.
- [ ] Graceful reload đúng instance/container.
- [ ] Endpoint thực tế được kiểm tra bằng SNI.
- [ ] Có rollback generation trước và quy trình thu hồi key lộ.
- [ ] Không xóa key cũ trước khi rollout ổn định và retention cho phép.

### Observability và incident response

- [ ] Log không chứa private key, token, password hoặc passphrase.
- [ ] Có ghi nhận serial, expiry, secret version và rotation outcome.
- [ ] Secret read/update được audit.
- [ ] Backup và secret store được bảo vệ.
- [ ] Có quy trình rotate/revoke khi secret bị lộ.
- [ ] Đã kiểm thử restore/rollback và renew hook trong staging.

## 17. Tổng kết

Certificate, private key và các credential runtime cần được quản lý như tài sản bảo mật có vòng đời riêng. Image Nginx nên chứa binary và cấu hình không bí mật; certificate/key được cấp qua host mount, Docker/Kubernetes secrets hoặc external secret manager. Không đưa private key vào Dockerfile, build args, environment dùng như secret store hay source repository.

Một triển khai đúng cần certificate chain và SAN hợp lệ, private key khớp certificate, quyền đọc tối thiểu, mount read-only và trust boundary rõ ràng. Khi rotate, tạo generation mới, kiểm tra chain/key/permission, cập nhật volume theo cách an toàn, chạy nginx -t rồi graceful reload. Cuối cùng xác minh certificate thực tế được phục vụ qua TLS/SNI; reload thành công không thay thế kiểm tra endpoint.

Tự động gia hạn ACME phải bao gồm deploy hook, reload, alert và rollback. Kubernetes Secret Base64 không phải encryption; Compose file secret không mặc nhiên có cùng cơ chế với Swarm secrets; volume update cũng không tự khiến Nginx reload. Với upstream HTTPS/mTLS, quản lý CA trust và client key riêng cho trust boundary đó.

Nếu private key bị lộ, xóa file khỏi image hoặc repository không đủ. Cần rotate/reissue/revoke theo incident process và kiểm tra mọi bản sao, layer, history, backup và log có thể đã chứa secret.

## Tài liệu tham khảo

- [NGINX — Configuring HTTPS Servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [NGINX — ngx_http_proxy_module: proxy SSL directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker — Swarm secrets](https://docs.docker.com/engine/swarm/secrets/)
- [Docker Compose — Secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Distribute credentials securely using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/)
- [Let's Encrypt — Challenge Types](https://letsencrypt.org/docs/challenge-types/)
- [Let's Encrypt — Renewing certificates](https://letsencrypt.org/docs/renewal/)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
