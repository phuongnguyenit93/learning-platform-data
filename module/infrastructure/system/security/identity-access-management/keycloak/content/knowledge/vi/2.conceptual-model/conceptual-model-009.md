# Resource, scope, permission và policy trong Authorization Services

## 1. Từ vai trò người dùng đến quyết định trên tài nguyên

Một vai trò như `editor` cho biết trách nhiệm của người dùng, nhưng chưa diễn tả đầy đủ “được sửa tài liệu nào, bằng thao tác nào và trong điều kiện nào”. Người dùng thuộc tenant A có thể là biên tập viên nhưng vẫn không được sửa tài liệu của tenant B.

Keycloak Authorization Services cung cấp mô hình quản lý tài nguyên, phạm vi thao tác, chính sách và quyền để xây dựng kiểm soát truy cập chi tiết. Cần kết hợp mô hình này với điểm thực thi ở ứng dụng hoặc dịch vụ; tạo cấu hình trong Keycloak chưa làm API tự được bảo vệ. Kiến trúc quản lý, ra quyết định và thực thi được mô tả trong [Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/index.html).

Bài học dùng hệ thống quản lý tài liệu giả định có các thao tác đọc, sửa và phê duyệt. Các tên dưới đây là ví dụ thiết kế; không phải cấu hình có sẵn.

## 2. Bốn khái niệm cốt lõi

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Resource | Cái gì được bảo vệ? | Tài liệu `document-42` |
| Scope | Thao tác hoặc khía cạnh truy cập nào trên tài nguyên? | `read`, `edit`, `approve` |
| Policy | Những điều kiện nào phải được thỏa mãn? | Người gọi có trách nhiệm phê duyệt theo chính sách |
| Permission | Điều kiện nào được gắn với tài nguyên hoặc scope cụ thể? | Scope `approve` của tài nguyên áp dụng các policy đã chọn |

Mối quan hệ khái niệm:

```text
Policy: điều kiện có thể tái sử dụng
       ↓ được gắn vào
Permission: ràng buộc điều kiện với phạm vi được bảo vệ
       ↓ áp dụng cho
Resource hoặc Resource + Scope
```

Policy diễn tả điều kiện. Permission nối điều kiện đó với thứ cần bảo vệ. Không nên dùng hai từ này như tên gọi thay thế nhau trong tài liệu thiết kế.

## 3. Resource: mô hình của thứ được bảo vệ

Resource là một đối tượng trong mô hình phân quyền. Nó có thể đại diện cho một đối tượng nghiệp vụ cụ thể, một loại đối tượng hoặc một phạm vi được xác định theo thiết kế.

Ví dụ học tập:

```text
Resource name: document-42
Business identifier: 42
Type: document
Associated scopes: read, edit, approve
Business tenant: tenant-a
```

Những dòng trên mô tả yêu cầu, không phải schema JSON dùng trực tiếp cho API Keycloak. Khi triển khai, phải quyết định dữ liệu nào lưu trong resource của Authorization Services và dữ liệu nào tiếp tục thuộc cơ sở dữ liệu nghiệp vụ.

### Resource không đồng nghĩa một URL

Ứng dụng có thể có các đường dẫn:

```text
GET   /documents/42
PATCH /documents/42
POST  /documents/42/approval
```

Cả ba cùng liên quan tài liệu 42 nhưng yêu cầu các quyền khác nhau. Ngược lại, một thao tác nghiệp vụ có thể đi qua nhiều endpoint. Cần có ánh xạ rõ giữa yêu cầu HTTP, resource và scope; tên endpoint không tự tạo ra ánh xạ đó.

### Tài nguyên cụ thể hay theo loại?

Nếu tạo resource cho từng tài liệu, có thể cần quản lý vòng đời đồng bộ khi tạo, xóa hoặc chuyển chủ sở hữu tài liệu. Nếu mô hình chỉ theo loại tài liệu, điều kiện trên từng bản ghi vẫn cần nguồn dữ liệu và cách đánh giá thích hợp.

Hai hướng có chi phí khác nhau. Trước khi mô hình hóa hàng triệu bản ghi, cần đánh giá nhu cầu quyền, lượng thay đổi, cách cập nhật và hiệu năng. Không suy luận rằng mọi dòng dữ liệu bắt buộc phải có một resource riêng trong Keycloak.

