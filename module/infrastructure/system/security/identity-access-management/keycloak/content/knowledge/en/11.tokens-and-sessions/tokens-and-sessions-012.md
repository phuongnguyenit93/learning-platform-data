# Thay đổi mật khẩu, quyền hoặc trạng thái tài khoản khi phiên còn tồn tại

Thông tin tài khoản có thể thay đổi trong khi người dùng vẫn còn phiên và token đã được phát hành. Quản trị viên đổi mật khẩu, thu hồi role hoặc vô hiệu hóa tài khoản không có nghĩa mọi bản sao trạng thái ở trình duyệt, ứng dụng và API đã tự cập nhật cùng lúc.

Muốn hiểu tác động, cần tách dữ liệu hiện tại trong Keycloak với những bằng chứng đã được phát hành trước thay đổi. Sau đó xác định đường nào bị chặn ngay, đường nào cần token mới và đường nào cần một cơ chế thu hồi hoặc kiểm tra quyền bổ sung.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân tích tác động riêng của đổi credential, thay quyền và đổi trạng thái tài khoản.
- Phân biệt đăng nhập mới, refresh, access token cũ và phiên ứng dụng.
- Hiểu vì sao quyền trong JWT không tự đổi khi role bị thu hồi.
- Thiết kế quy trình thay đổi thường lệ và xử lý sự cố có yêu cầu thu hồi nhanh.
- Kiểm tra những đường self-service, khôi phục password và quản trị có hành vi khác nhau.
- Đối soát nguồn federation, broker, offline access và credential ngoài Keycloak.

Bài học sử dụng Keycloak như nền tảng danh tính chung, không phụ thuộc ngôn ngữ hay framework. Tác động cụ thể của từng đường thay đổi credential và cơ chế logout cần được kiểm tra theo phiên bản, flow cùng cấu hình triển khai.

## 2. Bốn lớp trạng thái cùng tồn tại

```text
Dữ liệu hiện tại tại nguồn có thẩm quyền
  -> trạng thái người dùng, credential, role, group

Phiên Keycloak
  -> phiên SSO, phiên client, offline session nếu có

Token đã phát hành
  -> payload và thời hạn đã được ký ở một thời điểm

Trạng thái ứng dụng
  -> cookie phiên, cache quyền, dữ liệu hồ sơ đã sao chép
```

Một thay đổi ở lớp đầu không phải lệnh viết lại mọi đối tượng ở các lớp sau.

Ví dụ:

```text
09:00  Người dùng có invoice-approver, nhận access token T1.
09:05  Role invoice-approver bị thu hồi.
09:06  API nhận lại T1.
```

T1 vẫn chứa claim đã được phát hành lúc 09:00. API sẽ quyết định theo cơ chế xác minh và chính sách của nó; payload JWT không tự thay đổi thành trạng thái 09:05.

### Câu hỏi trước mỗi thao tác

Thay vì chỉ hỏi “đã sửa tài khoản chưa”, hãy hỏi:

```text
Có còn đăng nhập mới được không?
Có còn refresh được không?
API có còn nhận token cũ không?
Ứng dụng có còn session hoặc quyền cache không?
Có đường truy cập dài hạn hoặc credential độc lập nào khác không?
```

## 3. Ma trận tác động khái niệm

| Thay đổi | Tác động trực tiếp cần hiểu | Điều không được tự giả định |
|---|---|---|
| Đổi password | Thay credential dùng cho những lần xác thực password tiếp theo | Mọi phiên và token đều đã bị thu hồi, hoặc mọi phiên chắc chắn được giữ |
| Xóa một OTP/passkey | Loại một phương thức xác thực | Tài khoản không còn cách đăng nhập khác |
| Bỏ role | Đổi tập quyền được quản lý ở nguồn tương ứng | JWT cũ đã mất role |
| Rời group | Bỏ một đường membership và quyền liên quan | Role không còn được cấp qua nguồn khác |
| Đặt `enabled=false` | Vô hiệu hóa tài khoản trong Keycloak và chặn những hoạt động mới theo cơ chế áp dụng | API xác minh JWT cục bộ đã biết ngay |
| Kết thúc phiên | Dừng ngữ cảnh phiên/refresh liên quan theo thao tác | Ngăn người còn credential hợp lệ đăng nhập lại |
| Xóa người dùng | Xóa bản ghi tại phạm vi nguồn được thực hiện | Mọi dữ liệu nghiệp vụ và credential ngoài Keycloak đã biến mất |

