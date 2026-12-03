# Giảm trạng thái ẩn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **trạng thái ẩn** (*hidden/implicit state*) và mối liên hệ với nguyên tắc **economy of mechanism**: cơ chế bảo mật nên đủ đơn giản, rõ ràng để có thể hiểu, đánh giá và kiểm chứng.
- Nhận diện trạng thái ẩn trong biến toàn cục, ngữ cảnh phiên, cache, cấu hình, quyền mặc định, worker bất đồng bộ và nhiều phiên bản dữ liệu.
- Phân tích các lỗi bảo mật do trạng thái bị hiểu sai: dùng nhầm tenant, quyền đã thu hồi nhưng còn hiệu lực, bỏ kiểm soát khi lỗi và kết quả phụ thuộc vào thứ tự yêu cầu.
- Thiết kế luồng phân quyền và thay đổi trạng thái có **nguồn dữ liệu có thẩm quyền**, đầu vào tường minh, điều kiện chuyển trạng thái rõ ràng và cơ chế xử lý lỗi an toàn.
- Viết kịch bản kiểm thử giúp phát hiện sự phụ thuộc ngầm vào thứ tự thực thi, cấu hình, cache hoặc tác vụ chạy lại.

## 1. Trạng thái ẩn là gì và vì sao cần giảm?

Một hệ thống có **trạng thái** khi kết quả xử lý ở thời điểm hiện tại phụ thuộc vào thông tin được lưu hoặc thay đổi từ trước: người đang đăng nhập, quyền trên tài liệu, tiến độ một job, cấu hình tính năng, phiên bản chính sách hoặc nội dung cache. Trạng thái là cần thiết trong phần lớn ứng dụng thực tế.

**Trạng thái ẩn** là phần trạng thái ảnh hưởng đến quyết định hoặc hành vi nhưng **không được thể hiện rõ trong hợp đồng xử lý, luồng dữ liệu hoặc mô hình kiến trúc**. Nó có thể được đọc từ biến toàn cục, thread-local, cache, environment variable, singleton, session, context ngầm hoặc một bảng trạng thái không có quy tắc cập nhật rõ ràng. Người đọc hàm hoặc người review kiến trúc tưởng rằng họ đã thấy đủ điều kiện ra quyết định, trong khi kết quả còn phụ thuộc thông tin ở nơi khác.

Ví dụ, một hàm được đặt tên `downloadDocument(documentId)` trông có vẻ chỉ cần ID tài liệu. Nhưng bên trong nó ngầm lấy `currentUser`, `currentTenant`, `isAdminOverride`, kết quả phân quyền trong cache và trạng thái quét tệp từ nhiều nguồn khác nhau. Khi một nguồn lỗi hoặc còn dữ liệu cũ, hàm có thể phát tài liệu trái quyền dù đường gọi bên ngoài không có gì bất thường.

**Economy of mechanism** nhấn mạnh thiết kế cơ chế đủ đơn giản để hiểu, triển khai và kiểm tra chính xác. Giảm trạng thái ẩn là một cách vận dụng nguyên tắc này: làm cho các yếu tố ảnh hưởng đến bảo mật trở nên **tường minh, có chủ sở hữu, có vòng đời và có nơi thực thi kiểm soát rõ ràng**.

> **Điểm cần nhớ:** Mục tiêu không phải xóa mọi trạng thái hoặc bắt mọi hàm nhận hàng chục tham số. Mục tiêu là loại bỏ **sự phụ thuộc ngầm, không kiểm soát được**, đặc biệt tại ranh giới tin cậy và những điểm quyết định quyền truy cập.

### Trạng thái tường minh và trạng thái ẩn khác nhau thế nào?

| Tình huống | Trạng thái ẩn hoặc khó kiểm chứng | Cách biểu diễn dễ kiểm soát hơn |
| --- | --- | --- |
| Xác định tenant | Service dùng `CurrentTenant` toàn cục có thể tồn tại qua request | Tenant được suy ra từ danh tính đã xác minh và metadata tài nguyên, ràng buộc trong request context đáng tin |
| Kiểm tra quyền | `isAllowed` được thiết lập ở middleware rồi các lớp sau mặc nhiên tin | Điểm thực thi nhận quyết định quyền hợp lệ gắn với principal, action, resource và policy version |
| Phát tệp | Cờ `scanPassed` thay đổi ở nhiều nơi, không có state machine | Tệp có trạng thái có thẩm quyền và chỉ được phát khi thỏa chuyển trạng thái hợp lệ |
| Cấu hình | Cờ `skipAuth` được đổi động nhưng không có owner hay audit | Cấu hình có sơ đồ rõ, mặc định an toàn, quyền thay đổi giới hạn và được ghi nhận |
| Cache | Quyền `ALLOW` được giữ vô thời hạn, khóa cache thiếu tenant | Cache có khóa ngữ cảnh đầy đủ, TTL, chính sách thu hồi và kiểm tra phiên bản |
| Job nền | Message chỉ chứa `approved: true` | Job tham chiếu quyết định phê duyệt có nguồn tin cậy, phạm vi và hiệu lực xác định |

Không phải mọi biến `context` hoặc cache đều là lỗi. Một context được xây dựng ở ranh giới đáng tin, truyền rõ vào bước sử dụng, không bị sửa tùy tiện và có hợp đồng kiểm thử là **trạng thái đã được quản lý**. Điều gây rủi ro là khi điều kiện bảo mật quan trọng không ai biết đang được quyết định ở đâu và có thể thay đổi ngoài luồng kiểm soát.

