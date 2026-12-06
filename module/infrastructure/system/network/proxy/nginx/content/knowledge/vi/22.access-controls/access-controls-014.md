# Mô-đun WAF, quy trình cập nhật và kiểm tra tương thích

## 1. WAF đứng ở đâu trong kiến trúc Nginx?

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể làm web server, reverse proxy, định tuyến virtual host/location, chuyển request tới upstream, cân bằng tải và kết thúc TLS/HTTPS. Khi Nginx đứng trước ứng dụng web, một mô-đun Web Application Firewall (WAF) có thể kiểm tra HTTP request/response để phát hiện mẫu tấn công và thực thi policy trước khi request tới backend.

Trong cùng hệ thống, Nginx còn có thể phục vụ cache, WebSocket và gRPC, đồng thời áp dụng kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. WAF bổ sung lớp kiểm tra nội dung HTTP trước upstream; mỗi route vẫn cần được cấu hình để các cơ chế bảo vệ phù hợp cùng áp dụng.

WAF tập trung vào ngữ nghĩa của lưu lượng ứng dụng như URI, query string, header, cookie và request body. Nó có thể phát hiện những dấu hiệu như injection, cross-site scripting, traversal hoặc protocol anomaly theo bộ quy tắc đã nạp.

```text
Client
  |
  | HTTPS
  v
NGINX
  |
  +---- TLS termination
  |
  +---- Virtual host / location
  |
  +---- WAF module + rule set
  |         |
  |         +---- Allow / log
  |         |
  |         +---- Block
  |
  v
Application upstream
  |
  v
Database / internal services
```

Nginx không tự trở thành WAF chỉ vì đang làm reverse proxy. Cần một module WAF và một bộ quy tắc phù hợp. Các lựa chọn thường gặp gồm ModSecurity v3 kết hợp connector cho Nginx và OWASP Core Rule Set (CRS), hoặc một giải pháp WAF thương mại được nhà cung cấp hỗ trợ cho phiên bản Nginx đang chạy.

Bài học tập trung vào cách lựa chọn module, nạp module động, kiểm tra tương thích, quản lý ruleset, triển khai theo từng giai đoạn và rollback khi cập nhật gây lỗi.

Sau bài học, người học có thể:

1. Phân biệt WAF với network firewall, reverse proxy, rate limiting và authentication.
2. Mô tả vị trí WAF trong luồng request của Nginx.
3. Nhận biết các thành phần của ModSecurity v3, ModSecurity-nginx connector và OWASP CRS.
4. Kiểm tra phiên bản Nginx, build options, ABI, kiến trúc và dependency trước khi nạp module.
5. Cấu hình dynamic module ở main context và bật WAF trong HTTP location.
6. Triển khai DetectionOnly trước khi chuyển sang blocking mode.
7. Cập nhật ruleset theo phiên bản đã pin, kiểm thử false positive và false negative.
8. Thiết kế quy trình staging, canary, monitoring và rollback.
9. Đọc audit log mà không làm lộ dữ liệu nhạy cảm.
10. Kiểm thử WAF bằng request bình thường và payload mô phỏng trong môi trường lab.

## 2. WAF giải quyết vấn đề gì?

### 2.1. WAF kiểm tra HTTP ở tầng ứng dụng

Network firewall thường lọc kết nối theo địa chỉ IP, port, protocol và trạng thái kết nối. WAF có thể phân tích nội dung HTTP sau khi Nginx giải mã TLS, ví dụ:

- URI path và query string.
- HTTP method.
- Header và cookie.
- Request body theo Content-Type.
- Kích thước và cấu trúc request.
- Mẫu dữ liệu có dấu hiệu injection hoặc khai thác lỗ hổng.
- Một số bất thường trong protocol hoặc encoding.

WAF có thể chặn một request chứa chuỗi hoặc cấu trúc khớp rule. Tuy nhiên, WAF không thể đảm bảo ứng dụng không còn lỗ hổng. Logic nghiệp vụ, quyền truy cập object, validation dữ liệu và bản vá ứng dụng vẫn thuộc trách nhiệm của hệ thống phía sau.

### 2.2. Phân biệt WAF với các lớp bảo vệ khác

| Lớp | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Network firewall | Ai được kết nối tới IP/port? | Chỉ cho phép load balancer vào port 443 |
| Reverse proxy | Request được định tuyến tới đâu? | Chọn virtual host và upstream |
| WAF | HTTP request có vi phạm rule bảo mật không? | Phát hiện XSS hoặc SQL injection pattern |
| Authentication | Caller là ai? | Xác minh session hoặc bearer token |
| Authorization | Caller được làm gì? | Kiểm tra role, tenant và quyền trên object |
| Rate limiting | Tần suất request có vượt ngưỡng không? | Giới hạn request theo IP hoặc key |
| Application validation | Dữ liệu có hợp lệ theo nghiệp vụ không? | Kiểm tra amount, ownership và trạng thái đơn hàng |

Các lớp này bổ sung cho nhau. Một request vượt qua WAF vẫn có thể không được xác thực hoặc không được phép thực hiện hành động.

### 2.3. WAF có thể phát hiện gì?

Tùy ruleset và cấu hình, WAF có thể phát hiện:

- SQL injection patterns.
- Cross-site scripting patterns.
- Local/remote file inclusion patterns.
- Path traversal.
- Protocol violations và malformed request.
- Scanner hoặc automation có dấu hiệu bất thường.
- Một số payload liên quan tới command injection hoặc deserialization.

Rule thường dựa trên pattern và ngữ cảnh, không phải hiểu đầy đủ ý nghĩa của mọi request. Một chuỗi hợp lệ trong ứng dụng có thể trùng với pattern tấn công và gây false positive.

### 2.4. WAF có giới hạn gì?

- Không phát hiện được mọi biến thể tấn công hoặc zero-day.
- Có thể bị bypass bởi encoding, parser khác nhau hoặc logic ứng dụng.
- Có thể chặn request hợp lệ nếu rule quá rộng.
- Không thay thế bản vá framework, database hoặc application.
- Không tự quyết định quyền truy cập của user vào từng record.
- Có thể tăng CPU, memory và latency khi kiểm tra body hoặc chạy nhiều rule.
- Không tự bảo vệ traffic đi vòng qua Nginx tới backend.

