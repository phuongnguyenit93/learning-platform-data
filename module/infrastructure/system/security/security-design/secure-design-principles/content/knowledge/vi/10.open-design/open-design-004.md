# Thiết kế để có thể review công khai

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Diễn giải nguyên tắc **open design**: an toàn không được phụ thuộc chủ yếu vào việc người ngoài không biết thuật toán, cấu trúc hoặc quy tắc kiểm soát của hệ thống.
- Phân biệt **thiết kế có thể được xem xét công khai**, **mã nguồn mở**, **công khai dữ liệu vận hành** và **tiết lộ bí mật bảo mật**.
- Chuẩn bị tài liệu kiến trúc đủ rõ để người độc lập có thể kiểm chứng tài sản, ranh giới tin cậy, kiểm soát quyền, nhánh lỗi và các giả định an toàn.
- Tách phần thông tin phù hợp để chia sẻ với reviewer khỏi secret, dữ liệu cá nhân, thông tin định danh hệ thống và chi tiết có thể làm tăng rủi ro khai thác khi công bố.
- Thiết kế quy trình tiếp nhận nhận xét, xác minh phát hiện, sửa lỗi và cập nhật tài liệu để review có giá trị thực tế trước và sau triển khai.

## 1. Open design trong secure design là gì?

**Open design** là nguyên tắc thiết kế hệ thống sao cho mức độ bảo mật **không phụ thuộc vào sự bí mật của bản thân cơ chế hoặc thiết kế**. Nếu những người đánh giá có đủ thông tin để hiểu cấu trúc, thuật toán, giao thức và các giả định bảo vệ, họ vẫn không thể vượt qua kiểm soát chỉ vì đã biết cách kiểm soát đó hoạt động.

Nguyên tắc này gần với tinh thần của **nguyên tắc Kerckhoffs** trong mật mã: một hệ thống mật mã cần duy trì tính an toàn khi cơ chế được biết rõ, miễn là khóa bí mật còn được bảo vệ. Trong kiến trúc ứng dụng, ta có thể diễn giải tương tự: *đối tượng bị từ chối không được truy cập dữ liệu chỉ vì họ không biết tên API, cách đặt ID, cấu trúc bảng hay nơi lập trình viên đặt câu lệnh kiểm tra quyền*.

**Thiết kế để có thể review công khai** là một cách áp dụng open design. Kiến trúc, hợp đồng API, luồng dữ liệu, giả định và quyết định bảo mật được diễn đạt rõ ràng để một nhóm độc lập có thể đặt câu hỏi, kiểm tra lập luận và đưa ra phản biện. Không có nghĩa tất cả mã nguồn, sơ đồ hạ tầng thật, dữ liệu khách hàng hoặc secret đều bắt buộc phải đăng công khai lên Internet.

> **Bất biến cốt lõi:** Giả sử kẻ tấn công đã biết cơ chế phân quyền, tên endpoint và định dạng dữ liệu, hệ thống vẫn phải từ chối thao tác nếu người đó **không có quyền hợp lệ**. Thành phần cần giữ bí mật là những giá trị được thiết kế là bí mật, như khóa ký, mật khẩu và credential — không phải sự tồn tại của bước phân quyền.

### Ba ví dụ đối chiếu

| Thiết kế dựa vào sự ít người biết | Thiết kế có thể review độc lập | Lý do khác biệt |
| --- | --- | --- |
| “Không ai biết URL `/internal/export-all` nên endpoint không cần kiểm tra quyền.” | Mọi endpoint xuất dữ liệu đều xác thực, phân quyền theo tài nguyên và giới hạn dữ liệu. | Biết URL không tạo ra quyền. |
| “ID tài liệu là UUID khó đoán, không cần xác minh người sở hữu.” | API kiểm tra `principal`, `action`, `document`, `tenant` trước mỗi đường đọc/xuất. | ID khó đoán không thay thế object-level authorization. |
| “Thuật toán tạo token là bí mật nên không cần chữ ký chuẩn.” | Dùng cơ chế ký/xác minh được thẩm định; chỉ khóa bí mật được bảo vệ. | Biết thuật toán không cho phép giả mạo chữ ký khi không có khóa. |

Open design **không phủ nhận** giá trị của việc hạn chế thông tin nhạy cảm hoặc ẩn một số chi tiết triển khai không cần chia sẻ. Nó yêu cầu các biện pháp đó **không được là lớp bảo vệ duy nhất** cho tài sản quan trọng.

## 2. Không nhầm open design với những khái niệm liên quan

| Khái niệm | Nghĩa thực tế | Điều không thể suy ra |
| --- | --- | --- |
| **Open design** | Cơ chế có thể được hiểu và phân tích mà tính an toàn không dựa vào việc giữ kín cách hoạt động. | Không tự động đồng nghĩa với mã nguồn mở hoặc miễn trừ quản lý thông tin. |
| **Publicly reviewable design** | Có bản mô tả đủ chi tiết và đã chọn mức công khai phù hợp để người ngoài/nhóm độc lập có thể review. | Không có nghĩa công bố secret, cấu hình production hay dữ liệu khách hàng. |
| **Open source** | Mã nguồn được chia sẻ theo giấy phép tương ứng. | Có mã nguồn công khai không bảo đảm mã được review tốt hay không có lỗ hổng. |
| **Security by obscurity** | Dựa vào việc đối phương không biết một cơ chế, giao diện hoặc điểm yếu. | Không thể thay thế xác thực, phân quyền, mật mã hoặc phòng vệ tại ranh giới tin cậy. |
| **Responsible disclosure** | Tiếp nhận và trao đổi phát hiện bảo mật theo cách hạn chế thiệt hại cho người dùng. | Không bắt buộc công bố khai thác cụ thể trước khi có phương án xử lý. |
| **Transparency / auditability** | Có khả năng giải thích quyết định và lần theo bằng chứng thiết kế, kiểm thử, vận hành. | Không nên vì minh bạch mà đưa token, dữ liệu cá nhân hoặc bí mật vào log/tài liệu. |

