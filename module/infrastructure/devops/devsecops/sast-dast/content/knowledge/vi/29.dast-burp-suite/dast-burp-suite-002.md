# Khám phá ứng dụng bằng lưu lượng duyệt và sơ đồ mục tiêu

Một nhóm DevSecOps được giao rà soát ứng dụng đặt hàng đang chạy trên môi trường staging. Người kiểm thử mở Burp Suite, nhìn thấy trang chủ và thấy **Site map** có nhiều nhánh URL. Họ lập tức ghi “đã khám phá toàn bộ ứng dụng”. Tuy nhiên, phiên duyệt thực tế chưa đăng nhập, API đơn hàng chỉ được gọi sau khi vào tài khoản, một số request đi thẳng từ trình duyệt tới dịch vụ khác mà không qua proxy, và Site map chứa cả URL CDN ngoài phạm vi. Tuyên bố “đã khám phá toàn bộ” vì vậy **không có bằng chứng hỗ trợ**.

Khám phá bề mặt tấn công bằng Burp Suite không phải chỉ mở trang và đếm URL. Đó là quy trình **đưa lưu lượng hợp lệ qua proxy, quan sát request/response trong HTTP history, tổ chức các host/đường dẫn trong Target Site map, ràng buộc scope và xác minh những hành trình/role/fixture đã thực sự được truy cập**. Đầu ra có giá trị nhất không phải một cây URL đẹp mắt, mà là **bản đồ có nguồn gốc và giới hạn rõ ràng**, giúp lựa chọn trường hợp DAST tiếp theo.

Trong module **DEVSECOPS_SAST_DAST**, người học phân biệt **SAST** (phân tích mã nguồn và luồng dữ liệu bằng công cụ như Semgrep, CodeQL) với **DAST** (quan sát/kiểm tra hành vi ứng dụng đang chạy bằng Burp Suite, OWASP ZAP và các phép kiểm thử runtime). Bài thuộc chương **DAST với Burp Suite**, tập trung vào chủ đề **“Khám phá ứng dụng bằng lưu lượng duyệt và sơ đồ mục tiêu”**. Kỹ năng này là nền để đọc và xác minh finding, phân biệt false positive/coverage gap và thiết kế những kiểm tra hợp lệ trong CI/CD.

> **Nguyên tắc cốt lõi:** một URL xuất hiện trong Site map không có nghĩa nó đã được kiểm tra đầy đủ; một request trong HTTP history không có nghĩa người kiểm thử đã xác minh đúng user/role; và “không có alert” không đồng nghĩa “không có lỗ hổng”. Mỗi kết luận phải đi kèm **target, phiên, method, response, oracle và tình trạng coverage**.

**Phạm vi an toàn:** chỉ dùng lab/staging có quyền kiểm thử cụ thể, tài khoản test và dữ liệu giả. Không lén đưa lưu lượng cá nhân/người dùng khác qua proxy, không tự bật các tính năng crawl/audit/scan tự động lên production hoặc host ngoài scope. Những đường dẫn `example.test` và tài khoản trong bài là dữ liệu minh họa. Tên menu, vị trí điều khiển và tính năng Burp Suite có thể khác tùy bản phát hành và edition; cần đối chiếu giao diện/bản quyền của môi trường đang dùng trước khi thực thi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích đường đi **browser → Burp Proxy → ứng dụng** và sự khác biệt giữa *quan sát thụ động*, *khám phá bằng duyệt thủ công* và *gửi request kiểm thử chủ động*.
2. Tạo/khởi động dự án Burp phù hợp, kiểm tra proxy listener và sử dụng **Burp's browser** hoặc cấu hình một browser test riêng.
3. Đọc **Proxy → HTTP history**: method, host, path, status, MIME, redirect, request/response, session và thời điểm.
4. Đọc **Target → Site map**, phân biệt URL đã quan sát, URL được suy ra từ nội dung và URL đã thật sự được kiểm chứng.
5. Định nghĩa/kiểm tra **Target scope** và lọc in-scope mà không biến host CDN/SSO ngoài quyền thành mục tiêu quét.
6. Xây bản kiểm kê endpoint theo **host, method, normalized path, API version, role/tenant, fixture, response và evidence ref**.
7. Nhận ra khoảng trống khi browser chỉ tới login, cache/service worker trả nội dung, GraphQL/WebSocket không hiển thị như REST path hoặc trạng thái ứng dụng chưa được kích hoạt.
8. Ghi nhận sự khác biệt giữa **HTTP 200 của API thật**, **200 HTML trang đăng nhập sau redirect**, 401/403 của positive/negative controls và 404 do sai fixture.
9. Bảo vệ dữ liệu trong Burp project/history, không đưa cookies, tokens, request bodies hoặc thông tin khách hàng lên báo cáo chia sẻ rộng.
10. Bàn giao bản đồ khám phá thành kế hoạch kiểm thử DAST và CI/CD có tiêu chí coverage, trạng thái hợp lệ và giới hạn rõ ràng.

## 2. Burp Suite trong quy trình SAST/DAST

### 2.1. Burp nhìn thấy gì?

Burp Suite có một proxy HTTP(S) trung gian. Browser hoặc HTTP client được cấu hình gửi request qua listener, Burp nhận request, chuyển tiếp tới ứng dụng và quan sát response:

```mermaid
flowchart LR
    C["Browser test / HTTP client"] -->|"HTTP(S) proxy"| B["Burp Proxy listener"]
    B -->|"Forward traffic"| T["Ứng dụng lab/staging"]
    T -->|"Response"| B
    B -->|"Response"| C
    B -.-> H["Proxy HTTP history"]
    H -.-> M["Target Site map"]
    M -.-> I["Endpoint inventory + coverage"]
```

Luồng trong sơ đồ là **quan sát traffic đi qua proxy**. Burp không tự nhìn thấy toàn bộ traffic chỉ vì đang mở cùng lúc với browser. Nếu browser/client bỏ qua proxy, dùng cache hoặc gọi một đường mạng khác, History có thể thiếu request.

### 2.2. Burp Proxy, HTTP history, Site map và scope khác nhau thế nào?

| Thành phần | Câu hỏi trả lời | Điều không chứng minh |
| --- | --- | --- |
| **Proxy listener** | Client có điểm trung gian để gửi HTTP(S) request không? | Request đã thật sự đi qua và tới đúng app |
| **Intercept** | Có tạm giữ request/response để xem/sửa trước khi forward không? | Việc Intercept off làm mất lịch sử |
| **HTTP history** | Burp đã quan sát những HTTP messages nào? | Đã thử mọi role, method hoặc security hypothesis |
| **Target Site map** | Những host/path và nội dung liên quan nào được Burp tổ chức/biết đến? | Mọi node đã được gọi và nhận response hợp lệ |
| **Target scope** | URL nào được người kiểm thử đánh dấu thuộc phạm vi quan tâm/kiểm thử? | Phép kiểm thử pháp lý/vận hành đã được cấp quyền cho mọi thao tác |
| **Repeater/other testing tools** | Có thể gửi lại/chỉnh request theo quyền để kiểm tra một hypothesis? | Mọi replay đều vô hại hoặc được phép |
| **Scanner/crawler** | Có thể mở rộng khám phá/audit theo edition/config? | Kết quả tự động bao phủ mọi business state |

**Lưu ý edition:** Burp Suite Community hỗ trợ mạnh việc quan sát/kiểm thử thủ công, trong khi một số khả năng tự động hóa crawl/audit/scanning, quản trị tập trung hoặc tích hợp pipeline gắn với edition/sản phẩm cụ thể. Không giả định một nút hoặc API tự động luôn có trong bản bạn đang dùng, và không coi việc có license là bằng chứng scanner đã chạy đúng.

### 2.3. SAST và DAST bổ sung nhau

| Câu hỏi bảo mật | SAST (Semgrep/CodeQL) | DAST (Burp/browser và test oracle) |
| --- | --- | --- |
| Input có đi tới SQL execution sink? | Tìm đường source → transform → sink trong code | Kiểm tra hành vi endpoint thật trên build/test data phù hợp |
| API có kiểm tra quyền theo object/tenant? | Tìm code path/callsite liên quan, nhưng phụ thuộc rule/model | Dùng hai test users và expected results để chứng minh invariant |
| Output có khả năng XSS? | Tìm output/DOM sinks và encoding context | Xem response/DOM trong browser test, xác minh trong context |
| API nào tồn tại/được gọi? | Source routes có thể được khai báo hoặc đăng ký động | HTTP history/Site map thể hiện traffic đã quan sát/khám phá |
| Ứng dụng test có đúng build? | Phân tích commit/repository | Cần bằng chứng deployment digest/build marker, không chỉ URL |
| Kết quả “0 findings” có ý nghĩa? | Chỉ khi parse/extraction/coverage hợp lệ | Chỉ trong traffic, role, fixture và checks đã thực sự chạy |

Không dùng một request Burp trả `200` để bác bỏ một finding CodeQL ở route chưa được truy cập, hoặc lấy một warning SAST làm bằng chứng một hành vi runtime đã khai thác được.

## 3. Chuẩn bị môi trường và ranh giới an toàn

### 3.1. Danh mục đầu vào

Trước khi khởi chạy, ghi:

- **Mục tiêu được cho phép:** host, scheme, port, API version, path và loại tác vụ được phép.
- **Deployment:** môi trường, artifact digest/commit marker, thời điểm deploy, health check.
- **Người kiểm thử:** test identity, quyền truy cập, kênh liên hệ owner, cửa sổ kiểm thử.
- **Traffic plan:** hành trình chỉ đọc, positive/negative controls, role/tenant, test fixture.
- **Không được thử:** payment thực, gửi email/webhook bên ngoài, delete/role change không có rollback, host ngoài hợp đồng.
- **Khả năng khôi phục:** fixture reset, stop criteria nếu 429/5xx, app unhealthy, dữ liệu biến đổi bất thường.
- **Lưu bằng chứng:** project/history ở vị trí được phép, raw restricted, sanitized summary, retention.

**Khám phá bằng trình duyệt vẫn có thể thay đổi state**, ví dụ nút “đặt hàng”, GET logout hoặc GET dùng để thay trạng thái trong ứng dụng thiết kế sai. Không duyệt mọi nút chỉ để làm Site map đầy lên.

### 3.2. Topology minh họa cho lab

| Thành phần | Giá trị mẫu | Vai trò |
| --- | --- | --- |
| Ứng dụng lab | `http://127.0.0.1:3000` | HTTP target |
| Burp proxy listener | `127.0.0.1:8080` | Browser/cURL kết nối proxy |
| Browser | Burp's browser/profile lab riêng | Nguồn tạo request được phép |
| API sức khỏe | `GET /health` | Positive control nếu app có route |
| API đọc dữ liệu | `GET /api/catalog` | Endpoint minh họa, không đổi state |
| Scope | Chỉ loopback host/port của app lab | Bảo đảm host ngoài không được scan |
| Role/test fixture | Không bắt buộc ở demo public | Thêm vào khi test ứng dụng có login |

Những địa chỉ trên chỉ dùng nếu có app thực sự chạy ở 3000 và listener Burp ở 8080. Burp cũng có thể dùng 8080 cho listener mặc định, nhưng **phải đọc cấu hình thực của instance**, không dựa vào mặc định nếu có port conflict. **127.0.0.1 trong container là chính container**, không tự trỏ tới host khác.

### 3.3. Quy tắc phạm vi không được bỏ qua

1. Được phép **quan sát một flow** không tự cho phép **quét chủ động** mọi host xuất hiện trong flow.
2. IdP/SSO/CDN của bên thứ ba có thể xuất hiện trong History nhưng phải có scope/permission riêng.
3. Một hostname thuộc scope không tự cho phép mọi HTTP method hay mọi trạng thái nghiệp vụ.
4. Đưa URL vào Target scope là cấu hình công cụ, **không phải hợp đồng cho phép kiểm thử**.
5. Dùng browser lab riêng, không tự cấu hình proxy toàn hệ thống khiến traffic cá nhân bị thu.
6. Không tự động chạy crawl/audit/Intruder/Repeater với request state-changing khi chưa có dữ liệu giả và approval.

### 3.4. Dữ liệu nhạy cảm có thể xuất hiện dù chỉ duyệt

HTTP history có thể chứa Authorization header, cookie, reset link, CSRF token, request body có PII hoặc response lộ dữ liệu nội bộ. Vì vậy:

- chỉ dùng test identities và synthetic data;
- không copy raw token/cookie vào ticket, slide hoặc wiki mở rộng;
- chia sẻ summary có **redaction theo field/context**, không chỉ thay một header;
- dùng nơi lưu trữ được bảo vệ và retention có thời hạn;
- dừng ngay nếu proxy vô tình bắt traffic ngoài scope.

## 4. Khởi tạo Burp và xác minh đường proxy

### 4.1. Chọn project và nơi lưu

Mở Burp Suite đã được tổ chức cho phép. Tùy edition/version, Burp có thể cho chọn **temporary project** hoặc project được persist, cùng một số cấu hình dự án/người dùng. Đừng hứa mọi tùy chọn lưu project đều có trong mọi edition.

Với buổi lab ngắn, temporary project giảm nhu cầu giữ dữ liệu. Với dự án cần đối chiếu History/Site map qua nhiều buổi, lựa chọn lưu phù hợp phải được **cho phép và bảo vệ**. Một project file có thể chứa raw HTTP requests và dữ liệu đăng nhập thử nghiệm; không commit lên repository hoặc chia sẻ bằng link công khai.

### 4.2. Kiểm tra proxy listener

