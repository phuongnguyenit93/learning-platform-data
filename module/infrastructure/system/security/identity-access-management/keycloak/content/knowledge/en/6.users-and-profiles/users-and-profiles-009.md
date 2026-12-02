# Xóa người dùng và xử lý tác động lên phiên, liên kết và dữ liệu

Trong một hệ thống dùng Keycloak làm nền tảng quản lý danh tính tập trung, xóa người dùng là thay đổi ảnh hưởng đến nhiều thành phần: hồ sơ trong realm, thông tin xác thực, phiên SSO, token đã phát hành, liên kết tới nhà cung cấp danh tính và dữ liệu do ứng dụng sở hữu. Xóa thành công bản ghi người dùng chưa đủ để khẳng định tài khoản đã mất mọi khả năng truy cập hoặc dữ liệu cá nhân đã được xử lý đầy đủ.

Bài học thuộc chương **Người dùng và hồ sơ**, tập trung vào cách thiết kế và vận hành quy trình xóa có kiểm soát trong Keycloak. Các nguyên tắc áp dụng cho ứng dụng web, API, ứng dụng di động và hệ thống dùng OIDC hoặc SAML, không phụ thuộc ngôn ngữ lập trình hay framework bảo mật của ứng dụng.

## 1. Kết quả cần đạt của một lần xóa

Trước khi thao tác, cần trả lời rõ bốn câu hỏi:

1. **Danh tính nào bị xóa?** Xác định đúng môi trường, realm, tenant và mã người dùng.
2. **Quyền truy cập nào phải dừng?** Phân biệt đăng nhập mới, làm mới token, token truy cập đang còn hạn và phiên riêng tại ứng dụng.
3. **Liên kết nào cần gỡ?** Bao gồm liên kết với IdP, LDAP hoặc nguồn người dùng khác, tài khoản ứng dụng và hệ thống cấp phát tài khoản.
4. **Dữ liệu nào phải được xử lý tiếp?** Phân biệt dữ liệu hồ sơ do Keycloak quản lý với dữ liệu nghiệp vụ, log, bản sao lưu và bản sao phân tích.

Một quy trình chỉ hoàn tất khi có bằng chứng cho từng yêu cầu đã đặt ra. Mức độ khẩn cấp quyết định thứ tự hành động: tài khoản bị chiếm đoạt cần chặn truy cập ngay, còn đóng tài khoản thông thường có thể cần chuyển giao tài sản trước khi xóa.

## 2. Khóa, đăng xuất, gỡ liên kết và xóa là những thao tác khác nhau

| Thao tác | Mục đích chính | Điều chưa được bảo đảm chỉ bằng thao tác đó |
|---|---|---|
| Đặt người dùng thành không hoạt động | Ngăn tài khoản tiếp tục được sử dụng theo trạng thái quản trị | Mọi JWT đã phát hành và mọi cookie ứng dụng đều mất hiệu lực ngay |
| Đăng xuất hoặc thu hồi phiên | Kết thúc các phiên thuộc phạm vi thao tác | Xóa hồ sơ, xóa dữ liệu nghiệp vụ hoặc bao phủ mọi loại phiên ngoại tuyến |
| Gỡ liên kết IdP | Bỏ quan hệ giữa tài khoản trong realm và danh tính bên ngoài | Xóa tài khoản tại IdP hoặc ngăn IdP tạo lại người dùng qua lần đăng nhập sau |
| Gỡ một role hoặc group | Thay đổi quyền hoặc tư cách thành viên | Quyền trong token cũ tự thay đổi ngay |
| Xóa người dùng | Loại bỏ tài khoản trong phạm vi kho người dùng được tác động | Xóa toàn bộ dấu vết ở các hệ thống khác |
| Xóa hoặc ẩn danh dữ liệu ứng dụng | Xử lý hồ sơ và dữ liệu thuộc ứng dụng | Tự động kết thúc phiên Keycloak hoặc phiên của IdP ngoài |

Không dùng xóa người dùng như cách thay thế cho quản lý vòng đời tài khoản. Với một nhân viên nghỉ phép hoặc tài khoản đang được điều tra, vô hiệu hóa có thể phù hợp hơn vì vẫn giữ được quan hệ, lịch sử và khả năng khôi phục. Với yêu cầu đóng tài khoản đã được xác nhận, xóa là một bước trong quy trình rộng hơn.

