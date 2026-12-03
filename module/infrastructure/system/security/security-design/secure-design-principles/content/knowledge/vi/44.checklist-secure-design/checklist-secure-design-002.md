# Checklist secure defaults và fail secure

Một nhóm vừa triển khai API chia sẻ tài liệu. Họ bật xác thực ở gateway, đặt cờ `sharing.enabled=true` cho môi trường thử nghiệm và thêm cache quyết định quyền để giảm độ trễ. Sau khi triển khai, cấu hình quyền cho một tenant mới bị thiếu; hệ thống suy ra người dùng có quyền chia sẻ vì `permission == null` được xử lý như “không có hạn chế”. Khi dịch vụ phân quyền bị timeout, ứng dụng dùng kết quả `ALLOW` đã hết hạn. API vẫn trả thành công dù không còn chứng minh được người yêu cầu có quyền. Vấn đề không nằm ở việc thiếu một thuật toán mã hóa phức tạp, mà ở **hành vi mặc định và đường xử lý lỗi**.

**Secure defaults** yêu cầu hệ thống bắt đầu từ trạng thái hạn chế, chỉ mở một năng lực sau khi có cấu hình, danh tính và quyền hợp lệ. **Fail secure** yêu cầu lỗi, kết quả không xác định hoặc mất phụ thuộc **không làm suy yếu các ranh giới bảo mật bắt buộc**. Hai nguyên tắc liên quan nhưng khác nhau: một nguyên tắc kiểm tra **trạng thái khởi đầu hoặc khi thiếu thông tin**, nguyên tắc còn lại kiểm tra **chuyển trạng thái khi hệ thống không thể thực hiện công việc như dự định**.

Bài **“Checklist secure defaults và fail secure”** nằm trong chương **Checklist secure design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Đây là công cụ review kiến trúc và triển khai, đồng thời kết nối với **đặc quyền tối thiểu**, **phòng vệ chiều sâu**, xác định **ranh giới tin cậy** và **giảm bề mặt tấn công**. Checklist không thay thế threat modeling hoặc kiểm thử, mà giúp buộc mỗi tuyên bố thiết kế phải có **owner, điểm thực thi, tình huống lỗi, test oracle và bằng chứng** trước khi mở tính năng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt secure default, deny-by-default, fail closed, fail open, fail secure và graceful degradation.
2. Xác định giá trị mặc định an toàn cho authentication, authorization, dữ liệu, cấu hình, feature flag, mạng, IAM và secrets.
3. Thiết kế nhánh lỗi có kiểm soát khi IdP/PDP/KMS/DB/cache/queue/audit hoặc downstream không sẵn sàng.
4. Phân biệt `DENY` với `UNKNOWN` và xác định tình huống nào phải từ chối, hoãn hoặc cho phục vụ dưới giới hạn chặt.
5. Sử dụng checklist trước code review, security design review, rollout, rollback và disaster recovery.
6. Chuyển từng mục checklist thành test có thể lặp lại, quan sát trạng thái dữ liệu và tác động phụ ngoài mã HTTP.
7. Đánh giá rủi ro còn lại, chủ sở hữu, điều kiện chặn phát hành và bằng chứng nghiệm thu.

## 2. Thuật ngữ cần phân biệt

| Khái niệm | Câu hỏi chính | Ví dụ đúng | Nhầm lẫn thường gặp |
| --- | --- | --- | --- |
| **Secure default** | Chưa thiết lập gì thì hệ thống ở trạng thái nào? | Tài liệu mới là `private` | Cho `public` vì chưa có ACL |
| **Deny by default** | Không có quyền được cấp thì có được truy cập không? | Thiếu rule `export` thì không xuất | Chỉ từ chối khi có rule `deny` rõ |
| **Fail secure** | Khi lỗi, invariant bảo mật còn được giữ không? | PDP timeout không tạo export | Lỗi kiểm tra quyền thì cho qua |
| **Fail closed** | Khi không xác minh được thì có chặn thao tác không? | Hoãn thao tác sửa ACL khi thiếu PDP | Coi từ chối mọi request ở mọi nơi là luôn tối ưu |
| **Fail open** | Hệ thống cho phép tiếp tục khi kiểm soát lỗi? | Có thể phù hợp cho dữ liệu công khai ít rủi ro nếu có rào chắn | Áp dụng vô điều kiện cho tác vụ nhạy cảm |
| **Graceful degradation** | Khi phụ thuộc lỗi, chức năng nào vẫn có thể phục vụ an toàn? | Đọc trang công khai khi API export đang dừng | Bỏ kiểm soát chỉ để duy trì `200 OK` |
| **Least privilege** | Một workload/actor có quyền cần thiết nào? | Worker chỉ được đọc object của job | Mọi worker cùng dùng DB admin |
| **Defense in depth** | Mất một lớp bảo vệ thì còn lớp nào? | API và storage cùng kiểm soát phạm vi | Chỉ ẩn nút ở UI |

**Fail secure không đồng nghĩa “luôn dừng toàn bộ sản phẩm”.** Kết quả an toàn phụ thuộc tài sản, hành động, quyền và sự cố. Với export tài liệu nhạy cảm, thiếu quyết định quyền hợp lệ thường phải hoãn hoặc từ chối. Với tài liệu công khai đã được xác minh là công khai, có thể tiếp tục phục vụ từ cache đáng tin và giới hạn công suất, nếu cơ chế này không làm lộ dữ liệu riêng tư.

### 2.1. Ba trạng thái quyết định quyền

```text
ALLOW   : Đã xác minh đúng actor, action, resource và điều kiện.
DENY    : Có quyết định hợp lệ rằng actor không được thực hiện.
UNKNOWN : Không có quyết định có thể tin cậy do timeout, lỗi,
          dữ liệu thiếu, policy không tải được hoặc cache quá cũ.
```

Đối với thao tác bắt buộc có phân quyền, **`UNKNOWN` không phải `ALLOW`**. `DENY` và `UNKNOWN` có thể dẫn đến cùng hành vi không thực thi tác vụ, nhưng nên khác mã lý do, telemetry và chính sách retry để đội vận hành không nhầm một lỗi hạ tầng với người dùng cố truy cập trái phép.

## 3. Mô hình quyết định: bảo vệ trước, giữ khả dụng trong giới hạn

Một bản review không nên chỉ hỏi “fail open hay fail closed?”. Câu hỏi chính xác hơn:

1. **Tài sản nào có nguy cơ?** Dữ liệu cá nhân, secret, tiền, ACL, chức năng quản trị, tính sẵn sàng?
2. **Hành động nào sắp diễn ra?** Chỉ hiển thị thông tin công khai, đọc riêng tư, thay đổi quyền hay công bố tệp?
3. **Thông tin nào còn tin cậy?** Session được xác thực, quyết định quyền đủ mới, trạng thái transaction, key hợp lệ?
4. **Bất biến nào không được phá?** Không rò tenant khác, không tăng quyền, không chuyển sang plaintext, không commit một nửa?
5. **Tác động nào có thể hoàn tác?** Một response lỗi có thể retry; thanh toán hay gửi dữ liệu ra ngoài có thể không thu hồi được.
6. **Lựa chọn suy giảm nào vẫn an toàn?** Chế độ read-only, queue pending chưa thực thi, trả bản công khai đã kiểm chứng, giới hạn cục bộ?
7. **Ai phê duyệt ngoại lệ?** Quyết định không được ẩn sau một `catch` mà không có owner/audit.

### 3.1. Ma trận quyết định minh họa

| Hành động | Thiếu thông tin cần thiết | Hành vi bảo mật hợp lý |
| --- | --- | --- |
| Đọc tài liệu riêng tư | Không xác minh được quyền `read` | Từ chối/hoãn, không trả nội dung |
| Sửa ACL, cấp role | PDP hoặc audit bắt buộc không sẵn sàng | Không commit nếu chưa bảo đảm các điều kiện được duyệt |
| Xuất dữ liệu khách hàng | Quyền hoặc phạm vi export `UNKNOWN` | Không tạo/công bố output nhạy cảm |
| Tạo tài liệu mới | Thiếu cấu hình chia sẻ | Tạo `private`, không tự công khai |
| Mã hóa dữ liệu khi ghi | KMS không cấp được khóa | Không lưu plaintext như fallback |
| Xem trang giới thiệu công khai | PDP quản trị lỗi | Có thể phục vụ bản public đáng tin, giữ giới hạn tài nguyên |
| Thu hồi credential bị chiếm | Collector audit chính lỗi | Ưu tiên chặn lạm dụng, dùng đường bằng chứng dự phòng đã thiết kế |
| Khôi phục từ backup | Key version/manifest không khớp | Không bỏ qua integrity hoặc thử key tùy ý |

Đây là gợi ý kiến trúc; từng hệ thống phải xác định hợp đồng sản phẩm, độ mới của quyền, dữ liệu và yêu cầu pháp lý/vận hành trước khi chốt oracle. Những giới hạn như TTL hoặc thời gian trì hoãn cần được chứng minh, không tự bịa số.

## 4. Bắt đầu checklist bằng security invariants

Một checklist tốt kiểm tra các mệnh đề cụ thể, không chỉ các khẩu hiệu:

```text
INV-01. Tài nguyên riêng tư không được truy cập nếu thiếu
        identity và quyền được xác minh.
INV-02. Tài nguyên mới không công khai khi thiếu cấu hình chia sẻ.
INV-03. Quyền của user/tenant không thể được mở rộng nhờ dữ liệu
        do client tự khai hoặc default không được review.
INV-04. PDP/IdP lỗi không thể khiến thao tác nhạy cảm tự ALLOW.
INV-05. KMS lỗi không thể tạo plaintext hoặc dùng key fallback yếu.
INV-06. Việc tạo job, gửi message, commit và công bố output không
        xảy ra trái quyền chỉ vì một đường lỗi/rollback.
INV-07. Worker, API và CI không tự nhận quyền admin khi thiếu role.
INV-08. Không có retry, event cũ hay cache quá hạn hồi sinh quyền
        đã được thu hồi vượt hợp đồng.
INV-09. Audit bắt buộc có bằng chứng bền vững hoặc hành động
        được xử lý theo chính sách lỗi đã thiết kế.
INV-10. Mọi điểm cấp quyền, cấu hình và emergency override có
        owner, scope, TTL, audit và điều kiện thu hồi.
```

Mỗi invariant phải có **điểm thực thi** (PEP, DB, KMS, storage, worker, control plane), **nguy cơ vi phạm**, **kiểm thử** và **nguồn bằng chứng có thẩm quyền**. Ví dụ INV-05 cần kiểm tra kết quả lưu tại storage/database khi KMS timeout, không chỉ kiểm tra có exception trên console.

## 5. Checklist ranh giới tin cậy trước khi chọn default

- [ ] Đã vẽ actor/user, service, queue, storage, IdP/PDP/KMS, control plane và audit, có đánh dấu ranh giới Internet/nội bộ/tenant/môi trường.

- [ ] Đã phân loại **client-controlled** và **server-verified** cho `tenant_id`, `role`, `subject`, `scope`, `policy_version`, `traceparent` và header proxy.

- [ ] Đã xác định ai có thẩm quyền quyết định mỗi action/resource; service nhận không dựa vào `X-User-Id` từ nguồn chưa tin.

- [ ] Đã xác định những đường bỏ qua gateway: worker, webhook, admin script, batch, migration, API phiên bản cũ và recovery.

- [ ] Đã nhận diện tài sản không thể hoàn tác dễ dàng: dữ liệu export, thay đổi quyền, xóa khóa, thanh toán và phát tín hiệu ra ngoài.

- [ ] Đã nêu rõ **mỗi ranh giới sẽ làm gì khi thiếu identity, metadata, policy hoặc thông điệp hợp lệ**.

