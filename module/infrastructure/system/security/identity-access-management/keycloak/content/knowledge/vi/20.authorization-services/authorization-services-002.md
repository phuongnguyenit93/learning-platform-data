# Resource server, resource, scope, permission và policy

## 1. Từ người đã đăng nhập đến thao tác được phép

Keycloak có thể xác thực người dùng, phát hành token và đưa role vào token. Tuy nhiên, một API thường cần trả lời câu hỏi cụ thể hơn: **người dùng này có được thực hiện thao tác này trên đối tượng này trong ngữ cảnh hiện tại không?**

Ví dụ, hệ thống hóa đơn có hai người cùng mang role `invoice-reader`. Một người thuộc bộ phận tài chính của tenant A, người còn lại thuộc tenant B. Việc có cùng role chưa đủ để kết luận cả hai được đọc hóa đơn của tenant A.

Authorization Services cung cấp mô hình biểu diễn tài nguyên, hành động và quy tắc ra quyết định. Năm khái niệm nền tảng gồm:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Resource server | API hoặc dịch vụ nào sở hữu miền tài nguyên được bảo vệ? | `invoice-api` |
| Resource | Đối tượng hoặc đơn vị bảo vệ là gì? | Hóa đơn `INV-1042` |
| Scope | Người gọi muốn làm gì với tài nguyên? | `read`, `approve`, `export` |
| Policy | Điều kiện nào được dùng để quyết định? | Có role duyệt hóa đơn và thuộc nhóm kế toán |
| Permission | Policy nào chi phối việc truy cập resource hoặc scope cụ thể? | Quyền `approve` trên `INV-1042` gắn với các policy xét duyệt |

Các thành phần này không thay thế nhau. Resource mô tả đối tượng; scope mô tả hành động; policy mô tả điều kiện; permission nối điều kiện với đối tượng hoặc hành động cần bảo vệ.

## 2. Mô hình tổng thể và nơi thực thi

Xét một hệ thống có trình duyệt, API hóa đơn và Keycloak:

```mermaid
flowchart LR
    U[Người dùng qua ứng dụng] -->|Yêu cầu đọc hóa đơn| API[Invoice API: điểm thực thi]
    API -->|Xác định resource và scope| CHECK[Kiểm tra quyền]
    CHECK -->|Yêu cầu quyết định hoặc quyền| KC[Keycloak Authorization Services]
    KC --> RS[Resource server invoice-api]
    RS --> R[Resource INV-1042]
    R --> S[Scope read]
    S --> PERM[Permission đọc hóa đơn]
    PERM --> POL[Policy được liên kết]
    KC -->|Kết quả hoặc token quyền| CHECK
    CHECK -->|Cho phép hoặc từ chối| API
```

Sơ đồ thể hiện trách nhiệm logic. Không phải mọi triển khai đều gọi Keycloak cho từng HTTP request. API có thể kiểm tra quyền trong token đã được cấp, dùng kết quả quyết định trực tuyến hoặc áp dụng cơ chế cache phù hợp.

Cần phân biệt hai vai trò:

- **Điểm quyết định chính sách:** đánh giá các policy và tạo ra kết quả phân quyền; Keycloak đảm nhận vai trò này trong mô hình Authorization Services.
- **Điểm thực thi:** chặn hoặc cho yêu cầu đi tiếp tại API, gateway hoặc thành phần bảo vệ tài nguyên.

Chỉ bật Authorization Services và tạo policy chưa làm API tự được bảo vệ. API phải xác thực token và thực thi kết quả. Nếu endpoint bỏ qua kiểm tra quyền, cấu hình policy trong Keycloak không tự ngăn endpoint trả dữ liệu.

Một ứng dụng frontend cũng không phải ranh giới thực thi đáng tin cậy: người dùng có thể gọi API trực tiếp dù nút thao tác đã bị ẩn trên giao diện.

## 3. Resource server: miền quản lý tài nguyên

Trong Keycloak Authorization Services, resource server thường được cấu hình thông qua một client đại diện cho API được bảo vệ. Client này được bật khả năng Authorization theo điều kiện của phiên bản và cấu hình triển khai.

Ví dụ:

```text
Realm: company
Client đại diện API: invoice-api
Miền dữ liệu: hóa đơn
Scopes nghiệp vụ: read, approve, export
```

Client đăng nhập của trình duyệt và client đại diện resource server có thể là hai client khác nhau:

```text
invoice-web  -> ứng dụng giao diện thực hiện đăng nhập
invoice-api  -> API sở hữu tài nguyên và nhận yêu cầu truy cập
```

Điều này giúp tách cấu hình đăng nhập, redirect URI và đặc tính bảo mật của giao diện khỏi miền phân quyền của API. Không cung cấp secret của resource server cho ứng dụng chạy trong trình duyệt.

Resource server xác định ranh giới chứa các resource, scope, permission và policy liên quan. Hai API có cùng scope tên `read` không tự chia sẻ quyền. Quyền đọc trong miền `invoice-api` không tự cấp quyền đọc trong miền `payroll-api`.

Khi một token hoặc yêu cầu phân quyền nêu đích nhận, cần xác định đúng resource server. Tên scope đúng nhưng đích nhận sai vẫn không phải căn cứ để cho truy cập.

### Chủ thể gọi và resource server là hai vấn đề riêng

API có thể sở hữu thông tin xác thực riêng để quản lý cấu hình hoặc thực hiện lời gọi máy với máy. Thông tin xác thực đó không chứng minh người dùng hiện tại được truy cập mọi tài nguyên.

Nếu một yêu cầu mang ngữ cảnh người dùng, luồng đánh giá phải giữ đúng danh tính người dùng hoặc cơ chế ủy quyền được thiết kế. Không thay token người dùng bằng token service account có đặc quyền rồi coi kết quả là quyền của người dùng.

## 4. Resource: đối tượng cần bảo vệ

Resource là biểu diễn của một đối tượng hoặc đơn vị mà hệ thống muốn kiểm soát truy cập. Nó có thể tương ứng với một hóa đơn, tài liệu, dự án hoặc một tập tài nguyên có quy tắc chung.

Một resource có thể chứa những thông tin như:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| ID | Định danh nội bộ của resource trong hệ thống phân quyền |
| Name | Tên để quản lý và nhận diện |
| Type | Loại tài nguyên, ví dụ `urn:example:invoice` |
| URI | Địa chỉ hoặc đường dẫn liên quan đến tài nguyên |
| Scopes | Những hành động được mô hình hóa cho tài nguyên |
| Owner | Chủ sở hữu resource theo mô hình được sử dụng |
| Attributes | Metadata bổ sung như mã tenant hoặc phòng ban |

Ví dụ minh họa về mặt thiết kế:

```json
{
  "name": "invoice:INV-1042",
  "type": "urn:example:invoice",
  "uris": ["/invoices/INV-1042"],
  "scopes": ["read", "approve", "export"],
  "attributes": {
    "tenant_id": ["tenant-a"],
    "department": ["finance"]
  }
}
```

Đây là mô hình dữ liệu để giải thích, không phải hợp đồng request dùng chung cho mọi endpoint quản trị. Khi cấu hình qua API, phải dùng schema đúng của endpoint và phiên bản đang triển khai.

### Phân biệt ID nghiệp vụ và ID phân quyền

`INV-1042` là ID nghiệp vụ của hóa đơn. Resource ID do Keycloak cấp có thể là một giá trị khác. Ứng dụng phải có ánh xạ rõ ràng, nhất quán giữa hai ID này.

Không sử dụng `rsname` hay một tên hiển thị có thể đổi làm khóa bảo mật nếu hợp đồng thực thi yêu cầu ID ổn định. Không cho caller tự khai resource ID rồi bỏ qua việc đối chiếu nó với hóa đơn thực sự được đọc.

Ví dụ, nếu URL yêu cầu `INV-1042` nhưng token chỉ cấp quyền cho resource của `INV-2000`, API phải từ chối. Việc cả hai resource đều có scope `read` không làm chúng tương đương.

### Metadata chưa phải quy tắc phân quyền

Thêm attribute `tenant_id=tenant-a` vào resource không tự tạo điều kiện “chỉ người dùng tenant A được đọc”. Điều kiện này phải được policy hoặc logic thực thi hỗ trợ và kiểm tra đúng.

