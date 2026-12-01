# Realm theo môi trường, tổ chức hoặc miền tin cậy

## 1. Chọn realm là chọn một ranh giới danh tính

Khi triển khai Keycloak cho nhiều ứng dụng hoặc nhiều khách hàng, một câu hỏi thường xuất hiện rất sớm: nên dùng một realm chung hay tạo nhiều realm?

Không có quy tắc “mỗi ứng dụng một realm” hoặc “mỗi khách hàng một realm” phù hợp mọi hệ thống. Realm là một phạm vi quản lý danh tính và phát hành kết quả xác thực. Quyết định tách realm ảnh hưởng trực tiếp đến người dùng, client, chính sách đăng nhập, phiên SSO, issuer, khóa ký và quyền quản trị.

Ba cách phân chia thường gặp là:

- Theo **môi trường**: phát triển, kiểm thử, vận hành.
- Theo **tổ chức**: doanh nghiệp, trường học, đơn vị hoặc khách hàng thuê dịch vụ.
- Theo **miền tin cậy**: các nhóm hệ thống có chung cơ quan quản lý danh tính và điều kiện tin cậy được chấp nhận.

Ba trục này có thể giao nhau nhưng không đồng nghĩa. Một tổ chức có thể có nhiều môi trường và nhiều miền tin cậy. Nhiều tổ chức cũng có thể chấp nhận cùng một nền tảng danh tính, chính sách và phiên SSO trong một realm.

Bài học dùng ví dụ một nền tảng học tập phục vụ nhân viên nội bộ, người học công cộng và các trường đối tác. Mục tiêu là chọn ranh giới realm có thể giải thích bằng yêu cầu bảo mật và vận hành, thay vì chỉ dựa vào sơ đồ tổ chức hoặc tên ứng dụng.

## 2. Realm tách những gì và không tách những gì?

Trong một triển khai thông thường, realm có phạm vi riêng cho các đối tượng quan trọng:

| Thành phần | Ý nghĩa của phạm vi realm |
|---|---|
| Người dùng | Tài khoản và dữ liệu danh tính được quản lý trong realm tương ứng |
| Client | Mỗi realm có các client và cấu hình giao thức riêng |
| Role và group | Tên và phép gán có ý nghĩa trong phạm vi cấu hình của realm/client |
| Chính sách xác thực | Authentication flow, credential policy và các điều kiện được áp dụng theo khả năng cấu hình |
| Phiên | Phiên người dùng và quan hệ với client thuộc realm đó |
| Issuer | Client/API nhận diện nguồn phát hành theo realm và URL công bố |
| Khóa và cấu hình phát hành | Quản lý trong phạm vi realm theo cơ chế triển khai |
| Quản trị | Có thể phân quyền quản trị realm theo mô hình được hỗ trợ |

Tuy nhiên, hai realm trên cùng một cụm vẫn có thể dùng chung:

- Tiến trình hoặc nhóm node Keycloak.
- Database vật lý, hạ tầng lưu trữ và backup.
- Reverse proxy, hostname công bố hoặc tuyến mạng.
- Nguồn tài nguyên CPU, bộ nhớ và kết nối.
- Quyền quản trị hạ tầng có thể tác động đến nhiều realm.
- Quy trình nâng cấp và lịch bảo trì của cùng một nền tảng.

Vì vậy, realm tạo ranh giới logic quan trọng nhưng không phải một máy chủ, database hay vùng lỗi vật lý độc lập. Một sự cố quá tải, lỗi triển khai hoặc quyền quản trị nền tảng bị chiếm có thể ảnh hưởng nhiều realm cùng lúc.

Nếu yêu cầu là cách ly hạ tầng, tách lịch nâng cấp hoặc giới hạn quyền của đội vận hành nền tảng, cần đánh giá các deployment/cụm riêng. Tạo thêm realm không tự đáp ứng các yêu cầu đó.

## 3. Nhìn riêng ba trục phân chia

| Trục | Câu hỏi chính | Ví dụ |
|---|---|---|
| Môi trường | Đây có phải cùng vòng đời triển khai và cùng mức bảo vệ dữ liệu không? | `dev`, `test`, `prod` |
| Tổ chức | Ai sở hữu người dùng, cấu hình và quy trình nghiệp vụ? | Trường A, trường B, công ty nội bộ |
| Miền tin cậy | Ai được quyền phát hành danh tính và chính sách nào được chấp nhận? | Nhân viên đặc quyền, người học công cộng, đối tác bên ngoài |

