# Đồng nhất thương hiệu trên đăng nhập, email và Account Console

Người dùng thường nhìn đăng nhập, thư khôi phục và trang quản lý tài khoản như những phần của cùng một dịch vụ. Nếu ba nơi dùng ba tên gọi, ba kiểu logo và ba cách giải thích thao tác, họ phải tự đoán xem mình có đang ở đúng hệ thống hay không. Sự đứt đoạn này đặc biệt bất lợi khi người dùng đang xử lý mật khẩu, MFA hoặc một phiên truy cập đáng ngờ.

Với Keycloak, đồng nhất thương hiệu cần được thực hiện xuyên suốt hành trình. Mục tiêu là giúp người dùng nhận ra dịch vụ, hiểu thao tác và tiếp tục công việc một cách có cơ sở. Màu sắc và logo hỗ trợ nhận diện; chúng không phải bằng chứng rằng một trang hoặc email là hợp lệ.

Bài học sử dụng dịch vụ giả định **An Phát Workspace**. Nhóm triển khai muốn đồng bộ trải nghiệm đăng nhập, email bảo mật và Account Console mà vẫn giữ đúng hành vi xác thực, khôi phục và quản lý tài khoản.

## 1. Xác định những gì cần nhất quán

Một yêu cầu “đổi nhận diện Keycloak” nên được tách thành những quyết định quan sát được. Nếu chỉ nói “giống website chính”, nhóm thiết kế, nhóm vận hành và nhóm làm email có thể hiểu theo các cách khác nhau.

| Lớp nhận diện | Điều cần thống nhất | Ví dụ trong An Phát Workspace |
| --- | --- | --- |
| Tên gọi | Tên dịch vụ và tên khu vực tài khoản | Luôn dùng “An Phát Workspace”, “Tài khoản An Phát” theo ngữ cảnh đã định |
| Hình ảnh | Logo, phiên bản sáng/tối, kích thước sử dụng | Logo ngang ở đầu trang; bản thu gọn cho vùng hẹp |
| Màu và chữ | Vai trò màu, độ tương phản, font dự phòng | Màu chính cho hành động chính; cảnh báo có cách nhận biết riêng |
| Thuật ngữ | Cách gọi đăng nhập, phiên, thiết bị, phương thức xác thực | Không thay “phiên” bằng “thiết bị” khi hai khái niệm khác nhau |
| Giọng văn | Mức độ trang trọng và cách hướng dẫn | Ngắn, rõ việc cần làm; không gây áp lực khi khôi phục tài khoản |
| Điểm liên hệ | Địa chỉ hỗ trợ và thông tin tổ chức | Cùng một kênh hỗ trợ bảo mật đã được kiểm soát |
| Hành trình | Cách chuyển giữa ứng dụng, đăng nhập, thư và tài khoản | Người dùng hiểu vì sao chuyển trang và việc gì sẽ xảy ra tiếp theo |

Đồng nhất không yêu cầu ba nơi có cùng bố cục. Trang nhập OTP cần tập trung vào một tác vụ; Account Console cần điều hướng nhiều mục; email phải đọc được trong các trình đọc thư khác nhau. Có thể giữ cùng hệ thống nhận diện trong khi thay đổi cách sắp xếp cho phù hợp từng môi trường.

