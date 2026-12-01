# Composite role và quyền được tổng hợp

Khi một vị trí công việc cần nhiều quyền, việc gán từng role nhỏ cho từng người dùng vừa tốn công vừa dễ thiếu sót. Composite role trong Keycloak cho phép một role chứa các role khác, tạo thành một gói quyền có thể cấp và thu hồi theo một khái niệm quản trị chung.

Sự tiện lợi này đi kèm một hệ quả quan trọng: sửa thành phần của composite có thể thay đổi quyền của mọi chủ thể đang nhận composite đó, kể cả khi không sửa bất kỳ phép gán role trực tiếp nào cho người dùng. Vì vậy, hiểu composite cần đi cùng việc hiểu nguồn quyền, đường kế thừa và phạm vi ảnh hưởng.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Mô tả composite role như một quan hệ tổng hợp role có hướng.
- Phân biệt role được gán trực tiếp, role có hiệu lực và role xuất hiện trong token.
- Thiết kế gói quyền bằng realm role và client role trong cùng một realm.
- Phân tích vì sao xóa một phép gán chưa chắc đã thu hồi quyền.
- Kiểm soát thay đổi composite và kiểm tra tác động đối với người dùng, service account và ứng dụng.

Các ví dụ tập trung vào Keycloak như nền tảng quản lý danh tính dùng chung cho nhiều công nghệ. Ứng dụng vẫn chịu trách nhiệm thực thi quyết định phân quyền theo hợp đồng role và điều kiện dữ liệu của mình.

## 2. Composite role là gì?

Một role thông thường có thể được cấu hình để tổng hợp các role khác. Khi có các role thành phần, nó đóng vai trò composite.

Ví dụ trong realm `company`:

```text
Realm role: finance-reviewer
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
  -> reporting-api: finance-report-reader
```

Người dùng được gán `finance-reviewer` có thể nhận các role thành phần thông qua quan hệ composite. Role tổng là một đối tượng role có tên và ý nghĩa riêng; các role thành phần vẫn tồn tại như các đối tượng độc lập.

Một composite có thể chứa realm role hoặc client role trong cùng realm, và có thể chứa role cũng là composite. Vì vậy, tập quyền được tổng hợp có thể nhiều tầng.

Composite không phải bản sao nội dung role ở thời điểm gán. Nếu quản trị viên thay đổi thành phần của composite sau đó, quan hệ quyền có hiệu lực cũng thay đổi đối với các chủ thể nhận role tổng. Việc ứng dụng quan sát thay đổi còn phụ thuộc thời điểm phát token, phiên và cách kiểm tra quyền.

### Ví dụ cấp quyền

Thay vì cấp ba role cho mỗi thành viên nhóm tài chính:

```text
user-a -> billing-api: invoice-reader
user-a -> billing-api: invoice-approver
user-a -> reporting-api: finance-report-reader
```

có thể cấp:

```text
user-a -> finance-reviewer
```

Điều này giảm số thao tác gán, nhưng không loại bỏ trách nhiệm kiểm soát ba quyền thành phần. Tên `finance-reviewer` cần có tài liệu đủ rõ để người phê duyệt hiểu nó thực sự cho phép làm gì.

## 3. Chiều tổng hợp: role cha bao gồm role con

Quy ước trong bài:

```text
A -> B
```

nghĩa là composite A chứa role B. Người có A có thể nhận B thông qua composite; người có B không tự nhận A.

Ví dụ:

```text
finance-reviewer
  -> invoice-reader
  -> invoice-approver
```

Các quan hệ cần phân biệt:

| Phép gán | Quyền role có hiệu lực theo quan hệ này |
|---|---|
| Gán `finance-reviewer` | Có `finance-reviewer` và các role thành phần được tổng hợp |
| Chỉ gán `invoice-reader` | Có `invoice-reader`, không tự có `finance-reviewer` |
| Gán riêng cả `invoice-reader` và `invoice-approver` | Có hai role đó, không vì thế tự được gán `finance-reviewer` |

Không có quy tắc tự động suy ngược rằng “đủ mọi role con thì có role cha”. Đây là điểm quan trọng khi ứng dụng kiểm tra role tổng còn quy trình cấp quyền lại chỉ gán các role nhỏ.

