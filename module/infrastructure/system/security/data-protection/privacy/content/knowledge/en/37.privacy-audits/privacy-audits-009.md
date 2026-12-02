# Theo dõi bằng chứng theo phiên bản

> **Chương:** Đánh giá và audit  
> **Bối cảnh học tập:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu, đến Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Vì sao kiểm toán quyền riêng tư cần theo dõi bằng chứng theo phiên bản?

Một tổ chức có thể nói rằng: “Chúng tôi không gửi dữ liệu người dùng đến SDK quảng cáo trước khi người dùng đồng ý.” Để kiểm chứng phát biểu này, kiểm toán viên cần biết **ứng dụng phiên bản nào**, **cấu hình SDK nào**, **chính sách và giao diện lựa chọn phiên bản nào**, **ngày nào**, **môi trường nào** và **kết quả kiểm thử nào** hỗ trợ kết luận.

Nếu hôm nay đội phát triển gửi ảnh chụp màn hình cài đặt đã tắt tracking, ảnh đó không tự chứng minh hệ thống cũng tắt tracking vào thời điểm xảy ra sự cố sáu tháng trước. Ngược lại, một bộ kiểm thử đã đạt ở bản phát hành cũ cũng không chứng minh bản phát hành mới vẫn tuân thủ sau khi thay SDK hoặc cấu hình tag manager.

**Theo dõi bằng chứng theo phiên bản (versioned evidence tracking)** là phương pháp lưu và liên kết bằng chứng với **đối tượng, phiên bản, thời điểm, phạm vi và người chịu trách nhiệm** để người đánh giá có thể tái dựng cơ sở của một kết luận privacy ở một thời điểm cụ thể.

Điểm mấu chốt không phải lưu thật nhiều file. Mục tiêu là trả lời được những câu hỏi sau:

- Bằng chứng này chứng minh **kiểm soát nào**, với **yêu cầu nào**, trên **hệ thống và phiên bản nào**?
- Bằng chứng được tạo khi nào, dữ liệu được quan sát thuộc khoảng thời gian nào và được thu thập bằng cách nào?
- Có thể kiểm tra tính toàn vẹn, nguồn gốc và người phê duyệt không?
- Nếu chính sách, SDK, mã nguồn, cấu hình hoặc nhà cung cấp đã thay đổi, bằng chứng cũ còn giá trị ở phạm vi nào?
- Khi kiểm toán một sự cố đã xảy ra, có thể tái dựng **trạng thái tại thời điểm đó** mà không nhầm với trạng thái hiện tại không?
- Bản bằng chứng có tự chứa dữ liệu cá nhân vượt nhu cầu và cần giới hạn lưu giữ hoặc thực hiện quyền của chủ thể hay không?

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt khẳng định kiểm soát, hiện vật bằng chứng, phiên bản và kết quả đánh giá.
2. Thiết kế cấu trúc metadata để truy xuất bằng chứng theo phiên bản sản phẩm, thời gian và phạm vi triển khai.
3. Thiết lập quy trình thu thập, gắn mã, kiểm tra tính toàn vẹn, phê duyệt và thay thế bằng chứng.
4. Giải thích vì sao mã băm, lưu trữ bất biến và nhật ký kiểm toán là **các lớp hỗ trợ**, không tự chứng minh tính đúng của nội dung.
5. Xác định điều kiện khiến bằng chứng hết giá trị, cần kiểm thử lại hoặc cần lưu lại để phục vụ đánh giá quá khứ.
6. Kết hợp versioning với DPIA/PIA, consent, retention, xóa dữ liệu, nhà cung cấp và Privacy by Design.

## 2. Các khái niệm căn bản và ranh giới

| Thuật ngữ | Ý nghĩa thực hành | Ví dụ |
| --- | --- | --- |
| **Yêu cầu/tiêu chí (requirement)** | Điều phải đáp ứng theo chính sách, pháp luật, hợp đồng hoặc quyết định nội bộ đã phê duyệt. | Không gửi dữ liệu quảng cáo trước khi có lựa chọn hợp lệ ở trường hợp áp dụng. |
| **Kiểm soát (control)** | Cơ chế thực hiện yêu cầu. | Lớp chặn SDK theo từng mục đích và kiểm tra lại trạng thái ở backend. |
| **Khẳng định (claim/assertion)** | Phát biểu cụ thể được mang đi kiểm chứng. | “Bản phát hành A không gọi endpoint quảng cáo trước khi đồng ý.” |
| **Bằng chứng (evidence)** | Dữ liệu, tài liệu hoặc kết quả quan sát dùng để hỗ trợ hay bác bỏ khẳng định. | Kết quả E2E test, bản cấu hình ký duyệt, log triển khai đã làm sạch. |
| **Hiện vật (artifact)** | Đối tượng được lưu có thể được tham chiếu. | Tệp báo cáo, bản PDF chính sách, kết quả test JSON, snapshot cấu hình. |
| **Phiên bản (version)** | Danh tính của một trạng thái có thể phân biệt với trạng thái khác. | Git commit, build ID, policy v3, vendor SDK 2.4, config revision 41. |
| **Nguồn gốc (provenance)** | Ai tạo/thu thập bằng chứng, bằng cách nào, từ hệ thống và dữ liệu nào. | CI job được xác thực thu kết quả Playwright trong môi trường staging. |
| **Tính toàn vẹn (integrity)** | Khả năng phát hiện nội dung đã bị thay đổi ngoài ý muốn kể từ một mốc xác định. | SHA-256 của byte hiện vật, xác minh với bản ghi tham chiếu được bảo vệ. |
| **Thời điểm hiệu lực (effective time)** | Thời gian chính sách/cấu hình/kiểm soát bắt đầu áp dụng trong thực tế. | Cấu hình retention mới có hiệu lực từ lúc triển khai ngày X. |
| **Thời điểm ghi nhận (recorded time)** | Thời gian thông tin được đưa vào kho bằng chứng. | Báo cáo được tải lên kho kiểm toán vào ngày Y. |
| **Supersede/thay thế** | Hiện vật mới được xem là bằng chứng hiện hành cho cùng phạm vi sau một thay đổi có căn cứ. | Kết quả test bản 42 thay kết quả bản 41 cho release mới. |
| **Retain for history** | Bằng chứng cũ vẫn được giữ để chứng minh trạng thái quá khứ. | Kết quả test v41 dùng cho điều tra sự cố ở thời điểm v41 đang chạy. |

**Ba điều không được gộp:** bằng chứng tồn tại, bằng chứng đáng tin, và kiểm soát thật sự có hiệu lực. Một ảnh chụp cấu hình có thể là bằng chứng có nguồn gốc rõ, nhưng vẫn không chứng minh SDK không gửi traffic ngoài dự kiến. Cần kết hợp bằng chứng thiết kế, cấu hình và quan sát thực tế.

### 2.1. Một kết luận audit có thể cần nhiều loại bằng chứng

Khẳng định “xóa dữ liệu theo yêu cầu đã hoàn tất” có thể cần: bản yêu cầu hợp lệ, quyết định phạm vi, trạng thái xử lý trong database, kết quả xử lý queue, bằng chứng bên xử lý dữ liệu xác nhận, và giới hạn đối với backup theo chính sách. Chỉ một screenshot của nút “Deleted” là chưa đủ.

Ngược lại, bằng chứng không phải lúc nào cũng cần chứa dữ liệu cá nhân thô. Nên ưu tiên **mã tham chiếu, trạng thái, số lượng tổng hợp, kết quả kiểm thử giả lập và cấu hình đã kiểm soát**.

## 3. Khái niệm “phiên bản” có nhiều lớp

Một sai lầm phổ biến là nghĩ có Git commit là đã versioning mọi thứ. Trong hệ thống quyền riêng tư, cùng một binary có thể thay đổi hành vi do feature flag, cấu hình từ xa hoặc chính sách của nhà cung cấp.

