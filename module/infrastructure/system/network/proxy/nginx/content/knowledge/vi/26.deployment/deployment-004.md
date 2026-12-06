# Kiểm tra cấu hình trong CI trước khi triển khai

## 1. Vì sao cần kiểm tra cấu hình Nginx trong CI?

Nginx thường nằm ở điểm tiếp nhận request đầu tiên của ứng dụng. Một lỗi nhỏ trong `nginx.conf`, virtual host, `location`, `upstream`, TLS hoặc file được `include` có thể khiến Nginx không khởi động, không reload được hoặc chuyển request sai backend. Nếu chỉ phát hiện lỗi sau khi cập nhật máy chủ production, thời gian khôi phục sẽ dài và người dùng có thể bị ảnh hưởng.

Continuous Integration (CI) cho phép kiểm tra cấu hình mỗi khi có thay đổi trước khi gói cấu hình được đưa tới môi trường triển khai. Pipeline có thể kiểm tra cú pháp, khả năng nạp file phụ thuộc, chứng thư TLS, module cần thiết và hành vi của các route trong môi trường thử nghiệm.

Bài thuộc chương **Triển khai** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế bước CI để kiểm tra cấu hình Nginx trước khi deploy.
2. Chạy `nginx -t`, `nginx -T` và `nginx -V` đúng mục đích.
3. Kiểm tra cấu hình đã render cùng các file `include`, certificate và module.
4. Dùng container có phiên bản Nginx tương ứng production để xác thực.
5. Bổ sung smoke test cho virtual host, static content và reverse proxy.
6. Phân biệt kiểm tra cú pháp với kiểm thử hành vi và kiểm tra môi trường runtime.
7. Bảo vệ private key, secret và nội dung cấu hình mở rộng trong CI log.
8. Triển khai có kiểm soát, xác minh sau reload và rollback khi cần.

## 2. Pipeline nên kiểm tra những gì?

Một pipeline phù hợp thường chia kiểm tra thành các lớp. Mỗi lớp tìm một nhóm lỗi khác nhau.

| Lớp kiểm tra | Mục tiêu | Ví dụ |
|---|---|---|
| Kiểm tra thay đổi | Phát hiện lỗi dễ nhận biết trước khi chạy Nginx | YAML/JSON template hợp lệ, secret scan, review diff |
| Kiểm tra cấu hình | Đảm bảo Nginx đọc được cấu hình và file phụ thuộc | `nginx -t` |
| Kiểm tra cấu hình mở rộng | Xem nội dung sau khi xử lý `include` và directive | `nginx -T` trong môi trường được bảo vệ |
| Kiểm tra tương thích | Đảm bảo binary có đúng module và phiên bản | `nginx -V`, image/version pin |
| Kiểm tra TLS | Đảm bảo certificate và private key có thể nạp | Mount certificate fixture hoặc secret file |
| Kiểm tra hành vi | Gửi request tới route thực trong môi trường thử | `curl`, kiểm tra status/header/body |
| Kiểm tra tích hợp | Kiểm tra Nginx kết nối được backend trong test network | Backend service, DNS, port, TLS/SNI |
| Kiểm tra triển khai | Xác nhận reload và endpoint hoạt động sau khi phát hành | `nginx -t`, reload, health check |

Không phải mọi thay đổi đều cần toàn bộ bộ kiểm thử nặng. Một thay đổi chỉ sửa header có thể chạy config test và smoke test liên quan. Thay đổi upstream, TLS, rewrite hoặc access policy cần thêm kiểm thử tích hợp tương ứng.

### 2.1. Kiểm tra đúng cấu hình cuối cùng

Nhiều hệ thống sinh cấu hình từ template hoặc biến môi trường. CI phải kiểm tra **file đã render** mà Nginx sẽ đọc, không chỉ kiểm tra template nguồn.

Ví dụ template có thể chứa:

```nginx
upstream app_backend {
    server $BACKEND_HOST:$BACKEND_PORT;
}
```

Sau khi render, Nginx cần nhận được cấu hình thực:

```nginx
upstream app_backend {
    server app.internal:8080;
}
```

Nếu template có lỗi cú pháp hoặc biến chưa được thay thế, `nginx -t` trên file đã render mới phát hiện được vấn đề trước deploy.

