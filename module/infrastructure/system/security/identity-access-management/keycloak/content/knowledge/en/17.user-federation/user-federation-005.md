# Read-only, writable và unsynced theo mô hình tích hợp

Trong User federation, quyết định quan trọng không chỉ là Keycloak kết nối được với LDAP hay Active Directory. Cần xác định hệ thống nào được quyền sửa dữ liệu, thay đổi được lưu ở đâu và lần đọc tiếp theo sẽ lấy giá trị nào. Ba edit mode `READ_ONLY`, `WRITABLE` và `UNSYNCED` của LDAP User Federation thể hiện các lựa chọn khác nhau về quyền ghi và quan hệ giữa dữ liệu cục bộ trong Keycloak với thư mục bên ngoài.

Bài học này tập trung vào LDAP User Federation của Keycloak. Với provider User Storage khác, cần kiểm tra hợp đồng riêng của provider; không mặc nhiên áp dụng mọi hành vi của LDAP cho một cơ sở dữ liệu hay dịch vụ danh tính tùy biến. Đây cũng không phải ba chế độ của Identity Brokering qua OIDC/SAML.

Sau bài học, người học có thể chọn edit mode theo quyền sở hữu danh tính, phân biệt edit mode với import và đồng bộ, dự đoán đường đi của một thay đổi, đồng thời lập kế hoạch kiểm chứng trước khi đưa cấu hình vào vận hành.

## 1. Bắt đầu bằng câu hỏi: ai sở hữu từng loại dữ liệu?

Giả sử tổ chức có thư mục nhân sự LDAP và dùng Keycloak làm nền tảng đăng nhập tập trung:

- LDAP giữ tài khoản nhân viên, tên đăng nhập, họ tên và trạng thái nhân sự.
- Keycloak cấp token cho nhiều ứng dụng trong realm.
- Role phục vụ ứng dụng được quản lý tại Keycloak.
- Một số group đến từ LDAP, một số group chỉ tồn tại tại Keycloak.

Câu hỏi “người dùng có sửa được hồ sơ không?” chưa đủ cụ thể. Cần tách thành:

1. Người dùng sửa thuộc tính nào: email, họ tên, tên đăng nhập hay mật khẩu?
2. Thao tác xảy ra tại Keycloak hay trực tiếp trong thư mục?
3. Keycloak sẽ ghi vào LDAP, lưu cục bộ hay từ chối?
4. Mapper có cho phép đọc hoặc ghi thuộc tính đó không?
5. Lần đồng bộ hoặc lần đọc sau có giữ nguyên thay đổi không?

Một bảng quyền sở hữu có thể như sau:

| Dữ liệu | Nguồn có thẩm quyền | Nơi được phép sửa | Chính sách mong muốn |
|---|---|---|---|
| Mã nhân viên | Hệ thống nhân sự/LDAP | Quy trình nhân sự | Không sửa tại Keycloak |
| Họ tên, email công ty | LDAP | LDAP hoặc cổng tự phục vụ được phê duyệt | Chọn đường ghi rõ ràng |
| Mật khẩu công ty | LDAP hoặc kho thông tin xác thực được chỉ định | Luồng đổi mật khẩu được phê duyệt | Không tạo hai mật khẩu ngoài ý muốn |
| Role của ứng dụng | Keycloak | Quản trị Keycloak theo phân quyền | Có thể giữ cục bộ |
| Group phòng ban | LDAP nếu đã cấu hình mapper tương ứng | Quy trình quản lý thư mục | Kiểm tra quy tắc ánh xạ |
| Thuộc tính tùy chọn của ứng dụng | Keycloak nếu được thiết kế như vậy | Giao diện hoặc API đã phân quyền | Không ghi nhầm vào LDAP |

Edit mode là một phần của thiết kế này. Nó không thay thế bảng quyền sở hữu, cấu hình mapper hay quyền quản trị.

## 2. Ba edit mode có ý nghĩa gì?

