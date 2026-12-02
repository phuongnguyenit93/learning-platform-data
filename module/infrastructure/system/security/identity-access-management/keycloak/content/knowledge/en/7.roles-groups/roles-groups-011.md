# Tránh biến cấu trúc nhóm thành mô hình phân quyền khó kiểm soát

Group giúp Keycloak quản lý người dùng, role mappings và thuộc tính dùng chung. Nhưng một cây nhóm dễ nhìn không tự tạo ra một mô hình phân quyền dễ kiểm soát. Khi cấu trúc tổ chức, tenant, môi trường, ứng dụng và ngoại lệ cá nhân cùng bị nhét vào cây, quyền có thể lan qua nhiều đường mà người quản trị không còn giải thích được.

Dấu hiệu nguy hiểm không chỉ là có nhiều group. Đó là khi đội vận hành không trả lời được những câu hỏi cơ bản: **vì sao người này có quyền này, ai có thể cấp quyền đó, một thay đổi ở đây ảnh hưởng đến ai và thu hồi bằng cách nào**.

Bài này hướng dẫn cách giữ group đúng vai trò trong nền tảng danh tính tập trung, nhận diện các phản mẫu và cải tổ một mô hình đang phức tạp. Ví dụ áp dụng chung cho ứng dụng web, API, luồng OIDC/SAML và hệ thống nhiều tenant.

## 1. Group là công cụ tổ chức và cấp quyền, không phải toàn bộ bộ máy phân quyền

Có bốn khái niệm cần tách rõ:

| Khái niệm | Trách nhiệm | Ví dụ |
|---|---|---|
| Group | Gom người dùng và tập trung một số cấu hình chung | Nhóm kế toán hoặc nhóm người duyệt |
| Role | Biểu diễn một khả năng hoặc trách nhiệm đã định nghĩa | `billing-api:invoice.approve` |
| Phạm vi dữ liệu | Xác định tập tài nguyên được phép tác động | Hóa đơn của tenant A |
| Điều kiện nghiệp vụ | Quyết định có được thực hiện hành động trong hoàn cảnh hiện tại không | Không duyệt hóa đơn do chính mình lập |

Một người nằm trong nhóm người duyệt có thể nhận role duyệt. Backend vẫn phải kiểm tra hóa đơn thuộc tenant được phép, đang chờ duyệt và không do chính người đó tạo.

Nếu mọi điều kiện đều được mã hóa thành tên group, mô hình có thể biến thành:

```text
/tenant-a/finance/senior/approvers/not-own-invoice/below-limit/prod
```

Tên này không thực thi được việc người dùng có đang duyệt hóa đơn do mình lập hay số tiền hiện tại có vượt hạn mức hay không. Những điều kiện phụ thuộc tài nguyên và thời điểm cần được kiểm tra tại nơi ra quyết định.

Một kiến trúc dễ kiểm soát thường có dòng trách nhiệm:

```text
Nguồn tổ chức / quy trình cấp quyền
    -> membership được quản trị
    -> role hiệu lực của danh tính
    -> quyền được phát hành cho client phù hợp
    -> API kiểm tra quyền, tenant và điều kiện nghiệp vụ
```

Mỗi lớp cần có nguồn dữ liệu và chủ sở hữu rõ ràng. Không để một cái tên group trở thành lời giải thích thay cho cả chuỗi.

## 2. Hiểu hậu quả của kế thừa và nhiều membership

Trong Keycloak, người dùng có thể nhận role từ group mình tham gia và các group cha, đồng thời nhận quyền qua những group khác, composite hoặc gán trực tiếp.

Mô hình tư duy là phép hợp:

```text
role hiệu lực
  = role trực tiếp
    ∪ role từ các membership
    ∪ role từ ancestor của các group đó
    ∪ role thành phần của composite liên quan
```

Vì vậy:

- Thêm quyền vào group cha có thể ảnh hưởng toàn bộ nhánh bên dưới.
- Người dùng thuộc nhiều nhánh có thể nhận tổng quyền của các nhánh.
- Rời một group không bảo đảm mất quyền nếu nguồn khác vẫn cấp cùng role.
- Tên group như `read-only` hoặc `blocked` không mặc định phủ định quyền đã nhận.