Một dự án mã nguồn đóng vẫn có thể tuân thủ open design bằng cách công bố đặc tả giao thức, mô hình phân quyền, giả định bảo mật và cho phép đánh giá độc lập trong phạm vi hợp lý. Ngược lại, một ứng dụng công khai toàn bộ repository vẫn có thể không an toàn nếu hệ thống thực tế cho phép bỏ qua kiểm soát quyền ở một đường đi mà reviewer không nhận thấy.

## 3. Vì sao review độc lập làm thiết kế an toàn hơn?

Người trực tiếp xây một tính năng thường quen với **đường thành công**: client gửi yêu cầu đúng, middleware chạy, policy trả `ALLOW`, ứng dụng xử lý và trả dữ liệu. Người review độc lập có thể đặt những câu hỏi mà nhóm triển khai bỏ sót: *Nếu middleware bị bỏ qua? Nếu policy service timeout? Nếu người dùng đổi tenant? Nếu worker nhận message cũ?*

Review có thể đem lại những lợi ích sau:

1. **Phát hiện giả định ngầm:** chẳng hạn “mọi lưu lượng đều qua gateway”, dù worker có thể gọi API nội bộ trực tiếp.
2. **Phát hiện thiếu kiểm soát:** ví dụ có xác thực nhưng không có phân quyền cấp đối tượng cho đường tải file.
3. **Phát hiện quyền quá rộng:** API có danh tính máy đọc mọi bucket dù chỉ cần dữ liệu của tenant hiện tại.
4. **Phát hiện fail open:** khi dependency bảo mật bị lỗi, tính năng lại bỏ bước kiểm tra để giữ khả năng phục vụ.
5. **Phát hiện phụ thuộc chung:** hai lớp bảo vệ có cùng một cấu hình hoặc cùng cho phép fallback không an toàn.
6. **Tăng khả năng kiểm chứng:** quyết định có tiêu chí rõ để viết test, tạo bằng chứng và xem lại sau thay đổi.

Tuy nhiên, **review không bảo đảm hệ thống an toàn tuyệt đối**. Tài liệu có thể chưa đầy đủ; người review có thể thiếu bối cảnh; thực thi có thể khác bản thiết kế; và một lỗi mới có thể xuất hiện sau khi review. Vì vậy cần gắn review với test, đánh giá cấu hình thực tế, vận hành và kiểm tra lại khi kiến trúc thay đổi.

### Thiết kế “đọc được” không chỉ là sơ đồ đẹp

Một sơ đồ chứa nhiều khối nhưng không thể biết dữ liệu nào đi qua hoặc ai được phép gọi API sẽ khó kiểm chứng. Tài liệu review tốt phải **nói được quy tắc có thể bị bác bỏ bằng test**. Ví dụ, thay vì viết “API dùng phân quyền tốt”, hãy viết:

> Với mọi yêu cầu tải tài liệu riêng tư, API chỉ trả nội dung sau khi xác minh danh tính và nhận quyết định `ALLOW` hợp lệ cho đúng tài liệu, hành động và tenant. Nếu policy lỗi, không trả nội dung hoặc URL tải có hiệu lực.

Quy tắc này cho phép người review thiết kế kiểm thử âm và đặt câu hỏi với từng nhánh.

## 4. Công khai cái gì, bảo vệ cái gì?

Open design muốn cơ chế bảo mật **có thể phân tích**, nhưng việc công bố tài liệu cần **phân loại thông tin**. Không nhất thiết mọi người đều cần xem cùng mức chi tiết.

| Nhóm thông tin | Có thể chia sẻ để review | Điều kiện và lưu ý |
| --- | --- | --- |
| **Mục tiêu và tài sản bảo vệ** | Các nhóm dữ liệu, yêu cầu về bí mật/toàn vẹn/sẵn sàng, mô hình vai trò | Dùng danh mục và dữ liệu giả; tránh tên khách hàng hoặc bản ghi thật. |
| **Luồng dữ liệu logic** | Client → API → policy → storage; queue → worker; ranh giới tin cậy | Dùng tên chức năng, không cần địa chỉ máy/định danh production. |
| **Hợp đồng kiểm soát** | Quy tắc `ALLOW/DENY/ERROR`, quyền theo tài nguyên, giới hạn token/URL ký | Mô tả cơ chế, điều kiện; không đưa secret đang sử dụng hoặc token thật. |
| **Đặc tả giao thức** | Loại xác thực, cơ chế chống replay, mô hình chuyển trạng thái, điều kiện lỗi | Công bố đủ để đánh giá; loại bỏ thông tin khai thác gắn với hệ thống đang dễ tổn thương. |
| **Threat model và rủi ro còn lại** | Tác nhân, kịch bản, giả định, biện pháp và kế hoạch kiểm chứng | Có thể có bản công khai tổng quan và bản hạn chế cho lỗ hổng chưa xử lý. |
| **Bằng chứng thử nghiệm** | Tiêu chí, phương pháp, kết quả tổng hợp hoặc test trên dữ liệu mẫu | Không phát tán log có PII, khóa, đường dẫn nội bộ nhạy cảm. |
| **Cấu hình và hạ tầng chi tiết** | Mẫu chính sách hoặc cấu hình đã thay định danh | Không chia sẻ IP nội bộ thật, tài khoản, endpoint admin, secret hoặc topology có thể gây hại khi lộ. |
| **Lỗ hổng chưa khắc phục** | Mô tả có kiểm soát cho đội xử lý, reviewer được ủy quyền | Phối hợp khắc phục trước khi quyết định mức độ công bố rộng rãi. |

