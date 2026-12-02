# Di trú hostname, realm hoặc hệ thống nhận dạng

Di trú nền tảng danh tính là thay đổi một điểm tin cậy mà nhiều ứng dụng cùng phụ thuộc. Chuyển dữ liệu thành công chưa đủ: người dùng phải được nhận diện đúng người, quyền không bị mở rộng, MFA vẫn đáp ứng chính sách và các ứng dụng phải phân biệt được token hợp lệ với token đến từ nguồn ngoài dự kiến.

Ba tình huống thường gặp là đổi hostname công khai của Keycloak, chuyển người dùng sang một realm khác và chuyển từ Keycloak sang một hệ thống danh tính khác hoặc theo chiều ngược lại. Chúng có thể diễn ra cùng lúc, nhưng nên được phân tích riêng để giảm số giả định phải chứng minh trong một lần chuyển đổi.

Bài này tập trung vào kế hoạch di trú, ánh xạ danh tính và hợp đồng OIDC/SAML, độc lập với ngôn ngữ lập trình của các ứng dụng kết nối.

## 1. Nhận diện đúng phạm vi thay đổi

| Tình huống | Điều có thể thay đổi | Rủi ro chính |
|---|---|---|
| Đổi máy chủ phía sau nhưng giữ URL công khai | Hạ tầng, IP, chứng chỉ, cơ sở dữ liệu hoặc topology | Dịch vụ gián đoạn, khóa và cấu hình không đồng bộ |
| Đổi hostname công khai | URL issuer/endpoint tùy cấu hình, cookie, callback với IdP ngoài | Client từ chối token, mất phiên, liên kết hành động cũ không dùng được |
| Chuyển sang realm khác | Không gian danh tính, URL realm, client, role, group và policy | Nhầm người dùng, mất liên kết ứng dụng, cấp sai quyền |
| Chuyển hệ thống nhận dạng | Issuer, subject, cơ chế MFA, schema claims, phiên và quản trị | Mất tương thích giao thức và khả năng kiểm soát vòng đời tài khoản |
| Tách hoặc gộp tenant | Ranh giới dữ liệu và quyền | Trộn danh tính hoặc quyền giữa các tổ chức |

Không mặc định một hostname là một realm, hoặc một realm tương ứng chính xác với một tenant nghiệp vụ. Trước di trú, cần vẽ quan hệ giữa tenant, realm, client, người dùng và dữ liệu ứng dụng.

Cũng cần phân biệt URL quản trị, URL nội bộ và URL danh tính mà client nhìn thấy. Thay địa chỉ quản trị không nhất thiết phải thay issuer; đổi issuer lại có ảnh hưởng sâu đến hợp đồng tin cậy dù trang đăng nhập trông giống hệt.

## 2. Issuer và subject là nền tảng của ánh xạ danh tính

### 2.1. Không dùng email làm khóa di trú mặc định

Trong OIDC, ứng dụng cần diễn giải `sub` trong ngữ cảnh của `iss`. Một mô hình khóa danh tính bên ngoài thường dùng là:

```text
Danh tính bên ngoài = (issuer, subject)
```

Hai token có cùng `sub` nhưng khác issuer không tự động đại diện cùng một người. Email có thể đổi, được tái sử dụng, chưa được xác minh hoặc xuất hiện ở nhiều tổ chức. Tên đăng nhập cũng có thể trùng hoặc thay đổi.

Nếu ứng dụng lưu quyền sở hữu tài nguyên bằng email rồi tự ghép tài khoản sau di trú, người dùng có thể mất dữ liệu hoặc được gắn vào dữ liệu của người khác.

Một mô hình an toàn hơn là có định danh nội bộ ổn định ở ứng dụng và bảng liên kết có nguồn gốc rõ ràng:

| Định danh nội bộ | Issuer cũ | Subject cũ | Issuer mới | Subject mới | Cơ sở xác minh |
|---|---|---|---|---|---|
| user-1042 | `https://login-old.example.test/realms/staff` | old-sub-17 | `https://login.example.test/realms/workforce` | new-sub-991 | Định danh nguồn đã kiểm chứng và quy trình liên kết được duyệt |