Khi dùng `envsubst`, giới hạn danh sách biến được thay thế. Nginx cũng dùng biến như `$host`, `$remote_addr`, `$scheme`, `$request_uri` và `$proxy_add_x_forwarded_for`. Nếu thay thế mọi biến môi trường một cách rộng rãi, công cụ template có thể xóa hoặc làm rỗng biến Nginx ngoài ý muốn.

Đảm bảo job cài công cụ `envsubst` (thường nằm trong package gettext/gettext-base tùy image). Ví dụ chỉ render hai biến do ứng dụng quản lý:

```bash
envsubst '$BACKEND_HOST $BACKEND_PORT' \
  < templates/upstream.conf.template \
  > build/nginx/conf.d/upstream.conf
```

Sau bước render, kiểm tra file đầu ra, kiểm tra biến còn sót theo quy ước của dự án và chạy `nginx -t` trên chính thư mục build.

### 2.2. Kiểm tra toàn bộ file phụ thuộc

Một cấu hình có thể hợp lệ về cú pháp nhưng thiếu file được include hoặc thiếu certificate. Pipeline cần cung cấp đúng cấu trúc thư mục mà production sử dụng:

- `nginx.conf` chính.
- Các file trong `conf.d/`, `sites-enabled/` hoặc thư mục include của dự án.
- Snippet proxy, TLS, security headers và logging.
- MIME types hoặc file cấu hình được tham chiếu.
- Certificate, private key hoặc file mật khẩu TLS nếu cấu hình cần đọc.
- File `map`, `geo`, `upstream` hoặc resolver liên quan.

Nên đóng gói cấu hình theo cùng cấu trúc đường dẫn với môi trường chạy. Nếu production dùng `/etc/nginx/snippets/headers.conf`, test container cũng phải có file ở đúng đường dẫn hoặc cấu hình phải dùng một prefix tương ứng.

## 3. Dùng nginx -t, nginx -T và nginx -V

Ba lệnh này phục vụ các mục đích khác nhau.

### 3.1. nginx -t: kiểm tra cấu hình

```bash
nginx -t
```

Nginx kiểm tra cú pháp cấu hình và thử mở các file được cấu hình tham chiếu, ví dụ file include, certificate, private key, log path hoặc file xác thực. Nếu cấu hình hợp lệ, lệnh trả exit code thành công và thông báo test successful.

Có thể chỉ định file cấu hình cụ thể:

```bash
nginx -t -c /etc/nginx/nginx.conf
```

Nếu dùng prefix riêng cho bộ cấu hình thử nghiệm:

```bash
nginx -t \
  -p /workspace/nginx-test/ \
  -c /workspace/nginx-test/nginx.conf
```

Các đường dẫn tương đối trong cấu hình cần được giải quyết đúng theo prefix và cách cấu hình include. Đừng chạy `nginx -t` với một file khác file sẽ được deploy rồi coi đó là kết quả kiểm tra release.

`nginx -t` là bước gate cơ bản cho mọi thay đổi cấu hình. Tuy nhiên, nó không chứng minh request sẽ được route đúng, backend có sẵn, firewall mở, DNS runtime hoạt động hay ứng dụng trả response đúng.

### 3.2. nginx -T: xem cấu hình sau khi mở rộng include

```bash
nginx -T
```

`nginx -T` thực hiện kiểm tra cấu hình tương tự `-t`, đồng thời in cấu hình đầy đủ đã được Nginx nạp, bao gồm các file `include`. Lệnh này hữu ích khi cần kiểm tra file nào thực sự được nạp, directive nào bị override hoặc một server/location có xuất hiện trong cấu hình cuối hay không.

Đầu ra có thể chứa đường dẫn nội bộ, thông tin xác thực, header nhạy cảm hoặc giá trị được render từ CI secret. Không đưa nguyên đầu ra `nginx -T` vào log job công khai hoặc artifact có quyền truy cập rộng. Nếu cần lưu để debug, hãy ghi vào file tạm có quyền hạn chế, lọc dữ liệu nhạy cảm theo policy và xóa sau khi dùng.

### 3.3. nginx -V: xác nhận phiên bản và module

```bash
nginx -V
```

