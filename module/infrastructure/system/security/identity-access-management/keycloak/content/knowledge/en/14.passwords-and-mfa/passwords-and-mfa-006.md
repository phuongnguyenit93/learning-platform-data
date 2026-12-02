# RP ID, origin và ảnh hưởng của hostname đến WebAuthn

Một hệ thống Keycloak có thể xác thực bằng WebAuthn bình thường ở tên miền cũ nhưng mất khả năng dùng credential sau khi đổi hostname. DNS vẫn trỏ đúng máy chủ, chứng chỉ TLS vẫn hợp lệ và mật khẩu vẫn đăng nhập được. Điều đó chưa đủ để WebAuthn tiếp tục hoạt động, vì credential còn được ràng buộc với **RP ID** và kết quả xác thực phải được kiểm tra theo **origin** của nơi thực hiện thao tác.

Hostname của nền tảng danh tính vì thế là một phần của thiết kế bảo mật và vòng đời credential. Trước khi triển khai passkey hoặc khóa bảo mật cho người dùng, cần xác định tên miền công khai ổn định, cấu hình reverse proxy và kế hoạch khi thay đổi địa chỉ.

Bài học giải thích các ràng buộc này trong Keycloak, áp dụng cho ứng dụng và hạ tầng ở nhiều ngôn ngữ, không phụ thuộc framework tích hợp.

## 1. Hai nghĩa khác nhau của Relying Party

Trong hệ thống đăng nhập OIDC, ứng dụng thường là relying party đối với nhà cung cấp danh tính. Ví dụ, cổng học tập tin kết quả đăng nhập do Keycloak trả về.

