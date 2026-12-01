# Tạo role và thiết kế tên theo trách nhiệm ứng dụng

Trong Keycloak, role là một nhãn phân quyền có thể gán cho người dùng, được thừa hưởng qua group hoặc được kết hợp trong mô hình quyền. Giá trị của role nằm ở ý nghĩa mà ứng dụng thống nhất thực thi, chứ không nằm ở việc đã tạo được một dòng trong màn hình quản trị.

Một nền tảng danh tính tập trung thường phục vụ nhiều ứng dụng, API, người dùng và tenant. Nếu mọi đội đều tạo role `admin`, `manager` hoặc `user` mà không xác định phạm vi, việc cấp quyền và kiểm toán sẽ trở nên khó hiểu. Thiết kế tốt cần trả lời rõ: **role thuộc ứng dụng nào, thể hiện trách nhiệm gì, cho phép những hành động nào và giới hạn ở đâu**.

Bài này hướng dẫn cách chọn realm role hoặc client role, xây dựng quy ước tên và tạo role có thể vận hành lâu dài. Các ví dụ áp dụng cho ứng dụng web, mobile, API và tiến trình máy; không phụ thuộc một ngôn ngữ hay framework cụ thể.

## 1. Bắt đầu từ trách nhiệm của ứng dụng

Giả sử hệ thống có ba ứng dụng:

- `billing-api`: quản lý hóa đơn và quy trình duyệt hóa đơn.
- `inventory-api`: quản lý hàng hóa và kiểm kê.
- `support-portal`: phục vụ công việc hỗ trợ khách hàng.

Trách nhiệm đọc hóa đơn thuộc `billing-api`. Trách nhiệm điều chỉnh tồn kho thuộc `inventory-api`. Việc một người dùng được đăng nhập vào cả hai ứng dụng không có nghĩa người đó được làm mọi việc trong cả hai miền nghiệp vụ.

Một yêu cầu như “nhân viên kế toán được xem và duyệt hóa đơn” nên được phân rã thành các quyết định rõ ràng:

| Quyết định | Ví dụ |
|---|---|
| Ứng dụng sở hữu quyền | `billing-api` |
| Đối tượng nghiệp vụ | Hóa đơn |
| Hành động | Đọc, duyệt |
| Điều kiện dữ liệu | Chỉ hóa đơn thuộc tenant được phép |
| Điều kiện quy trình | Không duyệt hóa đơn do chính mình lập |
| Nguồn cấp quyền | Nhóm kế toán hoặc quy trình phê duyệt quyền |

Role có thể biểu diễn khả năng đọc hoặc duyệt. Điều kiện tenant, trạng thái hóa đơn và nguyên tắc không tự duyệt thường phải được ứng dụng kiểm tra thêm. Không cố nhét tất cả logic nghiệp vụ vào tên role.

Một mô hình đơn giản là:

```text
allow = đúng danh tính và token hợp lệ
        AND có role cần thiết
        AND đúng tenant/phạm vi dữ liệu
        AND thỏa điều kiện nghiệp vụ
```

Role là một đầu vào của quyết định cho phép, không thay thế toàn bộ quyết định đó.

## 2. Realm role hay client role?

### Realm role

Realm role tồn tại trong không gian tên của realm. Nó phù hợp với những khái niệm thực sự được quản trị ở phạm vi chung của realm và có ý nghĩa nhất quán đối với nhiều ứng dụng.

Ví dụ: `employee` có thể thể hiện người dùng thuộc lực lượng lao động nội bộ, nếu tổ chức đã xác định rõ cách sử dụng. Tuy nhiên, việc có role này không nên mặc nhiên cấp quyền duyệt hóa đơn, quản lý tồn kho hoặc quản trị danh tính.

Nếu một role chỉ phục vụ một API mà lại đặt ở phạm vi realm, những đội khác dễ hiểu nhầm đó là quyền dùng chung. Số lượng realm role tăng dần cũng làm quyền chung và quyền riêng khó phân biệt.

### Client role

Client role thuộc một client cụ thể trong realm. Đây thường là lựa chọn phù hợp cho các quyền do một ứng dụng hoặc API sở hữu.

Ví dụ:

```text
client: billing-api
  invoice.read
  invoice.create
  invoice.approve

client: inventory-api
  stock.read
  stock.adjust
```

Không gian tên đầy đủ là **client + role name**. Hai client khác nhau có thể có role cùng tên, nhưng ứng dụng phải đọc đúng client. `billing-api:invoice.read` và `analytics-api:invoice.read` là hai quyền khác nhau trong mô hình này.

### Bảng chọn phạm vi

| Câu hỏi | Hướng chọn |
|---|---|
| Role chỉ có ý nghĩa với một API hoặc ứng dụng? | Ưu tiên client role của ứng dụng đó |
| Nhiều ứng dụng dùng cùng một khái niệm và có quản trị chung? | Có thể dùng realm role, sau khi thống nhất ý nghĩa |
| Quyền liên quan đến quản trị Keycloak? | Dùng mô hình quyền quản trị tương ứng, không tự đặt tên để thay thế |
| Cùng từ `admin` nhưng quyền khác nhau ở từng ứng dụng? | Tách phạm vi theo client và mô tả rõ năng lực |
| Cần phân loại người dùng theo phòng ban? | Xem xét group/thuộc tính; không mặc định mọi phân loại là một role |

Không có quy tắc rằng tất cả realm role đều sai hoặc tất cả client role đều an toàn. Điểm quyết định là quyền có đúng chủ sở hữu, đúng phạm vi và đúng ý nghĩa hay không.

## 3. Phân biệt role kỹ thuật, trách nhiệm công việc và group

Một hệ thống thường có ba lớp khái niệm:

| Lớp | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Quyền ứng dụng | `invoice.read`, `invoice.approve` | Được thực hiện hành động nào? |
| Trách nhiệm công việc | `accounting.reviewer` | Người này đảm nhận nhiệm vụ gì? |
| Nhóm tổ chức | Phòng Kế toán, nhóm Kế toán miền Nam | Người này thuộc tập hợp nào? |

Có thể dùng role cho trách nhiệm công việc và tổng hợp các quyền ứng dụng bên dưới, hoặc gán các role qua group. Thiết kế cụ thể phụ thuộc nhu cầu quản trị, nhưng phải tránh dùng một khái niệm cho nhiều mục đích thiếu nhất quán.

Ví dụ:

```text
Nhóm: /finance/reviewers
  -> billing-api:invoice.read
  -> billing-api:invoice.approve
```

Ứng dụng vẫn kiểm tra `invoice.approve` tại hành động duyệt. Tên nhóm tổ chức không cần trở thành hợp đồng mà mọi API phải biết.

Nếu dùng composite role để biểu diễn trách nhiệm, việc thay đổi các role thành phần có thể mở rộng quyền cho mọi người đang có composite đó. Cần coi thay đổi cấu trúc tổng hợp là thay đổi phân quyền, không chỉ là chỉnh sửa danh mục.

Không nên tạo role cho mỗi cá nhân như `minh-can-approve`. Cũng không nên tạo role chỉ vì một nhóm người có cùng địa điểm hoặc sở thích nếu đó không phải yêu cầu phân quyền. Những cách này làm role khó tái sử dụng và nhanh lỗi thời.

## 4. Quy ước tên role theo tài nguyên và hành động

Một quy ước đơn giản, dễ kiểm tra là:

```text
<resource>.<action>
```

Ví dụ:

```text
invoice.read
invoice.create
invoice.update
invoice.approve
invoice.cancel
invoice.export
```

Đây là quy ước của tổ chức, không phải cú pháp bắt buộc của Keycloak. Có thể chọn quy ước khác nếu các đội áp dụng nhất quán và bộ kiểm tra quyền hiểu đúng tên.

### Quy tắc đề xuất

- Dùng chữ thường ASCII, chữ số khi cần và một dấu phân cách đã thống nhất.
- Dùng danh từ nghiệp vụ ổn định, không lấy tên màn hình hoặc tên bảng dữ liệu làm mặc định.
- Chọn một kiểu số ít hoặc số nhiều rồi dùng thống nhất: không trộn `invoice.read` với `invoices.approve`.
- Chọn một từ cho một hành động: không dùng lẫn `read`, `view`, `see` nếu chúng có cùng nghĩa.
- Dùng tên ngắn nhưng đủ phân biệt; đưa giải thích chi tiết vào description và danh mục quyền.
- Coi tên role như chuỗi cần khớp chính xác; không dựa vào giả định ứng dụng tự chuẩn hóa hoa thường hoặc dấu phân cách.

