# Scope là yêu cầu quyền và không phải toàn bộ mô hình phân quyền

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Scope và tài nguyên**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Các khái niệm trong bài không phụ thuộc Java, Spring hay Spring Security.

Trong OAuth 2.0, client gửi **scope** trong authorization request để nêu những quyền hoặc phạm vi truy cập mà ứng dụng cần. Authorization server xem xét yêu cầu đó cùng danh tính client, người dùng, consent và chính sách của hệ thống, rồi quyết định cấp phạm vi nào. Resource server/API nhận access token và thực thi chính sách truy cập trên tài nguyên cụ thể.

Scope vì thế là một phần của mô hình ủy quyền, không phải toàn bộ mô hình. Một scope như `projects.read` có thể cho phép gọi chức năng đọc dự án, nhưng không tự chứng minh người dùng được đọc mọi dự án. API vẫn phải kiểm tra quyền trên từng đối tượng, tenant, quan hệ sở hữu, trạng thái dữ liệu và ngữ cảnh của yêu cầu.

Sau bài học, người học có thể:

- Giải thích scope là yêu cầu quyền do client nêu và phân biệt scope được yêu cầu với scope thực tế được cấp.
- Phân biệt scope OAuth, scope OIDC, audience/resource và consent.
- Giải thích vì sao scope không thay thế role, permission hay chính sách phân quyền nghiệp vụ.
- Kết hợp token đã xác minh với quy tắc RBAC, ABAC hoặc quan hệ tài nguyên để đưa ra quyết định truy cập.
- Thiết kế scope tối thiểu, có ý nghĩa rõ ràng và phù hợp với từng API, client và loại grant.

## Scope trong OAuth 2.0 là gì?

Scope là một chuỗi được client đưa vào yêu cầu authorization để chỉ ra phạm vi truy cập mà client muốn được cấp. Ví dụ:

```text
scope=projects.read projects.comment
```

Trong ví dụ này, client yêu cầu quyền đọc dự án và thêm bình luận. Authorization server có thể cấp toàn bộ, cấp một tập con, hoặc từ chối yêu cầu theo chính sách và consent. Client không được coi việc gửi scope là bằng chứng rằng quyền đó đã được cấp.

Trong OAuth 2.0, giá trị scope được biểu diễn bằng một hoặc nhiều chuỗi phân tách bằng dấu cách. Ý nghĩa của từng scope do authorization server và resource server thống nhất trong hợp đồng triển khai. OAuth không định nghĩa sẵn rằng `read` luôn là quyền đọc, `admin` luôn có nghĩa quản trị, hoặc một scope cụ thể tự động bao hàm scope khác. Tên scope chỉ có ý nghĩa khi hệ thống định nghĩa rõ hành động, tài nguyên, audience và điều kiện áp dụng.

Một số ví dụ scope do ứng dụng hoặc API định nghĩa:

| Scope | Ý nghĩa có thể được hệ thống quy định |
|---|---|
| `projects.read` | Yêu cầu quyền đọc thông tin dự án qua API tương ứng. |
| `projects.write` | Yêu cầu quyền tạo hoặc cập nhật dự án theo chính sách API. |
| `invoices.read` | Yêu cầu quyền đọc hóa đơn. |
| `payments.initiate` | Yêu cầu quyền khởi tạo thanh toán; API vẫn cần kiểm tra giới hạn và điều kiện nghiệp vụ. |
| `users.profile.read` | Yêu cầu quyền đọc một phần hồ sơ người dùng theo hợp đồng của API. |

Các chuỗi trên chỉ là ví dụ. Tổ chức cần tài liệu hóa scope, API áp dụng, hành động được phép, đối tượng chịu tác động và cách xử lý khi scope bị thiếu. Không nên suy ra quyền từ tên scope theo quy ước không được thống nhất.

## Scope được yêu cầu và scope được cấp