Trong giao diện Burp thường có khu vực **Proxy → Proxy settings** (hoặc **Options** ở bản cũ) cho cấu hình listener. Đọc địa chỉ và cổng thực, ví dụ:

```text
Proxy listener: 127.0.0.1:8080
Enabled/Running: yes
Lab target: http://127.0.0.1:3000
HTTP(S) interception: limited to test profile
```

Nếu cổng 8080 đã được app hoặc proxy khác sử dụng, chọn cổng trống được phê duyệt và cập nhật browser/cURL tương ứng. Không bind mọi interface hoặc bỏ firewall để giải quyết lỗi loopback.

### 4.3. Sử dụng Burp's browser

Một đường ít gây lỗi là sử dụng **Burp's browser** được công cụ tích hợp để gửi lưu lượng qua Burp. Thường có thể khởi chạy trong khu vực **Proxy → Intercept** hoặc điều khiển **Open browser** tương đương. Trên giao diện/bản phát hành khác, vị trí có thể thay đổi.

1. Mở browser test từ Burp.
2. Truy cập một URL lab read-only đã được owner cho phép.
3. Trong Burp, mở **Proxy → HTTP history**.
4. Xác minh request method, host, path, status, response tương ứng.
5. Nếu History trống, chưa kết luận proxy đã hoạt động; kiểm tra đúng instance/profile.

Burp's browser có thể giúp thiết lập proxy và xử lý chứng chỉ kiểm thử thuận tiện hơn browser tự cấu hình. Tuy nhiên, **vẫn phải xác minh request thực sự vào HTTP history** và ứng dụng trả response đúng.

### 4.4. Intercept off không có nghĩa ngừng ghi history

Burp Proxy có nút điều khiển **Intercept on/off**. Khi bật, Burp có thể **giữ** request/response để bạn xem hoặc chỉnh trước khi gửi tiếp. Đó không phải thao tác bắt buộc cho khám phá thụ động.

Đối với hành trình duyệt đầu tiên, nên để **Intercept off** nếu không cần chỉnh request; HTTP history vẫn có thể ghi những HTTP messages đi qua proxy. Nếu browser cứ xoay vòng/chờ, xem có request nào đang bị giữ và chỉ forward/drop theo tình huống được phép. Không thử sửa request nhạy cảm chỉ để hiểu giao diện.

### 4.5. Cấu hình browser thủ công khi cần

Trong một browser profile riêng cho lab:

```text
HTTP proxy: 127.0.0.1
Port: 8080
HTTPS proxy: Burp listener tương ứng nếu browser hỏi riêng
No proxy / bypass: kiểm tra host lab không bị bỏ qua
Browser profile: synthetic test only
```

Một số browser/OS có quy tắc **bypass localhost/127.0.0.1**; browser vẫn mở app được nhưng Burp không thấy traffic. Với những môi trường này, dùng Burp's browser hoặc cấu hình bypass cho riêng profile lab theo policy, không đổi proxy toàn hệ thống một cách tùy tiện.

### 4.6. HTTPS và CA của Burp

Để quan sát nội dung HTTP bên trong HTTPS trong lab, browser thường phải tin **CA certificate của Burp** phù hợp instance. Burp's browser có thể tự chuẩn bị điều kiện này; nếu dùng browser thủ công, cần làm theo luồng xuất CA của Burp (trên các bản phổ biến có trang `http://burpsuite` khi qua proxy hoặc mục chứng chỉ trong Proxy settings) và import **chỉ vào profile test**.

Không import CA interception vào trust store toàn hệ điều hành nếu không cần, không gửi private key/CA material cho người ngoài và không giải quyết lỗi bằng cách tắt xác minh TLS rộng. Với mTLS, certificate pinning hoặc ứng dụng mobile, không phải mọi traffic đều có thể intercept hợp lệ; ghi **coverage gap** và dùng phương pháp được cấp quyền thay thế.

Khi browser proxy HTTPS, chứng chỉ mà browser thấy có thể do Burp trình bày trong lab. **Không suy từ chứng chỉ đó rằng chứng chỉ trực tiếp trên server cũng có thuộc tính tương tự**; đánh giá cấu hình TLS thật cần phép kiểm tra riêng.

## 5. Xác minh browser và HTTP client thực sự đi qua Burp

### 5.1. Bắt đầu bằng positive control chỉ đọc

Để kiểm tra proxy, chọn endpoint read-only có kết quả mong đợi, ví dụ:

```http
GET /health HTTP/1.1
Host: 127.0.0.1:3000
Accept: application/json
```

Một endpoint sức khỏe **chỉ có giá trị nếu lab thật sự cung cấp**. Trước khi đưa qua Burp, kiểm tra truy cập trực tiếp; nếu app không chạy hoặc route trả 404, đừng gán lỗi cho Burp.

Kỳ vọng từ một lab có endpoint ấy:

```text
Client:  Burp's browser, profile lab hoặc cURL
Target:  http://127.0.0.1:3000/health
Burp:    Proxy → HTTP history có GET /health mới
Status:  200 (nếu lab thiết kế như vậy)
MIME:    application/json
Body:    expected synthetic health object
```

Đây là **oracle minh họa**, không phải response mặc định của mọi ứng dụng. HTTP 200 trả về login HTML, fallback HTML shell hoặc một trang proxy error **không thỏa oracle JSON**.

### 5.2. Đối chiếu cURL direct và proxied

Nếu máy có cURL và hai tiến trình đang chạy trên các cổng mẫu, dùng:

```bash
# Không đi qua proxy: kiểm tra bản thân ứng dụng lab.
curl --noproxy "*" --max-time 10 --include \
  http://127.0.0.1:3000/health

# Qua Burp Proxy; --noproxy "" tránh bypass localhost theo môi trường.
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --max-time 10 \
  --header "X-Lab-Trace: burp-discovery-001" \
  --include \
  http://127.0.0.1:3000/health
```

Nếu sử dụng Windows PowerShell, có thể gọi `curl.exe` để chọn binary cURL thay vì alias trong một số bản PowerShell:

```powershell
curl.exe --proxy http://127.0.0.1:8080 --noproxy "" --max-time 10 --include http://127.0.0.1:3000/health
```

Lệnh gửi **request kiểm tra sức khỏe**, không phải payload khai thác. Header `X-Lab-Trace` dùng giá trị giả để đối chiếu History với một run cụ thể. Không đưa password/token thật vào command line vì shell history/process logs có thể lưu chúng.

### 5.3. Bốn kết quả cần phân biệt

| Direct app | Qua Burp | HTTP history | Diễn giải |
| --- | --- | --- | --- |
| Đúng oracle | Đúng oracle | Có request hiện tại | **Proxy path PASS** cho request này |
| Đúng oracle | Connection refused | Không có | Listener sai host/port hoặc chưa chạy |
| Đúng oracle | Proxy báo upstream fail | Có request/error | Burp→target, DNS/network hoặc proxy chain lỗi |
| Sai oracle | Sai oracle | Có hoặc không | Sửa/kiểm tra app trước khi đánh giá proxy |
| Đúng oracle | Đúng oracle | Không có | Sai Burp instance, bypass, cache hoặc filter History |

Nếu chỉ thấy một message cũ có cùng path, không được dùng làm bằng chứng run mới. Đối chiếu timestamp, request ID, trace marker và target.

### 5.4. Khi nào Intercept nên bật?

**Intercept off** phù hợp cho duyệt khám phá và đọc History không làm gián đoạn browser. Chỉ bật Intercept nếu cần học cách xem/chỉnh một request **đã được cho phép**; khi đó hiểu request có thể bị giữ cho tới khi bạn forward/drop. Với workflow đăng nhập hoặc state-changing operation, chỉnh các trường HTTP thiếu hiểu biết có thể làm hỏng phiên hoặc dữ liệu thử.

### 5.5. Lưu ý với localhost, container và service worker

- Browser có thể bypass proxy khi target là localhost.
- Nếu Burp chạy trong container, `127.0.0.1` của Burp chỉ chính container. Phải xác định network namespace và địa chỉ service.
- Browser có cache/service worker có thể hiển thị trang mà **không gửi request HTTP mới**.
- Một script gọi API trực tiếp từ backend/CLI không tự đi qua proxy của browser.
- Burp Proxy cũng không tự quan sát traffic không phải HTTP(S) đi trên protocol khác.

Khi History trống, giải quyết **đường đi của request** trước khi bàn về khả năng phát hiện lỗ hổng.

## 6. Đọc Proxy HTTP history có hệ thống

### 6.1. History là bằng chứng của traffic đã quan sát

Vào **Proxy → HTTP history** trong Burp. Mỗi mục thường đại diện một HTTP request/response được proxy quan sát; các cột, bộ lọc, tab Request/Response và Inspector có thể thay đổi theo bản phát hành.

Một entry cần được đọc theo chuỗi:

```text
Request time / run marker
  → Scheme + host + port
  → HTTP method + normalized path + query
  → Request headers/body + content type
  → Response status + headers/body
  → Redirect chain + final resource type
  → Auth identity/role/tenant (nếu được kiểm chứng)
  → Owner, hypothesis và evidence reference
```

Việc Burp có mục History cho request không tự bảo đảm **toàn bộ body đã được thu**, việc kiểm thử đã xong hoặc test user đúng role. Nếu response fail/timeout hoặc TLS intercept không thành công, cần ghi trạng thái quan sát tương ứng.

### 6.2. Đọc các cột mà không suy quá mức

| Thông tin quan sát | Ví dụ | Ý nghĩa/giới hạn |
| --- | --- | --- |
| Host/scheme/port | `http://127.0.0.1:3000` | Địa chỉ đích mà client gọi; phải so với scope |
| Method | GET, POST, PUT, DELETE | Quyết định thao tác có thể đổi state; path giống nhau chưa đủ |
| URL/path/query | `/api/orders/ORDER-A?view=summary` | Biết route/parameter cụ thể đã đi qua |
| Request Content-Type | `application/json` | Định dạng body; không chứng minh schema hợp lệ |
| Status | 200, 302, 401, 403, 404, 429, 5xx | Phải đối chiếu expected oracle và redirect chain |
| MIME/response type | JSON, HTML, JS, CSS, ảnh | Giúp lọc noise nhưng không tự nói security coverage |
| Request/response length | Vài byte hoặc lớn | Gợi ý loại tài nguyên, không là bằng chứng đầy đủ |
| Time/duration | Timestamp, latency | Hữu ích khi so build/health, không kết luận lỗi nếu đơn lẻ |
| Notes/comment (nếu có) | `GET catalog OK` | Dữ liệu triage của người kiểm thử, không thay raw evidence |

Một `404` có thể là route không tồn tại, fixture sai hoặc cơ chế tránh lộ sự tồn tại của resource. Một `403` có thể là **negative authorization test thành công** hoặc **positive control thất bại**. Chỉ status code không đủ để kết luận.

### 6.3. Chọn Request và Response

Để hiểu một entry, nên kiểm tra:

1. URL có phải API/route được phép không?
2. Header `Accept`, `Content-Type` và auth context có phù hợp flow?
3. Body có đúng schema/fixture giả không?
4. Response có phải dữ liệu nghiệp vụ như kỳ vọng, hay login HTML?
5. Có redirect tới SSO/CDN/host khác không?
6. Browser còn đang ở phiên người dùng test nào?
7. Có trường nào cần redact trước khi chia sẻ evidence?

Không dùng nút gửi lại request chỉ để xem Response — History đã lưu nội dung quan sát đủ cho nhiều mục đích. Replay có thể phát sinh side effects; mọi thao tác gửi lại phải có scope và phương án an toàn.

### 6.4. Dùng bộ lọc để giảm noise, không xóa dữ liệu

Một hành trình trang chủ có thể tạo hàng chục requests cho CSS/JS/fonts/images. Để tập trung vào API, thường có thể lọc theo **scope, MIME, method, status, host hoặc chuỗi URL** tùy giao diện. Ví dụ:

- chỉ hiện host lab;
- ưu tiên JSON/XHR/fetch requests;
- tạm ẩn ảnh/fonts và tài nguyên static;
- tìm các POST/PUT/PATCH/DELETE đã được tạo trong phiên lab;
- lọc 30x/401/403/429/5xx để kiểm tra redirect/auth/health.

**Filter không đồng nghĩa dữ liệu bị xóa.** Khi tìm endpoint bị thiếu, hãy kiểm tra bộ lọc trước. Ngược lại, bật tùy chọn chỉ hiển thị in-scope items không có nghĩa Burp không ghi nhận traffic ngoài scope; quyền và data handling vẫn phải quản lý.

### 6.5. Ghi nhận redirect chain

Một API bảo vệ có thể:

```text
GET /api/orders/ORDER-A
  → 302 Location: /login
GET /login
  → 200 text/html (trang đăng nhập)
```

Nếu chỉ nhìn HTTP 200 cuối cùng, người kiểm thử có thể ghi sai rằng API trả thành công. Để xác minh API thật, cần **positive control** cho user được phép, response đúng Content-Type/schema, subject/role/tenant và fixture.

### 6.6. Nhóm request bằng logic, không bằng số thứ tự dòng

Một hành trình login/catalog/orders có thể có nhiều requests cùng path:

```text
GET  /login                 (anonymous)
POST /login                 (test login; nếu được phép)
GET  /api/me                (authenticated role A)
GET  /api/catalog           (role A)
GET  /api/orders/ORDER-A    (role A, positive)
GET  /api/orders/ORDER-A    (role B, negative)
```

