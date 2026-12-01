# Ánh xạ claims, thuộc tính và nhóm từ nhà cung cấp

## Mục tiêu và bối cảnh

Trong **Identity brokering**, Keycloak nhận kết quả xác thực từ một nhà cung cấp danh tính bên ngoài, tạo hoặc liên kết người dùng rồi phát hành danh tính cho các ứng dụng. Ngoài việc xác minh token/assertion, hệ thống còn cần quyết định dữ liệu nào được đưa vào hồ sơ, dữ liệu nào có thể làm căn cứ phân quyền và dữ liệu nào không được tiếp nhận.

Ánh xạ không chỉ là đổi tên một trường. Một claim `groups` có thể mang theo tư cách thành viên tổ chức; một thuộc tính được ghi đè có thể thay đổi tenant; một role được gán theo dữ liệu không đáng tin có thể mở quyền quản trị. Vì vậy, mapper cần được thiết kế như một hợp đồng dữ liệu và phân quyền giữa hai hệ thống.

Bài học tập trung vào Keycloak, OIDC/SAML và các nguyên tắc quản lý danh tính chung, không phụ thuộc ngôn ngữ lập trình hoặc framework ứng dụng.

Sau bài học, người học có thể:

- Phân biệt mapper nhận dữ liệu từ IdP với mapper phát hành dữ liệu cho client.
- Thiết kế nguồn dữ liệu, kiểu dữ liệu và quy tắc chuẩn hóa rõ ràng.
- Chọn chế độ đồng bộ phù hợp và đánh giá việc cập nhật/thu hồi quyền.
- Ánh xạ group ngoài vào group/role nội bộ bằng danh sách cho phép.
- Kiểm thử dữ liệu thiếu, nhiều nguồn, liên kết tài khoản và các trường hợp nâng quyền ngoài ý muốn.

## 1. Ba lớp dữ liệu trong một lần đăng nhập

```mermaid
flowchart LR
    I[Claim OIDC hoặc attribute SAML từ IdP] --> B[Identity provider mapper]
    B --> U[Hồ sơ, role và group trong Keycloak]
    U --> P[Client scope và protocol mapper]
    P --> A[Token/assertion gửi tới ứng dụng]
```

Ba lớp có mục đích khác nhau:

1. **Dữ liệu từ IdP:** thông tin do một nhà cung cấp cụ thể phát hành trong một giao dịch đã được kiểm tra.
2. **Mô hình người dùng của Keycloak:** thuộc tính, role và group được lưu hoặc tính theo các cơ chế quản lý danh tính.
3. **Dữ liệu cấp cho ứng dụng:** tập claim/attribute đã chọn cho một client và một mục đích sử dụng.

Một claim xuất hiện trong token của IdP không có nghĩa nó tự xuất hiện trong token Keycloak cấp cho ứng dụng. Ngược lại, việc thêm protocol mapper cho client không tự nhập dữ liệu từ IdP vào hồ sơ người dùng.

| Cấu hình | Đầu vào | Đầu ra | Vị trí khái niệm |
|---|---|---|---|
| Identity provider mapper | Claim/attribute do IdP ngoài cung cấp | Thuộc tính, role, group hoặc dữ liệu xử lý trong broker | Cấu hình identity provider của realm |
| Protocol mapper | Dữ liệu Keycloak có thể cung cấp | Claim OIDC hoặc attribute SAML cho client | Client scope/client theo cấu hình |
| User federation mapper | Dữ liệu từ kho người dùng liên kết như thư mục | Mô hình người dùng theo provider | Cấu hình user federation |

Không thay một loại mapper bằng loại khác chỉ vì cùng có trường tên thuộc tính. Identity brokering và user federation có vòng đời dữ liệu khác nhau.

## 2. Xác thực nguồn trước khi tin giá trị

Mapper chỉ nên xử lý dữ liệu nhận được từ luồng OIDC/SAML đã được xác minh đúng. Chữ ký, issuer, audience, thời hạn và ràng buộc giao dịch vẫn là nền tảng; mapper không thể sửa một quan hệ tin cậy cấu hình sai.