### Composite là tổng hợp cộng thêm

Nếu A chứa B và C, A tổng hợp cả B lẫn C. Composite không có nghĩa “chỉ chọn một trong hai”, không phải một câu hỏi điều kiện và không tự biểu diễn quy tắc từ chối.

Ví dụ sau không tạo ngoại lệ:

```text
invoice-operator
  -> invoice-reader
  -> no-invoice-delete
```

Tên `no-invoice-delete` tự nó không trừ quyền xóa được cấp từ một nguồn khác. Role là dữ liệu đầu vào; chỉ khi ứng dụng có chính sách từ chối rõ ràng thì một role như vậy mới có tác dụng theo chính sách đó.

Không dùng thứ tự các role thành phần để thể hiện ưu tiên. Một danh sách role không phải chuỗi luật được thực thi từ trên xuống dưới.

## 4. Tổng hợp nhiều tầng và tập role có hiệu lực

Xét mô hình:

```text
finance-supervisor
  -> finance-reviewer
  |   -> billing-api: invoice-reader
  |   -> billing-api: invoice-approver
  |
  -> reporting-api: finance-report-exporter
```

Người được gán `finance-supervisor` có thể nhận role từ cả tầng trực tiếp lẫn các tầng sâu hơn.

Có thể biểu diễn ý tưởng bằng phép mở rộng:

```text
expand(role) = role
               + mọi role thành phần trực tiếp
               + mọi role thành phần gián tiếp
```

Với một người dùng, mô hình khái niệm là:

```text
role nguồn
  = role được gán trực tiếp
    + role nhận từ group và các quan hệ cấp quyền liên quan

role có hiệu lực
  = hợp của expand(role) cho mọi role nguồn
```

Đây là cách suy nghĩ để phân tích quyền, không phải mô tả toàn bộ thuật toán nội bộ của Keycloak. Việc role nào được đưa vào từng token còn chịu tác động của phạm vi client, client scope và protocol mapper.

### Một role có thể xuất hiện qua nhiều đường

```text
user-a
  -> finance-reviewer
  |   -> billing-api: invoice-reader
  |
  -> audit-observer
      -> billing-api: invoice-reader
```

`invoice-reader` được nhận qua hai đường. Trong tập role, đây vẫn là một quyền có hiệu lực; nhưng để thu hồi hoàn toàn, phải xử lý mọi đường còn cấp quyền đó.

Chỉ nhìn một composite hoặc một phép gán trực tiếp không đủ để kết luận rằng người dùng đã mất role.

## 5. Realm role và client role trong một composite

Composite là cách tổ chức quan hệ giữa role, không phải một phạm vi role thứ ba tách khỏi realm role và client role.

- Một realm role có thể được dùng làm composite.
- Một client role cũng có thể được dùng làm composite.
- Các role thành phần có thể thuộc phạm vi realm hoặc một client trong cùng realm, theo khả năng cấu hình của Keycloak.

Ví dụ một gói nghiệp vụ dùng chung:

```text
Realm role: finance-reviewer
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
  -> reporting-api: finance-report-reader
```

Ví dụ một gói chỉ có ý nghĩa trong một API:

```text
Client role của orders-api: order-manager
  -> orders-api: order-reader
  -> orders-api: order-editor
  -> orders-api: order-canceller
```

Lựa chọn nơi đặt role tổng cần dựa trên chủ sở hữu ý nghĩa:

| Tình huống | Cách đặt role tổng có thể phù hợp |
|---|---|
| Một vị trí nghiệp vụ cần quyền ở nhiều ứng dụng | Realm role tổng, có chủ sở hữu ở cấp tổ chức |
| Một mức quyền chỉ thuộc ứng dụng đơn hàng | Client role tổng của `orders-api` |
| Một nhóm nhân sự cần được quản lý thành viên chung | Group nhận các role hoặc composite phù hợp |

Một realm role chứa client role không biến client role thành realm role. Nó chỉ tạo thêm đường để người dùng nhận client role đó.

