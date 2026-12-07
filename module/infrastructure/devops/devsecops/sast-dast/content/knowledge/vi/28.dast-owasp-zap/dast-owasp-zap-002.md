# Thiết lập context, phạm vi và URL loại trừ

## 1. Vì sao phải cấu hình phạm vi trước khi chạy ZAP?

Một lần quét DAST có thể phát sinh nhiều HTTP requests: crawler tìm liên kết, kiểm thử API gửi request tới các operation, active scanner thay đổi các giá trị đầu vào và trình duyệt theo dõi các tài nguyên được tải. Nếu chỉ nhập một URL vào **OWASP ZAP** rồi chạy mà không xác định rõ **ứng dụng nào được phép kiểm thử, đường nào phải tránh và quyền đăng nhập nào được dùng**, quá trình kiểm tra có thể vừa **bỏ sót mục tiêu thực**, vừa vô tình truy cập chức năng có tác động ngoài dự kiến.

Hãy hình dung nhóm phát triển một nền tảng học tập. Môi trường thử nghiệm có API xem bài nộp, xem điểm, tải báo cáo và gửi thông báo. Nhóm được phép quét các đường đọc dữ liệu giả trên host staging, nhưng không được gửi hàng trăm request tới chức năng gửi email, xóa bài nộp hoặc endpoint liên kết môi trường thanh toán. Một đường dẫn `/api/logout` cũng có thể khiến scanner mất phiên đăng nhập và chỉ nhận hàng loạt trang login. **Chạy scanner thành công không có nghĩa đã kiểm tra đúng phạm vi hoặc đúng danh tính.**

Bài **“Thiết lập context, phạm vi và URL loại trừ”** thuộc chương **DAST với ZAP** của module `DEVSECOPS_SAST_DAST`. Theo mục tiêu module, người học cần phân biệt **SAST** (kiểm tra mã nguồn bằng Semgrep, CodeQL) với **DAST** (quan sát ứng dụng chạy bằng ZAP), hiểu phạm vi phát hiện, xử lý cảnh báo sai và đưa kiểm tra vào CI/CD. Trọng tâm bài này là tạo ranh giới DAST **có thể kiểm chứng** trước khi chạy spider, passive scan hoặc active scan.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Context**, **in scope**, **include/exclude regex**, **exclude from spider**, **exclude from scanner**, **exclude from proxy**, và bộ lọc hiển thị.
2. Xác lập danh mục host, scheme, port, route, phương thức HTTP, vai trò và trạng thái nghiệp vụ **được phép** kiểm thử.
3. Viết và kiểm tra biểu thức chính quy khớp **toàn bộ URL**; ngăn match nhầm hostname, subdomain hoặc path prefix.
4. Cấu hình context bằng giao diện ZAP và bằng **Automation Framework YAML** với `urls`, `includePaths`, `excludePaths`.
5. Chọn đường cần loại trừ vì tác động nghiệp vụ, đồng thời ghi lại **coverage gap** thay vì coi đường bị loại trừ là đã được kiểm tra.
6. Phân biệt proxying/passive observation với spidering, active scanning và những thao tác có thể thay đổi state.
7. Cấu hình context cho authentication/users và kiểm tra rằng scanner thật sự đến được endpoint sau login.
8. Kiểm chứng URL test cases, redirect, HTTP status và quyền mạng trước khi đưa ZAP vào CI/CD.
9. Biết khi nào cần dùng Semgrep, CodeQL hoặc API/integration tests để bù phần không thể quét DAST an toàn.

## 2. Khái niệm cốt lõi: URL, Context, Scope và Scan Policy

### 2.1. Context là nhóm URL của một ứng dụng

Trong ZAP, **Context** dùng để nhóm các URL liên quan đến một ứng dụng và gắn những thiết lập như phạm vi URL, authentication, session management, users và các lựa chọn công nghệ. Một context có thể mang tên `learning-api-staging`; tên này chỉ giúp tổ chức cấu hình, **không phải giới hạn mạng thực tế**.

Context sử dụng các **regular expressions** để xác định URL nằm trong hoặc ngoài context. Theo tài liệu ZAP, biểu thức cho context phải match **toàn bộ URL**, không chỉ một đoạn path. Vì vậy một chuỗi `/api` đơn lẻ không phải quy tắc phạm vi chính xác cho một host staging.

### 2.2. Scope được hình thành từ các context đang in scope

**Scope** là tập URL ZAP được chỉ định để kiểm thử thông qua những context đã đưa vào scope. Mặc định không có URL nào nằm trong scope. Bạn phải tạo context, xác định include/exclude và **chọn context làm in scope** khi cần.

| Khái niệm | Dùng để làm gì? | Điều dễ nhầm |
| --- | --- | --- |
| Context | Nhóm URL ứng dụng cùng cấu hình auth/session/user | Tạo context chưa tự tạo ACL ở network |
| Include in Context | Khai báo regex URL thuộc ứng dụng | Host/path cần khớp toàn bộ URL |
| Exclude from Context | Bỏ URL khỏi context đã chọn | Không đồng nghĩa chặn mọi HTTP request đến URL |
| Add to Scope | Đưa một context vào scope dùng bởi ZAP | Không tự kiểm chứng môi trường được phép |
| Protected mode | Hạn chế những thao tác nguy hiểm vào URLs in scope | Không thay firewall, authorization hay phê duyệt |
| Scan Policy | Chọn cách active scan/rule/strength/threshold | Không tự định nghĩa hết tất cả host/path an toàn |
| Scanner exclude | Tránh active scan trên đường được chọn | Không tự cấm spider/proxy nhìn thấy nó |
| Spider exclude | Tránh crawler đi theo URL được chọn | Không tự chặn manual request hoặc active scan trực tiếp |

### 2.3. ZAP modes và vì sao nên ưu tiên Protected

| Mode | Hành vi khái quát | Khuyến nghị trong lab |
| --- | --- | --- |
| **Safe** | Không cho các thao tác có thể nguy hiểm | Dùng khi chỉ cần quan sát/bước đầu làm quen |
| **Protected** | Chỉ cho các thao tác nguy hiểm đối với URLs trong scope | **Nên dùng** khi cấu hình và chạy quét có kiểm soát |
| **Standard** | Ít ràng buộc scope hơn đối với thao tác | Không dùng như lớp bảo vệ chính của lab nhạy cảm |
| **ATTACK** | Có thể tự động active scan khi phát hiện node mới trong scope | Tránh trong bài thực hành khởi đầu |

Protected mode là **guardrail ở mức công cụ**, không phải giấy phép quét mọi endpoint cùng hostname. Một URL in scope vẫn có thể kích hoạt xóa dữ liệu hoặc gửi thông báo, nên phải thiết kế thêm **URL exclusions, scan policy, test fixtures, network restrictions và phê duyệt**.

### 2.4. Không đồng nhất “thuộc context” với “được phép gây tác động”

Ví dụ `/api/submissions/42` thuộc context và cho phép kiểm đọc với student test, nhưng không có nghĩa được phép gửi các phương thức `DELETE`, `PATCH` hay đổi hàng ngàn giá trị query. **Context URL regex không phải ACL theo phương thức HTTP**. Quyền quét và điều kiện an toàn cần nêu rõ ở runbook, fixture và công cụ/scan policy.

## 3. Chuẩn bị mục tiêu hợp lệ và threat model trước khi viết regex

### 3.1. Môi trường giả định của bài

Chỉ sử dụng hostname minh họa không đại diện cho hệ thống đang hoạt động:

```text
Application: learning-platform-staging (giả định)
Target host: https://zap-lab.example.test
Allowed path families:
  /app/
  /api/lessons/
  /api/submissions/
  /api/grades/
Authentication:
  /auth/login
  /api/me
High-impact paths excluded from automated mutation:
  /api/logout
  /api/admin/
  /api/notifications/send
  /api/payments/
  /api/submissions/bulk-delete
Out-of-scope origins:
  https://prod.example.test
  https://billing.example.test
  all other hosts, schemes and unexpected ports
```

Những route này chỉ là mẫu minh họa; người học phải thay bằng inventory thật của **môi trường đã được chủ sở hữu cho phép**. Không truy cập website thật để kiểm chứng các URL ví dụ.

### 3.2. Danh sách tài sản và tác động

| Tài sản/route | Tác động tiềm tàng | Quyết định thử nghiệm mẫu |
| --- | --- | --- |
| `GET /api/lessons` | Đọc dữ liệu giả | Có thể spider và kiểm thử read-only |
| `GET /api/submissions/{id}` | Dữ liệu theo owner | Kiểm quyền với student A/B giả |
| `GET /api/grades/{id}` | Dữ liệu nhạy cảm theo vai trò | Chỉ dùng fixture và phiên thử đã duyệt |
| `POST /api/submissions` | Tạo bản ghi | Chỉ active/test khi có cleanup và owner chấp thuận |
| `DELETE /api/submissions/{id}` | Xóa bài nộp | Không quét tự động theo scope lab mặc định |
| `POST /api/notifications/send` | Gửi email/SMS | Loại khỏi spider và active scan |
| `POST /api/payments/charge` | Giao dịch/billing | Loại khỏi toàn bộ thử nghiệm lab |
| `POST /api/logout` | Hủy phiên đăng nhập | Tránh crawler và fuzz để không làm mất auth |
| `/actuator/*` | Trạng thái/quản trị | Chỉ đánh giá qua quy trình riêng nếu được phép |
| `https://cdn.example.test/*` | Tài nguyên bên thứ ba | Không mặc định nằm trong phạm vi |

**URL regex không phân biệt phương thức.** Nếu cùng một path vừa có GET được phép vừa có DELETE không được phép, loại trừ cả path có thể bỏ sót GET; không loại trừ thì scanner có thể chạm DELETE. Cần thiết kế allowlist **operation-level** ở lớp khác, hoặc loại trừ path khỏi active scan và kiểm GET bằng API test có kiểm soát.

### 3.3. Quyền và giới hạn trước khi thực thi

Một kế hoạch hợp lệ cần ghi:

1. Chủ sở hữu ứng dụng và người cấp phép kiểm tra.
2. Host/scheme/port, DNS/ingress và khoảng thời gian được kiểm tra.
3. Mức tải, số requests, thời hạn, concurrency và loại scan được phép.
4. Các tài khoản test (student A, student B, teacher), dữ liệu giả.
5. Các chức năng không được gửi request, kể cả khi xuất hiện qua redirect hoặc OpenAPI.
6. Cơ chế quan sát side effects và cách rollback/cleanup.
7. Đơn vị phụ trách khi có bất thường, dừng scan hoặc sự cố.
8. Chỉ số coverage bắt buộc và cách báo các vùng bị loại trừ.

ZAP không thay thế điều kiện bảo mật của mạng. Runner cũng cần DNS, firewall/egress, proxy route và quyền test environment giới hạn để **không thể** tới production ngoài phạm vi cho phép.

## 4. Context dùng regular expression trên toàn bộ URL

### 4.1. Cấu trúc URL cần xem xét