Lệnh này in phiên bản Nginx và các tham số build. Dùng nó để kiểm tra binary có module mà cấu hình yêu cầu hay không, chẳng hạn `http_ssl`, `http_v2`, `http_realip`, `http_stub_status` hoặc module bổ sung của tổ chức.

Một cấu hình có thể hợp lệ trên máy developer nhưng thất bại trên production nếu binary khác phiên bản hoặc thiếu module. CI nên dùng image/package khớp với production, bao gồm cả edition và module tùy chỉnh nếu có.

### 3.4. Đọc exit code và warning

Pipeline phải dừng nếu `nginx -t` trả exit code khác 0. Ngoài lỗi fatal, hãy xem warning như duplicate server name, directive deprecated hoặc cấu hình không còn hiệu lực. Một số warning không làm `nginx -t` thất bại nhưng có thể khiến request đi vào virtual host khác dự kiến.

Không chỉ tìm chuỗi `successful` trong stdout; hãy dựa vào exit code của tiến trình và xem stderr. Nếu CI dùng shell script, bật chế độ dừng khi lệnh lỗi hoặc kiểm tra exit code rõ ràng để tránh pipeline tiếp tục deploy sau một bước test thất bại.

## 4. Kiểm tra bằng container cùng phiên bản production

Container giúp chạy đúng binary Nginx và module mà không cần cài Nginx vào runner. Chọn image có phiên bản, edition và module tương ứng production. Nên pin tag cụ thể; môi trường yêu cầu khả năng tái lập cao có thể pin image digest.

Ví dụ repository có cấu trúc:

```text
deploy/
  nginx/
    nginx.conf
    conf.d/
    snippets/
ci/
  nginx-certs/
    test.crt
    test.key
```

`test.crt` và `test.key` là chứng thư thử nghiệm dành riêng cho CI, không phải private key production.

### 4.1. Chạy nginx -t trong image

Ví dụ trên Linux runner có Docker:

```bash
docker run --rm \
  -v "$PWD/deploy/nginx/nginx.conf:/etc/nginx/nginx.conf:ro" \
  -v "$PWD/deploy/nginx/conf.d:/etc/nginx/conf.d:ro" \
  -v "$PWD/deploy/nginx/snippets:/etc/nginx/snippets:ro" \
  -v "$PWD/ci/nginx-certs:/etc/nginx/certs:ro" \
  nginx:1.28.0-alpine nginx -t
```

Thay `nginx:1.28.0-alpine` bằng image production đang sử dụng. Nếu cấu hình dùng module động hoặc module tự biên dịch, image test cũng phải cài và load đúng module đó.

Các volume được mount read-only để Nginx không thể sửa cấu hình trong job. Nếu cấu hình có thêm đường dẫn include, file log, `mime.types`, DH parameters hoặc secret file khác, mount đúng các file đó theo cấu trúc thực tế.

Nếu cấu hình dùng upstream hostname tĩnh, job phải phân giải được các tên đó. Có thể chạy container trong test network có service alias tương ứng hoặc cung cấp DNS/hosts fixture. `nginx -t` có thể cần phân giải hostname khi nạp cấu hình, nhưng không mở kết nối tới cổng backend; bước integration test mới xác minh kết nối thực.

### 4.2. Certificate và private key trong CI

Nếu cấu hình TLS tham chiếu certificate/key, file phải tồn tại và có thể đọc trong môi trường test. Có hai cách thường dùng:

- Dùng certificate test tự tạo, không có giá trị production, để kiểm tra cú pháp, đường dẫn và cặp key/certificate.
- Dùng CI secret/file variable để đưa certificate thật vào job khi cần kiểm tra chứng thư triển khai; giới hạn quyền job, không in nội dung, không lưu artifact và xóa file sau khi test.

Không commit private key production vào repository. Không dùng certificate test để kết luận chứng thư production còn hạn, đúng hostname, đúng chain hoặc đã được cấp mới. Các thuộc tính đó cần bước kiểm tra chứng thư riêng trên đúng file sẽ deploy.

### 4.3. Upstream hostname trong test container

Nếu upstream khai báo hostname tĩnh như `server backend:8080;`, Nginx có thể cần phân giải tên khi nạp cấu hình. Một lệnh `nginx -t` trong container không tham gia test network có thể thất bại vì không biết tên `backend`, dù cấu hình production có DNS tương ứng.