**Phân loại tài liệu không đồng nghĩa che giấu thiết kế yếu.** Nếu một kết luận bảo mật phụ thuộc chi tiết không thể công bố rộng, reviewer độc lập được ủy quyền có thể xem bản chi tiết qua kênh phù hợp, hoặc thiết kế cần chứng minh bằng test/đặc tả khác đủ sức thuyết phục. Không dùng lý do “nội bộ” để né câu hỏi tại sao một quyền truy cập là hợp lệ.

### Ba tầng chia sẻ thường hữu ích

- **Tài liệu chia sẻ rộng:** kiến trúc logic, đặc tả chức năng bảo vệ, giới hạn hệ thống, sơ đồ ranh giới tin cậy, kịch bản đã xử lý, hướng dẫn báo cáo lỗ hổng.
- **Tài liệu cho reviewer được cấp quyền:** chi tiết triển khai cần thiết để xác minh, danh sách endpoint nhạy cảm, kết quả thử nghiệm, cấu hình đã kiểm soát quyền truy cập.
- **Dữ liệu vận hành hạn chế:** secret, khóa, token, dữ liệu khách hàng, tài khoản, chứng thực, đường truy cập quản trị thực tế. Những dữ liệu này **không nên đưa vào gói review chung**.

Tầng chia sẻ là ví dụ tổ chức thông tin, không phải chuẩn phân loại bắt buộc. Phạm vi cụ thể phải phù hợp chính sách tổ chức, quyền riêng tư và rủi ro của hệ thống.

## 5. Những câu hỏi tài liệu kiến trúc phải trả lời được

Một bản thiết kế có thể review công khai không nhất thiết dài, nhưng phải **đủ bằng chứng cho các quyết định bảo mật quan trọng**:

| Nội dung | Reviewer cần hiểu được | Dấu hiệu thiếu thông tin |
| --- | --- | --- |
| **Tài sản** | Dữ liệu hoặc chức năng nào cần bảo vệ? | “Dữ liệu quan trọng” nhưng không xác định nội dung hoặc hậu quả. |
| **Tác nhân** | Ai có thể gọi, ai có quyền quản trị, ai kiểm soát đầu vào? | Chỉ vẽ “User” không phân biệt người thường, admin và service. |
| **Ranh giới tin cậy** | Ở đâu dữ liệu/đặc quyền đi từ bên ít tin sang bên tin hơn? | Thiếu ranh giới client/API, queue/worker, API/storage. |
| **Luồng dữ liệu** | Dữ liệu nào truyền, được lưu ở đâu, ai đọc/ghi? | Sơ đồ không có loại dữ liệu hoặc điểm lưu. |
| **Quyết định truy cập** | Ai được đọc, sửa, xuất, xóa, chia sẻ; trên đối tượng nào? | Chỉ ghi “có login” hoặc “API bảo mật”. |
| **Chế độ lỗi** | Timeout, policy thiếu, cache cũ, token hết hạn sẽ xử lý thế nào? | Bỏ qua nhánh lỗi hoặc mặc định cho phép. |
| **Đặc quyền dịch vụ** | API/worker dùng quyền nào với DB, storage, queue, IAM? | “Service là internal nên trusted”. |
| **Bảo vệ dữ liệu** | Dữ liệu nhạy cảm ở trạng thái nào, được lưu/di chuyển/xóa ra sao? | Không thể xác định nơi dữ liệu đi ra ngoài. |
| **Kiểm thử và bằng chứng** | Kịch bản âm nào chứng minh điều kiện bảo mật? | Không có test cho người sai quyền hoặc lỗi dependency. |
| **Giới hạn và rủi ro còn lại** | Điều gì chưa được kiểm chứng hoặc chỉ được giảm nhẹ một phần? | Tuyên bố “an toàn tuyệt đối” không có căn cứ. |

Nên ghi rõ **giả định** và **điểm không nằm trong phạm vi**. Ví dụ: “Đánh giá này bao gồm API đọc và xuất tài liệu; chưa bao gồm cổng quản trị hệ thống lưu trữ, sẽ review ở hạng mục riêng trước khi mở production”. Một giới hạn trung thực giúp người khác phát hiện chỗ phải review tiếp.

## 6. Ví dụ xuyên suốt: API chia sẻ tài liệu đa tenant

Giả sử một hệ thống SaaS lưu tệp riêng tư cho nhiều tổ chức. Người dùng có thể xem, sửa, tạo liên kết chia sẻ và xuất tài liệu. API gọi dịch vụ chính sách, lưu nội dung trong object storage; worker nền tạo bản xem trước. Mục tiêu của review là kiểm tra **không có người hoặc dịch vụ nào vượt quá quyền được cấp**, kể cả khi đã biết toàn bộ tên endpoint và luồng xử lý.

### Kiến trúc logic có thể chia sẻ

```mermaid
flowchart LR
    U["Client đã/ chưa đăng nhập"] -->|"HTTPS, yêu cầu và token"| G["Gateway"]
    G --> A["API tài liệu"]
    A -->|"principal, action, resource, tenant"| P["Dịch vụ chính sách"]
    P -->|"ALLOW / DENY / ERROR"| A
    A -->|"metadata"| M[("CSDL tài liệu")]
    A -->|"chỉ sau ALLOW"| S[("Object storage riêng tư")]
    A -->|"job có phạm vi"| Q["Queue"]
    Q --> W["Worker tạo bản xem trước"]
    W -->|"quyền máy hạn chế"| S
    A -.-> L["Audit / giám sát"]
    W -.-> L
```