Sau đó cần xác định **IdP có thẩm quyền phát biểu điều gì**. Một nhà cung cấp có thể đáng tin cho việc chứng minh người dùng đã đăng nhập nhưng không có thẩm quyền quyết định role quản trị của nền tảng học tập.

Ví dụ:

| Dữ liệu | Nguồn có thể phù hợp | Quyết định cần có |
|---|---|---|
| Tên hiển thị | IdP doanh nghiệp hoặc người dùng theo chính sách | Có được ghi đè tên do người dùng sửa cục bộ không? |
| Email | Nguồn danh tính được phê duyệt | Có tin trạng thái xác minh không, có dùng làm kênh khôi phục không? |
| Đơn vị công tác | Thư mục do tổ chức quản lý | Người dùng có tự sửa trường đó ở IdP được không? |
| Group nhân viên | Hệ thống quản lý thành viên có thẩm quyền | Có đủ dữ liệu, có bị cắt bớt và có vòng đời thu hồi không? |
| Role quản trị nền tảng | Quy trình quản trị được kiểm soát | Có thật sự nên nhận từ IdP đó không? |

Một thuộc tính có chữ ký hợp lệ vẫn có thể do người dùng tự nhập ở nguồn. Nếu ai cũng có thể đặt `department = "Security"`, không được dùng giá trị này như bằng chứng thuộc đội an ninh.

## 3. Lập hợp đồng ánh xạ trước khi cấu hình

Mỗi trường cần có mô tả về nguồn, kiểu, mục đích và vòng đời. Không chỉ ghi cặp tên “claim A sang attribute B”.

| Trường hợp đồng | Ví dụ |
|---|---|
| Nguồn | IdP alias `workforce`, issuer đã được xác nhận |
| Tên claim/attribute | `department_code` |
| Kiểu dữ liệu | Chuỗi đơn, thuộc danh sách mã đơn vị hợp lệ |
| Đích | User attribute `departmentCode` |
| Thẩm quyền | IdP doanh nghiệp là nguồn quản lý |
| Chuẩn hóa | Loại khoảng trắng đầu/cuối theo hợp đồng, không tự đổi mã tùy ý |
| Khi thiếu | Không gán quyền mới; xử lý hồ sơ theo chính sách đã chọn |
| Khi thay đổi | Cập nhật tại lần broker login đủ điều kiện |
| Người được sửa cục bộ | Chỉ quản trị viên được phân quyền, hoặc không cho sửa theo chính sách |
| Client được nhận | Chỉ client có nghiệp vụ cần trường này |

Tách thuộc tính phục vụ hiển thị khỏi thuộc tính làm căn cứ phân quyền. Một tên group dễ đọc có thể thay đổi, còn một external group ID do tổ chức quản lý thường phù hợp hơn cho quy tắc ổn định.

### Không dùng email làm khóa liên kết mặc định

Trong OIDC, `sub` có ý nghĩa trong ngữ cảnh issuer. Email có thể thay đổi, được tái cấp hoặc không được xác minh. Trong SAML, cần thống nhất NameID hoặc thuộc tính định danh có tính ổn định phù hợp.

Ánh xạ email vào hồ sơ không đồng nghĩa cho phép tự gộp hai người dùng có cùng email. Chính sách first login và liên kết tài khoản phải được thiết kế riêng, có bằng chứng quyền kiểm soát tài khoản cần thiết.

## 4. Đọc đúng kiểu dữ liệu từ OIDC và SAML

### 4.1. OIDC: claim có thể là scalar, mảng hoặc object

Ví dụ dữ liệu từ IdP:

```json
{
  "iss": "https://idp.example.net/realms/workforce",
  "aud": "learning-broker",
  "sub": "external-subject-019",
  "name": "Nguyen Thi Lan",
  "email": "lan@example.net",
  "email_verified": true,
  "department_code": "TRAINING",
  "external_groups": [
    "grp-instructors",
    "grp-catalog-editors"
  ]
}
```

