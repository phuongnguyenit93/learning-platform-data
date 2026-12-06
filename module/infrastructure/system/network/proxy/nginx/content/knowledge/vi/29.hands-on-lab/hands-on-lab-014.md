# Triển khai cấu hình qua CI, reload an toàn và quay lui

Một thay đổi Nginx có thể vượt qua kiểm tra cú pháp nhưng vẫn làm hỏng route, trả sai header, mất kết nối upstream hoặc tạo redirect loop. Vì vậy, triển khai cấu hình cần một chuỗi kiểm tra từ CI tới môi trường thật: xác nhận đúng phiên bản Nginx và module, kiểm tra cấu hình trong môi trường tương đương, thử request đại diện, phát hành artifact có phiên bản, kiểm tra lại trên máy đích, reload graceful, chạy smoke test và quay lui khi kết quả không đạt.

Bài thực hành này xây dựng quy trình từ commit cấu hình tới triển khai. Người học chạy một Nginx proxy trong Docker Compose, thay đổi cấu hình theo từng phiên bản, kiểm tra bằng **nginx -t**, gửi tín hiệu **HUP** để reload, xác minh response và mô phỏng một bản cấu hình hợp lệ về cú pháp nhưng lỗi ở runtime để thực hành rollback.

Mục tiêu là tạo một thay đổi có thể review, tái lập và khôi phục. Bài không yêu cầu triển khai lên production; các bước production được mô tả để người học hiểu cách chuyển quy trình lab thành pipeline có kiểm soát.

## 1. Mục tiêu và điều kiện thực hành

Sau bài này, người học có thể:

- Xây dựng pipeline CI để kiểm tra cấu hình Nginx.
- Dùng đúng phiên bản binary, build options và module như môi trường triển khai.
- Phân biệt kiểm tra cú pháp với kiểm thử chức năng.
- Đóng gói cấu hình thành artifact có phiên bản.
- Triển khai cấu hình theo cách có thể quay lui.
- Hiểu cách Nginx reload bằng tín hiệu HUP và graceful shutdown của worker cũ.
- Xác minh cấu hình mới bằng health check, smoke test, log và metric.
- Phân biệt lỗi trước reload, lỗi khi reload và lỗi sau reload.
- Thực hiện rollback khi cấu hình mới không đạt tiêu chí.
- Lập checklist và báo cáo release có thể tái lập.

Cần có Docker Engine hoặc Docker Desktop với Docker Compose plugin, terminal, curl và kiến thức cơ bản về server block, location, upstream và reverse proxy. Nên thực hiện trên máy local hoặc môi trường staging riêng.

## 2. Vòng đời triển khai cấu hình

Một quy trình tiêu chuẩn có thể chia thành các bước:

~~~mermaid
flowchart TD
    A[Commit cấu hình] --> B[Review và kiểm tra diff]
    B --> C[CI: nginx -t trong image tương ứng]
    C --> D[Integration test và smoke test]
    D --> E[Đóng gói artifact có version]
    E --> F[Stage artifact lên máy đích]
    F --> G[nginx -t trên máy đích]
    G --> H[Activate cấu hình]
    H --> I[Graceful reload]
    I --> J[Smoke test và quan sát]
    J -->|Đạt| K[Giữ release mới]
    J -->|Không đạt| L[Rollback release trước]
    L --> M[Reload và xác minh lại]
~~~

Mỗi bước trả lời một câu hỏi:

| Bước | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Review | Thay đổi có đúng phạm vi và được xem xét chưa? | Pull request, diff, reviewer |
| CI syntax | Nginx có parse được cấu hình trong môi trường dự kiến không? | Kết quả nginx -t |
| Integration | Route, header, TLS và upstream có hoạt động không? | Request test, response assertion |
| Artifact | Cấu hình được triển khai có đúng bản đã kiểm tra không? | Release ID, checksum, image digest |
| Target validation | Máy đích có đủ file, module, certificate và quyền không? | nginx -t trên máy đích |
| Reload | Master đã nhận yêu cầu nạp cấu hình chưa? | Reload command, error log |
| Smoke test | Request thực tế có hành vi đúng không? | Status, body/header, latency |
| Rollback | Có thể trở lại cấu hình tốt trước đó không? | Artifact cũ, symlink/file pointer, test sau rollback |

Không nên xem **nginx -t** là bằng chứng duy nhất để triển khai. Lệnh này kiểm tra cú pháp và khả năng mở các file được tham chiếu trong quá trình test, nhưng không chứng minh backend đang reachable, DNS sẽ luôn hoạt động, ứng dụng trả đúng nội dung hoặc chính sách bảo mật có đúng hay không.

## 3. Quản lý cấu hình trong Git

### 3.1. Mỗi thay đổi phải review được

Lưu cấu hình Nginx trong repository có lịch sử version. Một cấu trúc đơn giản:

~~~text
nginx/
  nginx.conf
  conf.d/
    app.conf
  snippets/
    proxy-headers.conf
    tls.conf
  tests/
    smoke-test.sh
  releases/
    README.md
~~~

Không lưu private key, password, API token hoặc credential thật trong Git. Dùng secret manager, file mount hoặc cơ chế secret của nền tảng triển khai. Repository chỉ giữ đường dẫn tham chiếu và cấu trúc cấu hình.