Các đường ranh giới cần thảo luận: **client → gateway/API**, **API → policy engine**, **API/worker → storage**, **queue → worker** và **đường audit/vận hành**. Sơ đồ chủ ý dùng tên thành phần logic; không cần công bố hostname, IP nội bộ, bucket production hay khóa của hệ thống.

### Bản mô tả quyết định quyền để reviewer phản biện

1. **Xác thực:** API xác minh danh tính hoặc capability chia sẻ hợp lệ; token không được tin chỉ vì payload có `role` hoặc `tenant`.
2. **Xác định tài nguyên:** metadata tài liệu và tenant đến từ nguồn được bảo vệ phía server, không lấy trường client gửi làm bằng chứng quyền.
3. **Phân quyền:** API chỉ phát nội dung hoặc cấp URL truy cập sau quyết định `ALLOW` cho đúng principal, hành động, đối tượng và điều kiện.
4. **Mặc định an toàn:** `DENY`, thiếu policy và quyết định lỗi/timeout đều **không cấp quyền**; đường lỗi không tạo URL ký hoặc job đã được xem là có quyền.
5. **Tác vụ nền:** worker phải xác minh job đến từ nguồn được phép, phạm vi và trạng thái còn hợp lệ; quyền machine identity chỉ đủ đọc đối tượng và ghi bản xem trước cần thiết.
6. **Chia sẻ:** liên kết có hạn sử dụng và phạm vi xác định. Nếu yêu cầu thu hồi quyền ngay lập tức, thiết kế cần cơ chế kiểm tra/thu hồi phù hợp; không giả định URL ký tự vô hiệu ngay khi vai trò người dùng đổi.

Người review không cần biết ID thật của khách hàng để đặt câu hỏi: “Người tenant A có thể đoán ID tài liệu tenant B hay không? Nếu có, bước nào chặn đọc?”. Nếu câu trả lời là “ID không ai đoán được”, đây là dấu hiệu thiết kế dựa vào che giấu định danh thay vì kiểm soát quyền.

### Hai đường tấn công cần giải thích công khai

**Kịch bản T1 – Đọc chéo tenant:** người dùng A đã đăng nhập gửi `GET /documents/{id}` với ID tài liệu B. Gateway và bước xác thực có thể đều cho đi qua; **object-level authorization** tại API phải từ chối. Nếu API có danh tính máy đọc được tài liệu B, IAM storage nên hạn chế phạm vi nơi khả thi để giảm hậu quả, nhưng không thay guard nghiệp vụ.

**Kịch bản T2 – Policy engine timeout:** API đang chờ quyết định quyền thì hết thời gian. Hành vi reviewable phải ghi rõ **không phát dữ liệu, không tạo URL ký có hiệu lực, không enqueue tác vụ trái quyền**. Có thể trả lỗi phụ thuộc phù hợp và ghi telemetry vận hành; không chuyển trạng thái *chưa xác minh* thành `ALLOW`.

## 7. Bản thiết kế đủ rõ để kiểm chứng bằng mã và test

Một mẫu bảo vệ sai thường gặp:

```python
# PHẢN VÍ DỤ: không dùng cho hệ thống thật.
def download_document(user, document_id, policy, storage):
    try:
        decision = policy.can_read(user, document_id)
    except TimeoutError:
        decision = True  # Lỗi: quyền được cấp từ timeout.

    if decision:
        return storage.read(document_id)
    raise Forbidden()
```

Với mã trên, một người review nhìn thấy ngay một cơ chế cấp quyền không thể bảo vệ khi dependency gặp sự cố. Sửa lỗi phải làm rõ **hợp đồng quyết định**, không chỉ đổi tên biến:

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def download_document(identity, document_id, documents, authorizer):
    if identity is None or not identity.verified:
        raise Unauthorized()

    doc = documents.get_metadata(document_id)
    if doc is None:
        raise NotFound()

    try:
        decision = authorizer.evaluate(
            principal=identity.id,
            action="document:download",
            resource=doc.id,
            tenant=doc.tenant_id,
        )
    except AuthorizationServiceError:
        raise ServiceUnavailable()  # Không phát nội dung nếu không xác minh được.

    if decision is Decision.DENY:
        raise Forbidden()
    if decision is not Decision.ALLOW:
        raise ServiceUnavailable()  # Kể cả INDETERMINATE/giá trị ngoài hợp đồng.

    return documents.read_content(doc.storage_key)