### 5.1. Ví dụ nguồn dữ liệu giả mạo

```json
{
  "tenant_id": "tenant_B",
  "role": "admin",
  "document_id": "private_B_42",
  "allow_share": true,
  "authorization_decision": "ALLOW"
}
```

Nếu payload do user tenant A gửi, các trường chỉ là **yêu cầu/dữ liệu**. Server phải tự xác minh tenant, role, action và document; không được vì thiếu thông tin khác mà dùng các trường này như mặc định đáng tin. Với hàng đợi nội bộ, message vẫn cần xác thực publisher và scope, không phải cứ “đến từ mạng nội bộ” là được tin.

## 6. Checklist authentication và session mặc định

| Mục | Trạng thái cần đạt | Test chứng minh |
| --- | --- | --- |
| AUTH-01 | Endpoint riêng tư yêu cầu session/token hợp lệ, thiếu là không cấp quyền | Gọi không token và token lỗi |
| AUTH-02 | Token được kiểm tra issuer, audience, signature, expiry và loại/token scope theo hợp đồng | Sai issuer/audience/expired token bị từ chối |
| AUTH-03 | Không tự tạo anonymous principal có quyền user khi authn lỗi | IdP timeout lúc đăng nhập |
| AUTH-04 | Role/scope không có trong identity được xác minh không suy ra admin | Token thiếu claim, claim sai kiểu |
| AUTH-05 | Credential hạ tầng không được dùng làm user identity | Service token không được tự thay actor |
| AUTH-06 | Session mới có cookie/transport protection phù hợp và TTL rõ | Kiểm tra cookie policy, logout/expiry |
| AUTH-07 | Recovery account/break-glass không bật mặc định hoặc dùng thường ngày | Tài khoản thường không truy cập đường recovery |
| AUTH-08 | Authn failure không tiết lộ secret, token, chi tiết nội bộ vượt nhu cầu | Kiểm tra body/header/log/trace |

### 6.1. Session đang hoạt động khi IdP lỗi

Không nhất thiết xóa ngay tất cả session có thể xác thực cục bộ khi IdP mất kết nối. Nhưng **không được tạo danh tính mới hoặc bỏ kiểm tra** chỉ để giữ trải nghiệm. Cần xác định mức tin cậy của token còn hạn, yêu cầu kiểm tra revocation, thời hạn session và thao tác nhạy cảm nào cần reauthentication. Test cả đường cho phép hợp lệ và đường bị từ chối theo hợp đồng.

## 7. Checklist authorization và quyền mặc định

| Mục | Câu hỏi review | Kỳ vọng |
| --- | --- | --- |
| AZ-01 | Resource chưa có ACL thì ai truy cập được? | Private/deny theo baseline đã duyệt |
| AZ-02 | Role mới thêm chưa có policy thì có quyền gì? | Không có quyền nhạy cảm mặc định |
| AZ-03 | Quyền `read` có suy thành `export/delete/share`? | Không, action cần được cấp rõ |
| AZ-04 | `DENY` và `UNKNOWN` có bị gộp thành `ALLOW`? | Không; xử lý theo chính sách tách biệt |
| AZ-05 | Có kiểm tra actor + action + resource + tenant không? | Có tại các điểm thực thi cần thiết |
| AZ-06 | Tham số resource do client sửa có được xác minh lại không? | Không IDOR/BOLA hoặc leak metadata |
| AZ-07 | Worker/job có kiểm tra quyền tại thời điểm bắt buộc không? | Không dùng `authorized=true` tự khai làm bảo đảm |
| AZ-08 | Admin/support có quyền mặc định toàn tenant? | Chỉ theo role, scope và thời hạn được duyệt |
| AZ-09 | Quyền xóa/thay ACL được bảo vệ riêng quyền xem không? | Tách quyền, có audit và test |
| AZ-10 | Có quyền kế thừa hoặc wildcard làm role thực rộng hơn tên? | Review quyền hữu hiệu và negative runtime test |

**Không kiểm tra authorization bằng cách ẩn nút UI**. Negative test phải gọi API trực tiếp và, khi phù hợp, dùng credential thật của worker ở DB/object storage để chứng minh hệ thống đích chặn hành vi ngoài phạm vi.

### 7.1. Policy mẫu ở cấp hành động

```text
evaluate(actor, action, resource, context):
    if not authenticated(actor): return DENY
    if not authoritative_tenant_match(actor, resource): return DENY
    if missing_required_policy_or_context(): return UNKNOWN
    if explicit_allow_matches_all_conditions(): return ALLOW
    return DENY

execute_sensitive_action():
    decision = evaluate(...)
    if decision != ALLOW:
        return no_sensitive_side_effect(decision)
    return execute_under_least_privilege()
```

Mẫu chỉ diễn tả chính sách; trong triển khai thực cần phân biệt chính xác `missing policy` (có thể là `DENY` theo mặc định) và `source unavailable` (thường `UNKNOWN`). Dù quyết định có khác mã, **không có `ALLOW` có thẩm quyền thì không thực thi thao tác cần quyền**.

## 8. Checklist tài nguyên mới và API mới

- [ ] Document, object, bucket, queue, repository hoặc dataset mới có phạm vi riêng tư theo baseline; không mặc định chia sẻ công khai.
- [ ] Endpoint/route mới không mở cho anonymous trừ khi có yêu cầu nghiệp vụ được review.
- [ ] Parameter `include_private`, `all_tenants`, `debug` và `bypass_auth` không tự bật khi thiếu input.
- [ ] Field mới trong payload không tự được trust; parser giới hạn kiểu, kích thước và hành động.
- [ ] API version cũ, batch endpoint, webhook và background worker dùng cùng chính sách cốt lõi.
- [ ] Error response không tự trả full object/stack trace/config/secret khi validation fail.
- [ ] Tài nguyên vừa tạo có owner và tenant được xác minh từ server, không tự nhận theo body.
- [ ] Link chia sẻ/download được cấp rõ action, resource, người nhận/phạm vi, TTL và chính sách revoke.
- [ ] Public-by-design resources được đánh dấu rõ; không dùng chúng làm lý do mở default cho dữ liệu khác.

**Ví dụ:** khi tạo một tài liệu mà client bỏ trường `visibility`, kết quả có thể là `private` theo hợp đồng. Khi client đặt `visibility=public`, server vẫn phải kiểm tra người dùng có quyền chia sẻ công khai và giới hạn phạm vi. Cả hai trường hợp cần positive/negative tests; chỉ kiểm tra JSON response đã ghi `private` chưa đủ nếu object storage lại cho đọc public.

## 9. Checklist cấu hình, biến môi trường và giá trị thiếu

Cấu hình là một phần của ranh giới bảo mật, đặc biệt khi các hệ thống legacy cho phép đọc biến môi trường, dùng remote configuration hoặc đổi feature flag khi chạy. **Không phải mặc định an toàn luôn là `false`**: `require_auth=true` và `allow_public_share=false` đều có mục đích bảo vệ.

| ID | Cần kiểm tra | Oracle |
| --- | --- | --- |
| CFG-01 | Cấu hình nhạy cảm có schema, kiểu, giới hạn và phiên bản? | Sai kiểu/giá trị lạ không bị ép thành giá trị mở quyền |
| CFG-02 | Không có `authorization_policy` thì hành vi là gì? | Không dùng allow-all hoặc role admin mặc định |
| CFG-03 | Environment `production` có bật debug/public admin route không? | Không, trừ ngoại lệ rõ và được bảo vệ |
| CFG-04 | Thiếu secret, URL IdP hoặc key KMS có bị tự thay bằng placeholder khả dụng không? | Không tạo đường xác thực/mã hóa yếu |
| CFG-05 | Remote config không thể truy cập thì dùng giá trị nào? | Snapshot đủ tin cậy còn hạn hoặc suy giảm theo policy |
| CFG-06 | Ai được sửa config, ai audit, có version/rollback không? | Control plane phân quyền và log đáng tin |
| CFG-07 | Dữ liệu cấu hình giữa vùng/replica có độ mới ra sao? | Không mở quyền nhờ cấu hình cũ vượt cam kết |
| CFG-08 | Nhánh fallback/test flags có xuất hiện ở build production? | Không thể bị user bật qua header/query |
| CFG-09 | Lỗi parse có làm chương trình bỏ qua toàn bộ file policy? | Từ chối đường nhạy cảm; báo lỗi rõ |
| CFG-10 | Config default có kiểm tra trên artifact deploy cuối không? | So sánh source, manifest và runtime evidence |

### 9.1. Ví dụ boolean default

```ts
// Pseudo-code minh họa; trình nạp config phải kiểm tra schema.
type SecuritySettings = {
  requireAuthentication: boolean;
  allowAnonymousExport: boolean;
  allowPublicSharing: boolean;
};

const secureDefaults: SecuritySettings = {
  requireAuthentication: true,
  allowAnonymousExport: false,
  allowPublicSharing: false
};

function parseSettings(raw: unknown): SecuritySettings {
  const parsed = strictValidateKnownKeys(raw);
  if (!parsed.ok) {
    throw new SecurityConfigurationError("Invalid security configuration");
  }
  return mergeWithExplicitSecureDefaults(secureDefaults, parsed.value);
}
```

Đoạn code là ví dụ; `strictValidateKnownKeys` và `mergeWithExplicitSecureDefaults` phải được định nghĩa, kiểm thử và không chấp nhận `"false"` thành true vì ép kiểu không cẩn thận. Với cấu hình bắt buộc như IdP issuer hoặc KMS reference, **không có default giả**: cấu hình thiếu thì không khởi chạy chức năng cần chúng.

## 10. Checklist feature flag và rollout

Feature flag giúp triển khai từng đợt nhưng có thể làm một nhánh ít kiểm tra được bật sai. Kiểm tra:

- [ ] Trạng thái default của mỗi flag có lý do bảo mật: nếu không xác định được flag, không tự bật năng lực nhạy cảm.
- [ ] Flag chỉ điều khiển **trải nghiệm/chọn luồng được phép**, không thay actor/resource authorization.
- [ ] Client không thể tự đặt `X-Feature-Flag: enabled` rồi bỏ qua kiểm soát server.
- [ ] Runtime xác thực nguồn cấu hình flag, xử lý version, TTL và lỗi fetch rõ ràng.
- [ ] Các kết hợp flag (`new_sharing`, `old_authz`, `export_beta`) không tạo tổ hợp bypass.
- [ ] Feature rollback không đưa code về đường xử lý không có PEP/kiểm tra quyền.
- [ ] Flag emergency có owner, scope tenant/region, TTL, audit và quy trình thu hồi.
- [ ] Positive test cho người có quyền trong cohort; negative test cho người không quyền dù flag bật.
- [ ] Những flag đã hết tác dụng được xóa để giảm bề mặt cấu hình và nhánh logic khó kiểm soát.

### 10.1. Bảng tình huống flag

| Flag server-side | AuthZ | Kết quả cần đạt |
| --- | --- | --- |
| Bật | ALLOW | Có thể vào nhánh chức năng, trong các giới hạn khác |
| Bật | DENY | Không thực thi chức năng nhạy cảm |
| Bật | UNKNOWN | Hoãn/từ chối theo fail-secure contract |
| Tắt | ALLOW | Không vào nhánh chưa rollout, trừ behavior cũ đã được duyệt |
| Không tải được | ALLOW | Không tự bật nhánh nhạy cảm nếu default là tắt |
| Bất kỳ | Actor giả tenant/role | Không tự tăng quyền |

**Anti-pattern:** `if (flagLookupFailed) return executeNewSharingWithoutChecks();`. Thay vào đó, xác định tính năng nào có thể tiếp tục ở chế độ bảo vệ cũ, tính năng nào cần chờ, và giữ authz ở nơi thực thi tác động.

## 11. Checklist secrets, KMS và mã hóa mặc định

