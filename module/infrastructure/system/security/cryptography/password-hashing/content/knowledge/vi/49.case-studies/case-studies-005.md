# Case study: Reset mật khẩu an toàn

## Bối cảnh

Công ty giả định Sao Mai vận hành một cổng nhân sự cho khoảng 28.000 nhân viên. Người dùng đăng nhập bằng email công ty và mật khẩu. Dịch vụ xác thực lưu password hash trong cơ sở dữ liệu riêng; mật khẩu mới được hash bằng Argon2id với tham số đã benchmark trên hạ tầng sản xuất. Mỗi bản ghi có salt riêng và định dạng hash lưu đủ thông tin cần thiết để thư viện xác minh.

Đội hỗ trợ nhận nhiều yêu cầu “Tôi quên mật khẩu” sau kỳ nghỉ dài. Quy trình cũ yêu cầu nhân viên gọi điện, cung cấp mã nhân viên và trả lời câu hỏi bảo mật. Nhân viên hỗ trợ sau đó đặt một mật khẩu tạm thời rồi đọc qua điện thoại. Cách làm này tạo thêm công việc, dễ xảy ra lỗi nhập liệu và có nguy cơ để lộ mật khẩu tạm thời cho người không phải chủ tài khoản.

Nhóm sản phẩm muốn chuyển sang luồng tự phục vụ qua email. Đội bảo mật đồng ý với mục tiêu giảm thời gian khôi phục, nhưng yêu cầu quy trình mới phải chống dò tài khoản, chống lạm dụng gửi email, bảo vệ token reset và bảo đảm mật khẩu mới được lưu bằng password hashing đúng chuẩn.

Đây là tình huống giả lập dùng để học cách thiết kế và vận hành. Tên công ty, số lượng tài khoản và các mốc triển khai không mô tả một hệ thống thực tế.

## Vấn đề cần giải quyết

Trong buổi đánh giá ban đầu, nhóm phát hiện bốn điểm yếu của quy trình cũ và bản thiết kế mới:

1. Màn hình quên mật khẩu dự kiến trả về “Email không tồn tại” nếu không tìm thấy tài khoản. Kẻ tấn công có thể dùng phản hồi này để thu thập danh sách nhân viên.
2. Bản thiết kế ban đầu tạo token bằng cách ghép mã nhân viên với thời điểm yêu cầu. Giá trị này có thể đoán được và không đủ entropy.
3. Nhóm đề xuất lưu token nguyên bản trong cơ sở dữ liệu để tiện tra cứu. Nếu bảng token bị đọc trái phép, kẻ tấn công có thể sử dụng liên kết reset còn hiệu lực.
4. Để tiết kiệm thời gian phát triển, một nhánh code thử nghiệm cập nhật mật khẩu bằng SHA-256 trực tiếp. Cách này không phù hợp để lưu mật khẩu do con người chọn, vì SHA-256 quá nhanh và không có chi phí password hashing được điều chỉnh.

Mục tiêu thiết kế là cho phép nhân viên tự đặt mật khẩu mới qua kênh khôi phục đã xác minh, đồng thời bảo vệ tài khoản ngay cả khi có người dò định danh, gửi nhiều yêu cầu hoặc lấy được bản sao dữ liệu token.

## Phân tích mối đe dọa

Nhóm lập mô hình các hành vi có thể xảy ra trước khi chọn giải pháp:

| Tác nhân hoặc sự cố | Mục tiêu của họ | Rủi ro cần xử lý |
|---|---|---|
| Kẻ dò tài khoản | Xác định email nào thuộc nhân viên | Lộ danh sách nhân sự qua thông báo hoặc thời gian phản hồi |
| Bot gửi yêu cầu hàng loạt | Làm ngập hộp thư hoặc hàng đợi email | Từ chối dịch vụ, tăng chi phí và làm nhân viên bỏ qua email thật |
| Người lấy được token | Đổi mật khẩu của người khác | Chiếm tài khoản trong thời gian token còn hiệu lực |
| Người có quyền đọc cơ sở dữ liệu | Tìm token còn hiệu lực hoặc hash mật khẩu | Sử dụng token nếu lưu bản rõ; dò đoán ngoại tuyến nếu lấy được password hash |
| Trình quét email | Tự động mở liên kết để kiểm tra an toàn | Tiêu thụ token trước khi nhân viên thực sự mở liên kết |
| Người dùng hợp lệ | Khôi phục quyền truy cập nhanh | Bị mắc kẹt vì thông báo mơ hồ, liên kết hết hạn hoặc hướng dẫn khó hiểu |
| Kẻ chiếm quyền email | Đọc email reset | Có thể đặt lại mật khẩu nếu email là kênh khôi phục duy nhất |

Email đã xác minh là một kênh khôi phục phổ biến, nhưng quyền kiểm soát hộp thư không phải bằng chứng tuyệt đối rằng người yêu cầu là chủ tài khoản. Vì vậy, tài khoản đặc quyền hoặc tài khoản có dấu hiệu rủi ro cao có thể cần xác minh bổ sung, chẳng hạn MFA hiện có hoặc quy trình hỗ trợ có kiểm soát.

## Thiết kế được lựa chọn

Nhóm thống nhất các quyết định sau:

- Chỉ gửi liên kết đến địa chỉ email công ty đã xác minh và đang gắn với tài khoản.
- Trả cùng thông báo và cấu trúc phản hồi cho định danh có tài khoản và không có tài khoản.
- Sinh token bằng CSPRNG với 32 byte ngẫu nhiên. Token chỉ có mục đích reset mật khẩu, có thời hạn ngắn và chỉ được dùng một lần.
- Lưu digest SHA-256 của token trong cơ sở dữ liệu. Token ngẫu nhiên có entropy cao nên hàm băm nhanh phù hợp để tra cứu digest; mật khẩu người dùng vẫn phải dùng password hashing chậm như Argon2id.
- Không tiêu thụ token khi trình duyệt chỉ mở trang bằng GET. Token chỉ được tiêu thụ khi người dùng gửi biểu mẫu POST hoàn tất reset và máy chủ xác minh token.
- Tạo password hash mới bằng thư viện Argon2id đã được phê duyệt, với salt mới. Không dùng SHA-256 trực tiếp cho mật khẩu.
- Trong cùng transaction, đánh dấu token đã dùng, cập nhật hash và thu hồi các token reset khác của tài khoản. Chỉ một yêu cầu đồng thời được phép thành công.
- Thu hồi session và refresh token theo chính sách, giữ nguyên MFA đã đăng ký và gửi thông báo bảo mật sau khi thay đổi thành công.
- Không khóa tài khoản chỉ vì có nhiều yêu cầu reset; giới hạn gửi theo nhiều chiều để tránh biến tính năng reset thành công cụ từ chối dịch vụ.

### Kiến trúc luồng

~~~mermaid
flowchart TD
    A[Nhân viên nhập email] --> B[API reset request]
    B --> C[Chuẩn hóa định danh và rate limit]
    C --> D{Tài khoản tồn tại và email đã xác minh?}
    D -->|Có| E[Sinh token ngẫu nhiên]
    E --> F[Lưu digest và thời hạn]
    F --> G[Gửi email qua hàng đợi]
    D -->|Không| H[Không tạo token]
    G --> I[Phản hồi chung]
    H --> I
    I --> J[Nhân viên mở trang reset]
    J --> K[Nhập mật khẩu mới và gửi POST]
    K --> L[Kiểm tra token và chính sách mật khẩu]
    L --> M[Transaction: tiêu thụ token và cập nhật hash]
    M --> N[Thu hồi phiên và token khác]
    N --> O[Thông báo đổi mật khẩu thành công]
~~~