### Ví dụ một cây có tên hợp lý nhưng quyền sai

```text
/finance
  role: invoice.approve
  ├── approvers
  └── read-only
```

Người dùng thuộc `read-only` vẫn có thể thừa hưởng `invoice.approve` từ `finance`. Không gán role duyệt ở nhóm con không phải là một lệnh deny.

Cách sửa không phải đổi tên nhóm con thành `really-read-only`. Phải đưa quyền nhạy cảm xuống đúng nhóm cấp quyền hoặc thay đổi chính sách thực thi cho phù hợp.

## 3. Phản mẫu thứ nhất: lấy sơ đồ tổ chức làm hợp đồng của API

Sơ đồ tổ chức thay đổi theo sáp nhập, chia phòng ban và điều chỉnh chức danh. Trách nhiệm của API thường ổn định theo nghiệp vụ hơn.

Nếu backend kiểm tra trực tiếp:

```text
user thuộc /company/region-south/finance/team-2
```

thì một lần đổi tên hoặc chuyển parent có thể làm mất quyền, cấp sai quyền hoặc buộc sửa nhiều ứng dụng. Đội ứng dụng cũng phải biết chi tiết cơ cấu tổ chức vốn không thuộc trách nhiệm của mình.

Một hướng thiết kế là:

```text
Group tổ chức hoặc group cấp quyền
  -> billing-api:invoice.approve

API Billing
  -> kiểm tra invoice.approve trong namespace billing-api
```

Nhờ vậy, tổ chức có thể thay đổi cách quản lý membership mà giữ hợp đồng quyền của API ổn định.

Không phải mọi trường hợp đọc group trực tiếp đều sai. Một ứng dụng có thể chủ động chọn membership làm hợp đồng phân quyền nếu ngữ nghĩa ổn định, chủ sở hữu rõ ràng, dữ liệu được xác minh và thay đổi được quản trị. Vấn đề là không để sự phụ thuộc đó hình thành vô tình qua một chuỗi path tiện sử dụng.

## 4. Phản mẫu thứ hai: tạo group cho mọi tổ hợp

Giả sử một tổ chức có:

- Nhiều tenant.
- Nhiều ứng dụng.
- Nhiều vùng hoạt động.
- Nhiều mức trách nhiệm.
- Nhiều môi trường.

Nếu tạo một group riêng cho mỗi tổ hợp, số lượng có thể tăng theo tích của các chiều:

```text
số tổ hợp tiềm năng
  = số tenant × số ứng dụng × số vùng × số trách nhiệm × số môi trường
```

Không phải mọi tổ hợp đều cần tồn tại, nhưng cách thiết kế vẫn dễ sinh hàng loạt group gần giống nhau, khó tìm chủ sở hữu và khó thu hồi.

Ví dụ:

```text
/tenant-a/billing/apac/prod/readers
/tenant-a/billing/apac/prod/approvers
/tenant-a/billing/emea/prod/readers
/tenant-b/billing/apac/prod/readers
...
```

Cần xem mỗi chiều có thật sự là một quan hệ membership cần quản trị hay không. Có thể:

- Dùng role cho khả năng ứng dụng.
- Dùng dữ liệu tenant được quản trị riêng cho phạm vi truy cập.
- Dùng thuộc tính hoặc nguồn dữ liệu nghiệp vụ cho vùng.
- Tách môi trường bằng realm/deployment và cấu hình phù hợp.
- Chỉ tạo nhóm cấp quyền khi có một tập người và một quy trình quản trị rõ ràng.

Không thay một vụ bùng nổ group bằng một vụ bùng nổ role. Nếu chỉ chuyển toàn bộ tên tổ hợp sang role mà không phân tích ngữ nghĩa, độ phức tạp vẫn còn.

## 5. Phản mẫu thứ ba: đặt quyền rộng ở node cao

Các node như `/company`, `/employees` hoặc `/tenants` thường có số lượng thành viên lớn qua những nhánh bên dưới. Đặt role nhạy cảm ở đây tạo phạm vi ảnh hưởng rộng.

Ví dụ:

```text
/company
  role: billing-api:invoice.export
  ├── finance
  ├── operations
  └── interns
```

Quyền xuất dữ liệu có thể lan sang những người không có nhu cầu nghiệp vụ. Đặc biệt nguy hiểm khi node cao được dùng làm default group hoặc nhận thành viên từ đồng bộ nhân sự.

Nguyên tắc cần áp dụng là: **chỉ gán ở cha những quyền thật sự phù hợp với mọi đối tượng thuộc toàn bộ nhánh**. Những node chỉ dùng để tổ chức có thể không mang role nào.

Trước khi thêm role vào cha, cần biết:

1. Toàn bộ nhóm con bị ảnh hưởng.
2. Những người dùng nhận quyền qua từng nhánh.
3. Các role thành phần nếu role được thêm là composite.
4. Các client có thể phát hành quyền đó trong token.
5. Quy trình hoàn tác và thu hồi khi phát hiện cấp nhầm.

Không dựa vào số người hiển thị trên một màn hình membership nếu màn hình đó chỉ phản ánh thành viên trực tiếp. Tập người bị ảnh hưởng còn có thể bao gồm thành viên của các nhóm con.

## 6. Phản mẫu thứ tư: dùng group như lệnh deny hoặc trạng thái tạm thời

Những tên như sau dễ tạo cảm giác an toàn sai:

```text
/no-admin
/blocked
/temporary-read-only
/no-export
```

Membership trong các group này không tự loại bỏ role được cấp ở nơi khác. Nếu ứng dụng không có chính sách deny rõ ràng, tên group chỉ là metadata.

Trạng thái tài khoản, quyền truy cập và ngoại lệ tạm thời cần cơ chế phù hợp:

| Nhu cầu | Cần thiết kế |
|---|---|
| Chặn đăng nhập của tài khoản | Trạng thái tài khoản và chính sách xác thực phù hợp |
| Thu hồi một khả năng | Loại bỏ mọi nguồn cấp quyền liên quan |
| Chặn hành động trong một hoàn cảnh | Policy tại nơi thực thi, với thứ tự ưu tiên rõ |
| Quyền có thời hạn | Quy trình cấp, hết hạn và xác nhận thu hồi |
| Cô lập sự cố | Xử lý tài khoản, phiên, token và ứng dụng liên quan |

Ngay cả khi tài khoản bị vô hiệu hóa hoặc membership đã bị xóa, một API xác minh JWT cục bộ vẫn có thể chấp nhận token cũ chưa hết hạn nếu không có cơ chế thu hồi bổ sung phù hợp. Không dùng một group `blocked` để thay thế thiết kế thu hồi.

## 7. Phản mẫu thứ năm: sửa thuộc tính nhóm là thay đổi vô hại

Các thuộc tính như `department_code` có thể chỉ phục vụ hiển thị. Nhưng `tenant_id`, `data_region` hoặc `approval_limit` có thể trở thành đầu vào của quyết định phân quyền.

Nếu ứng dụng tin những giá trị này, người được sửa thuộc tính có thể gián tiếp thay đổi quyền. Việc cấp quyền quản trị group vì thế cần xét cả:

- Thêm hoặc bỏ thành viên.
- Gán và bỏ role mappings.
- Tạo nhóm con dưới một cha có quyền.
- Sửa những thuộc tính được mapper hoặc policy sử dụng.
- Đổi tên hoặc chuyển parent làm thay đổi đường dẫn và kế thừa.

Không đánh giá quyền quản trị chỉ theo câu hỏi “người này có sửa được role không?”. Người thêm thành viên vào một group đặc quyền cũng có thể cấp các quyền mà group cung cấp.

Thuộc tính cần có hợp đồng về nguồn dữ liệu, số lượng giá trị, kiểm tra hợp lệ và hành vi khi xung đột. Một user thuộc nhiều group có `tenant_id` khác nhau không được xử lý bằng cách chọn ngẫu nhiên phần tử đầu tiên.

## 8. Một mô hình dễ giải thích hơn

Với tổ chức thường xuyên thay đổi cơ cấu, có thể tách group tổ chức và group cấp quyền:

```text
/org
├── finance
└── operations

/access
└── billing
    ├── invoice-readers
    ├── invoice-creators
    └── invoice-approvers
```

Ví dụ role mappings:

| Group cấp quyền | Role được cấp |
|---|---|
| `/access/billing/invoice-readers` | `invoice.read` |
| `/access/billing/invoice-creators` | `invoice.read`, `invoice.create` |
| `/access/billing/invoice-approvers` | `invoice.read`, `invoice.approve` |

Các role ở bảng thuộc client `billing-api`. Node `/access` và `/access/billing` chỉ tổ chức, không mặc định có quyền rộng.

Nguồn nhân sự có thể quyết định một người thuộc `/org/finance`. Quy trình cấp quyền quyết định người đó có thuộc nhóm người duyệt hay không. Quan hệ giữa hai việc có thể được tự động hóa bằng quy tắc rõ ràng, nhưng không nên mặc định mọi người thuộc Tài chính đều có quyền duyệt.

```mermaid
flowchart LR
    HR[Nguồn tổ chức] --> O[Group tổ chức]
    P[Yêu cầu và phê duyệt quyền] --> G[Group cấp quyền]
    O --> R[Quy tắc cấp quyền được quản trị]
    R --> G
    G --> K[Role của ứng dụng]
    K --> T[Token phù hợp client]
    T --> A[API kiểm tra quyền và dữ liệu]
    D[Nguồn phạm vi tenant đáng tin cậy] --> A
```

Đây là một lựa chọn kiến trúc, không phải yêu cầu phải nhân đôi group trong mọi hệ thống. Nếu cây tổ chức nhỏ, ổn định và trùng khớp thực sự với trách nhiệm, một cấu trúc đơn giản hơn có thể phù hợp. Tiêu chí là khả năng giải thích và kiểm soát thay đổi.

## 9. Giữ tenant là ranh giới có thể kiểm chứng

Một cây như:

```text
/tenants/tenant-a
/tenants/tenant-b
```

không tự tạo hai vùng quản trị hoặc hai kho dữ liệu cách ly. Cần kiểm tra:

- Ai có quyền thêm người dùng vào mỗi nhánh.
- Người dùng có được thuộc nhiều tenant không.
- Thuộc tính tenant được lấy từ nguồn nào.
- Client nào nhận thông tin tenant.
- API lọc tài nguyên bằng cơ chế nào.
- Quản trị viên có đường gọi API trực tiếp để đi vòng kiểm soát ở giao diện không.

Nếu dùng group path trong policy, so khớp phải đúng cấu trúc. Tiền tố `/tenant-a` không được vô tình khớp `/tenant-ab`. Đổi tên hoặc chuyển parent phải được coi là thay đổi hợp đồng tích hợp.

Nếu cần cách ly quản trị mạnh, phải đánh giá mô hình realm hoặc mô hình quản trị tenant phù hợp. Không dùng một nhánh group như lời đảm bảo cách ly khi quyền quản trị thực tế vẫn bao phủ toàn realm.

Thông tin tenant do trình duyệt gửi chỉ là lựa chọn hoặc dữ liệu đầu vào, không tự là bằng chứng được phép truy cập. API phải kiểm tra nó với phạm vi được cấp từ nguồn đáng tin cậy.

## 10. Phải truy được nguồn của từng quyền

Một báo cáo chỉ liệt kê role cuối cùng chưa đủ để quản trị. Với mỗi role nhạy cảm, nên xác định được đường dẫn cấp quyền.

Ví dụ báo cáo nội bộ:

| Người dùng | Quyền hiệu lực | Nguồn cấp | Chủ sở hữu | Tham chiếu |
|---|---|---|---|---|
| Lan | `billing-api:invoice.approve` | Group người duyệt | Bộ phận Tài chính | Yêu cầu đã duyệt |
| Minh | `billing-api:invoice.export` | Gán trực tiếp | Chủ dữ liệu | Ngoại lệ có thời hạn |
| Hoa | `billing-api:invoice.read` | Group con, kế thừa từ cha | Đội Billing | Chính sách quyền nền |

Nguồn cần xét bao gồm:

- Role gán trực tiếp.
- Group thành viên trực tiếp.
- Role tại các ancestor.
- Composite role và các thành phần của nó.
- Nguồn đồng bộ bên ngoài.
- Mapper gán cứng hoặc extension có thể phát hành quyền ngoài đường assignment thông thường.

Một công cụ phân tích có thể mô hình hóa quan hệ như đồ thị:

```text
user -> membership -> group -> parent group -> role -> composite member
```

Khi cần giải thích quyền trong token, phải nối thêm client scope, role scope mappings và mapper. Quyền hiệu lực trong Keycloak và quyền hiện diện trong một token cụ thể là hai kết quả khác nhau.

Không suy ra một người không có quyền chỉ vì token của một client không chứa role đó. Người này có thể nhận role trong một luồng khác hoặc qua client khác.

## 11. Tổ chức quản trị theo chủ sở hữu và đường cấp quyền

Mỗi nhóm cấp quyền cần có chủ sở hữu chịu trách nhiệm về ý nghĩa và thành viên. Tối thiểu cần biết:

```text
Group dùng để làm gì?
Những role nào được cấp trực tiếp hoặc qua kế thừa?
Ai được đề nghị thêm thành viên?
Ai phê duyệt?
Nguồn nào là nơi quản lý chính thức?
Có thời hạn và chu kỳ rà soát không?
Khi chủ sở hữu rời tổ chức thì chuyển trách nhiệm ra sao?
```

Không cần biến tất cả câu trả lời thành thuộc tính group. Có thể quản lý trong danh mục quyền hoặc quy trình vận hành tương ứng, miễn là liên kết bằng định danh ổn định và kiểm tra được.

### Phân tách trách nhiệm quản trị

Một người sửa thông tin tổ chức không nhất thiết phải có quyền cấp quyền tài chính. Người kiểm toán không cần khả năng thêm chính mình vào group đặc quyền.

Nếu sử dụng fine-grained admin permissions, phải kiểm chứng phạm vi thực tế trên phiên bản và cấu hình triển khai. Không suy ra tên group hoặc vị trí trong cây tự giới hạn quyền của quản trị viên.

Kiểm tra cả các quyền rộng được thừa hưởng từ composite hoặc group khác. Một chính sách quản trị hẹp không có nhiều ý nghĩa nếu cùng tài khoản vẫn giữ quyền quản trị tổng quát ở đường khác.

### Nguồn đồng bộ cần được coi là đường cấp quyền

Nếu group đến từ LDAP hoặc hệ thống nhân sự, người quản trị nguồn đó có thể gián tiếp ảnh hưởng quyền ứng dụng. Cần xác định chế độ đồng bộ, độ trễ, quyền sửa và cách xử lý dữ liệu bị xóa.

Một sửa đổi thủ công trong Keycloak có thể bị ghi đè ở lần đồng bộ sau. Khi nguồn chính thức sai, phải sửa quy tắc hoặc dữ liệu nguồn theo quy trình, thay vì liên tục vá membership tại đích.

## 12. Dấu hiệu mô hình đang mất kiểm soát

Các dấu hiệu đáng điều tra gồm:

- Nhiều group gần giống nhau nhưng không ai biết khác biệt.
- Các node cha có quyền mà chủ sở hữu không dự đoán được phạm vi ảnh hưởng.
- Thường xuyên sửa group để chữa một lỗi quyền mà không xác định nguyên nhân.
- Người chuyển bộ phận giữ đồng thời các nhóm cũ và mới ngoài kế hoạch.
- Có ngoại lệ mang tên cá nhân hoặc `temp` nhưng không có thời hạn.
- API phân tích nhiều tiền tố path để suy ra hành vi nghiệp vụ.
- Group mặc định nhận thêm quyền nhạy cảm qua thời gian.
- Token mang toàn bộ cây tổ chức dù client chỉ cần vài khả năng.
- Người quản trị xóa một mapping nhưng không giải thích được vì sao quyền vẫn còn.

Có thể theo dõi các chỉ số sau, nhưng cần đánh giá trong ngữ cảnh:

| Chỉ số | Giá trị sử dụng |
|---|---|
| Group không có chủ sở hữu hoặc không rõ mục đích | Tìm đối tượng cần phân loại và rà soát |
| Ngoại lệ trực tiếp quá hạn | Phát hiện quyền tạm thời chưa thu hồi |
| Số nguồn cấp cho một quyền nhạy cảm | Đánh giá độ khó khi giải thích và thu hồi |
| Quyền được thêm ở node cao | Theo dõi thay đổi có phạm vi rộng |
| Chênh lệch giữa nguồn chính thức và trạng thái thực | Phát hiện drift |
| Kích thước token và số claim group | Phát hiện dữ liệu không cần thiết hoặc giới hạn vận chuyển |
| Thời gian thu hồi thực tế | Đánh giá từ nguồn dữ liệu đến API nhận |

Không đặt mục tiêu “ít group nhất có thể”. Gộp mọi thứ vào một group `all-staff` có thể giảm số lượng nhưng tăng rủi ro. Mục tiêu là mỗi group có ý nghĩa, nguồn quản lý và hậu quả dự đoán được.

## 13. Cải tổ cây nhóm mà không cấp quyền rộng hơn

Cải tổ phải dựa trên quyền hiệu lực, không chỉ dựa trên sơ đồ mới đẹp hơn.

### Bước 1: Chụp trạng thái và xác định nguồn

Thu thập cấu trúc group, membership, role mappings, composite, thuộc tính liên quan, nguồn đồng bộ và cấu hình phát hành quyền. Bản chụp cần đủ để so sánh và hoàn tác trong phạm vi thay đổi.

Không lưu token hoặc dữ liệu cá nhân không cần thiết vào gói bằng chứng. Quyền đọc thông tin quản trị cũng cần phù hợp với nhiệm vụ.

### Bước 2: Xây dựng mô hình đích và ma trận quyền

Định nghĩa các role ứng dụng, nhóm cấp quyền và phạm vi dữ liệu. Với mỗi nhóm cũ, xác định nó được thay thế bởi gì hoặc có cần giữ vì mục đích tổ chức không.

Nếu một nhóm cũ đang cấp quyền sai, ghi rõ đó là quyền cần thu hồi. Không mặc định bảo toàn mọi quyền hiện tại vì có thể đang bảo toàn lỗi.

### Bước 3: So sánh theo người dùng và hành động

Ví dụ:

| Người dùng | Trước chuyển đổi | Sau dự kiến | Đánh giá |
|---|---|---|---|
| Lan | Read, approve | Read, approve | Tương đương theo yêu cầu |
| Minh | Read, export do kế thừa sai | Read | Thu hồi có chủ đích |
| Hoa | Read | Read, approve | Mở rộng ngoài dự kiến, cần sửa |

So sánh cả trường hợp không được phép: khác tenant, tự duyệt, xuất dữ liệu, quyền quản trị và tài khoản máy.

### Bước 4: Đánh giá cấu hình mới trước khi dùng để cho phép

Có thể chạy công cụ so sánh hoặc ghi nhận quyết định của mô hình mới bên cạnh mô hình đang dùng. Kết quả mới chỉ phục vụ đánh giá cho đến khi được chấp nhận theo quy trình triển khai.

Không triển khai một phép OR đơn giản “mô hình cũ cho phép hoặc mô hình mới cho phép” rồi xem đó là chuyển đổi an toàn. Cách này có thể mở rộng quyền thành hợp của hai mô hình.

### Bước 5: Chuyển đổi theo phạm vi nhỏ

Triển khai một nhóm người dùng hoặc một ứng dụng trước, có khả năng hoàn tác. Nếu tạm thời giữ cả membership cũ và mới để duy trì truy cập, phải tính quyền hợp trong giai đoạn chuyển tiếp và giới hạn thời gian tồn tại.

Kiểm soát những thay đổi đồng thời tại các group đang di chuyển để dữ liệu không lệch so với bản so sánh. Các ngoại lệ khẩn cấp vẫn cần được ghi lại và đưa vào đối chiếu.

### Bước 6: Kiểm chứng token và ứng dụng

Phát hành token mới và kiểm tra hành động tại API. Xem xét token cũ, phiên riêng và cache; không coi thay đổi group là thu hồi tức thời.

