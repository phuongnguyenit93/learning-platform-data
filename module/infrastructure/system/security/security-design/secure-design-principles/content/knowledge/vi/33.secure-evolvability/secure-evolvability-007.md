# Feature flag và security default

Một đội phát triển muốn đưa phiên bản mới của chức năng xuất dữ liệu vào production. Họ bật chức năng cho một nhóm nhỏ để kiểm chứng, rồi mở rộng dần. Trong lúc triển khai, dịch vụ quản lý feature flag mất kết nối. Nếu ứng dụng mặc định **cho phép xuất dữ liệu** khi không đọc được cấu hình, một lỗi vận hành có thể biến thành lỗi phân quyền hoặc rò rỉ dữ liệu. Nếu ứng dụng mặc định **tắt mọi chức năng** một cách thiếu phân loại, hệ thống có thể ngừng cả những thao tác thiết yếu, kể cả xem trạng thái sự cố.

Bài học trong chương **Secure evolvability** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` tập trung vào cách dùng *feature flag* để thay đổi hành vi hệ thống từng bước mà vẫn giữ các **mặc định an toàn (security default)**. Đây là một quyết định thiết kế kiến trúc gắn với đặc quyền tối thiểu, phòng vệ chiều sâu, ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống. Mục tiêu không chỉ là bật/tắt được tính năng, mà còn chứng minh được trong mọi trạng thái chuyển đổi rằng các bất biến bảo mật quan trọng vẫn được duy trì.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt feature flag với chính sách phân quyền, cấu hình bảo mật, kill switch và cơ chế kiểm soát phiên bản triển khai.
2. Xác định mặc định an toàn cho từng loại flag, bao gồm tình huống thiếu cấu hình, giá trị sai, cấu hình cũ hoặc dịch vụ flag bị gián đoạn.
3. Thiết kế rollout từng phần theo người dùng, tenant hoặc workload mà không để client tự quyết định quyền truy cập.
4. Áp dụng ranh giới tin cậy, đặc quyền tối thiểu, phân tách nhiệm vụ, audit và phê duyệt đối với hệ thống điều khiển flag.
5. Kiểm thử chuyển đổi trạng thái, rollback, kill switch, mất kết nối và các tương tác giữa nhiều flag.
6. Lập kế hoạch gỡ bỏ flag sau rollout để tránh nợ kỹ thuật và những đường thực thi không còn được giám sát.

## 2. Các khái niệm nền tảng

**Feature flag** là một điểm quyết định được cấu hình để chọn nhánh hành vi của ứng dụng mà không nhất thiết phải triển khai lại mã. Giá trị có thể là boolean, enum hoặc tập tham số được kiểm soát. Flag thường dùng cho canary release, thử nghiệm A/B, triển khai theo cohort, giới hạn phạm vi ảnh hưởng và tắt nhanh một chức năng gặp sự cố.

**Security default** là hành vi hệ thống áp dụng khi không có cấu hình hợp lệ hoặc chưa có quyết định cho phép rõ ràng. Một thiết kế mặc định an toàn chỉ cho phép thao tác khi các điều kiện bắt buộc đã được chứng minh; nếu thiếu bằng chứng về quyền, hệ thống không tự suy ra rằng người gọi được phép.

**Kill switch** là điều khiển khẩn cấp để ngừng hoặc giới hạn một hành vi nguy hiểm. Nó có thể là một feature flag đặc biệt, nhưng cần đường điều khiển đáng tin cậy, thời gian có hiệu lực rõ và quy trình diễn tập để bảo đảm dùng được khi đang có sự cố.

**Authorization policy** quyết định chủ thể được phép làm gì với tài nguyên nào theo ngữ cảnh đã được xác minh. Feature flag có thể quyết định một khả năng có được *cung cấp* hay không; nó **không thay thế** việc xác thực và phân quyền.

| Cơ chế | Câu hỏi nó trả lời | Ví dụ | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Feature flag | Nhánh triển khai nào đang hoạt động? | Dùng phiên bản mới của luồng xuất báo cáo cho 5% tenant | Không chứng minh người dùng có quyền xuất |
| Authorization | Chủ thể có được thực hiện thao tác không? | Người dùng được xuất báo cáo của tenant A | Không tự thay thế quy trình rollout |
| Security configuration | Kiểm soát bắt buộc được áp dụng ra sao? | Yêu cầu xác thực tăng cường với hành động nhạy cảm | Không nên biến thành công tắc client tự chọn |
| Kill switch | Cần chặn hoặc giới hạn hành vi nào ngay? | Tắt đường xuất đang có dấu hiệu rò rỉ | Không xóa được dữ liệu đã bị lộ |
| Deployment strategy | Phiên bản mã nào chạy ở đâu? | Canary 10% pod | Một phiên bản mã vẫn có thể chứa nhiều nhánh flag |

## 3. Vì sao feature flag tạo thêm bề mặt tấn công?

Flag hữu ích vì nó thay đổi hành vi nhanh. Chính khả năng thay đổi này biến kho cấu hình, công cụ quản trị, SDK, cache và logic đánh giá flag thành **mặt phẳng điều khiển (control plane)** có rủi ro. Nếu kẻ tấn công chiếm được quyền sửa flag, họ có thể bật tính năng chưa hoàn thiện, chuyển yêu cầu sang đường xử lý cũ hoặc mở rộng phạm vi dùng dữ liệu.

Các đường tấn công và lỗi thường gặp:

- **Nhầm flag với quyền:** API chỉ kiểm tra `new_export_enabled` mà không kiểm tra quyền xuất theo người dùng và tenant.
- **Tin giá trị client:** tham số URL, local storage hoặc header `feature_enabled=true` được backend chấp nhận như quyết định đã được phê duyệt.
- **Default không an toàn:** lỗi đọc cấu hình dẫn đến nhánh `allow` hoặc bỏ qua xác thực tăng cường.
- **Cấu hình drift:** production, staging và một vùng dữ liệu có giá trị khác nhau ngoài kế hoạch, khiến cùng một hành động được xử lý bằng các chính sách khác nhau.
- **Quyền sửa quá rộng:** tài khoản vận hành bình thường có thể bật một chức năng liên quan thanh toán hoặc dữ liệu nhạy cảm mà không cần phê duyệt.
- **Nhánh cũ tồn tại mãi:** đường thực thi legacy chưa được cập nhật kiểm soát bảo mật nhưng vẫn có thể bật lại bất cứ lúc nào.
- **Tương tác flag:** hai flag riêng lẻ có vẻ an toàn nhưng khi cùng bật sẽ vượt qua điều kiện nghiệp vụ.
- **Nhật ký thiếu dấu vết:** không biết ai đổi flag, giá trị nào, thời điểm nào và request nào đã chạy dưới cấu hình nào.

Vì vậy, trước khi thêm flag, hãy mô tả **tài sản được bảo vệ**, **điểm ra quyết định**, **người có quyền thay đổi**, **hậu quả khi sai** và **cách khôi phục**. Các yêu cầu này phải được xét từ thiết kế, không đợi đến sau khi phát hành.

## 4. Phân loại flag trước khi chọn mặc định

Không thể áp dụng một quy tắc `false` cho mọi flag, vì một flag có thể mang nghĩa “bật tính năng” hoặc “bật bảo vệ”. Mặc định an toàn phụ thuộc **ngữ nghĩa** và **tác động** của giá trị, không phụ thuộc kiểu boolean.

| Loại flag | Ví dụ | Mặc định khi không có quyết định hợp lệ | Lý do |
| --- | --- | --- | --- |
| Bật tính năng nhạy cảm mới | `export_v2_available` | Không cung cấp tính năng mới; chọn đường đã được chứng minh an toàn hoặc từ chối | Chưa có bằng chứng rằng đường mới đủ an toàn |
| Bật lớp kiểm soát bắt buộc | `require_step_up_for_payout` | Tiếp tục yêu cầu step-up theo chính sách bắt buộc | Mất flag không được làm mất kiểm soát |
| Nới lỏng giới hạn | `allow_bulk_download` | Không nới lỏng; giữ giới hạn chặt | Quyền rộng cần quyết định cho phép rõ |
| Chế độ chỉ đọc | `write_operations_paused` | Theo chính sách rủi ro của thao tác; bảo đảm write không tự mở khi điều kiện chặn đang có hiệu lực | Tên flag đảo nghĩa dễ gây lỗi |
| Điều hướng giữa hai phiên bản | `use_new_validation_engine` | Chọn phiên bản đủ bảo đảm được xác định trước; nếu không có, từ chối thao tác nhạy cảm | Không tự chọn nhánh thiếu validation |
| Thử nghiệm giao diện không nhạy cảm | `new_dashboard_layout` | Giao diện ổn định | Không tạo rủi ro dữ liệu mới |
| Kill switch rủi ro cao | `disable_external_export` | Không tự coi `false` là an toàn khi thiếu quyết định; phải có cơ chế chặn thực thi độc lập nếu cần | Kill switch phải hoạt động khi control plane lỗi |

Mỗi flag nên có **security semantics** được viết rõ: `ENABLED` cho phép điều gì, `DISABLED` chọn hành vi nào, `UNKNOWN` được xử lý ra sao. Chỉ riêng việc đặt tên như `disable_auth_check` hoặc `skip_policy` đã là tín hiệu thiết kế cần xem xét: không nên tạo công tắc có khả năng tắt các bất biến phân quyền cốt lõi trong production.

### 4.1. Ba trạng thái để suy nghĩ đúng về lỗi

Dù API SDK chỉ trả boolean, mô hình thiết kế nên phân biệt:

1. **Quyết định hợp lệ:** cấu hình đã được xác thực, trong thời hạn, đúng môi trường và đúng chủ thể.
2. **Quyết định tắt hợp lệ:** cấu hình xác thực cho biết không bật hành vi.
3. **Không có quyết định tin cậy:** không kết nối được, lỗi chữ ký/schema, hết hạn cache, hoặc thiếu ngữ cảnh đánh giá.

Trạng thái thứ ba không được âm thầm trộn với trạng thái thứ nhất. Với thao tác nhạy cảm, cách xử lý thông thường là giữ các chốt quyền và chính sách bắt buộc, hoặc từ chối/hoãn thao tác nếu không còn đủ thông tin để xác định đường an toàn.

## 5. Thiết kế bất biến bảo mật trước khi thêm nhánh

**Bất biến bảo mật (security invariant)** là điều kiện phải đúng trong mọi đường thực thi được phép. Nó phải còn đúng khi flag bật, tắt, hết hạn, chuyển giá trị giữa request hoặc được rollback.

Ví dụ với chức năng xuất dữ liệu khách hàng:

1. Mọi request phải có danh tính đã xác thực và còn hiệu lực.
2. Tenant được xác định từ ngữ cảnh đáng tin cậy; người dùng không thể tự chọn tenant khác để vượt quyền.
3. API kiểm tra quyền `export` với đúng tập tài nguyên trước khi tạo job.
4. Giới hạn số bản ghi, thời hạn tệp và vị trí lưu được thực thi bất kể phiên bản luồng xử lý.
5. Hoạt động xuất nhạy cảm có audit tối thiểu, không đưa dữ liệu gốc vào log.
6. Nếu không xác minh được chính sách bắt buộc, thao tác không được tự động cho phép.

Những điều kiện đó phải nằm ở **đường thực thi chung**, tại thành phần có thẩm quyền, thay vì sao chép tùy ý vào hai nhánh flag. Nếu nhánh mới có thể bỏ qua một bất biến vì “đang canary”, thiết kế chưa an toàn.

```mermaid
flowchart TD
    A[Request tới API] --> B[Xác thực danh tính]
    B -->|Không hợp lệ| D[Từ chối và audit]
    B -->|Hợp lệ| C[Kiểm tra quyền, tenant, dữ liệu và hạn mức]
    C -->|Không hợp lệ| D
    C -->|Hợp lệ| E{Quyết định feature flag đáng tin cậy?}
    E -->|Bật bản mới| F[Xử lý phiên bản mới]
    E -->|Tắt hoặc không xác định| G[Đường ổn định an toàn / hoãn theo chính sách]
    F --> H[Kiểm tra kết quả và ghi audit]
    G --> H
