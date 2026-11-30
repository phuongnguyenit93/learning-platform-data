# Đối chiếu chính sách với cấu hình: Kiểm toán việc thực thi quyền riêng tư

## 1. Vì sao “đã có chính sách” chưa đồng nghĩa “đã bảo vệ dữ liệu”?

Một tổ chức công bố rằng dữ liệu phân tích hành vi chỉ được xử lý khi người dùng có lựa chọn hợp lệ và dữ liệu thô được giữ trong thời hạn đã định. Tuy nhiên, khi kiểm tra vận hành, nhóm audit thấy một SDK tự gửi sự kiện ngay lúc tải trang, một hàng đợi server-side vẫn gửi sự kiện dù người dùng phản đối, và một kho lưu trữ có quy tắc hết hạn dài hơn phạm vi đã phê duyệt. **Chính sách và hành vi hệ thống không khớp nhau**.

**Đối chiếu chính sách với cấu hình** là quá trình chuyển các cam kết, nghĩa vụ và quy định quyền riêng tư thành **yêu cầu kiểm soát có thể kiểm chứng**, rồi so sánh với cấu hình **đang thực sự có hiệu lực** tại ứng dụng, API, hạ tầng, hệ thống phân tích, nhà cung cấp và quy trình vận hành.

Đây là nội dung của chương **Đánh giá và audit** thuộc module **SECURITY_DATA_PROTECTION_PRIVACY**. Trong module này, quyền riêng tư được bảo vệ suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư. Hoạt động audit phải tìm được bằng chứng rằng những nguyên tắc này **đã được chuyển thành các biện pháp thực tế**, không chỉ có mặt trong tài liệu.

Sau bài học, người học có thể:

1. Phân biệt **chính sách**, **yêu cầu kiểm soát**, **cấu hình khai báo**, **cấu hình hiệu lực** và **hành vi thực tế**.
2. Lập ma trận truy vết từ từng yêu cầu chính sách đến nơi thực thi, người chịu trách nhiệm và bằng chứng.
3. Kiểm toán các điểm kiểm soát về **mục đích, tối thiểu hóa, IAM, mã hóa, log, cookie/analytics, chia sẻ, retention, deletion và quyền của chủ thể**.
4. Phát hiện sai lệch cấu hình (configuration drift), kiểm soát không bao phủ hoặc ngoại lệ không được chấp thuận.
5. Thiết kế cách kiểm tra thủ công lẫn tự động, báo cáo phát hiện và xác minh khắc phục mà không làm lộ thêm dữ liệu cá nhân.

> **Phạm vi:** Bài này trình bày kỹ thuật và phương pháp kiểm toán. Tính bắt buộc của một biện pháp cụ thể, thời hạn lưu giữ, căn cứ xử lý và điều kiện thực hiện quyền phụ thuộc pháp luật, hợp đồng, thông báo và chính sách áp dụng cho từng hoạt động. Không lấy một con số hoặc cấu hình minh họa làm chuẩn chung cho mọi tổ chức.

## 2. Năm lớp cần phân biệt khi đối chiếu

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Chính sách/nghĩa vụ** | Tổ chức cam kết hoặc bị yêu cầu phải làm gì? | “Chỉ gửi sự kiện tiếp thị khi điều kiện xử lý hợp lệ được đáp ứng.” |
| **Yêu cầu kiểm soát** | Đổi câu trên thành điều kiện nào có thể đo? | “Mọi điểm phát sự kiện marketing phải kiểm tra lựa chọn hiện hành theo mục đích.” |
| **Cấu hình khai báo** | Tài liệu IaC, dashboard, flag hoặc cấu hình dự kiến nói gì? | Tag manager ghi trigger theo trạng thái consent; config backend có cờ opt-out. |
| **Cấu hình hiệu lực** | Trong đúng môi trường, tenant, phiên bản và ngữ cảnh đó, quy tắc nào đang áp dụng? | Một tag hardcoded chạy trước CMP; queue worker dùng cấu hình cũ. |
| **Hành vi quan sát được** | Khi thử đúng tình huống, dữ liệu có thực sự bị chặn hoặc xử lý theo cam kết? | Không có request marketing trên browser và không có event marketing từ backend sau khi phản đối. |