| Lớp được version | Ví dụ mã phiên bản | Điều nó giúp chứng minh |
| --- | --- | --- |
| **Mã nguồn** | Git commit SHA | Code nào được xây dựng, nếu có liên kết build đáng tin. |
| **Bản phát hành** | Build ID, container digest, app version | Artifact nào đang triển khai và phục vụ người dùng. |
| **Cấu hình runtime** | Config revision, tag container version, feature flag snapshot | Hệ thống thực sự chạy với thiết lập nào. |
| **Quy tắc đồng ý/lựa chọn** | CMP rule version, purpose catalog version | Những mục đích và điều kiện nào được áp dụng. |
| **Văn bản minh bạch** | Privacy notice version, notice locale | Nội dung nào người dùng được thông báo trong thời kỳ liên quan. |
| **Chính sách nội bộ** | Privacy policy revision, retention schedule version | Tiêu chuẩn nội bộ nào được dùng làm căn cứ đánh giá. |
| **Luồng dữ liệu/schema** | API schema revision, event contract version | Những trường dữ liệu nào được kỳ vọng và được phép chia sẻ. |
| **SDK và đối tác** | SDK version, API version, processor contract revision | Bên nhận và cách tích hợp nào đã được đánh giá. |
| **DPIA/PIA** | Assessment revision, decision ID | Rủi ro, biện pháp giảm thiểu và phê duyệt nào đang có giá trị. |
| **Kết quả kiểm thử** | Run ID, test suite commit, fixture version | Kết quả pass/fail nào chứng minh hoặc bác bỏ claim. |
| **Bằng chứng audit** | Evidence ID + revision, checksum | Tệp được xuất/thu thập nào được nộp và có bị đổi không. |

Ví dụ, bản ứng dụng `app 5.2` có thể dùng SDK analytics `3.1` ở tuần đầu, nhưng nhận cấu hình từ xa thay đổi chế độ capture ở tuần tiếp theo. Kết quả test của tuần đầu **không tự bao phủ** hành vi sau thay đổi cấu hình nếu bản cấu hình đó ảnh hưởng đường dữ liệu.

### 3.1. Phân biệt phiên bản hiện vật và phiên bản nội dung nghiệp vụ

Một hiện vật audit có thể được xuất lại do lỗi trình bày mà **không đổi thời gian kiểm thử**, hoặc được kiểm thử lại trên cấu hình mới nhưng vẫn giữ cùng tên tệp. Nên ghi riêng:

- `evidence_revision`: bản của chính hiện vật/bản ghi evidence.
- `control_version` và `policy_version`: phiên bản nội dung hoặc tiêu chuẩn cần tuân thủ.
- `system_build`, `runtime_config_version`, `vendor_version`: trạng thái hệ thống được đánh giá.
- `test_run_id`, `captured_at`: lần thu thập hoặc chạy test.

Không dùng tên `final.pdf`, `final-v2.pdf` hay ngày sửa file như một hệ thống định danh phiên bản duy nhất.

## 4. Cần version hóa cái gì trong một chương trình audit privacy?

| Nhóm bằng chứng | Ví dụ | Liên kết phiên bản bắt buộc hoặc hữu ích |
| --- | --- | --- |
| **Thông báo và minh bạch** | Chính sách quyền riêng tư; nội dung banner; màn hình quyền thiết bị | Notice version, ngôn ngữ, ngày hiệu lực, giao diện/build. |
| **Đồng ý và lựa chọn** | Cấu hình CMP, lựa chọn mục đích, kiểm thử từ chối và rút lại | Purpose list, CMP rule, app/config build, thời điểm. |
| **Tối thiểu hóa dữ liệu** | Data inventory, schema, network payload test | Schema version, vendor API/SDK version, contract của trường được phép. |
| **Phân quyền và truy cập** | IAM policy, role matrix, kết quả kiểm tra user khác quyền | Chính sách quyền, phiên bản ứng dụng, môi trường/tenant, ngày test. |
| **Mã hóa và bảo vệ khóa** | Cấu hình TLS, KMS policy, minh chứng quy trình luân phiên khóa | Phiên bản policy/config, phạm vi tài nguyên, thời điểm xác minh. |
| **Lưu giữ/xóa** | Retention schedule, TTL job, kết quả test xóa end-to-end | Lịch retention, phiên bản job, cấu hình kho, loại bản sao. |
| **Quyền chủ thể dữ liệu** | Quy trình DSAR, thời gian xử lý, kiểm tra xóa/sửa | Workflow revision, API/version, loại yêu cầu, chính sách áp dụng. |
| **DPIA/PIA** | Bản đánh giá, phương án giảm thiểu, quyết định chấp thuận | Assessment revision, mục đích, tính năng, người phê duyệt, risk register. |
| **Bên xử lý và chia sẻ** | Hợp đồng/DPA, sơ đồ dữ liệu, danh mục nhà thầu phụ | Vendor revision, hợp đồng, địa bàn xử lý, API schema, effective date. |
| **Ứng phó sự cố** | Incident report, timeline, kiểm chứng vá lỗi | Incident version, thời điểm phát hiện, build/config tại lúc sự cố, bằng chứng khắc phục. |
| **Đào tạo và giám sát** | Hoàn thành đào tạo, kiểm tra tác nghiệp, audit truy cập | Chương trình đào tạo version, quy trình, phạm vi đội liên quan. |

Đây là **danh mục gợi ý**, không phải checklist pháp luật bắt buộc chung. Phạm vi phải xuất phát từ các yêu cầu và rủi ro thực tế; có thể có tài liệu khác cần kiểm chứng theo ngành và quốc gia.

### 4.1. “Ảnh chụp cấu hình” cần kèm môi trường

Một cấu hình tag manager đã tắt quảng cáo ở staging không chứng minh production cũng tắt. Khi thu bằng chứng, phải chỉ rõ `environment=production` hay `staging`, tenant, vùng, danh sách tính năng được bật, nơi lấy cấu hình và cách xác nhận hệ thống sử dụng phiên bản đó.

## 5. Mô hình dữ liệu quản lý bằng chứng

Một kho bằng chứng tốt thường tách **bản ghi metadata có thể truy vấn** khỏi **nội dung hiện vật được bảo vệ**. Tổ chức có thể dùng repository, hệ thống GRC, kho object, công cụ quản trị tài liệu hoặc tổ hợp nhiều hệ thống, nhưng cần giữ các quan hệ nhất quán.

### 5.1. Các thực thể quan trọng

```mermaid
erDiagram
    REQUIREMENT ||--o{ CONTROL : "duoc_thuc_thi_boi"
    CONTROL ||--o{ CLAIM : "duoc_danh_gia_qua"
    CLAIM ||--o{ EVIDENCE_LINK : "co_bang_chung"
    EVIDENCE ||--o{ EVIDENCE_LINK : "tham_chieu"
    EVIDENCE ||--o{ EVIDENCE_REVISION : "co_phien_ban"
    SYSTEM_RELEASE ||--o{ EVIDENCE_LINK : "ap_dung_cho"
    AUDIT_ASSESSMENT ||--o{ EVIDENCE_LINK : "su_dung"
    EVIDENCE {
        string evidence_id PK
        string title
        string classification
        string owner
    }
    EVIDENCE_REVISION {
        string revision_id PK
        string evidence_id FK
        string sha256
        string artifact_uri
        datetime captured_at
    }
    EVIDENCE_LINK {
        string evidence_id FK
        string claim_id FK
        string release_id FK
        string applicable_scope
    }
```

Sơ đồ mang tính khái niệm. Một hiện vật có thể hỗ trợ nhiều claim, nhưng mỗi liên kết cần nói rõ phạm vi và giới hạn chứng minh. Bản ghi assessment hoặc kết luận kiểm toán không nên âm thầm đổi khi có hiện vật mới: phải có cơ chế versioning/review riêng.

### 5.2. Bộ metadata khuyến nghị

| Trường | Chức năng | Điểm cần chú ý |
| --- | --- | --- |
| `evidence_id` | Định danh ổn định của một nhóm bằng chứng | Không thay khi có bản revision mới; tránh đưa PII vào ID. |
| `revision_id` | Định danh bất biến cho một lần lưu/thu thập | Có thể là UUID hoặc mã do hệ thống cấp. |
| `claim_id` và `control_id` | Liên kết đến yêu cầu hoặc kiểm soát | Giúp trả lời bằng chứng hỗ trợ điều gì. |
| `artifact_ref` | Tham chiếu đến nội dung hiện vật | Dùng đường dẫn có kiểm soát; không gắn link công khai đến hồ sơ nhạy cảm. |
| `content_hash` và `hash_algorithm` | Hỗ trợ kiểm tra nội dung có bị thay đổi | Giá trị tham chiếu phải được bảo vệ riêng; hash không chứng minh nội dung đúng. |
| `source_system` / `collector` | Nguồn và cách lấy dữ liệu | Phân biệt ảnh chụp thủ công với bản xuất tự động. |
| `captured_at` | Thời điểm thu/quan sát | Dùng UTC và chuẩn hóa múi giờ; đồng bộ đồng hồ hệ thống. |
| `valid_from` / `valid_to` | Khoảng phạm vi hiệu lực được chứng minh | Không tự suy ra khoảng này từ ngày upload. |
| `recorded_at` | Thời điểm nhận vào kho bằng chứng | Cho phép tái dựng “khi đó tổ chức đã biết gì?”. |
| `environment` / `tenant_scope` | Môi trường và phạm vi | Một test staging không mặc nhiên chứng minh production. |
| `release_id` / `commit` | Phiên bản hệ thống | Liên kết đến bản triển khai thực tế, không chỉ code. |
| `config_version` / `vendor_version` | Cấu hình và đối tác | Quan trọng khi hành vi thay đổi không qua release code. |
| `policy_version` / `purpose_version` | Tiêu chuẩn/phạm vi mục đích | Chống dùng bằng chứng cho mục đích mới ngoài phạm vi. |
| `result` / `limitations` | Pass, fail, inconclusive; giới hạn bằng chứng | Phải ghi rõ điều gì chưa được kiểm chứng. |
| `reviewed_by` / `reviewed_at` | Người và thời điểm thẩm định | Tách người thu bằng chứng và người phê duyệt khi phù hợp. |
| `status` | Đang được dùng, đã được thay, bị thu hồi giá trị hoặc chưa kiểm chứng | Không xóa lịch sử khi thay trạng thái. |
| `retention_rule` / `access_class` | Vòng đời và mức bảo vệ | Có thể chứa metadata nhạy cảm hoặc tham chiếu dữ liệu cá nhân. |

