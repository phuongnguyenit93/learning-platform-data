# Chọn cấu hình quét thụ động, quét nhanh và quét chuyên sâu

Không phải mọi lần kiểm thử bảo mật động đều nên chạy tất cả quy tắc trên toàn bộ ứng dụng. Một pull request cần kết quả sớm; một đợt đánh giá trước phát hành cần kiểm thử sâu; còn một môi trường có dữ liệu nhạy cảm có thể chỉ được phép quan sát lưu lượng đã có. **Chọn cấu hình DAST** là quyết định đồng thời về **cách tạo lưu lượng, loại kiểm tra, quyền truy cập, độ phủ, thời gian, tác động và bằng chứng cần thu thập**.

Bài thuộc chương **Cấu hình DAST** trong mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun hướng tới phân biệt **SAST** (phân tích bảo mật tĩnh) với **DAST** (kiểm thử ứng dụng đang chạy), lựa chọn kỹ thuật theo rủi ro, đọc và xác minh kết quả, xử lý false positive và đưa các kiểm tra **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài này tập trung ba hồ sơ quét: **thụ động**, **nhanh** và **chuyên sâu**, dùng OWASP ZAP làm công cụ minh họa.

**Mục tiêu học tập:**

- Phân biệt **passive scanning**, **spider/crawling**, **active scanning**, không đánh đồng mọi hình thức tạo lưu lượng.
- So sánh **ZAP Baseline Scan, Full Scan, API Scan**, và các job của **Automation Framework**.
- Chọn hồ sơ theo permission, môi trường, độ phủ, rủi ro tác động, ngân sách thời gian và nhu cầu phát hiện.
- Thiết lập Context, Scope, exclusions, session, authentication, policy, thời gian, concurrency, delay và báo cáo.
- Đọc và vận dụng ví dụ lệnh, YAML quét passive/baseline/active với giới hạn rõ.
- Đánh giá coverage, alert, false positive/false negative, tính hoàn thành của scanner và thiết kế quality gate CI/CD.

> **Nguyên tắc:** “Quét nhanh” không mặc nhiên đồng nghĩa “quét thụ động”; “quét thụ động” không bảo đảm toàn bộ pipeline không tạo request nếu có spider hoặc bộ test khác. Mọi request chủ động, kể cả khám phá, phải nằm trong phạm vi đã được cấp quyền.

## 1. Ba loại hành vi cần phân biệt trước khi chọn cấu hình

### 1.1. Passive scanning: phân tích request và response đã có

Trong ZAP, **passive scan** phân tích các message mà proxy hoặc công cụ khác đưa vào, **không sửa message để gửi payload kiểm thử chủ động**. Nó thường phát hiện dấu hiệu ở header, cookie, cache, disclosure, cấu hình và một số pattern phản hồi.

Ví dụ:

- Cookie phiên thiếu thuộc tính **Secure/HttpOnly/SameSite** theo quy tắc và ngữ cảnh.
- Response không có một số security header cần thiết.
- Thông tin debug/stack trace hoặc chi tiết kỹ thuật bị phản hồi công khai.
- Dấu hiệu rò rỉ thông tin trong URL, HTTP header hoặc nội dung response.
- Một số cách dùng tài nguyên bên ngoài, mixed content hoặc khai báo cache có vấn đề.

**Độ phủ passive phụ thuộc traffic đã quan sát**. Nếu không có request tới một endpoint, không nên kết luận endpoint đó đã được kiểm. Nếu ZAP chỉ thấy trang login, báo cáo passive rỗng không chứng minh API phía sau login an toàn.

### 1.2. Spider/crawling: chủ động khám phá URL

**Spider** lần theo liên kết, tài nguyên, form hoặc tương tác browser để phát hiện URL mới. Trong quá trình đó nó **gửi request thật**. Một crawler không gửi payload injection vẫn có thể gây ảnh hưởng nếu ứng dụng triển khai sai GET, có endpoint tạo tác dụng phụ, redirect sang dịch vụ khác hoặc rate limit quá thấp.

- **Traditional Spider:** phù hợp với MPA và HTML link, nhưng có thể bỏ sót SPA.
- **AJAX/Client Spider:** có thể nhìn thấy nhiều route do JavaScript tạo; đổi lại tốn tài nguyên và cần session.
- **Manual Explore/browser automation:** kích hoạt workflow có chủ đích với dữ liệu giả.
- **OpenAPI/GraphQL import:** bổ sung operation từ contract, nhưng không tự chứng minh mỗi operation đã được thực thi.

### 1.3. Active scanning: gửi request thử tìm dấu hiệu lỗ hổng

**Active scan** thay đổi hoặc tạo request kiểm thử để phát hiện một số kiểu lỗi như injection hoặc xử lý đầu vào nguy hiểm. Nó có thể gây tăng tải, lỗi, side effect hoặc gọi tích hợp bên ngoài. Một số rule có **strength** cao gửi nhiều biến thể request hơn. Vì vậy cần staging cô lập, quyền kiểm thử rõ, data reset, giới hạn tốc độ và theo dõi server.

**ZAP Full Scan** theo tài liệu chính thức gồm spider rồi **active scan**. Đặt timeout ngắn không làm full scan thành passive scan.

~~~mermaid
flowchart TD
    A["Nguồn tạo lưu lượng: browser, test, spider"] --> B["HTTP messages"]
    B --> C["Passive rules đọc thông điệp"]
    A --> D{"Cho phép active testing?"}
    D -- "Không" --> E["Báo cáo passive + coverage"]
    D -- "Có, môi trường cô lập" --> F["Active scan: thử input có kiểm soát"]
    F --> B
    C --> G["Alerts cần triage"]
    E --> G
~~~

**Khác biệt quan trọng:** Passive rules không tự phát payload, nhưng **spider làm nguồn traffic cho passive rules** thì có gửi request. Do đó Baseline Scan dùng spider + passive rules, không phải mô hình “không phát sinh request nào”.

## 2. Ba hồ sơ quét theo mục đích vận hành