Authorization request mô tả điều client muốn. Authorization server mới là bên quyết định điều gì được cấp. Phạm vi được cấp có thể bị giới hạn bởi:

- Quyền mà client registration được phép yêu cầu.
- Chính sách của tổ chức, tenant hoặc loại tài khoản.
- Quyền người dùng thực sự có đối với tài nguyên.
- Consent của người dùng và các yêu cầu pháp lý/chính sách.
- Mức xác thực, thiết bị, rủi ro hoặc điều kiện ngữ cảnh.
- Grant type đang sử dụng và chính sách của authorization server.

Ví dụ client gửi yêu cầu:

```http
GET {authorization_endpoint}?
  response_type=code&
  client_id=project-app&
  redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&
  scope=openid%20profile%20projects.read%20projects.write&
  state={random-state}&
  code_challenge={challenge}&
  code_challenge_method=S256
```

Người dùng có thể chỉ chấp thuận `projects.read`, hoặc provider có thể chỉ cấp phạm vi mà client được phép yêu cầu. Token response và access token sẽ phản ánh quyền được cấp theo hợp đồng của provider. Client phải sử dụng phạm vi thực tế này, không được giả định rằng mọi scope đã yêu cầu đều có mặt.

Khi access token là JWT, phạm vi có thể được thể hiện bằng claim `scope` hoặc cấu trúc quyền theo profile mà hệ thống sử dụng. Với opaque token, resource server có thể lấy thông tin scope qua introspection endpoint. Một số hệ thống không trả scope theo cách client có thể đọc trực tiếp; API vẫn cần áp dụng hợp đồng xác minh và quyền đã thống nhất.

Không phải mọi token đều có scope giống nhau. Token phát hành cho grant Client Credentials thường đại diện cho client/workload chứ không phải người dùng cuối. Token theo delegated authorization có thể thể hiện quyền trong ngữ cảnh người dùng. API cần biết token đại diện cho ai và loại grant nào đã tạo ra nó trước khi diễn giải scope.

## Scope OIDC và scope dành cho API

OpenID Connect định nghĩa một số scope tiêu chuẩn để client yêu cầu claim về người dùng. Scope `openid` là bắt buộc để yêu cầu được xem là yêu cầu OIDC. Các scope thường gặp gồm:

| Scope OIDC | Nhóm thông tin có thể được yêu cầu |
|---|---|
| `openid` | Kích hoạt yêu cầu xác thực OIDC và việc phát hành ID token. |
| `profile` | Claim hồ sơ như tên, biệt danh, ảnh đại diện hoặc thông tin hồ sơ khác theo đặc tả. |
| `email` | Claim email và trạng thái xác minh email nếu provider có và được phép trả. |
| `address` | Claim địa chỉ. |
| `phone` | Claim số điện thoại và trạng thái xác minh nếu có. |
| `offline_access` | Yêu cầu quyền nhận refresh token để truy cập khi người dùng không hiện diện; provider có thể áp dụng consent hoặc điều kiện bổ sung. |

Các scope OIDC yêu cầu nhóm claim, nhưng không bảo đảm mọi claim đều xuất hiện trong ID token hoặc UserInfo response. Dữ liệu có thể không tồn tại, người dùng có thể không đồng ý chia sẻ, hoặc provider có thể giới hạn theo chính sách. RP cần xử lý claim bị thiếu và không tự gán giá trị mặc định có ý nghĩa bảo mật.

Scope API như `projects.read` hoặc `payments.initiate` có mục tiêu khác: mô tả quyền gọi một nhóm chức năng của resource server. Một authorization request có thể kết hợp scope OIDC và scope API, nhưng client cần hiểu dữ liệu định danh và quyền truy cập là hai loại thông tin khác nhau.

Không dùng `profile` hoặc `email` làm quyền gọi API; cũng không dùng `projects.read` để suy ra danh tính người dùng. ID token giúp RP xác minh kết quả xác thực; access token cho phép API xác minh quyền truy cập theo audience và chính sách.