`external_groups` ở đây là claim do hai bên thỏa thuận. Không có một ý nghĩa thống nhất cho mọi claim mang tên `groups` trong tất cả IdP.

Cần kiểm tra dữ liệu nằm ở ID token, UserInfo hay nguồn nào mà broker thực sự dùng. Việc thấy claim trong access token của IdP không tự chứng minh mapper của Keycloak sẽ đọc nó từ đó. Scope yêu cầu ở phía IdP và cấu hình client đăng ký tại IdP có thể quyết định claim nào được phát hành.

Với mảng và cấu trúc lồng nhau, kiểm tra cú pháp mà loại mapper hỗ trợ. Không mặc định tên có dấu chấm là JSONPath, không mặc định một phép so sánh chuỗi sẽ duyệt tất cả phần tử và không nối mảng thành chuỗi bằng dấu phẩy rồi dùng như danh sách quyền.

### 4.2. SAML: phân biệt tên thuộc tính và giá trị

Một assertion có thể chứa attribute có `Name`, `FriendlyName` và nhiều `AttributeValue`. Keycloak mapper cần chọn đúng trường tên theo loại cấu hình; `FriendlyName` dễ đọc không phải lúc nào cũng là định danh mà mapper đang sử dụng.

Một thuộc tính nhiều giá trị như group không nên bị lấy nhầm thành giá trị đầu tiên. Kiểm thử:

- Không có attribute.
- Có attribute nhưng không có giá trị phù hợp.
- Có một hoặc nhiều giá trị.
- Giá trị có namespace, DN hoặc đường dẫn đầy đủ.
- Kiểu và định dạng thay đổi giữa các nhóm người dùng.

Không so khớp một đoạn con quá rộng. Giá trị `CN=CourseEditors,OU=Groups,...` và `CN=CourseEditors-Archive,OU=Groups,...` có thể dẫn tới quyền khác nhau; dùng quy tắc rõ ràng thay vì tìm chuỗi `CourseEditors` ở bất kỳ vị trí nào.

## 5. Tạo mapper trong Keycloak

Trong Admin Console, chọn đúng realm, mở identity provider và phần **Mappers**. Tên loại mapper, trường nhập và chế độ được hỗ trợ có thể thay đổi theo phiên bản/protocol/provider; cần đối chiếu khả năng của bản triển khai.

Các loại thường gặp bao gồm nhập thuộc tính từ claim/attribute, gán thuộc tính hoặc role cố định, và gán role theo điều kiện dữ liệu nhận được. Khả năng ánh xạ group có thể có loại mapper riêng tùy phiên bản/provider. Không coi mọi mapper OIDC đều có bản tương đương SAML với ngữ nghĩa giống hệt.

Quy trình cho mỗi mapper:

1. Chọn tên rõ mục đích, chẳng hạn `workforce-department-to-profile`.
2. Chọn loại mapper phù hợp với nguồn và đích.
3. Nhập đúng tên claim hoặc SAML attribute.
4. Chọn thuộc tính/role/group đích đã được chuẩn bị.
5. Chọn chế độ đồng bộ mà mapper hỗ trợ.
6. Thử với dữ liệu hợp lệ, thiếu, sai kiểu và giá trị không được cho phép.
7. Kiểm tra hồ sơ và quyền hiệu lực sau đăng nhập, không chỉ kiểm tra form lưu thành công.

Đối với mapper role, phân biệt realm role và client role; tên giống nhau trong hai không gian không làm chúng trở thành cùng một role. Nếu mapper gán vào một role composite, cần kiểm tra toàn bộ quyền mà composite kéo theo.

### Gán cố định cần được hiểu đúng

Một hardcoded role có thể phù hợp cho nhãn quyền cơ bản của mọi người dùng từ một IdP đã được phê duyệt. Tuy nhiên, gán cố định role quản trị cho tất cả người dùng của một provider có thể biến quyền tạo tài khoản ở IdP thành quyền quản trị nền tảng.

Bất kỳ quyền cố định nào cũng cần dựa trên phạm vi tin cậy thực tế, không dựa trên giả định “đã đăng nhập ở hệ thống doanh nghiệp thì được mọi quyền nội bộ”.

