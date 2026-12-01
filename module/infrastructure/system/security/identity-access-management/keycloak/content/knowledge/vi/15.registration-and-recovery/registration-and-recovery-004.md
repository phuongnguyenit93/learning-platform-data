# Thời hạn action token và xử lý liên kết đã hết hiệu lực

Một người dùng chọn **Quên mật khẩu**, nhận email rồi mở liên kết sau hai giờ. Trang đổi mật khẩu không xuất hiện vì quyền thực hiện hành động đã hết hạn. Đây có thể là hành vi bảo vệ đúng của Keycloak, nhưng hệ thống vẫn cần đưa người dùng trở lại quy trình khôi phục một cách rõ ràng và an toàn.

Trong chương Đăng ký và khôi phục của nền tảng quản lý danh tính tập trung Keycloak, bài này tập trung vào vòng đời của liên kết thực hiện hành động: xác minh email, khôi phục mật khẩu và yêu cầu hoàn thành hành động do quản trị viên gửi. Kiến thức áp dụng cho ứng dụng web, di động, cổng nội bộ và hệ thống nhiều tenant, độc lập với ngôn ngữ lập trình hay framework của ứng dụng.

## 1. Action token cấp quyền thực hiện hành động nào?

Action token là token có chữ ký được Keycloak dùng trong một số liên kết thực hiện hành động. Người nắm giữ liên kết có thể khởi động quy trình mà token cho phép, nếu toàn bộ điều kiện kiểm tra còn thỏa mãn. Vì vậy, cần bảo vệ liên kết như một thông tin xác thực nhạy cảm.

Ví dụ liên kết đã lược bỏ giá trị bí mật:

```text
https://sso.example.org/realms/workforce/login-actions/action-token?key=<REDACTED>
```

Không dựng thủ công URL này trong ứng dụng. Hãy để Keycloak tạo liên kết phù hợp với realm, hostname và hành động đang được yêu cầu.

| Thành phần | Mục đích | Khi hết hạn |
|---|---|---|
| Action token trong email | Cho phép bắt đầu hoặc tiếp tục hành động xác minh, khôi phục hay cập nhật theo loại token | Liên kết không còn được chấp nhận theo thời hạn của token |
| OIDC access token | Cho phép gọi tài nguyên được bảo vệ trong phạm vi đã cấp | API từ chối token hết hạn |
| OIDC refresh token | Yêu cầu cấp token mới trong giới hạn phiên và chính sách | Client phải xử lý theo luồng xác thực tương ứng |
| Authentication session | Lưu trạng thái tạm thời của quy trình đăng nhập hoặc hành động | Quy trình có thể phải bắt đầu lại |
| Phiên SSO | Duy trì trạng thái đăng nhập của người dùng | Người dùng có thể phải xác thực lại |

Tăng thời hạn access token hoặc phiên SSO không phải cách sửa một liên kết đặt lại mật khẩu đã hết hạn. Cũng không dùng action token trong email làm bearer token gọi API nghiệp vụ.