Hai request cuối cùng có cùng method/path nhưng **khác principal/tenant và expected result**. Khi tổng hợp, không gộp chúng thành “đã kiểm tra GET /api/orders/{id} một lần” rồi bỏ qua ý nghĩa authorization.

### 6.7. History có thể chứa cả traffic của run cũ

Với project được lưu/mở lại, một số request có thể thuộc phiên trước khi deploy bản mới. Khi ghi bằng chứng, cần **run ID, timestamp, deployment version và test profile**. Không dùng request cũ của image A để kết luận trạng thái security của image B.

## 7. Hiểu Target Site map: nguồn khám phá và giới hạn

### 7.1. Site map khác HTTP history

Trong khu vực **Target → Site map**, Burp thường tổ chức host và paths theo cấu trúc cây. Tùy hành vi công cụ, các node có thể đến từ **HTTP requests quan sát**, liên kết/biểu mẫu/nguồn tham chiếu được trích ra hoặc những thao tác khám phá/crawl được thực hiện. Vì vậy Site map giúp **định hướng cấu trúc**, còn History là nguồn hữu ích để truy xuất **message cụ thể**.

Ví dụ cây mục tiêu:

```text
http://127.0.0.1:3000
├── /
├── /health
├── /catalog
├── /api
│   ├── /catalog
│   ├── /orders
│   │   └── /ORDER-A
│   └── /me
└── /static
    └── /app.js
```

Một nhánh `/api/orders/ORDER-A` có thể được quan sát vì browser đã gọi nó, trong khi một URL khác có thể chỉ được tham chiếu trong HTML hoặc JavaScript. Không gắn cùng một nhãn **TESTED** cho mọi node.

### 7.2. Phân cấp mức độ bằng chứng cho một URL

| Trạng thái do nhóm định nghĩa | Có căn cứ gì? | Còn thiếu gì? |
| --- | --- | --- |
| **DISCOVERED_REFERENCE** | Có liên kết, script, schema hoặc thông tin gợi ý URL | Chưa chắc route tồn tại/đã gọi |
| **OBSERVED_REQUEST** | Có HTTP request đi qua proxy | Chưa biết response có đúng oracle không |
| **RESPONDED** | Có response ghi nhận | Có thể là login, 404, error, wrong build |
| **VALID_POSITIVE_CONTROL** | Đúng build, role, fixture, schema và expected response | Chưa chắc đã kiểm thử security hypothesis |
| **SECURITY_CHECKED** | Có test oracle cho một security invariant cụ thể | Không suy ra các invariant khác đã kiểm tra |
| **PARTIAL/NOT_TESTED** | Scope/role/method/fixture thiếu hoặc không hợp lệ | Cần bổ sung/handoff |

Đây là **mô hình phân loại nội bộ**, không phải status mặc định của Burp. Không nói rằng Site map có sẵn cột “SECURITY_CHECKED” ở mọi edition.

### 7.3. Vì sao cây URL không thay inventory method?

Một API REST có thể dùng cùng path cho nhiều methods:

```text
GET    /api/orders/{id}   → đọc order
PATCH  /api/orders/{id}   → cập nhật order
DELETE /api/orders/{id}   → xóa order
```

Chỉ nhìn một node `/api/orders/{id}` không đủ nói **GET/PATCH/DELETE đã được thử**, cũng không nói các role tương ứng. Site map là giao diện khám phá; inventory cần **method** như một chiều riêng.

### 7.4. Chứng cứ ưu tiên khi đưa node Site map vào kế hoạch

Với mỗi URL/path đáng quan tâm:

1. Ghi **nguồn khám phá**: History request, link, script, form, schema, tester note.
2. Kiểm tra host/scheme/port có thuộc scope không.
3. Xem đã có request tương ứng trong History chưa.
4. Xem response có đúng app build/role/fixture không.
5. Xác định HTTP method và parameter/body type.
6. Chọn security hypothesis và test oracle cần thiết.
7. Gắn owner/evidence ref, ghi phần còn thiếu.

Không tạo request giả hoặc active crawl chỉ để “làm đầy” Site map khi chưa có quyền và test fixture.

### 7.5. Site map có thể chứa URL ngoài scope

Trong trang web thực tế có thể có:

```text
app.staging.example.test          ← ứng dụng được duyệt
identity.example.test             ← IdP test, có thể chỉ dùng login
cdn.example.test                  ← tải JS/images
analytics.third-party.example     ← bên thứ ba, ngoài phạm vi
```

Danh sách host là minh họa và không tự phân quyền. Chỉ vì host xuất hiện trong Site map/History **không có nghĩa được phép scan host ấy**, nhất là khi đó là bên thứ ba. Phải tách **traffic observed**, **in-scope inventory** và **approved active test target**.

### 7.6. Chọn filter để Site map có ích

Thực hành có thể:

- lọc chỉ in-scope host;
- tách static assets khỏi API/business routes;
- xem các URL có lỗi/response đáng chú ý;
- đối chiếu đường mới xuất hiện sau mỗi journey;
- ghi lại node không có request/response hợp lệ.

Khi filter làm tree trông “đẹp”, phải nhớ **out-of-scope traffic và missing routes không tự biến mất khỏi thực tế**. Lưu danh sách các khoảng trống/ngoại lệ ở phần biên bản.

## 8. Định nghĩa Target scope và kiểm tra thật

### 8.1. Scope giúp giảm lỗi nhưng không thay phê duyệt

Burp có phần **Target → Scope** hoặc cấu hình scope tương đương theo bản phát hành. Bạn có thể include/exclude host, path và những thành phần URL với cơ chế cụ thể của phiên bản. Đừng xem scope như một danh sách URL tự động được pháp lý cho phép; đó là **cách biểu diễn phạm vi đã được duyệt trong công cụ**.

Một nguyên tắc lab:

```text
Allowed host: 127.0.0.1
Allowed port: 3000
Allowed scheme: http
Allowed actions: manual read-only navigation
Disallowed: external IdP/CDN active testing
Active scan/crawl: not authorized in this exercise
```

Trong ứng dụng staging thật, scope phải được owner/pháp chế/quy trình bảo mật chấp thuận theo chính sách tổ chức và nên có network boundary phù hợp.

### 8.2. Thiết lập scope theo các bước

1. Lấy danh sách host/paths đã được phê duyệt; không suy scope từ toàn Site map.
2. Trong Target, thêm include phù hợp **scheme + host + port + path** theo UI của Burp.
3. Thêm exclude cho URL có thể gây tác động hoặc host/route không thuộc permission.
4. Kiểm tra host/path có query, trailing slash, mixed case hoặc port khác.
5. Bật filter chỉ hiện in-scope items khi phân tích, **nhưng không coi filter là block network**.
6. Test một URL **được include** và vài URL **phải loại** bằng cách kiểm tra đánh dấu scope, không gửi request ngoài quyền.
7. Ghi scope version và reviewer/approver vào biên bản.

Ví dụ một URL pattern có thể bao gồm path `/api/` nhưng bỏ sót `/API/` tùy matching semantics, hoặc vô tình bao luôn `/api/admin/delete`. Cần đánh giá path theo quyền và business action, không chỉ dùng regex/cú pháp đúng.

### 8.3. Test scope mà không tấn công target ngoài quyền

Có thể dùng **kiểm tra cấu hình URL match** hoặc xem đánh dấu in-scope của những URL tham chiếu, thay vì tự gửi request tới host không được cấp quyền. Một bảng kiểm:

| URL minh họa | Expected membership |
| --- | --- |
| `http://127.0.0.1:3000/health` | IN_SCOPE |
| `http://127.0.0.1:3000/api/catalog` | IN_SCOPE |
| `http://127.0.0.1:3001/health` | OUT_OF_SCOPE nếu port không cho phép |
| `https://127.0.0.1:3000/health` | OUT_OF_SCOPE nếu chỉ HTTP được duyệt |
| `https://idp.example.test/login` | OUT_OF_SCOPE cho active testing |

**Quan sát redirect login** sang IdP có thể cần thiết để hiểu flow, nhưng điều đó không cho phép gửi payload thử bảo mật tới IdP.

### 8.4. Method, role và business state vẫn cần kiểm soát riêng

Một URL pattern chỉ mô tả **địa chỉ**; nó không bảo đảm:

- request dùng GET thay vì POST/DELETE;
- body chứa synthetic data thay vì dữ liệu thật;
- principal có quyền nào;
- thao tác có side effects hay không;
- repeated requests có idempotent không;
- browser auto-follow links hoặc script có kích hoạt hành động khác không.

Vì vậy scope an toàn cần thêm **hành trình duyệt đã duyệt, HTTP method/action allowlist, role/tenant fixtures, throttling và stop policy**. Đặc biệt, không xem một URL được chọn trong Burp là phép thử an toàn cho mọi thao tác.

### 8.5. Scope khi sử dụng SSO và tài nguyên bên thứ ba

Một ứng dụng có thể redirect người dùng lab sang IdP test. Phân loại:

| Hoạt động | Có thể cần | Điều kiện |
| --- | --- | --- |
| Theo dõi redirect để xác minh login flow | Quan sát được phép | Bảo vệ auth codes/cookies |
| Duyệt ứng dụng sau login | Ứng dụng thuộc scope | Test identity/role, expected API response |
| Scan active IdP, CDN hoặc analytics | Không mặc định | Cần permission riêng của owner host |
| Lưu raw request/response từ IdP | Hạn chế tối đa | Quyền, redaction, retention theo classification |

Để tránh thu traffic ngoài ý muốn, dùng **browser profile lab** và chỉ mở những hành trình đã xác định.

## 9. Khám phá ứng dụng theo hành trình và trạng thái đăng nhập

### 9.1. Một route không chỉ là path

Một endpoint có thể trả kết quả khác theo:

- trạng thái **chưa đăng nhập / đã đăng nhập / phiên hết hạn**;
- role (customer, support, admin) và tenant;
- API version, header `Accept`, `Content-Type`;
- dữ liệu fixture có tồn tại hay không;
- luồng nghiệp vụ trước đó đã hoàn thành chưa;
- HTTP method và body;
- build được triển khai tại thời điểm truy cập.

Ví dụ cùng một path `/api/orders/ORDER-A`:

| Trạng thái | Request | Expected oracle |
| --- | --- | --- |
| Anonymous | GET đơn hàng giả | 401 hoặc redirect theo API contract; không lộ data |
| Alice, tenant A, owner | GET đơn hàng của Alice | 200 JSON chứa đúng fixture |
| Bob, tenant B | GET đơn hàng Alice | Từ chối và không tiết lộ dữ liệu tenant A |
| Alice, session expired | GET đơn hàng | 401/redirect, **không** coi là positive test |
| Alice, order không tồn tại | GET ID không có trong fixture | 404 theo contract |

Các oracle là ví dụ; ứng dụng thật có thể dùng status khác theo chính sách. Kiểm thử authorization phải dựa **contract và data leakage invariant**, không chỉ ép một status cụ thể.

### 9.2. Lập hành trình duyệt có thể tái hiện

Một hành trình chuẩn cho app lab có login:

```text
Journey J1 — Read owned order
Environment: isolated staging
Build: immutable image digest D_test
Actor: alice-test, tenant A
Fixture: ORDER-A exists, owned by alice-test

1. Open approved login flow (test identity only)
2. Verify GET /api/me → expected subject/role/tenant
3. Navigate to Orders list
4. Open ORDER-A detail
5. Verify GET /api/orders/ORDER-A → expected JSON fixture
6. Record Burp History request IDs, response status, MIME, time
7. Stop; no delete/payment/state-changing actions
```

Nếu app không có `/api/me`, dùng endpoint/session canary **tương đương, có oracle rõ**. Không đánh dấu route thành VALID_POSITIVE_CONTROL nếu request rơi về trang login.

### 9.3. Mỗi role cần một browser/session context tách biệt

Khi khám phá với Alice và Bob:

- dùng hai browser profiles test hoặc cơ chế quản lý phiên có thể phân biệt;
- tránh trộn cookies, auth headers và CSRF tokens;
- đặt nhãn run/user ở **biên bản** thay vì đăng tải raw token;
- xác minh canary sau mỗi lần login/logout/đổi role;
- kiểm tra có phải request trong History thực sự phát sinh dưới principal đang ghi không.

Burp HTTP history ghi HTTP messages, nhưng **không tự chứng minh con người nào đang sở hữu cookie đó**. Phải có bằng chứng từ test identity/canary và fixture, tránh kết luận quyền từ tên profile.

### 9.4. Positive control trước negative control

Ví dụ kiểm tra object-level authorization:

1. Alice GET ORDER-A thành công, đúng dữ liệu fixture.
2. Bob GET ORDER-A, kết quả phải từ chối hoặc không trả dữ liệu tenant A.
3. Một GET với token expired phải được phân biệt khỏi test của Bob.
4. Ghi request IDs và expected/actual result cho từng bước.

Nếu bước 1 thất bại vì ORDER-A không tồn tại, không có căn cứ nói bước 2 đã kiểm tra BOLA/IDOR. Nếu bước 2 trả 403 nhưng Bob cũng không login được, kết luận có thể là **AUTH_SETUP_INVALID**, chưa phải kiểm soát quyền theo object hiệu quả.

### 9.5. Duyệt thủ công theo nhiệm vụ, không theo “bấm mọi thứ”

Một cách lập plan:

| Hành trình | Role/tenant | Tập thao tác | Chứng cứ | Ranh giới |
| --- | --- | --- | --- | --- |
| Xem catalog | Guest | GET/read-only | History + JSON/HTML đúng | Không checkout |
| Xem đơn của mình | Customer A | Login test, GET | Canary + owned fixture | Không thay trạng thái đơn |
| Xem đơn tenant khác | Customer B | GET negative control | Denied/no data | Không dùng ID của người thật |
| Xem báo cáo | Support test | GET report | Role + data scope | Không export dữ liệu thật |
| Admin overview | Admin lab | GET overview | Canary + synthetic fixture | Không đổi quyền |

Mỗi hành trình giúp có **một nhóm endpoints đáng tin**, nhưng không có nghĩa đã kiểm tra tất cả security invariants của những endpoints ấy.

### 9.6. Khi session hết hạn giữa hành trình

Nếu HTTP history cho thấy:

```text
GET /api/me                  → 200 JSON alice-test
GET /api/orders/ORDER-A      → 200 JSON
GET /api/orders/ORDER-B      → 302 /login
GET /login                   → 200 HTML
```

Không gắn ORDER-B là “đã khám phá authenticated endpoint thành công”. Đánh dấu **PARTIAL_AUTH_COVERAGE**, ghi thời điểm session hết hạn, sửa refresh/SSO flow và thực hiện lại nếu được phép.

## 10. Khám phá SPA, API và các bề mặt không hiển thị trực tiếp

### 10.1. SPA: URL trên thanh địa chỉ không bằng request API

Trong single-page application (SPA), chuyển từ `/catalog` sang `/orders` có thể chỉ đổi route phía browser; dữ liệu được lấy bằng `fetch`/XHR tới endpoint khác. HTTP history có thể chỉ thấy:

```text
GET /                        → 200 HTML shell
GET /static/app.js           → 200 JavaScript bundle
GET /api/catalog             → 200 JSON
GET /api/orders?status=open  → 200 JSON
```

Đừng đưa `/orders` vào inventory như một API endpoint chỉ vì URL hiển thị trên browser. Ngược lại, một API `/api/orders` có thể rất quan trọng dù nó không nằm trên thanh địa chỉ.

Khi duyệt SPA, quan sát cả **browser Network panel** và **Burp HTTP history** để hiểu khác biệt: route client, request tới server, cached response và WebSocket.

### 10.2. JavaScript references là đầu mối, chưa phải traffic

JS bundle hoặc HTML có thể chứa các chuỗi trông như API:

```javascript
const API_BASE = "/api";
fetch(API_BASE + "/catalog");
const unusedEndpoint = "/api/admin/legacy-export";
```

Một đường xuất hiện trong JS có thể đã bị bỏ, chỉ chạy trong một feature flag, hoặc cần role/fixture khác. Phân loại **DISCOVERED_REFERENCE**, không tự chuyển thành **RESPONDED/TESTED**. Nếu cần kiểm chứng, đưa vào backlog có approval và một hành trình kiểm thử an toàn.

### 10.3. OpenAPI/GraphQL khác Site map thuần path

OpenAPI có thể liệt kê các operation chưa được browser gọi; đây là **danh mục thiết kế/contract**, không tự là kết quả DAST. Cần so:

```text
Contract operation:
  GET /api/orders/{orderId}
  POST /api/orders/{orderId}/cancel

Observed in Burp:
  GET /api/orders/ORDER-A: valid
  POST /api/orders/ORDER-A/cancel: not observed
```

Một GraphQL API có thể chỉ có path `POST /graphql` nhưng nhiều operation names, resolvers và field-level authorization paths. Inventory phải ghi **operation name/type/query shape, role và fixture**; đếm một path `/graphql` không phải 100% GraphQL coverage.

### 10.4. WebSocket và những kết nối kéo dài

Burp có thể hỗ trợ quan sát một số WebSocket traffic qua khu vực riêng tùy phiên bản, trong khi HTTP history thường cung cấp **handshake/HTTP layer**. Một WebSocket connection thành công không chứng minh mọi message types và authorization đã được thử. Cần:

- ghi host/path handshake, role/session;
- ghi message types/operations nếu có khả năng quan sát hợp lệ;
- phân loại những message chưa kiểm thử;
- không gửi message state-changing chỉ để làm inventory phong phú;
- bảo vệ tokens trong handshake và payload.

Các giao thức không phải HTTP(S), ví dụ message queue hoặc gRPC dùng phương thức không được bộ công cụ hỗ trợ trong setup hiện tại, có thể cần **test clients/chuyên dụng và integration tests**. Không ép Burp proxy trở thành phép đo duy nhất của mọi bề mặt.

### 10.5. Browser cache và service worker làm sai số đếm

Nếu chuyển trang mà không có entry History mới:

- có thể browser đã cache resource;
- service worker trả response offline;
- dữ liệu được lấy từ bộ nhớ SPA;
- request đi qua client/proxy khác;
- bộ lọc History đang ẩn entry.

Đừng kết luận route không tồn tại. Dùng một hành động **được phép và có expected network request** để kiểm chứng, hoặc ghi **NOT_OBSERVED**. Việc xóa cache/profile chỉ thực hiện trong browser lab, không đụng dữ liệu người dùng.

### 10.6. API version và reverse proxy

Một ứng dụng có thể có:

```text
GET /api/v1/orders/{id}
GET /api/v2/orders/{id}
GET /internal/orders/{id}
```

Những đường này có thể tới các backend/deployment khác nhau, có auth khác nhau hoặc không cùng scope. Inventory cần **API version và environment**; Site map có cả ba chưa chứng minh chúng đều reachable trong cùng build hoặc được phép test.

## 11. Chuẩn hóa bản kiểm kê endpoint từ History và Site map

### 11.1. Đơn vị kiểm kê đề xuất

Một đơn vị discovery có thể là:

```text
(
  scheme + host + port
  + HTTP method
  + normalized route
  + API version / operation
  + user role + tenant
  + fixture/workflow state
)
```

**Normalized route** nhóm những ID thực của fixture vào một pattern, ví dụ `/api/orders/ORDER-A` → `/api/orders/{id}`. Tuy nhiên phải giữ **giá trị fixture và request evidence riêng**, vì hai object có thể khác ownership/authorization.

### 11.2. Ví dụ ma trận endpoints

| ID | Method & route | Principal | Kết quả quan sát | Trạng thái coverage |
| --- | --- | --- | --- | --- |
| T-01 | GET `/health` | Guest | 200 JSON expected | VALID_POSITIVE |
| T-02 | GET `/api/catalog` | Guest | 200 JSON expected | VALID_POSITIVE |
| T-03 | GET `/api/orders/{id}` | Alice/A | 200 ORDER-A expected | VALID_POSITIVE |
| T-04 | GET `/api/orders/{id}` | Bob/B | 403/no A data | VALID_NEGATIVE_AUTHZ |
| T-05 | GET `/api/orders/{id}` | Session expired | 302 login | INVALID_FOR_PROTECTED_TEST |
| T-06 | POST `/api/orders/{id}/cancel` | Alice/A | Chưa gửi | NOT_TESTED, state-changing |
| T-07 | GET `/api/admin/overview` | Admin lab | Chưa có admin fixture | NOT_TESTED |
| T-08 | POST `/graphql`: GetOrders | Alice/A | Chưa kiểm chứng operation | DISCOVERED_REFERENCE |

Tất cả là ví dụ. Trạng thái **VALID_POSITIVE** không tự có nghĩa security invariant đã pass, mà nói request/business oracle hợp lệ để dùng làm nền cho kiểm tra. T-04 là một security negative test chỉ khi có positive control T-03 và đúng identities/fixtures.

### 11.3. Trường metadata mỗi dòng nên có

```yaml
# Lược đồ nội bộ minh họa, không phải export mặc định của Burp.
target_id: "T-03"
environment: "orders-staging-test"
deployed_digest: "<verified-build-reference>"
scheme: "https"
host: "app.staging.example.test"
method: "GET"
normalized_route: "/api/orders/{id}"
api_version: "v1"
role: "customer"
tenant: "tenant-a-test"
fixture_ref: "ORDER-A"
workflow: "view-owned-order"
discovery_source: "BURP_HTTP_HISTORY"
http_request_ref: "<restricted-burp-message-reference>"
response_status: 200
response_type: "application/json"
positive_control: "VALID"
security_test_status: "NOT_YET_TESTED"
reviewer: "<authorized-reviewer>"
```

Các giá trị trong ngoặc nhọn là placeholders. Không ghi mã bí mật, token, raw cookie hoặc dữ liệu khách hàng vào inventory. Dùng reference tới raw evidence có quyền và một summary đã loại dữ liệu nhạy cảm.

### 11.4. Một node có thể có nhiều nguồn khám phá

Một URL có thể xuất hiện trong:

- HTML link;
- JavaScript bundle;
- OpenAPI document;
- Burp HTTP history;
- manual tester notes;
- source route declarations được nhóm SAST cung cấp.

Hãy lưu **nguồn** và **bằng chứng mức cao nhất thực sự đạt**, không vì “nhiều nguồn nói có” mà tự suy nó đã được HTTP test.

### 11.5. Kiểm tra duplicate theo root cause

Một API có thể xuất hiện nhiều lần trong History với query khác:

```text
GET /api/catalog?page=1
GET /api/catalog?page=2
GET /api/catalog?sort=price
```

Có thể nhóm thành normalized route `GET /api/catalog` với **parameter matrix** (page, sort) và fixtures, nhưng không xóa những request cần thiết để phân biệt input validation/business logic. Ngược lại, hai requests giống path nhưng khác role/tenant **không phải duplicate về authorization**.

### 11.6. Coverage theo kế hoạch, không theo số request

Nếu plan có 20 đơn vị target (method+route+role+fixture) và chỉ 13 đạt positive/negative oracle:

```text
Planned targets: 20
Valid tested preconditions: 13
Missing: 7
Observed HTTP messages: 450
Conclusion: 13/20 planned targets had validated preconditions.
Not conclusion: "65% of app is secure".
```

450 HTTP messages có thể là 400 static assets, redirects hoặc polling; không thay thế 7 targets còn thiếu. Một target quan trọng như admin role hoặc password reset có thể nặng rủi ro hơn nhiều route công khai.

### 11.7. Phân loại khoảng trống

| Lý do | Nhãn gợi ý | Bước tiếp |
| --- | --- | --- |
| URL chỉ được tham chiếu trong JS/schema | DISCOVERED_NOT_REQUESTED | Thiết kế hành trình hợp lệ |
| Request tới target nhưng response login | AUTH_COVERAGE_INCOMPLETE | Sửa test identity/session |
| Request đúng nhưng fixture không tồn tại | FIXTURE_MISSING | Seed synthetic fixture |
| Method state-changing chưa được phép gửi | NOT_AUTHORIZED_FOR_ACTIVE_TEST | Xin scope hoặc chọn test khác |
| Host ngoài scope | OUT_OF_SCOPE | Không scan, chỉ ghi observation nếu được phép |
| Sai build/deployment | TARGET_BUILD_MISMATCH | Kiểm tra artifact rồi rerun |
| History thiếu do browser bypass/cache | NOT_OBSERVED | Sửa proxy path và chạy positive control |
| Burp scanner không có trong edition | TOOL_CAPABILITY_LIMIT | Dùng manual/tests hoặc tool phù hợp |

Nhãn là **quy ước của quy trình**, không mặc định là enum của Burp Suite. Nên gắn owner/hạn xử lý nếu gap ảnh hưởng tiêu chí phát hành.

## 12. Từ bản đồ khám phá đến giả thuyết bảo mật

### 12.1. Một observation chưa phải vulnerability

Burp History có thể cho thấy:

```http
GET /api/orders/ORDER-A HTTP/1.1
Host: app.staging.example.test
Accept: application/json
```

Đây chỉ là request đến một endpoint. Để nêu giả thuyết **BOLA/IDOR**, cần xác minh người dùng A/B, ownership fixture và kết quả negative test. Để kiểm tra injection, cần hiểu parameter, source/sink và bài test được cấp quyền. **Tự thấy path có ID không đủ để khẳng định tồn tại IDOR.**

### 12.2. Bảng từ observation sang hypothesis

| Quan sát từ Burp | Câu hỏi/hypothesis | Bằng chứng cần thêm |
| --- | --- | --- |
| GET object theo ID | Phân quyền theo object hay chỉ theo login? | A/B role/tenant fixtures và negative oracle |
| Parameter tìm kiếm | Input có ảnh hưởng query/HTML output nguy hiểm? | Source/sink SAST + safe approved test |
| Login redirects | Session/cookie có được bảo vệ? | SameSite/Secure/HttpOnly, auth state, browser semantics |
| POST thay đổi dữ liệu | CSRF/authorization/business invariant có áp dụng? | Synthetic fixture, token test theo quyền, postflight |
| API config/CORS | Allowed origins và credentials có đúng không? | Origin policy, trusted response, browser behavior |
| Response HTML | Output encoding theo đúng context? | Template/DOM source và browser test có oracle |
| Admin path trong JS | Admin route có tồn tại/được bảo vệ? | Scope/role/fixture, request chưa chắc đã phát |

Đừng dùng hành động gửi payload không được phê duyệt chỉ vì bạn có danh sách parameter. Có thể chuyển một observation thành **kế hoạch kiểm thử** trước khi thực thi.

### 12.3. False positive, false negative và thiếu coverage

- **False positive:** một cảnh báo cụ thể bị reviewer bác bỏ vì hypothesis sai trong đúng context; cần evidence.
- **False negative:** có điểm yếu thật được chứng minh, detector được kỳ vọng phát hiện trong scope hợp lệ nhưng không báo.
- **Coverage gap:** scanner/browser chưa quan sát đúng route/role/fixture hoặc chưa chạy check, không thể kết luận detector đã bỏ sót một finding cụ thể.