Để kiểm tra đúng, chạy container test trong cùng Docker network với backend giả lập hoặc cung cấp DNS/hosts test phù hợp. Không thay hostname production bằng một địa chỉ giả trong bản release chỉ để làm CI xanh; hãy tạo cấu hình test riêng hoặc dựng đúng tên service trong mạng kiểm thử.

## 5. Tổ chức các bước CI

Một pipeline đơn giản có thể có các job sau:

1. **Render:** sinh cấu hình cuối từ template và biến môi trường không nhạy cảm.
2. **Config test:** chạy `nginx -t` bằng đúng phiên bản/binary và các file phụ thuộc.
3. **Static review:** kiểm tra warning, secret, include và thay đổi route.
4. **Integration test:** khởi động Nginx cùng backend giả lập trong test network.
5. **Smoke test:** gửi request với Host header phù hợp, kiểm tra status, header, redirect và nội dung.
6. **Package:** đóng gói đúng cấu hình đã qua test thành artifact có version/checksum.
7. **Deploy gate:** yêu cầu điều kiện phê duyệt theo quy trình phát hành của tổ chức.
8. **Post-deploy check:** test cấu hình trên máy đích, reload và xác minh endpoint sau phát hành.

Các job có thể chạy song song khi độc lập, nhưng không được deploy nếu config test hoặc integration test thất bại. Artifact deploy phải là cùng một nội dung đã được kiểm thử; không render lại từ một bộ biến khác sau khi CI đã xanh mà không chạy test lần nữa.
## 6. Ví dụ job GitLab CI kiểm tra cấu hình

Ví dụ sau dùng image Nginx cùng phiên bản với môi trường production. Thư mục cấu hình được copy vào đúng vị trí mặc định trong container để các đường dẫn tuyệt đối và file include hoạt động như lúc chạy thật.

```yaml
stages:
  - validate

nginx-config-test:
  stage: validate
  image:
    name: nginx:1.28.0-alpine
    entrypoint: [""]
  services:
    - name: nginx:1.28.0-alpine
      alias: backend
  script:
    - mkdir -p /etc/nginx/conf.d /etc/nginx/snippets /etc/nginx/certs
    - cp deploy/nginx/nginx.conf /etc/nginx/nginx.conf
    - cp -R deploy/nginx/conf.d/. /etc/nginx/conf.d/
    - cp -R deploy/nginx/snippets/. /etc/nginx/snippets/
    - cp -R ci/nginx-certs/. /etc/nginx/certs/
    - nginx -v
    - nginx -V
    - nginx -t
```

Điều chỉnh các đường dẫn theo repository. Service backend ở trên cung cấp hostname backend trong mạng CI để các upstream tĩnh có thể phân giải; thay bằng image/service fixture phù hợp với ứng dụng nếu cần. Nếu dự án không có snippets hoặc không dùng TLS, bỏ copy tương ứng. Nếu production dùng image tùy chỉnh, hãy dùng đúng image đó trong job thay vì thay bằng image Nginx mặc định.

Job này là một gate: chỉ khi nginx -t thành công, pipeline mới được chuyển sang job tiếp theo. Có thể bổ sung rule để chỉ chạy khi thư mục Nginx hoặc template liên quan thay đổi; nhưng thay đổi shared snippet phải kích hoạt kiểm tra tất cả virtual host đang include snippet đó.

### 6.1. Kiểm tra cấu hình mở rộng một cách an toàn

Khi cần xem toàn bộ cấu hình đã nạp:

```bash
nginx -T > /tmp/nginx-expanded.conf 2>&1
```

Không in file này vào console hoặc upload thành artifact mặc định. Nếu cần debug, giới hạn quyền đọc, giữ thời gian ngắn và xóa sau khi phân tích. Có thể dùng nginx -T trong job thủ công hoặc job bảo vệ dành cho maintainer.

### 6.2. Đưa certificate test vào job

Nếu nginx.conf tham chiếu /etc/nginx/certs/site.crt và /etc/nginx/certs/site.key, hãy đặt certificate test vào ci/nginx-certs/ với đúng tên file. Chứng thư thử nghiệm nên có SAN khớp hostname test nếu integration test xác minh TLS.