| Edit mode | Thay đổi đối với dữ liệu người dùng do LDAP quản lý | Hướng ghi chính | Mô hình phù hợp |
|---|---|---|---|
| `READ_ONLY` | Keycloak không cho sửa các dữ liệu LDAP theo đường ghi của provider | Không ghi ngược LDAP | LDAP là nguồn danh tính, Keycloak phục vụ đăng nhập và phân quyền ứng dụng |
| `WRITABLE` | Keycloak có thể cập nhật dữ liệu LDAP nếu mapper, quyền và thư mục cho phép | Keycloak → LDAP | Keycloak là một giao diện quản lý hoặc tự phục vụ cho danh tính LDAP |
| `UNSYNCED` | Các thay đổi cục bộ được lưu tại Keycloak thay vì đồng bộ ngược về LDAP | Keycloak → dữ liệu cục bộ | Cho phép dữ liệu Keycloak tách khỏi dữ liệu LDAP theo chủ đích |

Các giá trị trên thường xuất hiện với nhãn Read Only, Writable và Unsynced trong giao diện. Tên trường hoặc vị trí giao diện có thể thay đổi theo phiên bản; điều cần giữ nhất quán là hợp đồng đọc/ghi của cấu hình.

### 2.1. READ_ONLY: LDAP là nơi sửa dữ liệu gốc

Trong mô hình này, Keycloak đọc tài khoản từ LDAP và sử dụng provider để xác thực. Những dữ liệu LDAP như tên đăng nhập, email hay họ tên không được sửa theo đường ghi LDAP tại Keycloak. Luồng đổi mật khẩu của tài khoản LDAP cũng phải phù hợp với giới hạn chỉ đọc; không nên cấu hình một required action buộc người dùng thực hiện thao tác mà provider không thể ghi.

Ví dụ:

```text
LDAP:      email = an.nguyen@corp.example
Keycloak:  đọc email từ dữ liệu LDAP/đường ánh xạ tương ứng

Người dùng yêu cầu đổi email tại Keycloak
→ thao tác ghi thuộc tính LDAP bị từ chối hoặc không được hỗ trợ
→ người dùng phải đổi qua quy trình quản lý danh tính được chỉ định
```

“Read-only” không có nghĩa người dùng trong realm hoàn toàn bất biến. Các dữ liệu thuộc Keycloak vẫn có thể được quản lý nếu mô hình lưu trữ và mapper cho phép, chẳng hạn gán role ứng dụng cục bộ. Cũng không có nghĩa LDAP bị đóng băng: quản trị viên LDAP vẫn có thể sửa trực tiếp, rồi thay đổi được Keycloak nhìn thấy theo cơ chế đọc, đồng bộ và cache đã cấu hình.

Đây là lựa chọn phù hợp khi tổ chức đã có quy trình nhân sự và quản trị tài khoản riêng, hoặc không muốn cấp quyền sửa danh tính cho tài khoản dịch vụ mà Keycloak dùng để kết nối LDAP.

### 2.2. WRITABLE: Keycloak tham gia đường ghi vào LDAP

Với `WRITABLE`, Keycloak có thể ghi thay đổi người dùng về LDAP. Tính khả thi của từng thao tác vẫn phụ thuộc vào:

- Quyền của tài khoản bind trên đúng nhánh và thuộc tính LDAP.
- Schema của thư mục và các ràng buộc như thuộc tính bắt buộc hoặc tính duy nhất.
- Cấu hình mapper và khả năng ghi của từng mapper.
- Chính sách mật khẩu, chính sách đổi mật khẩu và đặc thù của LDAP/Active Directory.
- Kết nối an toàn, khả năng truy cập thư mục và trạng thái dịch vụ.

Ví dụ:

```text
Người dùng sửa email qua Keycloak
→ Keycloak kiểm tra quyền và quy tắc hồ sơ
→ mapper xác định thuộc tính LDAP đích
→ Keycloak yêu cầu cập nhật LDAP
→ LDAP kiểm tra quyền/schema/ràng buộc
→ thao tác thành công hoặc trả lỗi
```

Chọn `WRITABLE` không tự tạo quyền ghi tại LDAP. Nếu tài khoản bind chỉ có quyền đọc, thao tác cập nhật vẫn thất bại. Ngược lại, cấp quyền ghi quá rộng cho tài khoản bind làm tăng phạm vi ảnh hưởng khi thông tin kết nối bị lộ hoặc đường quản trị bị lạm dụng.

