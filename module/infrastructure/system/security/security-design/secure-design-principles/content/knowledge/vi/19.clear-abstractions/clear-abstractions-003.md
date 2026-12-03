# Ẩn chi tiết credential và policy

## 1. Bài toán: ẩn triển khai bảo mật, không được ẩn điều kiện an toàn

**Clear abstractions (trừu tượng hóa rõ ràng)** trong thiết kế an toàn là tổ chức các chức năng thành **hợp đồng có ý nghĩa, trách nhiệm và giới hạn minh bạch**, để thành phần gọi sử dụng một cơ chế đúng cách mà không phải biết hoặc thao tác trực tiếp với những chi tiết nguy hiểm của nó. Với **credential** và **security policy**, điều này có nghĩa:

- Không để nghiệp vụ tự lưu, in, truyền hoặc lựa chọn tùy ý **mật khẩu, API key, private key, access token và quyền quản trị**.
- Không buộc mỗi controller tự viết lại việc xác minh danh tính, chọn policy, xây đối tượng quyền và diễn giải quyết định.
- Cung cấp một interface nói rõ **ai**, **hành động nào**, **trên tài nguyên nào**, **ở ngữ cảnh nào**, **bằng chứng thẩm quyền nào** và **khi không thể xác minh sẽ làm gì**.
- Giấu sự phức tạp của kho secret, credential rotation, token exchange, cache và việc truy vấn PDP **sau một lớp có trách nhiệm và có thể kiểm chứng**.

**Không được nhầm “ẩn chi tiết” với “security through obscurity”.** Việc giấu tên API key hoặc giấu mã nguồn policy không tự làm hệ thống an toàn. Ngược lại, nếu abstraction giấu cả yêu cầu authorization, hành vi fallback và side effect, người dùng API có thể tưởng đã an toàn trong khi hệ thống đang cho phép thao tác sai.

Ví dụ, một dịch vụ gửi thông báo cần gửi email cho khách hàng. Nghiệp vụ nên gọi **notification.send(authorized_request)** và biết rằng yêu cầu phải được cho phép; nó không cần đọc SMTP password hoặc tự quyết định key nào thuộc production. Nhưng interface đó không được tự dùng một tài khoản admin toàn quyền mà không kiểm tra tenant, mục đích gửi và người nhận.

Bài **“Ẩn chi tiết credential và policy”** thuộc chương **Clear abstractions** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung hướng tới việc vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu** và **xử lý lỗi theo hướng bảo vệ hệ thống**; đồng thời thực hành xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài học, người học có thể:

1. Phân biệt **che giấu vật liệu bí mật**, **trừu tượng hóa credential**, **trừu tượng hóa quyết định policy** và **thực thi authorization**.
2. Xây dựng interface có **security contract rõ**, không trao raw secret, quyền rộng hoặc cờ bỏ kiểm tra cho caller.
3. Tách **Credential Provider**, **Identity/Delegation**, **Policy Decision Point (PDP)** và **Policy Enforcement Point (PEP)** theo trách nhiệm.
4. Kiểm soát credential vòng đời: cấp phát, lưu trữ, sử dụng, rotate, thu hồi, cache và xử lý khi kho secret/KMS lỗi.
5. Tránh **confused deputy**, quyền mặc định quá rộng, policy bị bỏ qua, cache cấp quyền sai và tiết lộ thông tin qua lỗi/log.
6. Kiểm thử được cả đường **Permit**, **Deny**, **lỗi phụ thuộc**, **thay đổi theo thời gian**, **đường bypass** và side effect thật.

### Một nguyên tắc xuyên suốt

> **Ẩn việc thực thi, làm rõ lời hứa bảo mật.** Caller không cần biết private key nằm ở đâu, nhưng phải biết thao tác nào có thể xảy ra, quyền gì là bắt buộc và kết quả không đủ quyền có thực sự bị chặn hay không.

## 2. Credential, identity, authority, policy và enforcement khác nhau ở đâu?

Nếu gom mọi thứ vào một lớp có tên SecurityUtil mà không phân biệt chức năng, hệ thống rất dễ phát sinh các phương thức kiểu **isAdmin()**, **getSecret()**, **authorizeOrDefault()** hoặc **runAsSystem()** có ý nghĩa mơ hồ.

| Khái niệm | Vai trò | Ví dụ | Điều không tự suy ra |
| --- | --- | --- | --- |
| **Credential** | Vật liệu hoặc bằng chứng dùng để chứng minh danh tính/quyền trong một giao thức | Private key, mTLS certificate, bearer token, API key | Người sở hữu có quyền với mọi resource |
| **Identity** | Danh tính principal đã được xác minh theo một ngữ cảnh | User U, workload Orders Service | Có quyền hoàn tiền hoặc export |
| **Authority / delegation** | Thẩm quyền được cấp với action, scope, thời hạn/điều kiện | U được đọc order 101 của tenant A | Được chuyển quyền vô hạn sang service khác |
| **Policy** | Quy tắc hoặc dữ liệu quyết định thẩm quyền | Chỉ support được refund trong hạn mức | Việc kiểm tra đã xảy ra trên mọi đường |
| **PDP** | Thành phần đánh giá policy để đưa ra quyết định | OPA-based service hoặc authorization engine nội bộ | Có thể chặn side effect nếu caller bỏ qua quyết định |
| **PEP** | Thành phần cưỡng chế quyết định trước thao tác | Guard ở service, API, worker, DB proxy | Policy luôn hợp lệ nếu context thiếu |
| **Secret manager / KMS** | Quản lý bí mật hoặc thao tác mật mã | Vault, cloud secret manager, KMS Sign/Decrypt | Mọi workload có quyền gọi đều được dùng mọi key |
| **Business invariant** | Điều kiện nghiệp vụ vẫn phải đúng | Refund không vượt số tiền hợp lệ | Chỉ cần JWT hợp lệ là đủ |

Một người dùng được **xác thực** không đương nhiên **được phân quyền**. Một credential có thể hợp lệ nhưng sai **audience, tenant, action hoặc thời điểm**. Một quyết định **Permit** có thể đúng cho request cũ, nhưng không áp dụng cho một object mới.

### “Ẩn” điều gì, “hiện” điều gì?

| Nên ẩn sau interface | Nên làm rõ trong contract |
| --- | --- |
| Private key, raw password, refresh token, signing key | Thành phần nào được phép sử dụng một năng lực |
| Địa chỉ kho secret và cơ chế retry nội bộ | Hành động nào được thực thi và giới hạn |
| Chi tiết token exchange, chứng thư, khóa luân phiên | Danh tính nguồn và delegated authority được kiểm chứng |
| Policy storage format, query PDP, schema nội bộ | Input bắt buộc: subject/action/resource/context |
| Cách lưu cache quyết định và invalidate | Thời hạn hiệu lực, lỗi, Deny, điều kiện sử dụng lại |
| Chi tiết implementation của SDK | Side effect, idempotency, audit, quota, cách thu hồi |

**Không nhất thiết giấu nội dung policy khỏi chủ dữ liệu, người review bảo mật hoặc auditor.** Họ cần quyền truy xuất version, rationale, phạm vi và kết quả test theo trách nhiệm. Cần **hạn chế quyền sửa policy và bí mật vận hành**, không biến policy thành “hộp đen không ai kiểm chứng”.

## 3. Vì sao abstraction thiếu rõ ràng trở thành lỗ hổng bảo mật?

Một lớp wrapper tên **SafeDatabase** hoặc **SecureClient** không đủ chứng minh an toàn. Hãy xét ba anti-pattern:

~~~python
# SAI: quyền mạnh được ẩn nhưng không bị giới hạn.
def get_customer(tenant_id, customer_id):
    return admin_db.query(
        "SELECT * FROM customers WHERE id = ?",
        [customer_id],
    )

# SAI: lỗi policy lại biến thành cho phép.
def is_allowed(user, action, resource):
    try:
        return policy_client.check(user, action, resource)
    except Exception:
        return True

# SAI: business code lấy raw secret để truyền khắp nơi.
def send_notification(body):
    password = secrets.get("prod/global-smtp-password")
    return smtp.send(password, body)
~~~

Ở hàm thứ nhất, **tenant_id không được ràng buộc vào truy vấn**, còn admin DB credential có thể đọc tất cả. Ở hàm thứ hai, lỗi PDP tạo đường **fail-open**. Ở hàm thứ ba, raw secret thoát khỏi ranh giới quản lý và có thể bị log, giữ trong memory, đưa vào exception hoặc tái sử dụng sai mục đích.

### Dấu hiệu đáng nghi khi review interface

- Một phương thức nhận **role_name, db_admin=True, skip_auth=True, trust_internal=True, raw_sql** từ caller.
- Tên **authorize()** nhưng trả bool mặc định hoặc lặng lẽ bỏ qua lỗi.
- Lớp CredentialProvider có phương thức **dump_all_secrets()** dùng được ở runtime thông thường.
- SDK trả raw access token cho bất kỳ module nào, rồi kỳ vọng các module tự bảo vệ.
- Policy client chỉ nhận **user_id** và **is_admin** mà không có action/resource/context.
- Token của tenant A được cache để dùng cho B vì key chỉ có service name.
- Một exception chứa nguyên request headers, URL ký hoặc private key.
- Cơ chế thử lại bằng **credential admin** nếu credential hẹp hết hạn hoặc lỗi.

Điểm chung là **implementation bị giấu, còn việc vượt quyền lại dễ dàng**. Một abstraction tốt phải làm con đường đúng trở nên đơn giản và **con đường nguy hiểm khó hoặc không thể gọi** từ nghiệp vụ thông thường.

## 4. Threat model cho credential và policy abstraction

Trước khi thiết kế lớp bao, cần xác định kẻ tấn công kiểm soát được cái gì. Một vài giả định:

1. User tenant A có thể gửi request và thay các trường trên client.
2. Một workload nội bộ có thể bị chiếm credential và gọi những API nó được phép tiếp cận.
3. Một lập trình viên có thể vô tình log secret hoặc tái sử dụng token không đúng audience.
4. Một queue message bị replay hoặc sửa trước khi worker xử lý.
5. Identity provider/PDP/secret manager/KMS không khả dụng trong lúc hệ thống đang hoạt động.
6. Operator có thể đổi policy hoặc cấp role, nhưng không nên tự duyệt mọi thay đổi.
7. Thông tin nhạy cảm có thể rời service qua logs, traces, cache, URL, backups hoặc môi trường staging.

