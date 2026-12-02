# Kiểm thử đường thành công, đường thất bại và khôi phục

Một authentication flow không được kiểm chứng chỉ bằng việc một tài khoản nhập đúng mật khẩu rồi vào được ứng dụng. Flow còn phải từ chối đúng khi thiếu bằng chứng, xử lý an toàn khi người dùng bỏ dở và cho phép khôi phục theo một đường đã được thiết kế rõ ràng.

Trong Keycloak, kết quả phụ thuộc cây flow, requirement, trạng thái credential, phiên SSO, required action, giao thức và cách ứng dụng xử lý callback. Bởi vậy, một bộ kiểm thử có ích phải kiểm tra **đường đi và điều kiện bảo mật**, không chỉ chụp ảnh màn hình cuối cùng.

Bài học trình bày phương pháp xây kịch bản cho đường thành công, đường thất bại và đường khôi phục trong nền tảng danh tính tập trung. Các ví dụ không phụ thuộc ngôn ngữ lập trình hoặc framework ứng dụng.

## 1. Viết kết quả mong đợi trước khi chạy thử

Kết quả mong đợi là tiêu chí giúp phân biệt cấu hình đúng với hành vi tình cờ. Với mỗi kịch bản, cần trả lời:

- Người dùng nào được xác thực, trong realm nào và cho client nào?
- Những bằng chứng nào bắt buộc phải được cung cấp?
- Có được dùng SSO hiện hữu hoặc một phương thức thay thế không?
- Người thiếu credential được đăng ký mới, được khôi phục hay phải bị từ chối?
- Required action nào phải hoàn tất trước khi tiếp tục?
- Khi có lỗi, trạng thái nào được giữ, được hủy hoặc được tạo lại?

Ví dụ chính sách dùng cho môi trường thử nghiệm:

```text
Client nhạy cảm chấp nhận phiên đáp ứng yêu cầu đã xác định.
Nếu phải xác thực tương tác, người dùng cần mật khẩu và yếu tố thứ hai.
OTP và recovery code là các phương thức thứ hai được cho phép.
Người chỉ có mật khẩu không được đi thẳng vào client nhạy cảm.
Khôi phục phải dùng đường đã được cấp và kiểm soát.
```

Đây là chính sách mẫu, không phải mô tả mặc định của Keycloak. Nhóm triển khai phải xác định cơ chế thực hiện từng điều trước khi dùng nó làm tiêu chí kiểm thử.

### Ba loại kết quả cần ghi riêng

| Kết quả | Ý nghĩa |
|---|---|
| Thành công hợp lệ | Đúng danh tính, đúng client, đủ điều kiện và kết quả giao thức được kiểm tra |
| Từ chối hoặc chưa hoàn tất hợp lệ | Không tạo kết quả đăng nhập mới ngoài ý định khi còn thiếu điều kiện |
| Khôi phục hợp lệ | Có đường tiếp tục hoặc bắt đầu lại an toàn, vẫn đáp ứng chính sách |

Một màn hình lỗi không tự là thất bại của hệ thống: nếu người dùng nhập sai OTP và chưa được đăng nhập, đó có thể là kết quả đúng. Ngược lại, một màn hình thành công không tự là PASS nếu người dùng đã đi vào bằng đường thiếu yếu tố bắt buộc.

## 2. Dựng lại cây flow đang được kiểm thử

Trước khi viết ca thử, ghi lại flow thực tế được chọn và các phạm vi cha/con. Ví dụ khái niệm:

```text
Browser Test
├── SSO path                         ALTERNATIVE
└── Interactive path                 ALTERNATIVE
    ├── Password                     REQUIRED
    └── Second factor                REQUIRED
        ├── OTP                      ALTERNATIVE
        └── Recovery code            ALTERNATIVE
```

Các nhãn trong cây mô tả trách nhiệm của nhánh; khi triển khai cần ánh xạ sang authenticator, credential và cấu hình thật. Cây còn phải đi cùng yêu cầu về mức bảo đảm của SSO và cách xử lý người thiếu yếu tố.