Nếu dùng CI file variable, copy file vào thư mục tạm với quyền đọc hạn chế trước khi chạy Nginx. Không echo biến chứa private key, không bật shell trace cho bước xử lý secret và xóa file sau khi job kết thúc.

`nginx -t` kiểm tra Nginx có thể nạp certificate và private key, nhưng không thay thế việc kiểm tra hạn sử dụng, SAN/hostname và chain trust. Có thể kiểm tra thời hạn bằng:

```bash
openssl x509 -in ci/nginx-certs/test.crt -noout -dates -subject -ext subjectAltName
openssl x509 -in ci/nginx-certs/test.crt -checkend 0 -noout
```

Khi deploy, chạy các kiểm tra tương ứng trên đúng certificate sẽ dùng. Không lưu private key production trong repository, log hoặc artifact; chỉ cấp nó qua secret store/file variable có quyền hạn chế.

## 7. Kiểm thử tích hợp và smoke test

nginx -t xác nhận Nginx có thể nạp cấu hình. Nó không xác nhận backend đang nghe cổng, route trả đúng nội dung, Host header chọn đúng virtual host hoặc header proxy được truyền đúng. Những hành vi này cần test khi Nginx đang chạy.

### 7.1. Chạy Nginx cùng backend thử

Có thể dùng Docker Compose để dựng mạng kiểm thử riêng. Ví dụ cấu trúc:

```text
ci/
  compose.nginx.yml
  backend/
    index.html
    api/
      health
```

Backend giả lập phục vụ các file tĩnh trong ci/backend/. Cấu hình Nginx test cần có upstream trỏ tới hostname service backend trên network Compose.

Ví dụ cấu hình route tối thiểu tương thích với backend fixture:

```nginx
upstream app_backend {
    server backend:80;
}

server {
    listen 80;
    server_name app.example.test;

    location = /healthz {
        default_type text/plain;
        return 200 "edge ok\n";
    }

    location /api/ {
        proxy_pass http://app_backend;
    }
}
```

Backend fixture cần có file ci/backend/api/health. Khi Nginx nhận request /api/health, request được chuyển tới service backend trong cùng network Compose.

Ví dụ rút gọn cho file Compose:

```yaml
services:
  backend:
    image: nginx:1.28.0-alpine
    volumes:
      - ./backend:/usr/share/nginx/html:ro
    networks:
      - nginx-test

  edge:
    image: nginx:1.28.0-alpine
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - ../deploy/nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ../deploy/nginx/conf.d:/etc/nginx/conf.d:ro
      - ../deploy/nginx/snippets:/etc/nginx/snippets:ro
    depends_on:
      - backend
    networks:
      - nginx-test

networks:
  nginx-test:
```

Đường dẫn volume trong Compose được tính tương đối từ thư mục chứa file Compose. Điều chỉnh chúng theo vị trí thực tế. Nếu cấu hình Nginx tham chiếu certificate hoặc file phụ thuộc khác, mount thêm đúng thư mục đó. Backend Nginx trong ví dụ chỉ là fixture HTTP đơn giản, không đại diện đầy đủ cho ứng dụng production.

Nếu test HTTPS, thêm port mapping 443 và mount thư mục certificate test vào service edge. Không mở port test ra tất cả interface của runner; giữ binding loopback như port HTTP ở ví dụ.

### 7.2. Gửi request với đúng virtual host

Khởi động stack:

```bash
docker compose -f ci/compose.nginx.yml up -d --wait
```

Kiểm tra endpoint do Nginx phục vụ và route được proxy:

```bash
curl --fail --silent --show-error \
  -H 'Host: app.example.test' \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  -H 'Host: app.example.test' \
  http://127.0.0.1:18080/api/health
```

Kiểm tra thêm các hành vi phù hợp với thay đổi:

- HTTP chuyển hướng sang HTTPS và status/Location đúng.
- Virtual host được chọn theo Host header.
- Static content trả đúng MIME type và cache header.
- Reverse proxy gửi đúng Host, X-Real-IP, X-Forwarded-For và X-Forwarded-Proto.
- Route không được phép trả 403/404 theo policy.
- WebSocket upgrade hoặc gRPC chỉ khi module và backend test hỗ trợ.
- TLS certificate khớp hostname, chain được tin cậy và handshake thành công.

Kết thúc test và dọn container/network:

```bash
docker compose -f ci/compose.nginx.yml down --remove-orphans
```

Dùng fixture và network riêng cho CI. Không kết nối smoke test tới production backend thật nếu không có quy trình kiểm thử được kiểm soát.

### 7.3. Kiểm tra TLS với SNI

Nếu test HTTPS trên loopback, có thể dùng curl --resolve để gửi đúng hostname/SNI tới địa chỉ test:

```bash
curl --fail --silent --show-error \
  --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/nginx-certs/test-ca.crt \
  https://app.example.test/healthz
```

Lệnh này kiểm tra kết nối TLS và xác minh chứng thư theo CA test. Không dùng -k trong bài test chứng thư vì tùy chọn đó bỏ qua kiểm tra xác thực certificate. Nếu chỉ muốn kiểm tra route HTTPS và cố ý không kiểm tra trust chain, hãy ghi rõ giới hạn đó trong kết quả test.
## 8. Kiểm tra trước khi deploy lên máy đích

CI chạy trong container không có toàn bộ ngữ cảnh production. Trước khi reload trên máy đích, cần xác nhận đúng artifact và file phụ thuộc của môi trường thật.

Quy trình gợi ý:

1. Tải đúng artifact đã qua CI và kiểm tra checksum/version.
2. Đưa cấu hình vào thư mục release mới, không ghi đè ngay cấu hình đang hoạt động.
3. Cung cấp certificate, private key, file include và secret theo cơ chế quản lý của máy đích.
4. Chạy `nginx -t -c` với file cấu hình của release mới và đúng prefix.
5. Kiểm tra diff cấu hình và quyền file.
6. Chuyển đường dẫn cấu hình hiện hành sang release mới theo cơ chế atomic/đã được tổ chức chuẩn hóa.
7. Chạy reload qua service manager hoặc master process.
8. Gọi health endpoint và smoke test sau phát hành.
9. Theo dõi error log, access log, upstream status và metrics sau reload.

Ví dụ kiểm tra và reload trên máy đích:

```bash
sudo nginx -t -c /etc/nginx/nginx.conf
sudo systemctl reload nginx
sudo systemctl is-active nginx
```

Nếu hệ thống không dùng systemd, dùng cơ chế reload tương ứng của nền tảng. Chỉ chạy reload sau khi config test thành công. Reload Nginx thường khởi tạo worker mới với cấu hình mới và cho worker cũ hoàn tất request đang xử lý; theo dõi service và log để xác nhận reload thành công.

### 8.1. Artifact bất biến

Một rủi ro phổ biến là CI test một cấu hình nhưng bước deploy render lại từ template bằng biến khác. Khi đó, nội dung thực tế được deploy chưa từng được kiểm thử.

Để tránh tình trạng này:

- Đóng gói file cấu hình đã render thành artifact có version/checksum.
- Dùng cùng artifact qua staging và production.
- Chỉ inject secret/certificate tại bước triển khai nếu policy không cho phép lưu trong artifact; khi đó vẫn phải test cấu trúc với fixture và test file thật trên máy đích trước reload.
- Ghi nhận phiên bản Nginx, image digest và commit cấu hình cùng release.
- Không chỉnh sửa thủ công file trong artifact sau khi đã qua CI.

## 9. Rollback khi cấu hình mới gây lỗi

Một cấu hình có thể vượt qua `nginx -t` nhưng gây lỗi hành vi sau khi reload, ví dụ chọn nhầm virtual host, proxy sai URI, thêm header không tương thích hoặc timeout quá ngắn.

Chuẩn bị rollback trước khi deploy:

- Giữ lại bản cấu hình/release trước đó.
- Ghi lại checksum và phiên bản artifact hiện hành.
- Biết cách khôi phục symlink hoặc cấu hình active về release cũ.
- Có health check và ngưỡng xác định rollback.
- Đảm bảo certificate và secret của release cũ vẫn còn hiệu lực.
- Ghi log thay đổi để điều tra sau khi phục hồi.

Nếu release mới gây lỗi, chuyển lại cấu hình cũ, chạy `nginx -t` trên cấu hình cũ rồi reload. Xác minh lại endpoint và upstream sau rollback. Không xóa release cũ ngay sau deploy; giữ theo retention phù hợp để có thể phục hồi nhanh.

