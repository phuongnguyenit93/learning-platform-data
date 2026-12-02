# Nhóm, nhóm con và thuộc tính nhóm

Khi một hệ thống có nhiều người dùng và ứng dụng, gán từng role cho từng cá nhân nhanh chóng trở thành công việc khó kiểm soát. Group trong Keycloak giúp quản lý tập người dùng có chung một đặc điểm hoặc trách nhiệm, đồng thời tập trung role mappings và các thuộc tính liên quan.

Một nhóm có thể chứa nhóm con, tạo thành cây tổ chức. Cấu trúc đó giúp giảm lặp lại cấu hình, nhưng cũng tạo đường kế thừa quyền: thay đổi ở một nhóm cha có thể ảnh hưởng đến nhiều người dùng thuộc các nhánh bên dưới. Vì vậy, thiết kế cây nhóm là một phần của thiết kế phân quyền, không chỉ là sắp xếp danh bạ.

Bài này trình bày cách mô hình hóa nhóm, phân biệt thành viên trực tiếp với quyền kế thừa, sử dụng thuộc tính nhóm và đưa thông tin cần thiết đến ứng dụng. Các nguyên tắc áp dụng cho hệ thống OIDC/SAML, API và nhiều tenant, độc lập với ngôn ngữ lập trình.

## 1. Group giải quyết vấn đề gì?

Giả sử ứng dụng Billing có các role:

```text
billing-api:invoice.read
billing-api:invoice.create
billing-api:invoice.approve
```

Nếu có 200 người đọc hóa đơn, gán `invoice.read` trực tiếp cho từng người tạo ra 200 quyết định cấp quyền cần theo dõi. Một nhóm như `/finance/readers` có thể nhận role này, sau đó người dùng được thêm hoặc rời nhóm theo trách nhiệm công việc.

Lợi ích gồm:

- Tập trung quyền chung tại một nơi.
- Thể hiện nguồn cấp quyền theo nhóm công việc hoặc tổ chức.
- Hỗ trợ quy trình vào làm, chuyển bộ phận và nghỉ việc.
- Giảm sai lệch do cấp quyền thủ công từng người.
- Tập trung thông tin dùng chung như mã đơn vị hoặc mã trung tâm chi phí.

Group không tự tạo ra một chính sách dữ liệu hoàn chỉnh. Người dùng thuộc nhóm tenant A không có nghĩa mọi API tự lọc dữ liệu tenant A. Ứng dụng vẫn cần xác minh phạm vi tài nguyên và các điều kiện nghiệp vụ.

### Group, role và thuộc tính là ba khái niệm khác nhau

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Group | Người dùng thuộc tập hợp nào? | `/finance/approvers` |
| Role | Người dùng được thực hiện khả năng nào? | `invoice.approve` |
| Thuộc tính nhóm | Tập hợp này có metadata gì? | `cost_center = FIN-01` |
| Chính sách ứng dụng | Khi nào hành động cụ thể được cho phép? | Chỉ duyệt hóa đơn cùng tenant và khác người lập |

Một group có thể có nhiều role và nhiều thuộc tính. Một người dùng có thể thuộc nhiều group. Không cần tạo một role chỉ để thay thế mọi thuộc tính phân loại, cũng không nên buộc ứng dụng suy ra toàn bộ quyền từ tên group.

## 2. Cấu trúc cây nhóm trong Keycloak

Group có định danh riêng, tên và quan hệ cha–con. Một group có thể có nhiều nhóm con; một group có một parent trong cây tại một thời điểm. Các nhóm ở cấp cao nhất không có group cha.

Ví dụ:

```text
/tenants
├── tenant-a
│   └── finance
│       ├── creators
│       └── approvers
└── tenant-b
    └── finance
        ├── creators
        └── approvers
```

Hai nhóm cùng tên `approvers` vẫn có thể là hai đối tượng khác nhau vì nằm dưới các parent khác nhau. Cần phân biệt:

- **Group ID:** định danh đối tượng dùng cho thao tác quản trị và liên kết.
- **Name:** tên của một node, chẳng hạn `approvers`.
- **Path:** đường dẫn theo vị trí trong cây, chẳng hạn `/tenants/tenant-a/finance/approvers`.

Group ID phù hợp để nhận diện đối tượng quản trị. Path hữu ích khi con người đọc và khi cấu hình mapper, nhưng có thể thay đổi nếu đổi tên hoặc chuyển nhóm sang parent khác. Không coi path là định danh bất biến.

Nên tránh dấu phân cách gây nhầm lẫn trong tên group và thống nhất quy tắc đặt tên. Nếu có ký tự đặc biệt, cần kiểm tra cách phiên bản triển khai biểu diễn, escape và phát hành đường dẫn. Không tự tách chuỗi theo dấu `/` mà bỏ qua quy tắc định dạng thực tế.

### Thành viên trực tiếp không đồng nghĩa với quyền hiệu lực

Lan được thêm trực tiếp vào:

```text
/tenants/tenant-a/finance/approvers
```

Lan có thể nhận role từ nhóm đó và các nhóm cha trên đường đi. Điều này không nên được mô tả là Lan đã được gán trực tiếp vào từng node cha.

Sự khác biệt quan trọng khi đọc báo cáo thành viên, gọi API hoặc điều tra nguồn quyền. Một màn hình hay response liệt kê membership có thể biểu diễn các thành viên trực tiếp, trong khi quá trình tính quyền còn xét các ancestor. Phải biết dữ liệu đang xem phản ánh loại quan hệ nào.

## 3. Quyền được kế thừa theo cây như thế nào?

Giả sử cấu hình:

```text
/tenants/tenant-a
  role mappings: không có role nghiệp vụ

/tenants/tenant-a/finance
  role mappings:
    billing-api:invoice.read

/tenants/tenant-a/finance/approvers
  role mappings:
    billing-api:invoice.approve
```

Lan thuộc trực tiếp nhóm `approvers` sẽ nhận khả năng đọc hóa đơn từ nhóm `finance` và khả năng duyệt từ nhóm `approvers`, bên cạnh những quyền Lan có từ nguồn khác.

```mermaid
flowchart TD
    T[tenant-a: metadata tenant] --> F[finance: invoice.read]
    F --> A[approvers: invoice.approve]
    A --> U[Lan là thành viên trực tiếp]
    F -. quyền kế thừa .-> U
    A -. quyền tại nhóm .-> U
```

Mô hình tư duy hữu ích là hợp các quyền:

```text
role hiệu lực của người dùng
  = role gán trực tiếp
    + role từ các group đang tham gia
    + role từ các ancestor của những group đó
    + các role được mở rộng qua composite
```

Dấu `+` ở đây thể hiện phép hợp, không phải số lần cộng quyền. Cùng một role xuất hiện qua hai nguồn không tạo ra hai mức quyền khác nhau.

### Group không cung cấp cơ chế phủ định role mặc định

Giả sử nhóm cha có `invoice.approve`, còn nhóm con tên `read-only` không có role này. Người dùng trong nhóm con vẫn có thể thừa hưởng quyền duyệt từ cha. Tên `read-only` và việc không gán lại role không phải là một lệnh deny.

Một nhóm `no-export` cũng không tự hủy role `invoice.export` mà người dùng nhận từ nơi khác. Nếu cần điều kiện từ chối, phải thiết kế chính sách thực thi ở lớp phù hợp và định nghĩa thứ tự ưu tiên rõ ràng.

Vì vậy, chỉ đặt ở group cha các quyền thật sự phù hợp với mọi thành viên của toàn bộ nhánh. Quyền đặc biệt nên nằm ở nhánh hoặc nhóm có phạm vi hẹp hơn.

### Người dùng thuộc nhiều nhánh

Lan có thể đồng thời thuộc `/finance/approvers` và `/support/readers`. Quyền hiệu lực có thể là hợp của cả hai nhánh. Cây group không bắt người dùng chọn đúng một vị trí tổ chức.