Theo mô hình xử lý action token của Keycloak, việc chấp nhận token gồm kiểm tra chữ ký, thời gian, loại token, người dùng, client và các điều kiện riêng của hành động; cơ chế sử dụng một lần còn phụ thuộc loại token và bộ xử lý. Có thể xem mô tả quy trình trong [Server Developer Guide: Action Token SPI](https://www.keycloak.org/docs/26.2.5/server_development/index.html#_action_token_spi). Bài này sử dụng mô hình đó để vận hành và thiết kế quy trình, không yêu cầu viết phần mở rộng phía máy chủ.

## 2. Thời hạn bắt đầu từ lúc phát hành

Một token đã phát hành có mốc hết hạn cụ thể. Trong mô hình JWT, trường `exp` biểu diễn thời điểm hết hạn theo Unix time, tính bằng giây. Nó không phải số phút còn lại tại thời điểm người dùng mở email.

Có thể hình dung:

```text
T_expire = T_issue + lifespan
Thời gian còn lại khi mở thư = T_expire - T_open
```

Ví dụ cấu hình minh họa, không phải giá trị mặc định của Keycloak:

```text
09:00:00  Keycloak phát hành token, lifespan = 900 giây
09:00:05  SMTP chấp nhận email
09:07:00  Email xuất hiện trong hộp thư
09:12:00  Người dùng mở liên kết, còn khoảng 3 phút để dùng token
09:15:00  Đạt mốc hết hạn của token
09:18:00  Mở lại cùng liên kết không tạo thêm thời gian
```

Việc email đến muộn không làm token tự gia hạn. Chuyển tiếp thư, sao chép liên kết, mở trình duyệt khác hoặc tải lại trang đều không thay đổi thời điểm hết hạn đã ký trong token.

Nếu chính sách thời hạn được đổi sau khi email đã gửi, không nên kỳ vọng các token cũ tự nhận thời hạn mới. Thay đổi cấu hình chủ yếu chi phối token được phát hành tiếp theo; đối với token đang lưu hành, cần kiểm chứng các cơ chế vô hiệu hóa thực tế thay vì coi thao tác đổi cấu hình là thu hồi.

### Hết hạn token và hết hạn biểu mẫu là hai mốc khác nhau

Phân biệt hai tình huống:

1. Người dùng mở liên kết sau khi token hết hạn: Keycloak từ chối xử lý token theo điều kiện thời gian.
2. Người dùng mở liên kết khi token còn hạn, sau đó để biểu mẫu quá lâu: trạng thái xử lý lúc này còn liên quan đến authentication session và timeout của luồng.

Không suy luận rằng biểu mẫu đã mở chắc chắn còn dùng được đến hết `exp`, hoặc chắc chắn bị đóng đúng vào `exp`. Token được kiểm tra tại bước xử lý token; các bước kế tiếp có quy tắc phiên riêng. Khi kiểm thử, cần quan sát cả thời điểm mở liên kết lẫn thời điểm gửi biểu mẫu.

## 3. Xác định đúng nơi cấu hình trong Keycloak

Trong Admin Console, kiểm tra **Realm settings → Tokens** của đúng realm. Tên và cách sắp xếp có thể khác theo phiên bản. Tài liệu quản trị mô tả hai thời hạn nền và các mục ghi đè theo hành động:

| Cấu hình | Ý nghĩa thực hành |
|---|---|
| User-Initiated Action Lifespan | Thời hạn nền cho hành động do người dùng chủ động yêu cầu |
| Default Admin-Initiated Action Lifespan | Thời hạn nền cho hành động do quản trị viên khởi tạo |
| Email Verification | Cho phép đặt thời hạn riêng cho xác minh email |
| IdP account email verification | Cho phép đặt thời hạn riêng cho xác minh email trong quy trình liên kết danh tính |
| Forgot password | Cho phép đặt thời hạn riêng cho quy trình quên mật khẩu |
| Execute actions | Cho phép đặt thời hạn riêng cho quy trình thực hiện các hành động được yêu cầu |

Các tên cấu hình và ý nghĩa được đối chiếu với [Server Administration Guide: Session and token timeouts](https://www.keycloak.org/docs/latest/server_admin/index.html#_timeouts). Không coi một con số mặc định là chính sách bắt buộc của mọi phiên bản hoặc mọi realm.

Khi một email có thời hạn bất ngờ, hãy trả lời lần lượt:

- Email xuất phát từ người dùng chọn Quên mật khẩu, bước xác minh email hay một thao tác quản trị?
- Có giá trị ghi đè cho loại hành động đó không?
- Nếu thao tác được gọi qua Admin REST API, request có truyền `lifespan` riêng không?
- Cấu hình đang xem thuộc đúng realm và đúng môi trường đã gửi thư chưa?
- Token được phát hành trước hay sau lần sửa cấu hình gần nhất?

Không đặt quy tắc chung rằng mọi liên kết email đều dùng cùng một trường. Đường phát hành và loại hành động quyết định cấu hình cần kiểm tra.

### Chính sách thời hạn minh họa

| Nhu cầu | Chính sách tham khảo | Lý do cần cân nhắc |
|---|---|---|
| Người dùng vừa yêu cầu đặt lại mật khẩu | 15 phút | Thường có thể thao tác sớm, nhưng vẫn cần tính độ trễ nhận thư |
| Xác minh email trong đăng ký | 30 phút | Người dùng có thể phải chuyển thiết bị hoặc tìm thư trong mục rác |
| Quản trị viên yêu cầu hoàn tất thiết lập tài khoản | Vài giờ theo quy trình tổ chức | Người dùng có thể chưa trực tuyến khi thư được gửi |
| Quy trình đặc quyền cao | Ngắn hơn và kèm bước xác thực phù hợp | Chỉ tăng thời hạn không giải quyết được mức bảo đảm danh tính |

Đây là ví dụ để thảo luận chính sách. Nhóm vận hành phải chọn giá trị dựa trên rủi ro, độ trễ email thực tế, khả năng tiếp cận của người dùng và yêu cầu của tổ chức.

Một email cho phép cấu hình yếu tố xác thực hoặc đổi thông tin nhạy cảm có hệ quả khác email xác minh địa chỉ. Không gom các trường hợp này vào một chính sách chỉ vì cùng được gửi qua SMTP.

## 4. Phát hành email từ Admin REST API với thời hạn rõ ràng

Khi quản trị viên yêu cầu người dùng cập nhật mật khẩu, có thể dùng endpoint `execute-actions-email`. Ví dụ HTTP dưới đây chỉ minh họa hợp đồng API, không phải lệnh đã thực thi:

```http
PUT /admin/realms/workforce/users/USER_ID/execute-actions-email?lifespan=900 HTTP/1.1
Host: sso.example.org
Authorization: Bearer <ADMIN_ACCESS_TOKEN>
Content-Type: application/json

["UPDATE_PASSWORD"]
```

Ở endpoint này, `lifespan=900` là **900 giây**, tức 15 phút. Giá trị trong giao diện có thể hiển thị theo đơn vị khác, vì vậy phải kiểm tra đơn vị ở từng nơi.

Nếu muốn chuyển người dùng về một ứng dụng sau khi hoàn tất, API hỗ trợ `client_id` và `redirect_uri`; URI phải hợp lệ đối với client tương ứng. Các chi tiết endpoint, đơn vị thời hạn và ràng buộc chuyển hướng nằm trong [Keycloak Admin REST API: execute-actions-email](https://www.keycloak.org/docs-api/latest/rest-api/index.html#_users_resource).

Dịch vụ backend được phép gọi Admin REST API cần giữ credential quản trị ở phía máy chủ và có quyền vừa đủ cho tác vụ được giao. Trình duyệt công khai không được nhận access token quản trị để tự gửi email khôi phục.

Hai điểm cần phân biệt trong vận hành:

- Một request gửi email thành công chưa chứng minh thư đã đến hộp thư hoặc người dùng đã hoàn tất hành động.
- `execute-actions-email` là cơ chế do quản trị khởi tạo; nó không tự thay thế quy trình Quên mật khẩu công khai với đầy đủ điều kiện, giới hạn và thông báo của quy trình đó.

Không lấy người dùng từ một token hết hạn mà ứng dụng tự giải mã rồi gọi API này để gửi lại thư. Dữ liệu chưa được chấp nhận không được trở thành căn cứ cấp một quyền khôi phục mới.

## 5. Hết hạn, đã dùng và không hợp lệ là những tình trạng khác nhau

Một màn hình thông báo liên kết không dùng được chưa đủ để kết luận nguyên nhân là hết hạn.

| Tình trạng | Điều đã xảy ra | Hướng xử lý |
|---|---|---|
| Token hết hạn | Thời điểm xử lý vượt thời hạn được phép | Bắt đầu yêu cầu mới qua luồng hợp lệ |
| Token đã được dùng | Hành động đã hoàn tất và token thuộc cơ chế dùng một lần | Kiểm tra kết quả trước; không thực hiện lại hành động |
| URL bị cắt hoặc token bị sửa | Dữ liệu không còn nguyên vẹn hoặc chữ ký không hợp lệ | Yêu cầu dùng liên kết đầy đủ; không cố sửa token |
| Người dùng hoặc client không còn hợp lệ | Trạng thái tài khoản/client thay đổi | Xử lý theo chính sách tài khoản, không kéo dài token |
| Phiên xử lý đã hết hạn | Liên kết ban đầu có thể hợp lệ nhưng quy trình tạm thời không còn tiếp tục được | Khởi động lại luồng xác thực phù hợp |
| Liên kết mở vào sai realm hoặc hostname | Ngữ cảnh xử lý không đúng nơi phát hành | Sửa cấu hình URL/định tuyến và phát hành lại từ nơi đúng |

**Hết hạn và chống tái sử dụng giải quyết hai vấn đề khác nhau.** Token còn hạn chưa chắc còn được sử dụng; token chưa được sử dụng vẫn có thể đã hết hạn.

Hành vi dùng một lần cần được kiểm thử theo loại token và phiên bản triển khai. Hướng dẫn nâng cấp Keycloak hiện hành ghi nhận việc siết cơ chế dùng một lần đối với email tạo bởi `execute-actions-email` sau khi người dùng hoàn thành hành động. Khi nâng cấp, cần đọc mục thay đổi tương ứng thay vì dựa vào hành vi của một bản cũ. Tham khảo [Upgrading Guide: Required actions are one-time actions by default](https://www.keycloak.org/docs/latest/upgrading/index.html).

Không mặc định rằng gửi một email mới lập tức thu hồi mọi liên kết cũ còn hạn. Nếu sản phẩm yêu cầu chỉ liên kết mới nhất còn hiệu lực, phải xác định và kiểm thử cơ chế đáp ứng yêu cầu đó; thao tác gửi thư mới tự nó chưa đủ để chứng minh.

## 6. Thiết kế đường đi khi liên kết đã hết hiệu lực

Mục tiêu của trang lỗi là giúp người dùng tiếp tục đúng quy trình mà không biến trang lỗi thành đường tắt để thay đổi tài khoản.

```mermaid
flowchart TD
    A[Người dùng mở liên kết email] --> B[Keycloak kiểm tra token và ngữ cảnh]
    B -->|Được chấp nhận| C[Thực hiện hành động và hoàn tất luồng]
    B -->|Không còn dùng được| D[Hiển thị thông báo dễ hiểu]
    D --> E{Mục đích của người dùng}
    E -->|Quên mật khẩu| F[Bắt đầu lại luồng Quên mật khẩu]
    E -->|Xác minh email| G[Quay về luồng đăng ký hoặc tài khoản phù hợp]
    E -->|Yêu cầu quản trị| H[Đề nghị quản trị viên phát hành yêu cầu mới]
    F --> I[Kiểm tra điều kiện và giới hạn trước khi phát hành]
    G --> I
    H --> I
    I --> J[Gửi liên kết mới có thời hạn mới]
```

Sơ đồ mô tả thiết kế mong muốn của hệ thống. Khả năng hiển thị nút gửi lại hay chuyển về ứng dụng phụ thuộc luồng, theme và phiên bản; không giả định mọi trang lỗi Keycloak đã có sẵn tất cả các nhánh này.

### 6.1. Thông báo cho người dùng

Có thể sử dụng nội dung theo hướng:

> Liên kết này đã hết hiệu lực hoặc không còn sử dụng được. Hãy bắt đầu lại yêu cầu để nhận liên kết mới. Nếu bạn đã hoàn tất thao tác, hãy quay về trang đăng nhập.

Thông báo không cần hiển thị nội dung token, ID người dùng, địa chỉ email đầy đủ hay chi tiết xác minh chữ ký. Với người dùng đã được xác thực và có ngữ cảnh tin cậy, giao diện có thể đưa hướng dẫn cụ thể hơn.

Tên nút nên nói rõ hành động như **Yêu cầu đặt lại mật khẩu**, **Quay về đăng nhập** hoặc **Liên hệ quản trị viên**. Tránh nút **Tiếp tục** dẫn đến một biểu mẫu có thể thay đổi credential dù token đã bị từ chối.

### 6.2. Yêu cầu lại qua một luồng hợp lệ

Đối với quên mật khẩu, đưa người dùng về luồng khôi phục bình thường của đúng realm. Luồng này phải tự xác định tài khoản theo chính sách đang áp dụng; không coi `sub` trong token hết hạn là chứng cứ sở hữu tài khoản.

Đối với xác minh email, có thể yêu cầu người dùng tiếp tục quy trình đăng ký hoặc đăng nhập vào ngữ cảnh phù hợp để gửi lại thư. Nếu thay đổi địa chỉ nhận thư, phải áp dụng quy trình kiểm tra thay đổi email; không cho trang liên kết lỗi tự chuyển thư xác minh sang một địa chỉ bất kỳ.

Đối với email do quản trị viên gửi, có thể cần quản trị viên hoặc bộ phận hỗ trợ phát hành yêu cầu mới. Nhân viên hỗ trợ không được bỏ qua kiểm tra danh tính chỉ vì người gọi đọc được một liên kết cũ.

### 6.3. Giới hạn việc gửi lại

Thiết kế gửi lại nên có khoảng chờ, hạn mức và quan sát bất thường. Có thể cần thực hiện ở cổng ứng dụng, reverse proxy, dịch vụ điều phối hoặc thành phần tùy chỉnh phù hợp. Không giả định cấu hình chống dò mật khẩu tự bao phủ mọi endpoint gửi email.

Ví dụ chính sách sản phẩm, không phải cấu hình mặc định:

```text
Khoảng chờ giữa hai yêu cầu cùng tài khoản: 60 giây
Hạn mức theo tài khoản và cửa sổ thời gian: do tổ chức xác định
Hạn mức theo nguồn truy cập: kết hợp thêm, không dùng riêng IP
Thông báo công khai: thống nhất cho trường hợp không tìm thấy tài khoản
Kết quả nội bộ: ghi rõ accepted / throttled / mail-failed để điều tra
```

Giới hạn ở giao diện chỉ giúp trải nghiệm; phía máy chủ phải thực thi chính sách. Khi có nhiều bản sao dịch vụ, hạn mức phải có hiệu quả trên toàn hệ thống thay vì được nhân lên theo số instance.

Không tự động gửi email mới mỗi khi một URL lỗi được mở. Cách làm đó có thể tạo vòng lặp, spam hộp thư hoặc bị công cụ quét liên kết kích hoạt.

## 7. Bảo vệ liên kết trong suốt vòng đời

### Không sửa token để kéo dài thời hạn

Giải mã payload để xem `exp` trong môi trường điều tra được kiểm soát chỉ giúp quan sát dữ liệu. Nó không xác minh chữ ký, không chứng minh token được chấp nhận và không cho phép sửa thời hạn. Thay đổi payload làm mất tính toàn vẹn của token đã ký.

Không đưa token thật lên công cụ giải mã công khai. Không gửi liên kết đầy đủ trong ticket, ảnh chụp màn hình hay hội thoại hỗ trợ.

### Không ghi bí mật vào log và công cụ phân tích

Liên kết thường chứa token trong query string. Cần kiểm tra access log của proxy, gateway, máy chủ, APM, hệ thống theo dõi lỗi và công cụ phân tích phía trình duyệt. Che giá trị `key` hoặc loại bỏ query string khỏi các bản ghi không cần thiết.

Trang xử lý credential không nên chèn tài nguyên theo dõi không cần thiết. Cấu hình chính sách referrer phù hợp, chẳng hạn `no-referrer` nếu phù hợp với giao diện và luồng, đồng thời kiểm chứng các chuyển hướng. Chỉ đặt một header không thay thế việc kiểm tra toàn bộ nơi URL có thể bị ghi lại.

### Chỉ chuyển về nơi đã cho phép

Một liên kết không hợp lệ không được dùng làm lý do để chuyển tới mọi `return_to` hoặc `redirect_uri` do trình duyệt cung cấp. Chọn điểm quay về từ client đã đăng ký hoặc danh sách cho phép của ứng dụng.

Trong mô hình nhiều tenant, cần giữ đúng quan hệ tenant–realm–client. Không suy tenant tin cậy từ payload của token bị từ chối, không gửi lại thư bằng realm mặc định nếu liên kết ban đầu thuộc realm khác và không dùng hostname tùy ý từ request để tạo liên kết khôi phục.

### Không phá bỏ bước bảo vệ khác

Hết hạn liên kết không phải căn cứ để tắt xác minh email, tắt MFA hay đánh dấu hành động đã hoàn tất. Với tài khoản được liên kết nhà cung cấp danh tính bên ngoài, chính sách có thể yêu cầu thay đổi mật khẩu ở nhà cung cấp đó. Nhóm hỗ trợ cần phân biệt nơi quản lý credential trước khi hướng dẫn người dùng yêu cầu lại.

## 8. Đồng hồ, email và cụm Keycloak ảnh hưởng thế nào?

### Đồng bộ thời gian giữa các node

Nếu các node có đồng hồ lệch, cùng một liên kết có thể được chấp nhận ở node này nhưng bị xem là hết hạn ở node khác. Dùng cơ chế đồng bộ thời gian tin cậy và giám sát độ lệch của tất cả node Keycloak.

Đổi múi giờ hiển thị trên máy người dùng không làm tăng thời hạn JWT. Khi đối chiếu, dùng UTC hoặc timestamp có ghi rõ múi giờ. Không giải quyết lệch đồng hồ bằng cách nới vô hạn thời hạn token.

### Độ trễ gửi thư

Cần tách các mốc:

```text
Phát hành token → Keycloak gửi SMTP → nhà cung cấp nhận thư
→ thư được chuyển tới hộp thư → người dùng mở → hoàn tất hành động
```

SMTP chấp nhận thư không đồng nghĩa đã giao thư đến người nhận. Nếu thư thường đến sau mười phút nhưng liên kết chỉ sống năm phút, chính sách hoặc hệ thống gửi thư phải được điều chỉnh dựa trên bằng chứng.

Có thể đo độ trễ qua telemetry của nhà cung cấp email và tài khoản kiểm thử. Không thêm công cụ theo dõi làm rò rỉ token để thu thập thời điểm người dùng mở thư.

### Chống tái sử dụng trong môi trường nhiều node

Cơ chế dùng một lần cần duy trì hiệu lực khi người dùng mở cùng token qua các node khác nhau. Kiểm thử replay sau hoàn tất trên cụm thực tế, đặc biệt sau thay đổi cache, topology hoặc nâng cấp phiên bản.

Cũng cần thử với phần mềm bảo vệ email có quét trước liên kết. Một lần truy cập tự động có thể ảnh hưởng đến luồng tùy cơ chế xử lý; không kết luận mọi lần quét đều tiêu thụ token và không tắt kiểm tra token chỉ để tránh tác động của trình quét.

## 9. Quy trình điều tra một báo cáo liên kết không dùng được

Giả sử người dùng báo: “Tôi vừa mở email mới nhận mà hệ thống nói liên kết không còn hiệu lực.” Có thể điều tra theo trình tự sau:

1. **Xác định hành động và môi trường.** Thu thập realm, client nếu có, loại yêu cầu và thời điểm người dùng yêu cầu gửi thư. Không yêu cầu họ cung cấp token qua kênh hỗ trợ thông thường.
2. **Đối chiếu mốc thời gian.** So thời điểm phát hành, thời điểm SMTP nhận, thời điểm thư tới và lúc người dùng mở. Nếu cần đọc `exp` của token kiểm thử, thực hiện cục bộ bằng công cụ được phép và không lưu token vào log.
3. **Kiểm tra chính sách có hiệu lực.** Đối chiếu thời hạn nền, cấu hình ghi đè, tham số API và thời điểm cấu hình thay đổi.
4. **Phân loại nguyên nhân.** Phân biệt expired, đã dùng, URL lỗi, tài khoản bị vô hiệu hóa, phiên hết hạn và định tuyến sai. Mã sự kiện và nội dung log phụ thuộc phiên bản nên phải đối chiếu nguồn dữ liệu thực tế.
5. **Kiểm tra điều kiện hạ tầng.** Xem độ lệch đồng hồ, độ trễ email, hostname/proxy, node xử lý và phần mềm quét liên kết nếu có.
6. **Khôi phục qua luồng chuẩn.** Hướng dẫn tạo yêu cầu mới; không phục hồi bằng cách sửa token, mở lại biểu mẫu cũ hoặc đặt credential hộ mà thiếu xác minh.
7. **Xác nhận kết quả.** Kiểm tra hành động đã hoàn tất bằng trạng thái hoặc sự kiện tin cậy, sau đó xác nhận người dùng có thể tiếp tục đăng nhập theo chính sách của realm.

Bản ghi điều tra có thể gồm các trường sau, với giá trị định danh được hạn chế hoặc ẩn danh theo nhu cầu vận hành:

```text
correlation_id: recovery-incident-2026-001
realm: workforce
flow: forgot-password
issued_at_utc: 2026-11-30T02:00:00Z
reported_open_at_utc: 2026-11-30T02:18:00Z
configured_lifespan_seconds: 900
observed_result: action-link-rejected
suspected_reason: expired
recovery_path: restart-forgot-password
```

Đây là schema log đề xuất của hệ thống điều phối, không phải tên các trường hay sự kiện mặc định của Keycloak. Không thêm token nguyên văn hoặc toàn bộ URL vào bản ghi.

## 10. Kịch bản kiểm thử quan trọng

Có thể đặt thời hạn ngắn trong môi trường thử nghiệm để quan sát vòng đời. Không giảm thời hạn production chỉ để làm bài kiểm thử.

| Kịch bản | Điều cần quan sát |
|---|---|
| Mở liên kết khi còn thời gian đáng kể | Đúng hành động được mở cho đúng tài khoản |
| Mở sau mốc hết hạn | Bị từ chối và có đường yêu cầu lại phù hợp |
| Mở hợp lệ rồi để biểu mẫu lâu | Phân biệt timeout của authentication session với thời hạn token |
| Hoàn tất rồi mở lại liên kết | Cơ chế dùng một lần hoạt động theo loại token và phiên bản |
| Gửi lại, sau đó mở lần lượt thư cũ và thư mới | Hiểu rõ liên kết nào còn hiệu lực; không suy đoán việc thu hồi |
| Mở trên thiết bị hoặc trình duyệt khác | Luồng xử lý đúng theo các điều kiện phiên được áp dụng |
| Thư tới trễ hơn thời hạn | Nhận diện được vấn đề độ trễ và đưa người dùng về luồng mới |
| Tài khoản bị vô hiệu hóa sau khi thư gửi | Không vượt qua trạng thái tài khoản nhờ một token cũ |
| URI chuyển hướng không được phép | Không chuyển tới địa chỉ do kẻ tấn công chỉ định |
| Mở liên kết thuộc realm khác | Không thực hiện hành động hoặc gửi lại thư sai tenant |
| Nhiều request gửi lại đồng thời | Hạn mức phía máy chủ được thực thi nhất quán |
| Replay qua nhiều node sau khi hoàn tất | Trạng thái chống tái sử dụng có hiệu lực trên cụm |
| Proxy/APM ghi nhận request | Giá trị token được che ở mọi nơi cần thiết |

Với các mốc sát hạn, dùng thời gian máy chủ đồng bộ và một khoảng cách kiểm thử rõ ràng. Không tạo bài kiểm thử phụ thuộc việc nhấn nút đúng một mili giây ở ranh giới, vì độ trễ mạng và xử lý làm kết quả khó diễn giải.

## 11. Ví dụ quyết định vận hành

Một cổng nhân sự ghi nhận nhiều yêu cầu quên mật khẩu thất bại. Chính sách hiện tại là 5 phút; telemetry của email cho thấy độ trễ giao thư ở phân vị 95 lên tới 7 phút.

Cách phân tích phù hợp là xem cả hai phía:

- Hệ thống email đang có độ trễ bất thường hay đây là đặc điểm ổn định của kênh gửi?
- Thời hạn hiện tại có đáp ứng được hành vi thực tế của người dùng hay không?
- Trang lỗi có giúp người dùng gửi lại đúng cách không?
- Luồng gửi lại có bị spam hoặc làm lộ sự tồn tại của tài khoản không?

Nhóm có thể sửa hàng đợi thư, điều chỉnh chính sách khôi phục lên 15 phút sau khi đánh giá và bổ sung hướng dẫn yêu cầu lại. Sau thay đổi, cần phát hành liên kết mới và đo tỉ lệ hoàn tất. Không khẳng định những email cũ đã được gia hạn chỉ vì cấu hình realm vừa đổi.

Nếu tỉ lệ lỗi vẫn tập trung vào một node, hướng điều tra tiếp theo là đồng hồ, cấu hình và trạng thái cụm. Nếu lỗi chỉ xảy ra khi nhấn lại sau khi đổi mật khẩu thành công, đó có thể là cơ chế dùng một lần đang hoạt động đúng; lúc này cần cải thiện hướng dẫn quay về đăng nhập, không tăng thời hạn.

Người vận hành làm chủ chủ đề này khi có thể chỉ ra đúng chính sách đã cấp thời hạn cho từng email, giải thích được mốc token và mốc phiên, phân biệt hết hạn với tái sử dụng, và đưa người dùng trở lại luồng hợp lệ mà vẫn giữ nguyên các điều kiện bảo vệ danh tính.