# Lựa chọn phiên bản và kiểm tra khả năng tương thích trước khi nâng cấp Nginx

## 1. Vì sao không nên chọn phiên bản chỉ bằng số mới nhất?

Nginx có thể đóng vai trò web server, reverse proxy, bộ cân bằng tải và điểm kết thúc TLS/HTTPS trước nhiều backend. Một lần nâng cấp có thể thay đổi khả năng xử lý HTTP/2, HTTP/3, WebSocket, gRPC, cache, giới hạn lưu lượng hoặc cách nạp module. Vì vậy, mục tiêu nâng cấp không đơn thuần là có số phiên bản lớn hơn, mà là **giữ nguyên các hành vi đang cần thiết và nhận được lợi ích của phiên bản mục tiêu**.

Trong module **NETWORK_PROXY_NGINX**, bài học này cung cấp quy trình ra quyết định trước khi nâng cấp: nhận diện phiên bản và nguồn cài đặt, xác định yêu cầu tương thích, thử nghiệm trên môi trường đại diện, chọn cách triển khai và chuẩn bị quay lui.

Sau bài học, người học có thể:

- Phân biệt các dòng phát hành, phiên bản đóng gói và bản Nginx thương mại.
- Lập danh sách phiên bản, tùy chọn biên dịch, module, thư viện và backend cần tương thích.
- Phát hiện rủi ro khi thay đổi cú pháp cấu hình, TLS, giao thức và dynamic module.
- Thiết kế bộ kiểm thử trước nâng cấp cho một reverse proxy đang phục vụ người dùng.
- Giải thích vì sao reload cấu hình không đủ để bảo đảm binary mới đã được sử dụng.

## 2. Chọn nhánh phát hành và nguồn cung cấp

### 2.1. Mainline, stable, NGINX Open Source và NGINX Plus

Đối với **NGINX Open Source**, lịch sử phát hành sử dụng hai dòng chính:

| Lựa chọn | Đặc điểm | Tiêu chí quyết định |
| --- | --- | --- |
| **Mainline** | Nhận các tính năng và cải tiến mới sớm hơn; thường chứa cả các bản sửa lỗi mới. | Cần tính năng mới, có khả năng kiểm thử và theo dõi thay đổi. |
| **Stable** | Nhánh được duy trì với trọng tâm sửa lỗi quan trọng; thường thay đổi tính năng ít hơn. | Ưu tiên mức độ thay đổi thấp và đáp ứng nhu cầu hiện có. |
| **Gói từ bản phân phối Linux** | Phiên bản, cách biên dịch, đường dẫn và bản vá do nhà phân phối quản lý. | Cần tích hợp với quản lý gói, hỗ trợ và vòng đời của hệ điều hành. |
| **NGINX Plus** | Sản phẩm thương mại có vòng đời phát hành, tính năng, module và chính sách hỗ trợ riêng. | Đang dùng tính năng/hỗ trợ của NGINX Plus và cần tuân thủ khả năng tương thích của bản phát hành đó. |

Các nhãn **mainline** và **stable** không có nghĩa rằng mainline là bản thử nghiệm hay stable luôn an toàn hơn trong mọi trường hợp. Đánh giá phiên bản phải dựa trên ghi chú phát hành, sửa lỗi, bản vá bảo mật, tính năng và kết quả kiểm thử. Số phiên bản mới nhất, nhánh đang được duy trì và lịch hỗ trợ đều có thể thay đổi theo thời điểm; cần xác minh thông tin hiện hành tại nguồn phân phối thực tế.

**Không đánh giá bảo mật chỉ bằng số phiên bản hiển thị.** Nhà phân phối Linux có thể *backport* bản vá bảo mật vào một gói mang số phiên bản upstream cũ hơn. Để xác định một CVE đã được xử lý hay chưa, đối chiếu thông báo bảo mật, mã phiên bản gói đầy đủ và changelog của nhà phân phối.

**Các nguồn tham khảo khi lập kế hoạch:**

- Trang tải, tài liệu và thông báo phát hành của NGINX: https://nginx.org/
- Tài liệu NGINX chính thức: https://nginx.org/en/docs/
- Trang NGINX Plus và tài liệu sản phẩm: https://docs.nginx.com/
- Kho gói, advisory bảo mật và changelog của bản phân phối Linux/container image đang sử dụng.