| Tiêu chí | **Thụ động (passive-only)** | **Nhanh (baseline/quick)** | **Chuyên sâu (deep/active)** |
|---|---|---|---|
| Mục tiêu | Kiểm các thông điệp đã có | Tín hiệu sớm ở build mới | Điều tra sâu các bề mặt trọng yếu |
| Nguồn dữ liệu | Traffic từ test/browser đã được phép | Spider giới hạn + traffic hợp lệ | Crawler/API tests + active request |
| Passive rules | Có | Có | Có |
| Active rules | Không | Không với baseline thuần | Có, lựa chọn theo policy |
| Gửi request mới bởi ZAP? | Không nếu chỉ chờ traffic đã có | Có, vì spider | Có, vì spider và active scan |
| Tốc độ tương đối | Tùy khối lượng traffic | Nhanh, có giới hạn | Chậm hơn, có thể tốn nhiều tài nguyên |
| Rủi ro tác động | Thường thấp nếu traffic nguồn an toàn | Có rủi ro khám phá/redirect | Cao hơn, đòi hỏi kiểm soát chặt |
| Độ phủ | Các đường test đã đi qua | Các URL mà crawler tìm được | Các URL, dữ liệu và rule thực sự thử |
| CI/CD | Passive sau API tests | PR smoke hoặc nightly | Release/staging/kiểm tra định kỳ |
| Nhược điểm | Không tìm endpoint chưa thấy | Chưa kiểm sâu lỗ hổng injection | Không tự hiểu mọi logic nghiệp vụ |

**Đây là ba hồ sơ thiết kế, không phải ba nút giống hệt trong mọi phiên bản ZAP.** Cần kiểm chính xác các job đang bật.

### 2.1. Baseline khác passive-only

ZAP **zap-baseline.py** thường chạy spider **mặc định khoảng một phút**, rồi đợi passive scanner xử lý và xuất báo cáo. Script không thực hiện active scan, nhưng spider có request mạng. Vì thế:

- Nếu quy định **chỉ phân tích traffic đã được tạo từ trước**, hãy chọn passive-only không spider.
- Nếu quy định **cho phép khám phá host staging giới hạn thời gian nhưng không cho active payload**, Baseline phù hợp hơn.

### 2.2. Full Scan khác Baseline

ZAP **zap-full-scan.py** chạy Traditional Spider, có thể thêm modern spider, rồi **active scan**. Nó không phải Baseline chỉ tăng thời gian. Khi dùng Full Scan phải có quyền **active testing**, danh sách exclusions và dữ liệu có thể reset.

### 2.3. API Scan cần kiểm mặc định của script

ZAP **zap-api-scan.py** có thể kiểm các operation được mô tả bởi **OpenAPI/GraphQL** và có chế độ active scan. Để chạy theo hướng baseline, tài liệu mô tả cờ **-S** bỏ active scan. Không tự suy rằng scan “API specification” là passive.

### 2.4. Quick Start trong GUI không đồng nghĩa quét thụ động

Một tính năng **Automated Scan** có thể thiết lập spider lẫn active scan tùy tùy chọn của ZAP. Chỉ tên “quick/automated” không nói lên payload được gửi. Kiểm plan và policy trước khi thực thi.

## 3. Chọn hồ sơ theo năm yếu tố

1. **Permission:** Có được gửi request mới không? Có cho phép active payload không? Có được thay đổi trạng thái không?
2. **Environment:** Production, staging hay sandbox? Có cô lập khỏi email/payment và dữ liệu thật không?
3. **Coverage:** Cần kiểm header/cookie, hay injection, authorization A/B, logic nghiệp vụ? Có đủ role/state không?
4. **Time/resource:** PR chỉ vài phút, nightly hàng giờ hay phiên kiểm định sâu trước release? Có giới hạn CPU/DB/traffic không?
5. **Confidence/evidence:** Cần tín hiệu sơ bộ hay bằng chứng tái hiện với request/response và dữ liệu giả?

| Điều kiện | Cấu hình phù hợp hơn | Lý do |
|---|---|---|
| Không được phát request ngoài traffic đã có | Passive-only | Tuân thủ ranh giới |
| Chỉ muốn kiểm header/cookie sau browser tests | Passive-only | Không cần spider |
| MPA staging cho spider GET an toàn | Baseline nhanh | Phát hiện link rồi passive scan |
| SPA có route JS động | Quick + browser/AJAX theo scope | Traditional Spider thường thiếu |
| API không có HTML | OpenAPI/import + API tests | Spider HTML không đủ |
| Trước release có staging cô lập và quyền active | Deep có chọn lọc | Có môi trường xác minh |
| Cần kiểm BOLA giữa user A/B | Security test có assertion, kèm passive/DAST | Active scanner tự động chưa biết owner |
| Endpoint thanh toán gửi dịch vụ ngoài | Mock/integration theo quyền, exclude active | Tránh tác động thật |
| Thiếu account đăng nhập | INCOMPLETE/AUTH_GAP | Không chọn deep để che lỗ hổng coverage |

## 4. Cấu hình nền bắt buộc cho mọi mức quét

### 4.1. Scope và Context

Trong ZAP:

- **Context** nhóm các URL cùng quy tắc include/exclude, authentication và session.
- **Scope** xác định những Context/URL được đánh dấu **in scope**.
- **Safe Mode:** chặn thao tác có thể nguy hiểm.
- **Protected Mode:** chỉ cho phép thao tác có thể nguy hiểm trên URL trong Scope.
- **Standard Mode:** không có hạn chế như Protected Mode.
- **ATTACK Mode:** có thể tự quét chủ động node in-scope mới phát hiện; không dùng làm mặc định cho học tập/CI.

Protected Mode là hàng rào tốt nhưng **không thay egress firewall**, không ngăn mọi request từ browser hoặc script ngoài ZAP.

Giả sử chỉ được phép:

~~~text
https://shop.staging.example.test/
https://api.staging.example.test/api/
~~~

Các hostname **.test** chỉ là placeholder, không phải đích công khai để thử.

Ví dụ regex ràng buộc host cho trang web:

~~~regex
^https://shop\.staging\.example\.test(?:/.*)?$
~~~

Regex API:

~~~regex
^https://api\.staging\.example\.test/api(?:/.*)?$
~~~

Không dùng **.*example.test.*** hay **contains("staging")**: có thể match sai host hoặc production. Kiểm scheme/port/path, userinfo, redirect, các URL có query và tương đương route theo parser thực tế.

### 4.2. Exclusion theo hành vi, không chỉ URL

| Endpoint/hành động | Lý do cần loại trừ hoặc xin quyền riêng |
|---|---|
| /payments/charge | Có giao dịch tài chính |
| /admin/reset-all | Xóa hoặc sửa hàng loạt |
| /notifications/send | Gửi email/SMS |
| /logout | Làm mất session đang scan |
| /bulk-import | Tạo tải và dữ liệu lớn |
| /webhooks/trigger | Gọi dịch vụ ngoài |
| /exports/large | Tải dữ liệu/chiếm tài nguyên |
| /migrations/run | Thay đổi trạng thái hệ thống |