Trong ceremony WebAuthn do trang Keycloak thực hiện, **Keycloak là WebAuthn relying party**. Nó yêu cầu tạo hoặc dùng public key credential và xác minh phản hồi từ trình duyệt cùng authenticator. Tài liệu Keycloak xác định vai trò này một cách tường minh. [WebAuthn trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Ví dụ:

```text
Ứng dụng học tập: https://learn.example.com
Keycloak:        https://sso.example.com
```

Người dùng được chuyển từ ứng dụng sang trang Keycloak. Nếu API WebAuthn được gọi trên trang Keycloak tại `https://sso.example.com`, origin liên quan là origin của trang đó, không tự động là `https://learn.example.com`.

Nhầm hai vai trò có thể dẫn đến cấu hình RP ID theo domain ứng dụng, dù ceremony thực tế diễn ra trên một domain khác.

```mermaid
flowchart LR
    App[Ứng dụng OIDC\nlearn.example.com] --> KC[Trang Keycloak\nsso.example.com]
    KC --> Browser[WebAuthn API trong trình duyệt]
    Browser --> Auth[Authenticator hoặc nền tảng passkey]
    Auth --> Browser
    Browser --> KC
    KC --> App
```

## 2. Origin là scheme, host và port

Với URL:

```text
https://sso.example.com:8443/realms/academy/account
```

origin tương ứng là:

```text
https://sso.example.com:8443
```

Đường dẫn `/realms/academy/account` không thuộc origin. Query string và fragment cũng không thuộc origin.

| URL | Origin theo cấu trúc |
|---|---|
| `https://sso.example.com/login` | `https://sso.example.com` |
| `https://sso.example.com/realms/academy` | `https://sso.example.com` |
| `https://sso.example.com:8443/login` | `https://sso.example.com:8443` |
| `https://login.example.com/login` | `https://login.example.com` |
| `http://sso.example.com/login` | `http://sso.example.com` |

Hai URL cùng host nhưng khác scheme hoặc port không mặc nhiên có cùng origin. Với port mặc định của scheme, cần so sánh theo dạng chuẩn hóa của URL và cách trình duyệt biểu diễn origin, không chỉ so chuỗi URL do người dùng gõ.

Trong WebAuthn, dữ liệu phía client có thông tin origin. Bên xác minh cần kiểm tra origin của ceremony nằm trong phạm vi được tin cậy. Có chữ ký hợp lệ bằng một public key chưa đủ nếu bỏ qua nguồn gốc và ngữ cảnh của thao tác.

## 3. RP ID xác định phạm vi credential

RP ID là một tên miền dùng để xác định WebAuthn relying party. Nó **không có scheme, port hoặc path**.

Ví dụ các RP ID về mặt hình thức:

```text
sso.example.com
example.com
```

Các giá trị sau không phải cách điền RP ID đúng:

```text
https://sso.example.com
sso.example.com:8443
sso.example.com/realms/academy
```

Theo quy tắc cơ sở của WebAuthn, RP ID phải bằng effective domain của origin gọi API hoặc là một registrable domain suffix phù hợp. Với origin `https://sso.example.com`, `sso.example.com` hoặc `example.com` có thể phù hợp, còn `com` hoặc `login.example.com` không phù hợp theo quy tắc này. Credential được tạo cho một RP ID gắn với RP ID đó khi sử dụng. [Đặc tả WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/).

### Domain cha không có nghĩa public suffix

Một tên miền cấp cha hợp lệ cần thuộc phạm vi mà relying party có thể kiểm soát. Không thể chọn một public suffix như `com` hoặc `co.uk` làm phạm vi credential chung cho mọi tổ chức ở bên dưới.

Ví dụ với `sso.example.co.uk`, có thể đánh giá `example.co.uk` như domain đăng ký liên quan, nhưng không được đơn giản bỏ dần từng nhãn rồi coi mọi phần còn lại đều hợp lệ.

Đừng tự viết phép kiểm tra kiểu `hostname.endsWith(rpId)` để thay quy tắc chuẩn. Cách này có thể chấp nhận các tên không nằm trong đúng quan hệ nhãn domain hoặc bỏ qua public suffix.

### Bối cảnh bảo mật của trình duyệt

WebAuthn trên web cần ngữ cảnh phù hợp, thông thường là HTTPS. Một số ngoại lệ phát triển cục bộ như localhost được tiêu chuẩn và trình duyệt xử lý riêng; không dùng kết quả chạy được ở localhost làm bằng chứng rằng hostname HTTP bất kỳ sẽ dùng được trong triển khai thật.

## 4. RP ID và origin được ràng buộc ở hai lớp

Trong một lần xác thực WebAuthn, authenticator data có giá trị liên quan đến hash của RP ID. Dữ liệu client chứa challenge và origin; các thành phần được đưa vào cơ chế chữ ký và xác minh của giao thức.

Mô hình cần nhớ là:

```text
RP ID
  → phạm vi credential và giá trị được kiểm tra trong authenticator data

Origin
  → nơi ceremony được gọi, phải thuộc nguồn gốc được bên xác minh chấp nhận

Challenge
  → liên kết phản hồi với yêu cầu hiện tại
```

Các kiểm tra còn bao gồm chữ ký, credential được đăng ký và các yêu cầu hiện diện hoặc xác minh người dùng phù hợp. Không tự triển khai bộ xác minh bằng cách chỉ đọc origin rồi tin kết quả.

Một credential có public key được lưu ở phía relying party và private key được sử dụng bởi authenticator hoặc nền tảng quản lý credential. WebAuthn không gửi private key về Keycloak qua ceremony. Việc nền tảng passkey có cơ chế đồng bộ riêng không làm mất ràng buộc RP ID của credential.

### Hai kiểm tra không thay thế nhau

Cho phép thêm một origin ở phía máy chủ không tự làm trình duyệt chấp nhận RP ID không hợp lệ cho origin đó. Ngược lại, trình duyệt cho phép gọi API với một RP ID không có nghĩa Keycloak nên chấp nhận mọi origin có cùng domain cha.

Để một ceremony hợp lệ, cần cả điều kiện ở trình duyệt/authenticator và bộ xác minh phía Keycloak được đáp ứng.

## 5. Các lựa chọn RP ID trong Keycloak

Keycloak có cấu hình Relying Party ID trong WebAuthn policy theo realm. Tài liệu mô tả khi trường này để trống, Keycloak dùng host của base URL làm RP ID. Relying Party Entity Name là tên hiển thị cho con người, không phải ràng buộc domain thay cho RP ID. [WebAuthn policy của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Ví dụ thiết kế A:

```text
Hostname công khai: https://sso.example.com
RP ID:              sso.example.com
```

Phạm vi bám sát hostname SSO. Khi chuyển sang `login.example.com`, RP ID cũ không còn thỏa quy tắc domain cơ sở đối với hostname mới, trừ khi có cơ chế mở rộng được hỗ trợ và triển khai riêng.

Ví dụ thiết kế B:

```text
Hostname công khai ban đầu: https://sso.example.com
RP ID:                       example.com
Hostname tương lai:          https://login.example.com
```

RP ID vẫn có thể hợp lệ theo quy tắc domain ở cả hai hostname. Tuy nhiên, cần giữ nguyên RP ID, cấu hình origin tin cậy và xác minh các điều kiện tích hợp khác. Chọn domain cha không tự hoàn tất việc di trú.

### Phạm vi rộng cần đi cùng quản trị domain

Chọn `example.com` thay vì `sso.example.com` mở rộng các origin có thể đáp ứng quy tắc domain của trình duyệt. Điều đó làm việc quản trị subdomain, mã thực thi trên các trang tin cậy và chính sách origin của relying party trở nên quan trọng hơn.

Không chọn domain cha chỉ vì “để sau này đỡ phải nghĩ”. Cần cân nhắc phạm vi sở hữu, khả năng bị chiếm subdomain, môi trường thử nghiệm và nhu cầu đổi hostname thực tế.

### Kiểm tra đúng loại policy

Một triển khai có thể dùng WebAuthn cho yếu tố thứ hai hoặc cho passwordless/passkey theo các policy tương ứng. Khi chẩn đoán hoặc chuyển hostname, xác nhận đúng policy và loại credential mà đường đăng nhập đang dùng. Sửa một policy không chứng minh policy còn lại đã được cập nhật theo ý định.

## 6. Hostname công khai khác hostname nội bộ

Một sơ đồ reverse proxy điển hình:

```text
Trình duyệt
  https://sso.example.com
        ↓
Reverse proxy kết thúc TLS
        ↓
Keycloak nội bộ
  http://keycloak.internal:8080
```

Origin mà người dùng thực hiện ceremony là origin công khai. `keycloak.internal` là địa chỉ kết nối của hạ tầng, không phải RP ID nên chọn chỉ vì đó là tên container hoặc service.

Nếu Keycloak nhận diện sai scheme, host hoặc port do cấu hình hostname/proxy, request được tạo hoặc kết quả xác minh origin có thể không khớp với trải nghiệm trình duyệt.

Tài liệu hostname của Keycloak khuyến nghị cấu hình hostname tường minh và mô tả việc dùng URL đầy đủ khi cần cố định scheme, port hoặc context path. [Cấu hình hostname Keycloak](https://www.keycloak.org/server/hostname).

Ví dụ phần cấu hình liên quan, dành cho một mô hình đã xác định là proxy kết thúc TLS:

```text
hostname=https://sso.example.com
proxy-headers=xforwarded
http-enabled=true
```

Đây chỉ là phần minh họa những tham số liên quan đến mô hình trên, không phải cấu hình production hoàn chỉnh. `http-enabled=true` ở đây phục vụ kết nối nội bộ từ proxy; địa chỉ công khai của trình duyệt vẫn là HTTPS.

Cần bảo đảm proxy thực sự ghi đè các header được tin và người gửi không thể tự cung cấp header giả để ảnh hưởng cách Keycloak nhận diện yêu cầu. Chế độ proxy khác, như TLS passthrough, có yêu cầu khác; không chép cấu hình header của mô hình này sang mọi topology. [Cấu hình reverse proxy Keycloak](https://www.keycloak.org/server/reverseproxy).

### Không dùng hostname động để né lỗi

Nếu credential gặp lỗi vì hostname công khai chưa thống nhất, cho phép hệ thống tin tùy ý Host hoặc X-Forwarded-Host có thể làm mất ranh giới tin cậy thay vì sửa nguyên nhân.

Hãy xác định một địa chỉ công khai chuẩn, đường proxy thực tế và phạm vi nguồn header tin cậy. Sau đó xác minh từ trình duyệt và từ cấu hình máy chủ, thay vì chỉ kiểm tra hostname mà process nội bộ nhìn thấy.

## 7. Những thay đổi nào làm origin hoặc RP ID đổi?

| Thay đổi | Origin | RP ID đã gắn credential | Điều cần xử lý |
|---|---|---|---|
| Đổi IP phía sau cùng hostname | Thường giữ nguyên | Giữ nguyên | DNS, TLS, tuyến mạng và dịch vụ |
| Đổi chứng chỉ nhưng giữ tên hợp lệ | Giữ nguyên | Giữ nguyên | Chuỗi tin cậy TLS |
| Đổi path từ `/auth` sang `/` | Không đổi nếu scheme-host-port giữ nguyên | Không tự đổi | URL Keycloak, issuer/client và proxy theo cấu hình |
| Đổi port công khai | Đổi nếu port khác theo chuẩn origin | Domain RP ID có thể giữ nguyên | Origin tin cậy và cấu hình URL |
| Đổi `sso` sang `login` dưới cùng domain cha | Đổi | Credential cũ vẫn giữ RP ID cũ | Đánh giá RP ID cũ có còn hợp lệ và được dùng không |
| Đổi sang một domain đăng ký khác | Đổi | Không tự chuyển sang RP ID mới | Kế hoạch credential hoặc cơ chế mở rộng có hỗ trợ |
| Chỉ đổi RP Entity Name | Không tự đổi | Không tự đổi | Tên hiển thị, không phải di trú credential |

Một CNAME từ hostname mới về hostname cũ không làm hai origin thành một. Hai tên cùng đi đến một IP hoặc cùng có trên chứng chỉ TLS cũng không biến thành cùng RP ID.

Đường dẫn realm không nằm trong RP ID. Vì vậy, thay `/realms/academy` thành `/realms/other` không tạo ra một RP ID riêng chỉ nhờ path. Sự tách biệt tài khoản và credential giữa realm còn thuộc trách nhiệm quản lý và xác minh của Keycloak.

## 8. Đổi RP ID khác với đổi nơi lưu public key

Giả sử credential được đăng ký với RP ID `sso.example.com`. Authenticator giữ credential trong phạm vi đó. Đổi trường RP ID của realm sang `example.com` không tự viết lại credential trong authenticator.

Ngay cả khi có thể đổi một bản ghi ở phía máy chủ, nó cũng không biến credential cũ thành credential mới đúng phạm vi. Mối liên kết mật mã và hành vi chọn credential ở phía authenticator vẫn phải được tôn trọng.

Một kế hoạch đổi RP ID thường cần cơ chế đăng ký credential mới trong khi người dùng còn một đường xác thực được chấp nhận. Trước khi xóa credential cũ, phải kiểm tra credential mới thực sự hoạt động ở môi trường đích.

### Giữ hostname cũ có thể là một lựa chọn kiến trúc

Nếu tổ chức chỉ muốn đổi tên miền ứng dụng, có thể vẫn giữ một hostname SSO ổn định cho Keycloak. Khi đó, ứng dụng mới vẫn chuyển người dùng sang hostname danh tính cũ; không nhất thiết phải đổi RP ID chỉ vì thương hiệu hoặc địa chỉ ứng dụng thay đổi.

Nếu bắt buộc đổi hostname danh tính, cần đánh giá riêng khả năng giữ RP ID và nguồn gốc được tin cậy. Không gộp đổi domain ứng dụng, đổi issuer OIDC, đổi RP ID và thay credential vào một thao tác cấu hình duy nhất.

## 9. Extra Origins, CORS và Related Origin Requests

Ba cơ chế này không tương đương.

### Web Origins hoặc CORS của client

Cấu hình CORS quyết định những request web liên quan được phép ở lớp tương ứng. Nó không thay cho việc xác minh `clientDataJSON.origin` trong WebAuthn và không sửa RP ID đã gắn vào credential.

Tương tự, thêm một Valid Redirect URI cho client OIDC chỉ cho phép đích quay về trong giao thức đó; nó không mở phạm vi WebAuthn của authenticator.

### Extra Origins trong WebAuthn policy

Keycloak có cấu hình Extra Origins phục vụ thêm nguồn gốc được chấp nhận theo khả năng của tính năng, trong đó có nhu cầu tương tác với nền tảng không thuần web. Việc thêm origin ở đây không tự vượt qua quy tắc mà trình duyệt dùng để cho phép RP ID. [Ghi chú tính năng Extra Origins của Keycloak](https://www.keycloak.org/docs/latest/release_notes/).

Không thêm wildcard hoặc danh sách domain rộng chỉ vì một hostname mới chưa hoạt động. Cần biết origin thực tế là gì và tại sao nó thuộc phạm vi tin cậy.

### Related Origin Requests

Các phiên bản WebAuthn mới có cơ chế cho những origin liên quan theo điều kiện và hỗ trợ cụ thể của client. Đây là một phần mở rộng cần được xác minh cả ở trình duyệt, nền tảng và relying party; không mặc định cấu hình Extra Origins đơn lẻ đã triển khai toàn bộ cơ chế đó. [Related origins trong WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/#sctn-related-origins).

Ngay khi một cơ chế mở rộng cho phép origin mới sử dụng credential của RP ID cũ, điều đó vẫn khác với việc đổi RP ID của credential thành một giá trị mới. Cần giữ rõ hai câu hỏi: credential gắn với RP ID nào, và origin nào được phép thực hiện ceremony cho RP ID đó.

## 10. Lập kế hoạch chuyển hostname

Một kế hoạch có thể đánh giá được nên có các bước:

1. **Kiểm kê hiện trạng**: hostname công khai, RP ID thực tế của credential, policy đang dùng, origin tin cậy, proxy và các client phụ thuộc.
2. **Phân loại thay đổi**: chỉ đổi hạ tầng phía sau, đổi origin nhưng giữ RP ID hợp lệ, hay phải đổi RP ID.
3. **Thiết kế đường đăng nhập chuyển tiếp**: giữ hostname cũ, dùng credential hiện có ở phạm vi còn hợp lệ hoặc đăng ký credential mới theo cơ chế đã chọn.
4. **Kiểm thử credential cũ và mới**: cả đăng ký, xác thực, passwordless/yếu tố thứ hai và phương thức dự phòng.
5. **Chuẩn bị khôi phục và rollback**: xác định người dùng chưa chuyển đổi sẽ làm gì; rollback phải xét cả credential đã được tạo trong giai đoạn mới.
6. **Chuyển dần và quan sát**: dùng nhóm thử nghiệm, theo dõi lỗi và mức hoàn tất trước khi chuyển toàn bộ.

Không coi rollback hostname là tự khôi phục mọi credential. Nếu người dùng đã đăng ký credential ở RP ID mới, credential đó không tự dùng được ở RP ID cũ sau khi quay lại cấu hình trước.

Dữ liệu kiểm thử cần phân biệt credential được tạo trước và sau thay đổi. Chỉ thử người dùng mới ở hostname mới sẽ bỏ sót toàn bộ rủi ro đối với người dùng đã có credential.

## 11. Chẩn đoán lỗi theo từng lớp

Trước hết, ghi nhận ba giá trị:

```text
Origin thực tế của trang gọi WebAuthn
RP ID được gửi trong lựa chọn tạo hoặc dùng credential
Origin/RP ID mà Keycloak dự kiến và chấp nhận
```

Sau đó xác định lỗi xảy ra ở đâu:

| Hiện tượng | Lớp cần xem |
|---|---|
| Trình duyệt từ chối trước khi có assertion | Secure context, RP ID hợp lệ với origin, quyền API và hỗ trợ client |
| Không tìm thấy credential phù hợp | RP ID, loại credential, thiết bị hoặc cơ chế chọn credential |
| Có phản hồi nhưng Keycloak từ chối origin | Hostname công khai, policy origin và proxy |
| Có phản hồi nhưng xác minh credential thất bại | RP ID gắn credential, public key, challenge và chính sách liên quan |
| Chỉ lỗi khi đi qua proxy | Scheme-host-port được nhận diện và header tin cậy |
| Chỉ credential cũ lỗi | Khác RP ID hoặc tham số giữa trước và sau thay đổi |
| Yếu tố thứ hai chạy nhưng passwordless lỗi | Đúng policy, credential và flow của từng đường |

Một lỗi `NotAllowedError` không tự chứng minh hostname sai. Người dùng hủy, không có credential thích hợp, thời gian chờ và những hạn chế của client cũng có thể tạo lỗi ở lớp tương tự. Cần dùng ngữ cảnh và bằng chứng, không suy nguyên nhân chỉ từ một tên exception.

Không sửa bằng cách bỏ kiểm tra origin hoặc bỏ kiểm tra RP ID. Các kiểm tra ấy chính là một phần ràng buộc giúp credential không được sử dụng tùy ý từ những nguồn gốc khác.

Khi thu log, tránh ghi toàn bộ dữ liệu cá nhân hoặc các payload ceremony không cần thiết. Có thể dùng mã tương quan, origin/RP ID cấu hình, nhóm credential cũ/mới và mã lỗi đã phân loại để phục vụ chẩn đoán.

## 12. Ma trận kiểm thử hostname và WebAuthn

| Kịch bản | Điều cần chứng minh |
|---|---|
| Đăng ký và xác thực tại hostname chuẩn | Cùng RP ID và origin dự kiến hoạt động |
| Đổi IP phía sau mà giữ URL | Credential không bị coi là gắn với IP nội bộ |
| Đổi path công khai | WebAuthn và các URL giao thức đều được cấu hình nhất quán |
| Đổi port | RP ID đúng, origin mới được kiểm tra đúng |
| Chuyển subdomain, RP ID là host cũ | Không giả định credential cũ hoạt động theo quy tắc cơ sở |
| Chuyển subdomain, giữ RP ID domain cha hợp lệ | Vừa thỏa điều kiện trình duyệt vừa thỏa kiểm tra server |
| Dùng hostname không được tin cậy | Không được chấp nhận chỉ vì cùng trỏ đến server |
| Header proxy bị giả từ nguồn không tin | Không làm hệ thống đổi nguồn gốc dự kiến ngoài thiết kế |
| Credential tạo trước và sau chuyển đổi | Mỗi loại được kiểm tra đúng phạm vi |
| Passwordless và WebAuthn yếu tố thứ hai | Cả hai policy/flow đều được kiểm chứng |
| Quay lại hostname cũ sau chuyển đổi một phần | Credential mới và cũ có đường sử dụng hoặc khôi phục rõ ràng |
| Origin ngoài phạm vi hoặc RP ID sai | Bị từ chối, không tạo phiên đăng nhập mới |

Trong hệ thống đa realm hoặc đa tenant, thêm ca người dùng và credential của realm khác. Cùng hostname và RP ID không cho phép bỏ qua việc Keycloak kiểm tra đúng tài khoản, credential và ngữ cảnh yêu cầu của từng realm.

Hostname ổn định, RP ID phù hợp và origin được kiểm soát là ba quyết định gắn với vòng đời WebAuthn. Khi những quyết định ấy được xác định trước và được thử bằng credential thực tế, thay đổi hạ tầng hoặc tên miền sẽ trở thành một kế hoạch di trú có thể kiểm chứng thay vì một lần đổi DNS rồi xử lý người dùng bị mất đường đăng nhập.