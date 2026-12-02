# Consent và cách trình bày thông tin được chia sẻ

Consent trong Keycloak là cơ chế để người dùng xem và chấp thuận việc một client yêu cầu các phạm vi thông tin theo cấu hình của hệ thống. Cơ chế này nối cấu hình kỹ thuật của scope và mapper với một quyết định mà người dùng có thể hiểu.

Một màn hình consent tốt phải mô tả đúng dữ liệu được chia sẻ, bên nhận và mục đích đã công bố. Nó không được dùng nhãn mơ hồ để che một tập claim rộng, cũng không được làm người dùng tưởng rằng chấp thuận thông tin hồ sơ đồng nghĩa được cấp thêm quyền nghiệp vụ.

Bài học thuộc chương **Scopes và mappers**, tập trung vào consent cho tích hợp OIDC trong Keycloak, cùng cách thiết kế nội dung, thay đổi phạm vi và kiểm chứng hành vi. Nội dung áp dụng cho nền tảng danh tính tập trung và nhiều loại ứng dụng, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Consent trả lời câu hỏi nào?

Ví dụ một ứng dụng học trực tuyến yêu cầu:

```text
Tên hiển thị
Địa chỉ email và trạng thái xác minh
Ngôn ngữ ưu tiên
```

Người dùng cần biết ứng dụng nào sẽ nhận các thông tin đó và thông tin phục vụ việc gì. Consent cung cấp một điểm tương tác để quyết định tiếp tục hay từ chối theo luồng được triển khai.

Cần tách ba quyết định:

| Quyết định | Ví dụ | Ai hoặc thành phần nào quản lý? |
|---|---|---|
| Danh tính được xác thực chưa? | Người dùng vừa đăng nhập thành công | Luồng xác thực và IdP |
| Người dùng chấp thuận phạm vi chia sẻ chưa? | Đồng ý chia sẻ email với client | Cơ chế consent theo cấu hình |
| Chủ thể được làm gì? | Được sửa khóa học nào | Role, policy và điểm thực thi quyền |

Người dùng bấm đồng ý chia sẻ email không tự trở thành quản trị viên. Ngược lại, có role chỉnh sửa không tự chứng minh họ đã chấp thuận mọi mục đích sử dụng dữ liệu của một client bên ngoài.

## 2. Các cấu hình Keycloak tham gia

### 2.1. Yêu cầu consent ở cấp client

Client OIDC có thiết lập yêu cầu consent theo khả năng của phiên bản. Khi bật, Keycloak có thể yêu cầu người dùng chấp thuận các phạm vi liên quan trong quá trình đăng nhập/cấp phép, có xét chấp thuận đã được lưu và các tham số giao thức.

Tên và vị trí thiết lập có thể thay đổi theo giao diện. Cần kiểm tra đúng client và realm thay vì chỉ nhìn cấu hình mặc định ở nơi khác.

Bật consent không tự làm tập dữ liệu được chia sẻ nhỏ hơn. Dữ liệu vẫn do client scope, mapper và chính sách phát hành quyết định.

### 2.2. Hiển thị client scope trên màn hình consent

Client scope có thể có lựa chọn như **Display on consent screen** và nội dung **Consent screen text**. Chúng giúp biến tên kỹ thuật thành thông tin người dùng đọc được.

Ví dụ:

```text
Tên kỹ thuật: learning-contact
Nội dung hiển thị: Chia sẻ địa chỉ email và trạng thái xác minh với ứng dụng
```

Tên kỹ thuật phục vụ cấu hình và yêu cầu giao thức. Nội dung hiển thị phải giải thích đúng ý nghĩa cho người dùng, không nhất thiết lặp nguyên chuỗi tên scope.

### 2.3. Mapper quyết định dữ liệu thực tế

Nếu scope `learning-contact` có mapper phát email, email verification và số điện thoại, nhưng màn hình chỉ ghi `Chia sẻ email`, nội dung consent không còn phản ánh đầy đủ phạm vi đã cấu hình.

Do đó, phải review consent text cùng mapper, không coi đây là phần dịch thuật được làm độc lập sau cùng.

## 3. Bốn điều khiển dễ bị nhầm