Phân biệt **exclude khỏi Context/spider/active scan** với **exclude alert**: ẩn một alert không chặn request gửi tới endpoint ấy. Với thao tác tuyệt đối không được gọi, cấu hình nguồn tạo request và network egress phải thực thi ranh giới.

### 4.3. Redirect

Một response **30x** có thể chỉ sang IdP, CDN hoặc production ngoài scope. Hãy kiểm lại URL đích ở mỗi hop; giới hạn số hop **không thay kiểm đích**. Nếu không được cấp quyền, dừng thay vì tự active scan đích redirect.

### 4.4. Authentication/session

Cần có:

- Tài khoản test đúng role, không dùng credential thật từ production.
- Login method và session management phù hợp.
- Verification endpoint hoặc dấu hiệu chắc chắn scanner còn đăng nhập.
- Tài nguyên fixture cho owner A/B và trạng thái nghiệp vụ.
- Cơ chế token renewal nếu phiên hết hạn.
- Che Cookie/Authorization/CSRF token khỏi report, HAR và log.

Một scan thu được 100 URL nhưng hầu hết là **/login** và response **401** không chứng minh đã kiểm endpoint sau đăng nhập.

## 5. Hồ sơ thụ động: cấu hình passive rules trên traffic đã có

### 5.1. Mục tiêu và giới hạn

Hồ sơ passive-only phù hợp khi bộ test đã tạo request hợp lệ, hoặc muốn quan sát traffic manual trong phạm vi cho phép. **Không chạy spider, requestor, activeScan** trong job ZAP chỉ để tạo thêm traffic.

~~~mermaid
flowchart LR
    A["Browser/API tests được phép"] --> B["ZAP proxy nhận request/response"]
    B --> C["Passive scanner phân tích"]
    C --> D["Đợi queue hoàn thành"]
    D --> E["Report alerts + coverage"]
~~~

Những điều hồ sơ này **không tự xác nhận**: BOLA/IDOR giữa hai chủ sở hữu; SQL injection cần input đặc biệt; SSRF do backend gửi request ngoài; một route chưa được quan sát; những nhánh logic không có traffic.

### 5.2. Automation Framework YAML minh họa

Kế hoạch sau **chỉ xử lý những thông điệp đã đi qua cùng phiên ZAP**. Nó không tạo traffic nếu chạy độc lập mà không có test/browser nào gửi request.

~~~yaml
env:
  contexts:
    - name: "staging-passive"
      urls:
        - "https://shop.staging.example.test"
      includePaths:
        - "^https://shop\\.staging\\.example\\.test(?:/.*)?$"
      excludePaths:
        - "^https://shop\\.staging\\.example\\.test/(?:payments|admin/reset-all)(?:/.*)?$"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true
      maxAlertsPerRule: 20

  # Kế hoạch này giả định traffic đã có trong phiên ZAP.
  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: "traditional-json"
      reportDir: "/zap/wrk"
      reportFile: "passive-report.json"
      reportTitle: "Passive Staging DAST"
~~~

**Lưu ý:**

- **passiveScan-config** nên đặt trước các job tạo traffic.
- **passiveScan-wait** đợi queue, không sinh request.
- **report** chỉ phản ánh dữ liệu đã quan sát; không có request thì không có độ phủ thực tế.
- Đường **/zap/wrk** cần được mount/chia quyền trong runner nếu muốn ghi artifact.
- Tên job, template và tham số cần được kiểm với phiên bản ZAP đang dùng, ví dụ bằng **-autocheck**.
- Đối với passive-only chuẩn trong CI, nên điều phối **test suite tạo traffic** và **job passive-scan wait** trong cùng phiên ZAP, không chạy từng đoạn độc lập rồi mong traffic tự xuất hiện.

### 5.3. Kiểm hoàn thành hồ sơ passive

Một PASS có cơ sở cần:

- Bộ browser/API tests đã chạy thành công.
- ZAP đã thấy request trong Scope, đúng build và account.
- Passive queue đã xử lý xong trong giới hạn.
- Report được tạo và xử lý bí mật đúng policy.
- Các route/method/role cần thiết đã có traffic hoặc được ghi **coverage gap**.

**Không có alert không đồng nghĩa không có lỗi** nếu request đầu vào gần như trống.

## 6. Hồ sơ nhanh: ZAP Baseline Scan

**Baseline Scan** là cách thực hiện hữu ích cho PR/nightly smoke: spider giới hạn thời gian, rồi passive scan.

### 6.1. Quy trình

~~~mermaid
flowchart TD
    A["Seed URL staging"] --> B["Traditional Spider giới hạn"]
    B --> C["Ghi request/response"]
    C --> D["Passive scanner"]
    D --> E["Đợi queue"]
    E --> F["Báo cáo WARN / FAIL / INFO"]
    F --> G["Triage + coverage"]
~~~

**Không hiểu “Baseline không active scan” thành “Baseline không phát request”.** Spider là hoạt động mạng và vẫn cần quyền khám phá.

### 6.2. Lệnh container minh họa trên môi trường test

Giả sử Docker network **zap-test-net** đã tồn tại và phân giải host test tới dịch vụ staging cô lập, thư mục reports đã được tạo trước.

~~~bash
docker run --rm \
  --network zap-test-net \
  -v "$PWD/reports:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://shop.staging.example.test \
  -m 1 \
  -T 6 \
  -J baseline.json \
  -r baseline.html
~~~

**Giải thích:**

| Tùy chọn | Ý nghĩa |
|---|---|
| **-t** | Target URL gồm scheme |
| **-m** | Số phút cho spider, mặc định Baseline thường 1 phút |
| **-T** | Thời gian tối đa để chờ ZAP khởi động và passive scan theo script |
| **-D** | Số giây chờ passive scanning theo packaged script |
| **-r** | File báo cáo HTML |
| **-J** | File báo cáo JSON |
| **-c** | Config rule WARN/FAIL/IGNORE |
| **-n, -U** | Context và user khi scan có xác thực |
| **-j** | Bật thêm modern spider theo tính năng bản ZAP dùng |

