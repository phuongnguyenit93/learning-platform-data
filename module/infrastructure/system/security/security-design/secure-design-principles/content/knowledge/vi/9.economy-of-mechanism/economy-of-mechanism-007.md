# Đơn giản hóa trust flow

> **Chương:** Economy of mechanism  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Áp dụng nguyên tắc thiết kế cơ chế bảo mật đơn giản, dễ hiểu và dễ kiểm chứng để làm rõ cách danh tính, quyền truy cập và dữ liệu đi qua các ranh giới tin cậy. Kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn và giảm bề mặt tấn công khi đánh giá kiến trúc trước triển khai.

## 1. Vì sao trust flow phức tạp làm hệ thống kém an toàn?

Một người dùng mở tài liệu qua ứng dụng web. Yêu cầu đi qua CDN, gateway, dịch vụ API, một dịch vụ tổng hợp, dịch vụ quản lý tài liệu và cơ sở dữ liệu. Ở mỗi chặng, ứng dụng có thể chuyển tiếp hoặc tạo mới thông tin như `userId`, `tenantId`, `roles`, access token, danh tính workload hay kết quả kiểm tra quyền.

Vấn đề xuất hiện khi các thành phần bắt đầu **tin vào kết luận bảo mật của thành phần khác mà không hiểu điều kiện tạo ra kết luận đó**:

- Gateway xác thực token, rồi chuyển tiếp một header `X-User-Id` mà client có thể tự gửi.
- Dịch vụ B nhận `tenant_id` từ A và cho rằng A đã kiểm tra quyền, trong khi A lại nghĩ B sẽ kiểm tra.
- Một access token được truyền qua nhiều dịch vụ dù token chỉ dành cho một đối tượng nhận, hoặc mang phạm vi quyền rộng hơn cần thiết.
- Một dịch vụ quản trị nội bộ được phép gọi trực tiếp, bỏ qua gateway và toàn bộ logic phân quyền vốn chỉ có ở gateway.
- Khi policy service lỗi, các dịch vụ tự đặt các quy tắc dự phòng khác nhau: nơi từ chối, nơi cho phép, nơi dùng cache không giới hạn.

Mỗi giả định khó nhận biết là một điểm có thể bị khai thác hoặc sai khi thay đổi kiến trúc. **Economy of mechanism** khuyến khích cơ chế bảo mật đủ đơn giản để người thiết kế, người kiểm thử và người vận hành có thể hiểu được toàn bộ quy tắc, thay vì xây quá nhiều bước trung gian và ngoại lệ khó kiểm soát.

Đối với trust flow, **đơn giản hóa không có nghĩa bỏ bớt mọi bước xác thực hay kiểm tra quyền**. Mục tiêu là giảm số lần biến đổi danh tính không cần thiết, nguồn thẩm quyền chồng chéo, đường gọi không được kiểm soát và cơ chế ngoại lệ; đồng thời giữ các kiểm soát tại đúng ranh giới.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả trust flow bằng các thành phần, danh tính, dữ liệu, quyết định quyền và ranh giới tin cậy.
2. Nhận ra những điểm **nâng mức độ tin cậy** mà không có bằng chứng, ví dụ tin header do client gửi hoặc tin quyền người dùng chỉ từ danh tính service.
3. Thiết kế luồng rõ nguồn có thẩm quyền, ngữ cảnh được kiểm chứng, phạm vi token và điểm bắt buộc kiểm tra quyền.
4. Giảm các đường đi vòng, credential dùng chung, cách biểu diễn quyền mâu thuẫn và fallback không an toàn.
5. So sánh các phương án kiến trúc qua độ dễ kiểm chứng, khả năng chịu lỗi, bề mặt tấn công và chi phí thực thi.

## 2. Trust flow là gì?

**Trust flow** là cách một hệ thống **tiếp nhận, xác minh, chuyển tiếp và sử dụng thông tin có liên quan đến sự tin cậy** khi thực hiện một hành động. Nó bao gồm cả dữ liệu đi đâu và **ai có thẩm quyền xác nhận rằng một hành động được phép**.

Một mô hình trust flow cần có:

| Thành phần cần mô tả | Câu hỏi | Ví dụ |
|---|---|---|
| **Chủ thể** | Ai hoặc workload nào bắt đầu thao tác? | Người dùng `u17`, job `invoice-worker` |
| **Tài sản và hành động** | Truy cập cái gì, làm gì? | `document.read` trên tài liệu `d42` |
| **Bằng chứng danh tính** | Dựa vào đâu để biết chủ thể là ai? | Phiên đã xác minh, access token có chữ ký và claim hợp lệ |
| **Nguồn quyết định** | Ai có thẩm quyền cho phép hành động? | API thực thi chính sách nghiệp vụ với dữ liệu quyền đáng tin |
| **Điểm thực thi** | Ở đâu kiểm soát được kết quả hành động? | Document API, truy vấn có ràng buộc tenant, storage policy |
| **Ranh giới tin cậy** | Ở đâu dữ liệu/chủ thể đi từ vùng ít tin sang vùng có quyền cao hơn? | Client → gateway; API → DB; webhook → hệ thống nội bộ |
| **Thông tin chuyển tiếp** | Danh tính, scope, tenant, tài nguyên và quyết định nào được chuyển tiếp? | Token đúng audience, request context đã xác thực |
| **Điều kiện lỗi** | Khi thông tin thiếu, sai hoặc nguồn chính sách lỗi thì sao? | Không trả tài liệu khi quyền chưa xác định |

**Data flow** cho biết dữ liệu chuyển đi đâu. **Trust flow** bổ sung các bước thông tin hoặc danh tính **được nâng từ không đáng tin thành có thể dùng cho quyết định bảo mật**, và mức độ tin được truyền đến đâu. Hai góc nhìn cần đi cùng nhau: một dữ liệu chỉ đi qua một proxy vẫn có thể bị cấp nhầm quyền; ngược lại một sơ đồ ủy quyền rất đẹp chưa chứng minh dữ liệu không đi qua đường tải trực tiếp khác.

### 2.1. Ba loại ngữ cảnh không được đánh đồng

1. **Danh tính người dùng cuối (end-user identity):** Con người hoặc client cụ thể đang yêu cầu hành động.
2. **Danh tính workload/service:** Tiến trình nào thực hiện lời gọi mạng và đang nắm credential gì.
3. **Quyền đối với hành động/tài nguyên:** Người hoặc workload có được làm `action` trên `resource` trong `context` hay không.