WAF chỉ có hiệu quả nếu mọi đường truy cập cần bảo vệ đều đi qua gateway và ruleset được duy trì đúng cách.

## 3. Các thành phần của WAF với Nginx

### 3.1. Nginx và dynamic module

Nginx có thể nạp module tĩnh khi build hoặc module động lúc khởi động. Dynamic module giúp đóng gói chức năng bổ sung thành file riêng, nhưng module phải tương thích với binary Nginx.

Một dynamic module thường được nạp bằng chỉ thị:

```nginx
load_module modules/ngx_http_modsecurity_module.so;
```

Chỉ thị load_module nằm trong **main context**, bên ngoài events và http. Đường dẫn tương đối được tính theo prefix của Nginx; trong production nên dùng đúng module path mà package/build cung cấp.

### 3.2. ModSecurity engine

ModSecurity là engine WAF. Phiên bản v3 được phát triển thành thư viện libmodsecurity, có thể được tích hợp vào Nginx qua connector.

Engine chịu trách nhiệm:

- Parse request và các thành phần HTTP được hỗ trợ.
- Thực thi rule.
- Tạo transaction và anomaly score.
- Ghi audit log theo policy.
- Đưa ra kết quả phát hiện/chặn theo chế độ cấu hình.

Nginx connector chuyển dữ liệu request/response giữa Nginx và ModSecurity engine.

### 3.3. ModSecurity-nginx connector

Connector **ModSecurity-nginx** là module tích hợp engine ModSecurity v3 với Nginx. Sau khi build và nạp module, cấu hình có thể dùng các chỉ thị:

```nginx
modsecurity on;
modsecurity_rules_file /etc/nginx/modsec/main.conf;
```

- **modsecurity on** bật xử lý WAF ở context được chọn.
- **modsecurity_rules_file** nạp file cấu hình/rules của ModSecurity.

Connector và engine phải được build/cài theo ma trận tương thích. Không chỉ kiểm tra phiên bản Nginx; cần kiểm tra phiên bản connector, libmodsecurity, compiler/runtime dependencies và ruleset.

### 3.4. OWASP Core Rule Set

OWASP CRS là một bộ rule tổng quát cho các ứng dụng web. CRS thường được dùng với ModSecurity để phát hiện các nhóm tấn công phổ biến.

CRS có cấu hình setup và thư mục rule. Quy trình nạp thường gồm:

1. File cấu hình ModSecurity engine.
2. File CRS setup để chọn mức paranoia, anomaly thresholds và tùy chọn.
3. File exclusion rules cần thiết.
4. Các rule của CRS.

Thứ tự include quan trọng. Exclusion cần được đặt ở vị trí phù hợp với loại exclusion và hướng dẫn của phiên bản CRS đang dùng.

### 3.5. Giải pháp WAF thương mại

Một số nền tảng cung cấp WAF riêng cho Nginx với bộ policy, signature, dashboard và support matrix do vendor quản lý. Ví dụ NGINX App Protect WAF có cách cài đặt và vòng đời riêng.

Không trộn package, module hoặc policy của các sản phẩm khác nhau nếu chưa có hướng dẫn tương thích. Luôn theo tài liệu vendor cho đúng Nginx version, OS, architecture và release.

## 4. Kiểm tra tương thích trước khi cài module

### 4.1. Thu thập thông tin Nginx đang chạy

Trước khi thay đổi, ghi lại:

```bash
nginx -v
nginx -V 2>&1
nginx -t
nginx -T
```

- **nginx -v**: phiên bản Nginx.
- **nginx -V**: phiên bản, compiler và configure arguments.
- **nginx -t**: kiểm tra cấu hình và việc nạp module.
- **nginx -T**: in cấu hình sau khi include.

Kết quả nginx -T có thể chứa đường dẫn nội bộ, hostname và thông tin cấu hình nhạy cảm; kiểm duyệt trước khi chia sẻ.

### 4.2. Kiểm tra module path và package

Tùy bản phân phối, dynamic module có thể nằm trong:

- /usr/lib/nginx/modules/
- /usr/lib64/nginx/modules/
- /etc/nginx/modules/
- Một thư mục modules dưới Nginx prefix.

Không đoán đường dẫn. Kiểm tra package manager, configure arguments và tài liệu của package đang cài.

Ví dụ trên Debian/Ubuntu có thể xem package:

```bash
dpkg -l | grep -E 'nginx|modsecurity'
```

Trên hệ thống RPM:

```bash
rpm -qa | grep -E 'nginx|modsecurity'
```

Dùng đúng lệnh theo hệ điều hành. Không cài đồng thời package Nginx từ nhiều repository nếu chưa hiểu chúng có cùng build provenance hay không.

### 4.3. Kiểm tra phiên bản và ABI

Dynamic module phụ thuộc vào Nginx build. Các yếu tố cần đối chiếu:

| Yếu tố | Vì sao quan trọng |
| --- | --- |
| Nginx version | API/module ABI có thể thay đổi giữa release |
| Configure arguments | Một số build option ảnh hưởng module interfaces |
| Architecture | Module phải đúng kiến trúc CPU và binary format |
| Compiler/runtime | Module có thể phụ thuộc ABI của compiler hoặc thư viện |
| Dynamic module compatibility | Cần build theo option tương thích mà Nginx hỗ trợ |
| Connector version | Phải tương thích với Nginx API và ModSecurity engine |
| libmodsecurity version | Connector cần đúng API và dependency |
| OS/package source | Package từ các repository khác nhau có thể không tương thích |

Tùy chọn **--with-compat** giúp hỗ trợ tương thích dynamic module giữa một số build configuration, nhưng không phải cam kết module có thể dùng với mọi phiên bản Nginx hoặc mọi binary. Cách an toàn là build module theo đúng Nginx source version và configure arguments của binary đích, hoặc cài package module do cùng repository/vendor cung cấp.

### 4.4. Kiểm tra module file

Trước khi nạp:

```bash
file /usr/lib/nginx/modules/ngx_http_modsecurity_module.so
ldd /usr/lib/nginx/modules/ngx_http_modsecurity_module.so
```

Điều chỉnh path theo máy thật. Kiểm tra:

- File tồn tại và có quyền đọc.
- Kiến trúc file khớp binary Nginx.
- Các shared library dependency đều được tìm thấy.
- Module được build từ source/package tương thích.
- File module không bị thay thế bởi một bản build không rõ nguồn gốc.

Nếu ldd báo missing library, cài đúng dependency từ nguồn tin cậy hoặc sửa runtime library path theo tài liệu package. Không tải một file .so bất kỳ từ internet rồi nạp vào Nginx production.

### 4.5. Kiểm tra Nginx build options

Với connector tự build, cần có source tương ứng và cấu hình build phù hợp. Quy trình tổng quát:

```text
Nginx binary đang chạy
       |
       +--> ghi nhận version và configure arguments
       |
       v
Tải đúng Nginx source version
       |
       v
Chuẩn bị ModSecurity v3 và connector source
       |
       v
Configure với --with-compat và các build options phù hợp
       |
       v
Build dynamic module
       |
       v
Đối chiếu module binary/dependencies
       |
       v
Nạp ở môi trường staging và chạy nginx -t
```

Ví dụ lệnh build mang tính minh họa:

```bash
./configure --with-compat --add-dynamic-module=/src/ModSecurity-nginx
make modules
```

Trong thực tế, phải đưa vào các configure arguments cần thiết để khớp Nginx binary đích. Chỉ dùng hai tham số minh họa trên không bảo đảm module build ra tương thích với một Nginx package bất kỳ.

### 4.6. Dấu hiệu không tương thích

| Triệu chứng | Nguyên nhân có thể |
| --- | --- |
| unknown directive load_module | Nginx build hoặc config context không hỗ trợ dynamic module |
| cannot open shared object file | Sai module path hoặc file không tồn tại |
| module is not binary compatible | Module được build cho Nginx ABI/build khác |
| undefined symbol | Module hoặc thư viện dependency không tương thích |
| error while loading shared libraries | Thiếu runtime library |
| nginx -t thành công nhưng WAF không chặn | WAF chưa bật ở location, ruleset không được nạp hoặc đang DetectionOnly |
| Nginx khởi động nhưng request tăng latency mạnh | Rule set quá nặng, body inspection hoặc logging gây overhead |

Không xử lý lỗi binary compatibility bằng cách tắt kiểm tra hoặc ép nạp module. Build/cài lại module đúng target.

## 5. Nạp dynamic WAF module vào Nginx

### 5.1. load_module ở main context

Ví dụ:

```nginx
load_module modules/ngx_http_modsecurity_module.so;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration
}
```

load_module phải nằm ở cấp cao nhất của cấu hình, trước events/http. Không đặt trong server hoặc location.

Đường dẫn module trong ví dụ là tương đối. Với package cụ thể, có thể cần đường dẫn tuyệt đối như:

```nginx
load_module /usr/lib/nginx/modules/ngx_http_modsecurity_module.so;
```

Chỉ dùng path đã xác minh tồn tại trên host.

### 5.2. Cấu hình ModSecurity rules file

Tạo file cấu hình tổng, ví dụ /etc/nginx/modsec/main.conf:

```apache
Include /etc/nginx/modsec/modsecurity.conf
Include /etc/nginx/modsec/crs/crs-setup.conf
Include /etc/nginx/modsec/crs/rules/*.conf
```

Đường dẫn phụ thuộc package và cách cài CRS. Kiểm tra thư mục thực tế và thứ tự include theo tài liệu của release đang dùng.

File modsecurity.conf thường chứa engine mode, body inspection, audit logging và giới hạn request body. CRS setup chứa các tham số của bộ rule; rule files thực thi phát hiện.

### 5.3. Bật WAF cho location

```nginx
server {
    listen 8080;
    server_name app.lab.test;

    location / {
        modsecurity on;
        modsecurity_rules_file /etc/nginx/modsec/main.conf;

        proxy_pass http://app_backend;
    }
}
```

Có thể đặt modsecurity ở http/server/location context theo hỗ trợ của connector. Đặt tại server hoặc location giúp xác định rõ phạm vi request được kiểm tra.

Nếu có location đặc biệt bypass WAF, ghi rõ lý do, phạm vi hẹp và test bảo đảm không vô tình mở một route nhạy cảm.