**Quan trọng:** Ví dụ có host **.test** và chỉ dùng mạng thử nghiệm. Image tag **stable** có thể thay đổi theo thời gian; trong CI nên pin version hoặc digest. Thời gian **-m** không phải timeout cho toàn pipeline; cần cả timeout runner. Chạy script chỉ khi host/method/path và môi trường được cấp quyền.

### 6.3. Exit code Baseline và Full Scan packaged script

| Exit code | Ý nghĩa |
|---|---|
| **0** | Không có WARN/FAIL theo quy tắc cấu hình của script |
| **1** | Có ít nhất một alert bị phân loại **FAIL** |
| **2** | Có WARN nhưng không có FAIL |
| **3** | Lỗi khác |

**Đây không phải severity của lỗ hổng theo CVSS.** Tệp config packaged scan có thể nâng alert ID thành FAIL hoặc hạ thành WARN/IGNORE; phải dựa trên triage và chính sách. Code **3** không được coi là “không tìm thấy lỗi”.

### 6.4. Quản lý quy tắc

Ví dụ dạng config script, tạo tệp mẫu thực tế bằng **-g** để có đúng cú pháp và các rule ID của phiên bản:

~~~text
10010    WARN    (Cookie No HttpOnly Flag)
10015    WARN    (Cache-control configuration)
10020    FAIL    (Review framing policy)
~~~

Các dấu cách bên trên chỉ để dễ đọc; cấu hình script thực dùng dạng trường phân tách phù hợp, nên tạo từ **-g** và sửa. Không gắn FAIL cho mọi alert chưa triage; một ứng dụng có CSP framing policy hợp lệ có thể không cần cùng kiểu header như ứng dụng khác.

## 7. Hồ sơ nhanh bằng Automation Framework: spider + passive

Nếu cần quản trị kế hoạch YAML có version-control, có thể dùng:

~~~yaml
env:
  contexts:
    - name: "staging-quick"
      urls:
        - "https://shop.staging.example.test"
      includePaths:
        - "^https://shop\\.staging\\.example\\.test(?:/.*)?$"
      excludePaths:
        - "^https://shop\\.staging\\.example\\.test/(?:payments|notifications/send|admin/reset-all)(?:/.*)?$"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true
      maxAlertsPerRule: 20

  - type: spider
    parameters:
      context: "staging-quick"
      url: "https://shop.staging.example.test/"
      maxDuration: 1

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: "traditional-json"
      reportDir: "/zap/wrk"
      reportFile: "quick-report.json"
      reportTitle: "Quick Staging DAST"
~~~

**Giải thích:**

1. Có **spider**, tức ZAP gửi request khám phá.
2. Không có job **activeScan**, nên plan này không thực hiện active scan từ các job đã khai báo.
3. **maxDuration** của spider giới hạn thời gian khám phá; không thay quota request tổng và không tự phát hiện SPA đầy đủ.
4. Job **passiveScan-wait** phải chạy sau spider để report không bị xuất khi hàng đợi vẫn còn dữ liệu.
5. Nếu không có URL nào khớp Context, report có thể rỗng; cần kiểm coverage trước PASS.
6. Nếu môi trường có endpoint nhạy cảm, phải cấu hình exclusions ở **nguồn tạo request** và network policy, không chỉ ẩn alert.

### 7.1. Kiểm plan trước khi chạy

Với ZAP CLI đã được cài trong môi trường phù hợp:

~~~bash
./zap.sh -cmd -autocheck quick.yaml
~~~

Tùy chọn **-autocheck** kiểm plan theo Automation Framework; nó không gửi active payload và **không chứng minh app an toàn**. Khi đã có quyền kiểm thử và kết nối staging:

~~~bash
./zap.sh -cmd -autorun quick.yaml
~~~

**Mã thoát Automation Framework** khác với packaged scan scripts khi dùng điều kiện của chính framework và **exitStatus job**. Không áp dụng một cách máy móc bảng exit code Baseline cho mọi YAML plan.

## 8. Hồ sơ chuyên sâu: active scan có chọn lọc

Quét chuyên sâu giúp kiểm những rủi ro cần tạo input thử và đọc hành vi runtime. Nó chỉ nên được chọn khi có **staging cô lập, quyền active scan và khả năng khôi phục trạng thái**.

### 8.1. Tiền điều kiện

1. Chủ ứng dụng phê duyệt host, path, method, loại payload/kiểm thử và thời gian.
2. Môi trường không chứa dữ liệu khách hàng thật và không gửi giao dịch tài chính/email thật.
3. Có tài khoản thử nghiệm, quyền theo role, fixture và cách reset.
4. Có Context/Scope, exclusions, redirect/egress policy.
5. Có giới hạn thời gian, rule, thread, delay và người chịu trách nhiệm giám sát.
6. Có log, metric CPU/DB/network để phát hiện tải bất thường.
7. Có điểm dừng khi request vượt quyền hoặc side effect bất thường.
8. Đã xác minh scanner không bị kẹt ở login/401/403.
9. Kết quả baseline/integration tests trước quét đã được ghi để so sánh.
10. Có người đủ chuyên môn review false positive/negative và kết quả khôi phục.

### 8.2. Strength khác Threshold

**Active Scan Policy** của ZAP có:

- **Attack Strength (Low, Medium, High, Insane):** thay đổi mức độ và số lần thử của rule, thường ảnh hưởng nhiều đến request/time.
- **Alert Threshold (Off, Low, Medium, High):** quyết định ngưỡng nhạy của rule để báo finding; **không phải CVSS severity**.
- **Threshold Off:** tắt rule trong policy.
- **Strength Low:** không phải bảo đảm an toàn cho mọi endpoint.
- **Threshold High:** có thể giảm false positive, nhưng có thể gây false negative khi bằng chứng yếu hơn.

Không chọn **Insane** chỉ để “chuyên sâu nhất”, vì có thể tạo khối lượng request rất lớn. Với endpoint có side effect, **rule selection** và quyền còn quan trọng hơn Strength.

### 8.3. Chọn endpoint theo tác động

| Bề mặt | Hướng kiểm thử |
|---|---|
| API tìm kiếm/read-only với dữ liệu giả | Active scan chọn lọc được cấp quyền |
| API cập nhật đơn draft | Test tích hợp/manual có assertion, reset dữ liệu |
| API thanh toán | Mock/test partner, loại trừ active đại trà |
| Trang admin | Kiểm theo role/authorization, không tự dựa vào một phiên |
| GraphQL mutation | Chỉ operation có fixture và phê duyệt |
| Webhook/SSRF | HTTP stub, egress log; không gọi network ngoài |
| Upload/large export | Giới hạn size và test riêng |
| Login/logout | Kịch bản auth riêng; tránh phá session scan |