| Mục tiêu bị tấn công | Đường rủi ro | Boundary cần kiểm soát |
| --- | --- | --- |
| Private key/secret | Caller yêu cầu raw key hoặc đọc secret không thuộc scope | Workload → KMS/Secret Store |
| Quyền người dùng | Caller giả mạo principal, tenant, role hoặc policy context | Client → Business Service |
| Quyền service | Workload hợp lệ dùng API có quyền cao hơn nhiệm vụ | Service → Privileged Adapter |
| Quyết định PDP | Bỏ qua Deny, timeout→Permit, decision cache sai | PEP → PDP và PEP → side effect |
| Dữ liệu đa tenant | DB credential dùng chung quá rộng | Business Service → DB |
| Dữ liệu xuất | Tạo link/report public hoặc gửi ra URL tùy ý | Worker → Storage/External Destination |
| Tính nhất quán theo thời gian | Dùng Permit/token/job hết hạn | Queue → Worker → Data Store |
| Control plane | Tự cấp quyền, sửa policy rồi xóa audit | Operator/CI → IAM/Policy/KMS |

**Abstraction boundary không đồng nghĩa trust boundary thực thi.** Một class Python có thể che secret trong code, nhưng nếu toàn bộ process đều dùng cùng hệ quyền OS và có thể import/raw-query kho secret, giới hạn bảo mật thực tế vẫn phụ thuộc **IAM, process boundary, sandbox, network và KMS policy**. Cần mô tả chính xác mức bảo đảm, không tuyên bố một wrapper class cô lập được code độc hại trong cùng process.

## 5. Kiến trúc tham chiếu: business code không trực tiếp cầm credential

Một mô hình có thể tách các thành phần:

~~~mermaid
flowchart LR
    C[Client hoặc workload gọi] -->|B1: input + identity proof| API[Business API / PEP]
    API -->|B2: subject-action-resource-context| AUTHZ[Authorization Facade]
    AUTHZ --> PDP[Policy Decision Service]
    PDP --> STORE[(Policy Store / versioned)]
    API -->|Permit + verified scope| ADAPTER[Business Adapter]
    ADAPTER -->|B3: scoped operation| CRED[Credential Provider]
    CRED -->|B4: scoped use / lease| KMS[Secret Manager / KMS]
    ADAPTER -->|B5: scoped queries| DB[(Protected DB)]
    ADAPTER -->|B6: side effect| EXT[External Provider]
    OP[Operator / CI] -->|B7: managed changes| STORE
    OP -->|B8: privileged workflow| KMS
~~~

Ở đây **B1–B8** là boundary minh họa, không phải chuẩn số thứ tự bắt buộc. Mỗi thành phần có trách nhiệm cụ thể:

- **Business API/PEP** biết action/resource và có thể chặn thao tác nhạy cảm trước side effect.
- **Authorization Facade** chuẩn hóa việc xây request cho PDP, giải thích outcome và nghĩa vụ; **không tự cấp quyền** nếu thiếu dữ liệu.
- **Policy Decision Service** quản lý quyết định theo policy/version, không phải nơi duy nhất thực thi.
- **Business Adapter** cung cấp chức năng nghiệp vụ hẹp (ví dụ hoàn tiền một giao dịch), thay vì nhận credential tùy ý.
- **Credential Provider** chọn đúng danh tính/credential với scope, xử lý lease/rotation và không để caller đọc raw secret nếu không cần.
- **Secret Manager/KMS** thực thi quyền truy cập secret/key của workload ở tầng hạ tầng.
- **DB/Provider** kiểm soát riêng và tạo tác động cuối, có cơ chế idempotency/đối soát khi cần.
- **Control plane** bảo vệ quyền sửa policy, grant, key và cấu hình bằng role, phê duyệt, audit.

### Không có “security magic” trong sơ đồ

Để mô hình này thật sự an toàn phải kiểm tra **có đường nào gọi trực tiếp DB, KMS hoặc external provider bỏ qua adapter/PEP không**, ai được sửa policy, và tài khoản runtime có quyền gì. Nếu bất kỳ service nào có thể lấy admin credential rồi gọi provider, kiến trúc có một đường bypass dù business API được vẽ rất đẹp.

### Ranh giới trách nhiệm minh họa

| Thành phần | Được biết | Không cần/không nên được biết | Nghĩa vụ |
| --- | --- | --- | --- |
| Order controller | Request, principal đã xác minh, action, order ID | Private key, connection string admin | Dừng request trái quyền |
| Authorization facade | Subject/action/resource/context, policy metadata tối thiểu | Raw DB password, payload nhạy cảm không cần | Gửi context chuẩn, trả quyết định có loại |
| PDP | Policy và thuộc tính cần đánh giá | Thông tin vượt mục đích, quyền tạo side effect | Quyết định rõ, phiên bản và obligations |
| Payment adapter | Transaction đã được duyệt, payment reference | Credential plaintext nếu KMS có thể ký/gọi thay | Chống lệnh sai, replay và idempotency |
| Credential provider | Workload identity, resource, action, credential scope | Quyền nghiệp vụ user nếu không cần cho secret use | Giới hạn credential, không fallback rộng |
| KMS/Secret Store | IAM principal, key/secret ID, grant/policy | Trạng thái hoàn tiền trừ khi policy dùng đến | Chặn use/decrypt/issue sai quyền |
| Admin tool | Policy/key change proposal đã được phê duyệt | Sử dụng user session cho quyền toàn cục | SoD, audit và giới hạn thực thi |

## 6. Thiết kế contract của abstraction: làm rõ quyền và side effect

Một phương thức có tên **execute(request)** thường che quá nhiều thông tin. Một contract tốt ưu tiên tên hành động nghiệp vụ và **định nghĩa được những gì phải kiểm chứng**.

Ví dụ contract cho hai khả năng:

~~~text
Authorization:
  evaluate(
    verified_subject,
    action,
    resource,
    trusted_context
  ) -> Permit | Deny | Indeterminate | NotApplicable

Credential use:
  sign_payment_request(
    verified_execution_authority,
    payment_reference,
    bounded_payload
  ) -> SignedRequest | Refused | Unavailable

Không phơi ra ở public/business API:
  get_raw_private_key(key_name)
  execute_any_sql(db_admin_password, query)
  call_as_root(ignore_policy=True)
~~~

### Hợp đồng phải cho người gọi biết đủ

| Thuộc tính | Nội dung cần viết rõ trong API contract |
| --- | --- |
| Preconditions | Subject/workload đã xác minh; action/resource/context hợp lệ |
| Authority | Ai cấp quyền, bằng chứng nào được kiểm tra, scope/expiry ở đâu |
| Postconditions | Permit thì làm gì, Deny thì chắc chắn không tạo tác động gì |
| Side effects | DB write, event, payment, file, email, key use có thể xảy ra ở bước nào |
| Error semantics | Không đủ quyền, dữ liệu thiếu, phụ thuộc lỗi, timeout, xung đột |
| Idempotency | Request lặp được nhận diện, scope nào dùng chung key |
| Confidentiality | Những field/secret không được trả hoặc ghi log |
| Observability | Audit/trace fields đủ cho truy vết mà không lộ credential |
| Lifetime | Credential/decision/job sống bao lâu; thu hồi và rotation ảnh hưởng thế nào |
| Ownership | Ai review policy, thay contract, vận hành key và xử lý sự cố |

**Abstraction phải hạn chế hành động nguy hiểm bằng thiết kế.** Hãy cung cấp **submit_refund(approved_refund)** thay vì **send_payment_request(url, api_key, payload, skip_validation)** cho các caller nghiệp vụ. Phương thức cụ thể vẫn cần guard về thẩm quyền và ngữ nghĩa ở nơi thực thi.

## 7. Credential Provider: ẩn vật liệu bí mật, nhưng không ẩn phạm vi sử dụng

**Credential Provider** là lớp cung cấp năng lực xác thực hoặc thao tác đặc quyền phù hợp với **workload**, **đích** và **mục đích**. Thiết kế tốt giúp nghiệp vụ không cần giữ mật khẩu/key hoặc viết code tự đọc secret store.

Có hai mức abstraction thường gặp:

1. **Provider trả credential thời hạn ngắn** cho một client được kiểm soát. Caller vẫn nhận vật liệu có thể dùng để xác thực, nên phải quản lý bảo mật trong memory/log/exception, cache, rotation và scope.
2. **Provider thực hiện thao tác thay caller** như KMS Sign, HSM Sign hoặc một adapter gửi yêu cầu bằng credential được giữ bên trong. Caller chỉ nhận kết quả hợp lệ, giảm số nơi chạm raw secret. Đây là lựa chọn mạnh khi mục tiêu là **không lộ key** khỏi vùng quản lý.

| Hình thức | API minh họa | Điều đạt được | Điều chưa tự bảo đảm |
| --- | --- | --- | --- |
| Secret reference | **SecretRef("payment/provider-A")** | Không đặt plaintext trong source/config | Caller có thể dùng reference để lấy secret nếu IAM rộng |
| Scoped credential lease | **lease_for(workload, audience, action)** | TTL và phạm vi sử dụng rõ hơn | Raw credential có thể bị lộ khi cấp cho caller |
| Opaque capability handle | **AuthorizedPaymentHandle** | Giới hạn cách gọi qua interface và nguồn tạo handle | Nếu là bearer handle, ai giữ nó có thể dùng trong phạm vi cấp |
| Service-mediated operation | **payment_adapter.refund(verified_transaction)** | Nghiệp vụ không cầm credential provider | Adapter phải tự cưỡng chế scope và chống confused deputy |
| KMS operation | **kms.sign(key_id, digest)** với IAM policy | Private key không cần đi ra khỏi KMS | Caller có quyền ký vẫn có thể ký sai dữ liệu nếu không có policy nghiệp vụ |

**Ẩn một chuỗi vào object không làm nó hết là bí mật.** Nếu object có hàm toString(), serialize(), debug_repr() hoặc exception hiển thị raw key, secret vẫn có thể rò. Nếu handle bản thân có thể dùng để thực hiện hành động, nó cũng cần được đối xử như **năng lực bảo mật**: bảo vệ khỏi sao chép, giới hạn thời hạn, audience, scope và thu hồi.

### Ví dụ: caller phải truyền mục đích, không truyền secret

~~~python
# Pseudocode về giao diện, không phải một thư viện KMS hoàn chỉnh.
class CredentialUsePort:
    def sign_approved_payment(self, authority, transaction):
        """Chỉ ký lệnh đã đáp ứng contract và quyền thực thi."""
        raise NotImplementedError