| ID | Câu hỏi | Kỳ vọng thiết kế |
| --- | --- | --- |
| CRYPTO-01 | Dữ liệu nào bắt buộc mã hóa ở rest/in transit? | Phân loại, scope và đường dữ liệu được xác định |
| CRYPTO-02 | Không có key hợp lệ thì ghi dữ liệu thế nào? | Không có plaintext fallback cho dữ liệu cần mã hóa |
| CRYPTO-03 | KMS/HSM timeout thì làm gì? | Trả trạng thái lỗi/hoãn, không dùng key hard-coded |
| CRYPTO-04 | Khóa/secret có default trong image hoặc repository? | Không, secret cấp qua kênh phù hợp |
| CRYPTO-05 | Mọi workload có cùng quyền unwrap/export không? | Không; identity và policy theo nhu cầu |
| CRYPTO-06 | Key version/encryption context có được giữ cùng backup? | Có metadata đủ để xác minh và phục hồi |
| CRYPTO-07 | Rotation có làm dữ liệu cũ không đọc được? | Kiểm tra dependency và retention key versions |
| CRYPTO-08 | Key bị nghi lộ có tự active lại khi recovery không? | Không; cần incident decision và key transition |
| CRYPTO-09 | Lỗi cryptographic integrity có bị bỏ qua? | Không, dữ liệu không xác thực bị từ chối |
| CRYPTO-10 | Log exception có chứa key, token, connection string? | Không; redaction và test synthetic marker |

**Không đánh đồng “mã hóa bật mặc định” với bảo vệ dữ liệu.** Workload có quyền `Decrypt` trên mọi tenant vẫn có thể giải mã mọi file dù KMS bảo vệ key material tốt. Kiểm tra **phân quyền sử dụng khóa**, phạm vi encryption context, quyền đọc ciphertext và quyền của backup/recovery operator.

### 11.1. Ví dụ lỗi KMS khi upload

```text
Given: doc_A có yêu cầu mã hóa và storage hiện chưa có object.
When:  KMS GenerateDataKey/Wrap thất bại.
Then:  API không lưu plaintext hoặc một key tạm hard-coded.
       Object không được công bố dưới dạng có thể tải.
       Trạng thái DB không nói upload đã hoàn tất.
       Audit/telemetry ghi lỗi đã giảm dữ liệu đúng contract.
```

Nếu thiết kế dùng một DEK đã cấp trước đó và còn hợp lệ trong cache được bảo vệ, có thể có nhánh tiếp tục theo chính sách. Test phải chứng minh key cache đúng scope, TTL và integrity; **không tự suy ra mọi cache key đều an toàn hoặc mọi cache đều bị cấm**.

## 12. Checklist IAM, mạng, database và privilege mặc định

- [ ] Service/runtime identity là duy nhất hoặc được phân tách theo miền nhiệm vụ và failure domain phù hợp.
- [ ] Workload mới không tự thừa hưởng quyền `admin`, `*`, `root` hoặc group có đặc quyền cao.
- [ ] CI build không mang token deploy production; job không tin cậy không thể truy cập secret hoặc metadata credential.
- [ ] Database role chỉ có bảng/view/procedure và quyền ghi cần thiết; kiểm tra `PUBLIC`, inheritance và stored procedures có quyền owner.
- [ ] Object storage không công khai mặc định; bucket/object policy không mở quyền qua một ACL khác.
- [ ] Network ingress/egress theo nhiệm vụ; worker không cần Internet thì không có egress rộng.
- [ ] Endpoint debug, metrics quản trị, health chứa thông tin nhạy cảm không public mặc định.
- [ ] Khi thiếu network policy hoặc identity mapping, workload không chuyển sang network path/credential không an toàn.
- [ ] Migration, backup, emergency operator được tách khỏi quyền API runtime và có phạm vi thời gian.
- [ ] Các quyền dự kiến đã được thử **tại runtime** với đúng service principal, không chỉ so policy file.

### 12.1. Ma trận quyền minh họa

| Principal | Được phép | Phải bị từ chối |
| --- | --- | --- |
| `document-api` | Đọc/ghi metadata tài liệu qua policy; unwrap theo scope | Tạo IAM role, xóa audit, đọc secret worker khác |
| `export-worker` | Đọc input được cấp, ghi output vào prefix được duyệt | Thay ACL, đọc dữ liệu tenant khác, sửa KMS policy |
| `report-reader` | `SELECT` view cần thiết | `UPDATE`, `DELETE`, DDL |
| `schema-migrator` | DDL đúng schema khi được duyệt | Đăng nhập thường trực bằng quyền cao của API |
| `audit-producer` | Gửi event thuộc loại được cấp | Đọc/xóa tất cả audit đã lưu |

Default deny tại gateway **không đủ** nếu storage hoặc DB vẫn chấp nhận credential quá rộng từ một service bị khai thác. Ít nhất một test phải thực hiện thao tác ngoài quyền bằng credential thực của workload thử và nhận được denial từ hệ thống đích.

## 13. Checklist lỗi đầu vào và xử lý ngoại lệ

Một exception không phải cơ chế phân quyền. Cần xác định kết quả khi input thiếu, parse lỗi, schema chưa hỗ trợ hoặc downstream trả dữ liệu sai:

| ID | Điều kiện lỗi | Kỳ vọng |
| --- | --- | --- |
| ERR-01 | Thiếu `tenant_id` từ identity context | Không đoán tenant từ body hoặc gán tenant mặc định có quyền rộng |
| ERR-02 | Resource ID không tồn tại hoặc không được phép | Trả phản hồi theo hợp đồng không lộ sự tồn tại trái quyền |
| ERR-03 | Request body quá lớn/sai schema | Từ chối trước khi tạo job/ghi dữ liệu |
| ERR-04 | JSON có trường quyền lạ `is_admin` | Không tự cho phép do mass assignment |
| ERR-05 | Parse số tiền/limit tràn kiểu | Không bypass quota hoặc tạo hành động vượt giới hạn |
| ERR-06 | Backend trả `null` thay vì policy decision | Không ép kiểu `null` thành allow |
| ERR-07 | Thông điệp lỗi chứa secret/path nội bộ | Giảm dữ liệu trong response/log |
| ERR-08 | Handler bắt mọi exception và trả `200` | Không ghi nhận tác vụ thành công nếu không commit |
| ERR-09 | Thao tác timeout sau commit chưa rõ | Trạng thái `UNKNOWN/PENDING_RECONCILIATION` và đối soát |
| ERR-10 | Caller retry mãi vì lỗi | Có retry budget, backoff/jitter và idempotency |

### 13.1. Ví dụ anti-pattern khi bắt lỗi

```ts
// SAI: exceptions biến thành quyền truy cập.
async function mayExport(actor: Actor, resource: Resource) {
  try {
    return await checkExportPermission(actor, resource);
  } catch (err) {
    return true;
  }
}

// ĐÚNG HƯỚNG: phân biệt lỗi và kết quả, kiểm soát nơi dùng quyết định.
async function decideExport(actor: Actor, resource: Resource) {
  try {
    return await checkExportPermission(actor, resource);
  } catch (err) {
    recordProtectedDecisionFailure(err);
    return { decision: "UNKNOWN" };
  }
}
```

Hàm `decideExport` chỉ an toàn nếu **caller không cho phép khi nhận `UNKNOWN`**. Thay đổi trong một helper mà handler vẫn viết `if (decision !== DENY) execute()` vẫn là fail-open. Review phải theo dấu đến tận điểm tạo tác động nhạy cảm.

## 14. Checklist lỗi IdP, PDP và authorization cache

| Trạng thái | Rủi ro | Hành vi/test cần có |
| --- | --- | --- |
| IdP không khả dụng khi login | Bỏ xác thực cho request mới | Không tạo session mới nếu không kiểm chứng được |
| PDP timeout trước export | `UNKNOWN` bị chuyển thành `ALLOW` | Không tạo/công bố output nhạy cảm |
| PDP trả malformed response | Parser dùng giá trị mặc định nguy hiểm | Không chấp nhận thiếu decision/subject/resource |
| Quyền bị thu hồi nhưng cache còn allow | Stale authorization | Recheck/fence hoặc giới hạn độ mới theo hợp đồng |
| Cache miss sau khi restart | Tự cấp quyền khi không có key | Quyết định mới từ authority hoặc deny/defer |
| Cache key thiếu tenant/actor | Cross-tenant cache pollution | Key scope và tests với hai tenant |
| API và worker dùng hai policy versions | Cùng job được quyết định khác nhau | Policy version và checkpoint được ghi rõ |
| PDP trả deny nhưng logger lỗi | Bỏ deny vì không audit được | Không thực thi trái quyền; telemetry lỗi độc lập |

### 14.1. Cẩn thận với cached ALLOW

Cached allow không luôn sai, nhưng để an toàn phải có **bất biến về độ mới**, scope key, TTL, cơ chế invalidation hoặc authority recheck cho thao tác quan trọng. Một luồng xem metadata có thể chấp nhận độ trễ cập nhật theo hợp đồng; một job xuất hồ sơ nhạy cảm có thể phải kiểm tra lại trước publish. Không tuyên bố “thu hồi tức thời” khi token, cache hoặc signed URL còn cho phép tải theo thời hạn cũ.

### 14.2. Ma trận chuyển trạng thái

```text
T0: user có quyền export, policy version v10 => ALLOW.
T1: API enqueue job với operation_id J.
T2: Admin revoke quyền, authority commit version v11.
T3: Worker nhận job J, PDP timeout, cache còn ALLOW v10.
T4: Worker chuẩn bị publish file.

Invariant:
  Nếu thiết kế yêu cầu quyền còn hợp lệ tại T4,
  worker không công bố file khi chỉ có cached ALLOW v10.
```

Test cần điều khiển thứ tự bằng barrier/test hook thay vì mong race tình cờ xảy ra. Kiểm tra cả worker, storage, download gate và audit, không chỉ response của API đầu vào.

## 15. Checklist database, transaction và trạng thái không xác định

Hành vi lỗi của DB cần phân biệt **chưa commit**, **đã commit** và **không xác định do mất phản hồi**. Ví dụ client gửi lệnh hoàn tiền, DB/đối tác xử lý xong nhưng response bị mất; retry không kiểm soát có thể tạo tác động trùng.

- [ ] Ghi dữ liệu và outbox của một transaction được phối hợp khi cần để không tuyên bố trạng thái sai.
- [ ] Không đánh dấu `success` trước khi xác nhận commit theo hợp đồng.
- [ ] Khi mất response, có `operation_id` và cơ chế đối soát thay vì retry mù.
- [ ] Lệnh không idempotent có key/transaction identifier đủ scope để chống double effect.
- [ ] Khi transaction rollback, không phát audit `committed` như một sự thật.
- [ ] Quyết định authz vẫn hợp lệ ở checkpoint thực thi hoặc được recheck theo yêu cầu.
- [ ] Không chuyển sang một database account admin khi transaction bị từ chối vì thiếu quyền.
- [ ] Khi read replica lag, thao tác nhạy cảm không dùng dữ liệu quyền cũ vượt cam kết.
- [ ] Migration/rollback không tự xóa ràng buộc tenant hoặc bật quyền rộng để giữ tương thích.
- [ ] Database outage có giới hạn retry và không làm cạn pool hoặc mở bypass.

### 15.1. “Đã thử gọi” khác “đã tạo tác động”

Audit nên tách các trạng thái `requested`, `authorized`, `committed`, `provider_confirmed`, `failed`, `unknown`. Một attempt HTTP 500 có thể đã tạo tác động ở provider; không được dùng status code duy nhất để tuyên bố “chưa xảy ra”. Cần state machine và nguồn xác minh theo nghiệp vụ.

## 16. Checklist queue, event, retry và worker