## 3. Xác định đúng danh tính trước khi xóa

### 3.1. Chốt realm và mã người dùng

Một địa chỉ email có thể xuất hiện trong nhiều realm. Username có thể thay đổi hoặc được tái sử dụng. Vì vậy, yêu cầu xóa cần mang theo ít nhất:

- Môi trường đích, chẳng hạn production hoặc staging.
- Realm và tenant theo mô hình triển khai.
- `user-id` dùng trong Admin REST API.
- Mã yêu cầu và căn cứ xác nhận danh tính của người yêu cầu.
- Hệ thống nguồn nếu tài khoản được liên kết hoặc đồng bộ từ bên ngoài.

Tìm người dùng bằng email có thể giúp tra cứu, nhưng kết quả tra cứu phải được xác nhận trước khi thực hiện thao tác. Không tự động xóa phần tử đầu tiên của một danh sách tìm kiếm và không xóa hàng loạt chỉ vì một chuỗi email khớp gần đúng.

### 3.2. Phân biệt mã quản trị với định danh giao thức

Trong OIDC, ứng dụng nên nhận diện chủ thể bằng cặp **issuer và subject**, tức `iss` và `sub`, trong ngữ cảnh tenant phù hợp. Không dùng email làm khóa sở hữu dữ liệu. Không mặc định `sub` luôn bằng `user-id` trong Admin API: mapper hoặc cấu hình subject có thể làm định danh mà client nhìn thấy khác với mã quản trị.

Với SAML, cách ứng dụng nhận diện người dùng phụ thuộc issuer, `NameID`, định dạng và chính sách ánh xạ đã cấu hình. Cần kiểm kê ánh xạ thực tế thay vì áp dụng nguyên xi quy tắc OIDC.

Ví dụ, ứng dụng đào tạo có thể lưu:

```text
internal_customer_id: customer-8421
identity_provider: company-sso
issuer: https://sso.example.com/realms/learning
subject: opaque-subject-value
keycloak_admin_user_id: 742c...9f12
```

Khi xóa, `keycloak_admin_user_id` giúp thao tác quản trị; `issuer` và `subject` giúp xác định quan hệ tài khoản tại ứng dụng. `internal_customer_id` cho phép xử lý khóa học, hóa đơn và tài sản mà không phụ thuộc việc tài khoản đăng nhập còn tồn tại hay không.

## 4. Người dùng cục bộ, người dùng liên kết và người dùng liên bang

Quy trình xóa phụ thuộc nơi nào thực sự sở hữu danh tính.

### 4.1. Người dùng cục bộ

Với tài khoản do kho người dùng cục bộ của Keycloak quản lý, xóa người dùng loại bỏ tài khoản và các dữ liệu phụ thuộc do Keycloak quản lý theo cơ chế lưu trữ đang dùng. Các quan hệ như role mapping, tư cách group, thông tin xác thực và liên kết danh tính không còn là quan hệ có thể sử dụng của người dùng đó.

Điều này không có nghĩa các **định nghĩa** role, group hoặc client bị xóa. Xóa một thành viên khỏi tổ chức không phải xóa tổ chức. Thông tin lịch sử đã được ghi vào log hoặc xuất sang hệ thống phân tích cũng cần chính sách xử lý riêng.

### 4.2. Liên kết đăng nhập qua IdP

Người dùng đăng nhập bằng Google, Microsoft Entra ID hoặc một IdP khác thường có tài khoản tương ứng trong realm và một liên kết tới danh tính bên ngoài. Xóa tài khoản ở Keycloak không đồng nghĩa xóa danh tính gốc tại IdP.

Nếu lần đăng nhập tiếp theo vẫn được phép tự tạo tài khoản qua luồng broker, người đó có thể xuất hiện trở lại với một bản ghi mới. Cần quyết định rõ:

- Chỉ đóng tài khoản hiện tại nhưng cho phép đăng ký lại.
- Ngăn tạo lại trong realm hoặc tenant đó.
- Thu hồi quyền ở hệ thống nguồn rồi mới xử lý tài khoản tại Keycloak.

Để ngăn tạo lại, áp dụng chính sách tại điểm có thẩm quyền: nguồn nhân sự, IdP, hệ thống cấp phát, điều kiện nhập tài khoản hoặc luồng đăng nhập đã được kiểm thử. Chỉ xóa một liên kết cục bộ không tạo ra chính sách cấm đăng nhập bền vững.

