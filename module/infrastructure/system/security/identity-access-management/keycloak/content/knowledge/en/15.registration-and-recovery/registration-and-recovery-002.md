# Xác minh email trước khi cho sử dụng đầy đủ

Một người dùng có thể nhập một địa chỉ email hợp lệ về cú pháp nhưng không kiểm soát hộp thư đó. Nếu hệ thống lập tức cho dùng chức năng đầy đủ, dữ liệu và thông báo có thể bị gửi nhầm, đường khôi phục có thể không sử dụng được, hoặc tài khoản được tạo dưới địa chỉ của người khác.

Xác minh email tạo một điểm kiểm soát giữa **khai báo địa chỉ** và **tin rằng người dùng đã chứng minh quyền kiểm soát địa chỉ theo quy trình được chọn**. Trong Keycloak, việc này liên quan đến trạng thái email, chính sách Verify Email, required action, liên kết xác minh và cách ứng dụng thực thi quyền sau đăng nhập.

Bài học tập trung vào thiết kế quyền sử dụng đầy đủ sau xác minh, áp dụng cho nền tảng danh tính tập trung và ứng dụng ở nhiều ngôn ngữ tích hợp.

## 1. Email đã xác minh chứng minh điều gì?

Trong OIDC, `email_verified=true` cho biết nhà cung cấp đã có các bước tích cực để xác định địa chỉ đó được người dùng kiểm soát tại thời điểm xác minh. Cơ chế cụ thể phụ thuộc khung tin cậy. Claim không có nghĩa quyền kiểm soát hộp thư sẽ tồn tại mãi mãi. [Định nghĩa email_verified trong OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html).

Cần giữ các giới hạn sau:

| Kết luận | Có thể suy chỉ từ email đã xác minh không? |
|---|---|
| Địa chỉ đã vượt qua quy trình xác minh được tin cậy | Có, trong phạm vi ý nghĩa của quy trình |
| Người dùng có danh tính pháp lý đúng như tên khai báo | Không |
| Người dùng là nhân viên hiện tại của một tổ chức | Không tự động |
| Tài khoản đã hoàn tất MFA | Không |
| Người dùng có role hoặc quyền với mọi tài nguyên | Không |
| Hộp thư vẫn thuộc cùng người ở một thời điểm xa hơn | Không bảo đảm |
| Hai tài khoản có cùng email chắc chắn là cùng một chủ thể | Không |

Một domain email có thể là điều kiện nghiệp vụ bổ sung, nhưng việc kiểm soát địa chỉ dưới domain đó không thay mọi kiểm tra thành viên, lời mời hoặc quan hệ tổ chức cần thiết.

Xác minh email là một điều kiện trong chính sách truy cập, không phải một quyền quản trị tổng quát.

## 2. Xác định “sử dụng đầy đủ” bằng chức năng cụ thể

Nếu yêu cầu chỉ ghi “chưa xác minh thì không cho dùng”, các thành phần có thể hiểu khác nhau. Cần liệt kê rõ những hành động được và chưa được phép.

Ví dụ cho cổng học tập:

| Chức năng | Trước xác minh | Sau xác minh |
|---|---|---|
| Xem nội dung công khai | Có thể cho phép | Có thể cho phép |
| Xem hướng dẫn xác minh | Cần cho phép theo đường phù hợp | Không còn là bước chờ |
| Gửi lại email trong giới hạn | Có thể cho phép theo cơ chế bảo vệ | Theo nhu cầu tài khoản |
| Sửa địa chỉ nhập nhầm | Có đường phù hợp | Cần workflow đổi email được bảo vệ |
| Ghi danh khóa học riêng tư | Chưa cho phép theo chính sách mẫu | Còn phải kiểm tra quyền và điều kiện khác |
| Gửi nội dung, mời người khác hoặc xuất dữ liệu | Chưa cho phép theo chính sách mẫu | Không tự được cấp; phụ thuộc quyền |
| Quản trị hệ thống | Không | Không tự có chỉ vì xác minh email |

Đây là chính sách mẫu, không phải cấu hình mặc định của Keycloak. Mỗi sản phẩm cần xác định riêng các chức năng và điểm thực thi.