Nếu dùng cả OIDC và SAML, kiểm tra mỗi hợp đồng tích hợp. Một ứng dụng có thể đọc role, ứng dụng khác đọc group path hoặc attribute nên chịu ảnh hưởng khác nhau.

### Bước 7: Ngừng mô hình cũ

Chỉ bỏ mapping hoặc group cũ khi đã xác định không còn phụ thuộc cần thiết. Group còn phục vụ tổ chức có thể được giữ nhưng bỏ nhiệm vụ cấp quyền nếu đó là thiết kế đích.

Xóa group cha có thể ảnh hưởng cả cấu trúc bên dưới. Cần biết phạm vi thực tế của thao tác xóa trước khi thực hiện, thay vì dùng xóa–tạo lại như cách đổi tên hoặc dọn cấu hình.

## 14. Tình huống áp dụng

Một doanh nghiệp dùng cây tổ chức để quản lý mọi quyền Billing:

```text
/company/finance
  role: invoice.read
  role: invoice.approve
  ├── permanent
  ├── contractors
  └── temporary-read-only
```

Sau một lần mở rộng nhân sự, nhà thầu và nhân viên chỉ đọc đều nhận quyền duyệt từ cha. Đội hỗ trợ tạo thêm nhóm `no-approve`, nhưng ứng dụng không có logic deny nên quyền không bị hủy. Một số người còn được gán role duyệt trực tiếp để sửa lỗi trước đây.

Phân tích cần làm rõ ba nguồn vấn đề:

1. Quyền nhạy cảm được đặt ở node quá rộng.
2. Tên group được dùng như chính sách phủ định chưa tồn tại.
3. Ngoại lệ trực tiếp làm nguồn quyền không còn thống nhất.

Mô hình đích có thể giữ `/company/finance` cho tổ chức, chuyển quyền sang các nhóm `/access/billing/...` có chủ sở hữu và yêu cầu cấp quyền rõ ràng. API dùng `invoice.approve`, kiểm tra tenant và chặn tự duyệt. Những role trực tiếp được kiểm kê để giữ hoặc thu hồi có chủ đích.

Trong quá trình chuyển, bỏ role ở cha trước khi nhóm mới sẵn sàng có thể gây mất truy cập. Ngược lại, thêm nhóm mới nhưng giữ toàn bộ quyền cũ vô thời hạn không sửa được rủi ro. Kế hoạch phải so sánh quyền của từng đối tượng, xử lý token/phiên và kết thúc rõ giai đoạn chuyển tiếp.

Kết quả cần chứng minh là nhà thầu chỉ đọc không duyệt được, người duyệt hợp lệ vẫn làm việc được, không ai truy cập sai tenant và đội vận hành giải thích được nguồn của mỗi quyền nhạy cảm.

## 15. Tiêu chí của mô hình có thể kiểm soát

Một mô hình group tốt không cần phải nhỏ tuyệt đối hoặc phẳng hoàn toàn. Nó cần đáp ứng các tiêu chí:

- Mỗi group có một mục đích và chủ sở hữu rõ ràng.
- Quyền kế thừa ở node cha phù hợp với toàn bộ nhánh.
- Nhiều membership không vô tình phá vỡ tách nhiệm vụ.
- Thuộc tính dùng cho bảo mật có nguồn quản lý và quy tắc xử lý xung đột.
- Ứng dụng có hợp đồng quyền ổn định, không vô tình phụ thuộc mọi biến động tổ chức.
- Ranh giới tenant và điều kiện tài nguyên được thực thi tại nơi phù hợp.
- Có thể truy nguồn quyền, thu hồi và kiểm tra hiệu lực sau thay đổi.
- Cải tổ cấu trúc dựa trên so sánh quyền và hành vi thực tế.

Group nên giúp con người hiểu và quản lý quyền. Khi cây nhóm trở thành một ngôn ngữ bí mật chỉ vài người nhớ được, cần đưa ý nghĩa quyền, phạm vi dữ liệu và điều kiện nghiệp vụ trở lại các hợp đồng rõ ràng, có thể kiểm chứng.