Một tên như `school-a-prod` kết hợp tổ chức và môi trường. Nó vẫn chưa trả lời tổ chức đó có cần realm riêng hay không, hay có cần deployment riêng vì quyền quản trị và yêu cầu bảo vệ dữ liệu.

Ngược lại, một realm `public-learners` có thể phục vụ nhiều tổ chức nếu việc phân quyền tenant và quản lý thành viên được thiết kế đúng. Việc có nhiều tổ chức không tự buộc phải tách mọi tài khoản thành các realm riêng.

Nên ghi lại quyết định theo các câu hỏi cụ thể:

```text
Ai tạo và khóa tài khoản?
Ai kiểm soát phương thức đăng nhập và MFA?
Ai được quản trị client và redirect URI?
Ứng dụng/API tin issuer nào và audience nào?
Người dùng có cần một phiên SSO chung không?
Dữ liệu và lịch vận hành cần cách ly đến mức nào?
```

## 4. Phân chia theo môi trường

### 4.1. Vì sao môi trường cần được tách?

Môi trường phát triển có thể cho phép tài khoản giả, URL local, thử authentication flow và bật log chi tiết. Môi trường vận hành xử lý người dùng thật, khóa thật và các tích hợp đang được ứng dụng tin cậy.

Nếu dùng chung realm, một thay đổi tưởng dành cho kiểm thử có thể ảnh hưởng trực tiếp người dùng thật. Ví dụ:

- Thêm redirect URI local vào client đang dùng trong vận hành.
- Đổi flow xác thực làm người dùng bỏ qua hoặc không hoàn thành được MFA.
- Gán role thử nghiệm cho tài khoản thật.
- Gửi email khôi phục từ môi trường sai.
- Dùng nhầm secret hoặc nhà cung cấp danh tính của vận hành.

Tách realm là một lớp bảo vệ để tránh trộn dữ liệu và cấu hình danh tính. Khi mức ảnh hưởng lớn, môi trường vận hành còn cần deployment và quyền truy cập riêng.

### 4.2. Hai mức tách cần phân biệt

| Mô hình | Ưu điểm | Giới hạn |
|---|---|---|
| Các realm môi trường trong cùng deployment | Tiết kiệm tài nguyên, tiện cho lab hoặc hệ thống nhỏ có kiểm soát | Vẫn chung hạ tầng, nâng cấp và một phần quyền nền tảng |
| Deployment riêng cho từng môi trường | Tách quyền, dữ liệu, tài nguyên và vòng đời rõ hơn | Tốn thêm chi phí triển khai và vận hành |

Ví dụ tên realm nếu cần thể hiện môi trường:

```text
learning-dev
learning-test
learning-prod
```

Nếu deployment đã tách hoàn toàn và hostname chỉ rõ môi trường, có thể giữ cùng tên realm `learning` ở mỗi nơi:

```text
https://sso-dev.example.vn/realms/learning
https://sso-test.example.vn/realms/learning
https://sso.example.vn/realms/learning
```

Dù tên realm giống nhau, các issuer trên vẫn khác. Ứng dụng và API vận hành phải chỉ tin các issuer đã được phê duyệt cho vận hành, không chấp nhận token kiểm thử chỉ vì realm có cùng tên.

### 4.3. Tách cả các đầu vào nhạy cảm

Tách môi trường cần đi cùng:

- Tài khoản quản trị và quyền truy cập phù hợp từng môi trường.
- Database, secret kết nối và khóa ký có vòng đời riêng.
- Client secret và redirect URI riêng.
- Cấu hình email tránh gửi nhầm đến người dùng thật.
- Tích hợp directory/IdP đúng phạm vi được phép.
- Chính sách backup, log và dữ liệu cá nhân phù hợp.

Sao chép nguyên dữ liệu người dùng và credential từ vận hành sang lab không trở nên an toàn chỉ vì đã đổi tên realm.

## 5. Phân chia theo tổ chức

### 5.1. Khi nhiều tổ chức có thể dùng chung realm

Một nền tảng học tập phục vụ nhiều trường có thể có những yêu cầu chung:

- Người học dùng một tài khoản để tham gia nhiều trường/khóa học.
- Nền tảng là đơn vị quản lý danh tính chính.
- Chính sách xác thực và bảo vệ tài khoản tương thích.
- Các ứng dụng cần SSO chung.
- Việc phân quyền dữ liệu tenant được thực hiện nhất quán tại ứng dụng và API.

Trong trường hợp này, một realm chung cùng mô hình thành viên tổ chức/tenant có thể phù hợp. Tùy phiên bản và thiết kế, có thể sử dụng chức năng tổ chức được Keycloak hỗ trợ, group, thuộc tính hoặc mô hình quan hệ ở hệ thống nghiệp vụ.

Không xem các lựa chọn đó là tương đương hoàn toàn. Một group có thể dùng để gán role nhưng không tự cung cấp toàn bộ vòng đời thành viên, lời mời, quản trị tenant và các ràng buộc nghiệp vụ của một tổ chức. Nếu dùng tính năng Organizations, phải xác nhận phạm vi hỗ trợ của đúng phiên bản, không chỉ dựa vào tên tính năng.

### 5.2. Khi tổ chức có thể cần realm riêng

Realm riêng đáng cân nhắc khi tổ chức cần một phạm vi quản lý danh tính độc lập, chẳng hạn:

- Có cơ quan quản trị riêng và yêu cầu không sửa cấu hình của tổ chức khác.
- Có tập người dùng, IdP hoặc directory riêng với vòng đời độc lập.
- Có chính sách credential hoặc cấu hình realm không tương thích với mô hình dùng chung được hỗ trợ.
- Có yêu cầu issuer, khóa phát hành hoặc phạm vi SSO riêng.
- Cần xuất/chuyển cấu hình và vòng đời tenant theo ranh giới rõ ràng.

Không phải mọi khác biệt đều buộc tạo realm. Một số yêu cầu có thể giải quyết bằng client, flow hoặc điều kiện xác thực được hỗ trợ. Cần kiểm tra khả năng cấu hình thực tế trước khi kết luận phải tách, đồng thời tránh ép một realm chung phải dựa vào các quy ước mong manh.

### 5.3. Tổ chức không đồng nghĩa một loại người dùng

Một người có thể vừa là giảng viên trường A vừa là học viên trường B. Nếu mỗi trường là một realm, người đó có thể có hai tài khoản hoặc hai biểu diễn danh tính riêng. Việc dùng cùng email không tự liên kết chúng.

Nếu dùng một realm chung, hệ thống có thể giữ một danh tính và nhiều quan hệ thành viên. Đổi lại, API phải kiểm tra tổ chức đang thao tác và vai trò trong đúng tổ chức, thay vì chỉ thấy role `teacher` rồi cho phép truy cập mọi trường.

Quyết định realm cần tính đến hành trình của người dùng có nhiều vai trò tổ chức, không chỉ sự thuận tiện của việc tạo tenant mới.

## 6. Phân chia theo miền tin cậy

Một miền tin cậy xác định ai có thẩm quyền đưa ra các khẳng định danh tính, chính sách nào được áp dụng và những bên nào chấp nhận các khẳng định đó theo điều kiện đã định.

Ví dụ, nền tảng có ba nhóm:

| Nhóm | Đặc điểm tin cậy |
|---|---|
| Nhân viên vận hành | Tài khoản do doanh nghiệp cấp, quy trình thu hồi chặt và yêu cầu xác thực mạnh |
| Người học công cộng | Có thể tự đăng ký, nhiều nguồn danh tính và cơ chế khôi phục khác |
| Đối tác quản lý khóa học | Danh tính có thể do đối tác cấp, quyền và độ tin cậy được giới hạn theo hợp đồng |

Các nhóm này không nhất thiết phải có đúng ba realm. Nhưng nếu cùng một issuer làm ứng dụng khó phân biệt mức tin cậy, quyền quản trị hoặc chính sách đã thực hiện, đó là dấu hiệu cần thiết kế lại ranh giới hoặc điều kiện chấp nhận.

### 6.1. Chia realm không thay thế kiểm tra token

Một API không nên chấp nhận mọi token của một realm chỉ vì chữ ký hợp lệ. Nó vẫn cần kiểm tra issuer, audience, thời gian và quyền truy cập tài nguyên.

Tương tự, client thuộc cùng realm không có nghĩa tự động được quyền gọi mọi API của realm. Cấu hình audience, scope, role mapping và chính sách tài nguyên vẫn quyết định cách sử dụng token.

