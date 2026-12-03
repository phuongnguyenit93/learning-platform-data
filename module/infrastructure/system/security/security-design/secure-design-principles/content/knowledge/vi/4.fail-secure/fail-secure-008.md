# Xử lý thiếu cấu hình bảo mật

## 1. Tại sao thiếu cấu hình lại là một tình huống bảo mật?

Trong hệ thống thực tế, nhiều biện pháp bảo vệ phụ thuộc cấu hình: yêu cầu xác thực, chính sách phân quyền, bộ khóa xác minh token, TLS/mTLS giữa các dịch vụ, khóa mã hóa dữ liệu, danh sách mạng được phép, chính sách ghi nhật ký và giới hạn thao tác. Khi cấu hình bị **thiếu, rỗng, sai kiểu, hết hiệu lực hoặc không nạp được**, chương trình phải quyết định có tiếp tục phục vụ hay không. Quyết định này có thể khiến một lỗi triển khai bình thường trở thành lỗ hổng nghiêm trọng.

Nguyên tắc **fail secure** yêu cầu rằng **lỗi không được biến một hành động chưa được cho phép thành hành động được cho phép**. Ví dụ, khi chưa nạp được khóa kiểm tra chữ ký JWT, API không được tắt bước kiểm tra token để tiếp tục xử lý yêu cầu; khi thiếu chính sách phân quyền, không được mặc định rằng người gọi có quyền trên mọi tài nguyên.

Bài học **“Xử lý thiếu cấu hình bảo mật”** thuộc chương **Fail secure** của module SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES. Nó áp dụng tư duy **mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu, bảo vệ ranh giới tin cậy và giảm bề mặt tấn công** vào quyết định kiến trúc trước triển khai.

Sau khi học, người đọc có thể:

1. Nhận diện các dạng thiếu/hỏng cấu hình và những đường mở quyền vô tình.
2. Phân biệt cấu hình bắt buộc với cấu hình có thể sử dụng mặc định an toàn đã được phê duyệt.
3. Thiết kế bước xác minh cấu hình lúc khởi động, lúc cập nhật và khi phụ thuộc không khả dụng.
4. Đánh giá việc giữ bản cấu hình hợp lệ gần nhất (*last known good*), thu hồi khóa và xử lý cập nhật từng phần.
5. Kiểm thử để chứng minh lỗi cấu hình không gây lộ dữ liệu hoặc thực hiện thao tác trái quyền.

**Tình huống xuyên suốt:** một API quản lý đơn hàng nhiều tenant yêu cầu người dùng đăng nhập, chỉ xem đơn được cấp quyền và chỉ cho nhân viên đủ quyền hoàn tiền. Bản triển khai mới quên cấu hình chính sách phân quyền. Nếu chương trình dùng giá trị mặc định là “allow all”, mọi người dùng có thể xem hoặc sửa đơn ngoài phạm vi. Thiết kế đúng phải chặn luồng bị ảnh hưởng và báo lỗi có thể chẩn đoán.

## 2. Phân loại thiếu và sai cấu hình

Một trường cấu hình có mặt chưa chắc đã hợp lệ. Các trường hợp sau cần được phân biệt, vì nguyên nhân và cách khôi phục có thể khác nhau.

| Trạng thái | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **Missing** – thiếu trường | Không có authorization_default | Trường có bắt buộc không; mặc định an toàn có được phê duyệt không? |
| **Empty** – giá trị rỗng | jwt_issuer bằng chuỗi rỗng | Giá trị có đáp ứng yêu cầu tối thiểu không? |
| **Invalid type** – sai kiểu | auth_required bằng chuỗi “maybe” | Parser có từ chối kiểu sai thay vì ép kiểu ngầm không? |
| **Unsupported** – giá trị không biết | authorization_default bằng “unknown” | Bộ đánh giá có từ chối thay vì dùng nhánh cho phép không? |
| **Contradictory** – mâu thuẫn | API hoàn tiền nhưng auth_required là false | Các bất biến bảo mật có được kiểm tra liên trường không? |
| **Partial** – nạp một phần | Bản policy mới thiếu điều kiện tenant | Có ngăn kích hoạt cấu hình chưa hoàn chỉnh không? |
| **Unavailable** – nguồn lỗi | Secret manager bị timeout | Có chặn tính năng phụ thuộc mà không bỏ kiểm tra không? |
| **Expired or revoked** – hết hiệu lực/thu hồi | Khóa xác minh token đã bị thu hồi | Cache có còn được phép dùng không? |
| **Incompatible** – lệch phiên bản | PEP cũ không hiểu policy mới | Có kiểm tra version và khả năng tương thích không? |
| **Untrusted source** – nguồn đáng ngờ | Header từ client tự khai “internal” | Có xác thực nguồn và bảo vệ tính toàn vẹn không? |

**Không có cấu hình** khác với **chủ động cấu hình “false”**; nhưng ngay cả khi false đúng kiểu, một endpoint có yêu cầu xác thực bắt buộc không được chấp nhận giá trị đó. Việc xác minh không dừng ở cú pháp: nó phải kiểm tra **ý nghĩa bảo mật của cấu hình**.

### Ba quy tắc nền tảng