### 2.2. Nguồn cài đặt quyết định cách nâng cấp

Trước khi chọn một phiên bản mục tiêu, hãy trả lời: Nginx hiện đến từ **repository hệ điều hành**, **repository chính thức của NGINX**, **binary tự biên dịch**, **container image**, hay **gói NGINX Plus**?

Không nên trộn các nguồn gói tùy tiện. Một bản khác nguồn có thể dùng đường dẫn cấu hình, tài khoản chạy, tên service, module và tham số build khác. Ví dụ, cùng là lệnh `nginx`, một binary từ repository phân phối và một binary tự biên dịch có thể khác thư mục module và cách tìm tệp `nginx.conf`.

Với container, phiên bản cần xét là **image + digest + base OS + thư viện + cấu hình**, không chỉ tag `nginx:...`. Tag có thể được phát hành lại, còn digest xác định đúng nội dung image được triển khai.

## 3. Bước 1: kiểm kê hệ thống hiện tại

Kiểm kê là điều kiện để so sánh **hiện tại → mục tiêu**. Nếu chưa biết cấu hình, module và bản dựng đang hoạt động, việc lựa chọn phiên bản sẽ dựa trên phỏng đoán.

### 3.1. Xác định phiên bản và đặc tính binary

Trên Linux, có thể chạy:

~~~bash
# Phiên bản binary được gọi trong PATH.
nginx -v

# Phiên bản, compiler, thư viện SSL và các tùy chọn biên dịch.
nginx -V

# Đường dẫn executable mà shell đang tìm thấy.
command -v nginx

# Kiểm tra cấu hình và các tệp được tham chiếu.
sudo nginx -t

# In cấu hình đã mở rộng include để kiểm kê (có thể chứa bí mật).
sudo nginx -T
~~~

**`nginx -v`** chỉ cho biết tên phiên bản. **`nginx -V`** cho biết thêm cách Nginx được biên dịch, các flag `--with-...`, `--add-module`, `--add-dynamic-module`, đường dẫn cấu hình/module, và thông tin OpenSSL khi thích hợp. Đây là dữ liệu quan trọng nếu sử dụng HTTP/2, HTTP/3, TLS hoặc module ngoài.

**Lưu ý:** `nginx -V` kiểm tra **binary mà lệnh đang gọi**. Nếu hệ thống đã thay binary trên đĩa nhưng master cũ vẫn đang chạy, thông tin đó có thể không khớp với tiến trình đang phục vụ. Đối chiếu PID, đường dẫn executable và vòng đời service; trên Linux, `/proc/<PID>/exe` có thể hỗ trợ kiểm tra khi có quyền truy cập.

### 3.2. Xác định gói và kho phát hành

Trên Debian/Ubuntu:

~~~bash
dpkg-query -W nginx
apt-cache policy nginx
apt list -a nginx
~~~

Trên hệ dùng RPM/DNF, chẳng hạn nhiều bản Fedora/RHEL tương thích:

~~~bash
rpm -qa 'nginx*'
dnf info nginx
dnf --showduplicates list nginx
~~~

Các lệnh trên chủ yếu dùng để **quan sát**; việc có những gói nào còn phụ thuộc repository được cấu hình và metadata hiện hành. Nếu dùng container, cần ghi nhận tên image, digest, phiên bản Nginx bên trong image và bản cấu hình được đóng gói hoặc mount vào.

### 3.3. Lập bản kiểm kê vận hành