## 2. Những dạng trạng thái ẩn thường gặp

### 2.1. Biến toàn cục, singleton và ngữ cảnh theo luồng

Ví dụ một middleware gán `currentTenant` vào biến toàn cục. Khi hai yêu cầu chạy đồng thời, yêu cầu của tenant B có thể ghi đè giá trị đang được yêu cầu A sử dụng. Tùy runtime, dữ liệu có thể bị trộn giữa các request. Thread-local hoặc asynchronous context có thể hỗ trợ cô lập nếu dùng đúng, nhưng vẫn có nguy cơ **không được khởi tạo, không được dọn, bị mất khi chuyển tác vụ hoặc được tin quá mức**.

Đối với bảo mật theo tenant, cần làm rõ **ai tạo context, đã xác minh nguồn chưa, phạm vi sống của context là gì và ai được thay đổi**. Không dùng giá trị tenant do client tự khai làm bằng chứng quyền; nó chỉ có thể là một phần dữ liệu yêu cầu cần đối chiếu với danh tính và tài nguyên.

### 2.2. Session, cookie, token và quyền kế thừa

Ứng dụng có thể dựa vào thuộc tính `isAdmin` hoặc `teamId` được lưu trong session từ lần đăng nhập trước. Khi người dùng chuyển vai trò, bị thu hồi quyền hoặc tài nguyên đổi chủ, trạng thái cũ không còn đại diện chính xác cho quyết định hiện tại.

Một token có chữ ký hợp lệ chứng minh tính xác thực của các claim **trong giới hạn thời hạn và mô hình tin cậy của token**, không mặc nhiên bảo đảm các quyền động chưa thay đổi. Cần xác định chính sách hiệu lực, thu hồi, phiên bản quyền và điểm đánh giá lại cho hành động nhạy cảm.

### 2.3. Cache và bản sao trạng thái

Cache có thể lưu kết quả phân quyền, metadata hoặc trạng thái đối tượng. Đây là cách tối ưu hiệu năng hữu ích, nhưng một cache key không có `tenantId` hay `resourceId` dễ tái sử dụng một quyết định `ALLOW` cho tài nguyên khác. Cache chưa làm mới cũng có thể tiếp tục cấp quyền sau khi chủ sở hữu đã thu hồi.

Vì vậy phải xác định **cache là bản sao của cái gì, nguồn dữ liệu gốc ở đâu, khi nào có thể dùng dữ liệu cũ và hành vi khi cache lỗi**. Không dùng cache quá hạn như quyền mặc định khi policy service không phản hồi, trừ khi đã có chính sách về hiệu lực và rủi ro thu hồi đủ cụ thể.

### 2.4. Cấu hình, biến môi trường và feature flag

Hai bản triển khai cùng mã nguồn có thể hành xử khác nhau vì cấu hình. Các cờ như `allowAnonymous`, `disableAuthorization`, `debugMode` hoặc fallback mặc định có thể tạo đường truy cập ngoài dự kiến nếu không được mô tả trong review kiến trúc.

Cấu hình bảo mật phải có **giá trị mặc định an toàn**, phạm vi môi trường, chủ sở hữu, quy trình thay đổi và bằng chứng trạng thái thực tế. Việc có cờ trong file không chứng minh nó đã được thực thi. Một ngoại lệ tạm thời cần được theo dõi, có thời hạn và cách thu hồi.

### 2.5. Job bất đồng bộ, queue và trạng thái chuyển tiếp

Trong hệ thống phân tán, một job có thể được tạo khi người dùng có quyền, nhưng đến lúc worker chạy thì quyền đã đổi. Message có thể bị gửi lại, chạy không đúng thứ tự hoặc đến sau khi đối tượng bị xóa. Nếu worker tin vào cờ `authorized=true` từ message mà không xác minh nguồn và hiệu lực, một quyết định cũ hoặc giả mạo có thể trở thành hành động hiện tại.

Thiết kế cần mô tả vòng đời job, người yêu cầu, tài nguyên, phạm vi, thời hạn và **khi nào quyền cần được đánh giá lại**. Hành động có tác dụng phụ nên có phương án idempotency, kiểm soát trùng lặp và đối soát kết quả khi phản hồi bị mất.

## 3. Vì sao trạng thái ẩn làm suy yếu secure design?

| Rủi ro | Cách trạng thái ẩn góp phần tạo lỗi | Hậu quả ví dụ |
| --- | --- | --- |
| **Cross-tenant data leak** | `currentTenant` bị dùng lại từ request trước hoặc cache thiếu tenant | Người dùng A đọc metadata của B |
| **Confused deputy** | Worker/API có quyền máy rộng, dựa vào biến `requestedBy` không đáng tin | Dịch vụ thực hiện hành động vượt quyền người yêu cầu |
| **TOCTOU** (kiểm tra rồi mới sử dụng) | Quyền hoặc trạng thái tài nguyên thay đổi giữa kiểm tra và thao tác | Job xuất dữ liệu chạy sau khi quyền bị thu hồi |
| **Fail open** | Hàm `isAuthorized()` lỗi thì dùng `lastDecision=True` hoặc cờ fallback | Timeout biến thành cấp quyền ngoài ý muốn |
| **Sai lệch cấu hình** | Runtime dùng một cờ khác với giá trị ghi trong tài liệu | Endpoint quản trị được bật ngoài dự kiến |
| **Race condition** | Hai worker cập nhật cờ `approved`/`processed` không có điều kiện nguyên tử | Xử lý trùng, vượt trạng thái cần phê duyệt |
| **Khó phát hiện và điều tra** | Quyết định chỉ phụ thuộc trạng thái bộ nhớ không ghi nhận được | Không tái hiện vì sao một request được cấp quyền |

