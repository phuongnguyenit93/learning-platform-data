# Xác nhận ủy quyền, mục tiêu, thời gian và giới hạn kiểm thử

## Mục tiêu bài học

Kiểm thử bảo mật chỉ có giá trị khi được thực hiện **đúng tài sản, đúng quyền, đúng mục tiêu và trong điều kiện kiểm soát được tác động**. Một lệnh quét chạy thành công không chứng minh hoạt động kiểm thử đã được phép; một máy chủ được gọi là “staging” cũng không mặc nhiên là nơi có thể gửi mọi loại payload hoặc chạy quét với tốc độ tùy ý.

Trong module **DEVSECOPS_SAST_DAST**, người học cần phân biệt **SAST (Static Application Security Testing)** phân tích mã nguồn hoặc biểu diễn trung gian với **DAST (Dynamic Application Security Testing)** tương tác với ứng dụng đang chạy. Các công cụ như **Semgrep**, **CodeQL** và **ZAP** có điểm tiếp xúc, tác động và yêu cầu cấp quyền khác nhau. Trước khi đọc cảnh báo, xác minh kết quả, xử lý false positive hoặc tích hợp vào CI/CD, nhóm phải thống nhất ranh giới được phép kiểm thử.

Sau bài học, bạn có thể:

1. Kiểm tra bằng chứng **ủy quyền hợp lệ** trước khi truy cập mã nguồn hoặc gửi yêu cầu tới hệ thống.
2. Chuyển mong muốn chung thành **mục tiêu kiểm thử có thể đánh giá** và gắn với kỹ thuật SAST/DAST phù hợp.
3. Ghi rõ **khung thời gian, múi giờ, thời điểm hết hiệu lực** và điều kiện gia hạn.
4. Phân định **in scope/out of scope**, giới hạn lưu lượng, hành động được phép, dữ liệu test và điểm dừng.
5. Soạn một bản **quy tắc thực hiện kiểm thử (Rules of Engagement – RoE)**, kiểm tra lại trước khi chạy công cụ, rồi lưu bằng chứng để báo cáo và CI/CD có thể truy vết.

## 1. Vì sao môi trường kiểm thử an toàn bắt đầu bằng sự cho phép?

SAST có thể đọc toàn bộ repository, mã nguồn nội bộ và cấu hình nhạy cảm; DAST có thể tạo yêu cầu HTTP/API, kích hoạt logic nghiệp vụ, thay đổi dữ liệu hoặc gây tải. Ngay cả một tác vụ chỉ nhằm “đo bảo mật” cũng có thể vượt ra ngoài những gì chủ hệ thống dự kiến.

Ba nguyên tắc nền tảng:

- **Có quyền truy cập không đồng nghĩa có quyền kiểm thử.** Tài khoản đăng nhập, URL công khai, quyền clone repository hay quyền chạy CI không tự cho phép thử mọi hành vi.
- **Có quyền trên một hệ thống không đồng nghĩa có quyền với hệ thống liên quan.** Redirect, CDN, dịch vụ thanh toán, SSO, webhook, nhà cung cấp API và môi trường của khách hàng có thể thuộc chủ thể khác.
- **Được phép ở thời điểm và phạm vi cụ thể không có nghĩa được phép mãi.** Đợt kiểm thử phải có thời hạn, điều kiện thay đổi phạm vi, đầu mối liên lạc và cách dừng khẩn cấp.

Ví dụ: chủ ứng dụng cho phép quét API trên `https://staging.example.test/api/v1/` trong một buổi tối. Nếu API trả redirect tới cổng đăng nhập của nhà cung cấp SSO, **không** tự mở rộng phạm vi quét sang tên miền SSO. Ghi nhận nhu cầu kiểm tra, liên hệ chủ sở hữu và xin bổ sung phạm vi trước khi chạy phép thử liên quan.

> Trong bài này, mọi tên miền `example.test`, tên tài khoản, mốc thời gian và số liệu minh họa đều là giả định. Chúng không thể hiện ủy quyền thực tế và không được dùng như đích quét.

## 2. Bốn nội dung cần xác nhận trước khi bắt đầu

| Thành phần | Câu hỏi xác nhận | Minh chứng tối thiểu |
| --- | --- | --- |
| **Ủy quyền** | Ai có thẩm quyền cho phép? Cho phép ai, dùng công cụ nào, thao tác gì? | Phiếu yêu cầu/approval có người phê duyệt, bên thực hiện, phạm vi và thời hạn |
| **Mục tiêu** | Cần kiểm chứng rủi ro nào và tiêu chí hoàn thành là gì? | Danh sách mục tiêu gắn với API, repo, tính năng, loại kiểm thử và bằng chứng mong đợi |
| **Thời gian** | Được chạy lúc nào, múi giờ nào, ai trực hỗ trợ, điều kiện gia hạn ra sao? | Khung thời gian chính xác, thông báo cho vận hành và quy trình dừng/tiếp tục |
| **Giới hạn** | Đâu là ranh giới tài sản, danh tính, cách kiểm tra, lưu lượng và dữ liệu? | Allowlist, exclusion list, phương thức được phép, rate limit, stop conditions, điều kiện xử lý dữ liệu |

Đừng thay các câu trả lời này bằng một dòng “được đồng ý làm pentest”. Ủy quyền cần đủ cụ thể để người vận hành hoặc người kiểm toán xác minh **một hành động cụ thể có nằm trong phạm vi đã cho phép hay không**.

### 2.1. Ủy quyền: ai cho phép, cho phép những gì?

Thông tin nên có trong hồ sơ:

1. **Chủ tài sản và người có thẩm quyền phê duyệt**: ứng dụng, repository, môi trường và quyền kiểm thử thuộc trách nhiệm của ai? Người gửi yêu cầu có được phép đại diện chủ tài sản không?
2. **Đội được ủy quyền**: cá nhân, nhóm, tài khoản máy, runner CI hoặc nhà cung cấp kiểm thử thực hiện.
3. **Mục đích và hình thức**: phân tích mã nguồn, ZAP baseline/passive, quét chủ động có giới hạn, test phân quyền bằng hai tài khoản test, hay review thủ công.
4. **Tài sản/phạm vi**: repository và branch/commit, host và đường dẫn API, môi trường, role, các hệ thống tích hợp.
5. **Thời hạn và điều kiện**: bắt đầu, kết thúc, múi giờ; giới hạn lưu lượng, test data và exclusions.
6. **Liên hệ khẩn cấp và người có quyền dừng**: chủ ứng dụng, vận hành, an ninh; cách báo sự cố và cách xác nhận tiếp tục.
7. **Lưu trữ bằng chứng/phát hiện**: ai được xem report, retention, cách che dữ liệu nhạy cảm.

Một email, ticket hay văn bản phê duyệt có thể là bằng chứng nếu tổ chức công nhận hình thức đó và nó thể hiện rõ nội dung trên. Không tự tạo tên người phê duyệt, không suy ra quyền từ lịch sử của một lần quét cũ, và không “mượn” sự phê duyệt cho dịch vụ khác.

**Đối chiếu với công cụ:**

- **Semgrep/CodeQL (SAST):** cần quyền xem đúng nguồn mã, quyền chạy rule, quyền truy cập dependency hoặc build context nếu yêu cầu. Nếu dùng dịch vụ SaaS hoặc tải kết quả/mã nguồn ra bên ngoài, phải xác nhận chính sách dữ liệu và quyền chia sẻ trước.
- **ZAP (DAST):** cần quyền gửi request tới đúng ứng dụng và endpoint, kèm xác nhận rõ **passive/baseline**, **spider**, **active scan** hoặc các test thủ công được phép. Một approval cho SAST không tự động cấp quyền active scan.
- **CI/CD:** runner có thể được phép chạy kiểm tra ở một môi trường nhưng không có quyền tự mở rộng sang production, subdomain mới hay endpoint của đối tác sau khi cấu hình đổi.

### 2.2. Mục tiêu: cụ thể, đo được, giới hạn suy luận

“Kiểm tra bảo mật ứng dụng” là định hướng, chưa phải mục tiêu kiểm thử đủ rõ. Hãy chuyển thành các câu hỏi có tiêu chí đánh giá:

| Mục tiêu cụ thể | Kỹ thuật phù hợp | Bằng chứng mong đợi | Giới hạn kết luận |
| --- | --- | --- | --- |
| Phát hiện luồng dữ liệu đầu vào có thể dẫn tới SQL query không an toàn ở backend | SAST: Semgrep/CodeQL | Rule/query, commit, đường mã, source/sink, kết quả xác minh | Không chứng minh mọi đường mã đều có thể khai thác |
| Kiểm tra một số lỗi cấu hình và phản hồi HTTP tại URL staging đã duyệt | DAST: ZAP baseline/passive | Report, URL đã truy cập, timestamp, cấu hình scan | Không tương đương active scan hoặc kiểm thử logic nghiệp vụ |
| Kiểm tra người dùng A không xem được đơn hàng của B | Test API thủ công hoặc tự động theo role | Hai account test, dữ liệu sở hữu, yêu cầu/phản hồi, expected/actual | Chỉ chứng minh hành vi tại endpoint, role và build được test |
| Đánh giá phản ứng với input không hợp lệ ở API upload tài liệu | DAST/test tích hợp có kiểm soát | Danh sách test case, file giả, request ID, hành vi ứng dụng | Không suy rộng ra mọi định dạng, kích thước và cấu hình production |

Một mục tiêu tốt nêu được **đối tượng**, **thuộc tính cần kiểm chứng**, **phương pháp**, **điều kiện chạy** và **tiêu chí thành công**. Kết quả “không phát hiện” chỉ áp dụng cho các phép kiểm tra thực sự thực hiện; không được viết thành “hệ thống an toàn tuyệt đối”.

### 2.3. Thời gian: lúc chạy, thời hạn và thời điểm dừng

Khung thời gian cần ghi thời điểm tuyệt đối hoặc ngày giờ kèm múi giờ, ví dụ `2026-12-15 20:00–22:00 Asia/Ho_Chi_Minh (UTC+07:00)`. Nên xác định:

- Khung chạy **SAST** và **DAST** có cần tách nhau không; có lịch backup, triển khai, batch job hay bảo trì xung đột không.
- Có cần hạn chế giờ cao điểm, đặc biệt khi kiểm tra API tốn tài nguyên hoặc hành động thay đổi trạng thái không.
- Ai trực trong thời gian chạy, ai theo dõi log, độ trễ, lỗi 5xx, hàng đợi và dữ liệu.
- Hết giờ thì **ngừng tạo request mới** theo lịch đã thống nhất; thời gian xử lý report không tự gia hạn quyền gửi thêm lưu lượng.
- Nếu lặp lại trong CI, khung thời gian có áp dụng cho **mọi lần chạy tự động** hay phải duyệt lại khi đổi target, scan mode hoặc môi trường?

Không ghi “chạy buổi tối” hay “đến khi xong”. Nếu phát hiện sự cố hoặc hết thời hạn, dừng và xin xác nhận lại trước khi tiếp tục.

### 2.4. Giới hạn: ranh giới chính xác và hành động được phép

Cần ghi ranh giới theo nhiều chiều, không chỉ theo hostname:

| Chiều giới hạn | Ví dụ cách ghi |
| --- | --- |
| **Tài sản** | `staging.example.test` thuộc phạm vi; mọi host khác ngoài phạm vi nếu chưa được phê duyệt |
| **Đường dẫn và method** | Cho phép GET `/api/v1/orders` và GET `/api/v1/orders/{id}`; không tự suy rộng sang POST/DELETE |
| **Môi trường** | Staging có dữ liệu giả; production không nằm trong đợt này |
| **Danh tính** | Chỉ dùng `buyer-test-A` và `buyer-test-B`, mỗi account ứng với một tenant test |
| **Loại thử nghiệm** | Semgrep/CodeQL đọc mã; ZAP baseline/passive; active scan chỉ khi có approval riêng |
| **Tốc độ/tải** | Giới hạn request/giây, số kết nối đồng thời, dung lượng payload và số lần thử theo thông số đã duyệt |
| **Dữ liệu** | Không truy cập dữ liệu thật; chỉ dùng fixture và tệp thử nghiệm không nhạy cảm |
| **Tác động nghiệp vụ** | Không gửi email/SMS thật, không chuyển tiền thật, không xóa dữ liệu khách hàng, không kích hoạt callback đối tác |
| **Điểm dừng** | Dừng khi vượt cửa sổ thời gian, redirect ngoài phạm vi, có tác động ngoài dự kiến hoặc có lệnh dừng từ owner |

**Allowlist** là danh sách đích và thao tác được phép; **exclusion list** là những đích/hành động bị loại trừ. Khi hai danh sách mâu thuẫn, cần làm rõ trước khi chạy; không chọn cách hiểu rộng hơn theo suy đoán.

## 3. Quy trình xác nhận trước khi thực hiện phép kiểm thử

~~~mermaid
flowchart TD
    A["Nhận yêu cầu kiểm thử"] --> B["Xác định chủ tài sản và bên thực hiện"]
    B --> C["Định nghĩa mục tiêu, target, kỹ thuật và dữ liệu test"]
    C --> D["Chốt thời gian, mức tải, exclusions, điểm dừng"]
    D --> E{"Ủy quyền đã đủ và còn hiệu lực?"}
    E -->|Không| F["Giữ trạng thái chưa chạy; bổ sung hoặc sửa phê duyệt"]
    F --> E
    E -->|Có| G["Đối chiếu target, môi trường, tài khoản và công cụ"]
    G --> H{"Trùng khớp RoE hiện hành?"}
    H -->|Không| F
    H -->|Có| I["Chạy trong phạm vi đã duyệt và theo dõi tác động"]
    I --> J{"Có điều kiện phải dừng?"}
    J -->|Có| K["Ngừng, ghi nhận sự kiện, liên hệ đầu mối"]
    J -->|Không| L["Kết thúc, lưu bằng chứng và giới hạn kết luận"]
    K --> F
~~~

### Bước 1. Xác nhận chủ sở hữu và quyền quyết định

Trước khi dùng Semgrep/CodeQL trên repository, kiểm tra ai cho phép đọc mã và nơi kết quả được gửi tới. Trước khi chạy ZAP, xác nhận chủ sở hữu có thẩm quyền với từng host, route và hệ thống tích hợp. Với tài sản bên thứ ba, cần xác nhận quyền phù hợp của chủ thể đó; việc khách hàng sử dụng dịch vụ không tự chuyển quyền kiểm thử sang mọi nền tảng phụ trợ.

### Bước 2. Xác nhận môi trường và phiên bản

Ghi repository, commit SHA, build ID, địa chỉ staging, cấu hình xác thực và feature flags. So sánh build được SAST phân tích với build đang chạy để tránh gộp kết quả của hai phiên bản. Kiểm tra tài khoản test đúng role, token chưa hết hạn và dữ liệu thử nghiệm đã chuẩn bị sẵn.

### Bước 3. Chọn mức tác động phù hợp

Phân biệt:

- **SAST:** không gửi request tấn công đến ứng dụng, nhưng có thể đọc bí mật trong mã/cấu hình, gây tải trên runner, yêu cầu build và tạo artifact chứa đường dẫn hoặc đoạn mã.
- **DAST passive scanning:** phân tích lưu lượng đã quan sát được; bản thân thành phần passive scanner không thử payload chủ động. Tuy nhiên, **spider, import API rồi gọi endpoint, browser automation hoặc proxy traffic vẫn tạo request**; các request này cũng phải trong phạm vi được phép.
- **DAST active scanning:** chủ động tạo nhiều request có payload để kiểm tra phản ứng của ứng dụng; có thể ảnh hưởng trạng thái, tài nguyên hoặc tính sẵn sàng. Cần phê duyệt riêng về target, tải, thời gian và các nhóm phép thử được bật.
- **Kiểm thử thủ công:** vẫn bị ràng buộc bởi cùng RoE, kể cả khi chỉ thay ID, role hoặc thứ tự lời gọi API; không vì “thử bằng tay” mà được miễn giới hạn.

### Bước 4. Đồng bộ với vận hành và chuẩn bị cách dừng

Đầu mối vận hành phải biết ai đang chạy, chạy từ nguồn nào, trong khoảng thời gian nào; có dashboard hoặc log phù hợp để phát hiện bất thường. Thống nhất cách gửi thông báo trước và sau phiên test, thời gian phản hồi sự cố và người có quyền ra lệnh ngừng.

### Bước 5. Ghi nhận bằng chứng và hoàn tất

Kết thúc đúng giờ, lưu cấu hình công cụ, commit/build, tài khoản theo role (không lưu token), URL thực sự chạm tới, lỗi trong lúc chạy, kết quả, exclusions và những phần chưa được kiểm thử. Nếu cần kiểm thử bổ sung, mở yêu cầu mới hoặc điều chỉnh phê duyệt cũ theo quy trình; không tự mở rộng phạm vi sau khi có finding.