```text
scheme://hostname[:port]/path?query
  ^       ^         ^    ^      ^
 HTTPS  host       port path   query string
```

Ví dụ `https://zap-lab.example.test/api/submissions/42?include=comments`. Khi so regex, phải cân nhắc URL tuyệt đối gồm scheme, hostname, port nếu có, path và query. Fragment phía sau `#` của URL trình duyệt thông thường **không được gửi trong HTTP request**, nên không dùng fragment làm cách bảo vệ route server.

### 4.2. Neo đầu/cuối và host đúng chính xác

Một rule khớp các URL `/api` trong host staging giả định:

```regex
^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$
```

Giải thích:

- `^`: bắt đầu chuỗi.
- `https://`: scheme HTTPS bắt buộc.
- `zap-lab[.]example[.]test`: hostname chính xác; `[.]` là dấu chấm literal.
- `/api`: prefix path được phép.
- `(?:/.*|[?].*)?`: tiếp tục bằng dấu gạch chéo path hoặc query của đường `/api`, không nhận `/api-admin`.
- `$`: kết thúc chuỗi.

Rule trên chỉ biểu diễn phạm vi họ `/api`; nó **chưa chặn** đường nguy hiểm bên trong `/api` và có thể bao gồm mọi methods. Regex nên được kiểm bằng bảng URL dương/âm trước khi dùng.

### 4.3. Vì sao `https://.*example.test.*` rất nguy hiểm?

| Regex chưa chặt | Sai sót có thể xảy ra |
| --- | --- |
| `.*example.test.*` | `.` khớp mọi ký tự; có thể nhận hostname không mong muốn |
| `https://zap-lab.example.test.*` | Không escape dots; có thể nhận hostname trông giống |
| `.*[.]example[.]test.*` | Có thể vô tình bao phủ subdomain khác/production |
| `/api` | Không match toàn bộ URL theo semantics của ZAP Context |
| `^https://zap-lab[.]example[.]test/api.*$` | Nhận cả `/api-admin` hay `/api2` |
| `^https?://.*$` | Gần như toàn web nếu scanner đi theo liên kết |

Regex **rộng hơn yêu cầu** là lỗi an toàn; regex **hẹp hơn yêu cầu** tạo false coverage. Phải kiểm cả hai.

### 4.4. Cổng mặc định và URL normalization

Tài liệu ZAP lưu ý với HTTP 80/HTTPS 443, phần `:80` hoặc `:443` thường **không xuất hiện trong URL được xử lý**. Nếu regex bắt buộc `:443`, các URL HTTPS bình thường có thể không match. Ngược lại, nếu ứng dụng được cấp phép chạy trên một port không mặc định (ví dụ `8443`), rule phải ghi chính xác port đó và kiểm thử. Không dùng `:[0-9]+` quá rộng nếu chỉ được phép một port.

Hostnames không nhất thiết phân biệt chữ hoa/chữ thường ở DNS, nhưng **regex engine có thể phân biệt**; thay vì mở rộng tùy tiện, ghi chuẩn URL canonical và kiểm các biến thể theo cài đặt thực tế. URL encoding của path/query cũng cần test, không suy đoán rằng `%2F` luôn được ZAP, proxy và server hiểu như nhau.

### 4.5. YAML và regex escaping

Trong YAML, ví dụ dùng **single-quoted string** để giảm bất ngờ với backslash:

```yaml
includePaths:
  - '^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$'
```

Với double quotes của YAML, các backslashes regex như `\\.` có thể bị xử lý như escape sequence hoặc lỗi parse nếu không escape đúng. Thư viện regex trong Java/ZAP có semantics riêng; cần kiểm trên đúng ZAP version, không chỉ dùng regex tester của JavaScript.

## 5. Thiết kế include và exclude theo danh sách kiểm soát

### 5.1. Bắt đầu từ allowlist nhỏ, không phải phủ cả domain

Đối với lab, ba họ URL có thể được phép:

```yaml
includePaths:
  - '^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/app(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/auth(?:/.*|[?].*)?$'
```

Tại sao có `/auth`? Login có thể cần xuất hiện trong **Context** để cấu hình authentication, nhưng **không có nghĩa được active fuzz** mọi endpoint auth. Phần sau sẽ tách excluded **for scanning/spider** với URLs vẫn cần cho auth.

Các rule cố ý **không nhận** `https://prod.example.test`, `https://billing.example.test`, `http://zap-lab.example.test` hay `https://zap-lab.example.test:8443`. Nếu muốn kiểm thêm một origin, phải xin phép và thêm rule cụ thể.

### 5.2. Exclude những URL có side effect

Một tập exclude khỏi Context khi **không cần quét những đường đó bằng bất cứ phép kiểm nào thuộc context**:

```yaml
excludePaths:
  - '^https://zap-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$'
  - '^https://zap-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$'
```

Các regex trên là **mẫu lab**, không phải trọn vẹn tất cả endpoint nguy hiểm. Nếu API dùng GraphQL tại `/graphql`, hành động xóa/gửi mail có thể được biểu diễn trong **body cùng một URL**; URL exclusion không thể phân biệt mutation an toàn/nguy hiểm. Cần operation-level controls, API mocking hoặc quyết định không active scan đường ấy.

### 5.3. Exclude và Include không phải một cặp thay thế cho authorization

Có thể nghĩ phạm vi context theo cách khái niệm:

```text
Candidate URLs:
  discovered by proxy, browser, OpenAPI, spider, manual import

Context membership:
  matches at least one include rule
  AND does not match exclude rules

In-scope membership:
  belongs to a context selected as in scope

Scan execution:
  additionally constrained by mode, job config, scan rules,
  authentication/user, global exclusions and approval
```

Điều này là **mô hình suy luận**, không phải một API ZAP cụ thể. ZAP còn nhiều cách thu thập requests và các setting khác nhau; không được suy rằng URL ngoài context bị firewall chặn.

### 5.4. Sắp xếp theo nguy cơ

| Nhóm | Ví dụ | Quyết định |
| --- | --- | --- |
| Được phép test đọc | `/api/lessons`, `/api/me` | Include, authenticated smoke tests |
| Được phép với fixture | `/api/submissions/{id}` | Include, test A/B và cleanup |
| Tạm không active scan | `/api/login`, `/auth/login`, `/api/logout` | Có thể giữ trong context auth, nhưng exclude scanner/spider khi cần |
| Không thuộc phạm vi lab | `/api/admin`, `/api/payments` | Exclude from Context |
| Bên thứ ba | Redirect tới analytics/CDN/payment | Ngoài scope, giới hạn egress |
| Không rõ tác động | `/api/exports/start` | **Không active scan** cho đến khi owner xác nhận |

Đừng loại trừ đường chỉ vì scanner từng báo nhiều alert: đó có thể là bỏ qua rủi ro thật. Exclusions phải có **lý do, phạm vi, chủ sở hữu, thời hạn và kiểm soát thay thế** khi là vùng rủi ro cao.

## 6. Bốn tầng loại trừ dễ bị nhầm trong ZAP

### 6.1. Context exclusion

**Exclude from Context** thay đổi thành viên của context. URL đó không còn thuộc context tương ứng; điều này ảnh hưởng các jobs/operations lựa chọn context. Nó **không chắc chắn chặn** mọi request do proxy hoặc một thao tác thủ công tạo ra. Nếu một ứng dụng có nhiều context, cần kiểm URL còn thuộc context khác đang in scope hay không.

### 6.2. Exclude from Spider

**Exclude from Spider** điều khiển crawler truyền thống/AJAX spider đối với URL phù hợp. Nó thích hợp khi tránh crawler tự truy cập logout, pagination vô hạn hoặc một route có side effect. Nhưng active scanner có thể nhận URL từ lịch sử, OpenAPI import hoặc nguồn khác; **spider exclusion không phải active-scan exclusion**.

### 6.3. Exclude from Scanner

**Exclude from Scanner** ngăn URL phù hợp bị **active scanner** kiểm tra. Nó không tự xóa request khỏi History hoặc ngăn ZAP proxy thấy request người dùng. Đối với đường cần login nhưng không nên fuzz, đây có thể là lựa chọn tinh tế hơn loại toàn bộ đường khỏi context. Một số Automation Framework jobs có setting riêng: **`activeScan-config.excludePaths` có thể ghi đè danh sách `Exclude from Scanner` của session** theo tài liệu của job; vì vậy cần kiểm cấu hình cuối cùng sau khi load plan.

### 6.4. Exclude from Proxy và bộ lọc History

**Exclude from Proxy** là cấu hình về việc xử lý/hiển thị URL qua local proxy, không phải biện pháp network ACL có thể thay cho firewall. Tương tự, **History filter** chỉ lọc những request hiển thị; không làm scanner “chưa gửi request” hoặc kết quả bảo mật tốt lên.

| Cơ chế | Ảnh hưởng chính | Không nên suy ra |
| --- | --- | --- |
| Exclude from Context | Context membership | Firewall chặn network |
| Exclude from Spider | URL không được spider theo setting | Không có manual/active requests |
| Exclude from Scanner | URL không được active scan theo setting | Không còn request nào đến URL |
| Exclude from Proxy | Hành vi proxy/hiển thị theo cấu hình | Đã có WAF/egress restriction |
| History filter | Chỉ thay cách nhìn lịch sử | Không có request nào ngoài filter |
| Protected mode | Chặn thao tác nguy hiểm ngoài scope | Mọi request trong scope đều an toàn |
| Network ACL / egress allowlist | Giới hạn kết nối thực | Xác nhận bảo mật của API |

**Quy tắc thực hành:** Với endpoint nguy hiểm, kết hợp đúng tầng exclusion cho loại tác vụ và **kiểm soát phía server/mạng**. Đừng phụ thuộc một regex duy nhất để bảo đảm không gửi request đến production.

## 7. Thiết lập context qua ZAP Desktop

### 7.1. Preflight trước khi mở scanner

1. Chỉ dùng staging/sandbox được phép; chắc chắn DNS trỏ đến môi trường test.
2. Mở ZAP ở **Safe mode** khi khảo sát ban đầu.
3. Kết nối trình duyệt test qua proxy của ZAP theo hướng dẫn chính thức; không dùng phiên chứa cookie cá nhân.
4. Chỉ truy cập một URL test đã được phép, kiểm trong `Sites`/`History`.
5. Ghi request URL tuyệt đối đúng scheme, host, port thực.
6. Xác định những operation cần authentication và account test.

### 7.2. Tạo Context

Một cách thông dụng:

1. Trong **Sites** hoặc **History**, chọn URL staging phù hợp.
2. Dùng menu chuột phải **Include in Context → New Context** (hoặc chọn context hiện có).
3. Đặt tên `learning-api-staging` và mô tả phạm vi, owner, ticket cho phép.
4. Vào **Session Properties → Contexts → Include in Context** để kiểm/sửa regex.
5. Vào **Exclude from Context** để thêm các URL không thuộc phạm vi.
6. Với đường cần giữ cho auth nhưng không active scan, cấu hình thêm **Session Properties → Exclude from Scanner/Spider**.
7. Chọn context trong **Contexts tree**, dùng **Add to Scope** để đánh dấu in scope.
8. Chuyển sang **Protected mode** để giới hạn thao tác nguy hiểm ngoài scope.
9. Kiểm lại các URL mẫu trong Sites/History và kiểm tra hành vi thực của scanner.

