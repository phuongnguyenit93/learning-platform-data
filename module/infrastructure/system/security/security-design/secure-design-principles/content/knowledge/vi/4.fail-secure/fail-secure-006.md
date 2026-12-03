# Xử lý lỗi dependency bên ngoài

> **Chương:** Fail secure  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Phạm vi:** Thiết kế xử lý sự cố ở các dịch vụ, API, hệ thống và nhà cung cấp mà ứng dụng phụ thuộc, sao cho nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn tiếp tục được bảo đảm. Trọng tâm là nhận diện ranh giới tin cậy, giảm bề mặt tấn công và đánh giá phương án kiến trúc trước khi triển khai.

## 1. Dependency bên ngoài là gì và vì sao lỗi của nó nguy hiểm?

**Dependency bên ngoài** là thành phần nằm ngoài phạm vi điều khiển trực tiếp của một dịch vụ nhưng được dịch vụ đó gọi đến hoặc nhận dữ liệu từ nó. Đó có thể là dịch vụ do nhóm khác quản lý, một API SaaS, hệ thống nhận dạng tập trung, kho khóa, hệ thống thanh toán, nhà cung cấp gửi email, dịch vụ quét tệp hay hạ tầng lưu trữ. “Bên ngoài” ở đây là **bên ngoài ranh giới sở hữu, triển khai hoặc độ tin cậy của thành phần đang xét**; nó không nhất thiết nằm ngoài mạng nội bộ hoặc ngoài tổ chức.

Ví dụ, một API tải tài liệu có thể phụ thuộc vào:

- **Identity provider (IdP)** để xác minh một số thông tin danh tính, phiên đăng nhập hoặc khóa xác thực.
- **Policy decision point (PDP)** để quyết định người dùng có quyền với tài liệu hay không.
- **Key management service (KMS)** để cấp quyền sử dụng khóa giải mã.
- **Object storage** để đọc nội dung và metadata.
- **Audit sink** để ghi những sự kiện bắt buộc phục vụ điều tra.

Nếu một dependency bị lỗi, ứng dụng không chỉ đối mặt với việc chậm hoặc không trả lời. Một thiết kế thiếu kiểm soát có thể **biến “không kiểm chứng được” thành “được cho phép”**, sử dụng dữ liệu cũ không còn hợp lệ, phát hành dữ liệu chưa kiểm tra hoặc ghi sai kết quả giao dịch. Những tình huống này phá vỡ các bảo đảm bảo mật ngay cả khi ứng dụng không bị khai thác trực tiếp.

**Mục tiêu học tập:** Sau bài này, người học có thể:

1. Xác định ranh giới tin cậy, tài sản và bất biến bảo mật có liên quan đến mỗi dependency.
2. Phân loại lỗi timeout, phản hồi không hợp lệ, lỗi một phần, kết quả không xác định, quá tải và thay đổi hành vi của nhà cung cấp.
3. Chọn trạng thái khi lỗi theo từng chức năng, phân biệt `deny`, `error`, `unknown`, `pending` và `success`.
4. Thiết kế timeout, retry, circuit breaker, bulkhead, cache, hàng đợi và phục hồi mà không tạo đường đi vòng qua kiểm soát.
5. Ghi nhận quyết định kiến trúc, đánh đổi về khả dụng và bộ tiêu chí kiểm chứng trước triển khai.

## 2. Bắt đầu từ tài sản và bất biến bảo mật

Không nên chọn giải pháp phục hồi chỉ bằng câu hỏi “khi dependency lỗi, API trả mã gì?”. Trước hết cần xác định **điều không được phép xảy ra**.

| Phụ thuộc | Tài sản hoặc hành động được bảo vệ | Bất biến cần giữ khi phụ thuộc lỗi |
|---|---|---|
| Dịch vụ phân quyền | Hồ sơ và tài liệu riêng tư | Không tiết lộ dữ liệu nếu chưa có quyết định cho phép hợp lệ theo chủ thể, hành động, tài nguyên và ngữ cảnh. |
| IdP/nguồn khóa xác thực | Danh tính người gọi | Không nhận danh tính từ token không kiểm chứng được hoặc bằng chứng hết hạn/không đúng phạm vi. |
| KMS | Dữ liệu mã hóa, khóa và quyền giải mã | Không dùng khóa dự phòng không được phê duyệt, không lưu bản rõ vì không lấy được khóa. |
| Dịch vụ quét tệp | Kho tệp được phép chia sẻ | Tệp chưa đạt điều kiện kiểm tra không được chuyển sang trạng thái phát hành. |
| Cổng thanh toán | Tiền và trạng thái giao dịch | Không khẳng định đã thanh toán hoặc cấp quyền lợi khi kết quả giao dịch còn chưa xác định. |
| Kho lưu trữ bên ngoài | Tài liệu và metadata | Không trả dữ liệu của tài khoản khác hoặc coi bản ghi chưa xác thực là bản ghi hợp lệ. |
| Nền tảng kiểm toán | Bằng chứng các hành động nhạy cảm | Không tuyên bố hoàn tất một thao tác có yêu cầu ghi kiểm toán bắt buộc nếu không thỏa điều kiện lưu vết đã định. |