Bảng này là mô hình dữ liệu của ứng dụng hoặc hệ thống điều phối di trú, không phải một bảng cần thêm trực tiếp vào cơ sở dữ liệu Keycloak.

### 2.2. Xây dựng bảng ánh xạ có thể kiểm chứng

Nguồn ánh xạ có thể là một định danh nhân sự ổn định, định danh bất biến của thư mục người dùng hoặc một quy trình người dùng chứng minh quyền sở hữu hai tài khoản. Độ tin cậy phải được đánh giá cho từng nguồn.

Bảng ánh xạ cần phát hiện:

- Một tài khoản nguồn bị gắn với nhiều người dùng đích ngoài chủ đích.
- Nhiều tài khoản nguồn bị gộp vào một tài khoản đích không được duyệt.
- Tài khoản không có định danh nguồn đủ tin cậy.
- Xung đột email, tên đăng nhập hoặc định danh giữa các tenant.
- Người dùng đã nghỉ việc, bị khóa hoặc thuộc diện điều tra.

Những xung đột này phải được xử lý trước khi cho đăng nhập diện rộng. Không tự động gộp tài khoản chỉ vì chuỗi email giống nhau.

### 2.3. Không giả định subject giữ nguyên khi chuyển realm

Việc sao chép, nhập hoặc tái tạo người dùng có thể ảnh hưởng đến định danh tùy phương pháp và hệ thống đích. Ngay cả khi `sub` giữ nguyên về chuỗi ký tự, issuer có thể đã đổi.

Cần lấy bằng chứng từ token thử nghiệm thực tế cho từng nhóm người dùng, bao gồm người dùng nội bộ, người dùng federation và người dùng liên kết IdP ngoài. Không suy ra hợp đồng danh tính từ việc tên hoặc email vẫn giống trước.

## 3. Đổi hostname: giữ điểm tin cậy hay tạo điểm tin cậy mới?

### 3.1. Giữ URL danh tính công khai

Nếu mục tiêu chỉ là chuyển hạ tầng, giữ một hostname danh tính ổn định có thể giảm số thay đổi mà client phải tiếp nhận. Khi đó, DNS hoặc điểm định tuyến có thể đưa cùng URL công khai đến hệ thống mới.

Tuy nhiên, vẫn phải chứng minh:

- Issuer và các endpoint công bố giữ đúng hợp đồng.
- Hệ thống đích phục vụ đúng dữ liệu, client và vật liệu khóa theo kế hoạch.
- TLS, proxy, cookie và đường dẫn công khai hoạt động đúng.
- Nguồn ghi có thẩm quyền được xác định; không có hai bản dữ liệu tách biệt cùng nhận thay đổi ngoài dự kiến.
- Các token còn hạn và bộ nhớ đệm JWKS được xử lý đúng.

Dùng cùng hostname không tự làm hai hệ thống trở thành cùng một dịch vụ logic. Không chạy hai bản dữ liệu độc lập dưới cùng issuer mà không có thiết kế nhất quán và hỗ trợ tương ứng.

### 3.2. Chủ động đổi URL issuer

Ví dụ:

```text
Issuer cũ:
  https://sso-old.example.test/realms/customer

Issuer mới:
  https://login.example.test/realms/customer
```

Với nhiều cách triển khai, đổi hostname công khai làm thay đổi issuer và endpoint; cần xác nhận kết quả discovery thực tế với cấu hình đang dùng. Khi issuer đổi, client và tài nguyên được bảo vệ phải có kế hoạch cập nhật tin cậy.

Không sửa lỗi bằng cách bỏ kiểm tra issuer hoặc chấp nhận mọi issuer dùng cùng một bộ khóa. Danh sách issuer được tin cậy phải rõ ràng và gắn với đúng metadata, khóa, audience và chính sách.

### 3.3. HTTP redirect không thay thế di trú giao thức

Chuyển hướng trình duyệt từ hostname cũ sang hostname mới có thể hữu ích cho một số đường dẫn người dùng, nhưng không chứng minh các thành phần sau hoạt động:

- Client gọi token endpoint hoặc discovery với chính sách redirect riêng.
- API kiểm tra chính xác chuỗi issuer trong token.
- URI chuyển hướng đã đăng ký ở IdP ngoài.
- Liên kết hành động đã phát hành trước đó.
- Cookie và thông tin xác thực gắn với hostname.