Việc gửi email được đưa vào hàng đợi để API trả lời nhất quán và tránh phụ thuộc trực tiếp vào độ trễ của nhà cung cấp email. Hàng đợi chỉ chứa dữ liệu cần thiết để gửi thư; token nguyên bản phải được bảo vệ như bí mật và không được xuất hiện trong log hoặc hệ thống phân tích.

## Mô hình dữ liệu

Bảng tài khoản hiện có các trường liên quan:

| Trường | Ý nghĩa |
|---|---|
| `account_id` | Định danh nội bộ của tài khoản |
| `verified_email` | Địa chỉ khôi phục đã xác minh |
| `password_hash` | Hash Argon2id và metadata theo định dạng của thư viện |
| `credential_version` | Phiên bản credential, dùng để kiểm soát cập nhật đồng thời nếu hệ thống áp dụng |
| `mfa_state` | Trạng thái phương thức MFA đã đăng ký |
| `account_state` | Trạng thái hoạt động của tài khoản |

Bảng token reset được thiết kế như sau:

| Trường | Ý nghĩa |
|---|---|
| `token_id` | Định danh bản ghi token |
| `account_id` | Tài khoản được phép đặt lại |
| `purpose` | Mục đích, luôn là `password_reset` cho luồng này |
| `token_digest` | SHA-256 của token ngẫu nhiên |
| `created_at` | Thời điểm tạo |
| `expires_at` | Thời điểm hết hạn |
| `consumed_at` | Thời điểm sử dụng; null khi chưa dùng |
| `revoked_at` | Thời điểm thu hồi trước hạn nếu có |

Không lưu token nguyên bản. Bản ghi token phải có chỉ mục phù hợp để tra cứu digest và dọn dữ liệu hết hạn. Truy vấn xác minh luôn ràng buộc token với đúng tài khoản, mục đích, thời hạn và trạng thái chưa sử dụng.

## Triển khai từng bước

### Bước 1: Tiếp nhận yêu cầu

Nhân viên mở trang đăng nhập, chọn **Quên mật khẩu?** và nhập email. Giao diện kiểm tra định dạng cơ bản rồi gửi yêu cầu đến API.

API chuẩn hóa email theo quy tắc nhất quán với quy trình đăng ký. Không tự ý chuyển chữ hoa thành chữ thường hoặc bỏ dấu chấm/plus tag theo quy tắc của nhà cung cấp email nếu chính sách định danh của hệ thống không quy định như vậy.

API áp dụng giới hạn theo định danh đã chuẩn hóa, IP, thiết bị hoặc tín hiệu rủi ro và tổng lưu lượng. Khi vượt ngưỡng, hệ thống vẫn trả thông báo chung nhưng không tiếp tục tạo email mới. Không khóa tài khoản vì kẻ tấn công có thể cố ý gửi yêu cầu để ngăn chủ tài khoản đăng nhập.

Phản hồi giao diện:

> Nếu địa chỉ này khớp với tài khoản, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu. Hãy kiểm tra hộp thư và thư mục thư rác. Bạn có thể yêu cầu liên kết mới nếu liên kết hiện tại hết hạn.

Thông báo này không xác nhận email có tồn tại. API nên trả cùng mã trạng thái, cấu trúc và cách xử lý đối với tài khoản có hoặc không có trong hệ thống. Các công việc gửi email chạy bất đồng bộ để hạn chế khác biệt thời gian phản hồi.

### Bước 2: Tạo và lưu token

Khi tài khoản tồn tại, đang hoạt động theo chính sách và email khôi phục đã xác minh, dịch vụ tạo token bằng bộ sinh ngẫu nhiên mật mã. Ví dụ pseudocode:

~~~text
raw_token = CSPRNG(32 bytes)
token_for_email = BASE64URL_ENCODE(raw_token)
token_digest = SHA256(raw_token)

database.insert({
    account_id: account.id,
    purpose: "password_reset",
    token_digest: token_digest,
    created_at: now,
    expires_at: now + configured_short_lifetime,
    consumed_at: null,
    revoked_at: null
})