## 4. Mẫu Rules of Engagement (RoE)

RoE là thỏa thuận thực thi, bổ sung cho phê duyệt ủy quyền. Mẫu bên dưới được viết dưới dạng YAML **để minh họa hồ sơ kiểm thử**, không phải cấu hình mà Semgrep, CodeQL hay ZAP tự đọc. Các tên và giá trị đều giả lập.

~~~yaml
assessment:
  id: "SEC-2026-014"
  purpose: "Đánh giá lỗ hổng injection và phân quyền đọc đơn hàng"
  service: "order-api"
  environment: "staging"
  release_build: "B-101"
  source_commit: "abc1234"

authorization:
  asset_owner_role: "Application owner"
  authorized_test_team: "AppSec team"
  approval_reference: "APPROVAL-EXAMPLE-014"
  approved_methods:
    - "SAST Semgrep/CodeQL trong repository backend"
    - "ZAP baseline/passive trên API staging đã định"
    - "Test thủ công quyền đọc với hai tài khoản thử nghiệm"
  # Chưa có phê duyệt cho ZAP active scan.

schedule:
  timezone: "Asia/Ho_Chi_Minh"
  start: "2026-12-15T20:00:00+07:00"
  end: "2026-12-15T22:00:00+07:00"
  recurrence: "one-time"

in_scope:
  repositories:
    - "backend/order-api (commit abc1234)"
  http_targets:
    - host: "staging.example.test"
      paths:
        - "GET /api/v1/orders"
        - "GET /api/v1/orders/{id}"
  test_roles: ["buyer-test-A", "buyer-test-B"]

out_of_scope:
  environments: ["production"]
  targets: ["third-party SSO", "payment gateway", "other subdomains"]
  http_actions:
    - "POST /api/v1/refunds"
    - "DELETE /api/v1/orders/{id}"
  methods: ["DAST active scan", "stress/load testing", "DoS testing"]

limits:
  max_requests_per_second: 2       # Giá trị ví dụ, chỉ dùng khi được duyệt
  max_concurrent_requests: 1       # Giá trị ví dụ, chỉ dùng khi được duyệt
  use_synthetic_data_only: true
  follow_redirects_outside_scope: false
  no_real_emails_sms_or_payments: true

stop_conditions:
  - "Hết thời gian được phép"
  - "Request chuẩn bị vượt target/method đã duyệt"
  - "Phát hiện gửi dữ liệu thật hoặc gọi dịch vụ ngoài phạm vi"
  - "Lỗi 5xx, độ trễ hoặc tài nguyên vượt ngưỡng đã thống nhất"
  - "Asset owner hoặc vận hành yêu cầu dừng"

communications:
  primary_contact_role: "Application owner"
  operations_contact_role: "On-call operator"
  security_contact_role: "AppSec lead"
  incident_channel_reference: "INCIDENT-CHANNEL-EXAMPLE"

evidence:
  artifacts: ["scan configuration", "run logs", "results", "coverage"]
  redact: ["credentials", "tokens", "cookies", "personal data"]
  retention_policy_reference: "INTERNAL-POLICY-EXAMPLE"

completion:
  deliverables: ["Findings", "Scope and limitations", "Untested risks"]
  approval_to_extend_required: true
~~~

Hồ sơ thực tế phải thay giá trị mẫu bằng **bằng chứng phê duyệt có thật**. Con số `2 requests/giây` và `1 request đồng thời` là giá trị minh họa, không phải ngưỡng an toàn phổ quát; cần kiểm chứng khả năng chịu tải và chính sách của hệ thống. Với một số chức năng, **một** request cũng có thể kích hoạt hành động không mong muốn.

### 4.1. Ma trận quyền kiểm thử cụ thể

Hãy tạo ma trận để nhóm biết một kỹ thuật có được phép trên từng tài sản hay không:

| Tài sản | Semgrep/CodeQL | ZAP passive/baseline | ZAP active scan | Kiểm thử thủ công |
| --- | --- | --- | --- | --- |
| Backend repository được cấp quyền | Cho phép theo commit và rule đã duyệt | Không áp dụng trực tiếp | Không áp dụng trực tiếp | Review mã trong phạm vi được cấp |
| Staging API đọc đơn hàng | Không áp dụng trực tiếp | Được phép trong khung giờ, giới hạn host/method | Chưa được phê duyệt | Được thử role A/B với dữ liệu giả |
| Staging API hoàn tiền | Có thể phân tích mã nếu nằm trong phạm vi repo | Không tự động mở rộng từ API đọc | Loại trừ | Chưa được phê duyệt thao tác hoàn tiền |
| Production API | Chỉ được xem mã nguồn theo quyền repo; không suy ra quyền test runtime | Ngoài phạm vi | Ngoài phạm vi | Ngoài phạm vi |
| SSO/payment bên thứ ba | Chỉ mã nội bộ của phần tích hợp thuộc phạm vi | Ngoài phạm vi | Ngoài phạm vi | Ngoài phạm vi |

Ma trận minh họa trên tránh một lỗi phổ biến: “cho phép quét staging” bị diễn giải thành cho phép toàn bộ API, mọi phương thức HTTP và cả các dịch vụ phụ trợ.

## 5. Kiểm tra an toàn riêng cho SAST và DAST

### 5.1. SAST: kiểm soát quyền đọc mã và dữ liệu phân tích

Semgrep và CodeQL hữu ích để phát hiện cấu trúc mã hoặc luồng dữ liệu nghi vấn trước khi chạy ứng dụng. Dù ít tác động trực tiếp đến server ứng dụng, SAST vẫn cần kiểm tra:

1. **Phạm vi mã:** repository, branch/commit, module, generated code và phần mã thuộc bên thứ ba.
2. **Bộ rule/query:** có phù hợp ngôn ngữ và loại lỗ hổng mục tiêu không; rule bỏ qua hoặc cấu hình exclude nào được dùng?
3. **Nơi thực thi:** máy nội bộ, runner CI, dịch vụ được tổ chức cho phép; tài nguyên CPU/RAM và quyền truy cập dependency.
4. **Nơi gửi mã/kết quả:** công cụ hoặc tích hợp có tải source, snippet, dependency hay report lên dịch vụ ngoài không?
5. **Bí mật và dữ liệu nhạy cảm:** không đưa token, file cấu hình có secret hoặc đoạn mã riêng tư vào log/artifact vượt quyền truy cập cần thiết.
6. **Tính truy vết:** kết quả phải gắn với commit và phiên bản rule; tìm thấy lỗ hổng không có nghĩa mã đó đã được thực thi, còn không có finding không có nghĩa mọi logic đều an toàn.

Ví dụ: đội được phép chạy CodeQL và Semgrep trong CI nội bộ trên repository backend, nhưng chưa có quyền gửi mã tới dịch vụ SaaS mới. Cách làm phù hợp là giữ trong phạm vi xử lý đã phê duyệt hoặc xin quyết định bổ sung về chia sẻ dữ liệu trước khi đổi cách chạy.

### 5.2. DAST: xác nhận loại request và tác động

ZAP có thể hỗ trợ khám phá nội dung, quan sát giao tiếp HTTP và thực hiện kiểm tra động. Trước mỗi loại hoạt động:

| Hoạt động | Điều cần xác nhận |
| --- | --- |
| **Proxy/ghi nhận lưu lượng** | Người dùng test, dữ liệu và URL trong phạm vi; tránh lưu token, cookie hoặc dữ liệu khách hàng không cần thiết |
| **Spider/traditional spider/AJAX spider** | Các trang/route được phép truy cập; có GET gây tác động trạng thái không; giới hạn số request và phạm vi redirect |
| **API import** | Danh sách endpoint trong OpenAPI không tự đồng nghĩa chúng đều được phép gọi; lọc path, method và môi trường |
| **Passive scanning** | Nguồn tạo lưu lượng vẫn phải được kiểm soát; báo cáo passive không thay cho các thử nghiệm chủ động |
| **Active scanning** | Phê duyệt rõ cho payload, route, tài khoản, rate/concurrency, dữ liệu giả, thời gian và giám sát |
| **Authenticated testing** | Tài khoản test có quyền đúng role, session ổn định, không dùng quyền admin để thay thế kiểm tra của người dùng thường |

**ZAP baseline** thường kết hợp việc khám phá/truy cập trang với phân tích thụ động. Vì vẫn có hoạt động gửi request để khám phá, không nên mô tả baseline là “không tạo lưu lượng” hay “không có tác động”. **ZAP active scan** có mức tác động khác và phải được cho phép rõ ràng.

Một quy tắc vận hành hữu ích là cấu hình danh sách đích/method đã duyệt ở cả **quy trình chuẩn bị dữ liệu test** và **cấu hình công cụ**, rồi xác minh lại log request. Đừng chỉ dựa vào việc report in đúng tên host: công cụ có thể nhận redirect hoặc phát sinh request tới tài nguyên phụ trợ nếu không giới hạn.

## 6. Chuẩn bị môi trường an toàn trước giờ kiểm thử

### 6.1. Cô lập và chuẩn bị dữ liệu

Ưu tiên staging hoặc test environment tách khỏi production, có dữ liệu giả, tài khoản đúng vai trò và cách phục hồi. Kiểm tra:

- Cơ sở dữ liệu test có thể reset hoặc khôi phục, backup/snapshot có thực sự dùng được.
- Email/SMS/webhook/payment được chuyển tới mock hoặc sink kiểm soát; không phát thông báo tới khách hàng thật.
- Queue, object storage, cache, search index và service liên quan có bị chia sẻ với production không.
- Secret, session cookie và thông tin cá nhân được quản lý theo chính sách nội bộ; report được lọc trước khi lưu.
- Feature flag và bản build tương ứng với mục tiêu kiểm thử; khác biệt với production được ghi rõ để giới hạn kết luận.

**Không thể gọi môi trường là an toàn chỉ vì URL chứa chữ “staging”.** Cần kiểm tra dependency và luồng dữ liệu từ môi trường đó.

### 6.2. Thiết lập giám sát và ngưỡng dừng

Trước khi gửi request, xác nhận ai theo dõi các chỉ số: HTTP 5xx, latency, CPU/memory, database connections, queue backlog và nghiệp vụ bị ảnh hưởng. Ngưỡng dừng phải do chủ hệ thống cùng vận hành chọn dựa trên baseline; không tự đặt một ngưỡng “chuẩn” cho mọi ứng dụng.

Khi xuất hiện điều kiện dừng, quy trình là:

1. **Ngừng tạo yêu cầu kiểm thử mới** và dừng job/runner được kiểm soát.
2. **Báo cho đầu mối trong RoE**, nêu thời gian, target, loại test, request ID và triệu chứng; không gửi credential thô.
3. **Ghi nhận bằng chứng và trạng thái dữ liệu** để đội vận hành đánh giá, xử lý hoặc khôi phục.
4. **Chỉ tiếp tục khi đã có xác nhận hợp lệ** rằng sự cố được xử lý và quyền kiểm thử vẫn còn hiệu lực.

Nếu xuất hiện tên miền hoặc endpoint chưa được duyệt, đừng “kiểm thử thử một request để xem sao”. Dừng nhánh đó và điều chỉnh phạm vi.

## 7. Ví dụ xuyên suốt: một phiên kiểm thử API đơn hàng