Tương tự, owner không tự động có mọi quyền chỉ vì tên owner xuất hiện trong resource. Quyền của owner phụ thuộc cấu hình và cơ chế quản lý quyền đang dùng, bao gồm các khả năng liên quan UMA nếu được bật.

URI cũng không tự bảo vệ endpoint. Việc ánh xạ request tới resource phụ thuộc điểm thực thi và quy tắc matcher của công cụ tích hợp. Không giả định mọi công cụ đều hiểu wildcard hoặc mẫu URI giống nhau.

## 5. Scope: hành động trong miền tài nguyên

Authorization scope biểu diễn một hành động hoặc khả năng có thể được yêu cầu trên resource, chẳng hạn:

```text
read      -> xem thông tin hóa đơn
approve   -> phê duyệt hóa đơn
export    -> xuất dữ liệu hóa đơn
```

Scope nên diễn đạt hành vi nghiệp vụ đủ rõ để lập quy tắc và kiểm thử. Không cần dùng đúng tên HTTP method làm scope.

| Endpoint | Resource | Scope hợp lý |
| --- | --- | --- |
| `GET /invoices/INV-1042` | Hóa đơn `INV-1042` | `read` |
| `POST /invoices/INV-1042/approval` | Hóa đơn `INV-1042` | `approve` |
| `GET /invoices/INV-1042/export` | Hóa đơn `INV-1042` | `export` |

Hai request cùng dùng `GET` vẫn có thể cần scope khác nhau. Xuất một tệp chứa dữ liệu nhạy cảm có thể có rủi ro khác với xem một màn hình tóm tắt.

Ngược lại, nhiều endpoint có thể cùng thực hiện một hành động nghiệp vụ và dùng chung scope. Việc đặt scope cần bám vào ranh giới quyền, không chỉ bám vào cách API chia route.

### Authorization scope khác OAuth/OIDC scope

Trong cùng hệ sinh thái có nhiều khái niệm mang tên scope:

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| OIDC scope | `openid`, `profile`, `email` | Liên quan giao thức đăng nhập và thông tin được yêu cầu |
| Client scope trong Keycloak | Một nhóm mapper và cấu hình scope dùng lại | Tổ chức cấu hình token và role scope mapping của client |
| Authorization scope | `read`, `approve` của `invoice-api` | Mô tả hành động trên tài nguyên trong Authorization Services |

Không suy rằng có chuỗi `read` trong claim `scope` của một access token bất kỳ là đủ để đọc mọi hóa đơn. Điểm thực thi phải kiểm tra quyền theo đúng hợp đồng, bao gồm resource, hành động và đích nhận.

Tương tự, việc khai báo scope `approve` trên resource chỉ nói rằng hành động đó được mô hình hóa. Nó chưa cấp quyền phê duyệt cho người dùng nào.

## 6. Policy: điều kiện ra quyết định

Policy biểu diễn quy tắc đánh giá một hoặc nhiều điều kiện. Những điều kiện có thể dựa trên role, group, người dùng, client, thời gian hoặc các khả năng được phiên bản và cấu hình hỗ trợ.

Ví dụ:

| Policy | Điều kiện khái niệm |
| --- | --- |
| `is-invoice-reviewer` | Chủ thể có role xét duyệt hóa đơn |
| `belongs-to-finance` | Chủ thể thuộc nhóm tài chính được xác định |
| `within-approval-window` | Thời điểm nằm trong khoảng được cho phép |
| `approval-eligibility` | Tổng hợp các policy xét duyệt theo chiến lược đã chọn |

Policy có thể được dùng lại cho nhiều permission. Ví dụ `is-invoice-reviewer` có thể tham gia permission phê duyệt ở nhiều loại tài nguyên.

Một role là dữ kiện để policy đánh giá, không nhất thiết là toàn bộ quyết định. Role `invoice-reviewer` có thể là điều kiện cần nhưng vẫn chưa đủ nếu yêu cầu còn có giới hạn tenant, group hoặc trạng thái hóa đơn.