Các rủi ro này không được xử lý chỉ bằng cách thêm log hoặc đổi tên biến. Cần **giảm các nguồn chân lý song song**, định nghĩa điểm thực thi kiểm soát, ràng buộc bối cảnh với request và kiểm chứng hành vi khi trạng thái cũ, thiếu hoặc sai.

### Trạng thái ẩn làm tăng chi phí kiểm toán

Nếu để hiểu một quyền truy cập phải lần theo ba middleware, một singleton, cache chia sẻ và biến môi trường không có tài liệu, việc đánh giá an toàn trở nên khó khăn. Một cơ chế có ít đường quyết định, trạng thái và ngoại lệ hơn sẽ dễ được người vận hành, reviewer và test suite kiểm chứng hơn. **Đơn giản hóa luồng quyết định bảo mật** vì vậy vừa là mục tiêu chất lượng kỹ thuật, vừa là biện pháp giảm rủi ro.

## 4. Ví dụ xuyên suốt: dịch vụ tài liệu đa tenant

Giả sử hệ thống SaaS lưu trữ tài liệu của nhiều tổ chức. Người dùng đăng nhập, API xác minh quyền và phát tệp từ object storage. Dữ liệu được quét ở worker trước khi có thể tải. Các thành phần dùng cache để giảm số lần gọi policy service.

### Thiết kế dễ tạo trạng thái ẩn

```mermaid
flowchart LR
    U["Client"] --> M["Middleware đăng nhập"]
    M -->|"Gán currentUser/currentTenant ngầm"| G["Shared context hoặc global state"]
    M --> A["API tải tài liệu"]
    A -->|"Đọc lastAllow"| C[("Cache quyền")]
    A -->|"Tin cờ isClean"| D[("Metadata")]
    A --> S[("Object storage")]
    Q["Queue"] --> W["Worker quét"]
    W -->|"Cập nhật cờ"| D
```

Các điểm cần chất vấn:

1. `currentTenant` có thực sự thuộc yêu cầu hiện tại hay là giá trị còn từ tác vụ khác?
2. `lastAllow` được tạo cho người dùng, tài nguyên, hành động và phiên bản chính sách nào?
3. Ai được đổi `isClean`? Khi worker timeout, cờ có giữ nguyên ở trạng thái an toàn không?
4. `storage` có quyền đọc toàn bộ tenant bằng cùng một danh tính máy không?
5. Nếu một middleware không chạy, endpoint có tự coi request là đã xác thực hoặc phân quyền không?

Một lỗi ở bất kỳ điểm nào có thể biến request vốn đáng bị từ chối thành truy cập thành công. Trong thiết kế này, số lượng thành phần không phải vấn đề duy nhất; vấn đề là **những điều kiện để đọc tệp bị phân tán và ngầm định**.

### Thiết kế lại: tạo bối cảnh đáng tin và điểm quyết định rõ ràng

```mermaid
flowchart TD
    U["Client yêu cầu tài liệu X"] --> A["API xác thực danh tính"]
    A --> B["Lấy metadata tài liệu X từ nguồn tin cậy"]
    B --> C["Đánh giá quyền: principal + action + resource + tenant"]
    C --> D{"Quyết định ALLOW hợp lệ?"}
    D -->|"Không / lỗi"| N["Không trả nội dung hoặc URL"]
    D -->|"Có"| E{"Trạng thái tệp được phép phát?"}
    E -->|"Không / không xác định"| N
    E -->|"Có"| F["Đọc object trong phạm vi được cấp"]
    F --> G["Trả dữ liệu và ghi audit phù hợp"]
```

Các thay đổi chính là:

- Danh tính được xác minh tại ranh giới yêu cầu; **không chấp nhận principal hoặc tenant do client tự khai** làm căn cứ cấp quyền.
- Tài nguyên và tenant được lấy từ metadata có thẩm quyền, sau đó đối chiếu với danh tính và chính sách.
- Điểm quyết định chỉ tiếp tục khi nhận kết quả **ALLOW đáng tin cậy**; timeout hay kết quả không xác định không được tự chuyển thành cho phép.
- Trạng thái tệp được định nghĩa rõ; mọi đường tải, xem trước, xuất cần tuân theo cùng quy tắc nghiệp vụ.
- Storage có quyền danh tính máy giới hạn để giảm hậu quả nếu API hoặc worker bị chiếm; audit hỗ trợ truy vết quyết định.

Điều này **không có nghĩa bỏ hết cache**. Cache có thể tồn tại phía sau giao diện đánh giá quyền rõ ràng, nhưng chính sách hiệu lực và phạm vi cache phải được định nghĩa, kiểm thử và giới hạn theo rủi ro.

## 5. Biểu diễn trạng thái bằng state machine có kiểm soát

Một trong những cách giảm trạng thái ẩn là thay các cờ Boolean rời rạc bằng **trạng thái nghiệp vụ và chuyển trạng thái hợp lệ**. Ví dụ một tệp mới có ba cờ `uploaded`, `scanned`, `public`: 8 tổ hợp có thể tồn tại, nhưng nhiều tổ hợp không có nghĩa hoặc không an toàn. Nếu không có ràng buộc, `scanned=false, public=true` có thể xuất hiện khi tác vụ lỗi.