## 4. Scope: diễn tả việc muốn làm

Trong ví dụ tài liệu:

| Scope | Ý nghĩa nghiệp vụ |
|---|---|
| `read` | Xem nội dung đã được cho phép |
| `edit` | Thay đổi nội dung trong trạng thái cho phép |
| `approve` | Phê duyệt theo quy trình |

Một scope nên có ý nghĩa đủ rõ để ứng dụng thực thi. Tên quá chung như `access` có thể không phân biệt được đọc dữ liệu với thay đổi dữ liệu. Tuy nhiên, tách scope đến mức chi tiết vượt khả năng quản trị cũng làm chính sách khó kiểm soát.

### Ba cách dùng từ scope cần phân biệt

- **Authorization scope:** thao tác hoặc phạm vi được bảo vệ trong mô hình Authorization Services.
- **OAuth scope:** giá trị giao thức thể hiện phạm vi truy cập được yêu cầu hoặc cấp theo cơ chế đã định nghĩa.
- **Client scope của Keycloak:** đối tượng cấu hình chia sẻ các mapping và cấu hình liên quan cho client.

Chúng có thể liên quan trong một tích hợp nhưng không phải cùng một đối tượng. Đặt tên `edit` cho một client scope không tự tạo permission chỉnh sửa tài liệu. Gửi `scope=edit` trong một yêu cầu bất kỳ cũng chưa chứng minh hệ thống đã đánh giá quyền `edit` trên `document-42`.

Cần mô tả rõ ở bước nào một scope được yêu cầu, được đánh giá, được đưa vào kết quả và được kiểm tra tại API.

## 5. Policy: điều kiện quyết định

Một policy biểu diễn một điều kiện có thể được sử dụng bởi nhiều permission. Ví dụ học tập:

```text
Policy A: chủ thể thuộc nhóm được phép biên tập
Policy B: chủ thể có trách nhiệm phê duyệt
Policy C: ngữ cảnh thỏa điều kiện áp dụng đã xác định
```

Việc điều kiện có thể biểu diễn bằng policy type có sẵn hay cần cơ chế khác phải được kiểm chứng theo phiên bản và mô hình dữ liệu. Không coi mọi câu tiếng Việt về nghiệp vụ là một policy có sẵn chỉ cần nhập tên vào giao diện.

Ví dụ “người gọi và tài liệu cùng tenant” cần ít nhất:

1. Tenant đáng tin của người gọi.
2. Tenant thực tế của tài liệu.
3. Quy tắc xử lý khi một trong hai giá trị thiếu hoặc mâu thuẫn.
4. Cách đưa dữ liệu vào quyết định từ nguồn được kiểm soát.

Không lấy một header do người gọi tự điền như `X-Tenant: tenant-a` rồi mặc định đó là sự thật đã được xác thực. Dữ liệu ngữ cảnh có thể ảnh hưởng trực tiếp đến quyền nên cần ranh giới tin cậy rõ ràng.

Policy tập trung cũng không làm dữ liệu luôn mới. Nếu quyết định dựa vào thông tin đã phát hành hoặc được cache, phải xác định độ trễ chấp nhận được khi role, tenant hoặc trạng thái tài liệu thay đổi.

## 6. Permission: gắn điều kiện với phạm vi bảo vệ

Authorization Services phân biệt resource-based permission và scope-based permission. Loại thứ nhất bảo vệ tài nguyên; loại thứ hai diễn tả phạm vi chi tiết hơn theo scope, có thể giới hạn vào tài nguyên được chọn. [Nguồn: Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/index.html).

Ví dụ minh họa:

| Permission | Đối tượng bảo vệ | Điều kiện mong muốn |
|---|---|---|
| `document-read-permission` | Tài liệu và scope `read` theo mô hình | Chủ thể được phép đọc trong đúng phạm vi |
| `document-edit-permission` | Tài liệu và scope `edit` | Chủ thể được phép biên tập và dữ liệu đáp ứng điều kiện |
| `document-approve-permission` | Tài liệu và scope `approve` | Chủ thể được phép phê duyệt và đáp ứng quy trình |

Tên permission giúp quản trị viên hiểu cấu hình. Quyền thực tế phụ thuộc các resource, scope và policy được chọn; một tên có chữ “approve” chưa nói lên thao tác nào đang được bảo vệ.

