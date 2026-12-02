# Danh tính người dùng, ứng dụng và dịch vụ trong một lời gọi

Một lời gọi API có thể bắt đầu khi nhân viên bấm “Xác nhận đơn hàng” trên ứng dụng web, đi qua API gateway, được xử lý bởi dịch vụ bán hàng và gọi tiếp dịch vụ kho. Khi quan sát toàn bộ chuỗi, câu hỏi **“Ai đang gọi API?”** không còn chỉ có một đáp án:

- **Người dùng** là ai và họ đang hành động trong tổ chức nào?
- **Ứng dụng/client** nào đại diện cho người dùng để gọi API?
- **Dịch vụ/workload** nào đang thực sự mở kết nối và gửi request đến backend?
- **Chủ thể nào được cấp quyền** thực hiện thao tác nghiệp vụ trên đơn hàng cụ thể?
- Nếu dịch vụ A gọi dịch vụ B, B đang thực hiện công việc **thay mặt người dùng**, hay theo **quyền riêng của dịch vụ A**?

Những danh tính này có thể cùng hiện diện, nhưng **không thể đánh đồng**. Một ứng dụng đã được nhận diện không chứng minh người dùng đã đăng nhập; một microservice có chứng chỉ mTLS hợp lệ không tự có quyền xem mọi đơn hàng; một token mang thông tin người dùng không có nghĩa mọi dịch vụ phía sau đều được phép sử dụng token đó.

Bài học **“Danh tính người dùng, ứng dụng và dịch vụ trong một lời gọi”** thuộc chương **Danh tính, xác thực và thông tin bí mật** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu là xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, bao gồm ngữ nghĩa request–response, HTTP, bảo mật, độ tin cậy và khả năng tương thích. Bài tập trung vào phân biệt các loại danh tính, cách truyền ngữ cảnh có thể tin cậy và cách ra quyết định phân quyền; đây không phải hướng dẫn triển khai một nhà cung cấp danh tính cụ thể.

Sau bài học, bạn cần có khả năng:

1. Phân biệt **người dùng**, **ứng dụng OAuth/client**, **service account/workload** và **tài nguyên nghiệp vụ**.
2. Giải thích vì sao **xác thực**, **ủy quyền**, **phân quyền** và **truy vết tác nhân** là những trách nhiệm khác nhau.
3. Chọn mô hình phù hợp giữa **user-delegated access** và **application/service-only access**.
4. Hiểu danh tính nào đi qua HTTP token, kết nối mTLS và ngữ cảnh nội bộ đáng tin.
5. Phát hiện các lỗi như tin `X-User-Id` do client tự gửi, forward token sai audience hoặc chỉ kiểm tra scope mà bỏ qua quyền trên đối tượng.
6. Thiết kế hợp đồng API và audit log không nhập nhằng khi một dịch vụ gọi dịch vụ khác hoặc xử lý bất đồng bộ.

## 1. Một request có thể mang nhiều danh tính cùng lúc

Giả sử nhân viên `usr_17` dùng ứng dụng Sales Portal để xác nhận đơn `ord_517` của tổ chức `org_a`. Ứng dụng gọi Orders API qua gateway; Orders API gọi Inventory API để kiểm tra tồn kho.

~~~mermaid
flowchart LR
    U["Người dùng<br/>usr_17"] -->|"đăng nhập & thao tác"| C["Sales Portal<br/>OAuth client: sales-portal"]
    C -->|"Bearer token dành cho Orders API"| G["API Gateway"]
    G -->|"chuyển request đã xác thực"| O["Orders Service<br/>workload: orders-api"]
    O -->|"gọi theo ngữ cảnh hợp lệ"| I["Inventory Service<br/>workload: inventory-api"]
    O --> D[("Orders DB")]
    I --> W[("Inventory DB")]
~~~

Trong sơ đồ:

| Khái niệm | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| **End user** | `usr_17` | Người dùng thực hiện hành động trên giao diện |
| **Client application** | `sales-portal` | Ứng dụng được đăng ký để dùng cơ chế cấp quyền/token |
| **Calling workload** | `orders-api` | Dịch vụ thực hiện lời gọi tới Inventory API |
| **Target service** | `inventory-api` | Dịch vụ tiếp nhận request phía sau |
| **Tenant/organization** | `org_a` | Phạm vi dữ liệu và chính sách nghiệp vụ |
| **Business resource** | `ord_517` | Đối tượng mà hành động tác động lên |
| **Operation** | Xác nhận đơn, giữ hàng | Hành vi cần kiểm tra quyền |

Người dùng, ứng dụng và dịch vụ là **những vai trò khác nhau trong cùng một luồng**, không phải các chuỗi ID có thể dùng thay thế. Một request có thể thiếu danh tính người dùng, chẳng hạn công việc chạy mỗi đêm; hoặc không có OAuth client ID nếu hệ thống dùng một giao thức xác thực khác. Tuy nhiên, luôn cần xác định **chủ thể đang được tin cậy và quyền được cấp theo cơ chế cụ thể**.

### Câu hỏi “ai?” có ít nhất ba lớp

1. **Ai yêu cầu về mặt nghiệp vụ?** Ví dụ nhân viên `usr_17` muốn xác nhận đơn.
2. **Ai được nhận diện tại ranh giới HTTP hiện tại?** Ví dụ gateway xác thực access token; Inventory API xác thực service `orders-api`.
3. **Ai chịu trách nhiệm/được ghi nhận trong audit?** Ví dụ người khởi tạo là `usr_17`, ứng dụng là `sales-portal` và workload thực hiện là `orders-api`.

Không nên chỉ có một trường `userId` rồi lặp giá trị đó qua mọi hop. Nó không đủ để diễn tả request từ máy chạy lịch, từ ứng dụng bên thứ ba hay từ dịch vụ hoạt động thay mặt người dùng.

## 2. Phân biệt xác thực, ủy quyền và phân quyền

Các thuật ngữ bảo mật dễ bị dùng lẫn:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication — xác thực** | Thực thể đã chứng minh danh tính bằng cơ chế nào? | Kiểm tra chữ ký/token, phiên đăng nhập, mTLS |
| **Authorization — quyết định quyền** | Chủ thể đã xác thực có được phép thực hiện hành động trên tài nguyên này không? | `usr_17` được phép xác nhận `ord_517`? |
| **Delegation — ủy quyền thay mặt** | Ứng dụng/dịch vụ có được sử dụng quyền đã giới hạn của người dùng/chủ thể khác không? | Sales Portal gọi Orders API thay mặt `usr_17` |
| **Impersonation — mạo danh có kiểm soát** | Hệ thống có được vận hành như thể là chủ thể khác theo một chính sách minh bạch không? | Hỗ trợ kỹ thuật truy cập tài khoản theo quy trình được cấp phép |
| **Auditing — kiểm toán/truy vết** | Ai khởi tạo, ai thực thi, ai được tác động và vì sao? | Ghi actor, subject, client, service, resource, quyết định quyền |

Trong thực tế, “authentication” và “authorization” có thể được giao cho nhiều thành phần phối hợp. Nhưng **một danh tính được xác thực chưa đủ để cho phép mọi thao tác**.

Ví dụ, token có scope `orders:write` chưa đủ chứng minh người dùng được sửa mọi đơn của mọi tenant. Orders API phải kiểm tra ít nhất:

- Token có hợp lệ với **Orders API** không?
- Chủ thể và ứng dụng có thẩm quyền đối với thao tác này không?
- `ord_517` có thuộc `org_a` và đang ở trạng thái có thể xác nhận không?
- Người dùng có vai trò/quyền phù hợp trong `org_a` không?
- Có giới hạn theo bộ phận, chủ sở hữu, số tiền hoặc quy trình phê duyệt không?

Đó là phân quyền trên **đối tượng cụ thể**, thường gọi là object-level authorization. Bỏ qua nó dễ dẫn đến **BOLA/IDOR**, khi caller đoán được ID tài nguyên của người khác và truy cập được dù token hợp lệ.

## 3. Danh tính người dùng: ai thực sự khởi xướng nghiệp vụ?

Người dùng thường có ID nội bộ ổn định, chẳng hạn `usr_17`, được một hệ thống danh tính hoặc ứng dụng có thẩm quyền cấp phát.

Ví dụ hồ sơ nghiệp vụ:

~~~json
{
  "userId": "usr_17",
  "displayName": "Nguyễn An",
  "organizationId": "org_a",
  "roles": ["sales-operator"]
}
~~~

**`displayName` và email không nên là khóa danh tính lâu dài**: chúng có thể đổi hoặc trùng. API tích hợp nên tham chiếu bằng ID có phạm vi đã xác định và biết **issuer nào có thẩm quyền** cấp ID.

### Cần phân biệt người đăng nhập với người bị tác động

Nhân viên `usr_17` có thể đặt đơn **cho khách hàng** `cus_104`. Hai chủ thể khác nhau:

~~~json
{
  "requestedByUserId": "usr_17",
  "customerId": "cus_104",
  "orderId": "ord_517"
}
~~~

Không được hiểu `customerId` là người đã xác thực hoặc người gọi API. `customerId` là tham chiếu nghiệp vụ, còn `requestedByUserId` (nếu được chấp nhận trong schema) cần được tạo/kiểm chứng từ **ngữ cảnh đáng tin cậy**, không đơn thuần tin chuỗi client khai báo.

### Người dùng không phải lúc nào cũng hiện diện

Một job đồng bộ tồn kho chạy định kỳ có thể không có người dùng cuối. Nếu API yêu cầu mọi lời gọi đều có `userId`, đội triển khai dễ tạo ra “người dùng giả” như `system-user` với quyền quá rộng và audit nhập nhằng.

Trong trường hợp máy–máy, nên hỗ trợ **workload/service identity thực sự** và ghi rõ hành động do job/dịch vụ nào khởi tạo. Nếu có người dùng lịch sử đã yêu cầu một job bất đồng bộ, cần giữ thông tin nguồn gốc đó như **dữ liệu audit đã được bảo vệ**, không tự coi token người dùng còn hiệu lực vô thời hạn.

## 4. Danh tính ứng dụng/client: phần mềm nào đang sử dụng API?

Trong OAuth 2.0, **client** là ứng dụng yêu cầu hoặc sử dụng quyền truy cập vào tài nguyên được bảo vệ. Nó có thể là:

- SPA/web frontend được dùng bởi người dùng.
- Ứng dụng native/mobile.
- Backend for Frontend (BFF).
- Dịch vụ server-to-server được đăng ký như một OAuth client.
- Ứng dụng đối tác truy cập theo hợp đồng riêng.

Một **client ID** thường là mã nhận diện của client trong hệ thống cấp quyền, ví dụ `sales-portal`. **Client ID không mặc nhiên là bí mật** và không đủ để xác thực một confidential client. Phải phân biệt client được nhận diện với **client authentication** (khi cơ chế cấp quyền đòi xác thực client).

### Public client và confidential client

| Loại | Ví dụ | Điểm quan trọng |
| --- | --- | --- |
| Public client | SPA, mobile app trong môi trường người dùng kiểm soát | Không thể giữ client secret dùng chung một cách đáng tin |
| Confidential client | Backend có nơi lưu trữ bí mật/khóa an toàn | Có thể xác thực client theo phương thức được hỗ trợ |
| Workload là OAuth client | Batch processor hoặc service backend | Có thể xin token theo quyền ứng dụng, không có end user |

Không nên nhúng một `client_secret` lâu dài vào JavaScript phát cho trình duyệt hoặc binary mobile rồi coi nó là thông tin bí mật. Mọi người sở hữu ứng dụng có thể trích xuất nó. Với ứng dụng public, cơ chế cấp quyền như **Authorization Code kết hợp PKCE** thường phù hợp hơn so với chia sẻ một secret tĩnh.

**PKCE tăng bảo vệ luồng authorization code nhưng không biến public client thành confidential client.** Nó không thay thế việc xác thực người dùng, kiểm tra redirect URI và các quy tắc bảo mật khác.

### Danh tính ứng dụng không chứng minh danh tính user

Một request có `client_id = sales-portal` chỉ nói rằng một OAuth client cụ thể liên quan đến cơ chế cấp quyền. Điều đó **không chứng minh** nhân viên nào đã nhấn nút hoặc quyền trên đơn cụ thể.

Tương tự, nếu client là `partner-billing`, không thể mặc định nó có quyền trên tất cả khách hàng chỉ vì ứng dụng đã được đăng ký. Mô hình quyền cần xác định scope, audience, tenant, tài nguyên và có hay không user delegation.

## 5. Danh tính dịch vụ/workload: tiến trình nào đang giao tiếp?

Một dịch vụ đang chạy trong Kubernetes, VM, serverless hoặc một môi trường khác có thể cần một **workload identity** riêng để kết nối các dịch vụ.

Ví dụ:

~~~text
Workload: orders-api
Environment: production
Namespace/project: sales
Target: inventory-api
Purpose: kiểm tra/giữ tồn kho cho đơn hàng
~~~

Danh tính workload có thể được chứng minh qua:

- Chứng chỉ client dùng cho **mutual TLS (mTLS)**.
- Token ngắn hạn do hệ thống danh tính workload cấp.
- Workload federation với nhà cung cấp danh tính hoặc hạ tầng cloud.
- Cơ chế xác thực dịch vụ chuyên biệt đã được thiết kế và kiểm soát.

Các lựa chọn này không đồng nghĩa. **Tên service** trong URL như `orders.internal` hoặc địa chỉ IP nguồn **không tự chứng minh danh tính service**. Một kết nối từ đúng mạng nội bộ cũng chưa phải bằng chứng đủ cho mọi quyền truy cập.

### Service account có thể được dùng theo nhiều nghĩa

Thuật ngữ “service account” trong các hệ thống khác nhau có thể chỉ:

1. Tài khoản kỹ thuật đăng nhập như một user.
2. Principal của workload trong hạ tầng.
3. OAuth client dùng cho grant máy–máy.
4. Tài khoản do ứng dụng tạo để gắn tài nguyên tự động.

Để tránh nhầm, hợp đồng và sơ đồ nên chỉ rõ **issuer**, **loại credential**, **phạm vi principal** và **đích được phép truy cập**. Không nên có một service account toàn năng dùng chung cho mọi môi trường và ứng dụng.

### Xác thực workload không thay thế phân quyền nghiệp vụ

Inventory API có thể xác thực kết nối mTLS và biết phía gọi là `orders-api`. Nhưng câu hỏi “có được giữ tồn kho SKU này cho `ord_517` không?” vẫn cần chính sách riêng. Workload có thể được phép gọi thao tác `reserve-stock` trong phạm vi tổ chức, nhưng không được tự ý điều chỉnh giá bán hay xuất hàng cho một tổ chức khác.

## 6. Danh tính người dùng, ứng dụng, workload và tài nguyên không cùng một chỗ

Một request đi qua nhiều hop có thể có các danh tính ở những nơi khác nhau:

| Nơi xuất hiện | Dữ liệu có thể có | Không nên suy ra |
| --- | --- | --- |
| Access token của client → API | Subject, client information, audience, scope, expiry theo profile token | Mọi downstream đều có thể dùng token này |
| Kết nối mTLS giữa service | Danh tính peer được xác thực qua chứng chỉ/cơ chế hạ tầng | Có user thực hiện hành động phía trước |
| HTTP header nội bộ | Correlation ID, ngữ cảnh đã xác minh qua proxy tin cậy | Client công khai không thể giả mạo nếu chưa có bảo vệ |
| Request body nghiệp vụ | `customerId`, `orderId`, `requestedAmount` | Caller sở hữu các đối tượng đó |
| Database resource | Owner, tenant, trạng thái, quan hệ nghiệp vụ | Token có scope rộng là đủ để bỏ qua kiểm tra ID |
| Audit record | Initiator, actor, service, client, decision, trace ID | Tất cả ID đều là một “user” duy nhất |

Với JSON request:

~~~http
POST /v1/orders/ord_517/confirmations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "requestedBy": "usr_admin"
}
~~~

Server **không được tin `requestedBy` do client tự gửi** để cấp quyền như `usr_admin`. Nếu field này được cho phép vì lý do workflow, nó phải được kiểm chứng theo quyền “hành động thay mặt” đã được cấp; hoặc server tự điền từ principal đã xác thực và bỏ qua/không cho phép client cung cấp.

## 7. Hai mô hình chính: quyền được ủy quyền từ user và quyền riêng của ứng dụng

Trong nhiều API tích hợp, có thể phân biệt hai kiểu gọi:

### User-delegated access

Một nhân viên đã đăng nhập đồng ý/được cấp phép để ứng dụng thực hiện thao tác trong phạm vi quyền của họ.

~~~text
User usr_17
   ↓ đăng nhập, cấp quyền theo chính sách
Client sales-portal
   ↓ access token dành cho Orders API
Orders API
   ↓ kiểm tra scope + user + tenant + order
Tác động tới ord_517
~~~

Quyết định quyền cuối cùng có thể cần đồng thời:

~~~text
Allowed =
  token hợp lệ
  AND token dành cho Orders API
  AND ứng dụng được phép sử dụng
  AND người dùng có quyền tương ứng
  AND đơn thuộc phạm vi tenant được phép
  AND trạng thái đơn cho phép thao tác
~~~

Đây là **biểu thức khái niệm**, không phải ngôn ngữ policy chuẩn. Trong hệ thống cụ thể, các điều kiện có thể nằm ở gateway, policy engine và Orders Service. Điểm quan trọng là **quyền của ứng dụng không tự phóng đại quyền của người dùng**.

### Application-only / machine-to-machine access

Một batch job đối soát thực hiện công việc theo quyền **ứng dụng hoặc dịch vụ**, không phải thay mặt một người dùng đang đăng nhập.

~~~text
Billing Reconciliation Job
   ↓ xác thực bằng workload identity
Authorization Server
   ↓ cấp access token theo quyền ứng dụng
Billing API
   ↓ kiểm tra token, app role/scope, tenant, resource
Thực hiện đối soát
~~~

Không được tạo user `system` rồi đặt `sub=system` như thể đó luôn là một người dùng thực, trừ khi hợp đồng danh tính có định nghĩa rõ principal dạng đó. Trong mô hình ứng dụng, audit nên ghi workload/client thực thi, lịch chạy và nguồn phê duyệt/quy tắc vận hành khi cần.

### Bảng lựa chọn nhanh

| Tình huống | Mô hình thường phù hợp | Chủ thể cần xét |
| --- | --- | --- |
| Nhân viên xem đơn của mình | User-delegated | User, client, tenant, order |
| Ứng dụng mobile thay mặt khách mua hàng | User-delegated | Khách, ứng dụng, tài nguyên |
| Job mỗi đêm đồng bộ giá sản phẩm | Application/workload-only | Job/service, phạm vi hệ thống |
| Đối tác gửi báo cáo theo hợp đồng B2B | App-only hoặc delegation theo hợp đồng | Đối tác, tenant, quyền dữ liệu |
| Microservice đọc thông tin phụ trợ | Workload identity, có thể có user context nếu cần | Service caller, quyền mục đích |
| Hỗ trợ khách hàng truy cập thay mặt người dùng | Delegation/impersonation có kiểm soát | Người hỗ trợ, người được thay mặt, lý do, quyền |

Mô hình đúng phụ thuộc nghiệp vụ và mức độ tin cậy. Không bắt buộc mọi hệ thống phải dùng OAuth; nhưng phải có **cơ chế chứng minh danh tính và phân quyền tương đương với yêu cầu bảo mật**.

## 8. OAuth 2.0: hiểu vai trò trước khi nhìn vào token

Để đọc một sơ đồ OAuth ở mức cơ bản:

| Vai trò OAuth | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Resource owner | Chủ thể có khả năng cấp quyền truy cập tài nguyên theo mô hình | Người dùng `usr_17` |
| Client | Ứng dụng yêu cầu quyền truy cập | `sales-portal` |
| Authorization server | Hệ thống cấp token theo chính sách | Identity/Authorization Service |
| Resource server | API bảo vệ dữ liệu/tác vụ | Orders API |
| Access token | Credential thể hiện quyền truy cập theo phạm vi được cấp | Token trong `Authorization` |

Đây là các **vai trò logic**, không nhất thiết là năm sản phẩm độc lập. Một ứng dụng có thể vừa là OAuth client khi gọi một API, vừa là resource server khi phục vụ một API khác.

### Ví dụ dùng bearer token

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Accept: application/json
~~~

`Authorization: Bearer` cho biết credential đang được trình bày theo cơ chế bearer. **Ai có được token hợp lệ có thể sử dụng nó theo quyền và điều kiện áp dụng**, trừ khi có cơ chế ràng buộc người gửi như mTLS/DPoP theo profile. Vì vậy bearer token phải được bảo vệ trong lưu trữ, đường truyền và log.

Đừng đưa access token vào URL:

~~~text
GET /v1/orders/ord_517?access_token=secret-value
~~~

Query parameter dễ xuất hiện trong access logs, lịch sử, telemetry và hệ thống trung gian. Dùng header xác thực hoặc cơ chế chính thức phù hợp.

### Access token không phải lúc nào cũng là JWT

Token có thể là JWT hoặc **opaque token**. Với JWT, resource server thường xác minh chữ ký và các claim liên quan; với opaque token, có thể cần introspection hoặc một cơ chế xác thực từ nhà phát hành. Client không được coi việc tự giải mã payload token là chứng cứ token hợp lệ.

**Cấu trúc claim phụ thuộc profile token và nhà phát hành.** Không được mặc định mọi access token đều chứa `email`, `roles` hoặc `client_id` theo đúng cùng một cách.

## 9. Access token và ID token không thể dùng thay nhau

Một lỗi tích hợp nguy hiểm là client gửi **ID token** đến API vì thấy trong đó có `sub` và tên người dùng.

- **ID token** trong OpenID Connect giúp client nhận thông tin về sự kiện xác thực người dùng, với audience thường là client.
- **Access token** dùng để truy cập resource server, với audience/phạm vi phù hợp với API đích.

Ví dụ sai về ý định:

~~~http
GET /v1/orders HTTP/1.1
Authorization: Bearer <id-token-meant-for-client>
~~~

Orders API **không nên chấp nhận ID token như access token** chỉ vì chữ ký đúng hoặc `sub` tồn tại. Nó phải yêu cầu và kiểm tra loại token/claim phù hợp với **hợp đồng xác thực của Orders API**.

### Nhận dạng người dùng khác quyết định quyền

Một ID token có thể thông báo client rằng người dùng `usr_17` đã đăng nhập. Điều đó không nói rằng `usr_17` có quyền xem `ord_517` trong `org_a`. Quyết định trên tài nguyên vẫn thuộc API hoặc một tầng phân quyền được API tin cậy.

## 10. Hiểu claim theo ngữ cảnh, không suy đoán máy móc

Một access token dạng JWT có thể mang những claim như sau (đây là **payload minh họa, không phải token thực để sử dụng**):

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "usr_17",
  "aud": "orders-api",
  "exp": 1796000000,
  "iat": 1795996400,
  "scope": "orders:read orders:confirm",
  "client_id": "sales-portal",
  "tenant_id": "org_a"
}
~~~

Các claim cho thấy những loại thông tin có thể có, **không phải danh sách bắt buộc hoặc schema chuẩn chung cho mọi access token**.

| Claim/thông tin | Ý nghĩa thường gặp | Cần kiểm tra thêm |
| --- | --- | --- |
| `iss` | Bên phát hành token | Có nằm trong tập issuer được tin cậy? |
| `sub` | Chủ thể theo ngữ nghĩa token/profile | Có phải user hay service? Có phạm vi duy nhất ở issuer nào? |
| `aud` | Đối tượng tiếp nhận hợp lệ | Có bao gồm API hiện tại? |
| `exp` | Thời điểm hết hạn | Token có còn hiệu lực khi xét độ lệch đồng hồ phù hợp? |
| `nbf` | Chưa có hiệu lực trước mốc này, nếu xuất hiện | Chưa sử dụng quá sớm? |
| `iat` | Thời điểm phát hành | Có phù hợp với chính sách thời gian/token không? |
| `scope` / `scp` | Quyền/phạm vi được cấp theo profile | Có đủ phạm vi cho operation? |
| `client_id` / `azp` | Thông tin về client bên liên quan, tùy profile | Có đúng ứng dụng và chính sách tiếp nhận? |
| `tenant_id` | Phạm vi tenant theo quy ước riêng | Có được xác minh và khớp tài nguyên? |

**Không giả định `sub` luôn là end user.** Trong token máy–máy, subject có thể đại diện cho service principal hoặc client theo profile. Để phân biệt chủ thể, phải biết **issuer, grant/credential context và quy tắc claim**.