Realm giúp xác định nguồn phát hành và phạm vi quản trị; nó không thay thế mô hình phân quyền ở từng hệ thống nhận.

### 6.2. Ranh giới quản trị là một phần của tin cậy

Một quản trị viên có quyền sửa client, flow hoặc liên kết danh tính có thể thay đổi cách người dùng được xác thực hoặc nơi kết quả được trả về. Vì vậy, quyền quản trị cấu hình danh tính có tác động bảo mật cao.

Nếu hai tổ chức không chấp nhận cùng một cơ quan có thể thay đổi chính sách danh tính của họ, cần xem xét cả realm riêng và mô hình quản trị nền tảng. Quản trị viên hạ tầng có quyền đủ lớn trên cùng deployment/database vẫn có thể ảnh hưởng nhiều realm.

Tách realm có ích cho phân quyền logic. Tách deployment có thể cần thiết khi quyền của đội vận hành hoặc sự cố nền tảng cũng phải được cách ly.

## 7. So sánh các mô hình chính

| Mô hình | Danh tính và SSO | Quản trị/chính sách | Chi phí và rủi ro chính |
|---|---|---|---|
| Một realm, nhiều client | Thuận lợi cho danh tính và SSO chung | Chia theo client và các khả năng quản trị hỗ trợ | Phải kiểm soát token, quyền và cấu hình dùng chung |
| Một realm, nhiều tổ chức/tenant | Có thể có một danh tính tham gia nhiều tổ chức | Cần mô hình thành viên và phân quyền tenant chặt | Sai kiểm tra tenant có thể gây truy cập chéo |
| Realm riêng cho từng tổ chức hoặc miền tin cậy | Tài khoản và phiên có phạm vi riêng | Dễ có issuer và cấu hình độc lập hơn | Nhiều cấu hình, tích hợp và vòng đời tài khoản hơn |
| Deployment riêng theo yêu cầu cách ly | Có thể kết hợp một hoặc nhiều realm ở mỗi nơi | Tách nền tảng và lịch vận hành rõ hơn | Tăng chi phí hạ tầng và năng lực vận hành cần có |

Không nên đặt một ngưỡng số lượng tổ chức cố định rồi suy ra mô hình đúng. Mười tổ chức với yêu cầu quản trị rất khác nhau có thể phức tạp hơn hàng trăm tổ chức chấp nhận cùng một mô hình danh tính.

## 8. Một quy trình lựa chọn thực tế

Có thể đi qua các câu hỏi theo thứ tự:

1. **Có phải môi trường vận hành khác nhau không?** Tách dữ liệu và quyền môi trường trước; đánh giá deployment riêng cho mức cách ly cần thiết.
2. **Các đối tượng có chấp nhận cùng cơ quan quản lý danh tính không?** Nếu không, cần ranh giới mạnh hơn hoặc cơ chế liên kết có điều kiện rõ ràng.
3. **Có cần chính sách realm độc lập mà cấu hình dùng chung không đáp ứng được không?** Nếu có, realm riêng là một ứng viên.
4. **Người dùng có cần danh tính và SSO chung không?** Nếu có, tính chi phí của việc tách tài khoản và phiên.
5. **Có thể kiểm soát tenant tại mọi tài nguyên không?** Nếu dùng realm chung, đây là yêu cầu bắt buộc của kiến trúc đa tenant.
6. **Đội vận hành có quản lý được số realm dự kiến không?** Xét provisioning, cập nhật, giám sát và offboarding.
7. **Có cần cách ly tài nguyên, database hoặc lịch nâng cấp không?** Nếu có, giải quyết ở lớp deployment phù hợp.

Một quyết định nên ghi cả lý do chọn và điều kiện cần đánh giá lại. Ví dụ: “Dùng một realm cho người học vì có danh tính đa tổ chức; chuyển một khách hàng sang phạm vi riêng khi họ yêu cầu issuer và quản trị độc lập không thể đáp ứng bằng mô hình chung”.

## 9. Ví dụ: một realm chung cho nhiều trường

Giả sử trường A và B chấp nhận nền tảng quản lý tài khoản, có cùng chính sách xác thực và cho phép một giảng viên tham gia cả hai trường.

Thiết kế có thể là:

```text
Realm: learning
Clients: learner-web, teacher-web, course-api
Danh tính: một tài khoản cho mỗi người trong phạm vi nền tảng
Quan hệ thành viên: người dùng ↔ trường ↔ vai trò
Dữ liệu nghiệp vụ: mọi khóa học thuộc một tenant cụ thể
```

Khi giảng viên gọi API sửa khóa học, kiểm tra quyền có dạng khái niệm:

```text
Token hợp lệ cho course-api
AND người dùng còn quyền tham gia tenant được yêu cầu
AND người dùng có quyền sửa khóa học trong tenant đó
AND khóa học thực sự thuộc tenant đó
```

Không thay thế các điều kiện bằng:

```text
Token có role teacher → cho phép sửa mọi khóa học
```

Tenant ID trong URL hoặc header chỉ cho biết đối tượng đang được yêu cầu, không tự chứng minh người dùng là thành viên. Nếu thông tin tenant được đưa vào claim, vẫn cần xác định cách claim được tạo, độ mới và cách đối chiếu với tài nguyên.

Mô hình này giảm việc người dùng phải chuyển tài khoản khi tham gia nhiều trường. Đổi lại, phân quyền tenant phải nhất quán ở mọi API, tác vụ nền và chức năng quản trị nghiệp vụ.

## 10. Ví dụ: realm riêng cho các đối tác độc lập

Giả sử đối tác A và B quản trị người dùng riêng, dùng IdP khác nhau và yêu cầu issuer độc lập.

```text
Realm: partner-a
Issuer: https://sso.example.vn/realms/partner-a

Realm: partner-b
Issuer: https://sso.example.vn/realms/partner-b
```

Ứng dụng phục vụ cả hai cần một ánh xạ tin cậy do máy chủ quản lý. Ví dụ khái niệm:

```yaml
tenants:
  partner-a:
    issuer: https://sso.example.vn/realms/partner-a
    clientId: learning-web-a
    redirectUri: https://learn.example.vn/auth/callback/a
    apiAudience: course-api-a
  partner-b:
    issuer: https://sso.example.vn/realms/partner-b
    clientId: learning-web-b
    redirectUri: https://learn.example.vn/auth/callback/b
    apiAudience: course-api-b
```

Đây là dữ liệu thiết kế minh họa, không phải schema cấu hình bắt buộc của Keycloak hoặc của một framework.

Khi bắt đầu đăng nhập, ứng dụng xác định tenant hợp lệ rồi lưu issuer/client/redirect URI dự kiến trong giao dịch. Khi nhận callback, nó đối chiếu với giao dịch đó, không dùng một tham số tenant tùy ý để chọn nơi đổi code.

API có thể hỗ trợ nhiều issuer, nhưng danh sách phải được kiểm soát. Có thể đọc `iss` chưa xác minh để tra trong một bảng đã biết; không được vì token tự khai một issuer mà tự động tải metadata/khóa từ URL bất kỳ rồi tin nguồn đó.

Realm riêng giúp xác định ranh giới phát hành. API vẫn phải ràng buộc danh tính với tenant của tài nguyên, không coi mọi token từ một danh sách realm đều có quyền ngang nhau.

## 11. Danh tính ổn định khi có nhiều realm

Trong OIDC, một cách nhận diện thực thể phù hợp là xét cặp:

```text
(issuer, subject)
```

Hai token có cùng giá trị `sub` nhưng issuer khác không mặc định đại diện cùng người. Tương tự, hai tài khoản cùng email ở hai realm không tự trở thành một danh tính nội bộ duy nhất.

Nếu nền tảng muốn một người liên kết nhiều danh tính, cần một quy trình liên kết có kiểm chứng. Email có thể thay đổi, có thể bị tái cấp hoặc chưa được xác minh theo cùng tiêu chuẩn; không dùng nó như bằng chứng duy nhất để tự động hợp nhất quyền.

Một mô hình dữ liệu khái niệm:

```text
InternalPerson
  ├── ExternalIdentity(issuer A, subject A)
  └── ExternalIdentity(issuer B, subject B)
```

Liên kết đó cần quyền và bằng chứng phù hợp. Nó cũng cần xử lý khi một tài khoản bên ngoài bị khóa hoặc một tổ chức chấm dứt hợp tác. Không để việc liên kết vô tình giữ quyền của một tenant sau khi quan hệ thành viên đã kết thúc.

## 12. SSO và liên kết danh tính giữa các realm

SSO trong cùng realm và liên kết giữa các realm là hai vấn đề khác nhau.