Giả sử nhóm phát triển một API đơn hàng và muốn kết hợp SAST với ZAP ở staging. Tình huống **giả định** sau cho thấy quá trình xác nhận trước và sau kiểm thử.

**Yêu cầu ban đầu:** “Quét ứng dụng để chuẩn bị phát hành cuối tuần.”

Yêu cầu này chưa xác định được nơi quét, ai cho phép và các thao tác nào an toàn. Sau khi làm việc với chủ ứng dụng và vận hành, nhóm chuyển thành hồ sơ có thể kiểm tra:

| Trường | Giá trị minh họa đã thống nhất |
| --- | --- |
| Mục tiêu | Tìm pattern SQL injection ở backend; quan sát lỗi cấu hình HTTP và kiểm tra quyền đọc đơn hàng |
| Chủ tài sản/approval | Application owner phê duyệt qua ticket có mã tham chiếu; AppSec là đội thực hiện |
| Mã nguồn | Repository backend, commit `abc1234`; chạy Semgrep và CodeQL trong runner đã được phép |
| Runtime | `https://staging.example.test/api/v1/`, chỉ GET cho tài nguyên đơn hàng theo danh sách được duyệt |
| Tài khoản | Hai tài khoản test A/B với đơn hàng thuộc hai tenant giả lập |
| Thời gian | 20:00–22:00 ngày 15/12/2026, múi giờ Asia/Ho_Chi_Minh |
| Giới hạn | DAST passive/baseline và test GET được cấp quyền; không active scan, không request hoàn tiền/xóa, không quét host khác |
| Giám sát | Vận hành theo dõi request và lỗi; dừng nếu có bất thường hoặc hết khung giờ |
| Bàn giao | Report có build/commit, URL thực sự truy cập, finding, giới hạn và phần chưa kiểm thử |

### 7.1. Đầu phiên

Đội kiểm tra ticket phê duyệt còn hiệu lực, build staging khớp commit, account A/B thực sự tách tenant và không có dữ liệu thật. Job CI quét SAST chỉ đọc module đã duyệt, lưu kết quả theo commit. Job DAST được cấu hình để chỉ gửi lưu lượng trong danh sách cho phép và không tự chạy active scan.

### 7.2. Trong phiên

ZAP thu thập lưu lượng đã cho phép và ghi các URL đã truy cập. Người kiểm thử dùng hai account test để kiểm tra đơn hàng A có bị truy cập từ B hay không, với điều kiện và kỳ vọng đã duyệt.

Nếu một endpoint trả redirect sang `login.identity-provider.example` (ví dụ một nhà cung cấp SSO ngoài phạm vi), đội ghi nhận chuyển hướng và không quét tên miền đó. Nếu phát hiện 5xx tăng hoặc hệ thống chậm hơn ngưỡng đã duyệt, đội dừng thay vì tự tăng thời gian hoặc đổi phương pháp test.

### 7.3. Cuối phiên

Nhóm tắt job tạo lưu lượng, rà soát log, khử dữ liệu nhạy cảm rồi phát hành báo cáo. Báo cáo nêu rõ:

- Semgrep/CodeQL đã phân tích mã nào và dùng rule/query nào, tại commit nào.
- ZAP đã thấy những đường dẫn nào, loại scan và tài khoản test nào được dùng.
- Những endpoint chưa được test như hoàn tiền, xóa đơn hàng hoặc tích hợp SSO.
- Các giả định, cảnh báo cần xác minh và phần rủi ro chưa được kiểm thử.
- Người có trách nhiệm và kế hoạch kiểm thử bù nếu muốn mở rộng phạm vi sau này.

**Kết luận phù hợp:** “Đợt kiểm thử hoàn thành đối với mã và các GET endpoint đã xác định trên staging; chưa đánh giá active scan, thao tác ghi/hoàn tiền hoặc hệ thống SSO bên thứ ba.” Không được ghi “không còn lỗ hổng trong toàn bộ hệ thống” chỉ vì tất cả job đã kết thúc với trạng thái thành công.

## 8. Tích hợp xác nhận phạm vi vào CI/CD

Một pipeline tự động có thể tạo lưu lượng liên tục khi mã thay đổi. Vì vậy, **phạm vi và ủy quyền phải được kiểm tra như một điều kiện đầu vào** của tác vụ quét.

~~~mermaid
flowchart LR
    PR["PR / Release request"] --> META["Đọc metadata build, mục tiêu, RoE"]
    META --> G{"Approval còn hiệu lực và target khớp?"}
    G -->|Không| HOLD["Không khởi chạy scan; báo owner"]
    G -->|Có| SAST["Semgrep / CodeQL đúng phạm vi mã"]
    G -->|Có| DAST{"DAST được phép trong giờ này?"}
    DAST -->|Có| ZAP["ZAP với context và giới hạn được duyệt"]
    DAST -->|Không| SKIP["Đánh dấu DAST chưa chạy, ghi lý do"]
    SAST --> REPORT["Artifact: results + coverage + limitations"]
    ZAP --> REPORT
    SKIP --> REPORT
~~~

Các điểm bảo vệ nên có:

1. **Ràng buộc target và mode:** job ZAP chỉ chạy khi environment, URL, method, scan mode, credentials và time window khớp RoE đang hiệu lực.
2. **Giới hạn thay đổi cấu hình:** thay đổi context, danh sách URL, thêm active scanning, tăng tải hoặc đổi staging sang production phải được đánh giá/phê duyệt lại.
3. **Tách quyền runner:** scanner chỉ có quyền cần thiết; secret của account test không hiển thị trong log; artifact đặt trong kho có kiểm soát truy cập.
4. **Ngăn tác vụ chạy quá cửa sổ:** timeout và cơ chế dừng phải tương thích với lịch được duyệt; retry tự động không được chạy tiếp sau khi hết quyền.
5. **Ghi trạng thái đúng:** “blocked due to missing authorization”, “not executed”, “completed with coverage gaps” và “completed, no finding” là các kết quả khác nhau.
6. **Liên kết truy vết:** run ID, approval ID, commit/build ID, thời điểm, công cụ và phiên bản rule/query, cấu hình chạy, báo cáo và sự cố nếu có.