## 6. Chọn chế độ đồng bộ

Keycloak có các chế độ đồng bộ của identity provider và khả năng ghi đè theo mapper trong những trường hợp được hỗ trợ. Các tên thường gặp gồm `IMPORT`, `FORCE`, `LEGACY` và lựa chọn kế thừa chế độ ở cấp provider.

| Chế độ | Ý nghĩa định hướng | Cần kiểm tra thêm |
|---|---|---|
| `IMPORT` | Nhập dữ liệu ở thời điểm nhập người dùng theo vòng đời broker | Người dùng đã tồn tại/liên kết được xử lý thế nào; dữ liệu có tiếp tục cập nhật không |
| `FORCE` | Cập nhật theo dữ liệu IdP ở các lần broker login mà mapper xử lý | Mapper cập nhật, thêm hoặc xóa cụ thể điều gì khi giá trị thiếu/đổi |
| `LEGACY` | Giữ hành vi tương thích cũ của mapper | Không có một ngữ nghĩa đồng nhất thay thế việc kiểm thử mapper cụ thể |
| Kế thừa | Dùng chế độ cấp provider nếu mapper hỗ trợ | Thay đổi provider có tác động đến những mapper nào |

Không hiểu `FORCE` là đồng bộ thời gian thực. Nó thường tác động trong quá trình broker login được xử lý, không phải một luồng theo dõi liên tục mọi thay đổi của IdP. Người dùng chỉ refresh token ở Keycloak hoặc tiếp tục phiên ứng dụng có thể không đi qua mapper của IdP ngoài.

Cũng không suy ra `FORCE` luôn có nghĩa “thay thế toàn bộ group bằng đúng danh sách mới”. Hành vi xóa, giữ hoặc cập nhật phụ thuộc loại mapper và phiên bản. Kiểm thử riêng cho thuộc tính đơn, thuộc tính nhiều giá trị, role và group.

### Một câu hỏi quan trọng: ai được giữ quyền sửa?

Nếu IdP là nguồn có thẩm quyền cho `departmentCode`, cho người dùng sửa cục bộ có thể gây xung đột hoặc tạo đường nâng quyền. Nếu người dùng được quyền tùy chỉnh tên hiển thị tại Keycloak, cập nhật bắt buộc từ IdP ở mọi lần đăng nhập có thể làm mất thay đổi hợp lệ.

Cấu hình quyền sửa thuộc tính trong User Profile và giao diện quản trị theo chính sách. Không dựa vào việc ẩn trường ở một form nếu API hoặc đường cập nhật khác vẫn cho phép sửa.

## 7. Ánh xạ nhóm ngoài vào group nội bộ

Group trong Keycloak giúp quản lý thành viên và có thể mang role mapping. Vì vậy, đưa một người vào group có thể gián tiếp cấp nhiều quyền.

Một thiết kế an toàn dùng bảng ánh xạ hữu hạn:

| External group ID được chấp nhận | Group đích trong Keycloak | Quyền dự kiến |
|---|---|---|
| `grp-instructors` | `/Learning/Instructors` | Quyền dành cho giảng viên theo role của group |
| `grp-catalog-editors` | `/Learning/CatalogEditors` | Client role biên tập danh mục được phê duyệt |
| Giá trị khác | Không tự tạo group/không cấp quyền | Không có quyền bổ sung từ quy tắc này |

Đường dẫn trong bảng là tên thiết kế minh họa. Khi triển khai, chọn đúng đối tượng group và kiểm soát thay đổi tên/đường dẫn theo cách mapper hỗ trợ.

### Không nhập mọi group thành mọi quyền

Tránh một quy tắc tổng quát như:

```text
Với mỗi giá trị groups từ IdP:
    tìm hoặc tạo group cùng tên trong Keycloak
    thêm người dùng vào group đó
```