### Các bước validation tối thiểu ở resource server

Một resource server nhận JWT access token thường cần:

1. Kiểm tra token đúng định dạng và profile được API hỗ trợ.
2. Xác minh chữ ký bằng khóa phù hợp từ **issuer tin cậy**, với thuật toán nằm trong allowlist được cấu hình.
3. Kiểm tra `iss`, `aud`, `exp` và các ràng buộc thời gian thích hợp như `nbf`.
4. Kiểm tra loại token/use case theo profile để không chấp nhận ID token thay access token.
5. Kiểm tra scope/role/permission được cấp cho operation hiện tại.
6. Đánh giá tenant, resource, chủ sở hữu, trạng thái và các chính sách nghiệp vụ.
7. Khi cần, xét thu hồi, chính sách phiên, token sender-constraining hoặc introspection theo kiến trúc.

Không nên tự viết bộ xác minh JWT tùy tiện hoặc chấp nhận thuật toán do token tự khai báo mà không ràng buộc cấu hình. **Decode JWT ≠ validate JWT ≠ authorize resource access.**

## 11. Scope, role, permission và tenant là các tầng quyền khác nhau

Giả sử token cho phép:

~~~text
scope = "orders:confirm"
tenant = "org_a"
subject = "usr_17"
~~~

Yêu cầu:

~~~http
POST /v1/orders/ord_517/confirmations HTTP/1.1
Authorization: Bearer <redacted-access-token>
Content-Type: application/json

{"reason":"ready_to_ship"}
~~~

Một quyết định quyền tốt có thể cần:

~~~text
operation == confirm-order
AND scope cho phép confirm
AND user usr_17 có vai trò hợp lệ trong org_a
AND order ord_517 thuộc org_a
AND trạng thái order cho phép xác nhận
AND giới hạn phê duyệt được đáp ứng
~~~

**Scope** biểu thị phạm vi quyền mà token được cấp theo cơ chế cụ thể. **Role** là một cách tổ chức quyền, có thể gắn với tenant/nhóm. **Permission** là hành động trên tài nguyên được phép thực hiện. **Tenant** giới hạn không gian dữ liệu. Chúng không đồng nghĩa và cũng không tự suy ra nhau.

### Hai ví dụ cùng scope nhưng kết quả khác nhau

| Caller | Resource | Scope | Điều kiện khác | Kết quả |
| --- | --- | --- | --- | --- |
| `usr_17`, `org_a` | `ord_517` thuộc `org_a` | `orders:confirm` | Có quyền trong bộ phận phụ trách | Có thể được phép |
| `usr_17`, `org_a` | `ord_901` thuộc `org_b` | `orders:confirm` | Không thuộc tenant được cấp | Phải từ chối |
| `usr_17`, `org_a` | `ord_518` thuộc `org_a` | `orders:confirm` | Đơn đã giao, không còn xác nhận được | Phải từ chối theo nghiệp vụ |

“Có scope” chỉ là một điều kiện, không phải tấm vé cho mọi ID. Đây là điểm cốt lõi khi thiết kế API tài nguyên và tránh lỗi BOLA.

### URL chứa tenant cũng không chứng minh quyền

~~~http
GET /v1/organizations/org_b/orders/ord_901 HTTP/1.1
Authorization: Bearer <token-cho-org_a>
~~~

Server phải kiểm tra ràng buộc tenant/đối tượng. Không tin `organizationId` ở path hoặc body chỉ vì nó trùng một chuỗi do client gửi. Tùy chính sách che giấu tài nguyên, API có thể trả `403 Forbidden` hoặc `404 Not Found`, nhưng body lỗi không được tiết lộ dữ liệu của `org_b`.

## 12. Danh tính ở API gateway và danh tính ở backend không mặc nhiên giống nhau

Một API gateway có thể xác thực access token và chuyển request tới Orders Service. Điều này mở ra hai vấn đề:

1. Backend có **tin được kết quả xác thực từ gateway** không?
2. Backend có **đủ ngữ cảnh để phân quyền trên đối tượng** không?

Sơ đồ:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders Service
    C->>G: GET /orders/ord_517 + token
    G->>G: Xác thực token, issuer/audience/scope
    G->>O: Request + ngữ cảnh danh tính đã được bảo vệ
    O->>O: Kiểm tra quyền với ord_517 và tenant
    O-->>G: 200 hoặc 403/404
    G-->>C: Response theo hợp đồng
~~~

Một gateway có thể chuyển token gốc để backend **tự xác minh**, hoặc thiết lập một **ngữ cảnh nội bộ đáng tin** theo kiến trúc đã định nghĩa. Không có một cách duy nhất phù hợp cho mọi hệ thống. Quan trọng là **ràng giới tin cậy được xác định và kiểm thử**.

### Đừng tin `X-User-Id` do client công khai tự cung cấp

Một request giả mạo:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.com
X-User-Id: usr_admin
X-Tenant-Id: org_b
Authorization: Bearer <token-usr_17>
~~~

Nếu gateway forward các header này mà backend dùng chúng thay token đã xác minh, kẻ tấn công có thể **mạo danh hoặc truy cập chéo tenant**.

Các quy tắc bảo vệ có thể bao gồm:

- Gateway tại **trust boundary** xóa/ghi đè các header chỉ dùng nội bộ trước khi chuyển tiếp.
- Backend chỉ tin ngữ cảnh được tạo bởi proxy đã xác thực, trên kết nối/mạng tin cậy có kiểm soát.
- Với yêu cầu mạnh hơn, dùng token nội bộ có chữ ký/audience phù hợp hoặc một ngữ cảnh được bảo vệ bằng cơ chế mật mã.
- Backend vẫn áp dụng phân quyền theo resource và tenant.
- Không cho phép đường đi trực tiếp tới backend bỏ qua cơ chế xác thực mà thiết kế dựa vào.

**Header có tên nghe như “đã xác thực” không trở thành đáng tin chỉ vì được đặt ở dạng `X-Authenticated-User`.** Nguồn phát hành và ranh giới tin cậy mới là điều quyết định.

## 13. Gọi dịch vụ phía sau: chuyển tiếp quyền người dùng hay dùng danh tính service?

Orders Service sau khi nhận request có thể gọi Inventory Service. Có hai kiểu ngữ nghĩa cần phân biệt.

### A. Service gọi theo quyền riêng

Inventory cần biết **dịch vụ Orders** có được phép giữ hàng hay không, và nhận `orderId`/`tenantId` làm ngữ cảnh nghiệp vụ đã được bảo vệ.

~~~text
Caller identity: orders-api (workload)
Allowed operation: inventory:reserve
Business context: order ord_517, tenant org_a
User context: có thể được ghi audit, không nhất thiết dùng làm quyết định chính
~~~

Ví dụ Orders Service xin token dành cho Inventory API và gọi:

~~~http
POST /v1/inventory-reservations HTTP/1.1
Host: inventory.internal.example
Authorization: Bearer <inventory-scoped-service-token>
Content-Type: application/json
X-Request-Id: req_b417

{
  "orderId": "ord_517",
  "tenantId": "org_a",
  "items": [
    {"sku":"SKU-RED-01","quantity":2}
  ]
}
~~~

Inventory phải kiểm tra token dành cho mình và chính sách service-to-service. Giá trị `tenantId` và `orderId` trong body cần được xác minh ràng buộc/quyền theo hợp đồng; không vì caller là nội bộ mà có thể tin mọi ID.

### B. Service gọi thay mặt người dùng

Một số API phía sau cần tiếp tục áp **quyền của user**. Khi đó Inventory cần một bằng chứng delegation phù hợp, chứ không chỉ nhận `X-User-Id: usr_17` từ Orders.

Một cơ chế có thể là **OAuth 2.0 Token Exchange**: Orders trình một credential đã được nhận và nhận một token mới với **audience, scope và thời hạn phù hợp cho Inventory**, phản ánh chủ thể/actor theo profile và chính sách.

~~~text
Access token dành cho Orders API
           ↓ được Orders xử lý theo chính sách
Token exchange / on-behalf-of
           ↓
Access token dành cho Inventory API
           ↓
Inventory xác thực token và quyền chi tiết
~~~

Token exchange là một **khả năng kiến trúc tùy chọn**; không phải hệ thống nào cũng hỗ trợ và không có một claim duy nhất áp dụng cho mọi nhà phát hành. Dịch vụ phải tuân theo issuer/profile đã thống nhất.