**Phân biệt `valid_to` với ngày xóa file.** Một bằng chứng có thể không còn áp dụng cho cấu hình hiện tại nhưng vẫn cần lưu cho việc tái dựng quá khứ trong thời hạn phù hợp. Ngược lại, dữ liệu cá nhân trong bằng chứng không được giữ vô hạn chỉ vì nhãn “audit”.

### 5.3. Ví dụ một bản ghi metadata

```yaml
evidence_id: EVD-TRACKING-GATE
revision_id: EVD-TRACKING-GATE-R004
title: "Kiểm thử không gửi tracking trước lựa chọn"
claim_id: CLM-PRIV-018
control_id: CTRL-CONSENT-03
artifact_ref: "protected://privacy-evidence/EVD-TRACKING-GATE/R004"
artifact_type: e2e_test_result
hash_algorithm: SHA-256
content_hash: "sha256-hex-value-generated-by-evidence-service"
source_system: cicd-test-runner
collector_identity: cicd-privacy-tests
test_run_id: RUN-DEMO-20261130-001
captured_at: "2026-11-30T04:10:00Z"
recorded_at: "2026-11-30T04:12:00Z"
valid_from: "2026-11-30T04:10:00Z"
valid_to: null
environment: production_like_staging
tenant_scope: "demo-tenant"
release_id: "app-5.2.0-build-241"
commit_ref: "example-git-commit"
config_version: "cmp-rules-17"
policy_version: "privacy-notice-v4"
vendor_version: "analytics-sdk-3.1"
result: pass
limitations:
  - "Chỉ xác minh endpoint và các điều kiện kiểm thử đã cấu hình"
  - "Không chứng minh nơi lưu dữ liệu nội bộ của nhà cung cấp"
review_status: reviewed
reviewed_by: privacy-reviewer-role
retention_rule: privacy_audit_retention_policy
access_class: internal_restricted
```

Mọi giá trị trên đều **giả lập**. `hash_algorithm` và `content_hash` phải được hệ thống tạo từ byte thực của artifact; chuỗi minh họa không phải hash hợp lệ. Trường `valid_from` phải có căn cứ về hiệu lực tương ứng, không nên mặc định thời gian test staging là lúc kiểm soát bắt đầu có hiệu lực ở production.

## 6. Hai chiều thời gian: khi nào đúng và khi nào được biết?

Khi kiểm toán một hoạt động đã diễn ra, cần phân biệt ít nhất:

1. **Thời gian thực tế/hiệu lực (valid time):** Quy tắc hoặc cấu hình đã có hiệu lực trong hệ thống từ lúc nào đến lúc nào?
2. **Thời gian ghi nhận (recorded/transaction time):** Kho bằng chứng biết và lưu phiên bản đó từ khi nào?

Ví dụ, một cấu hình bắt đầu có hiệu lực ngày 10 nhưng chỉ được phát hiện và nhập vào kho ngày 12. Bản ghi có `valid_from=10` và `recorded_at=12`, kèm nguồn chứng minh ngày 10. Nếu không tách hai mốc, báo cáo xuất ngày 11 có thể nhầm tưởng bằng chứng đã tồn tại và được phê duyệt lúc đó.

### 6.1. Trục thời gian minh họa

```mermaid
timeline
    title Vòng đời minh họa của kiểm soát tracking
    2026-11-02 : Release A với CMP v2
               : Test T-01 cho A - Pass
    2026-11-10 : Config mới bật SDK option
               : Phạm vi T-01 cần đánh giá lại
    2026-11-12 : Phát hiện thay đổi và ghi nhận
               : Tạo finding về khoảng chưa được kiểm chứng
    2026-11-13 : Test T-02 cho cấu hình mới - Fail
    2026-11-15 : Khắc phục, config v4
               : Test T-03 - Pass
    2026-11-30 : Audit truy vấn trạng thái theo từng mốc
```

Ngày kiểm toán 30/11 không thể dùng T-03 để khẳng định T-02 hay giai đoạn từ 10–15/11 đã an toàn. T-03 chỉ hỗ trợ đánh giá sau khi biện pháp sửa có hiệu lực ở đúng phạm vi. Các kết quả cũ vẫn hữu ích để chứng minh **diễn biến sự cố, phát hiện và khắc phục**.

### 6.2. As-of audit

Một câu hỏi audit rất quan trọng:

> “Tại thời điểm 2026-11-11 09:00 UTC, production dùng bản phát hành, cấu hình, thông báo và nhà cung cấp nào; có bằng chứng nào thực sự áp dụng cho trạng thái đó?”

Để trả lời, hệ thống cần đối chiếu deployment history, configuration history, policy effective dates, version nhà cung cấp và phạm vi bằng chứng. Nếu không đủ dữ kiện, câu trả lời đúng là **“chưa thể xác minh”**, không được tự sử dụng bản kiểm thử mới nhất để lấp khoảng trống.

### 6.3. Thời gian có độ tin cậy

Nên lưu thời điểm theo chuẩn ISO 8601 có offset hoặc UTC, định nghĩa rõ `captured_at`, `recorded_at` và thời gian triển khai, đồng bộ đồng hồ giữa dịch vụ khi có thể. Một timestamp do người dùng tự nhập không có cùng độ tin cậy với log triển khai được bảo vệ; phải ghi nguồn và cách xác minh mốc thời gian.

## 7. Tạo bằng chứng có thể tái lập và truy nguyên

**Bằng chứng mạnh** thường có hướng dẫn tái thực hiện, đầu vào, phiên bản và kết quả. Nó cũng phải thể hiện hạn chế, tránh phát biểu rộng hơn những gì phép kiểm thử thực sự bao phủ.

### 7.1. Quy trình thu thập

1. **Xác định claim:** Ví dụ “Khách từ chối quảng cáo thì không có event quảng cáo nào được chuyển tiếp từ backend”.
2. **Xác định tiêu chí pass/fail:** Không có request đến endpoint thuộc mục đích quảng cáo trong kịch bản kiểm thử, kể cả retry/queue theo phạm vi đã mô tả.
3. **Chụp trạng thái hệ thống:** Build, config, policy, SDK/vendor, tenant, môi trường, feature flags.
4. **Thực thi kiểm tra:** Dùng dữ liệu giả hoặc phương thức quan sát phù hợp; ghi ID test, kịch bản, thời điểm.
5. **Thu hiện vật:** Test result, network summary được làm sạch, cấu hình liên quan, log kỹ thuật tối thiểu.
6. **Tạo metadata:** Evidence ID, revision, phạm vi, version, hash, nguồn và hạn chế.
7. **Lưu an toàn:** Kho kiểm soát truy cập và kiểm tra tính toàn vẹn; tránh file chia sẻ công khai.
8. **Rà soát độc lập phù hợp:** Người có thẩm quyền xem xét tính thích hợp, đủ phạm vi và các giới hạn.
9. **Liên kết claim:** Ghi phiên bản kiểm soát và chu kỳ audit mà bằng chứng hỗ trợ.
10. **Theo dõi thay đổi:** Nếu build/config/vendor/policy đổi, đánh giá xem có cần test và revision mới.

### 7.2. Các loại bằng chứng và giới hạn

