# Thông điệp bản địa hóa và lựa chọn ngôn ngữ

Một màn hình đăng nhập có thể đã dịch các nhãn sang tiếng Việt nhưng thông báo lỗi vẫn hiện tiếng Anh. Một người dùng khác chọn tiếng Việt trong ứng dụng, chuyển sang Keycloak rồi lại thấy tiếng Anh. Hai hiện tượng này cần được chẩn đoán theo hai hướng khác nhau: **thông điệp nào được nạp** và **locale nào được chọn**.

Bản địa hóa tốt giúp người dùng hiểu đúng hành động bảo mật: đăng nhập, xác minh email, nhập mã xác thực, khôi phục mật khẩu hoặc chấp thuận quyền truy cập. Sau bài này, bạn có thể tổ chức message bundle, xác định nguồn quyết định ngôn ngữ và xây dựng một kế hoạch kiểm chứng trải nghiệm nhiều ngôn ngữ trên Keycloak.

## 1. Tách ngôn ngữ giao diện khỏi dữ liệu và chính sách

Trong bài, `locale` là ngữ cảnh ngôn ngữ dùng để trình bày giao diện. Ví dụ đơn giản là `vi` và `en`. Một triển khai còn có thể cần phân biệt biến thể theo vùng hoặc hệ chữ; khi đó phải thống nhất mã ngôn ngữ giữa ứng dụng, cấu hình realm và theme.

Ba việc sau cần được quản lý riêng:

| Phạm vi | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Văn bản giao diện | Nhãn “Mật khẩu”, nút “Đăng nhập” | Message bundle và cấu hình bản địa hóa |
| Dữ liệu người dùng | Họ tên, địa chỉ email, tên cơ quan | Giữ đúng dữ liệu, mã hóa và quy tắc nhập liệu |
| Quy tắc bảo mật | Bắt buộc MFA, quyền truy cập, thời hạn phiên | Authentication flow, chính sách và kiểm tra quyền |

Đổi ngôn ngữ không được làm thay đổi điều kiện cấp quyền. Người có giao diện tiếng Việt và người có giao diện tiếng Anh phải chịu cùng chính sách MFA nếu họ thuộc cùng phạm vi áp dụng. Một locale cũng không chứng minh quốc tịch, vị trí địa lý hay tổ chức của người dùng.

Ví dụ, ứng dụng có thể hiển thị “Tiếp tục” thay cho “Continue” dựa trên lựa chọn giao diện. API vẫn xác minh danh tính và quyền theo token cùng dữ liệu nghiệp vụ. Không lấy lựa chọn ngôn ngữ làm điều kiện cho phép xem dữ liệu của một tenant.

## 2. Hiểu bốn lớp tạo nên kết quả cuối cùng

Khi một trang hiển thị sai ngôn ngữ, hãy xác định lớp xảy ra sai lệch trước khi chỉnh sửa bản dịch.

| Lớp | Câu hỏi cần trả lời | Ví dụ sai lệch |
|---|---|---|
| Khả năng hỗ trợ | Realm và các theme đang dùng có hỗ trợ locale mong muốn không? | Đã có bản dịch nhưng realm chưa cho chọn ngôn ngữ |
| Lựa chọn locale | Yêu cầu hiện tại đang được giải quyết thành locale nào? | Hồ sơ người dùng đang ưu tiên tiếng Anh |
| Tra cứu thông điệp | Với locale đó, key nhận giá trị từ đâu? | Realm override vẫn giữ câu chữ cũ |
| Trình bày | Giá trị được hiển thị ở thành phần nào và theo ngữ cảnh nào? | Template ghi cứng tiếng Anh hoặc font thiếu dấu |

Các lớp này tạo thành một đường chẩn đoán:

```text
Yêu cầu đăng nhập + trạng thái người dùng/trình duyệt
                         |
                         v
                  Locale được chọn
                         |
                         v
           Theme và message key của màn hình
                         |
                         v
           Giá trị thông điệp có hiệu lực
                         |
                         v
                 Văn bản được render
```