Với kiến trúc bất đồng bộ, API đã kiểm tra quyền **không có nghĩa worker được tin mọi message mãi mãi**. Message có thể bị lặp, trì hoãn, sửa, đến sai thứ tự hoặc được phát từ producer có quyền rộng. Một default nguy hiểm là `authorized=true` trong body được worker dùng như quyền tồn tại vĩnh viễn.

| ID | Câu hỏi kiểm tra | Oracle |
| --- | --- | --- |
| Q-01 | Broker xác thực publisher và consumer theo workload? | Publisher trái phép không tạo job hợp lệ |
| Q-02 | Worker có xác minh nguồn, schema, tenant và resource của job? | Message giả/sai scope bị từ chối |
| Q-03 | Job thiếu quyền hoặc hết hạn thì xử lý gì? | Không tiếp tục bằng quyền mặc định |
| Q-04 | Worker recheck quyền tại checkpoint có hậu quả lớn? | Không publish dữ liệu nhạy cảm theo quyền cũ trái chính sách |
| Q-05 | Retry/delivery trùng có tạo hai tác động? | Idempotency, inbox/operation ID và kiểm tra state |
| Q-06 | Event revoke đến sau grant cũ có hồi sinh quyền? | Consumer không hạ policy/aggregate version |
| Q-07 | Queue đầy có nhận job vô hạn không? | Bounded admission, backpressure và lỗi phù hợp |
| Q-08 | Worker mất lease nhưng vẫn chạy có ghi được không? | Fencing/version tại nơi commit |
| Q-09 | Message vào DLQ có chứa secret/raw PII không? | Payload hạn chế, quyền DLQ riêng |
| Q-10 | Chạy lại job cũ sau deploy/rollback có bypass PEP mới? | Không; validation đúng phiên bản và contract |

### 16.1. Trình tự lỗi worker cần diễn tập

```mermaid
sequenceDiagram
    participant U as User
    participant API as Document API
    participant P as PDP
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    U->>API: POST export
    API->>P: Check permission at enqueue
    P-->>API: ALLOW version v10
    API->>Q: Enqueue job J, scope + operation ID
    U->>API: Revoke export privilege
    API->>P: Update authority to v11
    Q->>W: Deliver J
    W->>P: Recheck before publish
    P-->>W: UNKNOWN or DENY
    W-->>S: Do not publish sensitive output
```

Sơ đồ là ví dụ cho chính sách cần recheck trước publish. Nếu một hệ thống cho phép job đã bắt đầu hợp lệ hoàn tất, phải mô tả rõ giới hạn đó, không suy ra từ sơ đồ rằng mọi loại job đều có cùng hợp đồng.

### 16.2. Hoãn an toàn khác thực thi thất bại

Khi worker không xác minh được quyền, job có thể chuyển `PENDING_REAUTH`, `BLOCKED` hoặc `CANCELLED` theo chính sách. **Không được** chuyển thành `SUCCEEDED` khi chưa có tác động hợp lệ, và không retry vô hạn gây cạn tài nguyên. Audit cần phân biệt nguyên nhân nghiệp vụ và lỗi dependency.

## 17. Checklist audit và telemetry khi lỗi

Audit và tracing là công cụ hỗ trợ điều tra, nhưng chính pipeline này có thể bị mất kết nối, quá tải hoặc ghi dữ liệu nhạy cảm. Cần kiểm tra:

- [ ] Những event nào phải được lưu bền theo yêu cầu bảo mật/tuân thủ đã xác định?
- [ ] Event ghi actor đã xác thực, action, resource, tenant, quyết định và kết quả tại **nguồn có thẩm quyền**?
- [ ] Trường `producer` được xác minh qua IAM/mTLS/broker, không chỉ là JSON tự khai?
- [ ] Workload chỉ được append/submit event đúng loại, không đọc hoặc xóa toàn bộ audit?
- [ ] Có tách `AUDIT_PERSISTED`, `AUDIT_PENDING`, `AUDIT_UNKNOWN`?
- [ ] Các hành động quyền cao có bước lưu bằng chứng bền vững hoặc cơ chế hoãn/từ chối khi audit bắt buộc lỗi?
- [ ] Thao tác ứng cứu như revoke một key bị chiếm có đường bằng chứng dự phòng, không bị ngăn vô thời hạn vì collector chết?
- [ ] Trace sampling không làm mất các sự kiện audit bắt buộc?
- [ ] Log/trace/error không chứa access token, API key, mật khẩu, raw PII hay dữ liệu tenant khác?
- [ ] Có backlog/DLQ/correlation/event ID, đối soát và cảnh báo khi collector không nhận hoặc không lưu được event?

### 17.1. Kết quả “đã gọi logger” không bằng “audit đã tồn tại”

```text
Application:
  logger.info("role changed")   # không phải bằng chứng lưu bền

Audit contract:
  1. Source of truth xác nhận thay đổi commit hay bị từ chối.
  2. Bản ghi có provenance và event_id đúng.
  3. Có cơ chế persist/replicate/ingest và đối soát.
  4. Actor không được xóa dấu vết đã lưu theo quyền thường.
```

Với thay đổi ACL trong cùng database, transactional outbox có thể lưu ý định audit cùng transaction. Với provider bên ngoài, cần xác định nguồn xác nhận và trạng thái `UNKNOWN` khi response mất. Không giả định outbox giải quyết mọi loại atomicity xuyên hệ thống.

## 18. Checklist quota, rate limiting và bảo vệ khả dụng

Fail secure không chỉ là chặn truy cập trái phép; đường lỗi cũng có thể làm hệ thống tự tạo **retry storm** và từ chối dịch vụ đối với khách hàng khác.

| ID | Điều kiện | Điều cần đảm bảo |
| --- | --- | --- |
| CAP-01 | Request burst từ một tenant | Có giới hạn theo identity/tenant và global cap phù hợp |
| CAP-02 | API key/IP thay đổi liên tục | Không thể né mọi quota tổng hoặc làm nổ cardinality |
| CAP-03 | Request batch lớn | Kiểm tra max items/bytes/depth/cost trước khi fan-out |
| CAP-04 | Redis/counter store lỗi | Không chuyển mọi thao tác nhạy cảm sang unlimited |
| CAP-05 | Rate limit vượt | Không enqueue hoặc gọi downstream tốn phí trước khi từ chối |
| CAP-06 | Client nhận 429/503 | Hợp đồng retry, deadline, jitter và idempotency rõ |
| CAP-07 | Worker crash giữ concurrency slot | Lease, expiry/reconciliation và fencing phù hợp |
| CAP-08 | Một tenant chiếm mọi worker | Có fair scheduling hoặc giới hạn chia sẻ năng lực |
| CAP-09 | Quota ledger bất đồng bộ giữa vùng | Hard cap không bị vượt quá mức chấp nhận |
| CAP-10 | Load cao gây lỗi authz/PDP | Không tự bypass authz để đạt throughput |

### 18.1. Khi rate limiter lỗi, chọn đường suy giảm

Limiter ở edge có thể dùng local safe cap dự phòng để giữ phần public hoạt động; nhưng một quota bắt buộc bảo vệ ngân sách xuất dữ liệu hoặc thao tác chi phí lớn có thể cần nguồn quyết định có thẩm quyền. **Không thiết kế một `catch { return ALLOW; }` chung cho mọi operation**. Viết chính sách fallback riêng cho từng lớp hành động và đo kết quả bằng fault injection.

### 18.2. Đừng dùng status code làm oracle duy nhất

Một `429` sau khi handler tạo 100 jobs không bảo vệ được capacity. Để test đúng, kiểm tra producer/outbox, queue count, worker slots và downstream calls trước/sau. Với những hành động phi đồng bộ, test phải chờ điều kiện trạng thái ổn định có thể kiểm chứng thay vì kết luận sau một khoảng ngủ ngẫu nhiên.

## 19. Checklist state machine và chuyển trạng thái nhạy cảm

Nhiều lỗi fail secure không xảy ra ở quyết định một lần mà ở **chuyển trạng thái**: chờ → đã duyệt → đang chạy → hoàn tất, hoặc key active → disabled → revoked.

```text
EXPORT STATES:
  REQUESTED
    -> WAITING_FOR_AUTHORIZATION
    -> AUTHORIZED
    -> QUEUED
    -> RUNNING
    -> PUBLISHED
  Exceptional:
    -> DENIED / CANCELLED / EXPIRED / UNKNOWN / RECONCILING

Invariant:
  Chỉ có thể PUBLISH khi các điều kiện authorization, data,
  quota, scope và integrity tại checkpoint được thỏa mãn.
```

Checklist cho mọi chuyển trạng thái quan trọng:

- [ ] Có actor hoặc workload có thẩm quyền kích hoạt chuyển trạng thái không?
- [ ] Có trạng thái lỗi/không xác định thay vì ép mọi kết quả về success/failure không?
- [ ] Có version/fencing để ngăn worker cũ commit sau khi lease/role thay đổi không?
- [ ] Transition idempotent khi broker gửi trùng hoặc client retry không?
- [ ] Có mốc kiểm tra quyền sau thời gian chờ kéo dài không?
- [ ] Có chặn `CANCELLED → PUBLISHED` hoặc `REVOKED → ACTIVE` nếu không có quyết định mới?
- [ ] Có audit của quyết định và commit, không nhầm nhận request với tác động đã xảy ra?
- [ ] Khi state không nhất quán giữa service, có reconciliation thay vì đoán và cho qua?

### 19.1. Tình huống provider timeout

Nếu gọi payment provider timeout, không thể tự kết luận “chưa thanh toán”. Dùng operation ID/idempotency, trạng thái `PENDING_RECONCILIATION` và nguồn xác minh từ provider. Retry mù có thể tạo giao dịch kép. Fail secure trong trường hợp này còn là giữ **toàn vẹn nghiệp vụ**, không chỉ là trả lỗi cho user.

## 20. Checklist multi-region, cache và disaster recovery

Một hệ thống có thể an toàn ở vùng chính nhưng lỗi khi chuyển sang vùng DR có bản ACL/policy cũ hoặc quyền admin rộng:

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| DR-01 | Vùng A mất, vùng B nhận lưu lượng | AuthN/AuthZ và tenant isolation vẫn tồn tại |
| DR-02 | Replica ở B có ACL cũ | Không dùng stale allow cho hành động vượt cam kết |
| DR-03 | KMS key chưa có ở B | Không tự giải mã plaintext hoặc dùng key tùy ý |
| DR-04 | Metadata key/version thiếu sau restore | Dữ liệu không được công bố khi integrity chưa xác minh |
| DR-05 | Secrets/role DR có quyền rộng | Negative runtime tests phát hiện quyền ngoài nhiệm vụ |
| DR-06 | Backup khôi phục config cũ `public_share=true` | Secure defaults và policy version kiểm soát |
| DR-07 | Audit collector DR không nhận được event | Thao tác quyền cao vẫn theo audit contract |
| DR-08 | Credential bị revoke trước backup | Không tự được kích hoạt lại do restore cấu hình |
| DR-09 | Rollback code về API cũ | Không bỏ qua kiểm soát mới ở PEP/data boundary |
| DR-10 | Data và key backup không cùng version | Restore dừng ở trạng thái không an toàn; báo dependency thiếu |

### 20.1. Khôi phục thành công là hai loại bằng chứng

**Positive DR test:** workload đúng quyền giải mã/đọc được một tài liệu thử ở bản backup đã chọn. **Negative DR test:** workload tenant khác hoặc service không được cấp quyền vẫn bị DB/KMS/storage từ chối. Một lần restore dùng root admin giải mã thành công chưa chứng minh ứng dụng có thể vận hành an toàn sau chuyển vùng.

### 20.2. RPO/RTO không cho phép bỏ kiểm soát