Ví dụ logic tiền kiểm tra ở mức **pseudocode**, không phải workflow CI có thể chạy trực tiếp:

~~~text
request = read_test_request()
roe = read_approved_rules_of_engagement()

if not roe.is_approved_by_authorized_owner:
    stop("MISSING_AUTHORIZATION")
if not roe.is_valid_at(current_time_with_timezone):
    stop("OUTSIDE_APPROVED_WINDOW")
if not request.targets_subset_of(roe.allowed_targets_and_methods):
    stop("SCOPE_MISMATCH")
if not request.scan_modes_subset_of(roe.allowed_scan_modes):
    stop("SCAN_MODE_NOT_APPROVED")
if not request.identities_subset_of(roe.approved_test_roles):
    stop("IDENTITY_NOT_APPROVED")

run_with_approved_rate_limits_and_stop_conditions()
publish_results_and_observed_coverage()
~~~

**Lưu ý:** ROE/approval phải được quản trị và kiểm tra độc lập; một người chỉnh file workflow không nên tự cấp thêm quyền kiểm thử chỉ bằng việc sửa YAML trong cùng pull request. Thiết kế này giúp ngăn một thay đổi cấu hình vô tình biến baseline/passive scan thành active scan.

### 8.1. Khi nào phải xin xác nhận lại?

Một phê duyệt chỉ còn phù hợp khi những yếu tố quan trọng không đổi. Phải đánh giá lại khi:

- Thêm host, subdomain, môi trường, repository hoặc module mới.
- Chuyển từ SAST sang DAST, từ passive/baseline sang active scan hoặc thêm test có thể ghi/xóa dữ liệu.
- Thay đổi thời gian, tần suất, số request hoặc mức đồng thời.
- Thêm role admin, dữ liệu khách hàng thật hoặc tích hợp với bên thứ ba.
- Thay đổi owner, quyền của tài khoản thực hiện, điều kiện rollback hoặc công cụ gửi dữ liệu sang dịch vụ ngoài.
- Một sự cố làm thay đổi mức rủi ro, phạm vi an toàn hoặc khả năng giám sát.

Việc **cần kiểm thử lại sau sửa lỗi** không tự động gia hạn lần phê duyệt đã hết hiệu lực. Có thể sử dụng quy trình phê duyệt định kỳ cho scan lặp lại, nhưng phạm vi, lịch và điều kiện của các lần lặp phải được nêu rõ.

## 9. Xử lý tình huống và kết quả ngoài dự kiến

| Tình huống | Quyết định phù hợp | Ghi nhận |
| --- | --- | --- |
| Có URL staging nhưng không có approval | Chưa chạy DAST; xác minh người có thẩm quyền | Yêu cầu kiểm thử đang chờ ủy quyền |
| Có approval SAST nhưng muốn chạy ZAP active | Xin phê duyệt bổ sung cho DAST active và giới hạn tác động | Đề xuất thay đổi RoE |
| ZAP spider theo redirect tới domain thứ ba | Không quét ngoài phạm vi; chặn/loại trừ redirect theo cấu hình | URL chuyển hướng, thời điểm, coverage gap |
| Đến giờ kết thúc mà scan chưa xong | Dừng phát sinh request; xin gia hạn nếu cần | Phần đã chạy, phần chưa chạy, yêu cầu gia hạn |
| Tài khoản admin duy nhất không đại diện user thường | Không coi kết quả là kiểm thử phân quyền của user thường | Rủi ro kiểm thử thiếu role, yêu cầu account phù hợp |
| Staging gọi SMS hoặc webhook thật | Dừng, thông báo vận hành, đánh giá ảnh hưởng | Incident/near miss và phương án cô lập |
| SAST phát hiện chuỗi trông giống secret | Không sao chép vào ticket công khai; xử lý theo chính sách bí mật | Finding rút gọn và hướng xử lý phù hợp |
| Có finding nghiêm trọng ngoài mục tiêu | Ghi nhận bằng chứng sẵn có trong phạm vi đã duyệt, báo owner; không tự mở rộng khai thác | Finding, tác động giả định, đề xuất xác minh bổ sung |

Sự khác biệt quan trọng là **phát hiện bất thường** không tự cấp quyền điều tra sâu hơn bằng bất kỳ kỹ thuật nào. Có thể ghi nhận, bảo vệ bằng chứng tối thiểu và xin phạm vi bổ sung nếu cần.

## 10. Bài tập tình huống

### Tình huống A — “Có tài khoản rồi thì quét được chứ?”

Một lập trình viên được cấp tài khoản staging và chạy thành công các API GET. Người đó muốn dùng ZAP active scan trên mọi endpoint trước khi tạo pull request. Chưa có chủ ứng dụng phê duyệt active scan; các API POST có thể gửi email thật.

**Yêu cầu:** chỉ ra ít nhất ba thông tin còn thiếu và hành động phù hợp.

**Gợi ý:** tài khoản staging không tương đương quyền active scan. Cần xác định asset owner, mục tiêu, endpoint/method được duyệt, cửa sổ thời gian, giới hạn tải, dữ liệu giả, cơ chế chặn email và điểm dừng. Trước khi có quyền phù hợp, chỉ thực hiện các công việc đã được phép như SAST trong repository được cấp quyền.