Không chuyển tiếp tùy tiện yêu cầu chứa thông tin xác thực sang một hostname khác. Phải cấu hình endpoint và hợp đồng đúng ở các bên thay vì trông chờ mọi thư viện tự theo redirect.

### 3.4. Cookie, WebAuthn và liên kết đang tồn tại

Phiên trình duyệt thường phụ thuộc cookie và phạm vi hostname. Đổi hostname có thể yêu cầu người dùng đăng nhập lại. Không sao chép cookie hoặc cố mở rộng miền cookie quá mức chỉ để tránh bước đăng nhập lại.

Với WebAuthn/passkey, khả năng sử dụng thông tin xác thực phụ thuộc vào RP ID và các điều kiện origin liên quan. Đổi hostname phải được đánh giá cùng RP ID thực tế; không mặc định mọi passkey sẽ dùng được ở tên miền mới hoặc mọi thay đổi tên miền đều có cùng tác động. Có thể cần kế hoạch đăng ký lại và phương án khôi phục tài khoản phù hợp.

Các email đặt lại mật khẩu, xác minh email và liên kết hành động đã phát hành cũng cần kế hoạch: tiếp tục xử lý an toàn trong khoảng chuyển tiếp hay hủy và gửi lại. Không giữ hostname cũ công khai vô thời hạn mà thiếu quyền sở hữu, chứng chỉ và giám sát.

## 4. Chuyển realm: chuyển cả mô hình phân quyền

Realm chứa một tập cấu hình danh tính và chính sách. Di trú realm không chỉ là chuyển danh sách người dùng.

### 4.1. Danh mục phải chuyển hoặc tái tạo

| Thành phần | Câu hỏi kiểm tra |
|---|---|
| Người dùng | Định danh, trạng thái khóa, email và hành động bắt buộc có đúng không? |
| Client | Giao thức, phương thức xác thực, URI chuyển hướng và scope có tương đương không? |
| Role/group | Cấu trúc, thành viên, role tổng hợp và quyền hiệu lực có giữ đúng ý nghĩa không? |
| Mapper | Claims và SAML attributes còn đúng tên, kiểu, nguồn và nơi phát hành không? |
| Flow | MFA, khôi phục tài khoản và liên kết IdP có cùng quyết định bảo mật không? |
| Federation | Nguồn ngoài, định danh nguồn và cơ chế cập nhật có đúng không? |
| Khóa/bí mật | Cái gì được chuyển, cái gì phải cấp mới và bên nào cần cập nhật? |
| Theme | Các trang đăng nhập, lỗi, MFA và email có hoạt động không? |
| Phiên/chính sách token | Hành vi chuyển tiếp, hết hạn và đăng nhập lại có được thống nhất không? |

Công cụ export/import hoặc giao diện quản trị có phạm vi và ràng buộc riêng theo phiên bản. Phải kiểm chứng chúng với dữ liệu và mục tiêu cụ thể; không coi một tệp xuất realm là bằng chứng đã chuyển được mọi trạng thái vận hành và mọi phụ thuộc ngoài.

### 4.2. Tên role giống nhau chưa chắc có cùng nghĩa

Một role `admin` ở realm nguồn có thể chỉ quản trị một ứng dụng, còn ở mô hình đích lại có phạm vi rộng hơn. Cần ánh xạ dựa trên quyền thực tế, không dựa trên tên.

Ví dụ bảng chuyển quyền:

| Quyền nguồn | Quyền đích | Quy tắc |
|---|---|---|
| customer-read | customer-view | Chuyển nếu người dùng còn thuộc tenant hợp lệ |
| customer-admin | tenant-manager | Chỉ chuyển sau khi xác minh phạm vi tenant |
| legacy-superuser | Không chuyển tự động | Đánh giá từng trường hợp và cấp lại theo nhu cầu |

Nếu không có ánh xạ đã được duyệt, mặc định xử lý như một ngoại lệ cần giải quyết, tránh tự cấp quyền rộng để người dùng “không bị thiếu quyền”. Đồng thời phải có kế hoạch hỗ trợ để người dùng hợp lệ không bị bỏ sót vô thời hạn.