Sơ đồ là mô hình phân tích, không mô tả chi tiết nội bộ của từng phiên bản. Nó giúp tránh sửa một file dịch khi lỗi thực tế nằm ở lựa chọn locale, hoặc xóa cookie khi lỗi thực tế nằm ở một key chưa được dịch.

## 3. Chuẩn bị cấu hình realm và phạm vi hỗ trợ

Trong Admin Console, mở đúng realm, vào **Realm settings → Localization**, bật **Internationalization**, chọn các ngôn ngữ hỗ trợ và locale mặc định phù hợp. Đây là cấu hình của từng realm; một realm khác trên cùng hệ thống có thể có tập ngôn ngữ khác. Tên và vị trí một số điều khiển có thể thay đổi theo phiên bản. [Hướng dẫn bật internationalization của Keycloak](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_internationalization).

Trước khi cấu hình, nhóm triển khai nên thống nhất một bảng mục tiêu như sau:

| Hạng mục | Mục tiêu minh họa |
|---|---|
| Người dùng chính | Người dùng Việt Nam và nhóm hỗ trợ dùng tiếng Anh |
| Locale được công bố | `vi`, `en` |
| Locale mặc định | `vi` |
| Ngôn ngữ dự phòng chấp nhận được | Tiếng Anh cho một số thông báo chưa dịch, có danh sách theo dõi |
| Điểm tiếp xúc cần đồng nhất | Đăng nhập, thao tác tài khoản, email phục hồi |
| Chủ sở hữu bản dịch | Nhóm sản phẩm duyệt câu chữ; nhóm IAM quản lý phát hành |

“Có hỗ trợ tiếng Việt” cần được chuyển thành một phạm vi có thể kiểm chứng. Nếu chỉ dịch màn hình nhập mật khẩu, hành trình quên mật khẩu và hướng dẫn MFA có thể vẫn gây khó khăn cho người dùng.

Đồng thời xác định theme thực sự được chọn cho từng loại giao diện. Nếu một client có cấu hình chọn login theme riêng trong môi trường đang dùng, kiểm tra cả trường hợp đó. Việc chỉnh theme mặc định của realm không đủ để giải thích mọi màn hình nếu các đường truy cập đang dùng theme khác nhau.

## 4. Tổ chức message bundle với số lượng override cần thiết