## 9. Automation Framework chuyên sâu với chính sách giới hạn

Kế hoạch sau chỉ là **mẫu hướng dẫn** dành cho **endpoint tìm kiếm trên staging đã được phê duyệt active scan**. Chưa có credential, DNS hay mạng thực; không dùng nguyên mẫu để quét production.

~~~yaml
env:
  contexts:
    - name: "staging-deep"
      urls:
        - "https://api.staging.example.test"
      includePaths:
        - "^https://api\\.staging\\.example\\.test/api/v1/search(?:\\?.*)?$"
      excludePaths:
        - "^https://api\\.staging\\.example\\.test/api/v1/(?:payments|bulk-delete|messages/send)(?:/.*)?$"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true
    maxDuration: 1800

jobs:
  - type: passiveScan-config
    parameters:
      scanOnlyInScope: true

  - type: spider
    parameters:
      context: "staging-deep"
      url: "https://api.staging.example.test/api/v1/search"
      maxDuration: 1

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: activeScan
    parameters:
      context: "staging-deep"
      url: "https://api.staging.example.test/api/v1/search"
      defaultStrength: "Low"
      defaultThreshold: "Medium"
      maxScanDurationInMins: 15
      maxRuleDurationInMins: 2
      delayInMs: 250
      threadPerHost: 1

  - type: report
    parameters:
      template: "traditional-json"
      reportDir: "/zap/wrk"
      reportFile: "deep-report.json"
      reportTitle: "Focused Active Staging DAST"
~~~

**Cần đọc mẫu với các điều kiện sau:**

- **activeScan chắc chắn chủ động gửi request**, chỉ được chạy khi đã được cấp phép.
- Regex giới hạn một path tìm kiếm, nhưng phải kiểm URL thực tế, query, redirect và request phát sinh.
- **defaultStrength Low** và **threadPerHost 1** giảm tải, không ngăn hoàn toàn một payload gây side effect.
- **maxDuration** môi trường và **maxScanDurationInMins** là giới hạn khác nhau; runner CI vẫn cần timeout.
- Khi cần quy tắc thật sự hẹp, nên dùng **activeScan-policy** với **Threshold Off** cho rule không được phép, rồi bật chính xác rule được duyệt.
- Nếu endpoint cần login, phải bổ sung auth/user/verification và test phiên có hiệu lực. Không xem 401/403 là PASS.
- **Network egress** phải chặn đích ngoài phạm vi, vì Scope ZAP không bảo vệ mọi nguồn request hoặc dịch vụ phụ trợ.
- Lưu report với secret đã che; không đưa token lên repository.

### 9.1. Full Scan packaged script

ZAP cũng có:

~~~bash
# Chỉ là ví dụ tên lệnh; không chạy nếu thiếu quyền active testing.
zap-full-scan.py -t https://shop.staging.example.test
~~~

Script này **chạy active scan** sau spider theo tài liệu chính thức. Không thể biến nó thành passive-only chỉ bằng cách giảm thời lượng spider. Nếu cần kiểm soát ngữ cảnh/operation chặt hơn, **Automation Framework** có thể phù hợp hơn.

## 10. Authentication và độ phủ chức năng

Một scan “deep” nhưng không đăng nhập được thường chỉ quét login và asset công khai. Số lượng request cao không đủ làm bằng chứng.

### 10.1. Các tình huống auth thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Toàn bộ API trả 401 | Token sai/hết hạn | Xác minh session, login test |
| Chỉ thấy login page | Crawler không có workflow auth | Browser auth hoặc test API |
| Trang admin trả 403 bằng reader | Role không đúng | Đánh dấu AUTH_GAP, xin tài khoản test |
| 302 lặp về SSO | IdP/redirect không được phép hoặc login hỏng | Mock/test IdP, không tự quét ngoài scope |
| CSRF token invalid | Token không được cập nhật | Kiểm framework/CSRF flow |
| Request thật chỉ dùng một tenant | Thiếu multi-tenant coverage | Test A/B với fixture giả |
| Form login có CAPTCHA | Automation không được phê duyệt bypass | Dùng test-only flow do chủ hệ thống thiết kế |

### 10.2. BOLA/IDOR không phải lỗi scanner tự biết hết

Để kiểm **A có xem được tài nguyên của B hay không**, cần ít nhất **hai tài khoản test**, dữ liệu A/B được tạo trước và assertion quyền. Một active scanner tự động với một session có thể không suy được yêu cầu nghiệp vụ này. Tách test authorization có mục tiêu khỏi tìm kiếm injection tự động.

## 11. Thiết lập thời gian, tải và điểm dừng an toàn

| Tham số/cơ chế | Giới hạn gì? | Không giới hạn gì? |
|---|---|---|
| Spider maxDuration | Thời gian khám phá | Số request từ test khác |
| Passive wait maxDuration | Thời gian chờ passive queue | Độ phủ endpoint |
| Active maxScanDurationInMins | Thời gian active job | Tác động của request đầu tiên |
| maxRuleDurationInMins | Thời gian một rule | Tất cả rule cộng lại |
| threadPerHost | Worker song song theo host | Chắc chắn requests/second |
| delayInMs | Khoảng nghỉ giữa một số request | Toàn bộ traffic ứng dụng |
| Attack Strength | Mức thử của rule | Quyền với endpoint |
| Threshold Off | Rule không chạy | Các rule khác |
| Exclude Paths | URL trong phạm vi điều khiển được cấu hình | Browser/third-party/egress bên ngoài |
| Runner timeout | Thời gian toàn CI job | Việc request đã được gửi |

**Đặt rule điểm dừng trước khi chạy**: nếu xuất hiện request ngoài quyền, dữ liệu thật bị ảnh hưởng, 5xx/resource spike vượt ngưỡng đã thống nhất hoặc mất khả năng giám sát, **dừng**, giữ evidence tối thiểu và báo owner. Không tăng Strength hoặc thread khi hệ thống đang bất ổn.

## 12. Quét nhanh một MPA khác quét nhanh một SPA hoặc API

### 12.1. Website nhiều trang

Có thể bắt đầu với Traditional Spider + passive, kiểm các form và link theo Scope. Vẫn loại trừ logout, thanh toán, xóa dữ liệu, và không coi GET là luôn không có side effect.

