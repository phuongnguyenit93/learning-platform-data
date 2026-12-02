# Login theme, account theme, admin theme và email theme

Một hệ thống nhận diện thống nhất cần chăm sóc cả lúc đăng nhập, quản lý tài khoản, quản trị hệ thống và nhận email bảo mật. Nếu chỉ đổi logo ở trang nhập mật khẩu, người dùng vẫn có thể gặp một trải nghiệm hoàn toàn khác khi thiết lập MFA hoặc đặt lại mật khẩu.

Keycloak chia những điểm tiếp xúc này thành các loại theme riêng. Hiểu đúng phạm vi giúp chọn nơi cần sửa, giao trách nhiệm cho đúng nhóm và tránh biến một yêu cầu giao diện thành thay đổi ngoài ý muốn đối với bảo mật. Bài học tập trung vào bốn loại theme thường gặp; không yêu cầu một ngôn ngữ lập trình hoặc framework ứng dụng cụ thể.

## 1. Nhận diện đúng bốn loại theme

| Loại theme | Ai thường nhìn thấy? | Phạm vi điển hình | Ví dụ yêu cầu phù hợp |
| --- | --- | --- | --- |
| Login | Người đang thực hiện một bước xác thực | Đăng nhập, nhập OTP, đăng ký, các màn hình liên quan tới quá trình đăng nhập | Đổi nhận diện và hướng dẫn tại trang nhập thông tin xác thực |
| Account | Người dùng quản lý tài khoản của chính mình | Account Console | Làm rõ các mục hồ sơ, bảo mật và hoạt động tài khoản |
| Admin | Người vận hành hoặc quản trị | Admin Console | Giúp nhận diện môi trường và cải thiện cách trình bày cho quản trị viên |
| Email | Người nhận thư do Keycloak tạo | Nội dung thư, chẳng hạn xác minh địa chỉ hoặc khôi phục tài khoản | Đồng bộ tiêu đề, lời hướng dẫn và nhận diện trong thư |

