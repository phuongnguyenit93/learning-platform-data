# Theo dõi thay đổi cài đặt có thể làm mất hiệu lực biện pháp bảo vệ

Trong module **DEVSECOPS_PIPELINE_SECURITY**, bảo vệ mã nguồn không kết thúc khi repository đã bật branch protection, yêu cầu review hoặc quét bảo mật. Những cài đặt này có thể bị thay đổi, bị tắt, bị nới lỏng hoặc bị vô hiệu hóa gián tiếp bởi quyền bypass, token, ứng dụng tích hợp và thay đổi cấu hình workflow. Một thay đổi nhỏ trong control plane của hệ thống quản lý mã có thể khiến nhiều lớp bảo vệ đã đầu tư trước đó không còn tác dụng.

Vì vậy, tổ chức cần theo dõi liên tục cấu hình bảo vệ của repository và tổ chức sở hữu repository. Mục tiêu là phát hiện thay đổi trái phép hoặc ngoài dự kiến, xác định chính xác biện pháp nào bị ảnh hưởng, đánh giá các commit và bản phát hành trong khoảng thời gian rủi ro, rồi khôi phục trạng thái an toàn với bằng chứng kiểm toán đầy đủ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện các cài đặt có thể làm suy yếu bảo vệ mã nguồn và pipeline CI/CD.
- Thiết lập cấu hình chuẩn (baseline) và theo dõi thay đổi bằng audit log, sự kiện quản trị và đối chiếu cấu hình định kỳ.
- Phân biệt thay đổi được phê duyệt với thay đổi bất thường, kể cả trường hợp thay đổi có vẻ hợp lệ nhưng làm mất một security gate.
- Thiết kế cảnh báo có ngữ cảnh, lưu bằng chứng độc lập và quy trình phản ứng khi cài đặt bảo vệ bị tắt hoặc nới lỏng.
- Kiểm tra định kỳ khả năng phát hiện, khôi phục và truy vết các thay đổi ảnh hưởng đến tính toàn vẹn của mã nguồn.

## 1. Vì sao phải giám sát cài đặt bảo vệ

Các biện pháp bảo vệ repository thường được cấu hình ở nhiều lớp: cấp tổ chức, repository, nhánh hoặc tag, ứng dụng tích hợp, danh tính người dùng và môi trường triển khai. Một lớp có thể bị vô hiệu hóa bởi thay đổi ở lớp khác. Ví dụ, repository vẫn bật yêu cầu review nhưng một nhóm người dùng mới được cấp quyền bypass; status check vẫn hiển thị trong giao diện nhưng rule yêu cầu check đã bị xóa; workflow vẫn chạy nhưng token mặc định được nâng từ quyền đọc lên quyền ghi.

Rủi ro không chỉ đến từ kẻ tấn công. Cấu hình có thể thay đổi do thao tác nhầm, migration giữa các nền tảng, template cũ được áp dụng lại, tự động hóa có lỗi hoặc thay đổi khẩn cấp không được hoàn nguyên. Nếu chỉ kiểm tra một lần khi thiết lập repository, tổ chức sẽ không biết thời điểm biện pháp bảo vệ mất hiệu lực.

Hãy xem cấu hình bảo vệ như một tài sản bảo mật có vòng đời riêng:

1. **Định nghĩa:** xác định trạng thái mong muốn và ai có quyền thay đổi.
2. **Áp dụng:** triển khai cấu hình qua quy trình được review và có thể truy vết.
3. **Quan sát:** thu thập sự kiện quản trị và trạng thái cấu hình thực tế.
4. **Đối chiếu:** so sánh trạng thái thực tế với baseline đã phê duyệt.
5. **Phản ứng:** xác minh, cô lập ảnh hưởng, khôi phục và đánh giá các hoạt động diễn ra trong thời gian cấu hình yếu.

Điểm quan trọng là theo dõi cả **sự kiện thay đổi** lẫn **trạng thái sau thay đổi**. Audit log cho biết một hành động quản trị đã xảy ra; đối chiếu cấu hình giúp phát hiện trạng thái cuối cùng có còn đáp ứng chính sách hay không. Hai nguồn này bổ sung cho nhau.

## 2. Những cài đặt có thể làm mất hiệu lực bảo vệ

Danh mục dưới đây là điểm khởi đầu để xác định phạm vi giám sát. Tên tùy chọn cụ thể thay đổi theo GitHub, GitLab, Bitbucket hoặc nền tảng SCM khác; cần ánh xạ từng mục sang cơ chế tương đương của nền tảng đang sử dụng.

