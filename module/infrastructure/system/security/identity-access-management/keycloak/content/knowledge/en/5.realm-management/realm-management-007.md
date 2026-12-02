# Thiết lập ngôn ngữ, giao diện và thông tin hiển thị

Ngôn ngữ và giao diện là phần người dùng nhìn thấy khi hệ thống chuyển họ đến Keycloak. Một trang đăng nhập rõ ràng giúp người dùng nhận ra đang đăng nhập vào dịch vụ nào, hiểu các bước MFA hoặc xác minh email và xử lý lỗi đúng cách. Những lựa chọn này cần được quản lý cùng cấu hình realm, thay vì chỉnh riêng một màn hình rồi giả định mọi bề mặt khác đã đồng bộ.

Bài học trình bày cách tổ chức locale, theme và tên hiển thị trong realm. Nội dung tập trung vào trải nghiệm danh tính dùng chung cho nhiều ứng dụng, không phụ thuộc ngôn ngữ hay framework của client.

## 1. Phân biệt định danh kỹ thuật với thông tin hiển thị

Một realm có thể mang tên kỹ thuật `workforce` nhưng hiển thị với người dùng là `Cổng nhân viên`. Một client có thể có Client ID `expense-web` nhưng tên hiển thị là `Quản lý chi phí`.

| Thuộc tính | Ví dụ | Tác động chính |
| --- | --- | --- |
| Realm name | `workforce` | URL endpoint, issuer và định danh realm |
| Realm display name | `Cổng nhân viên` | Nội dung được theme sử dụng để hiển thị |
| Client ID | `expense-web` | Định danh client trong giao thức và cấu hình |
| Client name | `Quản lý chi phí` | Nhãn dễ hiểu trên các bề mặt có sử dụng nó |
| Locale | `vi` hoặc `en` | Ngôn ngữ thông điệp theo hỗ trợ và cách chọn locale |
| Theme | Bộ giao diện đã được triển khai | Trang, style, tài nguyên và thông điệp của bề mặt tương ứng |

Đổi display name không có nghĩa đổi issuer. Ngược lại, đổi realm name có thể ảnh hưởng URL và các ứng dụng đã cấu hình tin issuer cũ.

Ví dụ:

```text
Realm name:
workforce

Display name:
Cổng nhân viên

Issuer:
https://identity.example.com/realms/workforce
```

Không đổi realm name thành một chuỗi có dấu chỉ để làm tiêu đề trang đẹp hơn. Dùng trường hiển thị cho mục đích hiển thị và giữ định danh kỹ thuật ổn định theo kế hoạch quản trị.

## 2. Xác định những bề mặt cần đồng bộ

Một trải nghiệm Keycloak có nhiều bề mặt:

- Trang đăng nhập và các bước của authentication flow.
- Trang đăng ký hoặc bổ sung thông tin tài khoản.
- Các hành động như đổi mật khẩu, cấu hình MFA và xác minh email.
- Account Console của người dùng.
- Email gửi từ realm.
- Admin Console phục vụ quản trị, nếu cần tùy chỉnh và phiên bản hỗ trợ.

Không phải mọi bề mặt đều dùng cùng bộ tài nguyên hoặc có cùng khả năng tùy chỉnh. Các loại theme khả dụng, tên theme và cơ chế mở rộng cần được đối chiếu với phiên bản đã triển khai.

Một thay đổi ở Login Theme không nên được xem là đã đổi Account Console hoặc mọi email. Tương tự, đổi realm đang chọn trong Admin Console không có nghĩa tất cả chi tiết của giao diện quản trị đều lấy theme từ realm đích đó; cần kiểm chứng bề mặt và ngữ cảnh thực tế.

### 2.1. Ghi rõ phạm vi của một thay đổi giao diện

Ví dụ yêu cầu “đổi sang tiếng Việt” cần được làm rõ thành các kết quả cụ thể:

```text
Trang đăng nhập có tiếng Việt
Thông báo lỗi quan trọng có tiếng Việt
Required actions được dịch
Email xác minh có tiêu đề và nội dung phù hợp
Account Console có ngôn ngữ mong muốn nếu thuộc phạm vi
Các client nghiệp vụ vẫn quản lý ngôn ngữ của ứng dụng theo thiết kế riêng
```

