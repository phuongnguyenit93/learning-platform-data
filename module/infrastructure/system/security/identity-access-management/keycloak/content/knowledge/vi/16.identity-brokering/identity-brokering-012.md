# Giữ ranh giới giữa danh tính ngoài và quyền nội bộ

## Mục tiêu và bối cảnh

Trong **Identity brokering**, Keycloak cho phép người dùng đăng nhập bằng một nhà cung cấp danh tính bên ngoài. Điều này tạo thuận lợi cho SSO, nhưng cũng tạo một câu hỏi quan trọng: tổ chức đang tin nhà cung cấp chứng minh người dùng là ai, hay đang giao cho nhà cung cấp quyền quyết định người đó được làm gì trong hệ thống?

Hai quyết định này cần được tách rõ. Một tài khoản được xác thực thành công không tự trở thành giảng viên, quản trị tenant hoặc quản trị realm. Một claim có chữ ký hợp lệ không tự có thẩm quyền cấp quyền quản trị. Ranh giới cần được thể hiện trong liên kết tài khoản, mapper, role/group, chính sách tenant và kiểm tra tại ứng dụng.

Bài học tập trung vào Keycloak và các giao thức OIDC/SAML trong một nền tảng quản lý danh tính tập trung, không gắn với ngôn ngữ hay framework ứng dụng cụ thể.

Sau bài học, người học có thể:

- Xác định phần trách nhiệm được ủy quyền cho IdP ngoài và phần vẫn thuộc hệ thống nội bộ.
- Thiết kế liên kết tài khoản không dựa đơn thuần trên email.
- Kiểm soát việc chuyển claim/group ngoài thành quyền nội bộ.
- Bảo vệ ranh giới tenant và tài khoản quản trị.
- Đánh giá thu hồi quyền, sự cố IdP và các tình huống kiểm thử cần thiết.

## 1. Tách xác thực, liên kết danh tính và phân quyền

```mermaid
flowchart LR
    I[IdP ngoài xác thực người dùng] --> V[Keycloak kiểm tra phản hồi]
    V --> L[Liên kết với tài khoản nội bộ]
    L --> E[Đánh giá điều kiện và quyền nội bộ]
    E --> T[Phát hành dữ liệu phù hợp cho client]
    T --> A[Ứng dụng kiểm tra quyền với tài nguyên]
```

Mỗi bước trả lời một câu hỏi khác nhau:

| Bước | Câu hỏi |
|---|---|
| Xác thực ngoài | IdP khẳng định chủ thể nào vừa xác thực, với mức đảm bảo nào? |
| Kiểm tra giao thức | Phản hồi có đúng nguồn, đúng client, còn hạn và gắn với giao dịch không? |
| Liên kết tài khoản | Chủ thể ngoài tương ứng với người dùng nội bộ nào? |
| Phân quyền nội bộ | Người dùng đó được cấp quyền gì theo chính sách của hệ thống? |
| Phân quyền tài nguyên | Với yêu cầu này, người dùng có được thao tác trên tài nguyên cụ thể không? |

Không bỏ qua bước liên kết hoặc phân quyền chỉ vì phản hồi đã có chữ ký. Chữ ký chứng minh bên ký đã phát hành dữ liệu theo cơ chế xác minh, không chứng minh hệ thống nội bộ đã đồng ý mọi quyền được đề cập trong dữ liệu đó.

## 2. Xác định hợp đồng tin cậy với từng IdP

Một IdP có thể được tin cậy cho một số phát biểu, nhưng không phải tất cả phát biểu.

Ví dụ:

| Phát biểu từ IdP | Có thể tin khi nào? | Có đủ để cấp quyền nội bộ không? |
|---|---|---|
| “Đây là chủ thể `sub` X của issuer Y” | Luồng OIDC được kiểm tra đúng và quan hệ tin cậy được phê duyệt | Chưa đủ; cần tài khoản và quyền tương ứng |
| “Email này đã được xác minh” | Quy trình xác minh của IdP đáp ứng yêu cầu và cấu hình tin cậy phù hợp | Không tự cấp role hoặc quyền tenant |
| “Người dùng thuộc group nhân viên” | Group do nguồn có thẩm quyền quản lý và dữ liệu đủ tin cậy | Chỉ có tác động theo quy tắc ánh xạ được phê duyệt |
| “Người dùng có role admin” | Phải hiểu role trong hệ thống nào và ai có quyền gán | Không được tự hiểu là admin của Keycloak hoặc nền tảng |
| “Giao dịch đã dùng MFA” | Có hợp đồng về yêu cầu/claim đảm bảo và cách kiểm tra | Chỉ là một điều kiện; không thay thế quyền nghiệp vụ |