Cũng cần phân biệt sửa người dùng hiện có với tạo tài khoản mới. Việc đăng ký người dùng mới vào LDAP còn liên quan đến cấu hình đăng ký, DN đích, schema và quyền tạo đối tượng. Không suy ra “mọi tài khoản tạo trong realm đều được tạo trong LDAP” chỉ từ edit mode.

Mô hình này phù hợp khi Keycloak được phê duyệt làm cổng tự phục vụ hoặc giao diện quản lý một phần danh tính LDAP, và đội vận hành có khả năng quản trị lỗi ghi, audit cũng như quyền tối thiểu.

### 2.3. UNSYNCED: cho phép giá trị cục bộ tách khỏi LDAP

`UNSYNCED` cho phép các thay đổi đối với người dùng được lưu cục bộ trong Keycloak thay vì ghi ngược vào LDAP. Nó thường được cân nhắc trong mô hình có người dùng được import, nhưng muốn một phần hồ sơ hoặc thông tin xác thực có thể được quản lý tại Keycloak.

Ví dụ đơn giản về một thuộc tính hồ sơ được cấu hình để sử dụng giá trị cục bộ:

```text
Ban đầu:
  LDAP email      = an.nguyen@corp.example
  Keycloak email  = an.nguyen@corp.example

Sau khi sửa tại Keycloak:
  LDAP email      = an.nguyen@corp.example
  Keycloak email  = an.personal@example.net
```

Đây là sự phân kỳ dữ liệu có chủ đích. Cần xác định ứng dụng sẽ nhận email nào trong token, email nào dùng cho thông báo và luồng khôi phục tài khoản, cũng như nguồn nào dùng cho báo cáo hay đối soát.

Tên `UNSYNCED` không nên được hiểu thành “Keycloak không bao giờ liên hệ LDAP nữa”. Người dùng vẫn có quan hệ federation; truy vấn tài khoản, xác thực chưa có thông tin xác thực cục bộ phù hợp, mapper hoặc các thao tác đồng bộ vẫn có thể liên quan đến LDAP. Đồng thời, các mapper có cấu hình đọc trực tiếp hoặc lấy LDAP làm nguồn ưu tiên có thể ảnh hưởng đến giá trị quan sát được. Không dùng một ví dụ về email để suy ra mọi thuộc tính đều có cùng hành vi.

Với mật khẩu, mô hình unsynced có thể cho phép thiết lập và sử dụng mật khẩu cục bộ tại Keycloak mà không thay đổi mật khẩu LDAP. Phải kiểm chứng đường xác thực trước và sau khi có mật khẩu cục bộ trong cấu hình đang dùng. Hai kho mật khẩu có thể dẫn đến hai kết quả đăng nhập khác nhau: đổi mật khẩu trong thư mục không đồng nghĩa mật khẩu cục bộ đã được đổi hoặc xóa.

`UNSYNCED` phù hợp khi tổ chức chấp nhận và quản lý được việc tách dữ liệu. Nó không phải lựa chọn mặc định chỉ vì “không muốn cấp quyền ghi LDAP”; nếu LDAP vẫn phải là nguồn có thẩm quyền cho hồ sơ và mật khẩu, `READ_ONLY` thường phản ánh yêu cầu đó rõ hơn.

## 3. Edit mode khác với Import Users, đồng bộ và cache

Bốn khái niệm này thường bị gộp nhầm:

| Khái niệm | Câu hỏi mà nó trả lời | Điều không nên suy ra |
|---|---|---|
| Edit mode | Keycloak được sửa dữ liệu theo cách nào, ghi về đâu? | Không quyết định lịch chạy đồng bộ |
| Import Users | Keycloak có tạo bản ghi người dùng cục bộ khi tìm thấy người dùng federation không? | Import không phải di chuyển toàn bộ danh tính hoặc sao chép mật khẩu LDAP |
| Đồng bộ người dùng | Khi nào và theo cách nào Keycloak cập nhật danh sách/dữ liệu từ provider? | Không phải cơ chế ghi ngược mọi thay đổi cục bộ |
| Cache | Keycloak có thể dùng dữ liệu đã đọc trong bao lâu hoặc trong điều kiện nào? | Xóa cache không đổi quyền ghi của provider |