Khi thu hồi quyền, phải tìm toàn bộ nguồn cấp. Xóa Lan khỏi một group không bảo đảm Lan mất role nếu vẫn có cùng role từ group khác, composite hoặc gán trực tiếp.

## 4. Thiết kế cây nhóm theo một chiều nghĩa rõ ràng

Một cây quá nhiều tầng có thể làm người quản trị khó dự đoán quyền. Một cây trộn tổ chức, tenant, môi trường và ngoại lệ cá nhân cũng dễ tạo đường kế thừa sai.

Ví dụ khó quản trị:

```text
/company/production/vietnam/finance/managers/special-users/temp-approve
```

Tên đường dẫn không giải thích được tầng nào mang quyền, tầng nào chỉ là metadata và quyền tạm thời hết hạn ra sao.

Nên xác định trước:

- Cây nhóm thể hiện tổ chức, tenant hay trách nhiệm công việc?
- Những node nào chỉ để phân loại và không gán quyền?
- Những node nào được phép có role mappings?
- Thay đổi node cha phải được ai phê duyệt?
- Có cho người dùng thuộc nhiều tenant hoặc nhiều nhánh chức năng không?
- Quyền tạm thời được thu hồi bằng cơ chế nào?

Có thể dùng các nhánh tách nghĩa như:

```text
/org/finance
/org/operations

/access/billing/readers
/access/billing/approvers
```

Cách này cho phép phân biệt tổ chức và nhóm cấp quyền, nhưng có thể tạo thêm membership cần quản trị. Không có một cây chuẩn cho mọi hệ thống; lựa chọn phải cân bằng độ dễ hiểu, ranh giới bảo mật và khả năng tự động hóa.

Không tạo hàng loạt group theo từng cá nhân chỉ để mô phỏng gán role trực tiếp. Ngoại lệ cá nhân cần quy trình theo dõi riêng, có thời hạn và người chịu trách nhiệm.

## 5. Thuộc tính nhóm là metadata có cấu trúc

Group có thể mang các thuộc tính dạng key và giá trị. Trong biểu diễn quản trị, một thuộc tính thường có danh sách các giá trị chuỗi, kể cả khi nghiệp vụ chỉ dùng một giá trị.

Ví dụ biểu diễn thuộc tính:

```json
{
  "name": "finance",
  "attributes": {
    "cost_center": ["FIN-A"],
    "department_code": ["FIN"],
    "support_region": ["apac", "emea"]
  }
}
```

Ví dụ này thể hiện metadata nhóm; nó không tự tạo claim tương ứng trong token và không phải một schema được Keycloak tự áp dụng cho mọi ứng dụng.

### Chọn thuộc tính theo mục đích

| Thuộc tính | Mục đích có thể phù hợp | Điều cần xác định |
|---|---|---|
| `department_code` | Phân loại đơn vị | Nguồn dữ liệu và quy trình đổi đơn vị |
| `cost_center` | Phân bổ chi phí | Có một hay nhiều giá trị? |
| `tenant_id` | Tham chiếu tenant | Có được dùng trong phân quyền không và ai được sửa? |
| `support_region` | Phân vùng hỗ trợ | Cách biểu diễn nhiều vùng |
| `data_classification` | Metadata phục vụ policy | Bộ giá trị hợp lệ và cơ chế thực thi |

Không coi metadata tự do là dữ liệu đáng tin chỉ vì nó được lưu trong hệ thống IAM. Độ tin cậy còn phụ thuộc ai có quyền sửa, dữ liệu đến từ đâu và có kiểm tra hợp lệ hay không.

Ví dụ, nếu `tenant_id` quyết định phạm vi dữ liệu, quyền sửa thuộc tính đó trở thành quyền bảo mật nhạy cảm. Nếu một quản trị viên chỉ được sửa tên mô tả nhưng vô tình cũng sửa được `tenant_id`, họ có thể làm thay đổi phạm vi truy cập.