Một trường có thể được ký nhưng vẫn do người dùng tự sửa ở IdP. Nếu người dùng có thể đặt `department = "IT"`, giá trị đó không phải bằng chứng thuộc đội quản trị.

Trước khi dùng dữ liệu làm căn cứ quyền, ghi rõ:

- Ai sở hữu và quản lý trường dữ liệu tại nguồn.
- Người dùng có thể tự sửa không.
- Định dạng, tính ổn định và phạm vi ý nghĩa của trường.
- Khi nào dữ liệu thay đổi tới Keycloak.
- Ai chịu trách nhiệm thu hồi và điều tra khi dữ liệu sai.

## 3. Liên kết danh tính bằng định danh ổn định

Một người có thể có nhiều email và đăng nhập qua nhiều IdP. Ngược lại, cùng một chuỗi email có thể được tái cấp cho một người khác theo thời gian.

Với OIDC, danh tính ngoài thường phải được hiểu trong ngữ cảnh `(issuer, sub)`. `sub` từ hai issuer khác nhau không tự là cùng một người. Với SAML, cần thỏa thuận entity IdP cùng NameID/thuộc tính định danh phù hợp; NameID dạng transient không phải một lựa chọn ổn định để lưu liên kết lâu dài nếu không có thiết kế bổ sung.

Keycloak có quan hệ danh tính liên kết với provider. Alias provider là một phần cấu hình nội bộ quan trọng nhưng không thay thế việc xác minh nguồn thực tế. Không trỏ một alias đang có người dùng liên kết sang một issuer khác rồi mặc định các liên kết cũ vẫn có cùng ý nghĩa.

### Email là dữ liệu liên hệ, không phải bằng chứng liên kết duy nhất

Các tình huống cần tránh:

```text
IdP gửi email trùng với tài khoản nội bộ.
Hệ thống tự liên kết mà không kiểm tra quyền kiểm soát tài khoản đó.
Người dùng ngoài nhận toàn bộ quyền của tài khoản nội bộ.
```

Ngay cả email được xác minh cũng không tự giải quyết mọi trường hợp: email doanh nghiệp có thể bị thu hồi rồi cấp lại, hoặc nguồn xác minh có chính sách khác với hệ thống nội bộ.

Khi liên kết với tài khoản đã có, cần dùng quy trình chứng minh phù hợp như xác thực lại tài khoản nội bộ hoặc một quy trình quản trị được phê duyệt. Luồng cụ thể phải theo khả năng và chính sách Keycloak đang triển khai.

Không cho một trường tự khai trong màn hình review profile thay đổi trực tiếp tài khoản đích, tenant hoặc trạng thái phê duyệt. Chỉnh thông tin hồ sơ và chứng minh quyền sở hữu tài khoản là hai thao tác khác nhau.

## 4. First login flow chỉ là một phần của vòng đời

First broker login flow quyết định những việc như tạo người dùng, kiểm tra hồ sơ và xử lý liên kết ở lần đầu phù hợp. Nó không tự trở thành cơ chế phân quyền liên tục cho mọi phiên.

Một thiết kế có thể cho phép:

```text
Xác thực thành công ở IdP
    -> tạo/liên kết người dùng nội bộ
    -> người dùng có thể vào khu vực onboarding
    -> chỉ được dùng chức năng nghiệp vụ sau khi có quyền được phê duyệt
```

Người dùng đã tồn tại và được bật trong realm không nhất thiết có quyền vào mọi ứng dụng. Có thể giữ tài khoản hoạt động cho việc quản lý hồ sơ trong khi chưa cấp quyền nghiệp vụ.

