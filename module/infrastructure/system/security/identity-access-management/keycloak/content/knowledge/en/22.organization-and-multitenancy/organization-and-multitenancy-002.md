# Organizations và mô hình thành viên theo phiên bản hỗ trợ

## Mục tiêu và bối cảnh

Một nền tảng SaaS có thể phục vụ nhiều công ty trong cùng một realm Keycloak. Mỗi công ty có thành viên, miền email và nhà cung cấp danh tính riêng; một chuyên gia tư vấn có thể làm việc cho nhiều công ty. Organizations cung cấp mô hình để biểu diễn những quan hệ tổ chức đó trong nền tảng danh tính.

Tuy nhiên, khả năng của Organizations phát triển qua các phiên bản. Không nên lấy ảnh chụp giao diện hoặc tài liệu `latest` rồi giả định mọi bản Keycloak đã triển khai đều có cùng chức năng, mặc định và hành vi vòng đời tài khoản.

Sau bài này, người học có thể:

- Phân biệt realm user, organization, membership và tenant nghiệp vụ.
- Chọn managed hoặc unmanaged membership theo quyền sở hữu vòng đời danh tính.
- Xác định các khả năng phải kiểm tra theo phiên bản triển khai.
- Hiểu cách onboarding và ngữ cảnh tổ chức đi vào token.
- Thiết kế phân quyền tenant và offboarding mà không dựa riêng vào tên miền email hoặc một role chung.

Nội dung sử dụng giao diện và khái niệm giao thức chung, không phụ thuộc Java/Spring hay framework ứng dụng.

## 1. Organization biểu diễn điều gì trong một realm?

Ví dụ có realm `customers`, hai khách hàng Acme và Globex:

```text
Realm customers
├── Organization acme
│   ├── Thành viên
│   ├── Miền email được cấu hình
│   └── Liên kết nhà cung cấp danh tính
└── Organization globex
    ├── Thành viên
    ├── Miền email được cấu hình
    └── Liên kết nhà cung cấp danh tính
```

Các khái niệm cần tách:

| Khái niệm | Vai trò |
|---|---|
| Realm | Miền quản trị danh tính và nguồn issuer của token |
| Realm user | Tài khoản danh tính được quản lý trong realm |
| Organization | Tổ chức được mô hình hóa trong realm |
| Membership | Quan hệ giữa tài khoản và organization, có ý nghĩa vòng đời |
| Tenant nghiệp vụ | Phạm vi dữ liệu, cấu hình và quyền trong ứng dụng SaaS |
| Group | Cấu trúc nhóm thành viên; phạm vi realm hoặc organization tùy khả năng phiên bản |

Một organization có thể được ánh xạ tới một tenant nghiệp vụ, nhưng đây là quyết định của ứng dụng. Keycloak không tự phân vùng các bảng hóa đơn, kho tài liệu hay hàng đợi của hệ thống SaaS.

Các organization dùng chung realm vẫn nằm trong cùng miền issuer. Chúng không tự có mọi mức cách ly như khi sử dụng các realm khác nhau. Nếu khách hàng yêu cầu chính sách danh tính, quản trị hoặc ranh giới cách ly riêng, cần đánh giá mô hình kiến trúc tương ứng thay vì chỉ tạo thêm organization.

## 2. Chốt phiên bản trước khi chốt mô hình

Một số mốc chính thức để đối chiếu:

| Mốc | Ý nghĩa cho thiết kế |
|---|---|
| Keycloak 25 | Organizations được giới thiệu ở trạng thái technology preview |
| Keycloak 26.0 | Organizations trở thành tính năng được hỗ trợ |
| Keycloak 26.6 | Bổ sung organization groups với cây nhóm riêng trong từng organization |
| Keycloak 26.7 | Bổ sung các khả năng quản trị organization và gán role cho organization groups |