enqueue_email(
    recipient = account.verified_email,
    reset_link = official_reset_url(token_for_email)
)
~~~

32 byte ngẫu nhiên tương đương 256 bit entropy. Đây là token có thể đoán ngẫu nhiên gần như không khả thi khi được sinh đúng cách. Thời hạn cụ thể cần dựa trên rủi ro, khả năng giao thư và trải nghiệm người dùng; ví dụ có thể thử nghiệm 20 phút rồi đo tỷ lệ hoàn tất và tỷ lệ hết hạn để điều chỉnh.

SHA-256 được dùng để lưu digest của token vì token được sinh ngẫu nhiên với entropy cao. Không áp dụng cùng lựa chọn này cho mật khẩu do con người đặt, vì mật khẩu thường có entropy thấp hơn nhiều và cần thuật toán password hashing có chi phí tính toán phù hợp.

Khi phát hành token mới, dịch vụ thu hồi các token reset cũ của cùng tài khoản theo chính sách để giảm số liên kết còn hiệu lực. Việc tạo token và thu hồi token cũ cần được xử lý nhất quán để tránh hai yêu cầu đồng thời cùng tạo nhiều token hợp lệ ngoài dự kiến.

### Bước 3: Gửi email và bảo vệ liên kết

Email chỉ gửi đến địa chỉ khôi phục đã xác minh. Nội dung nêu rõ người dùng vừa yêu cầu reset, liên kết có thời hạn, cách yêu cầu liên kết mới và cách báo cáo nếu họ không thực hiện yêu cầu. Email không chứa mật khẩu tạm thời hoặc password hash.

Liên kết phải dùng HTTPS và hostname chính thức lấy từ cấu hình đáng tin cậy. Không tạo URL bằng cách ghép header `Host` do client gửi lên. Nếu thiết kế dùng token trong URL, cần:

- Che đường dẫn hoặc query string chứa token khỏi access log, log proxy, APM, công cụ theo dõi lỗi và phân tích.
- Đặt `Referrer-Policy: no-referrer` và chính sách CSP phù hợp.
- Không tải script, pixel theo dõi hoặc tài nguyên bên thứ ba trên trang reset.
- Không chuyển tiếp token qua redirect đến domain ngoài danh sách cho phép.
- Loại bỏ token khỏi thanh địa chỉ sau khi trang nhận được token và trước khi tải nội dung không cần thiết.

Một phương án là đặt token trong URL fragment, để trình duyệt đọc rồi gửi token trong POST body; fragment không được gửi trong HTTP request thông thường. Dù chọn cách nào, token vẫn phải được bảo vệ trong bộ nhớ trình duyệt và không được ghi vào log.

### Bước 4: Mở trang reset

Khi nhân viên bấm liên kết, trang hiển thị biểu mẫu đặt mật khẩu mới. Một số cổng bảo vệ email có thể tự động mở liên kết bằng GET để quét. Vì vậy, GET chỉ tải trang và có thể kiểm tra sơ bộ; nó không được tiêu thụ token hoặc thay đổi mật khẩu.

Giao diện cần:

- Giải thích yêu cầu mật khẩu trước khi gửi biểu mẫu.
- Cho phép hiển thị/ẩn mật khẩu, dán mật khẩu và dùng trình quản lý mật khẩu.
- Hỗ trợ bàn phím, trình đọc màn hình và thông báo lỗi bằng văn bản.
- Không yêu cầu người dùng nhập mật khẩu hiện tại vì họ đang ở quy trình khôi phục.
- Hướng dẫn rõ khi liên kết hết hạn hoặc đã được sử dụng: quay lại trang đăng nhập và yêu cầu liên kết mới.

Nếu token được gửi qua fragment, ứng dụng phía trình duyệt đọc giá trị rồi xóa fragment khỏi thanh địa chỉ bằng cơ chế lịch sử của trình duyệt. Sau đó gửi token trong body của POST đến API reset.