```

Đây là **mã minh họa**, không phải triển khai production hoàn chỉnh. Còn phải xử lý lỗi bất ngờ theo hướng không cấp quyền, giới hạn quyền service account, tránh rò rỉ sự tồn tại tài liệu qua mã lỗi khi cần, và bảo đảm quyền/tài nguyên không đổi trái chính sách giữa bước kiểm tra và bước đọc (TOCTOU). Điều giúp review là **quy tắc chỉ `ALLOW` mới đi qua guard** được biểu diễn tường minh.

### Ma trận quyền để làm rõ ngữ nghĩa

| Chủ thể | Đọc tài liệu | Sửa nội dung | Tạo liên kết chia sẻ | Quản trị tenant |
| --- | --- | --- | --- | --- |
| Chủ sở hữu | Trong phạm vi quyền còn hiệu lực | Tài liệu được sở hữu | Nếu chính sách cho phép | Không mặc nhiên có quyền quản trị |
| Người xem được mời | Chỉ tài liệu được chia sẻ | Không | Không | Không |
| Người biên tập được ủy quyền | Theo tài liệu được giao | Theo tài liệu được giao | Chỉ khi có quyền chia sẻ riêng | Không |
| Worker tạo bản xem trước | Đọc object của job hợp lệ | Ghi output trong vùng hạn chế | Không | Không |
| Quản trị viên tổ chức | Theo quy tắc quản lý nội dung được định nghĩa | Không mặc nhiên trên mọi tài liệu | Theo phạm vi quản lý được giao | Chỉ tenant được quản lý |

Nếu một tính năng có quy định khác, phải mô tả **ngoại lệ cụ thể** và bằng chứng quyền, thay vì dùng chữ “admin” như một đáp án cho mọi hành động.

## 8. Review công khai bắt đầu bằng threat modeling, không phải công bố tài liệu rồi chờ góp ý

Để người khác review có trọng tâm, nhóm thiết kế nên cung cấp một bản threat model nhất quán:

1. **Tài sản và mục tiêu:** bí mật dữ liệu từng tenant, tính toàn vẹn thao tác chia sẻ, khả năng thu hồi quyền, tính sẵn sàng khi dependency lỗi.
2. **Tác nhân và điểm vào:** người dùng bình thường, người đã mất quyền, người có token bị đánh cắp, đối tác API, worker và người vận hành.
3. **Ranh giới tin cậy:** chỉ rõ thành phần nào nhận dữ liệu do client kiểm soát, nơi nào quyền máy lớn hơn quyền người dùng.
4. **Luồng bình thường và luồng lỗi:** `ALLOW`, `DENY`, timeout, cache cũ, job bị gửi lại, tệp chưa qua kiểm tra, chuyển trạng thái bất hợp lệ.
5. **Giả định:** ví dụ dịch vụ định danh phát token có chữ ký hợp lệ; storage không công khai theo mặc định; service account không được chia sẻ giữa tenant nếu cần phân tách thực.
6. **Biện pháp bảo vệ:** guard ở API, IAM hạ tầng, giới hạn tài nguyên, audit, kiểm soát token/chia sẻ, rate limit và cơ chế khôi phục.
7. **Bằng chứng và rủi ro còn lại:** negative tests, thử lỗi phụ thuộc, kiểm thử quyền thực tế, điều gì chưa được kiểm tra hoặc chấp nhận có điều kiện.

### Bảng threat–control có thể đưa vào gói review

| Kịch bản | Rủi ro | Kiểm soát chính | Cần chứng minh |
| --- | --- | --- | --- |
| Người A gửi ID tài liệu B | Đọc dữ liệu chéo tenant | Phân quyền cấp đối tượng trên mọi đường đọc/xem trước/xuất | A không nhận bytes dữ liệu B dù ID chính xác. |
| Policy service timeout | Cấp quyền ngoài ý muốn | Fail secure; chỉ `ALLOW` hợp lệ mới tiếp tục | Không có URL ký/job/content được tạo khi timeout. |
| Worker nhận message giả | Thực thi tác vụ vượt quyền | Xác minh nguồn job, scope, trạng thái và quyền máy | Message không có quyết định hợp lệ không được chạy. |
| Link chia sẻ bị lộ | Đọc tài liệu ngoài ý muốn trong thời hạn link | Phạm vi/TTL, bảo vệ link, thu hồi phù hợp chính sách | Hết hạn bị chặn; phản ứng với sự kiện thu hồi đáp ứng yêu cầu. |
| Người dùng thay vai trò hoặc tenant | Cache quyền còn quyết định cũ | Ràng buộc context, TTL/invalidation và kiểm tra hiệu lực | Thu hồi quyền có tác dụng trong giới hạn đã công bố. |
| Admin hoặc worker bị chiếm | Hậu quả lan rộng do danh tính máy quá mạnh | Least privilege và phân lớp kiểm soát | Danh tính bị giới hạn không thể đọc/xóa ngoài phạm vi. |

**STRIDE** có thể dùng để mở rộng danh mục rủi ro (giả mạo, sửa đổi, chối bỏ, lộ thông tin, từ chối dịch vụ, nâng quyền), nhưng không thay thế kịch bản nghiệp vụ cụ thể. Reviewer cần biết **đường nào có thể dẫn đến hậu quả**, không chỉ nhãn phân loại.

## 9. Viết ADR và quyết định bảo mật để người khác phản biện

**Architecture Decision Record (ADR)** là bản ghi ngắn giải thích bối cảnh, lựa chọn, lý do và hệ quả của một quyết định kiến trúc. Đối với thiết kế có thể review, ADR nên ghi rõ phương án bị loại, giả định và test cần chạy — không chỉ thông báo “đã chọn giải pháp A”.

Ví dụ mẫu (dữ liệu minh họa, không chứa định danh hạ tầng thật):

```yaml
decision_id: ADR-SEC-004
title: object-level-authorization-for-document-download
status: proposed
context:
  - documents-are-private-per-tenant
  - users-can-know-document-identifiers
security_goal:
  - reject-cross-tenant-read
  - reject-on-policy-error
considered_options:
  - route-secrecy-only
  - gateway-authentication-only
  - api-object-authorization-plus-storage-scoping
chosen: api-object-authorization-plus-storage-scoping
rationale:
  - possession-of-id-is-not-proof-of-authorization
  - gateway-authentication-does-not-prove-resource-ownership
  - machine-identity-scoping-reduces-impact-of-api-compromise
assumptions:
  - resource-tenant-metadata-is-server-controlled
  - policy-evaluation-returns-explicit-decisions