| Loại | Chứng minh tương đối tốt | Giới hạn cần khai báo |
| --- | --- | --- |
| **Unit test** | Logic allowlist, giảm trường, kiểm tra phân quyền ở phạm vi hàm | Không chứng minh SDK thực tế không tự gửi thêm metadata. |
| **Integration/E2E test** | Hành vi từ UI/API đến điểm nhận trong kịch bản được thử | Không bao trùm mọi tình huống hay mọi bản sao ở vendor. |
| **Network capture đã làm sạch** | Endpoint, thời gian, trường payload thực gửi trong phiên quan sát | Không chứng minh dữ liệu chưa bị gửi ở thời điểm khác. |
| **Cấu hình được xuất và xác thực** | Thiết lập dự kiến của hệ thống tại revision cụ thể | Không chắc thiết lập đó đã có hiệu lực trên mọi node/tenant. |
| **Deploy log có kiểm soát** | Bản build/config nào được triển khai ở đâu và khi nào | Không tự chứng minh kiểm soát privacy hoạt động đúng. |
| **DPA/hợp đồng và phụ lục** | Cam kết và trách nhiệm đã thỏa thuận | Không chứng minh vendor luôn thực thi chính xác. |
| **Xác nhận từ vendor** | Thông tin bên ngoài về lưu giữ, xóa, khu vực xử lý | Cần đánh giá phạm vi, độ tin cậy, ngày hiệu lực và khả năng xác minh. |
| **Báo cáo xử lý DSAR** | Quy trình điều phối và trạng thái yêu cầu theo thời gian | Cần xác minh phạm vi bản sao và việc hoàn tất bên nhận. |
| **DPIA/PIA revision** | Quyết định đánh giá tác động, rủi ro và điều kiện đã đặt ra | Không thay thế bằng chứng biện pháp đã được triển khai thực tế. |

**Không có một loại hiện vật duy nhất đủ cho mọi claim.** Thông thường cần tam giác bằng chứng: **quy định/quyết định**, **triển khai thực tế** và **kết quả kiểm chứng**.

## 8. Tính toàn vẹn: mã băm, lưu trữ bất biến và chữ ký

### 8.1. Mã băm bảo vệ điều gì?

Một mã băm mật mã (ví dụ SHA-256) của **byte thực** trong tệp giúp phát hiện nội dung thay đổi nếu có một giá trị tham chiếu đáng tin để đối chiếu.

```text
evidence artifact bytes
        |
        v
    SHA-256
        |
        v
 recorded digest --- compare ---> recomputed digest
        |
        +-- Khớp: tệp chưa thay đổi theo phép kiểm tra này
        +-- Không khớp: cần điều tra thay đổi, sai tệp hoặc hỏng dữ liệu
```

Mã băm **không chứng minh**:

- Nội dung ban đầu là đúng, đầy đủ hoặc đã được reviewer kiểm chứng.
- Dữ liệu được thu thập ở thời điểm ghi trên metadata.
- Người tạo là người được khai báo.
- Người có quyền không sửa đồng thời cả tệp và mã băm nếu cùng kiểm soát nơi lưu.
- Hiện vật không chứa dữ liệu cá nhân cần được giới hạn/xóa.

Hash là **một lớp kiểm tra tính toàn vẹn**, không phải giấy chứng nhận tính hợp lệ về quyền riêng tư.

### 8.2. Lưu trữ có lịch sử và khả năng chống sửa

Tùy rủi ro, có thể sử dụng object versioning, quyền hạn chế sửa/xóa, chế độ lưu trữ bất biến theo chính sách, immutable backup, chữ ký số, mốc thời gian đáng tin và audit trail. Các cơ chế phải được cấu hình, kiểm thử và quản lý khóa/quyền phù hợp.

**Không nên hứa “không thể bị thay đổi” chỉ vì bucket có versioning.** Một người có quyền cao có thể xóa phiên bản, thay metadata hoặc thay tham chiếu nếu không có biện pháp bổ sung. Phải hiểu giới hạn của dịch vụ lưu trữ và mô hình mối đe dọa.

### 8.3. Sửa lỗi bằng revision mới

Nếu một báo cáo kiểm thử chứa kết quả tính nhầm, quy trình tốt là:

1. Đánh dấu revision cũ là `superseded` hoặc `invalidated` với lý do rõ ràng.
2. Tạo revision mới có nội dung sửa, mã băm và người phê duyệt riêng.
3. Liên kết revision mới với revision cũ và các kết luận audit bị ảnh hưởng.
4. Giữ lịch sử sự thay đổi theo chính sách, trừ khi có nghĩa vụ xóa hoặc hạn chế buộc phải xử lý hiện vật cũ.

Không sửa âm thầm hiện vật `R001` rồi tiếp tục gọi nó là `R001`. Điều đó làm mất khả năng tái dựng “kiểm toán viên đã xem bản nào”.

## 9. Nguồn gốc và chuỗi quản lý bằng chứng

**Provenance** trả lời ai tạo ra và làm thế nào. **Chain of custody** hoặc hồ sơ chuyển giao bằng chứng trả lời ai nhận, truy cập, sao chép hoặc chuyển vị trí hiện vật trong các giai đoạn quan trọng.

### 9.1. Đối với bằng chứng lấy từ CI/CD

Nên ghi:

- Repository/project, mã commit, pipeline ID và người/định danh dịch vụ kích hoạt.
- Runner image hoặc cấu hình môi trường test quan trọng.
- Bộ test version, fixture version và phạm vi test.
- Build artifact được thử, cấu hình runtime, feature flags, SDK/vendor version.
- Bắt đầu/kết thúc test, trạng thái pass/fail/inconclusive, lý do skip.
- Vị trí kết quả, mã băm và bản ghi tải vào kho audit.
- Người review và trạng thái phê duyệt.

Mã commit không đủ nếu pipeline tải plugin ở phiên bản không cố định hoặc dùng cấu hình từ xa có thể thay đổi. Với bằng chứng có mức tin cậy cao, nên lưu/đóng băng thông số quan trọng hoặc ghi rõ phạm vi chưa kiểm soát được.

### 9.2. Đối với bằng chứng thu thủ công

Ảnh màn hình hoặc bản PDF do nhân viên tải xuống nên có source URL/đường dẫn nội bộ, thời gian, môi trường, account/role thao tác, mô tả thao tác và xác nhận rằng ảnh đã loại dữ liệu cá nhân không cần thiết. Bằng chứng thủ công có thể hữu ích nhưng dễ thiếu ngữ cảnh và không tái lập; nên kết hợp với bản cấu hình máy đọc được hoặc truy vết deploy khi có thể.

### 9.3. Không để kho bằng chứng tạo thêm vấn đề privacy

Người thực hiện audit có thể truy cập dữ liệu nhạy cảm. Không gửi screenshot chứa hồ sơ sức khỏe, số giấy tờ, token hoặc tên trẻ em vào kênh chat, ticket hay thư mục dùng chung. Có thể dùng **ID sự cố, mã test, số lượng tổng hợp, payload đã làm sạch** và tham chiếu tới kho chuyên biệt, với cơ chế mở quyền khi thật sự cần.

## 10. Liên kết chính sách, consent, DPIA và bản triển khai

Một chương trình privacy audit cần liên kết bằng chứng với các quyết định xác định **mục đích và quyền xử lý**. Chỉ theo dõi code version có thể bỏ qua sự thay đổi về lời thông báo, bên nhận hoặc điều kiện lưu giữ.

### 10.1. Ví dụ chuỗi chứng minh consent

```mermaid
flowchart TD
    A[Notice v4: mô tả mục đích analytics] --> B[CMP purpose catalog v7]
    B --> C[CMP rules / config r17]
    C --> D[Web build 5.2 + SDK 3.1]
    D --> E[Test run T-103]
    E --> F[Evidence EVD-R004]
    F --> G[Claim: không gửi analytics trước lựa chọn]
    H[Production deployment history] --> G
    I[Đánh giá privacy / DPIA revision] --> G
```

**Giới hạn của chuỗi:** Kết quả E2E test trên staging hỗ trợ kết luận cho cấu hình đã test. Muốn phát biểu về production phải có bằng chứng triển khai đúng cấu hình, kiểm tra tương đương hoặc quan sát phù hợp ở production. Một bản policy v4 không chứng minh mọi người dùng đã được hiển thị đúng nội dung đó; cần có thông tin giao diện, phiên bản, ngôn ngữ và phạm vi.

### 10.2. Liên kết với DPIA/PIA

Một DPIA có thể yêu cầu “vị trí chính xác không rời khỏi thiết bị trong tính năng gợi ý địa chỉ”. Bằng chứng tương ứng có thể là network test ở các bản app được hỗ trợ, mã cấu hình SDK, kiến trúc xử lý cục bộ và kết quả kiểm tra log. Nếu bản release mới chuyển việc gợi ý địa chỉ sang vendor, việc xử lý thay đổi **cần đánh giá lại** dù bản DPIA trước đó đã được ký duyệt.

### 10.3. Liên kết với yêu cầu của chủ thể dữ liệu