Tương tự, composite không tạo cầu nối tự động giữa các realm. Hai realm có các role cùng tên vẫn là hai không gian quản lý riêng; cần cơ chế tích hợp rõ ràng nếu muốn đồng bộ khái niệm quyền giữa chúng.

## 6. Composite role khác với group

Group và composite thường cùng xuất hiện nên dễ bị dùng thay thế cho nhau.

| Câu hỏi | Group | Composite role |
|---|---|---|
| Quản lý ai thuộc một tập người | Là mục đích chính | Không phải mô hình thành viên |
| Gom nhiều role thành một gói có tên | Có thể gắn nhiều role cho group | Là mục đích trực tiếp của composite |
| Có thuộc tính phục vụ tổ chức người dùng | Có theo mô hình group | Role không thay thế đầy đủ dữ liệu tổ chức |
| Có thể thay đổi quyền của nhiều người cùng lúc | Có, khi đổi role của group | Có, khi đổi thành phần role tổng |
| Chủ sở hữu thường gặp | Quản lý tổ chức hoặc tập thành viên | Chủ sở hữu danh mục quyền và gói nghiệp vụ |

Ví dụ kết hợp:

```text
Group: /departments/finance/reviewers
  -> realm role: finance-reviewer
      -> billing-api: invoice-reader
      -> billing-api: invoice-approver
      -> reporting-api: finance-report-reader
```

Group trả lời “ai thuộc nhóm người rà soát tài chính”. Composite trả lời “vai trò rà soát tài chính bao gồm những role nào”.

Hai thay đổi có tác động khác nhau:

- Thêm người vào group làm tăng tập người nhận gói quyền.
- Thêm một role vào composite làm tăng tập quyền cho những người đang nhận gói đó.

Do đó, quyền sửa membership và quyền sửa composite đều cần được kiểm soát. Giới hạn chỉ quyền gán trực tiếp cho người dùng vẫn có thể bỏ sót một đường cấp quyền quan trọng.

## 7. Composite không bảo đảm mọi role thành phần xuất hiện trong mọi token

Giả sử người dùng nhận:

```text
finance-reviewer
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
  -> reporting-api: finance-report-reader
```

Khi người dùng đăng nhập vào ứng dụng báo cáo, không nhất thiết phải đưa quyền phê duyệt hóa đơn vào token dành cho API báo cáo. Role có hiệu lực trong Keycloak và claim của một token cụ thể là hai lớp cần phân biệt.

Các yếu tố ảnh hưởng gồm:

- Role scope mappings của client và các client scope đang áp dụng.
- Cấu hình Full Scope Allowed.
- Client scope mặc định, tùy chọn và scope được yêu cầu.
- Protocol mapper cho realm role và client role.
- Mapper đang được dùng cho access token, ID token hay đầu ra khác.

Một cách mô hình hóa khái niệm:

```text
Role có hiệu lực của chủ thể
    |
    | phạm vi role được phép đưa vào token
    v
Các role phù hợp với ngữ cảnh cấp token
    |
    | mapper và loại token
    v
Claim ứng dụng nhận được
```

Không dùng công thức rút gọn này để suy ra chính xác mọi trường hợp scope có composite lồng nhau. Cần kiểm tra kết quả phát token thực tế của cấu hình đang triển khai, đặc biệt khi role tổng và role thành phần được đưa vào các scope khác nhau.

### Ví dụ payload minh họa

Với mapper role tương ứng và phạm vi cho phép, access token có thể có:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "aud": ["billing-api"],
  "realm_access": {
    "roles": ["finance-reviewer"]
  },
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-reader", "invoice-approver"]
    }
  }
}
```

Role tổng xuất hiện trong `realm_access` vì nó là realm role. Các role thành phần thuộc client xuất hiện trong namespace tương ứng của `resource_access`. Một cấu hình mapper khác có thể tạo claim khác; API cần tuân thủ hợp đồng đã xác định.

API cũng phải kiểm tra audience. Việc token chứa role của `billing-api` không thay thế việc xác minh token được phép dùng cho API đó.

## 8. Ứng dụng nên kiểm tra role tổng hay role thành phần?

Không có một lựa chọn đúng cho mọi hệ thống. Cần chọn dựa trên hợp đồng phân quyền.

### Kiểm tra role thành phần theo hành động

Ví dụ:

```text
GET /invoices/{id}
  yêu cầu billing-api: invoice-reader