**Fail secure** không luôn đồng nghĩa “dừng toàn bộ chức năng”. Khi dịch vụ gợi ý sản phẩm lỗi, có thể ẩn gợi ý và tiếp tục xử lý phần nghiệp vụ khác. Khi dịch vụ phân quyền lỗi, không thể lấy sự thuận tiện làm lý do mở quyền truy cập hồ sơ. Khi ứng dụng liên quan đến an toàn con người, trạng thái phù hợp còn phải tính đến nguy cơ vật lý và yêu cầu pháp lý; không áp dụng máy móc quy tắc khóa mọi thứ.

Để xác định trạng thái an toàn, ghi rõ bốn câu hỏi:

1. **Ai** thực hiện thao tác và thành phần nào có quyền quyết định?
2. **Tài sản nào** bị ảnh hưởng nếu kết quả phụ thuộc sai, thiếu hoặc chậm?
3. **Thông tin nào là bằng chứng** cho phép thao tác tiếp tục?
4. **Trạng thái nào** giữ được bất biến khi không có đủ bằng chứng?

Ví dụ với truy cập hồ sơ: “token đã được xác thực” chỉ chứng minh một phần danh tính, không đương nhiên chứng minh quyền xem hồ sơ X. Nếu PDP không phản hồi, không được tự suy ra `ALLOW` chỉ vì đã có danh tính hợp lệ.

## 3. Ranh giới tin cậy không biến mất khi gọi dịch vụ đã ký hợp đồng

Gọi API của một đối tác hoặc một dịch vụ nội bộ không tự làm cho kết quả từ API đó đáng tin tuyệt đối. Mỗi lần dữ liệu vượt qua ranh giới mạng, quyền hoặc phạm vi sở hữu, hệ thống phải xét:

- **Xác thực đối tác và kênh truyền:** kết nối có được xác minh bằng TLS/chứng chỉ, cơ chế xác thực phù hợp và cấu hình tin cậy đúng không?
- **Phạm vi danh tính:** credential gửi đi có quyền tối thiểu cho đúng API, thao tác và tenant không?
- **Xác thực dữ liệu đầu vào:** phản hồi có đúng schema, nguồn, đối tượng, mã trạng thái, kích thước, thời hạn và ràng buộc nghiệp vụ không?
- **Tính mới và chống phát lại:** webhook, callback hoặc quyết định nhạy cảm có chữ ký, mã sự kiện, timestamp/nonce hay cơ chế chống xử lý trùng phù hợp không?
- **Ranh giới lỗi:** timeout, lỗi DNS, TLS handshake, `429`, `5xx`, phản hồi thiếu trường và kết quả nghiệp vụ `DENY` có bị nhầm lẫn với nhau không?
- **Đường dự phòng:** cache, backup endpoint, hệ thống khu vực khác hoặc thao tác thủ công có giữ được chính sách bảo mật ban đầu không?

Trong thiết kế, không nên lưu toàn bộ khóa quản trị của nhà cung cấp vào một dịch vụ chỉ cần đọc một loại dữ liệu. Nếu dependency có thể gửi URL, redirect hoặc đường dẫn cho ứng dụng gọi tiếp, cần ràng buộc đích được phép để không biến một tích hợp bên ngoài thành đường gọi tới hệ thống nội bộ không được cấp phép.

## 4. Phân loại lỗi trước khi chọn cách xử lý

Các lỗi có vẻ giống nhau ở phía giao diện nhưng đòi hỏi hành vi hệ thống khác nhau.

