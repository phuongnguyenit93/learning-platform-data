# Không đưa bí mật hoặc logic quyết định quyền vào theme

Theme của Keycloak xuất hiện ở những điểm nhạy cảm: đăng nhập, xác thực bổ sung, khôi phục tài khoản, quản lý tài khoản và các email liên quan. Vì vậy, một thay đổi tưởng như chỉ để trang trí có thể làm lộ thông tin hoặc tạo ra giả định sai về quyền truy cập.

Hai nguyên tắc cần giữ là: **không nhúng bí mật hệ thống vào theme** và **không dùng điều kiện hiển thị làm cơ chế quyết định quyền cuối cùng**. Theme có thể trình bày trạng thái do hệ thống cung cấp, nhưng máy chủ xử lý thao tác vẫn phải kiểm tra quyền theo danh tính và chính sách có hiệu lực.

Sau bài này, bạn có thể phân loại dữ liệu được đưa vào theme, nhận diện những cách che giấu không tạo ra tính bí mật và thiết kế ranh giới rõ ràng giữa giao diện, luồng xác thực và API được bảo vệ.

## 1. Theme nằm ở đâu trong ranh giới tin cậy?

Một theme có thể chứa template, JavaScript, CSS, ảnh, message bundle và thuộc tính cấu hình. Một phần được xử lý trên máy chủ trước khi trả kết quả; một phần được gửi đến trình duyệt hoặc đưa vào email.

Điểm quan trọng là phân biệt **nơi lưu nguồn** với **nơi dữ liệu đi tới**:

| Thành phần | Đặc điểm cần lưu ý |
|---|---|
| Template nguồn | Có thể được render trên máy chủ; không mặc nhiên được phục vụ nguyên file cho trình duyệt |
| HTML đã render | Người nhận có thể xem và sửa bản cục bộ, kể cả comment và hidden input |
| JavaScript, CSS và tài nguyên tải xuống | Nội dung được gửi tới thiết bị người dùng; không có khả năng giữ bí mật dùng chung |
| Email đã tạo | Nội dung và liên kết được gửi tới hộp thư, có thể được chuyển tiếp hoặc lưu lại |
| Gói theme và bản build | Đi qua kho mã, hệ thống build, kho artifact và người có quyền triển khai |

Không thể kết luận rằng “mọi file của theme đều công khai”. Tuy nhiên, cũng không thể kết luận rằng “file nằm trên máy chủ nên mọi thứ trong đó an toàn”. Cần theo dõi chính xác dữ liệu nào được render, đóng gói hoặc tải xuống, và ai có quyền sửa nguồn.