### Hai kiểu kiến trúc cần phân biệt

**Chặn hoàn tất đăng nhập tại Keycloak:** người dùng phải hoàn tất Verify Email trước khi nhận kết quả đăng nhập bình thường cho ứng dụng qua đường bị áp dụng chính sách. Trang của Keycloak đảm nhiệm việc chờ, gửi lại hoặc tiếp tục hành động.

**Cho một trải nghiệm onboarding giới hạn:** hệ thống có mô hình quyền hoặc phiên giới hạn riêng, chỉ cho làm những việc cần để hoàn tất onboarding. Mô hình này cần thiết kế client, flow và backend tương ứng; không mặc định bật Verify Email toàn realm rồi vẫn nhận được phiên đăng nhập thông thường chưa xác minh.

Chọn rõ một mô hình giúp tránh việc vừa kỳ vọng Keycloak chặn kết quả, vừa viết ứng dụng dựa vào token mà luồng ấy chưa cấp.

## 3. Luồng cơ bản khi Keycloak yêu cầu Verify Email

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng
    participant K as Keycloak
    participant M as Hệ thống email
    U->>A: Bắt đầu đăng ký hoặc đăng nhập
    A-->>U: Chuyển tới Keycloak
    U->>K: Cung cấp dữ liệu và bằng chứng cần thiết
    K->>K: Xác định email chưa đáp ứng chính sách
    K->>M: Gửi liên kết xác minh
    K-->>U: Trang chờ hoàn tất hành động
    U->>M: Mở thư
    M-->>U: Thư chứa liên kết
    U->>K: Thực hiện liên kết và bước xác nhận được hỗ trợ
    K->>K: Kiểm tra quyền hành động và cập nhật trạng thái
    K-->>U: Tiếp tục hoặc yêu cầu bắt đầu lại theo ngữ cảnh
    U->>A: Quay về với kết quả giao thức hợp lệ khi đủ điều kiện
```

Tài liệu Keycloak mô tả Verify Email là required action gửi liên kết xác minh và chỉ cho tiếp tục đăng nhập sau khi workflow được hoàn tất. [Verify Email của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Các mốc phải được phân biệt:

```text
Đã tạo tài khoản
≠ đã gửi email
≠ email đã được chuyển đến hộp thư
≠ người dùng đã mở email
≠ workflow xác minh đã hoàn tất
≠ người dùng có mọi quyền ứng dụng
```

Không đặt `emailVerified=true` chỉ vì SMTP đã trả thành công. Kết quả gửi thư và kết quả xác minh quyền kiểm soát địa chỉ là hai sự kiện khác nhau.

## 4. Cấu hình chính sách Keycloak theo đúng phạm vi

Một triển khai cần kiểm tra các nhóm cấu hình sau trong realm được chọn:

1. Email là dữ liệu cần có ở những ngữ cảnh onboarding liên quan và được kiểm tra cú pháp phù hợp.
2. Realm có cấu hình gửi email hoạt động.
3. Chính sách Verify Email được bật cho đường đăng nhập cần bảo vệ.
4. Required action Verify Email có sẵn và được áp dụng theo cơ chế của chính sách.
5. Các đường tạo người dùng, broker, import hoặc quản trị không vô tình đánh dấu email đã xác minh ngoài ý định.

Trong Admin Console, thiết lập gửi thư thuộc cấu hình Email của realm; tùy phiên bản, chính sách Verify Email nằm trong phần thiết lập đăng nhập hoặc email của realm. Cần đối chiếu tên mục với phiên bản đang dùng thay vì chỉ chép ảnh giao diện của một bản cũ.

### Đừng nhầm bật action, default action và chính sách realm

| Cấu hình | Ý nghĩa cần kiểm tra |
|---|---|
| Action được bật | Provider cho hành động có sẵn |
| Required action gán cho một người dùng | Tài khoản cụ thể có nghĩa vụ cần thực hiện |
| Default action cho người dùng mới | Áp dụng mặc định theo các đường tạo người dùng được hỗ trợ |
| Verify Email của realm | Chính sách xác minh được đánh giá ở đường xác thực liên quan |
| Cờ Email Verified | Trạng thái địa chỉ đang được tin cậy theo nguồn quản lý |

Đặt một action làm default không tự là chiến dịch áp dụng ngược cho mọi tài khoản đã tồn tại. Bật provider cũng không tự chứng minh toàn bộ chính sách đăng nhập đã được thiết lập.

Với tài khoản đã có phiên ứng dụng hoặc token trước khi đổi chính sách, cần kế hoạch riêng để đưa chúng vào trạng thái phù hợp. Một thay đổi cấu hình không tự xóa các bản sao token đã cấp.

### Kiểm tra đường tạo tài khoản thực tế

Đăng ký tự do, quản trị viên tạo tài khoản, tạo qua API và first broker login có thể có ngữ cảnh khác nhau. Chạy thử từng đường được sản phẩm sử dụng, nhất là trường hợp có default role hoặc tự động cấp quyền nghiệp vụ.

## 5. Hạn chế quyền phải được thực thi ở phía tin cậy

Nếu yêu cầu là “chưa xác minh không được ghi danh”, kiểm tra phải nằm ở nơi xử lý ghi danh hoặc một lớp bảo vệ phía máy chủ thích hợp. Chỉ ẩn nút Ghi danh không chặn được request trực tiếp.

Giả mã quyết định truy cập:

```text
principal = xác minh thông tin xác thực theo giao thức phù hợp
kiểm tra issuer, audience và các điều kiện nền tảng