### Bước 5: Xác minh token và mật khẩu mới

API kiểm tra CSRF và giới hạn tốc độ cho endpoint reset. Nó tính digest của token được gửi lên rồi tìm bản ghi tương ứng. Bản ghi chỉ hợp lệ nếu:

- Digest khớp.
- Mục đích đúng là `password_reset`.
- Token chưa hết hạn.
- Token chưa được tiêu thụ hoặc thu hồi.
- Tài khoản vẫn ở trạng thái cho phép khôi phục theo chính sách.

Sau đó, API kiểm tra mật khẩu mới. Hệ thống cho phép mật khẩu dài, hỗ trợ trình quản lý mật khẩu, không cắt ngắn âm thầm và kiểm tra mật khẩu phổ biến hoặc đã bị lộ theo chính sách. Không bắt buộc các quy tắc thành phần máy móc nếu chúng làm giảm khả năng người dùng chọn mật khẩu mạnh.

Mật khẩu mới được đưa vào thư viện password hashing đã phê duyệt. Thư viện sinh salt mới và tạo hash Argon2id theo tham số được benchmark. Chuỗi hash đầy đủ cùng metadata được lưu vào bản ghi tài khoản. Không dùng digest token, salt cũ hoặc token reset làm salt cho mật khẩu.

### Bước 6: Tiêu thụ token và cập nhật tài khoản nguyên tử

Việc kiểm tra token, đánh dấu token đã dùng và thay thế password hash phải được thiết kế để tránh hai request cùng thành công. Pseudocode:

~~~text
submitted_digest = SHA256(submitted_token)
token = find_token_by_digest(submitted_digest)

if token is missing
   or token.purpose != "password_reset"
   or token.expires_at <= now
   or token.consumed_at is not null
   or token.revoked_at is not null:
    reject_reset()

validate_new_password_policy(submitted_password)
new_hash = ARGON2ID_HASH(submitted_password, approved_parameters)

begin transaction

consumed = update token
    set consumed_at = now
    where token_digest = submitted_digest
      and purpose = "password_reset"
      and expires_at > now
      and consumed_at is null
      and revoked_at is null

if consumed_rows != 1:
    rollback
    reject_reset()

replace account.password_hash with new_hash
increment account.credential_version
revoke other reset tokens for account
revoke sessions and refresh tokens according to policy

commit
~~~

Trong hệ thống thực, cần kiểm tra số hàng được cập nhật và bảo đảm transaction rollback nếu bất kỳ bước bắt buộc nào thất bại. Có thể dùng câu lệnh cập nhật có điều kiện thay cho khóa hàng, miễn là chỉ một request có thể chuyển token từ trạng thái chưa dùng sang đã dùng. Việc tạo hash có thể thực hiện trước transaction để giảm thời gian giữ khóa; nhưng token phải được kiểm tra lại và tiêu thụ nguyên tử bên trong transaction trước khi commit.

Nếu hai request gửi cùng token gần như đồng thời, một request tiêu thụ thành công; request còn lại thấy token đã dùng và bị từ chối. Không được cho phép request thứ hai ghi đè mật khẩu vừa được đặt bởi request đầu tiên.

### Bước 7: Hoàn tất và thông báo

Sau khi transaction commit:

- Thu hồi các session và refresh token theo chính sách của công ty. Nếu giữ phiên hiện tại, hành vi đó phải được xác định rõ và kiểm thử.
- Giữ nguyên MFA đã đăng ký. Reset mật khẩu không được tự động tắt MFA hoặc xóa thiết bị xác thực.
- Gửi email thông báo mật khẩu đã thay đổi đến kênh liên hệ đã xác minh. Email nêu cách liên hệ hỗ trợ nếu người dùng không thực hiện thao tác.
- Ghi sự kiện reset thành công với account ID nội bộ, thời điểm và kết quả thu hồi phiên; không ghi mật khẩu, token, digest hoặc hash.
- Hiển thị thông báo rõ ràng và hướng dẫn người dùng đăng nhập lại.