Một pull request nên nêu rõ:

- Virtual host, route hoặc upstream nào thay đổi.
- Request nào sẽ có hành vi khác trước.
- Có thay đổi TLS, redirect, cache, rate limit hoặc access control không.
- Có cần thay đổi backend hoặc DNS đồng thời không.
- Cách kiểm thử và tiêu chí rollback.
- Ảnh hưởng tới kết nối dài như WebSocket hoặc streaming.

### 3.2. Gắn version cho release

Có thể dùng commit SHA hoặc release ID làm định danh:

~~~text
nginx-config-20261206-a1b2c3d
~~~

Một release nên bất biến sau khi đã kiểm thử. Nếu cần sửa, tạo release mới. Không chỉnh sửa file cấu hình nằm trong artifact đã được phê duyệt vì khi đó checksum và bằng chứng CI không còn đại diện cho nội dung triển khai.

Lưu lại:

- Git commit SHA.
- Nginx image digest hoặc package version.
- Danh sách module cần thiết.
- Checksum của artifact.
- Kết quả CI và smoke test.
- Thời điểm triển khai, máy/replica nhận release.
- Release trước đó để rollback.

### 3.3. Kiểm tra diff trước khi merge

Các thay đổi nhỏ vẫn có thể làm thay đổi cách Nginx chọn location hoặc kế thừa directive. Review các phần sau:

- listen, server_name và default server.
- location, rewrite và return.
- proxy_pass và URI được chuyển tới upstream.
- proxy_set_header và quy tắc kế thừa.
- upstream, resolver, timeout và retry.
- TLS certificate, protocol và redirect.
- Cache key, bypass và cache validity.
- limit_req, limit_conn, allow/deny.
- Access log, error log và dữ liệu nhạy cảm.

Nếu thay đổi một snippet dùng chung, tìm tất cả virtual host đang include snippet đó trong repository và chạy test cho các route bị ảnh hưởng.

## 4. Kiểm tra cấu hình trong CI

### 4.1. Dùng đúng Nginx image hoặc binary

Cấu hình có thể hợp lệ trên máy phát triển nhưng không hợp lệ trong production nếu khác phiên bản Nginx hoặc module. Ví dụ, directive của NGINX Plus hoặc module bổ sung có thể không tồn tại trong image Open Source tiêu chuẩn.

Trong CI, dùng image tương ứng với môi trường đích. Với môi trường cần tái lập, pin image bằng digest thay vì chỉ dùng tag có thể thay đổi:

~~~bash
NGINX_IMAGE="nginx:stable-alpine"
~~~

Giá trị trên chỉ là ví dụ cho lab. Trong pipeline thật, đặt biến này thành image đã được phê duyệt và pin digest/version chính xác. Nếu production dùng package hệ điều hành hoặc binary tự build, CI nên dùng cùng build profile và module.

### 4.2. Chạy nginx -t trong container