Cần kiểm tra default role và default group. Nếu mọi người dùng mới tự nhận một role mạnh, việc có thêm một bước phê duyệt trên giao diện có thể không có tác dụng đối với API phía sau.

Nếu dùng trạng thái phê duyệt nội bộ, trạng thái đó phải do thành phần có thẩm quyền quản lý. Không để người dùng sửa qua User Profile hoặc để mapper từ IdP ngoài ghi đè nếu IdP không được giao quyền phê duyệt.

## 5. Chuyển dữ liệu ngoài thành quyền theo danh sách cho phép

Một mapper nên chuyển những giá trị đã được chấp thuận thành một tập quyền nội bộ rõ ràng. Không nhận mọi tên role/group từ nguồn như tên quyền cục bộ.

| Giá trị ngoài được phép | Ý nghĩa trong hợp đồng | Tác động nội bộ có thể được phê duyệt |
|---|---|---|
| `grp-teaching-staff` | Thành viên đội giảng dạy của đối tác | Đủ điều kiện tham gia quy trình cấp quyền giảng viên |
| `grp-catalog-editors` | Nhóm được đối tác giao biên tập | Client role nghiệp vụ cụ thể, nếu chính sách cho phép ủy quyền trực tiếp |
| `admin` | Chưa có hợp đồng ý nghĩa | Không tự cấp quyền quản trị |
| Giá trị không biết | Không thuộc danh sách cho phép | Không tạo quyền/group mới |

Không dùng quy tắc kiểu:

```text
roles ngoài = ["x", "y"]
    -> tạo hoặc gán role nội bộ có cùng tên
```

Cách này biến quyền chỉnh role ở nguồn thành quyền tạo ý nghĩa phân quyền ở đích. Các hệ thống có thể dùng cùng tên `admin` cho phạm vi hoàn toàn khác nhau.

Nên ưu tiên external group ID ổn định thay cho tên hiển thị khi nguồn hỗ trợ. Một đổi tên group không nên vô tình cấp hoặc thu hồi quyền chỉ vì ứng dụng so khớp chuỗi dễ đọc.

### Ủy quyền phân quyền phải được gọi đúng tên

Nếu tổ chức quyết định rằng mọi thành viên group ngoài X được nhận client role Y ngay lập tức, tổ chức đã ủy quyền một phần quyết định phân quyền cho người quản lý group X. Đây có thể là lựa chọn hợp lệ, nhưng cần phê duyệt phạm vi, chủ sở hữu, kiểm toán và thời gian thu hồi.

Không mô tả lựa chọn đó như một phép sao chép dữ liệu vô hại. Quyền sửa group ở IdP lúc này có tác động trực tiếp tới hệ thống nội bộ.

## 6. Tách điều kiện đủ tư cách khỏi quyền đã được cấp

Một chính sách có thể cần cả tư cách từ nguồn ngoài và phê duyệt nội bộ:

```text
Được sửa khóa học khi:
    đủ điều kiện giảng viên từ nguồn được tin cậy
    VÀ đã được cấp quyền sửa tại nền tảng
    VÀ khóa học thuộc phạm vi được giao
    VÀ giao dịch đáp ứng mức xác thực cần thiết.
```

Đây là quy tắc quyết định quyền, không phải hành vi tự động chỉ vì tạo hai role.

Trong mô hình role thông thường, thêm nhiều role thường làm tăng quyền theo các quy tắc mà ứng dụng sử dụng. Một role composite có thể tập hợp nhiều quyền; nó không tự biến các role con thành điều kiện `AND` bắt buộc.

Nếu cần giao của nhiều điều kiện, ứng dụng hoặc cơ chế chính sách được chọn phải thực thi rõ biểu thức đó. Không đặt tên role `approved-and-eligible` rồi nghĩ tên gọi đã tạo ra cơ chế kiểm tra.

Có thể dùng các quyền/thuộc tính trung gian để lưu điều kiện, nhưng cần trả lời ai có quyền cấp từng điều kiện, chúng bị thu hồi thế nào và điểm nào kiểm tra kết hợp cuối cùng.

## 7. Giữ quyền quản trị trong một miền tin cậy chặt hơn

Quyền nghiệp vụ như xem khóa học khác với quyền quản trị Keycloak. Các quyền quản lý user, client, realm hoặc cấu hình IdP có thể thay đổi chính cơ chế xác thực và phân quyền.