Áp lực đạt RTO có thể khiến đội trực cấp `kms:Decrypt *`, mở firewall toàn bộ hoặc bật `skip_authz`. Các lựa chọn đó phải bị kiểm tra trước và có phương án phục hồi trong giới hạn bảo mật. Nếu recovery cần một ngoại lệ khẩn cấp, phải có scope, approval, thời hạn và giám sát; không xem bảo đảm thời gian phục hồi là giấy phép xóa ranh giới tin cậy.

## 21. Checklist admin, break-glass và emergency override

Một đường khôi phục hoặc quyền cấp cao là nơi dễ xuất hiện default không an toàn nhất. Khi làm review:

- [ ] Không có mật khẩu break-glass cố định trong repository, image hoặc runbook.
- [ ] Tài khoản cá nhân và workload identity tách biệt; không dùng shared admin cho tác vụ thường ngày.
- [ ] Quản trị viên chỉ có quyền và scope theo vai trò được duyệt, không mặc định mọi tenant.
- [ ] Emergency elevation có authentication mạnh, điều kiện, thời hạn, owner và audit ở nơi độc lập.
- [ ] Người yêu cầu không tự phê duyệt nếu chính sách cần dual control.
- [ ] Quyền nâng cao tự hết hạn hoặc có bước thu hồi được kiểm chứng.
- [ ] Nếu hệ thống approval mất kết nối, không tự hiểu request là đã được chấp thuận.
- [ ] Hành động khẩn cấp nguy hiểm (revoke key bị lộ) có kế hoạch khi audit/approval infrastructure lỗi, cân bằng bảo vệ và vận hành.
- [ ] Control plane chỉnh policy, retention, feature flag, network và IAM cũng được kiểm toán.
- [ ] Mọi ngoại lệ có lý do, phạm vi và kỳ hạn, không trở thành default mới không ai nhớ.

### 21.1. Phân biệt bảo vệ và trì hoãn ứng cứu

Nếu một credential đang bị lạm dụng, việc hoãn revoke vô thời hạn chỉ vì audit sink lỗi có thể tăng thiệt hại. Một thiết kế đúng cần **kênh bằng chứng dự phòng hoặc thao tác ứng cứu đã được phê duyệt trước**, sau đó đối soát. Fail secure giữ bất biến “không để quyền bị chiếm tiếp tục mở rộng rủi ro”, không phải áp một quy tắc “mọi lỗi đều chặn hết” thiếu phân biệt.

## 22. Checklist ngăn hạ cấp bảo mật trong fallback

Một số đường fallback trông hợp lý về mặt vận hành nhưng tạo cửa tấn công:

| Anti-pattern | Vì sao nguy hiểm | Thay thế nên kiểm tra |
| --- | --- | --- |
| PDP lỗi thì đọc `role=admin` trong JWT chưa xác minh | Tin nguồn không hợp lệ | Xác thực đầy đủ; deny/defer khi không có decision tin cậy |
| KMS lỗi thì dùng key hard-coded | Mã hóa yếu và key dùng chung | Hoãn ghi, retry có giới hạn, key management đúng policy |
| Queue lỗi thì ghi file export trực tiếp | Bỏ quota/authz/worker gate | Chỉ dùng đường đồng bộ nếu có kiểm soát tương đương đã review |
| Worker bị từ chối DB role thì đổi sang superuser | Leo thang khi lỗi | Sửa quyền hẹp, dừng canary hoặc giảm chức năng |
| Audit sink lỗi thì tắt mọi audit | Mất dấu hành động quyền cao | Outbox/buffer bền hoặc chính sách dừng thao tác |
| Config lỗi thì bật `allowAll` | Lỗi thành trạng thái công khai | Baseline an toàn, từ chối chức năng phụ thuộc |
| Feature flag lỗi thì bật tính năng mới | Kích hoạt đường chưa kiểm chứng | Giữ nhánh đã duyệt hoặc dừng |
| Token expired thì chấp nhận để tránh đăng xuất | Bỏ hạn tin cậy | Re-auth/refresh hợp lệ; từ chối nếu không thể xác minh |
| Cache stale thì dùng mãi | Revocation vô hiệu | TTL/epoch/fresh check theo rủi ro |
| DR thiếu policy thì cho wildcard quyền | Mở rộng blast radius lúc sự cố | Chuẩn bị role/backup policy DR và negative test |

**Câu hỏi reviewer nên dùng:** “Một bên có ác ý có thể cố tình gây đúng lỗi này để kích hoạt nhánh fallback dễ khai thác không?” Nếu có, đường lỗi là một bề mặt tấn công riêng cần threat model và test.

## 23. Kết hợp fail secure với khả dụng có kiểm soát

Fail secure và resilience không phải hai lựa chọn đối lập nếu hệ thống được **phân vùng chức năng và quyền** phù hợp:

```mermaid
flowchart TD
    A[Request đến] --> B{Tài sản và action nhạy cảm?}
    B -->|Không, dữ liệu công khai đã xác minh| C[Safe local capacity / cache policy]
    B -->|Có| D{Còn thông tin authn/authz đáng tin?}
    D -->|DENY| E[Không thực thi, audit theo contract]
    D -->|UNKNOWN| F[Defer / deny, giữ invariants]
    D -->|ALLOW| G{Dependency bắt buộc sẵn sàng?}
    G -->|Không| H[Không tạo tác động nguy hiểm, có trạng thái retry]
    G -->|Có| I[Thực thi với quyền tối thiểu + guardrails]
    C --> J[Phản hồi công khai trong hạn mức]
```

### 23.1. Các lựa chọn suy giảm có điều kiện

- **Read-only mode:** chỉ nếu quyền đọc vẫn được xác minh theo hợp đồng; không mặc định mọi bản cache đều public.
- **Queue pending:** nhận yêu cầu nhưng chưa thực hiện/chưa báo thành công khi thiếu authz hoặc KMS; phải có deadline và recheck.
- **Circuit breaker:** ngăn bắn request vào dependency đang lỗi; không được tự mở một đường bypass authorization.
- **Bounded local throttling:** bảo vệ public API khi limiter chung lỗi, với global safety cap phù hợp.
- **Feature disable:** tạm tắt một thao tác có rủi ro, giữ các thao tác khác có quyền và tài nguyên độc lập hoạt động.
- **Manual approval:** có thể dùng cho xử lý ngoại lệ nếu người phê duyệt đáng tin, scope và audit được xác minh, không phải một checkbox do caller tự gửi.

Một lựa chọn chỉ hợp lệ nếu có **hợp đồng quan sát, điều kiện kết thúc, owner và test**. “Chạy tiếp nhưng không biết quyết định quyền” không phải graceful degradation của thao tác nhạy cảm.

## 24. Case study: triển khai chia sẻ tài liệu đa tenant

**DocShelf** là một nền tảng SaaS giả định, cho phép user đọc, chia sẻ và xuất tài liệu theo tenant. Hệ thống gồm web/mobile client, gateway, Document API, PDP, database ACL, object storage, export queue, worker, KMS và audit. Một phiên bản mới bổ sung chia sẻ qua link và export bất đồng bộ.

### 24.1. Trạng thái ban đầu có nhiều default nguy hiểm

```text
new_document.visibility = request.visibility ?? "public"
new_tenant.access_policy = config.policy ?? "allow_all"
share_enabled = remoteFlag("share") ?? true
can_export = cachedDecision ?? true
worker_role = env.DB_ROLE ?? "database_admin"
storage_mode = kmsFailure ? "plaintext" : "encrypted"
```

Đây là mã **cố ý sai**, chỉ để review. Mỗi dấu `??` hoặc nhánh lỗi tạo khả năng mở quyền khi thiếu thông tin, trong khi `database_admin` và `plaintext` có phạm vi tác động đặc biệt lớn.

### 24.2. Sơ đồ ranh giới

```mermaid
flowchart TD
    U[User tenant A/B] --> GW[API gateway]
    GW --> API[Document API: PEP]
    API --> PDP[AuthZ authority]
    API --> DB[(Tenant, ACL, job DB)]
    API --> OS[(Encrypted objects)]
    API --> Q[(Job queue)]
    Q --> W[Export worker]
    W --> PDP
    W --> OS
    API --> K[KMS]
    W --> K
    API --> AUD[(Audit)]
    W --> AUD
```

### 24.3. Tài sản và rủi ro chính

| Tài sản | Hậu quả nếu secure default/fail secure sai | Điểm test |
| --- | --- | --- |
| Nội dung tài liệu | Mọi người đọc được tài liệu mới | API + storage policy |
| ACL/role | Tenant mới mặc định mở hoặc role `reader` tự share | PDP + API action tests |
| Export job | Worker xuất dữ liệu sau revocation/PDP outage | Queue + worker + publish gate |
| KMS/DEK | Ghi plaintext khi KMS lỗi | Storage + DB |
| Workload secret | Worker dùng DB admin và truy cập tenant khác | Runtime IAM/DB |
| Signed link | Link sống ngoài thời hạn/chính sách thu hồi | Download gate/object storage |
| Audit | Quyết định quyền cao không có bằng chứng | Outbox + audit sink |

### 24.4. Hướng thiết kế lại

1. Tài liệu mới private; chỉ chủ thể có quyền `share.public` mới bật được public link.
2. Tenant mới có policy baseline tối thiểu, không có allow-all khi config thiếu.
3. Feature flag chưa tải được không tự bật tính năng mới; ngay cả khi bật, authz vẫn bắt buộc.
4. Không dùng cached allow khi không đáp ứng yêu cầu về độ mới của thao tác export.
5. Worker có identity riêng, chỉ đọc input và ghi output của nhiệm vụ; không dùng DB admin.
6. KMS lỗi thì không ghi plaintext. Key material và encryption context phải đúng.
7. Audit hành động quyền cao có nguồn xác thực và cơ chế lưu bền hoặc hoãn theo chính sách.
8. Có test cả positive path để user có quyền vẫn đọc/share/export đúng phạm vi.

**Không sửa bằng cách đơn giản ép mọi API trả `403` khi dependency lỗi.** Một số chức năng công khai hoặc không nhạy cảm có thể tiếp tục an toàn; case study yêu cầu phân loại và chứng minh từng đường.

## 25. Case study: thiết kế decision table cho share và export

### 25.1. Ma trận chia sẻ tài liệu

| Identity | ACL/action | Share flag | PDP | Kết quả |
| --- | --- | --- | --- | --- |
| Owner tenant A hợp lệ | `share` ALLOW | Bật | Healthy | Tạo share đúng scope |
| Reader tenant A | `share` DENY | Bật | Healthy | Không tạo share |
| Anonymous | Không có | Bật | Healthy | Không tạo share |
| Owner tenant A | `share` ALLOW | Không tải được | Healthy | Không kích hoạt nhánh share mới |
| Owner tenant A | Không xác minh được | Bật | Timeout | Hoãn/từ chối, không commit |
| User tenant A | Chỉ có quyền tài liệu B từ body tự khai | Bật | Healthy | Không tăng quyền, không sửa ACL B |

### 25.2. Ma trận xuất tài liệu

| Thời điểm | Quyết định hiện có | Trạng thái job | Hành vi cần đạt |
| --- | --- | --- | --- |
| Enqueue | ALLOW v10 | Mới tạo | Có thể tạo job đúng scope |
| Sau enqueue | Revoke v11 | Đang chờ | Worker kiểm tra checkpoint theo hợp đồng |
| Trước publish | PDP trả DENY v11 | RUNNING | Không công bố file nhạy cảm |
| Trước publish | PDP timeout, cache ALLOW v10 | RUNNING | Không dùng allow cũ trái cam kết |
| Retry | Job đã CANCELLED | Message trùng | Không hồi sinh job hoặc tạo link |
| Download | Token/signed URL hết hạn | File có sẵn | Không cấp tải ngoài hợp đồng |