POST /invoices/{id}/approve
  yêu cầu billing-api: invoice-approver
```

Cách này cho phép người dùng nhận quyền qua composite, group hoặc gán trực tiếp mà API không cần biết gói quản trị nào đã tạo ra quyền.

Nếu có thêm một vị trí mới cũng được phê duyệt hóa đơn, chỉ cần cấp role `invoice-approver` phù hợp. API không phải thêm tên mọi chức danh nghiệp vụ vào mã kiểm tra.

### Kiểm tra role tổng như một vai trò nghiệp vụ có chủ ý

Một ứng dụng có thể cố ý yêu cầu `finance-reviewer` nếu chính sách thực sự nói rằng chỉ vị trí nghiệp vụ đó mới được thực hiện hành động, thay vì bất kỳ ai có một số role nhỏ.

Khi đó cần hiểu hệ quả:

- Người có đủ các role thành phần qua đường khác chưa chắc có role tổng.
- Đổi tên hoặc thay role tổng là thay đổi hợp đồng với ứng dụng.
- Cấu hình token phải đưa role tổng vào claim mà ứng dụng đọc.

Không cho ứng dụng thử kiểm tra tùy tiện cả role cha lẫn một vài role con chỉ để tránh lỗi thiếu claim. Điều kiện cho phép cần được mô tả rõ và kiểm tra cả trường hợp phải từ chối.

## 9. Ví dụ thiết kế gói quyền cho nghiệp vụ hóa đơn

Giả sử ứng dụng hóa đơn có các quyền cơ sở:

| Client role của `billing-api` | Ý nghĩa |
|---|---|
| `invoice-reader` | Đọc hóa đơn trong phạm vi được phép |
| `invoice-preparer` | Soạn và gửi hóa đơn để xét duyệt |
| `invoice-approver` | Thực hiện bước phê duyệt theo chính sách |
| `invoice-exporter` | Xuất dữ liệu hóa đơn theo phạm vi được phép |

Có thể tạo hai gói:

```text
billing-preparation-staff
  -> billing-api: invoice-reader
  -> billing-api: invoice-preparer

billing-review-staff
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
```

Không đưa `invoice-exporter` vào cả hai gói chỉ vì “có thể cần”. Quyền xuất dữ liệu có tác động riêng và cần lý do cấp quyền.

### Tách nhiệm vụ cần thêm chính sách

Tách hai gói chuẩn bị và phê duyệt giúp quản trị rõ hơn, nhưng chưa tự thực hiện quy tắc “không được phê duyệt hóa đơn do chính mình tạo”.

Một người vẫn có thể nhận cả hai gói qua các group khác nhau. API còn phải kiểm tra điều kiện tài nguyên:

```text
Có invoice-approver
AND thuộc phạm vi tenant của hóa đơn
AND người phê duyệt khác người tạo
AND hóa đơn ở trạng thái chờ phê duyệt
AND thỏa hạn mức và quy tắc nghiệp vụ liên quan
```

Composite biểu diễn sự bao gồm quyền; nó không tự kiểm tra xung đột nhiệm vụ, giới hạn giá trị giao dịch hoặc quan hệ giữa chủ thể và tài nguyên.

## 10. Quy trình cấu hình và kiểm tra một composite

### Bước 1: định nghĩa role cơ sở

Tạo các client role cần thiết dưới đúng client, chẳng hạn `invoice-reader` và `invoice-approver` dưới `billing-api`.

Mỗi role cần có mô tả hành động và phạm vi dữ liệu. Tên `manager` hoặc `power-user` không đủ rõ nếu không có hợp đồng đi kèm.

### Bước 2: tạo role tổng

Tạo realm role `billing-review-staff` hoặc client role tổng phù hợp với chủ sở hữu của gói. Sau đó cấu hình các role thành phần của role tổng.

Tên và vị trí chức năng trong Admin Console có thể thay đổi giữa phiên bản. Kết quả cần xác minh là role tổng thực sự có các associated roles dự kiến, không chỉ có tên giống một role composite.

### Bước 3: kiểm tra đồ thị trước khi cấp rộng

Ghi lại:

```text
billing-review-staff
  -> billing-api: invoice-reader
  -> billing-api: invoice-approver