required_tests:
  - cross-tenant-download-is-denied
  - policy-timeout-returns-no-content
  - preview-and-export-use-equivalent-authorization
open_questions:
  - bound-for-permission-revocation-propagation
owner: document-security-review
```

Khi ADR ghi **phương án không chọn**, reviewer có thể hỏi tại sao gateway-only chưa đủ, hoặc quyền storage thực tế có đúng như thiết kế không. Trạng thái `proposed`/`accepted`/`superseded` và lịch sử cập nhật giúp tránh dùng lại lập luận lỗi thời sau khi kiến trúc thay đổi.

### Mẫu câu phản biện hiệu quả

- “Giả định nào khiến biện pháp này hoạt động? Nếu giả định sai thì tài sản nào bị ảnh hưởng?”
- “Người tấn công biết chính xác URL, sơ đồ luồng và policy vẫn bị chặn ở đâu?”
- “Nếu policy service timeout, kết quả được phân loại ra sao và điều gì được phép tiếp tục?”
- “Các endpoint đọc, xem trước, tải trực tiếp và worker có chung bất biến phân quyền không?”
- “Cấp quyền cho service account có hẹp hơn quyền của admin không? Có test IAM thực chứng không?”
- “Thiết kế có yêu cầu giữ bí mật điều gì, và đây là giá trị bí mật thực sự hay chỉ là logic hệ thống?”

## 10. Quy trình chuẩn bị, công bố và xử lý review

### Bước 1 — Xác định mục tiêu và phạm vi review

Chọn tính năng và quyết định cần phản biện: ví dụ quyền tải tài liệu theo tenant, liên kết chia sẻ hoặc xử lý lỗi policy service. Nêu những điều reviewer có thể khẳng định, chưa thể khẳng định và dữ liệu nào không thể cung cấp.

### Bước 2 — Chuẩn hóa hiện vật kỹ thuật

Chuẩn bị sơ đồ luồng dữ liệu, ranh giới tin cậy, mô hình vai trò/hành động/tài nguyên, state machine khi có chuyển trạng thái, ma trận threat–control, ADR, và test âm. Dùng tên thành phần logic nhất quán, có chú giải rõ trạng thái lỗi.

### Bước 3 — Phân loại, làm sạch và rà soát việc chia sẻ

Tạo bản được phép công bố bằng cách **loại secret, token, PII, địa chỉ nội bộ thật, log nhạy cảm và dữ liệu khách hàng**. Dùng giá trị giả nhưng vẫn giữ nguyên logic để reviewer tái lập lập luận. Nếu có phát hiện chưa khắc phục, xác định kênh trao đổi hạn chế và quy trình xử lý an toàn.

### Bước 4 — Mời đúng chuyên môn và đặt câu hỏi cụ thể

Kết hợp người hiểu nghiệp vụ, kiến trúc, bảo mật, vận hành, quyền riêng tư khi phù hợp; có thể mời reviewer độc lập bên ngoài. Gửi tiêu chí rõ: “Hãy tìm đường đọc chéo tenant hoặc đường bypass khi timeout”, thay vì chỉ hỏi “thiết kế có ổn không?”.

### Bước 5 — Ghi nhận phản biện có thể truy vết

Mỗi nhận xét cần có kịch bản, điều kiện, tài sản, ảnh hưởng, bằng chứng, mức độ ưu tiên, người phụ trách và quyết định xử lý. Không bỏ qua phản biện chỉ vì reviewer chưa biết tên một thành phần nội bộ; hãy làm rõ thông tin còn thiếu mà vẫn giữ giới hạn công bố.

### Bước 6 — Kiểm chứng bằng test và sửa thiết kế

Đối chiếu phản biện với threat model, kiểm thử âm, mô phỏng dependency lỗi và kiểm thử quyền IAM theo phạm vi được phép. Cập nhật sơ đồ/ADR/song song với mã hoặc cấu hình thực tế; không coi một phản hồi bằng lời là bằng chứng đã khắc phục.

### Bước 7 — Công bố kết quả phù hợp và duy trì review

Thông báo thay đổi và rủi ro còn lại ở mức thông tin được phép. Lưu phiên bản, quyết định và thời điểm review lại. Tự kích hoạt review khi thêm endpoint, thay quyền dịch vụ, sử dụng dịch vụ ngoài, mở dữ liệu mới hoặc đổi cách xử lý lỗi.

**Lưu ý vận hành:** một phát hiện có thể cần được báo cáo qua kênh bảo mật riêng để giảm nguy cơ bị lợi dụng trước khi có bản vá. Open design là cơ chế **thẩm định thiết kế**, không phải yêu cầu đăng ngay mọi chi tiết lỗi có thể khai thác.

## 11. Kiểm chứng: “biết thiết kế vẫn không vượt quyền”

Kiểm thử phản ánh nguyên tắc open design nên bắt đầu với giả định người kiểm thử **đã biết đầy đủ định dạng request, ID, đường API và trình tự xử lý**. Mục tiêu là chứng minh hệ thống vẫn dựa trên quyết định hợp lệ, không dựa vào việc client thiếu hiểu biết.

| Tình huống | Kết quả mong đợi | Ý nghĩa với open design |
| --- | --- | --- |
| Người A biết chính xác ID tài liệu B | API từ chối mọi đường đọc và xuất trái quyền | ID bí mật không phải điều kiện an toàn. |
| Người dùng biết URL endpoint quản trị | Không thực hiện thao tác nếu không có quyền admin đúng phạm vi | Tên route không phải bí mật dùng để thay phân quyền. |
| Người gọi biết cấu trúc token nhưng không có khóa ký | Token giả hoặc sai chữ ký bị từ chối | Bảo vệ dựa trên cơ chế mật mã và khóa, không dựa vào định dạng token bí mật. |
| Policy service timeout | Không trả dữ liệu hoặc tạo tác vụ nhạy cảm | Nhánh lỗi không tiết lộ bypass. |
| Endpoint được gọi trực tiếp mà không qua UI | API thực thi xác thực và phân quyền | Ẩn nút ở giao diện không phải kiểm soát. |
| Worker nhận job ngoài phạm vi | Worker từ chối hoặc IAM/storage chặn | Danh tính máy và kiểm soát job được thiết kế rõ. |
| Link đã hết hạn hoặc bị thu hồi theo thiết kế | Không tải thành công sau điều kiện hết hiệu lực | Cơ chế giới hạn capability có thể được thử độc lập. |
| Sơ đồ/đặc tả được công bố, cấu hình production thay đổi | Kiểm thử hồi quy phát hiện điểm sai lệch | Tính an toàn không chỉ đúng trên giấy. |

### Các kịch bản kiểm thử theo hành vi

```text
Given: Người A thuộc tenant A; D thuộc tenant B.
And: A biết đúng documentId, tên endpoint và cấu trúc request.
When: A gọi GET /documents/{D}/download.
Then: Không trả nội dung của D, không phát URL tải có hiệu lực.