```

Sơ đồ giả định đường ổn định vẫn đáp ứng chính sách hiện tại. Nếu phiên bản cũ đã biết có lỗ hổng, không thể xem nó là mặc định an toàn chỉ vì nó “ổn định”. Khi đó cần dừng chức năng ảnh hưởng hoặc đưa vào cơ chế bảo vệ bổ sung được kiểm chứng.

## 6. Ranh giới tin cậy của hệ thống feature flag

Một hệ thống flag thường có dashboard quản trị, API cấu hình, kho lưu, cơ chế phân phối, SDK trong ứng dụng và bộ nhớ đệm. Mỗi phần có mô hình quyền khác nhau:

```mermaid
flowchart LR
    O[Người vận hành có quyền] --> P[Quy trình thay đổi và phê duyệt]
    P --> CP[Flag control plane]
    CP --> S[(Kho phiên bản cấu hình)]
    S --> DP[Kênh phân phối đã xác thực]
    DP --> SDK[SDK / cache tại dịch vụ]
    C[Client] --> API[API]
    API --> ID[Identity + Authorization]
    ID --> E[Đánh giá flag trên server]
    SDK --> E
    E --> X[Chọn đường thực thi phù hợp]
    X --> AU[(Audit và quan sát)]
```

**Ranh giới client → server:** client có thể nhận flag hiển thị giao diện nhưng không được cấp quyền bằng giá trị phía client. Dù nút “Export” chỉ xuất hiện với 5% người dùng, API phải tự đánh giá điều kiện cung cấp tính năng và luôn kiểm tra authorization. Không đưa khóa server-side hoặc quy tắc nhạy cảm vào bundle trình duyệt.

**Ranh giới control plane → runtime:** dịch vụ chỉ nhận cấu hình từ nguồn được xác thực, đúng môi trường và schema. Kênh truyền cần được bảo vệ; quyền đọc cấu hình tách khỏi quyền sửa. Cấu hình nhận được là dữ liệu cần kiểm tra, không phải mã tùy ý để thực thi.

**Ranh giới người vận hành → control plane:** tạo và duyệt thay đổi rủi ro cao là hai nhiệm vụ nên được phân tách khi mức độ ảnh hưởng yêu cầu. Tài khoản triển khai ứng dụng không nhất thiết cần quyền chỉnh flag sản xuất; tài khoản CI chỉ được sửa những phạm vi được ủy quyền.

**Ranh giới runtime → kho dữ liệu:** quyết định flag không thay đổi quyền truy cập cơ sở dữ liệu. Dù nhánh mới được bật, dịch vụ vẫn dùng credential và phạm vi tài nguyên tối thiểu.

## 7. Đặc quyền tối thiểu cho người và workload quản lý flag

Quyền đối với hệ thống flag nên có phạm vi theo **môi trường**, **ứng dụng**, **nhóm flag** và **loại thao tác**. Nhân viên sản phẩm có thể được thay đổi rollout của giao diện thử nghiệm nhưng không thể tắt kiểm soát chống gian lận. Người ứng cứu sự cố có thể được phép kích hoạt kill switch đã chuẩn bị, nhưng không nên có quyền xóa audit hoặc sửa các chính sách danh tính độc lập.

| Vai trò ví dụ | Quyền cần thiết | Quyền cần hạn chế |
| --- | --- | --- |
| Developer | Tạo flag dev/test, xem cấu hình được phép | Không tự sửa production nhạy cảm |
| Product owner | Chọn cohort cho trải nghiệm rủi ro thấp | Không đổi kiểm soát xác thực/phân quyền |
| Release operator | Điều chỉnh rollout theo kế hoạch được duyệt | Không tự ý nâng quyền trong policy engine |
| Security reviewer | Duyệt rủi ro, xem thay đổi và audit | Không cần quyền sửa mọi flag hằng ngày |
| Incident responder | Kích hoạt thao tác ứng cứu đã định nghĩa | Không bỏ qua ghi nhận, xác minh và rà soát hậu kiểm |
| Application service | Chỉ đọc nhóm flag đúng môi trường và dịch vụ | Không có quyền tạo/sửa flag sản xuất |

Các thay đổi ảnh hưởng trực tiếp đến dữ liệu nhạy cảm, quyền, thanh toán, giao dịch tài chính hoặc môi trường production nên có owner, lý do, mã thay đổi, quy trình phê duyệt, thời gian hết hạn nếu là ngoại lệ và dấu vết ai thực hiện. Hệ thống điều khiển flag cần MFA, đăng nhập tập trung khi phù hợp, cơ chế thu hồi phiên, ghi audit và cảnh báo sửa đổi bất thường.

## 8. Đánh giá flag ở nơi có thẩm quyền

### 8.1. Flag giao diện chỉ cải thiện khả năng sử dụng

Hiện hoặc ẩn nút trong browser không thể bảo vệ dữ liệu. Người dùng có thể gọi thẳng API bằng trình duyệt khác, script hoặc công cụ HTTP. Backend phải xác minh:

- Người dùng/workload đã xác thực và phiên còn hiệu lực.
- Chủ thể được phép dùng hành động với tài nguyên và tenant cụ thể.
- Tính năng có được mở cho chủ thể và ngữ cảnh đó hay không, với quyết định flag đáng tin cậy.
- Các điều kiện bảo mật nghiệp vụ như giới hạn xuất, rate limit, yêu cầu step-up và phạm vi dữ liệu.

### 8.2. Giả mã đánh giá an toàn

```text
handle_sensitive_export(request, verified_session):
    actor = require_valid_session(verified_session)
    target = load_authoritative_resource(request.target_id)

    if not authorize(actor, "export", target):
        return deny_and_audit("EXPORT_NOT_AUTHORIZED")

    if not enforce_export_limits(actor, target):
        return deny_and_audit("EXPORT_LIMIT_EXCEEDED")

    decision = feature_flags.evaluate(
        key = "export_v2_available",
        subject = server_verified_subject(actor, target),
        require_valid_signature = true,
        require_fresh_config = true
    )

    if decision == ENABLED:
        handler = export_v2
    else if decision == DISABLED:
        handler = known_safe_export_v1
    else:
        handler = approved_failure_fallback_or_deny

    revalidate_required_conditions_before_commit()
    return handler.run_with_scoped_identity(actor, target)