| Hạng mục | Câu hỏi cần trả lời | Ví dụ bằng chứng |
| --- | --- | --- |
| Phiên bản Nginx | Bản nào đang cài và bản nào thực sự đang chạy? | `nginx -V`, PID master, danh sách gói/image digest |
| Nguồn phát hành | Distro, nginx.org, Plus, build tay hay image tùy chỉnh? | Repository và metadata gói/image |
| Hệ điều hành | Bản phân phối, kiến trúc CPU, môi trường VM/container? | Thông tin hệ điều hành và kiến trúc |
| Thư viện | OpenSSL/TLS, PCRE/PCRE2, zlib có những ràng buộc nào? | Build options, package dependency, library version |
| Module | Có dynamic module hoặc module bên thứ ba không? | `load_module`, danh sách gói module, `nginx -V` |
| HTTP/TLS | Có HTTP/2, HTTP/3, ALPN, TLS 1.3, client certificate không? | Cấu hình và kết quả kết nối thực tế |
| Reverse proxy | Upstream, health check, timeout, keepalive, WebSocket, gRPC? | `upstream`, `proxy_pass`, `grpc_pass`, tests |
| Dữ liệu/trạng thái | Cache trên đĩa, vùng nhớ dùng chung, log và chứng chỉ ở đâu? | Path, quyền file, mount/volume, chỉ thị cấu hình |
| Vận hành | Có systemd, container orchestrator, load balancer bên ngoài không? | Service manifest, deployment và restart policy |

**Bảo mật khi kiểm kê:** `nginx -T` có thể hiển thị đường dẫn đến khóa TLS, token hoặc thông tin nội bộ trong cấu hình. Chỉ lưu và chia sẻ đầu ra đã loại bỏ bí mật; không đăng nguyên cấu hình sản xuất lên ticket công khai.

## 4. Bước 2: xác định yêu cầu tương thích của phiên bản mục tiêu

### 4.1. Tương thích cú pháp và ngữ nghĩa cấu hình

Một cấu hình có thể **hợp lệ về cú pháp** nhưng **thay đổi hành vi** sau nâng cấp. Cần đọc ghi chú phát hành của mọi thay đổi giữa bản hiện tại và bản mục tiêu, chú ý:

- **Chỉ thị bị loại bỏ hoặc cảnh báo deprecated.** Ví dụ, cách bật HTTP/2 đã thay đổi ở các phiên bản mới; không nên sao chép ví dụ cấu hình từ một đời Nginx khác mà chưa xác minh chỉ thị được hỗ trợ.
- **Giá trị mặc định thay đổi.** Kiểm tra timeout, TLS, thuật toán hoặc mức log nếu hệ thống đang dựa vào mặc định.
- **Cách khớp `server_name`, `location`, rewrite và `proxy_pass`.** Cần thử URI thực tế, dấu slash cuối và header chuyển tiếp.
- **Các khối `http`, `stream`, `mail`.** Không suy diễn rằng module hoặc directive có mặt trong tất cả bản dựng.

Đọc cấu hình bằng `nginx -T` trên máy hiện tại và dùng **binary mục tiêu** để chạy `nginx -t` đối với bản sao cấu hình thử nghiệm. `nginx -t` là kiểm tra cần thiết, nhưng chưa chứng minh được backend, TLS handshake hay luồng HTTP thực sự hoạt động.

### 4.2. Dynamic module và ABI

Module Nginx có thể được **tích hợp trực tiếp khi biên dịch** hoặc **nạp động** bằng `load_module`. Nhiều module của bên thứ ba gắn chặt với phiên bản, cờ biên dịch hoặc ABI mà chúng được xây dựng cùng.

~~~nginx
# Chỉ là ví dụ cú pháp: đường dẫn và module phải khớp với hệ thống.
load_module modules/ngx_http_example_module.so;
~~~

Với module động, cần:

1. Liệt kê đúng module đang nạp và nhà cung cấp của từng module.
2. Đối chiếu bản module tương thích với Nginx mục tiêu, kiến trúc CPU và các cờ build.
3. Đảm bảo gói module được nâng cấp **cùng phiên bản phù hợp** với binary.
4. Kiểm tra `nginx -t` trên bản dựng mục tiêu để phát hiện lỗi như *module is not binary compatible*.

Tùy chọn `--with-compat` có thể hỗ trợ tương thích động trong những trường hợp được thiết kế cho nó, nhưng **không bảo đảm mọi module bất kỳ đều tương thích giữa mọi phiên bản hoặc kiểu build**. Không dùng giả định “file `.so` nạp được ở bản cũ thì chắc chắn nạp được ở bản mới”.

### 4.3. TLS/HTTPS và thư viện liên quan

Khả năng TLS phụ thuộc đồng thời vào Nginx, cách biên dịch, phiên bản thư viện mật mã và chính sách bảo mật hệ điều hành. Với reverse proxy HTTPS, phải kiểm tra:

| Nội dung | Điểm cần xác minh |
| --- | --- |
| TLS 1.2/TLS 1.3 | Bản Nginx và thư viện SSL có hỗ trợ các giao thức cần thiết không? |
| Certificate/key | Chuỗi chứng chỉ đầy đủ, thuật toán khóa, quyền đọc khóa và ngày hết hạn. |
| SNI | Virtual host đúng chứng chỉ khi nhiều tên miền dùng chung IP. |
| ALPN/HTTP/2 | Client và server thương lượng đúng HTTP/2 hay HTTP/1.1. |
| HTTP/3/QUIC | Bản dựng có tính năng, thư viện TLS phù hợp, UDP và cấu hình triển khai cần thiết. |
| mTLS | Ứng dụng có yêu cầu xác minh chứng chỉ client hay không. |
| Upstream HTTPS | Xác minh SNI, tên chứng chỉ và chuỗi tin cậy cho kết nối Nginx → backend. |

Ví dụ, thay đổi thư viện SSL có thể làm lộ lỗi trước đó bị bỏ qua trong chuỗi chứng chỉ hoặc cipher suite. Việc client kết nối HTTPS được chưa chứng minh rằng **Nginx kết nối HTTPS đến upstream** an toàn: hai hướng có chính sách và cấu hình riêng.

### 4.4. Tính năng liên quan đến proxy, cache và giới hạn truy cập

Đừng coi việc chạy được `nginx -t` là đủ cho những tính năng này:

| Tính năng | Trường hợp cần thử lại sau nâng cấp |
| --- | --- |
| Virtual host / location | Host header, đường dẫn có ký tự đặc biệt, rewrite, redirect, thứ tự chọn location. |
| Load balancing / upstream | Backend trả lỗi, kết nối keepalive, failover, timeout và thuật toán cân bằng tải. |
| WebSocket | Header `Upgrade`/`Connection`, nâng cấp 101, kết nối giữ lâu, reconnect sau restart. |
| gRPC | HTTP/2 end-to-end cần thiết, `grpc_pass`, timeout và streaming. |
| Cache | Cache key, cache zone, đường dẫn volume, phân quyền và chính sách cache invalidation. |
| Rate limiting / access | `limit_req`, `limit_conn`, quy tắc allow/deny, IP client thực sau reverse proxy. |
| Logging / metrics | `access_log`, `error_log`, log format, log rotation, metrics collector và dashboard. |

Một lỗi rất dễ bỏ sót: sau khi thay Nginx, ứng dụng vẫn trả HTTP 200 cho request đơn giản nhưng WebSocket không nâng cấp được hoặc gRPC streaming bị timeout. Vì thế, **test tương thích phải mô phỏng giao thức đang sử dụng**, thay vì chỉ thử trang chủ.

## 5. Bước 3: chọn phiên bản mục tiêu bằng ma trận quyết định

Không cần một quy tắc “luôn lên bản mới nhất”. Có thể chấm từng ứng viên theo bằng chứng:

| Tiêu chí | Câu hỏi phê duyệt | Mức ưu tiên |
| --- | --- | --- |
| Bảo mật và hỗ trợ | Phiên bản/gói có nhận bản vá cần thiết, còn được hỗ trợ không? | Bắt buộc |
| Tính năng | Có hỗ trợ đúng HTTP/2, HTTP/3, TLS, stream, gRPC, cache… đang dùng không? | Bắt buộc nếu hệ thống dùng |
| Module | Tất cả module có bản dựng tương thích không? | Bắt buộc |
| Hệ điều hành và thư viện | Runtime, libc, SSL, kiến trúc CPU có khớp không? | Bắt buộc |
| Cấu hình | Cấu hình hiện tại nạp được và hành vi được xác nhận chưa? | Bắt buộc |
| Mức độ thay đổi | Chênh lệch phiên bản có nhiều thay đổi hoặc tính năng deprecated? | Giảm rủi ro |
| Vận hành | Có kế hoạch canary, theo dõi, quay lui và quản lý gói/image rõ ràng? | Bắt buộc |

**Ví dụ tình huống:** một hệ thống dùng module WAF của bên thứ ba và nhiều WebSocket lâu dài. Có hai bản mục tiêu:

- **Ứng viên A:** có sửa lỗi cần thiết, module WAF đã có gói tương thích, toàn bộ bài test WebSocket và TLS đạt.
- **Ứng viên B:** có thêm HTTP/3 nhưng module WAF chưa có bản tương thích.

Nếu HTTP/3 chưa phải yêu cầu kinh doanh, **ứng viên A là lựa chọn hợp lý hơn tại thời điểm triển khai**. Có thể đánh giá lại B khi nhà cung cấp module phát hành bản phù hợp và test đạt. Đây là quyết định dựa trên bằng chứng, không dựa vào tên nhánh.

## 6. Bước 4: dựng môi trường thử nghiệm tương đương

Một môi trường staging tốt phải tái hiện những khác biệt có thể ảnh hưởng tới Nginx:

- Phiên bản Nginx mục tiêu, bản dựng/module và OS/base image.
- Cấu hình virtual host, upstream, chứng chỉ thử nghiệm, timeout, rate limit và cache.
- Kiến trúc proxy trước/sau Nginx, bao gồm header `X-Forwarded-For`, `Host` và TLS termination.
- Backend hoặc mock có hành vi đại diện: thành công, chậm, đóng kết nối, lỗi 5xx.
- Dạng lưu lượng thực tế: request ngắn, upload lớn, keep-alive, WebSocket và streaming.

Không sao chép khóa riêng tư, mật khẩu hoặc dữ liệu cá nhân từ production sang staging chỉ để mô phỏng tương thích. Thay bằng chứng chỉ thử nghiệm, secret riêng và dữ liệu giả phù hợp.

### 6.1. Chuỗi kiểm tra tối thiểu

Với **binary và cấu hình mục tiêu**:

~~~bash
# 1. Kiểm tra bản dựng và module.
nginx -V

# 2. Kiểm tra cú pháp, tệp được tham chiếu và quyền truy cập.
sudo nginx -t

# 3. Xem các cảnh báo và kiểm tra log sau khi khởi động staging.
sudo tail -n 100 /var/log/nginx/error.log
~~~

Đường dẫn log có thể khác tùy hệ điều hành hoặc image; ở container thường cần đọc stdout/stderr. Hãy xác nhận rằng các lệnh đang tác động tới **instance staging**, không nhầm với instance sản xuất trên cùng máy.

Khi staging đang nghe HTTPS và chứng chỉ hợp lệ cho `app.example.test`, kiểm tra đường đi từ client tới Nginx:

~~~bash
# Giữ Host + SNI theo tên miền, gửi đến IP staging.
curl -v --resolve app.example.test:443:192.0.2.10 \
  https://app.example.test/health

# Yêu cầu HTTP/2 nếu bản curl hỗ trợ tính năng này.
curl -v --http2 --resolve app.example.test:443:192.0.2.10 \
  https://app.example.test/api/

# Xem thông tin handshake và chứng chỉ phía server.
openssl s_client -connect 192.0.2.10:443 \
  -servername app.example.test
~~~

Địa chỉ **192.0.2.10** thuộc dải tài liệu minh họa; phải thay bằng IP staging thực tế. Nếu endpoint sử dụng HTTPS, đừng thêm `-k` để bỏ qua xác thực TLS như một cách “cho test đi qua”; điều đó có thể che lỗi chứng chỉ hoặc chuỗi tin cậy. Nếu HTTP/3 cần được thử, client phải hỗ trợ QUIC/HTTP/3 và hệ thống phải mở đường UDP phù hợp.

### 6.2. Bộ kiểm thử theo chức năng