### Xây dựng hợp đồng thuộc tính

Mỗi thuộc tính dùng bởi ứng dụng nên có tối thiểu:

```text
key: tenant_id
ngữ nghĩa: định danh tenant được hệ thống nghiệp vụ công nhận
kiểu nghiệp vụ: một giá trị hoặc danh sách, quy định rõ
nguồn quản lý: hệ thống tenant hoặc quy trình quản trị được duyệt
người được sửa: nhóm quản trị được chỉ định
kiểm tra hợp lệ: giá trị tồn tại, không rỗng, đúng định dạng
hành vi khi thiếu/xung đột: từ chối hoặc xử lý theo chính sách rõ ràng
```

Không dùng chuỗi `true`/`false`, JSON lồng trong chuỗi hay danh sách phân cách bằng dấu phẩy nếu chưa thống nhất cách đọc. Một thuộc tính nhiều giá trị có thể cần danh sách thực sự thay vì chuỗi `"a,b,c"` mà mỗi ứng dụng diễn giải khác nhau.

## 6. Kế thừa thuộc tính cần phân biệt với sao chép hồ sơ

Keycloak hỗ trợ mô hình group có thuộc tính và phân cấp. Tuy nhiên, cần tách ba lớp:

1. **Nơi lưu:** thuộc tính nằm trực tiếp trên user, group hiện tại hay group cha.
2. **Cách truy xuất:** thành phần đang đọc có tra cứu hoặc tổng hợp thuộc tính từ group và ancestor hay không.
3. **Cách phát hành:** mapper đưa giá trị nào vào token/assertion và theo hình thức đơn trị hay đa trị.

Việc người dùng thuộc nhóm có `cost_center` không có nghĩa Keycloak đã sao chép giá trị đó thành một user attribute trong hồ sơ. Trình quản trị hồ sơ, REST API đọc user và protocol mapper có thể biểu diễn hoặc giải quyết thuộc tính theo những cách khác nhau.

Khi sử dụng cơ chế mapper/truy xuất hỗ trợ thuộc tính từ group, phải kiểm tra quy tắc kế thừa, ưu tiên và tổng hợp trong cấu hình thực tế. Không suy ra kết quả cuối chỉ từ việc nhìn thấy thuộc tính trên cây nhóm.

### Xung đột là vấn đề hợp đồng, không phải chọn đại một giá trị

Giả sử:

```text
Group cha /tenants/tenant-a:
  tenant_id = tenant-a

Group con /tenants/tenant-a/finance:
  cost_center = FIN-A

Một group khác mà Lan cũng tham gia:
  tenant_id = tenant-b

User Lan:
  có thể còn có thuộc tính cùng key ở cấp user
```

Nếu ứng dụng cần một `tenant_id` duy nhất, việc có nhiều nguồn là tình huống phải xử lý. Không lấy “phần tử đầu tiên” rồi mặc định đó là tenant hiện tại. Thứ tự danh sách hoặc thứ tự tra cứu không nên trở thành chính sách bảo mật vô tình.

Có ba cách thiết kế thường gặp:

- Quy định thuộc tính phải đơn trị và từ chối dữ liệu xung đột trong quy trình quản trị.
- Phát hành danh sách tenant được phép, rồi ứng dụng xác minh tenant đang được chọn có nằm trong danh sách.
- Quản lý phạm vi tenant trong một nguồn phân quyền riêng, dùng group làm đầu vào quản trị thay vì nguồn quyết định cuối cùng.

Dù chọn cách nào, cần thử cả trường hợp user có giá trị cùng key, nhiều group có cùng key và group cha/con có giá trị khác nhau. Nếu mapper có tùy chọn tổng hợp giá trị, cấu hình đa trị và ưu tiên phải được xác nhận bằng token thực tế.

## 7. Tạo nhóm, nhóm con và thêm thành viên

### Thao tác trên Admin Console

Tên nút có thể khác theo phiên bản, nhưng quy trình cần đảm bảo:

1. Chọn đúng realm.
2. Mở khu vực Groups.
3. Tạo nhóm cấp cao nhất với tên đã được duyệt.
4. Chọn đúng nhóm cha rồi tạo nhóm con.
5. Gán role mappings đúng client hoặc realm theo thiết kế.
6. Thêm thuộc tính với key, số lượng giá trị và nguồn quản lý rõ ràng.
7. Thêm người dùng thử nghiệm vào đúng nhóm đích.
8. Xác minh membership và quyền hiệu lực trước khi mở rộng số lượng thành viên.

Tách bước tạo cấu trúc khỏi bước cấp quyền diện rộng giúp phát hiện lỗi trước khi tác động nhiều người dùng. Một group vừa tạo có tên đúng chưa có nghĩa role mappings và thuộc tính đã đúng.

### Ví dụ Admin REST API

Các ví dụ sau minh họa tài nguyên quản trị; không bao gồm token thật hay chính sách cấp quyền cho tài khoản tự động hóa.

Tạo group cấp cao nhất:

```http
POST /admin/realms/{realm}/groups
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "name": "tenants"
}
```

Tạo group con dưới parent đã xác định:

```http
POST /admin/realms/{realm}/groups/{parent-group-id}/children
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "name": "tenant-a",
  "attributes": {
    "tenant_id": ["tenant-a"]
  }
}
```

Thêm người dùng vào một group theo ID:

```http
PUT /admin/realms/{realm}/users/{user-id}/groups/{group-id}
Authorization: Bearer <admin-access-token>
```

Rời group:

```http
DELETE /admin/realms/{realm}/users/{user-id}/groups/{group-id}
Authorization: Bearer <admin-access-token>
```

Không thay group ID bằng tên hoặc path nếu endpoint yêu cầu ID. Khi tìm group bằng API, phải xử lý phân trang và phạm vi tìm kiếm theo hợp đồng endpoint; không coi kết quả trang đầu là toàn bộ cây.

Khi cập nhật thuộc tính, đọc trạng thái hiện tại và xây dựng payload theo cách cập nhật mà phiên bản hỗ trợ. Không gửi một bản biểu diễn thiếu dữ liệu rồi mặc định mọi thuộc tính hoặc liên kết khác đều được giữ nguyên. Công cụ tự động hóa cần lưu rõ thay đổi dự kiến và kiểm tra kết quả sau ghi.

## 8. Đưa group và thuộc tính đến ứng dụng

### Membership không tự trở thành claim

Một người dùng là thành viên của group không bảo đảm access token đã chứa danh sách group. Với OIDC cần cấu hình mapper và client scope phù hợp; với SAML cần attribute mapper tương ứng.

Group Membership mapper có thể phát hành tên nhóm hoặc đường dẫn đầy đủ theo cấu hình. Nếu hai nhánh đều có nhóm tên `approvers`, phát hành tên ngắn có thể làm mất thông tin phân biệt.

Ví dụ claim minh họa:

```json
{
  "sub": "user-lan",
  "groups": [
    "/tenants/tenant-a/finance/approvers"
  ]
}
```

Không suy ra rằng claim luôn liệt kê mọi ancestor chỉ vì role kế thừa qua ancestor. Cách mapper biểu diễn membership phải được kiểm tra. Tương tự, không suy ra những đường dẫn xuất hiện trong claim chính là toàn bộ nguồn role hiệu lực của user.

### Thuộc tính nhóm cần mapper và quy tắc giải quyết rõ ràng

Nếu muốn đưa `cost_center` hoặc danh sách tenant vào token, cần quyết định nguồn thuộc tính, cách lấy giá trị từ group, cách tổng hợp và hình thức claim. Mapper mặc định hoặc mapper được cấu hình cho môi trường có thể có khả năng khác nhau; một số yêu cầu có thể cần tích hợp riêng.

Ứng dụng phải xác minh token trước khi tin claim. Không cho trình duyệt gửi một JSON tự khai báo group hoặc tenant rồi dùng nó như bằng chứng phân quyền.