## Scope, audience và resource là các chiều khác nhau

Scope cho biết client muốn thực hiện hành động nào. Audience hoặc resource cho biết token được phát hành để bên nhận nào sử dụng. Hai yếu tố này cần đi cùng nhau để hạn chế token bị dùng sai API.

Ví dụ, `projects.read` có thể có nghĩa đọc dự án trong API quản lý dự án. Nếu cùng một chuỗi scope xuất hiện ở một API khác, nó không tự động mang cùng ý nghĩa. API phải xác minh token được phát hành cho chính mình và diễn giải scope theo hợp đồng của mình.

| Thành phần | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Scope | Client yêu cầu được phép làm gì? | `projects.read` |
| Audience (`aud`) | Token dành cho resource server hoặc bên nhận nào? | `https://api.example/projects` |
| Resource indicator | Client đang yêu cầu token cho tài nguyên/API nào? | `resource=https://api.example/projects` |
| Subject (`sub`) | Token đại diện cho chủ thể nào, nếu có? | Định danh người dùng do issuer cấp |
| Client (`client_id` hoặc claim tương đương) | Ứng dụng nào đã yêu cầu token? | `project-app` |

Resource Indicators for OAuth 2.0 (RFC 8707) định nghĩa tham số `resource` để client chỉ rõ tài nguyên mà token được yêu cầu. Authorization server có thể dùng thông tin này để phát hành token có audience phù hợp. Việc hỗ trợ và cách ánh xạ `resource` sang audience phụ thuộc provider. Không phải mọi hệ thống đều dùng tham số này; một số dùng cấu hình client, scope hoặc quy tắc riêng để xác định audience.

API cần từ chối token có audience không dành cho mình, ngay cả khi token chứa scope có tên giống quyền API cần. Tương tự, token có audience đúng nhưng thiếu scope cần thiết vẫn phải bị từ chối. Kiểm tra audience và scope giải quyết hai câu hỏi độc lập.

## Consent không đồng nghĩa với scope hoặc quyền nghiệp vụ

Consent là sự chấp thuận của người dùng đối với việc client truy cập một số thông tin hoặc quyền, theo cách provider trình bày. Scope là cách client yêu cầu phạm vi; authorization server quyết định cấp; consent là một yếu tố trong quyết định đó. Không phải mọi grant đều có người dùng tương tác hoặc cần màn hình consent: Client Credentials thường đại diện cho workload và dựa vào chính sách quản trị của tổ chức.

Một số điểm cần phân biệt:

- Người dùng bấm “Chấp thuận” không có nghĩa API sẽ cho phép mọi thao tác trên mọi bản ghi. API vẫn áp dụng quyền nghiệp vụ.
- Client yêu cầu scope không có nghĩa người dùng đã consent hoặc provider đã cấp scope đó.
- Consent có thể được cấp trước đó, bị giới hạn theo client, thay đổi hoặc thu hồi tùy chính sách provider.
- Provider có thể cấp scope ít hơn yêu cầu. Client phải xử lý kết quả thiếu quyền và không được tự giả định consent.
- Quyền được cấp cho client không nhất thiết là quyền mà mọi người dùng của ứng dụng đều có. Với delegated access, API cần đánh giá cả client và subject.

Consent cần được thiết kế minh bạch: nêu ứng dụng nào yêu cầu, thông tin hoặc hành động nào cần quyền, mục đích sử dụng và cách người dùng có thể thay đổi lựa chọn khi hệ thống hỗ trợ. Yêu cầu scope tối thiểu giúp người dùng hiểu và giảm thiệt hại nếu token bị lộ.

## Scope không phải role hay permission đầy đủ