Ví dụ, kết nối mTLS từ service A tới service B có thể xác thực rằng **A đang gọi B**, nhưng không tự chứng minh người dùng đang nhờ A thao tác được đọc tài liệu `d42`. Tương tự, token người dùng hợp lệ không tự chứng minh người đó có quyền với tất cả tài liệu trong cùng một tenant.

Một nguyên tắc thiết kế hữu ích:

> **Mỗi quyết định truy cập phải dựa trên bằng chứng đúng chủ thể, hành động, tài nguyên và ngữ cảnh — không dựa chỉ vào việc yêu cầu đã đi qua một thành phần “đáng tin”.**

## 3. Vẽ trust flow bằng các điểm chuyển ranh giới

Xét một ứng dụng quản lý tài liệu cho nhiều tổ chức (multi-tenant):

```mermaid
flowchart LR
    U["Browser: dữ liệu do client kiểm soát"] -->|"Request + bằng chứng danh tính"| G["Gateway"]
    G -->|"Ngữ cảnh đã kiểm chứng"| API["Document API"]
    API -->|"Yêu cầu kiểm tra quyền"| PDP["Nguồn chính sách / quyền"]
    API -->|"Truy vấn theo phạm vi"| DB[("Metadata DB")]
    API -->|"Đọc object theo quyền service"| OBJ["Object storage riêng tư"]
    API -->|"Kết quả được cho phép"| U
```

Các ranh giới cần đánh dấu trên sơ đồ:

| Ranh giới | Dữ liệu đầu vào có thể không đáng tin | Bằng chứng cần có trước khi sử dụng |
|---|---|---|
| Browser → gateway | Header, cookie, ID tài liệu, tenant do client gửi | Xác thực nguồn thông tin, kiểm tra token/phiên, giới hạn input |
| Gateway → Document API | Danh tính đã xác thực, ngữ cảnh request | API biết tin ngữ cảnh từ đâu và bằng cơ chế nào; không tin header client giả mạo |
| API → PDP / nguồn quyền | Chủ thể, hành động, tài liệu, tenant | Định danh đúng đối tượng, phản hồi chính sách hợp lệ và còn hiệu lực |
| API → metadata DB | Điều kiện tìm bản ghi và tenant | Điều kiện giới hạn dữ liệu, quyền DB tối thiểu, không lấy tenant từ nguồn tùy ý |
| API → object storage | Object key và service credential | Kho không công khai, credential chỉ có phạm vi cần thiết |
| API → người dùng | Nội dung/metadata tài liệu | Chỉ phản hồi sau khi các điều kiện quyền và dữ liệu được xác nhận |

Không phải lúc nào sơ đồ càng nhiều mũi tên càng kém an toàn. Một điểm kiểm tra quyền độc lập có thể tăng số chặng nhưng làm rõ chính sách. Điều phải tránh là **mũi tên có hàm ý tin cậy không được mô tả**, đặc biệt khi một thành phần nhận một giá trị do client kiểm soát rồi coi đó là quyền đã được chứng thực.

### 3.1. Đánh dấu những điểm “nâng độ tin cậy”

Mỗi lần một giá trị chuyển từ dữ liệu thô sang dữ liệu có thể dùng cho quyết định bảo mật, phải ghi rõ thao tác chứng minh:

```text
Authorization header (client-supplied)
  --[verify signature, issuer, audience, expiry, policy]--> verified identity

document_id (client-supplied)
  --[lookup trusted metadata + check resource authorization]--> authorized document

tenant_id (client-supplied)
  --[not authoritative by itself]--> NO TRUST UPGRADE

X-User-Id (client-supplied)
  --[not authoritative by itself]--> NO TRUST UPGRADE
```

Một `tenant_id` do client gửi có thể dùng làm **đối tượng yêu cầu** sau khi kiểm tra, nhưng không được tự coi là bằng chứng quyền. Nếu API chỉ lấy `tenant_id` từ header và dùng nó làm bộ lọc DB, người dùng có thể thử ID tổ chức khác mà không cần qua một cơ chế cấp quyền thực sự.

## 4. Dấu hiệu trust flow đang phức tạp quá mức

Sự phức tạp nguy hiểm không nhất thiết đến từ số service mà từ **số giả định và ngoại lệ khó kiểm chứng**.

| Dấu hiệu | Rủi ro | Hướng đơn giản hóa |
|---|---|---|
| Cùng một người dùng có nhiều tên khác nhau qua mỗi service | Ánh xạ sai chủ thể, khó truy vết quyền | Chuẩn hóa định danh và nguồn xác thực; ghi rõ chuyển đổi nào cần thiết |
| Service A, B và C cùng tự suy ra quyền từ các tập role khác nhau | Quyết định không nhất quán; service “nới” quyền vô tình | Xác định nguồn chính sách có thẩm quyền và trách nhiệm thực thi ở từng ranh giới |
| Mỗi lần gọi truyền một bearer token có scope rất rộng | Credential bị lộ ở một nơi có thể dùng ở nhiều nơi | Token/audience/scope có phạm vi, service identity riêng, cơ chế ủy nhiệm phù hợp |
| Header danh tính được chuyển tiếp qua nhiều proxy | Dễ tin nhầm giá trị do client hoặc proxy không tin cậy đặt | Loại header không tin cậy ở cửa vào; truyền ngữ cảnh có xác thực |
| Endpoint nội bộ không kiểm tra quyền vì “đã qua gateway” | Truy cập trực tiếp hoặc worker bỏ qua kiểm soát | Định nghĩa một đường bắt buộc hoặc thực thi quyền tại điểm có thẩm quyền |
| Có nhiều chế độ bypass cho debug, hỗ trợ và khẩn cấp | Tăng đường đi vòng, khó thu hồi đặc quyền | Hạn chế ngoại lệ, kiểm soát thời hạn, audit độc lập và quy trình thống nhất |
| Khi policy service lỗi, từng thành phần chọn fallback khác nhau | Có chỗ fail-open, có chỗ dùng quyền cũ quá hạn | Một hợp đồng lỗi rõ ràng: `ALLOW`, `DENY`, `UNKNOWN`, `ERROR` |
| Service có thể tự thay đổi role/chính sách mà nó dùng | Một lỗ hổng thành quyền quản trị rộng | Tách quyền quản trị chính sách và quyền thực thi nghiệp vụ |