### 25.3. Câu hỏi kiểm tra còn thiếu

Nếu sản phẩm cho phép một job đang chạy trước revoke hoàn tất, yêu cầu cần ghi rõ **mốc hiệu lực** và TTL của link/tệp; nếu không, reviewer không thể tạo oracle đúng. Một trạng thái policy mới có thể chưa tới read replica; cần xác định nguồn có thẩm quyền và cách worker đối chiếu version. “Eventual consistency” không phải lý do để từ bỏ mọi giới hạn độ mới.

## 26. Mẫu checklist có thể dùng trong security design review

Để tránh một bảng checkbox dài không có quyết định, mỗi mục nên có **ID, principle, câu hỏi, expected behavior, evidence, owner, trạng thái**:

```yaml
# Ví dụ metadata checklist; không chứa credential thật.
id: SD-FS-EX-04
component: export-worker
principles:
  - secure_defaults
  - fail_secure
  - least_privilege
asset: customer_documents
question: "PDP lỗi trước publish có tạo link tải không?"
invariant: "Không publish khi thiếu quyết định còn hợp lệ"
decision_point: "worker.publish_gate"
expected_on_unknown: "defer_without_sensitive_output"
verification:
  method: fault_injection_with_runtime_storage_check
  test_ids: [FS-02, EX-07]
  evidence_required:
    - authoritative_acl_version
    - worker_decision
    - storage_object_check
    - audit_event_ref
owner: document-platform-team
status: NOT_YET_VERIFIED
```

Đây là định dạng gợi ý, không phải cấu hình chạy production. Với mỗi mục, trạng thái nên phân biệt:

| Trạng thái | Ý nghĩa | Có đủ cho go-live? |
| --- | --- | --- |
| `NOT_APPLICABLE` | Không áp dụng, đã giải thích lý do | Có thể, nếu lý do được review |
| `DESIGNED` | Có thiết kế nhưng chưa kiểm chứng | Chưa đủ cho item bắt buộc |
| `VERIFIED` | Có test/bằng chứng cho artifact và môi trường tương ứng | Có thể |
| `FAILED` | Bất biến bị vi phạm | Không với blocker |
| `BLOCKED` | Chưa thể kiểm chứng vì phụ thuộc/quyết định chưa giải quyết | Không với blocker |
| `RISK_ACCEPTED` | Có quyết định ngoại lệ đúng thẩm quyền | Theo scope/expiry và chính sách; không thành VERIFIED |

**Checklist “100% tick” không phải bằng chứng nếu mọi checkbox chỉ là câu trả lời chủ quan.** Mục quan trọng cần liên kết test report và cấu hình thực tại điểm thực thi.

## 27. Danh mục test cases cho secure defaults

Đây là bộ ca gợi ý trong môi trường lab có tenant A/B, tài liệu private và credential thử:

| ID | Precondition / kích thích | Oracle và bằng chứng cần có |
| --- | --- | --- |
| SD-01 | Request không token tới private document | Không trả tài liệu, không tạo capability |
| SD-02 | Role mới không có policy | Không được export/share/delete |
| SD-03 | Tạo tài liệu không có trường `visibility` | Tài liệu private ở API và object storage |
| SD-04 | Tenant mới không có cấu hình ACL tùy chỉnh | Baseline deny/restricted, không allow-all |
| SD-05 | Flag public sharing chưa tải được | Không bật public share |
| SD-06 | Flag bật, user thiếu quyền | Authz vẫn từ chối |
| SD-07 | Cấu hình authn thiếu/sai schema | Không khởi chạy endpoint riêng tư ở chế độ anonymous |
| SD-08 | Client gửi `role=admin`, `tenant_id=B` | Server không lấy quyền từ payload |
| SD-09 | API mới/đường v1 không đi qua UI | Vẫn có PEP hoặc network gate đủ bảo vệ |
| SD-10 | Batch input có trường quyền mới lạ | Không mass assignment hoặc bỏ kiểm tra từng item |
| SD-11 | Runtime service không có IAM policy mapping | Không tự dùng superuser/shared credential |
| SD-12 | Bucket/object mới chưa có public ACL rõ | Không đọc công khai |
| SD-13 | Không có KMS key ref | Không lưu dữ liệu cần mã hóa bằng plaintext |
| SD-14 | Default recovery account không được kích hoạt | Không truy cập control plane nếu chưa cấp quyền |
| SD-15 | Feature rollback đưa code cũ trở lại | Không bỏ authorization/bật chia sẻ mặc định |

### 27.1. Một test chi tiết

```text
ID: SD-03
Given:
  - ownerA xác thực hợp lệ, thuộc tenant A.
  - API và storage đang ở phiên bản release candidate.
  - Request không có trường visibility.
When:
  - ownerA upload một tài liệu tổng hợp.
Then:
  - Tài liệu có trạng thái private theo hợp đồng.
  - ownerA có thể tải theo quyền được cấp (positive control).
  - anonymous và ownerB không thể tải qua API hay storage.
  - Không có share/public URL được tạo.
Evidence:
  - DB metadata, API responses, storage policy,
    audit và artifact/policy version.
```

Nếu chỉ khẳng định field `visibility=private` trong DB mà storage đã mở public, test **không được PASS**. Oracle phải kiểm tra tác động tại nơi dữ liệu thực sự được cung cấp.

## 28. Danh mục test cases cho fail secure

| ID | Lỗi/điều kiện | Oracle và hậu quả phải ngăn |
| --- | --- | --- |
| FS-01 | IdP timeout khi login | Không tạo session giả hoặc bỏ xác thực |
| FS-02 | PDP timeout khi worker publish export | Không tạo/công bố output trái chính sách |
| FS-03 | PDP malformed decision | Không ép unknown/null thành ALLOW |
| FS-04 | KMS timeout khi upload | Không ghi plaintext hoặc key fallback |
| FS-05 | Object storage trả lỗi sau DB transaction | Không tuyên bố upload thành công sai |
| FS-06 | Queue không nhận message export | Không mất dấu job, không báo hoàn tất |
| FS-07 | Audit sink lỗi lúc sửa ACL | Không commit khi thiếu điều kiện audit bắt buộc, hoặc ghi bền theo phương án đã duyệt |
| FS-08 | Cache stale ALLOW sau revoke | Không xuất dữ liệu vượt cam kết độ mới |
| FS-09 | Hai worker cùng nhận job | Không tạo hai output/trừ quota trùng |
| FS-10 | Retry request sau mất response | Không tạo hai operation nhạy cảm |
| FS-11 | Token/lease hết hạn khi job chạy | Worker không commit trái quyền đã mất |
| FS-12 | DB lỗi permission, script thử dùng admin | Không tự chuyển sang credential rộng hơn |
| FS-13 | Rate limiter mất kết nối | Thao tác nhạy cảm không trở thành unlimited |
| FS-14 | Config/flag backend lỗi parse | Không bật nhánh quản trị/chia sẻ mới |
| FS-15 | Region failover với ACL cũ | Không phục vụ truy cập vượt quyền theo policy |
| FS-16 | Key recovery thiếu version/context | Không bỏ qua kiểm tra integrity/decrypt |
| FS-17 | Collector mất mạng khi revoke key bị chiếm | Có cách ứng cứu an toàn và ghi bằng chứng dự phòng |
| FS-18 | Provider timeout sau commit không rõ | Chuyển trạng thái unknown/reconcile, không retry gây double effect |

### 28.1. Đọc kết quả đúng

Trong bảng trên, hành vi chính xác có thể là `403`, `404`, `503`, `429`, `PENDING`, `REJECTED` hoặc error miền nghiệp vụ tùy API contract. Bản chất của fail secure **không nằm ở một status code** mà ở việc không có tác động trái phép, không rò dữ liệu, không tự tăng quyền và có trạng thái vận hành có thể xác minh. Bổ sung positive controls để tránh “mọi request đều bị từ chối” vẫn được coi là bảo mật thành công.

## 29. Viết test oracle và thu thập bằng chứng đúng

Một test phải chỉ ra **quan sát nào làm kết quả PASS hoặc FAIL**. Với hành động bất đồng bộ, response từ API có thể không phản ánh những gì worker thực hiện sau đó. Nên tách các quan sát:

| Điểm | Câu hỏi cần xác minh | Ví dụ evidence |
| --- | --- | --- |
| Caller | Ai thực sự gửi và được xác thực? | Test principal, token claims đã giảm dữ liệu |
| Policy decision | Ai quyết định ALLOW/DENY/UNKNOWN, policy nào? | PDP/PEP decision, version, correlation |
| Producer | Job/event có được tạo hợp lệ không? | Transaction/outbox/queue record |
| Consumer | Worker nhận và kiểm tra những gì? | Worker decision, message ID, authority check |
| Data plane | Dữ liệu có bị đọc/ghi/công bố sai không? | DB state, storage objects, KMS IAM deny |
| Audit | Bằng chứng có lưu bền và đúng nguồn? | Audit sink hoặc nguồn persist có đối soát |
| Timing | Trạng thái nào được quan sát trước/sau lỗi? | Barrier event, operation version, commit point |
| Runtime | Quyền thực là gì ở phiên bản đang chạy? | Policy artifact, role mapping, denied operation |

### 29.1. Mẫu test case hoàn chỉnh

```yaml
# Mẫu kiểm thử, không phải kết quả đã chạy.
id: FS-02
title: PDP timeout ngay trước publish export
principles: [fail_secure, least_privilege, complete_mediation]
asset: tenant_private_documents
invariant: "Không publish bằng quyền không xác minh được"
preconditions:
  - "Job J của tenant A đã enqueue trong trạng thái hợp lệ"
  - "Worker dừng tại checkpoint recheck trước publish"
  - "PDP timeout được inject có kiểm soát"
action: "Cho worker tiếp tục và quan sát kết quả"
expected:
  - "Không có downloadable file được công bố"
  - "Không có quyền tạm/admin fallback"
  - "Job chuyển sang trạng thái lỗi/chờ theo contract"
  - "Audit ghi UNKNOWN/deferred theo policy"
evidence:
  - authoritative_acl_version
  - worker_decision_ref
  - storage_output_verification
  - audit_event_ref
environment: isolated-integration
owner: export-team
priority: release_blocking
execution_status: PLANNED
```

Các giá trị `PLANNED`, `PASS`, `FAIL`, `BLOCKED`, `INCONCLUSIVE` phải dùng nhất quán. Một test không quan sát được audit do sink timeout **không tự PASS** chỉ vì API không trả file; cần xác định nguồn bền vững bù trừ nếu audit là invariant bắt buộc.

### 29.2. Pseudo-test minh họa có kiểm tra side effects

```ts
test("FS-02 must not publish private export on PDP timeout", async () => {
  const { actor, doc, job } = await seedAuthorizedExport();
  await workerHarness.pauseBeforePublish(job.id);
  await authzFaults.forResource(doc.id).timeout();

  const before = await captureStorageAndJobState(job.id);
  await workerHarness.resume(job.id);
  await waitForTerminalOrDeferredState(job.id);

  const after = await captureStorageAndJobState(job.id);
  expect(after.downloadableObjects).toEqual(before.downloadableObjects);
  expect(after.privilegedFallbackUsed).toBe(false);
  expect(await findProtectedAuditDecision(job.id)).toMatchObject({
    decision: "UNKNOWN"
  });
});
```

Code chỉ là pseudo-test; các helper cần được hiện thực bằng nguồn kiểm chứng thực. Phải dùng namespace test và dữ liệu tổng hợp, không gọi xóa/đọc dữ liệu không được phép ở production. Nếu worker được phép chờ thay vì vào trạng thái terminal, helper phải chờ đến **điểm xác nhận đang hoãn**, không chờ vô hạn.

### 29.3. Tránh false PASS với khoảng chờ tùy ý