Scope thường là một quyền ở mức API hoặc nhóm hành động. Mô hình phân quyền của ứng dụng có thể cần nhiều dữ liệu và quy tắc hơn, chẳng hạn role, quyền trên tài nguyên, tenant, quan hệ giữa người dùng và đối tượng, trạng thái nghiệp vụ hoặc ngữ cảnh thời gian.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Scope | Phạm vi truy cập được cấp cho client/token theo hợp đồng OAuth | `projects.read` |
| Role | Nhóm trách nhiệm hoặc vai trò trong một tổ chức/ứng dụng | `project_manager`, `auditor` |
| Permission | Hành động cụ thể trên loại tài nguyên hoặc đối tượng | `project:read`, `invoice:approve` |
| Policy | Quy tắc kết hợp chủ thể, hành động, tài nguyên và ngữ cảnh để quyết định cho phép hay từ chối | Chỉ quản lý dự án thuộc tenant của mình mới được cập nhật dự án đang hoạt động |

Các mô hình thường gặp:

- **RBAC (Role-Based Access Control):** gán role cho người dùng hoặc nhóm; role tập hợp các permission. API có thể dùng scope để giới hạn chức năng ở mức token, sau đó kiểm tra role/permission trong hệ thống nghiệp vụ.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính của chủ thể, tài nguyên, hành động và môi trường, ví dụ tenant, mức phân loại dữ liệu, thời gian hoặc trạng thái thiết bị.
- **ReBAC (Relationship-Based Access Control):** quyết định dựa trên quan hệ giữa chủ thể và tài nguyên, ví dụ người dùng là thành viên dự án, chủ sở hữu tài liệu hoặc người được chia sẻ.

Scope không nhất thiết ánh xạ một-một sang role. Một người dùng có thể mang nhiều role nhưng access token chỉ có scope giới hạn theo yêu cầu client. Ngược lại, scope rộng không có nghĩa người dùng có role hoặc quan hệ cho phép thao tác trên mọi tài nguyên.

## API đưa ra quyết định truy cập như thế nào?

API cần tách hai giai đoạn:

1. **Xác minh token:** kiểm tra token được phát hành bởi issuer tin cậy, chữ ký hoặc introspection hợp lệ, audience dành cho API, thời hạn và trạng thái phù hợp. Với token JWT, API cần xác minh chữ ký và claim theo profile access token; với opaque token, API dùng introspection hoặc cơ chế được provider quy định.
2. **Ủy quyền nghiệp vụ:** xác định subject/client, kiểm tra scope hoặc permission cần thiết, rồi đánh giá role, tenant, quan hệ sở hữu và các điều kiện policy trên tài nguyên được yêu cầu.

Ví dụ, endpoint `GET /projects/{projectId}` có thể yêu cầu scope `projects.read`. Nhưng sau khi scope hợp lệ, API vẫn phải xác định dự án có tồn tại, thuộc tenant nào, người gọi có quan hệ thành viên hay không và dữ liệu nào được phép trả về.

```mermaid
flowchart TD
    R[API nhận request và access token] --> V{Token hợp lệ?}
    V -->|Không| D1[Từ chối: 401 Unauthorized]
    V -->|Có| A{Audience dành cho API?}
    A -->|Không| D1
    A -->|Có| S{Có scope/permission cần thiết?}
    S -->|Không| D2[Từ chối: 403 Forbidden]
    S -->|Có| P{Policy cho subject và resource cho phép?}
    P -->|Không| D2
    P -->|Có| OK[Cho phép và trả dữ liệu]
```

Sơ đồ là cách tổ chức logic tham khảo. API có thể trả mã lỗi khác theo hợp đồng, nhưng cần phân biệt lỗi xác thực token với trường hợp danh tính hợp lệ nhưng không được phép thực hiện hành động. Không tiết lộ thông tin nhạy cảm về tài nguyên khi từ chối.

### Ví dụ: đọc dự án trong tenant