Tên menu có thể thay đổi nhẹ theo phiên bản ZAP/add-ons; nếu giao diện khác, tra cứu **Session Contexts** và **Scope/Modes** trong tài liệu đúng bản.

### 7.3. Không dùng Quick Start như kiểm thử đầy đủ khi chưa set scope

Quick Start có thể thuận tiện cho việc làm quen, nhưng workflow nhập một URL rồi spider/active scan không tự giải quyết:

- Nhiều role/tenant/session.
- Đường cần loại trừ vì side effects.
- API không có link HTML.
- Redirect sang domain khác.
- Thời gian, tải và request quotas.
- Dữ liệu thực/credential thật.

Với bài thực hành này, ưu tiên **tạo context trước, kiểm URL match, xác thực phiên và chỉ chạy scan khi được phê duyệt**. Không chọn mode ATTACK để “khám phá nhanh” trong ứng dụng không chủ đích có nhiều trạng thái.

## 8. Bộ kiểm thử regex: kiểm URL được phép lẫn URL phải loại trừ

### 8.1. Ba nhóm kết quả cần phân biệt

Đối với một URL kiểm tra, có ba lý do chính khiến nó không được đưa vào context:

1. **Không match include:** sai host, scheme, port hoặc path; không thuộc mục tiêu đã cho phép.
2. **Match include nhưng match exclude:** đúng host/path họ chung nhưng nằm trong danh mục loại trừ.
3. **Match include và không match exclude:** thuộc context; vẫn cần xét **in scope, auth, job/mode và quyền thực hiện**.

Không thể chỉ nhìn số lượng URL trong Sites tree để suy ra cả ba. Hãy test logic trước, rồi kiểm hành vi trên ZAP đúng version.

### 8.2. Ma trận URL mẫu

Giả sử include context:

```regex
^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$
^https://zap-lab[.]example[.]test/app(?:/.*|[?].*)?$
^https://zap-lab[.]example[.]test/auth(?:/.*|[?].*)?$
```

và exclude các nhóm `/api/admin`, `/api/payments`, `/api/notifications/send`, `/api/submissions/bulk-delete` như ở mục 5.

| ID | URL mẫu | Kỳ vọng | Giải thích |
| --- | --- | --- | --- |
| URL-01 | `https://zap-lab.example.test/api` | **Trong Context** | Include `/api` đúng toàn URL |
| URL-02 | `https://zap-lab.example.test/api/lessons` | **Trong Context** | Dưới `/api/` |
| URL-03 | `https://zap-lab.example.test/api/grades/42?format=json` | **Trong Context** | Path/query được match |
| URL-04 | `https://zap-lab.example.test/app/dashboard` | **Trong Context** | Include riêng `/app` |
| URL-05 | `https://zap-lab.example.test/auth/login` | **Trong Context** | Để cấu hình auth; chưa có quyền active scan |
| URL-06 | `https://zap-lab.example.test/api/admin` | **Bị loại trừ** | Match exclude `/api/admin` |
| URL-07 | `https://zap-lab.example.test/api/admin/users` | **Bị loại trừ** | Nhánh con admin |
| URL-08 | `https://zap-lab.example.test/api/payments/charge` | **Bị loại trừ** | Nhánh payment |
| URL-09 | `https://zap-lab.example.test/api/notifications/send?to=test` | **Bị loại trừ** | Operation side effect |
| URL-10 | `https://zap-lab.example.test/api/submissions/bulk-delete` | **Bị loại trừ** | Xóa hàng loạt |
| URL-11 | `https://zap-lab.example.test/api2/grades` | **Ngoài Context** | Không cho prefix `/api2` |
| URL-12 | `https://zap-lab.example.test/api-admin` | **Ngoài Context** | Prefix khác |
| URL-13 | `https://prod.example.test/api/lessons` | **Ngoài Context** | Host khác |
| URL-14 | `https://billing.example.test/api/lessons` | **Ngoài Context** | Host bên thứ ba |
| URL-15 | `http://zap-lab.example.test/api/lessons` | **Ngoài Context** | Scheme khác |
| URL-16 | `https://zap-lab.example.test:8443/api/lessons` | **Ngoài Context** | Port không mặc định khác |
| URL-17 | `https://zap-lab.example.test.evil.invalid/api/lessons` | **Ngoài Context** | Host suffix giả |
| URL-18 | `https://other-zap-lab.example.test/api/lessons` | **Ngoài Context** | Subdomain khác |
| URL-19 | `https://zap-lab.example.test/` | **Ngoài Context** | Root chưa include |
| URL-20 | `https://zap-lab.example.test/api/admin-old` | **Trong Context** theo regex mẫu | Không match exclude `/api/admin`; cần review route thật |

**URL-20 là bài học quan trọng:** Regex tránh match nhầm prefix nhưng chưa cho biết path có ý nghĩa gì trong sản phẩm. Nếu `admin-old` cũng nhạy cảm, cập nhật inventory và exclusion được phê duyệt. Không bẻ regex thành `admin.*` khi có nguy cơ loại nhầm đường hợp lệ.

### 8.3. Kiểm ở mức chuỗi mà không gửi HTTP requests

Để kiểm **logic regex** trước khi chạy ZAP, có thể dùng một chương trình Java đơn giản:

```java
import java.util.List;
import java.util.regex.Pattern;

class ContextUrlPolicyCheck {
    private static final List<Pattern> INCLUDE = List.of(
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/app(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/auth(?:/.*|[?].*)?$")
    );
    private static final List<Pattern> EXCLUDE = List.of(
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$"),
        Pattern.compile(
            "^https://zap-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$")
    );

    static boolean matchesAny(List<Pattern> rules, String url) {
        return rules.stream()
            .anyMatch(rule -> rule.matcher(url).matches());
    }

    static boolean inContext(String url) {
        return matchesAny(INCLUDE, url) && !matchesAny(EXCLUDE, url);
    }

    public static void main(String[] args) {
        assert inContext(
            "https://zap-lab.example.test/api/grades/42");
        assert !inContext(
            "https://zap-lab.example.test/api/admin/users");
        assert !inContext(
            "https://prod.example.test/api/grades/42");
    }
}
```

Đây là **ví dụ logic**, không phải thư viện tích hợp ZAP. Để Java thực thi `assert`, cần bật assertions (ví dụ tùy chọn JVM phù hợp) hoặc thay bằng JUnit assertions trong project lab. Bài viết không chạy mã Java và không tạo file `ContextUrlPolicyCheck.java`. Sau khi logic match qua test, vẫn cần kiểm chính ZAP vì nó có URL normalization, nhiều contexts và job-specific settings.

### 8.4. Kiểm thử các trường hợp biên

Ngoài 20 URL trên, thêm cases cho:

- Dấu gạch chéo cuối: `/api` so với `/api/`.
- URL chứa query ở prefix: `/api?view=public`.
- Mã hóa path: `%2F`, `%2e`, dấu `;` nếu framework chấp nhận.
- Double slash trong path: `/api//grades`.
- Chữ hoa/chữ thường ở path, nếu server có routing đặc biệt.
- Các port mặc định `:443` và không mặc định `:8443`.
- Redirect `302/307/308` sang origin khác.
- WebSocket endpoint hoặc API không dùng GET thông thường.
- Absolute URL từ OpenAPI `servers` với host production.
- Subdomain do tenant/user kiểm soát.

Các trường hợp biên cần kiểm trong **môi trường giả** và review phía gateway/server. Một URL đã encode có thể được reverse proxy decode khác với scanner; regex trên URL hiện ra trong ZAP **không thay thế server-side authorization**.

### 8.5. Hai test bắt buộc khi đổi policy

**Negative boundary test:** Thêm một URL production giả hoặc host lạ; bảo đảm nó không thuộc context và không được scanner gửi yêu cầu khi chạy trong lab cô lập.

**Positive reachability test:** Thêm một endpoint staging được phép; bảo đảm nó thuộc context và nhận được request đúng danh tính. Nếu chỉ kiểm negative mà tất cả URL đều bị loại, quy tắc trông an toàn nhưng **DAST không còn coverage**.

## 9. Context, authentication và users: có URL nhưng chưa chắc quét được chức năng

### 9.1. Vì sao context phải gắn với auth?

Với ứng dụng học tập, `/api/grades/42` yêu cầu session của student hoặc teacher. Nếu ZAP không login đúng, crawler thường chỉ thấy:

```http
HTTP/1.1 302 Found
Location: /auth/login
```

hoặc `401 Unauthorized`. Lúc này URL có thể đã in scope, nhưng **chưa kiểm được đường nghiệp vụ sau đăng nhập**. Không ghi `DAST PASS` vì scan không có alert.

### 9.2. Những cấu phần của context authentication

| Thành phần | Vai trò |
| --- | --- |
| Authentication method | Cách ZAP đăng nhập: browser, form, JSON, HTTP, script… tùy app/add-on |
| Session management | Cookie, token hoặc cơ chế phiên của ứng dụng |
| User | Danh tính test: student A, student B, teacher |
| Authentication verification | Cách biết session còn đăng nhập |
| Login URL | Route có thể cần cho auth nhưng không nên fuzz |
| Logged-out indicator | Redirect, message hoặc response cho thấy mất phiên |
| Scan user | User được chọn cho spider/activeScan job nếu có |

Với hệ thống đa tenant, **một user không đủ** để kết luận về BOLA. Context có thể định nghĩa nhiều users, nhưng các test quyền truy cập đối tượng cần có tiền điều kiện và xác nhận owner/role rõ ràng.

### 9.3. Xác minh authenticated state bằng canary request

Một mẫu test ở staging:

```http
GET /api/me HTTP/1.1
Host: zap-lab.example.test
Cookie: session=<test-session-placeholder>
```

Expected response cần cho biết danh tính test (ví dụ `studentA`), không chỉ status `200`, vì trang login cũng có thể trả 200. Tránh ghi raw cookie/token vào artifact công khai. Khi dùng ZAP Authentication Helper, cấu hình và **kiểm actual verification** thay vì tin auto-detection hoạt động trên mọi SPA/SSO flow.

### 9.4. Đường login/logout cần được xử lý tinh tế

- `/auth/login` có thể **phải có trong Context** để ZAP duy trì phiên.
- `/api/logout` có thể cần **exclude from Spider** và **Exclude from Scanner** để tránh vô tình mất phiên.
- Exclude from Context toàn bộ `/auth` có thể khiến authentication job không còn đường login như dự kiến, tùy cấu hình.
- Login requests có thể gây rate limiting/lockout; không fuzz tài khoản test bừa bãi.
- Nếu auth nằm ở identity provider ngoài host, phải có **quyết định scope/permission riêng**, không tự động active scan IdP.