| Loại lỗi | Ví dụ | Điều biết chắc | Phản ứng thiết kế cần xem xét |
|---|---|---|---|
| **Kết quả từ chối hợp lệ** | PDP trả `DENY` được xác thực, đúng ngữ cảnh | Chính sách không cho phép | Từ chối; không retry chỉ để tìm `ALLOW`. |
| **Timeout, mất kết nối** | Gọi API hết thời gian chờ, TCP bị ngắt | Chưa biết tác vụ ở phía bên kia đã diễn ra chưa | Đánh dấu `ERROR/UNKNOWN`; chỉ retry an toàn khi có idempotency hoặc cách đối soát. |
| **Phản hồi sai định dạng/thiếu dữ liệu** | Không có `decision`, thiếu `resourceId`, kiểu dữ liệu sai | Không có bằng chứng hợp lệ | Từ chối hành động được bảo vệ; log lỗi hợp lý và điều tra thay đổi hợp đồng API. |
| **Không xác thực được kết quả** | Callback sai chữ ký, chứng chỉ không khớp | Không chứng minh được nguồn và tính toàn vẹn | Không chấp nhận trạng thái mới; không bỏ qua kiểm tra chữ ký để phục hồi nhanh. |
| **Bị giới hạn tải** | `429 Too Many Requests` | Nhà cung cấp chưa xử lý được tải theo giới hạn hiện tại | Thực hiện backoff, tôn trọng `Retry-After` nếu hợp lệ, giới hạn đồng thời, không nới quyền. |
| **Lỗi tạm thời phía phụ thuộc** | `503` hoặc thông báo bảo trì | Có thể phục hồi sau | Retry giới hạn theo ngân sách thời gian, circuit breaker, trạng thái chờ. |
| **Lỗi yêu cầu không hợp lệ** | `400`, `401` do credential hoặc hợp đồng API sai | Có thể cần sửa cấu hình/đầu vào | Không retry vô hạn; cảnh báo và sửa nguyên nhân, không chuyển sang API ít bảo vệ hơn. |
| **Kết quả đã thực hiện một phần** | Cổng thanh toán đã nhận lệnh nhưng phản hồi bị mất | Kết quả thực tế chưa xác định | Ghi `PENDING/UNKNOWN`, dùng mã idempotency, truy vấn trạng thái và đối soát. |
| **Dữ liệu quá cũ** | Cache quyết định quyền chưa cập nhật sau thu hồi | Kết quả lịch sử có thể không còn hợp lệ | Kiểm tra tuổi, phiên bản và chính sách thu hồi; không mặc định tin `allow` cũ. |
| **Suy giảm/chậm kéo dài** | p99 của nhà cung cấp tăng mạnh | Tài nguyên chờ tích tụ, nguy cơ lan truyền lỗi | Deadline, giới hạn tài nguyên, hàng đợi có sức chứa, cô lập phụ thuộc. |

**Không đánh đồng “không truy cập được dependency” với “dependency từ chối”.** Đối với người dùng, cả hai có thể dẫn đến không xem được dữ liệu; đối với vận hành, chúng khác nhau. Một yêu cầu bị từ chối theo chính sách không nên được retry như lỗi hạ tầng. Lỗi hạ tầng nên được ghi nhận để xử lý, trong khi vẫn giữ nguyên bất biến không tiết lộ dữ liệu.

## 5. Đường ra quyết định an toàn khi dịch vụ phân quyền bên ngoài lỗi

Giả sử hệ thống có Document API gọi một dịch vụ phân quyền để kiểm tra người dùng được phép đọc một tài liệu cụ thể hay không. Đường cho phép phải yêu cầu đầy đủ: danh tính hợp lệ, tài liệu thuộc đúng tenant, quyết định quyền hợp lệ cho `document.read` và kết quả không hết hiệu lực.

```mermaid
flowchart TD
    U["Người dùng gửi yêu cầu"] --> A["Xác thực người gọi"]
    A -->|Không hợp lệ / chưa kiểm chứng| X["Không trả tài liệu"]
    A -->|Hợp lệ| B["Nạp metadata đúng đối tượng và tenant"]
    B -->|Thiếu / lỗi| X
    B -->|Đầy đủ| C["Gọi PDP với deadline và ngữ cảnh cụ thể"]
    C -->|ALLOW hợp lệ| D["Kiểm tra điều kiện cập nhật và quyền truy cập dữ liệu"]
    D -->|Đủ điều kiện| E["Trả tài liệu được phép"]
    D -->|Không đủ| X
    C -->|DENY| F["Từ chối truy cập"]
    C -->|UNKNOWN / lỗi / timeout| G["Không trả tài liệu; phát tín hiệu lỗi phù hợp"]
```

Một mô tả kiến trúc bằng mã giả:

```text
function getDocument(subject, documentId, tenantId):
    identity = validateAuthentication(subject)
    if identity is not VALID:
        return REJECT_WITHOUT_DATA

    resource = getTrustedMetadata(documentId, tenantId)
    if resource is not VERIFIED:
        return REJECT_WITHOUT_DATA

    decision = policyService.evaluate(
        subject=identity.id,
        action="document.read",
        resource=resource.id,
        tenant=tenantId,
        deadline=authorizationDeadline
    )

    if decision is not VALID_ALLOW_FOR_THIS_CONTEXT:
        observeDecisionOrDependencyError(decision)
        return REJECT_WITHOUT_DATA

    return readDocumentWithRequiredGuards(resource, identity)
```

Các trạng thái `DENY`, `UNKNOWN` và `ERROR` đều không cấp nội dung; nhưng API có thể trả mã lỗi khác nhau tùy giao thức, tránh tiết lộ sự tồn tại của tài liệu hoặc chi tiết quyền cho người không được phép. Cần lưu vết để phân biệt lỗi hệ thống với quyết định chính sách.