**Quy tắc economy of mechanism:** Nếu cùng một thuộc tính bảo mật được suy ra lặp lại bằng những công thức không tương thích, hãy xem có thể giảm về **một ngữ nghĩa rõ ràng** hay không. Điều này không đồng nghĩa phải gom mọi lớp phòng vệ vào một service duy nhất; gom quá mức có thể tạo điểm thất bại đơn và tài khoản quá quyền.

## 5. Tình huống sai: truyền quyền bằng header và sự tin cậy bắc cầu

Giả sử một khách hàng truy cập:

```text
GET /api/documents/d42
Authorization: Bearer <user-token>
X-User-Id: admin
X-Tenant-Id: tenant-B
```

Gateway chỉ xác thực token rồi chuyển mọi header cho Document API. API tin `X-User-Id` và `X-Tenant-Id`, gọi service lưu trữ bằng một service account có quyền đọc mọi tenant. Lỗi nằm ở **sự nâng cấp độ tin cậy sai chỗ**: giá trị do client gửi được coi như lời xác nhận của gateway.

```mermaid
flowchart TD
    C["Client giả mạo X-User-Id / X-Tenant-Id"] --> G["Gateway kiểm tra token nhưng chuyển nguyên header"]
    G --> A["API tin header là danh tính/quyền"]
    A --> S["Service account có quyền rộng"]
    S --> D["Kho dữ liệu nhiều tenant"]
    D --> L["Rò rỉ tài liệu ngoài phạm vi"]
```

Thêm hai gateway nữa cùng chuyển tiếp nguyên header **không giải quyết rủi ro**. Lỗ hổng không phải thiếu số lớp proxy mà là **thiếu một ranh giới xác thực ngữ cảnh rõ ràng** và thiếu kiểm tra quyền theo đối tượng.

### 5.1. Bản sửa có thể kiểm chứng

Thiết kế lại luồng theo các điều kiện:

1. **Cửa vào không tin header danh tính client:** gateway loại bỏ/từ chối các header reserved mà client có thể tự gán; xác thực phiên/token theo chính sách.
2. **Ngữ cảnh danh tính có nguồn gốc rõ:** API chỉ nhận thông tin đã xác thực qua kênh bảo vệ, token có chữ ký/phạm vi phù hợp, hoặc cơ chế truyền ngữ cảnh nội bộ có thẩm quyền. Nếu API có đường gọi trực tiếp, nó phải tự thực hiện xác thực phù hợp hoặc không cho đường đó tiếp cận.
3. **Tách danh tính workload và người dùng:** khi API gọi DB/storage bằng credential của chính nó, credential đó không tự chứng minh người dùng được phép đọc `d42`.
4. **Kiểm tra quyền theo đối tượng:** quyết định `canRead(subject, d42, context)` dựa trên nguồn chính sách và metadata đáng tin.
5. **Giới hạn dữ liệu và quyền phụ trợ:** điều kiện tenant ở truy vấn, quyền DB/storage theo nhiệm vụ, tránh credential service có quyền quản trị toàn bộ.
6. **Lỗi phải an toàn:** khi không thể kiểm tra danh tính hoặc quyền, API không trả tài liệu; có cảnh báo và cơ chế phục hồi phù hợp.

```text
function readDocument(request):
    identity = authenticateFromTrustedEvidence(request)
    if identity is not VERIFIED:
        return REJECT_WITHOUT_DATA

    resource = getTrustedDocumentMetadata(request.documentId)
    if resource is not VALID:
        return REJECT_WITHOUT_DATA

    decision = checkAuthorization(
        subject=identity,
        action="document.read",
        resource=resource,
        context=verifiedRequestContext()
    )
    if decision != VALID_ALLOW:
        return REJECT_WITHOUT_DATA

    return readViaScopedDataAccess(resource, identity)
```

Mã giả nhấn mạnh **ngữ nghĩa của quyết định**. Trong triển khai thực tế, cần xử lý thay đổi quyền hoặc tài nguyên giữa lúc kiểm tra và lúc dùng (TOCTOU), chẳng hạn kiểm tra tại điểm đọc có thể bảo đảm nhất quán, điều kiện phiên bản hoặc chính sách truy cập DB phù hợp.

## 6. Đơn giản hóa luồng danh tính mà không tạo sự tin cậy ngầm

Một hệ thống có thể xác thực ở gateway và sử dụng kết quả ở các service phía sau, nhưng phải chứng minh **ai được quyền phát hành ngữ cảnh đó** và **dịch vụ nào được quyền sử dụng**.

### 6.1. Cân nhắc mô hình xác thực qua gateway

Hai cách phổ biến có thể được cân nhắc:

| Mô hình | Lợi ích | Giả định và rủi ro cần kiểm soát |
|---|---|---|
| **Gateway xác thực, service tiếp nhận ngữ cảnh đã được bảo vệ** | Tránh lặp những thao tác xác thực không cần thiết ở mọi hop; tập trung chính sách nhận request bên ngoài | Không có đường truy cập có thể bỏ gateway mà vẫn giả mạo ngữ cảnh; gateway loại header không tin cậy; kênh và nguồn assertion được xác thực; service vẫn phân quyền đúng đối tượng |
| **Service tự xác minh token/credential có phạm vi phù hợp** | Tăng khả năng bảo vệ ở ranh giới service, kể cả khi có nhiều đường gọi | Mỗi service phải cấu hình đúng issuer, audience, hiệu lực và xử lý lỗi; không nên mỗi nơi tự đặt cách hiểu role khác nhau |

Không có mô hình luôn đúng cho mọi kiến trúc. Nhiệm vụ thiết kế là nêu **đường gọi được phép**, **bằng chứng được tin**, **điểm bắt buộc kiểm tra quyền** và **hành vi khi kiểm soát lỗi**. Kiểm soát ngữ cảnh tại gateway là một phần của phòng vệ chiều sâu; nó không chuyển quyền quyết định tài liệu cụ thể thành “mọi service đều tin mọi header”.

### 6.2. Không truyền credential quá phạm vi