Keycloak không tự dịch giao diện của ứng dụng nghiệp vụ chỉ vì realm đã đổi ngôn ngữ mặc định.

## 3. Chuẩn bị chính sách locale

Trước khi bật đa ngôn ngữ, chọn:

1. Những ngôn ngữ nào tổ chức hỗ trợ.
2. Ngôn ngữ mặc định khi chưa có lựa chọn phù hợp.
3. Người dùng có được chọn ngôn ngữ không.
4. Những bề mặt nào đã có bản dịch đủ dùng.
5. Ai chịu trách nhiệm cập nhật bản dịch khi nâng cấp.

Một kế hoạch lab có thể là:

| Hạng mục | Lựa chọn |
| --- | --- |
| Realm | `workforce-lab` |
| Ngôn ngữ hỗ trợ | Tiếng Việt và tiếng Anh khi theme có đủ tài nguyên |
| Ngôn ngữ mặc định | Tiếng Việt nếu bản dịch tương ứng đã sẵn sàng |
| Theme đăng nhập | Theme được chọn và kiểm chứng trong phiên bản lab |
| Theme email | Bộ email đã kiểm tra với cùng thuật ngữ |
| Thuật ngữ thống nhất | Đăng nhập, đăng xuất, tài khoản, mã xác thực, xác minh email |

Không chỉ thêm mã ngôn ngữ vào cấu hình rồi kỳ vọng nội dung tự được dịch. Locale được cấu hình phải có tài nguyên thông điệp tương ứng hoặc một cơ chế bổ sung bản dịch phù hợp.

Nếu bản Keycloak hoặc theme hiện có chưa cung cấp tiếng Việt, cần triển khai bản dịch được kiểm soát trước khi công bố là ngôn ngữ hỗ trợ đầy đủ.

## 4. Bật đa ngôn ngữ trong realm

Trong Admin Console:

1. Chọn đúng realm ứng dụng.
2. Mở phần thiết lập ngôn ngữ hoặc internationalization của realm.
3. Bật khả năng đa ngôn ngữ nếu cần.
4. Chọn danh sách locale được hỗ trợ.
5. Chọn locale mặc định nằm trong danh sách phù hợp.
6. Lưu cấu hình rồi mở một lần đăng nhập mới để kiểm tra.

Tên tab có thể tương tự `Localization`, `Internationalization` hoặc được đặt cùng thiết lập theme tùy phiên bản. Kết quả cần xác nhận là danh sách locale và default locale của realm, không phải chỉ một ô chọn đã được bật.

Một phần thuộc tính cấu hình realm có thể thể hiện ý định như sau:

```json
{
  "internationalizationEnabled": true,
  "supportedLocales": ["vi", "en"],
  "defaultLocale": "vi"
}
```

Đây là phần minh họa cấu hình, không phải payload đầy đủ để nhập đè lên realm. Chỉ sử dụng `vi` khi tài nguyên tiếng Việt cho những bề mặt cần thiết đã được cung cấp và kiểm chứng.

### 4.1. Locale có thể đến từ nhiều nguồn

Keycloak có thể xét các nguồn lựa chọn ngôn ngữ như:

- Lựa chọn của người dùng trên giao diện.
- Tham số locale được hỗ trợ trong yêu cầu.
- Thuộc tính hoặc lựa chọn ngôn ngữ đã gắn với người dùng.
- Cookie liên quan đến lựa chọn locale.
- `ui_locales` trong yêu cầu OIDC.
- Header `Accept-Language` của trình duyệt.
- Ngôn ngữ mặc định của realm.

Thứ tự ưu tiên và cách fallback cần được xác nhận với phiên bản và cơ chế chọn locale đang dùng. Không kết luận cấu hình default locale sai chỉ vì một user cũ vẫn thấy ngôn ngữ đã chọn trước đó.

Một lần thử có giá trị là so sánh hồ sơ mới với hồ sơ đã từng chọn ngôn ngữ, đồng thời xem yêu cầu thực tế mà client gửi.

### 4.2. `vi` và một biến thể vùng không tự tương đương mọi nơi