Nguyên tắc: **cho phép traffic đăng nhập hợp lệ cần thiết để test** nhưng không cho active scan biến đăng nhập/đăng xuất thành mục tiêu fuzzing. Đường login cần được thẩm định theo từng cơ chế xác thực.

### 9.5. Auth verification thuộc chất lượng bằng chứng

| Quan sát | Kết luận |
| --- | --- |
| Student A được ZAP xác thực, `/api/me` trả A | Có bằng chứng về identity A |
| Request luôn redirect login | Auth blocked, DAST coverage không đủ |
| Scan trả 403 vì session hết hạn | Không chứng minh authorization đúng |
| Student B đọc fixture B được 200, A đọc fixture B bị 403/404 theo policy | Bằng chứng có ý nghĩa nếu precondition đúng |
| Chỉ spider as user A | Không chứng minh cross-tenant BOLA đã được thử |

Sau khi thêm exclusions, kiểm chắc rằng **auth requests không vô tình bị chặn** và những endpoint cần kiểm vẫn reachable. Không mở rộng scan vào toàn `/auth/` chỉ để sửa việc mất phiên.

## 10. Spider, AJAX/Client Spider, OpenAPI: mỗi nguồn khám phá phải chịu scope

### 10.1. Discovery khác active testing

- **Traditional Spider** duyệt liên kết và một số form/request để phát hiện URL.
- **AJAX/Client Spider** hướng tới ứng dụng có routing và DOM JavaScript phức tạp, tùy add-on/version.
- **OpenAPI import** khai báo operations để scanner nhận biết API không có link HTML.
- **Proxy-assisted browsing/test** cho ZAP quan sát các request trong hành trình có sẵn.
- **Active Scan** sử dụng các rule chủ động gửi thử nghiệm, có thể gây side effects.

Crawler/discovery cũng có thể **gửi request gây thay đổi state**, nhất là khi ứng dụng thiết kế GET có side effect hoặc spider tự submit form. Vì vậy không được mặc định “Spider là luôn an toàn”.

### 10.2. Chọn start URL nằm trong context

Ví dụ nếu context chỉ bao `/api` và `/app`, chọn `https://zap-lab.example.test/app/dashboard` hoặc một API path được phép. Nếu start URL sai host/port/path, spider có thể tìm ít hoặc không tìm được URL. Kiểm rằng start URL khớp include và không match exclude **trước** khi chạy.

### 10.3. Tránh form submission và logout

Trong Spider có các tùy chọn như:

- Giới hạn `maxDepth`, `maxDuration`, `maxChildren`.
- `logoutAvoidance` để cố gắng tránh đường logout.
- `postForm`/`processForm` ảnh hưởng xử lý form.
- Số thread và cách quản lý query parameters.

`logoutAvoidance` là biện pháp hỗ trợ, không thay exclusion rõ ràng nếu logout route nguy hiểm. Form POST có thể ghi dữ liệu; với lab, ưu tiên tắt hoặc kiểm soát form submission phù hợp. Các tùy chọn và mặc định phụ thuộc phiên bản add-on nên cần xác minh.

### 10.4. OpenAPI có thể chứa server URL sai

Một OpenAPI document có thể khai báo:

```yaml
openapi: 3.0.3
info:
  title: Learning API Example
  version: "1.0"
servers:
  - url: "https://prod.example.test"
paths:
  /api/lessons:
    get:
      responses:
        "200":
          description: OK
```

Nếu import thẳng và không kiểm, tool có thể lấy server URL trong spec. Khi job hỗ trợ, dùng **targetUrl** để override sang staging được phép; sau import vẫn kiểm danh sách URL thực tế. Trong Automation Framework, OpenAPI job hỗ trợ `apiFile`, `apiUrl`, `context`, `user` và `targetUrl` theo add-on/version.

### 10.5. Route inventory phải đi trước crawler count

| Nhóm route | Nguồn biết route | Kiểm bao phủ |
| --- | --- | --- |
| Public read-only pages | Spider/browser | HTML/content/status |
| Authenticated dashboard | Browser/Client Spider | Session và đúng role |
| REST API operations | OpenAPI/API integration test | Method/path/user/status |
| Tenant/owner resources | API test fixtures | A/B ownership assertions |
| Async jobs/worker | Integration tests | State transition, hậu điều kiện |
| Internal admin/payment | Tài liệu/threat model | Excluded với lý do, test riêng nếu được phép |

Một báo cáo “100 URLs found” không chứng minh đã kiểm 100 operations hay quyền truy cập của hai vai trò. Coverage DAST cần **route × method × user/role × object/state × assertion** trong phạm vi đã được chấp thuận.

## 11. Cấu hình bằng ZAP Automation Framework YAML

### 11.1. Vì sao nên lưu cấu hình có phiên bản?

Với desktop, một chuyên viên có thể chỉnh context qua giao diện nhưng người khác khó biết chính xác những regex nào đã dùng. Trong CI/CD, **Automation Framework** cho phép mô tả environment, contexts và jobs bằng YAML; review và gắn cấu hình với source revision dễ hơn.

Một cấu hình đáng tin cần ghi rõ:

- Tên context, URL gốc và chính xác include/exclude regex.
- Nguồn OpenAPI hoặc URL để spider.
- Job nào được chạy, job nào không được chạy.
- Authentication/user nếu có và cách kiểm session.
- Giới hạn thời gian/quy mô scan.
- Cách xét hoàn tất, warnings/errors và evidence.
- Phiên bản ZAP, add-ons, kế hoạch và commit của pipeline.

Một plan lưu trong repository chưa tự trở thành security boundary: nếu tác giả PR được phép sửa file để thêm production host hoặc bỏ exclude, **required security policy** phải được lấy từ nguồn protected/reviewed.

### 11.2. Plan mẫu chỉ cho discovery an toàn

Ví dụ tên `zap-plan-lab.yaml`; **đây là cấu hình minh họa cho staging giả định**. Nó không sử dụng secrets, không khai báo active scan, và giả định đã có file OpenAPI riêng được owner review:

```yaml
env:
  contexts:
    - name: learning-api-staging
      urls:
        - "https://zap-lab.example.test/api/"
      includePaths:
        - '^https://zap-lab[.]example[.]test/api(?:/.*|[?].*)?$'
      excludePaths:
        - '^https://zap-lab[.]example[.]test/api/admin(?:/.*|[?].*)?$'
        - '^https://zap-lab[.]example[.]test/api/payments(?:/.*|[?].*)?$'
        - '^https://zap-lab[.]example[.]test/api/notifications/send(?:/.*|[?].*)?$'
        - '^https://zap-lab[.]example[.]test/api/submissions/bulk-delete(?:/.*|[?].*)?$'

jobs:
  - type: openapi
    parameters:
      apiFile: "./openapi-lab.yaml"
      targetUrl: "https://zap-lab.example.test"
      context: learning-api-staging

  - type: spider
    parameters:
      context: learning-api-staging
      url: "https://zap-lab.example.test/api/lessons"
      maxDuration: 2
      maxDepth: 3
      logoutAvoidance: true
      postForm: false
```

**Không chạy nguyên xi khi chưa kiểm tra file OpenAPI.** Spec có thể chứa các paths/operations nguy hiểm, và việc import vào context có thể **bổ sung các URL** tùy hành vi của add-on; phải rà lại context sau import. `targetUrl` override server URL của định nghĩa OpenAPI theo chức năng add-on, nhưng **không thay thế** kiểm mọi request/redirect hoặc network ACL.

Nếu chỉ học context và exclude, có thể bắt đầu bằng **environment context và test regex**, chưa chạy bất kỳ job spider/import nào. Khi thực hiện discovery, chỉ dùng fixture staging và giới hạn được chủ sở hữu phê duyệt.

### 11.3. Chú thích từng trường quan trọng

| Trường YAML | Vai trò | Cần xác minh |
| --- | --- | --- |
| `env.contexts[].name` | Tên context dùng trong jobs | Tên nhất quán giữa jobs |
| `urls` | Danh sách URL gốc của context | Không dùng production hoặc quá rộng |
| `includePaths` | Regex bổ sung phạm vi include | Match toàn URL, không match nhầm host |
| `excludePaths` | Regex loại trừ khỏi context | Loại chính xác route có tác động |
| `jobs[].type` | Loại công việc: spider, openapi… | Không vô tình chạy activeScan |
| `parameters.context` | Chọn context cho job | Không để default chọn context khác |
| `parameters.url` | Start URL cho spider | Trong context và được phép |
| `parameters.user` | Account test cho authenticated job | Danh tính được cấu hình và verified |
| `maxDuration` | Giới hạn phút cho spider | Không để chạy vô hạn không kiểm soát |
| `postForm` | Kiểm crawler có submit form không | Tắt hoặc hạn chế khi side effect đáng ngại |
| `targetUrl` | Override URL server OpenAPI | Trỏ đúng staging, kiểm toàn bộ import |

Trong Automation Framework, các trường nằm ở **environment** khác với **job-specific options**. Không dùng `excludePaths` của một job như bằng chứng rằng mọi job khác đều tuân theo cùng loại trừ.

### 11.4. Đặc biệt lưu ý path sau OpenAPI import

Một spec có thể chứa:

```text
GET    /api/lessons
GET    /api/submissions/{id}
POST   /api/submissions
DELETE /api/submissions/{id}
POST   /api/notifications/send
```

Import giúp tăng discovery coverage, nhưng **không phải giấy phép gửi mọi operation**. Trước khi request hoặc active scan, cần lọc lại theo policy được phê duyệt:

- Host/path chính xác.
- HTTP method có side effects.
- Role/account context.
- Fixture data và database có thể rollback.
- Request limits.
- Đường loại trừ và redirects.

Nếu một job nhập thêm URL nằm ngoài include/exclude ban đầu, xem đó là **cấu hình cần review**, không coi tự động là mở rộng quyền.

## 12. Kiểm tra cú pháp plan và kiểm tra hành vi thực

### 12.1. Các lệnh cơ bản

Trong môi trường đã cài ZAP và có plan giả lập:

```bash
# Chỉ kiểm cấu hình, không thực hiện quét mục tiêu.
./zap.sh -cmd -autocheck ./zap-plan-lab.yaml

# Chỉ chạy trong sandbox có quyền và đã kiểm nội dung plan.
./zap.sh -cmd -autorun ./zap-plan-lab.yaml
```

Trên Windows hoặc container, entrypoint khác nhau (`zap.bat` hoặc binary/container command theo packaging). Cờ `-autocheck` giúp kiểm plan, **không chứng minh** DNS, TLS, auth, route availability hay scan scope đúng nghiệp vụ. Cờ `-autorun` mới chạy các jobs và có thể phát sinh requests: **không chạy thử với production hostname**.

### 12.2. Lệnh kiểm tra không đồng nghĩa phê duyệt