### 12.2. Single-Page Application

SPA có thể chỉ trả một HTML shell và gọi API qua **fetch/XHR** khi người dùng thao tác. Cần browser automation hoặc AJAX/Client Spider được cấp phép để tạo traffic. Các request cache/service worker hoặc route chỉ chạy sau login cũng ảnh hưởng coverage.

### 12.3. REST API và OpenAPI

Import OpenAPI giúp biết method/path/schema nhưng **không tự đồng nghĩa các operation đã được thực thi**. Quét nhanh nên phối hợp test API read-only, role phù hợp và dữ liệu giả. Những POST/PATCH/DELETE có side effect cần test riêng đã phê duyệt.

### 12.4. GraphQL và WebSocket

Một POST **/graphql** có thể mang nhiều query/mutation; handshake WebSocket có nhiều message type. Đếm một URL không đại diện mọi hành vi. Khi chọn deep scan, chia theo **operation/message**, role và state, loại trừ mutation có tác động.

## 13. Kết hợp Semgrep/CodeQL với ZAP: bù điểm mù của DAST

**SAST** đọc mã và suy ra đường dữ liệu tới sink, hữu ích ngay trên pull request. **DAST** quan sát ứng dụng triển khai thật và kiểm hành vi request/response. Không nên dùng một kết quả để tự bác bỏ kết quả khác.

| Tình huống | SAST giúp gì? | DAST giúp gì? |
|---|---|---|
| SQLi trong helper | Tìm source→SQL sink | Test đường request hợp lệ và xử lý query |
| XSS | Tìm DOM/HTML sink đáng ngờ | Kiểm response/browser render đúng ngữ cảnh |
| SSRF | Tìm URL input→HTTP client | Stub/egress log xác minh outbound |
| BOLA/IDOR | Kiểm logic auth tại code | Test A/B với tài nguyên giả |
| Security headers | Có thể kiểm một số cấu hình | Quan sát header runtime dễ hơn |
| Route ẩn | Tìm controller/router ở source | Xem crawler có đạt đúng route không |
| Feature flag | Đọc nhánh code | Xác minh flag và state khi chạy |
| False positive | Xem guard/sanitizer | Xác minh hành vi và side effect |

**Ví dụ:** CodeQL chỉ ra dữ liệu request tới một hàm ghép SQL. ZAP Baseline không báo lỗi không có nghĩa CodeQL false positive: Baseline không thực hiện active injection, có thể chưa đăng nhập hoặc chưa đi đúng code path. Cần review code, test tích hợp và DAST có mục tiêu.

## 14. Đọc báo cáo, xử lý false positive và false negative

### 14.1. Alert không đồng nghĩa lỗ hổng đã được xác minh

Một rule passive có thể cảnh báo thiếu header **X-Frame-Options**, nhưng ứng dụng có **CSP frame-ancestors** phù hợp ở đúng trang. Có thể là false positive, not applicable hoặc yêu cầu policy khác; phải kiểm headers và mục đích response.

Một rule active có thể báo dấu hiệu injection từ phản hồi bất thường; cần kiểm input, nhánh, role, server log và dữ liệu sau thao tác. Một HTTP 500 không tự chứng minh exploitation.

### 14.2. Những nguyên nhân gây false negative

- Scanner chưa thấy endpoint cần auth/role.
- Traditional Spider bỏ sót route SPA/GraphQL operation.
- Baseline chỉ có passive, không gửi payload phù hợp.
- Active policy tắt rule liên quan.
- Scanner dừng trước thời hạn hoặc quá tải.
- Test data không có, endpoint trả 404/409.
- CSRF token hoặc session hết hạn.
- Cần nhiều bước nghiệp vụ, không có test tạo state.
- DAST không nhìn thấy luồng backend outbound.
- API mới chỉ có trong source nhưng chưa được đưa vào inventory.

**Không có alert** không được dùng làm điều kiện PASS nếu thiếu bằng chứng về **scan health** và **coverage**.

### 14.3. Bảng triage

| Kết luận | Khi nào | Hành động |
|---|---|---|
| **Confirmed** | Có bằng chứng rủi ro khả thi và trái policy | Sửa, thêm regression |
| **False positive** | Có lý do kỹ thuật chứng minh alert không áp dụng | Ghi evidence, tinh chỉnh rule |
| **Needs investigation** | Thiếu source/state/role/log | Giữ mở, bổ sung test |
| **Not applicable** | Rule không liên quan kiến trúc/ngữ cảnh | Ghi điều kiện |
| **Coverage gap** | Chưa thực thi đúng operation/role/state | Cải thiện discovery/test |
| **Scanner incomplete** | Job lỗi, timeout, thiếu auth | Không xem là PASS |
| **Accepted risk** | Rủi ro có phê duyệt ngoại lệ | Owner, thời hạn, biện pháp bù trừ |

## 15. Đo độ phủ thay vì chỉ đếm alert

Hãy giữ ít nhất các lớp:

1. **Inventory** — operation được biết từ OpenAPI/router/gateway.
2. **Discovered** — URL/operation crawler tìm được hoặc import.
3. **Observed** — request/response thật trong History.
4. **Exercised** — operation chạy với role/state phù hợp.
5. **Security-tested** — có assertion quyền/validation/injection cụ thể.
6. **Finding-confirmed** — đã có bằng chứng trái yêu cầu bảo mật.

Ví dụ giả lập có **20 operation**, trong đó **3 excluded** khỏi chương trình tự động. Có 12 operation được quan sát: **12/17 ≈ 70,6% observed coverage**. Nhưng chỉ 7 có security assertion; không được báo “70,6% hệ thống an toàn”.

### 15.1. Ma trận cho pipeline

| Operation | Role | State | Profile | Có request? | Assertion | Trạng thái |
|---|---|---|---|---|---|---|
| GET /api/me | user A | logged-in | Quick | Có | Xác nhận login | PASS test |
| GET /api/orders/{id} | owner A | order-A | Quick | Có | A xem A | PASS test |
| GET /api/orders/{id} | user A | order-B | Manual/deep | Chưa | A không xem B | AUTH_GAP |
| GET /api/admin/reports | admin | session test | Deep | Chưa | Chỉ admin xem | AUTH_GAP |
| GET /api/search | user | query data | Deep | Có | Input được xử lý an toàn | REVIEW |
| POST /payments/charge | Không | Không | Excluded | Không | Không thực hiện | OUT_OF_SCOPE |