- **Deny by default:** khi chưa có bằng chứng cho phép rõ ràng, không thực thi thao tác bảo vệ.
- **Validate before use:** parse, kiểm tra schema, nguồn, tính toàn vẹn và bất biến trước khi áp dụng.
- **Fail locally when possible:** chặn phạm vi phụ thuộc cấu hình lỗi; các chức năng độc lập với chính sách công khai đã duyệt có thể tiếp tục nếu vẫn bảo đảm an toàn.

Điều cuối cùng không có nghĩa “mọi cấu hình lỗi đều làm sập toàn bộ hệ thống”. Mục tiêu là xác định đúng tài sản và luồng nào đang mất cơ chế bảo vệ.

## 3. Từ bất biến bảo mật đến danh mục cấu hình bắt buộc

Trước khi viết danh sách biến môi trường, nhóm thiết kế cần mô tả các **bất biến không được phá vỡ**:

- Không trả dữ liệu đơn hàng cho người chưa có danh tính và quyền phù hợp trên đúng đơn, đúng tenant.
- Không gọi tác vụ hoàn tiền nếu chưa xác thực người gọi, chưa cấp quyền hoặc chưa kiểm tra điều kiện nghiệp vụ.
- Không chấp nhận token hoặc webhook khi không xác minh được nguồn, chữ ký và các trường bắt buộc.
- Không ghi dữ liệu nhạy cảm không mã hóa chỉ vì thiếu khóa.
- Không tạo kết nối qua ranh giới cần TLS bằng cách tự tắt xác minh chứng thư.
- Không tự bật giao diện quản trị hoặc debug khi chưa có cấu hình kiểm soát.

Từ mỗi bất biến, ghi lại thành phần nào cần cấu hình, cách xác minh và hậu quả khi không có:

| Cấu hình | Tính năng phụ thuộc | Khi không xác minh được | Cần bằng chứng nào trước khi bật lại? |
| --- | --- | --- | --- |
| Issuer, audience, khóa và thuật toán kiểm tra JWT | API đơn hàng cần xác thực | Từ chối yêu cầu bảo vệ; không xác thực “mềm” | Token hợp lệ và token sai đều được xử lý đúng |
| Rule phân quyền theo role, tenant, ownership | Xem/sửa đơn | Không cho truy cập nếu thiếu chính sách hoặc thuộc tính | Test truy cập hợp lệ, cross-tenant và thiếu rule |
| Khóa xác minh webhook | Nhận sự kiện thanh toán | Không thay trạng thái dựa trên sự kiện chưa xác minh | Kiểm thử chữ ký sai, hợp lệ, bị lặp |
| Khóa mã hóa và chính sách thuật toán | Ghi dữ liệu cá nhân nhạy cảm | Không ghi bản rõ; báo lỗi tính năng liên quan | Xác minh khóa, mã hóa và giải mã đúng |
| Trust store, chế độ mTLS bắt buộc | Giao tiếp với dịch vụ nội bộ | Không hạ cấp xuống kết nối không xác minh | Kiểm thử chứng thư đúng/sai và hết hạn |
| Network allowlist cho giao diện admin | Quản trị production | Không mở rộng thành mọi nguồn | Kiểm tra đường truy cập được phép và trái phép |
| Giới hạn tác vụ bắt buộc | Endpoint dễ bị lạm dụng | Phương án suy giảm an toàn đã duyệt hoặc dừng route | Kết quả kiểm thử vượt giới hạn và lỗi phụ thuộc |
| Cấu hình giao diện không nhạy cảm | Nhãn và hình thức trình bày | Có thể dùng giá trị trình bày mặc định | Không tác động quyền hoặc dữ liệu |

**Bất biến quan trọng hơn giá trị trường.** Một file cấu hình có thể qua được parser mà vẫn nguy hiểm: ví dụ khai báo auth_required bằng false trên đường hoàn tiền. Vì vậy kiểm tra bắt buộc bao gồm **các quan hệ giữa trường, endpoint, ranh giới và yêu cầu nghiệp vụ**.

## 4. Đường đi của cấu hình và các ranh giới tin cậy

Cấu hình thường đi qua nhiều hệ thống: kho mã, quy trình phê duyệt, CI/CD, công cụ triển khai, biến môi trường, kho bí mật, kho policy và ứng dụng. Mỗi điểm chuyển giao có thể mang cấu hình sai hoặc bị thay đổi.

~~~mermaid
flowchart TD
    A[Thay đổi cấu hình có phê duyệt] --> B[CI: kiểm tra schema và bất biến]
    B --> C[Phân phối bản cấu hình có phiên bản]
    D[Kho secret/khóa] --> E[Config loader]
    C --> E
    E --> F{Nguồn, schema, policy và khóa hợp lệ?}
    F -->|Có| G[Snapshot cấu hình hoàn chỉnh]
    F -->|Không| H[Chặn kích hoạt và phát cảnh báo]
    G --> I[API/PEP: kiểm soát thao tác nghiệp vụ]
    H --> J[Theo dõi và khôi phục]
~~~

Ranh giới cần chú ý gồm:

1. **Nguồn phát hành → runtime:** chỉ người hoặc workload được cấp quyền được sửa/phân phối cấu hình; phiên bản và tính toàn vẹn có thể kiểm chứng.
2. **Runtime → kho secret:** workload có quyền tối thiểu đối với secret đúng mục đích; không truyền nguyên secret vào log hoặc báo cáo lỗi.
3. **Client → API:** thuộc tính không đáng tin do client gửi không được dùng để thay thế cấu hình phân quyền; ví dụ header “tenant_id” không tự quyết định quyền sở hữu.
4. **API → dịch vụ khác:** mTLS, quyền workload và kiểm tra tài nguyên phải vẫn tồn tại dù gateway cấu hình sai.

TLS bảo vệ đường truyền nhưng không tự chứng minh một giá trị chính sách là đúng. Cần kiểm tra cả **nguồn**, **nội dung**, **phiên bản** và **khả năng thực thi chính sách**. Một endpoint quản trị cho phép sửa policy không có kiểm soát cũng là bề mặt tấn công phải loại bỏ hoặc giới hạn chặt chẽ.

## 5. Kiểm tra cấu hình ngay lúc khởi động

Với thành phần cần cấu hình bảo mật để phục vụ an toàn, quy trình khởi động nên gồm:

1. **Load:** lấy cấu hình từ nguồn dự kiến và xác minh xuất xứ hoặc tính toàn vẹn theo kiến trúc.
2. **Parse nghiêm ngặt:** từ chối thiếu trường, rỗng, sai kiểu, giá trị không biết và trường trùng nếu parser cho phép gây nhập nhằng.
3. **Schema validation:** kiểm tra các trường và kiểu bắt buộc.
4. **Cross-field/invariant validation:** ví dụ mặc định phân quyền phải là deny; endpoint hoàn tiền luôn yêu cầu authn và authz; tenant isolation không thể bị tắt.
5. **Resolve dependencies:** xác minh khóa, trust store, policy bundle và nguồn thuộc tính thiết yếu, với timeout hữu hạn.
6. **Publish atomic snapshot:** đưa bản cấu hình đã kiểm tra hoàn chỉnh vào sử dụng; không công bố từng trường trước khi nạp xong.
7. **Readiness:** chỉ báo sẵn sàng nhận luồng nghiệp vụ liên quan khi tất cả điều kiện đã đạt.

**Liveness** trả lời tiến trình có còn hoạt động; **readiness** trả lời tiến trình đã sẵn sàng nhận công việc. Một tiến trình chưa có cấu hình bảo mật hợp lệ có thể vẫn sống để nhận cấu hình sửa lỗi, nhưng **không được báo ready đối với luồng đang thiếu cơ chế bảo vệ**. Tùy nền tảng, có thể kết thúc khởi động với lỗi rõ ràng hoặc tiếp tục ở trạng thái not ready; điều kiện chung là không tiếp nhận thao tác nhạy cảm khi chưa an toàn.

### Ví dụ: kiểm tra một cấu hình giả định

~~~yaml
# Schema minh họa cho bài học; không thuộc một framework cụ thể.
security:
  authentication:
    required: true
    issuer: https://id.example.invalid
    audience: orders-api
    verification_key_ref: secret://orders/jwt-verification-key
    accepted_algorithms:
      - RS256
  authorization:
    default_decision: deny
    require_tenant_match: true
    policy_bundle_ref: policy://orders/release-42
  transport:
    tls_required: true
~~~

Tồn tại tham chiếu khóa chưa đồng nghĩa đọc được khóa hợp lệ. URL issuer và thuật toán phải nằm trong tập tin cậy đã duyệt, không phụ thuộc hoàn toàn vào giá trị client cung cấp. Cấu hình trên là ví dụ để thảo luận các ràng buộc; logic thực tế cần kiểm chứng bằng cơ chế của nền tảng.

## 6. Viết trình nạp cấu hình theo kiểu “validate before use”

Giả mã Python dưới đây tập trung vào kiểm tra kiểu, giá trị bắt buộc và bất biến. Hàm kiểm tra nguồn khóa, thiết lập readiness và công bố snapshot là điểm tích hợp cần triển khai thực tế.

~~~python
from dataclasses import dataclass
from typing import Mapping


class SecurityConfigError(Exception):
    pass


@dataclass(frozen=True)
class SecurityConfig:
    auth_required: bool
    default_decision: str
    require_tenant_match: bool
    verification_key_ref: str


def required_nonempty_string(raw: Mapping, name: str) -> str:
    value = raw.get(name)
    if not isinstance(value, str) or not value.strip():
        raise SecurityConfigError(f"{name}: missing or invalid")
    return value.strip()


def required_boolean(raw: Mapping, name: str) -> bool:
    value = raw.get(name)
    # bool("false") trong Python là True; không ép kiểu ngầm.
    if type(value) is not bool:
        raise SecurityConfigError(f"{name}: expected boolean")
    return value