Ví dụ quy tắc định dạng nội bộ có thể được kiểm tra bằng biểu thức:

```regex
^[a-z][a-z0-9]*(\.[a-z][a-z0-9]*)+$
```

Biểu thức này chỉ kiểm tra hình thức như `invoice.approve`. Nó không chứng minh role đúng phạm vi hoặc đúng ý nghĩa. Đội có tài nguyên nhiều từ cần quyết định cách biểu diễn, chẳng hạn `purchase-order.read` với quy tắc tương ứng; không sửa tên tùy ý theo từng người tạo.

### Tại sao tránh tên theo giao diện?

Các tên như `show-blue-button`, `menu-3-access` hoặc `screen-42` gắn quyền với cách giao diện được xây dựng. Khi giao diện đổi, role có thể tồn tại nhưng không ai hiểu nó bảo vệ hành vi nào.

Tên `invoice.approve` vẫn có ý nghĩa khi người dùng duyệt từ web, mobile hoặc một tác vụ gọi API. Giao diện có thể dùng quyền đó để hiển thị chức năng, còn backend dùng cùng ý nghĩa nghiệp vụ để bảo vệ thao tác.

### Không dùng wildcard nếu chưa có cơ chế thực thi

Tên `invoice.*` tự nó chỉ là một tên role. Keycloak và mọi ứng dụng không mặc định diễn giải dấu `*` là tất cả quyền hóa đơn.

Nếu cần vai trò tổng hợp, có thể xây dựng composite hoặc một chính sách rõ ràng với các quyền thành phần. Không để một đội hiểu `invoice.*` là wildcard trong khi đội khác coi đó là chuỗi bình thường.

## 5. Tránh tên chung chung và quyền ẩn

Các tên `admin`, `manager`, `power-user` có thể hữu ích nếu mô tả một trách nhiệm đã được định nghĩa chặt chẽ. Tuy nhiên, chúng dễ trở thành “mọi quyền hiện tại và tương lai”.

| Tên khó quản trị | Vấn đề | Cách cải thiện |
|---|---|---|
| `admin` ở realm | Không biết quản trị ứng dụng hay quản trị danh tính | Tách đúng phạm vi, đặt tên và mô tả nhiệm vụ cụ thể |
| `invoice.manage` | Không rõ có bao gồm xóa, xuất, duyệt không | Liệt kê khả năng hoặc tổng hợp các quyền được chỉ rõ |
| `user2` | Không thể hiện trách nhiệm | Dùng tên nghiệp vụ có ý nghĩa |
| `all-access` | Rủi ro tự bao gồm quyền mới | Xác định tập quyền và quy trình thay đổi |
| `report-read-write-export-admin` | Tên chứa danh sách sẽ nhanh lỗi thời | Dùng role quyền độc lập và cơ chế tổng hợp phù hợp |
| `tenant-a-minh-special` | Trộn tenant, cá nhân và ngoại lệ | Tách quyền, phạm vi tenant và quy trình ngoại lệ |

Một tên có vẻ hẹp vẫn có thể che giấu quyền rộng. Ví dụ `invoice.read` nhưng endpoint trả cả dữ liệu thanh toán nhạy cảm hoặc cho xuất toàn bộ hồ sơ. Cần định nghĩa cụ thể dữ liệu và hành vi được bao hàm trong hợp đồng quyền.

Đặc biệt, không mặc định `read` bao gồm `export`. Xem từng hóa đơn trong giao diện và tải hàng triệu bản ghi có mức ảnh hưởng khác nhau. Tương tự, `update` không nên tự bao gồm `approve` hoặc `change-owner` nếu đó là các quyết định có trách nhiệm riêng.

## 6. Mô tả role như một hợp đồng

Tên role cần ngắn; description và danh mục quyền cần đủ rõ cho người cấp quyền lẫn người viết ứng dụng.

Một mục danh mục có thể gồm:

| Trường | Ví dụ |
|---|---|
| Client sở hữu | `billing-api` |
| Role name | `invoice.approve` |
| Ý nghĩa | Cho phép gửi quyết định duyệt hóa đơn |
| Phạm vi dữ liệu | Chỉ tenant được phép; backend xác minh |
| Điều kiện bổ sung | Hóa đơn đang chờ duyệt; không do chính actor lập |
| Không bao gồm | Tạo hóa đơn, sửa thông tin thanh toán, xuất hàng loạt |
| Chủ sở hữu nghiệp vụ | Bộ phận Tài chính |
| Chủ sở hữu kỹ thuật | Đội Billing |
| Cách cấp quyền | Qua nhóm người duyệt đã được phê duyệt |
| Mức độ nhạy cảm | Cao, cần rà soát định kỳ |

Description trong Keycloak có thể viết ngắn như:

```text
Cho phép duyệt hóa đơn đang chờ xử lý trong phạm vi tenant được phép.
Backend phải kiểm tra người duyệt khác người lập.
Không bao gồm tạo hóa đơn, xuất dữ liệu hoặc đổi thông tin thanh toán.
```

Các trường quản trị như chủ sở hữu và chu kỳ rà soát có thể được lưu trong danh mục quản trị riêng nếu cần; không giả định toàn bộ chúng là field chuẩn trên màn hình tạo role.

Không đưa mật khẩu, token, tên khách hàng nhạy cảm hoặc thông tin cá nhân vào tên và description. Tên role thường xuất hiện trong token, log, cấu hình và tài liệu tích hợp nên cần được coi là thông tin có thể phân phối rộng trong phạm vi hệ thống.

## 7. Tạo role bằng Admin Console

Tên mục giao diện có thể khác theo phiên bản Keycloak, nhưng trình tự quản trị cần giữ nguyên về ý nghĩa.

### Tạo client role cho API

Ví dụ cần tạo `invoice.read` cho `billing-api`:

1. Chọn đúng realm mục tiêu.
2. Mở danh sách client và chọn `billing-api`.
3. Mở phần Roles của client.
4. Tạo role với tên `invoice.read` và description mô tả quyền đọc hóa đơn.
5. Lưu, sau đó xác nhận role nằm trong client `billing-api`, không phải trong danh sách realm role.
6. Tạo tiếp các role đã được duyệt trong danh mục, chẳng hạn `invoice.create` và `invoice.approve`.

Tạo role chưa đồng nghĩa người dùng đã được cấp role. Cũng chưa đồng nghĩa token sẽ tự mang role đó hoặc endpoint đã được bảo vệ. Các bước gán role, đưa quyền vào token và thực thi tại ứng dụng phải được thiết kế riêng.

### Tạo realm role khi có nhu cầu chung

Với một role có ý nghĩa ở phạm vi realm:

1. Chọn đúng realm.
2. Mở phần Realm roles hoặc mục quản trị realm role tương ứng.
3. Tạo role có tên và description đã được thống nhất.
4. Kiểm tra role không trùng nghĩa với một client role hoặc một khái niệm group đã có.

Không cấp quyền quản trị toàn bộ realm chỉ để một người tạo vài role của ứng dụng. Tài khoản hoặc tiến trình quản trị cần quyền phù hợp với phạm vi tác vụ; kiểm tra cả quyền thừa hưởng qua composite và group.

### Kiểm tra sau khi tạo

Đối chiếu ít nhất:

```text
realm: workforce
client: billing-api
name: invoice.approve
description: đúng với hợp đồng quyền
composite: có chủ đích nếu sử dụng
người được gán: chưa mở rộng ngoài kế hoạch
```

Một lỗi thường gặp là tạo đúng tên role trong sai client hoặc sai realm. Tên giống nhau không làm hai role trở thành cùng một quyền.

## 8. Tạo role bằng Admin REST API

Tự động hóa giúp duy trì danh mục nhất quán, nhưng cần phân biệt hai định danh client:

- `clientId`: tên nhận diện client mà người quản trị thường thấy, ví dụ `billing-api`.
- `id`: định danh nội bộ của client dùng trong nhiều đường dẫn Admin REST API.

Không thay `{client-uuid}` trong đường dẫn dưới đây bằng `billing-api` nếu API yêu cầu định danh nội bộ.