### Không forward mọi bearer token “cho tiện”

Token ban đầu có thể có:

~~~json
{
  "aud": "orders-api",
  "scope": "orders:confirm"
}
~~~

Nếu Orders Service chuyển nguyên token đó cho Inventory API, Inventory **không nên chấp nhận** token chỉ dành cho `orders-api`. Đây là lỗi **audience confusion**. Không đổi `aud` trong payload bằng cách tự sửa JWT; một JWT bị sửa sẽ không còn chữ ký hợp lệ, và việc cấp token phải do thành phần có thẩm quyền thực hiện.

### Truyền tối thiểu quyền cần thiết

Nếu Inventory chỉ cần cho phép giữ hàng, token dành cho Inventory nên có quyền giới hạn như `inventory:reserve` theo chính sách. Không đưa toàn bộ quyền bán hàng, quản trị người dùng hoặc thanh toán sang một dịch vụ không cần chúng.

Đó là **least privilege**: mỗi service và từng lời gọi nhận quyền vừa đủ cho công việc đã xác định.

## 14. Delegation, impersonation và actor chain

Không phải tất cả trường hợp “làm thay mặt” đều có cùng ý nghĩa:

| Mô hình | Ý nghĩa | Audit cần giữ |
| --- | --- | --- |
| **Delegation** | Chủ thể/ứng dụng được cấp một phần quyền để hành động thay mặt theo chính sách | User, client, service, phạm vi được ủy quyền |
| **Impersonation có kiểm soát** | Một người/tác nhân được phép hoạt động trong ngữ cảnh danh tính của người khác | Actor thực, subject bị thay mặt, lý do/phê duyệt |
| **Service-only** | Service dùng quyền riêng, không dựa vào user đang hoạt động | Service identity, job, chính sách, tenant |
| **System workflow** | Tác vụ dài kích hoạt từ một request trước đó | Người khởi tạo ban đầu và actor hiện tại, phân biệt về thời gian |

Ví dụ hỗ trợ khách hàng:

~~~json
{
  "action": "order.read",
  "resourceId": "ord_517",
  "effectiveSubject": "cus_104",
  "performedBy": "support_usr_93",
  "clientId": "support-console",
  "reasonCode": "CUSTOMER_SUPPORT_SESSION"
}
~~~

Đây là **cấu trúc audit minh họa**, không phải định dạng token chuẩn. Trường `performedBy` phải xuất phát từ ngữ cảnh đã được xác thực và có bằng chứng policy, không để UI tùy ý điền một tài khoản khác.

### Vì sao cần actor chain?

Nếu chỉ lưu `effectiveSubject = cus_104`, một thao tác do nhân viên hỗ trợ thực hiện có thể trông như chính khách hàng làm. Điều đó ảnh hưởng kiểm toán, giải quyết tranh chấp và phát hiện hành vi bất thường.

Nếu chỉ lưu `performedBy = support_usr_93`, có thể mất ngữ cảnh **khách hàng nào được hỗ trợ**. Hợp đồng audit nên cho phép trả lời đồng thời: **ai thực thi, cho ai, qua ứng dụng nào, trên tài nguyên nào, với quyết định quyền nào**.

### Không mặc định claim `act` có ở mọi token

Một số profile token exchange/delegation có thể mang thông tin actor, nhưng **không có bảo đảm tất cả OAuth access token đều mang cùng claim hoặc cùng cách diễn giải actor chain**. Cần nêu tên profile/issuer và phiên bản hợp đồng khi dựa vào những dữ liệu này.

## 15. mTLS: xác thực kết nối dịch vụ khác với quyền người dùng

**TLS** bảo vệ kênh truyền. Khi thiết lập **mutual TLS (mTLS)**, phía server và client của kết nối có thể xác thực nhau bằng chứng chỉ theo cấu hình trust. Trong mạng microservice, mTLS giúp Inventory biết peer kết nối là một workload được chứng thực theo chính sách.

~~~mermaid
flowchart LR
    O["orders-api workload"] -->|"mTLS: xác thực peer"| I["inventory-api workload"]
    O -->|"Bearer token hoặc context hợp lệ<br/>nếu hợp đồng yêu cầu"| I
    I --> P["Policy check: operation + tenant + resource"]
~~~

Ba lớp cần phân biệt:

1. **Transport identity:** peer nào đã thiết lập kết nối mTLS?
2. **API principal/context:** token hoặc thông tin quyền nào đi cùng request?
3. **Business authorization:** hành động trên `ord_517` và kho này có được phép không?

mTLS không tự chuyển quyền của `usr_17` sang `orders-api`, và token không tự chứng minh network peer là Orders Service. Một hệ thống có thể yêu cầu **cả hai**; hệ thống khác chỉ sử dụng một cơ chế theo thiết kế.

### Danh tính từ sidecar/service mesh

Nếu service mesh thực hiện TLS termination và đưa request dạng HTTP nội bộ vào container, ứng dụng có thể không trực tiếp thấy chứng chỉ peer. Điều này làm **trust boundary** giữa sidecar và application quan trọng hơn. Phải bảo vệ đường gọi tới ứng dụng để request không bypass sidecar hoặc giả mạo ngữ cảnh mà ứng dụng tin cậy.

### Đừng coi IP là identity

IP của service có thể thay khi autoscaling, NAT, proxy hoặc chuyển vùng. Cho phép truy cập chỉ dựa vào “IP thuộc mạng nội bộ” thường không đáp ứng yêu cầu nhận diện workload chính xác. Network controls hữu ích như một lớp bảo vệ, nhưng không thay thế việc xác định service principal và quyền khi rủi ro yêu cầu.

## 16. Chọn credential cho từng loại danh tính

Credential là **bằng chứng** dùng trong cơ chế xác thực; nó không đồng nghĩa chủ thể.

| Credential/cơ chế | Dùng cho tình huống | Điểm cần bảo vệ |
| --- | --- | --- |
| Session cookie | Người dùng tương tác với web app | Cookie flags, CSRF, phiên và thu hồi |
| OAuth access token | Client truy cập resource server | Audience, scope, expiry, lưu trữ và log |
| OAuth refresh token | Xin access token mới theo grant/profile | Lưu trữ an toàn, rotation/revocation theo chính sách |
| Client secret | Confidential client xác thực với authorization server khi hỗ trợ | Không đưa vào frontend/public repository |
| Private key/certificate | Chứng minh danh tính client/workload hoặc ký theo cơ chế | Bảo vệ khóa, rollover, thời hạn |
| Workload identity token | Service xin quyền từ hệ thống cấp phát | Token ngắn hạn, audience đúng, tránh sao chép |
| API key | Định danh/xác thực ứng dụng theo một số hợp đồng | Quyền hạn chế, xoay vòng, không dùng làm user identity |

Một API key có thể đủ cho một số API công khai có rủi ro thấp hoặc hệ thống đã có chính sách phù hợp, nhưng **API key không tự phân biệt user đang đăng nhập**. Nếu cần phân quyền theo từng người dùng, ứng dụng phải cung cấp ngữ cảnh xác thực và ủy quyền theo cơ chế khác.

### Danh tính và credential có vòng đời khác nhau

`orders-api` có thể là **một workload identity ổn định**, trong khi access token mà nó dùng có thời hạn ngắn và được cấp lại nhiều lần. Không nên dùng chuỗi token làm ID lâu dài của service hoặc ID nghiệp vụ.

Ngược lại, việc thu hồi hoặc hết hạn token **không xóa** bản ghi audit của thao tác đã xảy ra. Audit cần lưu ID/claim tối thiểu đã được xác minh tại thời điểm quyết định, theo chính sách lưu dữ liệu và quyền truy cập.

## 17. Thông tin bí mật: bảo vệ ngay cả khi mục tiêu bài học là “danh tính”

Một hệ thống có thể thiết kế principal rất rõ nhưng vẫn bị chiếm quyền nếu làm lộ credential.

### Những nơi không nên đặt bí mật

- Query parameter, URL hoặc fragment theo một thiết kế không an toàn.
- Log request/response nguyên văn.
- Source code, file cấu hình được commit vào repository.
- JavaScript frontend công khai chứa `client_secret`.
- Thông điệp lỗi `detail` hoặc stack trace trả ra đối tác.
- Event/queue chứa bearer token có thời hạn dài.
- Metric tag hoặc tracing attribute chứa token nguyên văn.