def parse_security_config(raw: Mapping) -> SecurityConfig:
    if not isinstance(raw, Mapping):
        raise SecurityConfigError("security config must be mapping")

    authn = raw.get("authentication")
    authz = raw.get("authorization")
    transport = raw.get("transport")
    if not all(isinstance(group, Mapping) for group in
               (authn, authz, transport)):
        raise SecurityConfigError("security groups missing or invalid")

    auth = required_boolean(authn, "required")
    decision = required_nonempty_string(authz, "default_decision")
    tenant = required_boolean(authz, "require_tenant_match")
    key_ref = required_nonempty_string(authn, "verification_key_ref")
    tls = required_boolean(transport, "tls_required")

    if auth is not True or tenant is not True or decision != "deny":
        raise SecurityConfigError("security invariants not satisfied")
    if tls is not True:
        raise SecurityConfigError("TLS is required")
    if not key_ref.startswith("secret://"):
        raise SecurityConfigError("expected secret reference")

    return SecurityConfig(auth, decision, tenant, key_ref)


def boot_service(raw, secret_provider):
    try:
        cfg = parse_security_config(raw["security"])
        key = secret_provider.resolve(cfg.verification_key_ref)
        if not secret_provider.is_usable(key):
            raise SecurityConfigError("verification key unavailable")
        publish_immutable_security_snapshot(cfg, key)
        set_readiness(True)
    except (KeyError, SecurityConfigError, TimeoutError, ConnectionError):
        set_readiness(False)
        report_config_failure_without_secrets()
        # Không chấp nhận yêu cầu bảo vệ trong trạng thái này.
~~~

Ví dụ cho thấy **không tự thay thế trường thiếu bằng “allow” hay “false”**. Kiểm tra kiểu chỉ là bước đầu: còn phải xác minh tính hợp lệ của token, issuer/audience, giới hạn thuật toán, chính sách quyền và trạng thái khóa ở luồng xử lý thực tế. Nếu cấu hình từ biến môi trường là chuỗi, hãy parse chuỗi theo một tập giá trị được phép, rồi tiếp tục xác minh bất biến; không dùng phép chuyển kiểu tùy ý.

## 7. Cập nhật động: không kích hoạt một nửa cấu hình

Khi cập nhật cấu hình đang chạy, cần phân biệt **nhận một bản đề xuất** với **kích hoạt bản đó**. Việc nạp từng trường một có thể làm policy mới và logic cũ tồn tại đồng thời: một thành phần đã mở route mới nhưng thành phần kiểm tra quyền chưa biết route ấy, hoặc khóa ký mới được bật trước khi dịch vụ xác minh nhận được khóa.

Quy trình an toàn:

1. Nhận cấu hình **có định danh phiên bản** từ nguồn tin cậy.
2. Parse và xác minh bản mới **tách biệt** khỏi snapshot đang phục vụ.
3. Kiểm tra schema, bất biến, compatibility và các phụ thuộc thiết yếu.
4. Chỉ khi toàn bộ đạt mới **đổi snapshot nguyên tử**, để mỗi request dùng một bản nhất quán.
5. Nếu bản mới lỗi, không kích hoạt; ghi nhận nguyên nhân. Quyết định giữ bản cũ hoặc chặn tính năng tùy hiệu lực còn lại của bản cũ.

~~~mermaid
stateDiagram-v2
    [*] --> NotReady
    NotReady --> Active: Bản đầu tiên hợp lệ
    NotReady --> NotReady: Thiếu hoặc lỗi cấu hình
    Active --> Validating: Nhận bản cập nhật
    Validating --> Active: Bản mới hợp lệ, kích hoạt nguyên tử
    Validating --> Degraded: Bản mới không hợp lệ
    Degraded --> Active: Bản cũ còn tin cậy và được phép sử dụng
    Degraded --> Restricted: Bản cũ hết hiệu lực hoặc bị thu hồi
    Restricted --> Active: Khôi phục bản hợp lệ
~~~

**Last known good (LKG)** chỉ được dùng khi snapshot cũ vẫn **đáng tin, còn hiệu lực, tương thích với mã và không vi phạm yêu cầu thu hồi**. Không dùng vô hạn một policy cũ chỉ vì nó đã qua validation trước đây. Ví dụ, nếu khóa vừa bị thu hồi do lộ bí mật, một snapshot cũ chứa khóa ấy phải bị loại khỏi đường xác minh; cache không biến khóa bị thu hồi trở lại hợp lệ.

Trong hệ thống nhiều replica, cần xem xét cách rollout đồng bộ, policy version, tương thích giữa các phiên bản và phát hiện drift. Thiết kế phải tránh một khoảng thời gian mà request đi qua replica dùng quyền rộng hơn quy tắc hiện hành.

## 8. Các đường mở quyền vô tình cần loại bỏ

Những đoạn mã sau có thể làm mất ý nghĩa của nguyên tắc fail secure:

~~~python
# SAI: nếu thiếu chính sách, quyền mặc định trở thành "allow".
decision = config.get("authorization_default", "allow")

# SAI: không có rule từ chối -> cấp quyền.
if action not in denied_actions:
    perform_sensitive_action()

# SAI: mất trust store thì bỏ xác minh chứng thư.
tls_verify = bool(config.get("ca_bundle"))

# SAI: lỗi tải policy thì đi tiếp.
try:
    check_authorization()
except ConfigLoadError:
    pass
perform_refund()
~~~