**Điểm dễ nhầm:** đọc file cấu hình \`analytics.enabled=false\` chưa đủ nếu một tag khác vẫn chạy. Tương tự, bucket bật mã hóa không chứng minh người dùng có quyền \`GetObject\` đã được giới hạn, hoặc việc gọi \`DELETE\` thành công không chứng minh bản sao trong queue và BI đã được xóa.

Kiểm toán đầy đủ thường cần cả **kiểm tra cấu hình tĩnh** lẫn **kiểm thử động** và đối soát nhiều nguồn.

### 2.1. Kiểm toán chính sách khác gì với pentest?

Pentest thường tập trung tìm cách khai thác điểm yếu bảo mật. Kiểm toán quyền riêng tư xem thêm **mục đích xử lý, tính cần thiết của trường dữ liệu, minh bạch, lựa chọn, bên nhận, thời hạn lưu và việc thực hiện quyền**. Một API có thể không bị tấn công được nhưng vẫn gửi địa chỉ khách hàng cho đối tác không cần thông tin đó. Ngược lại, lỗi BOLA/IDOR vừa là vấn đề bảo mật vừa là bằng chứng kiểm soát quyền riêng tư không hiệu lực.

## 3. Chọn nguồn chính sách có thẩm quyền và xác định phạm vi audit

Không nên chỉ lấy một trang “Privacy Policy” công khai rồi áp lên mọi hệ thống. Tùy hoạt động, nguồn yêu cầu có thể gồm:

- Thông báo quyền riêng tư cho đúng **nhóm người dùng, tính năng và phiên bản**; các cam kết về cookie, analytics và chia sẻ.
- Hồ sơ hoạt động xử lý, bản đồ luồng dữ liệu, phân loại dữ liệu và tài liệu xác định mục đích.
- Quy định nội bộ về IAM, dữ liệu nhạy cảm, mã hóa, backup, retention, logging, export và quản lý nhà cung cấp.
- Quy trình thực hiện quyền của chủ thể; hồ sơ đồng ý/phản đối khi áp dụng; DPIA/PIA và biện pháp giảm rủi ro đã phê duyệt.
- Điều khoản hợp đồng với bên xử lý, yêu cầu bảo vệ dữ liệu và quy định pháp luật áp dụng.
- Quyết định ngoại lệ đã được phê duyệt và còn hiệu lực, nếu quy trình cho phép ngoại lệ.

Khi các tài liệu mâu thuẫn, nhóm kiểm toán cần nêu **mâu thuẫn và người chịu trách nhiệm giải quyết**; không tự chọn cấu hình ít nghiêm ngặt hơn vì dễ triển khai. Những nghĩa vụ pháp lý bắt buộc không thể bị hạ thấp bằng ngoại lệ nội bộ.

### 3.1. Phạm vi phải rõ đến mức có thể tái lập

Một kế hoạch audit nên ghi:

| Thuộc tính | Ví dụ minh họa |
|---|---|
| Hoạt động | Phân tích học tập và gửi thông báo của nền tảng giáo dục |
| Các hệ thống | Web, mobile app, API, event broker, data warehouse, object storage, hệ thống nhà cung cấp |
| Môi trường | Production cho xác minh cấu hình chỉ đọc; staging cho kiểm thử có thay đổi trạng thái |
| Tenant/khu vực | Tenant trường A, trường B; khu vực lưu được phê duyệt |
| Nhóm chủ thể | Học sinh, người giám hộ, giáo viên, nhân viên hỗ trợ |
| Danh mục dữ liệu | Hồ sơ học tập, thông tin liên hệ, dữ liệu thanh toán và sự kiện phân tích |
| Thời kỳ | Cấu hình tại mốc kiểm tra, thay đổi 90 ngày gần đây nếu phù hợp mục tiêu |
| Ngoại lệ | Endpoint/kho dữ liệu chưa thể tiếp cận, giới hạn bằng chứng từ vendor |
| Người phụ trách | Chủ hoạt động xử lý, security, privacy, hệ thống và kiểm toán |

Một phát hiện phải được gắn với **môi trường, thời điểm, tenant, phiên bản và kịch bản**. Cấu hình đúng ở staging không bảo đảm production cũng đúng; điều kiện tại tenant A có thể khác tenant B.

## 4. Xây ma trận truy vết chính sách → cấu hình → bằng chứng

Chuyển câu chính sách thành một hoặc nhiều tiêu chí có thể kiểm tra. Mỗi tiêu chí cần có **ID**, nguồn yêu cầu, phạm vi áp dụng, vị trí kiểm soát, kỳ vọng, bằng chứng và phương pháp xác minh.

| ID | Yêu cầu chính sách | Điểm thực thi | Bằng chứng cần đối chiếu | Phép thử hành vi |
|---|---|---|---|---|
| PRV-01 | Không thu analytics tùy chọn khi chưa đủ điều kiện | CMP, SDK, tag manager, API event, worker queue | Consent mapping, tag triggers, cấu hình adapter | Người chưa chọn không tạo sự kiện tùy chọn |
| PRV-02 | Chỉ nhân sự được giao xem hồ sơ | IAM, API, DB policy, quan hệ nghiệp vụ | Role/policy, access review, API contract | User khác tenant/không được giao bị từ chối |
| PRV-03 | Giảm trường dữ liệu khi chia sẻ | DTO, event schema, webhook, hợp đồng | Schema đã duyệt, danh sách consumer | Payload không chứa trường không cần |
| PRV-04 | Bảo vệ định danh và thanh toán | KMS, mã hóa trường, vault, TLS, masking | Cấu hình khóa, quyền giải mã, luồng token | Người quyền thấp không nhận bản rõ |
| PRV-05 | Giữ dữ liệu trong thời hạn đã xác định | DB, object lifecycle, queue, log, backup | Ma trận retention, TTL, lifecycle policy | Artifact được dọn đúng theo test có kiểm soát |
| PRV-06 | Hỗ trợ yêu cầu xóa hợp lệ | API DSR, job, cache, index, BI, đối tác | Runbook, trạng thái job, bằng chứng xác nhận | Không còn bản sao thuộc phạm vi sau xử lý |
| PRV-07 | Chỉ chuyển dữ liệu đến bên nhận được phép | Egress, webhook, DLP, vendor config | Allowlist đích, contract, credential scope | Không gửi tới đích mới chưa duyệt |
| PRV-08 | Không lộ dữ liệu cá nhân trong log | Gateway, app logs, tracing, SIEM, DLQ | Logging config, redaction rules, schema | Canary giả không xuất hiện trong log |
| PRV-09 | Người dùng có thể phản đối tiếp thị | Preference service, frontend, backend, queue | Policy mục đích, audit lựa chọn, SDK settings | Phản đối chặn cả client và server-side |
| PRV-10 | Theo dõi truy cập và xuất dữ liệu có rủi ro | Audit DB, IAM, storage, SIEM | Nguồn sự kiện, coverage, alert rules | Sự kiện xuất thử có audit đúng nhưng không lộ payload |

Ma trận chỉ là mẫu. Đối với một yêu cầu, có thể có **nhiều cấu hình và nhiều đường dữ liệu**. Kiểm toán viên cần giữ mối liên kết: **policy_ref → control_id → system/config_ref → test/evidence_ref → finding_id**. Nếu chỉ ghi “đã có KMS” hoặc “đã có CMP” thì chưa chứng minh yêu cầu cụ thể nào được đáp ứng.

### 4.1. Viết tiêu chí đạt/không đạt

Tiêu chí yếu: “Hệ thống sử dụng mã hóa.”

Tiêu chí kiểm chứng tốt hơn: “Tại database X, trường \`government_id\` được mã hóa ở cấp trường theo thiết kế đã duyệt; workload chỉ được phép giải mã theo mục đích xác minh; role hỗ trợ thường không có quyền gọi dịch vụ giải mã; mỗi lượt giải mã thuộc loại được kiểm toán bằng metadata tối thiểu.”

Điều kiện đạt phải được xét trên cả **biện pháp bảo vệ**, **quyền sử dụng biện pháp** và **hành vi trong tình huống rủi ro**.

## 5. Quy trình kiểm toán đầu cuối

~~~mermaid
flowchart TD
    A[Chọn phạm vi và nguồn chính sách] --> B[Chuẩn hóa yêu cầu, gán ID kiểm soát]
    B --> C[Map nguồn dữ liệu, service, owner, nhà cung cấp]
    C --> D[Thu cấu hình khai báo và cấu hình hiệu lực]
    D --> E[Kiểm tra inheritance, override, runtime và kênh ngoài]
    E --> F[Thử nghiệm hành vi bằng dữ liệu tổng hợp]
    F --> G[Đối chiếu bằng chứng, xác định khoảng trống]
    G --> H{Khớp yêu cầu?}
    H -->|Có| I[PASS kèm phạm vi và thời điểm]
    H -->|Chưa đủ bằng chứng| J[UNKNOWN, yêu cầu xác minh bổ sung]
    H -->|Không| K[Finding, mức rủi ro, chủ sở hữu]
    K --> L[Khắc phục, kiểm thử lại, ngăn drift]
    I --> M[Báo cáo và lịch kiểm tra lại]
    J --> M
    L --> M
~~~

Có thể chia thành tám bước:

1. **Chốt mục tiêu, thẩm quyền và phạm vi.** Xác định hệ thống, dữ liệu và người kiểm tra được phép tiếp cận.
2. **Lập baseline chính sách.** Lấy phiên bản có hiệu lực; xác định yêu cầu còn mơ hồ hoặc mâu thuẫn.
3. **Truy vết kiểm soát.** Gắn yêu cầu vào hệ thống, cấu hình, quy trình và owner.
4. **Thu trạng thái thực tế.** Dùng API quản trị chỉ đọc, bản export cấu hình, IaC, inventory và lịch sử thay đổi.
5. **Tính cấu hình hiệu lực.** Xem chính sách kế thừa, override, điều kiện tenant, runtime flag, cache và quyền bên thứ ba.
6. **Kiểm thử hành vi.** Chạy các ca dương/âm an toàn bằng tài khoản và dữ liệu giả trong môi trường được phép.
7. **Đưa kết luận có chứng cứ.** Phân biệt phù hợp, sai lệch, chưa đủ bằng chứng và ngoài phạm vi.
8. **Giao khắc phục và xác minh lại.** Đo rủi ro trước/sau, lưu kết quả và thiết lập cảnh báo drift.

### 5.1. Bốn trạng thái kết luận

| Trạng thái | Khi sử dụng |
|---|---|
| **PASS** | Có bằng chứng phù hợp phạm vi cho thấy kiểm soát đáp ứng tiêu chí tại thời điểm kiểm tra |
| **FAIL** | Quan sát được sai lệch rõ giữa yêu cầu và hành vi/cấu hình |
| **UNKNOWN** | Không đủ bằng chứng hoặc độ bao phủ để kết luận; phải nêu giới hạn |
| **NOT APPLICABLE** | Có căn cứ chứng minh yêu cầu không áp vào phạm vi cụ thể |

**UNKNOWN không phải PASS.** Ví dụ nhà cung cấp chỉ thông báo “chúng tôi tuân thủ” mà không cung cấp cấu hình, hợp đồng phù hợp hoặc bằng chứng có thể xác minh: kết quả phải phản ánh đúng giới hạn của thông tin hiện có.

## 6. Hiểu cấu hình có hiệu lực: default, kế thừa và override

Một nguyên tắc khai báo có thể bị vô hiệu ở nhiều lớp:

- Chính sách IAM toàn tổ chức có thể có **role cục bộ** hoặc quyền cấp trực tiếp cho một service account.
- Cấu hình object storage ở cấp bucket có thể bị thay đổi bởi quyền object, policy khác hoặc URL chia sẻ.
- Quy tắc \`blocked\` của consent service có thể chưa tới **queue worker** hoặc bản mobile app cũ.
- Cơ chế retention của DB có thể không áp dụng cho **backup, file export, log hoặc kho BI**.
- Feature flag có thể bật theo **tenant, cohort, khu vực** mà kiểm toán viên chưa kiểm tra.
- IaC có cấu hình dự kiến, nhưng một thao tác qua console đã thay đổi production.

Vì vậy cần đánh giá **kết quả thực thi quyền** ở đúng ngữ cảnh, không chỉ một file YAML.

### 6.1. Ví dụ xung đột theo môi trường

Giả sử tổ chức có quy tắc “chỉ người xử lý hoàn tiền được xem thông tin tài khoản nhận tiền”. Cấu hình:

~~~yaml
# Minh họa, không phải cấu hình IAM của một nhà cung cấp cụ thể
privacy_policy:
  data_category: refund_bank_account
  allowed_purposes: [verified_refund]
  allowed_roles: [refund_operator]
  display: masked_by_default

production_overrides:
  tenant_demo_01:
    roles:
      support_admin:
        read_full_bank_account: true
        reason: temporary_debug
        expires_at: null
~~~

Yêu cầu chính sách bị đe dọa bởi override cấp tenant. Để kết luận, cần xem quyền thực tế, chủ sở hữu, căn cứ nghiệp vụ, khả năng \`support_admin\` sử dụng quyền và lịch sử áp dụng. Một chuỗi \`reason: temporary_debug\` không tự chứng minh ngoại lệ được phê duyệt và có hạn.

**Điều kiểm toán nên xác định:** liệu override có hiệu lực, đã tồn tại bao lâu, tài khoản nào sử dụng, dữ liệu nào có thể truy cập, và kiểm soát nào cần sửa. Không tự sửa production trong lúc thu thập bằng chứng audit nếu chưa có thẩm quyền.

### 6.2. Phân biệt khai báo, trạng thái và hành vi

Ví dụ với retention:

1. **Khai báo:** object lifecycle policy xóa bản xuất sau TTL được định nghĩa.
2. **Trạng thái:** chính sách đang gắn vào đúng bucket và prefix, có bao phủ version cũ hay không.
3. **Hành vi:** bản xuất kiểm thử thực sự hết quyền tải và được dọn sau chu kỳ lifecycle; bản sao ở nơi khác được xử lý theo quy định riêng.

Không nên kết luận sai lệch chỉ vì xóa lifecycle **không xảy ra chính xác tới từng giây** nếu nền tảng có độ trễ được ghi nhận trong chính sách và thiết kế. Nhưng cũng không được coi việc “đã đặt TTL” là bằng chứng xóa hoàn tất.

## 7. Đối chiếu quản lý truy cập và quyền xuất dữ liệu

**Yêu cầu chính sách:** Chỉ người được ủy quyền, với mục đích và quan hệ nghiệp vụ phù hợp, có thể đọc, sửa, giải mã hoặc xuất dữ liệu cá nhân.

**Điểm cấu hình:** IAM, RBAC/ABAC/ReBAC, API gateway, service-to-service token scope, database row-level security, quyền KMS, quyền object storage, dashboard và BI.

| Bài kiểm tra | Bằng chứng cần lấy | Sai lệch phổ biến |
|---|---|---|
| Quyền theo tenant | Role/policy và test hai tenant | Service account có quyền đọc chéo tenant |
| Quyền theo bản ghi | Logic kiểm tra quan hệ, test IDOR/BOLA | Người hỗ trợ đọc hồ sơ không được phân công |
| Quyền theo trường | DTO schema, masking config, kết quả API | Giao diện che nhưng API trả bản rõ |
| Tách quyền xem và export | Policy export, giới hạn tải, phê duyệt | Người có quyền SELECT tạo export hàng loạt không kiểm soát |
| Quyền giải mã | KMS grants, service identity, audit sử dụng khóa | Role quản trị ứng dụng giải mã mọi trường |
| Quyền nhà cung cấp | Token scope, API endpoint, lịch sử sử dụng | Credential đối tác có scope rộng hơn hợp đồng |
| Thu hồi quyền | Cấu hình session TTL, cache và kiểm thử lại | Token/stream còn truy cập được quá phạm vi được chấp thuận |

### 7.1. Kiểm tra cả truy cập gián tiếp

Quyền \`SELECT\` trong DB không phải đường duy nhất. Một nhân viên có thể dùng chức năng **Export CSV**, truy cập file tạm qua signed URL hoặc đọc bảng BI chứa bản sao. Mỗi đường cần kiểm tra quyền tương ứng. Đối với URL có chữ ký, ghi **metadata về việc cấp/đã tải** mà không ghi nguyên URL trong audit hoặc báo cáo kiểm toán.

### 7.2. Nguyên tắc phát hiện quyền quá rộng

Đừng chỉ đếm số tài khoản có vai trò “admin”. Cần xét quyền **hiệu lực** và quyền đọc/ghi thực tế của từng principal: quyền kế thừa, membership nhóm, tài khoản máy, role được assume, điều kiện chính sách, quyền chia sẻ ở resource và quyền chuyển tiếp qua service. Khi không thể phân tích hết, đánh dấu phạm vi chưa bao phủ thay vì khẳng định “đã kiểm toán toàn bộ IAM”.

## 8. Tối thiểu hóa dữ liệu: schema, API, event và phân tích

**Yêu cầu chính sách:** Chỉ thu thập và xử lý những trường dữ liệu cần thiết cho mục đích đã xác định, phù hợp phạm vi người gọi và người nhận.

Các nguồn cấu hình cần đối chiếu:

- Biểu mẫu thu thập và validate backend: có trường bắt buộc không cần thiết không?
- Database schema và logic ghi: có lưu raw payload hoặc trường \`extra\` vượt mục đích không?
- API DTO/GraphQL resolver: có trả trường nhạy cảm ở nested object hoặc qua tham số \`include\` không?
- Event schema và subscription: có phát toàn bộ object tới topic chung không?
- ETL và dashboard: có tải định danh rõ ràng khi báo cáo chỉ cần dữ liệu tổng hợp không?
- File export: có che/lọc trường, giới hạn bản ghi, đích nhận và thời hạn không?

Ví dụ tiêu chí kiểm thử:

> “Consumer đo hiệu năng học tập chỉ được nhận \`course_ref\`, \`lesson_ref\`, \`event_type\` và dữ liệu tổng hợp được duyệt; không nhận \`national_id\`, email, số điện thoại hoặc toàn bộ hồ sơ học sinh.”

Test cần kiểm tra **payload thực tế**, không chỉ sơ đồ kiến trúc. Bản dữ liệu dẫn xuất cũng có thể giúp tái định danh khi ghép nhiều nguồn; vì vậy không mặc định một trường đã hash là dữ liệu vô danh.

## 9. Mã hóa, tokenization, masking và quản lý khóa

**Yêu cầu chính sách:** Dữ liệu nhạy cảm được bảo vệ phù hợp trong lúc truyền, lưu, hiển thị và khi được giải mã; khóa và quyền sử dụng được giới hạn.

| Lớp cần đối chiếu | Cấu hình/thực trạng | Vấn đề cần tránh |
|---|---|---|
| Truyền dữ liệu | TLS ở client, gateway, service và đích đối tác | TLS tại gateway nhưng truyền nội bộ không được bảo vệ theo thiết kế |
| Lưu trữ | DB, disk, object storage, snapshot và backup có cơ chế mã hóa phù hợp | Chỉ mã hóa DB chính, bản xuất nằm ở kho khác không được bảo vệ |
| Field-level encryption | Thuật toán, key scope, quyền giải mã, AAD/nonce theo thiết kế | Một workload quyền rộng giải mã dữ liệu ngoài mục đích |
| KMS/HSM | Chính sách key, grants, rotation, audit, phân tách môi trường | Khóa production dùng trong môi trường thử nghiệm |
| Tokenization | Vault/PSP, token scope, định danh liên kết, thu hồi | Coi token là dữ liệu công khai dù vẫn có năng lực giao dịch |
| Masking | Định dạng che, quyền xem bản rõ, nơi áp dụng | Chỉ che ở UI nhưng trả bản rõ qua API/log |
| Quản lý bí mật | Vault, vòng đời credential, quyền đọc | Lưu khóa trong mã nguồn hoặc log lỗi |

**Không nhầm mã hóa với giới hạn mục đích hoặc lưu giữ.** Một tập dữ liệu mã hóa nhưng được giữ quá thời hạn hoặc chia sẻ cho đối tác không được phép vẫn có thể vi phạm yêu cầu chính sách. Hơn nữa, “mã hóa khi lưu” không giải quyết được lộ dữ liệu sau khi một service có quyền đã giải mã rồi export.

### 9.1. Bằng chứng không nên yêu cầu

Để kiểm toán mã hóa và KMS, thông thường cần **metadata cấu hình, phạm vi quyền và kết quả thử với dữ liệu giả**, không cần mật khẩu, khóa riêng, API token sống hoặc bản rõ hồ sơ người dùng. Nếu phải xem bí mật vì một cuộc điều tra đặc biệt, cần thủ tục tách biệt, quyền được phê duyệt và biện pháp giảm lan truyền.

## 10. Retention, deletion và các bản sao bị bỏ sót

**Yêu cầu chính sách:** Các loại dữ liệu được giữ và xóa theo mục đích, nghĩa vụ lưu và quyết định hợp lệ; quyền của chủ thể được thực hiện qua các nơi xử lý thuộc phạm vi.

### 10.1. Ma trận “chính sách giữ – cấu hình – bằng chứng”

| Nơi chứa | Cấu hình cần đối chiếu | Bằng chứng hành vi |
|---|---|---|
| DB nghiệp vụ | TTL, job xóa, trạng thái bản ghi, lịch đối soát | Bản ghi kiểm thử hết hạn theo quy trình |
| Object storage | Lifecycle theo bucket/prefix/version; quyền tải | Artifact hết quyền và được dọn đúng chính sách |
| Queue/dead-letter queue | TTL, retry, retention, quyền consumer | Event bị xóa/không phát lại khi không còn căn cứ |
| Cache và search index | TTL, invalidation, delete propagation | Không còn kết quả truy xuất thuộc phạm vi xóa |
| Analytics/BI | Raw event retention, bảng dẫn xuất, extract | Không tồn tại bản sao thô ngoài hạn; dashboard phù hợp |
| Log/tracing | Retention theo loại log, redaction, bản sao SIEM | Log không giữ payload và được dọn theo thời hạn |
| Backup và replica | Chu kỳ, thời hạn, restore procedure | Cơ chế ngăn dữ liệu đã xóa tái xuất hiện trái chính sách sau restore |
| Nhà cung cấp | Hợp đồng, API xóa, xác nhận, bản xử lý phụ | Có phản hồi và bằng chứng trong phạm vi có thể xác minh |

Một quy tắc lưu giữ ở nơi chính **không tự áp sang mọi bản sao**. Quy trình audit phải lấy mẫu **chuỗi dữ liệu từ tạo → sử dụng → sao chép → chia sẻ → hết hạn/xóa**, đồng thời ghi rõ các ngoại lệ có nghĩa vụ lưu riêng.

### 10.2. Kiểm tra xóa mà không phá dữ liệu thật

Trong môi trường được phép, tạo hồ sơ giả với marker riêng; gửi yêu cầu xóa hoặc đợi TTL trong test; xác minh DB, cache, search, queue và hệ thống mô phỏng đối tác. Trên production, ưu tiên xem cấu hình, nhật ký tác vụ, thống kê hoàn thành và bằng chứng vận hành được phép thay vì chủ động xóa hồ sơ cá nhân.

**Không kết luận “đã xóa hoàn toàn”** nếu chỉ thấy một endpoint trả HTTP 200/202. HTTP 202 thường là tiếp nhận tác vụ; cần theo dõi trạng thái hoàn tất và ngoại lệ. Khi có nghĩa vụ giữ chứng từ hoặc bằng chứng hợp lệ, cần tách dữ liệu còn giữ theo căn cứ khỏi phần phải xóa.

## 11. Đồng ý, phản đối, cookies và tracking đa kênh

**Yêu cầu chính sách:** Khi hoạt động xử lý cần điều kiện cho phép/lựa chọn cụ thể, hệ thống không thực hiện xử lý trái lựa chọn; việc phản đối hoặc rút lại đồng ý có hiệu lực đúng phạm vi.

Các lớp cần đối chiếu:

1. **Giao diện/CMP:** người dùng có biết từng mục đích và có thể thay đổi lựa chọn không?
2. **Tag manager/SDK:** tag chỉ khởi tạo theo điều kiện phù hợp hay tải trước rồi mới đọc lựa chọn?
3. **Browser/mobile storage:** cookie và định danh phục vụ tracking còn được tạo sau khi chặn không?
4. **Backend/API:** sự kiện được chuyển tới analytics/advertising ngay cả khi client không gửi không?
5. **Queue/worker:** sự kiện đang đợi có được kiểm tra lại trạng thái trước khi gửi không?
6. **Nhà cung cấp:** thay đổi lựa chọn có được truyền và xử lý trong phạm vi hợp đồng/công nghệ hỗ trợ không?
7. **Audit lựa chọn:** có metadata tối thiểu để giải trình mà không tạo ra tracking mới không?

### 11.1. Tình huống kiểm thử đối chiếu

| Trạng thái | Hành động thử | Kỳ vọng |
|---|---|---|
| Chưa có lựa chọn hợp lệ cho mục đích cần đồng ý | Mở website lần đầu | Không phát sự kiện tùy chọn trước điều kiện cho phép |
| Đã từ chối analytics | Reload, mở tab mới, thực hiện sự kiện | Không gửi dữ liệu cho mục đích bị chặn |
| Đang tracking rồi rút đồng ý | Chặn marketing trong phiên hiện tại | Sự kiện mới ngừng; SDK/queue được xử lý phù hợp |
| Phản đối tiếp thị có hiệu lực | Hoàn tất giao dịch | Chức năng giao dịch có thể tiếp tục trên căn cứ phù hợp; không chuyển sự kiện tiếp thị trái lựa chọn |
| Offline rồi kết nối lại | Thay đổi lựa chọn khi offline | Không flush những sự kiện không còn được phép |

**Phản đối** và **rút lại đồng ý** không phải hai thuật ngữ luôn tương đương. Kiểm toán phải kiểm tra chính sách theo từng **mục đích, cơ sở xử lý và luật áp dụng**, thay vì đánh đồng “người dùng tắt marketing” với “mọi dữ liệu đều phải dừng”.

## 12. Chia sẻ với đối tác và nơi xử lý dữ liệu

Đối chiếu danh sách nhà cung cấp được phê duyệt với **egress thực tế**: domain, endpoint, webhook, cloud storage, event subscription, kết nối BI, cổng thanh toán và SDK. Nhà cung cấp mới có thể được thêm thông qua cấu hình tag manager hoặc backend mà không qua review hợp đồng.

| Chính sách | Cấu hình/bằng chứng | Câu hỏi khi đối chiếu |
|---|---|---|
| Chỉ bên nhận được phép | Egress policy, danh sách vendor, webhook targets | Có domain hoặc tài khoản đích ngoài inventory không? |
| Chỉ chia sẻ trường cần thiết | API/event schema và payload giả lập | Đối tác có nhận hồ sơ đầy đủ thay vì token hoặc kết quả không? |
| Chỉ trong khu vực được phê duyệt | Cloud region, cấu hình backup, vendor data location | Có bản sao, subprocessor hoặc failover ngoài phạm vi không? |
| Giữ và xóa theo hợp đồng | DPA/thoả thuận, retention settings, deletion API | Có kiểm chứng xử lý và ngoại lệ của bên nhận không? |
| Hỗ trợ quyền chủ thể | Quy trình tiếp nhận, chuyển yêu cầu và xác nhận | Có thể tìm bản sao đã chia sẻ để thực hiện quyền hợp lệ không? |
| Ứng phó sự cố | Đầu mối, phạm vi log, lịch sử sự kiện | Bên nhận có thể cung cấp bằng chứng đúng phạm vi khi cần không? |

Hợp đồng ghi “xóa theo yêu cầu” không tự chứng minh một lần xóa đã được thực hiện. Với phần nằm ngoài khả năng trực tiếp quan sát, cần đánh giá bằng chứng của bên xử lý, kiểm soát hợp đồng, kiểm toán độc lập hoặc xác nhận phù hợp, và nêu **giới hạn mức độ bảo đảm**.

## 13. Nhật ký, giám sát và sự phù hợp với Privacy by Design

Log vừa giúp giải trình vừa có thể trở thành kho dữ liệu cá nhân nhạy cảm. Khi audit log, đối chiếu:

- **Mục đích ghi log:** phát hiện sự cố, kiểm toán quyền, vận hành hay phân tích; không tự tái sử dụng log để lập hồ sơ hành vi ngoài mục đích.
- **Độ chi tiết:** metadata theo sự kiện có đủ hay đang ghi raw payload, token, số định danh hoặc query string nhạy cảm?
- **Phân quyền:** ai được xem log, được xuất log và cấu hình redaction; truy cập log có audit không?
- **Retention:** các nguồn app, gateway, SIEM, APM và DLQ có cùng chính sách hoặc chính sách riêng có căn cứ không?
- **Tính toàn vẹn:** quyền sửa/xóa log, cảnh báo collector ngừng, đồng bộ thời gian và khoảng trống sự kiện.
- **Độ bao phủ:** những đường xuất dữ liệu qua UI, API, DB, object storage, BI và đối tác có tín hiệu phù hợp không?

Ví dụ phát hiện: chính sách tuyên bố **không ghi số định danh trong log**, nhưng hệ thống APM tự gắn \`http.request.body\` chứa ảnh OCR và mã giấy tờ. Nhóm kiểm toán cần ghi bằng chứng đã che, phạm vi ảnh hưởng, owner và phương án lọc tại nguồn; không sao chép toàn bộ nội dung OCR vào báo cáo audit.

### 13.1. Bằng chứng audit cũng cần được bảo vệ

Ảnh chụp màn hình cấu hình có thể lộ credential, tên tài khoản nội bộ hoặc hồ sơ người dùng. Ưu tiên **snapshot cấu hình đã loại bí mật, metadata từ API quản trị, mã hash/ID artifact và kết quả kiểm thử dữ liệu giả**. Bản gốc có thể được bảo vệ trong kho chứng cứ hạn quyền, còn báo cáo cho quản lý dùng trích dẫn đã che.

## 14. Tự động hóa đối chiếu bằng Policy as Code

**Policy as Code** là cách diễn đạt một phần yêu cầu kiểm soát bằng luật có cấu trúc để kiểm tra lặp lại trong CI/CD hoặc công cụ kiểm toán. Nó **không thay thế** việc đánh giá mục đích, tính cần thiết, hợp đồng và quyền của chủ thể khi những điều này cần phán đoán có bối cảnh.

### 14.1. Ví dụ khai báo kỳ vọng

~~~yaml
# Bộ quy tắc minh họa; không phải schema của một công cụ cụ thể
control_id: PRV-RET-001
title: "Artifact xuất dữ liệu chỉ được giữ trong thời hạn đã duyệt"
scope:
  environment: production
  resource_type: personal_data_export_storage
  resource_tags:
    data_classification: restricted
expected:
  access: private
  encryption: enabled
  lifecycle_rule: required
  max_retention_days: 14  # Ví dụ nội bộ giả định, không phải chuẩn pháp luật
  deletion_on_expiry: required
evidence:
  configuration_source: infrastructure_inventory
  behavior_check: non_production_artifact_ttl_test
owner: data_platform_team
~~~

Đoạn YAML giúp mô tả tiêu chí và phương pháp xác minh; công cụ thực tế còn phải định nghĩa cách lấy **cấu hình hiệu lực**, kiểm tra versioning/backup, exception hợp lệ và kết quả xóa. Con số 14 chỉ là ví dụ của một chính sách giả định.

### 14.2. Pseudocode đối chiếu

~~~text
for each control in approved_privacy_controls:
    resources = inventory.find_resources_in_scope(control.scope)
    if resources cannot be enumerated completely:
        record(control, status="UNKNOWN", reason="incomplete inventory")
        continue

    for each resource in resources:
        effective = fetch_read_only_effective_configuration(resource)
        expected = resolve_approved_requirement(control, resource)
        result = compare(expected, effective)
        if result indicates mismatch:
            record_finding(control, resource, redacted_evidence=result)
        else:
            record_configuration_pass(control, resource, evidence_ref=effective.ref)

    run_authorized_behavioral_tests_if_available(control)
    correlate_configuration_and_behavior()
    never_mark_PASS_if_material_evidence_is_missing()
~~~

Lưu ý: công cụ này không nên có quyền tự thay đổi production khi nhiệm vụ chỉ là audit. Việc khắc phục có thể đi qua IaC/pull request có kiểm soát, phê duyệt và kiểm thử. Các bản dump cấu hình phải được lọc bí mật trước khi lưu.

### 14.3. Các phép kiểm có thể tự động hóa

| Phép kiểm | Dữ liệu đầu vào | Kết quả |
|---|---|---|
| Bucket public access | Inventory và policy storage chỉ đọc | Cảnh báo nếu nơi chứa dữ liệu cá nhân có đường truy cập ngoài chính sách |
| KMS grant quá rộng | Grants hiệu lực và danh sách workload được phép | Finding về quyền giải mã sai phạm vi |
| Event schema có trường nhạy cảm mới | Schema registry và data classification | Yêu cầu review trước khi consumer nhận thêm dữ liệu |
| Retention lệch | Chính sách retention và lifecycle/TTL của từng nơi | Finding có nơi lưu, phiên bản và mốc kiểm tra |
| Tracking chạy trước lựa chọn | Automated browser với dữ liệu giả | Cảnh báo network request ngoài điều kiện cho phép |
| API field exposure | Contract test theo vai trò/tenant | Báo trường cấm hoặc response thừa |
| Log redaction | Canary giả và pipeline logging test | Phát hiện giá trị canary trong log/trace |
| Service nhận dữ liệu ngoài scope | Event subscriber inventory và quyền đọc topic | Finding về consumer mới, quyền ngoài mục đích |

**Hạn chế:** scan IaC không thấy mọi thay đổi trực tiếp qua console; test staging không phản ánh mọi flag production; phép kiểm endpoint không biết hợp đồng có phù hợp nếu không được gắn nguồn yêu cầu. Vì vậy kết luận phải ghi loại bằng chứng và phạm vi bao phủ.

## 15. Lấy mẫu và bảo toàn bằng chứng kiểm toán

Không phải lúc nào cũng khả thi khi kiểm tra thủ công 100% tài nguyên, đối tác và tenant. Cách lấy mẫu cần phù hợp với rủi ro, có thể kết hợp:

- **Chọn có chủ đích:** kho chứa dữ liệu trẻ em, tài chính, định danh hoặc đối tượng có quyền export lớn.
- **Chọn theo thay đổi:** nguồn mới, API mới, nhà cung cấp mới, quyền IAM vừa mở rộng.
- **Chọn ngẫu nhiên:** một số bản ghi/tenant không thuộc nhóm nổi bật để phát hiện kiểm soát thiếu nhất quán.
- **Chọn theo sự cố:** điểm từng phát hiện sai lệch, audit log bị mất, retention job không chạy.
- **Kiểm tra toàn bộ tự động:** những cấu hình có thể enumerate và so sánh an toàn ở quy mô lớn.

Một mẫu đúng không bảo đảm mọi tài nguyên chưa kiểm tra đều đúng. Báo cáo phải nêu **mẫu số, tiêu chí chọn mẫu, khoảng thời gian, vùng dữ liệu không kiểm tra và giới hạn suy rộng**.

### 15.1. Một bản ghi bằng chứng cần những gì?

| Thuộc tính | Mục đích |
|---|---|
| \`evidence_id\`, \`control_id\` | Liên kết bằng chứng với yêu cầu cụ thể |
| \`source_ref\`, \`resource_ref\` | Xác định hệ thống và tài nguyên, không chứa bí mật |
| \`captured_at_utc\`, \`effective_at\` | Phân biệt lúc thu với lúc cấu hình có hiệu lực |
| \`environment\`, \`tenant_scope\`, \`version\` | Có thể tái lập và giới hạn kết luận |
| \`collection_method\`, \`collector_role\` | Nguồn và phương pháp lấy cấu hình/bằng chứng |
| \`expected\`, \`observed\`, \`status\` | Nội dung so sánh theo tiêu chí |
| \`limitations\` | Nguồn chưa xem, log thiếu hoặc nhà cung cấp chưa xác nhận |
| \`integrity_ref\` | Hash/chứng cứ toàn vẹn khi cần và phù hợp |
| \`retention_policy_ref\` | Thời hạn lưu bằng chứng audit |

**Chain of custody** hoặc hash có thể cần khi audit được dùng làm bằng chứng điều tra tranh chấp hay sự cố; mục tiêu và thủ tục phụ thuộc bối cảnh. Hash của một file cấu hình giúp kiểm tra byte sau khi thu, không chứng minh nội dung đã đúng từ trước. Không tự tạo kho lưu bản rõ khách hàng để tăng mức độ “bằng chứng”.

## 16. Phân loại sai lệch, đánh giá rủi ro và xử lý ngoại lệ

Khi phát hiện sự không khớp, cần tách **sự thật quan sát được** khỏi **nguyên nhân, hậu quả và mức ưu tiên**.

### 16.1. Mẫu finding

~~~yaml
finding_id: AUD-DEMO-042
control_id: PRV-09
scope:
  system: marketing_event_pipeline
  environment: staging
  tenant: tenant_demo
expected: "blocked marketing choice prevents new marketing events"
observed: "queued event forwarded after preference became blocked"
evidence_refs:
  - EVID-DEMO-081
  - TEST-DEMO-012
status: FAIL
privacy_impact: "possible unwanted behavioral tracking"
risk_owner: marketing_platform_owner
remediation:
  action: "recheck privacy preference immediately before queue dispatch"
  due_ref: "project_target_to_be_approved"
  verification_test: TEST-DEMO-013
exception_ref: null
~~~

Dữ liệu ở trên là ví dụ, không phải phát hiện thực tế. Mức độ nghiêm trọng phải cân nhắc dữ liệu liên quan, số chủ thể, khả năng tiếp cận, rủi ro tái định danh, tính dễ bị tổn thương, mục đích, hiệu lực kiểm soát bổ sung và nghĩa vụ pháp lý áp dụng.

### 16.2. Phân biệt ba trường hợp

1. **Không tuân thủ được xác minh:** cấu hình/hành vi trái yêu cầu đã xác định, có bằng chứng đủ kết luận.
2. **Không đủ bằng chứng:** thiếu quyền xem nguồn, vendor chưa cung cấp log, data map chưa đầy đủ hoặc không quan sát được hành vi.
3. **Ngoại lệ được xem xét:** hoạt động có căn cứ xử lý/nhu cầu đặc thù và đã được phê duyệt đúng quy trình, trong giới hạn pháp luật cho phép.

Ngoại lệ phải có **cơ sở, phạm vi, chủ sở hữu, biện pháp bù trừ, hạn hiệu lực và mốc rà soát**. Không chấp nhận lý do “đang debug” nếu quyền hoặc dữ liệu được mở rộng vô thời hạn. Những yêu cầu pháp luật bắt buộc không thể bị vô hiệu bằng một ticket ngoại lệ.

### 16.3. Xác minh khắc phục

Sau khi engineering sửa:

- Đọc lại **cấu hình hiệu lực**, không chỉ xem pull request đã merge.
- Chạy lại test với trường hợp từng thất bại và các nhánh liên quan.
- Kiểm tra tác động phụ: thay quyền, thay retention có ảnh hưởng dịch vụ thiết yếu hoặc nghĩa vụ lưu khác không?
- Xác định sai lệch đã tồn tại bao lâu và có dữ liệu nào **đã bị thu/chia sẻ sai trước khi sửa** không. Chặn luồng mới không tự thu hồi bản sao cũ.
- Cập nhật trạng thái finding, bằng chứng, rủi ro còn lại và quyết định đóng; nếu liên quan sự cố thì kích hoạt quy trình tương ứng.

## 17. Tránh configuration drift sau kỳ kiểm toán

**Configuration drift** là trạng thái cấu hình thực tế dần lệch khỏi thiết kế hoặc chính sách được phê duyệt do thay đổi thủ công, cập nhật vendor, cấu hình theo tenant hoặc hệ thống mới chưa được đưa vào quản trị.

Các cơ chế phòng ngừa có thể gồm:

| Biện pháp | Khi nào có ích | Điều cần chú ý |
|---|---|---|
| Infrastructure/Policy as Code | IAM, storage, retention, network, KMS | Kiểm tra cấu hình triển khai thực tế ngoài IaC |
| Review schema/data contract | API, event, database, webhook | Trường mới phải được phân loại và kiểm tra bên nhận |
| CI privacy tests | Consent, field masking, API auth, log redaction | Chạy thêm test tích hợp và môi trường phù hợp |
| Runtime configuration inventory | Cloud, SaaS, feature flag, per-tenant override | Không bỏ sót quyền kế thừa và vendor |
| Drift alert | Retention thay đổi, bucket public, KMS grant rộng | Giảm false positive, có owner xử lý |
| Periodic access review | Nhân sự, service account, nhà cung cấp | Quyền cũ sau đổi vai trò và tài khoản không dùng |
| Vendor change review | SDK, subprocessor, data region, retention | Cần kiểm chứng sau cập nhật của vendor |
| Trigger DPIA/PIA | Mục đích, nhóm dữ liệu, quy mô hoặc rủi ro thay đổi | Không chỉ cập nhật tài liệu; cần cập nhật controls và test |

Kiểm soát **liên tục** không có nghĩa xuất toàn bộ cấu hình nhạy cảm mỗi phút. Chọn lịch theo rủi ro, phát hiện thay đổi có ý nghĩa, giảm dữ liệu bằng chứng và bảo vệ kho kiểm toán.

## 18. Tình huống xuyên suốt: Nền tảng giáo dục đổi nhà cung cấp analytics

### 18.1. Cam kết và thay đổi

Một nền tảng giáo dục có người dùng là học sinh, giáo viên và người giám hộ. Chính sách nêu rằng thống kê sản phẩm chỉ dùng những dữ liệu cần thiết, xử lý theo lựa chọn hợp lệ, không sử dụng thông tin giấy tờ để quảng cáo, và dữ liệu cá nhân được giữ theo ma trận retention được duyệt.

Nhóm phát triển thay công cụ analytics, bổ sung event từ backend và chuyển kho báo cáo sang dịch vụ đám mây khác. Đội kiểm toán cần đối chiếu **chính sách hiện hành với cấu hình mới** trên cả client lẫn server.

### 18.2. Kế hoạch đối chiếu

| Kiểm soát | Nguồn yêu cầu | Cấu hình/đường dữ liệu | Phép thử và bằng chứng |
|---|---|---|---|
| Theo dõi tùy chọn | Thông báo tracking và quy tắc lựa chọn | CMP, SDK, tag manager, event worker | Tài khoản giả chưa cho phép không phát analytics |
| Giảm trường | Data inventory, hợp đồng chia sẻ | Event schema, adapter, warehouse ingestion | Không có tên, số giấy tờ, email hoặc payload học tập không cần |
| Bên nhận | Danh sách vendor, hợp đồng đã duyệt | Egress destination, SDK endpoint, webhook | Đích thực tế khớp inventory, không có shadow integration |
| Retention | Ma trận thời hạn theo mục đích | Data lake TTL, partition cleanup, backup, DLQ | Đối soát cấu hình và test dọn artifact giả |
| Quyền truy cập | IAM và quy tắc vai trò | BI, data lake, service account, export | Giáo viên/nhân viên không được đọc sai phạm vi |
| Quyền của chủ thể | DSR runbook và cam kết minh bạch | Job xóa, partner API, log trạng thái | Yêu cầu giả được xử lý và có xác nhận phù hợp |
| Log | Logging policy | API gateway, APM, event pipeline | Canary giả không xuất hiện trong trace hoặc alert |

### 18.3. Phát hiện mẫu

Giả sử các quan sát trong môi trường được phép cho thấy:

1. Tag manager áp đúng trạng thái “analytics blocked” trên trình duyệt.
2. Backend queue **không kiểm tra lại lựa chọn** và vẫn gửi sự kiện phân tích đã xếp hàng.
3. Event schema mới mang thêm \`guardian_email\` dù báo cáo không cần trường đó.
4. Lifecycle rule của kho analytics chỉ áp lên dữ liệu mới; các partition cũ không được quản lý bởi cùng quy tắc.
5. Phần dashboard cho giáo viên vẫn chỉ hiển thị kết quả của lớp phụ trách.

**Không được kết luận PASS toàn bộ** vì mục 1 và 5 đạt. Cần tạo finding riêng cho mục 2–4, ghi phạm vi và rủi ro đối với trẻ/người giám hộ, đồng thời xác định dữ liệu đã chuyển/lưu trước thời điểm sửa.

### 18.4. Cách khắc phục theo từng phát hiện

**Backend tracking:** áp kiểm tra lựa chọn theo mục đích ngay trước thời điểm gửi, bao gồm retry/offline queue; test trạng thái thay đổi khi event đang chờ. 

**Overcollection:** đổi event schema sang allowlist, cập nhật contract nhà cung cấp, đánh giá dữ liệu \`guardian_email\` đã được gửi trước đó và xử lý bản sao theo nghĩa vụ phù hợp.

**Retention:** rà soát phạm vi partition, dữ liệu lịch sử, backup và khả năng xóa; xác minh job dọn với dữ liệu giả và có bằng chứng xử lý. Không kéo dài lưu trữ toàn bộ chỉ vì chưa có job migration.

**Điều phối:** chủ sản phẩm, privacy, security, data platform và vendor cùng xác định mốc xử lý, điều kiện tiếp tục triển khai và đánh giá tác động quyền riêng tư nếu giả định cũ đã thay đổi.

### 18.5. Báo cáo kết luận đúng

Một kết luận phù hợp là: “Kiểm soát hiển thị dashboard và chặn client đáp ứng các ca thử đã thực hiện; tuy nhiên, kiểm soát server-side tracking, lọc trường và lifecycle dữ liệu lịch sử không phù hợp với tiêu chí đã duyệt tại thời điểm kiểm tra. Cần khắc phục, đánh giá dữ liệu đã xử lý và kiểm thử lại trước khi đóng phát hiện.”

Không dùng câu “đã bảo vệ quyền riêng tư” một cách tuyệt đối khi còn nguồn hoặc tenant chưa được kiểm tra.

## 19. Báo cáo kiểm toán và chỉ số theo dõi

### 19.1. Báo cáo cần có

Một báo cáo audit dễ tái kiểm nên trình bày:

1. **Phạm vi và nguồn yêu cầu:** policy version, hệ thống, thời kỳ, tenant và loại dữ liệu.
2. **Phương pháp:** cấu hình được trích xuất như thế nào, test gì, mẫu bao nhiêu.
3. **Kết quả theo control ID:** PASS, FAIL, UNKNOWN, NOT APPLICABLE kèm bằng chứng liên kết.
4. **Phát hiện và tác động:** nguyên nhân kỹ thuật, nhóm dữ liệu/chủ thể, nguy cơ cụ thể.
5. **Giới hạn:** nguồn chưa kiểm chứng, bên nhận chưa cung cấp thông tin, test chỉ chạy staging.
6. **Khắc phục:** hành động, owner, hạn mục tiêu, ưu tiên, phép test lại và rủi ro còn lại.
7. **Ngoại lệ:** quyết định, người có thẩm quyền, phạm vi và ngày cần xem lại.
8. **Đóng vòng:** trạng thái kiểm chứng sau sửa và các trigger đánh giá tiếp theo.

### 19.2. Chỉ số hữu ích

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
|---|---|---|
| Coverage theo data flow | Bao nhiêu nguồn, API, kho, bên nhận trong phạm vi đã đối chiếu | Tỷ lệ cao không nói lên nguồn chưa có trong inventory |
| Truy vết yêu cầu | Tỷ lệ yêu cầu có control và evidence ref rõ ràng | “Đã gắn control” chưa chứng minh control đạt |
| Cấu hình lệch | Số finding theo loại và mức rủi ro | Tăng số phát hiện có thể vì giám sát tốt hơn |
| Thời gian phát hiện drift | Từ lúc đổi cấu hình đến khi ghi nhận sai lệch | Cần biết chính xác thời điểm cấu hình đổi |
| Thời gian khắc phục | Từ finding đến khi chứng minh đã sửa | Không tính đóng ticket khi chưa test lại |
| Tỷ lệ kiểm thử lại đạt | Finding đã được retest thành công | Phải kiểm tra rủi ro ở kênh liên quan |
| Ngoại lệ quá hạn | Số ngoại lệ còn hiệu lực quá thời gian duyệt | Không mặc định gia hạn bằng cách đổi ngày |
| UNKNOWN/thiếu bằng chứng | Tỷ lệ kiểm soát chưa thể kết luận | Nên giảm bằng tăng độ bao phủ hoặc chất lượng chứng cứ |
| Quyền chủ thể và retention | Tỷ lệ xử lý đúng vòng đời dữ liệu trong phạm vi | Xóa nguồn không tự bao gồm backup và bên nhận |

**Số lượng PASS không phải điểm tuân thủ tuyệt đối.** Một kiểm soát còn FAIL ở đường xuất dữ liệu có rủi ro cao có thể quan trọng hơn nhiều kiểm soát cấu hình ít tác động đang PASS.

## 20. Checklist thực hiện một kỳ audit

- [ ] Đã xác định nguồn chính sách có thẩm quyền, phiên bản áp dụng và những yêu cầu phải được giải thích thêm.
- [ ] Đã chốt phạm vi **môi trường, tenant, hệ thống, nhóm chủ thể, thời kỳ và các ngoại lệ**.
- [ ] Đã có inventory và sơ đồ luồng dữ liệu đến API, DB, log, backup, queue, analytics và bên thứ ba.
- [ ] Mỗi yêu cầu có **control ID, owner, tiêu chí đạt, điểm cấu hình và evidence reference**.
- [ ] Đã kiểm tra **cấu hình hiệu lực**: default, kế thừa, override, feature flag, runtime và đường vòng.
- [ ] Quyền đọc, sửa, giải mã, export, chia sẻ được xác minh theo bản ghi, trường, tenant và mục đích.
- [ ] API, event schema và phân tích chỉ xử lý các trường dữ liệu cần thiết; dữ liệu dẫn xuất cũng được đánh giá.
- [ ] Mã hóa, tokenization, masking, KMS grants, backup và bí mật được kiểm tra theo phạm vi dữ liệu.
- [ ] Retention/deletion được đối chiếu với **DB, storage, queue, cache, BI, log, backup và đối tác**.
- [ ] Consent/objection được thử ở cả client, backend, queue và nơi nhận, với trạng thái chưa chọn/đã chặn.
- [ ] Đích chia sẻ, cấu hình vendor và cơ chế thực hiện quyền của chủ thể khớp chính sách đã phê duyệt.
- [ ] Log/tracing/audit không lưu bản rõ nhạy cảm quá cần thiết; bằng chứng kiểm toán được bảo vệ.
- [ ] Đã phân biệt PASS, FAIL, UNKNOWN, NOT APPLICABLE, không coi thiếu bằng chứng là đạt.
- [ ] Finding có tác động quyền riêng tư, owner, thời hạn, phép kiểm tra lại và phạm vi dữ liệu đã bị ảnh hưởng.
- [ ] Ngoại lệ được phê duyệt theo đúng thẩm quyền, có phạm vi và thời hạn; không thay thế nghĩa vụ pháp lý.
- [ ] Báo cáo ghi rõ phương pháp, mẫu, giới hạn và trạng thái ở thời điểm kiểm tra.
- [ ] Có trigger kiểm toán lại khi thay schema, IAM, retention, SDK, vendor, mục đích hoặc có sự cố.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Chính sách quy định số định danh phải được che khi nhân viên hỗ trợ xem. Giao diện đã che, nhưng API vẫn trả đầy đủ số định danh. Kiểm soát đạt hay chưa?

**Gợi ý:** Chưa. Hành vi API và quyền field-level không khớp chính sách, dù UI trông đúng. Cần xác định caller/role, áp chính sách phía server và retest.

**Câu 2.** IaC ghi bucket riêng tư và đã bật mã hóa. Đủ để kết luận không thể tải dữ liệu trái quyền chưa?

**Gợi ý:** Chưa. Cần đánh giá cấu hình hiệu lực, quyền IAM/resource policy, signed URL, phiên bản thực tế và đường truy cập khác; mã hóa không thay thế phân quyền.

**Câu 3.** Một đối tác nói đã xóa dữ liệu sau 30 ngày, nhưng không có bằng chứng hoặc cấu hình để xác minh. Báo cáo audit nên ghi gì?

**Gợi ý:** Nêu rõ chưa đủ bằng chứng để kết luận, yêu cầu thông tin hợp đồng/cấu hình/xác nhận phù hợp và đánh giá rủi ro còn lại. Không tự đánh PASS.

**Câu 4.** Một nhân viên đã bị gỡ role nhưng vẫn đọc được file export cũ qua đường tải. Cấu hình IAM đã đúng chưa?

**Gợi ý:** Có thể policy chính đã đổi nhưng artifact/URL hoặc cache quyền chưa được thu hồi. Cần kiểm tra **hành vi thực tế** và đường xuất dữ liệu, không chỉ danh sách role.

**Câu 5.** Nhóm sửa retention của DB nhưng không đổi DLQ và kho analytics. Chính sách lưu giữ đã được thực thi đủ chưa?

**Gợi ý:** Chưa thể kết luận. Các bản sao và hệ thống dẫn xuất cần kiểm tra độc lập theo phạm vi chính sách.

**Câu 6.** Vì sao không nên dùng luôn dữ liệu khách hàng thật và copy toàn bộ response vào ticket để chứng minh lỗi?

**Gợi ý:** Điều đó có thể tạo rủi ro lộ lần hai. Dùng dữ liệu giả, metadata, tham chiếu bằng chứng hạn quyền và chỉ trích xuất bản rõ khi thật sự cần, được phép và có bảo vệ.

**Câu 7.** Một control được ghi PASS hôm nay có bảo đảm vẫn PASS sau ba tháng không?

**Gợi ý:** Không. Cấu hình có thể drift do deploy, thay đổi vendor, override hoặc quyền mới. Cần giám sát thay đổi và lịch rà soát phù hợp.

## 22. Ghi nhớ

**Đối chiếu chính sách với cấu hình** không chỉ kiểm tra rằng một cài đặt “đang bật”. Đó là chuỗi kiểm toán từ **cam kết và nghĩa vụ → yêu cầu cụ thể → cấu hình thực sự có hiệu lực → hành vi quan sát được → bằng chứng và quyết định**. Muốn kết luận có giá trị, phải bao phủ đủ đường dữ liệu từ thu thập đến chia sẻ, lưu giữ và xóa; đánh giá quyền theo ngữ cảnh; kiểm thử lựa chọn của người dùng trên cả client/backend; và bảo vệ chính dữ liệu kiểm toán. Khi kết hợp ma trận truy vết, thử nghiệm, quản lý sai lệch và phát hiện configuration drift, tổ chức có thể biến các nguyên tắc **Privacy by Design** thành những kiểm soát quyền riêng tư có thể kiểm chứng và cải thiện liên tục.