Với hệ thống nhiều giao thức, cùng một ý nghĩa nghiệp vụ có thể được biểu diễn khác nhau:

| Nội dung | OIDC | SAML |
|---|---|---|
| Membership | Claim theo mapper | Attribute trong assertion |
| Thuộc tính đơn/đa trị | Chuỗi hoặc mảng theo hợp đồng | Số lượng AttributeValue theo cấu hình |
| Nguồn tin cậy | Token đã xác minh và đúng issuer/audience | Assertion đã xác minh và đúng điều kiện nhận |

Không áp dụng đường dẫn JSON của OIDC vào SAML hoặc mặc định mọi client đều nhận cùng dữ liệu.

### Chỉ phát hành dữ liệu cần thiết

Cây nhóm có thể tiết lộ cơ cấu tổ chức, tenant, vai trò nhạy cảm hoặc dự án nội bộ. Token chứa toàn bộ group cũng có thể tăng kích thước đáng kể.

Chỉ đưa những claim cần cho client nhận. Nếu API chỉ cần `invoice.read`, có thể không cần biết đầy đủ cây tổ chức. Nếu API cần dữ liệu tenant, thiết kế một hợp đồng tenant rõ ràng thường dễ kiểm soát hơn việc buộc API phân tích mọi đường dẫn group.

Group claim không tự thay thế role claim. Việc dùng group để quyết định quyền cần được thống nhất như một hợp đồng tích hợp; không để mỗi API tự diễn giải tên nhóm theo cách riêng.

## 9. Ranh giới tenant và các sai lầm thường gặp

### Cây tenant không tự tạo cách ly dữ liệu

Đặt tenant A và tenant B dưới hai group khác nhau không làm realm trở thành hai vùng quản trị độc lập. Cần xét đồng thời:

- Ai được xem và sửa group của từng tenant.
- Ai được thêm thành viên vào nhánh tenant.
- Ai được sửa các thuộc tính quyết định phạm vi dữ liệu.
- Role hiệu lực từ những nhánh khác.
- Chính sách lọc dữ liệu tại API.
- Những đường quản trị trực tiếp có thể đi vòng qua cổng hỗ trợ.

Nếu cần mức cách ly quản trị mạnh hơn, phải đánh giá mô hình realm hoặc kiến trúc tenant phù hợp thay vì chỉ dựa vào vị trí trong cây.

### So khớp đường dẫn phải đúng ranh giới

Kiểm tra chuỗi có tiền tố `/tenants/tenant-a` có thể vô tình khớp cả `/tenants/tenant-ab`. Nếu dùng path để quyết định quyền, cần so khớp theo cấu trúc và quy tắc chính xác, đồng thời kiểm soát việc đổi tên hoặc chuyển parent.

Tốt hơn là dùng định danh tenant và nguồn phân quyền được xác định rõ khi thiết kế cho phép. Dù dùng path hay thuộc tính, dữ liệu phải đến từ nguồn tin cậy đã được xác minh.

### Default groups phải là quyền nền an toàn

Keycloak có cơ chế default groups trong cấu hình phù hợp để đưa người dùng mới vào nhóm mặc định theo luồng được hỗ trợ. Không đặt quyền quản trị, quyền tài chính hoặc quyền truy cập tenant nhạy cảm ở nhóm mặc định của những người dùng có thể tự đăng ký.

Kiểm tra cụ thể các đường tạo user đang sử dụng: tự đăng ký, quản trị, import, liên kết danh tính hoặc đồng bộ ngoài. Không giả định thay đổi default groups sẽ cập nhật hồi tố mọi người dùng hiện có theo cùng một cách.

## 10. Vòng đời nhóm và nguồn dữ liệu bên ngoài

### Khi người dùng chuyển bộ phận