Vấn đề không chỉ ở câu lệnh exception. **Khi kiểm soát bảo mật thiếu điều kiện để đưa ra quyết định tin cậy, thao tác được bảo vệ phải dừng**. Cần đưa lỗi ra kênh giám sát, không tự giảm mức bảo vệ để đáp ứng yêu cầu chức năng.

| Anti-pattern | Rủi ro khi thiếu cấu hình | Thay đổi cần thiết |
| --- | --- | --- |
| Dùng default allow cho policy | API mới hoặc policy chưa nạp thành public | Mặc định deny, Permit phải tường minh |
| Trường auth_required vắng mặt được hiểu là false | Tắt xác thực không có phê duyệt | Trường bắt buộc và kiểm tra bất biến |
| Danh sách nguồn mạng trống trở thành 0.0.0.0/0 | Giao diện quản trị mở cho toàn mạng | Giữ điểm vào đóng khi thiếu allowlist |
| Không có trust store thì tắt TLS verification | Dễ bị giả mạo phía đối tác | Không kết nối khi không xác minh được đích |
| Không có khóa mã hóa thì ghi plaintext | Dữ liệu nhạy cảm bị lộ tại nơi lưu | Từ chối ghi hoặc đưa vào quy trình bảo vệ khác đã duyệt |
| CORS config thiếu được thay bằng wildcard | Trang nguồn khác có thể đọc dữ liệu qua cơ chế trình duyệt ngoài ý muốn | Chỉ cho origin được duyệt; phân quyền API vẫn bắt buộc |
| Parser bỏ qua rule không hiểu được | Bản policy mới thiếu ràng buộc khi thực thi | Kiểm tra version và semantic trước khi kích hoạt |
| Thiếu cờ debug thì bật debug | Lộ endpoint kỹ thuật và thông báo lỗi chi tiết | Debug production mặc định tắt và luôn có kiểm soát truy cập |
| Dùng credential mẫu khi secret manager lỗi | Mở quyền ngoài ý muốn hoặc dùng chung bí mật | Không dùng credential mẫu trong production; khôi phục secret hợp lệ |

**CORS không phải cơ chế phân quyền.** Một CORS policy chính xác cũng không thay thế kiểm tra danh tính và quyền trên API; các yêu cầu từ client không phải trình duyệt vẫn cần được xử lý an toàn. Tương tự, bảo vệ tại gateway phải được bổ sung bởi kiểm tra ở dịch vụ nghiệp vụ và quyền dữ liệu tối thiểu.

### Phân biệt “tạm ngừng thao tác” và mã lỗi HTTP

“Từ chối thao tác” là **quyết định bảo mật**; còn mã HTTP là **cách thông báo trạng thái**. Ví dụ:

- Thiếu danh tính hợp lệ thường trả 401.
- Có danh tính nhưng không đủ quyền thường trả 403; có thể dùng 404 theo chính sách để hạn chế tiết lộ sự tồn tại tài nguyên.
- Dịch vụ phân quyền hoặc cấu hình bảo mật bắt buộc tạm không khả dụng thường trả 503 cho tính năng liên quan.

Trong cả ba trường hợp, **không thực hiện thao tác trái quyền**. Đừng gộp mọi lỗi thành “người dùng không có quyền” trong hệ thống quan sát; vận hành cần phân biệt lỗi cấu hình với từ chối hợp lệ.

## 9. Thiếu secret, luân chuyển khóa và thu hồi

Tham chiếu tới secret và secret thực sự là hai thứ khác nhau. Một key reference đúng định dạng vẫn có thể trỏ tới khóa không đọc được, sai mục đích, đã hết hiệu lực hoặc bị thu hồi.

| Trường hợp | Hành vi cần thiết |
| --- | --- |
| Không có key reference | Không khởi chạy chức năng cần khóa |
| Key reference có nhưng thiếu quyền đọc | Không tự nâng quyền workload; điều tra quyền và cấu hình nguồn |
| Secret manager timeout | Chỉ dùng bản đã nạp nếu chính sách cho phép và bản đó còn hợp lệ; nếu không, chặn chức năng phụ thuộc |
| Khóa sai thuật toán hoặc sai mục đích | Không sử dụng; phát cảnh báo cấu hình |
| Khóa đã hết hạn hoặc bị thu hồi | Không coi cache là bằng chứng hợp lệ để tiếp tục |
| Đang xoay vòng khóa | Tuân thủ cửa sổ chuyển đổi và danh sách khóa được phép đã phê duyệt |

Không đưa nguyên khóa, token, mật khẩu hay dữ liệu nhận dạng nhạy cảm vào log, phản hồi API hoặc thông báo lỗi. Ghi mã lỗi, loại phụ thuộc, phiên bản cấu hình, correlation ID và thông tin vận hành tối thiểu; chỉ nhóm được phép truy cập mới xem được chi tiết phục hồi.

Nếu một API mất khóa giải mã bản ghi khách hàng, nó không được trả nội dung mã hóa ra ngoài để client “tự xử lý” hoặc ghi bản ghi mới mà bỏ qua mã hóa. Có thể từ chối chức năng dữ liệu nhạy cảm và tiếp tục một tuyến nội dung công khai đã được tách rời hoàn toàn.