### Tình huống B — Khác biệt passive và active

Một nhóm nói: “Chúng tôi chỉ chạy ZAP baseline, nên không cần hỏi thời gian hay giới hạn request.” Trong log, spider đã gửi hàng trăm yêu cầu GET; một GET vô tình kích hoạt export dữ liệu tốn tài nguyên.

**Yêu cầu:** giải thích vì sao lập luận chưa đúng.

**Gợi ý:** passive scanner chỉ phân tích lưu lượng, nhưng spider/baseline vẫn có thể tạo request. Cần giới hạn target, khung giờ, lưu lượng và các route có tác động; kết quả phải ghi rõ phương thức quét, những URL đã thực sự truy cập và sự cố nếu có.

### Tình huống C — Quyền ở hệ thống bên thứ ba

Ứng dụng staging dùng SSO của nhà cung cấp khác. ZAP bị chuyển hướng sang một host SSO chưa nằm trong RoE. Một thành viên đề xuất quét luôn host đó để kiểm tra lỗi đăng nhập.

**Yêu cầu:** quyết định xử lý.

**Gợi ý:** dừng nhánh quét sang hệ thống ngoài phạm vi; không suy quyền từ việc ứng dụng tích hợp SSO. Báo owner và xin ủy quyền phù hợp của chủ thể chịu trách nhiệm nếu thực sự cần đánh giá host đó. Có thể tiếp tục những phần khác của phép kiểm thử vẫn nằm trong phạm vi.

### Tình huống D — CI chạy đúng giờ nhưng sai build

Pipeline được cấu hình quét staging lúc 21:00. Ticket phê duyệt dành cho build `B-101`, nhưng staging đã được triển khai build `B-102` cùng ngày, có thêm endpoint mới.

**Yêu cầu:** có nên chạy job DAST theo ticket cũ?

**Gợi ý:** xác nhận lại vì target và phạm vi thực tế đã thay đổi. Kiểm tra RoE có cho phép mọi build cùng môi trường hay chỉ build B-101, cập nhật mục tiêu/exclusion và phê duyệt phù hợp trước khi chạy. Không gộp kết quả SAST của B-101 với DAST của B-102 như cùng một phiên bản.

### Tình huống E — Quá giờ và có 5xx tăng

Quét đang chạy lúc 21:58 và được phê duyệt đến 22:00. Dashboard cho thấy 5xx tăng bất thường, nhưng scanner ước tính chưa hoàn tất.

**Yêu cầu:** xác định ưu tiên hành động.

**Gợi ý:** dừng phát sinh request ngay theo điều kiện bất thường, báo on-call và ghi bằng chứng. Không chờ đến 22:00 và không tự kéo dài cửa sổ. Kiểm tra sự cố, ghi phần chưa kiểm thử, xin xác nhận trước mọi đợt chạy tiếp.

## 11. Checklist trước, trong và sau phiên kiểm thử

### Trước khi chạy

- [ ] Đã xác định đúng chủ tài sản, người phê duyệt và đội được ủy quyền.
- [ ] Approval có tham chiếu lưu được, còn hiệu lực và bao phủ **kỹ thuật kiểm thử thực tế**.
- [ ] Mục tiêu, bằng chứng mong đợi và giới hạn kết luận đã được mô tả.
- [ ] Repository/commit, host/path/method, môi trường và role được khai báo rõ.
- [ ] Khung giờ, múi giờ, lịch triển khai/bảo trì, người trực đã được xác nhận.
- [ ] Dữ liệu giả, tài khoản test, mock tích hợp, backup/rollback phù hợp đã sẵn sàng.
- [ ] Có giới hạn tải, exclusions, danh sách host và điểm dừng; công cụ đã cấu hình tương ứng.
- [ ] Biết cách liên hệ owner/on-call và dừng job ngay khi cần.

### Trong khi chạy

- [ ] Chỉ chạy những test, payload, URL, method và tài khoản được cho phép.
- [ ] Theo dõi phản hồi, lưu lượng, lỗi, tài nguyên và tác động nghiệp vụ theo RoE.
- [ ] Dừng khi có điều kiện dừng hoặc phát hiện phạm vi mới chưa được duyệt.
- [ ] Ghi run ID, thời gian, build, rule/query version, công cụ và thay đổi cấu hình.

### Sau khi chạy

- [ ] Ngừng công cụ phát sinh lưu lượng và xác nhận tác vụ đã dừng.
- [ ] Thu kết quả, log cần thiết và độ bao phủ thực tế; loại bỏ bí mật/dữ liệu nhạy cảm.
- [ ] Phân biệt finding, cảnh báo cần xác minh, false positive đã chứng minh và phần chưa kiểm thử.
- [ ] Ghi rõ phạm vi kết luận, vấn đề phát sinh và rủi ro còn mở.
- [ ] Bàn giao cho chủ hệ thống, theo dõi sửa lỗi/retest và xin duyệt lại nếu cần đổi phạm vi.

## Ghi nhớ

Trước mọi hoạt động SAST/DAST, phải xác nhận **ủy quyền – mục tiêu – thời gian – giới hạn** bằng thông tin rõ ràng và có thể truy vết. SAST cần kiểm soát quyền đối với mã nguồn và luồng dữ liệu phân tích; DAST cần kiểm soát target, loại request, thời điểm, tải và tác động lên ứng dụng đang chạy. RoE, môi trường thử nghiệm an toàn, giám sát và điểm dừng giúp đội ngũ kiểm thử bằng Semgrep, CodeQL, ZAP hoặc công cụ thủ công **thu được bằng chứng hữu ích trong phạm vi đã được phép**, rồi đưa kết quả vào CI/CD và quy trình xử lý rủi ro một cách có trách nhiệm.