**Coverage** phải xét **method × route × role × state × security assertion**. Gọi cùng một GET hàng trăm lần không tương đương kiểm thêm hàng trăm operation.

## 16. Quy trình CI/CD ba tầng

~~~mermaid
flowchart TD
    P["Pull request"] --> U["Build + unit/integration tests"]
    U --> S["SAST: Semgrep/CodeQL"]
    S --> Q["DAST quick/passive trên staging"]
    Q --> R["Triage alerts + coverage"]
    R --> M["Merge nếu đạt policy"]
    M --> N["Nightly: thêm browser/API workflows"]
    N --> D["Pre-release: deep active trên endpoint được duyệt"]
    D --> T["Manual logic/authz tests + kiểm side effect"]
    T --> G["Release quality gate"]
~~~

**Ví dụ lịch:** PR quét passive/baseline hẹp; nightly tăng khám phá bằng browser/API test; trước release chạy active chọn lọc. Lịch tùy rủi ro và chi phí, không phải quy tắc bắt buộc.

### 16.1. Tách trạng thái pipeline

| Trạng thái | Ý nghĩa | Xử lý |
|---|---|---|
| **PASS** | Scanner chạy đúng build/scope; assertions cần thiết đạt | Lưu artifact |
| **FAIL** | Có finding/test trái chính sách đã xác nhận | Sửa trước bước tiếp |
| **WARN/REVIEW** | Có alert cần triage | Owner và thời hạn |
| **INCOMPLETE** | Tool lỗi, auth thất bại, thiếu route/test | Không tính PASS |
| **OUT_OF_SCOPE** | Chưa được phép test | Ghi ngoại lệ, không mở quét |
| **ACCEPTED_RISK** | Rủi ro thực được duyệt | Theo dõi hạn và điều kiện xét lại |

### 16.2. Các artifact cần lưu

- Build/commit và environment.
- Image/ZAP/add-ons version, policy và Automation Framework YAML.
- URL Scope và exclusions, loại job, thời gian, rate và auth role không kèm credential.
- Scanner exit status, timeout, số request, số endpoints/methods/roles.
- Report alerts với rule ID, risk/confidence và evidence đã che secret.
- Kết quả test assertion, coverage gap và lỗi scan.
- Quyết định triage, issue và người chịu trách nhiệm.

**Không commit HAR/session/cookie/token thật** vào repository. Nên pin image digest và version plan để kết quả giữa các lần chạy có thể so sánh.

## 17. Khắc phục lỗi cấu hình thường gặp

| Triệu chứng | Khả năng nguyên nhân | Cách xử lý |
|---|---|---|
| Báo cáo passive rỗng | Không có traffic/queue chưa xử lý | Kiểm History và passiveScan-wait |
| Baseline thấy ít URL | Spider giới hạn, SPA, auth chưa đúng | Browser/API import có scope |
| Chỉ thấy /login | Session không hoạt động | Kiểm auth verification |
| Active scan trả 401/403 | Token hết hạn hoặc role sai | Tạo tài khoản test, xác nhận quyền |
| Không có URL in scope | Regex, port/default scheme sai | Thử URL dương/âm tính |
| Spider theo redirect tới SSO | Redirect ngoài quyền | Chặn hop ngoài Scope, mock IdP |
| Quét quá lâu | Too many URLs, rules, retries | Thu hẹp scope, policy, timeout |
| Quét làm thay đổi dữ liệu | Endpoint side effect | Dừng, rollback, exclude, test riêng |
| Full Scan bật nhiều rule không mong muốn | Default policy quá rộng | Tạo explicit scan policy |
| Report lỗi quyền ghi | Chưa mount /zap/wrk hoặc read-only | Kiểm runner output path |
| Job hết thời gian trước passive queue | Wait/timeout chưa đủ hoặc traffic quá nhiều | Phân biệt timeout, ghi INCOMPLETE |
| Đổi Threshold giảm alert đột ngột | Ngưỡng lọc finding cao hơn | Kiểm regression cả TP/FP |
| Scan API “quick” tạo active requests | Script mặc định active | Dùng chế độ safe/đúng kế hoạch |
| ZAP log có URL production | Scope/redirect/traffic nguồn sai | Dừng, kiểm egress và phê duyệt |

## 18. Bài tập tình huống

### A. Production chỉ được quan sát

**Dữ kiện:** hệ thống production không cho spider hoặc active scan, nhưng đội QA đã có traffic hợp lệ trong môi trường được phép.

**Chọn gì?** Passive-only trên traffic đã có. Không dùng Baseline vào production chỉ vì tên “không tấn công”: spider vẫn gửi request.

### B. PR cần feedback trong vài phút

**Dữ kiện:** MPA staging cho phép spider một số GET không gây tác động; không được gửi payload active.

**Chọn gì?** Baseline nhanh, scope hẹp, spider timebox và passive queue; lưu coverage, không hứa bao phủ toàn ứng dụng.

### C. Phát hiện injection ở API tìm kiếm

**Dữ kiện:** Có staging cô lập, fixture, quyền active và chủ service yêu cầu kiểm sâu một route.

**Chọn gì?** Deep có chọn lọc, policy đúng rule, limit thread/delay/duration, quan sát log và side effect, kết hợp SAST.

### D. Full Scan không có alert vì chỉ truy cập /login

**Kết luận?** INCOMPLETE/AUTH_GAP, không phải ứng dụng an toàn.

### E. Threshold tăng, Strength cũng tăng

**Điều gì xảy ra?** Strength thường tăng thử nghiệm/request; Threshold cao hơn có thể giảm finding báo ra, kèm rủi ro bỏ sót. Không thể kết luận alert phải tăng.

### F. ZAP Baseline trả exit code 2

**Giải thích?** Packaged script có WARN và không có FAIL theo policy; không phải bằng chứng CVSS nghiêm trọng. Xem report, triage và chính sách CI.

### G. API Scan dựa trên OpenAPI

**Có chắc passive không?** Không. Kiểm tùy chọn API Scan và dùng chế độ safe phù hợp nếu không được phép active; import spec không đồng nghĩa đã test mọi operation.

### H. Quét active làm tăng lỗi 5xx và tải database

**Nên làm gì?** Dừng theo điểm dừng đã thỏa thuận, ghi log, báo owner, khôi phục dữ liệu. Không tăng thời gian/thread để đạt độ phủ.