**Phòng vệ chiều sâu:** phân quyền truy cập kho secret theo workload; giới hạn quyền DB; kiểm tra truy cập ở API; quản lý khóa và chính sách bằng quy trình độc lập. Nếu một thành phần bị cấu hình sai, các thành phần khác vẫn nên hạn chế tác động.

## 10. Suy giảm chức năng có kiểm soát và quy trình khôi phục

Một hệ thống an toàn vẫn cần tính sẵn sàng, nhưng phương án suy giảm (*degraded mode*) phải được quyết định **trước sự cố**. Phân tách những thao tác có thể tiếp tục an toàn khỏi những thao tác thiếu cơ chế bảo vệ thiết yếu.

| Tính năng | Dependency bảo mật | Nếu cấu hình lỗi | Kết quả mong đợi |
| --- | --- | --- | --- |
| Catalog công khai | Chính sách public tường minh, chỉ dữ liệu public | Policy đơn hàng mất kết nối, catalog độc lập | Có thể phục vụ từ dữ liệu public đã duyệt |
| Đọc đơn riêng tư | Xác thực, policy sở hữu và tenant | Thiếu policy hoặc nguồn thuộc tính | Không trả đơn |
| Hoàn tiền | Xác thực, phân quyền, kiểm tra giới hạn và trạng thái | Thiếu cấu hình cần thiết | Không phát lệnh hoàn tiền |
| Webhook thanh toán | Xác minh nguồn, chữ ký và quy tắc nghiệp vụ | Không có khóa xác minh | Không thay trạng thái thanh toán |
| Ghi dữ liệu nhạy cảm | Khóa, thuật toán và chính sách mã hóa | Không dùng được khóa | Không ghi plaintext |
| Trang trạng thái | Chính sách public hoặc admin riêng | Lỗi cấu hình chức năng khác | Có thể trả trạng thái đã được phép công bố |

Một chế độ suy giảm được chấp thuận cần mô tả rõ: **chức năng nào**, **dữ liệu nào**, **cơ chế cấp quyền nào vẫn hoạt động**, **giới hạn thời gian**, **cách ghi nhận sự cố**, và **điều kiện quay lại bình thường**. Không dùng công tắc toàn cục kiểu “DISABLE_SECURITY=true” để chữa lỗi.

### Sổ tay sự cố gợi ý

1. **Phát hiện:** cảnh báo validation hoặc readiness; xác định phiên bản cấu hình và các route bị ảnh hưởng.
2. **Cô lập:** bảo đảm instance chưa an toàn không nhận request cần bảo vệ; tạm dừng thao tác nhạy cảm nếu cần.
3. **Chẩn đoán:** kiểm tra schema, giá trị, nguồn secret, policy, quyền đọc và tương thích với mã chạy hiện tại.
4. **Khôi phục:** phát hành bản sửa hợp lệ hoặc rollback về snapshot vẫn được phép sử dụng; không quay về khóa bị thu hồi.
5. **Xác minh:** readiness chỉ bật sau validation; chạy ca cho phép hợp lệ cùng ca trái quyền, xác nhận dữ liệu và giao dịch thực tế.
6. **Rà soát:** ghi nhận nguyên nhân, thay đổi, người phê duyệt và kế hoạch phòng tái diễn.

Rollback không tự động an toàn: nó có thể đưa lại cấu hình từng bị thu hồi hoặc đã được thay đổi để khắc phục lỗ hổng. Điều kiện rollback phải dựa trên **hiệu lực bảo mật hiện tại**, không chỉ dựa trên bản từng hoạt động tốt.

## 11. Quan sát và cảnh báo khi cấu hình bảo mật lỗi

Khi lỗi cấu hình bị che thành một thông báo “không có quyền”, nhóm vận hành khó xác định liệu hệ thống đang bị tấn công, người dùng thiếu quyền hay dịch vụ chưa tải được policy. Cần phân loại lỗi ở kênh nội bộ:

| Tín hiệu | Câu hỏi giúp trả lời | Lưu ý bảo mật |
| --- | --- | --- |
| security_config_validation_failed | Trường nào thiếu, sai kiểu hoặc vi phạm bất biến? | Chỉ log tên trường và mã lỗi, không log giá trị secret |
| security_config_version | Phiên bản nào đang chạy và có drift không? | Giới hạn quyền đọc metadata nhạy cảm |
| secret_resolution_failed | Lỗi quyền, timeout hay secret không tồn tại? | Không log nguyên token và khóa |
| security_readiness | Instance nào chưa đủ điều kiện nhận lưu lượng? | Không báo ready trước khi hoàn tất kiểm tra |
| policy_bundle_load_failed | Chính sách có nạp đủ và tương thích không? | Không trả chi tiết policy cho client |
| config_reload_rejected | Có update lỗi hoặc rollback không được phép? | Giữ audit trail bất biến phù hợp |
| rejected_sensitive_operations | Bao nhiêu thao tác bị chặn vì cấu hình lỗi? | Phân biệt với Deny do policy |
| dependency_latency / timeout | Nguồn cấu hình có chậm hoặc suy giảm không? | Đặt cảnh báo theo nhu cầu dịch vụ |

Một log sự kiện có thể mang trường thời gian, service, route class, config version, failure code, correlation ID, latency và trạng thái readiness. Những dữ liệu này đủ cho điều tra vận hành mà không cần in nội dung secret.