### 4.3. User Federation và LDAP

Với User Federation, cần kiểm tra provider, chế độ lưu trữ, chế độ chỉnh sửa, đồng bộ và khả năng xóa mà provider triển khai. Không suy luận rằng thao tác trong Admin Console chỉ tác động đến cơ sở dữ liệu Keycloak, cũng không suy luận rằng nó chắc chắn sẽ xóa người dùng ở LDAP.

Một số cấu hình hoặc provider có thể từ chối xóa, tác động đến nguồn ngoài hoặc để người dùng được nhập lại trong lần đồng bộ sau. Provider tùy chỉnh còn có hành vi riêng. Trước khi triển khai quy trình production, cần thử trên cấu hình tương đương với tài khoản thử nghiệm và xác nhận cả trạng thái nguồn lẫn trạng thái Keycloak.

| Câu hỏi kiểm tra | Ý nghĩa đối với quy trình |
|---|---|
| Nguồn nào là nguồn danh tính có thẩm quyền? | Xác định nơi cần thực hiện quyết định đóng tài khoản |
| Provider có hỗ trợ thao tác xóa không? | Tránh đánh dấu hoàn tất khi yêu cầu bị từ chối hoặc chỉ thực hiện một phần |
| Người dùng có được import hoặc đồng bộ định kỳ không? | Kiểm soát khả năng xuất hiện lại |
| Có cho phép tự tạo tài khoản khi broker login không? | Kiểm soát khả năng tạo lại qua IdP |
| Có hệ thống cấp phát tài khoản bên ngoài không? | Cần cập nhật trạng thái ở nơi cấp phát để tránh cấp lại |

Trong mô hình này, phải thiết kế trình tự với chủ sở hữu nguồn danh tính. Không tự động xóa tài khoản LDAP dùng chung cho các hệ thống khác chỉ vì một ứng dụng yêu cầu đóng tài khoản.

## 5. Tác động lên phiên và token

### 5.1. Có nhiều lớp phiên độc lập

Một người dùng có thể đồng thời có:

- Phiên SSO ở Keycloak.
- Phiên client gắn với hoạt động đăng nhập của ứng dụng.
- Cookie phiên do chính ứng dụng quản lý.
- Refresh token hoặc offline token được lưu trên thiết bị hay backend.
- Phiên tại IdP bên ngoài.
- Phiên tại SAML Service Provider.

Xóa người dùng làm tài khoản không còn được dùng như một danh tính tồn tại trong realm. Tuy nhiên, hệ thống phân tán còn có thông báo logout, cache và token đã được phát hành trước đó. Do đó, phải kiểm chứng từng lớp truy cập thay vì chỉ nhìn danh sách người dùng trong Admin Console.

### 5.2. JWT đã ký không tự bị thay đổi

Xét API chỉ xác minh access token tại chỗ:

```text
Kiểm tra chữ ký
→ kiểm tra issuer và audience
→ kiểm tra thời hạn
→ lấy quyền từ các claim
→ xử lý yêu cầu
```

API này có thể không biết người dùng đã bị xóa. Một JWT đã phát hành vẫn giữ nguyên chữ ký, claim và thời gian hết hạn. Việc xóa bản ghi trong Keycloak không sửa nội dung JWT đang nằm trong bộ nhớ của client.

Ví dụ:

```text
10:00:00  Keycloak phát access token, hết hạn lúc 10:05:00
10:01:00  Người quản trị xóa người dùng
10:02:00  Client gửi access token cũ tới API
10:05:00  Token đến hạn hết hiệu lực theo thời gian
```

Nếu API chỉ xác minh JWT cục bộ và không có cơ chế kiểm tra trạng thái bổ sung, yêu cầu lúc 10:02 có thể vẫn được chấp nhận. Đây là đặc tính của việc xác minh token tự chứa.

Các biện pháp giảm khoảng thời gian này gồm:

- Đặt thời hạn access token phù hợp với mức nhạy cảm của dịch vụ.
- Dùng kiểm tra trạng thái trực tuyến hoặc cơ chế thu hồi do hệ thống hỗ trợ cho các thao tác cần phản ứng nhanh.
- Phân phối sự kiện đóng tài khoản tới ứng dụng và chặn danh tính đã đóng tại điểm thực thi quyền.
- Xóa phiên riêng của ứng dụng và xử lý cache quyết định cấp quyền.