Mã ngôn ngữ và mã vùng cần được dùng nhất quán với tập tài nguyên của theme. Ví dụ, một cấu hình chỉ cung cấp `vi` không nên được giả định có mọi biến thể mà một client có thể gửi.

Cần kiểm tra fallback khi trình duyệt gửi một lựa chọn không có trong danh sách hỗ trợ. Kết quả mong muốn là một ngôn ngữ hợp lệ theo chính sách, không phải trang lỗi hoặc thông điệp bị thiếu.

## 5. Client có thể gợi ý ngôn ngữ

Một client OIDC có thể gửi `ui_locales` để diễn đạt ưu tiên ngôn ngữ. Ví dụ, phần tham số liên quan có thể là:

```text
ui_locales=vi en
```

Đây chỉ là một phần của authorization request; một yêu cầu thực tế vẫn cần những tham số và kiểm tra của luồng đã chọn, như client, redirect URI, state và PKCE khi áp dụng.

`ui_locales` là gợi ý được xử lý theo khả năng và cấu hình của hệ thống. Nó không cho phép client yêu cầu một bản dịch chưa tồn tại hoặc bỏ qua danh sách locale được hỗ trợ.

Một số triển khai cũng sử dụng tham số chọn locale như `kc_locale` trên các đường đi được hỗ trợ. Cần dùng theo ngữ cảnh của Keycloak, không tự thêm vào mọi URL callback và mặc định nó có cùng tác dụng.

### 5.1. Ngôn ngữ ứng dụng và ngôn ngữ Keycloak

Ứng dụng có thể cho người dùng chọn tiếng Anh trong khi Keycloak có default locale là tiếng Việt. Để giảm chuyển đổi gây khó hiểu, nhóm tích hợp cần thống nhất cách ứng dụng gợi ý locale và cách lưu lựa chọn người dùng.

Locale không phải bằng chứng phân quyền. Một request có `ui_locales=vi` không chứng minh người gọi thuộc một tenant, một quốc gia hoặc một tổ chức cụ thể.

## 6. Chọn theme theo từng loại bề mặt

Trong phần thiết lập theme của realm, chọn các theme khả dụng cho bề mặt cần dùng. Những nhóm thường gặp gồm login, account, email và giao diện quản trị theo khả năng phiên bản.

| Nhóm | Cần kiểm tra |
| --- | --- |
| Login | Đăng nhập, lỗi, đăng ký, MFA, required actions và chuyển hướng liên quan |
| Account | Thông tin tài khoản, bảo mật tài khoản và trải nghiệm người dùng được cung cấp |
| Email | Tiêu đề, nội dung, link, bản HTML và bản văn bản nếu được cung cấp |
| Admin | Khả năng hỗ trợ, phạm vi áp dụng và tính tương thích khi nâng cấp |

Theme có tên trong cấu hình chưa chắc đã có trên mọi node. Khi chạy cụm, tài nguyên phải được triển khai đồng nhất để một request đổi node không dẫn đến thiếu giao diện hoặc thiếu bản dịch.

### 6.1. Bắt đầu từ theme được hỗ trợ

Với lần cấu hình đầu, chọn theme có sẵn trong bản phân phối và quan sát luồng đầy đủ trước khi thêm tùy chỉnh. Điều này tạo một mốc so sánh khi sau đó xuất hiện lỗi style, script hoặc thông điệp.

Nếu dùng theme riêng:

- Có phiên bản và người chịu trách nhiệm.
- Chỉ bổ sung hoặc ghi đè những gì cần thiết.
- Kiểm tra với bản Keycloak mục tiêu.
- Phân phối cùng một bản tài nguyên tới mọi node.
- Có phương án chuyển lại theme đã biết hoạt động khi cần.

Không sao chép một thư mục theme từ phiên bản cũ sang phiên bản mới rồi coi việc trang đầu vẫn mở được là bằng chứng tương thích đầy đủ.

## 7. Tổ chức thông điệp dịch

Các theme Keycloak có thể dùng các bundle thông điệp để biểu diễn văn bản theo locale. Tên file, key và cơ chế nạp phải phù hợp với theme và phiên bản đang dùng.

Một ví dụ nội dung tiếng Việt cho các key thông dụng của giao diện đăng nhập:

```properties
doLogIn=Đăng nhập
usernameOrEmail=Tên đăng nhập hoặc email
doForgotPassword=Quên mật khẩu?
```

Các key cần được đối chiếu với template hoặc tài nguyên thực tế. Thêm một key không được theme sử dụng sẽ không tự thay đổi giao diện.

### 7.1. Giữ nguyên placeholder có ý nghĩa

Một thông điệp có thể chứa placeholder để chèn tên realm, thời gian hoặc giá trị khác. Bản dịch phải bảo toàn các placeholder và quy tắc định dạng liên quan.

Ví dụ về ý tưởng:

```text
Mẫu gốc: Một hành động cần hoàn tất trong {0} phút
Bản dịch phải giữ {0} để hệ thống chèn thời gian thực tế
```

Không thay placeholder bằng một con số cố định chỉ vì trong lần thử đầu nó có giá trị đó. Nếu chính sách thời gian thay đổi, nội dung cố định có thể gây hiểu nhầm.

### 7.2. Thuật ngữ phải thống nhất giữa các bước

Nếu trang đăng nhập gọi là “mã xác thực”, email gọi là “mật mã”, còn trang MFA gọi là “mã dùng một lần”, người dùng có thể không biết chúng có cùng nghĩa hay không.

Chọn thuật ngữ phù hợp cho từng khái niệm:

- Mật khẩu của tài khoản.
- Mã dùng một lần từ thiết bị hoặc ứng dụng xác thực.
- Mã khôi phục nếu có chức năng tương ứng.
- Liên kết xác minh email.
- Phiên đăng nhập.

Không gộp mọi loại credential thành một từ để làm câu ngắn hơn. Nội dung rõ giúp giảm lỗi thao tác và yêu cầu hỗ trợ.

### 7.3. Không làm thông báo lỗi tiết lộ quá mức

Tùy chính sách của luồng, thông báo có thể cố ý không xác nhận một tài khoản có tồn tại hay không. Khi dịch hoặc tùy chỉnh, giữ mức tiết lộ phù hợp.

Không đổi một lỗi chung thành “email này đã tồn tại và đang bị khóa” nếu luồng ban đầu không cho phép công bố thông tin đó cho người gọi chưa xác thực.

## 8. Thiết lập tên hiển thị và nội dung nhận diện

Một trang đăng nhập nên giúp người dùng nhận ra ngữ cảnh đang xác thực. Các thành phần có thể gồm:

- Tên tổ chức hoặc dịch vụ.
- Tên realm dễ hiểu nếu phù hợp.
- Logo được tổ chức cho phép sử dụng.
- Một mô tả ngắn về mục đích cổng đăng nhập.
- Đường dẫn hỗ trợ đúng địa chỉ.
- Thông tin pháp lý hoặc quyền riêng tư theo yêu cầu của hệ thống.

Tên hiển thị cần phản ánh đúng dịch vụ. Không dùng một thương hiệu hoặc lời cam kết làm người dùng hiểu nhầm về tổ chức đang yêu cầu credential.

### 8.1. Display name và HTML hiển thị

Keycloak có thể cung cấp trường display name dạng văn bản và trường hiển thị có HTML theo khả năng theme. Ưu tiên văn bản thuần nếu chỉ cần đặt tên.

Nếu dùng HTML:

- Chỉ cho người có trách nhiệm phù hợp sửa nội dung.
- Giới hạn markup ở nhu cầu đã được kiểm tra.
- Không chèn dữ liệu đầu vào không tin cậy vào HTML hiển thị.
- Kiểm tra cách theme xử lý escaping và các chính sách bảo vệ liên quan.

Không nới lỏng chính sách trình duyệt hoặc cho phép script tùy ý chỉ để đặt một logo hay đổi màu tiêu đề. Tài nguyên theme là một phần đáng tin cậy của trang đang nhận credential.

### 8.2. Tên client và trang đồng ý

Nếu hệ thống sử dụng màn hình đồng ý hoặc bề mặt liệt kê ứng dụng, tên client cần có ý nghĩa với người dùng. `expense-web-prod-02` có thể hữu ích cho vận hành nhưng không phải lúc nào cũng phù hợp làm tên dịch vụ hiển thị.