Một quy trình chuyển từ nhóm cũ sang nhóm mới cần xác định rõ thứ tự và thời hạn chuyển tiếp. Nếu chỉ thêm nhóm mới mà quên rời nhóm cũ, quyền cũ và mới có thể cộng dồn.

Ví dụ:

```text
Trước chuyển: /finance/creators
Sau chuyển:   /finance/approvers
```

Nếu người dùng giữ cả hai membership ngoài dự kiến, họ có thể vừa lập vừa có quyền duyệt. Backend vẫn cần kiểm tra nguyên tắc không tự duyệt; quản trị membership phải giảm khả năng cấp quyền sai từ đầu.

### Khi đổi role hoặc thuộc tính ở group cha

Trước khi thay đổi, xác định:

1. Những nhóm con và thành viên có thể bị ảnh hưởng.
2. Role gán tại cha và role mở rộng qua composite.
3. Thuộc tính đang được mapper hoặc ứng dụng tiêu thụ.
4. Token, phiên và cache hiện có.
5. Kế hoạch hoàn tác nếu kết quả không đúng.

Thêm một role vào node cao có thể cấp quyền cho toàn bộ nhánh. Xóa một thuộc tính tenant có thể làm claim biến mất hoặc thay đổi cách giải quyết xung đột. Hai thay đổi này đều cần được coi là thay đổi bảo mật.

### Khi đổi tên, chuyển parent hoặc xóa group

Đổi tên hoặc chuyển parent có thể làm path thay đổi. Chuyển parent còn có thể thay đổi các role và thuộc tính được kế thừa. Hệ thống đang kiểm tra path, mapper hoặc công cụ đồng bộ cần được đánh giá trước.

Xóa group có thể tác động đến cả cấu trúc bên dưới và membership liên quan theo thao tác thực hiện. Không xóa một node cha chỉ để “dọn tên” mà chưa kiểm kê hậu quả. Xóa group thông thường không đồng nghĩa xóa tài khoản người dùng, nhưng những role do group cung cấp có thể không còn là nguồn quyền cho user.

### Khi group đến từ LDAP hoặc nguồn liên kết

Nếu group hoặc membership được đồng bộ từ LDAP hay nguồn ngoài, cần xác định nguồn nào là nơi quản lý chính thức. Một chỉnh sửa trong Keycloak có thể bị ghi đè ở lần đồng bộ tiếp theo hoặc không được cho phép, tùy chế độ cấu hình.

Kiểm tra chu kỳ đồng bộ, độ trễ thu hồi, cách xử lý group bị xóa ở nguồn và ánh xạ cây. Không dựa vào một thay đổi thủ công tạm thời để khắc phục một quyền sai nếu lần đồng bộ sau sẽ tạo lại quyền đó.

Nguồn ngoài cũng phải bảo vệ quyền quản trị nhóm. Người sửa membership ở hệ thống nguồn có thể gián tiếp cấp quyền ứng dụng trong Keycloak.

## 11. Thu hồi quyền và bằng chứng quản trị

Việc xóa membership làm thay đổi nguồn quyền cho các lần đánh giá/phát hành phù hợp sau đó. Nó không tự sửa mọi access token đã được phát hành hoặc mọi phiên riêng mà ứng dụng đang giữ.

Với JWT được API xác minh cục bộ, role hoặc claim cũ có thể còn được chấp nhận đến khi token hết hạn, nếu không có cơ chế thu hồi bổ sung phù hợp. Ứng dụng cũng có thể cache quyền hoặc lưu thông tin tenant trong phiên riêng.

Chính sách cần công bố rõ:

- Thời gian thu hồi quyền mong muốn.
- Độ trễ từ nguồn đồng bộ ngoài.
- Thời hạn token và cách làm mới.
- Cách xử lý phiên, token và cache khi cần thu hồi khẩn cấp.
- Cách kiểm tra người dùng còn nhận cùng quyền từ nguồn khác hay không.

Audit nên ghi actor quản trị, realm, group ID, user ID khi có, loại thay đổi, thời điểm, kết quả và tham chiếu yêu cầu/phê duyệt. Với thay đổi role/thuộc tính nhạy cảm, cần giữ thông tin trước–sau ở mức cần thiết.