Nếu gửi email thông báo thất bại sau khi transaction đã commit, không rollback mật khẩu mới. Ghi nhận lỗi gửi thư và để hàng đợi thử lại theo cơ chế vận hành; tài khoản đã được cập nhật vẫn phải ở trạng thái nhất quán.

## Kết quả kiểm thử trước khi phát hành

Nhóm kiểm thử dùng tài khoản giả lập và môi trường staging. Các trường hợp quan trọng:

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Yêu cầu reset với email tồn tại và không tồn tại | Cùng thông báo, mã trạng thái và cấu trúc phản hồi |
| Email chưa được xác minh | Không gửi liên kết reset đến địa chỉ đó |
| Gửi nhiều yêu cầu từ một định danh hoặc IP | Rate limit được áp dụng; không khóa tài khoản làm người dùng hợp lệ mất quyền truy cập |
| Token được tạo | Có entropy cao, đúng mục đích, có thời hạn và chỉ digest được lưu |
| Token hết hạn, sai, đã dùng hoặc bị thu hồi | Từ chối an toàn và hướng dẫn yêu cầu liên kết mới |
| Trình quét email mở URL bằng GET | Không tiêu thụ token, không thay đổi mật khẩu |
| Hai POST cùng token đồng thời | Chỉ một request thành công |
| Mật khẩu mới không đạt chính sách | Từ chối và hiển thị hướng dẫn có thể hiểu được |
| Mật khẩu mới hợp lệ | Lưu Argon2id hash với salt mới; không lưu mật khẩu bản rõ |
| Reset thành công | Session và token cũ được thu hồi theo chính sách; MFA vẫn còn; email thông báo được xếp hàng |
| Log và APM | Không có token, password, hash hoặc URL nhạy cảm |
| Nhà cung cấp email tạm thời lỗi | API vẫn trả thông báo chung; hàng đợi thử lại và có giám sát |

Kiểm thử bảo mật bổ sung bao gồm CSRF, redirect ngoài domain, rò rỉ referrer, brute force token, replay token, truy cập chéo tài khoản, lỗi transaction và truy cập trái phép vào bảng token.

## Sự cố trong giai đoạn staging

Trong một lần kiểm thử, đội QA phát hiện trình quét email của môi trường thử nghiệm tự mở liên kết reset ngay sau khi email được gửi. Bản triển khai đầu tiên đã đánh dấu token là đã dùng khi nhận GET. Nhân viên thử nghiệm mở email sau đó và thấy liên kết báo hết hiệu lực.

Nhóm dừng rollout và xác định nguyên nhân: endpoint GET vừa hiển thị trang vừa tiêu thụ token. Đây là hành vi không phù hợp với môi trường email có cơ chế quét tự động.

Biện pháp khắc phục:

1. Tách GET hiển thị trang khỏi POST hoàn tất reset.
2. GET không thay đổi trạng thái token, không cập nhật hash và không thu hồi phiên.
3. POST xác minh token và tiêu thụ token trong transaction cùng cập nhật password hash.
4. Bổ sung kiểm thử tự động mô phỏng email scanner gửi GET nhiều lần trước khi người dùng thực hiện POST.
5. Kiểm tra lại log để bảo đảm token không xuất hiện trong access log hoặc hệ thống theo dõi.

Sau khi các kiểm thử đạt yêu cầu, nhóm tiếp tục rollout theo từng nhóm người dùng. Bài học quan trọng là liên kết reset có thể bị hệ thống trung gian mở tự động; trạng thái bảo mật chỉ nên thay đổi khi người dùng thực sự gửi yêu cầu hoàn tất có xác minh ở máy chủ.

## Kết quả rollout và vận hành

Nhóm triển khai theo ba giai đoạn:

| Giai đoạn | Phạm vi | Điều kiện mở rộng |
|---|---|---|
| Thử nghiệm nội bộ | Nhân viên QA và nhóm vận hành | Không có lỗi token, hash, session hoặc rò rỉ log |
| Rollout giới hạn | Một nhóm nhân viên tình nguyện | Tỷ lệ hoàn tất và độ trễ trong ngưỡng; không có dấu hiệu dò tài khoản |
| Rollout toàn công ty | Các tài khoản đủ điều kiện | Dashboard, cảnh báo, hỗ trợ và quy trình ứng phó đã sẵn sàng |

Nhóm theo dõi các chỉ số tổng hợp:

- Tỷ lệ yêu cầu reset dẫn đến hoàn tất.
- Thời gian từ yêu cầu đến khi đặt mật khẩu mới.
- Tỷ lệ token hết hạn trước khi sử dụng.
- Số yêu cầu bị giới hạn theo định danh, IP và tổng lưu lượng.
- Tỷ lệ lỗi gửi email và thời gian xử lý hàng đợi.
- Số lần reset cần bộ phận hỗ trợ can thiệp.
- Số sự kiện reset thành công và số session bị thu hồi.

Các chỉ số được tổng hợp theo thời gian và nhóm vận hành. Nhóm không thu thập mật khẩu, token hoặc hash để phân tích trải nghiệm. Khi số token hết hạn tăng, nhóm xem lại thời hạn, độ trễ email và nội dung hướng dẫn; khi yêu cầu bị giới hạn tăng đột biến, nhóm kiểm tra lạm dụng và điều chỉnh ngưỡng có kiểm soát.

## Bài học rút ra

Case study cho thấy reset mật khẩu là một luồng xác thực đầy đủ, có thể ảnh hưởng trực tiếp đến quyền kiểm soát tài khoản. Thiết kế tốt phải phối hợp trải nghiệm người dùng, bảo vệ token và password hashing:

- Thông báo chung giúp hạn chế dò tài khoản nhưng vẫn phải hướng dẫn người dùng cách kiểm tra email và yêu cầu liên kết mới.
- Token reset cần ngẫu nhiên, đủ entropy, gắn với đúng mục đích, có thời hạn và chỉ sử dụng một lần.
- Digest nhanh như SHA-256 có thể phù hợp để lưu token ngẫu nhiên có entropy cao; mật khẩu người dùng cần password hashing chuyên dụng như Argon2id với salt riêng.
- GET không nên tiêu thụ token vì email scanner có thể tự mở liên kết. POST phải xác minh và cập nhật trạng thái nguyên tử.
- Reset thành công cần xử lý session, refresh token, MFA và thông báo bảo mật theo chính sách.
- Log, hàng đợi, APM và công cụ phân tích đều có thể trở thành nơi rò rỉ token nếu không được kiểm soát.

## Câu hỏi thảo luận

1. Vì sao dùng SHA-256 để lưu digest của token reset có thể chấp nhận được, trong khi dùng SHA-256 trực tiếp để lưu mật khẩu là không an toàn?
2. Nếu hệ thống trả “Email không tồn tại” cho một định danh chưa đăng ký, kẻ tấn công có thể khai thác thông tin đó như thế nào?
3. Vì sao một request GET không nên đánh dấu token reset là đã dùng?
4. Nếu hai request reset cùng gửi một token gần như đồng thời, cần bảo đảm điều gì trong transaction?
5. Sau khi reset thành công, vì sao cần xem xét thu hồi session và refresh token nhưng vẫn giữ nguyên MFA đã đăng ký?
6. Nếu email reset bị gửi chậm và tỷ lệ token hết hạn tăng, nhóm vận hành nên xem xét những số liệu nào trước khi kéo dài thời hạn token?

Người học nên trả lời bằng cách liên hệ từng quyết định với một đường tấn công hoặc một trở ngại thực tế của người dùng, sau đó chỉ ra bằng chứng có thể dùng để xác minh giải pháp hoạt động đúng.