### 5.4. Bật WAF cho toàn bộ virtual host

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    modsecurity on;
    modsecurity_rules_file /etc/nginx/modsec/main.conf;

    location / {
        proxy_pass http://app_backend;
    }

    location /healthz {
        proxy_pass http://health_backend;
    }
}
```

Nếu WAF đặt ở server context, route healthz cũng chịu inspection trừ khi có cấu hình ghi đè. Đừng tắt WAF cho health endpoint theo thói quen; hãy xác định endpoint có thực sự cần public và có thể được giữ tối giản hay không.

### 5.5. Phạm vi kiểm tra request và response

WAF có thể kiểm tra request body và một số response data tùy engine/connector/config. Kiểm tra response có thể làm tăng CPU/memory và tạo nguy cơ ghi log dữ liệu nhạy cảm.

Không bật response body inspection rộng nếu chưa xác định mục tiêu. Với nhiều ứng dụng, request inspection và response headers là điểm khởi đầu phù hợp hơn; điều chỉnh theo threat model và tài liệu connector.

## 6. DetectionOnly và blocking mode

### 6.1. Bắt đầu bằng DetectionOnly

ModSecurity hỗ trợ các chế độ thường dùng:

- **Off**: không thực thi rule.
- **DetectionOnly**: phát hiện và ghi log nhưng không chặn theo quyết định WAF.
- **On**: thực thi rule và có thể chặn request theo disruptive action.

Bắt đầu ở DetectionOnly giúp quan sát traffic thật, phát hiện false positive và điều chỉnh exclusion trước khi bật blocking.

Ví dụ trong modsecurity.conf:

```apache
SecRuleEngine DetectionOnly
```

Trong giai đoạn này, request có thể vẫn tới backend dù audit log ghi nhận rule match. Không dùng DetectionOnly như trạng thái bảo vệ hoàn chỉnh.

### 6.2. Chuyển sang On sau khi tuning

Khi đã kiểm thử và xử lý false positive, chuyển:

```apache
SecRuleEngine On
```

Sau đó chạy lại test suite và theo dõi block rate, application errors, latency và audit logs.

Không chuyển thẳng từ DetectionOnly sang On trên toàn bộ production mà không có staging hoặc canary. Một rule mới có thể chặn request hợp lệ mà chưa được nhìn thấy trong test cơ bản.

### 6.3. Anomaly scoring của CRS

CRS thường sử dụng anomaly scoring: nhiều rule match đóng góp điểm vào inbound/outbound score. Khi score vượt threshold trong cấu hình, request có thể bị chặn.

Các yếu tố quan trọng:

- Paranoia level.
- Inbound anomaly score threshold.
- Outbound anomaly score threshold.
- Rule exclusions.
- Các rule được bật/tắt theo ứng dụng.

Paranoia level cao hơn có thể phát hiện nhiều pattern hơn nhưng thường tăng false positive và chi phí xử lý. Chọn mức phù hợp bằng dữ liệu test, không chỉ chọn giá trị cao nhất.

### 6.4. False positive và false negative

- **False positive**: request hợp lệ bị rule đánh dấu là tấn công.
- **False negative**: request độc hại không bị rule phát hiện.

Ví dụ một trường tìm kiếm hợp lệ chứa ký tự giống SQL có thể kích hoạt rule SQLi. Ngược lại, một payload được encode hoặc biến đổi có thể không khớp rule dự kiến.

WAF tuning là quá trình cân bằng khả năng phát hiện và tính sẵn sàng của ứng dụng. Không giải quyết false positive bằng cách tắt toàn bộ WAF.

## 7. Quản lý false positive và ngoại lệ rule

### 7.1. Điều tra trước khi tạo exclusion

Khi audit log ghi rule match:

1. Ghi request ID, URI, method và thời điểm.
2. Xác định rule ID, message, severity và anomaly score.
3. Kiểm tra request có thực sự hợp lệ theo nghiệp vụ.
4. Xác định parameter/header/cookie nào kích hoạt rule.
5. Tạo test tái hiện.
6. Chọn exclusion hẹp nhất có thể.
7. Chạy lại positive và negative tests.

Không thêm ngoại lệ chỉ vì một request bị chặn. Có thể request đó là dấu hiệu tấn công thật.

### 7.2. Ưu tiên exclusion theo target

Khi rule false positive do một parameter cụ thể, ưu tiên loại trừ target đó trong phạm vi route phù hợp thay vì xóa toàn bộ rule.

Ví dụ về cách tiếp cận:

- Chỉ áp dụng cho URI cần thiết.
- Chỉ bỏ qua một argument cụ thể.
- Giữ nguyên kiểm tra các argument khác.
- Ghi chú ticket/lý do và người phê duyệt.
- Có test bảo đảm exclusion không tạo bypass rộng.

Cú pháp exclusion phụ thuộc ModSecurity/CRS version. Dùng đúng tài liệu của release đang cài và quản lý file exclusion riêng để dễ review.

### 7.3. Tránh tắt rule toàn cục

Các kiểu xử lý rủi ro:

- Xóa rule khỏi toàn bộ CRS.
- Tắt cả nhóm SQLi/XSS chỉ vì một field hợp lệ.
- Tắt WAF cho toàn bộ API.
- Bỏ qua mọi request có cookie hoặc query string.
- Tăng anomaly threshold quá cao để không còn request bị chặn.

Những thay đổi này có thể làm giảm đáng kể hiệu quả bảo vệ. Nếu một rule thật sự không phù hợp, ghi rõ lý do, phạm vi và đánh giá rủi ro còn lại.

### 7.4. Version control cho policy

Quản lý các file sau trong repository hoặc hệ thống quản lý cấu hình:

- ModSecurity base config.
- CRS setup config.
- Exclusion rules.
- Danh sách module/version.
- Hash của artifact hoặc package.
- Test cases và expected result.
- Release notes và rollback instructions.

Không chỉnh trực tiếp vendor CRS rule files nếu có thể dùng file override/exclusion riêng. Khi update CRS, diff của vendor rules cần được giữ để review.

## 8. Quy trình cập nhật WAF module và ruleset

### 8.1. Tách hai loại cập nhật

Có ít nhất hai luồng thay đổi:

1. **Module/engine update**: Nginx connector, libmodsecurity hoặc WAF vendor module.
2. **Ruleset update**: OWASP CRS, custom rules, policy và exclusions.

Hai loại thay đổi có phạm vi tương thích và rủi ro khác nhau. Không gộp module binary upgrade và rule policy upgrade vào một lần triển khai nếu chưa có lý do rõ ràng.

### 8.2. Quy trình cập nhật module

1. Ghi nhận Nginx version, build arguments, OS, architecture và dependency.
2. Đọc compatibility matrix/release notes của connector hoặc vendor.
3. Chọn đúng package/module build.
4. Lưu artifact hiện tại, checksum và package version.
5. Build/cài module ở staging.
6. Nạp module và chạy nginx -t.
7. Kiểm thử request bình thường, WAF detection và blocking.
8. Đo CPU, memory, latency và error rate.
9. Canary một phần traffic hoặc một instance.
10. Rollout dần; giữ artifact cũ và quy trình rollback.

### 8.3. Quy trình cập nhật CRS

1. Pin phiên bản CRS mới thay vì lấy branch không cố định.
2. Đọc release notes và breaking changes.
3. Diff rules, setup defaults và exclusions.
4. Cập nhật CRS trong staging.
5. Chạy DetectionOnly trên traffic đại diện.
6. Phân tích false positive và điều chỉnh exclusion hẹp.
7. Chạy positive/negative security tests.
8. Chuyển blocking ở staging.
9. Canary production và theo dõi block rate.
10. Rollout toàn bộ sau khi đạt tiêu chí.

### 8.4. Thứ tự include và upgrade

Một file tổng quát có thể gồm:

```apache
Include /etc/nginx/modsec/modsecurity.conf
Include /etc/nginx/modsec/crs/crs-setup.conf
Include /etc/nginx/modsec/custom-exclusions-before.conf
Include /etc/nginx/modsec/crs/rules/*.conf
Include /etc/nginx/modsec/custom-exclusions-after.conf
```

Đây là sơ đồ tổ chức minh họa. Tên file và vị trí exclusion phải theo đúng hướng dẫn của CRS version. Một số exclusion phải được nạp trước rule set để thay đổi target; loại khác có thể cần nạp sau. Không sao chép thứ tự này máy móc nếu tài liệu CRS yêu cầu khác.

### 8.5. Pin phiên bản và kiểm tra nguồn

Không dùng URL tải bản latest không cố định trong quy trình production. Ghi nhận:

- Release/tag cụ thể.
- Nguồn phát hành chính thức.
- Checksum hoặc signature nếu vendor cung cấp.
- Version của Nginx connector.
- Version của libmodsecurity.
- Version CRS.
- Ngày triển khai và người phê duyệt.

Package manager hoặc artifact repository nội bộ giúp tái tạo chính xác bản đã triển khai và rollback.

## 9. Kiểm tra tương thích toàn bộ stack

### 9.1. Compatibility matrix

Trước khi update, lập bảng:

| Thành phần | Giá trị cần ghi nhận | Kiểm tra |
| --- | --- | --- |
| Nginx | Version, package source, configure args | nginx -V |
| OS | Distribution, release, architecture | OS package metadata |
| Connector | Version/tag và build options | Release notes/build metadata |
| ModSecurity engine | libmodsecurity version | Package metadata hoặc version output |
| Runtime libraries | Shared dependencies | ldd/module package dependencies |
| CRS | Release/tag | CRS changelog/version |
| Custom rules | Commit/version | Git/release artifact |
| TLS/OpenSSL | Version và build linkage nếu liên quan | nginx -V/package metadata |
| Deployment | systemd/container/orchestrator | Runbook thực tế |

Một module có thể load được nhưng ruleset hoặc engine vẫn không tương thích về directive hoặc behavior. Vì vậy kiểm tra không dừng ở nginx -t.

### 9.2. Kiểm tra sau khi nạp module

Chạy:

```bash
nginx -t
nginx -T
nginx -V 2>&1
```

Sau đó:

- Xem error log lúc Nginx start/reload.
- Xác nhận WAF module đã được load.
- Xác nhận location mục tiêu có modsecurity on.
- Xác nhận rules file được đọc.
- Gửi request benign và request test.
- Xác nhận audit log ghi rule match.
- Xác nhận mode DetectionOnly hay On đúng như dự kiến.

### 9.3. Kiểm tra compatibility bằng test matrix

| Test | DetectionOnly | Blocking mode |
| --- | --- | --- |
| Request bình thường | Cho qua, không có rule match bất thường | Cho qua |
| Payload test khớp rule | Ghi audit, thường vẫn cho qua | Bị chặn theo rule/action |
| Request có ký tự đặc biệt hợp lệ | Ghi nhận nếu match rule | Chỉ cho qua khi policy/exclusion đúng |
| Body lớn trong giới hạn | Xử lý theo cấu hình | Xử lý theo cấu hình |
| Body vượt giới hạn | Theo engine/body limit policy | Theo engine/body limit policy |
| URI encoding | Parse theo connector/engine | Parse và quyết định theo rule |
| Multipart upload | Kiểm tra parser và giới hạn | Kiểm tra parser và giới hạn |
| API JSON | Kiểm tra Content-Type/body parser | Kiểm tra Content-Type/body parser |

Không chỉ kiểm thử một payload XSS/SQLi. Ứng dụng thực tế có JSON, multipart, file upload, Unicode, URL encoding và API methods khác nhau.

### 9.4. Kiểm tra hiệu năng

WAF có thể thêm CPU và latency. Đo ít nhất:

- Request per second.
- p50/p95/p99 latency.
- CPU theo Nginx worker.
- Memory usage.
- Audit log throughput và disk usage.
- Tỷ lệ request bị block.
- Error rate của upstream.
- Body size distribution.

Đo cùng workload trước/sau khi update. Nếu latency tăng mạnh, xác định rule group, body inspection, logging hoặc parser nào tạo chi phí trước khi thay policy.

## 10. Audit logging và bảo vệ dữ liệu

### 10.1. Audit log giúp điều tra rule match

ModSecurity có thể ghi audit log để lưu thông tin transaction và rule match. Ví dụ cấu hình tổng quát:

```apache
SecAuditEngine RelevantOnly
SecAuditLog /var/log/modsecurity/audit.log
SecAuditLogParts ABIJDEFHZ
```

Các directive và audit log parts được hỗ trợ tùy phiên bản engine. Kiểm tra tài liệu đúng version trước khi triển khai.

### 10.2. Audit log có thể chứa dữ liệu nhạy cảm

Request có thể chứa:

- Authorization header.
- Session cookie.
- Personal data.
- Query parameters.
- JSON body.
- File upload metadata hoặc nội dung.

Cấu hình audit parts và redaction phù hợp để tránh lưu token/password hoặc dữ liệu không cần thiết. Bảo vệ file log bằng quyền filesystem, retention, encryption và access policy. Không gửi audit log nguyên bản vào kênh công khai.

### 10.3. Theo dõi metric

Nên theo dõi:

- Tổng request đã qua WAF.
- Số request có rule match.
- Số request bị block.
- Top rule ID và URI.
- False positive reports.
- WAF processing latency.
- Audit log disk usage.
- Module/ruleset version đang chạy.
- Số request lỗi do body/parser limit.

Tăng đột biến block rate sau update có thể là dấu hiệu attack campaign hoặc false positive mới. Đối chiếu traffic, release time và rule IDs trước khi rollback.

## 11. Rollback khi cập nhật gây sự cố

### 11.1. Chuẩn bị trước deploy

Lưu:

- Nginx binary/package version.
- Module .so hoặc package module hiện tại.
- libmodsecurity package/version.
- CRS release và custom config.
- File checksum.
- Bản cấu hình Nginx đã kiểm thử.
- Kết quả nginx -t và test suite.
- Quy trình reload/restart theo môi trường.

Không chỉ backup file config. Nếu module binary mới không tương thích, rollback cũng cần khôi phục đúng binary và dependency.

### 11.2. Rollback module

Nếu module mới không load:

1. Dừng rollout.
2. Khôi phục module/package đã biết hoạt động.
3. Khôi phục dependency nếu bản mới thay đổi.
4. Chạy nginx -t.
5. Reload/restart theo runbook.
6. Kiểm tra module cũ được load và traffic phục hồi.
7. Ghi nhận log và nguyên nhân.

### 11.3. Rollback ruleset

Nếu ruleset mới chặn nhầm traffic:

1. Chuyển về release CRS đã pin trước đó hoặc bản policy đã lưu.
2. Khôi phục exclusion/config trước update.
3. Chạy nginx -t và test suite.
4. Triển khai theo canary.
5. Theo dõi block rate, application errors và latency.
6. Tạo issue để phân tích rule gây false positive trước lần thử tiếp.

Không xóa audit log của lần deploy lỗi; giữ bằng chứng theo retention policy để điều tra.

### 11.4. Degraded mode

Nếu WAF engine không thể hoạt động, quyết định tắt WAF tạm thời là quyết định bảo mật có tác động lớn. Cần:

- Người chịu trách nhiệm phê duyệt.
- Phạm vi route/instance cụ thể.
- Thời hạn rõ ràng.
- Biện pháp bù như hạn chế ingress, rate limit hoặc disable route rủi ro.
- Alert và audit.
- Thời điểm bật lại WAF.

Không để WAF bị tắt vô thời hạn chỉ vì một lần update thất bại.

## 12. Lab: kiểm thử ModSecurity và CRS trước backend

Lab dùng Nginx, ModSecurity v3 connector, OWASP CRS, Node.js và curl trên Linux. Phần cài package/module phụ thuộc distribution; lab giả định module và CRS đã được cài đúng tương thích. Tất cả listener bind loopback.

### 12.1. Sơ đồ và cổng

```text
curl
 |
 v
NGINX 127.0.0.1:18085
 |
 +---- ModSecurity connector
 |         |
 |         +---- ModSecurity engine + OWASP CRS
 |
 v
Node.js backend 127.0.0.1:3206
```

| Thành phần | Địa chỉ |
| --- | --- |
| Nginx | 127.0.0.1:18085 |
| Backend Node.js | 127.0.0.1:3206 |
| WAF config | /etc/nginx/modsec/main.conf |
| Audit log | /var/log/modsecurity/audit.log |
| Host test | waf.lab.test |

### 12.2. Kiểm tra module và CRS

Kiểm tra Nginx:

```bash
nginx -V 2>&1
nginx -t
```

Xác nhận module file tồn tại tại path mà load_module sử dụng và dependency không thiếu. Xác nhận các file ModSecurity config và CRS tồn tại.

Không tiếp tục lab nếu module không tương thích hoặc nginx -t báo lỗi. Trước hết sửa package/build theo compatibility matrix.

### 12.3. Cấu hình ModSecurity ở DetectionOnly

Trong file /etc/nginx/modsec/modsecurity.conf, đặt:

```apache
SecRuleEngine DetectionOnly
SecRequestBodyAccess On
SecResponseBodyAccess Off

SecAuditEngine RelevantOnly
SecAuditLog /var/log/modsecurity/audit.log
SecAuditLogParts ABIJDEFHZ
```

Đây là cấu hình minh họa. Giữ các giới hạn body, redaction và tùy chọn parser phù hợp với version engine và ứng dụng. Tạo thư mục log, cấp quyền ghi cho worker/user phù hợp và bảo vệ log.

Tạo file tổng /etc/nginx/modsec/main.conf:

```apache
Include /etc/nginx/modsec/modsecurity.conf
Include /etc/nginx/modsec/crs/crs-setup.conf
Include /etc/nginx/modsec/crs/rules/*.conf
```

Điều chỉnh đường dẫn theo package CRS. Nếu có custom exclusions, nạp theo thứ tự mà tài liệu CRS release yêu cầu.

### 12.4. Tạo backend Node.js

Tạo file app.js:

```javascript
const http = require("node:http");

let requests = 0;

const server = http.createServer((req, res) => {
  requests += 1;

  const url = new URL(req.url, "http://127.0.0.1");

  res.writeHead(200, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store"
  });

  res.end(JSON.stringify({
    backendRequests: requests,
    path: url.pathname,
    query: Object.fromEntries(url.searchParams.entries())
  }) + "\n");
});

server.listen(3206, "127.0.0.1", () => {
  console.log("WAF lab backend listening on 127.0.0.1:3206");
});
```

Chạy:

```bash
node app.js
```

Backend chỉ bind loopback. Không expose cổng 3206 ra mạng ngoài trong lab.

### 12.5. Cấu hình Nginx

Ở main context, nạp module:

```nginx
load_module modules/ngx_http_modsecurity_module.so;
```

Trong HTTP context, khai báo upstream và server:

```nginx
upstream waf_lab_backend {
    server 127.0.0.1:3206;
}

server {
    listen 127.0.0.1:18085;
    server_name waf.lab.test;

    location / {
        modsecurity on;
        modsecurity_rules_file /etc/nginx/modsec/main.conf;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_pass http://waf_lab_backend;
    }
}
```

Nếu load_module đã được khai báo ở file chính, không khai báo lặp lại. Nếu file được include bên trong http context, chỉ đặt upstream/server trong file đó; load_module vẫn phải nằm ở main context.

### 12.6. Kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

Chỉ reload khi nginx -t thành công. Xác nhận listener Nginx ở 127.0.0.1:18085 và backend ở 127.0.0.1:3206.

### 12.7. Request bình thường

```bash
curl --noproxy '*' -i \
  --resolve 'waf.lab.test:18085:127.0.0.1' \
  'http://waf.lab.test:18085/search?q=nginx'
```

Kỳ vọng HTTP 200 và backend trả JSON. Đây là baseline để xác nhận reverse proxy và backend hoạt động.

### 12.8. Payload mô phỏng XSS trong DetectionOnly

Gửi một chuỗi test vô hại trong môi trường lab:

```bash
curl --noproxy '*' -i \
  --resolve 'waf.lab.test:18085:127.0.0.1' \
  'http://waf.lab.test:18085/search?q=%3Cscript%3Ealert%281%29%3C%2Fscript%3E'
```

Trong DetectionOnly, request thường vẫn tới backend nhưng audit log có thể ghi rule match. Kết quả cụ thể phụ thuộc CRS version, parser và rule configuration.

Đọc audit log:

```bash
sudo tail -n 100 /var/log/modsecurity/audit.log
```

Tìm transaction ID, rule ID, message và anomaly score. Không chia sẻ log nguyên bản nếu nó chứa dữ liệu nhạy cảm.

### 12.9. Chuyển sang blocking mode trong lab

Sau khi xác nhận module, ruleset và log hoạt động, đổi:

```apache
SecRuleEngine DetectionOnly
```

thành:

```apache
SecRuleEngine On
```

Chạy nginx -t rồi reload. Gửi lại request test ở bước 12.8.

Kỳ vọng request bị chặn nếu rule match có disruptive action và anomaly score vượt threshold của CRS. Response status thường là 403, nhưng cần xác nhận theo cấu hình và rule version.

Gửi lại request bình thường ở bước 12.7; request phải tiếp tục được phép.

### 12.10. Quan sát false positive

Thử một chuỗi nghiệp vụ hợp lệ có ký tự đặc biệt mà ứng dụng thực sự cần. Nếu CRS match:

1. Xác định rule ID trong audit log.
2. Kiểm tra input và route.
3. Xác nhận request hợp lệ bằng nghiệp vụ.
4. Thử exclusion hẹp trong staging.
5. Chạy lại test payload độc hại để bảo đảm rule vẫn bảo vệ các target khác.

Không tắt toàn bộ nhóm rule chỉ để làm một request qua được.

### 12.11. Kiểm tra backend không nhận request bị block

Backend trả trường backendRequests tăng mỗi khi nhận request. So sánh:

- Request bình thường: backendRequests tăng.
- Request bị WAF block: backendRequests không tăng.
- Request ở DetectionOnly: backendRequests thường tăng dù audit log có rule match.

Điều này giúp phân biệt detection với blocking và xác nhận WAF chạy trước backend.

### 12.12. Mô phỏng rollback ruleset

Trong staging, lưu bản main.conf và CRS release hiện tại trước khi update. Khi bản mới tạo false positive:

- Khôi phục CRS release đã pin trước đó.
- Khôi phục exclusion/config tương ứng.
- Chạy nginx -t.
- Chạy lại request bình thường và payload test.
- Kiểm tra audit log và backendRequests.

Không thực hiện rollback bằng cách xóa ngẫu nhiên thư mục CRS đang được Nginx sử dụng.

## 13. Checklist cập nhật WAF trong production

### Trước khi cập nhật

- Ghi lại Nginx version và configure arguments.
- Ghi lại connector, engine, CRS và OS package version.
- Xác nhận compatibility matrix.
- Pin artifact và checksum.
- Backup module, ruleset, config và exclusions.
- Có staging environment và test suite.
- Chọn DetectionOnly/canary plan.
- Định nghĩa ngưỡng rollback.

### Trong khi cập nhật

- Nạp module trong staging.
- Chạy nginx -t và kiểm tra dependency.
- Kiểm tra ruleset include và thứ tự rule.
- Chạy benign, positive và negative test.
- Đo latency, CPU, memory và log volume.
- Tuning false positive bằng exclusion hẹp.
- Canary theo instance/traffic slice.
- Theo dõi block rate và application error.

### Sau khi cập nhật

- Xác nhận module/ruleset version đang chạy.
- Kiểm tra audit log và metric.
- Xác nhận route cần bảo vệ không bị bypass.
- Kiểm tra backend không nhận request đã bị block.
- Lưu release record và test evidence.
- Giữ artifact cũ cho rollback.
- Lên lịch rà soát exclusion và update tiếp theo.

## 14. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nginx báo module binary incompatible | Module build cho Nginx version/build khác | nginx -V, module build metadata |
| Nginx báo unknown directive modsecurity | Connector chưa được load hoặc build thiếu module | load_module, nginx -V, nginx -t |
| Nginx không đọc được .so | Sai path hoặc permission | file, ldd, filesystem permissions |
| Nginx không khởi động sau update | Missing shared library hoặc undefined symbol | error log, ldd, package versions |
| Request không bị WAF kiểm tra | modsecurity off, rules file sai hoặc location không áp dụng | nginx -T, audit log |
| DetectionOnly ghi log nhưng không block | Đây là behavior đúng của mode | SecRuleEngine |
| Request hợp lệ bị 403 | False positive hoặc threshold/paranoia quá nghiêm | Rule ID, audit log, CRS config |
| Payload test không bị phát hiện | Rule không được include, parser sai hoặc test không khớp rule | CRS include, content type, audit log |
| CPU tăng mạnh sau update | Nhiều rule, body inspection hoặc logging nặng | CPU, latency, rule match, body size |
| Audit log không ghi | Audit engine/path/permission sai | SecAuditEngine, directory permissions |
| Disk log tăng nhanh | Audit parts quá rộng hoặc traffic lớn | Log volume, retention, redaction |
| Update CRS làm nhiều request bị block | Rule mới, threshold hoặc exclusion không phù hợp | Diff release, block rate, rule IDs |
| WAF bypass qua một location | Location đó không bật WAF hoặc có modsecurity off | nginx -T, route coverage |
| Staging pass nhưng production lỗi | Traffic mix, body size, package/build khác nhau | Compatibility matrix và production metrics |

### 14.1. Quy trình điều tra

1. Xác định lỗi xảy ra khi Nginx load module, load rules hay xử lý request.
2. Kiểm tra nginx -V và package/module provenance.
3. Chạy nginx -t và đọc error log.
4. Xác nhận modsecurity on ở đúng context.
5. Xác nhận rules file và CRS include thành công.
6. Kiểm tra SecRuleEngine mode.
7. Đọc audit log theo transaction/rule ID.
8. So sánh request với test case đã biết.
9. Kiểm tra CPU/latency/body size.
10. Nếu update gây outage, rollback về artifact và ruleset đã biết hoạt động.

### 14.2. Lệnh kiểm tra

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V 2>&1
file /usr/lib/nginx/modules/ngx_http_modsecurity_module.so
ldd /usr/lib/nginx/modules/ngx_http_modsecurity_module.so
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/modsecurity/audit.log
```

Thay module path và log path theo hệ thống. Kiểm duyệt audit log trước khi gửi ra ngoài.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| Nginx reverse proxy mặc định đã là WAF | Sai: cần WAF module và ruleset |
| WAF thay thế authentication | Sai: WAF kiểm tra request pattern; authentication xác minh caller |
| WAF thay thế application authorization | Sai: quyền trên object và nghiệp vụ vẫn cần ứng dụng |
| Module dynamic có thể dùng với mọi Nginx version | Sai: cần tương thích ABI, build options và dependencies |
| --with-compat bảo đảm tương thích mọi phiên bản | Sai: nó không thay thế việc build theo đúng Nginx target |
| nginx -t thành công chứng minh ruleset hoạt động đúng | Sai: cần test request và audit log |
| DetectionOnly đã chặn request | Sai: mode này phát hiện/ghi log nhưng không thực thi block |
| Blocking mode nên bật ngay sau khi cài | Sai: cần quan sát và tuning false positive |
| CRS mới luôn an toàn để deploy ngay | Sai: rule mới có thể thay đổi block behavior |
| False positive nên xử lý bằng cách tắt toàn bộ rule group | Sai: ưu tiên exclusion hẹp theo target/route |
| Audit log có thể chia sẻ nguyên bản | Sai: có thể chứa token, cookie và body nhạy cảm |
| WAF block mọi request có dấu hiệu tấn công | Sai: khả năng phát hiện phụ thuộc rule, parser, encoding và policy |
| Rollback chỉ cần khôi phục file config | Sai: có thể phải khôi phục module binary, engine, CRS và dependency |
| WAF tăng bảo mật mà không có chi phí | Sai: có CPU, memory, latency và log storage overhead |
| Mọi location trong server đều tự động được bảo vệ | Phụ thuộc context và cách ghi đè; cần kiểm tra route coverage |

## 16. Bài tập thực hành

### Bài 1 — Vẽ vị trí WAF

Vẽ Client → TLS termination → Nginx routing → WAF → Upstream. Giải thích request bị block có tới backend không và vì sao WAF không thay thế authentication.

### Bài 2 — Kiểm tra tương thích module

Lập bảng Nginx version, configure arguments, OS architecture, connector version, libmodsecurity version và CRS release. Chỉ ra điều kiện cần xác minh trước khi nạp module.

### Bài 3 — Cấu hình dynamic module

Viết cấu hình load_module ở main context và bật modsecurity trong một location proxy. Giải thích vì sao load_module không được đặt trong server/location.

### Bài 4 — DetectionOnly và blocking

Thiết kế hai lần kiểm thử cùng một payload mô phỏng: lần đầu DetectionOnly, lần sau On. Ghi status HTTP, backend request count và audit log.

### Bài 5 — False positive

Một field tìm kiếm hợp lệ kích hoạt rule SQLi. Thiết kế quy trình xác minh request, tìm rule ID và tạo exclusion hẹp. Giải thích vì sao không nên tắt cả nhóm SQLi.

### Bài 6 — Update CRS

Lập kế hoạch update CRS từ release A sang release B gồm pin version, release note review, diff rules, staging, canary, metric và rollback.

### Bài 7 — Đánh giá hiệu năng

Đo RPS, p95/p99 latency, CPU, memory và audit log volume trước/sau khi bật WAF. Giải thích khi nào cần điều chỉnh body inspection hoặc rule scope.

### Bài 8 — Module binary không tương thích

Nginx báo module binary incompatible sau khi update package. Viết thứ tự kiểm tra version, configure arguments, ABI, architecture, shared libraries và package provenance.

### Bài 9 — Rollback

Một CRS update làm tăng false positive và block rate. Viết quy trình khôi phục ruleset, exclusion, chạy nginx -t, test regression và rollout lại.

### Tiêu chí nghiệm thu

- Phân biệt WAF với firewall, reverse proxy, authentication, authorization và rate limiting.
- Giải thích được vai trò Nginx module, ModSecurity engine, connector và CRS.
- Kiểm tra được Nginx version, configure options, ABI, architecture và dependencies.
- Nạp dynamic module đúng main context.
- Bật WAF đúng HTTP context/location và rules file.
- Phân biệt DetectionOnly với blocking mode.
- Điều tra false positive và tạo exclusion hẹp.
- Cập nhật module/ruleset theo phiên bản pin và compatibility matrix.
- Thực hiện staging, canary, monitoring và rollback.
- Kiểm thử được request bình thường, payload test, audit log và backend request count.
- Bảo vệ audit log và dữ liệu nhạy cảm.

## 17. Tài liệu tham khảo chính thức

- [NGINX — Building dynamic modules](https://nginx.org/en/docs/dev/development_guide.html#modules): nguyên tắc module và build.
- [NGINX Core Module — load_module](https://nginx.org/en/docs/ngx_core_module.html#load_module): nạp dynamic module trong main context.
- [ModSecurity](https://github.com/owasp-modsecurity/ModSecurity): engine WAF và mã nguồn chính thức.
- [ModSecurity-nginx connector](https://github.com/owasp-modsecurity/ModSecurity-nginx): connector tích hợp ModSecurity với Nginx.
- [OWASP Core Rule Set](https://coreruleset.org/): bộ rule tổng quát cho bảo vệ ứng dụng web.
- [OWASP CRS Documentation](https://coreruleset.org/docs/): cài đặt, cấu hình, anomaly scoring và exclusions.
- [NGINX App Protect WAF](https://docs.nginx.com/nginx-app-protect-waf/): tài liệu WAF thương mại của NGINX.
- [OWASP Web Application Firewall](https://owasp.org/www-community/Web_Application_Firewall): khái niệm và vai trò WAF.