### 4.3. Tách hoặc gộp tenant

Khi nhiều realm được gộp lại, cần bảo toàn tenant trong danh tính, quyền và điều kiện truy cập. Khi tách realm, cần xác định người dùng nào có tài khoản ở nhiều đích và tài nguyên ứng dụng nào vẫn thuộc cùng một người.

Các ca kiểm tra phải bao gồm tên trùng, email trùng theo điều kiện thực tế và người dùng thuộc nhiều tổ chức. Cần kiểm tra tại API hoặc ứng dụng đích rằng người dùng tenant A không truy cập dữ liệu tenant B.

## 5. Chuyển hệ thống nhận dạng: đánh giá khả năng mang theo dữ liệu

### 5.1. Lập ma trận khả năng chuyển

| Loại dữ liệu | Cách tiếp cận cần xem xét | Điều không được giả định |
|---|---|---|
| Hồ sơ người dùng | Nhập qua giao diện/công cụ được hỗ trợ | Mọi thuộc tính có cùng kiểu và cùng ý nghĩa |
| Mật khẩu | Chuyển định dạng được hỗ trợ hoặc yêu cầu đặt lại theo kế hoạch | Có thể lấy lại mật khẩu dạng rõ từ hash |
| MFA | Đánh giá theo từng phương thức, định dạng và mô hình khóa | Mọi credential MFA đều di động được |
| Passkey/WebAuthn | Kiểm tra RP ID, origin và hỗ trợ chuyển dữ liệu | Đổi nhà cung cấp/hostname vẫn dùng nguyên trạng |
| Role/group | Ánh xạ mô hình quyền theo nghĩa nghiệp vụ | Tên giống nhau là đủ tương đương |
| Client | Tạo cấu hình tương ứng và kiểm tra phương thức xác thực | Mọi secret/khóa và tùy chọn đều nhập được |
| Phiên/token | Kế hoạch hết hạn, đăng nhập lại và tin cậy chuyển tiếp | Có thể mang phiên đang hoạt động sang hệ thống mới |
| Liên kết IdP | Tái tạo liên kết bằng định danh đã kiểm chứng | Ghép email sẽ giữ đúng mọi tài khoản |
| Nhật ký | Lưu giữ và truy cập có kiểm soát ở nơi thích hợp | Nhập dữ liệu người dùng sẽ mang theo lịch sử kiểm toán |

Không dùng cách sửa trực tiếp bảng cơ sở dữ liệu của một sản phẩm khác để ép nhập dữ liệu. Chọn cơ chế được hỗ trợ và chứng minh nó bảo toàn các bất biến quan trọng.

### 5.2. Mật khẩu và MFA cần kế hoạch riêng

Nếu hai hệ thống không hỗ trợ định dạng mật khẩu tương thích theo một quy trình được duyệt, cần phương án đặt lại mật khẩu hoặc chuyển tiếp đăng nhập. Không yêu cầu người dùng gửi mật khẩu cho đội di trú, không ghi mật khẩu vào tệp chuyển đổi và không cố khôi phục mật khẩu dạng rõ từ hash.

Một số phương thức MFA phụ thuộc bí mật dùng chung, khóa hoặc thiết bị. Việc chuyển các dữ liệu này, nếu được hỗ trợ, cần cùng mức bảo vệ với thông tin xác thực. Nếu không thể chuyển an toàn, thiết kế đăng ký lại với xác minh quyền sở hữu và cơ chế hỗ trợ chống chiếm tài khoản.

Thay đổi phương thức MFA cũng có thể thay đổi mức bảo đảm. Không coi email xác nhận đơn giản là thay thế tương đương cho một phương thức mạnh hơn nếu chính sách chưa cho phép.

### 5.3. Dùng hệ thống cũ làm cầu nối đăng nhập

Một phương án chuyển tiếp có thể là hệ thống mới liên kết hệ thống cũ như một IdP, nếu các bên hỗ trợ và đáp ứng yêu cầu an ninh. Người dùng chứng minh danh tính qua luồng xác thực hiện hữu, sau đó được liên kết ở đích theo quy tắc đã kiểm chứng.