```

Giả mã dùng tên trừu tượng: không phải SDK có sẵn. Nó nhấn mạnh ba yêu cầu: **authorization diễn ra độc lập**, quyết định flag chỉ đến từ ngữ cảnh đã xác minh và nhánh lỗi được định nghĩa rõ. Nếu `export_v1` không còn an toàn, phương án fallback phải thay bằng từ chối/hoãn hoặc một đường đã được kiểm chứng.

### 8.3. Cohort và tenant

Canary theo tỷ lệ phần trăm có thể dùng một phép băm ổn định của `tenant_id` hoặc `subject_id` đáng tin cậy để tránh người dùng bị chuyển phiên bản liên tục. Seed/salt của phép phân nhóm không phải bằng chứng phân quyền. Nếu client có thể tự chọn ID cohort, họ có thể tự đưa mình vào nhánh chưa được cấp.

Trong workflow nhiều dịch vụ, cần cân nhắc nhất quán cohort. Một tenant bị đưa vào nhánh mới ở gateway nhưng backend khác vẫn xử lý dạng dữ liệu cũ có thể gây lỗi hoặc bypass validation. Quyết định có thể được truyền theo ngữ cảnh nội bộ đáng tin cậy, được ký/ràng buộc khi cần, hoặc được đánh giá nhất quán tại điểm thực thi; không tin header tự khai từ bên ngoài.

## 9. Chọn mặc định an toàn khi hệ thống flag bị lỗi

Các tình huống cần thiết kế trước:

| Tình huống | Rủi ro | Cách xử lý đề xuất |
| --- | --- | --- |
| SDK chưa tải cấu hình khi khởi động | Chưa biết trạng thái bật/tắt | Dùng giá trị mặc định đã xét duyệt; với thao tác nhạy cảm không được mặc định cho phép |
| Timeout đến control plane | Quyết định có thể bị thiếu | Giữ chính sách phân quyền độc lập; dùng cache hợp lệ trong giới hạn hoặc chặn hành động cần quyết định mới |
| Cache quá hạn | Cấu hình có thể đã bị thu hồi | Không coi dữ liệu cũ là vô thời hạn; TTL và quy tắc stale theo rủi ro |
| Chữ ký hoặc schema không hợp lệ | Nguy cơ cấu hình giả mạo hoặc sai kiểu | Từ chối dùng quyết định, tạo cảnh báo và dùng fallback an toàn |
| Giá trị lạ/thiếu enum | Nhánh xử lý chưa được kiểm chứng | Không tự rơi vào nhánh nhiều quyền; log lỗi có chọn lọc |
| Config của môi trường khác | Có thể bật tính năng ngoài kế hoạch | Kiểm tra environment binding và định danh ứng dụng |
| Rollout thay đổi giữa một giao dịch | Hai bước dùng hai nhánh không nhất quán | Cố định snapshot/phiên bản quyết định cho workflow hoặc kiểm tra lại tại commit |
| Tắt control plane trong sự cố bảo mật | Không thể gửi kill switch | Phải có đường hạn chế chức năng độc lập hoặc biện pháp cấp hạ tầng đã diễn tập |

**Fail secure** có nghĩa các ràng buộc quan trọng vẫn đúng khi lỗi. Nó không mặc nhiên đồng nghĩa phải dừng toàn bộ hệ thống: chức năng đọc dữ liệu công khai có thể tiếp tục bằng nhánh ổn định, trong khi thay đổi quyền hoặc xuất dữ liệu nhạy cảm phải bị hoãn nếu không xác định được chính sách bắt buộc.

### 9.1. Lưu ý với mặc định của kill switch

Các tên `disable_exports` hoặc `allow_exports` có ngữ nghĩa trái nhau; đặt sai mặc định dễ gây nhầm lẫn nghiêm trọng. Thay vì chỉ truyền boolean, một thiết kế có thể dùng trạng thái cho phép có cấu trúc:

```yaml
# Minh họa, không phải cấu hình thực thi cho nền tảng cụ thể
capability: bulk_export
default_mode: restricted
modes:
  - restricted
  - enabled_with_limits
  - paused