### I. SAST phát hiện SQLi nhưng quét nhanh không phát hiện

**Kết luận SAST false positive?** Chưa. Baseline không phải active injection scanner, có thể chưa đi tới nhánh; cần code review và test có mục tiêu.

### J. Quét SPA Traditional Spider chỉ thấy root

**Hành động?** Dùng browser/AJAX exploration hoặc API import/test, giữ Scope/auth và đo request thật, không tự coi root là toàn bộ ứng dụng.

## 19. Câu hỏi tự đánh giá

**Câu 1.** Passive rules có chủ động gửi payload tấn công không?

**Đáp án:** Không. Nhưng browser/test/spider có thể gửi request làm nguồn traffic.

**Câu 2.** Baseline có hoàn toàn không phát sinh request mới?

**Đáp án:** Không, vì nó có spider.

**Câu 3.** Quét nhanh có thể thay active scan trước release không?

**Đáp án:** Không trong mọi trường hợp; nó chủ yếu cung cấp tín hiệu sớm và passive findings.

**Câu 4.** Khi nào quét deep phù hợp?

**Đáp án:** Có staging cô lập, quyền active, target/rule được duyệt, fixture, giới hạn tải và khả năng triage.

**Câu 5.** Strength và Threshold khác nhau thế nào?

**Đáp án:** Strength là mức thử của rule; Threshold là ngưỡng rule báo alert.

**Câu 6.** Vì sao passiveScan-wait nằm sau spider?

**Đáp án:** Vì passive xử lý message trong queue; report quá sớm có thể thiếu findings.

**Câu 7.** Full Scan có thể chuyển thành passive bằng cờ giảm thời gian spider không?

**Đáp án:** Không, Full Scan vẫn có active scan trừ khi cấu hình/thực hiện khác theo tài liệu.

**Câu 8.** 200 URL trong History nghĩa là 200 security tests?

**Đáp án:** Không, có thể chỉ là asset hoặc request cùng route; cần method, role, state và assertions.

**Câu 9.** DAST report 0 alert có nghĩa không tồn tại finding SAST?

**Đáp án:** Không. DAST có thể thiếu route/input/role và không kiểm toàn bộ luồng source→sink.

**Câu 10.** Điều gì khiến pipeline phải là INCOMPLETE?

**Đáp án:** Tool lỗi, auth hỏng, thiếu độ phủ bắt buộc, timeout, scope sai hoặc evidence không đầy đủ.

## 20. Checklist trước khi chạy DAST

- [ ] Đã có permission về host/scheme/port/path/method và loại hoạt động.
- [ ] Đã chọn rõ passive-only, baseline/quick hoặc deep/active.
- [ ] Không gọi baseline khi chỉ được phép quan sát traffic đã có.
- [ ] Không bật activeScan khi chưa có phê duyệt và staging cô lập.
- [ ] Context và Scope được test bằng URL dương tính/âm tính.
- [ ] Redirect sang IdP/CDN/production ngoài Scope đã được kiểm soát.
- [ ] Endpoint gây side effect có exclusions và test riêng.
- [ ] Authentication/session và role được xác minh trước scan.
- [ ] Có fixtures và cơ chế reset dữ liệu, không dùng tài khoản thật.
- [ ] Tạo traffic phù hợp MPA/SPA/REST/GraphQL.
- [ ] Phân biệt imported/discovered/observed/exercised/tested.
- [ ] Đặt scan duration, rule duration, delay, threads và CI timeout phù hợp.
- [ ] Active policy chỉ bật các rule đã được phép.
- [ ] Passive queue được đợi trước báo cáo.
- [ ] Đã chạy kiểm tra plan với -autocheck cho YAML.
- [ ] Report/History được che cookie/token/dữ liệu nhạy cảm.
- [ ] Có log/metric và điều kiện dừng khi tải bất thường.
- [ ] Exit code, alert severity, confidence và policy không bị đánh đồng.
- [ ] Có trạng thái PASS/FAIL/WARN/INCOMPLETE/COVERAGE_GAP.
- [ ] Kết quả gắn với commit, ZAP version, plan version và môi trường.
- [ ] Finding SAST Semgrep/CodeQL được đối chiếu với DAST có mục tiêu.
- [ ] Không có request ngoài phạm vi phê duyệt.

## Tài liệu tham khảo

- [OWASP ZAP — Passive Scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/) — cách xử lý thông điệp và những giới hạn của passive scan.
- [OWASP ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — spider giới hạn, passive scan và exit codes.
- [OWASP ZAP — Full Scan](https://www.zaproxy.org/docs/docker/full-scan/) — quy trình spider và active scan.
- [OWASP ZAP — API Scan](https://www.zaproxy.org/docs/docker/api-scan/) — API import/active scanning và tùy chọn chế độ safe.
- [OWASP ZAP — Modes](https://www.zaproxy.org/docs/desktop/start/features/modes/) — Safe, Protected, Standard, ATTACK.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan YAML, CLI và thứ tự jobs.
- [OWASP ZAP — Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) — Context, includePaths/excludePaths và session.
- [OWASP ZAP — passiveScan-config](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanconf/) và [passiveScan-wait](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-pscanwait/) — cấu hình và đợi queue.
- [OWASP ZAP — spider Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/) — giới hạn thời gian khám phá.
- [OWASP ZAP — activeScan Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/) — active scan, delay, threads, duration.
- [OWASP ZAP — Scan Policy](https://www.zaproxy.org/docs/desktop/ui/dialogs/scanpolicy/) — ý nghĩa Strength và Alert Threshold.
- [OWASP ZAP — Report Generation](https://www.zaproxy.org/docs/desktop/addons/report-generation/automation/) — xuất báo cáo từ plan.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp và phạm vi kiểm thử web.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — bổ sung phân tích nguồn tới sink cho DAST.

**Ghi nhớ:** **thụ động** là phân tích thông điệp đã có, **nhanh** thường bổ sung spider có giới hạn rồi passive scan, **chuyên sâu** chạy active scan theo quyền và policy đã phê duyệt. Chọn cấu hình bằng **permission, môi trường, dữ liệu, độ phủ, thời gian, rủi ro side effect và khả năng xác minh**, không chỉ bằng tên profile hoặc số alert. Kết quả DAST chỉ đáng tin khi có thông tin về **scope, authenticated coverage, scanner health và các phép thử thực sự đã chạy**, rồi được đối chiếu với Semgrep/CodeQL và các quality gate CI/CD.