Nếu `nginx -t` trên máy đích thất bại trước reload, dừng triển khai và giữ cấu hình active hiện tại. Nếu reload đã thành công nhưng smoke test thất bại, rollback theo quy trình đã chuẩn bị và xác nhận lại trạng thái dịch vụ.

### 9.1. Ví dụ release bằng thư mục version

Một cách tổ chức là giữ mỗi bản cấu hình trong thư mục riêng và dùng symlink trỏ tới release đang hoạt động:

```text
/etc/nginx/releases/
  2026-12-06T120000/
  2026-12-06T140000/
/etc/nginx/current -> /etc/nginx/releases/2026-12-06T120000/
```

Trình tự triển khai cần được thiết kế theo đường dẫn thực tế của Nginx:

1. Tạo thư mục release mới và copy artifact.
2. Đặt certificate/secret và quyền file cần thiết.
3. Chạy test trên cấu hình release mới bằng đúng prefix.
4. Chuyển symlink current sang release mới bằng thao tác atomic trên cùng filesystem.
5. Reload Nginx và chạy health check.
6. Nếu smoke test thất bại, chuyển symlink về release cũ, chạy test rồi reload lại.

Không thay symlink khi chưa kiểm tra đường dẫn, quyền truy cập và file phụ thuộc. Nếu Nginx dùng đường dẫn tuyệt đối ngoài release directory, bảo đảm các file đó cũng được quản lý version hoặc có cơ chế tương thích giữa các release.
## 10. Lỗi CI thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `nginx: [emerg] unknown directive` | Image test thiếu module hoặc khác binary production | So sánh `nginx -V` và image digest |
| `could not open ... include file` | Thiếu file hoặc mount sai đường dẫn | Kiểm tra cấu trúc thư mục và đường dẫn include |
| `cannot load certificate` | Certificate không tồn tại, sai quyền hoặc sai định dạng | Mount đúng file; kiểm tra PEM và quyền đọc |
| `private key does not match public key` | Certificate và private key không cùng cặp | Tạo lại fixture hoặc nạp đúng secret pair |
| `host not found in upstream` | DNS/service name không tồn tại trong test network | Dựng backend service hoặc DNS fixture |
| Test xanh nhưng route trả 404 | Config test chỉ xác minh cú pháp | Thêm integration/smoke test cho URI và Host |
| Test xanh nhưng production không reload | Máy đích thiếu secret, module hoặc file phụ thuộc | Chạy test trên máy đích trước reload |
| Pipeline lộ cấu hình nhạy cảm | In đầu ra `nginx -T` hoặc bật shell trace | Tắt trace, giới hạn log/artifact, xóa file tạm |
| CI chạy image mới hơn production | Tag trôi hoặc version không được pin | Pin phiên bản hoặc digest tương ứng |
| Smoke test không phân giải backend | Container không cùng network hoặc DNS sai | Dùng Compose network và service alias đúng |
| Request chậm sau reload | Timeout, upstream hoặc buffering thay đổi | Đối chiếu access log, upstream timing và error log |

### 10.1. Phân biệt lỗi config và lỗi runtime

- Lỗi cú pháp, context, file include, certificate/key không đọc được thường xuất hiện trong `nginx -t`.
- Lỗi DNS, route mạng, firewall, backend không listen hoặc ứng dụng trả sai thường cần test runtime.
- Lỗi hostname/SNI, chain hoặc client trust cần kiểm tra TLS bằng đúng hostname và CA.
- Lỗi hiệu năng chỉ xuất hiện dưới tải cần load test và theo dõi latency/CPU/connection, không thể kết luận từ `nginx -t`.

Khi pipeline thất bại, lưu exit code và log cần thiết nhưng không lưu nội dung secret. Báo rõ bước nào thất bại để người sửa biết cần xem config, image, test network hay môi trường triển khai.

## 11. Bài tập tự kiểm tra

1. **Cấu hình cuối:** Vì sao CI phải chạy kiểm tra trên file đã render thay vì chỉ kiểm tra template?  
   **Đáp án:** Nginx nạp file đầu ra; template có thể còn biến chưa thay thế hoặc bị render sai, và các biến Nginx như `$host` không được envsubst xóa.