Không ánh xạ role/group ngoài một cách tổng quát vào các quyền quản trị realm. Đặc biệt kiểm tra client role thuộc các chức năng quản trị và các role composite/group có thể kéo theo quyền đó.

Cần xem quyền hiệu lực từ nhiều nguồn:

- Role gán trực tiếp.
- Role nhận từ group và phân cấp group.
- Role kéo theo từ composite.
- Default role/default group của người dùng mới.
- Các mapper cố định áp dụng cho mọi người từ một IdP.

Một mapper chỉ gán một group vẫn có thể cấp quyền cao nếu group đó chứa role quản trị. Thay đổi role của group đích vì vậy cũng là thay đổi chính sách brokering.

### IdP bị chiếm quyền vẫn có thể giả danh người đã có quyền

Giữ quyền nội bộ không tự loại bỏ rủi ro từ IdP. Nếu một tài khoản quản trị nội bộ đã liên kết với IdP bị chiếm quyền, kẻ tấn công có thể giả danh chính người quản trị đó dù không được tự tạo role mới.

Với tài khoản đặc quyền, cần quan hệ tin cậy mạnh hơn: nguồn xác thực được phê duyệt, mức đảm bảo phù hợp, kiểm soát liên kết, xác thực bổ sung độc lập khi cần và đường quản trị khẩn cấp được bảo vệ. Yêu cầu xác thực lại tại chính IdP đang bị chiếm quyền không cung cấp một yếu tố độc lập.

Đường quản trị khẩn cấp cần có quyền hẹp theo mục đích, được bảo vệ và diễn tập; không dùng nó làm đường đăng nhập hằng ngày bỏ qua mọi chính sách.

## 8. Bảo vệ ranh giới tenant

Một người đăng nhập đúng không có nghĩa được phép vào mọi tenant. Claim `tenant`, miền email hoặc alias IdP có thể hỗ trợ xác định ngữ cảnh, nhưng cần một chính sách thành viên rõ ràng.

### Khi dùng nhiều realm

Realm tạo các phạm vi quản lý danh tính và cấu hình riêng. Ứng dụng/API phải kiểm tra issuer được phép và hiểu đúng danh tính trong ngữ cảnh đó. Không nhận token từ một realm khác chỉ vì token có cùng tên role hoặc cùng chuỗi `sub`.

Realm không có nghĩa là hạ tầng vật lý hoặc database tự động tách riêng. Cần bảo vệ cả quyền quản trị chung và cấu hình triển khai theo mức cô lập yêu cầu.

### Khi dùng một realm cho nhiều tenant

Cần mô hình thành viên và phạm vi tài nguyên. Một user attribute đơn `tenantId` có thể không đủ khi người dùng thuộc nhiều tổ chức hoặc chuyển ngữ cảnh.

Ứng dụng phải kiểm tra:

1. Người dùng có là thành viên được phép của tenant đang thao tác không?
2. Quyền được cấp có hiệu lực trong tenant đó không?
3. Tài nguyên được truy cập có thực sự thuộc tenant đó không?
4. Client/token/ngữ cảnh giao dịch có phù hợp chính sách không?

Không tin một `tenantId` được gửi từ form hoặc header của trình duyệt nếu không đối chiếu quyền thành viên. Ẩn danh sách tenant trên giao diện không ngăn người dùng sửa ID tài nguyên để thử truy cập chéo.

## 9. Mức xác thực ngoài không thay thế quyền nội bộ

MFA và quyền là hai chiều khác nhau. Người dùng có thể xác thực rất mạnh nhưng không có quyền xem khóa học. Một người có quyền quản trị cũng có thể đang dùng phiên không đủ mạnh cho thao tác nhạy cảm.

Nếu tin cậy thông tin mức đảm bảo từ IdP, cần hợp đồng về:

- Cách yêu cầu mức xác thực cần thiết.
- Claim/thuộc tính mô tả kết quả và ý nghĩa giá trị.
- Cách Keycloak kiểm tra, lưu và phát hành thông tin cho client khi cần.
- Hành vi khi IdP không đáp ứng yêu cầu hoặc không cung cấp dữ liệu.
- Thời gian kể từ lần xác thực phù hợp.