Nếu dùng introspection, phải kiểm tra kết quả với phiên bản, loại token và cấu hình thực tế. Cache kết quả introspection cũng tạo ra độ trễ. Một API chỉ xác minh chữ ký không tự hưởng lợi từ introspection đang được cấu hình ở một dịch vụ khác.

### 5.3. Refresh token và offline token

Sau khi tài khoản đã bị xóa, hệ thống không nên cho phép tiếp tục cấp token mới cho danh tính cũ. Cần thử việc sử dụng refresh token đã cấp trước đó và kiểm tra kết quả thực tế.

Offline session là một phạm vi cần kiểm tra riêng khi hệ thống cho phép `offline_access`. Không suy ra rằng danh sách phiên đăng nhập thông thường bằng không đã chứng minh không còn phiên ngoại tuyến. Cũng không mặc định một thao tác logout đơn lẻ bao phủ mọi loại token trong mọi phiên bản và cấu hình.

Một kiểm tra đầy đủ bao gồm:

1. Các phiên liên quan đã được xử lý theo loại phiên mà hệ thống sử dụng.
2. Refresh token cũ không tạo được token mới sau khi hoàn tất xóa.
3. Offline token cũ không tạo được token mới sau khi hoàn tất xóa.
4. Ứng dụng không tiếp tục dùng dữ liệu xác thực đã cache để mở phiên mới.

### 5.4. Back-channel logout và SAML logout

Nếu ứng dụng hỗ trợ back-channel logout và đã cấu hình phù hợp, nó có thể nhận thông báo để kết thúc phiên riêng. Đây là một phần hữu ích của thiết kế, nhưng cần kiểm tra thực tế các client nhận thông báo, khả năng truy cập endpoint, xác minh thông báo và hành vi khi gửi thất bại.

Với SAML, Single Logout phụ thuộc sự tham gia của các bên và binding đã cấu hình. Xóa người dùng không có nghĩa phiên của mọi Service Provider chắc chắn kết thúc ngay.

Không coi thao tác xóa như một cam kết rằng IdP ngoài đã đăng xuất người dùng. Nếu chính sách yêu cầu kết thúc phiên tại nguồn ngoài, cần một bước phối hợp riêng phù hợp với khả năng của IdP đó.

## 6. Liên kết và dữ liệu nào cần được xử lý?

### 6.1. Ma trận trách nhiệm

| Thành phần | Chủ sở hữu thường gặp | Việc cần xác nhận |
|---|---|---|
| Hồ sơ, credential và quan hệ do Keycloak lưu | Đội IAM | Tài khoản và quan hệ phụ thuộc đã được xử lý trong kho đúng phạm vi |
| Role, group và client dùng chung | Đội IAM và quản trị ứng dụng | Định nghĩa vẫn hợp lệ; chỉ quan hệ của người dùng bị đóng được thay đổi |
| Danh tính tại IdP hoặc LDAP | Đội quản trị nguồn danh tính | Trạng thái nguồn phù hợp với yêu cầu; không tự đồng bộ hoặc cấp lại ngoài ý muốn |
| Hồ sơ khách hàng, tiến độ học, tài sản | Đội ứng dụng | Xóa, chuyển giao hoặc ẩn danh theo chính sách đã được phê duyệt |
| Token, cookie và phiên riêng | Ứng dụng và thiết bị | Chấm dứt hoặc giới hạn khả năng tiếp tục truy cập |
| Sự kiện, log và dữ liệu phân tích | Đội vận hành và dữ liệu | Áp dụng thời hạn lưu giữ và phạm vi truy cập phù hợp |
| Bản sao lưu và dữ liệu khôi phục | Đội vận hành lưu trữ | Có chính sách lưu giữ và quy trình ngăn tái kích hoạt ngoài ý muốn |

Các hàng trong bảng là trách nhiệm cần phân công, không phải cam kết rằng Keycloak tự thực hiện toàn bộ chúng.

### 6.2. Không xóa dây chuyền dữ liệu nghiệp vụ một cách mù quáng

Một người dùng có thể sở hữu khóa học, tài liệu dùng chung hoặc bản ghi thanh toán. Xóa toàn bộ bằng khóa ngoại cascade có thể làm mất tài sản cần giữ hoặc tác động đến người dùng khác.