required_controls:
  - server_side_authorization
  - tenant_scope
  - audit
  - export_quota
```

Nếu phát hiện rò rỉ và đặt mode `paused`, các dịch vụ cần có cách nhận quyết định đủ nhanh và có xác nhận áp dụng. Khi nguồn phân phối lỗi, policy chặn cục bộ, hạ tầng gateway hoặc cơ chế bảo vệ độc lập phải có khả năng duy trì trạng thái hạn chế theo thiết kế đã kiểm thử; không mặc nhiên tin rằng kill switch vẫn có hiệu lực vì dashboard báo đã cập nhật.

## 10. Rollout từng phần với rào chắn bảo mật

Rollout theo phần trăm là công cụ giảm phạm vi tác động, nhưng **5% người dùng** không có nghĩa **5% rủi ro**. Một tenant doanh nghiệp lớn có thể nắm phần đáng kể dữ liệu; một API quyền cao dù chỉ được bật cho một người vẫn có thể ảnh hưởng toàn hệ thống.

### 10.1. Chọn cohort dựa trên hậu quả

Đội triển khai nên xét:

- **Đơn vị cô lập:** người dùng, tenant, phiên, workload, vùng dữ liệu hoặc service; tránh chia ngẫu nhiên trong cùng một giao dịch nhạy cảm.
- **Mức ảnh hưởng:** khối lượng dữ liệu, quyền, tiền, tác động liên dịch vụ và khả năng phục hồi.
- **Khả năng quan sát:** có đo lỗi phân quyền, chênh lệch chính sách, truy cập chéo tenant và hành vi bất thường theo từng biến thể không?
- **Điều kiện vào cohort:** ai chấp thuận và đánh giá dữ liệu được sử dụng để phân nhóm; không tùy tiện gắn nhãn rủi ro từ trường do client khai.
- **Tiêu chí tạm dừng:** chỉ số hoặc bằng chứng cụ thể nào làm dừng rollout hoặc kích hoạt kill switch?

Một tiến trình rollout tham khảo:

```mermaid
flowchart TD
    D[Định nghĩa bất biến và threat model] --> T[Test, kiểm tra policy và diễn tập lỗi]
    T --> I[Triển khai mã với flag mặc định an toàn]
    I --> C[Canary nội bộ có dữ liệu kiểm soát]
    C --> G{Guardrails đạt?}
    G -->|Không| S[Dừng mở rộng, điều tra, chặn nhánh có vấn đề]
    G -->|Có| P[Mở rộng cohort đã được duyệt]
    P --> M[Theo dõi kết quả theo biến thể / tenant]
    M --> H{Còn rủi ro hoặc sai lệch?}
    H -->|Có| S
    H -->|Không| F[Hoàn tất rollout và lên kế hoạch gỡ flag]