Đối với quy trình truy cập/xóa/hạn chế dữ liệu, bằng chứng phải phân biệt:

- Phiên bản quy trình xử lý yêu cầu.
- Phiên bản API và danh mục kho dữ liệu.
- Những nơi có dữ liệu tại thời điểm nhận yêu cầu.
- Trạng thái xử lý tại nội bộ, nhà cung cấp và các bản sao áp dụng.
- Trường hợp ngoại lệ có nghĩa vụ lưu giữ và người phê duyệt.

Tránh đưa thông tin định danh của người yêu cầu vào tệp audit phổ thông; dùng mã tham chiếu kiểm soát truy cập và không đưa nội dung yêu cầu nhạy cảm lên dashboard rộng quyền.

## 11. Khi nào bằng chứng cũ không còn đủ?

Bằng chứng có thể đã được thu đúng phương pháp và vẫn nguyên vẹn, nhưng **không còn đại diện cho trạng thái mới**. Cần có cơ chế đánh giá tính hiện hành dựa trên thay đổi.

| Loại thay đổi | Vì sao ảnh hưởng bằng chứng? | Hành động khuyến nghị |
| --- | --- | --- |
| **Thêm SDK/tag/collector** | Có thêm nguồn và bên nhận dữ liệu | Cập nhật inventory, DPIA nếu cần, kiểm thử network/consent lại. |
| **Nâng phiên bản SDK** | Default capture, endpoint và cách xử lý có thể đổi | So sánh release/config, thực hiện regression test theo phạm vi thay đổi. |
| **Thay đổi CMP/purpose catalog** | Nội dung lựa chọn và điều kiện kích hoạt tracker đổi | Test trạng thái chưa có lựa chọn, từ chối, đồng ý từng nhóm và rút lại. |
| **Thay đổi notice hoặc thời điểm hiệu lực** | Claim minh bạch phải gắn với nội dung cụ thể người dùng nhìn thấy | Lưu bản notice và mốc hiệu lực; kiểm tra UI hiển thị đúng phiên bản. |
| **Thêm dữ liệu nhạy cảm** | Mức rủi ro và phạm vi kiểm soát tăng | Cập nhật phân loại, quyền, logging và đánh giá tác động. |
| **Đổi cấu hình từ xa** | Không cần deploy code để đổi hành vi | Lưu config revision và thời điểm thực có hiệu lực, chạy test cần thiết. |
| **Thêm nhà thầu phụ/địa bàn xử lý** | Bên nhận/phạm vi chuyển dữ liệu thay đổi | Rà soát thỏa thuận, nghĩa vụ và bằng chứng nhà cung cấp. |
| **Đổi retention hoặc backup** | Khả năng xóa/sao lưu thực tế thay đổi | Test TTL/xóa/khôi phục và cập nhật chính sách. |
| **Sửa luồng DSAR** | Dữ liệu có thể bị bỏ sót hoặc xử lý sai phạm vi | Chạy test yêu cầu tổng thể và đồng bộ nhà cung cấp. |
| **Sự cố phát hiện thiếu kiểm soát** | Giả định cũ có thể bị bác bỏ | Liên kết finding, đánh dấu bằng chứng/claim cần rà soát. |

### 11.1. Các trạng thái evidence hữu ích

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `draft` | Mới thu, chưa review | Không dùng để kết luận audit cuối cùng. |
| `under_review` | Đang kiểm tra tính phù hợp, nguồn gốc | Ghi người review, yêu cầu bổ sung. |
| `accepted_for_scope` | Được chấp nhận cho phạm vi và phiên bản cụ thể | Có thể dẫn chiếu với claim đúng phạm vi. |
| `superseded` | Đã có revision mới thay cho trạng thái hiện hành | Giữ cho lịch sử; không dùng thay bản mới khi kiểm tra hiện tại. |
| `stale_needs_revalidation` | Có thay đổi ảnh hưởng hoặc hết chu kỳ xác minh | Không coi là pass hiện tại; yêu cầu đánh giá lại. |
| `invalidated` | Bằng chứng có lỗi hoặc bị bác bỏ | Nêu lý do; tìm và sửa các kết luận đã dựa vào nó. |
| `retained_for_history` | Chỉ giữ để chứng minh kỳ trước | Duy trì đúng thời hạn, quyền truy cập và phạm vi. |

**Trạng thái bằng chứng không phải trạng thái tuân thủ.** `accepted_for_scope` chỉ cho thấy một hiện vật được chấp nhận để hỗ trợ claim đã mô tả, không có nghĩa mọi kiểm soát của hệ thống đã đáp ứng yêu cầu.

### 11.2. Quy tắc hết hiệu lực theo thay đổi và thời gian

Hai cơ chế có thể cùng tồn tại:

1. **Theo sự kiện thay đổi:** Khi có release/config/vendor/purpose thay đổi ảnh hưởng claim, đánh dấu bằng chứng liên quan cần review ngay.
2. **Theo chu kỳ:** Với kiểm soát có trạng thái động, yêu cầu kiểm tra định kỳ dựa trên rủi ro và chính sách, ngay cả khi chưa có change ticket.

Không đặt một hạn dùng chung như “mọi audit evidence có giá trị 12 tháng”. Chu kỳ phụ thuộc tính biến động của kiểm soát, tác động tiềm ẩn, pháp luật, hợp đồng và khả năng giám sát.

## 12. Cách tái dựng bằng chứng “as-of” khi kiểm toán sự cố

Giả sử một yêu cầu kiểm toán đặt ra: “Hệ thống có thực thi lựa chọn từ chối quảng cáo của người dùng trong khoảng 10–15/11 không?”

Một quy trình đáng tin cậy:

1. **Xác định khoảng thời gian và đối tượng:** App, miền, tenant, nhóm người dùng, thị trường, tính năng.
2. **Đối chiếu lịch sử triển khai:** Build code, tag container, feature flags, rule engine và SDK version từng thời kỳ.
3. **Xác định policy/notice/consent scope:** Người dùng được trình bày thông báo nào và hệ thống hiểu lựa chọn ở mỗi phiên bản thế nào.
4. **Lấy evidence phù hợp từng tổ hợp phiên bản:** Test result, config snapshot, log kỹ thuật và chứng cứ vendor liên quan.
5. **Kiểm tra thời gian ghi nhận và phạm vi:** Có bằng chứng được tạo sau sự cố không? Nếu có, nó kiểm chứng được quá khứ bằng phương pháp nào?
6. **Đánh giá khoảng trống:** Giai đoạn nào chưa có test hoặc không có dấu vết đủ tin cậy?
7. **Ghi kết luận theo mức chắc chắn:** Đã xác minh, có dấu hiệu, chưa xác minh; không suy từ kết quả bản mới sang quá khứ.
8. **Đề xuất hành động:** Bổ sung kiểm soát versioning, giám sát chuyển cấu hình, rà soát nghĩa vụ sự cố nếu phát hiện vi phạm.

### 12.1. Ví dụ đối chiếu kết quả

| Khoảng giả định | Trạng thái hệ thống | Bằng chứng sẵn có | Kết luận phù hợp |
| --- | --- | --- | --- |
| 02–09/11 | App A, CMP v2, SDK 3.0 | T-01 pass, deployment history khớp | Có căn cứ hỗ trợ claim trong kịch bản/phạm vi đã test. |
| 10–12/11 | Config thay đổi tự động | Chỉ có screenshot thủ công, không có E2E test | **Chưa đủ bằng chứng** để kết luận như giai đoạn trước. |
| 13–14/11 | Config đã được ghi nhận | T-02 fail, network cho thấy request ngoài phạm vi | Có bằng chứng kiểm soát không đạt; cần điều tra và khắc phục. |
| Từ 15/11 | Config v4, SDK 3.1 | T-03 pass, deploy history và config khớp | Có căn cứ cho giai đoạn mới; không xóa được finding kỳ trước. |

Một hệ thống GRC thuận tiện là hệ thống hỗ trợ truy vấn như vậy mà **không phải dùng bản ghi “mới nhất” cho mọi kỳ**.

## 13. Quản lý quyền truy cập và dữ liệu cá nhân trong bằng chứng

Tệp kiểm toán không tự được miễn các nguyên tắc bảo vệ quyền riêng tư. Trong bằng chứng có thể có URL chứa email, ảnh màn hình lộ hồ sơ học sinh, response chứa địa chỉ hoặc log chứa token. Việc giữ tất cả những thứ này vì “audit trail” tạo thêm rủi ro.

### 13.1. Phân loại bằng chứng