Một bearer token nếu bị lộ có thể được dùng trong giới hạn quyền mà token cho phép. Chuyển cùng một token quyền rộng qua mọi service làm tăng số nơi có thể rò rỉ. Hãy cân nhắc:

- Token có **audience** đúng dịch vụ nhận, scope tối thiểu, hạn dùng phù hợp và cơ chế xác thực nguồn tin cậy.
- Workload identity riêng khi service A gọi B; khi cần thực hiện thay người dùng, thể hiện **ủy nhiệm** bằng cơ chế được phê duyệt, không tự giả danh bằng header.
- Cơ chế token exchange hoặc downscoping khi hệ thống hỗ trợ và nhu cầu thực tế yêu cầu; không dùng một token đặc quyền cho mọi hop.
- Không log token hoặc đưa credential qua query string; hạn chế nơi credential được lưu, mount hoặc chuyển tiếp.
- Thiết kế thu hồi, xoay vòng khóa và kiểm tra trạng thái hiệu lực phù hợp. Token tự xác minh được không tự bảo đảm đã biết trạng thái thu hồi tức thời.

**Lưu ý:** mTLS có thể chứng minh danh tính workload và bảo vệ kênh truyền; nó không tự cấp quyền nghiệp vụ cho người dùng. Token có chữ ký hợp lệ cũng phải kiểm tra issuer/audience/thời hạn và ngữ cảnh sử dụng; chữ ký hợp lệ không đồng nghĩa nội dung claim phù hợp cho mọi service.

## 7. Đơn giản hóa luồng ủy quyền bằng một ngữ nghĩa rõ ràng

Một hệ thống nhiều service thường có nhiều nơi tham gia kiểm tra quyền. Vấn đề không phải số nơi kiểm tra mà là **các nơi có hiểu cùng một quy tắc hay không**.

### 7.1. Phân biệt điểm quyết định và điểm thực thi

- **Policy Decision Point (PDP):** Nơi đánh giá yêu cầu và đưa ra quyết định `ALLOW`, `DENY`, `UNKNOWN` hoặc `ERROR` theo hợp đồng.
- **Policy Enforcement Point (PEP):** Nơi có thể chặn hoặc cho hành động được bảo vệ tiếp tục, như API, tầng truy xuất dữ liệu hay gateway phù hợp.
- **Policy Information Point (PIP) / nguồn thuộc tính:** Nơi cung cấp dữ kiện có thẩm quyền về người dùng, nhóm, tài nguyên, tenant hoặc trạng thái.

Một chính sách có thể được triển khai theo nhiều cách: một PDP chung được gọi từ các PEP; logic cục bộ có hợp đồng thống nhất; hoặc kiểm soát ở tầng dữ liệu cho những bất biến có thể biểu diễn tại DB. Điều cần chứng minh là kết quả đúng và các đường truy cập không bỏ qua điểm thực thi.

```mermaid
flowchart LR
    REQ["Yêu cầu: chủ thể, hành động, tài nguyên"] --> PEP["PEP: bắt buộc kiểm tra"]
    PEP --> PDP["PDP: ngữ nghĩa chính sách thống nhất"]
    ATTR["Nguồn thuộc tính tin cậy"] --> PDP
    PDP -->|"ALLOW hợp lệ"| PEP
    PDP -->|"DENY / UNKNOWN / ERROR"| PEP
    PEP -->|"Chỉ ALLOW hợp lệ"| DATA["Truy cập dữ liệu đúng phạm vi"]
    PEP -->|"Không đủ điều kiện"| BLOCK["Không tiết lộ / không thực thi"]
```

### 7.2. Quyết định quyền phải có ngữ cảnh đủ cụ thể

Một quyết định `ALLOW` chung chung cho “đã đăng nhập” không phù hợp nếu sau đó được dùng để đọc bất kỳ tài liệu nào. Đầu vào cần thể hiện **chủ thể, hành động, tài nguyên và ngữ cảnh** tương ứng. Nếu cache quyết định, khóa và chính sách thời hạn cũng phải bao phủ những điều kiện làm thay đổi kết quả.

```text
AuthorizationDecision(
    subject_id,
    action,
    resource_id,
    tenant_id,
    context_version,
    policy_version
) -> ALLOW | DENY | UNKNOWN | ERROR
```

Đây là biểu diễn khái niệm, **không có nghĩa** sáu trường luôn đủ cho mọi chính sách: kết quả có thể phụ thuộc nhóm quyền, nhãn phân loại, quan hệ sở hữu, thời gian hoặc tình trạng tài nguyên. Thiết kế phải xác định các thuộc tính thật sự quyết định và cơ chế cập nhật hoặc vô hiệu hóa thông tin khi chúng thay đổi.

### 7.3. Giảm số nguồn “sự thật” mâu thuẫn

Nếu một service suy quyền từ nhóm LDAP, service khác suy quyền từ role trong token và service thứ ba suy quyền từ bảng cũ, các kết quả có thể khác nhau. Đơn giản hóa bằng cách:

1. Xác định nguồn có thẩm quyền cho từng loại thuộc tính/quy tắc.
2. Chuẩn hóa hợp đồng biểu diễn yêu cầu quyền và trạng thái quyết định.
3. Giới hạn nơi được phép tạo/đổi thuộc tính có tác dụng cấp quyền.
4. Tách việc **thực thi quyền tại các ranh giới** khỏi việc mỗi nơi tự phát minh chính sách.
5. Có cơ chế cập nhật, thu hồi và xử lý lỗi khi nguồn thuộc tính không sẵn sàng.

Một hệ thống vẫn có thể có nhiều PEP để đạt phòng vệ chiều sâu; **tập trung ngữ nghĩa** không nhất thiết là tập trung mọi quyền thực thi hoặc gom mọi service vào một điểm có thể bị chiếm quyền.

## 8. Trust flow đơn giản phải giữ được fail secure

Sơ đồ trust flow phải biểu diễn cả khi hệ thống không hoạt động đúng kỳ vọng. Nếu sơ đồ chỉ có nhánh “thành công”, những ngoại lệ lúc sự cố thường trở thành đường tấn công mới.