Các lựa chọn này nằm trong **Realm settings → Themes** và được chọn theo từng loại. Tài liệu quản trị mô tả rõ phạm vi tương ứng của bốn lựa chọn. [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/#_themes)

Một tên theme có thể cung cấp nhiều loại, nhưng không bắt buộc cung cấp tất cả. Ví dụ, gói nhận diện `acme` có thể chỉ có login và email, trong khi Account Console và Admin Console tiếp tục sử dụng giao diện sẵn có. Quyết định này nên xuất phát từ nhu cầu của từng nhóm người dùng.

Không suy ra cấu hình bảo mật từ hình thức trình bày. Logo giống nhau không có nghĩa hai realm dùng chung người dùng. Một nút biến mất không chứng minh thao tác tương ứng đã bị cấm. Một thông điệp “tài khoản được bảo vệ” cũng không chứng minh MFA đang được áp dụng cho lần đăng nhập hiện tại.

## 2. Theo dấu một hành trình sử dụng

Giả sử Acme có cổng khách hàng, đội hỗ trợ và một hệ thống Keycloak dùng cho đăng nhập tập trung. Khách hàng Minh quên mật khẩu rồi thiết lập phương thức xác thực bổ sung. Có thể hình dung các điểm tiếp xúc như sau:

```mermaid
flowchart TD
    A[Cổng khách hàng Acme] --> B[Login theme: bắt đầu đăng nhập]
    B --> C[Yêu cầu khôi phục tài khoản]
    C --> D[Email theme: hướng dẫn khôi phục]
    D --> E[Login theme: mở liên kết và hoàn tất bước xác thực]
    E --> F[Account theme: quản lý tài khoản cá nhân]
    G[Quản trị viên đã xác thực] --> H[Admin theme: quản trị hệ thống]
```

Sơ đồ phân chia trách nhiệm giao diện; việc một màn hình có xuất hiện hay không còn phụ thuộc luồng và chính sách được cấu hình. Chẳng hạn, liên kết đặt lại mật khẩu phải được xử lý bằng cơ chế khôi phục hợp lệ. Thiết kế một nút mới không tự tạo ra cơ chế ấy.

Hành trình này cho thấy ba lỗi phân loại phổ biến:

- Đổi email theme rồi chờ trang đặt mật khẩu mới đổi màu: trang sau khi mở liên kết là một màn hình web thuộc quá trình xác thực.
- Đổi account theme rồi chờ trang đăng nhập vào Account Console thay đổi: trước khi vào console, người dùng vẫn phải đi qua bước xác thực.
- Đổi admin theme rồi chờ trang nhập mật khẩu của quản trị viên thay đổi: giao diện quản trị sau xác thực và giao diện dùng để xác thực là hai điểm tiếp xúc khác nhau.

Khi tiếp nhận yêu cầu “đổi màn hình tài khoản”, hãy xác định URL, người đang thao tác, trạng thái đã đăng nhập và bước thực tế của hành trình. Một ảnh chụp màn hình cùng thao tác dẫn tới ảnh đó thường hữu ích hơn một tên gọi chung chung.

## 3. Login theme cần phục vụ toàn bộ quá trình xác thực

Trang nhập tên đăng nhập và mật khẩu chỉ là một trạng thái. Một thiết kế đủ dùng còn phải tính đến các tình huống người dùng nhập sai, tài khoản cần cập nhật thông tin, phương thức xác thực khác được chọn, phiên thao tác hết hạn hoặc việc đăng nhập phải chuyển sang nhà cung cấp danh tính bên ngoài.

Với Acme, nhóm thiết kế có thể lập danh sách hành trình trước khi chọn màu sắc:

| Hành trình | Câu hỏi cần trả lời từ góc nhìn người dùng |
| --- | --- |
| Đăng nhập thông thường | Tôi đang đăng nhập vào dịch vụ nào, bằng tài khoản nào? |
| Có thêm bước xác thực | Tôi cần nhập loại mã nào hoặc dùng thiết bị nào? |
| Quên thông tin đăng nhập | Tôi có đường khôi phục rõ ràng và hiểu bước tiếp theo không? |
| Được chuyển sang nhà cung cấp danh tính | Tôi có hiểu vì sao trình duyệt chuyển sang một miền khác không? |
| Thông tin không hợp lệ | Tôi có thấy lỗi tại đúng vị trí và biết cách sửa không? |
| Thao tác hết hạn | Tôi có thể bắt đầu lại mà không nhầm với việc tài khoản bị khóa không? |

Việc đổi cách trình bày phải giữ nguyên ý nghĩa thao tác. Đừng đổi nhãn “Tiếp tục” thành “Đăng nhập thành công” nếu người dùng còn một bước MFA. Đừng ẩn cảnh báo bắt buộc chỉ vì cảnh báo làm trang dài hơn. Đừng đưa nội dung tiếp thị lên trước phần nhập mã trong một tác vụ khẩn cấp như khôi phục tài khoản.

Nếu cần sửa template, phải giữ các trường, liên kết và dữ liệu giao dịch mà phiên bản đang dùng yêu cầu. Tự thay form bằng một form gửi mật khẩu tới ứng dụng kinh doanh sẽ thay đổi nơi tiếp nhận thông tin xác thực. Đó là một thay đổi kiến trúc và bảo mật, không còn là việc đổi theme.

Một lựa chọn thực tế là bắt đầu bằng màu sắc, khoảng cách, logo và thông điệp. Chỉ mở rộng cấu trúc trang khi đã xác định nhu cầu cụ thể mà cấu hình hiện có không đáp ứng. Với mỗi phần cấu trúc bị thay thế, nhóm phát triển cần nhận trách nhiệm duy trì nó qua các lần nâng cấp.

## 4. Account theme và admin theme phục vụ hai nhóm quyền khác nhau

### Account theme: người dùng tự chăm sóc tài khoản

Account Console là nơi người dùng nhìn tài khoản của mình như một tài sản cần quản lý. Với Acme, ưu tiên thiết kế có thể là giúp Minh tìm được phần bảo mật, hiểu thiết bị hoặc phiên đang hoạt động, và nhận ra thao tác nào ảnh hưởng đến cách đăng nhập sau này.

Một mục liên quan đến mật khẩu không nên được mô tả như “thay mật khẩu cho mọi hệ thống” nếu tổ chức còn các hệ thống độc lập. Một mục về phiên cần giải thích đúng hành động được cung cấp, tránh hứa rằng mọi bản sao dữ liệu hoặc mọi token ở các ứng dụng đều biến mất ngay khi bấm nút.

Đừng dùng Account Console làm giao diện quản trị khách hàng khác chỉ bằng cách đổi nhãn. Nếu sản phẩm cần quản lý hóa đơn, quyền nghiệp vụ hoặc dữ liệu tenant, những tác vụ đó cần API và kiểm soát quyền tương ứng của sản phẩm. Nhận diện thống nhất giúp người dùng dễ hiểu, nhưng không mở rộng quyền của một tài khoản.

Bản thân theme `base` cho account chủ yếu chứa bản dịch; muốn hiển thị console phải kế thừa một account theme phù hợp hoặc cung cấp triển khai giao diện. Vì vậy, chọn `base` không đồng nghĩa tự động có một console hoàn chỉnh để chỉ thêm logo. [Message bundle account trong mã nguồn Keycloak](https://github.com/keycloak/keycloak/blob/main/themes/src/main/resources/theme/base/account/messages/messages_en.properties)

### Admin theme: người có quyền vận hành

Admin Console phục vụ các thao tác có tác động lớn: xem cấu hình, quản lý người dùng, sửa client hoặc thay đổi chính sách. Thiết kế cho nhóm này nên ưu tiên khả năng đọc, phản hồi lỗi, trạng thái lưu và nhận diện môi trường. Ví dụ, Acme có thể dùng nhãn môi trường rõ ràng để giảm nguy cơ người vận hành nhầm staging với production.

Tuy nhiên, màu đỏ ở production chỉ là tín hiệu nhắc nhở. Việc ai được sửa cấu hình vẫn cần được thực thi bởi quyền quản trị. Nếu muốn nhân viên hỗ trợ không thể thay cấu hình client, phải kiểm tra quyền và phản hồi của API; bỏ mục menu bằng CSS không đáp ứng yêu cầu đó.

Các console hiện đại có kiến trúc khác bộ màn hình đăng nhập. Hướng dẫn theme của Keycloak nêu rằng admin và account sử dụng `index.ftl` để khởi tạo giao diện ứng dụng; không nên giả định mỗi màn hình bên trong có một file template giống `login.ftl`. Chép template login sang account không phải cách biến nó thành Account Console. [Working with themes](https://www.keycloak.org/ui-customization/themes#_theme_templates)

Khi thiết kế cả hai console, nên tách tiêu chí sử dụng: người dùng cá nhân cần hoàn tất tác vụ đơn giản, còn quản trị viên cần nhìn rõ dữ liệu và tác động của thao tác. Cùng bộ màu không có nghĩa cùng mật độ nội dung hay cùng cách điều hướng.

## 5. Email theme là một phần của trải nghiệm bảo mật

Một email khôi phục tài khoản cần giúp người nhận trả lời được: thư liên quan đến dịch vụ nào, việc gì vừa được yêu cầu, tôi nên làm gì và nếu không yêu cầu thì xử lý thế nào. Nội dung không nên tạo cảm giác phải trả lời thư bằng mật khẩu, OTP hoặc mã khôi phục.

Với Acme, một yêu cầu nhận diện hợp lý là dùng tên dịch vụ thống nhất, lời hướng dẫn ngắn và đường liên hệ hỗ trợ đã được kiểm soát. Không nên thêm thông tin hồ sơ nhạy cảm chỉ để làm thư “cá nhân hóa hơn”. Hộp thư, màn hình khóa và hệ thống chuyển tiếp thư đều có thể làm thông tin đó xuất hiện ngoài bối cảnh ban đầu.

Khi thay đổi thư, cần xem cả tiêu đề, bản văn bản thuần và bản HTML. Trong message bundle email của Keycloak có các nhóm khóa tương ứng, ví dụ `passwordResetSubject`, `passwordResetBody` và `passwordResetBodyHtml`. Những tham số như `{0}` mang dữ liệu được chèn khi tạo thư; phải đối chiếu đúng khóa và phiên bản trước khi thay đổi. [Message bundle email trong mã nguồn Keycloak](https://github.com/keycloak/keycloak/blob/main/themes/src/main/resources/theme/base/email/messages/messages_en.properties)

Ví dụ giới hạn thay đổi ở tiêu đề:

```properties
passwordResetSubject=Đặt lại mật khẩu tài khoản Acme
```

Dòng này không cấu hình máy chủ gửi thư và cũng không thay đổi thời hạn của liên kết. Nếu nội dung thư nói “liên kết luôn dùng được trong 24 giờ” nhưng chính sách thực tế khác, người dùng sẽ nhận hướng dẫn sai. Cách tốt hơn là bảo toàn thông tin thời hạn từ dữ liệu mà template hiện tại cung cấp, thay vì tự đặt một con số cố định.

Ảnh trong email cần URL tuyệt đối. Trong template phù hợp, `url.resourcesUrl` cung cấp địa chỉ đầy đủ tới tài nguyên theme, khác với đường dẫn chỉ dành cho một trang web. Đường dẫn dùng trong thư phải hoạt động từ máy người nhận. [Hướng dẫn chính thức về ảnh trong email theme](https://github.com/keycloak/keycloak/blob/main/docs/guides/ui-customization/themes.adoc)

Ngay cả khi ảnh không tải được, nội dung chính vẫn phải hiểu được. Logo không nên là nơi duy nhất thể hiện tên dịch vụ; nút dạng ảnh cũng không nên là cách duy nhất dẫn tới thao tác cần làm. Khi đánh giá một thư, hãy xem nó ở dạng văn bản thuần, khi chặn ảnh và trên màn hình hẹp.

## 6. Hiểu cấu trúc theme và cơ chế kế thừa

Một theme thường có những phần khác nhau cho từng loại. Cấu trúc minh họa cho Acme:

```text
themes/
└── acme/
    ├── login/
    │   ├── theme.properties
    │   ├── messages/
    │   │   ├── messages_en.properties
    │   │   └── messages_vi.properties
    │   └── resources/
    │       └── css/
    │           └── brand.css
    └── email/
        ├── theme.properties
        └── messages/
            ├── messages_en.properties
            └── messages_vi.properties
```

Đây là gói có hai loại theme. Nó chưa tuyên bố cung cấp account hoặc admin. Mỗi thư mục loại có cấu hình riêng; không suy ra rằng khai báo cha trong login cũng tự áp dụng cho email.

Kế thừa cho phép giữ các phần có sẵn và chỉ thay phần cần thiết. Chẳng hạn, nhóm Acme chỉ thay CSS và vài câu hướng dẫn, còn cấu trúc màn hình tiếp tục theo theme cha. Cách tổ chức này giúp phạm vi tùy biến gần với yêu cầu ban đầu, đồng thời tạo ra danh sách rõ ràng các phần cần xem lại khi nâng cấp.

Ví dụ dưới đây dành riêng cho môi trường có login theme cha `keycloak.v2`. Đây là ví dụ có điều kiện để giải thích kế thừa, không phải khẳng định mọi bản Keycloak đều dùng tên cha này:

```properties
# themes/acme/login/theme.properties
parent=keycloak.v2
styles=css/styles.css css/brand.css
```

Trong mã nguồn bản 26.4.7, login theme `keycloak.v2` khai báo stylesheet `css/styles.css`. Ví dụ giữ stylesheet đó rồi nạp `brand.css` sau. Khi đổi bản hoặc đổi theme cha, phải kiểm tra lại tên cha và danh sách stylesheet; không áp dụng máy móc tên tài nguyên của một theme khác. [Cấu hình login theme keycloak.v2 tại bản 26.4.7](https://raw.githubusercontent.com/keycloak/keycloak/26.4.7/themes/src/main/resources/theme/keycloak.v2/login/theme.properties)

Tài nguyên riêng được đặt tên `brand.css` để phân biệt với tài nguyên kế thừa. Nếu tạo một file cùng đường dẫn với file cha, nhóm phát triển cần hiểu rằng mình đang thay thế tài nguyên đó. Nên ghi rõ trong hồ sơ thay đổi liệu mục tiêu là bổ sung kiểu hiển thị hay thay toàn bộ một thành phần.

Cấu trúc này cũng giúp khoanh vùng yêu cầu. “Đổi màu đường viền khi focus” thường không cần sao chép toàn bộ trang. “Đổi thứ tự các bước MFA” cần xem cấu hình luồng xác thực; sửa vị trí một nút trên trang không đảm bảo thay đổi đúng trình tự xử lý.

## 7. Ngôn ngữ phải nhất quán giữa các điểm tiếp xúc

Có hai phần cần phối hợp: cấu hình ngôn ngữ được realm cho phép và nội dung dịch của các theme được sử dụng. Bật Internationalization trong **Realm settings → Localization**, chọn ngôn ngữ hỗ trợ và ngôn ngữ mặc định là thao tác quản trị realm. [Cấu hình quốc tế hóa trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_internationalization)

Phần nội dung nằm trong các message bundle theo loại theme. Ví dụ, một khóa hiển thị phù hợp trong login có thể được điều chỉnh tại:

```properties
# themes/acme/login/messages/messages_vi.properties
usernameOrEmail=Tên đăng nhập hoặc email
```

Phải kiểm tra màn hình thực tế sử dụng khóa nào. Nếu luồng không hiển thị ô “tên đăng nhập hoặc email”, sửa khóa trên có thể chưa tạo ra thay đổi nhìn thấy được. Điều đó không nhất thiết là lỗi triển khai theme.

Hướng dẫn localization của Keycloak quy định file `messages_<LOCALE>.properties`, thuộc tính `locales`, mã hóa UTF-8 và việc giữ các tham số `{0}`, `{1}`. Khi bổ sung ngôn ngữ, cần tính tới các loại login, account và email liên quan; một file tiếng Việt trong login không dịch toàn bộ hành trình. [Keycloak Localization](https://www.keycloak.org/ui-customization/localization)

Với Acme, có thể đặt tiêu chí sản phẩm như sau: người dùng chọn tiếng Việt phải hiểu được bước đăng nhập, bước khôi phục và cách quản lý bảo mật cá nhân. Những phần chưa dịch cần có phương án rơi về ngôn ngữ được chấp nhận, đồng thời được ghi nhận để hoàn thiện. Trộn ngôn ngữ ở một thông báo lỗi quan trọng có thể làm người dùng không biết mình cần sửa lỗi gì.

Bản dịch cũng cần giữ đúng ý nghĩa bảo mật. “Xóa phương thức xác thực” khác “đăng xuất”; “phiên này” khác “mọi phiên”; “yêu cầu đã được tiếp nhận” khác “địa chỉ email này có tài khoản”. Không nên làm câu văn thân thiện hơn bằng cách làm mất điều kiện hoặc phạm vi của thao tác.

Nếu một thay đổi message bundle không xuất hiện, hãy kiểm tra lần lượt loại theme đang dùng, locale đang được chọn, khóa thật của màn hình và giá trị ghi đè ở realm. Hướng dẫn localization cho phép giá trị của realm ghi đè nội dung theme; vì vậy nguồn văn bản có hiệu lực cần được xác định trước khi sửa tiếp.

## 8. Chọn theme cho đúng realm và đúng phạm vi

Một quy trình cấu hình dễ kiểm soát có thể gồm:

1. Ghi lại realm đích, tên theme và các loại mà gói đó thực sự cung cấp.
2. Đưa gói đã chuẩn bị vào môi trường thử nghiệm tương ứng với phiên bản máy chủ.
3. Trong Realm settings → Themes, chọn theme cho từng loại cần đổi rồi lưu.
4. Đi qua hành trình thật bằng tài khoản thử nghiệm phù hợp, bao gồm bước trước và sau đăng nhập.
5. Ghi nhận lựa chọn trước đó để có thể quay về khi kết quả không đạt yêu cầu.

Nếu đang nhìn Admin Console của `master`, cần kiểm tra cấu hình admin theme của chính realm đó. Không nên kết luận cấu hình không có tác dụng chỉ vì đã đổi theme ở một realm khác. Nguyên tắc chung là xác định nơi đang phục vụ giao diện trước khi sửa lựa chọn.

Trong sản phẩm đa tenant, nhận diện khách hàng phải được gắn với bối cảnh đã xác định đúng. Logo của tenant không thay thế kiểm tra tenant khi truy cập dữ liệu. Ví dụ, hiển thị logo Acme cho một người dùng không chứng minh người ấy thuộc Acme hoặc có quyền quản lý tài khoản Acme.

Vì vậy, yêu cầu “mỗi tenant một giao diện” cần được mô tả cùng cách xác định bối cảnh và điểm nào của hành trình đã biết tenant. Trước khi nhận diện được người dùng, hệ thống có thể chưa có đủ dữ liệu đáng tin để chọn nhận diện khách hàng. Đây là quyết định thiết kế cần làm rõ trước khi tạo hàng loạt bản theme gần giống nhau.

## 9. Đặt ranh giới bảo mật cho tùy biến giao diện

Theme chạm vào những nơi người dùng nhập bí mật, đọc cảnh báo và thực hiện thao tác quan trọng. Phạm vi quyền sửa theme vì thế cần được cân nhắc tương ứng với mức ảnh hưởng của nó.

| Thay đổi đề xuất | Vấn đề cần xem xét | Hướng xử lý cho Acme |
| --- | --- | --- |
| Thêm mã theo dõi hành vi lên trang đăng nhập | Dữ liệu nào có thể được đọc hoặc gửi ra ngoài? | Ưu tiên số liệu vận hành không thu nội dung trường nhập và bí mật |
| Nạp font, script hoặc ảnh từ bên thứ ba | Điều gì xảy ra khi bên ngoài lỗi hoặc thay nội dung? | Giảm phụ thuộc; đưa tài nguyên cần thiết vào quy trình phát hành có kiểm soát |
| Chèn tên người dùng vào HTML | Giá trị có thể chứa dữ liệu ngoài dự kiến không? | Giữ cơ chế xử lý và escape phù hợp, không ghép HTML tùy tiện |
| Ẩn cảnh báo hoặc nút bằng CSS | Có làm sai ý nghĩa thao tác hoặc che lỗi không? | Đánh giá theo hành trình, kiểm tra cả thông báo lỗi |
| Viết lại liên kết khôi phục bằng chuỗi cố định | Có làm mất dữ liệu giao dịch, đổi miền hoặc sai đường dẫn không? | Giữ liên kết được tạo đúng ngữ cảnh và chỉ đổi cách trình bày |
| Thêm nút thao tác quản trị riêng | API phía sau có kiểm tra quyền thực sự không? | Xác minh quyền độc lập với trạng thái hiển thị của nút |

Những tiêu chí trên là cách phân tích rủi ro cho ví dụ Acme. Chúng không thay thế việc xem chính sách bảo mật đang áp dụng cho môi trường cụ thể. Một thay đổi nhỏ về hình thức có thể có ảnh hưởng lớn nếu đưa thêm script vào nơi xử lý thông tin xác thực.

Với template máy chủ, cần đối xử như mã được tin cậy và đưa qua quy trình xem xét, quản lý phiên bản, phát hành. Không trao quyền nạp template tùy ý cho khách hàng chỉ để đáp ứng nhu cầu đổi logo. Tách dữ liệu nhận diện đã được kiểm soát khỏi khả năng sửa logic là một quyết định thiết kế cần được cân nhắc ngay từ đầu.

Ngoài ra, khả năng tiếp cận ảnh hưởng trực tiếp đến việc người dùng hoàn thành bước bảo mật. Một viền focus khó thấy có thể khiến người dùng bàn phím không chọn được nút. Một thông báo chỉ dùng màu có thể không đủ để nhận biết lỗi. Một bố cục cắt mất mã hoặc nút trên điện thoại có thể khiến việc khôi phục tài khoản bị gián đoạn.

## 10. Phát hành theme như một thành phần của hệ thống

Acme nên quản lý theme cùng phiên bản mã nguồn, phiên bản Keycloak tương thích và danh sách các phần tùy biến. Một thay đổi chỉ gồm CSS vẫn có thể phụ thuộc selector hoặc cấu trúc của theme cha. Nếu không ghi nhận phụ thuộc đó, lần nâng cấp máy chủ sẽ khó phân biệt lỗi tài nguyên với lỗi kế thừa.

Với nhiều node, cần bảo đảm cùng một phiên bản theme được triển khai tới mọi node phục vụ lưu lượng. Nếu node A có logo và template mới còn node B vẫn dùng bản cũ, người dùng có thể gặp các giao diện khác nhau giữa các yêu cầu. Việc làm mới trình duyệt không giải quyết sự khác biệt của gói triển khai trên máy chủ.

Quy trình phát hành nên lưu lại ít nhất:

- Phiên bản gói theme và phiên bản máy chủ đã được kiểm tra tương thích.
- Những loại theme được thay đổi và lựa chọn tương ứng của realm.
- Các file kế thừa bị ghi đè, đặc biệt khi có thay template.
- Những ngôn ngữ và hành trình cần kiểm tra lại.
- Cách quay về gói và lựa chọn theme trước đó.

Trong quá trình phát triển, có thể dùng cấu hình cache dành cho phát triển để quan sát thay đổi nhanh. Khi vận hành, cần dùng thiết lập cache phù hợp production. Tắt cache để tiện chỉnh sửa rồi giữ nguyên trong môi trường phục vụ người dùng sẽ làm mục tiêu phát triển lấn sang quyết định hiệu năng.

Khi nâng cấp, không chỉ so sánh ảnh trang đăng nhập. Hãy xem phần theme cha đã thay đổi, những template mình thay thế và các hành trình mới hoặc thay đổi trong bản máy chủ. Một bản tùy biến cũ vẫn hiển thị đẹp không chứng minh nó đã thể hiện đúng mọi trạng thái mới.

## 11. Bảng kiểm theo hành trình và tình huống thực hành

Đối với một bản nhận diện của Acme, có thể xây dựng bảng kiểm như sau. Đây là các ca kiểm tra đề xuất để người học thực hành; bảng không khẳng định một môi trường thực tế đã vượt qua chúng.

| Phạm vi | Tình huống | Dấu hiệu cần quan sát |
| --- | --- | --- |
| Login | Thông tin đúng và thông tin sai | Hoàn tất đúng luồng; lỗi rõ ràng, không bị lớp trang trí che |
| Login | Bước MFA hoặc phương thức khác đang được cấu hình | Hướng dẫn và thao tác tương ứng vẫn dùng được |
| Login | Giao dịch hết hạn, nút quay lại, màn hình hẹp | Người dùng hiểu trạng thái và có đường tiếp tục hợp lệ |
| Account | Một người dùng tự quản lý tài khoản | Nội dung đúng người, nhãn thao tác đúng ý nghĩa |
| Admin | Quản trị viên có phạm vi quyền hạn chế | Giao diện dễ hiểu; yêu cầu trái quyền vẫn bị kiểm soát ở máy chủ |
| Email | HTML, văn bản thuần và chặn ảnh | Nội dung cốt lõi và hướng dẫn vẫn đọc được |
| Ngôn ngữ | Việt, Anh và một thông báo chưa dịch | Cách rơi về ngôn ngữ dự kiến chấp nhận được |
| Khả năng tiếp cận | Bàn phím, phóng to, độ tương phản | Thấy vị trí focus, đọc được lỗi và thực hiện được tác vụ |
| Triển khai | Nhiều node và quay về bản trước | Tài nguyên nhất quán, có thể phục hồi lựa chọn đã ghi lại |

Hãy phân tích ba yêu cầu sau trước khi bắt tay vào sửa file:

**Yêu cầu A:** “Đổi logo và lời hướng dẫn khi khách hàng đăng nhập, đồng thời đổi tiêu đề email đặt lại mật khẩu.” Phạm vi ban đầu là login và email. Chưa có lý do để thay toàn bộ Account Console hoặc Admin Console. Cần kiểm tra cả bước mở liên kết từ thư vì đó là điểm quay lại trải nghiệm web.

**Yêu cầu B:** “Nhân viên hỗ trợ không được sửa cấu hình client; hãy ẩn mục Clients bằng admin theme.” Yêu cầu gốc là giới hạn quyền quản trị. Hãy xử lý quyền và kiểm tra API trước; phần trình bày chỉ hỗ trợ việc sử dụng sau khi ranh giới quyền đã đúng.

**Yêu cầu C:** “Thêm tiếng Việt vào trang đăng nhập là đủ cho toàn hệ thống.” Cần rà lại email, Account Console và các điểm tiếp xúc thực tế. Người dùng không nên phải chuyển ngôn ngữ hoặc suy đoán ý nghĩa khi chuyển từ yêu cầu khôi phục sang thư và về màn hình hoàn tất.

Sau bài học, người học cần giải thích được loại theme nào xử lý từng điểm tiếp xúc, phần nào chỉ là trình bày và phần nào cần cấu hình chức năng hoặc quyền riêng. Từ đó có thể chọn phạm vi tùy biến vừa đủ, giữ tính nhất quán của hành trình và chuẩn bị rõ trách nhiệm duy trì theme khi hệ thống thay đổi.