**Phòng vệ chiều sâu:** Không nên chỉ tin rằng gateway xác thực rồi thì mọi thành phần đều được đọc dữ liệu. Document API cần kiểm tra quyền đúng đối tượng và kho dữ liệu cần hạn chế quyền theo danh tính dịch vụ. Nếu tài nguyên hoặc quyền có thể thay đổi giữa lúc kiểm tra và lúc đọc (TOCTOU), cần cơ chế kiểm tra gắn với thao tác, phiên bản hoặc tính nhất quán phù hợp.

### 5.1. Có thể phục vụ từ cache khi PDP lỗi không?

Không có câu trả lời chung cho mọi hệ thống. Cache chỉ được coi là một phần **chính sách đã thiết kế trước**, với điều kiện rõ ràng:

- Cache khóa theo đúng chủ thể, tài nguyên, hành động, tenant và mọi thuộc tính có ảnh hưởng tới quyết định.
- Giới hạn TTL, phiên bản chính sách, cơ chế vô hiệu hóa khi thay đổi quyền và mức trễ thu hồi quyền chấp nhận được.
- Phân loại thao tác nhạy cảm: thay đổi quyền, truy xuất dữ liệu đặc biệt nhạy cảm hoặc quản trị có thể bắt buộc kiểm tra ở nguồn có thẩm quyền.
- Không dùng kết quả `ALLOW` hết hạn hoặc không xác định nguồn chỉ vì dependency đang lỗi.
- Xem xét thay đổi danh tính, nhóm quyền, trạng thái tài liệu, thời gian, ngữ cảnh truy cập và khả năng cache bị chia sẻ sai người.

Với token tự chứa được ký hợp lệ, dịch vụ **có thể** xác minh chữ ký và các claim phù hợp bằng khóa công khai đã được tin cậy và còn hợp lệ, ngay cả khi IdP tạm thời không truy cập được. Tuy nhiên, điều này **không tự giải quyết thu hồi phiên/token**, quyền truy cập theo đối tượng hoặc thay đổi chính sách. Chỉ chấp nhận phương án khi hạn dùng token, vòng đời khóa, khả năng thu hồi và mức rủi ro đã được phân tích.

## 6. Thiết kế deadline, retry, circuit breaker và bulkhead

Các cơ chế chịu lỗi giúp bảo vệ độ sẵn sàng, nhưng phải **giữ nguyên đường kiểm soát bảo mật**. Chúng giải quyết các loại vấn đề khác nhau:

| Cơ chế | Mục đích | Điều kiện để fail secure |
|---|---|---|
| **Timeout / deadline** | Không để yêu cầu chờ vô thời hạn | Hết hạn là lỗi/không xác định; không thay thế bằng kết quả cho phép mặc định. |
| **Retry có giới hạn** | Phục hồi lỗi tạm thời | Có tổng ngân sách, backoff/jitter; không retry thao tác ghi mù khi kết quả chưa biết. |
| **Circuit breaker** | Hạn chế gọi tới phụ thuộc liên tục thất bại | Circuit mở phải đi qua đường lỗi an toàn; không bỏ qua PDP hoặc bước quét. |
| **Bulkhead** | Tách nhóm tài nguyên để lỗi một phụ thuộc không làm cạn cả hệ thống | Giới hạn kết nối, thread, hàng đợi, bộ nhớ và quyền của từng nhóm tác vụ. |
| **Backpressure** | Không nhận thêm tải quá khả năng xử lý | Trả trạng thái bận/chờ rõ; không “nâng cấp” dữ liệu chưa kiểm tra để giải phóng hàng đợi. |
| **Fallback** | Tiếp tục một phần chức năng bằng phương án đã chấp thuận | Cần chứng minh fallback giữ các bất biến, quyền và giới hạn dữ liệu. |
| **Queue + worker** | Tách công việc tốn thời gian khỏi đường yêu cầu đồng bộ | Nhiệm vụ chưa xử lý vẫn `PENDING`; hàng đợi đầy hay lỗi không được báo hoàn tất. |

### 6.1. Ngân sách thời gian đầu cuối

Giả sử API có ngân sách thời gian **800 ms** (con số minh họa). Nếu gọi PDP mất 600 ms, object storage mất 400 ms và mọi bước đều tự retry, yêu cầu có thể vượt xa 800 ms, kéo theo tích tụ kết nối. Thiết kế cần phân bổ deadline theo cả luồng, bảo đảm retry không vượt ngân sách và hủy công việc không cần thiết khi yêu cầu đã hết hạn.

Với thao tác có thay đổi trạng thái, **timeout không có nghĩa thao tác ở phía bên kia chưa xảy ra**. Hủy chờ ở phía client không đảm bảo lệnh đã được hủy ở nhà cung cấp. Vì vậy:

- Đọc dữ liệu có thể retry khi đủ điều kiện và không làm sai trạng thái.
- Ghi dữ liệu cần **idempotency key**, điều kiện phiên bản, truy vấn trạng thái hoặc đối soát trước khi gửi lại.
- Không retry liên tục `429`, `5xx` bằng nhiều tầng độc lập; hiện tượng *retry storm* có thể làm sự cố nghiêm trọng hơn.