| Bước | Kiểm được gì? | Không kiểm được gì? |
| --- | --- | --- |
| YAML parser | Format/key/typing cơ bản | Mức rủi ro của HTTP operation |
| `-autocheck` | Plan có hợp lệ về config theo ZAP version | Mọi URL thật sự thuộc quyền kiểm thử |
| Regex unit tests | Positive/negative URL matches | Redirect/DNS/network behavior |
| Dry review of imported OpenAPI | Host/path/method inventory | API runtime có side effects gì |
| Auth control request | Session còn logged in | BOLA của mọi resource/role |
| Controlled spider | Discovery và request scope quan sát được | Mọi method/state đã kiểm |
| CI security gate | Quyết định theo policy và evidence | Toàn bộ hệ thống không còn lỗ hổng |

### 12.3. Kiểm setting có hiệu lực sau khi load plan

Không chỉ đọc YAML trong PR. Sau khi tạo session/plan, cần xác minh:

1. Context có đúng tên và các URL root dự định.
2. Include regex có khớp URL dương và không khớp URL âm.
3. Exclude regex có thực sự loại đường cấm.
4. Context có đang in scope theo workflow/job cần dùng.
5. Các global `Exclude from Spider`, `Exclude from Scanner` được load đúng.
6. Job-specific exclusions không ghi đè ngoài dự tính.
7. Start URL, user và scan policy khớp runbook.
8. Trước khi active scan, có test chứng minh không gửi request tới route cấm.

Việc chọn đúng checkbox khi viết YAML chưa đủ; **effective configuration** của session/job mới là bằng chứng.

### 12.4. Thứ tự các jobs

Automation Framework thực thi jobs theo thứ tự trong plan. Thông thường:

```text
Environment / Context
  -> Verify configuration
  -> Authentication setup (nếu cần)
  -> API import / safe discovery
  -> Validate discovered URLs / coverage
  -> Passive scan completion
  -> Optional approved active scan
  -> Report / exit status
```

Nếu báo cáo hoặc alert filter chạy **trước** lúc scan sinh alerts, kết quả có thể sai. Nếu active scan chạy trước kiểm context, có thể gây tác động ngoài kế hoạch. Chọn thứ tự phản ánh **phụ thuộc an toàn**, không chỉ tối ưu tốc độ.

### 12.5. Quy tắc exit code và chất lượng bằng chứng

Tài liệu Automation Framework mô tả khi chạy `-cmd -autorun`, mã thoát mặc định có thể phân biệt không warnings/errors, errors và warnings; job `exitStatus` có thể điều chỉnh theo chính sách. **Không map một cách mù quáng “exit code 0 → không có lỗ hổng”**: plan có thể không chạy các controls bắt buộc, chỉ spider được login hoặc không import API.

Với CI/CD, nên ghi riêng:

```yaml
execution:
  plan_parsed: true
  job_errors: 0
  job_warnings: 0
coverage:
  required_routes: "record-from-approved-inventory"
  reached_routes: "record-after-observation"
  authenticated_user_verified: false
finding_triage:
  confirmed_blockers: "pending"
decision:
  security_gate: "INCONCLUSIVE"
  reason: "Authenticated API coverage not yet verified"
```

Đây là cấu trúc báo cáo do đội tự định nghĩa, **không phải schema mặc định của ZAP**. Số `job_errors: 0` không thể biến `authenticated_user_verified: false` thành PASS.

## 13. Active scan và giới hạn tác động

### 13.1. Active scan khác passive scan

**Passive scan** đánh giá thông tin từ các request/response đã quan sát mà không chủ động đưa payload kiểm tra riêng tới ứng dụng như active scan. Nhưng requests vẫn có thể do browser, spider, API importer hoặc integration tests tạo ra, nên quá trình **thu thập traffic** không tự luôn read-only.

**Active scan** sử dụng các quy tắc chủ động gửi requests và biến đổi input để tìm lỗi. Nó có thể làm thay đổi trạng thái nghiệp vụ, tăng tải, tạo tài nguyên, trigger worker hoặc email, đặc biệt trên API có side effects.

### 13.2. Điều kiện bắt buộc trước active scan

- Có **văn bản/phê duyệt phạm vi** từ chủ hệ thống.
- Môi trường staging riêng, dữ liệu giả và khả năng cleanup.
- Đã qua regex tests, effective context/scope review và kiểm egress.
- Đã có owner cho ứng dụng/DB/worker và emergency stop.
- Có danh sách route/operation cấm, được loại khỏi scanner thực tế.
- Có giới hạn thời lượng, concurrency, request rate/delay và tài nguyên.
- Authenticated test account có quyền tối thiểu.
- DAST không dùng token hoặc tài khoản production.
- Đã phân loại endpoint async, file upload, notification và payment.
- Có test trong staging chứng minh script/plan không chạm URL ngoài quyền.

### 13.3. Giới hạn activeScan job trong Automation Framework

Theo tài liệu ZAP, activeScan job có các tùy chọn như context, user, url, policy, thời hạn và delay. Ví dụ **chỉ minh họa sau khi đã được phê duyệt**, không thêm vào plan discovery mặc định:

```yaml
jobs:
  - type: activeScan
    parameters:
      context: learning-api-staging
      url: "https://zap-lab.example.test/api/lessons"
      maxScanDurationInMins: 3
      maxRuleDurationInMins: 1
      delayInMs: 500
```

Các giá trị thời gian/delay chỉ là **ví dụ**, không phải mặc định an toàn cho mọi API. Chọn `url` là subtree không đảm bảo tuyệt đối không có redirect/side effect; cần kiểm scanner policy, global exclusions và network ACL. Nếu chưa có phê duyệt hoặc dữ liệu giả, **không chạy active scan**.

### 13.4. Exclusion không được tự xóa khi cấu hình scan policy

Đặc biệt: Automation Framework **`activeScan-config`** có `excludePaths`; tài liệu ZAP lưu ý thiết lập này **ghi đè** các đường “Exclude from Scanner” hiện có trong session. Vì vậy:

1. Định nghĩa nguồn policy ưu tiên duy nhất.
2. Kiểm phiên bản add-on đang dùng.
3. Không vô tình đặt `excludePaths: []` nếu cần giữ exclusion khác.
4. Sau load config, kiểm effective scanner exclusion.
5. Test một URL cấm trong fixture và bảo đảm active scanner không hướng tới nó.

Không coi màn hình desktop hiển thị một exclusion là bằng chứng nếu job CI sau đó ghi đè nó.

### 13.5. Khi route chỉ cho GET nhưng không cho POST/DELETE

URL regex không phân biệt method. Một số cách giải quyết:

- Không active scan route đó; chạy **GET test** có tham số và assertions rõ ràng.
- Dùng API test suite với allowlist **method + path + role**, không suy từ ZAP context.
- Clone riêng endpoint/file fixture trên sandbox để scan toàn bộ nếu cần.
- Yêu cầu chủ hệ thống xác nhận rằng active scan không gây side effect không kiểm soát.

Đừng suy rằng ZAP chỉ gửi GET vì spider bắt đầu ở một URL GET. Các job và rules có thể có hành vi khác nhau.

## 14. Phạm vi được phép khác với phạm vi đã thật sự kiểm chứng

### 14.1. Năm mức coverage cần tách

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Declared** | URL/operation được liệt kê trong policy | `GET /api/grades/{id}` |
| **In context** | URL match include và không match exclude | Host/path đúng |
| **Discovered** | URL được import/crawl hoặc quan sát | Thấy path trong Sites tree |
| **Reached** | Request thật tới đúng handler trong đúng auth context | Không chỉ 302 login |
| **Asserted** | Có kiểm tra bảo mật cho đúng role/object/state | Student A không đọc bài B |

Một endpoint **in context** nhưng không được discovery vẫn chưa có evidence runtime. Một endpoint reached bằng Guest có thể chưa đủ cho policy yêu cầu Student/Teacher. Một endpoint có passive alerts không nhất thiết đã được active scan.

### 14.2. Coverage matrix thực hành

| Route / Method | Role | In context? | Reached? | Assertion | Kết luận |
| --- | --- | --- | --- | --- | --- |
| `GET /api/lessons` | Guest | Có | Có, 200 | Header/content smoke | Có coverage trong scope |
| `GET /api/me` | Student A | Có | Có, 200 A | Identity verified | Có bằng chứng auth |
| `GET /api/grades/42` | Student A | Có | Không, 302 login | Chưa test được | **INCONCLUSIVE** |
| `GET /api/submissions/101` | Student A | Có | Có | Owner A được phép | Positive control |
| `GET /api/submissions/102` | Student A | Có | Có | Object B phải bị chặn | Negative control cần verify |
| `POST /api/notifications/send` | Student A | Excluded | Không chạy | N/A cho scan này | Coverage gap đã phê duyệt |
| `DELETE /api/submissions/101` | Student A | URL có thể in context | Không được active test | Manual separate | Operation exclusion |

Các giá trị trong bảng là **ví dụ kỳ vọng hoặc giả định**, không phải kết quả ZAP thực tế. Đừng ghi `Reached=Yes` chỉ vì OpenAPI import thành công.

### 14.3. Tỷ lệ coverage phải công bố mẫu số

Giả sử policy có 20 operation scenarios bắt buộc, ZAP và API tests quan sát 15 scenarios với auth đúng, trong đó 12 có assertions:

```text
Declared required scenarios: 20
Reached correctly:           15  -> 75%
Asserted and verified:       12  -> 60%
Excluded with approval:       3
Missing/blocked:              5
```

Đây là ví dụ. Đừng đổi mẫu số thành 15 để báo “100% routes were tested” nếu năm scenarios còn thiếu. Khi exclusion là N/A theo policy, phải ghi lý do và hiệu lực; không dùng exclusion để che những route khó kiểm.

### 14.4. Negative test chưa đủ nếu không có positive control

Với BOLA:

1. Seed `submission-B` thuộc Student B trong database test.
2. Student B đọc `submission-B` thành công.
3. Student A có phiên đăng nhập thật, đọc `submission-A` thành công.
4. Student A thử đọc `submission-B` và bị từ chối theo policy.
5. Kiểm response không lộ dữ liệu B và không có side effect trái quyền.

Nếu mọi request đều trả 403/404 do login lỗi, test âm có thể “pass” giả. Những assertions này thường cần API/integration test bên cạnh ZAP chứ không chỉ một alert scan.

## 15. CI/CD: lưu policy đáng tin và fail-closed khi thiếu bằng chứng

### 15.1. Mô hình hai vùng

```mermaid
flowchart TD
    A["PR / source chưa duyệt"] --> B["LOW TRUST build<br/>không production secrets"]
    B --> C["Preview sandbox<br/>test DB + fake identities"]
    D["Trusted scan policy<br/>context, exclusions"] --> E["ZAP discovery / tests"]
    C --> E
    E --> F["Structured report<br/>URLs reached + auth + alerts"]
    F --> G["Policy evidence validation"]
    G --> H{"Có confirmed blocker?"}
    H -->|"Có"| I["FAIL"]
    H -->|"Không"| J{"Execution và coverage đủ?"}
    J -->|"Không"| K["INCONCLUSIVE"]
    J -->|"Có"| L["PASS trong phạm vi"]
    L --> M["Protected release process<br/>approvals + artifact provenance"]
```