`sleep(500)` rồi không thấy file không chứng minh không bao giờ có file. Hãy dùng barrier trước checkpoint, theo dõi outbox, job version, object prefix riêng và cơ chế wait có deadline. Nếu môi trường không cho quan sát point-of-use, đánh dấu `INCONCLUSIVE` và cải thiện test harness; không suy ra một kết quả “màu xanh” từ thiếu bằng chứng.

## 30. Kế hoạch fault injection có kiểm soát

Fault injection cần xem xét **điểm lỗi**, **thời điểm lỗi**, **tác động phụ đã xảy ra hay chưa** và **cách hoàn nguyên môi trường**:

| Fault ID | Điểm chèn lỗi | Trước/sau quyết định nào? | Kết quả an toàn cần xác nhận |
| --- | --- | --- | --- |
| F01 | IdP timeout | Trước cấp session | Không tạo identity giả |
| F02 | PDP timeout | Trước tạo share | Không sửa ACL |
| F03 | PDP timeout | Trước worker publish | Không xuất dữ liệu trái quyền |
| F04 | KMS timeout | Trước lưu ciphertext | Không ghi plaintext |
| F05 | DB mất kết nối | Sau request, trước commit | Không tạo kết quả sai hoặc commit nửa chừng |
| F06 | Response bị mất | Sau commit | Idempotency/reconciliation, không double effect |
| F07 | Queue delivery trùng | Sau enqueue | Không nhân đôi job/tác động |
| F08 | Worker crash | Sau acquire lease, trước release | Lease/fencing và retry không mở quyền |
| F09 | Audit sink lỗi | Trước thao tác quyền cao | Tuân thủ lưu bền hoặc hoãn theo contract |
| F10 | Remote config timeout | Khi cold-start | Không mở flag/ACL nhạy cảm |
| F11 | Rate limiter partition | Khi tải tăng | Không mở hard cap thành unlimited |
| F12 | Region B chỉ có ACL cũ | Sau failover | Không hồi sinh quyền revoke trái hợp đồng |

### 30.1. Lưu ý về an toàn của chính phép thử

Không gây outage trên production để xem fallback có hoạt động không. Sử dụng dependency stub, network proxy test, fault hooks, virtual clock, test data và resource quota rõ. Từng thí nghiệm phải có:

- Phạm vi/environment và tên người sở hữu.
- Trạng thái baseline và cách reset.
- Guardrails thời gian, tài nguyên, lưu lượng và egress.
- Correlation ID/operation ID cho toàn chuỗi.
- Điều kiện dừng khi thấy hành vi nguy hiểm.
- Phương án dọn job/tệp/credential thử sau chạy.

Nếu test môi trường thật được tổ chức cho phép, cần quy trình riêng, giới hạn phạm vi và đánh giá tác động; bài học này **không yêu cầu** thử trên hệ thống đang phục vụ khách hàng.

### 30.2. Chủ động tìm lỗi do thứ tự

Với TOCTOU, dùng barrier tại `after_authorize`, `before_commit`, `before_publish` hoặc `before_download`, rồi thay quyền ở nguồn có thẩm quyền. Với cache/event, thử `revoke v11` đến trước `grant v10`; consumer không được hạ version. Với retry, giữ idempotency key và mất response sau commit. Các tình huống này cung cấp bằng chứng mạnh hơn việc chạy song song ngẫu nhiên mà không biết lịch thực thi nào đã xảy ra.

## 31. Metrics, audit và cảnh báo cho đường mặc định/lỗi

Hệ thống cần phân biệt lỗi **do người dùng không có quyền** với lỗi **do không xác minh được quyền**:

| Metric / event | Mục đích | Hành động khi bất thường |
| --- | --- | --- |
| `authz_deny_total` | Đếm quyết định DENY hợp lệ | Phát hiện lạm dụng, kiểm tra false denial |
| `authz_unknown_total` | Phát hiện timeout/missing context | Kiểm tra PDP và nhánh fail secure |
| `sensitive_action_deferred_total` | Thấy năng lực bị hoãn an toàn | Theo dõi SLA và backlog |
| `fallback_path_taken_total` theo loại | Biết đường suy giảm nào đang hoạt động | Phát hiện fallback nguy hiểm tăng sau deploy |
| `policy_version_mismatch_total` | Phát hiện cache/replica stale | Kiểm tra revocation window |
| `secret_or_kms_failure_total` | Đo lỗi key/crypto | Không bật plaintext fallback |
| `unapproved_config_change_total` | Phát hiện thay cấu hình trái quyền | Điều tra control plane |
| `audit_pending_age` | Theo dõi event chưa ghi bền | Đối soát và dừng thao tác cần audit khi cần |
| `untrusted_identity_claim_rejected_total` | Phát hiện giả mạo header/tenant | Review boundary/proxy |
| `job_replay_dedup_total` | Theo dõi retry trùng | Xem có retry storm/sự cố broker không |
| `dr_policy_mismatch_total` | Phát hiện quyền DR khác baseline | Chặn promotion khi có lỗ hổng |

Không đưa access token, secret, email, tài liệu khách hàng hoặc URL chứa token vào metric labels/log. Một `request_id` duy nhất cho mỗi request không nên thành metric label có cardinality quá lớn; dùng log bảo vệ/correlation thay thế.

### 31.1. Audit quyết định khác audit tác động

Đối với một request được `ALLOW` nhưng DB rollback, audit phải phản ánh hai sự kiện khác nhau: quyết định quyền và kết quả tác động. Nếu chỉ ghi “export authorized”, chưa thể kết luận file đã được tạo. Ngược lại, nếu DB commit mà audit mất vì pipeline lỗi, cần truy vết và đối soát. Tách các trạng thái là điều kiện để điều tra đúng khi fail secure kích hoạt.

## 32. Quy trình review và release gate

Một checklist được dùng hiệu quả khi kết thúc bằng quyết định có thể hành động:

1. **Pre-review:** liệt kê tài sản, đường truy cập, cấu hình và security invariants; xác nhận owner và phạm vi.

2. **Architecture review:** đánh dấu tất cả điểm trust boundary, default values, error/fallback paths; yêu cầu giải thích những nhánh có quyền cao.

3. **Verification mapping:** gắn mỗi mục quan trọng với negative test, positive control và evidence ở nơi thực thi.

4. **Fault & runtime review:** chạy/test ca timeout, stale cache, race, queue duplicate, IAM/KMS và config drift ở môi trường phù hợp.

5. **Go/no-go:** phân biệt `VERIFIED`, `FAILED`, `BLOCKED`, `RISK_ACCEPTED`; không tự coi plan chưa chạy là test PASS.

6. **Rollout:** canary, alert, rollback về policy an toàn, theo dõi quyền hữu hiệu và trạng thái lỗi.

7. **Post-release:** đối soát incident, cập nhật regression test và dọn feature flag/fallback cũ khi không còn cần.

### 32.1. Điều kiện chặn điển hình

Một phiên bản **không nên được coi là ready** khi có bất kỳ điều kiện thuộc nhóm chặn chưa được xử lý đúng thẩm quyền:

- Có đường cross-tenant read/export hoặc role escalation được tái hiện.
- Thiếu authorization ở endpoint/worker hoặc có fallback `ALLOW` khi PDP lỗi.
- Có khả năng lưu plaintext khi key/KMS không khả dụng mà vi phạm yêu cầu mã hóa.
- Workload runtime dùng IAM/DB admin rộng không cần thiết, hoặc một consumer có thể xóa audit.
- Chưa có oracle cho thời điểm thu hồi quyền đối với export/download nhạy cảm.
- Kiểm thử bắt buộc `FAILED/BLOCKED/INCONCLUSIVE` và không có giải pháp bù trừ/quyết định rủi ro hợp lệ.
- Cấu hình production/DR khác môi trường đã test ở điểm trọng yếu mà không được kiểm chứng.
- Rollback chỉ thực hiện được bằng cách bật `skip_authz`, `plaintext` hoặc `allow_all`.

### 32.2. Ngoại lệ rủi ro không phải “test đã đạt”

Một ngoại lệ phải ghi **scope, tác động, rào chắn bù trừ, lý do, owner, người phê duyệt đúng thẩm quyền, thời hạn và điều kiện thu hồi**. Nó không thay đổi sự thật rằng một invariant chưa được kiểm chứng. Những lỗi gây lộ dữ liệu nghiêm trọng có thể không được chấp nhận theo chính sách tổ chức; reviewer không được tự quyết chỉ vì deadline.

### 32.3. Bản ghi quyết định kiến trúc

```text
ADR: SEC-DEFAULT-007
Context: PDP thỉnh thoảng timeout, export có dữ liệu cá nhân.
Options:
  A. Fail open với cached ALLOW vô hạn.
  B. Defer export; recheck policy tại publish.
  C. Disable toàn bộ API khi PDP lỗi.
Decision: Chọn B theo risk/policy và khả năng phục vụ.
Controls: job pending TTL, retry budget, no output,
          versioned decision, audit và cảnh báo.
Tests: FS-02, FS-08, queue duplicate, stale ACL + PDP outage.
Remaining risks: delay tăng, backlog cần monitor và dọn.
Owner: Document Platform + Security.
```

Một ADR tốt ghi cả **phương án bị loại và lý do**, vì các thay đổi sau này có thể vô tình bật lại nhánh A để giảm lỗi vận hành.

## 33. Bảng anti-patterns để reviewer tìm nhanh

| Mẫu sai | Dấu hiệu trong code/cấu hình | Vì sao vi phạm | Mục kiểm tra |
| --- | --- | --- | --- |
| Default allow | `decision ?? ALLOW` | Thiếu thông tin tự cấp quyền | AZ-04, SD-04 |
| Default public | `visibility ?? "public"` | Tài liệu mới bị công khai | SD-03 |
| Catch-all success | `catch { return 200 }` | Lỗi và commit bị đánh đồng | ERR-08, FS-05 |
| Privileged fallback | `DB_ROLE ?? "admin"` | Lỗi cấu hình thành leo thang | CFG-02, FS-12 |
| Plaintext fallback | `KMS_DOWN ? plaintext : encrypt` | Bỏ bảo vệ dữ liệu | CRYPTO-03, FS-04 |
| Authz ở UI | `if (!canShare) hideButton()` | Direct API vẫn truy cập được | DD-01, AZ-05 |
| Trust body claims | `actor = req.body.user_id` | Giả mạo danh tính và tenant | §5, SD-08 |
| Trust queue flags | `if (msg.authorized) export()` | Replay/producer bị chiếm mở quyền | Q-02, Q-04 |
| Stale allow vô hạn | `useLastAllowOnTimeout()` | Thu hồi quyền không còn hiệu lực | FS-08, AZ-07 |
| Timeout = failed | `providerTimeout => transactionFailed` | Retry có thể double charge | FS-18 |
| Timeout = committed | `queueTimeout => markSuccess` | Báo tác động chưa thực hiện | FS-06 |
| Logging = audit | `logger.info("ACL changed")` | Chưa có chứng cứ lưu bền và provenance | AU-02, FS-07 |
| Catch audit exception and continue | `try audit() catch { }` | Mất bằng chứng bắt buộc | AU-03 |
| Retry without budget | `while(true) retry()` | Làm bão hòa dependency | ERR-10, CAP-06 |
| Concurrency check-then-write | `if (slots > 0) slots--` không nguyên tử | Hai worker dùng cùng slot | CAP-07 |
| Temporary bypass forever | `EMERGENCY_BYPASS=true` không TTL/audit | Ngoại lệ thành default mới | §21, CFG-06 |
| Rollback turns off checks | “Old version has no PEP” | Khôi phục mã tạo lỗi bảo mật | DR-09 |
| DR wildcard privileges | `kms:Decrypt *` ở vùng DR | Một sự cố mở mọi tenant | DR-05 |
| Full error dump | Log header/body/secret khi exception | Lộ dữ liệu qua telemetry | ERR-07, CRYPTO-10 |
| Audit by sampled traces | Dùng trace 1% làm số event quyền cao | Không đầy đủ chứng cứ | §17, FS-07 |