Phương án này có thể giảm nhu cầu chuyển mật khẩu ngay, nhưng giữ lại phụ thuộc vào hệ thống cũ. Cần xác định:

- Cách liên kết tài khoản mà không chỉ dựa vào email.
- Mức tin cậy và ngữ cảnh xác thực được chấp nhận.
- Cách xử lý khóa tài khoản, nghỉ việc và thu hồi quyền ở cả hai bên.
- Thời hạn duy trì cầu nối và kế hoạch đăng ký thông tin xác thực ở đích.
- Cách người dùng chuyển tiếp khi hệ thống cũ không khả dụng.

Không kết thúc dự án khi toàn bộ người dùng vẫn phụ thuộc vào cầu nối không có thời hạn loại bỏ.

## 6. Hợp đồng OIDC/SAML trong giai đoạn chuyển tiếp

### 6.1. OIDC: cập nhật cả bên phát hành và bên nhận

Với mỗi client và API, xác định:

- Issuer cũ và mới có được chấp nhận đồng thời không, và trong bao lâu.
- Discovery, token endpoint và JWKS được lấy từ đâu.
- Audience và scope có thay đổi không.
- Claims về role, group và tenant được chuyển sang mô hình mới như thế nào.
- Ứng dụng ánh xạ `(iss, sub)` về người dùng nội bộ bằng quy tắc nào.
- Token từ issuer cũ hết hiệu lực hoặc bị ngừng chấp nhận theo chính sách nào.

Nếu chấp nhận hai issuer trong một khoảng chuyển tiếp, cấu hình tin cậy phải tách bạch và kiểm tra đúng từng issuer. Không gộp tùy tiện khóa của hai bên rồi chấp nhận mọi token có chữ ký xác minh được.

Token cũ có thể tiếp tục tồn tại ở client hoặc được API xác minh tại chỗ cho đến khi hết hạn theo thiết kế. Dừng phát hành token từ hệ thống cũ không tự làm mọi token đã phát hành mất hiệu lực.

### 6.2. SAML: entity ID không nhất thiết bằng hostname

SAML dùng các định danh như entity ID, các endpoint và chứng chỉ có vai trò riêng. Đổi hostname có thể đổi endpoint nhưng entity ID có thể được cấu hình theo hợp đồng riêng. Cần đánh giá từng giá trị thực tế thay vì thay mọi URL theo một quy tắc chuỗi.

Kế hoạch chuyển tiếp cần xác định:

- Entity ID nào giữ nguyên, entity ID nào thay đổi.
- Metadata và chứng chỉ được đối tác cập nhật thế nào.
- ACS, SSO, SLO và binding nào đang dùng.
- NameID và các thuộc tính có tiếp tục ánh xạ đúng người dùng không.
- Đối tác có hỗ trợ khoảng chồng lấp chứng chỉ hoặc cấu hình hay không.

Với NameID ổn định theo quan hệ giữa các bên, không mặc định rằng chuyển nhà cung cấp vẫn tạo cùng giá trị. Cần ánh xạ và xác nhận tại service provider để tránh tạo tài khoản ứng dụng mới ngoài ý muốn.

## 7. Kiểm kê trước di trú

Một danh mục có chủ sở hữu là điều kiện để biết phạm vi đã đủ hay chưa:

| Nhóm | Nội dung cần ghi |
|---|---|
| Ứng dụng | Client, giao thức, môi trường, người phụ trách, mức quan trọng |
| Danh tính | Số lượng, loại nguồn, trạng thái, tenant, xung đột định danh |
| Quyền | Role/group, quyền quản trị, quyền kế thừa và quy tắc chuyển |
| Giao thức | Issuer/entity ID, endpoint, audience, claims, chữ ký và chứng chỉ |
| Vòng đời tài khoản | Tạo, cập nhật, khóa, xóa, thu hồi quyền, nguồn có thẩm quyền |
| Thông tin xác thực | Mật khẩu, MFA, passkey, secret/khóa client và khả năng chuyển |
| Hạ tầng | DNS, TLS, proxy, mạng, thời gian hệ thống và giám sát |
| Phụ thuộc | LDAP, IdP ngoài, email/SMS và các điểm tích hợp |
| Vận hành | Điểm phục hồi, runbook, hỗ trợ người dùng và trách nhiệm quyết định |