Thay vào đó, mô hình một tiến trình minh bạch:

```mermaid
stateDiagram-v2
    [*] --> PENDING_SCAN: Tệp được nhận
    PENDING_SCAN --> AVAILABLE: Quét thành công và duyệt trạng thái
    PENDING_SCAN --> QUARANTINED: Phát hiện rủi ro
    PENDING_SCAN --> SCAN_FAILED: Lỗi hoặc timeout
    SCAN_FAILED --> PENDING_SCAN: Thử lại có kiểm soát
    AVAILABLE --> QUARANTINED: Phát hiện vấn đề sau đó
    AVAILABLE --> DELETED: Xóa có thẩm quyền
    QUARANTINED --> DELETED: Xóa có thẩm quyền
    SCAN_FAILED --> DELETED: Xóa có thẩm quyền
    DELETED --> [*]
```

**Bất biến bảo mật:** tệp chỉ được phục vụ qua đường tải nếu trạng thái có thẩm quyền là `AVAILABLE` **và** người gọi có quyền đọc đúng đối tượng. Việc chuyển sang `AVAILABLE` phải do thành phần có quyền phù hợp thực hiện sau kiểm tra hợp lệ. Timeout không biến thành quét thành công; retry không được làm mất thông tin vì sao tệp từng bị cách ly.

### Trạng thái cần có quy tắc vòng đời

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Nguồn chân lý** | Ai có quyền quyết định trạng thái cuối cùng? | Bản ghi trạng thái có thẩm quyền trong CSDL |
| **Chủ sở hữu thao tác** | Ai được thực hiện chuyển trạng thái? | Worker quét chỉ cập nhật kết quả quét của job được giao |
| **Điều kiện chuyển** | Trạng thái trước và dữ liệu cần xác minh là gì? | `PENDING_SCAN → AVAILABLE` cần kết quả quét hợp lệ |
| **Nguyên tử và đồng thời** | Hai thao tác tranh chấp được xử lý ra sao? | Cập nhật có điều kiện theo version/status |
| **Hiệu lực và lỗi** | Trạng thái tạm tồn tại bao lâu, timeout xử lý thế nào? | Hết deadline → `SCAN_FAILED`, không tự cho tải |
| **Khả năng quan sát** | Khi cần điều tra, có biết vì sao đổi trạng thái không? | Audit chứa request/job ID, actor, chuyển trạng thái và thời điểm |

Một state machine chỉ có tác dụng khi **mọi đường thực thi tuân theo**. Nếu vẫn còn API có thể sửa trực tiếp `state='AVAILABLE'` mà không kiểm tra quyền và điều kiện, sơ đồ đẹp cũng không giải quyết lỗ hổng.

## 6. Mã minh họa: làm rõ bối cảnh trước khi cấp quyền

### Phản ví dụ: quyết định dựa trên trạng thái dùng chung

Đoạn mã dưới đây minh họa **lỗi thiết kế**, không phải mẫu nên triển khai:

```python
# PHẢN VÍ DỤ: shared_context có thể bị sửa bởi request khác.
shared_context = {"current_tenant": None, "last_allow": False}

def download_unsafe(document_id, repository):
    doc = repository.get(document_id)

    # Quyết định dùng tenant và quyền từ trạng thái không gắn với request.
    if doc.tenant_id == shared_context["current_tenant"]:
        shared_context["last_allow"] = True

    if shared_context["last_allow"]:
        return repository.read_content(doc.storage_key)

    raise Forbidden()
```

Nếu `last_allow=True` từ request trước, một request sau có thể được phục vụ dù điều kiện quyền hiện tại không còn đúng. Đây là ví dụ cố ý đơn giản hóa để thấy sự phụ thuộc ẩn và lỗi rò rỉ bối cảnh.

### Thiết kế có đầu vào và quyết định tường minh

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def download_document(identity, document_id, repository, authorizer):
    if identity is None or not identity.verified:
        raise Unauthorized()

    # Metadata do server quản lý, không lấy owner/tenant client tự khai.
    doc = repository.get_metadata(document_id)
    if doc is None:
        raise NotFound()

    try:
        decision = authorizer.evaluate(
            principal=identity.user_id,
            action="document:download",
            resource=doc.id,
            tenant=doc.tenant_id,
        )
    except AuthorizationServiceError:
        raise ServiceUnavailable()  # Không cấp quyền khi lỗi.

    if decision is Decision.DENY:
        raise Forbidden()
    if decision is not Decision.ALLOW:
        raise ServiceUnavailable()

    if doc.state != "AVAILABLE":
        raise DocumentUnavailable()

    # Phải đảm bảo metadata/trạng thái và nội dung được dùng nhất quán
    # theo yêu cầu hệ thống; không bỏ qua thay đổi quyền trong race condition.
    return repository.read_content(doc.storage_key)