Đặc biệt cần kiểm tra permission có chọn đúng resource hay đang áp dụng rộng hơn dự kiến. Một cấu hình chỉ ràng buộc scope có thể có phạm vi khác cấu hình chọn cả resource và scope. Đừng dựa vào tên scope giống nhau giữa các miền nghiệp vụ để mặc định chúng có cùng chính sách.

## 7. Ghép nhiều policy và decision strategy

Khi một permission gắn nhiều policy, cần nêu rõ cách kết hợp kết quả. Tài liệu Keycloak mô tả ba strategy ở mức đánh giá các policy liên quan:

- **Unanimous:** cần mọi policy có kết quả tích cực.
- **Affirmative:** ít nhất một policy tích cực có thể đủ.
- **Consensus:** số kết quả tích cực phải lớn hơn số tiêu cực; hòa không cho phép.

Ngoài mức này, cấu hình resource server còn có thể kết hợp kết quả từ nhiều permission. Phải xem đúng tầng đang chỉnh. Chi tiết nằm trong [Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/index.html).

Ví dụ giả định chỉ xét một permission có hai policy:

```text
A = có trách nhiệm biên tập
B = thỏa điều kiện tenant
```

| A | B | A AND B mong muốn | A OR B |
|---|---|---|---|
| Cho phép | Cho phép | Cho phép | Cho phép |
| Cho phép | Từ chối | Từ chối | Cho phép |
| Từ chối | Cho phép | Từ chối | Cho phép |
| Từ chối | Từ chối | Từ chối | Từ chối |

Nếu nghiệp vụ yêu cầu A **và** B mà cấu hình kết hợp theo kiểu chỉ cần một kết quả cho phép, người có vai trò đúng nhưng sai tenant vẫn có thể được cấp quyền ở tầng đó. Một ca kiểm tra “người đúng vai trò và đúng tenant truy cập được” sẽ không phát hiện sai sót; cần cả các hàng từ chối.

Không suy luận rằng một policy trả deny luôn thắng trong mọi strategy. Phải phân tích toàn cấu trúc: policy, permission và mức kết hợp kết quả cuối.

## 8. Quản trị, ra quyết định và thực thi là ba trách nhiệm

```mermaid
flowchart LR
    ADM[Quản trị viên] --> PAP[Quản lý resource scope policy permission]
    PAP --> PDP[Đánh giá yêu cầu quyền]
    C[Client hoặc người gọi] --> PEP[Điểm bảo vệ tại API hoặc lớp truy cập]
    PEP -->|Danh tính và quyền cần kiểm tra| PDP
    PDP -->|Kết quả hoặc thông tin quyền| PEP
    PEP -->|Chỉ khi được phép| R[Tài nguyên nghiệp vụ]
```

Sơ đồ là mô hình phân quyền tổng quát:

- **PAP:** nơi quản trị cấu hình chính sách.
- **PDP:** nơi quyết định dựa trên yêu cầu và dữ liệu áp dụng.
- **PEP:** nơi thực thi việc cho phép hoặc từ chối truy cập tài nguyên.

Keycloak có thể cung cấp quản trị và quyết định tập trung; tích hợp ở PEP phải phù hợp nền tảng triển khai. [Tài liệu kiến trúc Authorization Services](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/auth-services-architecture.adoc) giải thích sự phân chia này.

Có thể thiết kế theo hướng hỏi quyền trực tiếp hoặc sử dụng token có thông tin quyền đã được cấp. Trong Authorization Services, token mang quyền được gọi là RPT. Cần hiểu thời điểm đánh giá, thời hạn và cơ chế kiểm tra của cách tích hợp cụ thể; không coi mọi access token đăng nhập thông thường đều đã chứa quyết định cho mọi resource.

## 9. Mode thực thi và đường truy cập cần được kiểm tra

Cấu hình resource server có các chế độ liên quan đến xử lý yêu cầu phân quyền. Ví dụ, permissive hoặc disabled có thể dẫn tới kết quả khác với mong muốn từ chối mặc định. Cần đọc nghĩa của mode trên đúng phiên bản trước khi triển khai.

Một cấu hình mới cũng có thể bao gồm resource, permission hoặc policy mẫu. Phải kiểm tra phạm vi các cấu hình đó trong môi trường thử, tránh để một rule rộng cấp quyền ngoài các permission nghiệp vụ vừa tạo.