Từ cây, có thể suy những nhóm ca thử ban đầu:

- Đường SSO có đáp ứng và không đáp ứng yêu cầu.
- Đường mật khẩu rồi OTP thành công.
- Đường mật khẩu rồi recovery code thành công.
- Thất bại ở mật khẩu, trước khi đủ điều kiện đến yếu tố thứ hai.
- Thất bại, thiếu credential hoặc hủy ở yếu tố thứ hai.
- Bỏ dở rồi quay lại ở từng giai đoạn.

Không dùng sơ đồ ý định để thay cho kiểm tra cấu hình. Ví dụ, đặt OTP Form Required không tự chứng minh người chưa có OTP luôn bị từ chối; Keycloak có thể đưa người dùng vào thiết lập credential trong những cấu hình tương ứng. Tài liệu khuyến nghị thử cả trường hợp loại bỏ các credential khỏi tài khoản. [Lưu ý kiểm thử authentication flow Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html).

## 3. Chuẩn bị dữ liệu thử theo trạng thái tài khoản

Nếu mọi ca thử dùng một tài khoản có đầy đủ credential, nhiều lỗ hổng trong nhánh điều kiện sẽ không xuất hiện. Nên có các tài khoản hoặc bộ fixture phân biệt được:

| Fixture | Trạng thái tiêu biểu | Mục đích |
|---|---|---|
| U1 | Có mật khẩu và OTP hợp lệ | Đường MFA thông thường |
| U2 | Có mật khẩu và recovery code đã cấp | Đường dự phòng được cho phép |
| U3 | Có mật khẩu, chưa có yếu tố thứ hai | Kiểm tra thiếu credential và chính sách đăng ký |
| U4 | Tài khoản bị vô hiệu hóa hoặc khóa theo ca thử | Kiểm tra từ chối đúng |
| U5 | Có required action chờ hoàn tất | Kiểm tra trạng thái sau xác thực ban đầu |
| U6 | Đăng nhập qua IdP bên ngoài | Kiểm tra đường broker nếu hệ thống sử dụng |
| Không tồn tại | Tên tài khoản chưa có | Kiểm tra lỗi và hạn chế lộ thông tin tài khoản |

Mỗi fixture cần có trạng thái được biết trước. Sau một ca dùng recovery code, đổi mật khẩu hoặc thêm OTP, tài khoản đã thay đổi. Không tái sử dụng nó cho ca tiếp theo mà vẫn giả định trạng thái ban đầu còn nguyên.

### Kiểm soát phiên trước lượt chạy

Cần phân biệt ít nhất:

- **Không có SSO**: kiểm tra xác thực tương tác thực sự.
- **Có SSO đáp ứng yêu cầu**: kiểm tra tái sử dụng phiên đúng chính sách.
- **Có SSO nhưng chưa đủ điều kiện**: kiểm tra yêu cầu bổ sung hoặc xác thực lại.

Hai tab cùng hồ sơ trình duyệt có thể chia sẻ cookie SSO. Muốn fixture độc lập, dùng ngữ cảnh được cách ly rõ ràng và xác nhận phiên thực tế. Đừng coi một tab mới tự động là trạng thái chưa đăng nhập.

Với IdP bên ngoài, việc xóa phiên ứng dụng không làm phiên IdP biến mất. Ghi lại trạng thái của cả hai phía khi kịch bản phụ thuộc vào việc có phải nhập lại thông tin xác thực hay không.

## 4. Xác định bằng chứng cho một lần đăng nhập thành công

Một ca thành công nên kiểm tra chuỗi kết quả:

```mermaid
flowchart LR
    P[Tiền điều kiện đúng] --> F[Đi qua các bước bắt buộc]
    F --> R[Hoàn tất required actions còn áp dụng]
    R --> O[Kết quả giao thức hợp lệ]
    O --> S[Phiên ứng dụng đúng danh tính]
    S --> A[Tài nguyên phù hợp truy cập được]
```