### Client role

```http
POST /admin/realms/{realm}/clients/{client-uuid}/roles
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "name": "invoice.read",
  "description": "Đọc hóa đơn trong phạm vi tenant được phép; không bao gồm xuất hàng loạt."
}
```

### Realm role

```http
POST /admin/realms/{realm}/roles
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "name": "employee",
  "description": "Danh tính thuộc lực lượng lao động nội bộ theo quy trình quản trị nhân sự."
}
```

Các ví dụ minh họa thao tác quản trị; không chứa token thật và không mô tả một chính sách cấp quyền quản trị hoàn chỉnh. Token quản trị phải được bảo vệ như thông tin xác thực nhạy cảm, tránh đưa vào log hoặc kho mã nguồn.

### Tự động hóa có thể chạy lại

Một quy trình tạo role có thể áp dụng logic:

```text
đọc danh mục đã được duyệt
với mỗi role:
    tìm đúng realm và đúng client
    nếu role chưa tồn tại:
        tạo role
    nếu role đã tồn tại:
        so sánh metadata và ý nghĩa dự kiến
        chỉ cập nhật thay đổi đã được duyệt
    ghi kết quả và lỗi quản trị
```

Không xử lý mọi lỗi “đã tồn tại” như thành công nếu role hiện tại mang ý nghĩa khác. Cũng không tự xóa rồi tạo lại để làm cho script chạy được. Xóa và tạo lại có thể sinh định danh khác, mất mapping hoặc làm hỏng các liên kết quản trị.

Nếu dùng tên role trong URL cho thao tác đọc hoặc cập nhật, phải mã hóa URL đúng theo tên thực tế. Quy ước tên đơn giản giúp giảm lỗi, nhưng không thay thế yêu cầu mã hóa và xử lý response của API.

## 9. Từ role được tạo đến role trong token

Có bốn trạng thái khác nhau cần phân biệt:

```mermaid
flowchart LR
    A[Role tồn tại trong Keycloak] --> B[Người dùng hoặc service account có role hiệu lực]
    B --> C[Luồng phát hành token cho phép đưa role vào claim]
    C --> D[API xác minh token và kiểm tra đúng role]
```

Mũi tên thể hiện các bước cần đáp ứng, không phải bảo đảm mọi bước tự xảy ra sau khi tạo role.

### Gán role và quyền hiệu lực

Người dùng có thể nhận role trực tiếp hoặc thông qua group/composite. Khi điều tra một quyền bất thường, cần xem cả nguồn kế thừa thay vì chỉ nhìn danh sách gán trực tiếp.

Với tiến trình dùng service account, quyền hiệu lực và role được phát hành cũng phụ thuộc cấu hình service account cùng phạm vi role của client. Không dùng tài khoản con người để thay thế một danh tính máy chỉ vì dễ cấp role.

### Role scope và mapper

Những role xuất hiện trong token chịu ảnh hưởng bởi cấu hình scope, role scope mappings, client scopes và protocol mappers. Cấu hình như Full Scope Allowed có thể ảnh hưởng phạm vi role được phép đưa vào token. Không bật quyền rộng để chữa mọi lỗi “token thiếu role” mà không tìm nguyên nhân.

Client scope của OIDC trong cấu hình Keycloak và một role tên `invoice.read` là hai khái niệm khác nhau. Trường `scope` trong token hoặc request không mặc định đồng nghĩa với toàn bộ role ứng dụng.

### Ví dụ cấu trúc token thường gặp

Với các mapper phù hợp, access token OIDC có thể mang role theo cấu trúc tương tự:

```json
{
  "iss": "https://identity.example.test/realms/workforce",
  "sub": "user-42",
  "aud": "billing-api",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "billing-api": {
      "roles": ["invoice.read", "invoice.approve"]
    }
  }
}
```

Đây là payload minh họa, không phải token đầy đủ và không bảo đảm mọi deployment đều có cùng claim. `aud` có thể có hình thức khác theo cấu hình và số audience. API phải xác minh chữ ký, issuer, audience, thời hạn và các yêu cầu bảo mật thích hợp trước khi tin role.

Đối với ví dụ này, API Billing đọc quyền từ:

```text
resource_access["billing-api"].roles
```

Nếu chỉ gom mọi role từ tất cả client thành một danh sách chung rồi so tên, một role cùng tên của client khác có thể bị hiểu nhầm thành quyền của Billing. Giữ nguyên namespace khi kiểm tra là một phần của thiết kế phân quyền.

Với SAML, role có thể được đưa vào assertion qua mapper theo cấu hình. Không áp dụng trực tiếp đường dẫn claim của OIDC cho SAML. Hợp đồng tên role vẫn cần nhất quán nhưng cách vận chuyển và xác minh phải đúng giao thức.

## 10. Thực thi tại ứng dụng theo đúng trách nhiệm

Ví dụ chính sách cho API duyệt hóa đơn:

```text
function approveInvoice(identity, invoice):
    require identity.hasClientRole("billing-api", "invoice.approve")
    require invoice.tenantId is in identity.authorizedTenantIds
    require invoice.status == "PENDING_APPROVAL"
    require invoice.createdBy != identity.subjectId
    perform approval
    write audit record
```

Đây là mã giả diễn đạt chính sách, không phải API của một thư viện cụ thể. `authorizedTenantIds` phải đến từ nguồn đáng tin cậy theo thiết kế ứng dụng; không lấy nguyên giá trị tenant do trình duyệt tự gửi rồi coi đó là quyền.

Một số kết luận thực tế:

- Người có `invoice.read` không được duyệt chỉ vì có thể nhìn thấy hóa đơn.
- Người có `invoice.approve` vẫn có thể bị từ chối vì khác tenant hoặc là người lập hóa đơn.
- Giao diện ẩn nút duyệt không bảo vệ endpoint; backend vẫn phải kiểm tra.
- Một role của `billing-api` không cho phép tự động điều chỉnh tồn kho tại `inventory-api`.
- Nếu backend gọi dịch vụ khác, cần xác định danh tính và quyền được sử dụng trên chặng gọi đó; không tự mang toàn bộ quyền người dùng sang mọi hệ thống.

Phân quyền chính xác không chỉ là kiểm tra một chuỗi role. Nó là việc kiểm tra chuỗi đó trong đúng namespace và kết hợp với điều kiện dữ liệu, nghiệp vụ, danh tính.

## 11. Thiết kế cho môi trường, tenant và vòng đời

### Tên ổn định qua các môi trường

Nếu cùng một ứng dụng chạy ở development, staging và production, nên giữ ý nghĩa và tên role nhất quán khi mô hình nghiệp vụ giống nhau. Tách môi trường bằng realm, deployment và cấu hình tương ứng thay vì tạo các tên như `invoice.read-prod` trong cùng một danh mục không rõ ràng.

Sự nhất quán tên không có nghĩa đồng bộ người được cấp quyền giữa mọi môi trường. Quyền production vẫn cần quy trình cấp và kiểm soát riêng.

### Không để tên role thay thế ranh giới tenant

Một mô hình có thể cần quyền theo tenant, nhưng việc tạo `tenant-a.invoice.read`, `tenant-b.invoice.read` cho hàng nghìn tenant dễ gây bùng nổ số lượng role và tăng kích thước token.

Các lựa chọn thiết kế có thể gồm realm riêng, group/thuộc tính tenant kết hợp policy ứng dụng hoặc mô hình phân quyền tài nguyên riêng. Chọn theo yêu cầu cách ly và vận hành. Dù chọn cách nào, phải kiểm chứng việc một người có role ứng dụng không truy cập được dữ liệu của tenant khác.

Không lấy riêng tên role hoặc tên group làm bằng chứng hoàn chỉnh cho ranh giới dữ liệu.

### Đổi tên là thay đổi hợp đồng tích hợp

Mặc dù Keycloak có định danh nội bộ cho role, ứng dụng thường kiểm tra tên role trong token hoặc cấu hình. Đổi `invoice.review` thành `invoice.approve` có thể làm endpoint từ chối người dùng dù mapping nội bộ vẫn còn.

Khi thay đổi ý nghĩa hoặc tên đã được dùng:

1. Kiểm kê các nơi đọc tên role: API, frontend, mapper, policy, kiểm thử và công cụ vận hành.
2. Quyết định đây là đổi tên tương đương hay một quyền có ý nghĩa mới.
3. Chuẩn bị ứng dụng và mapping theo kế hoạch chuyển đổi có thời hạn.
4. Nếu cho phép cả tên cũ và mới tạm thời, đánh giá quyền được mở rộng trong giai đoạn đó.
5. Xác nhận token và phiên cũ hết hiệu lực theo cơ chế triển khai.
6. Thu hồi mapping cũ và ngừng sử dụng role cũ sau khi xác minh.

Không coi việc sửa tên trong Keycloak là một thay đổi hiển thị đơn thuần.

### Xóa role và hiệu lực token

Thu hồi một role trong Keycloak không nhất thiết làm mọi access token đã phát hành thay đổi ngay. API xác minh JWT cục bộ có thể tiếp tục thấy role cũ trong token chưa hết hạn. Ứng dụng còn có thể lưu phiên hoặc cache quyền riêng.

Với quyền nhạy cảm, cần xác định thời gian chấp nhận quyền cũ, cơ chế hết hạn/thu hồi và chính sách của ứng dụng. Không hứa “mất quyền tức thì” chỉ vì mapping đã được xóa trên màn hình quản trị.

## 12. Ma trận quyền mẫu cho Billing

Một ma trận nhỏ giúp thảo luận ý nghĩa trước khi tạo role:

| Trách nhiệm | `invoice.read` | `invoice.create` | `invoice.approve` | `invoice.export` |
|---|---|---|---|---|
| Người lập hóa đơn | Có | Có | Không | Không |
| Người duyệt | Có | Không | Có | Không |
| Người phân tích được duyệt quyền xuất | Có | Không | Không | Có |
| Nhân viên hỗ trợ chỉ đọc | Có theo phạm vi hỗ trợ | Không | Không | Không |

Ma trận này là quyết định nghiệp vụ minh họa, không phải mặc định của Keycloak. Một người có thể nhận nhiều trách nhiệm, nên cần đánh giá tổng quyền hiệu lực khi kết hợp các nguồn gán.

Nếu tổ chức yêu cầu tách người lập và người duyệt, có hai tầng cần xem xét:

- Chính sách cấp quyền có cho cùng một người nhận cả hai trách nhiệm hay không.
- Backend có chặn người dùng duyệt chính hóa đơn mình lập hay không.

Chỉ đặt hai tên role khác nhau không tự thực thi nguyên tắc tách nhiệm vụ.

## 13. Kiểm tra thiết kế trước khi sử dụng

Danh mục role sẵn sàng khi có thể trả lời các câu hỏi sau:

- Role nằm ở đúng realm hoặc client chưa?
- Tên có cùng nghĩa với những role đã có không, hay đang tạo một từ đồng nghĩa gây nhầm lẫn?
- Mỗi quyền có chủ sở hữu nghiệp vụ và kỹ thuật rõ ràng chưa?
- Description có chỉ ra những hành động nhạy cảm không nằm trong quyền không?
- Việc nhận role trực tiếp, qua group và composite có tạo quyền ngoài dự kiến không?
- Token thực tế có mang đúng role trong đúng namespace cần thiết không?
- API có từ chối người chỉ có role cùng tên của client khác không?
- Có kiểm tra tenant, tài nguyên và điều kiện nghiệp vụ tại backend không?
- Kế hoạch thu hồi quyền có tính đến token, phiên và cache đã tồn tại không?

Các trường hợp kiểm chứng có giá trị gồm: người không có role bị từ chối; người có `invoice.read` không duyệt được; người có `invoice.approve` ở client khác không duyệt được; người duyệt đúng role nhưng sai tenant bị từ chối; và người vừa bị thu hồi quyền có hành vi đúng với thời hạn hiệu lực đã công bố.

Tạo role là bước cấu hình ngắn. Thiết kế tên và ý nghĩa là công việc xây dựng hợp đồng giữa người quản trị, chủ ứng dụng và bên thực thi phân quyền. Khi hợp đồng đó rõ ràng, Keycloak trở thành nơi quản lý quyền tập trung dễ hiểu, còn ứng dụng vẫn giữ được trách nhiệm bảo vệ hành động và dữ liệu của chính mình.