Không phải mọi điều kiện nghiệp vụ đều có một policy tích hợp sẵn. Quy tắc như “người duyệt không được là người tạo hóa đơn” hoặc “chỉ duyệt khi tổng tiền chưa vượt hạn mức hiện tại” có thể cần dữ liệu và logic ở ứng dụng, hoặc một cơ chế mở rộng phù hợp. Không giả định khai báo attribute sẽ tự tạo được những phép so sánh này.

### Một policy có thể được tái sử dụng, nhưng phải giữ nguyên ý nghĩa

Nếu policy `is-invoice-reviewer` đang được nhiều permission dùng, thay đổi điều kiện của policy sẽ ảnh hưởng tất cả các permission đó.

Do đó, tên policy nên phản ánh điều kiện ổn định. Không đổi một policy kiểm tra role thành policy “mọi nhân viên đều được phép” chỉ để sửa nhanh một ca bị từ chối ở một endpoint.

## 7. Permission: nối tài nguyên với điều kiện

Permission xác định resource hoặc scope nào được bảo vệ bởi những policy nào. Đây là chỗ trả lời câu hỏi: **đối với đối tượng hoặc hành động cụ thể này, phải áp dụng bộ điều kiện nào?**

Hai nhóm thường gặp:

| Nhóm permission | Trọng tâm | Khi sử dụng |
| --- | --- | --- |
| Resource-based permission | Một hoặc nhiều resource, hoặc tài nguyên thuộc một type theo cấu hình | Khi cần gắn điều kiện với miền tài nguyên |
| Scope-based permission | Một hoặc nhiều scope, với ràng buộc resource phù hợp | Khi cần phân biệt quyền theo hành động như `read` và `approve` |

Resource-based permission không nên được hiểu là mặc nhiên chỉ cấp một hành động hẹp. Cần kiểm tra ảnh hưởng của nó tới các scope và yêu cầu quyền trong cấu hình thực tế. Nếu yêu cầu cần phân biệt rõ từng hành động, scope-based permission thường thể hiện hợp đồng đó trực tiếp hơn.

Với scope-based permission, không chỉ chọn đúng scope mà còn phải xác định đúng phạm vi resource. Một permission áp dụng cho scope trên nhiều tài nguyên có thể rộng hơn dự định.

Ví dụ thiết kế:

```text
Permission: invoice-1042-read
  Resource: invoice:INV-1042
  Scope: read
  Policy: is-finance-reader

Permission: invoice-1042-approve
  Resource: invoice:INV-1042
  Scope: approve
  Policy: approval-eligibility
```

Trong ví dụ này, người được đọc chưa chắc được phê duyệt. Hai permission có thể dựa trên hai điều kiện khác nhau dù áp dụng cùng resource.

### Resource type giúp dùng lại cấu hình

Nếu nhiều hóa đơn cùng loại dùng quy tắc chung, có thể thiết kế permission theo resource type ở nơi tính năng hỗ trợ thay vì tạo thủ công một cấu hình giống nhau cho từng hóa đơn.

Tuy nhiên, type chỉ phân loại tài nguyên. Gán type `urn:example:invoice` không tự làm các hóa đơn có cùng owner, tenant hoặc quyền truy cập. Nếu áp dụng permission theo type, phải kiểm tra nó không mở quyền trên toàn bộ hóa đơn khi yêu cầu chỉ cho phép một tập con.

## 8. Tổng hợp policy: OR, AND và số đông có ý nghĩa khác nhau

Khi nhiều policy tham gia một quyết định, chiến lược tổng hợp ảnh hưởng trực tiếp tới kết quả. Các tên thường gặp gồm:

| Chiến lược | Ý nghĩa tổng quát |
| --- | --- |
| `Affirmative` | Chỉ cần ít nhất một kết quả cho phép theo tầng tổng hợp đó |
| `Unanimous` | Các policy tham gia ở tầng đó đều phải cho phép |
| `Consensus` | Số kết quả cho phép phải lớn hơn số kết quả từ chối; hòa không tạo kết quả cho phép |

Giả sử nghiệp vụ yêu cầu có role xét duyệt **và** thuộc nhóm tài chính:

| Có role xét duyệt | Thuộc nhóm tài chính | Kết quả cần có |
| --- | --- | --- |
| Không | Không | Từ chối |
| Có | Không | Từ chối |
| Không | Có | Từ chối |
| Có | Có | Cho phép, nếu các điều kiện khác cũng thỏa mãn |

Nếu tổng hợp hai điều kiện này bằng `Affirmative`, một người chỉ có role nhưng không thuộc nhóm vẫn có thể được cho phép tại tầng đó. Đây là lỗi mô hình hóa dù từng policy riêng lẻ đều trả kết quả đúng.

Có thể dùng một aggregate policy để kết hợp các policy thành một điều kiện tổng hợp. Khi có nhiều tầng tổng hợp, cần xem cả chiến lược bên trong aggregate lẫn chiến lược ở permission và các tầng đánh giá liên quan. Một tầng dùng AND không bảo đảm toàn bộ quyết định cuối cùng cũng là AND.

Keycloak còn có khái niệm logic dương hoặc logic phủ định trong policy. Đảo logic một policy không đồng nghĩa tạo ra cơ chế “deny luôn thắng” trên toàn hệ thống. Không suy luận kết quả từ tên policy như `deny-export`; hãy kiểm tra bảng chân trị và đường tổng hợp thực tế.

## 9. Chạy xuyên suốt ví dụ phê duyệt hóa đơn

Yêu cầu nghiệp vụ:

> Người có role `invoice-reviewer` và thuộc nhóm tài chính được yêu cầu phê duyệt hóa đơn. Hệ thống vẫn phải ngăn truy cập chéo tenant và không cho phê duyệt hóa đơn đã đóng.

Phân chia trách nhiệm:

| Thành phần | Cấu hình hoặc trách nhiệm |
| --- | --- |
| Resource server | Client `invoice-api` |
| Resource | Biểu diễn của hóa đơn `INV-1042` |
| Scope | `approve` |
| Policy thứ nhất | Kiểm tra role `invoice-reviewer` |
| Policy thứ hai | Kiểm tra nhóm tài chính |
| Aggregate policy | Kết hợp hai điều kiện theo yêu cầu tất cả đều thỏa mãn |
| Permission | Gắn `approve` trên resource đích với aggregate policy |
| API | Xác định đúng hóa đơn, kiểm tra tenant, trạng thái hiện tại và thực thi kết quả quyền |

Đối với giới hạn tenant và trạng thái, phải xác định nơi nào thật sự kiểm tra. Nếu các điều kiện đó chưa được biểu diễn và đánh giá đúng trong Keycloak, API phải kiểm tra chúng bằng dữ liệu đáng tin cậy của hệ thống nghiệp vụ.

Không đưa `tenant_id` từ request vào làm căn cứ duy nhất. API phải đối chiếu chủ thể và hóa đơn với quan hệ tenant đã được xác lập đáng tin cậy.

Một luồng xử lý hợp lý:

1. API xác thực token và nhận diện chủ thể.
2. API tra hóa đơn theo ID trong ngữ cảnh tenant được phép.
3. API ánh xạ hóa đơn sang resource và xác định scope `approve`.
4. API lấy hoặc kiểm tra quyết định quyền cho đúng chủ thể, resource server, resource và scope.
5. API kiểm tra trạng thái nghiệp vụ hiện tại và các giới hạn còn lại.
6. Chỉ khi mọi kiểm tra bắt buộc đều đạt, API ghi nhận phê duyệt và audit.

Kiểm tra nghiệp vụ và cập nhật cần bảo đảm nhất quán, tránh trường hợp hóa đơn đổi trạng thái sau kiểm tra nhưng trước khi ghi. Một token quyền đã cấp không đóng băng trạng thái nghiệp vụ của hóa đơn.

## 10. Quyền được mang tới API như thế nào?

Trong các luồng phù hợp của Authorization Services, Keycloak có thể cấp token chứa quyền, thường được gọi là RPT, viết đầy đủ là Requesting Party Token. Token thể hiện các quyền đã được cấp, không chỉ danh tính người gọi.

Trích đoạn minh họa:

```json
{
  "aud": "invoice-api",
  "authorization": {
    "permissions": [
      {
        "rsid": "<keycloak-resource-id-for-INV-1042>",
        "rsname": "invoice:INV-1042",
        "scopes": ["read"]
      }
    ]
  }
}
```