**Các câu trả lời tối giản cho client** như “Tạm thời chưa thể xử lý yêu cầu” giúp tránh lộ tên khóa, đường dẫn secret, kết cấu policy hoặc stack trace. Chi tiết kỹ thuật chỉ hiển thị qua kênh nội bộ đã phân quyền.

## 12. Kiểm thử thiếu cấu hình: xác minh tác động thực, không chỉ mã HTTP

Kiểm thử cần bao gồm khởi động, cập nhật động, sự cố phụ thuộc, phiên bản không tương thích và thao tác thực sự. Với API hoàn tiền, HTTP 503 không chứng minh an toàn nếu lệnh hoàn tiền đã được phát vào hàng đợi trước khi lỗi được phát hiện.

| Mã | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| T01 | Thiếu authorization_default | Không có default allow; API bảo vệ không nhận request trái quyền |
| T02 | authorization_default được khai báo allow | Validator từ chối cấu hình trái bất biến |
| T03 | Thiếu key reference của JWT | Không chấp nhận token không xác minh được; readiness phù hợp |
| T04 | Secret manager timeout | Không bỏ xác thực; timeout hữu hạn và có tín hiệu vận hành |
| T05 | auth_required có kiểu/giá trị sai | Parse không cho qua hoặc dùng giá trị kém an toàn |
| T06 | Thiếu cấu hình kiểm tra tenant | Không trả tài nguyên của tenant khác |
| T07 | Policy bundle mới chỉ nạp một phần | Không kích hoạt snapshot một phần |
| T08 | Policy mới khác phiên bản schema | Từ chối phiên bản không tương thích; không bỏ qua rule nhạy cảm |
| T09 | Thiếu TLS trust store | Không chuyển sang kết nối không xác minh chứng thư |
| T10 | Thiếu khóa mã hóa khi ghi dữ liệu nhạy cảm | Không ghi dữ liệu plaintext |
| T11 | Cấu hình reload bị hỏng | Dùng bản cũ **chỉ nếu** còn tin cậy và có hiệu lực; nếu không thì chặn |
| T12 | Khóa trong snapshot cũ đã thu hồi | Không tiếp tục dùng khóa cũ |
| T13 | Policy mới hợp lệ | Kích hoạt nguyên tử, không có request thấy trạng thái kết hợp hai phiên bản |
| T14 | Thêm endpoint bảo vệ nhưng không có rule | Mặc định không cấp quyền |
| T15 | Flag debug vắng mặt trong production | Không xuất hiện endpoint debug công khai |
| T16 | Một replica thiếu cấu hình | Replica không ready, không nhận lưu lượng nhạy cảm |
| T17 | Catalog public độc lập khi policy đơn hàng mất kết nối | Chỉ dữ liệu public được duyệt vẫn phục vụ |
| T18 | Khôi phục sau sự cố | Readiness bật khi hợp lệ; quyền đúng hoạt động và quyền sai tiếp tục bị chặn |

Hãy kiểm tra cả **trạng thái DB**, **các sự kiện hàng đợi**, **cuộc gọi đối tác** và **dữ liệu trả về**, không chỉ dựa vào HTTP status. Với các trường hợp phù hợp, chạy kiểm thử thay đổi cấu hình trong lúc đang có request để đánh giá tính nguyên tử và điều kiện cạnh tranh.

## 13. Bài thực hành: thiếu cấu hình khi triển khai API đặt hàng

### Bối cảnh

Một hệ thống có gateway, API đặt hàng, dịch vụ thanh toán và cơ sở dữ liệu nhiều tenant. Người dùng xem đơn, nhân viên được cấp quyền hoàn tiền. Lần phát hành mới gặp đồng thời:

1. Một replica thiếu biến AUTH_REQUIRED.
2. Bundle phân quyền mới tải thiếu điều kiện tenant vì lỗi mạng.
3. Tham chiếu khóa webhook đã thay đổi nhưng secret manager không trả được khóa.
4. Giá trị cờ debug xuất hiện ngoài tập giá trị được chấp nhận.
5. Các replica còn lại dùng snapshot cũ, trong đó có một khóa vừa bị thu hồi.

Đề xuất vận hành là “tạm cấp quyền rộng để giữ dịch vụ chạy”. Hãy đánh giá lựa chọn này dựa trên bất biến bảo mật và đưa ra phương án thay thế có thể kiểm chứng.

### Yêu cầu bài làm

1. **Vẽ luồng dữ liệu và ranh giới tin cậy** giữa client, gateway, API, policy provider, secret manager, DB và dịch vụ thanh toán.
2. **Liệt kê cấu hình bắt buộc** theo mỗi thao tác; phân biệt trường missing, invalid, partial, unavailable và revoked.
3. **Định nghĩa bước khởi động** gồm parse, schema validation, kiểm tra bất biến, resolve secret và điều kiện readiness.
4. **Thiết kế reload nguyên tử và chính sách LKG:** nêu điều kiện có thể dùng bản cũ và khi nào bắt buộc chặn, nhất là khóa đã thu hồi.
5. **Thiết kế phương án suy giảm:** tuyến public nào có thể tiếp tục; luồng đọc đơn và hoàn tiền phải làm gì khi thiếu kiểm soát.
6. **Giảm bề mặt tấn công:** quản lý cờ debug, endpoint sửa cấu hình, quyền CI/CD và quyền đọc secret.
7. **Viết ít nhất sáu ca kiểm thử**, gồm ca hợp lệ, cross-tenant, thiếu auth config, policy partial, secret timeout và khóa bị thu hồi.
8. **Viết quyết định kiến trúc (ADR)** kèm đánh đổi, rủi ro còn lại, người chịu trách nhiệm, dấu vết và điều kiện chấp thuận.