Có thể quan sát:

| Lớp | Bằng chứng cần xem |
|---|---|
| Flow Keycloak | Nhánh và bước có thực hiện theo yêu cầu không? |
| Credential | Đúng loại bằng chứng được dùng, có phải credential đã được cấp trước không? |
| Tài khoản | Required action và dữ liệu liên quan được xử lý đúng không? |
| OIDC hoặc SAML | Client xác minh kết quả theo giao thức không? |
| Phiên ứng dụng | Phiên mới có đúng issuer và subject dự kiến không? |
| Truy cập | Tài nguyên đích hoạt động và quyền ngoài phạm vi vẫn bị từ chối không? |

Không dùng một claim riêng lẻ như một nhãn MFA tự suy ra nếu hệ thống chưa cấu hình và kiểm tra ý nghĩa của nó. Nếu sản phẩm dựa vào mức xác thực, cần xác minh giá trị được phát hành thực sự tương ứng với đường đi và yêu cầu đã thống nhất.

Đối với OIDC, không chỉ kiểm tra trang callback đã mở. Client còn phải hoàn tất xử lý giao thức bằng thư viện phù hợp trước khi sử dụng kết quả hoặc thiết lập phiên.

## 5. Kiểm thử các đường thành công

### Thành công khi không có SSO

Với U1, bắt đầu từ một ngữ cảnh chưa đăng nhập. Kiểm tra mật khẩu và OTP được yêu cầu đúng thứ tự, không có nhánh nào kết thúc sớm chỉ vì một bước Alternative được đặt sai cấp.

Sau khi hoàn tất, kiểm tra danh tính ứng dụng và một tài nguyên được bảo vệ. Ghi định danh phiên thử nghiệm hoặc dữ liệu tương quan đã làm sạch để phân biệt phiên mới với phiên còn lại từ lượt trước.

### Thành công nhờ SSO

Tạo một phiên đã biết và gửi yêu cầu mới. Xác nhận việc không hỏi lại mật khẩu là điều chính sách cho phép, không phải bằng chứng mọi bước mới thêm vào flow đều đã được thực hiện.

Nếu ca thử nhằm kiểm tra form mới hoặc nhánh OTP, một lượt dùng lại SSO có thể không đi qua nhánh đó. Cần chạy lại bằng ngữ cảnh đúng thay vì kết luận từ một màn hình không xuất hiện.

### Thành công bằng phương thức thay thế

Với U2, chọn recovery code theo đường hỗ trợ. Kiểm tra yếu tố đầu tiên vẫn được thực hiện nếu chính sách mẫu yêu cầu, sau đó kiểm tra phương thức dự phòng đáp ứng nghĩa vụ yếu tố thứ hai.