Quan trọng hơn, dù kết quả đánh giá trong Keycloak đúng, đường API bỏ qua PEP vẫn có thể truy cập được. Ví dụ một gateway thực thi chính sách nhưng backend còn mở một đường truy cập trực tiếp không được kiểm soát. Ranh giới mạng, xác minh token và kiểm tra quyền ở vị trí phù hợp phải bảo đảm không có đường đi vòng.

## 10. Ánh xạ một yêu cầu đọc tài liệu

Với yêu cầu `GET /documents/42`, một luồng xử lý khái niệm có thể là:

```text
1. Xác minh danh tính và token dành cho API.
2. Tra cứu tài liệu 42 bằng mã định danh đã chuẩn hóa.
3. Xác định resource và scope read tương ứng.
4. Lấy dữ liệu ngữ cảnh từ nguồn tin cậy.
5. Đánh giá hoặc kiểm tra thông tin quyền theo cách tích hợp đã chọn.
6. Chỉ trả các trường dữ liệu được phép nếu quyền đạt yêu cầu.
```

Giả mã minh họa, độc lập ngôn ngữ:

```text
readDocument(request):
    identity = validateAccessToken(request)
    document = loadDocument(request.documentId)
    permission = checkPermission(
        identity,
        resourceFor(document),
        "read",
        trustedContextFor(document)
    )
    requireGranted(permission)
    return allowedDocumentView(document, identity)
```

Đây không phải lời gọi API Keycloak có thể sao chép nguyên văn. Mục đích là chỉ ra nơi ứng dụng gắn yêu cầu thật với mô hình quyền và nơi bắt buộc dừng khi quyền không được cấp.

Kiểm tra quyền và thay đổi dữ liệu cũng cần tính tới tính nhất quán. Nếu trạng thái tài liệu đổi sau quyết định nhưng trước khi cập nhật, ứng dụng cần cơ chế xử lý nghiệp vụ phù hợp; chính sách tập trung không tự loại bỏ cuộc đua dữ liệu.

## 11. Kiểm thử theo ma trận quyền

Một bộ dữ liệu thử cho tài liệu thuộc tenant A:

| Chủ thể | Vai trò | Tenant | Thao tác | Kết quả mong muốn trong ví dụ |
|---|---|---|---|---|
| Người đọc A | Reader | A | `read` | Cho phép |
| Người đọc A | Reader | A | `edit` | Từ chối |
| Biên tập viên A | Editor | A | `edit` | Cho phép nếu trạng thái cho sửa |
| Biên tập viên B | Editor | B | `edit` | Từ chối |
| Người phê duyệt A | Approver | A | `approve` | Theo quy trình phê duyệt đã định nghĩa |
| Chủ thể thiếu thông tin tenant | Bất kỳ | Thiếu | `read` | Theo quy tắc từ chối đã thiết kế |

Công cụ Evaluate của Authorization Services giúp mô phỏng quyết định với danh tính và ngữ cảnh chọn trước. Tuy nhiên, cần thêm kiểm tra trên đường API thật để xác minh mapping resource/scope, token, dữ liệu ngữ cảnh và PEP cùng hoạt động đúng.

Những ca cần thêm gồm tài nguyên không tồn tại, scope không khai báo, token sai audience, service account, policy thay đổi và thành phần ra quyết định tạm thời không khả dụng. Hành vi khi lỗi phải được xác định trước, tránh vô tình biến lỗi gọi hệ thống quyền thành cho phép truy cập.

## 12. Dấu hiệu của một mô hình rõ ràng

Một thiết kế có thể đánh giá được cần trả lời:

- Resource đại diện cho đối tượng nào và ai quản lý vòng đời?
- Scope biểu diễn thao tác gì và được ánh xạ từ yêu cầu nào?
- Policy lấy thông tin từ đâu, có đáng tin và đủ mới không?
- Permission bảo vệ phạm vi nào và dùng strategy nào?
- PEP nằm ở đâu và có đường truy cập nào bỏ qua được không?
- Quyền thay đổi thì các quyết định hoặc token cũ còn được sử dụng bao lâu?

Khi trả lời được các câu hỏi này bằng cấu hình và ca kiểm tra cụ thể, bốn khái niệm resource, scope, permission và policy trở thành mô hình kiểm soát truy cập có thể vận hành thay vì chỉ là các mục trong giao diện quản trị.