Keycloak dùng các file `messages_<LOCALE>.properties` theo loại theme; theme con kế thừa thông điệp từ theme cha. Vì vậy, có thể ghi đè những key cần thay đổi thay vì sao chép toàn bộ bundle. Mỗi ngôn ngữ bổ sung cần được khai báo trong thuộc tính `locales`; hướng dẫn chính thức yêu cầu xem xét đồng bộ các loại `login`, `account` và `email`. [Cấu trúc bản địa hóa theme](https://www.keycloak.org/ui-customization/localization).

Ví dụ dưới đây minh họa vị trí file cho một theme tùy chỉnh tên `portal`. Đây là cấu trúc tham khảo, không phải một gói theme hoàn chỉnh:

```text
themes/
└── portal/
    ├── login/
    │   ├── theme.properties
    │   └── messages/
    │       ├── messages_en.properties
    │       └── messages_vi.properties
    ├── account/
    │   ├── theme.properties
    │   └── messages/
    │       └── messages_vi.properties
    └── email/
        ├── theme.properties
        └── messages/
            └── messages_vi.properties
```

Trong file `theme.properties` tương ứng, cấu hình danh sách ngôn ngữ, đồng thời giữ các thuộc tính cha và tài nguyên phù hợp với loại theme đang triển khai:

```properties
locales=en,vi
```

Không thay toàn bộ `theme.properties` hiện có bằng một dòng ví dụ. Theme đăng nhập, trang tài khoản và email có nhu cầu tài nguyên khác nhau; việc chọn theme cha phải theo phiên bản và loại giao diện cụ thể.

Ví dụ một phần nội dung `login/messages/messages_vi.properties`:

```properties
usernameOrEmail=Tên đăng nhập hoặc email
password=Mật khẩu
```

Hai key trên là ví dụ về nhãn trong login theme; chúng không tự tạo một màn hình mới. Nếu muốn dịch một thông báo khác, cần xác định đúng key mà màn hình thực tế sử dụng trên phiên bản đã triển khai. Đặt một key có tên tự suy đoán vào bundle sẽ không làm template tự tìm đến nó.

Tên hiển thị của ngôn ngữ trong bộ chọn cũng có thể được định nghĩa bằng key theo mẫu `locale_vi`, chẳng hạn:

```properties
locale_vi=Tiếng Việt
```

Theo hướng dẫn Keycloak, nhãn bộ chọn được bổ sung vào bundle tiếng Anh của các theme liên quan. Các key bị thiếu có thể dẫn đến văn bản tiếng Anh dự phòng. [Hướng dẫn thêm ngôn ngữ và nhãn bộ chọn](https://www.keycloak.org/ui-customization/localization).

Dùng bản dịch tối thiểu có chủ đích giúp giảm gánh nặng khi nâng cấp. Ví dụ, nếu đội ngũ chỉ muốn đổi cách gọi “tên đăng nhập”, chỉ giữ override liên quan. Sao chép hàng trăm dòng từ phiên bản cũ có thể giữ lại thông báo lỗi thời dù theme cha đã được cải thiện.

## 5. Giữ UTF-8 và hợp đồng của thông điệp

File properties của theme hiện dùng UTF-8 làm encoding mặc định. Một số hướng dẫn cũ từng sử dụng dòng chú thích `# encoding: UTF-8`; cơ chế chú thích đó đã bị loại bỏ, nên phải lưu đúng encoding của file thay vì trông chờ chú thích. [Ghi chú nâng cấp về encoding của Keycloak](https://www.keycloak.org/docs/latest/upgrading/index.html#_language_files_for_themes_default_to_utf_8_encoding).

Với tiếng Việt, kiểm tra cả chuỗi có nhiều dấu như “Xác nhận địa chỉ thư điện tử” và những ký tự xuất hiện trong tên riêng. Một file mở đúng ở máy biên soạn chưa chứng minh bản đóng gói cuối cùng giữ nguyên encoding. Cần kiểm tra văn bản sau khi triển khai qua đúng đường phân phối theme.

Thông điệp còn có hợp đồng tham số. Ví dụ, giá trị `{0}` hoặc `{1}` là vị trí nhận dữ liệu do nơi sử dụng cung cấp; không phải phần chữ có thể tùy ý xóa khi dịch. [Tham số của message bundle](https://www.keycloak.org/docs/26.0.8/server_development/index.html#_themes).

Giả sử một template tùy chỉnh của tổ chức đã được thiết kế để gọi key `portal.recoveryHint`, truyền địa chỉ hỗ trợ ở vị trí `{0}`. Bundle riêng có thể có:

```properties
# Key do template tùy chỉnh của tổ chức sử dụng
portal.recoveryHint=Nếu cần trợ giúp, liên hệ {0}.
```

Key này là ví dụ của tổ chức, không phải key có sẵn của Keycloak. Bản dịch phải giữ `{0}` để nơi gọi có thể điền dữ liệu. Nếu bản dịch bỏ tham số hoặc thay nó thành `{email}`, câu chữ có thể mất thông tin hay xuất hiện nguyên placeholder.

Một quy trình dịch nên cung cấp cho người biên soạn đủ ngữ cảnh:

| Thông tin | Ví dụ |
|---|---|
| Key | `portal.recoveryHint` |
| Nơi xuất hiện | Trang hỗ trợ sau bước phục hồi |
| Ý nghĩa tham số | `{0}` là địa chỉ hỗ trợ do hệ thống cung cấp |
| Kiểu nội dung | Văn bản thông thường |
| Điều cần giữ | Placeholder, thông điệp hành động, không thêm HTML |

Đừng thêm thẻ HTML vào mọi thông điệp để làm chữ đậm hoặc xuống dòng. Một key có thể được sử dụng trong nhiều ngữ cảnh trình bày. Việc đưa markup vào bản dịch phải được thiết kế tại thành phần render và bảo đảm xử lý đầu ra đúng ngữ cảnh. Dữ liệu động như tên hiển thị cũng không trở thành HTML đáng tin cậy chỉ vì được chèn vào câu đã dịch.

## 6. Hiểu thứ tự chọn ngôn ngữ của Keycloak

Với logic mặc định được mô tả trong tài liệu Keycloak, hệ thống chọn nguồn đầu tiên khả dụng theo thứ tự dưới đây. Tập locale được hỗ trợ vẫn phải được cấu hình phù hợp.

| Ưu tiên | Nguồn |
|---:|---|
| 1 | Người dùng chọn trực tiếp ở bộ chọn ngôn ngữ |
| 2 | Locale ưu tiên trong hồ sơ khi đã biết người dùng |
| 3 | Gợi ý từ client, ví dụ `ui_locales` |
| 4 | Locale được nhớ bằng cookie trình duyệt |
| 5 | Header `Accept-Language` |
| 6 | Locale mặc định của realm |
| 7 | Tiếng Anh dự phòng |

Khi xác thực, Keycloak cập nhật cookie locale; lựa chọn chủ động trên trang đăng nhập cũng có thể được lưu vào hồ sơ người dùng tại thời điểm này. [Quy tắc chọn locale của Keycloak](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_user_locale_selection).

Từ thứ tự này có thể suy luận một số tình huống vận hành:

**Tình huống A: ứng dụng yêu cầu tiếng Việt nhưng người dùng có hồ sơ tiếng Anh.** Nếu Keycloak đã xác định được người dùng và có locale hồ sơ phù hợp, nguồn hồ sơ đứng trước gợi ý client. Hiện tượng này không đủ để kết luận ứng dụng gửi sai tham số. Cần quan sát trạng thái người dùng tại bước đang hiển thị.

**Tình huống B: người dùng mới trên trình duyệt đã từng được người khác sử dụng.** Trước khi biết danh tính hiện tại, cookie còn lại có thể ảnh hưởng ngôn ngữ. Khi kiểm chứng “lần truy cập đầu tiên”, phải tách trường hợp trình duyệt sạch khỏi trường hợp chỉ vừa đăng xuất. Đăng xuất phiên và xóa mọi tùy chọn trình duyệt là hai thao tác có mục đích khác nhau.

**Tình huống C: đặt locale mặc định thành tiếng Việt nhưng máy thử vẫn hiện tiếng Anh.** Locale mặc định nằm gần cuối thứ tự. Các tín hiệu phía trên có thể tiếp tục quyết định giao diện. Thay mặc định của realm không phải cách ép mọi yêu cầu hiện hữu sang một ngôn ngữ.

**Tình huống D: trước và sau khi nhận diện người dùng xuất hiện ngôn ngữ khác nhau.** Hãy ghi lại thời điểm Keycloak bắt đầu biết người dùng, gợi ý client và locale hồ sơ. Việc một nguồn ưu tiên mới trở nên khả dụng có thể giải thích thay đổi. Cần tái hiện đúng flow thay vì chỉ mở trực tiếp trang đăng nhập trong một tab mới.

Nếu môi trường dùng bộ chọn locale tùy chỉnh, bảng mặc định không đủ mô tả hệ thống. Đội vận hành cần ghi lại quy tắc đã tùy biến và kiểm chứng bằng cấu hình thực tế; bài này không yêu cầu phát triển provider.

## 7. Truyền gợi ý ngôn ngữ từ ứng dụng bằng `ui_locales`

Trong OpenID Connect, `ui_locales` là tham số tùy chọn của authorization request: một danh sách mã ngôn ngữ BCP 47 phân cách bằng dấu cách, theo thứ tự ưu tiên. Ví dụ `vi en` thể hiện ưu tiên tiếng Việt rồi tiếng Anh. Đây là mong muốn về giao diện; phía cung cấp danh tính không nên trả lỗi chỉ vì các locale yêu cầu không được hỗ trợ. [OpenID Connect Core, Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Nếu thư viện OIDC của ứng dụng hỗ trợ tùy chọn locale, dùng tùy chọn đó để tạo yêu cầu. Khi cần quan sát URL, phần giá trị đã mã hóa có thể trông như:

```text
ui_locales=vi%20en
```

Đây chỉ là một tham số minh họa, không phải authorization request đầy đủ. Các thành phần bảo vệ luồng đăng nhập vẫn phải do thư viện và cấu hình OIDC xử lý đúng.

Có thể đặt ra hợp đồng tích hợp sau cho một cổng dịch vụ:

1. Ứng dụng ánh xạ lựa chọn giao diện của mình sang các locale realm hỗ trợ.
2. Lần bắt đầu đăng nhập gửi danh sách ưu tiên thích hợp.
3. Ứng dụng chấp nhận việc Keycloak còn áp dụng lựa chọn người dùng và các nguồn ưu tiên khác.
4. Sau đăng nhập, ứng dụng dùng chính cơ chế bản địa hóa của mình để hiển thị trang nghiệp vụ.

Gợi ý ở authorization request không tự đồng bộ toàn bộ kho bản dịch của ứng dụng. Nó cũng không bảo đảm hồ sơ người dùng đã được cập nhật. Nếu sản phẩm muốn có một tùy chọn ngôn ngữ thống nhất giữa nhiều ứng dụng, phải thiết kế nơi lưu sở thích và cách cập nhật rõ ràng, đồng thời vẫn xử lý người dùng chưa đăng nhập.

Không nhầm `ui_locales` với ngôn ngữ của các claim hoặc với quyền truy cập. Dịch nhãn “Đơn vị” không làm thay đổi giá trị tổ chức trong token. Gợi ý ngôn ngữ cũng không tự truyền sang mọi nhà cung cấp danh tính bên ngoài, nhất là khi giao thức và khả năng của đối tác khác nhau.

## 8. Dùng realm override có chủ đích

Realm override ghi đè giá trị của key theo ngôn ngữ trên phạm vi realm, kể cả khi theme đã cung cấp bản dịch. Keycloak có màn hình **Effective message bundles** để tra giá trị theo theme, ngôn ngữ và loại theme. Tài liệu khuyến nghị cân nhắc kỹ trước khi dùng realm override làm cách bản địa hóa chính. [Realm overrides và effective message bundles](https://www.keycloak.org/ui-customization/localization).

Có thể chọn nơi đặt câu chữ dựa trên phạm vi thay đổi:

| Nhu cầu của tổ chức | Hướng thiết kế |
|---|---|
| Bộ bản dịch sản phẩm được phát hành cùng theme | Quản lý trong theme, có lịch sử phiên bản |
| Một realm có cách gọi riêng, cần áp dụng rộng | Cân nhắc realm override có ghi nhận chủ sở hữu |
| Một màn hình tùy chỉnh mới có nội dung riêng | Xác định key và cách gọi trong theme rồi thêm bản dịch |
| Một thông báo đang hiện giá trị bất ngờ | Tra giá trị có hiệu lực trước khi sửa nhiều nơi |

Ví dụ, theme mới đã sửa nhãn email nhưng realm vẫn giữ override từ đợt triển khai cũ. Phát hành lại cùng theme nhiều lần không loại bỏ override đó. Bằng chứng hữu ích là bộ ba **theme đang dùng – locale đang chọn – key đang tra**, kèm giá trị effective và bản ghi override tương ứng.

Trong vận hành, coi override là cấu hình cần quản lý thay đổi. Ghi lý do, người chịu trách nhiệm và cách hoàn tác. Nếu các realm được quản lý bằng quy trình riêng, đảm bảo một bản sửa khẩn cấp trên Console không bị mất dấu khi cấu hình được đồng bộ lần sau.

Không đưa đường dẫn chứa token, thông tin tài khoản thử nghiệm hoặc dữ liệu nhạy cảm vào câu chữ chung. Thông điệp bản địa hóa có thể xuất hiện cho nhiều người dùng hơn dự kiến.

## 9. Giữ nguyên ý nghĩa bảo mật khi dịch

Bản dịch tác động trực tiếp đến quyết định của người dùng. Một nút mô tả sai hành động có thể khiến họ chấp thuận nhầm thao tác hoặc hiểu sai bước xác minh.

Một số ví dụ cần được xem xét theo ngữ cảnh:

| Câu chữ hoặc thành phần | Điều cần xác nhận |
|---|---|
| “Ghi nhớ đăng nhập” | Phản ánh đúng hành vi phiên của tùy chọn đang có |
| Hướng dẫn nhập OTP | Nói rõ lấy mã ở đâu, tránh nhầm với mã khôi phục |
| Email phục hồi | Phân biệt yêu cầu đã được tiếp nhận và mật khẩu đã được đổi |
| Thông báo chấp thuận | Giữ rõ ứng dụng và loại thông tin được yêu cầu |
| Nút xóa phương thức xác thực | Diễn đạt đúng hậu quả, không dùng nhãn mơ hồ như “Xong” |

Không làm thông báo lỗi chi tiết hơn chính sách mong muốn chỉ để câu văn có vẻ hữu ích. Ví dụ, nếu flow cố ý trả phản hồi chung khi khôi phục mật khẩu, bản dịch không nên tự khẳng định tài khoản tồn tại hoặc không tồn tại. Cũng không dịch một lỗi thất bại thành thông báo nghe như thao tác đã thành công.

Đối với thông tin động, cần phân biệt phần người dùng phải đọc với phần họ có thể sao chép. Địa chỉ email, mã và tên miền phải được giữ chính xác. Không “Việt hóa” tên host, sửa ký tự trong đường dẫn hoặc chèn khoảng trắng vào dữ liệu có ý nghĩa máy đọc.

Một bộ thuật ngữ ngắn sẽ giúp các màn hình nhất quán: “đăng nhập”, “đăng xuất”, “xác minh”, “mã xác thực”, “mã khôi phục”, “khóa bảo mật”. Tuy nhiên, không bắt mọi key dùng cùng một từ nếu ngữ cảnh khác nhau. Người duyệt cần nhìn cả màn hình và bước trước đó, không chỉ bảng hai cột ngôn ngữ.

## 10. Kiểm chứng theo trạng thái và hành trình

Kế hoạch kiểm chứng phải bao phủ cả việc chọn locale và việc nạp đúng thông điệp. Chỉ chụp màn hình trang đăng nhập ở một tài khoản quen thuộc sẽ bỏ sót phần lớn khác biệt trạng thái.

Bảng dưới là kế hoạch thử nghiệm đề xuất cho realm hỗ trợ `vi` và `en`; kết quả mong đợi phải được đối chiếu với cấu hình và flow cụ thể:

| Ca thử | Thiết lập | Bằng chứng cần quan sát |
|---|---|---|
| Truy cập sạch | Không có hồ sơ đã biết, cookie hoặc gợi ý client | Ảnh hưởng của `Accept-Language` và locale mặc định |
| Gợi ý từ ứng dụng | Gửi `ui_locales=vi en` | Locale thực tế tại màn hình được render |
| Hồ sơ có sở thích | Người dùng thử đã lưu locale khác gợi ý client | Kết quả khi danh tính đã được nhận diện |
| Chọn chủ động | Đổi bằng bộ chọn trên trang đăng nhập rồi hoàn tất | Giao diện kế tiếp và hành vi ở lần truy cập sau |
| Trình duyệt dùng chung | Có locale từ người dùng thử trước | Hành vi trước và sau bước nhận diện người mới |
| Locale không hỗ trợ | Gửi một locale ngoài tập công bố | Cách dự phòng và khả năng tiếp tục đăng nhập |
| Thiếu một key | Theme thử nghiệm thiếu đúng key đã biết | Câu chữ dự phòng, không chỉ locale của trang |
| Có realm override | Đặt một key thử nghiệm đã kiểm soát | Giá trị effective và văn bản trên đúng màn hình |
| Tải trang tài khoản | Dùng Account Console trong phạm vi hỗ trợ | Tính nhất quán của các bước quản lý tài khoản |
| Phục hồi và xác minh | Dùng hộp thư thử, không dùng dữ liệu thật | Câu chữ email, liên kết và bước quay lại Keycloak |

Ngoài đường đi thành công, kiểm tra những trạng thái làm xuất hiện thông điệp riêng: sai thông tin xác thực, phiên hết hạn, liên kết không còn dùng được, required action, hướng dẫn MFA và màn hình chấp thuận nếu có.

Kiểm tra giao diện cũng cần những điều kiện trình bày thực tế:

- Văn bản tiếng Việt dài hơn vẫn nằm trong nút, nhãn và hộp thông báo.
- Dấu tiếng Việt không bị mất ở font tải từ nguồn khác hoặc trong email.
- Khi phóng to hoặc dùng màn hình hẹp, người dùng vẫn thấy thao tác quan trọng.
- Bộ chọn ngôn ngữ dùng được bằng bàn phím và tên ngôn ngữ dễ nhận biết.
- Thuộc tính ngôn ngữ của trang phù hợp để công cụ đọc màn hình phát âm đúng.

Nếu bổ sung ngôn ngữ viết từ phải sang trái, tạo một nhánh kiểm tra bố cục riêng. Đạt yêu cầu với tiếng Việt không chứng minh theme đáp ứng mọi hướng chữ.

## 11. Chẩn đoán sự cố theo bằng chứng

Một yêu cầu hỗ trợ nên ghi môi trường và phiên bản, realm, client hoặc đường đi bắt đầu đăng nhập, loại theme, locale mong muốn, locale quan sát được và thời điểm trong flow. Với dữ liệu phiên, chỉ ghi thông tin cần thiết; tránh sao chép authorization code, cookie phiên hoặc token vào phiếu lỗi.

| Hiện tượng | Hướng kiểm tra trước |
|---|---|
| Không có lựa chọn tiếng Việt | Internationalization, locale công bố, theme thực sự được chọn |
| Cả trang dùng ngôn ngữ ngoài dự kiến | Nguồn chọn locale và trạng thái nhận diện người dùng |
| Chỉ một vài nhãn là tiếng Anh | Key thiếu, key thay đổi theo phiên bản, giá trị dự phòng |
| Sửa file nhưng câu chữ không đổi | Bản theme đã triển khai, realm override, cache liên quan |
| Chỉ email sai ngôn ngữ | Email theme, bundle và ngữ cảnh của hành động gửi email |
| Câu chữ của IdP ngoài vẫn khác | Phạm vi kiểm soát và khả năng bản địa hóa của IdP đó |
| Hiện ký tự lỗi hoặc dấu sai | Encoding từ nguồn đến gói phát hành và font thực tế |
| Chỉ lời nhắc sẵn có của trình duyệt khác tiếng | Thành phần do trình duyệt tạo và cấu hình ngôn ngữ trình duyệt |

Đặc biệt, đừng nhầm “tất cả node đã nhận cùng gói theme” với “mọi lớp cache đã có cùng trạng thái”. Khi điều tra, kiểm tra bản phát hành thực tế trên các node phục vụ, trạng thái cache của Keycloak và tài nguyên tĩnh ở trình duyệt hoặc tầng phân phối. Cách vô hiệu hóa hay làm mới cache phải theo tài liệu và quy trình của môi trường, không biến cấu hình phát triển thành mặc định sản xuất.

Nếu chỉ một màn hình lỗi, dùng đúng đường đi đã tạo ra màn hình đó để tái hiện. Mở trực tiếp một URL tương tự có thể tạo trạng thái xác thực khác, dẫn đến kết luận sai về lựa chọn locale.

## 12. Phát hành và quản lý thay đổi bản dịch

Một bản phát hành bản địa hóa nên có danh sách locale hỗ trợ, các điểm tiếp xúc được bao phủ, theme tương thích với phiên bản Keycloak và những khoảng thiếu bản dịch đã biết. Gắn phiên bản cho theme giúp người vận hành biết bộ câu chữ nào đang chạy khi nhận phản ánh từ người dùng.

Quy trình áp dụng có thể gồm:

1. Duyệt thay đổi theo key, ý nghĩa tham số và ảnh hưởng hành động bảo mật.
2. Đóng gói theme bằng cùng quy trình được dùng cho môi trường triển khai.
3. Thử trên môi trường kiểm thử với các trạng thái locale trong bảng phía trên.
4. Ghi nhận mọi realm override cần đi kèm hoặc cần gỡ bỏ có chủ đích.
5. Triển khai đồng nhất, theo dõi phản hồi và giữ bản trước để hoàn tác.

Khi nâng cấp Keycloak, so sánh các key tùy chỉnh với giao diện thực tế của phiên bản đích. Một câu dịch còn nằm trong file không có nghĩa màn hình mới vẫn sử dụng nó. Ngược lại, các bước xác thực mới có thể tạo thêm thông điệp cần dịch dù trang nhập mật khẩu không thay đổi.

Không cần làm mọi lần sửa dấu câu thành một dự án lớn, nhưng cần giữ khả năng trả lời ba câu hỏi: ai đổi nội dung, nội dung áp dụng ở đâu và có thể quay về phiên bản nào. Điều này đặc biệt hữu ích với email phục hồi, hướng dẫn phương thức xác thực và trang chấp thuận.

## 13. Bài tập áp dụng

Hãy thiết kế phương án cho một cổng dịch vụ hỗ trợ tiếng Việt và tiếng Anh, có đăng nhập, quản lý tài khoản và phục hồi mật khẩu. Nhóm sản phẩm muốn tiếng Việt là mặc định nhưng vẫn tôn trọng lựa chọn chủ động của người dùng.

Chuẩn bị các đầu ra sau:

1. Bảng locale, phạm vi màn hình và bên chịu trách nhiệm bản dịch.
2. Một phần message bundle chứa hai nhãn thực sự được dùng và một key riêng có tham số cho template giả định; ghi rõ key nào là tùy chỉnh.
3. Mô tả cách ứng dụng gửi `ui_locales` và lý do không coi nó là lệnh ép ngôn ngữ.
4. Phân tích một ca hồ sơ ưu tiên `en`, ứng dụng gợi ý `vi`, rồi người dùng chọn trực tiếp `vi`.
5. Kế hoạch điều tra khi theme mới đã phát hành nhưng một nhãn vẫn giữ câu cũ do realm override.

Đầu ra đạt yêu cầu khi phân biệt được **locale đã chọn**, **giá trị key có hiệu lực** và **nơi thực sự render văn bản**. Với mỗi hiện tượng, cần có dữ kiện để kiểm chứng thay vì mặc định rằng toàn bộ lỗi đều nằm trong file dịch.