Không ghi access token, cookie hoặc hồ sơ đầy đủ vào log chỉ để điều tra membership. Bảo vệ kho bằng chứng khỏi việc xóa hoặc chỉnh sửa trái phép, đặc biệt khi người quản trị group có thể cấp quyền rộng.

## 12. Tình huống hoàn chỉnh: nhóm người duyệt tenant A

Yêu cầu nghiệp vụ:

- Người duyệt được đọc và duyệt hóa đơn thuộc tenant A.
- Không được duyệt hóa đơn do chính mình lập.
- Không có quyền xuất dữ liệu hàng loạt.
- Nhóm tài chính có mã trung tâm chi phí `FIN-A`.

Cấu hình minh họa:

```text
/tenants/tenant-a
  attributes:
    tenant_id = tenant-a

/tenants/tenant-a/finance
  attributes:
    cost_center = FIN-A
  role mappings:
    billing-api:invoice.read

/tenants/tenant-a/finance/approvers
  role mappings:
    billing-api:invoice.approve
```

Lan được thêm vào nhóm `approvers`. Kết quả thiết kế cần đạt:

1. Lan nhận đúng hai role nghiệp vụ từ nhánh này và không nhận `invoice.export`.
2. Nguồn dữ liệu tenant được cấu hình rõ; nếu phát hành claim tenant thì token thực tế có giá trị đúng và không xung đột.
3. API Billing xác minh token, đúng audience, role của đúng client và phạm vi tenant.
4. API từ chối khi Lan duyệt hóa đơn do mình lập.
5. Khi Lan rời nhóm, hệ thống có cơ chế thu hồi theo thời hạn đã quy định.
6. Audit xác định được ai thêm Lan, vào nhóm nào, theo yêu cầu nào.

Không kết luận thiết kế đúng chỉ vì màn hình Groups hiển thị Lan ở vị trí mong muốn. Phải quan sát quyền hiệu lực và hành vi của ứng dụng.

## 13. Các trường hợp cần kiểm chứng

| Trường hợp | Điều cần xác nhận |
|---|---|
| User chỉ ở nhóm con | Nhận đúng role từ nhóm con và ancestor |
| Group cha được thêm quyền mới | Phạm vi người dùng bị ảnh hưởng đúng dự kiến |
| Nhóm con tên `read-only` dưới cha có quyền ghi | Không nhầm tên nhóm với chính sách deny |
| User thuộc nhiều nhánh | Tổng quyền và thuộc tính không tạo truy cập ngoài dự kiến |
| Thuộc tính trùng ở user, cha và con | Quy tắc giải quyết đúng hợp đồng đã định |
| Hai nhóm cùng tên dưới hai parent | Claim và công cụ quản trị phân biệt chính xác |
| User thuộc nhiều tenant | Tenant đang chọn được xác minh, không chọn tùy tiện giá trị đầu |
| Thu hồi một membership | Kiểm tra các nguồn cấp quyền còn lại và token cũ |
| Đổi tên hoặc chuyển parent | Đánh giá path, quyền kế thừa và hệ thống tích hợp |
| Đồng bộ group từ nguồn ngoài | Thay đổi không bị ghi đè ngoài dự kiến; độ trễ được biết |
| Client không cần thông tin tổ chức | Không nhận toàn bộ cây nhóm không cần thiết |
| Người dùng mới vào default group | Chỉ nhận quyền nền an toàn theo chính sách |

Một mô hình nhóm có thể vận hành tốt khi người quản trị giải thích được cả cấu trúc lẫn hậu quả: mỗi node dùng để làm gì, role đến từ đâu, thuộc tính được giải quyết thế nào và ứng dụng dựa vào dữ liệu nào để cho phép hành động. Cây nhóm càng rõ ý nghĩa, việc cấp quyền, thu hồi và truy vết càng có thể kiểm soát được.