| Nhóm cài đặt | Thay đổi cần theo dõi | Biện pháp có thể bị suy yếu |
|---|---|---|
| Bảo vệ nhánh và ruleset | Xóa rule, tắt rule, đổi pattern nhánh, giảm phạm vi áp dụng hoặc thay đổi thứ tự/độ ưu tiên rule | Nhánh chính hoặc nhánh phát hành có thể nhận thay đổi mà không qua quy trình bắt buộc. |
| Review và phê duyệt | Giảm số approval, bỏ yêu cầu review, cho phép người tạo tự duyệt, tắt dismiss approval cũ hoặc bỏ CODEOWNERS review | Thay đổi nhạy cảm có thể được merge mà thiếu đánh giá độc lập. |
| Status check và merge policy | Xóa check bắt buộc, đổi tên check, bỏ yêu cầu nhánh cập nhật, tắt merge queue hoặc cho phép merge khi check chưa đạt | Mã chưa qua test, scan hoặc policy có thể được chấp nhận. |
| Quyền bypass | Thêm actor/team/app vào danh sách bypass, mở rộng quyền admin hoặc cho phép push trực tiếp | Một danh tính có thể bỏ qua review, status check và các rule khác. |
| Quyền repository và tổ chức | Thêm owner, maintainer, team, outside collaborator; đổi vai trò hoặc quyền quản trị | Phạm vi người có thể sửa mã, workflow và cài đặt tăng ngoài dự kiến. |
| CODEOWNERS và quy tắc sở hữu | Sửa tệp CODEOWNERS, đổi đường dẫn hoặc nhóm được chỉ định, bỏ kiểm tra chủ sở hữu | Thay đổi ở workflow, script release hoặc cấu hình bảo mật có thể không còn cần đúng người review. |
| Quyền workflow/CI | Nâng quyền token mặc định, cấp quyền ghi rộng, cho phép workflow từ fork truy cập secret hoặc thay đổi chính sách chạy action | Job xử lý mã chưa tin cậy có thể nhận quyền vượt nhu cầu. |
| Ứng dụng và tích hợp | Cài/gỡ GitHub App hoặc ứng dụng SCM, đổi permission, repository access, webhook, deploy key hoặc OAuth grant | Dịch vụ ngoài có thể đọc, ghi hoặc nhận dữ liệu repository ngoài phạm vi đã duyệt. |
| Secret và credential | Thêm, thay thế hoặc mở rộng phạm vi secret; tạo deploy key/token mới; thay đổi danh tính liên kết | Pipeline có thể truy cập tài nguyên nhạy cảm hoặc credential bị lộ mà không được phát hiện. |
| Kiểm soát bảo mật | Tắt secret scanning, push protection, code scanning, dependency alerts hoặc quy tắc license | Phát hiện hoặc ngăn chặn rủi ro mã và dependency bị giảm. |
| Tag và release | Nới lỏng quy tắc tag, quyền tạo/xóa release hoặc quyền publish package | Artifact có thể được phát hành từ revision chưa được duyệt. |
| Môi trường triển khai | Xóa required reviewer, bỏ hạn chế branch/tag, đổi protection rule hoặc credential của environment | Mã có thể được đưa tới production mà thiếu phê duyệt. |
| Hiển thị và fork | Chuyển repository sang public, bật/tắt fork hoặc đổi chính sách truy cập | Mã và dữ liệu có thể bị lộ hoặc luồng đầu vào bên ngoài thay đổi. |
| Audit và lưu giữ | Giảm retention, tắt stream/export, thu hẹp quyền đọc audit hoặc đổi đích lưu log | Tổ chức mất khả năng phát hiện và điều tra thay đổi quản trị. |

Không phải mọi thay đổi trong bảng đều luôn nguy hiểm. Ví dụ, tăng số lượng reviewer hoặc thu hẹp quyền truy cập có thể làm bảo vệ mạnh hơn. Hệ thống giám sát cần đánh giá thay đổi theo chính sách và trạng thái mục tiêu, không chỉ phát cảnh báo cho mọi sự kiện cấu hình.

## 3. Xây dựng baseline cấu hình được phê duyệt

Baseline là bản mô tả trạng thái bảo vệ mong muốn cho một repository hoặc nhóm repository. Baseline cần đủ cụ thể để máy có thể so sánh, đồng thời có chủ sở hữu chịu trách nhiệm giải thích ngoại lệ.

Một baseline hữu ích nên xác định:

- Repository, nhánh/tag quan trọng và môi trường thuộc phạm vi.
- Ruleset/branch protection phải áp dụng, pattern nhánh và hành vi khi không đáp ứng điều kiện.
- Số lượng approval, yêu cầu CODEOWNERS, cách xử lý approval cũ và quyền bypass được phép.
- Các status check bắt buộc, nguồn cung cấp check và chính sách merge queue nếu sử dụng.
- Danh tính và nhóm được phép quản trị repository, thay đổi ruleset hoặc bypass.
- Quyền mặc định của workflow token, quyền action/app, phạm vi secret và credential.
- Trạng thái các tính năng bảo mật như secret scanning, push protection, code scanning và dependency alerts.
- Ứng dụng tích hợp, webhook, deploy key, OAuth grant và repository access của từng ứng dụng.
- Chính sách tag/release, môi trường triển khai, required reviewer và giới hạn ref.
- Nguồn audit, thời gian lưu, đích export và người có quyền quản trị hệ thống giám sát.

### Baseline phải có chủ sở hữu và phiên bản

Lưu baseline trong repository cấu hình hoặc hệ thống quản lý policy có review. Mỗi thay đổi baseline cần có người đề xuất, người review, lý do, phạm vi, thời điểm hiệu lực và liên kết tới ticket hoặc quyết định. Bảo vệ repository chứa baseline bằng quyền riêng, review bắt buộc và lịch sử không thể bị sửa âm thầm bởi tài khoản đang quản trị repository ứng dụng.

Ví dụ dưới đây là cấu trúc YAML minh họa, không phải schema chuẩn của một nhà cung cấp. Các trường cần được chuyển đổi sang API hoặc policy engine của nền tảng thực tế:

```yaml
repository: org/service-api
protected_refs:
  - pattern: main
    pull_request_required: true
    required_approvals: 2
    code_owner_review: true
    dismiss_stale_approvals: true
    required_checks:
      - unit-tests
      - security-scan
    force_push: false
    deletion: false
    bypass_actors: []
workflow_policy:
  default_token_permission: read
  allow_fork_secrets: false
security_controls:
  secret_scanning: true
  push_protection: true
  code_scanning: true
audit:
  external_export_required: true
```

Trong triển khai thực tế, có thể cần nhiều baseline theo mức độ quan trọng của repository. Repository triển khai production, repository chứa reusable workflow và repository thư viện dùng chung có thể cần rule nghiêm ngặt hơn repository thử nghiệm. Không nên dùng một baseline chung khiến ngoại lệ quan trọng bị che khuất.

### Phân biệt baseline, trạng thái thực tế và ngoại lệ

Ba đối tượng này cần được quản lý riêng:

| Đối tượng | Câu hỏi | Ví dụ |
|---|---|---|
| Baseline | Tổ chức yêu cầu điều gì? | Nhánh `main` cần hai approval, CODEOWNERS review và hai status check. |
| Observed state | Nền tảng đang cấu hình ra sao? | Nhánh hiện chỉ yêu cầu một approval và thiếu `security-scan`. |
| Exception | Ai cho phép sai khác, vì sao và đến khi nào? | Ngoại lệ tạm thời trong 48 giờ để xử lý sự cố, có người phê duyệt và ticket theo dõi. |

Không sửa baseline để khớp với cấu hình yếu vừa phát hiện. Nếu cần ngoại lệ, hãy tạo bản ghi riêng có thời hạn và điều kiện bù trừ. Khi hết hạn, hệ thống phải cảnh báo hoặc tự động xác minh việc khôi phục.

## 4. Thu thập sự kiện thay đổi từ control plane

Control plane là nơi quản lý danh tính, quyền, repository, ruleset, ứng dụng tích hợp và chính sách. Thay đổi cài đặt thường được ghi trong audit log hoặc sự kiện quản trị của nền tảng. Đây là nguồn quan trọng để biết ai đã thay đổi gì, ở đâu và khi nào.

Các nguồn dữ liệu có thể gồm:

- Audit log cấp tổ chức hoặc enterprise: thay đổi quyền, thành viên, repository, ruleset, ứng dụng, webhook và policy.
- Audit log cấp repository hoặc project: thay đổi cài đặt, nhánh, tag, deploy key, secret và tích hợp.
- Sự kiện quản trị từ identity provider: thay đổi nhóm, vai trò, MFA, SSO, OAuth grant hoặc tài khoản dịch vụ.
- Nhật ký cài đặt ứng dụng: cấp/gỡ quyền, thêm repository vào phạm vi truy cập, thay đổi webhook và callback.
- Sự kiện của hệ thống CI/CD: thay đổi workflow permission, environment protection, secret và runner group.
- API đọc cấu hình: lấy trạng thái hiện tại của ruleset, branch protection, collaborator, app installation và security features.