Giả sử access token đã được xác minh và có các thông tin theo hợp đồng:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "https://api.example/projects",
  "scope": "projects.read",
  "exp": 1893456000
}
```

API có thể xác định:

- Issuer có phải provider được tin cậy không?
- Audience có đúng API quản lý dự án không?
- Token còn hiệu lực không?
- Scope có chứa `projects.read` không?
- `user-1842` có thuộc tenant sở hữu `project-42` không?
- Người dùng có quan hệ hoặc permission cho phép xem dự án đó không?

Nếu mọi kiểm tra token đều đạt nhưng người dùng không thuộc tenant của dự án, API vẫn từ chối. Đây là ví dụ cho thấy scope cho phép đi đến một chức năng, còn policy quyết định quyền trên đối tượng cụ thể.

## Thiết kế scope theo nguyên tắc quyền tối thiểu

Một bộ scope tốt cần đủ rõ để client yêu cầu đúng quyền và API thực thi nhất quán, nhưng không chia quá vụn khiến việc quản trị khó khăn. Có thể áp dụng các nguyên tắc:

1. **Gắn scope với API và hành động có ý nghĩa.** Tên scope nên mô tả hành động hoặc nhóm hành động mà resource server hiểu, ví dụ `reports.read`.
2. **Giới hạn theo audience/resource.** Không dùng một access token có thể gọi mọi API nếu ứng dụng chỉ cần một API. Yêu cầu token dành cho resource cụ thể khi provider hỗ trợ.
3. **Tách quyền đọc và ghi khi rủi ro khác nhau.** Ví dụ `documents.read` và `documents.write` giúp ứng dụng chỉ yêu cầu thao tác cần thiết.
4. **Không cấp scope quản trị mặc định.** Các quyền nhạy cảm như xóa, phê duyệt hoặc quản trị nên có scope riêng, chính sách bổ sung và xác thực tăng cường khi phù hợp.
5. **Giới hạn theo client và grant.** Client public, client confidential, workload và ứng dụng người dùng có thể cần các quyền khác nhau.
6. **Không nhúng quyền theo người dùng vào tên scope nếu không cần thiết.** Quyền theo bản ghi, tenant và quan hệ thường nên được API quyết định bằng dữ liệu policy.
7. **Tài liệu hóa semantics.** Ghi rõ API nào hiểu scope, hành động nào được phép, scope có thể kết hợp ra sao và trường hợp nào vẫn cần kiểm tra bổ sung.
8. **Rà soát và thu hồi quyền.** Loại bỏ scope không còn dùng, giới hạn thời hạn token và xem xét lại consent/ủy quyền khi quyền thay đổi.

### Incremental authorization

Ứng dụng không nhất thiết phải xin mọi scope ngay lần đăng nhập đầu tiên. Với incremental authorization, client có thể yêu cầu thêm scope khi người dùng thực sự sử dụng một tính năng cần quyền mới. Provider có thể yêu cầu consent bổ sung. Cách làm này giúp giải thích rõ mục đích và tránh yêu cầu quyền quá rộng ngay từ đầu.

Ví dụ ứng dụng lịch ban đầu chỉ cần `openid profile`. Khi người dùng bật tính năng tạo sự kiện, ứng dụng mới yêu cầu scope API `calendar.events.write`. Nếu người dùng từ chối, ứng dụng vẫn có thể cung cấp các tính năng không cần quyền đó.

Client phải xử lý trường hợp người dùng từ chối hoặc provider không cấp scope bổ sung. Không nên lặp lại prompt liên tục để gây áp lực hoặc vô hiệu hóa lựa chọn từ chối của người dùng.

## Các lỗi thiết kế scope thường gặp

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Coi scope được yêu cầu là scope đã cấp | Client cho rằng có quyền dù provider đã giới hạn hoặc từ chối một phần. | Đọc token response hoặc thông tin quyền được cấp theo hợp đồng; API kiểm tra scope thực tế. |
| Dùng một scope `admin` quá rộng cho nhiều chức năng | Token bị lộ có thể mở rộng phạm vi thiệt hại. | Tách quyền theo hành động và tài nguyên; giới hạn audience, thời hạn và client. |
| Cho rằng scope thay thế role hoặc quyền trên bản ghi | Người có scope có thể truy cập tài nguyên của tenant/người khác. | Kiểm tra RBAC/ABAC/ReBAC và quyền sở hữu ở API. |
| Không kiểm tra audience | Token có scope phù hợp nhưng được phát hành cho API khác vẫn bị chấp nhận. | Kiểm tra audience/resource trước khi xử lý quyền. |
| Dùng scope OIDC như quyền API | Claim hồ sơ hoặc email bị hiểu nhầm thành quyền truy cập tài nguyên. | Tách scope OIDC với scope API và dùng đúng loại token ở đúng nơi. |
| Coi consent là ủy quyền nghiệp vụ cuối cùng | Người dùng chấp thuận chia sẻ dữ liệu nhưng ứng dụng bỏ qua policy trên tài nguyên. | Consent là một đầu vào cấp quyền; API vẫn thực thi policy ở mỗi request. |
| Không phân biệt token user-delegated và client-only | API gán nhầm hành động workload cho người dùng hoặc ngược lại. | Kiểm tra grant, subject và client context theo profile token. |
| Yêu cầu scope quá rộng từ đầu | Người dùng khó hiểu mục đích, tăng rủi ro nếu token bị lộ. | Áp dụng quyền tối thiểu và incremental authorization. |

## Tình huống tổng hợp

Một ứng dụng quản lý dự án có chức năng đọc dự án, cập nhật nội dung và phê duyệt ngân sách. Ứng dụng cần truy cập API dự án và API tài chính.

1. Ở lần đăng nhập đầu, client yêu cầu `openid profile` để xác thực và hiển thị hồ sơ cơ bản.
2. Khi người dùng mở danh sách dự án, client yêu cầu access token dành cho API dự án với scope `projects.read`.
3. Khi người dùng chỉnh sửa dự án, ứng dụng yêu cầu thêm `projects.write` theo chính sách incremental authorization và consent của provider.
4. API dự án xác minh issuer, audience, thời hạn và scope; sau đó kiểm tra người dùng thuộc tenant của dự án và có role/permission chỉnh sửa.
5. Khi người dùng mở tính năng phê duyệt ngân sách, ứng dụng yêu cầu quyền phù hợp cho API tài chính, chẳng hạn `budgets.approve`. API tài chính kiểm tra audience riêng, scope, hạn mức, vai trò phê duyệt và quy tắc tách nhiệm vụ.
6. Nếu token dự án bị gửi nhầm đến API tài chính, audience không khớp nên API tài chính từ chối. Nếu token có scope `budgets.approve` nhưng người dùng không được gán quyền phê duyệt cho ngân sách cụ thể, API vẫn từ chối.

Thiết kế này tách ba lớp: xác thực người dùng bằng OIDC, cấp phạm vi truy cập bằng OAuth scope và thực thi quyền nghiệp vụ tại từng API. Không lớp nào tự thay thế hai lớp còn lại.

## Nguyên tắc ghi nhớ

- Scope là yêu cầu quyền do client nêu; authorization server quyết định phạm vi thực tế được cấp.
- Scope OIDC như `openid`, `profile`, `email` yêu cầu xác thực hoặc claim người dùng; scope API mô tả quyền gọi chức năng của resource server.
- Scope, audience/resource, consent, role, permission và policy là các khái niệm liên quan nhưng không đồng nhất.
- API phải xác minh access token, issuer, audience, thời hạn và trạng thái; sau đó kiểm tra scope cùng quyền nghiệp vụ trên từng tài nguyên.
- Quyền tối thiểu, audience riêng, scope có ý nghĩa rõ ràng và incremental authorization giúp giảm phạm vi thiệt hại khi token bị lộ.
- Một token có scope phù hợp vẫn có thể bị từ chối nếu subject không có quyền trên tài nguyên cụ thể hoặc ngữ cảnh không đáp ứng policy.