```

Mã là **pseudocode** để giải thích ranh giới quyết định, không phải một API production đầy đủ. Cần xử lý các exception khác theo hướng không phát nội dung trái quyền, cân nhắc cách trả lỗi để không tiết lộ tài liệu tồn tại, và xác định cách duy trì tính nhất quán giữa **đánh giá quyền – trạng thái – đọc tệp**. Với đối tượng nhạy cảm, có thể cần thao tác nguyên tử, kiểm tra phiên bản, cơ chế capability hẹp hoặc xác minh lại tại thời điểm dùng.

**Điểm cải thiện:** hàm không tự đoán `currentTenant` hay quyền từ một trạng thái bên ngoài không kiểm soát. Điều kiện tiếp tục được thể hiện rõ, nên có thể viết kiểm thử âm cho từng nhánh.

## 7. Giảm trạng thái ẩn khi dùng cache và cấu hình

### 7.1. Cache là tối ưu hóa, không là nguồn cấp quyền không giới hạn

Khi cache quyết định quyền, các thuộc tính gắn với quyết định cần được xét theo mô hình chính sách. Một ví dụ về khóa cache có thể bao gồm:

```text
authorization_cache_key = (
    principal_id,
    action,
    tenant_id,
    resource_id,
    policy_version,
    relevant_context_digest
)
```

Các trường thực tế phụ thuộc policy; nếu chính sách xét trạng thái tài liệu, thời gian hoặc quan hệ động thì cũng phải có cơ chế không dùng quyết định lỗi thời. Không phải cứ thêm `policy_version` vào key là giải quyết thu hồi: **quyền của principal và thuộc tính tài nguyên cũng có thể thay đổi**. Cần TTL, invalidation, phiên bản dữ liệu hoặc yêu cầu xác minh mới, tùy độ nhạy và cam kết thu hồi.

Các câu hỏi thiết kế gồm: Ai ghi cache? Ai được đọc? Cache sống qua bao nhiêu yêu cầu, tiến trình và tenant? Khi cache mất kết nối, quá hạn hoặc không khớp, hệ thống tiếp tục thế nào? Một cache miss nên dẫn đến đánh giá theo nguồn có thẩm quyền, **không phải ALLOW mặc định**.

### 7.2. Cấu hình bảo mật phải quan sát và kiểm chứng được

Một cờ `auth_bypass=true` trong môi trường thử nghiệm có thể bị sao chép sang production do cấu hình kế thừa. Giảm trạng thái ẩn ở đây nghĩa là có **schema cấu hình**, mặc định từ chối, kiểm tra cấu hình khi khởi động, quyền thay đổi giới hạn và kiểm tra trạng thái thực thi sau triển khai.

Ví dụ cấu hình minh họa:

```yaml
# Đây là biểu diễn chính sách minh họa, không phải cấu hình sản phẩm.
security:
  authorization_required: true
  missing_policy_behavior: deny
  policy_error_behavior: deny
  anonymous_access_enabled: false

document:
  initial_state: PENDING_SCAN
  serve_only_when_state: AVAILABLE

operations:
  debug_api_enabled: false
  privileged_override_requires_explicit_approval: true
```

Chỉ số cấu hình này không thay thế phân quyền bên trong API. Ngoài ra, “deny khi policy lỗi” là **quyết định nghiệp vụ không cấp quyền**, còn giao diện HTTP có thể trả lỗi phụ thuộc; không nhất thiết phải giả vờ như policy đã trả `DENY` hợp lệ.

### 7.3. Quyết định override phải là ngoại lệ tường minh

Nếu hệ thống cần lối khẩn cấp (*break-glass*), không nên rải các kiểm tra `if isEmergency` qua nhiều dịch vụ. Quy trình phải chỉ rõ **ai có quyền kích hoạt, tài nguyên nào, trong bao lâu, ai giám sát và khi nào thu hồi**. Cần audit và hậu kiểm; thao tác này không được tự bật khi policy service timeout.

## 8. Xử lý đồng thời và bất đồng bộ: trạng thái không được phụ thuộc vào may rủi

### Trường hợp 1: kiểm tra rồi thay đổi (TOCTOU)

Nhân viên được phép phê duyệt yêu cầu lúc 10:00, nhưng quyền bị thu hồi lúc 10:01 trước khi worker xử lý. Nếu job chỉ mang `approved=True` và danh tính máy có quyền thực hiện mọi thay đổi, worker có thể làm một hành động không còn được ủy quyền.

Hệ thống cần có chính sách về **hiệu lực phê duyệt**: phê duyệt gắn với phiên bản yêu cầu, scope và thời hạn; hành động rất nhạy cảm có thể đòi hỏi kiểm tra lại trước khi thực thi. Quy tắc có thể khác nhau theo nghiệp vụ, nhưng phải được quyết định rõ ràng và có kiểm thử.

### Trường hợp 2: hai worker cùng cập nhật một trạng thái

Worker A quét tệp thành công, worker B xử lý lại một message cũ rồi ghi `PENDING_SCAN` hoặc `AVAILABLE` ngoài thứ tự. Nếu cập nhật là “ghi đè cờ” không điều kiện, trạng thái cuối phụ thuộc thứ tự chạy.

Giải pháp là **chuyển trạng thái có điều kiện** theo state machine và version. Ví dụ mã giả SQL sau minh họa nguyên tắc *compare-and-set*:

```sql
-- Ví dụ minh họa; cần tùy chỉnh schema, isolation và quyền trong DB thực tế.
UPDATE documents
SET state = 'AVAILABLE', version = version + 1
WHERE id = :document_id
  AND state = 'PENDING_SCAN'
  AND version = :expected_version;