Bảng này không thay thế kiểm tra thực tế. Đặc biệt, đổi password qua những đường khác nhau có thể có xử lý phiên khác nhau.

## 4. Đổi mật khẩu: tách credential mới và truy cập hiện hữu

Đổi password làm thay đổi credential mà người dùng sử dụng ở lần xác thực password tiếp theo. Tuy nhiên, phiên hiện tại thường không gửi password ở mỗi request; nó sử dụng cookie, access token hoặc refresh token.

Vì vậy, cần xem chính đường đổi password có thực hiện thêm hành động kết thúc phiên nào hay không.

### Những đường cần thử riêng

1. Người dùng tự đổi password khi đã đăng nhập.
2. Người dùng khôi phục password qua một luồng reset.
3. Quản trị viên đặt lại credential.
4. Người dùng đổi password tạm qua required action.
5. Password được đổi tại nguồn federation hoặc hệ thống ngoài.

Không kết luận “Keycloak luôn giữ mọi phiên sau đổi password” hoặc “Keycloak luôn hủy mọi phiên” mà chưa biết đường thực hiện, tùy chọn và phiên bản.

### Đổi thường lệ khác xử lý credential bị lộ

Đổi thường lệ có thể có chính sách giữ phiên hiện tại và xử lý những phiên khác theo nhu cầu sản phẩm.

Khi có dấu hiệu password bị lộ, chỉ thay password có thể chưa đủ. Cần kiểm tra các phiên, refresh, offline access, credential khác và những thay đổi mà tác nhân đã thực hiện trước đó.

Một phiên đã bị kẻ khác nắm không trở nên an toàn chỉ vì họ không còn biết password mới.

## 5. Đổi password không tự là xác thực mới hoặc MFA mới

Một quản trị viên đặt lại password cho người dùng không chứng minh người dùng vừa xác thực. Một tác vụ provisioning thay credential cũng không tạo bằng chứng người dùng đã đồng ý với một giao dịch.

Nếu ứng dụng yêu cầu độ mới hoặc mức xác thực, kiểm tra bằng chứng tương ứng theo hợp đồng OIDC và chính sách của Keycloak, thay vì gán lại thời điểm xác thực bằng thời điểm cập nhật password.

Tương tự, cập nhật credential không tự cấp role hoặc gỡ role. Những thay đổi quyền phải được quản trị riêng.

### Các cách đăng nhập khác vẫn cần được xem xét

Người dùng có thể còn OTP, passkey, password khác theo hệ thống liên quan hoặc liên kết IdP bên ngoài. Thay password cục bộ không tự loại bỏ mọi cách đăng nhập khác.

Trong sự cố, cần kiểm kê credential và liên kết danh tính thật sự tồn tại, không chỉ phương thức mà người dùng thường sử dụng.

## 6. Thu hồi role khi phiên còn hoạt động

Một role có thể đến từ:

- Gán trực tiếp.
- Group và quan hệ kế thừa liên quan.
- Composite role.
- Mapper hoặc đồng bộ từ nguồn danh tính.
- Một cơ chế cấp quyền ngoài Keycloak mà ứng dụng đang sử dụng.

Bỏ một phép gán trực tiếp không bảo đảm role hết hiệu lực nếu những nguồn khác vẫn cấp.

### Ví dụ nhiều đường cấp cùng quyền

```text
Người dùng A
  -> trực tiếp: billing-api:invoice-approver
  -> group /finance/reviewers
      -> composite finance-reviewer
          -> billing-api:invoice-approver
```

Muốn thu hồi quyền, phải xử lý các đường không còn hợp lệ và kiểm tra tập role có hiệu lực sau thay đổi.

### Token mới và token cũ

Token mới được cấp theo trạng thái và cấu hình mà hệ thống nhìn thấy tại thời điểm xử lý. Nó có thể phản ánh quyền đã thay đổi sau khi nguồn và đồng bộ tương ứng được cập nhật.