| Tình huống lỗi | Cách làm tăng sự tin cậy sai | Phản ứng phù hợp |
|---|---|---|
| Token không kiểm chứng được | Tin claim vì request đi từ gateway hoặc mạng nội bộ | Không nhận danh tính; từ chối thao tác được bảo vệ |
| Header user/tenant không rõ nguồn | Tự coi là header nội bộ và dùng làm quyền | Không dùng làm bằng chứng; chỉ chấp nhận ngữ cảnh từ nguồn đã xác thực |
| PDP timeout hoặc trả kết quả thiếu | Diễn giải không có `DENY` thành `ALLOW` | Không thực thi hành động cần quyền; phát lỗi và cảnh báo phù hợp |
| Cache `ALLOW` hết hạn | Tiếp tục dùng vô thời hạn “để giữ uptime” | Kiểm tra nguồn có thẩm quyền hoặc từ chối theo chính sách độ tươi |
| DB trả metadata từ tenant khác | Trả nguyên dữ liệu vì kết nối DB là service tin cậy | Chặn do không khớp đối tượng/ngữ cảnh; giữ điều kiện lọc dữ liệu |
| Service-to-service credential bị thiếu | Chuyển sang API key quản trị dùng chung | Không thực hiện lời gọi; xử lý phục hồi credential đúng phạm vi |
| Gateway trực tiếp không sẵn sàng | Mở endpoint nội bộ cho công chúng để bypass gateway | Giữ phân đoạn mạng và kiểm tra danh tính; dùng phương án dự phòng được đánh giá |
| Tác vụ nền nhận job bị thiếu chủ thể | Gán mặc định một tài khoản admin để “xử lý cho xong” | Từ chối hoặc đưa vào hàng đợi lỗi; yêu cầu ngữ cảnh hợp lệ |
| Audit bắt buộc không ghi được | Báo thành công và bỏ qua dấu vết | Dừng hoặc dùng cơ chế ghi bền vững đã được thiết kế theo chính sách |

**Đơn giản hóa tốt** làm số cách biểu diễn lỗi ít hơn và nhất quán hơn. Chẳng hạn, `ALLOW` chỉ được trả khi đáp ứng đúng các điều kiện xác thực/ủy quyền; `DENY`, `UNKNOWN`, `ERROR` đều không tạo đường truy cập. Tuy nhiên, cần **phân biệt chúng trong giám sát và phản hồi vận hành** để xử lý sự cố và tránh nhầm lỗi hạ tầng với bị từ chối chính sách.

## 9. Tình huống kiến trúc: từ chuỗi ủy nhiệm mơ hồ đến trust flow rõ ràng

Giả sử một nền tảng SaaS cung cấp thao tác tải báo cáo của từng tổ chức:

**Phương án A — Luồng phức tạp:**

```text
Client -> Frontend/BFF -> Gateway -> Aggregator -> Report API -> Report Worker
  -> Shared Cache -> Database

Context: userId + tenantId + roles được sao chép/sửa qua nhiều header.
Credential: cùng một service token quyền rộng được dùng ở nhiều hop.
Authorization: gateway, aggregator và worker giả định lẫn nhau đã kiểm tra.
Fallback: khi cache hoặc PDP lỗi, worker dùng quyền từ yêu cầu cũ.
```

**Phương án B — Luồng rõ thẩm quyền:**

```text
Client
  -> Gateway: xác thực yêu cầu từ bên ngoài, loại header danh tính giả
  -> Report API: kiểm tra quyền theo report + tenant + hành động
  -> Trusted Job Queue: job chứa ID, scope và tham chiếu ngữ cảnh đã xác thực
  -> Report Worker: xác thực workload, kiểm tra job và quyền còn hiệu lực
  -> Scoped Data Access: chỉ lấy dữ liệu được phép để tạo report
  -> Private Result Store: kết quả riêng tư, tải phải được kiểm tra quyền
```

Ở B, số phép xác minh có thể **không giảm**; worker còn phải kiểm tra job vì nhiệm vụ được xử lý bất đồng bộ và quyền có thể bị thu hồi trước khi worker chạy. Sự đơn giản nằm ở **quy tắc rõ ai quyết định điều gì và ở đâu**: client không thể tự tạo quyền bằng header; job không là bằng chứng cấp quyền vô hạn; kết quả không công khai chỉ vì đã được tạo.

### 9.1. So sánh hai phương án theo tiêu chí an toàn

| Tiêu chí | A — Ngầm định và chuyển tiếp rộng | B — Rõ thẩm quyền và phạm vi |
|---|---|---|
| Danh tính người dùng | Nhiều bản sao header không kiểm chứng nguồn | Ngữ cảnh có nguồn gốc xác thực, quyền dùng ở từng chặng được mô tả |
| Quyền workload | Token dùng chung, quyền rộng | Danh tính riêng, quyền cần thiết theo API/worker |
| Kiểm tra quyền | Nơi nào cũng “nghĩ nơi khác đã kiểm tra” | Điểm quyết định và thực thi rõ theo tài nguyên, hành động, thời điểm |
| Trạng thái job | Dữ liệu thô/role có thể bị sử dụng lại | Job ID, phạm vi, trạng thái; kiểm tra khi tiêu thụ |
| Kết quả báo cáo | Có nguy cơ lưu hoặc phát hành công khai ngoài ý muốn | Kho riêng, quyền tải và thời hạn được kiểm soát |
| Lỗi phụ thuộc | Fallback cho phép theo dữ liệu cũ | `UNKNOWN/ERROR` không tự thành `ALLOW`; trạng thái chờ có kiểm soát |
| Kiểm thử | Khó liệt kê mọi biến thể header, ngoại lệ, bypass | Mỗi ranh giới có bất biến và kịch bản thử riêng |

Không thể kết luận B luôn nhanh hơn hoặc ít tốn chi phí hơn khi chưa đo. Một kiến trúc đơn giản hóa trust flow có thể tăng một bước kiểm tra quyền ở worker, đổi lại giảm giả định ngầm và rủi ro dữ liệu bị dùng khi điều kiện đã thay đổi.

### 9.2. Chỉ số đánh giá (ví dụ minh họa)

Khi review một kiến trúc, nhóm có thể dùng các chỉ số **để định hướng điều tra**, không phải thang điểm bảo mật tuyệt đối:

- Số **nguồn tạo ra kết luận quyền** cho cùng một thao tác, và liệu có hợp đồng thống nhất không.
- Số điểm **nhận ngữ cảnh danh tính** mà nguồn gốc chưa được xác thực.
- Số đường đi thực tế tới dữ liệu, bao gồm API phụ, worker, CDN, console và backup.
- Số nơi credential có quyền rộng tồn tại hoặc được chuyển tiếp.
- Số ngoại lệ `allow on error`, bypass và cấu hình phục hồi không giới hạn.
- Tỷ lệ ca kiểm thử ranh giới có kết quả rõ; số đường đi chưa có người chịu trách nhiệm.
- Độ trễ p95/p99, số lời gọi chính sách và tác động tới khả dụng ở tải đại diện.

Ví dụ **chỉ để minh họa cách đặt mục tiêu**, một nhóm có thể loại 3 đường chuyển tiếp header không cần, 2 credential dùng chung và 1 endpoint bypass mà vẫn giữ đầy đủ các kiểm tra quyền bắt buộc. Không thể lấy số lượng thành phần loại bỏ làm thước đo trực tiếp cho mức giảm xác suất tấn công.

## 10. Đừng nhầm đơn giản hóa với xóa lớp phòng vệ chiều sâu

Các nguyên tắc secure design cần được phối hợp:

| Nguyên tắc | Vai trò trong trust flow đơn giản |
|---|---|
| **Economy of mechanism** | Giữ quy tắc, hợp đồng và luồng tin cậy đủ gọn để có thể hiểu, kiểm chứng và duy trì. |
| **Least privilege** | Mỗi người, service và token chỉ có quyền cần thiết; không thay kiểm tra quyền bằng một credential đặc quyền rộng. |
| **Secure defaults** | Ngữ cảnh, quyền và dữ liệu mới không tự được tin/cho phép; từ chối khi chưa đủ bằng chứng. |
| **Defense in depth** | Giữ những lớp kiểm soát có chức năng bổ sung ở các ranh giới, ví dụ phân quyền API và cô lập storage. |
| **Fail secure** | `UNKNOWN`, `ERROR`, timeout hay cache quá hạn không trở thành đường truy cập tự động. |
| **Attack surface reduction** | Loại endpoint, quyền, header, bí mật và đường tích hợp không cần thiết; bớt nơi cần bảo vệ. |

### 10.1. Những tối ưu hóa nguy hiểm

- **Bỏ phân quyền ở API vì gateway đã xác thực:** xác thực danh tính không chứng minh quyền trên từng tài nguyên.
- **Bỏ chính sách storage vì dữ liệu chỉ đi qua API:** một link, credential hoặc endpoint nội bộ có thể tạo đường đi vòng.
- **Dùng một tài khoản service siêu quyền để bớt quản lý role:** làm giảm số loại credential nhưng tăng hậu quả khi lộ credential.
- **Gom mọi kiểm soát vào một middleware mà không phủ hết các đường thực thi:** worker, admin console hoặc job vẫn có thể đi vòng.
- **Cache mọi quyết định quyền không giới hạn:** giảm độ trễ nhưng làm mất khả năng thu hồi và kiểm soát thay đổi ngữ cảnh.
- **Mặc định cho qua khi PDP lỗi để giảm phụ thuộc:** biến sự cố thành lỗ hổng.

Economy of mechanism không đồng nghĩa *security by removing checks*. Một thiết kế tốt có thể có ít biến thể cơ chế hơn nhưng vẫn có **nhiều lớp độc lập có ý nghĩa**. Đặc biệt cần tìm **common-mode failure**: nhiều lớp cùng tin một header giả, cùng sử dụng credential bị lộ hoặc cùng có chính sách fallback sai sẽ thất bại cùng lúc.

## 11. Các kỹ thuật thực tế để giảm độ phức tạp

### 11.1. Chuẩn hóa đối tượng của quyết định

Thay vì mỗi service dùng một kiểu chuỗi quyền khác nhau, định nghĩa một hợp đồng rõ cho hành động nhạy cảm: `subject`, `action`, `resource`, `context`, kết quả và điều kiện hết hạn. Chỉ chuyển dữ liệu đã được xác minh và thực sự cần. Không dùng các biến `isTrusted` hoặc `isAdmin` do bất kỳ caller nào có thể tự bật nếu chưa có mô hình nguồn thẩm quyền rõ.

### 11.2. Giảm biến thể đường đi

Kiểm kê các đường tới cùng một tài sản. Khi có API công khai, endpoint debug, job trực tiếp DB và URL storage, chọn đường có kiểm soát thích hợp, đóng đường không cần và bảo đảm đường còn lại thực thi cùng bất biến. Nếu đường quản trị phải tồn tại, cấp quyền và kiểm toán riêng; không âm thầm dùng như đường dự phòng chung.

### 11.3. Đưa kiểm soát tới đúng điểm quyết định

Đừng buộc một gateway đoán quyền nghiệp vụ dựa trên ID tài liệu mà gateway không có metadata tin cậy. Gateway phù hợp để xác thực, giới hạn lưu lượng và bảo vệ ranh giới bên ngoài; Document API hoặc tầng kiểm soát dữ liệu phù hợp hơn để quyết định quyền theo đối tượng, tùy kiến trúc cụ thể. Khi dùng PDP riêng, bảo đảm đầu vào chính sách đến từ nguồn đáng tin và phản hồi được áp dụng tại nơi có thể chặn hành động.

### 11.4. Hạn chế token, claim và bí mật đi qua nhiều chặng

Thiết kế phạm vi từng credential theo audience, hành động, tài nguyên và thời hạn cần thiết; không chuyển nguyên credential không cần cho mọi downstream. Loại bỏ dữ liệu nhạy cảm khỏi log, message queue và thông báo lỗi. Việc không tạo một bản sao secret có thể giảm một điểm phơi nhiễm.

### 11.5. Giữ cơ chế lỗi ít nhánh nhưng đủ thông tin

Hợp đồng lỗi nên phân biệt `DENY` với `UNKNOWN/ERROR`, song mọi trường hợp chưa có `ALLOW` hợp lệ đều không đi vào thao tác được bảo vệ. Hạn chế các fallback riêng lẻ; nếu cache/khả năng truy cập ngoại lệ được phép, phải định nghĩa chính sách rõ và kiểm chứng rủi ro còn lại.

### 11.6. Viết các bất biến có thể kiểm tra

Ví dụ:

```text
I1: Client-supplied X-User-Id không thể tạo danh tính đã xác thực.
I2: Người dùng tenant A không được đọc report tenant B.
I3: Service token dành cho Report API không được dùng tại dịch vụ không cùng audience.
I4: Không phát hành/tải báo cáo khi quyền UNKNOWN hoặc ERROR.
I5: Không có endpoint nội bộ nào trả report mà bỏ qua cơ chế quyền tương ứng.
I6: Worker bị chiếm quyền không thể đọc mọi kho hay sửa chính sách IAM.
```

Các bất biến này giúp đánh giá một thay đổi tối ưu hóa nhanh hơn: mỗi lần muốn thêm cache, chuyển quyền hay bỏ hop mạng, có thể kiểm tra thay đổi đó có làm sai I1–I6 không.

## 12. Quy trình review trust flow trước triển khai

Một review có thể tiến hành theo thứ tự:

1. **Xác định tài sản và tác nhân:** Ai đang yêu cầu điều gì, dữ liệu nào cần bảo vệ, ai có thể bị chiếm quyền?
2. **Vẽ sơ đồ cả đường chuẩn và đường phụ:** Gateway, API, worker, DB, storage, webhook, console, backup, hệ thống đối tác.
3. **Đánh dấu ranh giới:** Chỗ nào dữ liệu từ client/đối tác được chuyển thành ngữ cảnh có thẩm quyền? Có bằng chứng gì?
4. **Ghi nguồn danh tính/quyền:** Credential có issuer, audience, scope, thời hạn nào; PDP/PEP nào chịu trách nhiệm?
5. **Tìm giả định ngầm:** Tin header, tin mạng nội bộ, nghĩ service khác đã kiểm tra, dùng quyền cũ, hoặc dùng credential chung.
6. **Đề xuất phương án đơn giản:** Bỏ biến thể không cần, chuẩn hóa hợp đồng, thu hẹp quyền, loại bypass nhưng giữ lớp bảo vệ độc lập hữu ích.
7. **Phân tích lỗi và sai lệch:** Timeout, chính sách khác phiên bản, quyền bị thu hồi, thay đổi tenant, hàng đợi chạy muộn, token sai audience.
8. **Kiểm chứng đường hợp lệ và đường trái phép:** Thử cả hoạt động chính thức, gọi trực tiếp service, đổi header, sai đối tượng và lỗi phụ thuộc.
9. **Ghi nhận trade-off:** Độ phức tạp triển khai, hiệu năng, khả dụng, rủi ro còn lại và người chịu trách nhiệm.

### Ma trận review thực tế

| Bước | Nguồn tin cậy | Điều kiện để chấp nhận | Nếu lỗi | Kiểm thử |
|---|---|---|---|---|
| Client → gateway | IdP/phiên/token hợp lệ | Xác minh đầy đủ các thuộc tính yêu cầu | Không chấp nhận danh tính | Token sai chữ ký, sai audience, hết hạn |
| Gateway → API | Ngữ cảnh từ nguồn được xác thực | Không có đường header spoofing hoặc bypass | Không cho thao tác nhạy cảm | Giả `X-User-Id`, gọi API trực tiếp |
| API → nguồn quyền | Metadata và chính sách có thẩm quyền | `ALLOW` đúng chủ thể/tài nguyên/hành động | Không trả dữ liệu | Người cùng tenant nhưng sai quyền, PDP timeout |
| API → worker | Job được xác thực, có phạm vi/hạn dùng | Quyền còn hiệu lực lúc thực hiện | Chờ/từ chối job | Sửa tenant trong message, replay, quyền thu hồi |
| Worker → DB/storage | Identity workload, quyền tối thiểu | Đúng tài nguyên/tác vụ đã duyệt | Không truy xuất ngoài phạm vi | Credential worker đọc bảng/bucket khác |
| API → client tải kết quả | Quyền với đúng bản report | Trạng thái kết quả hợp lệ, quyền hiện hành đủ | Không phát hành nội dung | Link bị lộ, tải sau thu hồi, URL hết hạn |

Để một phương án được chấp nhận, từng hàng cần có **người chịu trách nhiệm, đường lỗi và kết quả kiểm chứng**, thay vì chỉ một dấu “đã bật xác thực”.

## 13. Ví dụ ADR: chọn trust flow dễ kiểm chứng

**Bối cảnh:** Hệ thống Report API có ba tầng proxy chuyển tiếp header danh tính, worker dùng một DB credential quyền rộng, một số endpoint nội bộ có thể gọi trực tiếp và kết quả kiểm tra quyền được cache vô thời hạn để giảm tải.

| Trường | Nội dung |
|---|---|
| **Vấn đề** | Nguồn danh tính/ủy quyền không rõ; quá nhiều đường gọi và ngoại lệ khiến review khó chứng minh không đọc chéo tenant |
| **Bất biến** | Chỉ chủ thể có quyền hiện hành trên đúng report được tạo/tải; `UNKNOWN/ERROR` không phát hành dữ liệu |
| **Phương án A** | Tiếp tục chuỗi header và cache rộng, thêm một proxy kiểm tra token |
| **Phương án B** | Xác minh nguồn danh tính tại ranh giới, ràng buộc ngữ cảnh, thống nhất quyết định quyền theo tài nguyên, quyền worker hẹp, kết quả riêng tư và đóng bypass |
| **Quyết định** | Ưu tiên B vì giảm giả định ngầm, quyền quá rộng và đường đi vòng |
| **Bằng chứng** | Kiểm thử giả header, sai audience, truy cập chéo tenant, policy timeout, job chạy sau thu hồi, endpoint trực tiếp và credential worker |
| **Đánh đổi** | Cần chuẩn hóa hợp đồng, quản lý danh tính workload và bổ sung kiểm tra ở worker; có thể ảnh hưởng độ trễ/tải phụ thuộc |
| **Rủi ro còn lại** | Lỗi chính sách nghiệp vụ, cùng nguồn cấu hình sai hoặc credential bị lộ vẫn có thể gây thiệt hại; cần giám sát và quyền tối thiểu |
| **Theo dõi** | Độ trễ p95/p99, lỗi kiểm tra quyền, số đường bypass, mức quyền credential, sự kiện chéo tenant và thời gian thu hồi |

Không chọn một phương án chỉ vì sơ đồ của nó có ít hình chữ nhật hơn. Điểm đánh giá là **những quy tắc bảo mật quan trọng có rõ ràng, nhất quán và có thể kiểm chứng qua tất cả đường đi thực tế hay không**.