Ví dụ Burp chưa vào `/api/admin` vì không có tài khoản test là **coverage gap**, không phải bằng chứng admin route an toàn hoặc “false negative” của Burp. Còn nếu code reviewer tìm thấy SQL concat và Burp manual traffic chỉ gọi login, **không được bác bỏ Semgrep/CodeQL bằng kết quả Burp trống**.

### 12.4. Độ tin cậy không đồng nghĩa mức độ nghiêm trọng

Một hypothesis có thể có **impact rất cao nhưng bằng chứng yếu**, hoặc có bằng chứng mạnh nhưng impact giới hạn. Ghi riêng severity, confidence, reachability, environment, quyền cần có và tài sản ảnh hưởng.

Site map chỉ hỗ trợ **khám phá bề mặt**. Nó không tự tính mức độ lỗ hổng hoặc khả năng khai thác, và không thay review code, contract tests hoặc security invariants.

### 12.5. Handoff từ Burp sang SAST và ngược lại

Một luồng làm việc:

```mermaid
flowchart TD
    A["Burp History + Site map"] --> B["Endpoint inventory / route roles"]
    B --> C["Define security hypothesis + oracle"]
    C --> D["SAST code-flow review (Semgrep / CodeQL)"]
    D --> E["Approved runtime test on verified build"]
    E --> F{"Evidence supports vulnerability?"}
    F -->|"Yes"| G["Finding + remediation + regression"]
    F -->|"No"| H["False positive with proof / not applicable"]
    F -->|"Not enough"| I["NEEDS_REVIEW / COVERAGE_INCOMPLETE"]
```

Không phải lúc nào cũng cần cả hai công cụ cho một finding, nhưng thông tin từ **source route/taint paths** và **runtime route/role coverage** thường bổ sung hữu ích cho nhau.

## 13. Công cụ hỗ trợ điều tra từ một request đã quan sát

### 13.1. Nguyên tắc “chọn một request đáng tin”

Trước khi bàn giao một request sang phần kiểm thử khác, chọn message trong HTTP history có đủ:

- đúng target host và deployed build;
- phương thức, route và Content-Type trong scope;
- response hợp lệ so với fixture/oracle;
- test principal/role rõ khi cần;
- request/response chứa dữ liệu giả, không có secret thật;
- nguồn gốc và thời điểm thuộc current run.

Đừng chọn một GET chỉ vì response 200 nếu nó là trang login HTML được trả sau redirect.

### 13.2. Repeater dùng cho kiểm tra có mục đích

Burp thường cho phép gửi một request từ HTTP history sang **Repeater** để xem hoặc thử lại dưới sự kiểm soát của người kiểm thử. Một phép thử đọc-only có thể dùng để:

1. Đối chiếu response khi gửi lại đúng request lab.
2. Kiểm tra một header/content negotiation đã được cho phép.
3. Đối chiếu với business oracle và build đang triển khai.
4. Giữ request/response tham chiếu cho việc review.

**Cẩn trọng:** gửi lại request là **một HTTP request mới**, không phải thao tác xem lại History. Với POST/PUT/PATCH/DELETE, hoặc ngay cả GET có side effects, replay có thể đổi state. Không gửi request từ một project cũ lên production hoặc host hiện tại chỉ vì nó nằm trong Repeater.

### 13.3. Phân biệt Inspector và bằng chứng kiểm thử

Các bảng Inspector, request parameters hoặc công cụ xử lý message có thể giúp nhìn cấu trúc:

- URL query parameters;
- body form/JSON;
- headers/cookies;
- path segments;
- encoded values.

Những giao diện này hỗ trợ **đọc message và lập giả thuyết**; chúng không xác nhận input validation đã bị vượt qua, authorization thiếu hoặc lỗi injection thật. Cần test oracle và quyền để đi từ **observed input** sang **security finding**.

### 13.4. Tái sử dụng request không có nghĩa sử dụng credential cũ

Một request trong project Burp có thể chứa cookie/token đã hết hạn hoặc thuộc người dùng test khác. Khi phục vụ regression:

- xác minh user/role/tenant và quyền với một test identity đang hợp lệ;
- không cố dùng token của người khác hoặc token cũ để vượt auth;
- không đính kèm Authorization header vào tài liệu rộng quyền;
- kiểm tra kết quả positive control trước negative test;
- ghi tình trạng credential/fixture để tránh kết luận sai.

### 13.5. Phân tầng phương pháp theo quyền và edition

Một ứng dụng lab có thể được khám phá bằng browser thủ công và Burp Proxy trên edition cho phép. **Crawling/auditing tự động** có thể chỉ có ở một số edition/sản phẩm hoặc cấu hình được cấp quyền; không nên gộp chúng vào bài này như bước bắt buộc. Nếu một tính năng không có, ghi **TOOL_CAPABILITY_LIMIT** thay vì ngụy tạo “scan complete”.

Với những thao tác tìm route rộng hơn, cân nhắc API contract, browser automation tests, code review và công cụ DAST khác như OWASP ZAP khi phù hợp và được phép. Mục tiêu là **coverage thực**, không phải dùng được mọi nút trong Burp.

## 14. Khám phá thủ công so với crawling/auditing tự động

### 14.1. Ba mức tác động

| Cách làm | Phát sinh request mới? | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Đọc HTTP history/Site map đã có** | Không, nếu chỉ xem dữ liệu | Dữ liệu nhạy cảm trong raw project |
| **Manual browsing theo journey** | Có, do browser/client gửi | Điều hướng, GET side effects, form submit |
| **Crawler/active audit/replay** | Có, thường nhiều và tự động | Tải ứng dụng, mutation, auth/session, rate, scope |

Đừng gọi mọi hoạt động trong Burp là “passive” chỉ vì người kiểm thử không gõ payload. **Manual browsing vẫn tạo request** và có thể gây side effects. Tương tự, việc đọc response của request đã có và phân loại route không phải active vulnerability testing.

### 14.2. Điều kiện GO/NO-GO trước automation

Một job crawl/audit chỉ nên được xem xét khi:

1. Có **quyền chính thức** cho host/method/loại kiểm thử và thời gian.
2. Đúng staging deployment/image digest.
3. App health/readiness baseline đạt.
4. Tài khoản test, role/tenant và fixture sẵn sàng.
5. Có canary xác minh authentication và positive control.
6. Có URL/method scope và danh sách hành động phải tránh.
7. Có rate, concurrency, time budget và người theo dõi.
8. Có stop policy khi 429, 5xx, queue lag, DB pressure hoặc side effects.
9. Có postflight cleanup/test-data reconciliation.
10. Raw traffic/alerts được lưu restricted và có report/status riêng.

Nếu chưa đủ các điều kiện trên, dùng **khám phá thủ công có giới hạn** và ghi NOT_TESTED cho các mục chưa được phép. Không biến việc thiếu dữ liệu thành lý do ép automation chạy nguy hiểm.

### 14.3. Ví dụ false sense of coverage

Burp có thể có 200 nodes trong Site map nhưng:

```text
180: static assets hoặc link references
 12: guest pages đã có HTTP response
  5: API JSON với positive oracle hợp lệ
  3: protected routes redirect tới login
```

Không được nói “đã kiểm thử 200 endpoints”. Phải định nghĩa **planned targets**, tách static/reference/response/auth validity và chỉ tính những đơn vị đáp ứng điều kiện của loại test.

### 14.4. Quét nhiều lần có thể làm dữ liệu bẩn

Nếu project Burp được dùng lâu hoặc một crawler đi lại một số route:

- cùng path xuất hiện nhiều lần nhưng khác build/session;
- fixture bị thay đổi bởi những bước trước;
- request status khác vì rate limiting;
- auth cookie hết hạn khiến phần sau chỉ thấy login;
- count tăng vì polling, tracking assets hoặc retry.

Gắn run metadata và cách reset fixture theo từng đợt. Khi so sánh hai phiên quét, không chỉ so **tổng request hoặc tổng Site map nodes**.

## 15. Gỡ lỗi khám phá theo dấu hiệu thực tế

### 15.1. Luồng chẩn đoán

```mermaid
flowchart TD
    A["Thiếu route hoặc response"] --> B{"Direct app có đạt health oracle?"}
    B -->|"Không"| C["Sửa app/deployment/network"]
    B -->|"Có"| D{"cURL qua Burp listener có vào History?"}
    D -->|"Không"| E["Proxy port / browser bypass / network namespace"]
    D -->|"Có"| F{"Browser journey tạo đúng network request?"}
    F -->|"Không"| G["Cache/SPA/client route/profile/filter"]
    F -->|"Có"| H{"Request đúng scope và role/fixture?"}
    H -->|"Không"| I["Fix auth/context/scope; mark incomplete"]
    H -->|"Có"| J["Record valid observation and next test"]
```

Điều tra theo thứ tự **app → proxy → browser → auth/fixture → security test**, thay vì thay cùng lúc nhiều biến.

### 15.2. Bảng triệu chứng và bước xử lý

| Triệu chứng | Khả năng chính | Cách xác minh |
| --- | --- | --- |
| Browser mở app, Burp HTTP history trống | Bypass loopback/proxy cấu hình sai | Test cURL có proxy, browser riêng |
| Browser quay vòng, request không kết thúc | Intercept on giữ request | Kiểm tra pending request/Forward/Drop |
| Browser HTTPS báo certificate warning | Burp CA chưa được trust ở profile lab | Kiểm tra CA đúng instance, không tắt TLS verification |
| Burp thấy CONNECT nhưng không có HTTP body | TLS/mTLS/pinning/handshake | Xác định tầng lỗi và giới hạn coverage |
| Cùng path hiện nhiều lần | Polling, redirect, role khác, retry | Nhóm theo method+principal+time, không gộp sai |
| Trang chủ xuất hiện, API không có | SPA chưa chạy fetch, browser cache, auth thiếu | Dùng hành trình và browser Network panel |
| Request 302 rồi 200 HTML | Login redirect đã được follow | Kiểm tra Location, Content-Type, canary |
| API 401/403 | Auth sai hoặc kiểm soát quyền đang hoạt động | So expected positive/negative oracle |
| API 404 | Sai route/API version/fixture hoặc deny semantics | Xem contract và build |
| Nhiều 429/5xx | WAF/rate/app degraded | Stop, hậu kiểm và ghi incident |
| Site map có host lạ | CDN/IdP/external link | Không active scan, phân loại ngoài scope |
| Scope filter khiến node biến mất | Đang ẩn ngoài scope hoặc MIME/status | Kiểm tra filter trước khi ghi NOT_TESTED |
| Static assets chiếm đa số | HTML/JS/images/fonts | Lọc để phân tích API, không xóa bằng chứng |
| Project mở lại có old traffic | Session/project persisted | Tách run ID/timestamp/build |
| Repeater trả khác History | Request mới, token/fixture/build đã đổi | Kiểm tra context và log, không coi old response vẫn đúng |

### 15.3. Những lỗi không phải lỗ hổng

Một lỗi certificate do proxy interception, redirect login khi chưa xác thực hoặc request 404 tới fixture không có không tự chứng minh vulnerability. Trái lại, một lỗi 403 đúng kỳ vọng ở negative authorization test có thể là **bằng chứng cơ chế chặn hoạt động**, nếu positive control đã xác minh test setup.

Ghi **expected vs actual**. Không chấm 200 là PASS và mọi non-200 là FAIL một cách máy móc.

### 15.4. Khi Burp và browser Network panel khác nhau

Các khả năng:

- service worker cache response không gửi network request;
- proxy bypass cho một hostname/loopback;
- WebSocket traffic ở tab Burp riêng thay vì HTTP history theo phiên bản;
- browser extension tạo thêm request;
- HTTP history filter ẩn static hoặc out-of-scope requests;
- một số request bị browser chặn bởi CSP/CORS trước khi gửi;
- client backend/server-side request không đi qua browser proxy.

Đánh dấu mỗi giả thuyết và chạy một **positive control an toàn** để kiểm chứng; không tự reset mọi network security setting.

## 16. Bằng chứng, bảo vệ dữ liệu và báo cáo khám phá

### 16.1. Tách raw history khỏi báo cáo sanitized

| Loại | Nội dung | Nơi dùng |
| --- | --- | --- |
| **Burp project / raw messages** | Full requests/responses, cookies, headers, bodies | Restricted evidence store |
| **Endpoint inventory** | Host/method/path/role/fixture/evidence ref/status | DevSecOps, owners theo quyền |
| **Sanitized summary** | Nhóm route, findings, gaps, remediation proposals | PR/release dashboard đã phân quyền |
| **Decision records** | Reviewer, disposition, confidence, policy gate | Audit/triage workflow |

Không gửi toàn bộ Burp project vào ticket hoặc Git repository chỉ vì reviewer cần biết một API đã được quan sát. Có thể cung cấp **evidence ref** tới message gốc với quyền hợp lệ và một bản trích xuất đã redact.

### 16.2. Những trường cần bảo vệ

- Cookie/Authorization/CSRF tokens;
- OAuth/SSO codes và callback parameters;
- dữ liệu cá nhân trong query/path/body/response;
- internal hostnames, feature flags, stack traces và admin endpoints;
- ID giả có thể bị nhầm là ID người dùng thật;
- mTLS/client credentials, test user password.

Việc chỉ xóa header Authorization là chưa đủ vì token có thể nằm trong cookie, query, JSON body hoặc redirect URL. Cần **giảm thu dữ liệu thực từ đầu** và redaction theo schema/context.