Định dạng claim cụ thể chịu ảnh hưởng của luồng và cấu hình. API phải dùng hợp đồng đã thống nhất, không tự suy luận quyền từ ví dụ JSON.

Với trích đoạn trên, quyền `read` không cấp `approve`. Nó cũng không cấp `read` cho hóa đơn khác.

Kiểm tra ở API bao gồm:

- Token có chữ ký, issuer và thời hạn hợp lệ.
- Token được dùng đúng đích nhận theo hợp đồng của API.
- Permission tương ứng đúng resource đang được truy cập.
- Scope cần thiết có trong quyền đã được cấp.
- Các giới hạn nghiệp vụ ngoài token vẫn được thực thi.

Giải mã JWT chỉ để nhìn payload không phải xác minh token. Có token với role hợp lệ cũng không tự đồng nghĩa đã có permission cần thiết cho một resource.

Một cách tích hợp khác là lấy quyết định trực tuyến từ dịch vụ phân quyền thay vì chỉ đọc token quyền. Cách chọn luồng phụ thuộc yêu cầu độ trễ, mức độ cập nhật của chính sách và khả năng của điểm thực thi. Dù chọn cách nào, lỗi kết nối hoặc phản hồi không hợp lệ không được tự biến thành cho phép đối với tài nguyên cần bảo vệ.

## 11. Tránh nhầm quyền cấu hình với quyền nghiệp vụ

Quyền quản lý resource, scope, policy hoặc permission là quyền điều hành hệ thống phân quyền. Nó khác với quyền `read` hay `approve` trên hóa đơn.

Một chủ thể được phép sửa policy có thể thay đổi điều kiện cấp quyền cho người khác. Vì vậy, phải tách việc quản trị cấu hình khỏi caller nghiệp vụ thông thường.

Tương tự, Protection API và các khả năng UMA liên quan tới quản lý tài nguyên, permission ticket hoặc chia sẻ quyền có mô hình xác thực và vòng đời riêng. Không cung cấp token quản trị hoặc thông tin xác thực của resource server cho frontend chỉ để frontend “tự xin quyền”.

Nếu ứng dụng cho người dùng chia sẻ tài nguyên của mình, cần thiết kế rõ owner, phạm vi chia sẻ và quyền của người nhận. Không mặc định việc dùng Authorization Services đồng nghĩa ứng dụng đã có một luồng chia sẻ tài nguyên hoàn chỉnh.

## 12. Chọn độ chi tiết của resource

Có hai cách thiết kế phổ biến, mỗi cách có đánh đổi:

| Cách mô hình hóa | Ưu điểm | Điều phải xử lý |
| --- | --- | --- |
| Một resource cho từng đối tượng nghiệp vụ | Phân quyền theo đối tượng rõ ràng, thuận lợi khi mỗi đối tượng có quyền khác nhau | Đồng bộ tạo, đổi, xóa resource; số lượng resource và permission có thể lớn |
| Resource đại diện một loại hoặc miền đối tượng | Ít đối tượng phân quyền hơn, dễ áp dụng quy tắc chung | Phải có cách tin cậy để kiểm tra tenant, owner hoặc đối tượng cụ thể khi thực thi |

Không có lựa chọn đúng cho mọi hệ thống. Nếu mỗi hóa đơn có cơ chế chia sẻ riêng, mô hình theo từng hóa đơn có thể phù hợp. Nếu quyền phụ thuộc chủ yếu vào tenant và trạng thái nghiệp vụ thay đổi nhanh, cần cân nhắc phần quyết định nào nằm ở ứng dụng.

Khi mỗi đối tượng có một resource, thiết kế vòng đời đồng bộ:

- Tạo đối tượng và đăng ký resource theo quy trình có xử lý thất bại.
- Lưu ánh xạ ID đáng tin cậy.
- Cập nhật metadata khi owner hoặc tenant thay đổi.
- Thu hồi hoặc xóa resource khi đối tượng kết thúc vòng đời theo chính sách.
- Ngăn cấp lại nhầm quyền do tái sử dụng ID hoặc ánh xạ cũ.