Quy tắc này có thể tạo group không mong muốn, xung đột group sẵn có và vô tình đưa người dùng vào cấu trúc có quyền cao. Nếu nghiệp vụ cần provisioning group động, phải thiết kế namespace, quyền sở hữu, danh sách cho phép, giới hạn số lượng và quy tắc xóa riêng; đó là một chức năng quản trị vòng đời, không chỉ một phép đổi tên claim.

### Cách triển khai tùy khả năng phiên bản

Nếu phiên bản/provider có mapper claim/attribute-to-group phù hợp, tạo quy tắc rõ điều kiện và chọn group đích đã tồn tại. Nếu không có khả năng đó, dùng cơ chế provisioning hoặc phần mở rộng được hỗ trợ có kiểm soát, hoặc thiết kế quyền qua mapper role khi điều đó đáp ứng đúng nghiệp vụ.

Gán một role không đồng nghĩa đã tạo tư cách thành viên group. Nếu ứng dụng cần group để tổ chức dữ liệu, báo cáo hoặc điều khiển phạm vi, không được coi role là sự thay thế tương đương mà không đổi hợp đồng nghiệp vụ.

## 8. Đánh giá quyền hiệu lực, không chỉ quyền nhìn thấy trực tiếp

Group có thể nằm trong cây phân cấp và nhận các role mapping liên quan theo mô hình Keycloak. Role composite có thể chứa các role khác. Quyền mặc định cũng có thể được cấp ngoài mapper.

Do đó, việc kiểm tra “mapper chỉ gán một group” chưa chứng minh phạm vi quyền nhỏ.

Cần kiểm tra:

- Role trực tiếp của người dùng.
- Role từ group và cấu trúc phân cấp liên quan.
- Role kéo theo từ composite.
- Default role/default group khi tạo người dùng.
- Client role được phát hành theo scope và cấu hình client.
- Quyết định phân quyền cuối cùng của ứng dụng.

Đặc biệt hạn chế ánh xạ từ IdP ngoài vào các quyền quản trị realm hoặc quyền quản lý người dùng/client. Một role quản trị có thể xuất hiện gián tiếp trong group/composite; không chỉ chặn chuỗi tên `admin` rồi coi là đủ.

Ví dụ, group `/Learning/CatalogEditors` chỉ nên mang quyền biên tập danh mục đã được phê duyệt. Nếu về sau ai đó thêm một role quản trị vào group này, mapper cũ có thể mở rộng quyền cho toàn bộ người dùng được đồng bộ. Vì vậy, thay đổi group/role đích cũng cần đánh giá tác động như thay đổi mapper.

## 9. Thuộc tính thiếu, rỗng, một phần và không hợp lệ

Bốn trạng thái sau không tương đương:

| Trạng thái | Ví dụ | Rủi ro nếu xử lý sai |
|---|---|---|
| Không có claim | Token không chứa `external_groups` | Có thể do thiếu scope, thay đổi cấu hình hoặc không có dữ liệu |
| Danh sách rỗng | `external_groups: []` | Có thể là xác nhận không thuộc group nào nếu hợp đồng quy định |
| Danh sách một phần | IdP giới hạn số group hoặc dùng cơ chế truy vấn bổ sung | Có thể thu hồi nhầm hoặc cấp thiếu nếu coi là danh sách đầy đủ |
| Sai kiểu/không hợp lệ | `external_groups: "all-users,admins"` trong khi hợp đồng cần mảng | Có thể bị diễn giải thành quyền khác nếu tự tách chuỗi tùy ý |

Hợp đồng cần quy định khi nào tập group là đầy đủ và điều gì xảy ra khi không lấy được dữ liệu đầy đủ. Với quyền nhạy cảm, không cấp quyền mới chỉ vì không kiểm tra được dữ liệu. Việc giữ quyền cũ hay từ chối truy cập trong thời gian lỗi phải được quyết định rõ theo mức rủi ro, không để mapper mặc nhiên quyết định ngoài ý muốn.

Không đồng nhất “không thấy claim” với “người dùng vừa bị gỡ khỏi tất cả group” nếu nguồn không cam kết như vậy. Ngược lại, không giữ quyền quản trị mãi mãi chỉ vì mỗi lần lỗi đều được diễn giải là không cần cập nhật.