### Không phụ thuộc duy nhất vào webhook trong repository

Webhook cấu hình trong repository có thể bị xóa hoặc thay đổi bởi chính người có quyền quản trị repository. Nếu toàn bộ hệ thống giám sát phụ thuộc vào webhook đó, một hành động trái phép có thể đồng thời tắt cả biện pháp bảo vệ lẫn tín hiệu phát hiện.

Ưu tiên export audit từ cấp tổ chức/enterprise sang hệ thống SIEM hoặc kho log độc lập. Đích nhận log nên nằm ngoài quyền quản trị thông thường của repository; quyền xóa, sửa và thay đổi retention phải được giới hạn. Khi nền tảng hỗ trợ stream audit liên tục, nên dùng để giảm độ trễ phát hiện. Nếu chỉ có API truy vấn, cần lên lịch polling với khoảng thời gian phù hợp và theo dõi checkpoint để không bỏ sót trang dữ liệu.

### Chuẩn hóa sự kiện

Các nền tảng có tên sự kiện và cấu trúc khác nhau. Hãy chuẩn hóa chúng về một mô hình chung để phục vụ tương quan:

| Trường chuẩn hóa | Nội dung cần lưu |
|---|---|
| `event_id` | Định danh duy nhất của sự kiện, nếu nguồn cung cấp. |
| `event_time` | Thời điểm nền tảng ghi nhận thay đổi, kèm múi giờ. |
| `actor` | Người dùng, service account hoặc ứng dụng thực hiện. |
| `action` | Hành động cụ thể: thêm, xóa, bật, tắt, thay đổi quyền hoặc giá trị. |
| `target` | Tổ chức, repository, nhánh, ruleset, app hoặc environment bị tác động. |
| `before` / `after` | Giá trị trước và sau thay đổi nếu nguồn cung cấp; nếu không có thì ghi rõ không khả dụng. |
| `source` | Nền tảng, tenant và loại audit stream. |
| `request_context` | IP, session, request ID, user agent hoặc ticket liên quan nếu có và được phép lưu. |
| `approval_ref` | Liên kết tới yêu cầu thay đổi đã được duyệt, nếu có. |
| `ingested_at` | Thời điểm hệ thống giám sát nhận sự kiện. |

Không tự điền giá trị trước/sau khi audit source không cung cấp. Trong trường hợp đó, dùng snapshot cấu hình gần nhất để tái dựng khác biệt và ghi rõ độ tin cậy của phép suy luận.

## 5. Đối chiếu cấu hình và phát hiện drift

Audit event có thể cho biết một người đã sửa cấu hình, nhưng không phải nền tảng nào cũng ghi đầy đủ mọi trường hoặc trạng thái sau thay đổi. Ngược lại, snapshot hiện tại cho biết trạng thái đang tồn tại nhưng không giải thích ai đã tạo ra nó. Kết hợp hai phương pháp sẽ tăng độ bao phủ.

### Phát hiện theo sự kiện

Khi nhận được sự kiện thay đổi, hệ thống giám sát cần:

1. Xác thực nguồn log và chống xử lý trùng event ID.
2. Chuẩn hóa actor, action, target và thời gian.
3. Phân loại mức độ ảnh hưởng dựa trên baseline và loại tài sản.
4. Kiểm tra xem có yêu cầu thay đổi được phê duyệt, ticket và thời hạn phù hợp không.
5. Nếu sự kiện có thể làm suy yếu bảo vệ, truy vấn trạng thái hiện tại của đối tượng để xác minh tác động.
6. Tạo cảnh báo chứa repository, rule bị ảnh hưởng, actor, thời gian, giá trị trước/sau nếu có và hướng dẫn xử lý.

### Phát hiện theo snapshot định kỳ

Theo lịch, lấy cấu hình thực tế từ API và so sánh với baseline. Tần suất cần dựa trên mức độ quan trọng và khả năng của nền tảng: repository phát hành có thể cần kiểm tra thường xuyên hơn repository thử nghiệm. Ngoài lịch định kỳ, nên chạy đối chiếu ngay sau sự kiện thay đổi nhạy cảm.

Quy trình đối chiếu cơ bản:

```text
for each repository in scope:
    expected = load_approved_baseline(repository)
    observed = read_current_configuration(repository)
    normalized_expected = normalize(expected)
    normalized_observed = normalize(observed)
    differences = compare(normalized_expected, normalized_observed)

    for each difference in differences:
        classify_risk(difference)
        check_valid_exception(difference)
        if unapproved_or_expired(difference):
            create_alert_and_evidence(difference)
```

Đây là pseudocode mô tả logic, không phải chương trình có thể chạy nguyên trạng. Bộ so sánh cần chuẩn hóa các giá trị không ổn định như thứ tự danh sách, ID nội bộ hoặc timestamp để tránh cảnh báo nhiễu. Tuy nhiên, không được loại bỏ trường có ý nghĩa bảo mật như danh sách bypass actor, quyền app hoặc trạng thái required check.

### Theo dõi cả cấu hình kế thừa

Một số nền tảng áp dụng policy ở nhiều cấp. Repository có thể thừa hưởng ruleset từ tổ chức, enterprise hoặc group. Nếu chỉ đọc cài đặt repository, hệ thống có thể bỏ sót rule kế thừa hoặc hiểu sai lý do rule đang áp dụng. Baseline và snapshot cần thể hiện nguồn của từng rule, phạm vi áp dụng và trạng thái hiệu lực thực tế.

## 6. Phân loại mức độ rủi ro và ưu tiên cảnh báo

Không phải mọi thay đổi đều có cùng tác động. Có thể phân loại dựa trên ba yếu tố: mức độ bảo vệ bị ảnh hưởng, phạm vi repository/môi trường và khả năng hành động trái phép.

| Mức ưu tiên | Ví dụ | Phản ứng gợi ý |
|---|---|---|
| Khẩn cấp | Tắt branch protection của nhánh phát hành; thêm bypass actor có quyền production; xóa audit export; nâng token workflow lên quyền ghi rộng | Cảnh báo ngay cho đội bảo mật và chủ sở hữu; xác minh actor; cô lập khả năng merge/deploy nếu cần; khôi phục cấu hình theo quy trình ứng phó. |
| Cao | Giảm số approval; xóa status check bảo mật; bỏ CODEOWNERS review; cài app mới có quyền ghi repository; thay đổi environment reviewer | Điều tra trong thời gian ngắn; kiểm tra yêu cầu thay đổi; đối chiếu các commit/merge/deploy kể từ thời điểm thay đổi. |
| Trung bình | Thay đổi webhook, runner group, tag policy hoặc security feature trên repository ít quan trọng | Xác minh tính hợp lệ, kiểm tra drift và đưa vào hàng đợi xử lý có thời hạn. |
| Thông tin | Tăng approval, thu hẹp quyền, bật thêm tính năng bảo vệ hoặc thay đổi không làm suy yếu baseline | Ghi nhận để kiểm toán; không cần cảnh báo sự cố nếu policy vẫn được đáp ứng. |

Mức ưu tiên cuối cùng nên được tính theo ngữ cảnh. Ví dụ, xóa một required check có thể là khẩn cấp với repository phát hành production nhưng chỉ là trung bình với một repository thử nghiệm không tạo artifact phát hành. Tuy vậy, các thay đổi làm mất khả năng quan sát hoặc mở rộng quyền quản trị cần được đánh giá nghiêm túc vì chúng có thể che giấu thay đổi tiếp theo.

## 7. Thiết kế cảnh báo có thể hành động

Một cảnh báo hữu ích phải giúp người nhận trả lời nhanh: điều gì thay đổi, tài sản nào bị ảnh hưởng, ai thực hiện, thay đổi có được duyệt không và bước tiếp theo là gì.

Nội dung cảnh báo nên bao gồm:

- Tên tổ chức/repository và nhánh, ruleset hoặc environment liên quan.
- Actor và loại danh tính (người dùng, ứng dụng hay service account).
- Hành động, thời điểm, nguồn audit và event ID.
- Giá trị trước/sau hoặc khác biệt so với baseline; nêu rõ nếu dữ liệu chưa có.
- Biện pháp bảo vệ bị ảnh hưởng và rủi ro có thể phát sinh.
- Liên kết tới ticket/approval đã đăng ký hoặc trạng thái không tìm thấy phê duyệt.
- Chủ sở hữu cần phản hồi, mức ưu tiên và thời hạn xử lý.

Ví dụ cảnh báo:

```text
SEVERITY: HIGH
TARGET: org/payments-api / branch main
CHANGE: Required status check "security-scan" was removed
ACTOR: user:release-maintainer
TIME: 2026-12-14T09:30:00Z
BASELINE: security-scan is mandatory
APPROVAL: No matching approved change found
IMPACT: A merge may pass without the required security scan
ACTION: Verify the change, restore the rule if unauthorized,
        and review merges made since the change time
```

Đây là ví dụ minh họa. Không đưa token, secret, payload nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào thông báo. Với thay đổi hợp lệ đã được duyệt, có thể gửi thông báo thông tin thay vì mở incident, nhưng vẫn cần lưu bằng chứng và theo dõi thời hạn ngoại lệ.

## 8. Quy trình phê duyệt thay đổi cài đặt

Thay đổi cài đặt bảo vệ phải được quản lý như thay đổi mã hoặc hạ tầng. Quy trình chuẩn nên yêu cầu:

1. **Đề xuất:** người yêu cầu nêu rõ repository, cài đặt, giá trị hiện tại, giá trị mong muốn, lý do và thời gian áp dụng.
2. **Đánh giá tác động:** xác định biện pháp bảo vệ nào bị ảnh hưởng, phạm vi commit/branch/environment và kiểm soát bù trừ.
3. **Phê duyệt độc lập:** người có trách nhiệm về repository hoặc bảo mật duyệt; người thực hiện không tự phê duyệt thay đổi nhạy cảm của chính mình.
4. **Thực hiện có kiểm soát:** dùng nhóm quản trị hoặc automation được phép; ghi lại request ID và actor thực tế.
5. **Xác minh sau thay đổi:** đọc lại cấu hình từ API, so sánh với thay đổi được duyệt và xác nhận không phát sinh drift ngoài phạm vi.
6. **Hoàn nguyên:** thay đổi tạm thời phải có thời hạn và kế hoạch khôi phục; hệ thống giám sát cảnh báo trước và sau thời hạn.

Với thao tác khẩn cấp, có thể dùng quy trình break-glass nhưng phải giới hạn danh tính, yêu cầu lý do, ghi log độc lập và thực hiện review hậu kiểm. Quyền break-glass cần được kiểm tra định kỳ; không để tài khoản khẩn cấp trở thành lối bypass thường xuyên.

### Giảm quyền thay đổi trực tiếp

Nếu nền tảng hỗ trợ quản lý cấu hình bằng API hoặc Infrastructure as Code, hãy ưu tiên thay đổi qua pull request vào repository cấu hình. Tài khoản automation chỉ nên có quyền cập nhật các cài đặt trong phạm vi được giao. Thay đổi thủ công vẫn có thể cần thiết trong tình huống vận hành, nhưng phải tạo audit event và được đối chiếu để phát hiện drift.

Không để cùng một danh tính có thể vừa sửa baseline, vừa thay đổi cấu hình thực tế, vừa xóa log kiểm toán mà không có kiểm soát độc lập. Tách nhiệm vụ quản trị policy, quản trị repository và quản trị log giúp giảm khả năng một tài khoản đơn lẻ vô hiệu hóa toàn bộ cơ chế bảo vệ.

## 9. Ví dụ thu thập và đối chiếu trên GitHub

GitHub cung cấp nhiều API và audit log có thể dùng làm nguồn dữ liệu. Tên endpoint, trường trả về và quyền cần thiết phụ thuộc loại tài khoản, gói dịch vụ và phạm vi quản trị. Cần kiểm tra tài liệu phiên bản hiện hành và cấp token chỉ có quyền đọc cần thiết.

Ví dụ dùng GitHub CLI để đọc một số cấu hình (các giá trị `ORG`, `REPO` và `main` là chỗ giữ chỗ):

```bash
# Đọc branch protection của nhánh main
gh api repos/ORG/REPO/branches/main/protection

# Liệt kê repository rulesets
gh api --paginate repos/ORG/REPO/rulesets

# Liệt kê collaborator và quyền tương ứng
gh api --paginate repos/ORG/REPO/collaborators
```

Các lệnh trên minh họa việc đọc trạng thái. Một lần đọc riêng lẻ không chứng minh cấu hình đạt policy; cần chuẩn hóa kết quả và so sánh với baseline đã phê duyệt. Một số cài đặt ở cấp tổ chức, enterprise, app installation hoặc environment cần endpoint và quyền truy cập khác.

Audit log cấp tổ chức có thể được truy vấn hoặc stream tùy loại tài khoản. Khi triển khai, hãy kiểm tra các nhóm sự kiện liên quan đến repository, ruleset, branch protection, membership, permission, app installation, webhook và security setting. Không giả định mọi trường trước/sau đều có sẵn trong mọi sự kiện; bổ sung snapshot để xác minh trạng thái cuối.