Không xem dữ liệu phân quyền là một bản sao có thể tùy ý chậm trễ nếu độ trễ đó mở quyền cho người không còn được phép.

## 13. Kiểm chứng mô hình bằng ma trận truy cập

Một cấu hình được lưu thành công chưa chứng minh mô hình đúng. Cần kiểm thử từng chiều của bộ ba **chủ thể – resource – scope**, cùng ngữ cảnh có liên quan.

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Người có quyền đọc, yêu cầu `read` đúng hóa đơn | Cho phép |
| Cùng người đó yêu cầu `approve` khi chưa đủ điều kiện | Từ chối |
| Người có role xét duyệt nhưng thiếu group bắt buộc | Từ chối |
| Người có group nhưng thiếu role bắt buộc | Từ chối |
| Người có đầy đủ điều kiện, đúng tenant, hóa đơn còn được duyệt | Cho phép |
| Người có cùng role nhưng thuộc tenant khác | Từ chối |
| Token cấp quyền cho hóa đơn khác | Từ chối |
| Hóa đơn đã đóng dù token còn hạn | Từ chối theo quy tắc nghiệp vụ |
| Thiếu token hoặc token sai issuer, sai đích nhận | Từ chối |
| Không có permission áp dụng | Từ chối theo chế độ bảo vệ đã chọn |
| Dịch vụ phân quyền không sẵn sàng và không có quyết định hợp lệ dùng được | Không tự động cấp quyền |

Có thể dùng công cụ đánh giá policy trong Keycloak để xem kết quả từng điều kiện. Tuy nhiên, kiểm tra này chưa chứng minh API đã ánh xạ đúng URL, kiểm tra đúng token hoặc chặn truy cập chéo tenant. Cần thêm kiểm thử qua đường request thật của API.

Nếu sử dụng cache hoặc token quyền có thời hạn, cần thử cả tình huống policy thay đổi sau khi quyền đã được cấp. Hệ thống phải hiểu khoảng trễ trước khi thay đổi có hiệu lực tại điểm thực thi và chọn thời hạn phù hợp với rủi ro.

## 14. Những lỗi mô hình hóa thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Tạo scope nhưng chưa tạo permission | Có tên hành động nhưng chưa có đường cấp quyền phù hợp | Gắn resource/scope với policy qua permission |
| Có policy nhưng không được permission nào sử dụng | Policy không tác động vào yêu cầu dự kiến | Kiểm tra các liên kết từ permission tới policy |
| Dùng `Affirmative` cho các điều kiện bắt buộc đồng thời | Một điều kiện đạt có thể đủ để cho phép | Viết bảng chân trị và chọn chiến lược đúng ở từng tầng |
| Chỉ kiểm tra scope `read`, bỏ qua resource ID | Quyền một đối tượng có thể bị dùng cho đối tượng khác | Đối chiếu đầy đủ resource và hành động |
| Tin attribute tenant tự tạo cách ly | Truy cập chéo tenant | Xác định policy hoặc kiểm tra ứng dụng thực sự thực thi giới hạn |
| Khai báo URI rồi bỏ kiểm tra ở API | API vẫn trả dữ liệu trực tiếp | Cài điểm thực thi trên mọi đường truy cập cần bảo vệ |
| Dùng token service account để đại diện tùy ý cho người dùng | Quyết định dựa trên sai chủ thể | Giữ đúng danh tính và luồng ủy quyền |
| Chỉ kiểm tra trường hợp được phép | Không phát hiện quyền quá rộng | Kiểm thử phủ định với tenant, resource và scope khác |
| Giữ cấu hình mặc định quá rộng khi đưa vào sử dụng | Yêu cầu ngoài hợp đồng vẫn có thể được cho phép | Rà soát resource, permission và policy thực tế được tạo ban đầu |

Resource server xác định miền bảo vệ; resource xác định đối tượng; scope xác định hành động; policy xác định điều kiện; permission nối chúng thành một quy tắc có thể đánh giá. Mô hình chỉ hoàn chỉnh khi điểm thực thi kiểm tra đúng kết quả và mọi đường truy cập tới dữ liệu đều tuân theo ranh giới đó.