| Nhóm | Kiểm thử cụ thể | Dấu hiệu đạt |
| --- | --- | --- |
| Cấu hình | `nginx -t`, kiểm tra warning và module đã nạp. | Không có lỗi, không có cảnh báo chưa được đánh giá. |
| Virtual host | Gọi đúng/sai Host, test HTTPS SNI và các `location` quan trọng. | Routing, redirect, header và mã trạng thái như thiết kế. |
| Proxy / upstream | GET/POST, request body lớn, backend ngắt hoặc chậm. | Forward đúng, timeout và 502/504 theo quy tắc mong muốn. |
| Load balancing | Phát nhiều request, vô hiệu hóa một backend ở staging. | Phân phối và xử lý lỗi đúng chính sách. |
| TLS | Kết nối với client đại diện, kiểm tra chain, giao thức và ALPN. | Không có lỗi chứng chỉ; không làm hỏng client phải hỗ trợ. |
| WebSocket | Handshake, trao đổi hai chiều, giữ kết nối và đóng/reconnect. | Upgrade 101 và phiên làm việc ổn định. |
| gRPC | Unary + server/client streaming nếu ứng dụng có dùng. | Không bị lỗi HTTP/2, proxy hay timeout bất thường. |
| Cache | Miss → hit, TTL, purge/invalidations theo thiết kế. | Không phục vụ dữ liệu sai hoặc nhạy cảm từ cache. |
| Access / rate limit | Client được phép, client bị chặn, lưu lượng vượt ngưỡng. | 403/429/503 (theo cấu hình) và log tương ứng. |
| Observability | Kiểm tra error/access log, metric và alert. | Có thể truy vết request và phát hiện hồi quy. |
| Hiệu năng | So p50/p95/p99, RPS, CPU, RSS, số kết nối, 5xx với baseline. | Không vượt ngưỡng suy giảm đã thống nhất. |

Mã trạng thái HTTP do **cấu hình cụ thể** quyết định: ví dụ `limit_req` có mã mặc định và có thể cấu hình lại bằng `limit_req_status`. Kịch bản kiểm thử phải so với **hành vi kỳ vọng** của dịch vụ thay vì cho rằng mọi hệ thống đều trả 429 khi bị rate limit.

## 7. Bước 5: lập kế hoạch triển khai và quay lui

### 7.1. Trước khi nâng cấp

1. Ghi lại phiên bản Nginx đang chạy, phiên bản gói/image, danh sách module và thư viện.
2. Lưu bản cấu hình có kiểm soát truy cập, bao gồm các tệp `include`, và biết nơi giữ chứng chỉ, secret, cache volume.
3. Lưu lại gói/image **đã được xác minh** của phiên bản cũ và khả năng cài/khởi chạy lại nó.
4. Hoàn tất test staging và xác lập ngưỡng rollback: tỷ lệ 5xx, độ trễ, TLS failure, WebSocket disconnect hoặc lỗi upstream.
5. Chuẩn bị phương án giới hạn phạm vi ảnh hưởng: canary, rolling deployment, chuyển lưu lượng qua node khác hoặc cửa sổ bảo trì tùy kiến trúc.

**Quay lui là một phương án phải thử được.** Cấu hình được chỉnh theo bản Nginx mới có thể không nạp được trên bản cũ; cần lưu cả **cặp binary + module + cấu hình đã tương thích**. Với cache dùng đĩa hoặc shared state, đánh giá ảnh hưởng của đường dẫn, định dạng, vùng nhớ và dữ liệu dùng chung khi chuyển phiên bản.

### 7.2. Reload cấu hình khác nâng cấp binary

Đây là điểm dễ gây nhầm lẫn nhất khi triển khai:

| Thao tác | Tác dụng | Hạn chế |
| --- | --- | --- |
| `nginx -s reload` hoặc HUP | Master đang chạy đọc lại cấu hình và tạo thế hệ worker mới khi thành công. | **Không mặc nhiên thay thế master binary** bằng executable mới vừa cài trên đĩa. |
| Restart service/process | Dừng tiến trình Nginx cũ và khởi chạy binary theo unit hoặc entrypoint hiện hành. | Có thể ngắt kết nối, nhất là WebSocket/stream đang mở; phụ thuộc service manager và readiness. |
| Live binary upgrade theo cơ chế của Nginx trên Unix | Quy trình tín hiệu chuyên biệt để chạy master mới cùng master cũ trong giai đoạn chuyển tiếp. | Phức tạp, phụ thuộc nền tảng/cách đóng gói; cần runbook và thử nghiệm riêng. |
| Thay container/pod bằng image mới | Khởi chạy instance mới chứa binary và dependencies mới, chuyển lưu lượng dần. | Phải cấu hình readiness, graceful termination, thời gian drain và rollback image. |