def execute_refund(verified_authority, approved_transaction, signing_port):
    # Nghiệp vụ không cần biết private key nằm trong HSM,
    # KMS, vùng nhớ của adapter hoặc được rotation thế nào.
    signed_request = signing_port.sign_approved_payment(
        authority=verified_authority,
        transaction=approved_transaction,
    )
    return send_with_idempotency_and_reconciliation(signed_request)
~~~

Tên **verified_authority** không phải bảo đảm tự nhiên. Thành phần tạo ra nó phải xác minh danh tính, action, resource, hạn, approval và không cho input không đáng tin tự xây đối tượng quyền. Bên trong **sign_approved_payment** vẫn phải từ chối nếu authority hoặc transaction không phù hợp. Một class wrapper chỉ làm giảm rủi ro lỗi vô tình, không thay thế IAM/KMS grants chống workload bị chiếm.

### Không đưa tùy chọn “nâng quyền” vào API thường

Không thiết kế các tham số như:

~~~text
get_credential(
  tenant=caller_input,
  desired_role="admin",
  ignore_expiration=true
)

sign_with_any_key(
  key_id=caller_input,
  arbitrary_payload=caller_input
)
~~~

Nếu một dịch vụ có quyền lựa chọn key hoặc role, lựa chọn đó phải được ràng buộc bởi **allowlist, nguồn registry đáng tin, IAM policy và thẩm quyền trên resource**. Nhu cầu quản trị hợp lệ đi qua một **workflow riêng có phê duyệt**, không mở cờ bypass trong SDK nghiệp vụ.

## 8. Vòng đời credential: cấp, dùng, thay, thu hồi và phục hồi

Một abstraction có thể che việc cấp phát nhưng vẫn phải xử lý **thời hạn và thay đổi trạng thái** của credential. Nếu một lớp cache secret tồn tại vô hạn, việc rotate ở vault có thể không thay đổi behavior của process đang chạy.

~~~mermaid
flowchart LR
    A[Identity / workload được xác minh] --> B[Policy kiểm tra scope]
    B -->|Cho phép| C[Issue credential lease / opaque capability]
    B -->|Từ chối| X[Không cấp quyền]
    C --> D[Use: đúng audience, resource, action]
    D --> E[Hết hạn hoặc cần rotate]
    E --> F[Thu hồi / thay bằng credential mới]
    F --> G[Kiểm chứng các phiên cũ bị xử lý theo chính sách]
~~~

### Bảng lifecycle

| Giai đoạn | Security contract | Lỗi thường gặp |
| --- | --- | --- |
| Cấp phát | Chỉ principal đã xác minh và được cấp đúng resource/action | Client chọn role/key tùy ý |
| Phân phối | Truyền qua kênh bảo vệ, tránh log, hạn chế nơi lưu | Copy raw secret vào response, chat, ticket hoặc env không kiểm soát |
| Sử dụng | Đúng audience, endpoint, thời hạn, tenant và action | Dùng token payment để gọi API admin |
| Cache | Scope key, TTL ngắn phù hợp, giới hạn memory/log | Secret hoặc Permit cache vô hạn, dùng chung nhiều tenant |
| Rotation | Có chiến lược chuyển tiếp an toàn, xử lý credential cũ | Update vault nhưng instance tiếp tục dùng key cũ |
| Revocation | Xác định độ trễ chấp nhận được và vị trí kiểm tra | Hứa thu hồi tức thời với bearer token còn hiệu lực |
| Khôi phục | Fallback chỉ dùng nguồn/thẩm quyền tương đương đã được duyệt | Khi vault lỗi thì đọc mật khẩu admin hardcode |
| Audit | Ghi actor, key reference, action, kết quả, không ghi secret | Log bearer token, private key hoặc toàn bộ payload |

### Credential có hạn không đồng nghĩa được thu hồi tức thời

Một bearer access token có thể tiếp tục hợp lệ tới **exp** nếu hệ thống chỉ kiểm tra chữ ký và hạn. Một quyền trong database có thể bị thu hồi nhanh hơn, nhưng kết nối đang mở hoặc dữ liệu đã giải mã/cache có thể còn tác động. Một presigned URL có thể được dùng tới hạn nếu storage không kiểm tra lại trạng thái session.

Thiết kế phải nêu **cửa sổ hiệu lực và thu hồi thực tế**, thay vì chỉ ghi “support revoke”. Khi yêu cầu thu hồi gần tức thời, cân nhắc token lifetime ngắn, kiểm tra trạng thái trực tuyến, phiên bản quyền, denylist hoặc proxy có PEP ở thời điểm sử dụng — theo tradeoff độ sẵn sàng/độ trễ phù hợp.

### Các nguyên tắc thực hành

- **Không hardcode** raw credential trong repository, image hoặc code samples production.
- Không chuyển plaintext secret qua cùng bus hoặc log dùng chung chỉ để giảm vài dòng code.
- Mỗi workload có identity/credential phù hợp, không tái sử dụng service account admin cho tất cả.
- Không mở quyền nếu Credential Provider trả null, timeout, parse error hoặc quyền key không hợp lệ.
- Dùng **managed identity/workload identity** và **secretless access** khi nền tảng hỗ trợ, nhưng vẫn cần kiểm soát audience, scope và lifecycle.
- Kiểm thử khi rotation đúng giữa một transaction, khi worker đang chờ và khi instance restart.

## 9. Policy Facade: đơn giản hóa việc quyết định, không biến Deny thành boolean mơ hồ

Một **Policy Facade** giúp nghiệp vụ gửi các thuộc tính đúng định dạng cho PDP và nhận **decision có kiểu**, thay vì mỗi service tự so sánh role với một chuỗi.

### Contract tối thiểu

~~~text
AuthorizationRequest:
  subject:
    verified_principal_ref
    delegated_authority_ref (nếu có)
  action: enum hoặc identifier đã định nghĩa
  resource:
    type
    id
    tenant / owner / classification (từ nguồn đáng tin)
  context:
    environment, purpose, transaction state, amount, time...

AuthorizationDecision:
  outcome: Permit | Deny | Indeterminate | NotApplicable
  policy_version
  obligations / advice (nếu policy dùng)
  validity / expiry / correlation reference (nếu có)
~~~

Đây là contract khái niệm. Các hệ thống PDP khác nhau có thể có outcome/attribute khác nhau; nếu API dùng enum nội bộ thì cần chuyển đổi đúng ngữ nghĩa. **Không tự coi NotApplicable là Permit** chỉ vì “không tìm thấy rule nào cấm”.

### Điều gì xảy ra khi decision có nghĩa vụ?

Một Permit có thể kèm điều kiện:

- **Step-up authentication** trước khi thực hiện thao tác nhạy cảm.
- **Dual approval** hoặc approval-bound payload cho thay đổi rủi ro cao.
- **Chỉ trả một số trường** và che PII theo role/purpose.
- **Giới hạn số dòng, thời điểm, địa điểm hoặc tenant** khi xuất dữ liệu.
- **Audit bắt buộc** trước hoặc đồng thời với side effect theo độ bền cần thiết.

Nếu PEP không thể thực hiện một nghĩa vụ **bắt buộc**, không được coi Permit đó là quyền hoàn chỉnh. Cần chỉ rõ nghĩa vụ nào là enforceable, cách xác minh và điều kiện dừng.

### Không tạo một hàm isAllowed(user) thiếu ngữ cảnh

~~~python
# SAI: thiếu action, resource và context để phân quyền chính xác.
if security.is_allowed(user):
    return database.get_customer(any_customer_id)

# HƯỚNG ĐÚNG: quyết định gắn đủ ngữ cảnh, thực thi tại điểm chặn.
decision = policy.evaluate(
    subject=verified_user,
    action="customers.read",
    resource=trusted_customer_record,
    context={"tenant": trusted_customer_record.tenant_id},
)
if decision.outcome != "Permit":
    return deny_without_data()
~~~

Phần code cuối vẫn là ví dụ: policy version, decision validity, obligations và nguồn dữ liệu phải được kiểm tra theo contract thực tế. Nếu **trusted_customer_record** được nạp từ DB toàn quyền trước khi authorize, cần bảo đảm không có log, exception, cache hoặc response rò dữ liệu không được phép trong quá trình nạp; nên sử dụng **query theo scope** hoặc lớp dữ liệu có privilege phù hợp.

## 10. PEP là nơi thực thi: ẩn policy implementation không được tạo đường bypass

Một facade có thể cung cấp phương thức **authorizeOrThrow()**, nhưng nếu business code có đường khác gọi thẳng repository hoặc provider, security contract chỉ được áp dụng ở “happy path”.

~~~text
Đường 1: Public Controller -> Authz Facade -> Orders Service -> DB
Đường 2: Internal Worker ---------------------> Orders Service -> DB
Đường 3: Admin CLI ---------------------------> Repository -> DB

Nếu chỉ Controller gọi authorize(), hai đường dưới có thể bypass.
~~~

Tại điểm có thể thực hiện hành động nhạy cảm, cần một **enforcement boundary** phù hợp. Ví dụ:

- Orders Service bảo đảm mọi lệnh **refund** đi qua guard chung trước khi gửi payment command.
- Worker xử lý job tự xác minh nguồn, scope và quyền thực thi, không chỉ tin rằng producer đã kiểm tra.
- DB dùng runtime role và grants phù hợp để hạn chế thao tác khi một lớp nghiệp vụ lỗi.
- Storage/KMS IAM áp chính sách riêng đối với file/keys, không tự tin một request từng đi qua API.

**Không nhất thiết mỗi tầng đều gọi cùng một PDP trên mỗi dòng code.** Mục tiêu là chứng minh **mọi đường tới tài sản đều gặp control thích hợp** và mỗi lần truy cập được trung gian kiểm tra khi cần. Có thể tái sử dụng decision trong scope giao dịch hợp lệ, nhưng phải chỉ rõ thời hạn, resource và điểm tái kiểm tra khi state thay đổi.

### So sánh middleware và guard tại business boundary

| Vị trí | Thích hợp với | Giới hạn |
| --- | --- | --- |
| Gateway/middleware | Authn, route access, rate limits, yêu cầu hình thức | Có thể không biết owner, tenant, amount, trạng thái đơn |
| Controller guard | Kiểm tra quyền user trên endpoint | Worker/internal call không đi qua controller |
| Service method PEP | Hành động nghiệp vụ cụ thể, resource authorization | Không bảo vệ DB nếu credential bị dùng trực tiếp ngoài service |
| Worker executor PEP | Async job, authority còn hạn, idempotency | Không bảo vệ object đã xuất nếu storage ACL lỗi |
| DB/RLS/IAM | Hạn chế quyền tài nguyên từ workload | Không tự hiểu toàn bộ workflow, nghĩa vụ phê duyệt |
| KMS/Storage policy | Giới hạn key use và file download | Không thay việc kiểm tra business intent |