| Cấu hình | Điều nó quyết định | Điều nó không tự quyết định |
|---|---|---|
| Default hoặc optional client scope | Scope áp dụng mặc định hay cần được yêu cầu theo cơ chế tương ứng | Người dùng chắc chắn thấy một dòng consent cụ thể |
| Display on consent screen | Scope có được trình bày theo cấu hình consent không | Mapper có ngừng phát claim khi scope bị ẩn không |
| Consent screen text | Cách mô tả scope cho người dùng | Dữ liệu nguồn, loại claim hoặc quyền của người dùng |
| Include in token scope theo cấu hình | Tên scope có được biểu diễn trong claim scope không | Toàn bộ nội dung màn hình consent hoặc mọi claim được phát |

Ẩn một scope khỏi màn hình không làm dữ liệu của scope đó tự ngừng được phát. Đổi câu mô tả không làm API đổi cách sử dụng dữ liệu. Cần quản lý từng lớp đúng trách nhiệm.

### 3.1. Default scope vẫn cần được mô tả trung thực

Một scope được áp dụng mặc định có thể cung cấp dữ liệu mà ứng dụng luôn cần. Điều đó không làm nó trở thành thông tin không đáng kể hoặc không cần được xem xét trong thiết kế chia sẻ dữ liệu.

### 3.2. Optional scope không tự tạo quyền mới

Client yêu cầu một optional scope không đồng nghĩa người dùng chắc chắn được dùng scope đó. Keycloak còn kiểm tra scope được gắn với client và các điều kiện áp dụng liên quan.

Dù scope được áp dụng và người dùng chấp thuận, role hoặc permission nghiệp vụ vẫn cần được cấp và thực thi riêng.

## 4. Từ yêu cầu đăng nhập tới màn hình consent

Luồng khái quát:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant K as Keycloak
    C->>K: Yêu cầu đăng nhập với tập scope
    K->>K: Kiểm tra client và phạm vi áp dụng
    K->>U: Xác thực nếu cần
    K->>K: Đối chiếu chấp thuận đã lưu
    K->>U: Hiển thị consent khi cần tương tác
    U->>K: Chấp thuận hoặc từ chối
    alt Chấp thuận và đáp ứng điều kiện
        K-->>C: Kết quả giao thức để tiếp tục cấp token
    else Từ chối
        K-->>C: Kết quả lỗi theo giao thức
    end