Trong cùng realm, nhiều client có thể dựa trên một phiên người dùng nếu yêu cầu xác thực và chính sách cho phép. Khi tách realm, phiên của realm A không tự trở thành phiên của realm B.

Có thể cấu hình identity brokering hoặc dùng một IdP chung:

```text
Ứng dụng A → Realm A → IdP chung
Ứng dụng B → Realm B → IdP chung
```

Người dùng có thể được IdP chung nhận ra và không phải nhập lại mật khẩu. Tuy nhiên, các realm vẫn có quan hệ tài khoản, phiên, claim mapping và chính sách riêng. Đó không phải một phiên duy nhất tồn tại mặc định trên mọi realm.

Các câu hỏi cần giải quyết khi liên kết gồm:

- Danh tính từ IdP được ánh xạ vào người dùng nào?
- Có yêu cầu xác minh hoặc liên kết tài khoản hiện hữu không?
- MFA ở phía trên có được chấp nhận cho yêu cầu của realm phía dưới không?
- Khi người dùng bị khóa ở nguồn, phiên và token hiện tại được xử lý ra sao?
- Logout có được truyền qua những thành phần nào và có giới hạn gì?

Không dùng liên kết IdP để giả định mọi realm đã có cùng mức tin cậy hoặc mọi thao tác logout đều thu hồi token ngay ở mọi API.

## 13. Số lượng realm và khả năng vận hành

Nếu có `E` môi trường và mỗi môi trường cần `P` phân vùng danh tính, số realm nghiệp vụ có thể xấp xỉ:

```text
R = E × P
```

Ví dụ ba môi trường và bốn phân vùng trong mỗi môi trường tạo ra mười hai realm nghiệp vụ trong toàn hệ thống, chưa tính các realm quản trị hoặc ngoại lệ. Công thức chỉ dùng để ước lượng cấu hình phải quản lý, không phải chỉ tiêu thiết kế.

Mỗi realm có thể kéo theo:

- Client, scope, mapper, role và group.
- Authentication flow, MFA và required action.
- IdP, directory và cấu hình email.
- Khóa, chính sách token và phiên.
- Tài khoản quản trị và phân quyền.
- Dashboard, cảnh báo, audit và quy trình hỗ trợ.
- Quy trình tạo mới, cập nhật, kiểm tra và loại bỏ.

Nếu nhân bản realm bằng thao tác thủ công, cấu hình có thể lệch dần. Một realm nhận cập nhật bảo mật/chính sách, realm khác vẫn giữ cấu hình cũ. Tự động hóa cần có mẫu, quản lý phiên bản và kiểm chứng theo từng realm; không chỉ chạy một lệnh tạo rồi bỏ quên vòng đời còn lại.

Nhiều realm cũng không tự bảo đảm chống quá tải chéo. Nếu cùng dùng một nền tảng, cần giới hạn, giám sát và thiết kế tài nguyên phù hợp. Đánh giá năng lực bằng tải và hành trình thực tế, không suy ra từ số realm đơn thuần.

## 14. Quản trị và vòng đời tenant

Một quy trình onboarding tenant nên xác định:

```text
Tên/định danh tenant ổn định
Mô hình realm chung hay riêng
Người sở hữu và người được quản trị
Nguồn danh tính, chính sách xác thực và mức tin cậy
Client, redirect URI và audience cần tạo
Email, khóa và các bí mật cần cấp riêng
Kiểm chứng đăng nhập, quyền và cách ly tenant
Cách giám sát, hỗ trợ và offboarding
```

Với realm chung, offboarding có thể liên quan đến việc xóa quan hệ thành viên nhưng giữ danh tính của người vẫn tham gia tổ chức khác. Xóa cả tài khoản có thể làm mất quyền hợp lệ ở các tenant còn lại.

Với realm riêng, việc loại bỏ realm có phạm vi rõ hơn nhưng vẫn cần xem dữ liệu nghiệp vụ, audit, thời hạn lưu giữ, token đã phát hành và tích hợp đang tin issuer đó. Xóa realm không tự xóa mọi dữ liệu ở ứng dụng bên ngoài.

Realm `master` nên phục vụ mục đích quản trị theo thiết kế của nền tảng, không trở thành nơi gom toàn bộ người dùng nghiệp vụ chỉ vì quản trị viên đã đăng nhập ở đó. Cần kiểm tra realm đang được chọn trước khi tạo user, client hoặc thay chính sách.