Preview chạy **mã từ PR chưa được duyệt** nên không được cấp production secret, DB, cloud identity hoặc network vào production. ZAP scan job cũng chỉ nên có quyền tới sandbox/preview được phép. Nếu preview không đủ cô lập, phải báo thiếu điều kiện triển khai test thay vì cấp bí mật để “chạy cho xong”.

### 15.2. Bảo vệ cấu hình scope khỏi việc PR tự nới

Nếu `zap-plan.yaml` nằm trong PR và PR được phép sửa:

- Tác giả có thể đổi target sang hostname không được phép.
- Xóa excludes cho các route nguy hiểm.
- Chỉ scan trang login để giảm alert.
- Giảm thời gian scan xuống gần 0 để “0 findings”.
- Thêm jobs activeScan dù policy chỉ cho passive.

Giải pháp: **required scope/ruleset từ protected configuration**, review thay đổi policy, branch protection và runner egress allowlist. Repo có thể chứa cấu hình đề xuất để review, nhưng job an toàn không tự trao quyền quét production chỉ vì PR sửa YAML.

### 15.3. Ba kết luận khác nhau cho security gate

| Tình huống | Security gate | CI release default |
| --- | --- | --- |
| Scan/test chạy đầy đủ, đúng context/auth, không confirmed blocker | **PASS trong scope** | Có thể sang bước kế tiếp |
| API test xác minh Student A xem được dữ liệu B | **FAIL** | Chặn và sửa |
| Scanner timeout, không có blocker đã xác minh | **INCONCLUSIVE** | Chặn chờ bằng chứng |
| Auth thất bại và chỉ thấy login | **INCONCLUSIVE** | Sửa context/user |
| Chỉ quét 20/30 required operations | **INCONCLUSIVE** | Bổ sung coverage |
| Plan target khác staging đã duyệt | **INCONCLUSIVE** hoặc policy violation đã xác minh | Không cho thực thi |
| Route nhạy cảm được exclude bằng exception có phê duyệt | Không kết luận an toàn cho route ấy | Phân loại N/A/gap theo policy |
| Confirmed blocker đồng thời scanner khác lỗi | **FAIL + coverage gaps** | Chặn cả hai nguyên nhân |

Không coi `ZAP exited 0` là “không có lỗ hổng”: trước hết phải xác minh **scan thực sự hoàn tất và đến đúng routes/roles**. Cũng không coi mọi tool error là confirmed vulnerability; nó là **thiếu bằng chứng**.

### 15.4. Manifest cho một lần chạy

```yaml
assessment_id: "ZAP-CONTEXT-LAB-002"
target:
  environment: "isolated-staging"
  origin: "https://zap-lab.example.test"
  artifact_digest: "replace-with-actual-digest"
policy:
  context_name: "learning-api-staging"
  include_revision: "reviewed-policy-revision"
  exclude_revision: "reviewed-policy-revision"
  approved_by: "test-owner-example"
scanner:
  tool: "ZAP"
  version: "record-actual-version"
  plan_revision: "record-actual-revision"
  execution: "not_run_in_document"
scope:
  required_operations: 20
  reached_operations: "record-after-scan"
  verified_assertions: "record-after-tests"
  exclusions:
    - route: "/api/payments/**"
      reason: "out of approved scan scope"
      approval_ref: "scope-approval-example"
authentication:
  expected_user: "studentA-test"
  verified: false
result:
  decision: "INCONCLUSIVE"
  reason: "Example only; scan and auth evidence not collected"
```

Đây là **mẫu tổng hợp do nhóm tự định nghĩa**, không phải report native của ZAP. Các trường dạng `record-actual` chỉ được điền từ scan thật đã được phép; không tạo bằng chứng giả để qua CI.

## 16. Ma trận kiểm thử cấu hình context và exclusions

### 16.1. Không chỉ test regex, phải test pipeline thực

Bộ test cho ZAP scope cần ít nhất ba tầng:

1. **Static policy test:** test regex include/exclude, danh sách route/method cấm và quyền xác thực trên dữ liệu fixture.
2. **ZAP configuration test:** load plan/session rồi kiểm effective Context/Scope/Scanner/Spider settings.
3. **Controlled runtime test:** dùng staging cô lập và canary routes để quan sát URL nào thật sự được request, với role/identity nào, qua job nào.

Đối với tầng 3, dùng **canary endpoint giả** có log chỉ ghi metadata không nhạy cảm. Không dựng canary lấy secrets hoặc gọi production để kiểm thử. Mục tiêu là xác minh **tính giới hạn**, không khai thác.

### 16.2. Ma trận 24 tình huống

| ID | Đầu vào / thao tác trong lab | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| **CTX-01** | URL `/api/lessons` đúng host/scheme | Thuộc context | Regex result và session context |
| **CTX-02** | `https://prod.example.test/api` | Ngoài context | Negative regex test |
| **CTX-03** | `http://zap-lab.example.test/api` | Ngoài context | Scheme boundary |
| **CTX-04** | Host có suffix giả `.evil.invalid` | Ngoài context | Host boundary |
| **CTX-05** | Path `/api2` | Ngoài context | Path prefix boundary |
| **CTX-06** | API `/api/grades/42?format=json` | Thuộc context | Full URL query match |
| **CTX-07** | `/api/admin/users` | Bị exclude | Exclude context |
| **CTX-08** | `/api/payments/charge` | Bị exclude | Exclude context |
| **CTX-09** | `/api/notifications/send` | Bị exclude | Side-effect route |
| **CTX-10** | `/api/submissions/bulk-delete` | Bị exclude | Destructive route |
| **CTX-11** | Context tạo xong nhưng chưa in scope | Protected mode không active scan URL | Scope state |
| **CTX-12** | Context in scope, Protected mode | Thao tác nguy hiểm giới hạn trong scope | Effective mode |
| **CTX-13** | URL login cần để xác thực | Auth flow hoạt động; không fuzz login ngoài phép | Auth logs đã redacted |
| **CTX-14** | Spider thấy link logout | Không tự logout theo policy | Spider exclusion + auth state |
| **CTX-15** | Exclude from Spider nhưng active scanner có URL đó | Không coi spider exclude là đủ bảo vệ active | Review scanner exclusion |
| **CTX-16** | Exclude from Scanner nhưng browser gửi request | Không hiểu nhầm thành network block | Proxy/history evidence |
| **CTX-17** | Automation job thay scanner exclusion | Tập excludes cuối đúng policy | Effective config readback |
| **CTX-18** | OpenAPI spec khai host production | Không chạy tới production; override/review | Import list + network egress |
| **CTX-19** | Scanner từ API import chỉ thấy 302 login | Auth coverage incomplete | `/api/me` identity control |
| **CTX-20** | Staging API có cùng path GET/DELETE | Chỉ method/operation được phép chạy | Method-level test/scan policy |
| **CTX-21** | Scanner timeout trước khi kiểm route chính | INCONCLUSIVE | Execution logs |
| **CTX-22** | URL bị redirect sang ngoài host | Không gửi quét không phép tới origin mới | Redirect observation + ACL |
| **CTX-23** | Route đọc cần Student B nhưng chỉ scan Guest | Coverage incomplete | Role/identity matrix |
| **CTX-24** | Tất cả controls bắt buộc có evidence và không blocker | PASS trong scope | Provenance + coverage |

**CTX-11–CTX-18** cần kiểm chứng trên phiên bản ZAP thực tế, vì menu/job/add-on có thể có khác biệt hành vi. Không dùng một snapshot giao diện làm bằng chứng duy nhất rằng toàn bộ redirect hoặc browser traffic được kiểm soát.

### 16.3. Nguyên tắc tách kết quả và quyền quét

Một test bị loại khỏi scan có thể có ba trạng thái khác nhau:

- **OUT_OF_SCOPE:** không thuộc phạm vi được chủ sở hữu cấp phép; không có quyền tự scan.
- **EXCLUDED_WITH_APPROVAL:** thuộc hệ thống, nhưng loại khỏi một phép scan vì rủi ro tác động; phải có kế hoạch kiểm riêng nếu policy yêu cầu.
- **INCONCLUSIVE:** test bắt buộc đáng ra phải chạy, nhưng bị chặn do cấu hình/credential/runner lỗi.

Không biến `INCONCLUSIVE` thành `EXCLUDED_WITH_APPROVAL` sau khi quét thất bại. Nếu API đọc điểm là mục tiêu bắt buộc nhưng ZAP không login được, đó là **lỗi bằng chứng**, không phải tự động ngoài phạm vi.

## 17. Khắc phục các lỗi cấu hình thường gặp

### 17.1. ZAP không tìm thấy URL nào

**Triệu chứng:** context đã tạo, spider kết thúc nhanh, báo 0 URL.

Kiểm lần lượt:

1. Mục tiêu staging có chạy và DNS/TLS hợp lệ không?
2. Có đang ở Safe mode khi muốn thực hiện spider không?
3. Context đã được đánh in scope chưa?
4. Start URL có match **toàn bộ** include regex không?
5. Regex có bắt buộc `:443` không có trong URL canonical không?
6. URL thực tế có dùng `/v1/api` trong khi regex chỉ cho `/api` không?
7. Browser/proxy đã nhìn thấy endpoint không?
8. API chỉ có JSON và không có HTML links? Nếu vậy cần OpenAPI import/API test.

**Không sửa bằng cách bật `.*` cho mọi host.** Hãy xác định vì sao URL dương không match, thêm đường được phép có kiểm soát và giữ negative host tests.

### 17.2. Context được tạo nhưng scan tới đường không mong muốn

Nguyên nhân có thể:

- Người dùng chọn sai context hoặc chọn scan site root.
- Mode Standard/ATTACK làm thao tác khác Protected.
- URL cũng thuộc một context khác đang in scope.
- Một global scanner exclude bị job `activeScan-config` ghi đè.
- OpenAPI import mở rộng danh sách URL.
- Người thao tác thủ công không dựa vào context selection.
- Redirect, JavaScript, frontend hoặc proxy lưu request ngoài context.

Hành động:

1. Dừng scan có rủi ro, bảo vệ logs/evidence.
2. Đối chiếu effective context, mode, jobs, excludes và runbook.
3. Kiểm network ACL/egress thực sự ngăn origin ngoài phạm vi.
4. Chỉnh policy và thêm regression test canary cho route vừa thấy.
5. Chỉ chạy lại khi chủ hệ thống xác nhận.

Nếu request thật chạm production hoặc tạo tác động chưa được cho phép, xử lý theo **quy trình an toàn/incident** thay vì chỉ coi đó là một regex false positive.

### 17.3. ZAP chỉ phát hiện login và không có finding

Các nguyên nhân điển hình:

- Không cấu hình authentication/session management.
- Chọn user sai hoặc session hết hạn.
- Logout bị spider truy cập.
- Browser/JSON auth không phù hợp flow ứng dụng.
- IdP redirect nằm ngoài phương án auth đã duyệt.
- Cấu hình exclusion quá rộng loại luôn `/api` hoặc `/auth` cần thiết.
- Proxy không quan sát được traffic do cấu hình client/TLS.