Token cũ giữ claim trước đó. Một API chỉ xác minh JWT cục bộ có thể vẫn chấp nhận quyền cũ trong thời gian token còn hợp lệ nếu không có cơ chế thu hồi hoặc kiểm tra quyền hiện tại khác.

Không đánh giá thu hồi bằng việc chỉ nhìn danh sách role hiện tại trong Admin Console.

## 7. Thêm quyền trong một phiên cũng cần kiểm soát

Rủi ro không chỉ là quyền cũ còn tồn tại. Nếu người dùng nhận một role đặc quyền mới trong khi phiên đang hoạt động, token được cấp tiếp theo có thể phản ánh quyền mới theo cấu hình.

Điều đó không tự có nghĩa người dùng vừa hoàn tất mức xác thực đủ mạnh cho quyền mới.

Ví dụ:

```text
Phiên được tạo bằng chính sách thông thường
  -> quản trị viên cấp quyền phê duyệt nhạy cảm
  -> refresh hoặc giao dịch mới nhận claim quyền
  -> API cần kiểm tra thêm mức/độ mới nếu nghiệp vụ yêu cầu
```

Không dùng sự hiện diện của role mới để suy ra MFA đã được thực hiện. Quyền và ngữ cảnh xác thực là hai điều kiện riêng.

Khi sửa composite hoặc group dùng chung, thay đổi có thể ảnh hưởng nhiều người đang có phiên mà không sửa từng user. Cần đánh giá phạm vi quyền hàng loạt và những client đang sử dụng chúng.

## 8. Group, tenant và thuộc tính ảnh hưởng quyền

Rời group hoặc tenant có thể làm thay đổi quyền, nhưng token hoặc phiên ứng dụng có thể vẫn giữ membership cũ.

Một API cần tránh tình huống:

```text
Nguồn đã thu hồi membership tenant-a
  -> token cũ vẫn có tenant_ids=[tenant-a]
  -> API tiếp tục cho thao tác nhạy cảm chỉ dựa vào claim cũ
```

Nếu yêu cầu thu hồi membership nhanh, thiết kế phải đáp ứng độ mới cần thiết bằng thời hạn token, cơ chế tra cứu quyền hiện tại hoặc cách phối hợp khác phù hợp.

### Thuộc tính hồ sơ không phải lúc nào cũng là quyền

Đổi `department` hoặc `tenantId` chỉ có tác dụng phân quyền nếu ứng dụng diễn giải những giá trị đó thành quyền. Khi đó, nguồn ghi và quyền sửa thuộc tính trở thành một phần của ranh giới bảo mật.

Không cho người dùng tự sửa thuộc tính đặc quyền rồi dựa vào chữ ký token để coi nó là thông tin có thẩm quyền.

### Đổi scope khác đổi quyền

Bỏ một role khỏi role scope mappings của client làm thay đổi khả năng biểu diễn role trong token của ngữ cảnh đó. Nó không tự xóa role khỏi người dùng ở mọi client.

Muốn thu hồi quyền thực sự, xử lý nguồn cấp quyền; muốn giảm claim trong một token, xử lý scope và mapper. Có thể cần cả hai.

## 9. Vô hiệu hóa tài khoản khi còn phiên

Đặt `enabled=false` vô hiệu hóa tài khoản trong Keycloak. Những đường đăng nhập mới và refresh liên quan phải được xử lý theo trạng thái cùng cơ chế Keycloak áp dụng.

Điểm cần kiểm tra là những bên chỉ giữ token cũ có thể không hỏi lại trạng thái tài khoản tại mỗi request.

```text
Keycloak: người dùng disabled

API xác minh cục bộ:
  token vẫn có chữ ký hợp lệ và chưa hết exp
  -> có thể chưa biết trạng thái disabled nếu không có cơ chế liên quan
```

Do đó, một quy trình ngừng sử dụng thường phải phối hợp:

1. Chặn đăng nhập mới bằng trạng thái tài khoản hoặc nguồn có thẩm quyền.
2. Xử lý phiên và khả năng tiếp tục refresh.
3. Thu hồi quyền cùng những đường truy cập khác.
4. Kiểm tra API và phiên ứng dụng theo thời gian thu hồi yêu cầu.