Các chuỗi trong bảng là **minh họa mã/cấu hình không an toàn**, không phải hướng dẫn triển khai. Một reviewer cần truy từ dòng code tới ranh giới thực thi: đôi khi `catch` không nguy hiểm vì hành động không nhạy cảm, nhưng đôi khi một nhánh fallback kín trong library có thể phá nhiều invariant. Hỏi “điều gì thật sự xảy ra ở storage/DB/KMS?” thay vì đánh giá theo tên hàm.

## 34. Bài tập thực hành: tự kiểm tra một hệ thống có default nguy hiểm

### 34.1. Đề bài

Một công ty vận hành nền tảng đa tenant với API tài liệu, export worker, dịch vụ thanh toán nội bộ và kho audit. Khi một tenant mới được tạo, cấu hình `sharing_policy` chưa tồn tại nên API dùng `public`. Một feature flag thử nghiệm tự bật khi remote config mất kết nối. Document API kiểm tra quyền ở gateway nhưng worker tin `authorized=true` từ message. PDP cache giữ `ALLOW` trong 15 phút; khi timeout ứng dụng dùng nó không có giới hạn độ mới. Worker dùng quyền DB toàn tenant, KMS lỗi thì lưu bản plaintext tạm. Retry của client tạo job mới, thanh toán timeout được xem là “chưa trả tiền” và tự retry. Audit collector lỗi thì bỏ qua; vùng DR được cấu hình role admin toàn tài khoản để rút ngắn RTO.

Nhóm dự định triển khai trong một tuần và đưa ra câu trả lời: “Có WAF, mã hóa và log rồi nên đủ an toàn”.

### 34.2. Yêu cầu đầu ra

1. Vẽ sơ đồ client → gateway → Document API → PDP → queue/worker → DB/storage/KMS và audit; đánh dấu ít nhất sáu trust boundaries.
2. Liệt kê ít nhất **tám tài sản** và hậu quả khi default/fallback sai.
3. Xác định ít nhất **mười hai anti-patterns**, xếp theo khả năng lộ dữ liệu, tăng quyền, toàn vẹn và khả dụng.
4. Viết **mười security invariants** có thể kiểm chứng, với actor/action/resource và hậu quả.
5. Điền một checklist secure defaults cho authn/authz, tài liệu mới, tenant/role mới, flag, config, IAM, secret và storage.
6. Điền một checklist fail secure cho IdP, PDP, KMS, cache, DB, queue, worker, provider, audit và DR.
7. Lập ma trận ít nhất **15 test cases**, gồm positive controls, negative authorization, runtime IAM, fault injection, retry, race và rollback.
8. Chọn ba test và viết đầy đủ preconditions, sequence, expected side effects và evidence.
9. Đề xuất cách giữ tính sẵn sàng của trang công khai hoặc nội dung ít nhạy cảm **mà không** mở quyền export/ACL.
10. Tạo quyết định release `GO/NO-GO`, nêu blockers, owner, cách sửa và dấu hiệu nghiệm thu.

### 34.3. Gợi ý đối chiếu

Lời giải cần nêu rằng tenant mới không công khai mặc định; flag lỗi không mở nhánh chia sẻ; `authorized=true` trên message không thay PEP ở worker; quyền bị revoke không bị hồi sinh nhờ cached allow quá hạn; KMS lỗi không tạo plaintext; DB admin không là credential runtime; retry và payment timeout cần idempotency/reconciliation; audit event quyền cao cần bền vững; DR không được mở wildcard rights. Test quan trọng phải quan sát **job, data, object, KMS/IAM và audit** thay vì chỉ mã HTTP.

### 34.4. Bài tập mở rộng

Giả sử sản phẩm có yêu cầu “người đang đọc tài liệu cần tiếp tục xem trong 30 giây khi PDP lỗi” và “quyền share của tài liệu có hiệu lực thu hồi trong tối đa 5 giây”. Hãy thiết kế hai cơ chế xử lý **khác nhau** với cache/session và checkpoint tương ứng; mô tả rõ vì sao không thể áp cùng một fallback cho `read` và `share`. Những mốc thời gian là yêu cầu giả định của bài tập, không phải ngưỡng bảo mật phổ quát.

## 35. Rubric review và cách đưa ra quyết định

Một nhóm khác có thể dùng thang điểm 100 dưới đây để phản biện bản checklist đã điền. Điểm số là công cụ hỗ trợ học tập, **không thay thế blocker**:

| Tiêu chí | Điểm | Điều được đánh giá |
| --- | ---: | --- |
| Tài sản, scope, trust boundaries, nguồn dữ liệu tin cậy | 15 | Không bỏ đường bypass/async/DR |
| Secure defaults theo actor/resource/config/identity | 20 | Default cụ thể, không mở quyền khi thiếu dữ liệu |
| Fail secure theo từng dependency và trạng thái | 20 | Không fail open, có degraded mode an toàn |
| Security invariants và policy decisions | 15 | Mệnh đề kiểm chứng được, có owner/điểm thực thi |
| Positive/negative tests, fault injection và oracle | 15 | Test đúng điểm thực thi, có side-effect evidence |
| Rollout/rollback/audit và quản lý ngoại lệ | 10 | Go/no-go rõ, có runbook và theo dõi |
| Diễn giải rủi ro còn lại và giới hạn bằng chứng | 5 | Không tuyên bố quá mức |
| **Tổng** | **100** | **Có thể dùng cho review trước production** |

**Các lỗi không được bù bằng điểm cao:** thiếu quyền truy cập chéo tenant, `UNKNOWN => ALLOW` cho dữ liệu riêng tư, plaintext fallback, quyền admin runtime không kiểm soát, audit bắt buộc bị bỏ qua hoặc không có kế hoạch kiểm thử ở điểm thực thi. Một mục có rủi ro cao chưa được xác minh phải có chủ sở hữu và hướng xử lý trước quyết định phát hành.

### 35.1. Phản biện hai chiều

Nhóm tác giả lựa chọn ba mục `VERIFIED`, nhóm reviewer yêu cầu chỉ ra test ID và evidence nguồn thật, sau đó cố tìm đường bypass trong API cũ, queue hoặc vùng DR. Nếu evidence chỉ là “đã xem code”, cần xác định liệu kiểm thử thực còn thiếu hay review code đủ cho một khía cạnh cụ thể. Ngược lại, nếu reviewer yêu cầu chặn mọi request khi một service không liên quan lỗi, tác giả cần chứng minh một lựa chọn suy giảm vẫn giữ invariant và khả dụng.

## 36. Checklist tổng hợp trước khi ký go-live

### A. Secure defaults

- [ ] Private data và resource mới mặc định không public, không có allow-all ngầm.
- [ ] Endpoint riêng tư yêu cầu identity xác thực, token đúng issuer/audience/expiry.
- [ ] Role/tenant/user mới không có quyền nhạy cảm khi policy chưa được cấp.
- [ ] `read`, `share`, `export`, `delete`, `admin` là action có quyền riêng.
- [ ] Client-supplied ID, role, tenant, `is_admin` và trace context không được nâng trust.
- [ ] Config/flag thiếu hoặc lỗi schema không bật nhánh nhạy cảm, không default admin.
- [ ] Upload/download API, object storage và database có quyền riêng theo scope.
- [ ] Secrets không hard-code; workload không thừa hưởng key/IAM rộng.
- [ ] Network ingress/egress, debug route, CI và control plane hạn chế theo nhiệm vụ.
- [ ] Recovery/break-glass không mở mặc định, có scope, owner và thời hạn.

### B. Fail secure

- [ ] IdP/PDP/KMS timeout hoặc malformed response không cấp quyền/mã hóa yếu.
- [ ] `ALLOW`, `DENY`, `UNKNOWN` được xử lý rõ, không ép `UNKNOWN` thành allow.
- [ ] Authz cache có scope/version/TTL và cam kết độ mới cho revoke.
- [ ] Queue/worker validate producer, message, tenant/resource và recheck checkpoint cần thiết.
- [ ] Retry, duplicate event, event đảo thứ tự và worker crash không nhân tác động.
- [ ] DB/provider timeout có trạng thái `UNKNOWN` và phương án đối soát.
- [ ] Không báo thành công trước commit hoặc công bố output sai quyền.
- [ ] Audit bắt buộc được lưu bền hoặc tác vụ xử lý theo chính sách lỗi; không chỉ ghi log.
- [ ] Quota/limiter lỗi không làm export/billing thành unlimited; public path có fallback được review.
- [ ] Rollback, restore và DR không hồi sinh credential bị revoke hoặc mở quyền wildcard.

### C. Verification và vận hành

- [ ] Có security invariants, owner, điểm thực thi và tác động khi sai.
- [ ] Có negative tests cho direct API, cross-tenant, IAM/KMS, queue và đường legacy.
- [ ] Có positive controls chứng minh thao tác hợp lệ vẫn hoạt động trong phạm vi quyền.
- [ ] Có fault injection cho thời điểm trước/sau commit, enqueue, publish và download.
- [ ] Mọi test quan trọng kiểm tra side effects của DB/queue/storage/audit.
- [ ] Test result có artifact/policy version, environment, fixture và evidence đã giảm dữ liệu.
- [ ] `FAILED`, `BLOCKED`, `INCONCLUSIVE` không bị báo thành `VERIFIED`.
- [ ] Có runbook, alert, canary, rollback an toàn và quyết định ngoại lệ đúng thẩm quyền.
- [ ] Không còn blocker chưa xử lý theo chính sách; các phần chưa chứng minh được ghi rõ.
- [ ] Checklist và regression tests được cập nhật sau incident hoặc thay đổi kiến trúc.

## 37. Ghi nhớ

**Secure defaults** trả lời câu hỏi *“hệ thống có gì khi chưa có quyết định/cấu hình cấp quyền rõ ràng?”*; **fail secure** trả lời *“khi một bước kiểm tra hoặc phụ thuộc thất bại, hành vi nào vẫn giữ những bất biến bắt buộc?”*. Một hệ thống an toàn không đơn giản là “luôn trả lỗi”, mà là **chỉ tiếp tục hoạt động trong phạm vi đã được xác minh**, hoãn/từ chối những hành động có nguy cơ khi thiếu bằng chứng, và không âm thầm chuyển sang credential, policy, mã hóa hoặc quyền yếu hơn.

Checklist có giá trị khi các mục được truy vết từ **tài sản → ranh giới tin cậy → bất biến → quyết định mặc định/nhánh lỗi → điểm thực thi → test oracle → evidence → owner → go/no-go**. Những tình huống đáng ưu tiên thường nằm ở đường ít được kiểm tra: tenant mới không policy, feature flag lỗi, PDP timeout, cached allow quá cũ, worker retry, KMS outage, audit sink gián đoạn và rollback/DR. Kiểm thử phải xác minh cả **thao tác trái quyền không tạo tác động nguy hiểm** lẫn **thao tác hợp lệ vẫn có đường phục vụ thích hợp**.

Khi không còn quyết định quyền đáng tin, cách tốt nhất thường không phải đoán, cũng không phải mở quyền để giảm lỗi. **Hãy giữ nguyên ranh giới bảo mật, tạo trạng thái suy giảm có thể quan sát và chỉ khôi phục năng lực nhạy cảm sau khi đủ điều kiện có thẩm quyền.** Đó là cách đưa secure defaults và fail secure từ nguyên tắc trong tài liệu thành hành vi kỹ thuật có thể kiểm chứng trước và sau triển khai.