| Loại | Nội dung thường gặp | Hướng kiểm soát |
| --- | --- | --- |
| **Metadata ít nhạy cảm** | Mã test, build, checksum, trạng thái pass | Giới hạn chỉnh sửa; có thể cho nhóm auditor rộng hơn xem theo nhu cầu. |
| **Thông tin cấu hình nội bộ** | IAM, topology, endpoint, policy | Phân quyền, tránh tiết lộ thông tin có thể bị lợi dụng để tấn công. |
| **Bằng chứng có định danh cá nhân** | Mã người dùng, request trace, hồ sơ hỗ trợ | Giảm trường, giả danh khi phù hợp, quyền truy cập hạn chế. |
| **Bằng chứng đặc biệt nhạy cảm** | Sức khỏe, sinh trắc, giấy tờ, thông tin trẻ em | Ưu tiên không thu bản thô; nếu bắt buộc giữ, tách kho, hạn chế nghiêm ngặt và theo retention. |
| **Secret hoặc credential** | API token, mật khẩu, khóa riêng vô tình xuất hiện | Không đưa vào evidence; xử lý như sự cố lộ bí mật khi phát hiện. |

### 13.2. Redaction phải kiểm chứng được

Che bằng hình chữ nhật trên một ảnh có thể không xóa dữ liệu khỏi metadata, lớp PDF, text có thể copy hoặc file gốc đính kèm. Cần chọn công cụ redaction phù hợp và **xác minh đầu ra** theo loại tệp. Không giữ bản gốc dễ truy cập ở cùng thư mục được chia sẻ.

Với kết quả kiểm thử, cách tốt hơn thường là **tạo báo cáo sạch ngay từ nguồn** bằng mã test, loại dữ liệu và số liệu tổng hợp, thay vì thu toàn bộ payload rồi che sau.

### 13.3. Retention và quyền chủ thể đối với evidence

Bằng chứng có thể cần được giữ để đáp ứng trách nhiệm giải trình, nghĩa vụ luật/hợp đồng hoặc phục vụ xử lý sự cố. Tuy nhiên, phải có:

- Mục đích và thời hạn lưu cho từng loại evidence.
- Kiểm soát người truy cập và hành động xuất/sao chép.
- Quy trình xử lý yêu cầu truy cập, sửa, xóa/hạn chế khi đủ điều kiện; xem xét nghĩa vụ bảo toàn chứng cứ.
- Lịch xóa phiên bản, bản export, backup và dữ liệu ở bên xử lý theo quy định.
- Cách giữ metadata/ghi nhận tối thiểu khi bản gốc cần được xóa hoặc làm sạch hợp lệ.

**Không giả định “audit evidence phải giữ mãi”.** Nếu ràng buộc lưu trữ bất biến xung đột với yêu cầu xóa hợp lệ, thiết kế cần được xem xét trước, có chính sách retention phù hợp và phương án lưu bằng chứng ít dữ liệu hơn. Không nên bật chế độ bất biến vô thời hạn trên kho chứa PII thô chỉ vì tiện.

## 14. Cơ chế lấy bằng chứng tự động và kiểm soát thay đổi

Thu bằng chứng tự động giúp giảm lỗi thủ công nhưng có nguy cơ thu thập quá mức, thiếu ngữ cảnh hoặc tạo báo cáo sai nếu pipeline không đáng tin.

### 14.1. Luồng gợi ý

```mermaid
flowchart TD
    A[Thay đổi code, config, policy hoặc vendor] --> B[Phân tích claim/control bị ảnh hưởng]
    B --> C[Chạy kiểm thử tương ứng]
    C --> D[Xuất artifact đã làm sạch]
    D --> E[Tính hash + ghi provenance]
    E --> F[Lưu bản revision được bảo vệ]
    F --> G[Reviewer kiểm tra phạm vi và kết quả]
    G --> H{Đủ bằng chứng?}
    H -->|Có| I[Chấp nhận cho scope và version cụ thể]
    H -->|Không| J[Finding / yêu cầu bổ sung]
    I --> K[Liên kết audit cycle và lịch sử]
    J --> C
```

### 14.2. Các guardrails thiết thực

- Không cho phép pipeline ghi đè byte của bản evidence đã được chấp nhận; dùng revision mới.
- Chỉ cấp quyền ghi cho dịch vụ thu bằng chứng với phạm vi giới hạn.
- Không để token CI/CD hoặc dữ liệu khách hàng thật bị đưa vào artifact/log.
- Có kiểm tra schema metadata, định dạng timestamp, ID phiên bản và đối chiếu deploy history.
- Gắn trạng thái `inconclusive` khi test bị skip, timeout hoặc môi trường không tương ứng; không tự đổi thành pass.
- Có xác minh chữ ký hoặc danh tính nguồn khi nhận artifact từ nhà cung cấp/CI.
- Có cơ chế phát hiện mất bằng chứng hoặc khoảng thời gian cấu hình không có coverage.
- Ràng buộc quyết định audit với revision evidence cụ thể, không tham chiếu URL `latest` duy nhất.

## 15. Ví dụ code: tạo manifest và kiểm tra toàn vẹn

Đoạn TypeScript sau minh họa việc băm byte của một hiện vật kiểm thử, rồi tạo manifest có phiên bản và nguồn. Ví dụ **không thực thi trong bài học**, không đại diện cho kho chứng cứ tuân thủ hoàn chỉnh.

```ts
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";

type EvidenceManifest = {
  evidenceId: string;
  revisionId: string;
  claimId: string;
  releaseId: string;
  configVersion: string;
  capturedAt: string;
  collectedAt: string;
  hashAlgorithm: "SHA-256";
  contentSha256: string;
  source: string;
  environment: string;
  result: "pass" | "fail" | "inconclusive";
  limitations: string[];
};

function sha256(bytes: Uint8Array): string {
  return createHash("sha256").update(bytes).digest("hex");
}

async function buildManifest(
  filePath: string,
  metadata: Omit<EvidenceManifest, "hashAlgorithm" | "contentSha256">
): Promise<EvidenceManifest> {
  const bytes = await readFile(filePath);
  return {
    ...metadata,
    hashAlgorithm: "SHA-256",
    contentSha256: sha256(bytes)
  };
}

async function verifyArtifact(
  filePath: string,
  manifest: EvidenceManifest
): Promise<boolean> {
  const current = await readFile(filePath);
  return sha256(current) === manifest.contentSha256;
}

// Trong hệ thống thật: manifest và artifact được lưu bằng cơ chế có quyền
// hạn chế, gắn audit trail, chứng thực nguồn và versioning.
// Không tự tin vào metadata do client bất kỳ khai báo.
```

### 15.1. Vì sao code chưa đủ?

- `readFile()` chỉ đọc byte hiện tại; không xác minh người tạo hoặc thời điểm tạo.
- Nếu kẻ có quyền sửa cả artifact lẫn manifest, hash vẫn có thể khớp.
- `capturedAt` cần nguồn thời gian đáng tin và có thể khác `collectedAt`.
- Manifest cần được gắn với bản release/config/claim thật, không nhận chuỗi từ client mà không xác thực.
- Cần kiểm soát đồng thời cập nhật, chính sách retention, lịch sử sửa đổi và phân quyền truy cập.

Để có mức bảo đảm cao hơn, có thể dùng chữ ký có quản lý khóa, thời gian đáng tin hoặc đối chiếu với log triển khai độc lập theo nhu cầu; mỗi cơ chế vẫn cần kiểm thử rủi ro của chính nó.

### 15.2. Ví dụ kiểm tra phát hiện thay đổi

```ts
import { strict as assert } from "node:assert";
import { createHash } from "node:crypto";

function digest(value: string): string {
  return createHash("sha256").update(value, "utf8").digest("hex");
}

const original = "test_id=CONSENT-01;result=pass;config=r17";
const altered = "test_id=CONSENT-01;result=pass;config=r18";

assert.notEqual(digest(original), digest(altered));
```

Đây là **test khái niệm cho tính toàn vẹn**, không phải test chứng minh consent hoạt động. Một bản test pass giả mạo vẫn có thể có hash hoàn toàn chính xác; vì vậy phải phân biệt **đúng byte** với **đúng nội dung và phạm vi đánh giá**.

## 16. Phát hiện khoảng trống bằng chứng và xử lý finding

Chương trình audit nên có cách kiểm tra không chỉ bằng chứng hiện có, mà cả **những đoạn thời gian, phiên bản hoặc mục đích không có bằng chứng tương ứng**.

### 16.1. Ví dụ “coverage matrix”