Tương tự, không nên áp một nhãn cho các hành động khác nghĩa. “Tiếp tục”, “Xác nhận thay đổi” và “Đăng xuất” cần thể hiện đúng tác động. Sự đồng nhất hữu ích là người dùng nhận ra các chức năng tương đương khi gặp lại. Đây cũng là mục tiêu của tiêu chí Consistent Identification trong WCAG. [W3C: Consistent Identification](https://www.w3.org/WAI/WCAG22/Understanding/consistent-identification.html)

## 2. Lập bản đồ một hành trình hoàn chỉnh

Hãy bắt đầu từ một người dùng có công việc cụ thể. Mai mở An Phát Workspace, quên mật khẩu, nhận email khôi phục, đặt mật khẩu mới rồi kiểm tra bảo mật tài khoản. Nhóm dự án cần nhìn toàn bộ chuỗi này, thay vì duyệt từng trang riêng rẽ.

```mermaid
flowchart LR
    A[Ứng dụng An Phát Workspace] --> B[Đăng nhập]
    B --> C[Yêu cầu khôi phục]
    C --> D[Email hướng dẫn]
    D --> E[Hoàn tất khôi phục]
    E --> F[Quay lại dịch vụ]
    F --> G[Account Console]
```

Tại mỗi điểm chuyển, đặt ba câu hỏi:

1. Người dùng có biết mình đang làm việc với dịch vụ nào không?
2. Lời hướng dẫn có khớp với trạng thái và tác động thật của thao tác không?
3. Người dùng có hiểu bước tiếp theo và nơi mình sẽ đến không?

Ví dụ, email ghi “Đổi mật khẩu An Phát Workspace” nhưng trang mở ra chỉ hiện “Identity Portal” có thể gây nghi ngờ. Đổi lại tên hiển thị có thể giải quyết phần nhận diện, nhưng vẫn phải kiểm tra miền truy cập, liên kết và cách hệ thống tạo URL. Không nên chỉ đặt thêm logo lên một đường dẫn sai.

Bản đồ hành trình cũng cần nhánh lỗi: liên kết hết hạn, người dùng nhập sai thông tin, mở thư trên một thiết bị khác hoặc bấm yêu cầu khôi phục nhiều lần. Một trải nghiệm đồng nhất phải giúp hiểu những trạng thái này, chứ không chỉ đẹp ở trường hợp thành công.

## 3. Phân chia trách nhiệm giữa ba loại theme và cấu hình liên quan

Keycloak có lựa chọn riêng cho login, account và email tại **Realm settings → Themes**. Login theme phục vụ các màn hình liên quan đến quá trình đăng nhập; account theme phục vụ Account Console; email theme phục vụ nội dung thư do Keycloak tạo. Chọn login theme không tự đổi hai phần còn lại. [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/#_themes)

Đối với An Phát Workspace, có thể dùng cùng tên gói `anphat-brand` nhưng gói đó phải cung cấp từng loại cần dùng. Bảng trách nhiệm sau giúp tránh sửa sai nơi:

| Yêu cầu | Nơi cần xem xét chính | Điều phải phối hợp ngoài giao diện |
| --- | --- | --- |
| Logo ở trang nhập mật khẩu và bước MFA | Login theme | Luồng xác thực và phương thức thực sự được áp dụng |
| Nhận diện trang quản lý tài khoản cá nhân | Account theme | Những khả năng tài khoản được phép sử dụng |
| Tiêu đề và cách trình bày thư khôi phục | Email theme | Cấu hình gửi thư, dữ liệu và liên kết của tác vụ |
| Địa chỉ công khai của hệ thống danh tính | Hostname và cấu hình hạ tầng liên quan | DNS, TLS, proxy, ứng dụng tích hợp |
| Tên người gửi thư | Cấu hình email của realm và hạ tầng thư | Miền gửi, khả năng gửi và vận hành thư |
| Văn bản theo ngôn ngữ | Message bundle và cấu hình localization | Nội dung đã duyệt, thuật ngữ và tham số động |
| Đường quay lại ứng dụng | Cấu hình ứng dụng/client và hành trình tương ứng | Kiểm soát địa chỉ đích, bối cảnh đăng nhập |

Nhóm thiết kế không cần nắm toàn bộ cấu hình máy chủ để viết lời hướng dẫn, nhưng phải biết ranh giới này. Ví dụ, yêu cầu “thư phải gửi từ tên An Phát” không nên được xem là đã hoàn tất chỉ vì phần chân thư HTML có dòng chữ An Phát.

Ngược lại, vận hành gửi thư thành công cũng không chứng minh nội dung đã nhất quán. Cần đánh giá cả người gửi, tiêu đề, nội dung và trang mà người nhận sẽ mở.

## 4. Tạo một đặc tả nhận diện dùng chung

Đặc tả nên đủ nhỏ để các nhóm thực hiện theo, nhưng đủ rõ để quyết định có thể kiểm chứng. Ví dụ dưới đây là **tài liệu mô tả nội bộ**, không phải schema để import vào Keycloak và không tự tạo ra theme:

```yaml
brandRevision: anphat-2026-01
productName: An Phát Workspace
accountAreaName: Tài khoản An Phát
supportUrl: https://support.anphat.example/security
visual:
  primaryColor: '#005A9C'
  textColor: '#172B4D'
  surfaceColor: '#FFFFFF'
  logoLight: anphat-logo-light.svg
  logoDark: anphat-logo-dark.svg
language:
  defaultForDesign: vi
  reviewedLanguages:
    - vi
    - en
copyRules:
  - Không yêu cầu gửi mật khẩu hoặc OTP qua email hỗ trợ
  - Nhãn thao tác phải thể hiện đúng phạm vi tác động
  - Không tự đặt thời hạn khác với chính sách thực tế
```

Các địa chỉ `.example` chỉ minh họa. Trong một hệ thống thật, địa chỉ hỗ trợ phải được quản lý và được người có trách nhiệm xác nhận.

Từ đặc tả này, nhóm web tạo cách áp dụng cho login; nhóm account áp dụng vào giao diện console; nhóm email tạo phiên bản phù hợp với thư. Không nên coi việc sao chép cùng một file CSS sang mọi nơi là bảo đảm đồng nhất. Cấu trúc trang, tài nguyên và khả năng hiển thị của các môi trường khác nhau.

Một danh mục tài nguyên nên ghi rõ:

- Logo nào dùng trên nền sáng, logo nào dùng trên nền tối và khi nào dùng bản thu gọn.
- Tên hiển thị đầy đủ, tên ngắn được phép dùng và cách xuống dòng.
- Màu nào thể hiện hành động chính, màu nào dành cho lỗi hoặc cảnh báo.
- Font chính và font dự phòng có thể hiển thị đầy đủ tiếng Việt.
- Những câu hướng dẫn dùng lại, cùng chủ sở hữu nội dung.

Nên phân biệt màu nhận diện với màu ngữ nghĩa. Nếu màu thương hiệu đỏ, không thể dựa vào màu đỏ đơn thuần để người dùng nhận ra lỗi. Nhãn, biểu tượng và lời giải thích cần phối hợp để thể hiện trạng thái.

Với chữ thông thường, WCAG 2.2 nêu mức tương phản tối thiểu 4,5:1; với chữ lớn theo định nghĩa của tiêu chí là 3:1, cùng các ngoại lệ được mô tả trong tiêu chí. Vì vậy, không nên chấp nhận mọi cặp màu chỉ vì chúng nằm trong bộ nhận diện. [W3C: Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)

## 5. Áp dụng vào trải nghiệm đăng nhập

Login là nơi người dùng phải quyết định có tiếp tục cung cấp thông tin xác thực hay không. Nhận diện nên giúp họ hiểu bối cảnh mà không làm loãng tác vụ chính. Với An Phát Workspace, thứ tự ưu tiên có thể là tên dịch vụ, hướng dẫn bước hiện tại, trường nhập và hành động tiếp theo.

Một trang đăng nhập dùng chung cho nhiều ứng dụng cần diễn đạt đúng quan hệ giữa dịch vụ danh tính và ứng dụng đang truy cập. Nếu mọi ứng dụng đều dùng “Tài khoản An Phát”, không nên khiến người dùng hiểu rằng phải tạo mật khẩu riêng cho từng ứng dụng. Nếu cần nêu ứng dụng đích, tên và đường dẫn phải xuất phát từ bối cảnh đã được cấu hình, không từ một chuỗi URL tùy ý mà người dùng gửi lên.

Hãy thiết kế các trạng thái sau cùng một hệ thống ngôn ngữ và hình ảnh:

| Trạng thái | Nội dung nên ưu tiên |
| --- | --- |
| Nhập thông tin ban đầu | Tài khoản nào dùng được, bước tiếp theo là gì |
| Có thêm phương thức xác thực | Loại thao tác cần thực hiện, cách chọn phương thức hợp lệ khác nếu có |
| Sai thông tin | Lỗi có thể hành động được, theo chính sách tiết lộ thông tin của hệ thống |
| Khôi phục | Kết quả của yêu cầu và việc người dùng nên làm tiếp theo |
| Hết hạn thao tác | Cách bắt đầu lại, tránh nhầm với lỗi mật khẩu hoặc khóa tài khoản |
| Chuyển sang nhà cung cấp danh tính | Vì sao có chuyển hướng và dịch vụ liên quan là gì |

Một câu “Đăng nhập an toàn tuyệt đối” không giúp hoàn thành bước MFA. Câu “Nhập mã từ ứng dụng xác thực của bạn” hữu ích hơn khi đúng với phương thức thực tế. Không nên viết cứng rằng mọi mã đều đến từ SMS hoặc rằng mọi người dùng đều có mật khẩu nếu hệ thống hỗ trợ các hành trình khác.

Khi thay nhận diện, giữ rõ lỗi, trạng thái vô hiệu hóa, vị trí focus và thứ tự điều hướng bằng bàn phím. Thêm một hình nền lớn nhưng làm nút tiếp tục ra khỏi vùng nhìn trên điện thoại sẽ làm giảm khả năng sử dụng tại chính nơi cần ít gián đoạn.

## 6. Email cần cùng thương hiệu và đúng ngữ cảnh giao dịch

Một thư có logo đẹp nhưng không nói rõ việc gì vừa xảy ra vẫn là một trải nghiệm yếu. Với thư khôi phục, An Phát Workspace có thể dùng cấu trúc nội dung:

1. Nhận diện dịch vụ bằng tên có thể đọc được.
2. Nêu loại yêu cầu hoặc sự kiện liên quan.
3. Hướng dẫn hành động tiếp theo bằng ngôn ngữ rõ ràng.
4. Giải thích trường hợp người nhận không thực hiện yêu cầu, phù hợp với tác vụ.
5. Cung cấp đường hỗ trợ đã được kiểm soát.

Cấu trúc này cần được điều chỉnh theo từng loại thư. Không sao chép nguyên câu của thư đặt lại mật khẩu sang thư thông báo sự kiện và giữ một nút hành động không còn phù hợp.

Khi chỉnh message bundle, có thể giới hạn thay đổi ban đầu ở tiêu đề:

```properties
passwordResetSubject=Đặt lại mật khẩu An Phát Workspace
```

Phần thân thư phải giữ đúng tham số mà template của phiên bản sử dụng. Ví dụ `{0}` hoặc `{1}` có thể được thay bằng liên kết hay dữ liệu khác tùy thông điệp. Việc bỏ tham số chỉ vì nhìn giống ký tự kỹ thuật có thể làm mất hành động chính. Cần đối chiếu từng khóa với bản đang triển khai. [Message bundle email chính thức của Keycloak](https://github.com/keycloak/keycloak/blob/main/themes/src/main/resources/theme/base/email/messages/messages_en.properties)

Cần duy trì cả HTML và văn bản thuần. Khi người nhận chặn ảnh, tên dịch vụ và lời hướng dẫn vẫn phải đọc được. Không đưa toàn bộ nội dung vào một ảnh lớn, không dùng logo làm cách duy nhất phân biệt dịch vụ và không giả định mọi trình đọc thư dùng được cùng cách bố trí như trình duyệt.

Ảnh trong thư cần địa chỉ tuyệt đối. Keycloak cung cấp các biến URL tài nguyên phù hợp như `url.resourcesUrl` và `url.resourcesCommonUrl`; đường dẫn chỉ có nghĩa trong một trang web có thể không dùng được trong email. [Mã nguồn hướng dẫn theme của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/guides/ui-customization/themes.adoc)

Liên kết khôi phục cần giữ nguyên ý nghĩa và dữ liệu giao dịch do hệ thống tạo. Không thay nó bằng địa chỉ trang chủ chỉ để URL trông gọn hơn; không đưa qua một bộ chuyển hướng theo dõi tiếp thị nếu chưa phân tích tác động đến bí mật nằm trong liên kết. Nội dung không nên tự hứa một thời hạn cố định khác cấu hình thực tế.

Tên miền là một phần cần được phối hợp với hạ tầng. Hướng dẫn hostname của Keycloak giải thích rằng URL của hệ thống xuất hiện trong các liên kết, kể cả thư khôi phục; cấu hình không đúng có thể tạo rủi ro thao túng địa chỉ. Vì thế, kiểm tra hostname và proxy cần đi cùng kiểm tra thương hiệu. [Keycloak: Configuring the hostname](https://www.keycloak.org/server/hostname)

## 7. Account Console cần tiếp nối trải nghiệm sau đăng nhập

Sau khi đã xác thực, người dùng cần cảm thấy mình tiếp tục quản lý cùng một tài khoản. Có thể dùng cùng tên khu vực tài khoản, logo và giọng văn, đồng thời giữ cấu trúc phù hợp với việc quản lý hồ sơ và bảo mật.

Với Mai, câu hỏi quan trọng là: “Tôi đang sửa tài khoản nào?”, “Thay đổi này ảnh hưởng đến đâu?” và “Tôi có thể quay lại công việc bằng cách nào?”. Một tiêu đề ngắn, thông tin tài khoản đúng bối cảnh và đường điều hướng rõ ràng có giá trị hơn việc làm console giống hệt trang giới thiệu sản phẩm.

Cần diễn đạt thận trọng các chức năng có phạm vi tác động khác nhau:

| Nội dung | Điều cần làm rõ trong thiết kế |
| --- | --- |
| Thông tin cá nhân | Phân biệt thông tin có thể sửa với thông tin do hệ thống khác quản lý |
| Phương thức xác thực | Tên gọi nhất quán với hướng dẫn trong lúc đăng nhập |
| Phiên và hoạt động | Nhãn đúng dữ liệu đang thể hiện; không đồng nhất mọi phiên với một thiết bị vật lý |
| Tài khoản liên kết | Giúp hiểu nhà cung cấp nào được liên kết và tác động của thao tác được cung cấp |
| Đường quay lại ứng dụng | Thể hiện đúng nơi đích và bối cảnh dịch vụ |

Đổi giao diện không làm tăng quyền của người dùng. Nếu muốn người dùng quản lý thành viên tenant hoặc cấu hình một ứng dụng, cần có chức năng và kiểm soát quyền phù hợp. Không nên gắn nút quản trị mới chỉ vì phần đầu trang đã có cùng logo với sản phẩm.

Về triển khai, Account Console hiện đại không có cùng mô hình từng trang như bộ form đăng nhập. Hướng dẫn Keycloak nêu account sử dụng `index.ftl` để khởi tạo ứng dụng. Vì vậy, cần chọn cách tùy biến phù hợp console đang dùng, tránh sao chép một form login rồi kỳ vọng nó thay đổi các màn hình bên trong console. [Working with themes](https://www.keycloak.org/ui-customization/themes#_theme_templates)

## 8. Ngôn ngữ và thuật ngữ là một phần của thương hiệu

Một bộ nhận diện tốt không chỉ thống nhất hình ảnh. Nếu trang đăng nhập dùng “mã xác thực”, thư dùng “mã bảo vệ” và Account Console dùng một từ tiếng Anh không giải thích, người dùng có thể hiểu thành ba thứ khác nhau.

An Phát Workspace nên có bảng thuật ngữ nhỏ cho những khái niệm xuất hiện xuyên hành trình. Ví dụ:

| Khái niệm | Cách dùng dự kiến | Điều cần tránh |
| --- | --- | --- |
| Tài khoản | Danh tính người dùng đang quản lý | Dùng lẫn với tenant hoặc ứng dụng |
| Đăng nhập | Bắt đầu truy cập sau khi đáp ứng yêu cầu xác thực | Gọi mọi bước là “đăng nhập thành công” |
| Phương thức xác thực | Cách người dùng chứng minh danh tính | Hứa một kênh cụ thể khi cấu hình có thể khác |
| Phiên | Ngữ cảnh đăng nhập theo chức năng đang mô tả | Tự đổi thành “thiết bị” trong mọi trường hợp |
| Khôi phục tài khoản | Hành trình lấy lại khả năng truy cập theo chính sách | Yêu cầu gửi mật khẩu cho người hỗ trợ |

Message bundle trong theme dùng file `messages_<LOCALE>.properties`; locale và cấu hình Internationalization phải được phối hợp cho các loại liên quan. Keycloak hỗ trợ kế thừa thông điệp và giá trị ghi đè tại realm, nên cần kiểm tra nguồn văn bản có hiệu lực khi kết quả khác dự kiến. Các tham số như `{0}` phải được bảo toàn đúng nghĩa. [Keycloak Localization](https://www.keycloak.org/ui-customization/localization)

Quy trình duyệt nội dung nên theo hành trình thay vì theo file: đọc trang bắt đầu, thư nhận được, trang mở từ thư và khu vực tài khoản bằng cùng một ngôn ngữ. Cách này dễ phát hiện việc hai nhóm đã dịch cùng một khái niệm khác nhau.

Đồng thời, cần thử với câu dài, tên dịch vụ dài và tiếng Việt có dấu. Một nhãn ngắn bằng tiếng Anh có thể vừa nút nhưng bản tiếng Việt xuống dòng. Sửa bố cục để chấp nhận nội dung đúng thường tốt hơn việc viết tắt đến mức người dùng không hiểu thao tác.

## 9. Giới hạn tùy biến để duy trì và nâng cấp

Nhóm An Phát nên ghi lại lý do cho từng phần thay đổi: tài nguyên nhận diện, câu chữ, cách trình bày hay cấu trúc. Nếu nhu cầu chỉ là đồng bộ logo và màu, không nên mặc nhiên thay toàn bộ template của luồng đăng nhập.

Theme con và việc ghi đè tối thiểu giúp nhóm thấy rõ phạm vi phải duy trì. Tên theme cha, cấu trúc CSS và cách tùy biến console phụ thuộc bản triển khai; cần đối chiếu tài liệu và nguồn của chính phiên bản đó. Một bộ nhận diện dùng được ở bản trước không chứng minh mọi trạng thái ở bản mới vẫn được thể hiện đúng.

Các tính năng hỗ trợ tạo theme cũng có trạng thái phát hành riêng. Chẳng hạn, hướng dẫn Quick Theme hiện mô tả công cụ này ở trạng thái preview/experimental. Nếu đánh giá công cụ cho nhu cầu đổi logo và màu, phải kiểm tra tình trạng hỗ trợ trong bản đang dùng; không xem đây là cơ chế mặc định có sẵn ở mọi hệ thống. Email vẫn cần được đánh giá trong phạm vi riêng. [Keycloak: Customizing with Quick Theme](https://www.keycloak.org/ui-customization/quick-theme)

Bộ nhận diện cũng không nên đưa thêm phụ thuộc không cần thiết vào nơi xử lý thông tin xác thực. Ví dụ, nạp một script tiếp thị để có cùng hiệu ứng như trang chủ có thể làm mở rộng nơi đọc dữ liệu và nơi nhận yêu cầu mạng. Cần đánh giá thay đổi theo quyền và dữ liệu nó có thể chạm tới, thay vì chỉ đánh giá hình thức.

Với tài nguyên do bên ngoài cung cấp, nên quản lý nguồn gốc, phiên bản và cách phát hành. Với template tùy biến, cần xem như thành phần mã được tin cậy. Quyền đổi nội dung nhận diện không nên tự biến thành quyền đưa template hoặc script tùy ý vào hệ thống danh tính.

## 10. Phát hành đồng bộ và chuẩn bị quay về

Một lần phát hành thương hiệu có ít nhất ba phần cần phối hợp: gói theme, lựa chọn theme của realm và những cấu hình liên quan như localization hoặc người gửi thư. Cập nhật một phần rồi tuyên bố hoàn tất có thể để lại hành trình nửa cũ nửa mới.

Có thể tổ chức lần phát hành của An Phát theo thứ tự:

1. Chốt phiên bản đặc tả, nội dung và các tài nguyên đã duyệt.
2. Chuẩn bị theme cho từng loại cần dùng, dựa trên phiên bản máy chủ mục tiêu.
3. Triển khai tới môi trường thử nghiệm và chọn đúng theme cho login, account, email.
4. Kiểm tra các hành trình cùng những cấu hình URL, ngôn ngữ và thư liên quan.
5. Đưa cùng bản tài nguyên tới các node phục vụ lưu lượng và thực hiện thay đổi cấu hình đã chuẩn bị.
6. Quan sát kết quả, giữ khả năng quay về cả gói lẫn lựa chọn cấu hình trước đó.

Với nhiều node, cùng tên theme chưa đủ; nội dung gói phải cùng phiên bản. Nếu yêu cầu đi qua node mới rồi node cũ, người dùng có thể gặp tài nguyên hoặc bố cục khác nhau. Phải xác minh tính nhất quán triển khai trước khi quy mọi khác biệt cho cache trình duyệt.

Cache ở trình duyệt, máy chủ hoặc lớp phân phối tài nguyên cũng cần được tính tới theo kiến trúc thật. Không dùng cách tắt toàn bộ cache lâu dài để thay thế một quy trình phát hành có phiên bản. Đồng thời, không xóa tài nguyên cũ quá sớm nếu các trang đang mở hoặc thư đã gửi còn cần tải chúng.

Một email đã được gửi không thể được thu hồi bằng cách đổi theme. Người nhận có thể mở nó sau khi nhận diện đã chuyển sang bản mới. Do đó, lời hướng dẫn và liên kết cần tiếp tục đúng về chức năng; khi thay miền hoặc cấu trúc đường dẫn, phải đánh giá ảnh hưởng tới những tác vụ còn hiệu lực.

## 11. Nghiệm thu theo bằng chứng của hành trình

Tiêu chí “ba nơi trông giống nhau” quá mơ hồ để nghiệm thu. Nhóm An Phát có thể dùng bảng sau để ghi nhận kết quả quan sát. Đây là các ca kiểm tra đề xuất cho người học; không phải báo cáo một hệ thống thật đã được kiểm thử.

| Ca kiểm tra | Kết quả mong đợi | Bằng chứng nên ghi nhận |
| --- | --- | --- |
| Bắt đầu đăng nhập từ ứng dụng | Tên dịch vụ, bối cảnh và hành động tiếp theo rõ ràng | Ảnh màn hình và đường đi tới màn hình |
| Đăng nhập có bước bổ sung | Thuật ngữ, logo và lỗi vẫn nhất quán | Trạng thái thành công và lỗi của bước được cấu hình |
| Yêu cầu khôi phục | Thông điệp không hứa sai hoặc tiết lộ quá chính sách | Nội dung hiển thị cùng cấu hình liên quan |
| Nhận thư HTML và văn bản thuần | Đọc được tên dịch vụ và hướng dẫn chính | Hai phiên bản nội dung, trường hợp chặn ảnh |
| Mở liên kết từ thư | Đến địa chỉ đúng, giữ đúng tác vụ và nhận diện | Miền, trạng thái giao dịch; che dữ liệu bí mật khi lưu bằng chứng |
| Mở Account Console | Hiểu đúng tài khoản, chức năng và đường quay lại | Các trang liên quan tới tác vụ thực tế |
| Đổi ngôn ngữ | Thuật ngữ và thông điệp xuyên hành trình chấp nhận được | Bảng nội dung theo locale |
| Dùng bàn phím hoặc màn hình hẹp | Vẫn thấy lỗi, focus và hoàn thành thao tác | Kết quả thử ở điều kiện tương ứng |
| Đi qua nhiều node | Cùng bản theme và tài nguyên tương thích | Phiên bản triển khai, kết quả quan sát từng node |
| Quay về bản trước | Giao diện và cấu hình trở về trạng thái đã ghi nhận | Phiên bản gói, lựa chọn theme và kết quả khôi phục |

Không lưu URL chứa token tác vụ, mật khẩu hoặc OTP vào ảnh và báo cáo chỉ để chứng minh giao diện. Có thể ghi nhận miền, loại bước và kết quả mà vẫn che dữ liệu bí mật. Bằng chứng cần đủ để đánh giá hành trình mà không tạo thêm nơi giữ thông tin nhạy cảm.

## 12. Bài tập áp dụng

Giả sử An Phát vừa phát hành bộ nhận diện mới. Trang đăng nhập đã đổi logo, email vẫn có tên dịch vụ cũ, còn Account Console hiển thị một kiểu chữ khiến tiếng Việt bị lỗi. Thư khôi phục cũng có nút “Đăng nhập ngay” dù người dùng chưa hoàn tất thay mật khẩu.

Hãy đề xuất phương án sửa với bốn đầu ra:

- Bảng các điểm tiếp xúc, loại theme hoặc cấu hình chịu trách nhiệm và người phụ trách.
- Đặc tả tên gọi, tài nguyên, thuật ngữ và nội dung cần thống nhất.
- Danh sách hành trình cần kiểm tra, bao gồm ít nhất một nhánh lỗi và một trường hợp không tải ảnh.
- Kế hoạch phát hành có phiên bản và cách quay về trạng thái trước đó.

Một đáp án hợp lý cần xem email và account như các phần riêng phải triển khai, sửa nhãn nút theo tác vụ thực tế, kiểm tra font dự phòng và thử lại toàn bộ đường khôi phục. Chỉ chép logo mới vào thêm hai thư mục sẽ chưa xử lý được các vấn đề về ngữ nghĩa, khả năng đọc và cấu hình.

Khi hoàn thành bài học, người học cần biến yêu cầu thương hiệu thành các quyết định cụ thể trên từng điểm tiếp xúc, đồng thời giữ chính xác hành vi bảo mật. Một trải nghiệm nhận diện tốt giúp người dùng hiểu hệ thống và hoàn thành tác vụ; khả năng xác thực, quyền truy cập và tính hợp lệ của liên kết vẫn phải được bảo đảm bởi các cơ chế tương ứng.