Cần có kiểm thử và giám sát để phát hiện thay đổi schema, scope hoặc giới hạn của provider trước khi chúng trở thành lỗi phân quyền diện rộng.

## 10. Thu hồi quyền và giới hạn của đồng bộ khi đăng nhập

Giả sử giảng viên bị gỡ khỏi `grp-catalog-editors` ở IdP lúc 10:00. Nếu mapper chỉ chạy khi broker login, việc thay đổi này có thể chưa tới Keycloak ngay. Token ứng dụng đã phát hành và phiên cục bộ cũng là các lớp riêng.

Chuỗi thời gian cần được hiểu:

```text
Thay đổi thành viên ở IdP
    -> lần broker login/đồng bộ phù hợp
    -> cập nhật role/group ở Keycloak theo mapper
    -> token hoặc dữ liệu quyền mới đến ứng dụng
    -> ứng dụng áp dụng quyết định phân quyền mới
```

Một lần refresh token tại Keycloak không tự bảo đảm IdP ngoài được hỏi lại. Việc user tiếp tục sử dụng phiên SSO cũng không tự bảo đảm mapper đã xử lý dữ liệu mới.

Nếu yêu cầu thu hồi nhanh, thiết kế bổ sung có thể gồm provisioning, sự kiện vòng đời, thao tác quản trị thu hồi quyền/phiên hoặc cơ chế kiểm tra quyền phù hợp. Lựa chọn phải dựa trên khả năng triển khai thực tế.

Token tự chứa đã phát hành có thể tiếp tục được resource server chấp nhận đến khi hết hạn nếu hệ thống chỉ kiểm chữ ký và thời gian. Cần thống nhất thời hạn token, cơ chế phiên và yêu cầu thu hồi với các ứng dụng, thay vì kỳ vọng một thay đổi group cập nhật tức thời mọi nơi.

## 11. Nhiều nguồn và vấn đề quyền sở hữu

Một người dùng Keycloak có thể được liên kết với nhiều IdP hoặc còn có dữ liệu do quản trị viên chỉnh. Nếu hai mapper cùng ghi vào một thuộc tính, kết quả có thể phụ thuộc lần đăng nhập gần nhất và chế độ đồng bộ.

Ví dụ:

```text
IdP doanh nghiệp A -> departmentCode = TRAINING
IdP đối tác B      -> departmentCode = PARTNER
```

Nếu không có chính sách ưu tiên, người dùng có thể thay đổi ngữ cảnh tổ chức chỉ bằng cách chọn đường đăng nhập khác.

Cách giảm xung đột:

- Chọn một nguồn có thẩm quyền cho mỗi thuộc tính quan trọng.
- Tách tên thuộc tính theo mục đích khi thật sự cần giữ nhiều nguồn.
- Không dùng một thuộc tính người dùng tự sửa làm nguồn cho role/group nhạy cảm.
- Thiết kế chính sách khi liên kết thêm hoặc gỡ một IdP.
- Kiểm thử tài khoản được tạo mới và tài khoản đã tồn tại rồi mới liên kết.

### Quyền sở hữu role/group không tự rõ ràng

Một role có thể được gán trực tiếp bởi quản trị viên, qua group hoặc bởi mapper. Không được mặc định mọi cơ chế gán đều có một dấu nguồn riêng mà mapper sẽ tôn trọng khi xóa.

Nếu cùng một role/group được cả mapper và quản trị viên quản lý, một chế độ cập nhật có thể xóa quyền được cấp cục bộ hoặc giữ quyền đáng lẽ phải thu hồi. Hành vi cụ thể phụ thuộc mapper và quan hệ role/group.

Nên tách phạm vi quản lý bằng các group/role trung gian rõ mục đích và có quy tắc cập nhật. Đồng thời kiểm thử các tình huống cấp quyền cục bộ rồi đăng nhập lại qua broker. Không dựa hoàn toàn vào tên như `managed-by-idp` nếu cơ chế thực tế không thực thi quyền sở hữu đó.