Keycloak cảnh báo rằng template FreeMarker được render lúc chạy; template độc hại có thể chạy mã với quyền của tiến trình Keycloak. Vì vậy, theme phải đến từ nguồn tin cậy, và quyền ghi thư mục theme hoặc gói theme triển khai phải được kiểm soát. [Cảnh báo khi triển khai theme của Keycloak](https://www.keycloak.org/ui-customization/themes#deploying-themes).

Điều này không biến theme thành nơi phù hợp để cài đặt chính sách nghiệp vụ. Nó cho thấy quyền chỉnh sửa theme là một quyền triển khai nhạy cảm, cần được quản trị tương xứng.

## 2. Phân loại dữ liệu trước khi đưa vào giao diện

Hãy đặt câu hỏi: **nếu người nhận trang, email hoặc tài nguyên tải xuống đọc được giá trị này, hệ thống có mất một quyền năng bảo mật nào không?**

| Dữ liệu | Cách xử lý thông thường |
|---|---|
| Tên sản phẩm, logo, ngôn ngữ, màu sắc | Phù hợp với theme khi đã được duyệt để công bố |
| URL issuer, realm name, client ID | Thường là thông tin định danh hoặc cấu hình công khai, vẫn cần đúng giá trị |
| Khóa công khai dùng xác minh chữ ký | Không phải khóa bí mật; tính toàn vẹn và nguồn nhận khóa vẫn quan trọng |
| Client secret của confidential client | Giữ ở thành phần phía máy chủ được phép sử dụng |
| Mật khẩu tài khoản dịch vụ, token quản trị | Không đưa vào tài nguyên, template hoặc dữ liệu giao diện |
| Private key, khóa ký, khóa giải mã | Quản lý tại nơi lưu khóa phù hợp; không đóng gói cùng theme |
| Mật khẩu cơ sở dữ liệu, thông tin SMTP có xác thực | Cấu hình dịch vụ phía máy chủ, không phục vụ cho giao diện |
| Dữ liệu cá nhân của người dùng | Chỉ đưa thông tin cần thiết cho đúng người, đúng bước và đúng mục đích |

Client ID không phải client secret. Giấu client ID rồi xem đó là biện pháp bảo vệ đăng nhập sẽ tạo cảm giác an toàn sai. Ngược lại, đổi tên một thuộc tính chứa client secret thành `publicConfig` không thay đổi tính chất bí mật của nó.

Một số giá trị như khóa công khai hoặc tên realm có thể được phép công bố nhưng vẫn cần được quản lý chính xác. “Không bí mật” không đồng nghĩa với “được phép sửa tùy ý”. Đổi issuer hoặc địa chỉ hỗ trợ sai có thể khiến người dùng đi tới nơi không mong muốn.

Với dữ liệu cá nhân, cân nhắc cả ngữ cảnh trước xác thực. Một trang đăng nhập chung không nên nhận cả hồ sơ người dùng chỉ để hiển thị một dòng chào. Nếu chức năng cần biết người dùng, phải có cơ chế phía máy chủ phù hợp để quyết định thông tin nào được phép tiết lộ tại thời điểm đó.

## 3. Những cách che giấu không giữ được bí mật

Dữ liệu đã gửi tới trình duyệt không trở lại thành bí mật chỉ vì khó nhìn trên giao diện.

Những cách dưới đây không phù hợp để bảo vệ một bí mật dùng chung:

- Đặt trong comment HTML, biến JavaScript hoặc thuộc tính `data-*`.
- Đặt trong input ẩn, phần tử bị CSS che hoặc đoạn DOM chưa được hiển thị.
- Mã hóa Base64, đổi tên biến, minify hoặc chia giá trị thành nhiều chuỗi.
- Đưa vào source map, file cấu hình JSON hoặc tài nguyên có tên khó đoán.
- Mã hóa bằng một khóa cũng được gửi xuống cùng ứng dụng để giải mã.

Ví dụ sau là thiết kế sai trong một script của theme:

```javascript
// Ví dụ sai: giá trị minh họa, không phải credential thật.
const managementSecret = "EXAMPLE_DO_NOT_USE";
```

Dù giá trị không xuất hiện thành chữ trên màn hình, nó vẫn nằm trong mã tải xuống. Sửa thành chuỗi Base64 hoặc đọc từ một file JSON bên cạnh không tạo ra ranh giới bảo mật mới.

RFC OAuth 2.0 phân biệt client có khả năng bảo mật credential với client không có khả năng đó, bao gồm ứng dụng chạy trong trình duyệt. Tài liệu Keycloak cũng nêu rằng không có cách lưu client credential an toàn trong ứng dụng phía client. [OAuth 2.0, client types](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.1), [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter#_keycloak_server_configuration).

HTTPS bảo vệ dữ liệu khi truyền qua mạng, nhưng người nhận hợp lệ vẫn đọc được dữ liệu máy chủ đã gửi cho họ. CORS hạn chế một số tương tác giữa origin trong trình duyệt; nó không biến nội dung JavaScript thành kho bí mật và không thay thế kiểm tra quyền của API.

## 4. Biến môi trường không tự ngăn được việc lộ qua theme

Dùng biến môi trường là một cách cung cấp cấu hình cho tiến trình, không phải lời bảo đảm rằng giá trị sẽ luôn ở phía máy chủ.

Keycloak hỗ trợ thay thế thuộc tính theme bằng system property hoặc biến môi trường, chẳng hạn cú pháp `${env.ENV_VAR}`. Nếu sau đó template đưa thuộc tính đó ra HTML, giá trị có thể đi đến người nhận trang. [Thuộc tính theme và phép thay thế giá trị](https://www.keycloak.org/ui-customization/themes#theme-properties).

Một đường đi dễ bị bỏ sót là:

```text
Kho bí mật / cấu hình tiến trình
               |
               v
Biến môi trường của tiến trình
               |
               v
Thuộc tính được template đọc
               |
               v
HTML hoặc JavaScript đã render
               |
               v
Người nhận trang
```

Nguồn ban đầu an toàn không bù được một đích đầu ra không phù hợp. Vì vậy, việc duyệt thay đổi cần theo dõi cả **nguồn** và **đích** của dữ liệu.

Ví dụ, một tên sản phẩm công khai lấy từ cấu hình môi trường có thể là hợp lý. Một credential quản trị lấy từ cùng cơ chế rồi đặt vào script là không hợp lý. Vấn đề không nằm ở việc hai giá trị dùng chung cú pháp thay thế; vấn đề nằm ở quyền năng mà mỗi giá trị mang theo khi bị tiết lộ.

Đối với runtime configuration được phép đưa xuống giao diện, nên lập danh sách trường được công bố rõ ràng. Tránh truyền toàn bộ tập thuộc tính tiến trình hoặc toàn bộ đối tượng cấu hình để template tự chọn. Cách truyền rộng làm tăng khả năng một biến nhạy cảm xuất hiện trong debug output hoặc được dùng nhầm sau này.

Không thêm chức năng in toàn bộ biến, đối tượng người dùng hay trạng thái phiên vào trang lỗi để tiện hỗ trợ. Nếu cần chẩn đoán, dùng thông tin tối thiểu và kênh log có kiểm soát; không đưa credential hoặc token vào log.

## 5. Điều kiện hiển thị và quyết định quyền có mục đích khác nhau

Theme có thể thay đổi nội dung theo trạng thái: hiện hướng dẫn bổ sung, chỉ vẽ nút khi có hành động phù hợp hoặc chọn thông báo theo một kết quả đã được xác định. Những điều kiện này phục vụ trình bày.

Điều kiện hiển thị không đủ chứng minh rằng một thao tác bị cấm. Người dùng có thể gửi yêu cầu tới endpoint mà không đi qua nút trên trang. OWASP yêu cầu kiểm tra quyền ở vị trí thực thi thích hợp và không dựa vào kiểm tra phía client để quyết định quyền truy cập. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#verify-that-authorization-checks-are-performed-in-the-right-location).

Ví dụ mã giả của một giao diện tùy chỉnh:

```text
NẾU dữ liệu trình bày cho biết có thể quản lý thành viên:
    hiện nút “Thêm thành viên”
```

Đây là ví dụ mô hình, không phải tên biến hoặc API sẵn có của Keycloak. Việc ẩn nút có thể giúp người dùng không gặp thao tác không liên quan. Nó không thay thế quy tắc ở API nhận yêu cầu thêm thành viên.

Ngay cả khi điều kiện được tính trong template phía máy chủ, API xử lý thao tác vẫn cần kiểm tra quyền riêng. Trang có thể đã cũ, người dùng có thể dùng đường gọi khác, hoặc quyền có thể thay đổi sau thời điểm trang được render.

Có thể chia trách nhiệm như sau:

| Câu hỏi | Nơi trả lời |
|---|---|
| Người dùng nên thấy nhãn, hướng dẫn và bố cục nào? | Theme và lớp trình bày |
| Bước xác thực tiếp theo là gì? | Authentication flow và xử lý phía máy chủ của Keycloak |
| Người dùng có quyền thay đổi đối tượng này lúc này không? | Thành phần xử lý yêu cầu được bảo vệ |
| Nút nào hữu ích với người dùng trên trang hiện tại? | Giao diện, dựa trên thông tin được phép cung cấp |
| Yêu cầu có đúng tenant, tài nguyên và phạm vi không? | API hoặc dịch vụ sở hữu tài nguyên |

Nguyên tắc này cũng áp dụng cho theme của Admin Console và Account Console. Giao diện tùy chỉnh có thể sắp xếp chức năng khác đi; quyền của endpoint quản trị hoặc tài khoản vẫn phải được thực thi bởi phía máy chủ.

## 6. Không chuyển chính sách xác thực sang CSS hoặc JavaScript

Một số yêu cầu sản phẩm nghe như thay đổi giao diện nhưng thực chất là thay đổi chính sách. Ví dụ:

- “Ẩn ô OTP để người dùng nhóm này khỏi phải xác thực lần hai.”
- “Nếu URL có tên khách hàng nội bộ thì bỏ qua màn hình xác minh.”
- “Đừng hiện liên kết đổi mật khẩu cho nhóm này để họ không đổi được.”
- “Chỉ khách hàng đã trả phí mới nhìn thấy đường dẫn quản lý tài khoản.”

Cần chuyển các yêu cầu đó thành hành vi máy chủ mong muốn, rồi xác định nơi thực thi. Theme chỉ phản ánh kết quả phù hợp với flow và quyền thực tế.

Ẩn ô nhập OTP không cấu hình được điều kiện MFA. Nếu máy chủ vẫn yêu cầu OTP, người dùng có thể bị mắc kẹt vì không thấy thành phần cần thiết. Nếu máy chủ không yêu cầu OTP và chỉ JavaScript tự quyết định hiển thị, một yêu cầu trực tiếp có thể bỏ qua giả định phía giao diện.

Tương tự, ẩn đường dẫn đổi mật khẩu không đủ để vô hiệu hóa khả năng đổi mật khẩu của một danh tính. Muốn thay đổi khả năng này phải xét cơ chế quản lý credential, nhà cung cấp danh tính, chính sách và endpoint liên quan.

Với thông tin từ request như query parameter, tên miền, trường form hoặc client hint, phải xác định cái nào chỉ là gợi ý và cái nào đã được máy chủ xác thực. Không cho theme tự diễn giải một chuỗi như `tenant=internal` thành quyền bỏ qua bước bảo mật.

Một yêu cầu đúng nên được diễn đạt bằng kết quả có thể kiểm chứng: “Người dùng thuộc phạm vi A phải hoàn tất phương thức xác thực B trước khi nhận kết quả đăng nhập phù hợp”. Sau đó cấu hình hoặc triển khai đúng thành phần chịu trách nhiệm; giao diện hỗ trợ người dùng hoàn tất bước đó.

## 7. Giữ form và dữ liệu giao thức đúng vai trò

Trang đăng nhập cần nhận mật khẩu; trang MFA có thể cần nhận mã xác thực. Các giá trị này là thông tin nhạy cảm, nhưng sự hiện diện tạm thời trong form đúng mục đích khác với việc đóng gói bí mật dùng chung vào theme.

Theme phải giữ hành vi nhập liệu và gửi tới endpoint hợp lệ theo flow. Không thêm script sao chép mật khẩu, OTP hoặc dữ liệu phục hồi sang analytics, log trình duyệt, local storage hay endpoint hỗ trợ tự xây dựng.

Một số giá trị ẩn hoặc tham số form do máy chủ sinh ra có vai trò trong việc liên kết yêu cầu với trạng thái xử lý. Chúng không phải là bằng chứng quyền chỉ vì nằm trong hidden input. Phía máy chủ phải kiểm tra chúng theo cơ chế thiết kế của flow. Khi tùy chỉnh template, giữ đúng action URL và những trường bắt buộc của phiên bản đang sử dụng.

Hai lỗi trái ngược cần tránh là:

| Lỗi | Hậu quả có thể gặp |
|---|---|
| Tin một hidden field như `isAdmin=true` để cấp quyền | Người gọi tự thay đổi đầu vào và ảnh hưởng quyết định |
| Xóa các trường hoặc URL liên quan đến trạng thái vì cho rằng “hidden field không an toàn” | Làm hỏng sự liên kết và kiểm tra hợp lệ của flow |

Một giá trị do trình duyệt gửi lên phải được xử lý theo hợp đồng của endpoint. Nếu nó là dữ liệu nghiệp vụ, cần kiểm tra kiểu, phạm vi và quyền. Nếu là giá trị ràng buộc giao thức, cần xác minh tính hợp lệ và quan hệ với phiên hoặc hành động tương ứng. Theme không được tự thay thế các kiểm tra đó bằng một cờ đã render trước.

Email phục hồi hoặc xác minh có thể cần chứa liên kết hành động tạm thời do Keycloak tạo. Không đánh đồng liên kết đúng mục đích này với một client secret dùng chung. Đồng thời, không thêm token quản trị vào email và không đưa liên kết hành động vào công cụ phân tích hay thông báo hỗ trợ không cần thiết.

## 8. Thiết kế một thao tác cần quyền mà không đưa credential vào theme

Giả sử tổ chức có một giao diện quản lý thành viên tùy chỉnh. Có người đề xuất đưa token của tài khoản dịch vụ vào JavaScript để nút “Thêm thành viên” gọi Admin REST API trực tiếp.

Thiết kế đó chia sẻ quyền của tài khoản dịch vụ cho người nhận mã. Việc chỉ hiển thị nút cho một số người dùng không bảo vệ token đã được gửi xuống. Token có thể có phạm vi lớn hơn rất nhiều so với thao tác mà nút thể hiện.

Một thiết kế có ranh giới rõ ràng hơn là:

```text
Giao diện của người dùng
        |
        | Yêu cầu theo danh tính và phiên được hỗ trợ
        v
Dịch vụ quản lý thành viên
        |
        | Xác minh người gọi
        | Kiểm tra hành động + tài nguyên + tenant
        | Kiểm tra đầu vào và ghi nhận thay đổi
        v
Thao tác được phép
        |
        | Nếu cần, gọi Keycloak bằng credential phía máy chủ
        v
Keycloak Admin REST API
```

Đây là kiến trúc minh họa cho một dịch vụ tự xây dựng, không phải một endpoint bổ sung có sẵn của theme. Nếu dịch vụ gọi Keycloak bằng tài khoản dịch vụ, credential chỉ ở phía máy chủ và có quyền tối thiểu phù hợp.

Ví dụ mã giả cho API của dịch vụ:

```text
nhận yêu cầu thêm thành viên
xác minh cơ chế xác thực được hỗ trợ của người gọi
xác định tổ chức đích từ dữ liệu đã kiểm tra
kiểm tra người gọi được phép thêm thành viên vào tổ chức đó
kiểm tra đối tượng và giới hạn của thao tác
nếu không được phép: từ chối, không thực hiện thay đổi
nếu được phép: thực hiện và ghi nhận người khởi tạo
```

Việc chỉ thêm một proxy chưa đủ. Nếu proxy nhận mọi yêu cầu rồi dùng credential mạnh để gọi thay, hệ thống vẫn có lỗ hổng cấp quyền. Dịch vụ trung gian phải thực thi chính sách và ràng buộc đối tượng đích; không trở thành đường chuyển tiếp tùy ý tới Admin API.

Với chức năng chuẩn của Account Console hoặc Admin Console, ưu tiên cơ chế được Keycloak hỗ trợ. Không cần tự tạo luồng credential mới chỉ để thay đổi màu sắc, nhãn hoặc bố cục.

## 9. Dữ liệu tối thiểu và mã chạy trên trang nhạy cảm

Một script được nạp vào trang đăng nhập có thể có khả năng quan sát hoặc thay đổi DOM trong phạm vi trang. Vì vậy, cần cân nhắc kỹ trước khi thêm analytics, trình quản lý tag, widget hỗ trợ hoặc thư viện từ nguồn ngoài.

Hãy đặt câu hỏi về nhu cầu cụ thể: hệ thống cần biết số lượt lỗi hay thật sự cần toàn bộ giá trị form? Thông thường có thể đo số lượng sự kiện phía máy chủ hoặc thông tin tổng hợp mà không thu nội dung credential.

Những điểm cần kiểm soát khi bổ sung mã:

- Script đến từ đâu, ai có thể thay đổi và được phát hành theo quy trình nào?
- Script đọc trường input, URL, cookie hoặc thông tin người dùng nào?
- Dữ liệu được gửi đi đâu, có chứa giá trị tạm thời nhạy cảm không?
- Có thể đạt cùng mục tiêu bằng tài nguyên cục bộ nhỏ hơn không?
- Khi nguồn bên ngoài lỗi hoặc thay đổi, luồng đăng nhập chịu ảnh hưởng thế nào?

Các cơ chế như Content Security Policy có thể giảm một số bề mặt rủi ro, nhưng không bảo vệ được trước mọi hành vi của script đã được cho phép. Không nới rộng chính sách tùy tiện chỉ để một tiện ích mới chạy được. Xác định đúng tài nguyên cần thiết và kiểm tra hiệu lực của cấu hình tại nơi phục vụ trang.

Tương tự, output escaping và xử lý đúng ngữ cảnh vẫn cần được giữ khi đưa tên, thông báo hoặc thuộc tính động vào template. Không vô hiệu hóa cơ chế này để “hiển thị đủ HTML” cho dữ liệu không đáng tin cậy. Theme đẹp nhưng cho phép nội dung động trở thành mã thực thi có thể làm mất cả dữ liệu nhập trên trang.

## 10. Duyệt bản build và đầu ra, không chỉ file nguồn

Một bản review nguồn tốt vẫn có thể bỏ sót dữ liệu được chèn ở bước build hoặc cấu hình runtime. Vì thế, phạm vi kiểm tra nên bao phủ những thứ thực sự đi vào gói phát hành và đi tới người nhận.

| Điểm kiểm tra | Mục tiêu |
|---|---|
| Template và message bundle | Không có credential, logic cấp quyền hoặc debug output không cần thiết |
| Script, CSS, ảnh và metadata | Không có giá trị nhạy cảm được nhúng hoặc đường gửi dữ liệu bất ngờ |
| File cấu hình và source map trong artifact | Không đóng gói nhầm secret, bản sao cấu hình hoặc nội dung build nhạy cảm |
| HTML đã render | Không lộ thuộc tính máy chủ, token quản trị hoặc dữ liệu cá nhân thừa |
| Các request phát sinh | Form gửi đúng nơi, không có kênh sao chép dữ liệu sang bên khác |
| Email thực tế | Chỉ có thông tin và liên kết cần thiết cho hành động |
| Thay đổi quyền ghi artifact | Chỉ người hoặc tiến trình được tin cậy có thể phát hành theme |

Công cụ phát hiện bí mật giúp tìm mẫu credential phổ biến, nhưng không chứng minh toàn bộ theme an toàn. Một chuỗi không khớp mẫu vẫn có thể là token nội bộ; một giá trị trông giống khóa có thể chỉ là khóa công khai. Kết quả phải được diễn giải theo loại dữ liệu và luồng sử dụng.

Có thể dùng một chuỗi đánh dấu không phải bí mật trong môi trường kiểm thử để theo dõi một cấu hình công khai đi qua template. Không dùng credential thật để thử xem nó có bị lộ hay không. Mục tiêu là hiểu luồng dữ liệu, rồi bảo đảm trường nhạy cảm không được truyền vào lớp trình bày.

Đối với template tùy chỉnh, kiểm tra tương thích khi nâng cấp. Việc sao chép template cũ có thể giữ lại cách xử lý lỗi hoặc cấu trúc form đã thay đổi trong bản mới. Chỉ ghi đè phần cần thiết giúp giảm số đoạn cần theo dõi.

## 11. Kiểm chứng quyền bằng yêu cầu thực tế

Bằng chứng “không thấy nút” chỉ chứng minh giao diện không vẽ nút trong trạng thái đã quan sát. Cần kiểm chứng cả hành vi của endpoint được bảo vệ.

Một kế hoạch thử nghiệm trên môi trường kiểm thử có thể dùng ba tài khoản: người không có quyền, người có quyền cho tổ chức A và người có quyền cho tổ chức B. Với mỗi thao tác, ghi lại kết quả mong đợi theo tài nguyên đích.

| Ca thử | Kết quả cần xác nhận |
|---|---|
| Không có quyền nhưng gửi yêu cầu trực tiếp | Máy chủ từ chối; dữ liệu không thay đổi |
| Có quyền ở A nhưng yêu cầu sửa B | Kiểm tra phạm vi tài nguyên ngăn thay đổi chéo tổ chức |
| Sửa hoặc bỏ cờ phía giao diện | Quyết định máy chủ vẫn đúng |
| Trang đang mở nhưng quyền đã bị thu hồi | Hành vi tuân theo cơ chế cập nhật quyền và phiên đã thiết kế |
| Bỏ qua bước nhập liệu chỉ bằng thay đổi DOM | Máy chủ vẫn yêu cầu và xác minh bước cần thiết |
| Dùng trạng thái hoặc tham số không hợp lệ | Flow từ chối theo cơ chế bảo vệ tương ứng |
| Đổi theme hoặc tắt JavaScript bổ sung | Chính sách máy chủ vẫn được giữ |

Với ca quyền vừa bị thu hồi, phải ghi rõ kỳ vọng về độ mới. Một hệ thống dùng token đã phát hành hoặc cache có thể có khoảng trễ được thiết kế. Theme không phải nơi xử lý triệt để khoảng trễ đó; cần xét thời hạn, phiên, kiểm tra lại hoặc cơ chế thu hồi của hệ thống.

Ngoài mã phản hồi, kiểm tra tác dụng phụ: đối tượng có bị tạo, role có bị gán hoặc yêu cầu có bị chuyển tới dịch vụ khác trước khi bị từ chối không? Một endpoint trả lỗi sau khi đã thực hiện thay đổi vẫn không đạt yêu cầu.

Các kiểm tra này đánh giá ranh giới bảo mật. Kiểm tra bố cục, bản dịch và khả năng dùng bàn phím vẫn cần thực hiện theo phạm vi giao diện, nhưng chúng không thay thế kiểm tra quyền.

## 12. Xử lý khi phát hiện bí mật đã đi vào theme

Nếu một credential thật đã nằm trong script, HTML, email hoặc artifact được phân phối, chỉ xóa chuỗi khỏi phiên bản mới chưa đủ. Giá trị có thể còn trong cache, bản phát hành cũ, lịch sử hoặc bản đã được người nhận tải về.

Quy trình xử lý cần dựa trên loại credential và phạm vi ảnh hưởng:

1. Xác định giá trị nào đã lộ, quyền của nó, nơi được phân phối và khoảng thời gian liên quan.
2. Thu hồi hoặc xoay vòng credential theo cơ chế của hệ thống sở hữu bí mật đó.
3. Loại bỏ đường truyền dữ liệu nhạy cảm vào theme và phát hành bản sửa.
4. Xử lý các bản phân phối còn lại trong phạm vi kiểm soát, gồm artifact và cache liên quan.
5. Kiểm tra hoạt động sử dụng credential bị lộ và tác động đến đối tượng được bảo vệ.
6. Bổ sung kiểm soát ở đúng bước đã làm dữ liệu đi qua ranh giới.

Không cần tự động xoay mọi khóa của hệ thống nếu chỉ một credential riêng bị lộ. Ngược lại, nếu khóa ký hoặc credential đặc quyền cao bị ảnh hưởng, phạm vi ứng phó sẽ khác một khóa dịch vụ bị giới hạn. Cần xác định chính xác trước khi chọn biện pháp.

Bản ghi sự cố không nên tiếp tục phát tán bí mật bằng cách dán toàn bộ giá trị vào phiếu hỗ trợ. Có thể dùng định danh credential, phiên bản, thời gian hoặc dấu nhận diện phù hợp để phối hợp xử lý.

## 13. Bài tập áp dụng

Một nhóm đề xuất tùy chỉnh theme với ba thay đổi:

1. Lấy client secret từ biến môi trường và gán vào một biến JavaScript để gọi API hỗ trợ.
2. Chỉ hiện nút quản lý thành viên khi trình duyệt gửi `team=admin`.
3. Bỏ trường OTP khỏi template của một nhóm người dùng để họ đi nhanh hơn.

Hãy viết phương án điều chỉnh cho từng thay đổi. Với mỗi phương án, nêu dữ liệu nào được gửi xuống giao diện, thành phần nào giữ credential, nơi thực thi chính sách và bằng chứng kiểm chứng.

Một phương án đạt yêu cầu cần thể hiện được các điểm sau:

- API hỗ trợ không nhận quyền chỉ vì người gọi có một bí mật đã nhúng trong trang; nếu cần credential hệ thống, nó được dùng tại thành phần phía máy chủ có kiểm tra quyền.
- Quyền quản lý thành viên được kiểm tra theo người gọi và đối tượng đích; `team=admin` không trở thành bằng chứng quyền.
- Yêu cầu MFA được xử lý ở flow và thành phần xác thực phù hợp; template hiển thị đúng bước cần hoàn tất.
- Giao diện vẫn có thể ẩn thao tác không liên quan để dễ dùng, nhưng máy chủ từ chối yêu cầu không được phép kể cả khi không đi qua giao diện.
- Quyền chỉnh sửa và phát hành theme được xem là quyền thay đổi mã chạy trong một thành phần IAM nhạy cảm.

Khi duyệt một theme, luôn theo dõi hai luồng: **dữ liệu đi từ đâu đến người nhận nào** và **quyết định quyền được thực thi ở điểm nào**. Hai luồng rõ ràng giúp tùy chỉnh trải nghiệm mà vẫn giữ được ranh giới bảo mật của Keycloak và các dịch vụ phía sau.