Không suy ra “IdP có hỗ trợ MFA” thành “giao dịch này đã dùng MFA”. Cũng cần xét đường đăng nhập khác: nếu người dùng có thể dùng mật khẩu cục bộ yếu để vào cùng tài khoản đặc quyền, chính sách chỉ kiểm tra MFA trên đường broker có thể bị bỏ qua.

Các client và chức năng nhạy cảm cần kiểm tra điều kiện thích hợp theo khả năng triển khai. Không giải quyết bằng việc gán một role vĩnh viễn `mfa-user` sau một lần người dùng từng dùng MFA rồi coi đó là bằng chứng giao dịch hiện tại.

## 10. Nguồn dữ liệu và quyền sở hữu nội bộ

Những trường ảnh hưởng đến quyền như trạng thái phê duyệt, tenant được giao hoặc hạn mức quản trị cần có nguồn có thẩm quyền. Không để nhiều IdP cùng ghi đè một trường mà không có chính sách ưu tiên.

Ví dụ nguy hiểm:

```text
IdP A được dùng để xác thực nhân viên.
IdP B là nhà cung cấp xã hội cho tài khoản cá nhân.
Cả hai đều được map claim "accountType" vào cùng thuộc tính nội bộ.
Ứng dụng cấp quyền theo giá trị accountType mới nhất.
```

Một tài khoản liên kết nhiều nguồn có thể thay đổi quyền bằng cách chọn đường đăng nhập tạo dữ liệu thuận lợi hơn.

Cách giảm rủi ro:

- Chọn nguồn riêng cho từng thuộc tính quan trọng.
- Tách dữ liệu nhận từ nguồn ngoài khỏi trạng thái phê duyệt nội bộ khi cần.
- Giới hạn quyền sửa thuộc tính qua User Profile, API và giao diện quản trị.
- Kiểm thử mapper ở từng chế độ đồng bộ.
- Xác định cách xử lý khi nguồn thiếu dữ liệu, sai kiểu hoặc chỉ trả một phần group.

Không coi một thuộc tính tên `trusted` là đáng tin nếu người dùng có thể sửa nó. Tính tin cậy đến từ nguồn và kiểm soát ghi, không đến từ tên trường.

## 11. Thu hồi và độ trễ phân quyền

Thay đổi quyền ở IdP không nhất thiết cập nhật ngay Keycloak. Mapper có thể chỉ chạy khi một broker login phù hợp diễn ra; token refresh hoặc việc tiếp tục phiên cục bộ có thể không hỏi lại IdP ngoài.

Chuỗi thu hồi có nhiều lớp:

```text
Nguồn ngoài thay đổi trạng thái
    -> dữ liệu/quyền nội bộ được cập nhật
    -> phiên hoặc token liên quan được xử lý
    -> ứng dụng nhận trạng thái mới
    -> yêu cầu mới bị từ chối theo chính sách.
```

Nếu một người nghỉ việc, không thể mặc định họ mất quyền ngay chỉ vì đã bị gỡ khỏi một group ngoài. Cần thống nhất thời gian thu hồi tối đa và cơ chế đáp ứng: provisioning/sự kiện phù hợp, thao tác quản trị, vô hiệu tài khoản/quyền hoặc các kiểm soát phiên theo kiến trúc.

JWT tự chứa đã phát hành có thể tiếp tục được chấp nhận tới khi hết hạn nếu resource server chỉ kiểm chữ ký và thời gian. Vì vậy, thời hạn token, kiểm tra trạng thái và yêu cầu thu hồi cần được thiết kế cùng nhau.

Không giữ quyền nhạy cảm vô thời hạn khi nguồn lỗi. Nhưng cũng không tùy ý diễn giải claim vắng mặt thành xác nhận gỡ mọi quyền nếu hợp đồng nguồn không bảo đảm điều đó. Quy tắc khi lỗi phải rõ ràng, có giám sát và phù hợp mức rủi ro.

## 12. Giới hạn claim phát hành cho client

Sau khi xử lý danh tính ngoài, Keycloak phát hành token/assertion theo mô hình nội bộ. Client nên nhận những dữ liệu cần thiết cho nghiệp vụ, không nhận nguyên toàn bộ phản hồi của IdP.