nếu chức năng cần email đã xác minh:
    đọc trạng thái từ nguồn đã tin cậy theo hợp đồng
    nếu trạng thái không đáp ứng:
        chưa thực hiện thao tác
        trả kết quả hướng dẫn hoàn tất xác minh

kiểm tra quyền, tài nguyên và các điều kiện nghiệp vụ khác
thực hiện thao tác nếu tất cả điều kiện đều đạt
```

Đây là logic trách nhiệm, không phải bộ xác minh token để tự thay thế thư viện.

### Nếu dùng claim email_verified

Chỉ tin claim sau khi token hoặc kết quả giao thức đã được xác minh theo đúng issuer và ngữ cảnh. Dữ liệu boolean trong body request, localStorage hoặc một trường do client gửi không phải bằng chứng.

Cần xác nhận mapper/client scope thực sự cung cấp dữ liệu ở nơi backend/API dùng. Có claim trong ID token không đồng nghĩa mọi access token đều có cùng claim. Một số kiến trúc có thể phải dùng nguồn server tin cậy khác được thiết kế phù hợp.

Nếu chức năng bắt buộc có bằng chứng mà claim bị thiếu, không nên tự coi thiếu là true. Đồng thời cần phân biệt thiếu claim do cấu hình phát hành với việc địa chỉ thực sự chưa xác minh khi chẩn đoán.

### Email không phải khóa danh tính ổn định

Dùng issuer và subject thích hợp để liên kết danh tính với dữ liệu ứng dụng. Email có thể thay đổi và không nên được dùng như khóa duy nhất để tự hợp nhất tài khoản hoặc chuyển quyền sở hữu dữ liệu.

Ngay cả email đã xác minh cũng không tự cho phép bỏ qua quy trình liên kết tài khoản khi gặp một tài khoản khác cùng địa chỉ.

## 6. Liên kết xác minh là một quyền hành động có thời hạn

Ai nắm liên kết có thể sử dụng quyền mà hệ thống gắn vào liên kết ấy. Vì vậy, cần bảo vệ nó trong email, proxy, log và quá trình xử lý.

Một thiết kế cần xác định:

| Thuộc tính | Câu hỏi cần kiểm tra |
|---|---|
| Tài khoản | Liên kết thuộc đúng người dùng và realm nào? |
| Địa chỉ đích | Nó xác minh địa chỉ nào, có còn là địa chỉ được yêu cầu không? |
| Thời hạn | Sau thời gian cho phép, hệ thống xử lý ra sao? |
| Dùng lại | Lượt mở lại có tạo tác động sai hoặc xác nhận nhầm không? |
| Nhiều yêu cầu | Gửi lại hoặc đổi địa chỉ có tác động gì đến liên kết cũ? |
| Redirect | Có thể bị đổi để quay về nơi không được phép không? |
| Ngữ cảnh trình duyệt | Mở cùng tab, tab khác hoặc thiết bị khác được xử lý thế nào? |

Dùng workflow và action token được Keycloak hỗ trợ. Không thay bằng một endpoint như `/verify?userId=...` chỉ đặt cờ verified theo tham số mà không kiểm tra quyền hành động.

### Không ghi liên kết nguyên vẹn vào log

URL có thể chứa dữ liệu cấp quyền. Access log, công cụ theo dõi lỗi, phân tích email và trace cần được xem xét để tránh tạo bản sao không cần thiết.

Hệ thống có thể ghi mã giao dịch đã bảo vệ, loại hành động, kết quả và thời gian. Không cần giữ token xác minh đầy đủ để biết người dùng đã hoàn tất hay chưa.

### Gửi lại không được hiểu theo giả định

Không mặc định mỗi lần bấm Gửi lại đều vô hiệu hóa mọi liên kết trước đó, hoặc tất cả liên kết cũ luôn tiếp tục hợp lệ. Cần kiểm tra hành vi trên phiên bản và workflow thực tế, đặc biệt sau khi địa chỉ đích thay đổi.

Yêu cầu bảo mật là liên kết cũ không được dùng để đánh dấu một địa chỉ mới chưa được chứng minh là đã xác minh.

## 7. Đổi email cần giữ đúng cặp địa chỉ và trạng thái

Trạng thái verified thuộc về địa chỉ và kết quả kiểm chứng cụ thể, không phải một huy hiệu vĩnh viễn của tài khoản bất kể email là gì.

Sai lầm điển hình:

```text
Địa chỉ cũ đã verified
        ↓