Không coi `enabled=false` là thông điệp tức thời được mọi ứng dụng tự động nhận.

## 10. Kết thúc phiên không thay vô hiệu hóa tài khoản

Nếu chỉ kết thúc phiên, người dùng còn credential và đủ điều kiện có thể đăng nhập lại. Nếu broker có ngữ cảnh upstream phù hợp, trải nghiệm mới thậm chí có thể ít tương tác theo chính sách.

Nếu mục tiêu là ngăn tiếp tục sử dụng, phải xử lý cả điều kiện tạo phiên mới. Nếu mục tiêu chỉ là hỗ trợ một phiên lỗi, có thể không cần vô hiệu hóa tài khoản.

### Xác định đúng phạm vi

| Mục tiêu | Những lớp thường cần xem |
|---|---|
| Sửa một phiên lỗi | Phiên mục tiêu và trạng thái ứng dụng liên quan |
| Đổi password thường lệ | Credential, lựa chọn xử lý các phiên theo chính sách |
| Thu hồi một quyền | Mọi nguồn cấp quyền, token và cache liên quan |
| Tạm ngừng tài khoản | Trạng thái, phiên, refresh và API |
| Ứng phó tài khoản bị chiếm | Credential, liên kết IdP, phiên, token, quyền và dấu hiệu thay đổi ngoài ý muốn |
| Ngừng sử dụng | Tất cả đường truy cập thuộc phạm vi, chuyển giao và lưu giữ dữ liệu |

Không áp dụng một thao tác duy nhất cho mọi mục tiêu chỉ vì có một nút thuận tiện trong giao diện.

## 11. Xóa người dùng và tạo lại cùng email

Xóa tài khoản không tự xóa dữ liệu nghiệp vụ, API key ở ứng dụng hoặc mọi token mà API xác minh độc lập đang giữ.

Ứng dụng có thể vẫn có bản ghi chủ thể cũ trong lịch sử giao dịch, cache hoặc phiên riêng. Cần một chính sách rõ ràng để hiển thị và xử lý dữ liệu đó.

Nếu tạo lại tài khoản với cùng email, không tự coi đây là cùng định danh và cấp lại mọi quyền cũ. User ID và subject theo cấu hình có thể khác; email có thể được tái sử dụng hoặc chuyển cho người khác.

Nếu cần khôi phục liên kết nghiệp vụ, thực hiện bằng quy trình có thẩm quyền, không bằng phép nối email tự động.

### Xóa ở nguồn nào?

Với federation, khả năng xóa hoặc cập nhật phụ thuộc provider và chế độ cấu hình. Với broker, việc xóa bản ghi cục bộ không tự xóa tài khoản upstream, và luồng sau đó có thể tạo tài khoản mới nếu chính sách cho phép.

Không dùng xóa tài khoản như một cách thay cho thiết kế thu hồi khi chưa biết nguồn có thể tạo lại danh tính ra sao.

## 12. Phiên ứng dụng và cache quyền

Một ứng dụng có thể sao chép role hoặc membership vào session phía máy chủ tại lần đăng nhập đầu. Sau đó nó không cập nhật dù token mới đã có nội dung khác.

Ví dụ:

```text
Token mới không còn invoice-approver
  nhưng session ứng dụng vẫn lưu isApprover=true từ trước
```

Thu hồi tại Keycloak sẽ không tự sửa mọi biến trong session đó.

Cần xác định:

- Ứng dụng kiểm tra quyền từ nguồn nào ở mỗi request.
- Cache quyền có thời hạn và cơ chế vô hiệu hóa nào.
- Khi nhận logout hoặc refresh thất bại, phiên được xử lý thế nào.
- Token mới có cập nhật trạng thái quyền được cache không.
- Thao tác nhạy cảm có cần kiểm tra nguồn hiện tại không.

Không sửa bằng việc chỉ ẩn nút trong giao diện. API phải từ chối yêu cầu trực tiếp ngoài quyền.

## 13. Introspection và kiểm tra quyền hiện tại

Một kiến trúc có thể sử dụng introspection hoặc dịch vụ quyết định quyền để kiểm tra trạng thái qua backchannel. Điều này có thể hỗ trợ mục tiêu thu hồi, nhưng cần hiểu chính xác dữ liệu nào được kiểm tra và dữ liệu nào vẫn là snapshot của token.