Nguồn mốc phát hành: [Keycloak 25.0](https://www.keycloak.org/2024/06/keycloak-2500-released.html), [Keycloak 26.0](https://www.keycloak.org/2024/10/keycloak-2600-released), [Keycloak 26.6](https://www.keycloak.org/2026/04/keycloak-2660-released) và [Keycloak 26.7](https://www.keycloak.org/2026/07/keycloak-2670-released).

Bảng không có nghĩa mọi patch trong một nhánh đều có cùng lỗi đã sửa hoặc cùng mặc định. Với bản phân phối có hỗ trợ thương mại, cũng cần đối chiếu tài liệu và vòng đời hỗ trợ của đúng bản phân phối đó.

Hồ sơ triển khai nên ghi:

```text
Sản phẩm/phân phối:
Phiên bản đầy đủ và image đang chạy:
Feature Organizations có khả dụng ở server không:
Organizations đã bật tại realm nào:
Tài liệu đúng phiên bản:
Khả năng membership nhiều tổ chức đã được kiểm chứng:
Khả năng IdP, groups, token mapper và delegated administration cần dùng:
```

Ở các bản hỗ trợ, cấu hình realm thường có công tắc Organizations trong Realm Settings; bật tính năng cho realm rồi mới có khu vực quản lý tương ứng. Trạng thái feature ở server và cấu hình realm là hai bước cần kiểm tra theo phiên bản, đặc biệt khi nâng từ bản preview.

Không suy ra rằng có mục Organizations trên menu đồng nghĩa hệ thống đã hỗ trợ mọi chức năng đang thấy trong tài liệu mới hơn.

## 3. Thành viên vẫn là danh tính trong realm

Về mô hình, thành viên organization được liên kết với tài khoản trong realm. Tài liệu hiện hành mô tả một người dùng có thể liên kết một hoặc nhiều organization, đồng thời quản lý từ trang thành viên của tổ chức hoặc trang người dùng.

Khả năng tham gia nhiều organization cần được xác minh trên bản đang triển khai, gồm giao diện, API, login flow và mapping token. Không đưa giả định một-người-một-tổ-chức vào schema ứng dụng nếu sản phẩm cần người dùng làm việc cho nhiều khách hàng.

Ví dụ:

```mermaid
flowchart LR
    R[Realm customers] --> U1[User Minh]
    R --> U2[User Lan]
    U1 -->|Membership| A[Organization acme]
    U1 -->|Membership| G[Organization globex]
    U2 -->|Membership| A
    A --> TA[Tenant dữ liệu Acme trong SaaS]
    G --> TG[Tenant dữ liệu Globex trong SaaS]
```

Sơ đồ là mô hình nghiệp vụ, không phải biểu diễn nội bộ database Keycloak. Hai membership của Minh không tạo ra hai người dùng độc lập chỉ vì có hai tổ chức.

Ứng dụng nên nhận dạng principal bằng issuer và subject đã xác thực. Còn liên kết organization–tenant cần khóa và bảng ánh xạ rõ ràng; không chỉ dùng tên hiển thị của công ty.

## 4. Managed và unmanaged mô tả vòng đời, không phải mức đặc quyền

Đây là khác biệt quan trọng nhất khi thiết kế membership:

| Tiêu chí | Managed member | Unmanaged member |
|---|---|---|
| Quan hệ vòng đời | Tài khoản gắn với vòng đời organization quản lý nó | Tài khoản có thể tồn tại độc lập với organization |
| Xóa membership/organization | Có thể dẫn đến xóa tài khoản khỏi realm theo mô hình managed | Gỡ quan hệ organization nhưng giữ tài khoản realm |
| Phù hợp với ví dụ | Danh tính được tổ chức sở hữu và quản lý theo hợp đồng onboarding | Tài khoản có sẵn, chuyên gia tư vấn hoặc danh tính cần tiếp tục tồn tại |
| Có tự mang quyền quản trị không? | Không | Không |

Định nghĩa và hậu quả xóa tài khoản được nêu trong [Managing organization members của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/managing-members.adoc).

### 4.1. Ví dụ managed: tổ chức sở hữu danh tính

Lan được onboarding theo một cấu hình mà Acme là nguồn quản lý vòng đời danh tính. Khi membership của Lan ở Acme được xác định là managed, thao tác gỡ thành viên không còn là thay đổi một liên kết đơn giản: nó có thể xóa tài khoản Lan khỏi realm.

Điều này phù hợp nếu tổ chức thực sự sở hữu danh tính và sản phẩm muốn tài khoản chấm dứt cùng tổ chức. Nhưng nếu tài khoản đó còn tham gia tổ chức khác hoặc có liên kết nghiệp vụ quan trọng, phải đánh giá hậu quả trên toàn tài khoản.

Managed member không đồng nghĩa “người dùng đã được cấp mọi quyền của Acme”. Role, scope và quyền trên tài nguyên vẫn phải được xác định riêng.

### 4.2. Ví dụ unmanaged: quan hệ thành viên độc lập

Minh đã có tài khoản realm trước khi được thêm vào Acme, rồi tiếp tục tham gia Globex. Một mô hình unmanaged cho phép gỡ membership Acme mà không chủ ý xóa danh tính Minh khỏi realm.

Tuy nhiên, việc tài khoản còn tồn tại không có nghĩa Minh còn được truy cập dữ liệu Acme. Ứng dụng phải cập nhật quyền tenant và xử lý token/phiên đã cấp theo chính sách thu hồi.

### 4.3. Không suy membership type chỉ từ đường đi onboarding

Tài liệu ở những giai đoạn trước mô tả người dùng đi qua IdP gắn với organization thường trở thành managed. Trong tài liệu hiện hành, liên kết IdP–organization có thể có cấu hình membership type theo từng association. Xem [Managing identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/managing-identity-providers.adoc).

Do đó, không ghi một quy tắc bất biến như “đăng nhập qua IdP thì luôn managed” vào thiết kế cho mọi phiên bản. Hãy kiểm tra cấu hình liên kết và kết quả membership thực tế trên bản được hỗ trợ.

Tương tự, lời mời dành cho người đã có tài khoản và lời mời dẫn tới tạo tài khoản mới cần được kiểm chứng riêng. Không dùng một nhãn chung “invited” để suy ra tài khoản có bị xóa khi offboarding hay không.

Nếu phiên bản hỗ trợ đổi membership type, đó là thay đổi chính sách vòng đời tài khoản. Chuyển sang managed có thể làm cho thao tác gỡ thành viên sau này trở thành thao tác xóa tài khoản; chuyển sang unmanaged cũng không tự tạo local credential nếu tài khoản trước đó chỉ đăng nhập qua IdP.

## 5. Các đường onboarding và quyết định cần quản trị

Những đường phổ biến gồm:

| Đường onboarding | Cần xác định trước |
|---|---|
| Thêm realm user đã có | Đúng subject, đúng organization, membership type sau khi thêm |
| Mời người dùng đã có tài khoản | Người nhận xác nhận gì, email nào được đối chiếu, kết quả membership |
| Mời người chưa có tài khoản | Cách đăng ký, email được ràng buộc, nguồn danh tính và vòng đời tài khoản mới |
| Đăng nhập qua IdP của organization | Điều kiện auto-membership, domain, broker flow và membership type |

Một quy trình onboarding khái niệm:

1. Xác định organization và tenant nghiệp vụ tương ứng.
2. Xác định người hoặc hệ thống được phép thêm thành viên.
3. Chọn nguồn danh tính và kiểu vòng đời cần thiết.
4. Thực hiện thêm/mời/liên kết theo giao diện hoặc API đúng phiên bản.
5. Kiểm tra membership được tạo, trạng thái tài khoản và dữ liệu token.
6. Chỉ cấp quyền ứng dụng theo chính sách onboarding đã được phê duyệt.

Lời mời là một bước trong vòng đời, chưa phải membership được chấp nhận. Cần xử lý hết hạn, gửi lại và hủy theo khả năng phiên bản; không cấp quyền chỉ vì đã gửi email.

Trong bài học này chỉ mô tả quy trình; không thực hiện gửi lời mời hoặc thay đổi người dùng trên một hệ thống thật.

### Miền email và IdP không thay thế kiểm tra tư cách thành viên

Tên miền email có thể tham gia định tuyến đăng nhập và điều kiện onboarding. Nhưng chuỗi `@acme.example` do caller tự khai không đủ để cấp quyền dữ liệu Acme.

Cần kiểm tra nguồn email, trạng thái xác minh và quy tắc liên kết tài khoản/IdP. Cấu hình một domain trong Keycloak cũng không thay quy trình tổ chức xác nhận quyền sử dụng domain đó.

Khả năng liên kết một IdP với nhiều organization, thiết lập auto-membership và domain routing phát triển theo phiên bản. Khi dùng IdP chung, phải kiểm chứng rằng người dùng không bị tự thêm vào mọi organization chỉ vì cùng đi qua một provider.

Với nguồn người dùng liên kết như LDAP, cũng cần xác minh giới hạn membership của đúng chế độ federation/import. Không giả định mọi tài khoản từ mọi user storage provider đều tham gia Organizations giống nhau.

## 6. Ngữ cảnh tổ chức cần được đưa vào token có chủ đích

Membership trong kho quản trị chưa có nghĩa mọi token đều chứa toàn bộ organization của người dùng. Client cần yêu cầu scope và mapper phù hợp với phiên bản/configuration.

Tài liệu hiện hành mô tả các dạng scope:

| Dạng | Ý nghĩa khái quát |
|---|---|
| `organization` | Ngữ cảnh một tổ chức; khi có nhiều membership có thể cần chọn tổ chức |
| `organization:acme` | Yêu cầu ngữ cảnh organization có alias acme |
| `organization:*` | Yêu cầu thông tin các organization mà người dùng là thành viên |

Một số bản hỗ trợ yêu cầu nhiều organization cụ thể bằng nhiều scope tương ứng. Cách trộn scope và hành vi khi alias không tồn tại hoặc không có membership phải được đối chiếu đúng phiên bản.

Organization Membership mapper kiểm soát dữ liệu được đưa vào token. ID và attributes không nên được giả định luôn xuất hiện theo mặc định. Xem [Mapping organization claims](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/organizations/mapping-organization-claims.adoc).

Ví dụ claim khi mapper đã được cấu hình để đưa organization ID vào access token:

```json
{
  "iss": "https://id.example.test/realms/customers",
  "sub": "user-minh",
  "aud": ["billing-api"],
  "organization": {
    "acme": {
      "id": "org-acme-id"
    }
  }
}
```

Đây là payload rút gọn minh họa. Nó không phải token ký hợp lệ và không cam kết mọi cấu hình Keycloak có cùng tập claim.

Những điều cần giữ rõ:

- Alias dùng trong scope không phải một bằng chứng quyền độc lập do frontend tự cấp.
- Organization context không thay audience của API.
- API dùng access token đã xác thực, không dùng ID token thay credential truy cập.
- Token có nhiều organization không cho phép truy cập mọi dữ liệu mà không kiểm tra tenant đích.
- Chỉ yêu cầu membership/attributes cần cho chức năng để hạn chế lộ thông tin và kích thước token.

Nếu ứng dụng cần một tenant hoạt động tại một thời điểm, hãy định nghĩa rõ cách chọn context và khi nào cần token theo context mới. Một dropdown đổi tenant trên UI không tự sửa nội dung token đang dùng.

## 7. Membership và quyền trong tenant là hai lớp khác nhau

Minh là thành viên Acme chưa chắc có quyền phê duyệt hóa đơn Acme. Anh ấy có thể chỉ được xem báo cáo. Trong Globex, cùng danh tính Minh có thể có quyền quản trị một phân hệ khác.

Một quyết định ứng dụng nên xét:

```text
Cho phép = access token hợp lệ cho API
           AND subject có membership phù hợp với tenant đích
           AND có quyền hành động trong tenant đó
           AND tài nguyên thực sự thuộc tenant đích
           AND điều kiện nghiệp vụ được đáp ứng
```

Pseudocode:

```text
principal = verifyExpectedAccessToken(request.authorization)
tenant = resolveTenantFromRoute(request.route)
organization = trustedTenantOrganizationMapping(tenant.id)

requireMembership(principal, organization)
requireTenantPermission(principal, tenant, "invoice:read")

invoice = loadInvoice(request.invoiceId)
require(invoice.tenantId == tenant.id)
return permittedInvoiceFields(invoice)
```

Đây là đặc tả ứng dụng, không phải một thư viện hay endpoint có sẵn của Keycloak. `requireMembership` phải dựa trên token đã xác thực hoặc nguồn membership được quản trị với chính sách độ mới rõ ràng.

Không lấy `X-Organization-Id` rồi coi đó là organization đã được xác thực. Header hoặc route có thể biểu diễn yêu cầu chọn tenant, nhưng vẫn phải đối chiếu tư cách thành viên và quyền thực tế.

Với cache, khóa cần phân biệt issuer, subject, tenant/organization và hành động liên quan. Cache một giá trị `isAdmin=true` theo mỗi user ID có thể làm quyền của Acme rò sang Globex.

## 8. Organization groups và role cần được đọc theo mốc phiên bản

Từ mốc hỗ trợ organization groups, mỗi organization có thể có cây nhóm riêng. Ví dụ Acme và Globex đều có `/Finance/Reviewers`, nhưng đó là hai nhóm khác nhau trong hai ngữ cảnh tổ chức.

Ở mốc 26.7, khả năng gán realm/client role cho organization group được mở rộng. Điều này không có nghĩa mọi bản 26.0 đã có cùng chức năng, hoặc tên role tự mang ranh giới tenant.

Ví dụ `invoice-approver` được kế thừa từ một nhóm Acme cần giữ đủ ngữ cảnh khi ứng dụng diễn giải quyền. Nếu ứng dụng chỉ đọc một role chung ở cấp toàn realm rồi cho phê duyệt ở mọi tenant, membership đa tổ chức có thể làm lộ đặc quyền ngoài ý muốn.

Cần kiểm tra mapper và cấu trúc token thực tế, đặc biệt dữ liệu group/role nằm ở cấp chung hay trong từng organization. Không thêm khả năng mới vào hợp đồng API nếu các client cũ chưa xử lý đúng.

Organization groups và realm groups cũng có khác biệt khả năng tích hợp. Tài liệu hiện hành nêu organization groups không được dùng trực tiếp trong Authorization Services group policies như realm groups. Xem [giới thiệu Organization Groups](https://github.com/keycloak/keycloak-web/blob/main/blog/2026/org-groups.adoc).

Do đó, nếu mô hình quyền cần chính sách group ở Authorization Services, phải kiểm chứng đường tích hợp hỗ trợ thay vì coi mọi nhóm xuất hiện trên giao diện đều có thể thay thế nhau.

## 9. Offboarding: gỡ membership khác xóa danh tính và khác xóa dữ liệu SaaS

Các thao tác có hậu quả khác nhau:

| Thao tác | Điều cần kiểm tra |
|---|---|
| Gỡ unmanaged member khỏi Acme | Tài khoản còn tồn tại nhưng không còn quyền Acme theo chính sách |
| Gỡ managed member | Tài khoản realm có thể bị xóa theo vòng đời managed |
| Vô hiệu organization | Hành vi đăng nhập của managed/unmanaged và metadata token theo phiên bản |
| Xóa organization | Membership, tài khoản managed và liên kết IdP; dữ liệu ứng dụng cần quy trình riêng |
| Thu hồi role | Quyền hành động thay đổi, nhưng không mặc định xóa membership |
| Xóa tài khoản realm | Tác động trên các membership và tham chiếu nghiệp vụ liên quan |

Gỡ tổ chức khỏi token mới không tự làm mọi access token đã phát hành biến mất. Phải thiết kế thời hạn token, cache, phiên ứng dụng và yêu cầu thu hồi quyền theo độ trễ chấp nhận được.

Nếu một managed account bị xóa rồi tạo lại, ứng dụng không nên tự coi tài khoản mới là cùng principal chỉ vì email giống nhau. Tham chiếu chủ sở hữu, audit và lịch sử nghiệp vụ cần giữ theo định danh đáng tin cậy.

Xóa organization trong Keycloak không tự xóa hóa đơn, file, dữ liệu phân tích hoặc bản backup trong SaaS. Nên có quy trình offboarding xuyên hệ thống với hành động và bằng chứng rõ ràng, thay vì dùng xóa danh tính như một lệnh dọn mọi dữ liệu.

Trước thao tác có thể xóa tài khoản, kiểm tra membership type và tác động trên những organization khác. Đây là một quyết định vòng đời có thể ảnh hưởng nhiều người dùng và ứng dụng, không phải một chỉnh sửa nhãn hiển thị.

## 10. Kiểm chứng khả năng trước khi nâng cấp hoặc mở cho khách hàng

Các ca dưới đây là tiêu chí kiểm chứng; bài học chưa chạy trên một deployment cụ thể.

| Ca | Điều cần chứng minh |
|---|---|
| Bật Organizations tại realm | Giao diện/API xuất hiện đúng theo feature của bản triển khai |
| Thêm realm user có sẵn | Membership đúng organization và đúng loại vòng đời |
| Mời user có sẵn và user mới | Hai luồng có kết quả membership và xác minh email phù hợp |
| Onboarding qua IdP | Chỉ thêm vào organization được phép, theo cấu hình association/domain |
| Một user tham gia hai organization | Login, chọn context, token và API không trộn quyền |
| Yêu cầu `organization:acme` khi không là thành viên | Không cấp ngữ cảnh Acme ngoài quyền |
| Mapper đưa ID/attributes/group vào token | Chỉ có dữ liệu đã cấu hình, không giả định mặc định |
| Gỡ unmanaged member | Giữ tài khoản nhưng mất quyền tenant theo thiết kế |
| Gỡ managed member | Hậu quả xóa tài khoản được xác định và kiểm soát |
| Vô hiệu hoặc xóa organization | Không mở lối đăng nhập hoặc giữ quyền ứng dụng ngoài ý muốn |
| Nâng cấp có custom browser/broker flow | Luồng tổ chức và MFA vẫn giữ đúng yêu cầu |
| Dùng organization group trong mô hình quyền | Chỉ dùng những khả năng tích hợp được bản triển khai hỗ trợ |

Nên giữ bộ ca hồi quy cùng cấu hình phiên bản đầy đủ. Sau nâng cấp, kiểm tra cả token thực tế và quyền tại API, không chỉ xác nhận menu Organizations còn hiển thị.

Một bản thiết kế hoàn chỉnh cần trả lời được: tổ chức nào sở hữu vòng đời danh tính, tài khoản có được tồn tại độc lập không, người dùng thuộc những tổ chức nào, context nào đang được dùng và API đối chiếu context đó với dữ liệu tenant ra sao. Organizations hỗ trợ mô hình danh tính này; tính cách ly dữ liệu và quyền nghiệp vụ vẫn cần được ứng dụng thực thi rõ ràng.