Người dùng đổi sang địa chỉ mới
        ↓
Ứng dụng giữ nguyên verified=true mà không đánh giá lại
```

Keycloak có workflow Update Email với hành động `UPDATE_EMAIL`. Khi yêu cầu xác minh được áp dụng, tài liệu mô tả việc gửi liên kết đến địa chỉ mới và chỉ cập nhật email sau khi xác nhận; việc đổi email cũng có chính sách xác thực lại. [Update Email workflow của Keycloak](https://www.keycloak.org/docs/26.5.7/server_admin/index.html).

Không tự sửa trực tiếp email qua một API ứng dụng rồi sao chép nguyên trạng thái xác minh. Nếu có nhiều nguồn quản lý như IdP, user federation và API quản trị, phải xác định nguồn nào có quyền cập nhật cặp dữ liệu đó.

### Phiên và token đang có

Một token đã phát hành có thể còn chứa email cũ và trạng thái cũ. Xác minh hoặc đổi địa chỉ không tự sửa nội dung token trong các ứng dụng đang giữ nó.

Cần thống nhất:

- Ứng dụng lấy dữ liệu mới bằng cách nào?
- Hành động nào được phép dựa vào snapshot còn trong hạn?
- Khi nào cần kiểm tra trạng thái hiện thời từ nguồn server?
- Có cần kết thúc hoặc làm mới phiên trong tình huống thay đổi nhạy cảm không?

Đừng buộc mọi request gọi quản trị Keycloak một cách tùy tiện, nhưng cũng đừng coi token cũ là dữ liệu tài khoản hiện thời vô hạn. Lựa chọn cần dựa trên độ nhạy và kiến trúc truy cập.

## 8. Email từ IdP bên ngoài và thiết lập Trust Email

Khi liên kết nhà cung cấp danh tính, nguồn verified có thể đến từ upstream thay vì một email do Keycloak gửi.

Cần đánh giá:

- Nhà cung cấp có kiểm tra quyền kiểm soát email không?
- Có phát hành thông tin xác minh theo giao thức không?
- Dữ liệu có được xác minh từ đúng issuer không?
- Khi email đổi ở upstream, trạng thái và dữ liệu local được đồng bộ thế nào?
- Mapper có đang ép verified thành true bất kể dữ liệu nguồn không?

Keycloak có thiết lập Trust Email và xử lý thông tin như `email_verified` từ IdP OIDC theo cấu hình và cơ chế đồng bộ. Do đó cần kiểm tra cả khi claim true, false và không xuất hiện, thay vì coi việc đăng nhập qua một IdP luôn chứng minh email đã xác minh. [Trust Email trong identity brokering Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Trust Email là một quyết định về nguồn tin cậy. Nó không nên được bật chỉ để bỏ một màn hình khó chịu mà chưa hiểu chính sách của nhà cung cấp.

Đối với hệ thống đa tenant hoặc nhiều tổ chức, kiểm tra nguồn IdP và quan hệ thành viên tách biệt với việc xác minh email. Địa chỉ đã xác minh không tự cho phép người dùng được nhập vào bất kỳ tenant nào chỉ bằng cách đổi domain hiển thị.

## 9. Vận hành gửi thư là một phần của đường sử dụng

Nếu sản phẩm yêu cầu xác minh trước quyền đầy đủ, lỗi email có thể làm onboarding dừng lại. Cần thử từ đầu đến cuối, không chỉ kiểm tra nút Test SMTP.

| Điểm vận hành | Điều cần quan sát |
|---|---|
| Kết nối SMTP | Máy chủ Keycloak có gửi được trong môi trường thật không? |
| Bảo vệ kênh và credential SMTP | Cấu hình TLS, quyền và nơi lưu bí mật phù hợp |
| Địa chỉ gửi | Người dùng nhận diện được nguồn và có đường hỗ trợ |
| Template | Tên realm/sản phẩm, hướng dẫn và link đúng hostname công khai |
| Khả năng chuyển thư | Độ trễ, thư bị từ chối, hộp thư rác và lỗi tạm thời |
| Gửi lại | Có giới hạn, tránh tạo email hàng loạt ngoài ý định |
| Quan sát | Phân biệt đã yêu cầu gửi, gửi thành công và đã xác minh |

Hostname trong thư cần dẫn về nơi người dùng thực sự truy cập. Không để liên kết dùng tên container nội bộ hoặc một địa chỉ khác với cấu hình công khai của Keycloak.

Không “sửa” sự cố SMTP bằng cách bật verified thủ công hàng loạt. Cách đó thay đổi ý nghĩa bảo mật của chính sách. Nếu có đường hỗ trợ ngoại lệ, nó cần bằng chứng, quyền hạn và log theo chính sách riêng.

### Hạn chế lạm dụng onboarding

Đăng ký tự do có thể bị dùng để tạo nhiều tài khoản chưa xác minh hoặc gửi thư đến địa chỉ của người khác. Cần có kiểm soát phù hợp cho tốc độ đăng ký, gửi lại, số lượng giao dịch và tài nguyên được cấp trước xác minh.

Tài khoản có thể đã tồn tại trong kho danh tính khi quá trình xác minh chưa hoàn tất. Vì vậy, quota, default role và tài nguyên được cấp lúc tạo tài khoản cần được xem xét. Không cấp trước những tài nguyên đắt đỏ hoặc quyền đầy đủ chỉ vì bản ghi người dùng đã được tạo.

## 10. Trải nghiệm người dùng phải phản ánh đúng trạng thái

Một trang chờ rõ ràng nên nêu:

- Địa chỉ đang chờ xác minh theo cách hiển thị phù hợp.
- Việc cần làm tiếp theo.
- Cách gửi lại trong giới hạn.
- Cách sửa địa chỉ nhập nhầm qua workflow được bảo vệ.
- Cách bắt đầu lại khi liên kết hoặc phiên đã hết hạn.
- Kênh hỗ trợ nếu thư không đến.

Không dùng thông điệp “đã xác minh” chỉ vì người dùng quay về từ ứng dụng email. Chỉ trạng thái từ quy trình server đã được xác minh mới quyết định kết quả.

Mở thư trên một thiết bị khác có thể xác minh địa chỉ nhưng không tự hoàn tất phiên ứng dụng ở thiết bị ban đầu. Trang cần hướng dẫn theo hành vi được hỗ trợ, chẳng hạn quay lại hoặc đăng nhập mới, thay vì yêu cầu người dùng sao chép các URL nội bộ giữa trình duyệt.

Một số hệ thống email tự quét liên kết. Cần kiểm thử quy trình xác nhận với hạ tầng email được hỗ trợ để phân biệt truy cập tự động và thao tác hoàn tất theo workflow. Không xem thống kê “link được mở” của công cụ gửi thư như bằng chứng người dùng đã xác minh.

## 11. Ma trận kiểm thử quyền đầy đủ

| Kịch bản | Kết quả cần chứng minh |
|---|---|
| Người mới, email chưa verified | Không nhận quyền đầy đủ qua đường cần chặn |
| SMTP gửi thành công nhưng chưa bấm liên kết | Trạng thái vẫn chưa được coi là verified |
| Hoàn tất liên kết hợp lệ | Đúng địa chỉ/tài khoản được xác minh |
| Liên kết hết hạn | Không cập nhật trạng thái trái phép, có đường tiếp tục phù hợp |
| Mở lại liên kết đã hoàn tất | Không tạo tác động sai hoặc đổi danh tính |
| Gửi lại nhiều lần | Giới hạn hoạt động và hành vi liên kết cũ rõ ràng |
| Đổi email trước khi dùng link cũ | Link cũ không xác minh nhầm địa chỉ mới |
| Tài khoản khác dùng dữ liệu của link | Không cập nhật nhầm tài khoản hoặc realm |
| Đăng nhập từ thiết bị/tab khác | Kết quả verified và phiên được xử lý đúng từng ngữ cảnh |
| Client gọi thẳng API khi chưa verified | API không dựa vào việc nút đã bị ẩn |
| Claim thiếu hoặc do client tự khai | Không được tin như bằng chứng server |
| Token cũ sau thay email | Hành vi đúng chính sách snapshot và kiểm tra hiện thời |
| IdP trả true, false hoặc thiếu claim | Trạng thái tuân theo nguồn tin cậy và cấu hình |
| Tài khoản tồn tại trước đổi chính sách | Có kế hoạch và kết quả áp dụng được kiểm chứng |
| Admin/import đánh dấu verified | Chỉ nguồn có thẩm quyền và bằng chứng phù hợp làm được |
| User đã verified nhưng thiếu role | Không tự được cấp quyền nghiệp vụ |

Tiêu chí cần được quan sát ở cả Keycloak và tài nguyên ứng dụng. Chỉ xem cờ Email Verified ở Admin Console không chứng minh mọi API đã chặn đúng trước đó hoặc nhận dữ liệu mới đúng sau đó.

Nếu báo cáo dùng kết quả “chưa đăng nhập”, phải nói rõ đó là chưa hoàn tất login ở Keycloak hay đã có một trạng thái onboarding giới hạn của ứng dụng. Hai mô hình có cách kiểm tra khác nhau.

## 12. Chẩn đoán những lỗi thường gặp

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Không có yêu cầu xác minh | Chính sách realm, provider, nguồn verified từ IdP và flow thực tế |
| Thư không đến | SMTP, hostname/template, lỗi chuyển thư và giới hạn gửi |
| Link mở được nhưng app chưa đổi trạng thái | Giao dịch xác thực, token snapshot và cách cập nhật phiên |
| Đổi email mà quyền vẫn không bị đánh giá lại | Workflow đổi email và nguồn dữ liệu API đang dùng |
| Một đường tạo tài khoản bỏ qua xác minh | Admin/import/broker và mapper của đường đó |
| UI chặn nhưng API vẫn hoạt động | Thiếu điểm thực thi ở backend/API |
| User khác cùng email bị liên kết tự động | Quy tắc định danh và account linking |
| Gửi lại làm lỗi nhiều tab | Trạng thái giao dịch, vòng đời liên kết và callback |

Xác minh email đạt mục tiêu khi quyền đầy đủ phụ thuộc vào trạng thái được nguồn tin cậy xác nhận, trạng thái ấy gắn đúng địa chỉ hiện tại và mọi đường truy cập liên quan đều thực thi chính sách. Gửi một email chỉ là bước vận chuyển; ranh giới bảo vệ nằm ở việc hệ thống chưa cho thực hiện những hành động cần điều kiện cho đến khi quy trình đã thực sự hoàn tất.