```

Luồng thực tế còn phụ thuộc session, tham số request, client policy và phiên bản. Nếu đã có chấp thuận phù hợp, người dùng có thể không thấy lại cùng màn hình ở mọi lần đăng nhập.

Không dùng việc `lần này không có màn hình` làm bằng chứng rằng consent bị tắt hoặc dữ liệu không được chia sẻ. Cần xem trạng thái đã lưu và cấu hình scope.

## 5. Viết nội dung mà người dùng hiểu được

### 5.1. Gọi đúng bên nhận

Tên ứng dụng phải giúp người dùng nhận ra bên đang yêu cầu thông tin. Một Client ID như `prod-web-03` không phải nhãn phù hợp để người dùng đánh giá.

Tên hiển thị, thông tin ứng dụng và liên kết hỗ trợ nếu được sử dụng cần thuộc phạm vi quản trị tin cậy. Không để một client chưa được kiểm tra tự mạo danh tên của ứng dụng nội bộ quan trọng.

### 5.2. Mô tả nhóm dữ liệu cụ thể

So sánh:

| Cách diễn đạt | Vấn đề hoặc giá trị |
|---|---|
| `Thông tin cơ bản` | Quá rộng nếu không giải thích trường nào |
| `Dữ liệu profile` | Dùng thuật ngữ kỹ thuật thay cho nội dung |
| `Tên hiển thị và ngôn ngữ ưu tiên` | Cho người dùng biết nhóm thông tin cụ thể |
| `Email và trạng thái xác minh email` | Phân biệt địa chỉ với trạng thái được phát |
| `Mã tổ chức và phòng ban` | Cần chỉ rõ nếu những dữ liệu này thật sự được chia sẻ |

Không đưa tên database field hoặc đường dẫn JSON dài vào nội dung chính nếu người dùng không cần hiểu cấu trúc kỹ thuật.

### 5.3. Nêu mục đích đã được ứng dụng công bố

Ví dụ nội dung phù hợp có thể là:

```text
Chia sẻ tên hiển thị và ngôn ngữ ưu tiên để ứng dụng cá nhân hóa giao diện.
```

Hoặc:

```text
Chia sẻ địa chỉ email và trạng thái xác minh để ứng dụng liên hệ về tài khoản.
```

Các câu trên phải khớp với mục đích thật của sản phẩm. Keycloak có thể hiển thị lời mô tả, nhưng không tự giám sát mọi cách một ứng dụng tiếp tục sử dụng dữ liệu sau khi nhận.

### 5.4. Tránh lời hứa vượt khả năng thực thi

Không viết `Thông tin không bao giờ được lưu` nếu ứng dụng thực tế lưu vào hồ sơ. Không viết `Thu hồi sẽ xóa ngay mọi dữ liệu` nếu hệ thống chỉ gỡ một chấp thuận trong Keycloak.

Các nội dung về sử dụng, lưu giữ hoặc xử lý dữ liệu phải được chủ sở hữu ứng dụng xác nhận và có quy trình thực hiện tương ứng.

## 6. Mô tả các nhóm phạm vi khác nhau

### 6.1. Hồ sơ và liên hệ

Nên phân biệt tên hiển thị, email, số điện thoại và các dữ liệu nhạy cảm hơn. Không gom một mapper vừa phát tên vừa phát toàn bộ thông tin nhân sự dưới cùng nhãn ngắn mang nghĩa vô hại.

### 6.2. Tổ chức và tư cách thành viên

Nếu chia sẻ mã tổ chức, phòng ban hoặc group, người dùng cần được giải thích theo nghĩa dễ hiểu. Danh sách group path có thể tiết lộ cấu trúc nội bộ mà một ứng dụng không cần biết.

Việc chia sẻ group cũng không tự chứng minh ứng dụng đã thực thi đúng cách ly tenant. Consent không thay thế kiểm soát quyền trên tài nguyên.

### 6.3. Truy cập ngoại tuyến

Nếu hệ thống hỗ trợ và cho phép `offline_access`, cần mô tả đúng khả năng tiếp tục truy cập theo chính sách ngoại tuyến, kể cả khi không còn tương tác đăng nhập thông thường.

Không dùng nhãn `Giữ tôi đăng nhập` nếu hành vi thực tế còn cho phép tác vụ nền có phạm vi rộng hơn điều người dùng hiểu. Cũng không nói `truy cập vĩnh viễn`: thời hạn, thu hồi và điều kiện sử dụng phụ thuộc cấu hình.

### 6.4. Quyền của ứng dụng và dữ liệu đã nhận

Nếu scope gắn với khả năng gọi một API, cần giải thích tác động theo hợp đồng thực tế. Không chỉ liệt kê tên `api-access` mà bỏ qua nhóm dữ liệu hoặc hoạt động ứng dụng có thể thực hiện.

Tuy nhiên, không diễn đạt như thể consent tự cấp cho người dùng quyền mà họ chưa có. Quyền cuối cùng phải được giới hạn bằng role, policy, audience và điều kiện tài nguyên.

## 7. Chia scope theo mục đích có thể giải thích

Một scope khổng lồ gồm email, group, mã nhân viên và thông tin liên hệ chi tiết khó mô tả ngắn gọn. Chia scope theo nhóm mục đích giúp cấu hình và trải nghiệm dễ hiểu hơn.

Ví dụ:

```text
learning-profile
  Tên hiển thị và ngôn ngữ ưu tiên

learning-contact
  Email và trạng thái xác minh email

organization-context
  Thông tin tổ chức cần cho tích hợp đã xác định