Danh mục phải bao gồm hệ thống ít lưu lượng, tác vụ theo lịch và tích hợp đối tác. Quan sát đăng nhập trong một ngày có thể bỏ sót một client chỉ chạy cuối tháng.

Không ghi bí mật trực tiếp trong bảng kiểm kê. Lưu tham chiếu đến kho quản lý và người chịu trách nhiệm cập nhật.

## 8. Quy trình di trú theo giai đoạn

### Giai đoạn 1: chốt hợp đồng và mô hình danh tính

Quyết định hostname/issuer nào được giữ, realm và tenant đích ra sao, định danh nội bộ nào ổn định và nguồn nào có quyền quyết định trạng thái tài khoản. Lập bảng ánh xạ danh tính và quyền; xử lý xung đột trước khi chuyển lưu lượng.

Đồng thời xác định tiêu chí thành công, RPO/RTO áp dụng, giới hạn dữ liệu có thể mất và điều kiện quay lui. Phục hồi dữ liệu cũ có thể phục hồi cả quyền đã thu hồi, nên mục tiêu bảo mật phải đi cùng mục tiêu thời gian.

### Giai đoạn 2: dựng và bảo vệ hệ thống đích

Tạo cấu hình tương ứng bằng cơ chế được hỗ trợ. Chuẩn bị TLS, DNS, proxy, khóa, bí mật và phụ thuộc ngoài. Kiểm tra các phương thức khôi phục tài khoản và tài khoản quản trị khẩn cấp trong điều kiện hệ thống nguồn không dùng được.

Nếu di trú đồng thời với nâng cấp phiên bản, tăng số biến cần kiểm chứng. Khi thực tế cho phép, có thể tách thành các giai đoạn nhỏ hơn để định vị lỗi và có ranh giới quay lui rõ hơn.

### Giai đoạn 3: chuyển dữ liệu ban đầu và kiểm tra

Chuyển dữ liệu theo một lô có thể truy nguyên; kiểm tra số lượng, trạng thái, liên kết, quyền và kết quả giao thức. Ghi định danh lô, thời điểm, công cụ/phương pháp và các mục bị loại hoặc lỗi.

Một tác vụ có thể chạy lại cần tránh tạo tài khoản trùng hoặc ghi đè thay đổi mới ngoài chủ đích. Thiết kế tính lặp lại dựa trên định danh ổn định và trạng thái công việc; không chỉ kiểm tra email đã tồn tại.

### Giai đoạn 4: chuyển nhóm thử nghiệm

Chọn nhóm đại diện gồm người dùng MFA, người dùng federation, người dùng đa tenant và ứng dụng dùng các giao thức khác nhau. Theo dõi danh tính, quyền và hỗ trợ người dùng, không chỉ tỷ lệ đăng nhập thành công.

Trong giai đoạn này, xác định rõ nơi cho phép đổi mật khẩu, đăng ký MFA, thay email và sửa quyền. Nếu cả hai bên đều cho ghi, phải có cơ chế xử lý nhất quán được thiết kế; tránh để hai nguồn độc lập cùng quyết định trạng thái tài khoản.

### Giai đoạn 5: chốt dữ liệu và chuyển lưu lượng

Thực hiện kế hoạch đóng hoặc giới hạn thay đổi ở nguồn, áp dụng phần chênh lệch bằng cơ chế đã thử, đối chiếu các thao tác nhạy cảm rồi chuyển client/DNS/định tuyến theo trình tự.

Không dùng một lệnh export cuối cùng làm giả định rằng không có thay đổi xảy ra trong khi xuất. Cần biết công cụ bảo đảm điều gì và thời điểm chốt dữ liệu được xác định ra sao.

### Giai đoạn 6: giám sát và loại bỏ hệ thống cũ

Theo dõi theo client, tenant, nguồn danh tính và phương thức MFA. Sau thời gian chuyển tiếp đã định, ngừng phát hành ở nguồn, loại bỏ tin cậy cũ khi đủ điều kiện và thu hồi secret/khóa không còn cần thiết.