### 16.3. Mẫu log đã làm sạch

```text
Run: BURP-DISCOVERY-001
Method: GET
Route: /api/orders/{id}
Principal: customer-test, tenant-A
Authorization: [REDACTED]
Cookie: [REDACTED]
Response: 200 application/json
Fixture: synthetic ORDER-A
History message ref: restricted://run-001/message-27
Oracle: expected owner=A and required fields present
```

Không dùng URI giả trên làm link thực; trong môi trường thật tham chiếu phải trỏ tới store có quyền. Tránh copy ID/trạng thái session thật ngay cả khi đó là tài khoản nội bộ.

### 16.4. Manifest cho lần khám phá

```yaml
# Lược đồ báo cáo nội bộ minh họa, không phải export mặc định của Burp.
run_id: "BURP-DISCOVERY-001"
tool: "Burp Suite"
edition: "<captured-edition>"
version: "<captured-version>"
source_revision: "<source-commit-if-known>"
deployed_image_digest: "<verified-build>"
environment: "staging-isolated"
scope_ref: "APPROVED-SCOPE-001"
browser_profile: "lab-profile"
proxy_listener: "127.0.0.1:8080"
raw_project_ref: "<restricted-reference-or-NOT_PERSISTED>"
endpoint_inventory_ref: "<approved-inventory>"
roles_tested: ["guest", "customer-test"]
auth_canary: "PASS_OR_NOT_APPLICABLE"
active_scan_executed: false
execution_status: "COMPLETED"
coverage_status: "PARTIAL"
reviewer_ref: "<authorized-reviewer>"
captured_at_utc: "<actual-time>"
```

Ghi phiên bản và edition **thực quan sát**, không phỏng đoán từ tên app. Nếu Burp project tạm không được persist, ghi NOT_PERSISTED; không tự tuyên bố có raw project lưu lâu.

### 16.5. Bảng tóm tắt dành cho người quyết định

Một báo cáo discovery có thể gồm:

```text
Scope approved: 1 staging application host, read-only journeys.
Tool: Burp Suite <captured edition/version>.
Positive controls: health PASS, guest catalog PASS.
Protected routes: 3 valid, 2 auth/session incomplete.
Out-of-scope references: identity provider and CDN excluded.
Security testing: discovery/manual observation only.
Vulnerabilities confirmed: not evaluated by this step.
Next: test user/fixture preparation, risk-prioritized security cases.
```

Không viết “vulnerabilities=0” khi bước chỉ lập Site map và chưa kiểm chứng security hypotheses. **Discovery hoàn thành trong phạm vi** và **đánh giá an toàn hoàn thành** là hai trạng thái khác nhau.

### 16.6. Quy trình kết thúc phiên và cleanup

1. Dừng các tác vụ active/crawl nếu có và xác minh chúng đã dừng.
2. Đối chiếu app health và test fixture state.
3. Thu hồi hoặc hết hạn test session/credentials theo policy.
4. Lưu raw project/evidence ở nơi restricted khi được phép.
5. Tạo sanitized endpoint inventory và coverage gaps.
6. Đóng browser test, khôi phục proxy settings.
7. Gỡ CA interception khỏi profile test nếu không cần nữa.
8. Thực hiện retention/cleanup với cache, copied reports và backup theo quy định.

Đừng mặc định đóng browser là tất cả cookies/artefacts đã bị xóa; đặc biệt khi dùng browser profile thông thường hoặc project persisted.

## 17. Lab thực hành: quan sát HTTP history và lập Site map

### 17.1. Mục tiêu và giới hạn

Lab này sử dụng **ứng dụng HTTP giả lập trên loopback**. Không có login, không lưu dữ liệu, không có chức năng thanh toán/xóa. Mục đích là luyện:

- browser → Burp proxy listener → HTTP target;
- tạo được các request GET với path/Content-Type khác nhau;
- quan sát redirect và JavaScript `fetch`;
- tìm request trong Proxy HTTP history và URL trong Target Site map;
- đánh dấu URL chỉ tham chiếu, đã gọi, response hợp lệ;
- lập scope, tách static/HTML/API;
- lưu một biên bản không chứa secret.

**Không làm lab này trên production** và không cần chạy Burp Scanner/Intruder/crawler. Nếu đã có lab được phê duyệt với các endpoints tương đương, có thể bỏ qua bước dựng mock.

### 17.2. Dựng HTTP app read-only bằng Node.js

Trên máy lab có Node.js, tạo file `burp-lab.mjs` trong workspace thực hành do bạn sở hữu. Mã mẫu:

```javascript
import http from "node:http";

const host = "127.0.0.1";
const port = 3000;

function send(res, status, type, body) {
  res.writeHead(status, {
    "Content-Type": type,
    "Cache-Control": "no-store",
    "X-Lab-Only": "true"
  });
  res.end(body);
}

const server = http.createServer((req, res) => {
  const u = new URL(req.url, "http://" + host + ":" + port);

  // Only GET is supported; no mutation endpoint is provided.
  if (req.method !== "GET") {
    send(res, 405, "application/json", '{"error":"method not allowed"}');
    return;
  }

  if (u.pathname === "/health") {
    send(res, 200, "application/json",
      JSON.stringify({ status: "ok", build: "burp-lab-001" }));
    return;
  }

  if (u.pathname === "/") {
    const html = [
      "<!doctype html><html><head><title>Burp discovery lab</title></head>",
      "<body><h1>Demo catalog</h1>",
      '<a href="/catalog">Catalog</a> | ',
      '<a href="/docs">Documentation</a> | ',
      '<a href="/go">Redirect</a>',
      "</body></html>"
    ].join("");
    send(res, 200, "text/html; charset=utf-8", html);
    return;
  }

  if (u.pathname === "/catalog") {
    const html = [
      "<!doctype html><html><body><h1>Catalog</h1>",
      '<button id="load">Load synthetic catalog</button>',
      '<pre id="result">Not loaded</pre>',
      '<script src="/static/catalog.js"></script>',
      "</body></html>"
    ].join("");
    send(res, 200, "text/html; charset=utf-8", html);
    return;
  }

  if (u.pathname === "/static/catalog.js") {
    const script = [
      'document.getElementById("load").onclick = async () => {',
      '  const r = await fetch("/api/catalog?limit=2");',
      '  document.getElementById("result").textContent = await r.text();',
      '};'
    ].join("\n");
    send(res, 200, "application/javascript; charset=utf-8", script);
    return;
  }

  if (u.pathname === "/api/catalog") {
    const data = {
      items: [
        { id: "ITEM-A", name: "Synthetic notebook" },
        { id: "ITEM-B", name: "Synthetic pen" }
      ],
      limit: u.searchParams.get("limit") || "none"
    };
    send(res, 200, "application/json", JSON.stringify(data));
    return;
  }

  if (u.pathname === "/docs") {
    const html = [
      "<!doctype html><html><body><h1>Lab docs</h1>",
      '<p>This page references but does not request ',
      '<code>/api/unused-example</code>.</p>',
      "</body></html>"
    ].join("");
    send(res, 200, "text/html; charset=utf-8", html);
    return;
  }

  if (u.pathname === "/go") {
    res.writeHead(302, { Location: "/docs", "Cache-Control": "no-store" });
    res.end();
    return;
  }

  send(res, 404, "application/json", '{"error":"not found"}');
});

server.listen(port, host, () => {
  process.stdout.write("Lab listening on http://" + host + ":" + port + "\n");
});
```

Mã này chỉ dùng để **tạo traffic read-only**. Header `X-Lab-Only` là nhãn minh họa, không phải security control. Ứng dụng **không có xác thực**, vì vậy không thể dùng lab này để kết luận về BOLA, session security hoặc quyền admin. Giữ server trên loopback và không expose ra Internet.

### 17.3. Bước 1 — Khởi động và kiểm tra trực tiếp

Trong terminal của workspace lab:

```bash
node burp-lab.mjs
```

Ở terminal khác, kiểm tra không qua proxy:

```bash
curl --noproxy "*" --max-time 10 --include http://127.0.0.1:3000/health
```

Nếu mã chạy đúng, response gồm HTTP 200, Content-Type JSON và một object tương tự:

```json
{"status":"ok","build":"burp-lab-001"}
```

Đây là **positive control của target app**, không phải test Burp. Nếu lệnh fail, phải khắc phục Node/port trước.

### 17.4. Bước 2 — Khởi động Burp và cấu hình listener

Trong Burp Suite:

1. Chọn temporary project phù hợp nếu không cần persist.
2. Xem địa chỉ listener, ví dụ `127.0.0.1:8080`.
3. Đảm bảo listener hoạt động và không trùng port 3000.
4. Để Intercept off khi duyệt, tránh giữ request không cần thiết.
5. Mở Burp's browser/profile test.
6. Không truy cập các host ngoài lab trong browser này.

Không tự bật crawling/active auditing để thử nghiệm này chạy nhanh hơn.

### 17.5. Bước 3 — Xác minh cURL qua Burp

```bash
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --max-time 10 \
  --header "X-Lab-Trace: burp-discovery-lab-001" \
  --include \
  http://127.0.0.1:3000/health
```

Trong **Proxy → HTTP history**, tìm request GET `/health` có trace header tương ứng. Kiểm tra:

- method GET, host `127.0.0.1`, port 3000;
- status 200, response JSON và đúng build marker;
- request xuất hiện ở thời điểm vừa thực hiện, không phải entry cũ;
- nếu filter ẩn item, tạm điều chỉnh filter rồi kiểm tra.

Nếu direct cURL PASS mà proxied cURL không hiện trong History, **chưa đạt lab** dù browser mở trang bình thường.

### 17.6. Bước 4 — Duyệt app qua Burp's browser

Trong browser do Burp khởi chạy:

1. Mở `http://127.0.0.1:3000/`.
2. Nhấp **Catalog**, quan sát GET `/catalog` và `/static/catalog.js`.
3. Nhấp **Load synthetic catalog** để phát GET `/api/catalog?limit=2`.
4. Mở **Documentation** để quan sát `/docs`.
5. Nhấp **Redirect** để thấy `/go` trả 302 và `/docs` trả 200 HTML.
6. Dừng; không gửi các method khác chỉ để thêm mục vào Site map.

Với browser có proxy bypass loopback, có thể không thấy requests; dùng Burp's browser hoặc kiểm tra proxy profile test. Không dùng traffic từ một browser không qua proxy làm bằng chứng History.

### 17.7. Bước 5 — Đọc HTTP history theo từng message

Một bảng quan sát kỳ vọng của mock:

| Method/path | Loại response | Mục đích |
| --- | --- | --- |
| GET `/health` | 200 JSON | Health positive control |
| GET `/` | 200 HTML | Root navigation |
| GET `/catalog` | 200 HTML | Client page |
| GET `/static/catalog.js` | 200 JavaScript | Script asset |
| GET `/api/catalog?limit=2` | 200 JSON | API do `fetch` phát sinh |
| GET `/docs` | 200 HTML | Tài liệu |
| GET `/go` | 302 Location: /docs | Redirect chain |

Order/tần suất request có thể khác theo browser cache và hành trình thực tế. Đừng giả mạo kết quả nếu request chưa xuất hiện.

### 17.8. Bước 6 — So Site map với HTTP history

Trong **Target → Site map**, xác định cây host/paths tương ứng. Sau đó phân loại:

```text
GET /health:
  history observed + 200 expected JSON → VALID_POSITIVE

GET /catalog:
  history observed + 200 HTML → OBSERVED_RESPONSE

GET /api/catalog:
  history observed after clicking Load → OBSERVED_API

/api/unused-example:
  text reference in /docs only → DISCOVERED_REFERENCE
  not necessarily a Site map node
  not requested and not tested
```

Điểm quan trọng: một URL được **nhắc đến trong trang docs** không có nghĩa Burp chắc chắn tạo node cho nó; khả năng trích link/URL phụ thuộc cách nội dung được phân tích. Nếu Site map không có `/api/unused-example`, bạn vẫn có thể ghi trong **manual reference inventory**, nhưng phải đánh dấu chưa có HTTP request. Không cố tạo request đến path đó nếu không cần thiết.

### 17.9. Bước 7 — Thiết lập scope lab

Trong Target scope, đưa đúng **HTTP host 127.0.0.1, port 3000** vào phạm vi. Kiểm tra:

```text
http://127.0.0.1:3000/health     → IN_SCOPE
http://127.0.0.1:3000/catalog    → IN_SCOPE
http://127.0.0.1:3001/health     → OUT_OF_SCOPE
https://idp.example.test/login   → OUT_OF_SCOPE for active testing
```

Các URL ngoài scope chỉ dùng để **kiểm tra matching/configuration**, không gửi request tới hệ thống ngoài quyền. Scope filter là chức năng hiển thị/phân loại, không đủ thay phương án giới hạn network/action.

### 17.10. Bước 8 — Ghi biên bản và cleanup

```markdown
# Burp manual discovery — synthetic lab

Run ID: BURP-LAB-001
Operator: <authorized-person>
Tool version/edition: <actual-captured>
Target app: http://127.0.0.1:3000
Proxy listener: 127.0.0.1:8080
Browser: Burp's browser / isolated test profile
Allowed operations: GET navigation only
Scope: lab host/port

Direct app health: PASS / FAIL
Proxied health in Burp HTTP history: PASS / FAIL
JS fetch API observed: YES / NO
Redirect chain observed: YES / NO
Site map matches observed host/path: YES / PARTIAL
Reference-only routes identified: <list>
Raw project retention: TEMPORARY / RESTRICTED
Active scan/crawl: NOT_PERFORMED
Authentication tests: NOT_APPLICABLE (mock is public)
Confirmed vulnerabilities: NOT_ASSESSED
Coverage gaps: <items>
Cleanup: browser closed, proxy restored, app stopped
Final discovery status: COMPLETE_IN_LAB_SCOPE / INCOMPLETE
```