## 15. Bài thực hành so sánh hai realm

Trong môi trường lab riêng, có thể tạo hai realm:

```text
school-a-lab
school-b-lab
```

Ở mỗi realm, tạo một user có username `learner01` và đặt credential lab riêng. Không dùng tài khoản hoặc mật khẩu vận hành.

Thực hiện:

1. Mở discovery của mỗi realm và so sánh `issuer`.
2. Đăng nhập Account Console của realm A bằng tài khoản của A.
3. Mở Account Console của realm B trong cùng profile trình duyệt.
4. Quan sát việc B vẫn cần một kết quả xác thực phù hợp khi chưa có phiên/liên kết tự động của B.
5. Xem các bản ghi user và session trong đúng realm.
6. Tạo role cùng tên ở hai realm và nhận biết chúng là các đối tượng thuộc hai phạm vi khác nhau.

Nếu realm B đã có phiên từ trước hoặc có IdP tự động, kết quả giao diện có thể khác. Ghi rõ điều kiện đó thay vì kết luận hai realm tự chia sẻ user/session.

Bài thử giúp thấy cùng username và cùng máy chủ không làm hai realm trở thành một miền danh tính. Nó chưa kiểm chứng toàn bộ khả năng cách ly dữ liệu ở API; phần đó cần các yêu cầu truy cập tài nguyên thực tế.

## 16. Tách hoặc hợp nhất realm sau khi hệ thống đã chạy

Thay ranh giới realm sau khi có người dùng và ứng dụng thường là một dự án tích hợp, không chỉ một thao tác đổi tên.

Những phần cần đánh giá gồm:

| Thành phần | Tác động có thể có |
|---|---|
| Issuer và endpoint | Ứng dụng/API phải cập nhật nguồn tin cậy đúng phạm vi |
| Định danh người dùng | Cần ánh xạ danh tính cũ và mới; không tự ghép theo email |
| Client | Redirect URI, secret, scope và audience cần cấu hình tương ứng |
| Phiên và token | Phiên đang có và token cũ không tự chuyển sang ranh giới mới |
| Role/group | Cần chuyển quyền với ý nghĩa tương đương, tránh mở rộng ngoài dự kiến |
| IdP/directory | Cần kiểm tra mapping, liên kết và vòng đời tài khoản |
| Dữ liệu nghiệp vụ | Các khóa tham chiếu danh tính phải được xử lý nhất quán |
| Audit | Cần giữ khả năng hiểu các sự kiện trước và sau chuyển đổi |

Dù một quy trình import có giữ lại được một số ID, việc issuer thay đổi vẫn làm cặp định danh OIDC thay đổi. Ngược lại, đổi tên realm trong cùng hệ thống cũng có thể tác động URL/issuer và mọi tích hợp phụ thuộc; không đánh giá chỉ theo việc user ID trong database còn giống hay không.

Kế hoạch chuyển đổi nên có môi trường thử, ánh xạ tài khoản, thời gian chuyển tiếp, kiểm tra quyền và cách xử lý token cũ. Nếu tạm chấp nhận cả issuer cũ và mới, phạm vi đó phải được kiểm soát và có điểm kết thúc, tránh giữ lại vô thời hạn một nguồn danh tính đã bỏ.

## 17. Ghi lại quyết định bằng một mô hình có thể kiểm chứng

Một mô tả kiến trúc ngắn nhưng hữu ích nên trả lời:

```text
Chúng ta tách những môi trường nào ở lớp deployment?
Trong mỗi môi trường có những realm nghiệp vụ nào?
Mỗi realm đại diện tổ chức hay miền tin cậy nào?
Danh tính đa tổ chức và SSO được giải quyết ra sao?
Ai có quyền thay cấu hình realm và nền tảng?
API chấp nhận issuer/audience và tenant theo quy tắc nào?
Khi tenant rời hệ thống, dữ liệu và quyền nào được thu hồi?
Điều kiện nào buộc đánh giá lại mô hình?
```

Ranh giới realm phù hợp xuất phát từ thẩm quyền danh tính, chính sách, yêu cầu SSO và mức cách ly cần thiết. Môi trường, tổ chức và miền tin cậy là ba góc nhìn để phân tích quyết định đó; số realm là kết quả của thiết kế, không phải mục tiêu tự thân.