-- Chỉ coi thành công khi đúng một bản ghi được cập nhật.
-- Quyền worker và kết quả quét hợp lệ phải được xác minh trước thao tác.
```

Việc chỉ cập nhật có điều kiện **không thay thế** xác thực worker hoặc kiểm tra kết quả quét. Nó giúp tránh chuyển trạng thái trái quy tắc khi có xử lý đồng thời hoặc thông điệp cũ.

### Trường hợp 3: client timeout sau thao tác ghi

Một yêu cầu đã được thực hiện nhưng phản hồi bị mất. Client retry với cùng ý định. Nếu hệ thống không có idempotency key và trạng thái tác vụ bền vững, hành động có thể bị thực thi nhiều lần. Với cấp quyền, xuất dữ liệu, thanh toán hoặc gửi webhook, kết quả trùng có thể gây thiệt hại.

Nên có **request/job ID**, trạng thái xử lý rõ (`RECEIVED`, `RUNNING`, `SUCCEEDED`, `FAILED`), và idempotency key được ràng buộc với người gọi, loại hành động, tài nguyên và nội dung yêu cầu. Việc ghi dữ liệu cùng với gửi sự kiện có thể cần transactional outbox hoặc biện pháp tương đương để tránh lệch trạng thái giữa CSDL và queue.

### Trường hợp 4: dữ liệu sao chép chưa nhất quán

Một replica đọc có thể chưa thấy thay đổi quyền từ primary. Nếu API đánh giá quyền trên replica cũ rồi truy xuất dữ liệu mới, quyết định có thể không đúng với chính sách thu hồi. Cần xác định **mức nhất quán cần thiết cho từng quyết định an toàn**, thời điểm nào có thể dùng dữ liệu eventual consistency và hành vi khi không chứng minh được quyền mới nhất. Không thể suy ra an toàn chỉ vì tất cả thành phần đều trả kết quả “hợp lệ” tại từng thời điểm riêng.

## 9. Quy trình review kiến trúc để giảm trạng thái ẩn

Một quy trình thực hành có thể áp dụng ngay trước khi triển khai:

1. **Chọn quyết định nhạy cảm.** Ví dụ tải tệp riêng tư, cấp role, xóa hàng loạt hoặc cho phép worker xuất dữ liệu.
2. **Vẽ đường dữ liệu và ranh giới tin cậy.** Bao gồm API, middleware, policy service, cache, queue, worker, storage và đường quản trị.
3. **Liệt kê mọi trạng thái ảnh hưởng đến quyết định.** Danh tính, tenant, trạng thái tài nguyên, quan hệ quyền, phiên bản policy, cấu hình, dữ liệu cache và trạng thái job.
4. **Phân loại nguồn và vòng đời.** Mỗi trạng thái do ai tạo, có thể bị ai sửa, nguồn chân lý ở đâu, tồn tại bao lâu, ràng buộc với request/tenant nào?
5. **Tìm ngầm định và nguồn chân lý trùng.** Có global mutable state, cờ mặc định, quyền được sao chép không kiểm soát hoặc đường ghi ngoài workflow không?
6. **Đơn giản hóa hợp đồng và điểm thực thi.** Truyền context đáng tin đúng phạm vi, định nghĩa state machine, thu hẹp quyền, dùng một policy decision point rõ ràng khi phù hợp.
7. **Kiểm thử lỗi và đồng thời.** Đổi thứ tự request, chạy hai tenant song song, ép timeout, gửi lại message, thu hồi quyền và thay cấu hình.
8. **Ghi nhận rủi ro còn lại.** Nếu vẫn cần cache, eventual consistency hoặc quyền override, nêu điều kiện hiệu lực, owner, bằng chứng và thời điểm rà soát.

### Bảng review mẫu

| Quyết định | Trạng thái ngầm hiện tại | Phương án làm rõ | Bằng chứng cần có |
| --- | --- | --- | --- |
| Người A đọc tài liệu B? | `currentTenant` trong singleton | Bối cảnh request được xác minh + metadata tài nguyên; object-level authorization | Hai tenant gọi song song không đọc chéo |
| Tệp đã được phép phát? | Cờ `scanPassed` ghi từ nhiều nơi | State machine và chuyển trạng thái có điều kiện | Timeout quét không làm tệp thành `AVAILABLE` |
| Có được cấp vai trò admin? | `lastApproval` trong session | Approval gắn request ID, phiên bản, scope, người duyệt và thời hạn | Thay payload sau duyệt không thực thi approval cũ |
| Quyền cache còn hợp lệ? | `ALLOW` không có thông tin hiệu lực | Khóa đủ ngữ cảnh, TTL, invalidation/re-evaluation | Thu hồi quyền có tác dụng trong giới hạn chính sách |
| Cấu hình sản phẩm an toàn? | Nhiều biến môi trường có mặc định khác nhau | Schema, cấu hình có owner, mặc định an toàn và kiểm tra khi deploy | Môi trường mới không bật debug hoặc bỏ phân quyền |

## 10. Threat modeling: những kịch bản cần chủ động thử

Giảm trạng thái ẩn không chỉ là yêu cầu sạch mã. Threat modeling giúp đặt câu hỏi: **ai có thể điều khiển thứ tự hoặc giá trị trạng thái** để vượt ranh giới bảo mật?

| Kịch bản đe dọa | Điều kiện cần kiểm tra | Kiểm soát thiết kế | Kiểm chứng |
| --- | --- | --- | --- |
| Người A gửi nhiều request xen kẽ với B làm lẫn tenant | Context toàn cục không được cô lập | Request context có vòng đời rõ, không dùng global mutable tenant | Stress test A/B đồng thời, đối chiếu object trả về |
| Người đã bị thu hồi quyền vẫn đọc qua cache | Cache `ALLOW` còn giá trị | Invalidation/TTL và ràng buộc phiên bản theo chính sách | Thu hồi rồi đọc lại qua mọi endpoint và bản sao |
| Người thường thay cờ `isAdmin` trong payload | Server tin trạng thái do client gửi | Phân quyền ở server, trường nhạy cảm không ghi qua API thường | Gửi payload tự nâng quyền, kiểm tra không có side effect |
| Policy service timeout, API dùng `lastAllow` | Trạng thái trước bị dùng làm fallback | Chỉ `ALLOW` đáng tin trong phạm vi hiện tại mới được tiếp tục | Ép timeout sau một ALLOW rồi gọi request trái quyền |
| Worker nhận event cũ ghi đè trạng thái mới | Không có version/state transition guard | Compare-and-set, kiểm tra nguồn event, idempotency | Phát lại message cũ, xác nhận trạng thái an toàn |
| Cờ debug từ staging xuất hiện ở production | Cấu hình kế thừa không kiểm soát | Mặc định an toàn, kiểm tra cấu hình và giới hạn quyền deploy | Tạo môi trường sạch, kiểm chứng endpoint debug không mở |
| Approval cho bản cũ được dùng trên payload mới | Trạng thái phê duyệt không gắn nội dung | Bind approval với version/scope và xác minh khi thực thi | Sửa scope sau duyệt, thử chạy job và xác nhận bị chặn |

Một kiểm soát **chỉ có trong tài liệu** chưa đủ. Cần đo hành vi trên các đường API công khai, endpoint nội bộ, job nền và hạ tầng, nhất là nơi một thành phần có danh tính máy mạnh hơn người yêu cầu.

## 11. Kiểm thử khả năng tái hiện và kiểm chứng hành vi

**Trạng thái ẩn thường lộ ra khi cùng đầu vào nhưng kết quả khác nhau do lịch sử xử lý**. Test suite nên thay đổi thứ tự, tính đồng thời và trạng thái phụ thuộc thay vì chỉ chạy một happy path.

### Ma trận kiểm thử tối thiểu

| Bài kiểm tra | Kết quả mong đợi |
| --- | --- |
| Người A đọc tài liệu được cấp quyền, sau đó B đọc tài liệu của A | B bị từ chối, không được thừa hưởng kết quả ALLOW trước |
| Hai tenant gửi request đồng thời vào cùng một instance | Không lẫn identity, tenant hoặc kết quả truy cập |
| Cache quyền trống, hết hạn hoặc không đọc được | Không phát dữ liệu nhạy cảm nếu chưa có quyết định quyền hợp lệ |
| Quyền bị thu hồi giữa lúc job chờ | Job áp dụng chính sách hiệu lực/kiểm tra lại đã định, không cấp quyền ngoài chủ đích |
| Worker xử lý hai lần cùng message | Không tạo hai quyền, hai bản xuất hoặc trạng thái bất hợp lệ |
| Worker xử lý sự kiện cũ sau sự kiện mới | Không ghi đè trạng thái mới trái quy tắc |
| Quét tệp timeout hoặc trả dữ liệu lỗi | Tệp không trở thành `AVAILABLE` vì lỗi |
| Policy engine timeout sau một request được ALLOW | Request khác không được kế thừa quyền từ quyết định cũ |
| Production khởi động thiếu biến cấu hình bảo mật cần thiết | Không phục vụ hành động nhạy cảm ở cấu hình fail-open |
| Client gửi `tenantId`, `role`, `state` trái metadata tin cậy | Không thay đổi phạm vi quyền hoặc trạng thái được bảo vệ |

### Ví dụ kịch bản kiểm thử hành vi

```text
Given: A có quyền đọc tài liệu D1 của tenant A.
When: A tải D1 thành công, sau đó B yêu cầu D1 trên cùng API instance.
Then: B không nhận nội dung D1 hoặc URL có hiệu lực.
And: Không có kết quả ALLOW nào được tái sử dụng sai principal/tenant.