Không mặc định introspection sẽ tính lại mọi role và membership thành trạng thái mới nhất tại mỗi lần gọi. Phải kiểm tra hành vi của triển khai cùng hợp đồng API.

Một kết quả token active cũng không tự đồng nghĩa đủ quyền với mọi tài nguyên. API vẫn cần audience và chính sách hành động phù hợp.

### Cache tạo thêm độ trễ

Nếu API cache kết quả introspection hoặc quyền, một thay đổi tại nguồn có thể chưa được áp dụng đến khi cache hết hạn hoặc bị vô hiệu hóa.

Yêu cầu thu hồi phải xem toàn bộ đường đi:

```text
Nguồn thay đổi
  -> đồng bộ trạng thái
  -> phiên/token và cơ chế kiểm tra
  -> cache tại ứng dụng/API
  -> quyết định với tài nguyên
```

Không đặt mục tiêu thu hồi nhanh hơn khả năng của đường chậm nhất mà chưa có cơ chế bổ sung.

## 14. Offline access và credential ngoài Keycloak

Một người dùng có thể có offline token, phiên dài hạn, API key của ứng dụng, khóa SSH hoặc credential tại hệ thống khác.

Đổi password hoặc xóa một phiên online không nên được xem là đã thu hồi toàn bộ những đối tượng đó.

Cần có danh mục và chủ sở hữu cho những đường truy cập dài hạn. Khi ngừng sử dụng hoặc xử lý sự cố, quyết định rõ đường nào phải bị dừng và dùng cơ chế quản trị đúng nguồn.

Với service account, trạng thái của một nhân viên không tự thay thế vòng đời client và credential dịch vụ. Nếu tác vụ trước đây mượn tài khoản nhân viên, cần xem lại thiết kế để tránh phụ thuộc hoặc quyền thừa.

## 15. Nguồn đồng bộ có thể ghi đè thay đổi

Một tài khoản bị vô hiệu hóa thủ công có thể được một tác vụ provisioning cũ mở lại nếu nguồn điều phối chưa phản ánh trạng thái mới hoặc sự kiện được xử lý sai thứ tự.

Tương tự, role vừa thu hồi có thể được mapper hoặc đồng bộ cấp lại.

Cần xác định nguồn có thẩm quyền cho:

| Loại dữ liệu | Ví dụ nguồn sở hữu |
|---|---|
| Trạng thái làm việc | Hệ thống nhân sự |
| Membership tenant | Hệ thống quản trị tenant |
| Role ứng dụng | Quy trình phê duyệt quyền hoặc danh mục quản trị |
| Credential ngoài | IdP hoặc thư mục tương ứng |
| Trạng thái ứng phó sự cố | Quy trình điều phối có quyền ưu tiên theo thiết kế |

Sự kiện cần có thứ tự hoặc phiên bản phù hợp để một trạng thái cũ không vô tình đảo ngược ngừng sử dụng. Một tác vụ chạy lại phải an toàn và không tự mở lại quyền đã bị chặn.

Không chỉ sửa Admin Console rồi bỏ qua nguồn cấu hình tự động sẽ chạy lại sau đó.

## 16. Quy trình thay đổi thường lệ

Ví dụ người dùng chuyển đơn vị và cần thay quyền:

1. Nhận yêu cầu từ nguồn có thẩm quyền.
2. Xác định đúng user ID, realm, tenant và thời điểm hiệu lực.
3. Tính tập quyền mới, gồm phép gán trực tiếp, group và composite.
4. Cấp và thu hồi theo kế hoạch để tránh quyền thừa hoặc gián đoạn ngoài ý muốn.
5. Xác định có cần kết thúc phiên, yêu cầu xác thực lại hoặc cập nhật cache không.
6. Kiểm tra token mới và API cho phép đúng quyền mới, từ chối quyền cũ.
7. Kiểm tra token cũ theo mục tiêu thời gian thu hồi.
8. Ghi kết quả và đối soát sau đồng bộ.