```

### 10.2. Đặt guardrail trước khi mở rộng

Đừng chỉ theo dõi HTTP 5xx, CPU hoặc tỉ lệ chuyển đổi. Với chức năng nhạy cảm, guardrail nên gồm:

| Nhóm guardrail | Tín hiệu minh họa | Phản ứng |
| --- | --- | --- |
| Quyền truy cập | Tăng bất thường số lần `deny`, phát hiện trả dữ liệu ngoài tenant | Dừng mở rộng ngay, điều tra tính đúng đắn |
| Bảo mật dữ liệu | Mức xuất dữ liệu vượt quota hoặc lộ trường ngoài hợp đồng API | Chặn chức năng, giữ chứng cứ |
| Xác thực | Step-up bị bỏ qua hoặc phiên có độ tin cậy thấp thực hiện quyền cao | Dừng nhánh gây vi phạm, rà soát policy |
| Tính toàn vẹn | Kết quả giữa nhánh cũ/mới không nhất quán ở bất biến nghiệp vụ | Không tăng rollout, xem lại điều kiện chuyển |
| Khả năng phản ứng | Không thu được audit hoặc kill switch không lan truyền | Ngừng mở rộng trước khi tiếp tục |
| Hiệu năng và khả dụng | Lỗi, timeout, độ trễ tăng | Giảm cohort hoặc rollback theo runbook |

Các ngưỡng phụ thuộc sản phẩm và mức hậu quả. Với **bằng chứng truy cập trái phép**, không cần chờ đến khi đủ số lượng mẫu để đạt ngưỡng thống kê; phải kích hoạt quy trình ứng phó theo mức độ sự cố.

### 10.3. Thiết kế rollback thực tế

Rollback một flag chỉ đổi luồng thực thi, không tự đảo các tác động đã phát sinh. Nếu nhánh mới đã ghi định dạng dữ liệu mới, thay đổi schema, gửi message, công khai tệp hay mở rộng quyền, tắt flag không xóa được tác động đó. Phải xác định:

1. Có thể quay về phiên bản cũ mà không làm hỏng dữ liệu đã ghi không?
2. Hai phiên bản có thể cùng đọc/ghi trong giai đoạn chuyển tiếp không?
3. Các job bất đồng bộ được tạo từ nhánh mới sẽ hoàn thành theo hợp đồng nào?
4. Khi cần chặn khẩn cấp, có nên tạm ngừng tạo job và chờ job đang chạy kết thúc hoặc hủy an toàn không?
5. Có bằng chứng xác nhận tắt flag đã có hiệu lực trên toàn bộ instance không?

## 11. Feature flag trong quá trình thay đổi schema, API và chính sách

Sự thay đổi an toàn thường cần nhiều bước: cập nhật schema tương thích ngược, triển khai mã hiểu cả định dạng cũ và mới, chuyển dữ liệu theo lô, thay đổi luồng ghi, kiểm tra, rồi mới loại bỏ đường cũ. Một flag có thể điều phối các bước nhưng không thay thế thiết kế migration.

### 11.1. Mô hình expand–migrate–contract

- **Expand:** thêm trường/schema hoặc API tương thích mà không xóa cấu trúc cũ. Thiết lập bảo vệ cho cả hai định dạng.
- **Migrate:** chuyển hoặc đồng bộ dữ liệu, kiểm tra quyền và tính toàn vẹn của dữ liệu dẫn xuất; có cơ chế tiếp tục khi job thất bại.
- **Switch:** chuyển luồng đọc/ghi dưới flag với cohort rõ ràng; theo dõi chênh lệch nhưng tránh tiết lộ dữ liệu nhạy cảm qua log so sánh.
- **Contract:** khi đã xác nhận không còn phụ thuộc, xóa nhánh và schema cũ, thu hồi credential, route và quy tắc không còn cần thiết.

Một migration không an toàn có thể diễn ra khi nhánh cũ dùng `tenant_id` để lọc dữ liệu còn nhánh mới chỉ dùng `customer_id`. Việc chuyển 1% lưu lượng sang nhánh mới không khiến lỗi chéo tenant nhỏ về hậu quả. Các bất biến phân quyền phải được kiểm thử trước khi kích hoạt.

### 11.2. Nhất quán trong một workflow

Trong các giao dịch nhiều bước như mở tài khoản, phát hành chứng từ hay xuất dữ liệu, thay đổi flag giữa chừng có thể tạo trạng thái không hợp lệ. Có thể sử dụng:

- **Pinned configuration version:** gắn phiên bản cấu hình cho workflow đã khởi tạo, nếu chính sách và rủi ro cho phép.
- **Revalidation at commit:** đánh giá lại quyền, hạn mức và các điều kiện bất biến khi thực hiện bước không thể hoàn tác.
- **Versioned messages:** job/event chứa version hợp đồng dữ liệu để worker xử lý đúng schema.
- **Idempotency và transaction:** tránh request thử lại gây tạo hai giao dịch hoặc hai lần xuất dữ liệu.

Quyết định pin flag cho workflow **không cho phép pin các quyền đã bị thu hồi**. Khi cần thu hồi quyền hoặc chặn một hành động nguy hiểm, chính sách bảo mật hiện hành phải có cơ chế ưu tiên vượt quyết định rollout được lưu từ trước.

## 12. Mối quan hệ giữa flag và cấu hình kiểm soát bảo mật

Một nguyên tắc hữu ích: **flag chọn cách triển khai chức năng; policy xác định điều gì được phép**. Các kiểm soát bắt buộc như xác minh token, kiểm tra quyền theo đối tượng, kiểm tra tenant, giới hạn truy cập tài nguyên và yêu cầu audit không nên trở thành nhánh `if flag then validate else skip`.

### 12.1. Khi buộc phải thử nghiệm một kiểm soát mới

Đôi khi đội bảo mật triển khai dần một **policy mới** hoặc hệ thống đánh giá quyền mới. Khi đó vẫn có thể dùng flag để chọn engine đánh giá, nhưng phải đảm bảo:

1. Không có trạng thái nào tự bỏ yêu cầu xác thực hoặc một bất biến quyền cơ bản.
2. Chính sách trong giai đoạn chuyển tiếp có nguồn sự thật rõ, chủ sở hữu và độ ưu tiên được định nghĩa.
3. Đường `shadow mode` chỉ **so sánh quyết định** và ghi kết quả cần thiết, không tự thực thi `allow` từ engine đang được thử nghiệm.
4. Bất đồng giữa engine cũ/mới được phân loại theo rủi ro; với quyền cao, chọn hành vi đã được duyệt, không mặc nhiên lấy quyết định dễ dãi hơn.
5. Chỉ chuyển sang engine mới khi đã kiểm thử đủ các đường truy cập hợp lệ và các yêu cầu vượt quyền.

Ví dụ, một policy engine mới có thể được chạy song song để so sánh `allow/deny` với engine hiện hành. Kết quả so sánh có ích để tìm lỗi phân quyền, nhưng không nên ghi toàn bộ hồ sơ cá nhân vào log hoặc cấp quyền chỉ vì engine mới nói `allow`.

### 12.2. Ưu tiên và xung đột giữa cấu hình

Thiết kế phải quy định thứ tự ưu tiên dễ hiểu, chẳng hạn:

```text
1. Bất biến bảo mật và luật/chính sách bắt buộc của hệ thống
2. Biện pháp chặn sự cố đang có hiệu lực, có kiểm chứng
3. Kiểm tra quyền theo chủ thể, hành động, tài nguyên, ngữ cảnh
4. Điều kiện sẵn sàng và an toàn của năng lực (capability)
5. Feature flag chọn phiên bản hoặc cohort
6. Sở thích hiển thị của client
```

Đây là mô hình khái niệm; các điểm quyết định thực tế cần có kiểm tra nhất quán và không để thứ tự trong một đoạn `if` tạo đường bypass. Một flag `export_v2_available=true` chỉ mở lựa chọn luồng xuất mới cho chủ thể **đã thỏa** chính sách và các biện pháp chặn đang có hiệu lực.

## 13. Bảo vệ control plane và luồng cập nhật flag

Hệ thống flag là thành phần có thể ảnh hưởng rộng trong production. Cần thiết kế quản trị thay đổi giống các cấu hình rủi ro cao khác:

- **Nguồn cấu hình được kiểm chứng:** TLS, xác thực hai phía hoặc cơ chế ký/xác thực thích hợp; kiểm tra phiên bản, môi trường, application ID và schema.
- **Quyền tối thiểu:** token chỉ đọc cho ứng dụng, giới hạn ứng dụng/môi trường; tách quyền chỉnh sửa, duyệt, phát hành, xóa.
- **Phê duyệt dựa trên rủi ro:** flag liên quan dữ liệu cá nhân, xuất dữ liệu, bảo vệ API hoặc thanh toán cần review; không dựa hoàn toàn vào lời hứa người vận hành.
- **Audit bất biến phù hợp:** ai đổi gì, từ giá trị nào sang giá trị nào, lý do, ticket, approval, thời điểm, phạm vi rollout và tình trạng phân phối.
- **Kiểm soát thay đổi hàng loạt:** hạn chế sửa hàng trăm flag trong một thao tác thiếu kiểm tra, có khả năng so sánh diff và xác nhận hậu quả.
- **Giới hạn API quản trị:** bảo vệ trước credential bị lộ, sử dụng quá mức, thay đổi trái phép; theo dõi sự kiện đăng nhập hoặc chuyển quyền bất thường.
- **Quy trình khẩn cấp:** người trực có thể sử dụng thao tác chặn đã định nghĩa và được ghi nhận; hậu kiểm sau sự cố là bắt buộc.

Đặc biệt, không trộn lẫn **flag bí mật** với **secret**. Nhiều SDK có cơ chế gửi cấu hình xuống client để quyết định giao diện. Một flag mang tên nội bộ, cấu trúc hệ thống hoặc kế hoạch phát hành nhạy cảm có thể bị lộ qua payload đó. API key, mật khẩu và private key phải nằm trong hệ thống quản lý bí mật phù hợp; chúng không phải giá trị của feature flag.

## 14. Quan sát và kiểm toán quyết định flag

Để điều tra một lỗi xảy ra cho 3% tenant, đội vận hành cần biết request đã chạy với **phiên bản mã**, **phiên bản cấu hình**, **biến thể flag** và **ngữ cảnh** nào. Chỉ lưu giá trị hiện tại trong dashboard không đủ vì cấu hình có thể đã đổi sau khi sự cố xảy ra.

Ví dụ sự kiện có cấu trúc (dữ liệu minh họa):

```json
{
  "event_type": "feature_flag.evaluated",
  "timestamp": "2026-12-03T06:10:00Z",
  "service": "report-api",
  "environment": "production",
  "flag_key": "export_v2_available",
  "flag_version": 17,
  "variation": "disabled",
  "decision_source": "verified_cache",
  "evaluation_status": "valid",
  "request_id": "req_93f1",
  "tenant_ref": "tenant_pseudonymous_3c",
  "code_version": "release-2026-12"
}
```

Không cần ghi một sự kiện chi tiết cho **mọi request** nếu điều đó làm quá tải hoặc lộ dữ liệu; có thể dùng metric tổng hợp, tracing có chọn lọc và audit cho quyết định nhạy cảm. Dữ liệu nhận diện chủ thể cần được giới hạn, che hoặc mã giả hóa khi phù hợp; log không nên chứa payload khách hàng, token, secret hoặc danh sách đầy đủ người dùng trong cohort.

Các chỉ số có ích:

| Chỉ số | Phát hiện điều gì? | Cần lưu ý |
| --- | --- | --- |
| Tỷ lệ nhánh bật/tắt theo dịch vụ, môi trường và cohort | Rollout có diễn ra đúng phạm vi không? | Không đưa user ID làm nhãn metric có cardinality vô hạn |
| Tỷ lệ `UNKNOWN`/fallback | SDK hoặc config service có đang gặp lỗi không? | Fallback an toàn có thể vẫn ảnh hưởng tính sẵn sàng |
| Độ trễ cập nhật flag | Kill switch có lan truyền đủ nhanh không? | Phân biệt dashboard đã lưu với instance đã áp dụng |
| Chênh lệch quyết định quyền giữa biến thể | Nhánh mới có thay đổi bất biến chính sách không? | Phải đối chiếu theo request và chủ thể có thẩm quyền |
| Tỷ lệ `deny` và truy cập nhạy cảm theo cohort | Dấu hiệu bypass hoặc báo động giả | Không kết luận chỉ từ số lượng |
| Số flag quá hạn và owner không còn tồn tại | Nợ kỹ thuật và đường thực thi cũ | Gắn kế hoạch xóa, không chỉ cảnh báo |

### 14.1. Quan sát chính hệ thống quan sát

Nếu hệ thống log ngừng nhận các sự kiện đánh giá flag hoặc audit thay đổi cấu hình, đó là tín hiệu về độ bao phủ telemetry. Cần cảnh báo khi thiếu dữ liệu ở nguồn quan trọng, không mặc nhiên coi sự im lặng là hoạt động bình thường. Mọi thông tin dùng để phản ứng sự cố nên có độ trễ và độ tin cậy được mô tả rõ.

## 15. Kiểm thử đầy đủ các trạng thái và đường đi lỗi

Một bài kiểm thử chỉ bật/tắt flag hai lần là chưa đủ. Các trạng thái `ENABLED`, `DISABLED`, `UNKNOWN` phải được kiểm tra cùng danh tính, vai trò, tenant, thời hạn phiên, trạng thái quyền và lỗi hạ tầng.

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Flag bật nhưng người dùng không có quyền API | Request bị từ chối theo authorization |
| Flag tắt nhưng người dùng gửi request thẳng đến endpoint nhánh mới | Không bypass được điều kiện cung cấp tính năng và quyền |
| Client tự thêm `flag=true` hoặc thay cohort | Máy chủ bỏ qua dữ liệu không đáng tin, tự đánh giá |
| Không tải được cấu hình lúc khởi động | Dùng fallback đã duyệt; không vô hiệu kiểm soát bắt buộc |
| Config sai chữ ký, schema, environment | Từ chối sử dụng quyết định, báo lỗi/telemetry phù hợp |
| Cache đã hết hạn và control plane mất kết nối | Tuân thủ TTL và chính sách stale, không giữ allow vô thời hạn |
| Flag thay đổi giữa request và commit | Bất biến quyền và hành động được kiểm tra lại ở điểm thực thi |
| Tenant A thuộc cohort mới, tenant B thuộc cohort cũ | Không có rò rỉ dữ liệu hoặc thay đổi quyền chéo tenant |
| Tắt flag khi còn job nền đang chạy | Job đi theo trạng thái, phiên bản và điều kiện chặn đã thiết kế |
| Kill switch kích hoạt khi một instance tách mạng | Có phương án phát hiện/chặn theo kiến trúc đã kiểm chứng |
| Phân phối hai phiên bản cấu hình khác nhau | Phát hiện drift, không tạo đường quyền dễ dãi |
| Tài khoản chỉ đọc cố sửa flag production | Bị ngăn và ghi audit |
| Hai flag tương tác trong nhánh dữ liệu nhạy cảm | Không bỏ qua xác thực, quota hoặc lọc tenant |
| Rollback khi đã có dữ liệu định dạng mới | Đường cũ tương thích hoặc thao tác nguy hiểm được hoãn |
| Xóa flag sau rollout | Không còn đường cũ truy cập được và không mất kiểm soát bắt buộc |

### 15.1. Kiểm thử thuộc tính bất biến

Thay vì chỉ kiểm thử một tập ví dụ, có thể viết thuộc tính cần luôn đúng:

```text
For every flag_state in {ENABLED, DISABLED, UNKNOWN}:
  For every actor without permission "customer.export":
    For every target tenant:
      export(actor, target, flag_state) must be DENIED