```

Không nên chia nhỏ đến mức người dùng phải đọc hàng chục dòng tương tự nhau. Mỗi scope cần có lý do tồn tại, bên sở hữu và tập mapper dễ kiểm kê.

Trước khi thêm claim vào một scope dùng chung, cần hỏi liệu mô tả hiện tại còn đúng và tất cả client đang dùng scope có cần dữ liệu mới không.

## 8. Ví dụ cấu hình client scope

Đoạn JSON sau minh họa các thuộc tính trình bày của một client scope OIDC, không phải toàn bộ cấu hình chia sẻ dữ liệu:

```json
{
  "name": "learning-contact",
  "protocol": "openid-connect",
  "attributes": {
    "display.on.consent.screen": "true",
    "consent.screen.text": "Chia sẻ địa chỉ email và trạng thái xác minh với ứng dụng",
    "include.in.token.scope": "true"
  }
}
```

Cấu hình này không tự tạo mapper email, không tự gắn scope với client và không tự bật yêu cầu consent trên client. Các phần đó cần được cấu hình riêng theo phiên bản và kiến trúc.

Trên Admin Console, kiểm tra các lựa chọn tương ứng trong client scope và client. Nếu cần đa ngôn ngữ, dùng cơ chế bản dịch/message key mà theme và phiên bản hỗ trợ, rồi kiểm tra nội dung hiển thị thật.

Không trông chờ tên claim kỹ thuật được tự động dịch thành một lời giải thích đầy đủ về mục đích chia sẻ.

## 9. Chấp thuận đã lưu và thay đổi phạm vi

### 9.1. Không nhất thiết hỏi lại ở mọi lần đăng nhập

Keycloak có thể lưu trạng thái chấp thuận gắn với người dùng và client/phạm vi theo cơ chế của phiên bản. Khi yêu cầu sau phù hợp với chấp thuận hiện có, màn hình có thể không xuất hiện lại.

Điều này giảm thao tác lặp, nhưng đòi hỏi quy trình quản lý thay đổi dữ liệu được chia sẻ.

### 9.2. Thêm mapper vào scope cũ cần được review riêng

Giả sử người dùng đã chấp thuận scope `learning-contact` khi scope chỉ phát email. Sau đó quản trị viên thêm số điện thoại vào cùng scope.

Không được giả định hệ thống tự nhận biết đây là một mục đích chia sẻ mới và buộc mọi người chấp thuận lại. Chấp thuận có thể được quản lý theo scope thay vì một snapshot đầy đủ của từng mapper và từng câu mô tả.

Cần xác định:

- Mô tả hiện tại có còn đúng không?
- Dữ liệu mới có cùng mục đích và phạm vi đã công bố không?
- Có cần scope mới hoặc một đợt tương tác lại không?
- Hành vi với chấp thuận cũ trên phiên bản đang dùng là gì?

Đổi consent text cũng không phải một cơ chế bảo đảm tất cả người dùng đã đọc lại. Nếu cần tương tác lại, phải thiết kế và kiểm thử luồng cụ thể.

### 9.3. Dùng tham số giao thức đúng mục đích

Trong OIDC, `prompt=consent` có thể được dùng để yêu cầu tương tác consent theo khả năng và điều kiện triển khai. Nó không tự xin thêm role, không thay đổi tập mapper và không chứng minh một lần xác thực mới vừa diễn ra.

`prompt=none` yêu cầu luồng không tương tác; nếu hệ thống cần người dùng chấp thuận, ứng dụng phải xử lý lỗi cần tương tác theo giao thức, thay vì tự coi như đã đồng ý hoặc lặp silent request vô hạn.

Consent và xác thực lại là hai nhu cầu khác nhau. Một hành động nhạy cảm có thể cần chính sách xác thực phù hợp ngay cả khi người dùng đã chấp thuận phạm vi chia sẻ.

## 10. Xử lý từ chối mà không gây vòng lặp

Khi người dùng từ chối, client có thể nhận kết quả lỗi theo giao thức, chẳng hạn `access_denied` trong tình huống tương ứng. Client phải kiểm tra tương quan giao dịch và hiển thị trạng thái có thể hiểu được.

Một trải nghiệm phù hợp nên:

- Cho biết đăng nhập/cấp phép chưa hoàn tất vì chưa được chấp thuận.
- Cho phép quay lại điểm an toàn trong ứng dụng.
- Giải thích chức năng nào cần phạm vi đó nếu có thể.
- Tránh tự điều hướng lại ngay vào cùng màn hình vô hạn.

Nếu scope thật sự tùy chọn cho một chức năng bổ sung, sản phẩm có thể thiết kế trải nghiệm hạn chế chức năng khi người dùng không chấp thuận. Nếu scope cần cho toàn bộ ứng dụng, phải trình bày điều đó trung thực thay vì gọi nó là tùy chọn.

Không thu thập một nút đồng ý riêng ở frontend rồi tự coi là thay thế hoàn toàn trạng thái consent tại Keycloak. Hai cơ chế chỉ liên kết được khi có thiết kế và bằng chứng tương ứng.

## 11. Thu hồi consent và giới hạn của việc thu hồi

Nếu Account Console và quyền/cấu hình cho phép, người dùng có thể xem hoặc thu hồi chấp thuận liên quan đến ứng dụng. Giao diện và hành động cụ thể thay đổi theo phiên bản.

Cần phân biệt:

| Kết quả | Có được bảo đảm chỉ bằng việc gỡ consent không? |
|---|---|
| Trạng thái chấp thuận được cập nhật theo thao tác | Cần xác nhận kết quả lưu thực tế |
| Những lần cấp phép tiếp theo cần tương tác lại theo chính sách | Phụ thuộc luồng và cấu hình |
| Tất cả phiên client và refresh token đều bị xử lý giống nhau | Không nên giả định; kiểm tra hành động cụ thể |
| JWT đã phát mất hiệu lực tức thì ở mọi API | Không |
| Ứng dụng xóa dữ liệu đã nhận | Không tự động |
| Role/group của người dùng bị gỡ | Không tự động |

Một nút thu hồi không nên được mô tả như xóa toàn bộ tài khoản hoặc dữ liệu ở mọi hệ thống. Nếu sản phẩm cung cấp yêu cầu xóa dữ liệu, cần có quy trình điều phối riêng và trạng thái riêng.

Sau thu hồi, kiểm tra hành vi đăng nhập lại, cấp token mới và sử dụng token cũ theo thiết kế. Không chỉ nhìn thông báo thành công trong giao diện.

## 12. Consent giữa Keycloak và IdP bên ngoài

Trong mô hình identity brokering, người dùng có thể gặp hai lớp chia sẻ:

```text
IdP ngoài → Keycloak
Keycloak → ứng dụng đích
```

Consent tại IdP ngoài có thể liên quan dữ liệu IdP cung cấp cho Keycloak. Consent tại Keycloak liên quan phạm vi Keycloak cung cấp cho client. Hai màn hình không tự thay thế cho nhau.

Khi viết hướng dẫn, cần gọi đúng bên nhận ở từng bước. Không làm người dùng tưởng đang chấp thuận cho Keycloak nhưng thực tế client đích có tên khác, hoặc tưởng thu hồi ở một lớp đã thu hồi mọi liên kết ở lớp còn lại.

Dữ liệu phát xuống ứng dụng còn phụ thuộc mapping từ IdP vào hồ sơ và mapper từ hồ sơ ra token. Mô tả consent cần phản ánh đường đi thực tế này.

## 13. Ứng dụng nội bộ, bên ngoài và danh tính máy

Không phải mọi loại client đều cần cùng trải nghiệm consent.

| Ngữ cảnh | Điều cần thiết kế |
|---|---|
| Ứng dụng nội bộ đã được tổ chức quản trị | Tập dữ liệu cần thiết, mức tin cậy, cách thông báo và chính sách tương tác |
| Ứng dụng tích hợp bên ngoài | Danh tính bên nhận rõ, scope giới hạn, nội dung dễ hiểu và khả năng thu hồi |
| Ứng dụng có chức năng bổ sung tùy chọn | Yêu cầu scope khi cần và hành vi khi người dùng từ chối |
| Service account/client credentials | Quyền máy được quản trị; không giả lập một lần chấp thuận của người dùng không tồn tại |

Tắt màn hình consent cho một client không làm nghĩa vụ thiết kế dữ liệu và giới hạn quyền biến mất. Bật màn hình cũng không làm một client chưa được kiểm tra trở nên đáng tin cậy.

Việc cho phép đăng ký client, chỉnh tên hiển thị, thêm mapper và thay scope nhạy cảm cần thuộc phạm vi quản trị được kiểm soát.

## 14. Kiểm chứng nội dung và hành vi

Nên kiểm tra bằng tài khoản thử nghiệm chưa có chấp thuận cũ, sau đó kiểm tra thêm tài khoản đã chấp thuận.

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Lần đầu yêu cầu scope có consent | Hiển thị đúng tên ứng dụng và nhóm thông tin |
| Chấp thuận rồi đăng nhập lại | Hành vi tái sử dụng chấp thuận phù hợp cấu hình |
| Từ chối consent | Client xử lý lỗi an toàn, không lặp chuyển hướng |
| Optional scope không được yêu cầu | Không mô tả như đang chia sẻ phạm vi chưa áp dụng |
| Scope bị ẩn khỏi màn hình | Hiểu rõ mapper vẫn có thể phát dữ liệu khi scope áp dụng |
| Sửa mapper trong scope đã chấp thuận | Không giả định tự hỏi lại; xác nhận và xử lý theo kế hoạch |
| Yêu cầu prompt consent | Hành vi tương tác phù hợp, không nhầm với cấp role hoặc xác thực mới |
| Silent request gặp nhu cầu tương tác | Client xử lý lỗi theo giao thức và chuyển sang luồng phù hợp |
| Thu hồi chấp thuận | Trạng thái và các lần cấp token sau được kiểm tra riêng |
| Token cũ tiếp tục được gửi | Hành vi khớp với chính sách thời hạn/thu hồi |
| Chuyển ngôn ngữ | Nội dung dịch đủ nghĩa và không lộ message key ngoài ý muốn |
| Có IdP bên ngoài | Người dùng hiểu mỗi lớp đang chia sẻ với bên nào |

Ngoài ảnh màn hình, cần kiểm tra token và UserInfo thực tế. Nếu nội dung consent nói chia sẻ hai nhóm dữ liệu nhưng token/UserInfo phát thêm một nhóm, phải sửa phạm vi hoặc mô tả cho khớp trước khi bàn giao.

## 15. Quan sát và bằng chứng vận hành

Tùy cấu hình sự kiện và phiên bản, hệ thống có thể ghi nhận hoạt động cấp, cập nhật hoặc thu hồi chấp thuận. Cần bật chức năng liên quan theo nhu cầu, phân quyền truy cập và thời hạn lưu giữ phù hợp.

Bằng chứng vận hành có thể gồm:

```text
Realm, client và chủ thể được định danh đúng
Tập scope trong yêu cầu và scope áp dụng
Phiên bản cấu hình/nội dung consent
Kết quả chấp thuận, từ chối hoặc thu hồi
Thời điểm và mã tương quan
Kết quả kiểm tra token sau thay đổi
```

Không cần ghi toàn bộ token, profile hoặc giá trị claim nhạy cảm chỉ để chứng minh một màn hình đã xuất hiện. Việc log dư thừa có thể tạo thêm một nơi dữ liệu bị chia sẻ ngoài ý muốn.

Một lịch sử consent kỹ thuật cũng không tự chứng minh mọi câu mô tả mục đích sử dụng của ứng dụng đã được thực thi. Đội ứng dụng phải chịu trách nhiệm cho hành vi sau khi nhận dữ liệu.

## 16. Bài thực hành

Trong realm thử nghiệm:

1. Tạo một client có yêu cầu consent theo chức năng của phiên bản.
2. Gắn một scope cung cấp tên hiển thị và một optional scope cung cấp thông tin liên hệ.
3. Viết nội dung tiếng Việt cụ thể, khớp từng nhóm mapper.
4. Đăng nhập bằng tài khoản mới, quan sát và từ chối một lần.
5. Đăng nhập lại, chấp thuận và kiểm tra token/UserInfo.
6. So sánh lần đăng nhập sau với trạng thái chấp thuận đã lưu.
7. Thay đổi mapper trong môi trường thử nghiệm để quan sát tác động đến chấp thuận cũ.
8. Thu hồi qua chức năng được hỗ trợ rồi kiểm tra lần cấp phép tiếp theo.
9. Kiểm tra token cũ và dữ liệu ứng dụng đã lưu để phân biệt thu hồi consent với thu hồi truy cập và xóa dữ liệu.

Kết quả cần đạt là mô tả được chính xác ai nhận dữ liệu gì, do cấu hình nào phát và người dùng đang chấp thuận điều gì. Consent có giá trị khi nội dung hiển thị, phạm vi kỹ thuật và hành vi thực tế của ứng dụng cùng phản ánh một hợp đồng rõ ràng.