Khi bật import, Keycloak có bản ghi cục bộ liên kết với người dùng trong thư mục. Bản ghi cục bộ không tự biến người dùng đó thành tài khoản hoàn toàn độc lập với LDAP. Khi không import, không nên thiết kế quy trình dựa vào giả định tồn tại cùng một lớp dữ liệu cục bộ; phải kiểm tra khả năng hỗ trợ của edit mode và mapper tương ứng trong phiên bản đang triển khai.

“Full sync” hoặc “sync changed users” theo hướng LDAP → Keycloak không phải cơ chế đẩy các sửa đổi cục bộ của `UNSYNCED` ngược về LDAP. Cũng không nên coi đồng bộ là một chiến lược hợp nhất hai chiều có khả năng tự giải quyết xung đột.

```mermaid
flowchart LR
    U[Người dùng hoặc quản trị viên] --> K[Keycloak]
    K --> D{Edit mode và mapper}
    D -->|READ_ONLY| R[Từ chối đường sửa dữ liệu LDAP]
    D -->|WRITABLE| L[(LDAP)]
    D -->|UNSYNCED| C[(Dữ liệu cục bộ Keycloak)]
    L -->|Đọc hoặc đồng bộ theo cấu hình| K
```

Sơ đồ diễn tả đường ghi điển hình cho thuộc tính được hỗ trợ. Nó không thể hiện toàn bộ đường xác thực, mapper đặc thù hay vòng đời tài khoản.

## 4. Mapper quyết định hành vi của từng thuộc tính

Edit mode là chính sách ở mức provider; mapper đưa chính sách đó xuống từng trường dữ liệu. Một user attribute mapper có thể cấu hình thuộc tính LDAP, tên thuộc tính Keycloak và các lựa chọn về đọc, ghi hoặc ưu tiên giá trị LDAP. Mapper group và role lại có quy tắc riêng.

Do đó, khi chọn `WRITABLE`, cần kiểm tra từng trường quan trọng thay vì chỉ kiểm tra một lần sửa họ tên. Một trường có thể ghi được trong khi trường khác chỉ đọc hoặc bị schema LDAP từ chối.

Tương tự, khi dùng `UNSYNCED`, cần xác định những mapper nào vẫn lấy giá trị từ LDAP. Nếu một mapper luôn đọc LDAP làm nguồn ưu tiên, kỳ vọng “sửa cục bộ rồi sẽ luôn thấy giá trị đó” có thể không đúng với thuộc tính ấy.

Keycloak có thể tạo các mapper ban đầu dựa trên lựa chọn khi cấu hình provider. Đổi edit mode sau này không đồng nghĩa mọi mapper hiện có tự được chuyển sang cấu hình phù hợp. Hãy kiểm tra lại mapper sau khi thay đổi chế độ.

Một bảng kiểm kê hữu ích:

| Thuộc tính/chức năng | Nguồn đọc mong muốn | Đích ghi mong muốn | Điều cần kiểm tra |
|---|---|---|---|
| Email | LDAP hoặc cục bộ đã được phê duyệt | LDAP/cục bộ/chặn ghi | Mapper, email verification, claim trong token |
| Tên đăng nhập | Nguồn định danh được chọn | Thường kiểm soát chặt | Tính duy nhất, đổi tên, liên kết người dùng |
| Họ tên | Theo chính sách hồ sơ | Theo edit mode và mapper | Giá trị sau đăng nhập lại và sau đồng bộ |
| Mật khẩu | Kho thông tin xác thực được chọn | LDAP hoặc cục bộ | Đường kiểm tra mật khẩu, chính sách và reset |
| Group LDAP | LDAP | Theo khả năng mapper | Quan hệ thành viên, xung đột với group cục bộ |
| Role ứng dụng | Keycloak hoặc mapper được thiết kế | Nguồn sở hữu role | Tránh ghi đè hoặc hiểu nhầm quyền từ LDAP |

Đối với email, tác động không chỉ là hiển thị hồ sơ. Nếu ứng dụng dùng claim email để định danh tài khoản hoặc Keycloak dùng email cho hành động khôi phục, việc thay đổi nguồn email có thể ảnh hưởng trực tiếp đến bảo mật tài khoản.

## 5. Ba mô hình tích hợp điển hình

### 5.1. Doanh nghiệp giữ LDAP làm nguồn danh tính tập trung

Yêu cầu:

- Nhân sự và quản trị thư mục quản lý hồ sơ nhân viên.
- Mật khẩu doanh nghiệp được đổi qua cổng riêng.
- Keycloak quản lý đăng nhập tập trung, MFA theo thiết kế và role ứng dụng.

Lựa chọn thường phù hợp là `READ_ONLY`. Keycloak cần có đường hướng dẫn người dùng đến đúng nơi đổi hồ sơ hoặc mật khẩu, tránh luồng tự phục vụ hứa hẹn thao tác không thực hiện được. Tài khoản bind chỉ cần quyền phục vụ truy vấn theo phạm vi thiết kế.

Role cục bộ vẫn cần quy trình cấp và thu hồi. Read-only ở LDAP không tự bảo đảm role ứng dụng của một người nghỉ việc đã được gỡ đúng lúc.

### 5.2. Keycloak làm cổng tự phục vụ cho tài khoản LDAP

Yêu cầu:

- Nhân viên có thể đổi một số trường hồ sơ và mật khẩu qua Keycloak.
- Các dịch vụ đọc trực tiếp LDAP cần thấy cùng giá trị sau khi thay đổi.
- Chính sách thư mục vẫn là ràng buộc bắt buộc.

Lựa chọn là `WRITABLE` cho các thao tác được hỗ trợ, đi kèm quyền LDAP tối thiểu và mapper rõ ràng. Ví dụ, cho phép cập nhật số điện thoại không có nghĩa phải cho tài khoản bind quyền thay đổi thành viên của mọi nhóm đặc quyền.

Cần thiết kế thông báo lỗi phù hợp. Nếu thư mục từ chối mật khẩu theo chính sách, giao diện không được báo thành công rồi để người dùng tiếp tục bằng một giả định sai.

### 5.3. Chuyển tiếp sang hồ sơ hoặc mật khẩu do Keycloak quản lý

Yêu cầu:

- Sử dụng danh sách người dùng LDAP làm nguồn ban đầu.
- Một phần dữ liệu được phép phát triển độc lập tại Keycloak.
- Đội vận hành chấp nhận quản lý hai nguồn trong giai đoạn chuyển tiếp.

`UNSYNCED` có thể phù hợp, nhưng phải xác định mốc chuyển quyền sở hữu cho từng dữ liệu. Ví dụ, sau khi thiết lập mật khẩu cục bộ, quy trình trợ giúp phải biết nơi cần reset; không tiếp tục coi reset tại LDAP là thao tác chắc chắn sửa được mọi sự cố đăng nhập Keycloak.

Đây chưa phải kế hoạch di chuyển danh tính hoàn chỉnh. Vẫn phải xử lý liên kết federation, mật khẩu cục bộ, offboarding, lịch đồng bộ và cách đối soát trước khi loại bỏ nguồn LDAP.

## 6. Mật khẩu, khóa tài khoản và phiên đăng nhập cần thiết kế riêng

Không thể suy mọi hành vi bảo mật từ edit mode.

### 6.1. Mật khẩu không phải một trường hồ sơ thông thường

Import người dùng không có nghĩa Keycloak tải mật khẩu LDAP về như tải email. Trong mô hình xác thực qua LDAP, Keycloak kiểm tra thông tin xác thực bằng cơ chế của provider. Đổi mật khẩu tại Keycloak trong chế độ writable cần được thư mục cho phép và đáp ứng yêu cầu kết nối cũng như chính sách của thư mục.

Trong chế độ unsynced, nếu hình thành mật khẩu cục bộ, cần trả lời rõ:

- Lúc nào Keycloak bắt đầu sử dụng mật khẩu cục bộ?
- Mật khẩu LDAP có còn được chấp nhận trong trường hợp nào không?
- Người quản trị reset ở đâu để đạt đúng kết quả?
- Khi hết giai đoạn chuyển tiếp, thông tin xác thực nào được giữ hoặc loại bỏ?

Các câu trả lời phải được xác minh bằng tài khoản thử nghiệm, tránh dùng người dùng thật để khám phá đường xác thực.

### 6.2. Vô hiệu hóa tại LDAP không thay thế toàn bộ quy trình offboarding

Trạng thái LDAP có được phản ánh tại Keycloak hay không còn phụ thuộc vendor, mapper, cách xác thực và cấu hình provider. Mật khẩu cục bộ trong một mô hình tách dữ liệu càng làm yêu cầu này cần được kiểm chứng kỹ.