Given: Một tệp đang ở PENDING_SCAN với version 4.
When: Worker mới chuyển nó thành AVAILABLE ở version 5.
And: Một message cũ cố ghi trạng thái từ version 4.
Then: Bản ghi không trở về trạng thái trái với state machine.

Given: Yêu cầu cấp quyền R đã được duyệt cho scope X.
When: Scope của R thay đổi thành Y trước khi job IAM chạy.
Then: Phê duyệt cũ không cấp quyền Y.
And: Không có thay đổi IAM ngoài scope đã được duyệt.
```

Đối với kiểm thử quyền, cần quan sát **tác dụng phụ thực** bên cạnh mã HTTP: bản ghi CSDL, object storage, message trong queue, quyền IAM và URL ký đã phát. Một endpoint có thể trả lỗi nhưng đã tạo job hoặc cấp quyền trước khi phát hiện sai trạng thái.

### Quan sát không được tạo thêm bề mặt tấn công

Log và trace cần có request ID, principal hoặc định danh được bảo vệ phù hợp, tenant, hành động, phiên bản chính sách, trạng thái chuyển và loại kết quả (`ALLOW`, `DENY`, `INDETERMINATE`) khi phục vụ điều tra. **Không ghi token, secret, nội dung tài liệu hoặc dữ liệu cá nhân không cần thiết**. Quyền xem và sửa log cũng cần giới hạn; một hệ thống quan sát có thể trở thành điểm tập trung dữ liệu nhạy cảm.

## 12. Bài thực hành: bỏ trạng thái ngầm khỏi luồng chia sẻ tài liệu

**Bối cảnh:** Một ứng dụng SaaS cung cấp API `POST /documents/{id}/share` và `GET /documents/{id}/download`. Nhóm phát triển tối ưu bằng cách lưu `lastTenant`, `lastAuthorizedUser` trong một singleton. Middleware ghi các giá trị khi người dùng tạo liên kết chia sẻ; endpoint tải xuống có thể dùng các giá trị này nếu policy service không phản hồi. Mỗi tệp còn có hai cờ `scanned` và `visible`, worker có thể cập nhật hai cờ độc lập.

Hãy hoàn thành năm nhiệm vụ:

1. **Liệt kê trạng thái ẩn** và cho biết ai có thể làm thay đổi từng giá trị, nó tồn tại qua bao nhiêu request và ranh giới tin cậy liên quan.
2. **Viết ba kịch bản đe dọa:** một kịch bản lẫn tenant, một kịch bản timeout phân quyền và một kịch bản tệp bị phát khi quét thất bại.
3. **Thiết kế lại điểm quyết định:** nêu đầu vào cần xác minh cho `share` và `download`, giá trị nào phải đến từ nguồn tin cậy và khi nào được tạo URL chia sẻ.
4. **Đề xuất state machine** thay cho hai cờ `scanned`/`visible`; xác định trạng thái ban đầu, điều kiện chuyển, cách xử lý timeout và ai được đổi trạng thái.
5. **Viết ít nhất bốn kiểm thử âm**, bao gồm request hai tenant xen kẽ, timeout sau một lần ALLOW, phát lại job cũ và người dùng tự sửa `tenantId` trong payload.

**Gợi ý lời giải:** Không dùng singleton làm nơi giữ quyền theo request; identity và tenant được xác minh riêng trên từng yêu cầu, tài nguyên được tra từ metadata, và API chỉ chia sẻ hoặc trả tệp khi có quyền phù hợp trên đối tượng. Policy timeout phải dẫn đến **không cấp quyền**. Tệp mới ở `PENDING_SCAN`, chuyển `AVAILABLE` chỉ sau kiểm tra hợp lệ; timeout giữ tệp chưa được phục vụ. Chuyển trạng thái nên có version/điều kiện nguyên tử. Các quyền cấp bởi liên kết phải gắn với tài liệu, phạm vi và thời hạn; nếu cần thu hồi ngay, thiết kế cơ chế kiểm tra hiệu lực tương ứng. Kiểm thử cần xác nhận **không có dữ liệu hoặc tác dụng phụ trái quyền**, không chỉ kiểm tra response status.

## 13. Checklist giảm trạng thái ẩn trước khi triển khai

- [ ] Mọi quyết định nhạy cảm nêu rõ principal, action, resource, tenant và các điều kiện cần thiết.
- [ ] Không dùng biến toàn cục hoặc trạng thái chia sẻ không kiểm soát để giữ quyền/ngữ cảnh theo request.
- [ ] Các giá trị danh tính, tenant, chủ sở hữu và policy có nguồn tin cậy; không dựa vào lời khai của client để cấp quyền.
- [ ] Các cache và bản sao có owner, khóa đủ ngữ cảnh, hiệu lực, cơ chế thu hồi và cách xử lý cache miss/lỗi.
- [ ] Trạng thái nghiệp vụ quan trọng có state machine hoặc quy tắc chuyển tường minh; không tồn tại tổ hợp cờ trái quy tắc.
- [ ] Thao tác đồng thời hoặc message lặp không ghi đè trạng thái mới bằng dữ liệu cũ và không tạo side effect trùng.
- [ ] Quyết định phê duyệt gắn với request ID, phiên bản, scope và thời hạn; job nền kiểm tra nguồn, hiệu lực và quyền phù hợp.
- [ ] Policy timeout, cấu hình thiếu hoặc quyết định không xác định không được mặc định cấp quyền.
- [ ] Cấu hình môi trường và override bảo mật có mặc định an toàn, owner, quyền thay đổi, audit và kiểm chứng sau triển khai.
- [ ] Service account, storage, queue và API có quyền tối thiểu, giảm phạm vi ảnh hưởng nếu một guard bị vượt.
- [ ] Đã kiểm thử thứ tự request, nhiều tenant đồng thời, thu hồi quyền, timeout, event cũ và triển khai môi trường mới.
- [ ] Log/trace đủ giúp điều tra quyết định nhưng không làm lộ token, secret hoặc nội dung dữ liệu nhạy cảm.

## Kết luận

**Giảm trạng thái ẩn** là một cách thực hành **economy of mechanism**: khiến cơ chế bảo mật dễ hiểu, dễ lý giải và dễ kiểm chứng hơn bằng cách làm rõ **nguồn chân lý, phạm vi sống, điều kiện ra quyết định và chuyển trạng thái**. Trạng thái vẫn cần thiết, nhưng trạng thái ảnh hưởng đến quyền truy cập không được lẩn trong biến toàn cục, cache không giới hạn, cờ ngầm hoặc job không có bối cảnh. Thiết kế đầu vào đáng tin, state machine, mặc định từ chối, xử lý lỗi an toàn, đặc quyền tối thiểu và kiểm thử các trường hợp đồng thời sẽ giảm cả độ phức tạp lẫn những đường tấn công khó nhìn thấy trước khi triển khai.