Thứ tự chi tiết phụ thuộc mức nhạy cảm. Không giữ quyền không hợp lệ vô thời hạn chỉ vì muốn mọi màn hình luôn hoạt động trong giai đoạn chuyển đổi.

## 17. Quy trình khi có dấu hiệu tài khoản bị xâm phạm

Một trình tự có thể gồm:

```text
Xác định tài khoản và phạm vi sự cố
  -> chặn đường đăng nhập mới khi cần
  -> kết thúc phiên và đường refresh liên quan
  -> xử lý credential cùng liên kết danh tính bị ảnh hưởng
  -> kiểm tra thay đổi quyền, membership và dữ liệu quan trọng
  -> xử lý token cũ và credential ngoài hệ thống
  -> xác minh tại các ứng dụng quan trọng
  -> khôi phục quyền sử dụng theo quy trình có kiểm tra
```

Không chỉ đổi password rồi coi mọi phiên còn lại là của chủ tài khoản. Kẻ khác có thể đã thêm một phương thức đăng nhập, thay thông tin khôi phục hoặc tạo API key ở ứng dụng.

### Không dùng thao tác quá rộng làm mặc định

Đổi khóa ký toàn realm không phải công cụ thu hồi riêng một người dùng đơn giản. Các khóa cũ có thể còn được tin trong giai đoạn luân chuyển, và thay đổi ảnh hưởng nhiều client.

Chọn cơ chế đúng phạm vi sự cố và xác minh tác động thực tế, thay vì thực hiện một thay đổi rộng mà chưa chắc đạt mục tiêu token mục tiêu mất hiệu lực.

## 18. Kịch bản kiểm tra theo timeline

Dùng realm và tài khoản thử nghiệm. Với mỗi loại thay đổi, ghi mốc và kiểm tra từng đường riêng:

```text
T0: Đăng nhập, lấy token và tạo phiên ứng dụng.
T1: Thực hiện một thay đổi đã xác định.
T2: Thử đăng nhập mới.
T3: Thử refresh từ phiên đã tồn tại.
T4: Gọi API bằng access token trước thay đổi.
T5: Gọi API bằng token mới nếu còn được cấp.
T6: Kiểm tra phiên và cache ứng dụng.
```

Không tự sửa payload JWT để mô phỏng quyền đã đổi rồi bỏ qua chữ ký. Dùng token thật được phát trong môi trường thử nghiệm có kiểm soát.

### Những thay đổi cần thử

| Thay đổi | Điểm cần quan sát |
|---|---|
| Self-service đổi password | Credential cũ/mới và chính sách xử lý phiên của đường đó |
| Reset password qua khôi phục | Required actions, thông báo và phạm vi phiên bị tác động |
| Admin đặt lại password | Hành vi credential, phiên và xác thực mới |
| Bỏ role trực tiếp | Những nguồn kế thừa còn lại và token cũ |
| Bỏ group/composite | Quyền có hiệu lực cuối cùng, không chỉ phép gán trực tiếp |
| Cấp role đặc quyền | Mức xác thực và độ mới cần cho quyền mới |
| Vô hiệu hóa tài khoản | Đăng nhập mới, refresh và API xác minh cục bộ |
| Kết thúc phiên | Khả năng đăng nhập lại và ứng dụng nhận logout |
| Thu hồi tenant membership | Truy cập tài nguyên tenant bằng token cũ và cache |
| Nguồn ngoài đồng bộ lại | Không đảo ngược trạng thái mới ngoài ý muốn |
| Offline access | Cơ chế thu hồi và giới hạn riêng |

## 19. Xác định mục tiêu thời gian thu hồi

Một yêu cầu như “quyền phải mất hiệu lực nhanh” cần được chuyển thành mục tiêu có thể kiểm tra cho những API quan trọng.

Cần xem:

- Thời gian thay đổi tới nguồn có thẩm quyền.
- Độ trễ federation, provisioning hoặc cache.
- Thời hạn còn lại của token đã phát hành.
- Cơ chế API xác minh trạng thái hoặc quyền hiện tại.
- Phiên ứng dụng và dữ liệu quyền đã sao chép.
- Đường offline hoặc credential độc lập.

Không có một cấu hình timeout duy nhất thay thế toàn bộ phân tích này. Đo khoảng thời gian từ thay đổi tới lần cuối truy cập còn được chấp nhận theo từng đường.