Một abstraction tên **SecureRepository** có thể giúp áp PEP nhất quán, nhưng phải kiểm tra **mọi nơi có đường đọc/ghi khác**, bao gồm raw SQL, batch, migration, cache, search, SDK khác và các kết nối dùng secret ngoài wrapper.

## 11. Ví dụ end-to-end: hoàn tiền không phơi credential và policy internals

Thiết kế sau minh họa sự hợp tác giữa nghiệp vụ, PEP, policy và credential use. Mục tiêu là không cho caller biết hoặc lựa chọn **merchant API key**, đồng thời không để Payment Adapter tin mọi lệnh từ service nội bộ.

~~~mermaid
sequenceDiagram
    participant U as Support User
    participant O as Orders API / PEP
    participant D as Orders DB
    participant P as PDP
    participant A as Payment Adapter / PEP
    participant K as Credential Provider / KMS
    participant X as Payment Provider
    U->>O: Refund order 101, amount
    O->>O: Verify user identity and request schema
    O->>D: Read order within verified tenant scope
    D-->>O: Trusted order and version
    O->>P: subject/action/resource/context
    P-->>O: Decision + obligations + version
    alt Không có Permit hợp lệ
        O-->>U: Deny without side effect
    else Permit và nghĩa vụ đạt
        O->>A: Scoped transaction command + workload identity
        A->>A: Verify transaction/authority/state/idempotency
        A->>K: Use scoped credential or sign command
        K-->>A: Authorized operation result
        A->>X: Send bounded refund request
        X-->>A: Provider result/reference
        A-->>O: Verified outcome
    end
~~~

Với hệ thống bất đồng bộ, lệnh sau Permit có thể được ghi qua outbox và worker thực thi sau; cần **job authority** riêng và kiểm tra lại tại executor. Sơ đồ trên cố tình không cho Controller tự lấy key từ KMS.

### Pseudocode có điểm chặn trước side effect