## 12. Ví dụ ánh xạ cho nền tảng học tập

Nền tảng có IdP doanh nghiệp `workforce`. Mục tiêu là cập nhật thông tin hiển thị và chỉ cấp một số quyền học tập được cho phép.

Hợp đồng thiết kế:

| Nguồn | Đích | Chính sách |
|---|---|---|
| `name` | Tên hiển thị theo mô hình hồ sơ | Nguồn doanh nghiệp quản lý; kiểm tra quyền sửa cục bộ |
| `department_code` | `departmentCode` | Chỉ chấp nhận mã đơn vị hợp lệ |
| `email` | Email người dùng | Chính sách email riêng, không tự gộp tài khoản |
| `email_verified` | Trạng thái xác minh theo cơ chế tin cậy của broker | Chỉ tin khi IdP và quy trình xác minh đáp ứng yêu cầu |
| `external_groups` chứa `grp-instructors` | `/Learning/Instructors` | Chỉ ánh xạ giá trị nằm trong danh sách cho phép |
| `external_groups` chứa `grp-catalog-editors` | `/Learning/CatalogEditors` | Group chỉ mang client role nghiệp vụ đã phê duyệt |
| Giá trị khác | Không có quyền bổ sung | Không tạo role/group tùy ý |

Bảng mô tả chính sách, không phải đảm bảo rằng mọi dòng đều dùng cùng một loại mapper tích hợp sẵn. Chọn loại mapper hoặc cơ chế provisioning phù hợp theo phiên bản.

Quy trình triển khai:

1. Tạo group/role đích và kiểm tra quyền hiệu lực.
2. Xác nhận claim thực tế với các tài khoản thử thuộc và không thuộc từng group.
3. Tạo mapper nhận thuộc tính, mapper role/group theo khả năng được hỗ trợ.
4. Chọn chế độ đồng bộ cho từng loại dữ liệu; tránh áp dụng một mặc định cho tất cả.
5. Kiểm tra đăng nhập lần đầu, đăng nhập lại và tài khoản đã tồn tại được liên kết.
6. Gỡ người dùng khỏi một external group, kiểm tra thời điểm quyền bị thu hồi theo thiết kế.
7. Kiểm tra client chỉ nhận claim cần thiết; không phát toàn bộ external group ID nếu không có nhu cầu.

Nếu một user có thêm `external_groups: ["realm-admin"]`, hệ thống không tự gán quyền quản trị. Chỉ các external group ID được khai báo mới có tác động.

## 13. Phát hành dữ liệu cho ứng dụng sau khi ánh xạ

Sau khi dữ liệu đã có trong Keycloak, rà soát client scope và protocol mapper. Không gửi tất cả user attribute, group và role cho mọi client.

Những câu hỏi cần trả lời:

- Client nào cần `departmentCode` và để làm gì?
- Có cần tên group hay chỉ cần quyền nghiệp vụ đã chuẩn hóa?
- Claim nằm ở ID token, access token, UserInfo hay SAML assertion theo cấu hình?
- Định dạng group có dùng đường dẫn đầy đủ không và ứng dụng có hiểu đúng không?
- Thuộc tính nhiều giá trị có giữ kiểu mảng hay bị chuyển thành chuỗi?
- Giá trị nào có thể liên quan dữ liệu cá nhân hoặc cơ cấu tổ chức?

Một ứng dụng cần role `catalog-editor` không nhất thiết cần nhận toàn bộ group của IdP doanh nghiệp. Chuẩn hóa quyền trong Keycloak giúp giảm phụ thuộc vào tên và cấu trúc riêng của nguồn ngoài.

Không dùng việc claim vắng mặt làm lý do bỏ kiểm tra quyền. Ứng dụng phải có hợp đồng rõ và mặc định từ chối nghiệp vụ khi thiếu bằng chứng quyền cần thiết.

## 14. Kiểm thử mapper theo vòng đời

### Dữ liệu và điều kiện