Rà soát client scope và protocol mapper để:

- Chỉ gửi role/group cần cho client đó.
- Không phát tán external group ID hoặc cơ cấu tổ chức khi không cần.
- Không sao chép một claim ngoài tên `roles` vào claim quyền nội bộ mà không có chính sách.
- Giữ kiểu dữ liệu rõ ràng và hợp đồng claim ổn định.
- Tránh để client tin một thuộc tính hiển thị như nguồn quyền.

Ứng dụng phải kiểm tra issuer, audience và token theo giao thức của mình. Không chấp nhận trực tiếp token của mọi IdP mà Keycloak biết, trừ khi ứng dụng được thiết kế có một quan hệ tin cậy riêng. Brokering có thể giúp tập trung quan hệ tin cậy tại Keycloak; không nên vô tình mở rộng lại ở từng ứng dụng.

## 13. Ví dụ thiết kế cho nền tảng học tập

Nền tảng cho giảng viên của đối tác đăng nhập qua IdP doanh nghiệp. Mục tiêu là dùng SSO nhưng giữ quyền xuất bản khóa học và quyền quản trị tenant trong nội bộ.

Thiết kế gồm:

1. **Danh tính:** Keycloak xác minh IdP đúng và liên kết chủ thể ngoài với user nội bộ bằng cơ chế ổn định.
2. **Tạo tài khoản:** đăng nhập lần đầu có thể tạo user đủ để vào onboarding, với default role tối thiểu.
3. **Điều kiện từ đối tác:** group ID `grp-teaching-staff` chỉ biểu thị đủ điều kiện tham gia quy trình giảng viên.
4. **Quyền nội bộ:** quản lý của nền tảng phê duyệt và gán phạm vi khóa học/tenant theo quy trình riêng.
5. **Điểm thực thi:** API xuất bản kiểm tra người dùng đã được phê duyệt, đủ điều kiện theo chính sách và khóa học thuộc phạm vi được giao.
6. **Quản trị:** không nhận `admin` từ IdP làm quyền quản trị realm; các tài khoản đặc quyền có chính sách xác thực riêng.
7. **Thu hồi:** hợp đồng xác định cách xử lý khi đối tác gỡ tư cách giảng viên và thời gian quyền nội bộ phải ngừng hiệu lực.
8. **Dữ liệu:** client chỉ nhận quyền và thuộc tính cần cho nghiệp vụ, không nhận toàn bộ group của đối tác.

Nếu sau này tổ chức muốn đối tác tự quyết định quyền biên tập cho một tập khóa học, việc ủy quyền phải được phê duyệt rõ phạm vi. Không chỉ thêm một mapper tổng quát rồi coi chính sách vẫn giữ nguyên.

### Tình huống tấn công cần chặn

IdP gửi một người dùng hợp lệ cùng dữ liệu:

```json
{
  "sub": "external-user-019",
  "email": "user@example.net",
  "roles": ["admin"],
  "tenant": "tenant-sensitive"
}
```

Hệ thống không tự cấp quyền từ hai trường `roles` và `tenant`. Chỉ những dữ liệu có hợp đồng và quy tắc được phê duyệt mới được dùng; ứng dụng vẫn kiểm tra tư cách thành viên và phạm vi tài nguyên nội bộ.

Tuy nhiên, nếu IdP đã bị chiếm quyền và giả danh được một `sub` hiện liên kết với tài khoản có đặc quyền, nguy cơ cao hơn. Kịch bản này cần kiểm soát riêng cho tài khoản đặc quyền và kế hoạch ứng phó quan hệ tin cậy bị xâm phạm.

## 14. Kiểm thử ranh giới tin cậy