Ngoài ra, phiên SSO, refresh token và access token đã phát hành có vòng đời riêng. Việc đổi trạng thái hoặc mật khẩu ở nguồn không tự sửa nội dung token đã ký và đang nằm ở ứng dụng. Quy trình nghỉ việc nên xác định cách vô hiệu hóa tài khoản, thu hồi phiên khi cần và thời hạn token phù hợp với ứng dụng.

### 6.3. Không dùng UNSYNCED như chế độ dự phòng khi LDAP lỗi

LDAP mất kết nối không làm mọi tài khoản tự chuyển sang đăng nhập cục bộ. Việc người dùng có thể đăng nhập còn phụ thuộc thông tin xác thực, provider, cache và trạng thái phiên. Chọn unsynced chỉ vì muốn “LDAP hỏng vẫn đăng nhập được” dễ tạo kỳ vọng sai về tính sẵn sàng.

Nếu yêu cầu là khả năng phục vụ khi một nút LDAP lỗi, cần thiết kế độ sẵn sàng cho dịch vụ thư mục và kiểm thử các đường phụ thuộc thực tế.

## 7. Cách chọn chế độ bằng một chuỗi quyết định

1. **LDAP có phải nguồn bắt buộc cho hồ sơ và mật khẩu không?** Nếu có và Keycloak không được tham gia ghi, ưu tiên `READ_ONLY`.
2. **Người dùng hoặc quản trị viên có cần ghi lại LDAP qua Keycloak không?** Nếu có, đánh giá `WRITABLE`, mapper, quyền LDAP và quy trình xử lý lỗi.
3. **Có chấp nhận giá trị tại Keycloak khác với LDAP không?** Nếu có, đánh giá `UNSYNCED` cùng mô hình quản trị dữ liệu cục bộ.
4. **Ai chịu trách nhiệm khi hai nguồn khác nhau?** Nếu chưa trả lời được, chưa nên triển khai mô hình phân kỳ.
5. **Luồng reset, offboarding và kiểm toán đã phản ánh lựa chọn trên chưa?** Chỉ đưa vào sử dụng sau khi các luồng này thống nhất.

Một bản ghi quyết định ngắn có thể như sau:

```text
Provider: thư mục nhân viên
Edit mode: READ_ONLY
Nguồn họ tên/email/mật khẩu: LDAP
Role ứng dụng: Keycloak
Đường đổi mật khẩu: cổng danh tính doanh nghiệp
Đường thu hồi truy cập: khóa tài khoản theo quy trình + xử lý phiên Keycloak
Kiểm chứng bắt buộc: đồng bộ hồ sơ, lỗi LDAP, khóa tài khoản, token còn hiệu lực
```

Nếu chọn writable hoặc unsynced, bổ sung danh sách thuộc tính có thể sửa, nơi lưu, người phê duyệt chính sách và cách đối soát.

## 8. Ma trận kiểm chứng trước khi triển khai

Bảng dưới là kế hoạch kiểm thử cho môi trường thử nghiệm, không phải kết quả đã chạy. Kết quả cụ thể phải ghi nhận cùng phiên bản Keycloak, loại thư mục, cấu hình import và mapper.

| Tình huống | READ_ONLY | WRITABLE | UNSYNCED |
|---|---|---|---|
| Sửa email tại Keycloak | Xác minh đường sửa dữ liệu LDAP bị chặn | Xác minh giá trị LDAP đổi khi quyền và mapper cho phép | Xác minh đích lưu cục bộ và giá trị LDAP không bị sửa |
| Sửa email trực tiếp tại LDAP | Đo thời điểm Keycloak quan sát giá trị mới | Đo thời điểm quan sát và ảnh hưởng cache | Xác minh quan hệ với giá trị cục bộ và mapper |
| Đổi mật khẩu qua Keycloak | Xác minh thao tác không được hứa hẹn sai | Xác minh mật khẩu mới có hiệu lực tại LDAP | Xác minh mật khẩu cục bộ và LDAP theo đúng mô hình |
| Chạy đồng bộ người dùng | Xác minh dữ liệu đọc theo cấu hình | Xác minh dữ liệu đọc theo cấu hình | Xác minh tác động đến các giá trị cục bộ đã thay đổi |
| LDAP từ chối quyền ghi | Không có đường ghi LDAP được phép | Thao tác thất bại rõ ràng, không báo thành công giả | Xác minh thao tác cục bộ không phụ thuộc quyền ghi LDAP |
| Khóa tài khoản tại LDAP | Kiểm tra đăng nhập mới và phiên cũ | Kiểm tra đăng nhập mới và phiên cũ | Kiểm tra cả khi đã có mật khẩu cục bộ |
| LDAP không truy cập được | Kiểm tra hành vi thực tế và thông báo lỗi | Kiểm tra cả đọc, xác thực và ghi | Kiểm tra từng đường xác thực, không giả định có dự phòng |