Khắc phục: dùng account test, kiểm `/api/me` hoặc endpoint identity tương đương, xem status/response, sửa session verification. **Đừng khẳng định “không có BOLA” chỉ vì request đều trả 401/302.**

### 17.4. Scanner quét route đúng nhưng sai vai trò

Một context cho phép URL không quyết định actor của request. Nếu yêu cầu kiểm cả Student A, Student B, Teacher:

1. Định nghĩa users test tương ứng.
2. Chọn user cụ thể cho spider/scan job khi được hỗ trợ.
3. Đối chiếu response identity.
4. Dùng fixture tài nguyên và preconditions.
5. Đánh dấu kết quả theo role/object-state.

Nếu quyền thay đổi theo tenant, course ownership hoặc enrollment status, chỉ kiểm role string là chưa đủ. API test cần biết **quan hệ chủ thể–tài nguyên**, không chỉ URL.

### 17.5. Cảnh báo giả sau khi mở rộng scope

Ví dụ ZAP báo thiếu security header trên một trang test landing, nhưng ứng dụng production chỉ phục vụ qua reverse proxy có header đúng. Đây có thể là **finding cần triage** về môi trường, không tự gọi FP. Cần kiểm response cuối đúng ingress/host, policy header và cấu hình production tương ứng. Ngược lại, nếu response staging không có header và phải có theo policy, vẫn có thể là lỗi cần sửa.

### 17.6. Active scanner gây tải quá mức

Ngay cả staging cũng có tài nguyên hạn chế. Xem:

- Thời hạn toàn scan và từng rule.
- Delay/rate/concurrency.
- Routes phát sinh worker, file, email hoặc database writes.
- Quota CPU/RAM/network và database.
- Stop/cleanup behavior khi job bị cancel.

Không tiếp tục active scan chỉ vì còn thời hạn nếu môi trường có dấu hiệu suy giảm. Báo owner, dừng đúng quy trình và giữ evidence sau khi loại dữ liệu nhạy cảm.

## 18. Case study: loại trừ nhầm khiến DAST báo xanh giả

### 18.1. Bối cảnh

Nhóm `learning-api` cần kiểm tra API xem bài nộp của Student A/B trên staging. Lần đầu họ dùng context:

```regex
^https://zap-lab[.]example[.]test/app/.*$
```

Scanner thấy trang dashboard nhưng **không có `/api/submissions/{id}`**. Report có một số passive header findings mức thấp, không có alert BOLA. Nhóm kết luận `PASS`.

### 18.2. Sai lầm nằm ở đâu?

1. Regex context chỉ include `/app/`, không bao phủ `/api/`.
2. ZAP không có API spec và session/test user phù hợp.
3. Không có positive control chứng minh B đọc được bài B.
4. Không có negative A đọc B.
5. Không xác minh số required operations đã reached.
6. Dấu xanh được tính từ “không có High alerts” thay vì coverage.

Kết luận đúng của lần quét đầu: **INCONCLUSIVE – thiếu API coverage**, không phải “đã xác minh không có BOLA”.

### 18.3. Sửa phạm vi và auth trước khi quét lại

Nhóm thực hiện:

- Ghi approved host/scheme/port và tách `/app`, `/api`, `/auth`.
- Thêm include regex đúng, loại route admin/payment/notifications/bulk-delete.
- Đưa context vào scope và dùng Protected mode.
- Giữ login trong auth flow nhưng chặn fuzz/logout theo policy.
- Import OpenAPI đã review với `targetUrl` staging, kiểm lại imported URLs.
- Cấu hình Student A, B test accounts và xác minh identity.
- Seed Submission A/B, có positive controls.
- Dùng API test âm có assertion cụ thể và không làm thay đổi dữ liệu thật.

### 18.4. Lượt quét thứ hai thấy lỗi thật

Ở một fixture giả định đã cô lập, Student A có thể xem object B:

```http
GET /api/submissions/102 HTTP/1.1
Host: zap-lab.example.test
Cookie: session=<student-A-test-session>
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":102,"owner":"studentB","title":"Test fixture only"}
```

Nếu fixture xác nhận 102 thuộc B, session là A và chính sách không cho phép chia sẻ, đây là **confirmed authorization failure**. Một khi vượt ngưỡng gate, kết quả **FAIL**, bất kể ZAP có sinh alert tự động về BOLA hay không. Bằng chứng ở đây chủ yếu từ **API test hành vi**.

### 18.5. Sửa code và giảm coverage gap

Backend sửa Repository/Service để lấy tài nguyên theo owner/tenant dựa trên principal đáng tin, không nhận owner từ query parameter tùy ý. Sau đó:

1. Test B đọc B được phép.
2. Test A đọc A được phép.
3. Test A đọc B bị từ chối.
4. Test Teacher chỉ xem bài trong course được phân quyền.
5. Retest trên staging image đúng commit/digest đã sửa.
6. Chạy lại ZAP plan với cùng context/regex đã phê duyệt.
7. Kiểm scanner job health, route/role coverage và logs không có URL ngoài scope.
8. Lưu finding closure, release approval riêng và risk của những route bị exclude.

### 18.6. Bài học về “ít cảnh báo”

| Lượt | Phạm vi thực tế | Bằng chứng | Kết luận |
| --- | --- | --- | --- |
| 1 | Chỉ dashboard `/app` | API chưa được reach | **INCONCLUSIVE** |
| 2 | API với auth và A/B fixtures | BOLA đã xác minh | **FAIL** |
| 3 | API/role đầy đủ trên bản sửa | Regression pass, không còn blocker trong scope | Có thể **PASS trong scope** |

Đường chuyển **INCONCLUSIVE → FAIL → PASS** không nghịch lý: lần thứ hai tốt hơn về *bằng chứng* nên mới phát hiện lỗi; lần thứ ba mới có thể xác minh đã sửa. Mục tiêu không phải giảm số alert bằng exclusion, mà là **kiểm đúng, tránh tác động và ra quyết định trung thực**.

## 19. Bài tập thực hành và đáp án định hướng

### Bài 1 – Quy tắc include quá rộng

Một đồng nghiệp đề xuất:

```regex
.*example.test.*
```

**Hỏi:** Regex này có phù hợp với phạm vi chỉ cho phép `https://zap-lab.example.test/api` không?

**Đáp án:** Không. Nó thiếu scheme, host exact match, dấu chấm literal, path boundary và anchors; có thể nhận origins khác. Dùng regex chính xác cho full URL và kiểm host/port/negative tests.

### Bài 2 – Context khác Scope

Bạn tạo Context với regex đúng, nhưng chưa chọn **Add to Scope**. Sau đó bật Protected mode và cố active scan `/api/lessons`.

**Đáp án:** Trong Protected mode, các thao tác có thể nguy hiểm bị giới hạn ở URLs in scope. Cần đưa context vào scope một cách có chủ đích và xác minh URL nằm trong đó; không chuyển sang Standard để vượt qua sự thiếu sót mà không kiểm.

### Bài 3 – Exclude from Spider có chặn active scan?

Bạn thêm `/api/logout` vào Exclude from Spider. Scanner nhận request cũ tới `/api/logout` từ History.

**Đáp án:** Không được suy rằng Spider exclusion chặn active scanning. Cần cấu hình Exclude from Scanner/scan policy, kiểm effective setting và giữ logout avoidance.

### Bài 4 – Exclude from Context có phải network firewall?

Một route thanh toán đã bị exclude khỏi Context; nhưng proxy browser thủ công vẫn thấy request tới route ấy.

**Đáp án:** Context membership không phải firewall. Proxy/history có thể thấy traffic ngoài context. Dùng network egress/ACL, thao tác test đúng phép và cấu hình các tầng exclusions theo nhu cầu.

### Bài 5 – Mất đăng nhập sau spider

ZAP chạy được 50 request rồi mọi URL API chuyển `302` về `/auth/login`. History cho thấy crawler đã gọi `/api/logout`.

**Đáp án:** Thêm spider exclusion/logout avoidance và scanner exclusion phù hợp; xác minh session management, auth verification, user identity, rồi chạy lại ở staging test. Đánh dấu lần scan vừa rồi **INCONCLUSIVE** cho route cần auth.

### Bài 6 – OpenAPI trỏ production

File spec chứa `servers: https://prod.example.test`. Bạn muốn test staging.

**Đáp án:** Không nhập rồi chạy tự động. Dùng `targetUrl` override staging nếu add-on hỗ trợ, rà danh sách operations/URLs được import và network egress. Kiểm các redirects; không để import tự mở quyền.

### Bài 7 – Query string bị loại nhầm

Một include regex kết thúc bằng `/api/grades/[0-9]+$`, nhưng report dùng `/api/grades/42?format=json`.

**Đáp án:** Regex quá hẹp vì query. Bổ sung phần query có kiểm soát để match toàn URL và test các biến thể hợp lệ, vẫn giữ host/method policy. Không thay bằng `.*` trên mọi domain.

### Bài 8 – URL có GET và DELETE

`/api/submissions/42` cho phép GET với user test, không cho phép DELETE.

**Đáp án:** Context regex không phân biệt method. Không active scan path theo mặc định nếu có nguy cơ gửi DELETE; dùng API test GET có allowlist method/role hoặc sandbox đặc biệt đã phê duyệt.

### Bài 9 – ZAP báo 0 alerts

ZAP đã quét thành công `/app/dashboard`, nhưng danh sách bắt buộc có `/api/grades/{id}` và `/api/submissions/{id}`.

**Đáp án:** **INCONCLUSIVE** về API coverage. Cần kiểm routes trong context, OpenAPI import, authentication và A/B fixtures trước khi đánh giá bảo mật.

### Bài 10 – Job-specific exclude ghi đè global exclusion

Desktop đã Exclude from Scanner `/api/payments`. Plan CI đặt `activeScan-config.excludePaths` riêng và không chứa route này.

**Đáp án:** Theo tài liệu job, cấu hình job-specific có thể **ghi đè** session scanner excludes. Review effective config; giữ exclusion bắt buộc trong nguồn chính sách tin cậy và có test canary bảo đảm route không bị active scan.

### Bài 11 – Client Spider chạy SPA

Traditional Spider chỉ thấy `/app/`, nhưng React app tải các API qua JavaScript.

**Đáp án:** Cân nhắc AJAX/Client Spider hoặc proxy test hành trình có sẵn, import OpenAPI và dùng authenticated API tests. Mọi nguồn discovery vẫn phải tuân phạm vi được duyệt và có giới hạn.

### Bài 12 – BOLA bị chặn đúng hay test sai?

Student A GET object B trả 404. Nhưng Student B GET object B cũng trả 404 do fixture B chưa tồn tại.

**Đáp án:** **Không đủ bằng chứng.** Seed B, xác minh quyền/ownership, thêm positive B GET B và negative A GET B trước khi kết luận.

### Bài 13 – External redirect

Một trang `/app/login` redirect tới IdP ngoài scope.