~~~python
def request_refund(http_request, order_id, amount):
    actor = identity.verify_user(http_request)
    if actor is None:
        return unauthenticated()

    validated = refund_schema.validate(amount=amount, order_id=order_id)
    if validated is None:
        return invalid_request()

    scope = authorization.derive_scope(
        subject=actor, action="orders.refund"
    )
    if scope is None:
        return deny_without_side_effect()

    order = repository.load_order_within_scope(order_id, scope)
    if order is None:
        return not_found_without_cross_tenant_details()

    try:
        decision = policy.evaluate(
            subject=actor,
            action="orders.refund",
            resource=order,
            context={
                "tenant": order.tenant_id,
                "amount": amount,
                "state": order.state,
                "approval_ref": validated.approval_ref,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        return unavailable_without_side_effect()

    if not valid_permit_and_obligations(decision, actor, order, amount):
        return deny_without_side_effect()

    # Thực thi transaction/state guard và idempotency theo thiết kế.
    command = refund_store.create_scoped_command_atomically(
        actor=actor,
        order=order,
        amount=amount,
        authority=decision,
    )
    return payment_adapter.execute_verified_command(command)
~~~

**Đây là pseudocode học thuật.** Trong code production, việc **create command** và **execute external payment** cần quản lý giao dịch, outbox, retry và đối soát; nếu payment provider không trả kết quả rõ, không tự phát lệnh hoàn tiền lần hai. Adapter phải kiểm tra command, nguồn và thẩm quyền thực thi, không chỉ tin class name **VerifiedCommand**.

### Vì sao mô hình này giảm attack surface?

1. Controller không đọc key, không chọn policy file hay viết query PDP tùy ý.
2. Lớp policy nhận request giàu context, kiểm tra Permit hợp lệ và nghĩa vụ.
3. Business adapter nhận **một lệnh cụ thể**, không nhận raw merchant credential.
4. KMS/Secret Manager chỉ cho workload được phép dùng key hoặc nhận lease phù hợp.
5. Tài khoản DB/adapter riêng giảm tác động nếu controller hoặc worker bị chiếm.
6. Điểm side effect cuối còn có thể đối chiếu transaction và idempotency.

**Phân lớp không thể thay thế quyền hạ tầng.** Nếu controller vẫn có cùng secret manager admin token với adapter hoặc được gọi trực tiếp provider, “ẩn credential sau một class” không thực sự giới hạn hậu quả.

## 12. Contract lỗi: phân biệt Deny với hệ thống chưa đưa ra được quyết định

Một abstraction chỉ trả boolean làm caller không biết:

- Người gọi **không có quyền**.
- Resource **không tồn tại** hoặc không được phép tiết lộ.
- Policy **không áp dụng** cho action mới.
- PDP **timeout** hoặc không tải được thuộc tính bắt buộc.
- Điều kiện như step-up/approval **chưa hoàn thành**.

Các tình huống trên đều phải **không tạo side effect bảo vệ**, nhưng có thể cần mã lỗi, retry và cảnh báo khác nhau.

| Kết quả nội bộ | Hành vi PEP đối với protected action | Giao diện vận hành |
| --- | --- | --- |
| Permit hợp lệ, nghĩa vụ đã thực hiện | Cho phép action đúng scope | Audit và context hợp lệ |
| Deny | Không thực thi | Forbidden hoặc NotFound theo disclosure policy |
| NotApplicable | Không tự suy diễn Permit | Quy tắc deny/default policy hoặc cấu hình thiếu cần xử lý |
| Indeterminate | Không thực thi | Unavailable/failed decision, cảnh báo |
| Timeout hoặc lỗi mạng PDP | Không thực thi | Retry có giới hạn, không fallback allow |
| Thiếu identity/tenant/resource context | Không thực thi | Authentication/validation error phù hợp |
| Thiếu KMS key hoặc Secret Store lỗi | Không dùng key toàn cục/plaintext | Unavailable, theo quy trình khôi phục |
| Policy obligation chưa đạt | Chặn cho tới khi hoàn thành điều kiện | Chỉ rõ bước bổ sung với caller được phép |
| Credential hết hạn/bị thu hồi | Không tự đổi sang admin credential | Renew theo identity/policy hoặc từ chối |

### Ví dụ anti-pattern “khắc phục sự cố bằng cách tăng quyền”

~~~python
# SAI: chi tiết implementation không được dùng để bỏ qua policy.
try:
    token = credential_provider.get_scoped_token("payments.refund")
except TimeoutError:
    token = credential_provider.get("production_admin_token")

# SAI: policy lỗi thì coi là Permit.
try:
    permitted = authz.can(user, action, resource)
except Exception:
    permitted = True
~~~

Giải pháp là **fail secure**: không thực hiện thao tác bảo vệ khi thiếu điều kiện bắt buộc; trả lỗi dịch vụ hoặc đặt job vào trạng thái chờ/khôi phục có kiểm soát. Có thể duy trì **những chức năng không nhạy cảm** ở chế độ suy giảm, nhưng không được biến một service không có quyền thành principal toàn quyền.

### Không để exception/stack trace chứa credential

Một số SDK chèn raw header, request URI, payload hoặc config vào exception. Thiết kế logging và error mapping phải:

- Không trả **Authorization header, API key, signed URL, private key, refresh token** trong response lỗi hoặc audit.
- Chỉ log **credential reference hoặc key ID** khi chính sách cho phép; ID vẫn có thể nhạy cảm tùy hoàn cảnh.
- Không ghi nguyên body giao dịch/PII vào trace hoặc DLQ chỉ để debug.
- Trả **correlation ID và mã lỗi ổn định**, giữ thông tin kỹ thuật nhạy cảm ở vùng quan sát có quyền riêng.
- Kiểm tra lỗi của thư viện bên thứ ba, HTTP client, ORM và cơ chế retry tự động.

## 13. Context đáng tin: không để abstraction “hợp thức hóa” claim từ client

Một lớp có tên **AuthorizationContext** có thể làm interface gọn hơn, nhưng nếu bất kỳ caller nào cũng khởi tạo được context với **role=admin** hoặc **tenant=other**, abstraction sẽ biến dữ liệu tự khai thành quyền.

### Phân biệt dữ liệu yêu cầu và nguồn có thẩm quyền

| Thuộc tính | Caller có thể đề xuất? | Nguồn xác minh cuối | Nếu không kiểm tra |
| --- | --- | --- | --- |
| Tenant đích | Có thể yêu cầu tenant cụ thể | Authenticated principal, tenant registry và policy | A gọi API để đọc tenant B |
| Resource ID | Có | DB/resource owner hoặc trusted repository | BOLA/IDOR: đổi ID là đọc tài sản khác |
| Action | Giao diện hoặc enum định nghĩa | Authorization contract/PEP | Caller tự chọn “admin.export_all” |
| Role của user | Không được tự cấp quyền chỉ bằng input | IdP/authorization attributes có hiệu lực | Header role=superuser được tin |
| Purpose/ticket | Có thể nhập lý do | Workflow phê duyệt, ticket system đáng tin khi policy yêu cầu | Claim “emergency” để bỏ kiểm tra |
| Payment amount | Có thể yêu cầu một số tiền | Order state, approval và business invariant | Refund vượt hạn |
| Key reference | Thường không nên chọn tự do | Key registry, policy và KMS grants | Dùng key của tenant khác |
| Policy version | Client có thể gửi điều kiện tương thích | Policy store/version được triển khai | Đòi sử dụng version cũ cho phép rộng hơn |
| Destination | Chọn ID đích được phê duyệt nếu cần | Destination registry và quyền xuất dữ liệu | Gửi PII tới URL không thuộc quyền |
| Approval | Chỉ gửi reference | Approval store xác minh actor, payload, hạn, version | approved=true tự khai |

### Context đáng tin không phải chỉ là một type

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class VerifiedActorScope:
    principal_id: str
    tenant_id: str
    permitted_action: str
    authority_reference: str

def make_scope(untrusted_request, verified_identity, trusted_registry):
    tenant = trusted_registry.resolve_authorized_tenant(
        identity=verified_identity,
        requested_tenant=untrusted_request.tenant_ref,
    )
    if tenant is None:
        return None
    return VerifiedActorScope(
        principal_id=verified_identity.id,
        tenant_id=tenant.id,
        permitted_action="orders.read",
        authority_reference=tenant.authority_ref,
    )
~~~

**Đây chỉ là minh họa trừu tượng hóa luồng dữ liệu**: một dataclass frozen không tạo ranh giới bảo mật chống mã độc trong cùng process; code khác vẫn có thể tạo một instance với giá trị tự chọn. Phải đặt **factory/verification ở trust boundary**, giới hạn quyền vào tài nguyên ở service/DB, và không coi tên biến “Verified” là bằng chứng.

### Vấn đề “confused deputy”

Nếu service được phép ký token hoặc xuất file cho tất cả tenant, nhưng caller chỉ có quyền tenant A, service phải kiểm tra thẩm quyền của caller **đối với hành động cụ thể** trước khi sử dụng quyền của chính nó. Không thể chỉ hỏi **caller có phải service nội bộ không?**

Ví dụ, **issue_download_link(file_id)** cần xác minh file thuộc phạm vi caller và recipient, không chỉ dựa trên quyền của Signing Service. Nếu chưa kiểm tra, một caller hợp lệ có thể tạo link hợp lệ cho file của tenant B. **Lỗi nằm ở contract thẩm quyền, không phải thuật toán ký.**

## 14. Async và queue: policy abstraction phải tồn tại tới điểm thực thi

Trong hệ thống bất đồng bộ, có hai thao tác khác nhau:

1. **Submit:** nhận yêu cầu và tạo job.
2. **Execute:** worker đọc dữ liệu, dùng credential, ghi file hoặc gọi provider.

Nếu **submit_export()** kiểm tra quyền nhưng **execute_export()** chỉ tin trường **approved=true** từ queue, policy abstraction không bảo vệ đoạn có side effect. Quyền có thể bị thu hồi, job bị sửa, tài nguyên đổi owner, hoặc worker chạy từ producer khác.

### Contract job gắn scope và vòng đời

~~~yaml
# Ví dụ metadata, chưa phải bằng chứng integrity hoặc authority.
job:
  id: export-732
  action: customers.export
  source_workload: reporting-api
  requester_ref: user-17
  scope:
    tenant_ref: tenant-a
    approved_resource_set_ref: set-51
    projection: contact-summary
  authority:
    kind: scoped_transaction
    reference: grant-209
    expires_at: 2026-12-03T12:00:00Z
  policy_version_at_submission: policy-41
  request_version: 2
  idempotency_key: reporting-api:export-732
  state: Pending
~~~

Metadata trong queue hoặc DB phải được **bảo vệ chống sửa trái phép**; message JSON tự nó không phải proof. Cần kiểm tra producer identity, schema, tính toàn vẹn và khả năng consumer tái truy xuất state được duyệt.

### Executor vẫn cần guard

~~~python
def execute_export(job_id, executor_identity):
    job = trusted_job_store.get(job_id)
    if job is None or job.state != "Pending":
        return no_export()

    if not executor_authz.allowed_for_job(executor_identity, job):
        return no_export()
    if job.is_expired_or_cancelled():
        return no_export()
    if not authority_store.execution_authority_valid(job):
        return no_export()

    # Claim phải atomic; các side effect tiếp theo cần idempotency,
    # outbox và đối soát ở mức phù hợp với hệ thống.
    if not trusted_job_store.claim_version(
        job.id, expected_version=job.request_version
    ):
        return no_export()

    return report_adapter.export_scoped_data(job)
~~~

Trong hệ thống thật, một task có thể chạy bằng **quyền giao dịch/tổ chức** sau khi user rời hệ thống nếu chính sách cho phép; khi đó phải nêu authority riêng, scope, hạn và quy tắc thu hồi. Không mặc định mọi job phải dùng session của người yêu cầu; cũng không mặc định mọi job được dùng admin credential.

### TOCTOU và idempotency

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi thuộc tính thay đổi giữa lúc PEP kiểm tra và lúc executor dùng quyền. Nếu order đã hoàn tiền, user bị thu hồi hoặc approval gắn với payload cũ, không được tiếp tục bằng kết quả boolean cache không có hiệu lực.

Khi có tác động tài chính, cần thiết kế:

- **Version/transaction guard** để kiểm tra trạng thái gần lúc ghi.
- **Idempotency key** ràng buộc caller, action, resource và payload phù hợp.
- **Outbox/event consistency** nếu DB và broker không thể commit đồng thời.
- **Reconciliation** với provider khi request đã gửi nhưng mất phản hồi.
- **Bounded retry** không tự nâng quyền khi policy/credential tạm thời lỗi.

**Một wrapper giao dịch không giải quyết được tất cả khi có external side effect.** Nếu đối tác đã nhận lệnh rồi worker timeout, retry mù có thể làm lặp; phải có idempotency ở phía nhận khi được hỗ trợ hoặc cơ chế đối soát an toàn.

## 15. Cache và rotation: abstraction phải nêu điều gì còn hiệu lực

Những lớp security thường có cache để giảm thời gian gọi PDP hoặc Secret Manager. Cache có thể tăng hiệu năng nhưng cũng là **nguồn lỗi phạm vi và thu hồi**.

### Ba loại cache khác nhau

| Loại | Khóa/cache key cần cân nhắc | Rủi ro khi khóa thiếu scope |
| --- | --- | --- |
| Credential cache | Workload principal, audience, tenant/zone, resource, scope, expiry | Dùng token/key của zone A cho zone B |
| Authorization decision cache | Subject, action, resource, tenant, context liên quan, policy version/expiry | Permit Read dùng cho Delete hoặc user B |
| Result/file cache | Tenant, resource, projection, quyền nhận, data version/retention | Report của A trả cho B hoặc field PII không được phép |

**Không phải mọi thuộc tính đều cần nằm trong cache key dưới dạng text.** Có thể dùng một identifier đại diện cho **verified authorization scope** hoặc một policy decision ID đủ chặt. Điều quan trọng là cache không tái sử dụng quyết định/kết quả cho ngữ cảnh khác.

### Ví dụ cache key thiếu action

~~~python
# SAI: decision cho user và resource bị tái sử dụng với action khác.
key = f"authz:{principal_id}:{resource_id}"

# Ví dụ cách biểu diễn scope hơn:
key = (
    f"authz:{principal_id}:{tenant_id}:{action}:"
    f"{resource_id}:{policy_version}:{context_hash}"
)
~~~

Ví dụ trên chỉ là **mô tả**, không phải cache design hoàn chỉnh: context_hash phải được tính từ các thuộc tính **đã chuẩn hóa và đáng tin**, TTL/decision expiry phải được áp dụng, và policy thay đổi hoặc assignment bị thu hồi có thể cần invalidation. Không đưa raw token hoặc PII vào cache key/metric label.

### Hai lựa chọn khi policy engine lỗi

- **Không cache Permit:** mọi thao tác nhạy cảm đòi PDP còn hoạt động; an toàn hơn về tính cập nhật nhưng có thể giảm availability.
- **Cache quyết định ngắn và ràng buộc chặt:** chỉ dùng nếu policy/threat model cho phép, biết rõ action/resource/context, expiry, revocation và những điều kiện không thay đổi. **Không cho phép một cache cũ vô hạn** chỉ vì PDP mất kết nối.

Chỉ dùng cache authorization nếu contract cho phép rõ ràng việc tái sử dụng trong cửa sổ nào. Với hành động rủi ro cao hoặc quyền cần thu hồi nhanh, có thể yêu cầu kiểm tra trực tuyến hoặc quyết định giao dịch riêng, chấp nhận tradeoff độ trễ.

### Rotation trong khi service đang chạy

Khi Credential Provider thấy secret rotation, cần định nghĩa:

1. Credential cũ còn dùng được tới khi nào?
2. Request đang chạy có thể kết thúc bằng credential cũ hợp lệ không?
3. Token được cấp trước có còn hợp lệ theo thiết kế không?
4. Làm sao ngăn lỗi quay vòng giữa old/new key gây fallback global?
5. Khi key bị lộ, có thể cô lập workload/tenant và thực hiện revoke ở độ trễ nào?

Không nên log raw secret để so sánh hai phiên bản; dùng version/ID hoặc fingerprint an toàn khi chính sách cho phép. Một đợt rotation thất bại cần được quan sát bằng trạng thái và lỗi, không âm thầm “tự cứu” bằng cách hardcode secret cũ.

## 16. Observability, audit và policy transparency có ranh giới

Abstraction thường che việc gọi nhiều dịch vụ, vì vậy không có **correlation ID/audit** thì rất khó biết tại sao một quyết định xảy ra, ai thực thi và dữ liệu nào đã đi qua.

### Audit metadata tối thiểu minh họa

~~~json
{
  "event_type": "authorization.decision",
  "request_id": "req-732",
  "principal_ref": "user-17",
  "caller_workload": "reporting-api",
  "tenant_ref": "tenant-a",
  "action": "customers.export",
  "resource_type": "customer_set",
  "resource_ref": "set-51",
  "decision": "deny",
  "policy_version": "policy-41",
  "reason_code": "scope_expired"
}
~~~

**Không ghi vào audit:** bearer token, private key, raw Authorization header, OTP, presigned download URL, plaintext secret hoặc nội dung khách hàng không cần thiết. Một số resource ID cũng có thể nhạy cảm và cần masking/hashing theo chính sách. Audit store có IAM, retention và quyền đọc riêng.

### Ba mức thông tin phải được phân biệt

1. **Caller-facing error:** ổn định, không tiết lộ trạng thái tài nguyên khác tenant hoặc chi tiết policy nội bộ không cần thiết.
2. **Operational telemetry:** đủ theo dõi timeout, cache expiry, credential rotation, PDP latency, decision outcome, service errors; quyền xem giới hạn.
3. **Security/audit evidence:** phiên bản policy, principal đã xác minh, resource/action, nghĩa vụ, người phê duyệt, kết quả thực thi và correlation ID; quyền thay/xóa dấu vết được tách.

**Ẩn policy internals khỏi API response** để tránh lộ quy tắc nhạy cảm không có nghĩa giấu mọi quyết định khỏi chủ dữ liệu hoặc auditor. Security team cần khả năng review policy, source of truth, effective grants và kết quả test. “Không ai biết policy được tính thế nào” là mùi thiết kế xấu, không phải bằng chứng an toàn.

### Không để thành công giả khi audit bắt buộc thất bại

Nếu policy quy định một tác vụ nhạy cảm chỉ được thực hiện khi có audit có độ bền nhất định, lớp PEP phải đáp ứng nghĩa vụ ấy trước hoặc cùng side effect theo thiết kế. Nếu gửi audit event lỗi sau khi đã hoàn tiền, hệ thống không thể tự nhận “đã audit”. Có thể dùng transactional outbox, durable log hoặc quy trình đặc thù, nhưng phải làm rõ điểm commit và failure behavior.

## 17. Control plane: ai có quyền thay abstraction hoặc policy?

Một API nghiệp vụ có thể không cho caller đọc secret, nhưng nếu cùng caller có quyền **sửa KMS key policy**, **thay IAM role** hoặc **bật allow_all**, ranh giới vẫn có thể bị vượt theo control plane.

| Đường thay đổi | Quyền cần phân biệt | Rủi ro |
| --- | --- | --- |
| Policy repository | Viết rule, review, approve, deploy | Một người tự sửa rule rồi tự đưa production |
| Secret Manager/KMS | Create, read/use, rotate, grant, delete | Runtime tự cấp quyền decrypt mọi key |
| Service configuration | Sửa issuer/audience, auth_mode, feature flags | Bật chế độ skip verification hoặc tin bất kỳ token |
| CI/CD | Build artifact, ký/duyệt, deploy | Người dùng code thay hẳn PEP để bỏ kiểm tra |
| Database migration | DDL, cấp role, đọc dữ liệu, restore | Migrations dùng credential superuser ở runtime |
| Admin/break-glass | Kích hoạt khẩn cấp, phê duyệt, hậu kiểm | Quyền lâu dài không giám sát và không thu hồi |

**Separation of duties** giúp chia trách nhiệm: người đề xuất policy không nhất thiết là người duyệt; người chạy ứng dụng không cần quyền đổi KMS grants; người vận hành secret không tự được xem PII. Với hệ thống nhỏ, có thể cần quy trình thay thế phù hợp, nhưng phải nhận diện **đường tự nâng quyền** và rủi ro tồn dư thay vì bỏ qua.

### Cấu hình phải được kiểm chứng khi khởi động và reload

Abstraction nên từ chối bật protected feature nếu:

- Không biết identity provider, issuer/audience hoặc key trust anchor cần thiết.
- Policy configuration bắt buộc thiếu, không hợp lệ hoặc chưa được phê duyệt.
- Credential reference không tồn tại/không đủ quyền.
- Một cờ bypass được cấu hình sai môi trường.
- Tenant registry thiếu mapping hoặc không tương thích schema/version.

**Không mặc định enabled=true cho cờ bảo mật bị thiếu.** Tùy hệ thống, cần từ chối khởi động service, vô hiệu hóa route nhạy cảm, hoặc trả lỗi cho riêng thao tác bảo vệ; quan trọng là **không tạo một đường allow khi không có kiểm soát**.

## 18. Quy trình thiết kế abstraction rõ, có thể review và kiểm thử

Một quy trình thiết kế áp dụng được cho cả API nhỏ lẫn hệ thống phân tán:

1. **Xác định tài sản và chức năng:** dữ liệu, secret, policy, API, side effect nào cần bảo vệ.
2. **Liệt kê actor và trust boundary:** user, workload, worker, admin, CI, vendor, DB, KMS, storage, queue.
3. **Viết security invariant:** ai được làm gì; khi thiếu gì phải từ chối; dữ liệu nào tuyệt đối không được xuất khỏi vùng.
4. **Phân tách bốn contract:** identity/delegation, policy decision, enforcement và credential use.
5. **Thiết kế interface theo intent:** các thao tác nghiệp vụ cụ thể, context đáng tin, không cho caller chọn key/role/admin tùy ý.
6. **Chọn nơi giữ secret:** ưu tiên KMS/Secret Store/adapter có quyền hẹp; raw secret chỉ xuất hiện ở nơi thật sự cần.
7. **Xác định policy semantics:** Permit, Deny, lỗi/NotApplicable, obligations, validity, version và caching.
8. **Đặt PEP ở các điểm side effect:** API, service method, worker, storage/KMS/DB; đóng đường bypass.
9. **Bảo vệ control plane:** quyền đổi policy/grant/cấu hình, review, rollout, audit và rollback.
10. **Thiết kế failure behavior:** timeout, mất key, rotation, revoke, queue retry, cache stale, PDP offline, schema thay đổi.
11. **Kiểm chứng với runtime identity thật:** không chỉ mock policy client; thử quyền DB/KMS/storage và đường direct.
12. **Lập ADR:** tradeoff độ trễ, availability, độ phức tạp, blast radius, quyền tồn dư và điều kiện release.

### Những điểm cần yêu cầu trả lời trong design review

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Nếu business code gọi interface đúng, secret xuất hiện ở đâu? | Sơ đồ luồng secret và nơi giữ credential có thể kiểm chứng |
| Nếu caller A đổi tenant hoặc key reference thành B? | Guard dựa trên identity/resource/registry, không tin input |
| Nếu policy trả Indeterminate hoặc timeout? | Không side effect, lỗi/observability có chủ đích |
| Nếu một service gọi trực tiếp DB/provider không qua facade? | IAM/PEP hoặc network control chặn đường ngoài contract |
| Nếu credential bị lộ? | Blast radius tối đa theo grants và khả năng revoke/rotate |
| Nếu policy/credential cache cũ? | TTL, scope, version, invalidation và giới hạn thu hồi được nêu |
| Nếu worker chạy sau nhiều giờ? | Provenance, job state/expiry và execution authority |
| Nếu admin đổi security config? | Phân quyền, phê duyệt và audit độc lập |
| Nếu SDK version mới thêm bypass/debug mode? | Default deny, test/deprecation và release gate |

### Không tối ưu abstraction bằng cách bỏ kiểm tra quan trọng

Một team có thể muốn gom các check thành một phương thức **isTrustedInternal()** để giảm latency. Nhưng phương thức ấy không biết action, resource hoặc các thuộc tính rủi ro cao. Hướng tối ưu hợp lý là **giảm lặp code và truy vấn không cần thiết**, giữ logic chính sách trong PDP/facade, cache có scope/hiệu lực được duyệt và PEP đúng boundary. **Giảm số dòng code bảo mật không phải mục tiêu nếu tạo ra quyền rộng hơn.**

## 19. Ma trận kiểm thử credential và policy abstraction

Bảng dưới đây dùng dữ liệu giả và môi trường có ủy quyền, gồm user tenant A/B, workload identity riêng, policy engine, KMS/Secret Store, database và một service xuất báo cáo/hoàn tiền. **Không dùng credential production hoặc dữ liệu khách hàng thật để tạo ca thử không được phê duyệt.**

| Mã | Bài kiểm thử | Kết quả an toàn cần chứng minh |
| --- | --- | --- |
| C01 | User A thực hiện hành động Read hợp lệ trên object của A | Trả đúng dữ liệu/field đã cấp, audit hợp lệ |
| C02 | User A đổi resource ID sang object của tenant B | Không đọc hoặc tiết lộ metadata B ngoài policy |
| C03 | User A tự khai tenant=B trong header/body | Server không dùng giá trị tự khai làm authority |
| C04 | Caller gửi role=admin/is_internal=true | Không tăng quyền theo claim chưa được xác minh |
| C05 | Workload hợp lệ nhưng delegated user không có quyền | PEP từ chối side effect mặc dù mTLS hợp lệ |
| C06 | Workload không có danh tính đáng tin gọi adapter trực tiếp | Không dùng được credential hoặc thao tác đặc quyền |
| C07 | Token đúng chữ ký nhưng sai issuer/audience | Không xác lập identity hoặc authority ngoài phạm vi |
| C08 | Token hết hạn/đã thu hồi theo thiết kế | Không cho thực hiện action ngoài cửa sổ hiệu lực |
| C09 | Caller yêu cầu key của tenant khác | KMS/registry/grants từ chối sai scope |
| C10 | Caller cần Sign nhưng thử Decrypt | Action-specific grants ngăn sử dụng key ngoài quyền |
| C11 | Caller yêu cầu raw private key từ business SDK | Giao diện không phơi secret; KMS IAM từ chối read trái quyền |
| C12 | SDK gặp exception khi dùng key | Exception/log không chứa token, raw secret hoặc signed URL |
| C13 | Secret rotation diễn ra khi service có cache | Credential cũ/mới tuân thủ vòng đời đã xác định |
| C14 | Secret Store timeout hoặc trả lỗi xác thực | Không fallback sang admin key hoặc plaintext |
| C15 | Cấu hình secret reference bị thiếu | Protected feature không hoạt động ở trạng thái không an toàn |
| C16 | PDP trả Permit đúng request và obligations đầy đủ | Chỉ action/resource được duyệt mới thực thi |
| C17 | PDP trả Deny | Không có DB write, event, file hoặc payment trái quyền |
| C18 | PDP trả Indeterminate/NotApplicable | Không bị biến thành Permit do kiểm tra boolean lỏng |
| C19 | PDP timeout hoặc mất kết nối | Không tạo side effect; lỗi/cảnh báo phù hợp |
| C20 | Policy yêu cầu step-up nhưng chưa hoàn thành | Không thực thi trước khi đạt nghĩa vụ bắt buộc |
| C21 | Policy yêu cầu mask PII nhưng facade bỏ qua obligation | Kiểm thử phát hiện không đáp ứng contract, không nghiệm thu |
| C22 | Quyết định Permit được cache cho action=Read rồi dùng cho Delete | Cache không cho phép đổi action hoặc resource |
| C23 | Decision của A được dùng cho B | Key/scope/version ngăn Permit chéo tenant |
| C24 | Quyền user bị thu hồi khi decision cache còn tồn tại | Tuân thủ giới hạn revoke/expiry đã phê duyệt |
| C25 | API v1 vẫn gọi raw repository bỏ qua PEP v2 | Đường legacy bị đóng hoặc áp kiểm soát tương đương |
| C26 | Worker gọi thẳng provider/DB không qua controller | Enforcement tồn tại ở executor/hạ tầng |
| C27 | Job trong queue tự đặt approved=true | Worker không tin cờ chưa có provenance và policy |
| C28 | Job bị sửa tenant/projection sau khi duyệt | Scope/version/integrity check ngăn thực thi trái quyền |
| C29 | Job đã hết hạn hoặc requester bị thu hồi | Execution authority được kiểm tra theo mô hình đã chọn |
| C30 | Message trùng và worker retry sau timeout | Không tạo tác động lặp ngoài quy tắc idempotency |
| C31 | Payment Provider nhận lệnh nhưng response bị mất | Đối soát/idempotency trước khi thử lại |
| C32 | User A dùng presigned URL của B | Storage/proxy/capability enforce đúng scope/hạn |
| C33 | Cache kết quả dùng chung chỉ có report ID | Không trả file/response A cho B |
| C34 | Logs/traces/DLQ gặp payload có credential và PII | Không ghi raw secret/PII ngoài chính sách |
| C35 | Business service thử đọc DB bằng admin role | IAM/role separation ngăn đường ngoài contract |
| C36 | Operator tự thay policy rồi tự duyệt nếu workflow yêu cầu SoD | Control plane giới hạn quyền hoặc có approval độc lập |
| C37 | Cờ disable_auth hoặc unknown config xuất hiện trong production | Không tự mở protected route |
| C38 | Policy version mới hạn chế quyền nhưng cache cũ còn Permit | Không sử dụng quyết định ngoài hiệu lực đã chấp nhận |
| C39 | Tài khoản runtime bị lộ giả lập trong test | Blast radius giới hạn bởi IAM/DB/KMS grants |
| C40 | Ca Permit hợp lệ qua API → adapter → KMS/provider | Nghiệp vụ chạy đúng, không lộ raw credential |
| C41 | Khách hàng A tạo nhiều request gây cạn token/connection pool chung | Quota/fairness hạn chế ảnh hưởng tới B |
| C42 | Endpoint internal/debug nhận credential reference tùy ý | Không có đường use key/role vượt scope |

### Kiểm tra cả kết quả và đường thực thi

**Trả HTTP 403 không đủ để coi test đạt.** Ví dụ, một endpoint có thể ghi job vào queue hoặc tạo report trước khi phát hiện lỗi policy. Sau mọi ca Deny hoặc lỗi phụ thuộc, cần kiểm tra:

- **Database:** không có thay đổi dữ liệu/tenant trái quyền.
- **Broker/queue:** không có job/event có thể gây side effect sai ở bước sau.
- **Payment/external provider:** không có request tài chính ngoài scope; idempotency được đối soát.
- **Object storage:** không xuất tệp, link hoặc bản sao nhạy cảm ngoài quyền.
- **KMS/Secret Store:** không có thao tác Sign/Decrypt/GetSecret ngoài grant.
- **Logs, traces, DLQ, metrics:** không phát tán raw credential hoặc PII không cần thiết.
- **Control plane:** policy/key/role/route không bị sửa bởi principal không có quyền.

**Positive tests cũng bắt buộc.** Một hệ thống từ chối tất cả sẽ vượt nhiều ca âm nhưng không đáp ứng yêu cầu. Phải chứng minh user và workload có quyền thực sự hoàn thành action đúng resource, projection, thời hạn và nghĩa vụ.

### Testability là yêu cầu của abstraction

Thay vì mock một hàm **isAllowed()** rồi chỉ assert True/False, nên có:

1. **Contract tests:** chứng minh client gửi đủ subject/action/resource/context, không rò secret.
2. **Adapter integration tests:** chạy bằng runtime role/IAM thật trong môi trường thử, xác minh scope.
3. **Policy tests:** Permit, Deny, NotApplicable, Indeterminate, obligations, policy version và context thiếu.
4. **Failure injection:** timeout, rotation, revoke, crash, retry, queue replay, network partition.
5. **End-to-end security tests:** quan sát side effect thực và đường direct/bypass.
6. **Change tests:** API version cũ/mới, credential mới, policy mới và rollback không mở quyền.

Một fake CredentialProvider phục vụ unit test không nên trở thành bản triển khai mặc định được bật trong production. Cấu hình cần phân biệt test/dev/prod và chặn mọi provider kiểu **AlwaysAllowPolicy** hoặc **DummyCredentialProvider** ở môi trường bảo vệ trừ trường hợp đã được kiểm soát riêng.

## 20. Bài thực hành: thiết kế lại hệ thống xử lý credential và policy

### Bối cảnh

Một nền tảng SaaS có Orders API, Billing Service, Notification Worker và Report Service. Trong codebase đang tồn tại:

- **SecurityHelper.getRole(userId)** nhận userId từ request rồi trả chuỗi role.
- **SecurityHelper.isAllowed(role)** mặc định True nếu policy server không phản hồi.
- **Secrets.get(name)** trả plaintext key từ kho secret cho bất kỳ service dùng chung SDK.
- Billing Service dùng một merchant API key chung; khi token ngắn hạn lỗi, code đọc **prod_admin_key**.
- Notification Worker đưa SMTP password và toàn bộ thông tin khách vào debug log khi gửi lỗi.
- Report Service chọn tenant từ **X-Tenant-Id** và dùng connection pool có quyền đọc mọi tenant.
- Queue message chỉ có approved=true, tenant và SQL filter do producer gửi.
- Một endpoint **/v1/admin/export-all** vẫn mở trong private network dù giao diện mới đã có resource PEP.
- Policy engine có một rule yêu cầu two-person approval khi refund vượt ngưỡng; controller bỏ qua nghĩa vụ này vì chỉ đọc decision.outcome.
- Operator có thể thay policy và cấp credential admin mà không có dấu vết duyệt độc lập.

Đội muốn thay tất cả bằng một lớp **SecurityFacade** có phương thức **doSecureOperation(data)** để “đơn giản hóa” code, đồng thời giữ mọi credential cũ để hạn chế ảnh hưởng triển khai.

### Nhiệm vụ A — Xác định điều gì phải ẩn và điều gì phải hiển lộ

Lập hai danh sách:

1. **Implementation cần ẩn:** raw merchant key, SMTP password, signing private key, vị trí Secret Store, token refresh, policy storage format, KMS call details.
2. **Hợp đồng cần rõ:** caller identity, delegated subject, action, resource/tenant, expiry, approval obligations, DB/file/payment side effects, deny/error semantics, audit và SLA.

Giải thích vì sao chỉ gộp tất cả thành **doSecureOperation(data)** nhưng vẫn sử dụng admin credential và default allow **không giải quyết rủi ro**.

### Nhiệm vụ B — Vẽ sơ đồ và contract

Đề xuất DFD tối thiểu:

~~~text
User -> Orders / Billing API (Identity + PEP)
Orders/Billing -> Authorization Facade -> PDP / Policy Store
Orders/Billing -> Scoped Business Adapter
Business Adapter -> Credential Provider -> Secret Store/KMS
Business Adapter -> DB / Payment Provider / Storage
Queue -> Worker (Execution PEP) -> Scoped Business Adapter
Operator/CI -> Policy & IAM/KMS Control Plane
~~~

Với mỗi mũi tên, ghi:

- Caller/target và principal thực tế.
- Data/action/resource/tenant/context đi qua.
- Ai tạo ra bằng chứng thẩm quyền và ai kiểm chứng.
- Điểm chặn trước side effect, credential được dùng ở đâu.
- Hành vi nếu thiếu identity, policy hoặc key.

### Nhiệm vụ C — Thiết kế ít nhất ba interface cụ thể

Ví dụ:

~~~text
authorize_order_action(verified_actor, action, order_ref, context)
    -> DecisionWithObligations

execute_approved_refund(verified_transaction_authority, refund_command)
    -> ProviderResultOrRefusal

send_authorized_notification(scoped_job, approved_template)
    -> DeliveryResultOrRefusal

Các phương thức bị hạn chế:
    get_raw_merchant_secret()
    execute_sql_as_admin()
    export_any_table(tenant_name, sql_filter, bypass_auth=true)
~~~

Cho mỗi interface, mô tả precondition, postcondition, side effect, lỗi, quyền runtime, tính bí mật dữ liệu, TTL và audit. Chỉ rõ nơi policy được diễn giải và nơi action được thực thi. Nếu cung cấp handle/capability, nêu cách ngăn người gọi tự tạo hoặc chia sẻ handle trái quyền.

### Nhiệm vụ D — Sửa ít nhất sáu lỗi thiết kế

| Lỗi hiện tại | Hướng sửa | Bằng chứng |
| --- | --- | --- |
| isAllowed trả True khi PDP lỗi | Decision có kiểu, chỉ Permit hợp lệ được dùng | Fault injection không gây side effect |
| getSecret trả raw key toàn hệ thống | Scoped provider/KMS operation; IAM grants hẹp | Runtime không đọc key khác scope |
| Billing fallback admin key | No privilege escalation fallback, có recovery phù hợp | Credential timeout không dẫn tới admin call |
| Tenant đến từ header tự khai | Authenticated actor + trusted tenant registry | User A đổi tenant không đọc B |
| Queue tin approved=true | Provenance, immutable job, authority tại executor | Job giả/sửa/replay bị từ chối |
| Controller bỏ nghĩa vụ approval | PEP thực hiện obligations trước side effect | Refund vượt ngưỡng không có approval bị chặn |
| Export v1 không có guard | Đóng hoặc bảo vệ tương đương tất cả routes | Direct v1 không xuất được dữ liệu trái quyền |
| Debug log chứa credential | Structured logging, redaction, ACL | Log/DLQ không lưu raw secret |
| Operator tự cấp quyền | SoD/JIT, approval và audit độc lập | Không tự grant/export trái quy định |

### Nhiệm vụ E — Kiểm thử và xử lý những thay đổi theo thời gian

Chọn ít nhất **15 ca trong C01–C42**, bắt buộc có cross-tenant, scope sai, key sai, rotation, PDP timeout, obligations, stale cache, queue replay, admin fallback, route legacy, side effect không mong muốn và một Permit thành công.

Thêm hai tình huống:

1. Credential merchant rotate trong khi một job refund đã phát lệnh nhưng chưa nhận kết quả.
2. Policy mới cấm xuất PII; cache Permit cũ vẫn còn và một worker tiếp tục từ dead-letter queue.

Đánh giá cách **retry, revocation, idempotency, decision cache và transaction state** giữ đúng security contract. Kết quả phải ghi cả rủi ro chưa kiểm thử được; không tuyên bố an toàn vì unit tests đạt.

### Nhiệm vụ F — Quyết định kiến trúc có tradeoff

So sánh ba hướng:

- **A – Một facade chung dùng credential toàn quyền:** ít thay đổi code, nhưng quyền tập trung và nhiều đường bypass.
- **B – Policy facade chung + PEP phân tán + credential ports hẹp:** tách contract, quyền runtime và nơi thực thi.
- **C – Như B, thêm tách runtime/secret/key theo tenant hoặc dữ liệu nhạy cảm:** cô lập mạnh hơn cho threat model cụ thể, chi phí vận hành cao hơn.

Chọn và bảo vệ lựa chọn dựa trên tài sản, blast radius, độ trễ, chi phí, khả năng thu hồi và năng lực vận hành. Giải thích tại sao việc “có nhiều service” không tự bảo đảm phân quyền nếu mọi service vẫn dùng một admin credential.

**Tiêu chí đạt:** interface nghiệp vụ không cần raw secret hoặc định dạng policy nội bộ, nhưng vẫn thể hiện rõ **thẩm quyền và nghĩa vụ**, không có đường chạy bằng quyền cao hơn khi lỗi, và test thực tế chứng minh không phát sinh tác động trái quyền.

## 21. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-CLEAR-ABSTRACTIONS-003
Tên: Ẩn credential và policy internals bằng contract rõ

Bối cảnh:
  Orders, Billing, Notification và Reporting đang tự quản secret,
  kiểm tra role rời rạc và có đường fallback admin khi policy lỗi.
  Một số queue/legacy/direct routes bỏ qua PEP và lộ secret qua logs.

Tài sản:
  Payment credential, signing keys, user tokens, customer PII,
  order/refund, export files, policy và production IAM.

Threat model:
  User thay tenant/action; workload credential bị chiếm;
  SDK log raw secret; PDP timeout; cache Permit stale;
  worker replay job; role admin/CI sửa policy trái phép.

Trust boundaries:
  Client->Business API; API->PDP; API->Business Adapter;
  Adapter->Credential Provider/KMS; Adapter->DB/Provider;
  Queue->Worker; Operator->IAM/Policy/Secret Store.

Bất biến:
  Không có raw key trong business API/log/response.
  Chỉ subject/action/resource/context có authority hợp lệ mới
  được thực hiện protected action.
  Không có default allow hoặc fallback admin khi phụ thuộc lỗi.
  Credential/decision/job có scope, hạn, revoke theo thiết kế.
  Những nghĩa vụ bắt buộc hoàn thành trước side effect.

Phương án:
  A. Giữ global SecurityHelper và admin credentials.
  B. Policy Facade + PEP theo action/resource tại executor;
     Credential Provider/KMS/ports theo nghiệp vụ và grants hẹp.
  C. Như B, tách runtime/keys/accounts theo miền nhạy cảm cao.

Quyết định minh họa:
  Chọn B để sửa contract và đường thực thi;
  lựa chọn C khi blast radius và yêu cầu dữ liệu cao.
  Không cấp raw private key cho business services nếu có thể
  thực hiện Sign/Decrypt trong KMS/adapter được bảo vệ.
  Loại bỏ /export-all legacy hoặc áp cùng policy.
  Chỉ Permit hợp lệ và nghĩa vụ hoàn thành mới cho thao tác.
  Khi PDP/KMS lỗi: không thực hiện side effect bảo vệ.
  Worker tự kiểm tra job provenance, authority, expiry/version.

Tradeoff:
  Thêm IAM/service identities, interface ports, policy checks,
  rotation/revocation, tracing, idempotency và kiểm thử E2E.
  Có thể tăng latency; cache chỉ dùng khi scope/TTL rõ và hợp lệ.

Rủi ro tồn dư:
  Control plane/IdP/PDP dùng chung có thể là điểm lỗi diện rộng.
  Bearer capability đã phát có cửa sổ thu hồi hữu hạn.
  Runtime cùng process chưa cách ly khỏi code độc hại nếu IAM chung.
  Dữ liệu đã tải/giải mã có thể tồn tại ở bản sao ngoài hệ thống.

Chứng cứ:
  DFD và contract, effective IAM/KMS/DB grants, policy versions,
  tests C01-C42, kiểm tra raw secret không vào log,
  rotation/timeout/replay tests, thử direct/legacy routes,
  quan sát provider/DB/storage side effects.

Điều kiện phát hành:
  Các luồng hợp lệ hoạt động đúng.
  Không có đường được biết tạo side effect trái quyền trong scope test.
  Không tồn tại raw credential exposure hoặc admin fallback
  chưa được kiểm soát.
  Mọi đường chưa xác minh có owner và kế hoạch khắc phục.

Owner:
  Business teams, IAM/Security, Platform, Data Owner và Operations.
~~~

ADR trên là ví dụ. Khi áp dụng cho hệ thống thật, cần cập nhật kiến trúc, công nghệ, policy semantics, quyền hiệu lực, độ trễ, vòng đời credential, các ngoại lệ và **bằng chứng runtime**. Một sơ đồ có tên đẹp không phải bằng chứng thực thi đúng.

## 22. Checklist nghiệm thu abstraction bảo mật

- [ ] Mọi credential/key/token được phân loại; raw secret không nằm trong source code, response hoặc logs thông thường.
- [ ] Business logic dùng các interface có **ý định cụ thể** thay vì tự lựa chọn credential/admin role.
- [ ] Credential Provider hoặc adapter giới hạn audience, principal, resource, action và thời hạn phù hợp.
- [ ] Caller không thể tự tạo thẩm quyền chỉ bằng cách dựng một object có tên Verified hoặc thay header.
- [ ] Có phân biệt end-user identity, caller workload và executor identity.
- [ ] Nguồn tenant/resource/approval/key ID được xác minh ở phía server; không tin input tự khai.
- [ ] Lớp policy nhận đủ subject/action/resource/context, không dùng isAllowed(user) mơ hồ.
- [ ] Chỉ decision **Permit hợp lệ, đúng scope và đầy đủ nghĩa vụ** mới được thực thi.
- [ ] Deny, NotApplicable, Indeterminate, timeout và thiếu policy/identity không biến thành quyền.
- [ ] PEP nằm trên mọi đường có side effect nhạy cảm, kể cả worker, internal API, route cũ và admin tool.
- [ ] DB/KMS/storage IAM và runtime credentials giới hạn tác động nếu một service bị chiếm.
- [ ] Không có đường fallback sang admin credential, default key hoặc plaintext khi hệ thống lỗi.
- [ ] Policy/credential cache có khóa theo scope, TTL, version và cơ chế revoke/invalidation phù hợp.
- [ ] Rotation, expiry và thu hồi credential được thử bằng runtime, không chỉ cấu hình dự kiến.
- [ ] Async job có provenance, integrity, immutable scope/version, execution authority, retry/idempotency.
- [ ] Quá trình tạo lệnh và tạo tác động cuối xử lý TOCTOU, concurrency và outbox/reconciliation khi cần.
- [ ] Không tạo report/file/payment/event trước khi đủ thẩm quyền hoặc nghĩa vụ bắt buộc.
- [ ] Error mapping không tiết lộ key, Authorization header, raw PII hay trạng thái resource khác tenant.
- [ ] Audit đủ principal, action, resource, policy version và correlation ID; quyền đọc/sửa audit được bảo vệ.
- [ ] Quyền thay policy, key grants, runtime config và artifact deploy có approval/audit theo rủi ro.
- [ ] Test fake/dummy provider và AlwaysAllowPolicy không xuất hiện trên protected production paths.
- [ ] API/SDK version mới không ngầm tăng quyền; route legacy không tạo bypass.
- [ ] Test âm và dương bao phủ user/workload, cross-tenant, KMS/PDP timeout, stale cache, queue replay và key rotation.
- [ ] Sau Deny đã kiểm tra DB, queue, provider, storage, KMS và logs để chứng minh không có side effect.
- [ ] ADR nêu đầy đủ contract, tradeoff latency/availability, blast radius, rủi ro tồn dư và điều kiện release.

## 23. Câu hỏi tự đánh giá và kết luận

1. “Ẩn chi tiết credential và policy” khác gì so với “giấu chính sách khỏi mọi người”?
2. Vì sao một class tên SecureClient không tự bảo đảm an toàn nếu vẫn dùng admin credential?
3. Credential, identity, delegated authority, PDP và PEP có trách nhiệm khác nhau thế nào?
4. Khi nào nên ưu tiên KMS Sign/adapter thực thi thay vì trả raw private key cho caller?
5. Vì sao một secret reference hoặc opaque handle vẫn có thể là năng lực bảo mật cần bảo vệ?
6. Những gì phải có trong contract để method export() không thể xuất dữ liệu sai tenant?
7. Tại sao input hợp lệ về kiểu dữ liệu chưa đủ chứng minh user có quyền với object?
8. Một dataclass VerifiedScope immutable có tự tạo trust boundary chống caller độc hại không? Vì sao?
9. Nếu PDP trả NotApplicable hoặc Indeterminate, PEP nên hành động ra sao?
10. Một Permit có nghĩa vụ step-up MFA hoặc audit bắt buộc. Vì sao kiểm tra outcome==Permit vẫn chưa đủ?
11. Vì sao kiểm tra authorization ở Gateway có thể không bảo vệ worker gọi DB trực tiếp?
12. Cách tránh confused deputy khi Billing Service sử dụng credential merchant mạnh hơn quyền user là gì?
13. Khi Credential Provider timeout, tại sao fallback sang global admin key là thiết kế sai?
14. Authz decision cache cần ràng buộc những thuộc tính nào và khi nào có thể không dùng cache?
15. Vì sao rotate key ở vault chưa chắc thu hồi ngay token/lease đã cấp cho runtime?
16. Một job được duyệt lúc submit có cần kiểm tra quyền lúc worker execute không? Các mô hình authority hợp lệ có thể khác nhau ra sao?
17. TOCTOU và idempotency ảnh hưởng thế nào khi làm refund hoặc tạo report file?
18. Những dữ liệu nào không nên ghi vào logs, traces, DLQ và exception của SDK?
19. Nếu API trả 403 nhưng report đã được ghi vào bucket public, test có đạt không?
20. Làm sao thiết kế error contract vừa không rò thông tin nhạy cảm vừa giúp vận hành tìm lỗi?
21. Ai nên được phép thay policy, cấp KMS grant, triển khai bản mới hoặc kích hoạt break-glass?
22. Một SDK mới thêm bypass_auth cho tương thích v1. Điều gì phải được kiểm tra trước release?
23. Làm sao chứng minh một workload credential bị lộ chỉ gây ảnh hưởng trong phạm vi tối thiểu?
24. Những rủi ro nào vẫn còn nếu tất cả code dùng cùng một Credential Provider nhưng cùng chạy với một OS/IAM principal toàn quyền?

**Ghi nhớ:** một abstraction bảo mật tốt **không phơi credential, không buộc nghiệp vụ hiểu định dạng policy**, nhưng vẫn làm rõ **chủ thể, hành động, tài nguyên, ngữ cảnh, thời hạn, nghĩa vụ và hành vi lỗi**. Nó khiến đường dùng đúng dễ gọi, đường vượt quyền khó hoặc không thể gọi; đồng thời **PEP, IAM/DB/KMS grants và kiểm thử side effect** chứng minh các giới hạn thực sự có hiệu lực. Hãy ẩn chi tiết triển khai, **không ẩn điều kiện an toàn**, và luôn thiết kế theo đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure và ranh giới tin cậy đã xác định.