### 6.2. Circuit breaker không đồng nghĩa bỏ qua bước kiểm tra

```text
if authorizationCircuit is OPEN:
    return ACCESS_NOT_GRANTED

if malwareScannerCircuit is OPEN:
    keepFileInQuarantine()
    return PROCESSING_DEFERRED

if publicRecommendationsCircuit is OPEN:
    return PAGE_WITHOUT_RECOMMENDATIONS
```

Ba tình huống đều có lỗi bên ngoài, nhưng phản ứng khác nhau vì tài sản và bất biến khác nhau. Cần có cảnh báo, chính sách thử mở lại và khả năng quan sát rõ thay vì để circuit mở âm thầm kéo dài.

## 7. Ví dụ nhiều bước: tạo đơn hàng qua cổng thanh toán bên ngoài

Đây là ví dụ về dependency có **tác dụng phụ**. Người dùng chọn thanh toán đơn hàng. Ứng dụng gọi cổng thanh toán, cổng có thể đã chấp nhận thanh toán nhưng phản hồi bị mất. Nếu ứng dụng thấy timeout rồi coi giao dịch thất bại và gửi một lệnh thu tiền mới không có khóa chống trùng, khách hàng có thể bị thu nhiều lần. Ngược lại, nếu ứng dụng lập tức chuyển đơn sang `PAID`, người dùng có thể được cấp hàng hoặc quyền lợi trước khi có bằng chứng thanh toán.

### 7.1. Mô hình trạng thái đề xuất

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAYMENT_PENDING: Ghi ý định thanh toán
    PAYMENT_PENDING --> PAYMENT_PENDING: Timeout / trạng thái chưa xác định
    PAYMENT_PENDING --> PAID: Xác minh giao dịch thành công
    PAYMENT_PENDING --> FAILED: Xác minh giao dịch thất bại
    PAYMENT_PENDING --> RECONCILIATION: Hết ngân sách thử lại
    RECONCILIATION --> PAID: Đối soát xác nhận thanh toán
    RECONCILIATION --> FAILED: Đối soát xác nhận thất bại
    PAID --> [*]: Bàn giao quyền lợi theo quy trình
    FAILED --> [*]: Báo thất bại, xử lý tiếp theo
```

**Bất biến:** chỉ cấp quyền lợi khi giao dịch được xác minh đã thanh toán cho đúng người dùng, đơn hàng, số tiền và đơn vị tiền tệ. Mỗi ý định thanh toán cần mã tham chiếu ổn định; retry phải dùng cùng khóa idempotency theo hợp đồng cổng thanh toán. Callback/webhook cần xác thực nguồn, nội dung, đối tượng và chống xử lý trùng; không cập nhật `PAID` chỉ vì nhận một request mang trường `status=success`.

### 7.2. Xử lý callback đến muộn hoặc sai thứ tự

Kết quả có thể đến từ phản hồi đồng bộ, webhook và thao tác đối soát. Chúng có thể đến lặp hoặc sai thứ tự. Thiết kế phải:

1. Lưu trạng thái giao dịch và phiên bản với nguồn có thẩm quyền.
2. Chỉ cho phép các **chuyển trạng thái hợp lệ**, có kiểm tra mã giao dịch và đối tượng.
3. Xác thực callback và không tin thông tin do client có thể sửa.
4. Dùng idempotency để kết quả trùng không tạo thêm hành động cấp quyền hoặc thu tiền.
5. Đưa kết quả mâu thuẫn vào đối soát hoặc xử lý thủ công, không chọn kết quả có lợi chỉ để hoàn thành nhanh.

Không nên hứa **exactly-once** chỉ bằng việc dùng một message queue. Kiến trúc thường phải chịu được việc giao nhận ít nhất một lần thông qua idempotency, điều kiện cập nhật và đối soát có kiểm soát.

## 8. Ví dụ: lỗi dịch vụ quét tệp và KMS

### 8.1. Dịch vụ quét tệp không phản hồi

Ứng dụng tải tệp lên gửi nội dung tới dịch vụ quét bên thứ ba. Tệp mới nằm trong vùng cách ly. Nếu dịch vụ trả kết quả hợp lệ “đạt chính sách”, worker có thể đề xuất phát hành. Nếu timeout, `429`, mất kết nối hoặc phản hồi không thể xác minh, trạng thái tệp vẫn là **chờ/quarantine**.

Một luồng an toàn:

```text
UPLOAD_RECEIVED
  -> QUARANTINED
  -> SCANNING
  -> APPROVED      (chỉ khi đạt chính sách + commit thành công)
  -> REJECTED      (khi không đạt chính sách)
  -> PENDING_RETRY (khi dependency lỗi hoặc kết quả không xác định)