Trước khi xóa, phân loại:

- **Dữ liệu riêng cần xóa:** những dữ liệu không còn mục đích sử dụng theo chính sách nội bộ.
- **Dữ liệu cần chuyển giao:** tài nguyên thuộc tổ chức đang có chủ sở hữu là tài khoản bị đóng.
- **Dữ liệu cần giữ với thông tin hạn chế:** bản ghi nghiệp vụ hoặc bằng chứng được giữ theo chính sách lưu giữ đã xác định.
- **Dữ liệu tổng hợp:** kiểm tra xem có còn khả năng liên kết trở lại cá nhân trước khi coi là đã ẩn danh.

Việc thay tên bằng `deleted-user` nhưng giữ nguyên email, định danh ngoài và các trường có thể liên kết không tự tạo ra dữ liệu ẩn danh.

### 6.3. Tránh gắn nhầm dữ liệu khi đăng ký lại

Nếu cùng email được dùng để tạo tài khoản mới, không mặc định đó là cùng chủ thể trước đây. Người dùng mới phải có liên kết danh tính mới và trải qua quy trình liên kết hoặc khôi phục được xác thực nếu chính sách cho phép nhận lại dữ liệu.

Ví dụ nguy hiểm:

```text
Tài khoản A bị xóa
→ email được tái sử dụng cho tài khoản B
→ ứng dụng tìm hồ sơ bằng email
→ B nhận lịch sử học và tài liệu riêng của A
```

Giải pháp là tách mã thực thể nghiệp vụ khỏi email và ghi rõ trạng thái liên kết danh tính. Đăng ký lại không tự khôi phục quan hệ sở hữu chỉ nhờ chuỗi email giống nhau.

## 7. Quy trình xóa có kiểm soát

### Bước 1: Lập yêu cầu và kiểm tra điều kiện

Xác nhận danh tính đích, người có quyền yêu cầu, phạm vi realm/tenant và mục tiêu xử lý dữ liệu. Kiểm tra tài khoản đặc biệt như quản trị viên, chủ sở hữu tổ chức hoặc service account.

Với service account của client, vòng đời và quyền quản trị liên quan đến chính client đó. Không đưa tài khoản máy vào cùng tác vụ xóa tài khoản người dùng thông thường chỉ vì cùng xuất hiện trong một kết quả truy vấn.

Ghi nhận các tài sản cần chuyển giao và các hệ thống cần tham gia. Nếu có điều kiện lưu giữ hoặc hạn chế xử lý dữ liệu, quy trình phải thực hiện theo quyết định đã được người có trách nhiệm xác nhận.

### Bước 2: Ngăn phát sinh truy cập mới

Đặt trạng thái hạn chế phù hợp, xử lý nguồn cấp phát và ngăn các luồng đồng bộ hoặc đăng nhập tạo lại tài khoản. Tại ứng dụng, đặt tài khoản nghiệp vụ vào trạng thái đóng hoặc đang xử lý xóa để hạn chế phát sinh dữ liệu mới.

Với sự cố bảo mật, việc chặn truy cập và thu hồi phiên cần diễn ra ngay theo quy trình ứng phó; không chờ hoàn tất mọi thao tác dọn dữ liệu.

### Bước 3: Thu hồi phiên và xử lý quyền đang tồn tại

Kết thúc các phiên thuộc phạm vi cần thiết, xử lý phiên ngoại tuyến nếu được sử dụng và phát thông báo đóng tài khoản tới các ứng dụng liên quan. Đánh giá khoảng thời gian access token cũ còn có thể được chấp nhận.

Không đổi khóa ký toàn realm để xử lý riêng một người dùng. Đây là thay đổi phạm vi rộng, có thể ảnh hưởng đến mọi client và mọi người dùng.

### Bước 4: Chuyển giao và xử lý dữ liệu liên quan

Thực hiện các công việc cần mã danh tính cũ, chẳng hạn tìm tài nguyên và chuyển quyền sở hữu. Lưu thông tin điều phối tối thiểu cần thiết trước khi xóa tài khoản để tác vụ bất đồng bộ vẫn xác định được dữ liệu phải xử lý.

Không lưu password, token hoặc toàn bộ profile chỉ để thuận tiện cho việc dọn dẹp. Dữ liệu điều phối cũng cần được kiểm soát truy cập và có thời hạn lưu giữ.