| Kiểm soát | Build/config được kiểm chứng | Môi trường | Bằng chứng | Trạng thái |
| --- | --- | --- | --- | --- |
| Chặn quảng cáo trước consent | App 5.1 / CMP r15 | Staging + xác nhận deploy | EVD-01-R03 | Accepted cho scope đã xác định |
| Chặn quảng cáo trước consent | App 5.2 / CMP r17 | Staging | EVD-01-R04 | Accepted cho staging, chưa đủ bằng chứng production |
| Chặn quảng cáo trước consent | App 5.2 / CMP r18 | Production | Chưa có test | **Coverage gap** |
| Xóa dữ liệu khỏi vendor | API v2 / DPA rev7 | Sandbox | EVD-DSAR-R02 | Cần bổ sung vendor assurance |
| Retention job | Job v11 / config v8 | Production | EVD-RET-R06 | Stale sau thay config TTL |

Không có bằng chứng không tự chứng minh kiểm soát thất bại; nhưng **không được đánh dấu đã xác minh**. Khi phát hiện khoảng trống, cần quyết định mức ưu tiên dựa trên dữ liệu, rủi ro, phạm vi và nghĩa vụ, rồi thu bằng chứng mới hoặc xác minh bằng phương pháp phù hợp.

### 16.2. Finding và hành động khắc phục

Một finding tốt nêu:

1. Claim/control và yêu cầu nào bị ảnh hưởng.
2. Phiên bản và thời gian nào chưa được chứng minh hoặc kiểm soát đã thất bại.
3. Bằng chứng nào ủng hộ phát hiện và giới hạn của bằng chứng.
4. Rủi ro đối với người dùng, đặc biệt khi có dữ liệu nhạy cảm hoặc trẻ em.
5. Người chịu trách nhiệm, hành động, điều kiện đóng và lịch tái kiểm tra.
6. Khi nào cần chuyển đầu mối privacy/security/pháp lý hoặc đánh giá sự cố dữ liệu.

**Đóng ticket không đồng nghĩa đóng finding.** Phải có bằng chứng kiểm thử hoặc xác nhận khắc phục ở phiên bản và môi trường mục tiêu.

## 17. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Chủ sở hữu kiểm soát** | Xác định claim và điều kiện đạt, bảo đảm kiểm soát được triển khai, rà soát khi thay đổi. |
| **Kỹ thuật/QA** | Tạo test, thu hiện vật đúng phiên bản, ghi môi trường, hạn chế và cách tái lập. |
| **Security** | Kiểm tra integrity/provenance, quyền truy cập, logging và rủi ro lạm dụng kho bằng chứng. |
| **Privacy/DPO hoặc đầu mối bảo vệ dữ liệu** | Đánh giá tính phù hợp của claim, phạm vi xử lý, rủi ro đối với cá nhân, yêu cầu minh bạch và quyền chủ thể. |
| **Pháp lý/tuân thủ** | Xác định nghĩa vụ áp dụng, thời hạn lưu/chuyển giao chứng cứ và yêu cầu chứng minh theo khung pháp lý liên quan. |
| **Chủ sở hữu chính sách** | Cập nhật version/hiệu lực của notice, retention, purpose và quy trình xử lý dữ liệu. |
| **Đối tác/nhà cung cấp** | Cung cấp bằng chứng về cấu hình, khu vực, lưu giữ, xóa và thay đổi theo thỏa thuận. |
| **Kiểm toán viên/reviewer** | Đánh giá độ tin cậy, phạm vi bằng chứng, khoảng trống và việc liên kết với kết luận. |
| **Người phê duyệt có thẩm quyền** | Chấp nhận biện pháp/đánh giá trong phạm vi được giao, xử lý rủi ro còn lại và yêu cầu khắc phục. |

### 17.1. Phân tách nhiệm vụ

Với kiểm soát có rủi ro cao, nên hạn chế việc một cá nhân vừa tự tạo test, sửa artifact, gắn trạng thái “pass” và phê duyệt kết luận mà không có dấu vết review độc lập. Mục tiêu không phải tạo thủ tục rườm rà, mà bảo đảm **người thu, người phê duyệt và người sử dụng bằng chứng có trách nhiệm rõ ràng**.

## 18. Kiểm thử hệ thống theo dõi bằng chứng theo phiên bản

Bản thân kho evidence cũng là hệ thống cần kiểm thử. Các tình huống dưới đây có thể đưa vào bộ kiểm thử nền tảng GRC hoặc quy trình audit nội bộ.

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| EV-01 | Ghi một hiện vật lần đầu | Tạo Evidence ID, revision, nguồn, timestamp, hash, scope và quyền truy cập. |
| EV-02 | Tải lên byte mới cùng Evidence ID | Tạo revision mới, không ghi đè revision cũ. |
| EV-03 | Sửa một byte của artifact sau khi đã ghi nhận | Kiểm tra integrity phát hiện hash không khớp. |
| EV-04 | Sửa metadata với quyền không đủ | Bị từ chối; ghi audit event phù hợp. |
| EV-05 | Reviewer bác bỏ một revision | Giữ lịch sử bản cũ, lý do invalidation và claim bị ảnh hưởng. |
| EV-06 | Release/config thay đổi ảnh hưởng control | Bằng chứng liên quan bị đánh dấu cần đánh giá lại, không tự coi pass. |
| EV-07 | Truy vấn as-of vào thời điểm trước khi đổi config | Trả về version và evidence phù hợp thời điểm đó, không chỉ bản mới nhất. |
| EV-08 | Test staging được dùng cho claim production | Hệ thống cảnh báo hoặc yêu cầu minh chứng tương ứng. |
| EV-09 | Test bị skip/timeout | Kết quả là inconclusive/failed theo tiêu chí, không tự động pass. |
| EV-10 | Capture có email/token giả | Pipeline redaction/allowlist ngăn dữ liệu ngoài phạm vi trong báo cáo. |
| EV-11 | Evidence đến kỳ hết hạn lưu | Tuân thủ quy tắc xóa/hạn chế và yêu cầu giữ hợp lệ, ghi kết quả xử lý. |
| EV-12 | Người dùng yêu cầu xóa dữ liệu có trong evidence | Chuyển quy trình privacy/pháp lý, xác định bản gốc, bản sao và ngoại lệ áp dụng. |
| EV-13 | Đổi nhà cung cấp/SDK | Liên kết vendor version, xác định evidence nào stale. |
| EV-14 | Khôi phục backup | Không làm mất revision history hoặc tái công khai tệp nhạy cảm ngoài quyền. |
| EV-15 | Reviewer mở evidence cũ sau bản sửa | Giao diện thể hiện trạng thái superseded/invalidated cùng nguyên nhân. |
| EV-16 | Báo cáo audit dẫn chiếu evidence | Tham chiếu cố định đến revision đã được review, không tới URL latest có thể đổi. |

### 18.1. Đo chất lượng evidence tracking

Một số chỉ số nội bộ hữu ích:

- Tỷ lệ claim trọng yếu có ít nhất một bằng chứng **đúng phiên bản, đúng phạm vi, đã review**.
- Số đoạn thời gian hoặc môi trường production có khoảng trống kiểm chứng.
- Thời gian từ khi thay đổi có ảnh hưởng đến lúc bằng chứng được đánh giá lại.
- Tỷ lệ bản evidence thiếu metadata nguồn, thời điểm, build hoặc cấu hình.
- Số revision không khớp hash hoặc không thể truy xuất.
- Số trường hợp bằng chứng chứa dữ liệu cá nhân/secret ngoài mục đích.
- Tỷ lệ finding được đóng bằng bằng chứng đã xác minh sau khắc phục.

Không nên chạy analytics theo dõi hành vi cá nhân của kiểm toán viên quá mức chỉ để tính KPI. Ưu tiên metadata tổng hợp và nhật ký truy cập cần thiết với quyền và retention phù hợp.

## 19. Tình huống thực hành: thay đổi SDK nhưng audit vẫn “đạt”

Một ứng dụng đặt lịch khám sử dụng SDK analytics và công cụ quản lý consent. Đầu tháng, bộ kiểm thử bản ứng dụng 4.8 xác nhận không có event analytics được gửi trước khi người dùng đồng ý. Bằng chứng là ảnh màn hình test report với nhãn “PASS”, nhưng không ghi SDK version, môi trường hoặc cấu hình CMP.

Ngày 10, đội phát triển nâng SDK và bật remote configuration để đo hiệu năng ứng dụng. Ngày 13, người dùng phản ánh có request đến miền analytics khi chưa chấp thuận. Ngày 15, đội phát triển tắt cấu hình mới và chạy test lại thành công. Đến cuối tháng, dashboard audit chỉ hiển thị **kết quả mới nhất: PASS**.

**Yêu cầu:**