Ghi giá trị **thực** từ History; mẫu trên không tự chứng minh lab đã chạy. Sau đó dừng Node server và đóng browser test/khôi phục proxy. Nếu lưu project, chỉ để ở vị trí có quyền.

### 17.11. Mở rộng có kiểm soát sang staging có login

Khi lab public đạt, một bài thực hành nâng cao có thể dùng staging đã được cấp quyền với:

- test user A và B trên các tenant giả;
- health và auth canary đúng build;
- positive owner resource và negative authorization control;
- read-only journeys trước khi cân nhắc state-changing actions;
- Context/scope/allowlist và fixture cleanup;
- endpoint inventory theo method+route+role+tenant;
- raw evidence restricted và sanitized summary.

**Không mang kết luận của HTTP mock không login sang ứng dụng bảo vệ**, và không dùng cookie của người dùng thật để mở rộng coverage.

## 18. Bàn giao khám phá Burp vào CI/CD và kiểm thử có thể tái lập

### 18.1. Burp Desktop discovery khác một pipeline tự động

Khám phá thủ công tạo:

- danh sách URL/operations và business journeys;
- request/response mẫu có oracle;
- bản đồ role/tenant/fixture;
- những gaps do login/permissions/caching/SPA;
- các giả thuyết cần SAST/DAST verify.

Nó không tự tạo một **CI gate đáng tin**. Muốn tự động hóa phải quyết định **công cụ/lane nào** sẽ thực hiện kiểm tra, liệu edition/sản phẩm Burp đang dùng hỗ trợ khả năng đó hay không, và làm sao kiểm tra run validity.

Ví dụ kiến trúc:

```mermaid
flowchart TD
    A["Burp manual discovery: History/Site map"] --> B["Reviewed route/method/role inventory"]
    B --> C["Security regression specs + test identities/fixtures"]
    C --> D["CI build source commit + immutable artifact"]
    D --> E["Deploy isolated staging"]
    E --> F["Health + auth/fixture/target preflight"]
    F --> G{"Preflight valid?"}
    G -->|"No"| H["INCOMPLETE / diagnostics"]
    G -->|"Yes"| I["Approved test client / DAST checks"]
    I --> J["Raw evidence + status + coverage"]
    J --> K["Trusted security policy evaluation"]
    K --> L["PASS / WARN / BLOCK / INCOMPLETE"]
```

Các bước runtime có thể dùng **Burp DAST/enterprise integration nếu tổ chức được cấp quyền và phiên bản hỗ trợ**, ZAP Automation Framework, browser/API regression tests hoặc các công cụ khác. Không mặc định **Burp Suite Community Desktop** có lệnh CLI quét tự động tương đương một sản phẩm DAST chuyên dụng.

### 18.2. Công cụ nào chịu trách nhiệm lớp nào?

| Lớp | Ví dụ công cụ | Bằng chứng bắt buộc |
| --- | --- | --- |
| Source analysis | Semgrep, CodeQL | Commit, rules/query packs, parse/extraction, findings |
| Manual discovery | Burp Proxy/History/Site map | Host, role, method/route, response và người review |
| API/browser contract | Unit/integration/E2E tests | Fixture, positive/negative assertions |
| Runtime DAST | ZAP hoặc Burp DAST phù hợp edition | Đúng build/auth/route/scan plan, raw report |
| Policy/quality gate | Trusted CI evaluator | Validity, coverage, reason codes, approval |

Một finding CodeQL có thể gợi ý endpoint nên đưa vào test plan; ngược lại Burp có thể cho thấy route hoạt động trong staging nhưng không có route model trong SAST. Hai nguồn giúp **tìm điểm mù**, không tự thay nhau.

### 18.3. Mẫu kế hoạch kiểm thử rút ra từ discovery

```yaml
# Internal test-plan data, không phải Burp-native automation YAML.
plan_id: "orders-security-regression-v1"
discovered_via: "BURP-LAB-DISCOVERY-REVIEW"
scope:
  environment: "staging-isolated"
  approved_hosts: ["app.staging.example.test"]
preflight:
  require_deployed_digest: true
  health_canary: "/health"
  auth_canary: "/api/me"
targets:
  - id: "owned-order-positive"
    method: "GET"
    route: "/api/orders/{id}"
    role: "customer-a"
    fixture: "ORDER-A"
    expected_oracle: "200 JSON with owner=A"
  - id: "other-tenant-negative"
    method: "GET"
    route: "/api/orders/{id}"
    role: "customer-b"
    fixture: "ORDER-A"
    expected_oracle: "no tenant-A data"
execution:
  active_attack_scan_enabled: false
  approved_methods: ["GET"]
  stop_on_health_degradation: true
  evidence_classification: "restricted"
```

Đây là **mô hình dữ liệu nội bộ**. Nó không chạy được chỉ bằng cách đặt vào Burp hoặc ZAP; cần test harness/runner thực hiện requests, assertions, theo dõi status/cleanup và quyền. Không dùng pseudo config làm bằng chứng đã được kiểm thử.

### 18.4. Phân biệt bốn trạng thái trong pipeline

```text
Execution:
  DID_RUN / FAILED / TIMEOUT / CANCELLED

Validity:
  VALID / PARTIAL / INVALID_TARGET / AUTH_FAILURE / MISSING_EVIDENCE

Findings:
  alerts + triage classification + confidence

Gate:
  PASS / WARN / BLOCK / INCOMPLETE / APPROVED_EXCEPTION
```

Ví dụ một job có thể hoàn thành và không tạo alerts, nhưng auth canary nhận login HTML. **Execution=COMPLETED** không kéo theo **Validity=VALID**; final gate phải **INCOMPLETE** cho protected routes. Không tự tạo report với mảng findings rỗng khi tool lỗi.

### 18.5. Dùng endpoint inventory để đo regression

Giả sử PR đổi auth filter của route `GET /api/orders/{id}`. Kế hoạch regression có thể gồm:

1. Semgrep/CodeQL kiểm tra code path liên quan (nếu rule/query áp dụng).
2. Deploy đúng image của commit cần xác minh.
3. Test Alice sở hữu ORDER-A, nhận đúng JSON.
4. Test Bob không sở hữu ORDER-A, không lộ dữ liệu.
5. Thu evidence/status/response schema, không lưu raw token công khai.
6. Chạy policy trên **test result và run validity**, không chỉ số alerts.

Nếu test 3 thất bại vì fixture không tồn tại, test 4 không đủ để khẳng định authorization đạt. Từ Burp manual discovery, bài học quan trọng là **bạn đã biết cần kiểm chứng điều kiện nào**.

### 18.6. Điều kiện nhập kết quả Burp vào dashboard

- Có **run ID, target build, scope version và tool/edition**.
- Ghi rõ manual discovery/HTTP observation, không ghi “vulnerability scan complete” nếu chưa audit.
- Có inventory normalized kèm evidence refs restricted.
- Có trạng thái **OBSERVED, VALID, NOT_TESTED, OUT_OF_SCOPE, INCOMPLETE**.
- Findings có reviewer/triage và không suy severity từ việc path xuất hiện.
- Không upload Burp project/cookies/token vào PR artifact quyền rộng.
- Nếu cần chứng minh lỗi đã sửa, chạy lại trên **đúng build fix** và test oracle.

### 18.7. Lịch cập nhật bản đồ

Inventory có thể lỗi thời khi app thêm routes, API version, roles, tenants, gateway mapping hoặc SPA feature flags. Hãy xem lại khi:

- có thay đổi OpenAPI/schema/route registrations;
- thêm role/admin journey hoặc tenant;
- chuyển login/SSO mechanism;
- sửa reverse proxy hoặc service mesh;
- deployment tách nhiều backend/builds;
- thay Burp/browser/automation version ảnh hưởng traffic capture;
- có finding mới cần xác minh route.

Không bảo đảm một Site map được lưu từ tháng trước phản ánh môi trường hôm nay. Cần nhắc **source revision/deployment identity và ngày khám phá**.

## 19. Bài tập tình huống có đáp án

Tất cả tình huống dưới đây chỉ liên quan **ứng dụng lab/staging đã được cấp quyền**. Với mỗi ca, hãy xác định (a) điều đã được quan sát, (b) điều chưa thể khẳng định, (c) cách kiểm tra tiếp theo **an toàn** và (d) trạng thái coverage đúng.

### Bài 1 — Trang chủ hiển thị, HTTP history trống

Bạn mở Burp và browser thường, truy cập trang chủ lab, nhìn thấy HTML nhưng Proxy → HTTP history không có request.

**Đáp án:** chưa có bằng chứng browser đi qua Burp. Kiểm tra listener, browser proxy profile, bypass localhost, cache và filter; dùng cURL `--proxy` với trace marker. Ghi **NOT_OBSERVED/SETUP_INCOMPLETE** cho tới khi có History entry mới.

### Bài 2 — Intercept khiến trình duyệt chờ

Direct cURL tới app thành công, browser qua Burp đứng chờ. Tab Intercept đang giữ một GET request.

**Đáp án:** kiểm tra **Intercept on/off**; với khám phá chỉ quan sát, tắt Intercept hoặc forward request được phép. History vẫn ghi traffic khi Intercept off. Không restart app hoặc thay proxy port khi nguyên nhân là request bị giữ.

### Bài 3 — Site map nhiều node nhưng browser chỉ duyệt trang chủ

Site map hiển thị 140 nodes, trong đó nhiều CSS/JS và URL tham chiếu. Người kiểm thử báo “đã test 140 endpoints”.

**Đáp án:** không có cơ sở. Phân loại static assets, references, observed HTTP requests, valid positive controls và security-checked targets; dùng ma trận method+route+role+fixture. Số node không phải mẫu số security coverage.

### Bài 4 — Cùng path, hai HTTP methods

Bạn thấy `GET /api/orders/ORDER-A` trong History. OpenAPI có thêm `DELETE /api/orders/{id}`, nhưng DELETE chưa được phê duyệt.

**Đáp án:** GET có thể được ghi OBSERVED/VALID nếu oracle đạt; DELETE là **DISCOVERED_REFERENCE/NOT_TESTED**, không gửi DELETE để làm đầy Site map. HTTP method là một chiều riêng của inventory; xin quyền/sandbox fixture nếu sau này cần test.

### Bài 5 — API trả 200 nhưng thực chất là login

Burp ghi cuối redirect chain là 200 HTML trang đăng nhập; target được kỳ vọng là `GET /api/me` JSON của Alice.

**Đáp án:** **AUTH_COVERAGE_INCOMPLETE**, không phải positive control PASS. Xem 302/Location và Content-Type/body, sửa test session/SSO, xác minh subject/role/tenant rồi mới đánh giá route.

### Bài 6 — Bob nhận 403 khi GET đơn hàng Alice

Alice đã GET ORDER-A thành công. Bob có auth canary hợp lệ với tenant B và GET cùng ID nhận 403, không có data tenant A.

**Đáp án:** đây là **một negative authorization control có bằng chứng**, nếu fixtures/roles được xác minh. Ghi request IDs, oracle, build và testcase; không suy toàn bộ ứng dụng đã không còn BOLA chỉ từ một ID.

### Bài 7 — Bob nhận 403 nhưng không login được

Alice GET ORDER-A thành công. Bob thử GET cùng ID nhận 403, nhưng `GET /api/me` của Bob cũng trả 401 vì cookie sai.

**Đáp án:** **AUTH_SETUP_INVALID** cho Bob. Kết quả 403 chưa kiểm chứng object-level authorization. Sửa phiên Bob, kiểm tra canary rồi chạy lại negative control trong phạm vi.

### Bài 8 — Một route chỉ được nhắc trong JavaScript

Trong JS bundle có chuỗi `/api/admin/legacy-export`, nhưng HTTP history chưa từng có request; app có feature flag.

**Đáp án:** ghi **DISCOVERED_REFERENCE**, không ghi OBSERVED/TESTED. Xác minh chủ sở hữu/scope, feature flag và role/test fixture trước khi quyết định có cần kiểm thử. Không tự active scan admin endpoint.

### Bài 9 — GraphQL chỉ có một path

Burp Site map có `POST /graphql`. Nhóm tuyên bố đã khám phá toàn bộ GraphQL API vì chỉ có một URL.

**Đáp án:** sai. Cần ghi **operation name/type, field/resolver, roles, variables, fixtures và response oracle** nếu có quyền; path đơn lẻ không biểu diễn toàn bộ bề mặt. Phân loại operations chưa được gọi là NOT_TESTED.

### Bài 10 — SPA chuyển trang nhưng không có request mới

Bạn chuyển trong SPA từ Catalog sang Orders. Browser đổi URL nhưng Burp HTTP history không có GET/POST nào mới.

**Đáp án:** có thể route client-side, cache/service worker hoặc không có network fetch. Xem browser Network và code/contract, kiểm tra bộ lọc Burp; không tự kết luận endpoint Orders không tồn tại hay đã kiểm thử xong.

### Bài 11 — Burp thấy IdP và CDN của bên thứ ba

Trong một hành trình login, Sites tree có thêm identity provider và CDN. Bạn muốn chọn cả hai làm target cho crawler tự động.