Chẳng hạn, sau `apt upgrade nginx`, chạy `nginx -s reload` không phải bằng chứng rằng master đang dùng phiên bản mới. Cần kiểm tra tiến trình thực tế và cách service được khởi động. Trong môi trường systemd, nên dùng quy trình cập nhật gói và quản lý service của bản phân phối. Trong Kubernetes, thường dùng cập nhật image qua deployment và readiness probe; không nâng cấp thủ công binary bên trong một pod đang chạy.

### 7.3. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["Xác định bản hiện tại, nguồn cài đặt và yêu cầu"] --> B["Chọn ứng viên đáp ứng vá lỗi / hỗ trợ"]
    B --> C{"Binary + thư viện + module tương thích?"}
    C -->|Không| D["Đổi ứng viên hoặc nâng cấp module/OS có kiểm soát"]
    D --> B
    C -->|Có| E["Thử cấu hình và chức năng trên staging"]
    E --> F{"Test chức năng + hiệu năng đạt?"}
    F -->|Không| G["Phân tích khác biệt, sửa và kiểm thử lại"]
    G --> E
    F -->|Có| H["Chuẩn bị rollout, giám sát và rollback"]
    H --> I["Triển khai từng phần và xác minh binary đang chạy"]
    I --> J{"Metrics và request thực tế đạt?"}
    J -->|Không| K["Quay lui về binary, module, config đã xác minh"]
    J -->|Có| L["Hoàn tất rollout và ghi nhận baseline mới"]
~~~

## 8. Ví dụ áp dụng: nâng cấp Nginx trước hai backend API

Giả sử kiến trúc đang chạy có:

- Một Nginx đứng trước hai API backend trong upstream, dùng HTTPS ở phía client.
- Một virtual host cho `api.example.test` và các location `/api/`, `/ws/`.
- WebSocket ở `/ws/`, cache cho một số request GET, giới hạn request theo IP.
- Một dynamic module bổ sung và log được thu thập bởi hệ thống giám sát.

**Bước A – Bản hiện tại:** ghi `nginx -V`, `nginx -T`, các gói có liên quan và PID master. Xác định module động, chính sách TLS và cách reverse proxy đặt header cho backend. Sao lưu bản cấu hình không chứa secret trong tài liệu dùng chung.

**Bước B – Bản mục tiêu:** xem thông báo phát hành và security advisory; xác nhận module động có bản tương thích. Kiểm tra những directive HTTP/2, TLS và cache đang dùng có còn đúng ở bản mới. Nếu có thay đổi cú pháp, cập nhật cấu hình staging trước khi chạy kiểm thử.

**Bước C – Thử nghiệm:** tạo môi trường staging với hai backend test. Kiểm tra HTTPS/SNI, request API bình thường, WebSocket kéo dài, thử ngắt một backend, thử rate limit và cache. So sánh p95 latency, HTTP 5xx, số kết nối và log với baseline của bản cũ.

**Bước D – Triển khai:** chạy canary một instance Nginx mới và chuyển một phần lưu lượng được kiểm soát. Kiểm tra số phiên bản của **tiến trình đang phục vụ**, quan sát TLS error, 502/504, kết nối WebSocket bị rớt, CPU và memory. Chỉ mở rộng rollout khi các tiêu chí đã định đạt.

**Bước E – Quay lui khi cần:** chuyển lưu lượng về instance cũ hoặc phục hồi gói/image, module và cấu hình cũ đã thử nghiệm. Không mặc định rằng chỉ cài lại gói cũ là đủ nếu cấu hình đã được thay đổi theo cú pháp mới.

## 9. Các lỗi quyết định thường gặp