Nên đọc lại dữ liệu từ hai phía sau mỗi thao tác: tài khoản thử nghiệm tại LDAP và người dùng tương ứng trong Keycloak. Đăng nhập lại bằng một phiên trình duyệt mới để tránh kết luận dựa trên phiên SSO sẵn có. Với claim trong token, lấy token mới; token cũ vẫn phản ánh dữ liệu tại thời điểm phát hành.

## 9. Đổi edit mode là thay đổi mô hình dữ liệu

Chuyển chế độ trên provider đã phục vụ người dùng cần một kế hoạch cụ thể:

1. Kiểm kê thuộc tính, mapper, người dùng đã import và thông tin xác thực cục bộ có thể tồn tại.
2. Xác định giá trị nào thắng nếu LDAP và Keycloak đang khác nhau.
3. Thử trên bản sao môi trường với dữ liệu phù hợp; không đưa mật khẩu hoặc thông tin nhạy cảm vào báo cáo thử nghiệm.
4. Kiểm tra lại mapper thay vì chỉ đổi giá trị edit mode.
5. Chạy các luồng hồ sơ, mật khẩu, đồng bộ và offboarding trong ma trận kiểm chứng.
6. Chuẩn bị cách đối soát và khôi phục dữ liệu phù hợp trước khi áp dụng rộng.

Đặc biệt, chuyển từ unsynced sang writable không phải lệnh “đẩy toàn bộ dữ liệu cục bộ lên LDAP”. Chuyển sang read-only cũng không tự hòa giải mọi giá trị cục bộ đã phân kỳ hoặc tự xóa mật khẩu cục bộ đã tồn tại. Cần xác định rõ thao tác di chuyển và kiểm chứng kết quả.

Không dùng thao tác xóa hàng loạt người dùng import hay tháo liên kết federation như một cách thử nhanh. Các thao tác đó có thể ảnh hưởng liên kết tài khoản, role, thuộc tính và truy cập ứng dụng; chúng cần kế hoạch vòng đời riêng.

## 10. Những nhầm lẫn cần tránh

- **“Read-only thì không thể gán role cho người dùng.”** Cần tách dữ liệu LDAP khỏi role hoặc dữ liệu do Keycloak sở hữu và xem mapper tương ứng.
- **“Writable là bật đồng bộ hai chiều.”** Đây là khả năng ghi theo provider và mapper, không phải công cụ hợp nhất mọi xung đột dữ liệu.
- **“Unsynced nghĩa là không còn LDAP.”** Liên kết federation và các đường đọc/xác thực vẫn phải được xem xét.
- **“Import Users mang cả mật khẩu LDAP vào Keycloak.”** Import hồ sơ không đồng nghĩa sao chép thông tin xác thực của thư mục.
- **“Bật writable là đổi được mọi thuộc tính.”** Quyền LDAP, schema và mapper tiếp tục giới hạn từng thao tác.
- **“Đổi mode là đủ để đổi mô hình tích hợp.”** Mapper, dữ liệu đã có, mật khẩu, phiên và quy trình vận hành cũng cần được xử lý.

Một cấu hình tốt giúp mọi bên trả lời được cùng một câu hỏi: khi người dùng sửa dữ liệu hoặc bị thu hồi quyền truy cập, hệ thống nào thay đổi, thay đổi có hiệu lực ở đâu và bằng chứng nào xác nhận điều đó. Ba edit mode chỉ phát huy giá trị khi được đặt trong mô hình sở hữu dữ liệu và vòng đời danh tính rõ ràng.