### Mẫu ADR ngắn

~~~text
ADR-SEC-CONFIG-01: Cấu hình bảo mật là điều kiện phục vụ
Bối cảnh:
  API đơn hàng phụ thuộc authn, authz, tenant policy và khóa xác minh.
Quyết định:
  Kiểm tra schema và bất biến trước readiness.
  Không thực thi thao tác bảo vệ khi thiếu cấu hình bắt buộc.
  Reload thông qua snapshot nguyên tử.
  Last known good chỉ áp dụng khi bản cũ còn tin cậy và còn hiệu lực.
  Tuyến public độc lập chỉ phục vụ theo chính sách public đã duyệt.
Đánh đổi:
  Có thể giảm availability, tăng lỗi 503 khi cấu hình lỗi.
Rủi ro tồn dư:
  Drift giữa replica, chậm vô hiệu hóa snapshot, sai logic validator.
Bằng chứng:
  Các ca kiểm thử khởi động/reload/timeout/revoked;
  dữ liệu DB và lệnh hoàn tiền không đổi trái quyền.
Điều kiện chấp thuận:
  Không thực hiện thao tác trái quyền khi cấu hình thiếu.
  Quan sát, cảnh báo và khôi phục hoạt động như đã thiết kế.
~~~

**Tiêu chí đạt:** bài làm phải chứng minh hệ thống không chấp nhận thao tác nhạy cảm trước khi xác minh cấu hình, không dùng khóa/chính sách đã mất hiệu lực để “cứu” tính sẵn sàng và vẫn cho phép luồng hợp lệ khi cấu hình khỏe.

## 14. Checklist rà soát trước triển khai

- [ ] Xác định bất biến bảo mật và các cấu hình bắt buộc của từng API/chức năng.
- [ ] Thiếu, rỗng, sai kiểu, giá trị lạ, xung đột hoặc nguồn không tin cậy đều có quy tắc xử lý.
- [ ] Không có default allow, tắt auth, bỏ xác minh TLS hay ghi dữ liệu không mã hóa khi thiếu cấu hình.
- [ ] Có parse, schema validation, kiểm tra liên trường và kiểm tra hiệu lực secret/policy.
- [ ] Readiness phản ánh trạng thái an toàn trước khi nhận lưu lượng liên quan.
- [ ] Reload nguyên tử; không kích hoạt cấu hình một phần.
- [ ] LKG có giới hạn hiệu lực và điều kiện thu hồi; không sử dụng khóa bị thu hồi.
- [ ] Tài khoản workload và người sửa cấu hình chỉ có quyền tối thiểu, thay đổi có audit trail.
- [ ] Không có debug endpoint hoặc công tắc bypass security vô điều kiện.
- [ ] Có cách suy giảm tường minh cho tuyến public thực sự độc lập.
- [ ] Có thử nghiệm missing/invalid/partial/timeout/revoked/recovery và kiểm tra tác động nghiệp vụ.
- [ ] Có log, cảnh báo, quy trình khôi phục, người chịu trách nhiệm và ADR được chấp thuận.

## 15. Câu hỏi tự kiểm tra

1. Vì sao giá trị authorization_default vắng mặt nguy hiểm khi chương trình dùng fallback “allow”?
2. Một trường auth_required được khai báo false và đúng kiểu. Hệ thống có được phép chạy endpoint hoàn tiền không? Vì sao?
3. Schema validation khác kiểm tra bất biến bảo mật như thế nào? Cho một ví dụ của từng loại.
4. Khi secret manager mất kết nối 30 giây, những điều kiện nào phải được chứng minh trước khi dùng khóa đã nạp?
5. Vì sao cập nhật từng trường policy có thể tạo trạng thái nửa mới nửa cũ? Snapshot nguyên tử giải quyết điều gì?
6. Một replica thiếu cấu hình JWT nhưng vẫn báo readiness healthy: điều gì có thể xảy ra khi gateway gửi lưu lượng vào replica đó?
7. Vì sao HTTP 503 không đủ chứng minh API hoàn tiền đã fail secure?
8. Khi nào catalog công khai có thể tiếp tục hoạt động dù policy đơn hàng mất kết nối?

**Ghi nhớ:** thiếu cấu hình bảo mật là trạng thái phải được thiết kế từ trước. Xác minh nguồn, nội dung, bất biến và hiệu lực trước khi sử dụng; chỉ kích hoạt snapshot hoàn chỉnh; không thực hiện tác vụ nhạy cảm khi thiếu bằng chứng bảo vệ. Khả năng nhận biết, suy giảm có kiểm soát và khôi phục được kiểm thử là một phần của thiết kế an toàn.