Ví dụ **không nên gửi**:

~~~http
GET /v1/orders/ord_517?token=eyJ... HTTP/1.1
~~~

Ví dụ sử dụng header:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <redacted-access-token>
~~~

Header `Authorization` cũng là bí mật khi có token; không được log nguyên giá trị và phải truyền qua kênh được bảo vệ. Việc dùng header chỉ giúp theo cơ chế thông dụng, không xóa trách nhiệm quản lý bí mật.

### Vòng đời credential

Một chính sách cơ bản gồm:

1. **Cấp phát:** principal nào nhận credential, vì mục đích nào?
2. **Lưu trữ:** secret manager, key store hoặc cơ chế an toàn tương đương.
3. **Phân phối:** ai/cái gì có thể lấy credential?
4. **Sử dụng:** audience, scope, expiry và điều kiện kèm theo.
5. **Rotation:** đổi credential mà không làm gián đoạn ngoài ý muốn.
6. **Revocation/expiry:** chặn credential bị lộ hoặc hết hiệu lực theo kiến trúc.
7. **Audit:** theo dõi ai cấp/lấy/dùng theo dữ liệu tối thiểu cần thiết.

Ưu tiên credential **ngắn hạn** và cấp quyền tối thiểu khi khả thi. Không phải mọi secret có thể hết hạn và thu hồi ngay lập tức; cần hiểu khả năng thực tế của hệ thống phát hành.

## 18. Phân biệt định danh request, trace và danh tính bảo mật

Request đi qua gateway và nhiều service thường có nhiều loại ID:

| Trường | Mục đích | Có dùng để cấp quyền không? |
| --- | --- | --- |
| `requestId` | Theo dõi một request qua các tầng | Không |
| `traceId` | Liên kết span trong distributed tracing | Không |
| `userId` | Định danh người dùng theo issuer/hệ thống | Chỉ là dữ kiện; cần xác thực và policy |
| `clientId` | Định danh ứng dụng | Không tự đủ |
| `serviceId` | Định danh workload | Cần xác thực và policy |
| `tenantId` | Phạm vi dữ liệu/organization | Cần ràng buộc quyền |
| `orderId` | Tài nguyên nghiệp vụ | Không |
| `idempotencyKey` | Nhận diện một ý định ghi để chống trùng | Không phải credential |

**Một request ID không phải access token**. Đừng cho phép ai có `requestId` xem dữ liệu log có chứa thông tin của khách hàng khác. Ngược lại, một access token không phải correlation ID và không nên được dùng làm khóa cho telemetry.

Ví dụ audit event minh họa:

~~~json
{
  "eventId": "evt_9001",
  "occurredAt": "2026-11-27T10:12:30Z",
  "operation": "orders.confirm",
  "resourceId": "ord_517",
  "tenantId": "org_a",
  "initiatingUserId": "usr_17",
  "clientId": "sales-portal",
  "executingService": "orders-api",
  "decision": "allowed",
  "requestId": "req_b417",
  "traceId": "trace_723"
}
~~~

Audit này nên được tạo từ **ngữ cảnh đáng tin cậy**. Trường `initiatingUserId` có thể vắng khi một job độc lập chạy; không tự điền một user giả nếu chính sách không quy định. Phải bảo vệ audit log, thời hạn lưu và dữ liệu cá nhân.

## 19. Lời gọi bất đồng bộ và queue: danh tính có còn nguyên không?

Một luồng đơn hàng có thể kéo dài hơn vòng đời của access token:

~~~mermaid
sequenceDiagram
    participant U as User usr_17
    participant O as Orders API
    participant Q as Queue
    participant W as Fulfillment worker
    participant I as Inventory API
    U->>O: POST xác nhận đơn + user token
    O->>O: Xác thực và quyết định quyền hiện tại
    O->>Q: Event/job có business ID và audit context
    O-->>U: 202 Accepted + jobId
    Note over Q,W: Xử lý sau nhiều phút hoặc giờ
    Q->>W: Job đã xác minh nguồn phát
    W->>I: Token workload riêng dành cho Inventory
    I-->>W: Kết quả theo policy
~~~

Khi worker xử lý sau vài giờ, access token ban đầu có thể đã hết hạn hoặc bị thu hồi. **Không nên sao chép bearer token của user vào hàng đợi để dùng lại tùy tiện**. Hàng đợi có thể tồn tại lâu, nhiều service có thể đọc và việc replay có thể làm lộ credential.

Một thiết kế khác:

1. API xác thực người dùng và kiểm tra quyền **tại thời điểm nhận yêu cầu**.
2. Ghi nhận một yêu cầu nghiệp vụ bền vững, gồm ID, trạng thái, tenant và **nguồn khởi tạo đã xác minh**.
3. Job được xử lý bằng **workload identity** của worker với quyền hạn cần thiết.
4. Với thao tác rủi ro cao hoặc thay đổi nhạy cảm, xác định có cần **kiểm tra lại quyền tại thời điểm thực thi** không.
5. Audit ghi tách **người khởi tạo** và **dịch vụ thực thi**.
6. Có idempotency/đối soát vì queue có thể giao lại message.

### Quyền tại lúc đặt job hay lúc thực thi?

Không có một câu trả lời chung:

- Một lệnh thanh toán đã được duyệt và ghi nhận hợp lệ có thể được phép hoàn tất sau khi người phê duyệt đăng xuất.
- Một yêu cầu xuất dữ liệu nhạy cảm có thể cần kiểm tra lại quyền khi tệp được tải.
- Một công việc xóa dữ liệu sau nhiều ngày có thể cần xác nhận mới hoặc đánh giá quyền tại thời điểm chạy.

Hợp đồng phải quy định **thời điểm quyết định quyền** và **tác động khi quyền thay đổi**, thay vì dựa vào việc token cũ còn tồn tại.

## 20. API B2B và nhiều tenant: danh tính tổ chức không phải danh tính user

Một đối tác có thể tích hợp API theo mô hình ứng dụng–ứng dụng, đại diện cho một hoặc nhiều tổ chức.

Ví dụ:

~~~text
Partner application: partner-erp
Authorized organization: org_a
Allowed operations: orders:read, inventory:read
End user: không có trong lời gọi này
~~~

Client gửi:

~~~http
GET /v1/organizations/org_a/orders/ord_517 HTTP/1.1
Authorization: Bearer <partner-app-token>
Accept: application/json
~~~

API phải kiểm tra:

- Token dành cho API nào? Issuer có đáng tin không?
- Principal của đối tác có được phép truy cập `org_a` không?
- `ord_517` có thật sự thuộc `org_a` không?
- Operation `orders:read` có nằm trong quyền được cấp không?
- Có hạn chế theo customer, chi nhánh, khu vực hoặc loại dữ liệu không?

**Partner application được xác thực không có nghĩa có thể truy cập tất cả tenant.** Nếu token có danh sách tổ chức được phép, backend vẫn cần kiểm tra quan hệ của tài nguyên thực tế theo nguồn dữ liệu đáng tin.

### Tránh “confused deputy”

Một dịch vụ trung gian có quyền mạnh có thể bị lợi dụng để thực hiện hành động trên tài nguyên mà caller ban đầu không được phép. Ví dụ Sales Portal chỉ được quyền xem đơn của `org_a` nhưng cố yêu cầu Reporting Service (có quyền đọc toàn bộ dữ liệu) xuất báo cáo của `org_b`. Nếu Reporting Service chỉ kiểm tra **quyền của chính mình** mà bỏ qua ngữ cảnh caller/tenant, nó trở thành **confused deputy**.

Biện pháp gồm ràng buộc scope và tenant, kiểm tra đối tượng, cấp token audience-limited, thực hiện user delegation đúng khi cần và không cho phép client tự chọn một danh tính ủy quyền không được xác minh.

## 21. Từ lỗi HTTP có thể phân biệt xác thực và phân quyền

Hai lỗi rất dễ bị nhầm:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Cần xác thực",
  "status": 401
}
~~~

`401` liên quan đến việc request chưa có thông tin xác thực hợp lệ phù hợp với tài nguyên, và phản hồi phải có `WWW-Authenticate` challenge thích hợp.

Một trường hợp khác:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/access-denied",
  "title": "Không có quyền thực hiện thao tác",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION"
}
~~~