1. Xác định ít nhất sáu thông tin/version còn thiếu trong bằng chứng đầu tháng.
2. Giải thích vì sao dashboard “PASS” cuối tháng không chứng minh toàn bộ tháng đạt.
3. Vẽ chuỗi bằng chứng cần thu để đánh giá giai đoạn trước, trong và sau thay đổi.
4. Đề xuất mô hình metadata, trạng thái revision và finding phù hợp.
5. Nêu cách bảo vệ dữ liệu bệnh nhân nếu network capture hoặc test report vô tình chứa URL/hồ sơ nhạy cảm.

### Hướng giải tham khảo

**(1) Metadata thiếu:** Build ID và commit; SDK version; CMP purpose/rule version; remote config revision; môi trường/tenant; thời điểm test; kịch bản/trạng thái người dùng; endpoint được giám sát; nguồn bằng chứng; giới hạn của phép kiểm thử; reviewer và artifact hash.

**(2) Kết luận theo thời gian:** Test trước thay đổi chỉ hỗ trợ trạng thái cũ. Giai đoạn từ 10–15 có thay đổi hành vi và tín hiệu request ngoài kỳ vọng; phải đánh giá dựa trên chứng cứ giai đoạn đó, không dùng test đã pass ngày 15 để thay thế. Nếu không có đủ dữ kiện từng giờ/ngày, ghi rõ khoảng chưa xác minh.

**(3) Chuỗi version:** Gắn notice/purpose version → CMP rules → app build + SDK + remote config → deploy history → network/test run → evidence revision → audit claim. Với giai đoạn 10–15, cần đối chiếu thời gian bật cấu hình, request quan sát, quyền xử lý có liên quan và việc khắc phục.

**(4) Trạng thái:** Bằng chứng đầu tháng có thể là `accepted_for_scope` nếu bổ sung/kiểm chứng được phạm vi; khi remote config đổi, đánh dấu cần tái xác minh cho trạng thái mới. Test ngày 13 nếu cho thấy thất bại phải lưu là evidence `fail`, mở finding/đánh giá sự cố nếu có căn cứ; test ngày 15 là revision/sự kiện mới cho bản đã sửa. Audit dẫn chiếu revision cố định, không chỉ link `latest`.

**(5) An toàn dữ liệu:** Dùng tài khoản và dữ liệu giả để kiểm thử; chỉ lưu metadata/endpoint và payload đã làm sạch. Không upload URL có thông tin bệnh án, token hoặc screenshot hồ sơ thật vào ticket. Nếu bằng chứng gốc chứa dữ liệu thật, giới hạn truy cập ngay, áp dụng quy trình redaction/bảo toàn phù hợp và đánh giá sự cố theo nghĩa vụ áp dụng.

## 20. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng một thư mục `latest-evidence` cho mọi audit | Kết luận kỳ trước bị ghi đè, không thể tái dựng | Lưu revision và tham chiếu bất biến theo kỳ/scope. |
| Chỉ lưu Git commit | Không biết remote config, tag, SDK, policy hoặc tenant | Ghi đầy đủ ma trận phiên bản thực thi. |
| Chỉ lưu ngày upload | Nhầm lúc ghi nhận với lúc kiểm soát có hiệu lực | Phân tách captured, recorded, valid_from/to, deployment time. |
| Có SHA-256 thì coi chứng cứ đáng tin tuyệt đối | Hash không chứng minh nội dung thật hoặc nguồn gốc | Kết hợp provenance, nguồn độc lập, review và bảo vệ tham chiếu. |
| Chụp ảnh staging và tuyên bố production tuân thủ | Sai phạm vi | Ghi rõ môi trường và liên kết với deploy/kiểm thử sản xuất phù hợp. |
| Tất cả test đều ghi “PASS” dù có test bị skip | Tạo cảm giác an toàn giả | Có trạng thái fail/inconclusive/blocked, ghi coverage. |
| Policy đổi nhưng vẫn dùng bằng chứng theo policy cũ | Không chứng minh người dùng được thông báo và lựa chọn đúng | Liên kết notice/purpose version và đánh giá lại. |
| Tệp bằng chứng sửa trực tiếp mà giữ nguyên ID | Mất lịch sử và khả năng xác định người đã xem bản nào | Tạo revision mới, lưu lý do supersede. |
| Đánh dấu bằng chứng cũ là “vô dụng” và xóa ngay | Mất khả năng điều tra kỳ trước | Quản lý retained_for_history theo retention, trừ nghĩa vụ xóa phù hợp. |
| Giữ mọi screenshot có dữ liệu thật vì lý do audit | Tạo kho dữ liệu nhạy cảm mới | Thu bản sạch, phân quyền, hạn lưu và xử lý DSAR khi áp dụng. |
| Chỉ kiểm tra tính đúng của file mà không test luồng thực | Không chứng minh kiểm soát privacy hoạt động | Kết hợp thiết kế, runtime và kiểm thử thực tế. |
| Finding được đóng sau merge code | Chưa biết fix có chạy và khắc phục ở nơi bị ảnh hưởng | Đòi bằng chứng deploy, regression test và review theo scope. |

## 21. Checklist triển khai theo dõi bằng chứng theo phiên bản

- [ ] Xác định từng yêu cầu, kiểm soát và claim có thể kiểm chứng, không dùng nhận xét “hệ thống bảo mật tốt” chung chung.
- [ ] Có danh mục bằng chứng hỗ trợ minh bạch, consent, dữ liệu tối thiểu, quyền truy cập, mã hóa, chia sẻ, retention, xóa và quyền chủ thể.
- [ ] Tách Evidence ID ổn định với revision ID bất biến của từng hiện vật.
- [ ] Lưu nguồn gốc, người/tiến trình thu thập, thời điểm, môi trường, tenant, phạm vi và phương pháp test.
- [ ] Gắn đúng build/commit, runtime config, SDK/vendor, policy/notice và phiên bản quy tắc xử lý.
- [ ] Phân biệt thời gian hiệu lực, thời gian quan sát và thời gian nhập vào kho.
- [ ] Có khả năng truy vấn as-of, không mặc định dùng version mới nhất cho kỳ quá khứ.
- [ ] Dùng SHA-256 hoặc cơ chế integrity thích hợp, bảo vệ tham chiếu và quyền sửa/xóa.
- [ ] Có quy trình thu thập và rà soát độc lập phù hợp rủi ro; kết quả pass/fail/inconclusive rõ ràng.
- [ ] Mỗi bằng chứng có giới hạn và claim/scope rõ, không kết luận rộng hơn test thực hiện.
- [ ] Thay đổi code, config, purpose, SDK, vendor hoặc retention kích hoạt đánh giá stale/revalidate.
- [ ] Lưu dấu vết superseded/invalidated và những kết luận/finding bị ảnh hưởng.
- [ ] Có retention và phân quyền cho evidence; không tự giữ dữ liệu cá nhân thật vô thời hạn.
- [ ] Test capture/redaction để không lộ token, ảnh hồ sơ, dữ liệu trẻ em, sức khỏe và thông tin riêng tư trong báo cáo.
- [ ] Có kiểm thử kho bằng chứng: version history, hash mismatch, truy cập trái phép, restore, review status và as-of query.
- [ ] Có coverage matrix để phát hiện khoảng trống theo kỳ, phiên bản và môi trường.
- [ ] Có bằng chứng khắc phục gắn với phiên bản và môi trường thực tế trước khi đóng finding.
- [ ] Có quy trình phối hợp privacy, pháp lý, kỹ thuật, security, kiểm toán và nhà cung cấp.
- [ ] Có điều kiện xem lại liên kết DPIA/PIA, chính sách người dùng và lưu đồ dữ liệu khi mục đích hoặc hệ thống thay đổi.

## 22. Ghi nhớ

**Theo dõi bằng chứng theo phiên bản không chỉ là lưu file có số phiên bản.** Đó là khả năng chứng minh một yêu cầu quyền riêng tư đã được kiểm chứng **trên hệ thống nào, với cấu hình và chính sách nào, trong phạm vi và thời gian nào, bằng phương pháp và nguồn nào**. Mỗi bản ghi cần provenance, phạm vi, trạng thái review, kiểm tra toàn vẹn và mối liên hệ với claim/kiểm soát. Bằng chứng cũ có thể không còn phù hợp cho bản phát hành mới nhưng vẫn quan trọng để đánh giá quá khứ; bằng chứng mới không được tự xóa lỗi của giai đoạn cũ. Đồng thời, kho audit cũng phải tuân thủ nguyên tắc **tối thiểu hóa dữ liệu, giới hạn mục đích, kiểm soát truy cập, lưu giữ và xóa**. Khi được tích hợp vào thay đổi sản phẩm, DPIA/PIA, kiểm thử và xử lý sự cố, evidence versioning giúp Privacy by Design trở thành **quy trình có thể kiểm chứng và giải trình**, thay vì chỉ là cam kết trên tài liệu.