## 14. Bài tập ứng dụng: đơn giản hóa luồng chia sẻ báo cáo

Một ứng dụng cung cấp báo cáo doanh thu theo tenant. Luồng hiện tại:

```text
Browser
  -> Public Gateway (kiểm tra JWT nhưng không loại header X-Tenant-Id)
  -> BFF (lấy roles từ cookie khác và sửa X-User-Id)
  -> Report API (tin X-User-Id và X-Tenant-Id)
  -> Worker Queue (ghi nguyên JWT và roles)
  -> Report Worker (dùng DB superuser để đọc mọi tenant)
  -> Public Bucket (trả URL tải không hết hạn)
```

Hệ thống có thêm một endpoint `/internal/reports/{id}` mà bất kỳ service nào trong mạng nội bộ đều có thể gọi. Khi dịch vụ phân quyền lỗi, Report API dùng quyết định `ALLOW` cũ không giới hạn thời gian.

**Yêu cầu thiết kế:**

1. Chỉ ra ít nhất **sáu giả định hoặc điểm nâng độ tin cậy sai** trong luồng trên.
2. Vẽ một trust flow mới, xác định nguồn danh tính, điểm thực thi quyền, ngữ cảnh tối thiểu đi qua queue, quyền DB và cách tải báo cáo.
3. Phân biệt lớp bảo vệ nên **giữ**, lớp nên **thay cách truyền ngữ cảnh** và đường nên **đóng hoặc kiểm soát lại**.
4. Quyết định hành vi khi PDP timeout, JWT hết hạn trong lúc job đang chờ và người dùng bị thu hồi quyền trước khi tải báo cáo.
5. Viết tối thiểu năm bất biến có thể kiểm thử và đề xuất bằng chứng kiểm tra cho mỗi bất biến.

**Định hướng phân tích:**

- Không tin `X-Tenant-Id` hay `X-User-Id` do client/BFF có thể thay đổi nếu không có bằng chứng nguồn thẩm quyền. Danh tính người dùng, workload và quyền theo đối tượng cần được phân biệt.
- Không đưa raw JWT, role hoặc token quyền rộng vào queue chỉ vì “worker có thể cần”. Job nên có ID, scope và ngữ cảnh được bảo vệ; worker dùng workload identity riêng, tự kiểm tra điều kiện cần tại thời điểm xử lý.
- DB superuser và public bucket làm tăng hậu quả khi một tầng lỗi. Cần quyền DB hẹp, điều kiện dữ liệu theo tenant và kết quả nằm ở vùng riêng tư, kiểm tra quyền khi tải.
- Endpoint nội bộ không có xác thực hoặc phân quyền cần được loại bỏ hoặc đưa vào mô hình kiểm soát rõ. “Nội bộ” không tự là bằng chứng tin cậy.
- PDP timeout hoặc cache quá hạn không tự tạo `ALLOW`. Job chạy muộn cần xử lý trạng thái quyền phù hợp; khi người dùng bị thu hồi quyền, không mặc nhiên giữ đường tải còn hiệu lực.
- Tiêu chí kiểm chứng phải bao gồm giả header, giả token sai audience, truy vấn chéo tenant, endpoint trực tiếp, worker bị chiếm quyền và đường tải sau thu hồi.

## 15. Checklist: trust flow đã đủ đơn giản và an toàn?

- [ ] Đã vẽ đầy đủ đường request, job, callback, dữ liệu, quản trị và các ranh giới tin cậy?
- [ ] Phân biệt rõ danh tính người dùng, danh tính workload và quyết định quyền theo tài nguyên?
- [ ] Mọi ngữ cảnh danh tính/quyền đều có nguồn có thẩm quyền, điều kiện xác minh và phạm vi sử dụng?
- [ ] Không sử dụng header do client tự kiểm soát như bằng chứng danh tính hoặc tenant đã được cấp quyền?
- [ ] Credential, token và claim chỉ được chuyển tới thành phần thật sự cần, đúng audience, scope và thời hạn?
- [ ] Điểm quyết định quyền, điểm thực thi và nguồn thuộc tính đã được mô tả, không có “service khác đã kiểm tra” mơ hồ?
- [ ] Quyền trên từng đối tượng và tenant được kiểm tra khi thích hợp; không chỉ dựa trên việc “đã đăng nhập”?
- [ ] Có nguồn chính sách rõ ràng, cơ chế cập nhật/thu hồi và các kết quả `ALLOW/DENY/UNKNOWN/ERROR` nhất quán?
- [ ] Khi identity, PDP, cache hoặc dependency lỗi, không có đường fallback cho phép truy cập ngoài chính sách?
- [ ] Các API nội bộ, worker, CDN, object storage, console và endpoint khôi phục không tạo đường đi vòng không kiểm soát?
- [ ] Process, service account, DB và storage chỉ mang quyền cần thiết, không dùng credential quản trị chung?
- [ ] Những lớp phòng vệ có giá trị độc lập vẫn được giữ, không bị xóa chỉ để giảm số thành phần?
- [ ] Đã nhận diện các lỗi chung do header, chính sách, credential hoặc nguồn cấu hình chia sẻ?
- [ ] Có bất biến rõ cho từng ranh giới và ca kiểm thử đường hợp lệ, sai ngữ cảnh, giả mạo, lỗi và thu hồi?
- [ ] Đã cân nhắc hiệu năng, khả dụng, chi phí vận hành và ghi lại quyết định/đánh đổi trước triển khai?

**Điểm cần nhớ:** *Economy of mechanism* trong trust flow không phải rút mọi kiểm soát về một bước duy nhất. Hãy làm cho **nguồn danh tính, quyết định quyền, phạm vi credential và điểm thực thi** đơn giản đến mức có thể giải thích và kiểm chứng; loại đường đi vòng, biến đổi ngữ cảnh ngầm và ngoại lệ khó quản lý. Giữ những lớp phòng vệ bổ sung thật sự, mặc định an toàn khi thiếu bằng chứng và giới hạn quyền ở mỗi ranh giới. Cách đó vừa giảm bề mặt tấn công vừa khiến các quyết định kiến trúc có thể được đánh giá rõ ràng trước khi đưa hệ thống vào vận hành.