### Bước 5: Xóa đúng tài khoản

Thực hiện thao tác bằng danh tính quản trị có quyền phù hợp. Ghi nhận kết quả từ Keycloak và từ nguồn ngoài nếu nguồn ngoài thuộc phạm vi yêu cầu.

### Bước 6: Xác minh và hoàn tất

Đọc lại trạng thái, kiểm tra token cũ theo thiết kế, kiểm tra phiên ứng dụng và xác nhận các hệ thống tiêu thụ đã xử lý. Chỉ kết thúc yêu cầu khi đáp ứng tiêu chí đã định; nếu có bước bất đồng bộ chưa hoàn tất, giữ trạng thái đang xử lý kèm lỗi có thể hành động.

```mermaid
sequenceDiagram
    participant O as Điều phối vòng đời
    participant S as Nguồn danh tính
    participant K as Keycloak
    participant A as Các ứng dụng
    O->>S: Đóng quyền cấp phát nếu thuộc phạm vi
    O->>K: Hạn chế tài khoản và xử lý phiên
    O->>A: Đóng tài khoản, chặn truy cập, chuyển tài sản
    A-->>O: Xác nhận từng tác vụ
    O->>K: Xóa theo realm và user-id đã xác nhận
    K-->>O: Kết quả thao tác
    O->>K: Kiểm tra trạng thái sau xóa
    O->>A: Xác minh xử lý dữ liệu và phiên
    A-->>O: Kết quả và phần còn chờ
```

Sơ đồ mô tả trách nhiệm và thứ tự tham khảo. Với sự cố khẩn cấp, ưu tiên chặn truy cập; với nguồn liên bang, trình tự phải phù hợp hành vi provider đã được kiểm thử.

## 8. Thực hiện qua Admin Console và Admin REST API

### 8.1. Admin Console

Chọn đúng realm, mở danh sách người dùng và kiểm tra hồ sơ đích. Tên và vị trí nút thao tác có thể khác giữa các phiên bản. Trước khi xác nhận xóa, đối chiếu mã người dùng và thông tin nguồn liên kết với yêu cầu đã lập.

Sau thao tác, tìm lại bằng mã định danh và kiểm tra các bước liên quan. Thông báo thành công trên giao diện chỉ phản ánh kết quả của thao tác mà giao diện vừa yêu cầu.

### 8.2. Admin REST API

Các yêu cầu dưới đây minh họa hình dạng API; thay thế placeholder bằng giá trị đã được xác nhận. URL phải theo địa chỉ và context path thực tế của hệ thống. Mã realm và người dùng cần được mã hóa đúng khi đưa vào URL.

Đọc người dùng trước khi xóa:

```http
GET /admin/realms/{realm}/users/{user-id} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Đọc các phiên thông thường của người dùng khi cần kiểm kê:

```http
GET /admin/realms/{realm}/users/{user-id}/sessions HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Đăng xuất các phiên theo khả năng của endpoint và cấu hình đang dùng:

```http
POST /admin/realms/{realm}/users/{user-id}/logout HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

Xóa người dùng:

```http
DELETE /admin/realms/{realm}/users/{user-id} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

Lệnh xóa thành công thường trả `204 No Content`. Sau đó, đọc lại cùng định danh để xác nhận trạng thái không còn tồn tại. `401` hoặc `403` cho thấy vấn đề xác thực hoặc phân quyền; không được diễn giải chúng như bằng chứng tài khoản đã bị xóa. Với `404`, cần phân biệt tài khoản đã vắng mặt với việc gọi sai realm, sai đường dẫn hoặc sai mã đích.

Nếu DELETE bị timeout, trạng thái kết quả chưa biết: có thể máy chủ đã xóa nhưng phản hồi bị mất. Đọc lại đúng đích trước khi retry và cập nhật sổ điều phối. Việc retry phải gắn với mã người dùng đã xác nhận, không tìm lại bằng email rồi xóa một tài khoản mới vô tình được tạo sau đó.

Ví dụ logic điều phối, không phụ thuộc ngôn ngữ:

```text
request = loadDeletionRequest(requestId)
assert request.targetRealm is approved
assert request.targetUserId is fixed

user = readUser(request.targetRealm, request.targetUserId)
if user exists:
    verifyExpectedIdentity(user, request)
    verifySourcePolicy(user, request)
    restrictAccessAndProcessSessions(request)
    processApplicationDependencies(request)
    deleteUser(request.targetRealm, request.targetUserId)

verifyUserAbsent(request.targetRealm, request.targetUserId)
verifyNoUnexpectedReprovisioning(request)
verifyApplicationTasks(request)
recordOutcome(request)
```

Đây không phải giao dịch nguyên tử giữa Keycloak và các ứng dụng. Khoảng thời gian giữa bước kiểm tra và bước xóa vẫn có thể có thay đổi đồng thời; hệ thống điều phối cần khóa nghiệp vụ hoặc trạng thái xử lý phù hợp. Không giả định API xóa có cơ chế so sánh phiên bản chỉ vì ứng dụng đã đọc hồ sơ trước đó.

Danh tính quản trị dùng cho tự động hóa cần quyền tối thiểu phù hợp với mô hình phân quyền quản trị đang dùng. Không dùng token người dùng cuối thay cho quyền quản trị và không ghi management token vào log của tác vụ.

## 9. Điều phối bất đồng bộ và xử lý lỗi một phần

Một lần xóa có thể trải qua nhiều dịch vụ, nên cần lưu tiến trình bền vững. Ví dụ:

```text
REQUESTED
→ ACCESS_RESTRICTED
→ DEPENDENCIES_PROCESSED
→ IDENTITY_DELETED
→ DATA_PROCESSING
→ COMPLETED
```

Mỗi bước có thể thất bại và được thử lại. Không đánh dấu `COMPLETED` ngay khi nhận `204` nếu quy trình còn cần xử lý dữ liệu ứng dụng.

Khi phát sự kiện, payload nên có `event_id`, mã yêu cầu, thời điểm, phạm vi tenant và định danh cần thiết để đối chiếu. Chỉ đưa thông tin cá nhân vào khi thật sự cần. Consumer cần xử lý trùng lặp và lưu tiến trình để một thông báo được giao lại không chuyển giao tài sản hoặc xóa dữ liệu sai lần thứ hai.

Admin event và event listener có thể cung cấp tín hiệu quản trị, nhưng không tự thay thế một hàng đợi có độ bền, cơ chế retry và xác nhận từ mọi ứng dụng. Nếu xây outbox tại dịch vụ điều phối, outbox chỉ bảo đảm tính nhất quán trong giao dịch của dịch vụ đó; nó không làm thao tác xóa tại Keycloak trở thành cùng một giao dịch cơ sở dữ liệu.

| Sự cố | Cách xử lý |
|---|---|
| Keycloak xóa thành công, ứng dụng xử lý lỗi | Giữ tiến trình chờ, retry bằng định danh cũ, không tự tạo lại tài khoản để khôi phục |
| Ứng dụng đã chuyển tài sản, xóa Keycloak thất bại | Tiếp tục hạn chế truy cập, xác định lỗi provider hoặc quyền rồi thử lại có kiểm soát |
| Thông báo logout không tới một ứng dụng | Dùng cơ chế chặn hoặc dọn phiên của ứng dụng đó; theo dõi độ trễ xử lý |
| Đồng bộ tạo lại người dùng | Sửa chính sách tại nguồn hoặc bộ cấp phát, xử lý tài khoản mới theo quy trình riêng |
| Tác vụ dữ liệu nhận sự kiện hai lần | Consumer nhận biết mã sự kiện hoặc trạng thái đã xử lý và trả kết quả ổn định |

## 10. Vận hành trong cụm có tính sẵn sàng cao

Trong một cụm Keycloak, kiểm tra xóa phải xét đường truy cập thực tế qua load balancer và các thành phần cache liên quan. Tránh kết luận chỉ từ một node trong khi ứng dụng đang dùng node hoặc cache khác.

Cần theo dõi:

- Lỗi thao tác quản trị và lỗi provider liên bang.
- Độ trễ phát thông báo và xác nhận từ ứng dụng.
- Việc còn refresh được token sau mốc hoàn tất.
- Tài khoản được tạo lại ngoài dự kiến qua broker hoặc đồng bộ.
- Số yêu cầu xóa đang chờ và nguyên nhân xử lý lỗi.

Không sửa trực tiếp bảng dữ liệu Keycloak để xóa nhanh. Cách này có thể bỏ qua logic provider, quan hệ phụ thuộc, cache và sự kiện. Dùng giao diện quản trị hoặc API được hỗ trợ và quản lý tải khi xử lý nhiều tài khoản.