For every valid export:
  returned_records belong to authorized_scope(actor, target)
  security_audit records required decision context
```

Đây là đặc tả khái niệm cho property-based tests hoặc test ma trận, không phải mã chạy trực tiếp. Cần thử cả nhánh API, background worker, event consumer và dữ liệu cache; chỉ test giao diện không đủ.

### 15.2. Kiểm thử diễn tập sự cố

Trong môi trường có kiểm soát, mô phỏng mất kết nối control plane, phân phối cấu hình chậm, cache cũ, rollback không tương thích và người vận hành kích hoạt kill switch. Đo thời gian từ lúc ra quyết định đến lúc tất cả thành phần chịu ảnh hưởng áp dụng trạng thái, đồng thời xác minh không còn tác vụ nhạy cảm vượt qua kiểm soát.

## 16. Quản trị vòng đời để không tích lũy flag nguy hiểm

Mỗi flag mới là một nhánh bổ sung cần review, test và vận hành. Nếu một dịch vụ có (n) flag độc lập cùng ảnh hưởng một luồng, về lý thuyết có thể xuất hiện tới (2^n) tổ hợp boolean; không phải tổ hợp nào cũng hợp lệ, nhưng chi phí nhận thức và kiểm thử tăng rất nhanh.

### 16.1. Hồ sơ tối thiểu của một flag

| Trường | Nội dung nên ghi |
| --- | --- |
| `flag_key` | Tên ổn định, chỉ rõ khả năng, tránh phủ định kép |
| Owner | Người/nhóm chịu trách nhiệm kỹ thuật và nghiệp vụ |
| Loại và rủi ro | Release, experiment, ops, kill switch; tác động thấp/cao |
| Ý nghĩa từng giá trị | Hành vi bật, tắt, không xác định |
| Giá trị mặc định an toàn | Mặc định cho từng môi trường và tình huống lỗi |
| Ranh giới | Dịch vụ, tenant, môi trường, loại dữ liệu hoặc quyền liên quan |
| Điều kiện chuyển trạng thái | Ai duyệt, các test và guardrail bắt buộc |
| Telemetry | Sự kiện, metric, dashboard và cảnh báo |
| Ngày xem xét/gỡ bỏ | Thời hạn flag còn giá trị, hướng xử lý code cũ |
| Runbook | Cách bật/tắt, xác nhận có hiệu lực, phương án khôi phục |

### 16.2. Gỡ flag là một phần của hoàn thành tính năng

Khi rollout hoàn tất và nhánh mới được xác nhận an toàn, hãy chọn **một đường mã chuẩn**, xóa nhánh lỗi thời cùng cấu hình và kiểm thử liên quan đến hành vi không còn tồn tại. Sau đó thu hồi quyền, route, credential, schema hoặc công việc nền chỉ phục vụ nhánh cũ khi không còn phụ thuộc.

Không xóa vội kill switch cần duy trì như một kiểm soát ứng cứu có chủ đích. Các flag vận hành dài hạn phải được review định kỳ như một thành phần của bề mặt tấn công, có owner và chính sách rõ ràng.

## 17. Ví dụ xuyên suốt: rollout hệ thống xuất báo cáo

### 17.1. Tình huống

Nền tảng SaaS có nhiều tenant. Phiên bản `export_v1` tạo báo cáo trong API chính; phiên bản `export_v2` dùng job nền và object storage để xử lý khối lượng lớn. Đội sản phẩm muốn dùng flag `export_v2_available` cho 10% tenant rồi mở rộng. Dữ liệu xuất có thể chứa thông tin cá nhân và tài chính.

**Rủi ro:** worker chạy bằng service account có thể đọc nhiều tenant; link tải báo cáo có thể được cấp cho sai người; job chạy lâu có thể hoàn tất sau khi quyền người yêu cầu đã bị thu hồi; khi flag mất kết nối, hệ thống có thể rơi vào nhánh thiếu quota.

### 17.2. Bất biến và kiến trúc

1. Người yêu cầu được xác thực và có quyền `export` với đúng tenant, loại báo cáo, tập dữ liệu và hạn mức.
2. Backend kiểm tra quyền trước khi tạo job; worker xác minh nguồn tạo job và điều kiện quyền cần thiết trước khi xuất.
3. Mỗi job có `tenant_id`, scope, người khởi tạo, mục đích, phiên bản schema và ID tương quan từ nguồn đáng tin cậy.
4. Quyền đọc DB của worker giới hạn theo chức năng; mỗi truy vấn ràng buộc tenant và phạm vi đối tượng.
5. Tệp kết quả được bảo vệ bằng policy object storage, giới hạn thời hạn, kiểm tra quyền tải lại ở nơi phù hợp và có cơ chế xóa.
6. Mọi đường xuất cần audit và quota; việc đổi flag không bỏ các kiểm soát này.
7. Khi nhánh xuất mới bị nghi có rò rỉ, trạng thái khẩn cấp `paused` chặn tạo job mới; job đang chạy được xử lý theo runbook.

### 17.3. Kế hoạch rollout

| Giai đoạn | Phạm vi | Điều kiện đi tiếp |
| --- | --- | --- |
| Chuẩn bị | Deploy code, flag mặc định tắt cho nhánh mới | Kiểm thử authz, tenant, queue, storage, fallback đạt |
| Canary nội bộ | Tenant thử nghiệm có dữ liệu kiểm soát | Audit đủ, link xuất giới hạn đúng, khôi phục được |
| Nhóm tenant nhỏ | Một số tenant được duyệt | Không có vi phạm quyền, tỷ lệ lỗi và độ trễ trong ngưỡng |
| Mở rộng | Tăng cohort theo từng đợt | Các guardrail, giám sát và khả năng tắt nhanh vẫn hoạt động |
| Hoàn tất | Nhánh mới thành đường chính | Có kế hoạch xóa v1, thu hồi credential/route và gỡ flag |

### 17.4. Sự cố giả định

Giả sử giám sát phát hiện một số URL tải tệp mới không kiểm tra người nhận sau khi link bị chuyển tiếp. Đội ứng cứu cần chặn tạo link và ngăn tải trái phép tại storage/API, xác minh các tệp đã bị truy cập, thu hồi link còn hiệu lực, bảo vệ bằng chứng và xử lý dữ liệu đã có nguy cơ rò rỉ. **Chỉ đặt `export_v2_available=false` không đủ**: các URL đã phát hành và job đang chạy có thể còn tồn tại. Đây là lý do kill switch phải được thiết kế cùng ranh giới quyền và vòng đời dữ liệu, chứ không chỉ chọn biến thể code.

## 18. Bài tập thực hành

### Đề bài

Một dịch vụ thanh toán có hai flag:

- `new_payout_flow`: bật đường chuyển tiền mới, lúc đầu dành cho 5% tenant.
- `skip_step_up_on_trusted_device`: bỏ xác thực tăng cường nếu client gửi `trusted_device=true`.

Khi hệ thống flag timeout, SDK trả `true` cho cả hai flag để tránh ảnh hưởng khả dụng. Tài khoản vận hành có thể sửa bất kỳ flag production nào mà không cần phê duyệt. Không có audit riêng cho lần thay đổi flag. Hai phiên bản của luồng chuyển tiền sử dụng hai cách kiểm tra hạn mức khác nhau, và các job gửi sang queue có thể xử lý sau khi flag đã đổi.

**Yêu cầu:**

1. Liệt kê ít nhất **sáu lỗi thiết kế hoặc đường tấn công**, phân biệt lỗi authorization, ngữ nghĩa flag, control plane và quy trình triển khai.
2. Viết tập bất biến bảo mật cho hoạt động chuyển tiền, gồm quyền, mức bảo đảm của phiên, giới hạn giao dịch, tenant, chống replay và audit.
3. Chọn giá trị mặc định an toàn cho từng flag; đề xuất cách xử lý trường hợp `UNKNOWN` và giải thích vì sao.
4. Đề xuất cách phân cohort và xử lý workflow/job kéo dài, tránh đổi hành vi giữa chừng nhưng vẫn cho phép thu hồi quyền hoặc chặn khẩn cấp.
5. Thiết kế quyền quản lý flag theo vai trò, quy trình phê duyệt và log sự kiện thay đổi trong production.
6. Lập tối thiểu tám ca kiểm thử âm tính, gồm canary, timeout, giả mạo header, queue delay, replay, rollback và lỗi kiểm tra hạn mức.
7. Nêu điều kiện kích hoạt kill switch và những thao tác cần thực hiện ngoài việc đổi flag nếu phát hiện chuyển tiền trái phép.

### Gợi ý đối chiếu

Điểm yếu gồm tin `trusted_device` từ client, dùng flag để tắt kiểm soát bắt buộc, mặc định `true` khi lỗi, khác biệt hạn mức giữa hai nhánh, quyền sửa rộng và thiếu audit, cùng nguy cơ job dài bị thay đổi trạng thái. Chuyển tiền phải được xác thực, ủy quyền theo tài khoản/tenant và hạn mức; step-up lấy tín hiệu đã xác minh từ máy chủ và chính sách, không được client tự cho miễn. Khi không đủ bằng chứng xác thực tăng cường, không thực hiện thao tác nhạy cảm. Flag nhánh mới nên mặc định tắt đến khi được phê duyệt; lỗi cấu hình không làm nhánh cũ được phép bỏ các kiểm soát. Với sự cố, cần xem xét tạm dừng giao dịch, kiểm soát job đang chờ, thu hồi phiên/quyền khi phù hợp, bảo toàn audit và đối soát các giao dịch đã thực thi.

## 19. Checklist review kiến trúc

- [ ] Mỗi flag có owner, loại, ý nghĩa giá trị, phạm vi, rủi ro và ngày gỡ bỏ/xem xét.
- [ ] Các bất biến xác thực, authorization, tenant, dữ liệu và audit được thực thi độc lập với nhánh rollout.
- [ ] Mặc định cho `ENABLED`, `DISABLED`, `UNKNOWN` và cấu hình lỗi đã được chỉ rõ.
- [ ] Không có flag client có thể tự tăng quyền hoặc vô hiệu hóa chính sách phía máy chủ.
- [ ] Control plane có xác thực, quyền tối thiểu, giới hạn môi trường và audit thay đổi.
- [ ] Các thay đổi rủi ro cao có phê duyệt, người chịu trách nhiệm và kế hoạch ứng cứu.
- [ ] SDK kiểm tra cấu hình đúng nguồn, schema, environment, phiên bản và giới hạn cache.
- [ ] Cách dùng flag trong workflow nhiều dịch vụ và job nền duy trì dữ liệu, quyền và ngữ nghĩa nhất quán.
- [ ] Kill switch và đường chặn khẩn cấp được kiểm thử khi dịch vụ flag không khả dụng.
- [ ] Rollout có cohort có kiểm soát, guardrail bảo mật và tiêu chí dừng/rollback rõ ràng.
- [ ] Đã kiểm thử chéo tenant, thiếu quyền, bypass trực tiếp API, stale cache và flag tương tác.
- [ ] Rollback xem xét dữ liệu, queue, tệp, link, schema và tác động đã thực hiện.
- [ ] Log/metric cho phép xác định phiên bản flag khi sự cố xảy ra nhưng không lộ dữ liệu cá nhân hoặc secret.
- [ ] Khi rollout kết thúc, có kế hoạch xóa nhánh cũ, route, quyền và cấu hình không còn sử dụng.

## 20. Ghi nhớ

Feature flag là công cụ **điều khiển quá trình thay đổi**; security default là cam kết rằng hệ thống vẫn tuân thủ các ranh giới và kiểm soát cần thiết khi thiếu thông tin, cấu hình lỗi hoặc chuyển phiên bản. Thiết kế an toàn bắt đầu từ bất biến bảo mật, phân loại ngữ nghĩa flag, chọn mặc định cho trạng thái không xác định, giới hạn quyền sửa control plane và kiểm thử từng đường chuyển trạng thái. Rollout và rollback phải tính cả dữ liệu, job, cache, quyền và tác động đã phát sinh. Một tính năng chỉ thực sự có khả năng tiến hóa an toàn khi đội vận hành có thể **bật, giới hạn, tắt, kiểm chứng và cuối cùng loại bỏ đường cũ** mà không làm mất các chốt bảo vệ nền tảng.