Với dữ liệu ít nhạy cảm, một độ trễ được thiết kế có thể phù hợp. Với hành động đặc quyền, có thể cần cơ chế kiểm tra và thu hồi chặt hơn. Quyết định phải có chủ sở hữu nghiệp vụ và được hiện thực ở nơi thực thi.

## 20. Bằng chứng và vận hành

Một bản ghi thay đổi hữu ích trả lời:

```text
Ai yêu cầu, ai thực hiện và vì sao?
Đúng user ID, realm và phạm vi tenant nào?
Dữ liệu/credential/quyền nào đã thay đổi?
Phiên và những đường truy cập nào đã được xử lý?
Đăng nhập mới, refresh, token cũ và API được kiểm tra ra sao?
Còn bước nào lỗi hoặc đang chờ đồng bộ?
```

Không lưu password cũ/mới, token, cookie hoặc mã khôi phục trong bằng chứng. Hạn chế dữ liệu cá nhân và chỉ cho bên phù hợp đọc metadata phiên.

Tác vụ tự động cần trạng thái từng bước và khả năng chạy lại an toàn. Nếu vô hiệu hóa thành công nhưng ứng dụng chưa thu hồi API key, kết quả phải thể hiện phần chưa hoàn tất và tiếp tục xử lý, không mở lại tài khoản chỉ để đưa quy trình về trạng thái ban đầu.

## 21. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Đổi password luôn hủy hoặc luôn giữ mọi phiên | Kiểm tra từng đường thay đổi và cấu hình phiên thực tế |
| Bỏ một phép gán là chắc chắn hết role | Tìm mọi nguồn trực tiếp, group và composite |
| JWT tự cập nhật sau khi sửa quyền | Phân biệt snapshot token với trạng thái hiện tại |
| Vô hiệu hóa là mọi API biết ngay | Kiểm tra cơ chế xác minh và thu hồi tại API |
| Logout ngăn người dùng tạo phiên mới | Xử lý trạng thái và credential nếu mục tiêu yêu cầu |
| Role mới chứng minh MFA đã hoàn tất | Kiểm tra ngữ cảnh và độ mới độc lập |
| Introspection tự tính lại mọi quyền | Kiểm tra dữ liệu và ngữ nghĩa thực tế, kể cả cache |
| Xóa tài khoản xóa mọi dữ liệu và khóa ngoài hệ thống | Quản lý các nguồn và vòng đời riêng |
| Tạo lại cùng email là khôi phục cùng danh tính | Dùng quy trình liên kết có thẩm quyền |
| Sửa thủ công đủ dù có provisioning | Cập nhật nguồn và kiểm soát thứ tự sự kiện |

## 22. Câu hỏi tự đánh giá

1. Vì sao cùng một thay đổi có thể tác động khác nhau lên đăng nhập mới, refresh và access token cũ?
2. Những đường đổi password nào cần được kiểm tra riêng?
3. Tại sao thu hồi role trực tiếp chưa chắc làm role hết hiệu lực?
4. Khi cấp role mới trong phiên cũ, điều kiện xác thực nào có thể vẫn chưa đạt?
5. Vô hiệu hóa tài khoản khác kết thúc phiên ở mục tiêu nào?
6. Cache quyền của ứng dụng có thể làm token mới đúng nhưng hành vi vẫn sai thế nào?
7. Introspection có tự chứng minh mọi role đã được cập nhật về thời điểm hiện tại không?
8. Những đường truy cập nào thường nằm ngoài một phiên online Keycloak?
9. Một tác vụ provisioning cũ có thể đảo ngược ngừng sử dụng ra sao?
10. Cần đo gì để biết hệ thống đã đạt mục tiêu thời gian thu hồi?

Khi tài khoản thay đổi trong lúc phiên còn tồn tại, hãy kiểm tra từng đường truy cập thay vì suy từ một thuộc tính mới trong Keycloak. Credential, quyền, trạng thái, phiên và token có vai trò khác nhau. Phối hợp chúng với cache và nơi thực thi của ứng dụng giúp thay đổi có hiệu lực đúng phạm vi, đúng thời gian và có bằng chứng đối soát.