### Ví dụ logic policy

Giả sử baseline yêu cầu nhánh `main` có hai approval, CODEOWNERS review, status check `unit-tests` và `security-scan`, không force-push và không có bypass actor. Nếu snapshot trả về một approval, thiếu `security-scan` hoặc xuất hiện bypass actor mới, bộ so sánh phải tạo finding riêng cho từng khác biệt. Finding cần liên kết với audit event gần nhất và kiểm tra có ngoại lệ hợp lệ hay không.

Nếu API trả về trạng thái không đầy đủ do thiếu quyền đọc, timeout hoặc tính năng không được hỗ trợ, kết quả phải là **unknown/incomplete** thay vì tự coi là compliant. Hệ thống cần cảnh báo mất khả năng kiểm tra, bởi không quan sát được cấu hình cũng là một rủi ro vận hành.

## 10. Phản ứng khi phát hiện cài đặt bị suy yếu

Khi phát hiện thay đổi không được phê duyệt hoặc cấu hình thực tế không còn đáp ứng baseline, xử lý theo một quy trình có thể truy vết:

### Bước 1: Xác minh sự kiện và phạm vi

- Kiểm tra audit source, event ID, actor, thời gian và target.
- Đọc lại cấu hình hiện tại để xác nhận thay đổi vẫn tồn tại.
- So sánh với baseline và danh sách ngoại lệ đang có hiệu lực.
- Xác định repository, nhánh, tag, ứng dụng, workflow và environment chịu ảnh hưởng.

### Bước 2: Ngăn rủi ro tiếp diễn

- Nếu branch protection hoặc status check quan trọng bị tắt, tạm dừng merge/release/deploy liên quan theo quy trình ứng phó.
- Nếu xuất hiện bypass actor, token hoặc app không được phép, thu hồi quyền hoặc credential theo thẩm quyền và quy trình khẩn cấp.
- Nếu audit export bị thay đổi, khôi phục luồng log từ nguồn độc lập và bảo toàn bản ghi còn lại.
- Giữ lại bằng chứng cấu hình trước/sau và sự kiện quản trị trước khi thực hiện thay đổi khôi phục.

### Bước 3: Khôi phục trạng thái an toàn

- Áp dụng lại baseline đã được phê duyệt hoặc cấu hình chuẩn từ nguồn kiểm soát.
- Xác minh cấu hình sau khôi phục bằng cách đọc lại từ nền tảng.
- Kiểm tra quyền bypass, danh tính, ứng dụng và secret liên quan; chỉ khôi phục một cài đặt đơn lẻ có thể bỏ sót đường truy cập khác.
- Ghi nhận ai thực hiện khôi phục, thời điểm, thay đổi và kết quả xác minh.

### Bước 4: Đánh giá khoảng thời gian bị ảnh hưởng

Xác định khoảng thời gian từ lúc biện pháp bảo vệ bị suy yếu đến khi được khôi phục. Trong khoảng đó, kiểm tra:

- Commit, pull request và merge đã diễn ra trên nhánh liên quan.
- Review, approval và status check có bị bỏ qua hoặc giả mạo không.
- Workflow, action, app, deploy key hoặc credential nào được thêm/sửa.
- Artifact, package, image và release nào được tạo ra hoặc phát hành.
- Lần deploy nào đã sử dụng artifact từ khoảng thời gian rủi ro.
- Log có khoảng trống hoặc dấu hiệu bị sửa/xóa không.

Nếu không thể chứng minh một commit hoặc artifact đã qua các kiểm soát bắt buộc, cần đánh giá lại theo quy trình incident response và phát hành an toàn. Có thể phải chạy lại scan, tạo artifact mới từ revision đã xác minh, thu hồi credential hoặc triển khai lại bản đáng tin cậy.

### Bước 5: Đóng sự cố và ngăn tái diễn

Ghi nhận nguyên nhân gốc, đường thay đổi, thời gian phát hiện, thời gian khôi phục, phạm vi ảnh hưởng và bằng chứng. Cập nhật baseline hoặc automation chỉ khi có quyết định được duyệt. Bổ sung cảnh báo, thu hẹp quyền và diễn tập lại kịch bản để kiểm tra rằng thay đổi tương tự sẽ được phát hiện sớm hơn.

## 11. Kiểm tra độ tin cậy của chính hệ thống giám sát