Duy trì dữ liệu kiểm toán, bản sao và quyền truy cập theo chính sách lưu giữ. Loại bỏ hạ tầng cũ phải xét cả hostname, DNS, chứng chỉ và tài khoản dịch vụ để không để lại một điểm đăng nhập có thể bị sử dụng ngoài ý muốn.

## 9. Giải quyết thay đổi phát sinh và tài khoản bị khóa

Một thách thức lớn là dữ liệu thay đổi trong khi di trú. Các sự kiện cần được ưu tiên gồm:

- Khóa tài khoản bị chiếm quyền hoặc tài khoản người đã nghỉ việc.
- Thu hồi role, group hoặc quyền quản trị.
- Đổi mật khẩu, gỡ hoặc đăng ký lại MFA.
- Thay client secret/khóa do nghi bị lộ.
- Tạo tài khoản hoặc liên kết danh tính mới.

Với mỗi loại, ghi nguồn có thẩm quyền, cách cập nhật đích, độ trễ cho phép và cách phát hiện thất bại. Nếu dùng hàng đợi hoặc sự kiện, cần xử lý trùng lặp, thứ tự, retry và đối chiếu lại; việc nhận một thông điệp không tự chứng minh trạng thái cuối đã đúng.

Trong cửa sổ đóng thay đổi, vẫn cần quy trình xử lý khẩn cấp cho khóa tài khoản hoặc thu hồi quyền. “Đang di trú nên không được khóa” không phải trạng thái vận hành chấp nhận được. Thao tác khẩn cấp phải tác động tới mọi đường truy cập còn được tin cậy hoặc có biện pháp ngăn truy cập tương ứng.

## 10. Ma trận kiểm thử trước và sau chuyển đổi

| Nhóm | Kiểm tra bắt buộc đại diện |
|---|---|
| Danh tính | Người dùng cũ đến đúng tài khoản ứng dụng; không tạo bản sao hoặc ghép nhầm |
| Xung đột | Email/tên trùng không bị gộp ngoài chính sách |
| Quyền | Role/group đúng ý nghĩa; thiếu quyền và sai tenant bị từ chối |
| Tài khoản bị khóa | Không đăng nhập được qua nguồn cũ, mới hoặc cầu nối ngoài dự kiến |
| MFA | Phương thức được chuyển hoặc đăng ký lại đúng chính sách; không có đường bỏ qua |
| OIDC | Code/PKCE, client authentication, issuer, audience, claims, JWKS và refresh đúng |
| SAML | Entity ID, NameID, thuộc tính, chữ ký và endpoint đúng ở cả hai phía |
| Federation/broker | Người dùng mới/cũ, liên kết tài khoản và mất nguồn ngoài được xử lý đúng |
| Phiên | Đăng nhập lại, cookie, token cũ/mới và logout có hành vi đã thỏa thuận |
| Theme/email | Các trang, tiếng Việt, lỗi và liên kết hành động trỏ đúng đích |
| Mạng | DNS, TLS, proxy và đường truy cập từ các vùng/đối tác thực tế hoạt động |
| Vận hành | Cảnh báo, kiểm toán, hỗ trợ, phục hồi và quyền truy cập khẩn cấp sử dụng được |

Với đổi hostname, chạy từ đường mạng của ứng dụng và người dùng, không chỉ từ máy vận hành. Với chuyển hệ thống nhận dạng, chạy kiểm tra tại resource server để chứng minh hệ thống từ chối token ngoài hợp đồng.

## 11. Ví dụ: chuyển realm nhân viên sang hệ thống mới

Giả sử nguồn là realm `staff` tại `login-old.example.test`, đích là realm `workforce` tại `login.example.test`. Ứng dụng quản lý tài sản đang lưu người dùng bằng một định danh nội bộ và một liên kết OIDC.

Một kế hoạch có kiểm soát:

1. Kiểm kê mọi ứng dụng và xác định issuer nguồn/đích từ discovery thực tế.
2. Lập bảng ánh xạ người dùng dựa trên định danh nhân sự đã kiểm chứng; tách các mục xung đột để xử lý riêng.
3. Chuyển role/group bằng bảng quyền được duyệt; không tự mang role quản trị cũ sang quyền quản trị nền tảng mới.
4. Chọn phương án cho mật khẩu và từng loại MFA; thông báo đăng ký lại khi cần.
5. Cập nhật ứng dụng để gắn cặp issuer/subject mới với cùng định danh nội bộ theo bảng ánh xạ.
6. Nếu cần chồng lấp tin cậy, cấu hình rõ hai issuer, nguồn khóa và thời hạn chấp nhận; không tắt kiểm tra issuer/audience.
7. Chạy nhóm thử nghiệm có người dùng bị khóa, người dùng trùng email và người dùng MFA.
8. Chốt thay đổi ở nguồn theo kế hoạch, đồng bộ phần chênh lệch và đối chiếu các thao tác thu hồi quyền.
9. Chuyển phần còn lại, theo dõi rồi kết thúc khoảng tin cậy cũ theo tiêu chí đã định.

Kết quả mong muốn là người dùng thấy cùng tài sản ứng dụng và đúng quyền, dù cặp danh tính bên ngoài đã thay đổi. Nếu ứng dụng tạo một tài khoản trống mới chỉ vì issuer đổi, di trú danh tính ở tầng ứng dụng chưa hoàn tất.

## 12. Quay lui sau di trú: DNS chỉ là một phần

Trước khi hệ thống đích nhận ghi, hủy chuyển đổi có thể đơn giản hơn. Sau khi người dùng đổi mật khẩu, đăng ký MFA hoặc được thu hồi quyền ở đích, quay lại nguồn có thể đưa dữ liệu cũ trở lại.

Một phương án quay lui phải trả lời:

- Hệ thống nào sẽ trở thành nguồn có thẩm quyền sau quay lui?
- Những thay đổi nào ở đích phải được giữ hoặc áp lại?
- Token đã cấp bởi đích được các ứng dụng xử lý thế nào?
- Ứng dụng đã cập nhật bảng liên kết danh tính có cần điều chỉnh không?
- Client secret, khóa và metadata nào đã được đổi ở đối tác?
- Người dùng nào cần đặt lại thông tin xác thực hoặc đăng nhập lại?
- Có thể hoàn tất các bước đó trong thời gian phục hồi đã cam kết không?

Không coi “trỏ DNS lại” là toàn bộ quy trình. DNS không phục hồi dữ liệu tài khoản, không sửa bảng ánh xạ ứng dụng và không tự thu hồi token đã phát hành.

Nếu lỗi chỉ nằm ở một tích hợp và có bản sửa đã hiểu rõ, sửa tiếp tại đích có thể ít rủi ro hơn quay toàn bộ danh tính về nguồn. Quyết định phải dựa trên tác động, độ tin cậy và dữ liệu đã phát sinh, với người chịu trách nhiệm rõ ràng.

## 13. Điều kiện kết thúc di trú

Một dự án di trú chỉ nên được xem là hoàn tất khi:

- Mọi ứng dụng và đối tác trong phạm vi đã chuyển hợp đồng tin cậy đúng kế hoạch.
- Người dùng được ánh xạ đúng tài khoản nội bộ, không còn xung đột chưa xử lý gây rủi ro.
- Quyền, tenant và trạng thái khóa được đối chiếu ở đích.
- Mật khẩu, MFA và khôi phục tài khoản có đường sử dụng được và phù hợp chính sách.
- Không còn nguồn ghi hoặc cầu nối tạm thời không có chủ sở hữu.
- Khoảng chồng lấp issuer/chứng chỉ/khóa đã kết thúc hoặc có ngoại lệ được quản lý rõ ràng.
- Các bí mật, quyền quản trị và hạ tầng cũ không còn cần thiết đã được xử lý.
- Nhật ký, bằng chứng và bản sao được lưu giữ theo chính sách, có thể truy nguyên quyết định di trú.

Điểm cốt lõi là bảo toàn ý nghĩa của danh tính và quyền qua ranh giới hệ thống. Hostname, realm và nhà cung cấp có thể thay đổi; mỗi ứng dụng vẫn phải biết chính xác ai đang truy cập, dựa vào nguồn tin cậy nào và được phép làm gì.