- Claim/attribute hợp lệ, thiếu, rỗng, sai kiểu và có nhiều giá trị.
- Giá trị có chữ hoa/chữ thường, khoảng trắng, dấu phân cách hoặc ký tự đặc biệt.
- Group ID tương tự nhưng không trùng chính xác với giá trị được phép.
- Dữ liệu nằm ở ID token/UserInfo hoặc SAML attribute khác với giả định.
- Tập group bị giới hạn hoặc cần lấy bổ sung theo cơ chế của IdP.

### Đồng bộ và liên kết

- Người dùng mới hoàn toàn, người dùng đã có ở Keycloak và người dùng được liên kết thêm IdP.
- Đăng nhập lần đầu và lần sau với từng chế độ đồng bộ.
- Đổi, xóa hoặc thêm claim ở nguồn rồi đăng nhập lại.
- Người dùng sửa thuộc tính cục bộ trước khi đăng nhập lại qua broker.
- Cùng tài khoản đăng nhập qua hai IdP có giá trị khác nhau.
- Gỡ liên kết IdP và kiểm tra những thuộc tính/quyền còn tồn tại theo chính sách.

### Quyền và thu hồi

- Group có role kế thừa/composite và role mặc định.
- Role/group được cấp cục bộ trùng với mục tiêu mapper.
- External group không được phép hoặc mang tên giống quyền quản trị.
- Người dùng bị gỡ khỏi group ở nguồn nhưng vẫn còn phiên và token cũ.
- Client nhận đúng kiểu dữ liệu và tập quyền sau ánh xạ.

Mỗi kết quả cần ghi phiên bản Keycloak, provider, loại mapper, chế độ đồng bộ, đầu vào và quyền hiệu lực. Việc mapper lưu thành công hoặc xuất hiện trong danh sách không phải bằng chứng rằng nó xử lý đúng vòng đời.

## 15. Vận hành và quản lý thay đổi

Mapper là cấu hình có tác động đến phân quyền. Theo dõi thay đổi ở cả hai phía: schema/scope/nhóm của IdP và mapper/group/role của Keycloak.

Trước khi sửa một quy tắc đang dùng:

1. Xác định người dùng và client có thể bị ảnh hưởng.
2. Thử trên môi trường phù hợp bằng dữ liệu thử đại diện.
3. So sánh thuộc tính và quyền hiệu lực trước/sau.
4. Xác định có cần cập nhật người dùng chưa đăng nhập lại hay không.
5. Chuẩn bị quay lại cấu hình và xử lý dữ liệu/quyền đã bị thay đổi.

Quay lại mapper cũ không nhất thiết tự hoàn tác mọi role/group đã gán hoặc đã xóa. Cần biết tác động dữ liệu và có quy trình khắc phục riêng.

Log nên chứa mã tương quan, provider alias và loại kết quả cần thiết, tránh ghi toàn bộ token/assertion hoặc danh sách group cá nhân vào log thông thường. Với lỗi hàng loạt, trước hết kiểm tra schema, scope và nguồn group có thay đổi không, thay vì tạm nới điều kiện mapper.

## 16. Những nguyên tắc cần nhớ

- Mapper từ IdP, user federation mapper và protocol mapper là ba cơ chế khác nhau.
- Claim có chữ ký hợp lệ chưa đủ làm căn cứ cấp quyền; nguồn phải có thẩm quyền với dữ liệu đó.
- Ánh xạ cần hợp đồng về kiểu, nguồn, chuẩn hóa, dữ liệu thiếu và quyền sửa.
- Dùng danh sách cho phép để chuyển group ngoài thành group/role nội bộ, tránh nhập mọi tên thành quyền.
- Chế độ đồng bộ không tạo đồng bộ thời gian thực và không có cùng hành vi xóa/giữ cho mọi loại mapper.
- Kiểm tra quyền hiệu lực từ group, role composite và mặc định, không chỉ kết quả gán trực tiếp.
- Thu hồi ở IdP, cập nhật Keycloak và vô hiệu quyền trong ứng dụng là các bước riêng.
- Khi nhiều nguồn cùng ghi dữ liệu, phải định nghĩa nguồn có thẩm quyền và phạm vi sở hữu rõ ràng.