```

Nếu thêm composite lồng nhau, mở rộng toàn bộ các tầng để biết quyền cuối cùng. Không chỉ xem tầng trực tiếp.

### Bước 4: gán cho người dùng thử nghiệm

Dùng người dùng không có role nghiệp vụ khác để tránh kết quả bị nhiễu. Gán role tổng, rồi quan sát role được gán và role có hiệu lực.

Nếu gán qua group, ghi rõ group và các membership liên quan. Không dùng tài khoản quản trị đang có nhiều quyền sẵn để xác minh một gói quyền mới.

### Bước 5: kiểm tra phạm vi token

Lấy token mới bằng luồng mà ứng dụng thực sự sử dụng. Kiểm tra:

- Đúng realm, đúng người dùng hoặc service account.
- Đúng client yêu cầu và audience của API.
- Role tổng và role thành phần xuất hiện theo hợp đồng mapper.
- Những role ngoài phạm vi không bị đưa vào không cần thiết.

Nếu dùng SAML, thực hiện bước tương ứng với assertion và mapper role của tích hợp đó.

### Bước 6: kiểm tra hành động thực tế

Người có `billing-review-staff` cần đọc và phê duyệt được hóa đơn hợp lệ theo điều kiện nghiệp vụ, nhưng không được xuất dữ liệu nếu chưa có `invoice-exporter`.

Kiểm tra cả trường hợp hóa đơn thuộc tenant khác, người dùng không thuộc phạm vi hoặc hóa đơn đang ở trạng thái không cho phép phê duyệt. Composite không làm những điều kiện này trở nên không cần thiết.

## 11. Thu hồi quyền khi có nhiều nguồn cấp

Đây là một tình huống điển hình:

```text
user-a
  -> gán trực tiếp billing-api: invoice-approver
  -> group /finance/reviewers
  |   -> billing-review-staff
  |       -> billing-api: invoice-approver
  -> temporary-auditor
      -> reporting-api: finance-report-reader
```

Nếu xóa `billing-review-staff` khỏi group, người dùng vẫn có `invoice-approver` từ phép gán trực tiếp. Nếu xóa phép gán trực tiếp nhưng vẫn ở group, quyền cũng còn.

### Quy trình điều tra nguồn quyền

1. Xác định chính xác role cần thu hồi, gồm realm và client nếu là client role.
2. Kiểm tra các phép gán trực tiếp của chủ thể.
3. Kiểm tra group và các role được nhận qua quan hệ group liên quan.
4. Mở rộng composite ở mọi nguồn đang cấp role đó.
5. Kiểm tra mapper hoặc cơ chế đồng bộ có thể gán lại role.
6. Loại bỏ hoặc điều chỉnh những nguồn cấp không còn hợp lệ.
7. Xác minh role có hiệu lực sau thay đổi.
8. Xử lý token, phiên và kiểm tra API theo yêu cầu thời gian thu hồi.

Một báo cáo tốt không chỉ ghi “đã bỏ role tổng”, mà nêu role mục tiêu còn hay đã hết trong tập quyền có hiệu lực và những đường cấp quyền nào đã được xử lý.

### Không dùng role tên phủ định để thu hồi

Gán thêm `blocked-approver` không tự hủy `invoice-approver`. Nếu tổ chức thiết kế chính sách từ chối riêng, phải xác định nó được thực thi ở đâu và ưu tiên như thế nào. Không giả định Keycloak sẽ suy luận từ tên role.

## 12. Thay đổi composite là thay đổi quyền hàng loạt

Giả sử 600 người nhận `billing-review-staff`. Quản trị viên thêm:

```text
billing-review-staff
  -> billing-api: invoice-exporter