Hệ thống giám sát cài đặt bảo vệ cũng là một tài sản cần bảo vệ. Nếu chỉ một người có thể tắt audit stream, sửa baseline, thay đổi quyền đọc API hoặc xóa cảnh báo, toàn bộ cơ chế phát hiện có thể bị vô hiệu hóa.

Áp dụng các nguyên tắc sau:

- Dùng service identity riêng, chỉ có quyền đọc cấu hình và audit cần thiết; lưu credential trong secret manager và xoay vòng theo chính sách.
- Gửi log đến hệ thống ngoài phạm vi quản trị của repository được giám sát; hạn chế quyền sửa/xóa và bật retention phù hợp.
- Theo dõi trạng thái hoạt động của audit stream, API polling, checkpoint, collector và rule cảnh báo.
- Cảnh báo khi mất dữ liệu, trễ ingest bất thường, token hết hạn, quyền đọc bị thu hồi hoặc repository mới chưa được đưa vào phạm vi giám sát.
- Lưu baseline và lịch sử thay đổi ở nơi có review độc lập; hạn chế người có thể sửa policy phát hiện.
- Kiểm tra định kỳ rằng collector vẫn đọc được mọi cấp cấu hình cần thiết và không bị thiếu quyền sau khi nền tảng thay đổi API.
- Dùng đồng hồ đồng bộ và lưu thời gian theo UTC để tương quan audit, CI run và deployment.

### Diễn tập phát hiện

Trong môi trường thử nghiệm, tạo các thay đổi có kiểm soát như giảm số approval, xóa required check, thêm bypass actor hoặc tắt một tính năng bảo mật. Đo thời gian từ khi thay đổi xảy ra đến khi cảnh báo được tạo; xác nhận cảnh báo chỉ đúng repository, chứa thông tin cần thiết và dẫn đến đúng quy trình xử lý. Sau diễn tập, khôi phục cấu hình và xác minh snapshot trở lại baseline.

Ngoài các sự kiện có chủ đích, nên kiểm thử các tình huống mất quan sát: audit stream bị ngắt, API trả về thiếu trường, token collector hết hạn hoặc một repository mới được tạo mà chưa có baseline. Hệ thống phải phân biệt rõ “đã kiểm tra và đạt” với “không thể kiểm tra”.

## 12. Checklist theo dõi thay đổi cài đặt bảo vệ

- [ ] Đã lập danh mục repository, nhánh/tag quan trọng, ruleset, environment và ứng dụng tích hợp.
- [ ] Mỗi repository có baseline phiên bản hóa, chủ sở hữu, người phê duyệt và ngoại lệ có thời hạn.
- [ ] Baseline bao gồm review, CODEOWNERS, status check, bypass, quyền thành viên, workflow permission và security feature.
- [ ] Audit log cấp tổ chức/enterprise được export tới kho độc lập; quyền sửa/xóa log được giới hạn.
- [ ] Sự kiện thay đổi được chuẩn hóa với actor, action, target, thời gian và before/after nếu nguồn cung cấp.
- [ ] Snapshot cấu hình được đối chiếu định kỳ với baseline, bao gồm cả policy kế thừa.
- [ ] Thay đổi làm suy yếu bảo vệ tạo cảnh báo có ngữ cảnh và được phân loại theo mức độ ảnh hưởng.
- [ ] Mất audit stream, lỗi API hoặc thiếu quyền đọc được báo là trạng thái không thể xác minh.
- [ ] Thay đổi khẩn cấp có break-glass, log độc lập, hậu kiểm và thời hạn khôi phục.
- [ ] Quy trình phản ứng xem xét cả commit, merge, artifact và deployment trong khoảng thời gian cấu hình yếu.
- [ ] Hệ thống giám sát được kiểm thử định kỳ và tách quyền khỏi người quản trị repository thông thường.

## Kết luận

Các cài đặt bảo vệ mã nguồn có thể mất hiệu lực khi ruleset, quyền bypass, review, status check, workflow permission, ứng dụng tích hợp hoặc security feature bị thay đổi. Để kiểm soát rủi ro, tổ chức cần baseline được phê duyệt, audit log độc lập, snapshot cấu hình và cơ chế phát hiện drift. Khi phát hiện sai khác, phải xác minh sự kiện, ngăn hành động có đặc quyền tiếp diễn, khôi phục cấu hình và đánh giá mọi commit, artifact và deployment trong khoảng thời gian bị ảnh hưởng. Nhờ đó, trạng thái bảo vệ của repository trở thành điều có thể đo lường, cảnh báo và kiểm toán liên tục.