Caller có thể đã xác thực, nhưng không được phép truy cập tài nguyên hoặc thực hiện action. Tùy chính sách bảo mật, server có thể trả `404 Not Found` để tránh tiết lộ tài nguyên bị che giấu. Không đưa tên khách hàng hoặc ID tenant khác vào body chỉ để giải thích chi tiết vì sao bị từ chối.

### Những lỗi khác liên quan đến danh tính

| Status | Tình huống thường gặp | Client nên làm gì? |
| --- | --- | --- |
| `400` | Request danh tính/ngữ cảnh sai cú pháp | Sửa request |
| `401` | Thiếu token hoặc token không hợp lệ theo profile | Thực hiện luồng xác thực được hỗ trợ |
| `403` | Đã có identity nhưng thiếu quyền | Không tự retry vô hạn |
| `404` | Tài nguyên không tồn tại hoặc bị che giấu theo policy | Không suy ra đối tượng chắc chắn không tồn tại ở mọi tenant |
| `409` | Tình huống nghiệp vụ xung đột | Đọc lại trạng thái và giải quyết |
| `429` | Vượt hạn mức | Điều tiết theo chính sách, xét `Retry-After` |
| `502`/`503`/`504` | Lỗi gateway/backend tạm thời | Xét retry có giới hạn, tránh nhân đôi thao tác ghi |

Không dùng `500` cho mọi lỗi quyền, và không trả `200` với body `{"authorized":false}` khi request truy cập tài nguyên đã bị từ chối — trừ trường hợp API **thực sự là endpoint hỏi chính sách** và `authorized` là dữ liệu kết quả đọc, không phải lỗi của request hiện tại.

## 22. Luồng mẫu hoàn chỉnh: nhân viên xác nhận đơn qua nhiều service

**Bối cảnh:** Nhân viên `usr_17` có quyền xác nhận đơn của `org_a`. Sales Portal là OAuth client. Orders API cần kiểm tra quyền và gọi Inventory API.

### Bước 1 — User đăng nhập, client nhận quyền phù hợp

Ứng dụng sử dụng luồng đăng nhập/cấp token được hỗ trợ. Đối với browser/mobile public client, cơ chế Authorization Code + PKCE thường là một lựa chọn phù hợp. Access token được cấp cho **Orders API** theo scope và thời gian đã định.

### Bước 2 — Client gửi request nghiệp vụ

~~~http
POST /v1/orders/ord_517/confirmations HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-access-token>
Content-Type: application/json
Idempotency-Key: confirm-ord_517-action_1

{
  "note": "Khách đã xác nhận thông tin giao hàng."
}
~~~

### Bước 3 — Gateway và Orders API xử lý

- Gateway kiểm tra credential theo cấu hình, rate limit và định tuyến.
- Orders API xác minh principal/ngữ cảnh nhận được từ ranh giới tin cậy.
- Orders API kiểm tra `ord_517` thuộc `org_a`, `usr_17` có quyền xác nhận, trạng thái đơn hợp lệ.
- Orders API ghi nhận ý định xử lý với idempotency key để chống tạo trùng theo hợp đồng.

**Không lấy `userId` từ body để thay cho danh tính đã xác thực**. Nếu token chỉ có ID user theo issuer ngoài, hệ thống có thể cần ánh xạ tới ID nội bộ theo một cơ chế đáng tin.

### Bước 4 — Orders gọi Inventory bằng quyền phù hợp

Orders API xác thực là workload `orders-api` tới Inventory, đồng thời truyền order/tenant context theo hợp đồng. Nếu Inventory cần áp quyền người dùng, phải dùng cơ chế delegation/token exchange phù hợp; nếu không, Inventory áp chính sách của workload và kiểm tra dữ liệu nghiệp vụ cần thiết.

### Bước 5 — Trả kết quả phản ánh đúng trạng thái nghiệp vụ

Nếu request đã tạo tài nguyên confirmation và hoàn tất:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517/confirmations/conf_91
Content-Type: application/json

{
  "id": "conf_91",
  "orderId": "ord_517",
  "status": "confirmed"
}
~~~

Nếu chỉ mới nhận để xử lý sau:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/orders/ord_517/confirmations/conf_91
Content-Type: application/json

{
  "id": "conf_91",
  "orderId": "ord_517",
  "status": "pending"
}
~~~

**`202 Accepted` không bảo đảm xác nhận đơn đã hoàn tất.** Client cần theo dõi status theo URI được công bố. Với lỗi mạng/`504`, cần tra cứu hoặc retry an toàn theo idempotency key; không suy ra hệ thống chưa xử lý.

### Bước 6 — Audit không nhập nhằng

~~~json
{
  "operation": "orders.confirm",
  "orderId": "ord_517",
  "tenantId": "org_a",
  "initiator": {
    "kind": "user",
    "id": "usr_17"
  },
  "client": "sales-portal",
  "executingWorkloads": ["orders-api", "inventory-api"],
  "authorizationDecision": "allowed",
  "requestId": "req_b417"
}
~~~

Schema audit ở đây chỉ minh họa. Hệ thống thực cần quyết định nơi thu thập kết quả quyền, chính sách riêng tư và tính bất biến của log, chứ không nhận `initiator` như dữ liệu tùy ý từ ứng dụng bên ngoài.

## 23. Luồng mẫu đối lập: batch job không có người dùng

**Bối cảnh:** Mỗi đêm Reporting Service tổng hợp dữ liệu đơn hàng của những tổ chức được cấp quyền theo hợp đồng B2B.

~~~mermaid
sequenceDiagram
    participant J as Reporting Job
    participant S as Authorization Server
    participant O as Orders API
    J->>S: Xác thực workload/client credentials
    S-->>J: Access token cho Orders API
    J->>O: GET /orders?updatedSince=... + token
    O->>O: Xác minh app/workload, scope, tenant
    O-->>J: 200 + danh sách theo quyền
~~~

Ở đây:

- **Không có end user** đang đăng nhập.
- Job/service là principal cần xác thực và cấp quyền.
- Token phải dành cho Orders API và giới hạn theo app role/scope và tenant tương ứng.
- Audit ghi `reporting-job` và ngữ cảnh lịch chạy, **không gán cho một nhân viên bất kỳ**.
- Token nên được cấp/làm mới an toàn thay vì hardcode secret trong script hoặc repository.

Một API có thể hỗ trợ cả user-delegated và app-only, nhưng phải quy định rõ operation nào chấp nhận kiểu nào. Một endpoint quản trị nhạy cảm có thể **từ chối app-only token** dù token có scope gần giống quyền người dùng, hoặc ngược lại tùy chính sách.

## 24. Những nhầm lẫn thường gặp

| Nhầm lẫn | Rủi ro | Cách hiểu đúng |
| --- | --- | --- |
| “Một lời gọi chỉ có một danh tính” | Mất ngữ cảnh user, client và workload | Phân biệt các principal/actor theo vai trò |
| “Client ID là secret” | Dùng client ID làm chứng cứ xác thực | Client ID chỉ nhận diện client theo cơ chế |
| “Ứng dụng đăng ký OAuth là đã có user đăng nhập” | Dùng app identity thay end user | Xác định grant và user delegation |
| “Token có `sub` luôn là người dùng” | Nhầm app/service với user | Xem issuer và profile token |
| “ID token dùng gọi API cũng được” | Token confusion, audience sai | Chỉ chấp nhận access token phù hợp |
| “Decode JWT là đủ để tin token” | Tin payload giả mạo/hết hạn | Xác minh chữ ký, issuer, audience, thời gian |
| “Có scope là được xem mọi order” | BOLA/IDOR | Kiểm tra quyền trên resource/tenant |
| “Có mTLS thì chắc có user” | Nhầm peer workload với end user | mTLS xác thực kết nối, không cấp quyền user |
| “IP trong mạng nội bộ là danh tính service” | Dễ sai sau NAT/proxy, yếu trước mạo danh | Workload identity + policy |
| “`X-User-Id` từ client luôn đáng tin” | Giả mạo identity | Thiết lập ranh giới tin cậy và loại header giả mạo |
| “Forward token ban đầu tới mọi backend” | Sai audience, mở rộng quyền | Token riêng cho đích hoặc delegation đúng |
| “Service mạnh có thể giúp client làm mọi việc” | Confused deputy | Ràng buộc quyền và ngữ cảnh caller |
| “Job chạy sau vẫn dùng token user cũ” | Token hết hạn/bị lộ, quyền stale | Dùng workload identity, giữ audit context |
| “Logout rồi thì thao tác đã queue chắc chắn bị hủy” | Không rõ thời điểm kiểm tra quyền | Quy định quyền tại enqueue/execute |
| “Lưu token làm correlation ID thuận tiện” | Lộ credential trong log | Dùng request ID/trace ID riêng |
| “API key là user identity” | Không biết người sử dụng thực | Chọn mô hình danh tính phù hợp |
| “Nếu token hợp lệ thì không cần kiểm tra tenant trong URL” | Truy cập chéo tenant | Kiểm tra scope và quan hệ tài nguyên |
| “`401` và `403` giống nhau” | Client xử lý đăng nhập/quyền sai | Phân biệt xác thực và phân quyền |