Keycloak mô tả Recovery Authentication Code Form như một phương thức dự phòng cho yếu tố thứ hai, với các mã dùng một lần được cấp theo cơ chế của tính năng. Cần kiểm thử việc tiêu thụ mã và lần dùng lại theo phiên bản đang triển khai. [Recovery codes trong Keycloak](https://www.keycloak.org/docs/26.5.7/server_admin/index.html).

### Thành công sau required action

Với U5, kiểm tra người dùng chưa quay về client như một lần đăng nhập hoàn tất khi hành động bắt buộc còn đang chờ. Sau khi hoàn tất hành động, kiểm tra trạng thái tài khoản và kết quả quay về đúng.

Không đồng nhất “đã mở trang cấu hình OTP” với “đã hoàn tất cấu hình OTP”, hoặc “đã nhập đúng mật khẩu” với “mọi điều kiện đăng nhập đã hoàn tất”.

## 6. Kiểm thử đường thất bại theo từng điểm chặn

Với mỗi bước có vai trò bảo mật, tạo ít nhất một ca khiến bước đó không thành công và xem điều gì xảy ra sau đó.

| Điểm thử | Dữ liệu hoặc điều kiện | Điều cần chứng minh |
|---|---|---|
| Tên tài khoản | Không tồn tại | Không tạo phiên thành công và không lộ thông tin ngoài chính sách |
| Mật khẩu | Sai hoặc rỗng | Không vượt qua yếu tố đầu tiên |
| OTP | Sai hoặc hết thời gian chấp nhận | Không hoàn tất nhánh MFA |
| Recovery code | Sai, đã dùng hoặc không thuộc tài khoản | Không hoàn tất phương thức dự phòng |
| Credential | Không có loại cần thiết | Xử lý đăng ký, từ chối hay khôi phục đúng chính sách đã viết |
| Tài khoản | Disabled hoặc bị khóa | Không dùng nhánh khác để vượt trạng thái chặn |
| Condition | Giá trị đúng và sai | Kích hoạt hoặc bỏ nhóm đúng ý định, không coi skip là deny |
| Required action | Bỏ dở hoặc dữ liệu không hợp lệ | Không coi hành động là đã hoàn tất |
| IdP bên ngoài | Từ chối, lỗi hoặc hủy | Không coi redirect về là bằng chứng đăng nhập thành công |
| Callback | Không liên kết được giao dịch | Client không tạo phiên mới từ kết quả chưa được xác minh |

### Chứng minh “không đăng nhập” bằng hành vi

Một lỗi form có thể trả HTTP 200 để hiển thị lại trang. Vì vậy, dùng “HTTP khác 200” làm tiêu chí duy nhất sẽ sai.

Trong một ca bắt đầu không có phiên ứng dụng, có thể kiểm tra:

- Không xuất hiện phiên ứng dụng mới được công nhận là đăng nhập thành công.
- Không có kết quả giao thức hợp lệ bị sử dụng ngoài ý định.
- Yêu cầu mới đến tài nguyên được bảo vệ vẫn cần xác thực.
- Không có quyền hoặc mức xác thực được gán chỉ từ trạng thái trung gian.

Nếu ca thử bắt đầu với một phiên đã tồn tại, cần tách việc phiên cũ còn dùng được khỏi kết quả của yêu cầu xác thực mới bị thất bại. Một lỗi re-authentication không tự có nghĩa mọi phiên trước đó phải bị xóa, trừ khi chính sách đã quy định.

### Kiểm tra chống thử sai theo chính sách thực tế

Keycloak có cơ chế brute-force detection có thể khóa tạm thời hoặc theo chính sách được cấu hình. Thông báo bên ngoài có thể không tiết lộ trực tiếp trạng thái khóa, nên cần kết hợp quan sát hành vi và bằng chứng quản trị phù hợp. [Brute-force detection trong Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/threat/brute-force.adoc).

Dùng tài khoản lab dành riêng và ngưỡng đã biết để thử điều kiện này. Không để các ca nhập sai liên tiếp làm khóa tài khoản chung rồi khiến những ca sau bị lỗi mà không liên quan đến flow đang đánh giá.

## 7. Thử gián đoạn ở giữa flow

Không phải thất bại nào cũng là thông tin xác thực sai. Người dùng có thể bỏ tab, mạng có thể mất và ứng dụng có thể không nhận được phản hồi sau khi Keycloak đã xử lý.

| Thời điểm gián đoạn | Câu hỏi kiểm thử |
|---|---|
| Trước khi gửi mật khẩu | Có thể bắt đầu lại mà không dùng dữ liệu giao dịch cũ sai phạm vi không? |
| Sau mật khẩu, trước OTP | Trạng thái yếu tố đầu tiên được giữ trong phạm vi và thời hạn nào? |
| Khi đang gửi OTP | Retry có tạo tác động lặp hoặc kết quả mâu thuẫn không? |
| Giữa các required action | Hành động đã hoàn tất có còn được ghi nhận đúng không? |
| Sau Keycloak thành công, trước callback | Client có xử lý kết quả muộn hoặc bị mất đúng không? |
| Khi đổi authorization code | Có cách xử lý tình trạng chưa biết code đã được tiêu thụ hay chưa không? |
| Khi ứng dụng tạo phiên | Có tránh phiên một phần hoặc phiên không gắn đúng danh tính không? |

Một lần xác thực không nhất thiết là một giao dịch nguyên tử bao trùm mọi thay đổi tài khoản. Ví dụ, một credential có thể đã được đăng ký thành công trước khi người dùng bỏ dở một nghĩa vụ khác. Khi quay lại, bài kiểm thử cần kiểm tra trạng thái thực tế; không mặc định mọi tác động trước đó đã tự rollback.

Cũng không nên giữ mã form, URL hành động trung gian hoặc một authorization code cũ để thử lại vô hạn. Khi trạng thái đã hết hạn hoặc không còn liên kết được, dùng một yêu cầu mới theo cơ chế được hỗ trợ.

## 8. Khôi phục tiến trình và khôi phục tài khoản là hai bài toán

### Khôi phục tiến trình xác thực

Mục tiêu là giúp người dùng tiếp tục hoặc bắt đầu lại sau lỗi kỹ thuật, hết hạn, bỏ dở hoặc mất dữ liệu giao dịch. Điều quan trọng là không sử dụng kết quả cũ ngoài phạm vi bảo vệ.

Ví dụ:

```text
Trang OTP đã hết authentication session
        ↓
Thông báo trạng thái rõ ràng
        ↓
Tạo yêu cầu đăng nhập mới theo cơ chế được hỗ trợ
        ↓
Áp dụng lại điều kiện cần thiết
        ↓
Chỉ tạo phiên khi kết quả mới hợp lệ
```

Cần giới hạn retry tự động. Một client luôn chuyển sang login ngay khi gặp mọi lỗi có thể tạo vòng lặp thay vì khôi phục.

### Khôi phục quyền sử dụng tài khoản

Mục tiêu là xử lý người quên mật khẩu, mất thiết bị OTP, mất passkey hoặc không còn dùng được phương thức chính. Đây là đường truy cập có ý nghĩa bảo mật, không chỉ là trải nghiệm hỗ trợ.

Ví dụ các trường hợp cần kiểm thử:

- Recovery code hợp lệ được sử dụng theo chính sách và không tái sử dụng ngoài ý định.
- Liên kết đặt lại mật khẩu sai, hết hạn hoặc đã dùng không hoàn tất thay đổi trái phép.
- Người hủy khôi phục không có phiên mới ngoài ý định.
- Quy trình hỗ trợ của tổ chức yêu cầu bằng chứng phù hợp trước khi thay yếu tố.
- Sau khôi phục, credential cũ, phiên và thông tin xác thực liên quan được xử lý đúng phạm vi chính sách.

Không kết luận khôi phục an toàn chỉ vì cuối cùng người dùng vào được ứng dụng. Cần kiểm tra người khác không thể dùng chính đường ấy để bỏ qua các yêu cầu của đăng nhập bình thường.

## 9. Kiểm thử nhánh thay thế mà không tạo đường bypass

Một nhánh fallback có thể được thiết kế để tăng khả năng sử dụng, nhưng phải giữ đúng nghĩa vụ xác thực.

Xét ý định:

```text
Mật khẩu VÀ (OTP HOẶC recovery code)
```

Cần kiểm tra cả hai đường được phép:

```text
Mật khẩu đúng → OTP đúng → thành công
Mật khẩu đúng → recovery code đúng → thành công
```

Đồng thời cần kiểm tra những đường không được phép:

```text
Mật khẩu sai → chọn recovery code → không được vượt yếu tố đầu tiên
Mật khẩu đúng → bỏ qua mọi yếu tố thứ hai → không được thành công
Chưa có credential → nhóm conditional bị skip → không được trái chính sách
Khôi phục bị hủy → callback về ứng dụng → không được coi là hoàn tất
```

Các dòng là kỳ vọng của chính sách mẫu. Cấu hình cụ thể phải được đánh giá để biết nó có thực hiện đúng hay không.

Một lỗi cấu trúc thường gặp là đặt mật khẩu và OTP thành hai Alternative ngang cấp, khiến chúng không còn biểu diễn quan hệ AND. Một lỗi khác là dùng Condition - User Configured để kích hoạt MFA nhưng lại kỳ vọng người thiếu credential bị từ chối; condition sai có thể chỉ làm nhóm bị bỏ qua.

Vì vậy, ca thử quan trọng không chỉ là “OTP đúng”, mà còn là “không có OTP”, “đã xóa OTP”, “chỉ có recovery code”, “không có bất kỳ yếu tố nào” và “chọn phương thức khác sau một challenge”.

## 10. Bao phủ nhiều tab, phiên cũ và cạnh tranh

Các lỗi trạng thái thường chỉ xuất hiện khi thứ tự thay đổi:

| Kịch bản | Thuộc tính cần giữ |
|---|---|
| Hai tab bắt đầu login | Mỗi callback dùng đúng giao dịch của nó |
| Một tab hoàn tất, tab kia còn chờ | SSO hoặc step-up được xử lý theo yêu cầu riêng |
| Callback được tải lại | Không tạo kết quả lặp ngoài ý định |
| Tab logout khi tab khác còn login | Kết quả cũ không tự khôi phục phiên trái chính sách |
| Người dùng bắt đầu chuyển tài khoản | Callback muộn không tự đổi lại danh tính |
| Hai instance xử lý callback cùng lúc | Không có hai lượt hoàn tất cạnh tranh sai trạng thái |
| Credential bị thay đổi giữa các bước | Bước tiếp theo không dựa vào giả định đã lỗi thời |

Không cần chạy mọi tổ hợp trong mỗi thay đổi nhỏ. Ưu tiên các ca liên quan đường vừa sửa và giữ một nhóm hồi quy có ý nghĩa cho các bất biến chính.

Ví dụ, sửa cách lưu state ở client cần kiểm tra nhiều tab và callback lặp. Sửa điều kiện MFA cần kiểm tra các nhóm credential khác nhau. Sửa flow khôi phục cần kiểm tra liên kết hết hạn, dùng lại và ảnh hưởng đến phiên theo chính sách.

## 11. Viết kịch bản kiểm thử có thể tái lập

Một ca thử tốt cần có tiền điều kiện, hành động, kết quả và cách làm sạch dữ liệu. Có thể mô tả bằng dạng Given/When/Then:

```gherkin
Scenario: Không hoàn tất đăng nhập khi OTP bắt buộc bị sai
  Given người dùng U1 có mật khẩu và OTP đã được cấp
  And ngữ cảnh trình duyệt chưa có phiên SSO đáp ứng yêu cầu
  And client nhạy cảm dùng flow và chính sách đang được kiểm thử
  When người dùng gửi mật khẩu đúng
  And gửi một mã OTP không được chấp nhận
  Then lượt xác thực chưa được coi là hoàn tất
  And ứng dụng không tạo phiên đăng nhập mới từ kết quả chưa hợp lệ
  And tài nguyên được bảo vệ vẫn chưa truy cập được bằng lượt này
```

Một ca khôi phục:

```gherkin
Scenario: Khôi phục bằng phương thức dự phòng đã được cấp
  Given người dùng U2 có mật khẩu và recovery code hợp lệ
  And chính sách cho phép recovery code làm yếu tố thứ hai
  When người dùng hoàn tất mật khẩu
  And chọn phương thức dự phòng và gửi mã phù hợp
  Then đăng nhập hoàn tất theo kết quả giao thức hợp lệ
  And tài khoản được nhận diện đúng issuer và subject
  And mã được tiêu thụ theo chính sách của tính năng
  And lần thử lại cùng mã không tạo thêm quyền ngoài ý định
```

Đây là đặc tả hành vi, không phải bộ test đã chạy. Khi tự động hóa, dùng công cụ phù hợp với tầng cần chứng minh:

- Kiểm tra cấu hình để phát hiện requirement, binding hoặc nhánh bị thay đổi ngoài ý định.
- Kiểm thử trình duyệt cho form, điều hướng, SSO và required action.
- Kiểm tra giao thức và backend để chứng minh client không dùng kết quả chưa hợp lệ.
- Kiểm tra truy cập để xác nhận phiên và quyền ở tài nguyên thực tế.

Đừng chỉ thêm test khẳng định tên execution tồn tại trong export. Nó không chứng minh execution nằm đúng cấp, đúng thứ tự hoặc thật sự được đi qua trong lượt đăng nhập.

## 12. Thu bằng chứng và phân loại lỗi

Mỗi lượt chạy nên ghi:

| Dữ liệu | Mục đích |
|---|---|
| Phiên bản Keycloak, ứng dụng và flow | Tái lập cấu hình |
| Realm/client và loại yêu cầu | Xác định đường xác thực |
| Fixture credential, required action và SSO ban đầu | Giải thích nhánh được chọn |
| Mã tương quan đã bảo vệ | Kết nối log các thành phần |
| Bước cuối đạt yêu cầu và bước lỗi | Khoanh phạm vi điều tra |
| Kết quả giao thức, phiên ứng dụng và yêu cầu tài nguyên | Chứng minh kết luận đầu cuối |
| Tác động tài khoản sau ca thử | Khôi phục fixture và phát hiện tác dụng một phần |

Không ghi mật khẩu, secret OTP, mã khôi phục, cookie, authorization code hoặc token thô vào báo cáo. Dùng dữ liệu tổng hợp hoặc định danh thử nghiệm đã làm sạch.

Khi có lỗi, phân loại theo nơi xảy ra:

```text
Cấu hình flow
  → requirement, thứ tự, cha/con, binding

Trạng thái danh tính
  → credential, role/attribute, khóa, required action

Giao dịch xác thực
  → timeout, callback, state/nonce/PKCE, nhiều tab

Hạ tầng và tích hợp
  → IdP, email, proxy, mạng, đồng bộ trạng thái

Phiên và tài nguyên ứng dụng
  → tạo phiên, cache, xác minh token, quyết định truy cập
```

Không sửa bằng cách tắt một bước bảo mật chỉ vì lỗi xuất hiện tại màn hình đó. Cần xác định lỗi là chính sách đang từ chối đúng, cấu hình sai hay tích hợp làm mất trạng thái.

## 13. Tiêu chí hoàn tất một vòng kiểm thử flow

Một thay đổi flow có thể coi là được kiểm chứng trong phạm vi đã chọn khi:

- Những đường được phép hoàn tất đúng danh tính và đủ điều kiện.
- Những đường thiếu bằng chứng không tạo kết quả đăng nhập mới ngoài ý định.
- Các nhánh conditional và alternative có ca đối chứng cả khi được chọn và không được chọn.
- Tài khoản thiếu credential và có required action được xử lý đúng chính sách.
- Đường khôi phục duy trì yêu cầu bảo mật đã xác định.
- Lỗi kỹ thuật, timeout và callback lặp có kết quả an toàn, giải thích được.
- Fixture và tác động tài khoản được ghi nhận đủ để tái lập.

Kết quả cần nêu rõ phần chưa thử, chẳng hạn chưa có môi trường IdP, chưa kiểm tra nhiều instance hoặc chưa chạy trên một chính sách trình duyệt nhất định. Một báo cáo có phạm vi cụ thể hữu ích hơn nhãn “đã test login” không có bằng chứng.

Kiểm thử authentication flow là kiểm chứng rằng mọi đường tới kết quả đăng nhập đều giữ đúng các nghĩa vụ bảo mật, còn các đường lỗi và khôi phục không vô tình tạo một lối đi dễ hơn. Đường thành công cho thấy hệ thống dùng được; đường thất bại và khôi phục cho thấy ranh giới bảo vệ vẫn được giữ khi điều kiện không còn lý tưởng.