```

Quyền đọc kho tệp chờ và quyền phát hành phải được tách hợp lý. Đường tải tệp không được dựa duy nhất vào việc object có tồn tại trong kho. Nếu scan thất bại, **không tự động gán “clean”** và không tạo liên kết tải công khai để “đỡ tắc hàng đợi”. Hệ thống cần hạn số lần thử lại, quota tệp chờ và cảnh báo tác vụ mắc kẹt.

### 8.2. KMS không sẵn sàng

Một dịch vụ lưu hồ sơ đã mã hóa phụ thuộc KMS để giải mã khóa dữ liệu. Khi KMS lỗi, cách xử lý thường là **không giải mã được hồ sơ**, ghi lỗi có kiểm soát và phục hồi dịch vụ. Không nên dùng “khóa phát triển” làm khóa dự phòng, tạm tắt mã hóa hoặc lưu dữ liệu dưới dạng rõ để tiếp tục phục vụ.

Trong một số kiến trúc, vật liệu khóa được cache trong giới hạn thời gian, bộ nhớ và quyền đã được đánh giá. Khi đó cần xác định thời gian sống, quy trình thu hồi/xoay vòng, bảo vệ bộ nhớ và loại thao tác được phép. Cache khóa là **một quyết định bảo mật riêng**, không phải ngoại lệ tự động khi KMS ngừng đáp ứng.

## 9. Giảm nguy cơ từ chính đường tích hợp

Sự cố có thể đến từ lỗi hạ tầng, thay đổi hợp đồng API hoặc từ phản hồi độc hại. Vì vậy, ngoài việc giữ trạng thái an toàn khi dependency không phản hồi, thiết kế nên giảm quyền và bề mặt tấn công của kết nối bên ngoài:

- **Phân quyền riêng theo tích hợp:** sử dụng credential đúng phạm vi và không tái sử dụng bí mật quản trị cho mọi service.
- **Giới hạn địa chỉ và đích gọi:** cấu hình endpoint được phép; kiểm tra redirect, DNS và URL do phía ngoài trả về để tránh gọi sang vùng nội bộ nhạy cảm.
- **Giới hạn dữ liệu gửi ra:** chỉ chuyển những trường cần cho nghiệp vụ; không gửi toàn bộ hồ sơ chỉ để lấy một quyết định đơn giản.
- **Giới hạn phản hồi và chi phí phân tích:** dung lượng, thời gian đọc, số lần chuyển hướng, định dạng và số phần tử; tránh parser hoặc bộ nhớ bị quá tải.
- **Bảo vệ callback:** xác thực chữ ký theo hợp đồng, chống replay và trùng lặp; không đặt webhook có quyền cập nhật trạng thái mà thiếu xác minh.
- **Theo dõi phiên bản hợp đồng API:** thay đổi schema hoặc hành vi phải gây lỗi nhận biết được, không bỏ qua trường bắt buộc hoặc dùng giá trị `allow` mặc định.
- **Đường dự phòng có kiểm soát:** endpoint backup phải được xác thực, giám sát và thử nghiệm; không chuyển sang HTTP không mã hóa hoặc bỏ kiểm tra chứng chỉ.

Các biện pháp này kết hợp nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn** và **phòng vệ chiều sâu**. Một dependency bị xâm nhập vẫn không nên có quyền trực tiếp truy cập toàn bộ dữ liệu hoặc thay đổi chính sách bảo mật của hệ thống chính.

## 10. Quan sát lỗi, vận hành và khôi phục

Fail secure không chỉ là trả lỗi đúng một lần. Nếu dependency lỗi kéo dài mà không được phát hiện, hàng đợi tích tụ, worker thử lại vô hạn và người dùng mất khả năng thao tác, hệ thống vẫn có rủi ro vận hành. Cần thiết kế khả năng quan sát ngay trong phương án kiến trúc:

| Tín hiệu | Mục đích | Lưu ý an toàn |
|---|---|---|
| Số lượng timeout, `429`, `5xx`, lỗi xác thực kết quả | Phân biệt quá tải, lỗi hợp đồng và lỗi kết nối | Tránh log token, mật khẩu, chữ ký, khóa, dữ liệu nhạy cảm. |
| Độ trễ p95/p99 theo dependency | Phát hiện chậm trước khi lan sang toàn hệ thống | Đo trong điều kiện tải đại diện và tải đỉnh. |
| Trạng thái circuit breaker, số retry, thời gian chờ | Theo dõi quá tải và nguy cơ retry storm | Giới hạn số chiều dữ liệu log/metric; không log định danh nhạy cảm tùy tiện. |
| Độ sâu hàng đợi, tuổi tác vụ `PENDING` | Phát hiện giao dịch/tệp bị kẹt | Đảm bảo không phát hành hoặc ghi nhận thành công khi còn chờ. |
| Số lần từ chối do `UNKNOWN/ERROR` | Phát hiện việc kiểm soát đang không sẵn sàng | Tách thống kê lỗi hạ tầng khỏi quyết định `DENY` thật. |
| Tỷ lệ đối soát thành công, giao dịch mâu thuẫn | Kiểm soát nghiệp vụ có tác dụng phụ | Đường đối soát cần quyền hạn và kiểm toán phù hợp. |
| Tuổi dữ liệu cache, thời gian thu hồi quyền | Phát hiện quyết định cho phép đã cũ | Không dùng metric tốt để thay thế kiểm thử tính đúng đắn. |

**Phục hồi cần có điểm kiểm chứng:** Khi dependency hoạt động lại, các tác vụ đang chờ phải được xử lý theo điều kiện hợp lệ hiện tại; không tự công bố mọi tệp tồn đọng hay tự đánh dấu mọi thanh toán thành công. Lệnh khôi phục cần có quyền hạn tối thiểu, dấu vết và cơ chế chống chạy trùng.

### Thử nghiệm sự cố trước triển khai

Phát hiện thiếu sót thiết kế bằng các tình huống giả lập có kiểm soát:

1. Cho PDP timeout hoặc trả dữ liệu thiếu: Document API có từ chối dữ liệu riêng tư không?
2. Thay đổi quyền khi cache đang có `ALLOW`: thời gian thu hồi có đúng cam kết không?
3. Cho KMS không phản hồi: dữ liệu có còn được mã hóa, không chuyển sang khóa tùy tiện không?
4. Ngắt kết nối sau khi cổng thanh toán đã nhận lệnh: retry có tạo thu tiền hoặc cấp quyền lợi trùng không?
5. Gửi webhook hợp lệ lặp lại, webhook sai chữ ký, webhook cũ đến muộn: trạng thái có được kiểm tra đúng không?
6. Cho dịch vụ quét tệp liên tục lỗi, hàng đợi đầy: có đường nào tải được tệp chưa phê duyệt không?
7. Đặt độ trễ dependency cao, đồng thời tăng lưu lượng: timeout/retry/circuit breaker/bulkhead có giới hạn lan truyền lỗi không?
8. Cấu hình endpoint dự phòng sai, chứng chỉ không hợp lệ hoặc phản hồi khác schema: dịch vụ có từ chối kết quả không đáng tin không?

Kiểm thử phải kiểm tra **hành vi hệ thống từ đầu đến cuối**, không chỉ thấy API có trả mã lỗi. Ví dụ, nhận `503` là chưa đủ nếu một tệp đã lỡ được phát hành ở kho ngoài hoặc giao dịch đã bị ghi thành công ở một thành phần khác.

## 11. Mẫu quyết định kiến trúc: fail secure cho dependency

Một bản ghi quyết định (ADR) ngắn có thể giúp thống nhất giữa nhóm phát triển, bảo mật và vận hành:

| Trường | Nội dung minh họa |
|---|---|
| **Bối cảnh** | Document API cần PDP bên ngoài; lỗi hoặc timeout có thể xảy ra dưới tải cao. |
| **Tài sản và ranh giới** | Tài liệu riêng tư, quyền của người dùng theo tenant; ứng dụng gửi ngữ cảnh quyền sang PDP. |
| **Bất biến** | Không trả tài liệu nếu thiếu `ALLOW` còn hợp lệ cho đúng chủ thể, đối tượng, hành động và tenant. |
| **Phương án A** | Khi PDP lỗi, dùng `ALLOW` bất kỳ còn trong cache; không giới hạn thời gian. |
| **Phương án B** | Timeout có giới hạn, không cho truy cập khi chưa xác minh; cải thiện khả dụng PDP và tối ưu số lần gọi. |
| **Quyết định** | Chọn B cho nội dung nhạy cảm; cache chỉ dùng theo chính sách giới hạn riêng nếu được phê duyệt. |
| **Đánh đổi** | Người dùng hợp lệ có thể tạm không xem được tài liệu khi PDP lỗi; cần SLO, dự phòng và cảnh báo. |
| **Cơ chế vận hành** | Deadline, circuit breaker, pool giới hạn, retry phù hợp, theo dõi lỗi `UNKNOWN/ERROR`, cảnh báo. |
| **Bằng chứng cần có** | Kiểm thử timeout, phản hồi thiếu, truy cập chéo tenant, thu hồi quyền, cache lỗi, quá tải và đường dự phòng. |
| **Rủi ro còn lại** | Phụ thuộc PDP kéo dài có thể ảnh hưởng khả dụng; phải có quy trình khôi phục đã thử nghiệm. |

Mỗi quyết định quan trọng cần ghi người chịu trách nhiệm, điều kiện thay đổi và cách đánh giá lại khi nghiệp vụ, quy mô hoặc nhà cung cấp thay đổi. Một yêu cầu “tăng uptime” không tự cho phép thay đổi bất biến bảo mật.

## 12. Bài tập áp dụng

**Tình huống:** Một nền tảng thương mại điện tử dùng ba dịch vụ bên ngoài:

- Dịch vụ A xác minh quyền truy cập báo cáo khách hàng.
- Dịch vụ B xác nhận trạng thái thanh toán của đơn hàng.
- Dịch vụ C tạo gợi ý sản phẩm công khai.

Trong một đợt quá tải, A timeout, B trả `202 Accepted` nhưng webhook kết quả bị chậm 10 phút, C không thể kết nối. Nhóm sản phẩm muốn giữ giao diện chạy bình thường.

Hãy thiết kế hành vi của ứng dụng:

1. Có trả báo cáo khách hàng khi A timeout không? Có thể sử dụng kết quả cache nào, với điều kiện gì?
2. Đơn hàng nên ở trạng thái nào khi B đã nhận yêu cầu nhưng chưa có bằng chứng hoàn tất?
3. Phần gợi ý sản phẩm có thể bị ẩn tạm thời không? Điều kiện nào cần giữ nếu gợi ý vốn mang dữ liệu riêng tư?
4. Tối thiểu cần giới hạn retry, timeout, hàng đợi và cơ chế phát hiện tác vụ mắc kẹt ra sao?
5. Khi các dịch vụ phục hồi, làm thế nào tránh xử lý trùng và không cấp quyền dựa trên thông tin đã hết hiệu lực?

**Định hướng trả lời:**

- **A:** Không cung cấp báo cáo khi chưa chứng minh được quyền hiện hành. Cache chỉ được dùng khi chính sách thiết kế rõ phạm vi, hạn dùng và thu hồi phù hợp; `ALLOW` cũ không giới hạn không phải bằng chứng hợp lệ.
- **B:** Giữ `PAYMENT_PENDING` hoặc `UNKNOWN`, không tự đánh dấu `PAID`. Đối soát bằng mã giao dịch ổn định, xác minh webhook và xử lý trùng an toàn.
- **C:** Với gợi ý thực sự công khai và không ảnh hưởng đến dữ liệu nhạy cảm, có thể bỏ qua để tiếp tục chức năng cốt lõi. Nếu gợi ý được cá nhân hóa bằng dữ liệu riêng tư, phương án dự phòng cũng cần phân quyền và kiểm soát dữ liệu.
- **Vận hành:** Dùng timeout/deadline, retry có ngân sách, backoff, giới hạn hàng đợi và cảnh báo; phục hồi từ trạng thái có thẩm quyền, không mở quyền hoặc ghi thành công hàng loạt.

## 13. Checklist trước khi phê duyệt thiết kế

- [ ] Đã liệt kê dependency, người sở hữu, giao diện tích hợp, dữ liệu trao đổi và **ranh giới tin cậy**?
- [ ] Mỗi dependency có tài sản, hành động và bất biến bảo mật cần giữ rõ ràng?
- [ ] Đã phân biệt `DENY`, `UNKNOWN`, `ERROR`, timeout, lỗi schema, `429` và kết quả nghiệp vụ thành công?
- [ ] Không có đường nào biến lỗi xác thực, phân quyền, giải mã hoặc kiểm tra tệp thành truy cập được cho phép?
- [ ] Bằng chứng từ dependency được xác thực về nguồn, tính toàn vẹn, ngữ cảnh, tính mới và tính hợp lệ?
- [ ] Cache và fallback được giới hạn phạm vi, thời hạn, vô hiệu hóa và yêu cầu thu hồi quyền?
- [ ] Timeout, retry, circuit breaker, bulkhead và backpressure đều có ngân sách/giới hạn rõ ràng?
- [ ] Thao tác có tác dụng phụ có idempotency, trạng thái `PENDING/UNKNOWN` và quy trình đối soát?
- [ ] Quyền của credential, truy cập mạng, callback và đường dự phòng đã được hạn chế đúng nhu cầu?
- [ ] Hàng đợi, log, cảnh báo và trang trạng thái có đủ thông tin xử lý sự cố nhưng không làm lộ bí mật?
- [ ] Đã lập kịch bản thử nghiệm lỗi từng phần, mạng không ổn định, callback trùng, dữ liệu cũ và phụ thuộc phục hồi?
- [ ] Đánh đổi bảo mật–khả dụng–hiệu năng được ghi lại, có người chịu trách nhiệm và tiêu chí xem xét lại?

**Điểm cần nhớ:** Dependency bên ngoài có thể chậm, không phản hồi, trả dữ liệu sai, đã thực hiện tác vụ nhưng mất kết quả hoặc bị lạm dụng. Thiết kế fail secure phải xác định **bằng chứng nào cho phép tiếp tục**, **trạng thái nào giữ dữ liệu và quyền an toàn khi bằng chứng thiếu** và **cách khôi phục mà không làm sai trạng thái**. Các cơ chế chịu lỗi giúp duy trì khả dụng, nhưng không được âm thầm xóa bỏ ranh giới tin cậy, đặc quyền tối thiểu hoặc yêu cầu kiểm chứng bảo mật.