**Đáp án:** không được suy quyền từ History/Site map. Tách **observed traffic** và **approved active target scope**; chỉ thực hiện những thao tác SSO được phép, không crawl/audit host ngoài permission. Bảo vệ auth tokens trong History.

### Bài 12 — Scope filter làm Site map trống

Bạn bật “show only in scope”, Site map trống; khi tắt filter có nhiều URLs hợp lệ.

**Đáp án:** kiểm tra **Target scope rules**, host/scheme/port/path và filter. Không ghi “ứng dụng không có endpoints” từ một UI đang lọc sai. Đồng thời filter chỉ là cách hiển thị/phân loại, không tự đảm bảo việc bắt traffic ngoài scope không xảy ra.

### Bài 13 — Burp project của tuần trước được mở lại

HTTP history chứa 200 responses từ build A. Hôm nay đã deploy build B, bạn muốn dùng ngay results cũ chứng minh fix B.

**Đáp án:** thiếu **target build agreement**. Gắn run ID/timestamp cho phiên mới, xác minh image digest/build marker B và lặp lại những positive/security tests cần thiết. History A chỉ là bằng chứng quá khứ.

### Bài 14 — Một host có hai cổng

Scope cho phép `http://127.0.0.1:3000` nhưng Site map cũng có `http://127.0.0.1:3001` do trình duyệt load service khác.

**Đáp án:** cổng là một phần của target. Chỉ port 3000 in-scope nếu owner không cho thêm 3001. Không gửi request/audit 3001 vì cùng host loopback; kiểm tra scope matching qua cấu hình và xử lý raw traffic ngoài phạm vi theo policy.

### Bài 15 — HTTPS báo chứng chỉ không tin cậy

Burp Proxy thấy browser CONNECT tới HTTPS lab nhưng browser báo lỗi certificate. Người học định tắt xác minh TLS toàn OS.

**Đáp án:** chỉ cấu hình **Burp CA trong profile browser test** hoặc dùng Burp's browser nếu hỗ trợ; xác minh đúng instance. Không tắt TLS verification toàn hệ thống, không gắn nhãn server vulnerability chỉ vì interception trust setup lỗi.

### Bài 16 — Copy request sang Repeater gây thay đổi trạng thái

Một request POST tạo đơn hàng giả trong History bị gửi lại nhiều lần bằng Repeater dù mục tiêu ban đầu chỉ là đọc URL.

**Đáp án:** đây là **hành động chủ động/replay có side effect**, không phải passive viewing. Dừng, kiểm tra test data/cleanup và scope; chỉ replay với fixture, owner approval và oracle rõ. Không gửi lại POST chỉ để xem Response đã được lưu trong History.

### Bài 17 — 500 HTTP requests nhưng chỉ 4/10 target hợp lệ

History có 500 entries. Ten planned API/role targets, chỉ bốn có valid positive/negative controls; sáu còn lại login redirect hoặc chưa có fixture.

**Đáp án:** coverage là **4/10 planned target preconditions valid**, không phải 500 requests hoặc “40% an toàn”. Ghi sáu gaps, owners và kế hoạch xác minh; không tuyên bố security scan hoàn thành.

### Bài 18 — Burp không có khả năng auto scan trong edition

Một nhóm dùng edition Burp tập trung vào công cụ thủ công nhưng báo cáo CI ghi “Burp automated DAST passed” vì project đã có Site map.

**Đáp án:** **TOOL_CAPABILITY/REPORTING_MISMATCH**. Site map thủ công không là job audit tự động. Ghi manual discovery đúng nghĩa, dùng edition/sản phẩm hỗ trợ automation nếu có quyền hoặc xây security regression tests/ZAP plan phù hợp; không giả mạo scanner output.

### Bài 19 — Finding SAST không thấy trong Burp

CodeQL cảnh báo source→SQL sink ở route quản trị. Burp chỉ khám phá guest catalog nên không có request tới admin route. Developer yêu cầu đóng CodeQL finding là false positive.

**Đáp án:** Burp hiện có **coverage gap** trên admin route, không bác bỏ data flow SAST. Reviewer phải kiểm tra code/hypothesis, dùng role/fixture được phép để tạo runtime control nếu phù hợp. Phân biệt severity, confidence và reachability, không coi “không thấy trong History” là bằng chứng an toàn.

### Bài 20 — Thiết kế kế hoạch khám phá có thể kiểm toán

Với lab hoặc staging do bạn sở hữu, điền:

```text
Service/owner, permissions and approved environment:
Tool edition/version, project type and data classification:
Proxy listener host/port, browser profile and CA trust:
Target URL and deployed source/image identity:
Scope include/exclude + method/action restrictions:
Health/direct/proxied positive controls:
Journeys by guest/user/admin role and tenant:
Fixture list, auth canary, positive/negative oracles:
HTTP history evidence refs and status/schema:
Site map nodes: observed vs reference-only:
Endpoint inventory: method/path/version/role/fixture:
Coverage: planned, valid, partial, not tested, out-of-scope:
Static/SPA/GraphQL/WebSocket limitations:
Raw restricted evidence, redaction and retention:
Active scan/crawl approval (or NOT_PERFORMED):
Postflight/cleanup and known risks:
SAST/DAST test handoff, owner and next review:
```

**Tiêu chí đạt:** reviewer có thể nhìn vào hồ sơ và phân biệt **một URL được gợi ý, một request đã được Burp thấy, một business response hợp lệ và một security hypothesis đã được kiểm chứng**. Không cần xem credential thật và không cần chạy active scan ngoài phạm vi.

## 20. Checklist khám phá ứng dụng bằng Burp Suite

### Chuẩn bị quyền và đối tượng

- [ ] Target host/scheme/port và loại thao tác đã được owner cho phép?
- [ ] Đang làm trên lab/staging cô lập, không phải production ngoài quyền?
- [ ] Biết source/build/deployment digest hoặc build marker cần đối chiếu?
- [ ] Dùng synthetic data và tài khoản test riêng, không mang cookies người dùng thật?
- [ ] Có health, test fixture và điều kiện dừng nếu app unhealthy?
- [ ] Đã nhận diện payment, email, webhook, delete hoặc role-change endpoints không được gọi?
- [ ] Những host IdP/CDN/bên thứ ba đã được phân loại riêng?

### Burp project, listener và browser

- [ ] Đã xác nhận Burp edition/version thực và tính năng được sử dụng?
- [ ] Đã tạo đúng project/temporary session phù hợp retention?
- [ ] Project/raw HTTP history được lưu trong vùng có quyền, nếu persist?
- [ ] Listener đang chạy ở host/port thực, không trùng app port?
- [ ] Không expose proxy listener/API điều khiển ra mạng ngoài quyền?
- [ ] Burp's browser hoặc profile lab đã được cấu hình đi qua Proxy?
- [ ] Không có localhost/proxy bypass hoặc filter khiến request mất khỏi History?
- [ ] Intercept không vô tình giữ request khiến browser đứng?
- [ ] Với HTTPS, CA của Burp chỉ được trust trong profile test được cấp quyền?
- [ ] Không tắt TLS verification toàn cục để sửa certificate warning?
- [ ] Đã phân biệt loopback host/container/remote network namespace?

### Kiểm chứng request trong HTTP history

- [ ] Direct app health positive control đã đạt?
- [ ] cURL qua Burp proxy có trace marker/History entry mới?
- [ ] Request thực có đúng scheme, host, port, method, path và timestamp?
- [ ] Response có đúng status, Content-Type, schema và fixture?
- [ ] Đã xem redirect chain thay vì chỉ status cuối?
- [ ] Login HTML/401/403/404 được diễn giải theo positive hoặc negative oracle?
- [ ] Có tách requests từ các user/roles/tenants khác nhau?
- [ ] History filter không khiến bạn bỏ sót API hoặc host ngoài scope?
- [ ] Static assets, client routes và API requests không bị trộn làm một?
- [ ] Không replay request state-changing chỉ để đọc thông tin đã có trong History?

### Site map và Target scope

- [ ] Đã đối chiếu Site map với HTTP history thay vì chỉ đếm nodes?
- [ ] Các URL do link/JS/OpenAPI gợi ý có nhãn DISCOVERED_REFERENCE?
- [ ] URL chưa được gọi không bị gắn OBSERVED/TESTED?
- [ ] Mỗi target có method+normalized path+version+role+fixture khi phù hợp?
- [ ] Scope include/exclude đã được test với các URL positive/negative?
- [ ] Scope không tự bao gồm mọi host xuất hiện trong browser History?
- [ ] Cổng/protocol khác hoặc IdP/CDN không tự nhận quyền active testing?
- [ ] Có action/method restrictions ngoài URL scope matching?
- [ ] Đã ghi các state-changing methods chưa được phép gửi là NOT_TESTED?
- [ ] Có theo dõi Site map của đúng project/run và build?

### Authentication, API và công nghệ đặc thù

- [ ] Nếu app có auth, canary xác minh đúng subject/role/tenant và JSON?
- [ ] Positive resource fixture đã tồn tại và thuộc đúng test owner?
- [ ] Negative authorization request dùng principal hợp lệ khác?
- [ ] Session expired được phân loại, không làm giả kết quả 200?
- [ ] SPA client routes được phân biệt với HTTP API calls?
- [ ] JavaScript references chưa được gọi không bị tính là runtime coverage?
- [ ] GraphQL operations/resolvers được kiểm kê ngoài chỉ path `/graphql`?
- [ ] WebSocket handshake và messages chưa test được ghi là giới hạn?
- [ ] API versions và gateway/backend khác nhau không bị gộp sai?
- [ ] Worker/gRPC/queue không phù hợp HTTP proxy có kiểm tra thay thế?

### Tính đúng đắn của kết luận

- [ ] Mỗi endpoint có discovery source và evidence reference?
- [ ] Đã tách OBSERVED, RESPONDED, VALID_POSITIVE và SECURITY_CHECKED?
- [ ] Coverage có mẫu số planned targets, không dùng số request/URL thay thế?
- [ ] Có ghi những route/method/roles thiếu fixture hoặc permission?
- [ ] False positive có bằng chứng bác bỏ hypothesis?
- [ ] Không gọi coverage gap là false negative hoặc “không có lỗ hổng”?
- [ ] Không xem HTTP 200 HTML login là API success?
- [ ] Mọi finding có severity/confidence/impact phân biệt?
- [ ] Không tuyên bố Burp Scanner/audit đã chạy nếu chỉ duyệt thủ công?
- [ ] Không dùng Site map làm bằng chứng đã kiểm thử toàn bộ hệ thống?

### Bằng chứng, an toàn và bàn giao

- [ ] Raw Burp project/messages được giữ restricted khi cần?
- [ ] Summary đã redact cookies, tokens, auth codes, PII và URLs nhạy cảm?
- [ ] Có run ID, tool edition/version, target build, timestamps và scope version?
- [ ] Không lưu raw project vào repository công khai hoặc PR artifacts mở rộng quyền?
- [ ] Có retention, cleanup và khôi phục proxy/CA của browser test?
- [ ] Có hậu kiểm app health/data fixture nếu đã phát sinh actions?
- [ ] Burp manual discovery được mô tả chính xác, không ngụy tạo automated scan?
- [ ] CI/CD test plan có owner, fixtures, oracle và stop criteria?
- [ ] Scanner/test failure không bị biến thành PASS hay “0 findings”?
- [ ] Những gaps/rủi ro tồn đọng có owner và bước xác minh tiếp theo?

## 21. Kết luận

**Khám phá ứng dụng bằng lưu lượng duyệt và sơ đồ mục tiêu** là hoạt động nối hiểu biết về chức năng nghiệp vụ với bằng chứng HTTP của ứng dụng đang chạy. Với Burp Suite, người học cần tạo một đường đi **browser/client → Proxy → đúng target**, quan sát request/response trong **Proxy HTTP history**, dùng **Target Site map** để tổ chức các đường dẫn và **Target scope** để giới hạn phạm vi được phép. Dữ liệu khám phá chỉ có giá trị nếu gắn với phiên, build, role, fixture và response oracle cụ thể.

Hãy phân biệt các mức **URL được gợi ý, request đã quan sát, response hợp lệ, điều kiện thử đã xác minh và security invariant đã kiểm tra**. Một cây Site map lớn, nhiều request hoặc status 200 không chứng minh bao phủ tốt nếu phần lớn traffic là static assets, login redirects hay requests sai build. Đặc biệt, những endpoints sau đăng nhập cần **auth canary và positive/negative controls**; SPA, GraphQL và WebSocket cần đơn vị kiểm kê đúng với hành vi thực tế.

Khám phá thủ công không đồng nghĩa active vulnerability scanning. Mọi hình thức replay, crawl hay audit có khả năng gửi thêm request đều cần **phạm vi, quyền, dữ liệu giả, giới hạn tác động và quy trình dừng/cleanup** phù hợp. Burp project/history có thể chứa credentials và dữ liệu nhạy cảm; phải bảo vệ raw evidence và chỉ chia sẻ summary đã xử lý.

Cuối cùng, bản đồ khám phá tốt phải trở thành **endpoint inventory và test plan có thể tái hiện**: những route nào đã quan sát, những role/fixture nào có oracle hợp lệ, những hypotheses nào đang chờ kiểm chứng và những gaps nào còn lại. Khi kết hợp bản đồ đó với **Semgrep/CodeQL** ở tầng source và các bài kiểm tra **DAST có phạm vi** ở runtime, nhóm DevSecOps có thể chọn trường hợp kiểm thử đúng và báo cáo mức độ tin cậy của kết quả, thay vì đánh đồng “Burp có thấy URL” với “ứng dụng đã an toàn”.