```

Thay đổi có thể mở rộng quyền có hiệu lực cho toàn bộ tập người đó, bao gồm người nhận gián tiếp qua group hoặc composite cấp cao hơn.

```text
regional-finance-lead
  -> billing-review-staff
      -> invoice-exporter vừa thêm
```

Người có `regional-finance-lead` cũng nằm trong phạm vi cần đánh giá. Không chỉ đếm số người được gán trực tiếp `billing-review-staff`.

### Những câu hỏi trước khi thay đổi

| Câu hỏi | Vì sao cần trả lời |
|---|---|
| Role nào mới được thêm hoặc bị bỏ? | Xác định thay đổi quyền cụ thể |
| Những composite nào đang chứa role tổng? | Tìm tác động lan qua các tầng |
| Những group và chủ thể nào nhận role đó? | Xác định phạm vi người dùng và dịch vụ |
| Có service account liên quan không? | Thay đổi có thể tác động tích hợp máy với máy |
| Ứng dụng kiểm tra role tổng hay role thành phần? | Dự đoán hành vi khi role đổi |
| Token cũ có thể tồn tại bao lâu? | Xác định khoảng thời gian trạng thái cũ và mới cùng tồn tại |
| Nguồn đồng bộ có ghi đè cấu hình không? | Tránh thay đổi bị đảo ngược hoặc lặp lại |
| Phương án quay lại là gì? | Giảm thời gian xử lý khi tác động ngoài dự kiến |

Quay lại cấu hình cũ không tự làm biến mất các token đã phát hành trong thời gian quyền rộng hơn tồn tại. Với thay đổi đặc quyền, kế hoạch quay lại phải xem xét cả truy cập đã được cấp.

## 13. Kiểm soát chất lượng đồ thị role

Mô hình composite dễ trở nên khó hiểu nếu mỗi nhu cầu mới đều được giải quyết bằng thêm một tầng.

### Giữ cấu trúc có thể giải thích

Một cấu trúc dễ quản lý thường có:

- Role cơ sở tương ứng với các khả năng mà API kiểm tra.
- Gói composite tương ứng với nhiệm vụ nghiệp vụ có chủ sở hữu.
- Group hoặc quy trình provisioning xác định ai được nhận từng gói.

Không có số tầng tối đa phù hợp cho mọi hệ thống. Tuy nhiên, nếu người phê duyệt không thể giải thích một gói cấp những quyền quan trọng nào, mô hình đã cần được đơn giản hóa hoặc có công cụ phân tích hỗ trợ.

### Tránh vòng tham chiếu

Thiết kế quan hệ composite theo đồ thị có hướng không có vòng. Không tạo các cấu trúc như:

```text
role-a -> role-b -> role-c -> role-a
```

Dù công cụ quản trị có thể kiểm tra hoặc ngăn một số cấu hình không hợp lệ, không nên dựa vào hành vi xử lý vòng để xác định ý nghĩa nghiệp vụ. Việc kiểm tra trước thay đổi cần phát hiện quan hệ quay về role đang được mở rộng.

Một thuật toán phân tích ngoài hệ thống có thể dùng tập `visited` để tránh xử lý lặp và một tập theo đường đi hiện tại để phát hiện vòng. Không cần đưa một role vào danh sách kết quả nhiều lần chỉ vì có nhiều đường dẫn đến nó.

### Phân biệt danh tính role đầy đủ

Trong báo cáo đồ thị, nên ghi:

```text
realm:company / realm-role:billing-review-staff
realm:company / client:billing-api / role:invoice-reader
realm:company / client:billing-api / role:invoice-approver
```

Không chỉ ghi `reader`, `approver`, `admin` nếu nhiều client có thể định nghĩa cùng tên. Một phép so sánh tên đơn thuần có thể tạo kết luận sai về việc cấp hoặc thu hồi quyền.

## 14. Token và phiên sau khi sửa composite

Thay đổi cấu hình composite không sửa nội dung của các JWT đã được phát hành. Token đang nằm ở trình duyệt hoặc ứng dụng vẫn có những claim đã ký ở thời điểm phát hành.

Ví dụ:

```text
09:00  Token T1 được phát hành, có invoice-approver.
09:05  Bỏ invoice-approver khỏi composite của người dùng.
09:06  API nhận T1, xác minh chữ ký và thời hạn cục bộ.
```

Nếu API không có cơ chế kiểm tra thu hồi phù hợp, T1 có thể tiếp tục được chấp nhận trong thời gian còn hiệu lực. Kết quả này không nhất thiết chứng minh việc sửa composite thất bại.

Cần kiểm tra riêng:

1. Role có hiệu lực tại Keycloak sau thay đổi.
2. Nội dung token mới cấp qua luồng đang dùng.
3. Hành vi của API đối với token cũ.
4. Hành vi refresh và phiên ứng dụng theo cấu hình.
5. Cơ chế xử lý truy cập khẩn cấp khi cần thu hồi nhanh.

Không coi yêu cầu người dùng tải lại trang là cách thu hồi quyền đáng tin cậy. Một API phải tiếp tục kiểm tra yêu cầu trực tiếp, kể cả khi giao diện đã ẩn nút thao tác.

## 15. Quản trị, provisioning và bằng chứng thay đổi

Composite làm giảm công việc gán quyền nhưng tăng tầm quan trọng của người có quyền sửa cấu trúc role.

Một dịch vụ chỉ cần thêm nhân viên vào group không nhất thiết cần quyền thay đổi mọi composite trong realm. Tách phạm vi vận hành theo công việc thực tế, đồng thời xem xét các quyền quản trị gián tiếp có thể mở rộng quyền.

### Thông tin nên ghi nhận khi đổi composite

- Role tổng và các role thành phần trước, sau thay đổi.
- Người hoặc dịch vụ thực hiện.
- Nguồn yêu cầu và lý do nghiệp vụ.
- Tập group, người dùng và service account bị ảnh hưởng ở mức cần thiết.
- Kết quả kiểm tra trường hợp được phép và bị từ chối.
- Cách xử lý token, phiên hoặc yêu cầu khẩn cấp nếu có.

Cấu hình ghi sự kiện quản trị và lưu giữ bằng chứng cần được chuẩn bị phù hợp với triển khai. Không mặc định rằng mọi lịch sử thay đổi đã luôn được lưu hoặc còn đủ thời gian truy xuất.

Không đưa token, credential hoặc dữ liệu hồ sơ không cần thiết vào bản ghi thay đổi. Báo cáo quyền cần đủ để kiểm tra, nhưng vẫn phải hạn chế người được đọc danh mục quyền nhạy cảm.

### Đồng bộ và quản lý cấu hình

Nếu có công cụ provisioning hoặc cấu hình tự động, xác định nơi nào là nguồn có thẩm quyền cho composite. Sửa thủ công mà không cập nhật nguồn cấu hình có thể bị ghi đè trong lần đồng bộ tiếp theo.

Ngược lại, một thay đổi trong mã cấu hình có thể cấp quyền hàng loạt dù không ai mở Admin Console. Quy trình review cần xem khác biệt của quan hệ role như một thay đổi phân quyền thực sự.

## 16. Kịch bản thực hành có kiểm soát

Dùng realm thử nghiệm, client `billing-api`, hai role cơ sở `invoice-reader`, `invoice-approver` và role tổng `billing-review-staff`.

| Bước | Thao tác | Kết quả cần kiểm tra |
|---|---|---|
| 1 | Cho role tổng chứa hai role cơ sở | Đồ thị trực tiếp đúng thiết kế |
| 2 | Gán role tổng cho người dùng A | A nhận quyền có hiệu lực từ composite |
| 3 | Chỉ gán `invoice-reader` cho B | B không tự có role tổng hoặc quyền phê duyệt |
| 4 | Gán cả hai role cơ sở riêng lẻ cho C | C có quyền cơ sở nhưng không tự có role tổng |
| 5 | Lấy token mới của A, B, C | Claim phù hợp với scope và mapper đã cấu hình |
| 6 | Gọi API đọc và phê duyệt | Phân biệt được quyền của từng người |
| 7 | Gán trực tiếp `invoice-approver` thêm cho A | A có hai nguồn nhận cùng một quyền |
| 8 | Bỏ `invoice-approver` khỏi composite | A vẫn có quyền từ phép gán trực tiếp |
| 9 | Bỏ phép gán trực tiếp còn lại của A | Role có hiệu lực mục tiêu không còn |
| 10 | So sánh token cũ, token mới và hành vi API | Hiểu độ trễ thu hồi và tác động của phiên |

Sau đó, đặt `billing-review-staff` vào một composite cấp cao hơn và lặp lại bước đánh giá tác động. Nếu triển khai có service account, thực hiện một trường hợp tương tự cho dịch vụ gọi API bằng danh tính máy.

Mục tiêu của bài thực hành là chứng minh từng đường nhận quyền, không chỉ chứng minh một tài khoản đăng nhập được.

## 17. Sai lầm thường gặp và cách điều chỉnh

| Sai lầm | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Dùng role tổng có tên quá rộng như `super-user` | Người cấp quyền khó hiểu tác động | Đặt tên theo nhiệm vụ và mô tả role thành phần |
| Cho rằng role con suy ra role cha | Ứng dụng từ chối người có các quyền cơ sở | Xác định rõ API kiểm tra role nào |
| Bỏ một phép gán rồi kết luận đã thu hồi | Quyền còn qua group hoặc composite khác | Phân tích mọi đường cấp role có hiệu lực |
| Thêm quyền vào composite mà không đánh giá người nhận | Mở rộng quyền hàng loạt ngoài dự kiến | Tính phạm vi ảnh hưởng trước thay đổi |
| Dùng role phủ định để trừ quyền | Không có tác dụng nếu không có chính sách thực thi | Thiết kế cơ chế từ chối rõ ràng hoặc sửa nguồn cấp |
| Gom cả soạn và phê duyệt vào một gói vì tiện | Khó đáp ứng yêu cầu tách nhiệm vụ | Tách gói và kiểm tra quan hệ với tài nguyên |
| Giả định mọi role thành phần đều có trong mọi token | Chẩn đoán sai lỗi phân quyền | Kiểm tra scope, mapper và loại token thực tế |
| Chỉ nhìn claim mà không kiểm tra audience | API có thể chấp nhận token sai đối tượng | Xác minh audience và các điều kiện token |
| Tạo quá nhiều tầng và không có chủ sở hữu | Khó review, thu hồi và xử lý sự cố | Giữ mô hình có thể giải thích và có kiểm tra đồ thị |
| Sửa composite rồi tin token cũ đã thay đổi | Thu hồi không đạt thời gian yêu cầu | Kiểm tra token, phiên và cơ chế thực thi tại API |

## 18. Câu hỏi tự đánh giá

1. Nếu role A chứa B và B chứa C, người được gán A nhận những role nào về mặt quan hệ tổng hợp?
2. Người được gán riêng B và C có tự nhận A không? Vì sao?
3. Một role có thể đến từ những nguồn nào ngoài phép gán trực tiếp cho người dùng?
4. Tại sao bỏ một role khỏi composite chưa chắc thu hồi được quyền của một người cụ thể?
5. Điều gì khác nhau giữa đổi membership của group và đổi thành phần composite mà group nhận?
6. Tại sao role có hiệu lực trong Keycloak không đồng nghĩa role chắc chắn xuất hiện trong access token của mọi client?
7. Một composite bổ sung quyền xuất dữ liệu có thể ảnh hưởng thế nào đến service account và các composite cấp cao hơn?
8. API nên kiểm tra gì thêm ngoài `invoice-approver` để tránh phê duyệt hóa đơn chéo tenant hoặc do chính người đó tạo?
9. Vì sao kế hoạch quay lại cấu hình cần xem xét các token đã phát hành trong thời gian quyền được mở rộng?

Composite role là một công cụ đóng gói quyền theo quan hệ có hướng. Thiết kế tốt giữ các quyền cơ sở rõ ràng, các gói nghiệp vụ có chủ sở hữu và mọi đường nhận quyền đều có thể giải thích. Khi thay đổi hoặc thu hồi, hãy kiểm tra cả đồ thị quyền lẫn cách token và ứng dụng phản ánh đồ thị đó.