| Nhận định sai | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| “Version càng cao chắc chắn càng tương thích.” | Có thể thay đổi default, bỏ directive hoặc phá tương thích module. | So release notes và test đầy đủ. |
| “`nginx -t` PASS tức nâng cấp an toàn.” | Chỉ kiểm tra cấu hình và một số điều kiện tệp; không mô phỏng backend, TLS client hay tải thật. | Bổ sung kiểm thử giao thức, hiệu năng và failover. |
| “Đã thay gói và reload thì tiến trình đang chạy là binary mới.” | Master cũ có thể vẫn dùng executable trước đó. | Xác minh binary ở tiến trình và thực hiện quy trình service/binary upgrade phù hợp. |
| “Có `--with-compat` thì mọi module đều chạy.” | Module ngoài còn phụ thuộc ABI, bản dựng và nhà cung cấp. | Dùng module tương thích đã xác thực, thử nạp trên staging. |
| “Distro có số phiên bản thấp tức thiếu vá lỗi.” | Nhà phân phối có thể backport bản vá. | Đọc advisory và changelog của gói cụ thể. |
| “Test GET /health trả 200 là đủ.” | Không phát hiện được lỗi SNI, WebSocket, gRPC, cache hoặc rate limiting. | Viết test theo các luồng đang dùng. |
| “Rollback chỉ cần cài lại binary cũ.” | Cấu hình mới, module và phụ thuộc có thể không tương thích ngược. | Lưu và thử cả bộ binary + module + config + image. |

## 10. Bài thực hành đề xuất

Trên **máy thử nghiệm** hoặc **container lab** có Nginx, hoàn thành phiếu quyết định nâng cấp sau:

1. Chạy `nginx -v` và `nginx -V`. Ghi phiên bản, các `--with-...` quan trọng, phiên bản SSL (nếu có) và thư mục cấu hình/module.
2. Tìm nguồn cài đặt bằng thông tin gói hoặc image. Ghi nguồn của bản hiện tại và ứng viên mục tiêu.
3. Chọn ba tính năng quan trọng của dịch vụ, chẳng hạn HTTPS, reverse proxy và WebSocket. Nêu rõ test chấp nhận tương ứng.
4. Kiểm tra module động và các thay đổi cấu hình có thể xảy ra giữa hai phiên bản bằng tài liệu phát hành phù hợp.
5. Dựng staging với bản mục tiêu; chạy `nginx -t`, thực hiện request HTTPS và test backend lỗi. Ghi kết quả và nguyên nhân nếu thất bại.
6. Nêu phương án chuyển lưu lượng, tiêu chí rollback, cách biết binary mới đang chạy và nơi lưu bộ triển khai cũ.

Mẫu bảng ghi nhận:

| Trường | Giá trị cần điền |
| --- | --- |
| Nginx hiện tại / nguồn gói | … |
| Nginx mục tiêu / lý do lựa chọn | … |
| OS, SSL, module cần tương thích | … |
| Directive hoặc default có nguy cơ thay đổi | … |
| Test chức năng bắt buộc | … |
| Kết quả `nginx -t` và test staging | … |
| Ngưỡng 5xx/latency/TLS/WebSocket cho phép | … |
| Phương án triển khai và rollback | … |

### Câu hỏi tự kiểm tra

1. Vì sao gói Nginx của bản phân phối có thể an toàn dù số phiên bản upstream nhìn có vẻ cũ?
2. Hai binary cùng phiên bản Nginx có thể có khả năng HTTP/2 hoặc TLS khác nhau vì những yếu tố nào?
3. Rủi ro gì xảy ra khi giữ nguyên dynamic module sau khi thay binary?
4. Tại sao `nginx -s reload` không chứng minh rằng Nginx đang chạy phiên bản mới?
5. Khi GET /health thành công nhưng WebSocket lỗi sau nâng cấp, bạn sẽ kiểm tra những thành phần nào?
6. Tại sao cấu hình đã sửa để phù hợp phiên bản mới phải được đưa vào kế hoạch rollback?

## 11. Ghi nhớ

- **Chọn phiên bản theo yêu cầu và khả năng tương thích đã xác minh**, không chỉ theo số phiên bản hoặc nhãn stable/mainline.
- **Nguồn đóng gói, thư viện SSL, build flag và module** là một phần của phiên bản thực tế mà hệ thống sử dụng.
- **`nginx -V` + kiểm kê gói/module + release notes** cho biết những gì cần thử; **`nginx -t` + kiểm thử giao thức + quan sát vận hành** cung cấp bằng chứng chấp nhận.
- **Reload cấu hình và thay binary là hai thao tác khác nhau.** Luôn xác minh phiên bản ở tiến trình thực sự phục vụ request.
- Mọi kế hoạch nâng cấp production cần có **bản triển khai cũ có thể phục hồi**, tiêu chí quay lui rõ ràng và phép đo trước/sau triển khai.