Xóa tài khoản cũng không phải tác vụ có thể khôi phục nguyên trạng bằng nút hoàn tác. Tạo một người dùng mới cùng username thường tạo danh tính mới. Khôi phục toàn bộ cơ sở dữ liệu chỉ để lấy lại một tài khoản có thể đưa cả dữ liệu và quyền cũ của những người khác trở lại. Quy trình backup/restore phải có bước đối soát các yêu cầu xóa sau thời điểm bản sao lưu.

## 11. Ví dụ hoàn chỉnh: đóng tài khoản học viên

Học viên yêu cầu đóng tài khoản trong realm `learning`. Người này có một phiên web, một ứng dụng di động giữ refresh token, liên kết đăng nhập từ IdP bên ngoài và một khóa học được phép chuyển cho tổ chức.

Quy trình phù hợp có thể là:

1. Xác nhận yêu cầu và ánh xạ tài khoản nghiệp vụ tới realm, mã quản trị và định danh giao thức.
2. Đặt tài khoản ứng dụng vào trạng thái đóng; chặn thao tác tạo dữ liệu mới.
3. Hạn chế tài khoản và xử lý phiên Keycloak; yêu cầu web và di động kết thúc phiên cục bộ theo khả năng triển khai.
4. Chuyển khóa học về chủ sở hữu tổ chức, xử lý dữ liệu riêng và dữ liệu giữ lại theo chính sách đã xác định.
5. Xóa tài khoản trong Keycloak; xác nhận tài khoản bên ngoài nằm ngoài hoặc trong phạm vi yêu cầu theo quyết định đã được ghi nhận.
6. Đảm bảo lần đăng nhập tiếp theo qua IdP không tạo lại tài khoản nếu chính sách yêu cầu cấm đăng ký lại.
7. Thử refresh token cũ và kiểm tra API với access token cũ theo tiêu chí thu hồi đã đặt ra.
8. Chỉ đóng yêu cầu khi các ứng dụng đã xác nhận xử lý và có bằng chứng kiểm tra.

Nếu yêu cầu chỉ đóng tài khoản ở nền tảng học, xóa tài khoản công ty tại IdP sẽ vượt quá phạm vi. Nếu yêu cầu bắt buộc ngừng truy cập ngay, một API tiếp tục chấp nhận access token cũ thêm vài phút phải được xử lý bằng cơ chế thu hồi hoặc kiểm tra trạng thái đã thiết kế, không chỉ bằng thông báo rằng hồ sơ Keycloak đã biến mất.

## 12. Tiêu chí xác nhận và thực hành

Một lần xóa đạt yêu cầu khi có thể chứng minh:

- Đúng danh tính và đúng phạm vi đã được xử lý.
- Tài khoản không còn tồn tại ở kho phải xóa và không được tái cấp ngoài dự kiến.
- Khả năng đăng nhập, refresh và dùng offline token phù hợp với kết quả mong muốn.
- Khoảng thời gian token cũ có thể truy cập được xác định và đáp ứng yêu cầu của hệ thống.
- Phiên riêng của các ứng dụng được xử lý theo chính sách đã chọn.
- Tài sản và dữ liệu nghiệp vụ đã được chuyển giao, xóa hoặc xử lý theo trách nhiệm từng hệ thống.
- Bằng chứng quản trị và tiến trình bất đồng bộ đủ để điều tra lỗi mà không giữ dư thừa thông tin cá nhân.

Bài thực hành nên dùng một realm thử nghiệm và một người dùng không có dữ liệu thật. Đăng nhập trên hai client, giữ lại một access token và refresh token để kiểm tra trong môi trường kiểm soát, sau đó thực hiện quy trình xóa. Quan sát riêng kết quả ở Keycloak, ở API xác minh JWT cục bộ và ở ứng dụng giữ cookie riêng. Nếu hệ thống có federation hoặc offline access, bổ sung tình huống tương ứng.

Điểm cần rút ra là phân biệt được ba kết quả: **tài khoản đã bị xóa**, **quyền truy cập đã chấm dứt theo yêu cầu** và **dữ liệu liên quan đã được xử lý**. Một thiết kế IAM hoàn chỉnh phải làm rõ cả ba và cung cấp bằng chứng cho từng kết quả.