| Tình huống | Kết quả mong muốn theo chính sách |
|---|---|
| Người dùng xác thực hợp lệ nhưng chưa được cấp quyền | Không sử dụng được chức năng nghiệp vụ chưa được phê duyệt |
| Claim ngoài chứa `admin` hoặc tên role quản trị | Không tự tạo/gán quyền ngoài danh sách cho phép |
| Email trùng tài khoản nội bộ đã có | Không liên kết chỉ dựa vào chuỗi email |
| Cùng `sub` từ issuer khác | Không tự được coi là cùng một danh tính |
| User sửa thuộc tính ảnh hưởng phê duyệt/tenant | Bị ngăn hoặc không có tác động quyền trái chính sách |
| Group đích có role composite mới | Tác động mở rộng quyền được phát hiện và đánh giá |
| Token đúng nhưng tài nguyên thuộc tenant khác | API từ chối truy cập chéo |
| Đăng nhập qua IdP thứ hai có dữ liệu khác | Không ghi đè nguồn có thẩm quyền ngoài chính sách |
| IdP không cung cấp bằng chứng MFA cần thiết | Không thực hiện thao tác yêu cầu mức đảm bảo đó |
| Gỡ tư cách ở IdP nhưng user còn phiên | Thu hồi theo thời gian và cơ chế đã cam kết |
| Client không cần thông tin tổ chức | Không nhận toàn bộ group/claim ngoài không cần thiết |
| Tái cấu hình alias sang IdP khác | Có quy trình đánh giá/migration, không âm thầm tái sử dụng liên kết |

Cần kiểm tra cả user mới, user đã tồn tại, user có nhiều IdP và user đặc quyền. Với mỗi trường hợp, xem quyền hiệu lực tại Keycloak và quyết định cuối tại API, không chỉ màn hình đăng nhập.

Đây là danh sách phục vụ kiểm thử triển khai. Các tên tùy chọn, khả năng mapper và hành vi mặc định phụ thuộc phiên bản Keycloak; kết quả phải được ghi theo cấu hình thực tế.

## 15. Vận hành và ứng phó khi IdP có sự cố

Theo dõi thay đổi ở cả hai miền: cấu hình issuer/khóa, mapper, group/role đích, liên kết tài khoản và chính sách nguồn ngoài. Một thay đổi group nội bộ có thể mở rộng quyền cho mọi user được mapper đưa vào group đó.

Dấu vết kiểm toán nên giúp trả lời:

- Người dùng ngoài nào được liên kết với tài khoản nội bộ nào.
- Quyền được cấp bởi quy tắc/nguồn quản lý nào.
- Ai thay đổi mapper hoặc quyền của group đích.
- Khi nào quyền được thu hồi và tại sao.
- Client nào nhận quyền và đã thực hiện thao tác nhạy cảm nào.

Không cần ghi toàn bộ token/assertion để có dấu vết này. Dùng định danh và mã tương quan phù hợp, giới hạn quyền xem cùng thời hạn lưu dữ liệu.

Khi nghi IdP bị chiếm quyền, việc tắt một đường đăng nhập có thể chặn giao dịch mới nhưng không tự vô hiệu hóa mọi phiên/token đã tồn tại. Cần đánh giá tài khoản liên quan, phiên, quyền đã cấp, các thay đổi cấu hình và khả năng giả danh người có đặc quyền.

Nếu có đường đăng nhập dự phòng, kiểm tra nó không trở thành cách bỏ qua chính sách. Việc duy trì khả năng vận hành và việc duy trì cùng mức đảm bảo cần được cân nhắc cùng nhau.

## 16. Những nguyên tắc cần nhớ

- Tin một IdP xác thực người dùng không đồng nghĩa giao cho IdP mọi quyền nội bộ.
- Danh tính ổn định, email, liên kết tài khoản và quyền là các khái niệm khác nhau.
- Mapper chỉ nên chuyển dữ liệu có thẩm quyền theo quy tắc được phê duyệt.
- Quyền nội bộ có thể cần nhiều điều kiện; gán nhiều role không tự tạo phép kiểm tra `AND`.
- Ranh giới tenant và tài nguyên phải được kiểm tra tại điểm thực thi nghiệp vụ.
- Tài khoản đặc quyền cần quan hệ tin cậy và mức đảm bảo chặt hơn, kể cả khi quyền được giữ trong nội bộ.
- Thu hồi ở nguồn, cập nhật Keycloak và chặn phiên/token cũ là những bước riêng.
- Mọi quyết định ủy quyền phân quyền cho nguồn ngoài cần rõ phạm vi, chủ sở hữu, kiểm toán và cách thu hồi.