2. **nginx -t:** Lệnh này xác nhận được những gì?  
   **Đáp án:** Cú pháp, context và khả năng mở các file phụ thuộc mà cấu hình tham chiếu; nó không chứng minh backend hoạt động hay route trả đúng nội dung.

3. **nginx -T:** Vì sao cần bảo vệ đầu ra?  
   **Đáp án:** Cấu hình mở rộng có thể chứa thông tin nội bộ, giá trị secret hoặc đường dẫn nhạy cảm.

4. **nginx -V:** Khi nào cần kiểm tra?  
   **Đáp án:** Khi cấu hình dùng module hoặc cần xác nhận phiên bản/build giống môi trường production.

5. **Container:** Vì sao nên dùng image khớp production?  
   **Đáp án:** Binary, module, phiên bản và hành vi parser phải tương ứng với hệ thống sẽ chạy cấu hình.

6. **Certificate:** Vì sao CI có thể dùng test certificate?  
   **Đáp án:** Để kiểm tra đường dẫn, quyền đọc và cặp certificate/key mà không đưa private key production vào repository; certificate thật vẫn cần được kiểm tra tại bước deploy.

7. **Upstream DNS:** Vì sao test container có thể báo host not found?  
   **Đáp án:** Container không tham gia DNS/network nơi hostname upstream được định nghĩa; cần dựng service hoặc DNS fixture tương ứng.

8. **Smoke test:** Vì sao config test chưa đủ?  
   **Đáp án:** Chỉ khi gửi request mới xác nhận được virtual host, route, header, backend và response thực tế.

9. **Artifact:** Vì sao không nên render lại cấu hình bằng biến khác sau CI?  
   **Đáp án:** Bản deploy sẽ khác nội dung đã test và không còn được kiểm chứng.

10. **Rollback:** Nếu nginx -t thành công nhưng health check sau reload thất bại, xử lý thế nào?  
    **Đáp án:** Khôi phục release trước, test cấu hình cũ, reload và xác minh endpoint/backend.

## 12. Checklist và tài liệu tham khảo

Trước khi cho phép deploy Nginx, hãy kiểm tra:

- [ ] CI kiểm tra file cấu hình sau khi render.
- [ ] envsubst chỉ thay thế biến ứng dụng được chỉ định; biến Nginx được giữ nguyên.
- [ ] Tất cả file include và đường dẫn phụ thuộc có mặt.
- [ ] Job dùng đúng phiên bản, edition và module Nginx tương ứng production.
- [ ] `nginx -t` thành công và pipeline kiểm tra exit code.
- [ ] Warning về duplicate server name hoặc directive deprecated đã được xem xét.
- [ ] `nginx -T` chỉ chạy trong job được bảo vệ; đầu ra không bị công khai.
- [ ] Certificate/key test có thể đọc; private key production không nằm trong repository hoặc artifact.
- [ ] Upstream hostname có thể phân giải trong test network.
- [ ] Smoke test kiểm tra Host header, route, status, redirect và response cần thiết.
- [ ] TLS test dùng đúng hostname/SNI và CA khi cần xác minh trust.
- [ ] Artifact đã qua test được giữ nguyên qua staging và production.
- [ ] Máy đích chạy config test với đúng file và secret trước reload.
- [ ] Có health check sau deploy và tiêu chí rollback rõ ràng.
- [ ] Release cũ còn sẵn để khôi phục.
- [ ] Log CI không chứa token, private key hoặc nội dung cấu hình nhạy cảm.

Tài liệu tham khảo chính thức:

- [Nginx — Command-line parameters](https://nginx.org/en/docs/switches.html): tùy chọn `-t`, `-T`, `-c`, `-p` và `-V`.
- [Nginx — Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html): cấu trúc cấu hình, kiểm tra và reload.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): các directive core và context.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): certificate, private key và cấu hình TLS.
- [Docker — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service name và DNS trong mạng Compose.
- [GitLab CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/): cấu hình job, image, stage và script.

**Ghi nhớ:** CI phải kiểm tra đúng cấu hình cuối cùng bằng binary và module tương ứng production. `nginx -t` là gate cú pháp và file phụ thuộc; smoke test mới xác nhận route và backend. Giữ artifact bất biến, bảo vệ secret, test lại trên máy đích trước reload và chuẩn bị rollback trước khi phát hành.