Có thể giữ Client ID kỹ thuật ổn định và dùng trường tên để diễn đạt ứng dụng dễ hiểu. Kiểm tra bề mặt thực tế sử dụng trường nào trước khi kết luận thay đổi đã áp dụng.

## 9. Kiểm tra email như một phần của giao diện

Email xác minh, cập nhật mật khẩu hoặc thông báo hành động thường là một phần của luồng tài khoản. Bản dịch và thương hiệu của email cần đồng bộ với trang mà link dẫn tới.

Kiểm tra:

- Ngôn ngữ được chọn cho người nhận theo cơ chế đang dùng.
- Tiêu đề ngắn gọn và đúng hành động.
- Nội dung mô tả đúng tác dụng của link.
- Hostname và HTTPS của link đúng môi trường.
- Thời hạn được biểu diễn đúng với chính sách thực tế.
- Bản HTML đọc được trên các client thư cần hỗ trợ.
- Bản văn bản vẫn có đủ ý nghĩa nếu được cung cấp.

Ngôn ngữ email có thể không chỉ phụ thuộc vào một header của request hiện tại. Khi hành động được khởi tạo bởi quản trị viên hoặc tiến trình nền, cần kiểm tra locale của user, cấu hình và fallback tương ứng.

Không thử bản dịch email bằng cách chỉ đọc file thông điệp. Gửi một thư lab thực tế sẽ phát hiện thêm lỗi định dạng, placeholder hoặc URL.

## 10. Khả năng truy cập và hiển thị đa thiết bị

Một theme đẹp ở màn hình lớn có thể khó dùng trên điện thoại hoặc khi người dùng phóng to chữ. Kiểm tra ít nhất:

- Điều hướng bằng bàn phím và vị trí focus.
- Nhãn có thể hiểu được cho trường nhập.
- Thông báo lỗi có gắn rõ với trường hoặc hành động.
- Độ tương phản và khả năng đọc ở kích thước chữ lớn.
- Bố cục khi bản dịch dài hơn câu gốc.
- Màn hình nhỏ và chiều hiển thị khác nhau theo ngôn ngữ cần hỗ trợ.
- Công cụ đọc màn hình trong phạm vi yêu cầu sản phẩm.

Không dùng màu sắc làm dấu hiệu duy nhất của lỗi. Không che hoặc làm biến mất chức năng quan trọng như chọn phương thức xác thực chỉ để giữ bố cục gọn.

Việc đổi theme cũng cần giữ nguyên ý nghĩa các bước bảo mật. Một nút “Tiếp tục” và một nút “Hủy đăng nhập” không nên được làm giống nhau đến mức người dùng dễ thao tác nhầm.

## 11. Ma trận kiểm thử locale và theme

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| Hồ sơ trình duyệt mới, không có ưu tiên ngôn ngữ phù hợp | Dùng fallback hợp lệ của realm |
| User chọn tiếng Việt trên giao diện | Các bước tiếp theo dùng locale theo cơ chế đã thiết kế |
| User cũ đã chọn tiếng Anh | Hành vi đúng ưu tiên locale, không nhầm với lỗi default |
| Client gửi `ui_locales` có locale được hỗ trợ | Xử lý ưu tiên theo cơ chế và cấu hình của phiên bản |
| Client gửi locale chưa hỗ trợ | Fallback hợp lệ, không có thông điệp trống |
| Đăng nhập sai hoặc thiếu trường | Thông báo dịch đúng và không tiết lộ quá mức |
| MFA, đổi mật khẩu, xác minh email | Có đủ bản dịch cho các bước thuộc phạm vi |
| Email khởi tạo từ người dùng và từ quản trị | Ngôn ngữ và link đúng ngữ cảnh |
| Chuyển request giữa các node | Theme và thông điệp đồng nhất |
| Tải lại sau một lần cập nhật theme | Không bị trộn tài nguyên cũ và mới ngoài kế hoạch cache |
| Nâng cấp Keycloak | Những bề mặt và thông điệp quan trọng vẫn hoạt động |
| Điện thoại, bàn phím và chữ phóng lớn | Thao tác hoàn tất được và nội dung dễ hiểu |