## 25. Checklist thiết kế ranh giới danh tính cho một API

- [ ] Xác định rõ **end user**, **OAuth client**, **workload/service**, **tenant** và **business resource**.
- [ ] Hợp đồng ghi rõ API chấp nhận **user-delegated**, **app-only** hay cả hai.
- [ ] Danh tính user không bị thay thế bởi email, displayName hoặc một trường client tự khai báo.
- [ ] Client ID không bị coi là bằng chứng xác thực của confidential client.
- [ ] Public client không chứa client secret dùng chung có thể trích xuất.
- [ ] Resource server kiểm tra **issuer, audience, thời hạn, profile token, scope** theo cơ chế được hỗ trợ.
- [ ] Không dùng ID token thay access token.
- [ ] Scope/app role không thay thế quyền trên từng resource và tenant.
- [ ] Gateway/backend xác định ranh giới tin cậy, không tin header identity do client giả mạo.
- [ ] Service-to-service dùng workload identity phù hợp và nguyên tắc **least privilege**.
- [ ] Downstream không được chấp nhận token chỉ dành cho service khác.
- [ ] Nếu cần delegation, có cơ chế đáng tin, actor chain và phạm vi hạn chế.
- [ ] Workload mTLS và token/authorization context được phân biệt.
- [ ] Luồng queue/job không lưu bearer token dài hạn và có chính sách kiểm tra quyền tại thời điểm phù hợp.
- [ ] Audit ghi rõ initiator, actor thực thi, client, tenant, resource và quyết định quyền.
- [ ] Access token, refresh token, API key, client secret và private key được bảo vệ, xoay vòng và không log nguyên văn.
- [ ] `401`, `403`, `404` và body lỗi không làm rò thông tin người dùng/tenant khác.
- [ ] Có cơ chế đối soát/idempotency cho thao tác ghi nếu response bị mất.
- [ ] Có contract tests cho audience sai, token hết hạn, thiếu scope, sai tenant, direct-to-backend và header giả mạo.
- [ ] Khi đổi mô hình danh tính hoặc issuer, đã xem xét khả năng tương thích của client và SDK cũ.

## 26. Tự luyện qua các tình huống tích hợp

**Tình huống A — client và user khác nhau**

Sales Portal được đăng ký với client ID `sales-portal`. Nhân viên `usr_17` đăng nhập, nhưng ứng dụng gửi `client_id` như một trường trong JSON thay vì access token. Orders API có thể kết luận `usr_17` đang gọi không?

**Gợi ý:** Không. Client ID không chứng minh người dùng hoặc quyền. Cần cơ chế xác thực/ủy quyền phù hợp và token/ngữ cảnh đáng tin.

**Tình huống B — JWT đã decode**

Orders API đọc payload JWT thấy `{"sub":"usr_17","scope":"orders:read"}` và cho xem đơn, nhưng không kiểm tra chữ ký và `aud`. Lỗi gì?

**Gợi ý:** Decode không chứng minh token hợp lệ. Phải xác minh chữ ký/issuer/audience/thời hạn/profile rồi phân quyền theo tài nguyên.

**Tình huống C — scope nhưng sai tenant**

Token hợp lệ có `orders:read` cho `org_a`. Caller yêu cầu `GET /organizations/org_b/orders/ord_901`. Có được trả dữ liệu không?

**Gợi ý:** Không chỉ dựa vào scope. Phải kiểm tra token/tenant và đơn thuộc tổ chức nào; từ chối theo chính sách `403` hoặc `404`.

**Tình huống D — gateway forward header**

Một client gửi `X-Authenticated-User: admin` vào API công khai. Gateway xác thực token của `usr_17` nhưng vẫn forward header cũ. Backend đọc header đó và cấp quyền admin. Vấn đề?

**Gợi ý:** Header identity từ biên không tin cậy đã bị sử dụng như chứng cứ. Gateway phải kiểm soát/ghi đè, backend chỉ tin ngữ cảnh đáng tin và kiểm tra quyền.

**Tình huống E — token cho sai đích**

Orders nhận token có `aud=orders-api`, rồi chuyển nguyên token sang Inventory. Inventory nên làm gì?

**Gợi ý:** Từ chối token không dành cho mình. Orders cần credential/token thích hợp cho Inventory; dùng delegation/token exchange khi nghiệp vụ yêu cầu quyền user.

**Tình huống F — job sau nhiều giờ**

Nhân viên yêu cầu xuất báo cáo, worker xử lý sau 4 giờ và token user đã hết hạn. Có nên lưu token gốc trong queue để dùng tiếp?

**Gợi ý:** Không tùy tiện. Lưu trạng thái job và ngữ cảnh đã xác minh; worker dùng workload identity và kiểm tra quyền tại thời điểm thích hợp theo hợp đồng.

**Tình huống G — actor và subject**

Nhân viên hỗ trợ `support_usr_93` đọc đơn của khách `cus_104` bằng quyền hỗ trợ. Audit chỉ ghi `cus_104`. Có đủ không?

**Gợi ý:** Không. Cần phân biệt người thực thi, người được thay mặt, ứng dụng, lý do/phê duyệt và tài nguyên, theo chính sách quyền riêng tư.

**Tình huống H — mTLS và quyền nghiệp vụ**

Inventory xác thực peer `orders-api` bằng mTLS. Orders gửi body yêu cầu giữ hàng của `org_b` trong khi được phép thao tác `org_a`. Có thể tin request không?

**Gợi ý:** Chưa thể. mTLS xác thực workload; API vẫn phải đánh giá quyền và quan hệ tenant/resource theo chính sách.

**Tình huống I — app-only trong API nhạy cảm**

Một batch client dùng client credentials grant có scope đọc đơn. Endpoint xem dữ liệu cá nhân chỉ cho user-delegated access. Có nên tự biến app token thành user token bằng cách đặt `sub=system`?

**Gợi ý:** Không. Hợp đồng có thể từ chối app-only. Nếu nghiệp vụ cần quyền máy–máy, thiết kế scope/chính sách riêng, không giả mạo end user.

**Tình huống J — bảo mật và quan sát**

Đội vận hành ghi nguyên `Authorization` header để ghép request qua gateway và backend. Cách thay thế?

**Gợi ý:** Dùng request ID/trace ID hoặc correlation metadata; không log bearer token, API key hay credential bí mật.

## Ghi nhớ

**Một request có thể gắn với nhiều loại danh tính khác nhau:** người dùng khởi tạo nghiệp vụ, ứng dụng/client dùng API và workload/service đang thực hiện lời gọi. **Xác thực** trả lời credential/chủ thể có hợp lệ không; **phân quyền** trả lời chủ thể đó có được thao tác trên **tài nguyên cụ thể** trong tenant cụ thể không; **ủy quyền thay mặt** là một cơ chế được cấp và kiểm soát riêng; **audit** phải giữ được người khởi tạo lẫn người thực thi.

Không coi client ID, IP nội bộ, tên service, một header tự khai báo hay payload JWT chưa xác minh là bằng chứng quyền. Không dùng ID token thay access token, không chuyển nguyên bearer token sang API có audience khác và không nhúng bí mật vào log hoặc queue. Khi mô hình user-delegated và app-only được lựa chọn rõ, quyền được giới hạn theo **least privilege**, service-to-service được xác thực và mọi hop giữ đúng ngữ cảnh tin cậy, hợp đồng tích hợp API mới đủ cơ sở để vận hành an toàn, có thể truy vết và thích ứng với thay đổi.