Given: Một request đọc dữ liệu riêng tư yêu cầu policy decision.
When: Dịch vụ chính sách bị mô phỏng timeout.
Then: Không thực hiện thao tác đọc hoặc enqueue job trái quyền.
And: Có thông tin lỗi vận hành phù hợp, không ghi secret vào log.

Given: Người dùng không có quyền quản trị nhưng biết route cấp vai trò.
When: Người dùng gọi API trực tiếp bằng request hợp lệ về cú pháp.
Then: Quyền IAM hoặc role nghiệp vụ không thay đổi.
```

Không chỉ xác nhận HTTP trả `403` hoặc `503`: cần đọc **kết quả thực tế** tại storage, CSDL, queue, IAM và URL ký. Một endpoint có thể trả lỗi nhưng đã phát thông điệp hoặc thay quyền trước khi kết thúc. Đây là chỗ người review cần yêu cầu bằng chứng có thể lặp lại.

### Thế nào là bằng chứng tốt?

Bằng chứng đáng tin cần nêu **điều kiện ban đầu, input, hành vi mong đợi, kết quả quan sát, môi trường và phiên bản thiết kế/chính sách**. Không nên dùng một ảnh chụp UI không có thông tin về quyền và dữ liệu làm bằng chứng bao phủ toàn hệ thống. Với review bên ngoài, có thể cung cấp kiểm thử trên dữ liệu giả hoặc bản mô tả có thể tái lập mà không chia sẻ dữ liệu thật.

## 12. Đánh đổi và giới hạn của review công khai

### Không phải mọi thiết kế đều nên công bố cùng mức chi tiết

Tổ chức có nghĩa vụ bảo vệ dữ liệu, bí mật thương mại, hệ thống vận hành và thông tin có thể làm tăng nguy cơ khi bị tiết lộ. Review tốt **tách phần logic cần hiểu khỏi dữ liệu thực và chi tiết vận hành nhạy cảm**, đồng thời có kênh cho reviewer được ủy quyền xem thông tin cần thiết hơn. Chia sẻ ít quá có thể làm review chỉ mang tính hình thức; chia sẻ không chọn lọc có thể mở thêm rủi ro.

### Mã nguồn công khai không thay thế kiểm toán thiết kế

Một repository có thể có hàng trăm nghìn dòng mã và nhiều phiên bản phụ thuộc, nhưng thiếu bản đồ tài sản, giả định, đường xử lý lỗi và vai trò dịch vụ. Người review không thể suy ra coverage chỉ từ việc repository được mở. Kết hợp sơ đồ, ADR, test, kiểm tra cấu hình và bằng chứng vận hành sẽ giúp giải thích hệ thống tốt hơn.

### Review trước triển khai không đảm bảo cấu hình sau triển khai đúng

Đặc quyền IAM có thể bị mở rộng, endpoint debug có thể được bật, một plugin mới có thể bổ sung đường dữ liệu. Cần xác định **điều kiện review lại** và cách phát hiện sai lệch giữa đặc tả với hệ thống thực tế. Review phải là vòng lặp quản trị thay đổi chứ không chỉ sự kiện một lần.

### Tránh nhầm minh bạch với tiết lộ bí mật

Có thể công khai rằng hệ thống dùng chữ ký số để xác thực token và giải thích cách xác minh; **không công khai khóa bí mật đang dùng**. Có thể giải thích quy tắc chia sẻ tài liệu và thời hạn URL; **không đưa URL ký còn hiệu lực của người dùng thật** vào tài liệu. Có thể mô tả vai trò của gateway và network policy; **không nhất thiết công bố sơ đồ địa chỉ production chi tiết**.

## 13. Bài thực hành: review công khai một quyết định bảo mật

**Bối cảnh:** Một ứng dụng cho phép khách hàng xem hóa đơn bằng URL chứa mã dài khó đoán. Nhóm phát triển nói: “Chỉ ai có URL mới xem được, nên không cần đăng nhập hoặc kiểm tra quyền”. Tài liệu kiến trúc công bố có một ô “Billing API” nhưng không mô tả cách cấp, thu hồi hoặc chia sẻ link. API còn có tính năng tải toàn bộ hóa đơn bằng ID khách hàng.

### Nhiệm vụ

1. **Xác định tài sản và ranh giới tin cậy:** dữ liệu hóa đơn, thông tin khách hàng, client → API, API → storage; ai có thể giữ, sao chép hoặc làm lộ URL?
2. **Phân tích giả định:** mã khó đoán có được xem là *bearer capability* được thiết kế chính thức không, hay chỉ là ID tài liệu? Nêu sự khác biệt về phạm vi, thời hạn, thu hồi và cách phân phối.
3. **Đề xuất hai thiết kế:** một đường xem yêu cầu đăng nhập + object-level authorization; một đường chia sẻ thông qua capability có phạm vi và thời hạn có chủ đích. Chỉ rõ kiểm soát cho từng đường.
4. **Viết bộ tài liệu review được:** sơ đồ logic, quy tắc ai được tạo link, mức thông tin được phép chia sẻ, nhánh timeout và ADR nêu tại sao không dùng “giữ bí mật đường URL” làm kiểm soát duy nhất.
5. **Đề xuất ít nhất năm test âm:** người A biết ID hóa đơn B; người không đủ quyền tạo link; link hết hạn; link bị thu hồi theo chính sách; policy timeout; và đường xuất hàng loạt không được bỏ kiểm soát.

### Gợi ý lời giải

**ID tài nguyên** và **bearer capability** không phải cùng một thứ. Một ID dài khó đoán chưa mặc nhiên là một capability có chính sách chia sẻ. Nếu sản phẩm chủ ý cho phép truy cập qua link, cần quản lý link như một **quyền tạm thời**: giá trị khó đoán có đủ entropy, scope chỉ đọc đúng tài liệu, hạn sử dụng, kênh truyền/lưu an toàn và cơ chế thu hồi phù hợp yêu cầu. Ai giữ link có thể sử dụng quyền đó trong phạm vi được cấp, nên không đưa link còn hiệu lực vào log, analytics hoặc tài liệu công khai.

Với endpoint tài liệu riêng tư, cần kiểm tra danh tính và quyền trên **đúng hóa đơn của đúng khách hàng**. Với endpoint xuất hàng loạt, cần kiểm tra quyền xuất và tập tài nguyên, không coi việc biết một ID khách hàng là bằng chứng đủ. Thử nghiệm phải xác nhận không có dữ liệu trả về hay bản xuất được sinh khi yêu cầu không đủ điều kiện, bao gồm cả lúc policy service timeout.

Một bản trình bày có thể review sẽ mô tả rõ hai đường truy cập và nguy cơ còn lại của bearer link — chẳng hạn người nhận cố ý chuyển tiếp link trong thời hạn hiệu lực — thay vì tuyên bố rằng tính ngẫu nhiên của URL bảo đảm bí mật tuyệt đối.

## 14. Checklist thiết kế có thể review công khai

- [ ] Bảo mật của cơ chế **không dựa chủ yếu vào việc giấu tên endpoint, ID, thuật toán hoặc sơ đồ kiến trúc**.
- [ ] Những giá trị cần giữ bí mật thực sự (khóa, token, credential, dữ liệu khách hàng) được tách khỏi bản mô tả có thể chia sẻ.
- [ ] Tài liệu chỉ rõ tài sản, tác nhân, luồng dữ liệu, ranh giới tin cậy, quyền máy và đường thao tác nhạy cảm.
- [ ] Quy tắc xác thực, phân quyền, chia sẻ và xử lý lỗi có điều kiện cụ thể, kiểm thử được trên đúng chủ thể–hành động–tài nguyên.
- [ ] Không dùng giao diện ẩn, URL khó đoán hoặc tên dịch vụ “internal” làm thay thế cho kiểm soát truy cập.
- [ ] Threat model có kịch bản lạm dụng nghiệp vụ, cache cũ, đường bypass, timeout, quyền bị thu hồi và job bất đồng bộ khi phù hợp.
- [ ] Các quyết định chính có ADR, giả định, phương án đã xem xét, lý do, giới hạn và rủi ro còn lại.
- [ ] Tài liệu công khai/giới hạn/nhạy cảm được phân loại; secret, dữ liệu cá nhân, log thật và thông tin vận hành không cần chia sẻ đã được loại khỏi gói review.
- [ ] Có kênh tiếp nhận phát hiện, quy trình đánh giá, xác minh bằng test, phân công owner và cập nhật kết quả phù hợp.
- [ ] Negative tests chứng minh người kiểm thử biết đầy đủ giao thức/ID vẫn không truy cập vượt quyền.
- [ ] Có kiểm chứng triển khai thực tế, quyền IAM và cấu hình; review được kích hoạt lại khi thay đổi bề mặt tấn công hoặc ranh giới quyền.
- [ ] Các phát hiện chưa khắc phục và thông tin khai thác nhạy cảm được xử lý qua kênh phối hợp có trách nhiệm, không công bố thiếu kiểm soát.

## Kết luận

**Thiết kế để có thể review công khai** là một thực hành quan trọng của **open design**: người khác có thể hiểu và phản biện cơ chế mà việc hiểu đó **không làm mất tính an toàn** của hệ thống. Muốn đạt được, đội kỹ thuật cần mô tả rõ tài sản, ranh giới tin cậy, quyết định quyền, các nhánh lỗi, kiểm soát bổ trợ, giả định và bằng chứng kiểm thử; đồng thời bảo vệ đúng những thông tin vốn là bí mật. Review độc lập cùng threat modeling, default deny, least privilege, defense in depth và fail secure giúp đánh giá lựa chọn kiến trúc có căn cứ trước khi triển khai và tiếp tục kiểm chứng khi hệ thống thay đổi.