Giả sử repository có **conf.d/** và cấu hình cần được nạp tại **/etc/nginx/conf.d/**:

~~~bash
docker run --rm --entrypoint nginx -v "$PWD/conf.d:/etc/nginx/conf.d:ro" "$NGINX_IMAGE" -t
~~~

Lệnh chạy Nginx trong container tạm thời, mount cấu hình ở chế độ chỉ đọc và kiểm tra cú pháp. Container kết thúc sau khi kiểm tra.

Nếu cấu hình tham chiếu certificate, snippet hoặc file khác, mount các dependency kiểm thử vào đúng đường dẫn:

~~~bash
docker run --rm --entrypoint nginx -v "$PWD/conf.d:/etc/nginx/conf.d:ro" -v "$PWD/test-certs:/etc/nginx/tls:ro" "$NGINX_IMAGE" -t
~~~

Certificate kiểm thử chỉ phục vụ CI/staging. Máy đích vẫn phải chạy **nginx -t** với certificate và private key thật đã được mount tại đường dẫn production.

Nếu cấu hình dùng module dynamic, CI phải có đúng module và directive **load_module** phải trỏ tới file thực tế trong image. Nếu upstream hostname cần phân giải lúc nạp cấu hình, test phải chạy trong network có DNS/service tương ứng; một container cô lập không phân giải được tên backend có thể thất bại dù cấu hình đó hoạt động trong network production.

### 4.3. Kiểm tra cấu hình hợp nhất

**nginx -T** in nội dung cấu hình đã đọc, gồm các file include. Đây là công cụ review hữu ích để xác nhận file nào thực sự được nạp và directive nằm ở context nào.

Không đưa toàn bộ output nginx -T vào log CI công khai. Output có thể tiết lộ hostname nội bộ, đường dẫn, cấu trúc mạng hoặc thông tin nhạy cảm. Nếu cần lưu, giới hạn quyền truy cập và chỉ giữ trong thời gian cần thiết.

### 4.4. Tích hợp test chức năng

Sau kiểm tra cú pháp, khởi động Nginx và backend trong một môi trường thử nghiệm:

~~~bash
docker compose up -d
docker compose exec -T nginx nginx -t
curl --fail --silent --show-error http://127.0.0.1:8080/health
curl --fail --silent --show-error http://127.0.0.1:8080/api/version
docker compose down
~~~

Các URL chỉ là ví dụ. Smoke test nên kiểm tra ít nhất:

- Health endpoint của backend qua Nginx.
- Một route API đại diện.
- Host header và virtual host đúng.
- Response status và body/header mong đợi.
- Redirect HTTP/HTTPS nếu có.
- TLS certificate/SNI khi test HTTPS.
- Route WebSocket hoặc gRPC nếu release có thay đổi các tính năng đó.
- Cache hit/miss hoặc access control nếu release thay đổi chúng.

Một response 200 chưa chắc đúng. Có thể Nginx trả trang mặc định hoặc route nhầm backend nhưng vẫn có status thành công. Kiểm tra body, header định danh backend hoặc request ID phù hợp.

### 4.5. Ví dụ pipeline CI tổng quát

Đoạn dưới mô tả các job theo cú pháp gần với pipeline YAML; tên key cụ thể có thể cần điều chỉnh theo nhà cung cấp CI:

~~~yaml
stages:
  - validate
  - integration
  - package

validate_nginx:
  stage: validate
  script:
    - docker run --rm --entrypoint nginx -v "$PWD/conf.d:/etc/nginx/conf.d:ro" "$NGINX_IMAGE" -t

integration_test:
  stage: integration
  script:
    - docker compose up -d
    - docker compose exec -T nginx nginx -t
    - ./tests/smoke-test.sh
    - docker compose down

package_config:
  stage: package
  script:
    - tar -czf nginx-config.tar.gz nginx.conf conf.d snippets
    - sha256sum nginx-config.tar.gz
  artifacts:
    paths:
      - nginx-config.tar.gz
~~~

Đây là ví dụ minh họa. Cần bảo đảm job integration luôn dọn container kể cả khi test thất bại, ví dụ dùng cơ chế after_script hoặc trap của shell runner. Không cho job package chạy nếu validate hoặc integration test thất bại.

## 5. Đóng gói và chuyển artifact

Artifact phải đúng nội dung đã qua CI. Tránh copy thủ công từng file từ working tree sau khi test vì có thể vô tình triển khai một nội dung chưa được kiểm tra.

Một quy trình:

1. Tạo archive hoặc image chứa cấu hình.
2. Gắn commit SHA/release ID.
3. Tính checksum.
4. Lưu artifact vào registry hoặc artifact store có kiểm soát.
5. Máy đích tải đúng artifact theo release ID.
6. Kiểm tra checksum trước khi giải nén.
7. Giải nén vào thư mục release mới.
8. Thiết lập owner/group và quyền đọc cần thiết.
9. Giữ nguyên release đang hoạt động cho tới khi candidate qua kiểm tra.

Ví dụ kiểm tra checksum trên Linux:

~~~bash
sha256sum nginx-config.tar.gz > nginx-config.tar.gz.sha256
sha256sum --check nginx-config.tar.gz.sha256
~~~

Lệnh check cần file checksum được tạo và chuyển cùng artifact. Không lấy checksum từ cùng một nguồn không đáng tin với artifact nếu mục tiêu là xác minh tính toàn vẹn xuyên hệ thống; registry hoặc metadata phát hành nên được bảo vệ.

## 6. Tổ chức release để có thể quay lui

### 6.1. Dùng thư mục release bất biến

Một cách triển khai trên Linux là giữ nhiều phiên bản cấu hình trong thư mục riêng:

~~~text
/etc/nginx/
  nginx.conf
  releases/
    release-a1b2c3/
      conf.d/
        app.conf
    release-d4e5f6/
      conf.d/
        app.conf
  current -> /etc/nginx/releases/release-a1b2c3
~~~

File chính **/etc/nginx/nginx.conf** giữ đường dẫn ổn định và include cấu hình qua symlink:

~~~nginx
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    include /etc/nginx/current/conf.d/*.conf;
}
~~~

Nginx luôn đọc file chính tại cùng một đường dẫn. Chỉ symlink **current** trỏ tới release đang được chọn thay đổi. Cách tổ chức này giúp test và reload dùng cùng một đường dẫn cấu hình.

Các file certificate/private key nên được quản lý bằng secret mount riêng với quyền phù hợp. Không nhất thiết phải đóng gói bí mật vào từng release cấu hình.

### 6.2. Lưu release hiện tại trước khi thay đổi

Trước khi activate release mới:

~~~bash
PREVIOUS_RELEASE="$(readlink -f /etc/nginx/current)"
printf '%s\n' "$PREVIOUS_RELEASE"
~~~

Ghi lại giá trị này trong log triển khai hoặc metadata release. Nếu chưa có symlink current hoặc kết quả không đúng thư mục release dự kiến, dừng triển khai và kiểm tra trạng thái ban đầu.

### 6.3. Chuyển symlink nguyên tử

Sau khi copy candidate vào thư mục release mới và kiểm tra quyền:

~~~bash
NEW_RELEASE="/etc/nginx/releases/release-d4e5f6"
NEXT_LINK="/etc/nginx/current.next.$$"

ln -s "$NEW_RELEASE" "$NEXT_LINK"
mv -Tf "$NEXT_LINK" /etc/nginx/current
~~~

Trên Linux với GNU coreutils, **mv -T** thay symlink đích bằng symlink mới; khi source và destination cùng filesystem, thao tác rename là nguyên tử. Không dùng lệnh này nếu **current** là thư mục thật thay vì symlink. Cần kiểm tra loại filesystem và công cụ trên hệ điều hành đích trước khi dùng.

Sau khi đổi symlink, Nginx đang chạy vẫn giữ cấu hình đã nạp trong worker hiện tại cho tới khi nhận reload. Bước tiếp theo là chạy **nginx -t** qua đường dẫn cấu hình ổn định để kiểm tra candidate mới.

## 7. Kiểm tra trên máy đích trước khi reload

CI không thể xác minh mọi điều kiện trên production. Máy đích có thể có certificate khác, module khác, quyền file khác, mount khác hoặc DNS khác.

Trước reload:

1. Xác nhận đúng host/Pod/container.
2. Xác định binary và tham số service.
3. Kiểm tra phiên bản và module.
4. Xác nhận artifact và checksum.
5. Kiểm tra owner/group và quyền đọc.
6. Kiểm tra certificate, private key và file include.
7. Kiểm tra upstream hostname/resolver và các dependency cấu hình.
8. Chạy **nginx -t** bằng đúng binary, prefix và file chính.
9. Review diff/cấu hình hợp nhất theo quy trình nội bộ.
10. Chỉ chuyển sang reload khi kiểm tra đạt.

Ví dụ với systemd:

~~~bash
systemctl cat nginx
systemctl show nginx -p ExecStart -p ExecReload
/usr/sbin/nginx -t -c /etc/nginx/nginx.conf
~~~

Nếu service dùng **-p**, **-c**, **-g** hoặc binary khác, phải dùng đúng tham số khi kiểm tra. Không giả định lệnh nginx trong PATH giống binary mà systemd đang chạy.

## 8. Reload an toàn và graceful shutdown

### 8.1. Reload hoạt động như thế nào?

Khi master process Nginx nhận tín hiệu **HUP**, nó kiểm tra cấu hình mới và thử mở các file, listener hoặc tài nguyên cần thiết.

Nếu cấu hình hợp lệ và có thể áp dụng:

1. Master khởi tạo worker process mới với cấu hình mới.
2. Worker mới bắt đầu nhận kết nối mới.
3. Worker cũ ngừng nhận kết nối mới và graceful shutdown.
4. Worker cũ hoàn tất các request/kết nối đang xử lý theo cơ chế graceful shutdown.
5. Khi không còn kết nối cần phục vụ, worker cũ thoát.

Nếu cấu hình mới không hợp lệ hoặc không thể áp dụng, master ghi lỗi vào error log và tiếp tục chạy với cấu hình cũ. Đây là lý do phải đọc error log sau reload; việc gửi được tín hiệu HUP không đồng nghĩa cấu hình mới chắc chắn đã được nạp.

### 8.2. Reload qua systemd

Nếu unit hỗ trợ reload:

~~~bash
sudo systemctl reload nginx
sudo systemctl status nginx --no-pager
sudo journalctl -u nginx -n 100 --no-pager
~~~

**systemctl reload** dùng lệnh **ExecReload** được định nghĩa trong unit. Kiểm tra bằng **systemctl cat nginx** để biết unit có thực sự gửi tín hiệu reload tới master process hay không.

Có thể dùng:

~~~bash
sudo nginx -s reload
~~~

Lệnh này gửi HUP tới master process theo PID file mà cấu hình Nginx xác định. Dùng đúng binary, prefix và file cấu hình khi PID file không nằm ở vị trí mặc định.

Không dùng restart thay cho reload trong quy trình thông thường nếu mục tiêu là giữ kết nối hiện có. Restart có thể dừng master/worker và làm gián đoạn kết nối tùy cách service được quản lý.

### 8.3. Reload trong container

Nếu Nginx master là PID 1 trong container:

~~~bash
docker compose exec -T nginx nginx -t
docker compose kill -s HUP nginx
docker compose logs --tail=100 nginx
~~~

Tín hiệu HUP yêu cầu master Nginx nạp lại cấu hình. Xác minh entrypoint của image thực sự chạy Nginx master theo cách nhận tín hiệu. Nếu có wrapper process không chuyển tiếp signal đúng cách, cần sửa entrypoint hoặc dùng cơ chế reload phù hợp của image.

### 8.4. Kết nối dài có thể giữ worker cũ

WebSocket, streaming response hoặc kết nối keepalive đang hoạt động có thể khiến worker cũ tiếp tục tồn tại trong thời gian drain. Reload không nhất thiết làm mọi connection chuyển sang worker mới ngay lập tức.

Có thể dùng **worker_shutdown_timeout** trong main context để đặt giới hạn thời gian graceful shutdown, nhưng khi hết thời gian, các kết nối còn lại có thể bị đóng. Chọn giá trị dựa trên loại traffic và yêu cầu ứng dụng; không đặt quá thấp nếu dịch vụ có WebSocket hoặc stream dài.

## 9. Smoke test sau reload

Sau reload, kiểm tra từ bên ngoài theo hostname và đường đi thực tế:

~~~bash
curl --fail --silent --show-error http://127.0.0.1/health
curl --fail --silent --show-error -H 'Host: app.example.com' http://127.0.0.1/api/version
~~~

Với HTTPS, giữ hostname/SNI và kiểm tra certificate:

~~~bash
curl --fail --silent --show-error --resolve app.example.com:443:127.0.0.1 https://app.example.com/health
~~~

Nếu môi trường dùng CA nội bộ, truyền CA tin cậy bằng **--cacert** thay vì tắt xác minh TLS. Không dùng **-k** làm smoke test production vì tùy chọn đó che lỗi certificate.

Smoke test cần xác minh:

- Health endpoint qua Nginx tới backend.
- Một route đại diện cho mỗi virtual host hoặc location bị thay đổi.
- Status và nội dung response.
- Host, scheme và forwarded headers nếu ứng dụng phụ thuộc.
- Redirect Location và số bước redirect.
- TLS certificate/SNI.
- Upstream status và thời gian phản hồi.
- Cache, WebSocket, gRPC hoặc rate limit nếu release có thay đổi.

### 9.1. Quan sát log và metric

Sau smoke test, xem:

~~~bash
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
~~~

Theo dõi:

- 4xx/5xx tăng bất thường.
- 502/503/504 từ upstream.
- Request time và upstream response time.
- Worker process mới và cũ.
- Active connections và số kết nối đang chờ.
- CPU, memory, file descriptor và network.
- Health check từ load balancer.
- Tỷ lệ request theo virtual host/route.

Không ghi Authorization, Cookie, private key hoặc toàn bộ header nhạy cảm vào log chỉ để xác nhận release.

## 10. Rollback khi cấu hình mới không đạt

### 10.1. Trường hợp nginx -t thất bại trước reload

Nếu symlink đã chuyển sang candidate nhưng **nginx -t** thất bại, chưa gửi HUP. Worker đang chạy tiếp tục dùng cấu hình cũ trong bộ nhớ.

Khôi phục symlink về release trước:

~~~bash
ROLLBACK_LINK="/etc/nginx/current.rollback.$$"

ln -s "$PREVIOUS_RELEASE" "$ROLLBACK_LINK"
mv -Tf "$ROLLBACK_LINK" /etc/nginx/current
/usr/sbin/nginx -t -c /etc/nginx/nginx.conf
~~~

Vì chưa reload candidate, không cần gửi reload chỉ để giữ worker cũ. Sau khi symlink đã trở về release tốt, có thể xác minh lại cấu hình trên đĩa và ghi nhận lỗi của candidate.

### 10.2. Trường hợp reload xong nhưng smoke test thất bại

Nếu candidate qua **nginx -t**, đã reload nhưng smoke test không đạt, quay lại release trước và reload lại:

~~~bash
ROLLBACK_LINK="/etc/nginx/current.rollback.$$"

ln -s "$PREVIOUS_RELEASE" "$ROLLBACK_LINK"
mv -Tf "$ROLLBACK_LINK" /etc/nginx/current

/usr/sbin/nginx -t -c /etc/nginx/nginx.conf
sudo systemctl reload nginx
~~~

Sau rollback, chạy lại smoke test và đọc error log. Không đánh dấu rollback thành công chỉ vì symlink đã trỏ về release cũ; cần xác nhận Nginx đã nạp được cấu hình cũ và request hoạt động.

### 10.3. Lỗi reload có thể không làm command trả lỗi

Master Nginx có thể nhận HUP nhưng từ chối cấu hình mới rồi tiếp tục dùng cấu hình cũ. Một lệnh gửi tín hiệu có thể trả thành công vì signal đã được gửi, dù cấu hình mới không được nạp.

Vì vậy cần kết hợp:

- **nginx -t** trước reload.
- Error log ngay sau reload.
- Smoke test xác nhận hành vi mới.
- Metric và health check.
- Rollback nếu không đạt.

Không dùng riêng exit code của **systemctl reload** hoặc **nginx -s reload** làm bằng chứng cấu hình mới đã hoạt động.

### 10.4. Giữ release cũ trong thời gian quan sát

Không xóa release trước ngay sau khi deploy. Giữ ít nhất bản hiện tại và một hoặc nhiều bản last-known-good theo chính sách lưu giữ. Chỉ dọn release cũ khi:

- Release mới đã qua thời gian quan sát.
- Không còn worker cần file cấu hình cũ trên đĩa.
- Quy trình rollback đã chuyển sang release khác.
- Artifact và log cần thiết đã được lưu.

Rollback cấu hình Nginx không tự hoàn tác thay đổi schema database, thay đổi API backend hoặc thao tác purge cache. Thiết kế thay đổi tương thích ngược và chia release theo thứ tự phù hợp để rollback proxy không làm ứng dụng mất tương thích.

## 11. Triển khai theo nhiều máy hoặc Kubernetes

### 11.1. Nhiều Nginx instance sau load balancer

Nếu có nhiều Nginx node, không triển khai đồng loạt mà không có khả năng quan sát. Một quy trình an toàn:

1. Chọn một node canary.
2. Đưa node khỏi pool hoặc giảm traffic theo khả năng của load balancer.
3. Cài artifact và chạy **nginx -t**.
4. Reload và chạy smoke test trên node.
5. Đưa node lại pool khi health check đạt.
6. Quan sát error rate và latency.
7. Tiếp tục theo từng batch.
8. Nếu canary lỗi, rollback node đó và dừng rollout.

Khi drain node, cần tính tới WebSocket và kết nối dài. Load balancer phải có thời gian drain phù hợp để không cắt kết nối đang hoạt động.

### 11.2. Kubernetes ConfigMap

Nginx không tự reload chỉ vì nội dung ConfigMap được cập nhật trong volume. Cơ chế cập nhật volume của Kubernetes và việc Nginx nạp cấu hình là hai việc riêng.

Một cách triển khai có thể tái lập:

- Tạo ConfigMap mới với tên/version gắn release.
- Cập nhật Pod template để tham chiếu ConfigMap mới.
- Chạy rollout để tạo Pod mới.
- Dùng readiness probe để chỉ đưa Pod mới vào Service khi Nginx và backend sẵn sàng.
- Chờ **kubectl rollout status**.
- Giữ ConfigMap cũ để có thể rollback Deployment về Pod template trước.

Nếu dùng sidecar hoặc controller gửi HUP khi ConfigMap thay đổi, phải xác minh cơ chế theo dõi file và lỗi parse. Không giả định ConfigMap update đồng nghĩa Nginx đã nạp cấu hình mới.

### 11.3. Giữ rollout và rollback đồng bộ

Với nhiều replica, ghi lại release ID trên từng Pod/node. Nếu một số node chạy bản mới và một số node chạy bản cũ, behavior có thể khác theo request routing. Kiểm tra version header hoặc endpoint nội bộ trong môi trường staging để nhận diện từng replica; tránh để thông tin debug nội bộ lộ ra public response production.

## 12. Bài thực hành: triển khai, reload và rollback bằng Docker Compose

Bài lab tạo một backend và một Nginx proxy. Cấu hình proxy có endpoint health được chuyển tiếp tới backend và endpoint version để nhận diện release đang hoạt động.

### 12.1. Tạo cấu trúc thư mục

~~~text
nginx-safe-reload-lab/
  compose.yaml
  backend.conf
  conf.d/
    default.conf
  releases/
    proxy-v1.conf
    proxy-v2.conf
    proxy-bad.conf
~~~

### 12.2. File compose.yaml

~~~yaml
services:
  app:
    image: nginx:stable-alpine
    volumes:
      - ./backend.conf:/etc/nginx/conf.d/default.conf:ro
    expose:
      - "8080"

  nginx:
    image: nginx:stable-alpine
    depends_on:
      - app
    ports:
      - "8080:80"
    volumes:
      - ./conf.d:/etc/nginx/conf.d:ro
~~~

Trong lab, cả hai container dùng cùng image tag để đơn giản hóa. Khi chạy thật, pin image version/digest và bảo đảm image có module tương ứng với production. Thư mục **conf.d** được mount ở cấp thư mục và read-only bên trong container; người học thay file từ host, sau đó gửi HUP cho Nginx.

Trên Windows, nên chạy lab từ filesystem Linux của WSL2 để các thao tác copy/rename và bind mount gần với môi trường CI Linux. Xác nhận Docker Desktop đã chia sẻ đúng thư mục; nếu file thay đổi trên host không xuất hiện trong container, kiểm tra lại bind mount trước khi kết luận reload lỗi.

### 12.3. File backend.conf

~~~nginx
server {
    listen 8080;
    server_name _;

    default_type text/plain;

    location = /health {
        return 200 "backend=ready\n";
    }

    location / {
        return 200 "backend=ok\n";
    }
}
~~~

### 12.4. Release v1: releases/proxy-v1.conf

~~~nginx
upstream app_backend {
    server app:8080;
}

server {
    listen 80;
    server_name _;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location = /health {
        proxy_pass http://app_backend/health;
    }

    location = /version {
        default_type text/plain;
        return 200 "proxy-config=v1\n";
    }

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

### 12.5. Release v2: releases/proxy-v2.conf

Tạo bản mới bằng cách đổi response version để có thể xác nhận cấu hình đã reload:

~~~nginx
upstream app_backend {
    server app:8080;
}

server {
    listen 80;
    server_name _;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location = /health {
        proxy_pass http://app_backend/health;
    }

    location = /version {
        default_type text/plain;
        return 200 "proxy-config=v2\n";
    }

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

### 12.6. Release lỗi chức năng: releases/proxy-bad.conf

Bản này hợp lệ về cú pháp nhưng health endpoint cố ý trả 503. Nó giúp phân biệt syntax test với smoke test:

~~~nginx
upstream app_backend {
    server app:8080;
}

server {
    listen 80;
    server_name _;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location = /health {
        return 503 "not-ready\n";
    }

    location = /version {
        default_type text/plain;
        return 200 "proxy-config=bad\n";
    }

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

### 12.7. Khởi động release v1

Đặt v1 làm cấu hình ban đầu:

~~~bash
cp releases/proxy-v1.conf conf.d/default.conf
docker compose config
docker compose up -d
docker compose ps
~~~

Chờ backend sẵn sàng trước khi kiểm tra qua proxy. Ví dụ vòng lặp dưới đây thử tối đa 20 lần, mỗi lần cách nhau một giây:

~~~bash
for attempt in $(seq 1 20); do if curl --fail --silent http://127.0.0.1:8080/health >/dev/null; then break; fi; sleep 1; done
~~~

Kiểm tra cú pháp bên trong container:

~~~bash
docker compose exec -T nginx nginx -t
~~~

Đợi backend sẵn sàng rồi chạy smoke test:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:8080/health
curl --fail --silent --show-error http://127.0.0.1:8080/version
~~~

Kết quả mong đợi:

~~~text
backend=ready
proxy-config=v1
~~~

Lưu lại bản đang hoạt động để rollback:

~~~bash
cp conf.d/default.conf releases/last-known-good.conf
~~~

### 12.8. Triển khai v2 bằng thay file nguyên tử

Tạo file tạm trong cùng thư mục với file đích rồi rename:

~~~bash
cp releases/proxy-v2.conf conf.d/default.conf.next
mv -f conf.d/default.conf.next conf.d/default.conf
~~~

Vì source và destination cùng thư mục, trên filesystem hỗ trợ atomic rename, Nginx không nhìn thấy một file bị ghi dở. Sau đó test và reload:

~~~bash
docker compose exec -T nginx nginx -t
docker compose kill -s HUP nginx
docker compose logs --tail=50 nginx
~~~

Xác minh:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:8080/health
curl --fail --silent --show-error http://127.0.0.1:8080/version
~~~

Version phải là **proxy-config=v2** và health phải là **backend=ready**. Nếu version vẫn là v1, kiểm tra tín hiệu HUP, file mount và error log.

Sau khi v2 đã qua smoke test, cập nhật bản last-known-good để bài rollback kế tiếp trở về v2:

~~~bash
cp conf.d/default.conf releases/last-known-good.conf
~~~

### 12.9. Triển khai bản có lỗi runtime

Thay cấu hình bằng bản có lỗi chức năng:

~~~bash
cp releases/proxy-bad.conf conf.d/default.conf.next
mv -f conf.d/default.conf.next conf.d/default.conf
docker compose exec -T nginx nginx -t
~~~

Lệnh **nginx -t** dự kiến vẫn thành công vì cấu hình hợp lệ về cú pháp. Gửi HUP:

~~~bash
docker compose kill -s HUP nginx
~~~

Smoke test health phải thất bại. Bọc lệnh trong điều kiện để shell tiếp tục tới bước rollback:

~~~bash
if curl --fail --silent --show-error http://127.0.0.1:8080/health; then echo "Unexpected: health check passed"; exit 1; else echo "Expected: smoke test detected HTTP 503"; fi
~~~

Ghi nhận status 503. Đây là ví dụ cho thấy syntax test không thể thay thế kiểm thử hành vi.

### 12.10. Rollback về v2

Khôi phục bản last-known-good đã lưu:

~~~bash
cp releases/last-known-good.conf conf.d/default.conf.rollback
mv -f conf.d/default.conf.rollback conf.d/default.conf
docker compose exec -T nginx nginx -t
docker compose kill -s HUP nginx
~~~

Chạy lại smoke test:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:8080/health
curl --fail --silent --show-error http://127.0.0.1:8080/version
~~~

Kết quả mong đợi:

~~~text
backend=ready
proxy-config=v2
~~~

Ghi release ID, lý do rollback, thời điểm, kết quả test và log liên quan. Sau khi hoàn tất lab, dừng container:

~~~bash
docker compose down
~~~

Các file cấu hình và release trên host vẫn được giữ lại.

## 13. Những lỗi thường gặp trong pipeline triển khai

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| CI pass nhưng production nginx -t fail | Khác binary/module, thiếu certificate, sai mount hoặc quyền | Test trên đúng image và chạy nginx -t trên máy đích |
| nginx -t pass nhưng upstream trả 502 | Backend không reachable, DNS hoặc port sai | Integration test và kiểm tra network/upstream |
| Reload command trả success nhưng route vẫn cũ | HUP đã gửi nhưng master từ chối config hoặc file mount chưa cập nhật | Đọc error log, kiểm tra file hiệu lực và smoke test version |
| Reload làm WebSocket cũ tồn tại lâu | Worker cũ đang graceful shutdown và giữ kết nối dài | Theo dõi worker cũ, chọn worker_shutdown_timeout phù hợp |
| Rollback symlink nhưng Nginx vẫn dùng bản mới | Chưa reload lại sau khi candidate đã được nạp | Test release cũ, reload và chạy smoke test |
| ConfigMap đổi nhưng Nginx không đổi | Nginx không tự reload khi volume cập nhật | Dùng rollout hoặc controller gửi tín hiệu có kiểm soát |
| Smoke test 200 nhưng route sai backend | Chỉ kiểm tra status | Assert body/header, upstream identity và Host |
| Artifact khác nội dung đã test | Copy file thủ công hoặc sửa sau CI | Deploy đúng artifact bất biến và xác minh checksum |
| Nginx không đọc được private key | Sai owner/group/mount/permission | Sửa secret mount và quyền tối thiểu, không nới quyền tùy tiện |
| Một số node chạy version khác | Rollout dừng giữa chừng hoặc node lỗi | Theo dõi release ID từng node và hoàn tất/rollback batch |

## 14. Checklist trước và sau triển khai

### Trước triển khai

- [ ] Thay đổi có commit và review.
- [ ] Nginx image/binary version và module khớp môi trường đích.
- [ ] nginx -t pass trong CI.
- [ ] Integration test và smoke test pass.
- [ ] Artifact có release ID và checksum.
- [ ] Certificate/secret được mount từ nguồn an toàn.
- [ ] Release trước được lưu để rollback.
- [ ] Có health check và tiêu chí rollback rõ ràng.
- [ ] Đã xác định tác động tới WebSocket, streaming và connection dài.
- [ ] Đã xác định canary/batch nếu triển khai nhiều node.

### Sau reload

- [ ] Reload command được gửi tới đúng master process.
- [ ] Error log không có lỗi parse hoặc mở file.
- [ ] Smoke test đạt status và nội dung mong đợi.
- [ ] Host, scheme, redirect và TLS đúng.
- [ ] Upstream health và response time bình thường.
- [ ] Error rate, latency, CPU, memory và connection ổn định.
- [ ] Release ID đang hoạt động được ghi nhận.
- [ ] Rollback vẫn khả dụng trong thời gian quan sát.

## 15. Bài tập mở rộng

### Bài tập A: thêm một virtual host vào pipeline

Thêm **api.example.test** với upstream riêng. Viết smoke test xác nhận Host header chọn đúng virtual host và route trả đúng backend. Kiểm tra cấu hình trong cùng image với production.

### Bài tập B: kiểm thử lỗi cú pháp trước reload

Tạo một candidate chứa directive không tồn tại. Đưa candidate vào vị trí cấu hình thử nghiệm, chạy **nginx -t** và ghi nhận lỗi. Xác minh không gửi HUP khi syntax test thất bại và cấu hình đang chạy vẫn phục vụ request.

### Bài tập C: rollback sau lỗi chức năng

Tạo một candidate hợp lệ cú pháp nhưng trả 503 ở health endpoint. Reload candidate, chạy smoke test, xác định tiêu chí thất bại và rollback về release tốt. Ghi thời gian phát hiện và thời gian khôi phục.

### Bài tập D: triển khai canary

Mô phỏng hai Nginx instance với cùng backend. Cập nhật một instance trước, kiểm tra qua endpoint version, sau đó mới cập nhật instance còn lại. Nếu canary lỗi, giữ instance cũ phục vụ traffic và rollback node canary.

### Bài tập E: kết nối dài

Tạo một WebSocket hoặc streaming endpoint trong môi trường thử nghiệm. Reload Nginx khi connection đang mở và quan sát worker cũ. Thử một giá trị worker_shutdown_timeout phù hợp, ghi lại ảnh hưởng tới connection và thời gian drain.

## 16. Tiêu chí hoàn thành

- Mô tả được vòng đời từ commit tới release.
- Kiểm tra cấu hình bằng đúng Nginx version và module.
- Phân biệt syntax test với integration/smoke test.
- Tạo được artifact có version và checksum.
- Giải thích được cách activate release an toàn.
- Giải thích được HUP, graceful reload và worker cũ.
- Thực hiện được reload qua systemd hoặc container.
- Xác minh được response sau reload bằng smoke test.
- Nhận diện được trường hợp reload command thành công nhưng config không được nạp.
- Rollback được khi syntax test hoặc smoke test thất bại.
- Biết cách triển khai canary trên nhiều node và rollout với Kubernetes ConfigMap.
- Ghi được release ID, kết quả test, log và lý do rollback.

## 17. Câu hỏi tự kiểm tra

1. Vì sao nginx -t không đủ để chứng minh cấu hình mới hoạt động?
2. Tại sao CI cần dùng đúng phiên bản Nginx và module như production?
3. Artifact bất biến và checksum giúp ích gì cho rollback?
4. Vì sao nên chạy nginx -t thêm trên máy đích sau khi copy artifact?
5. Master Nginx làm gì khi nhận tín hiệu HUP?
6. Worker cũ xử lý kết nối đang mở như thế nào sau graceful reload?
7. Vì sao reload command có thể trả success dù Nginx từ chối cấu hình mới?
8. Cần kiểm tra những gì sau reload ngoài status process?
9. Khi nào cần rollback symlink/file pointer và khi nào cần reload lại?
10. Vì sao ConfigMap update không tự động làm Nginx nạp cấu hình mới?
11. WebSocket và streaming ảnh hưởng tới thời gian drain worker cũ như thế nào?
12. Vì sao cần giữ release trước trong thời gian quan sát?
13. Khi triển khai nhiều node, canary giúp giảm rủi ro ra sao?

Triển khai Nginx an toàn cần nối liền kiểm tra cấu hình, kiểm thử chức năng, artifact có version, reload graceful và smoke test sau triển khai. Giữ release tốt trước đó và xác minh hành vi thực tế sau reload giúp nhóm vận hành phát hiện lỗi sớm, quay lui có kiểm soát và duy trì dịch vụ trong khi thay đổi cấu hình.