Để kiểm tra fallback, ghi lại locale gửi từ client, header trình duyệt và lựa chọn cũ trong hồ sơ. Nếu không kiểm soát các nguồn này, hai lần thử có thể dùng dữ liệu đầu vào khác nhau mà người học không nhận ra.

## 12. Chẩn đoán lỗi thường gặp

### Đổi default locale nhưng giao diện không đổi

Kiểm tra lựa chọn đã lưu của user, cookie, tham số client và các nguồn ưu tiên khác. Thử bằng hồ sơ mới để tách cấu hình mặc định khỏi trạng thái đã có.

### Chỉ một phần trang được dịch

Kiểm tra locale có đủ bundle cho theme đang dùng không, key có đúng không và có fallback về ngôn ngữ khác không. Một label tùy chỉnh trong template có thể không đi qua cơ chế thông điệp.

### Một node hiển thị giao diện cũ

Kiểm tra bản tài nguyên thực sự được triển khai trên node đó và chính sách cache. Không chỉnh thủ công từng node thành các phiên bản khác nhau; đưa chúng về cùng một artifact đã được quản lý.

### Đổi Login Theme nhưng Account Console không đổi

Kiểm tra loại theme và bề mặt tương ứng. Hai giao diện có thể dùng những bộ tài nguyên hoặc cơ chế mở rộng khác nhau.

### Email có ngôn ngữ khác trang đăng nhập

Xem nguồn locale của user và cách email được khởi tạo, đồng thời kiểm tra theme email có tài nguyên của locale đó không.

### Tên hiển thị đã đổi nhưng issuer không đổi

Đây là hành vi phù hợp với sự tách biệt giữa display name và realm name. Không đổi issuer chỉ để đồng bộ một nhãn giao diện.

### Theme lỗi sau nâng cấp

So sánh thay đổi ở theme gốc, template, tài nguyên và key thông điệp của phiên bản mục tiêu. Dùng theme đã biết hoạt động để khôi phục khả năng đăng nhập theo quy trình, rồi sửa và kiểm tra lại bản tùy chỉnh.

## 13. Quản lý thay đổi giao diện như một phần triển khai

Theme và bản dịch nên được lưu phiên bản, có người sở hữu và đi qua kiểm tra phù hợp. Một thay đổi script hoặc template có thể ảnh hưởng trực tiếp đến trang đang xử lý credential và hành động tài khoản.

Quy trình hợp lý gồm:

1. Xác định bề mặt và locale bị tác động.
2. Cập nhật tài nguyên trong một bản quản lý được.
3. Thử ở realm hoặc môi trường staging phù hợp.
4. Kiểm tra các luồng chính và các trạng thái lỗi.
5. Phân phối đồng nhất tới các node.
6. Kiểm tra cache và hành vi sau triển khai.
7. Giữ phương án quay lại bản theme đã hoạt động.

Không tắt cache phát triển trên toàn bộ môi trường sản xuất chỉ để một lần sửa CSS xuất hiện nhanh hơn. Cách phát hành tài nguyên và vô hiệu hóa cache phải phù hợp với phiên bản và quy trình triển khai.

## 14. Tiêu chí hoàn thành

Một cấu hình đạt yêu cầu khi:

- Realm name, display name và issuer được phân biệt rõ.
- Danh sách locale và fallback phù hợp với tài nguyên đã có.
- Login, account, email và quản trị được kiểm tra đúng phạm vi cần tùy chỉnh.
- Các thông điệp quan trọng thống nhất thuật ngữ, giữ placeholder và không tiết lộ quá mức.
- Theme hoạt động trên những thiết bị và cách tương tác cần hỗ trợ.
- Mọi node phục vụ cùng một bản tài nguyên đã được quản lý.
- Có bằng chứng kiểm tra và cách khôi phục khi thay đổi gây lỗi.

Ngôn ngữ và giao diện tốt giúp người dùng hiểu đúng hệ thống đang yêu cầu xác thực và hành động cần thực hiện. Khi đi cùng định danh kỹ thuật ổn định và quy trình triển khai rõ ràng, những thay đổi hiển thị có thể cải thiện trải nghiệm mà vẫn giữ nguyên ranh giới tin cậy của realm và các ứng dụng.