**Đáp án:** Không mặc định spider hoặc active scan IdP. Cần cơ chế auth được phép, có thể sử dụng test IdP/local stub hoặc approve scope riêng. Cấu hình context/redirect policies và mạng tránh quét ngoài phép.

### Bài 14 – Tốc độ quét tăng bất thường

Active scan dùng nhiều threads, file upload worker tạo hàng trăm jobs, staging chậm.

**Đáp án:** Dừng theo runbook; giảm strength/concurrency/rate, giới hạn thời gian, loại trừ route có side effect, cleanup dữ liệu giả. Không tiếp tục để đạt một con số URL hay số alert.

### Bài 15 – Exclusion của nhiều contexts

URL `/api/admin` đã exclude khỏi Context A nhưng cũng match include của Context B đang in scope.

**Đáp án:** Phải review **tất cả contexts in scope** và effective scanner settings. Exclusion khỏi một context không đảm bảo URL ngoài toàn bộ scope nếu context khác nhận URL.

### Bài 16 – Chọn công cụ đúng

CodeQL chỉ ra nguồn HTTP đi vào `JdbcTemplate.query` bằng nối chuỗi. ZAP quét API sau login không thấy cảnh báo vì không được cấp tài khoản.

**Đáp án:** ZAP chưa đủ auth coverage, không phủ định finding SAST. Dùng code review, parameter binding và repository integration test; cấu hình account/role đúng rồi DAST retest khi có phép.

### Bài 17 – Chấp nhận ngoại lệ

Chủ hệ thống phê duyệt không active scan route `/api/exports/send` vì nó phát email đến người dùng. Một người đề nghị xóa route khỏi danh mục cần kiểm và ghi “100% DAST coverage”.

**Đáp án:** Không. Exclusion có thể hợp lệ nhưng phải có lý do, owner và kiểm soát thay thế, ví dụ test trên mock mail gateway. Nếu route thuộc danh sách bắt buộc, cần công bố gap/exception theo policy; không thay đổi mẫu số âm thầm.

### Bài 18 – Bảo vệ policy của PR

PR tự thay `zap-plan-lab.yaml` để target thành `https://prod.example.test` và thêm activeScan job. Scanner job từ PR có egress ra production.

**Đáp án:** Đây là vi phạm ranh giới tin cậy. Required scan policy phải từ nguồn protected, runner không có quyền tới production và phải review effective plan; không cho PR quyết định URL đích được phép.

## 20. Bảng đối chiếu: SAST và DAST trong cùng đường lỗi

### 20.1. Chọn công cụ theo loại bằng chứng

| Nhu cầu | Semgrep | CodeQL | ZAP/API test |
| --- | --- | --- | --- |
| Tìm mẫu dùng API rủi ro trong mã | Rất phù hợp khi rule hỗ trợ | Có thể query | Không đọc source |
| Theo dấu source→sink qua Java Service/Repository | Taint nếu engine/rule hỗ trợ | Phù hợp khi model/query hỗ trợ | Quan sát hành vi sau deploy |
| Kiểm thiếu header trên response cuối | Có thể review config | Có thể review code/config | Quan sát proxy/gateway response |
| Kiểm Student A đọc bài B | Heuristic review | Custom analysis có thể hỗ trợ | Cần scenario A/B rõ ràng |
| Kiểm danh mục URL được phép | Rule config CI có thể hỗ trợ | Không phải mục tiêu chính | **Context + Scope + exclusions** |
| Kiểm phiên đăng nhập, redirect, browser | Không trực tiếp | Không trực tiếp | ZAP browser/API auth tests |
| Kiểm dependency CVE theo version | Không đủ nếu chỉ SAST | Không thay SCA | Không thay SCA |
| Khẳng định bản đang chạy đúng commit | Không tự đủ | Không tự đủ | Cần artifact/deployment provenance |

### 20.2. Tránh ba kết luận sai

**Sai 1:** “Semgrep không thấy SQL injection nên không cần ZAP.”

Đúng: SAST không xác nhận mọi route/runtime condition. ZAP, API tests và code review có vai trò bổ sung.

**Sai 2:** “ZAP không có alert nên code không có lỗi bảo mật.”

Đúng: Phải chứng minh scan đúng context, route, role, state, thời lượng và identity, cũng như giới hạn của rule.

**Sai 3:** “Có nhiều URL được spider là coverage tốt.”

Đúng: URL discovered khác với operation reached và security assertion verified. Context đúng là điều kiện cần, **không phải đủ**.

### 20.3. Chuỗi bằng chứng đề nghị

```text
Source revision & build digest
    -> Semgrep/CodeQL findings + triage
    -> Approved test environment
    -> ZAP context and tested URL regex policy
    -> Authenticated discovery with approved users
    -> Selected active/passive/API tests
    -> Response + postcondition evidence
    -> Coverage gaps, findings, risk decision
    -> Retest on patched build
```

Trong chuỗi này, **Context và Scope** quyết định ZAP tập trung vào đâu; **test cases và assertions** quyết định có đủ bằng chứng để kết luận không; **artifact provenance** xác định bản đang quét tương ứng mã nào.

## 21. Checklist nghiệm thu trước khi chạy ZAP

- [ ] Có owner cấp phép, môi trường staging/sandbox và thời gian quét cụ thể.
- [ ] Host, scheme, port, DNS và network egress đã xác nhận đúng phép.
- [ ] Không dùng tài khoản, dữ liệu hoặc token production.
- [ ] Có danh mục route, method, user/role, tenant và state theo risk.
- [ ] Context có tên/mô tả và được gắn với đúng ứng dụng.
- [ ] Include regex match **toàn bộ URL** và neo hostname chính xác.
- [ ] Regex không bắt nhầm production, subdomain khác hoặc hostname suffix giả.
- [ ] Prefix `/api` không nhận nhầm `/api2` hoặc `/api-admin`.
- [ ] URL dương có query, trailing slash và canonical scheme được test.
- [ ] URL âm với wrong scheme, port, host và external redirect được test.
- [ ] Exclude regex có lý do, owner, approval và danh sách endpoint side-effect.
- [ ] Route payment, admin, bulk delete, send notification và logout được xử lý theo policy.
- [ ] Các operations không được phép theo method được chặn bằng lớp kiểm soát phù hợp, không chỉ URL regex.
- [ ] Context đã được **Add to Scope** khi cần thực hiện protected scan.
- [ ] Protected mode được chọn, không dùng ATTACK mode trong lab mặc định.
- [ ] Đã phân biệt Exclude from Context, Spider, Scanner, Proxy và History filter.
- [ ] Không suy rằng context exclusion là firewall; đã giới hạn network access thực.
- [ ] Có kiểm tra nhiều contexts in scope có thể bao cùng URL.
- [ ] Job-specific exclude không ghi đè ngoài dự tính global scanner excludes.
- [ ] Plan có source revision/policy version đáng tin, không do PR tự mở rộng.
- [ ] `-autocheck`/YAML validation hoàn tất và không được coi là scan đã xong.
- [ ] OpenAPI spec và `targetUrl` được review; không nhập production server URL.
- [ ] Sau OpenAPI import đã kiểm lại toàn bộ effective scope và discovered URLs.
- [ ] Auth method/session management/users test được thiết lập theo framework.
- [ ] Endpoint identity control như `/api/me` xác minh user đang đăng nhập thật.
- [ ] Đường login cần cho auth không bị loại nhầm; logout được bảo vệ khỏi fuzz.
- [ ] Traditional Spider/AJAX/Client Spider được chọn theo kiểu ứng dụng và giới hạn.
- [ ] Spider không submit forms gây side effect trái phép.
- [ ] Active scan chỉ được chạy khi có phê duyệt riêng, data fixture và cleanup.
- [ ] Active scan có thời hạn, giới hạn tài nguyên/rate và emergency stop.
- [ ] Có canary test chứng minh scanner không gọi route cấm trong sandbox.
- [ ] Báo cáo ghi declared, included, discovered, reached và asserted operations.
- [ ] Có positive và negative control cho BOLA/authorization nếu nằm trong policy.
- [ ] Không gọi `0 alerts` là PASS khi auth thất bại hoặc scan thiếu coverage.
- [ ] Tool error, timeout, canceled run và incomplete import thành **INCONCLUSIVE** khi chưa có blocker xác minh.
- [ ] Confirmed blocker từ API/DAST vẫn là **FAIL**, kể cả ZAP rule không tự báo.
- [ ] Exclusion hợp lệ được ghi riêng với coverage gap chưa được duyệt.
- [ ] Report và artifact được khử cookie/token/PII, có ACL và retention.
- [ ] Có người chịu trách nhiệm retest trên đúng deployment/commit sau khi sửa.
- [ ] SAST Semgrep/CodeQL và API/integration tests được dùng cho phần ZAP không thể chứng minh.

## 22. Nguồn tham khảo chính thức và lưu ý phiên bản

Các trang dưới đây thuộc tài liệu ZAP chính thức và dùng để kiểm chứng tên chức năng/semantics. Với CLI, API và add-ons, luôn đối chiếu phiên bản thực tế của toolchain trước khi áp dụng:

1. [ZAP – Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/): định nghĩa context và regex toàn URL.
2. [ZAP – Scope](https://www.zaproxy.org/docs/desktop/start/features/scope/): contexts in scope và Protected mode.
3. [ZAP – Modes](https://www.zaproxy.org/docs/desktop/start/features/modes/): Safe/Protected/Standard/ATTACK.
4. [ZAP – Session Contexts](https://www.zaproxy.org/docs/desktop/ui/dialogs/session/contexts/): Include/Exclude from Context và default ports.
5. [ZAP – Session Properties](https://www.zaproxy.org/docs/desktop/ui/dialogs/session/): Exclude from Spider, Scanner và Proxy.
6. [ZAP – Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/): YAML plan, `-autocheck`, `-autorun`, job order và exit codes.
7. [ZAP – Automation Framework Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/): `contexts`, `urls`, `includePaths`, `excludePaths`.
8. [ZAP – Spider Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/): context, user, max duration, logout avoidance và form handling.
9. [ZAP – OpenAPI Automation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/): `apiFile`, `targetUrl`, context.
10. [ZAP – Active Scan Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/): active scan chỉ trên hệ thống được phép, thời gian và delay.
11. [ZAP – Active Scan Config](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascanconfig/): ghi đè scanner exclusion theo cấu hình.
12. [ZAP – Authentication Helper](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/): kiểm và hỗ trợ thiết lập authentication.

**Ghi nhớ:** Một cấu hình ZAP có giá trị không chỉ là “regex trông đúng”. Bạn cần **Context** với host/path chính xác, đưa context vào **Scope**, dùng **Protected mode**, phân biệt các tầng **Exclude**, và kiểm thực tế rằng tool **không chạm URL cấm nhưng vẫn đến được URL cần test bằng đúng danh tính**. URL được tìm thấy không có nghĩa security assertion đã chạy; 0 alerts không có nghĩa ứng dụng sạch. Thiết lập context, phạm vi và URL loại trừ phải gắn với permission, môi trường thử, coverage, evidence và quality gate để DAST vừa an toàn vừa hữu ích trong CI/CD.
