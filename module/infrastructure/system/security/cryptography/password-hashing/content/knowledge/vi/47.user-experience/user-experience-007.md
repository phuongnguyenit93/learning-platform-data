# Reset dễ dùng nhưng an toàn

## Vì sao trải nghiệm đặt lại mật khẩu cần được thiết kế cẩn thận?

Người dùng quên mật khẩu là tình huống bình thường. Nếu quy trình khôi phục quá khó hiểu, họ có thể gửi yêu cầu nhiều lần, chọn mật khẩu yếu, nhờ bộ phận hỗ trợ bỏ qua bước xác minh hoặc tìm cách lách quy trình. Ngược lại, một luồng reset quá dễ dãi có thể cho phép kẻ tấn công chiếm tài khoản chỉ bằng cách biết địa chỉ email hoặc tên đăng nhập.

Trong hệ thống password hashing, đặt lại mật khẩu là một luồng thay đổi thông tin xác thực có đặc quyền cao. Khi người dùng đặt mật khẩu mới, máy chủ phải tạo password hash mới bằng thuật toán và tham số hiện hành, với salt mới được sinh ngẫu nhiên. Hệ thống không thể và không cần giải mã hash cũ để khôi phục mật khẩu cũ. Quy trình reset cũng phải chứng minh người yêu cầu có quyền kiểm soát một kênh khôi phục đã đăng ký, bảo vệ mã reset như một thông tin xác thực tạm thời và thông báo rõ kết quả cho chủ tài khoản.

Một trải nghiệm tốt giúp người dùng hoàn tất tác vụ bằng ít bước dễ hiểu, cung cấp hướng dẫn khi liên kết hết hạn và không tiết lộ thông tin về tài khoản. Các kiểm soát bảo mật cần diễn ra nhất quán ở máy chủ, kể cả khi giao diện bị bỏ qua hoặc lời gọi API được gửi trực tiếp.

## Luồng reset mật khẩu an toàn

Một luồng phổ biến qua email có thể được tổ chức như sau:

1. Tại màn hình đăng nhập, người dùng chọn **Quên mật khẩu?** và nhập địa chỉ email hoặc tên đăng nhập.
2. Máy chủ trả về cùng một thông báo cho mọi đầu vào hợp lệ về định dạng, dù tài khoản có tồn tại hay không. Ví dụ: “Nếu thông tin này khớp với tài khoản, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu.”
3. Nếu tài khoản tồn tại và yêu cầu vượt qua các kiểm soát chống lạm dụng, hệ thống tạo token ngẫu nhiên dùng một lần, lưu thông tin cần thiết và gửi liên kết đến địa chỉ khôi phục đã xác minh.
4. Người dùng mở liên kết, xem trang đặt lại mật khẩu và nhập mật khẩu mới. Trang giải thích rõ yêu cầu mật khẩu, cho phép hiển thị mật khẩu khi cần và hỗ trợ trình quản lý mật khẩu.
5. Khi người dùng gửi biểu mẫu, máy chủ xác minh token còn hiệu lực và chưa được sử dụng, kiểm tra chính sách mật khẩu, tạo hash mới rồi tiêu thụ token trong một thao tác có tính nguyên tử.
6. Hệ thống thu hồi các token reset còn hiệu lực và các phiên đăng nhập theo chính sách, sau đó gửi thông báo rằng mật khẩu đã được thay đổi.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant W as Giao diện
    participant A as Dịch vụ xác thực
    participant D as Cơ sở dữ liệu
    participant M as Dịch vụ email
    U->>W: Yêu cầu đặt lại mật khẩu
    W->>A: Gửi định danh tài khoản
    A->>D: Tìm tài khoản và áp dụng giới hạn
    A->>D: Tạo bản ghi token nếu phù hợp
    A->>M: Gửi liên kết reset
    A-->>W: Phản hồi chung
    U->>W: Mở liên kết và nhập mật khẩu mới
    W->>A: Gửi token và mật khẩu mới
    A->>D: Kiểm tra token, cập nhật hash và tiêu thụ token
    A->>D: Thu hồi phiên và token reset khác
    A-->>W: Xác nhận thay đổi
    A->>M: Gửi thông báo bảo mật
```

Trong luồng này, email chỉ mang một liên kết hoặc mã xác minh ngắn hạn. Không gửi mật khẩu hiện tại, mật khẩu mới hay một mật khẩu tạm thời có thể đăng nhập trực tiếp qua email.

## Bảo vệ token đặt lại mật khẩu

Token reset là một bearer credential: bất kỳ ai sở hữu token hợp lệ đều có thể thử đặt mật khẩu mới trong phạm vi mà token cho phép. Vì vậy, cần bảo vệ token như mật khẩu trong thời gian ngắn nó còn hiệu lực.

### Sinh token có entropy cao

Sinh token bằng bộ sinh số ngẫu nhiên mật mã của nền tảng (CSPRNG), không dùng timestamp, số tăng dần, UUID không phù hợp hoặc giá trị dự đoán được. Một lựa chọn phổ biến là 32 byte ngẫu nhiên, mã hóa bằng Base64 URL-safe để đưa vào liên kết. Với 256 bit ngẫu nhiên, việc đoán trúng token bằng thử ngẫu nhiên là không khả thi trong thực tế.

Token cần gắn với đúng tài khoản và đúng mục đích, chẳng hạn `password_reset`. Không tái sử dụng cùng một token cho xác minh email, đăng nhập hoặc thay đổi thông tin bảo mật. Nếu token được gửi qua mã OTP thay vì liên kết, cần chọn độ dài và thời hạn phù hợp, đồng thời giới hạn số lần thử vì mã OTP ngắn có không gian đoán nhỏ hơn token dài.

### Chỉ lưu giá trị băm của token

Khi tạo token, máy chủ gửi giá trị nguyên bản qua kênh khôi phục và lưu digest của token trong cơ sở dữ liệu. Vì token có entropy cao và được sinh ngẫu nhiên, có thể dùng hàm băm mật mã nhanh như SHA-256 để lưu digest. Điều này khác với mật khẩu do con người chọn: mật khẩu có entropy thấp nên cần password hashing chậm, có salt và chi phí tính toán phù hợp như Argon2id, scrypt, bcrypt hoặc PBKDF2.

Ví dụ minh họa bằng pseudocode:

```text
raw_token = CSPRNG(32 bytes)
token_for_url = BASE64URL_ENCODE(raw_token)
token_digest = SHA256(raw_token)

database.insert({
    account_id: account.id,
    purpose: "password_reset",
    token_digest: token_digest,
    created_at: now,
    expires_at: now + short_lifetime,
    consumed_at: null
})

send_email(account.verified_recovery_address, reset_link(token_for_url))
```

Pseudocode chỉ mô tả nguyên tắc. Khi triển khai, cần dùng thư viện mật mã được duy trì, mã hóa và so sánh dữ liệu theo API an toàn của nền tảng. Không ghi `raw_token`, liên kết đầy đủ hoặc digest vào log ứng dụng.

### Thời hạn ngắn và chỉ sử dụng một lần

Đặt thời hạn đủ để người dùng mở email và hoàn tất tác vụ, nhưng ngắn để giảm cửa sổ bị lạm dụng. Tùy mức độ rủi ro, một hệ thống có thể bắt đầu thử nghiệm với khoảng 15–30 phút rồi điều chỉnh dựa trên dữ liệu hoàn tất và nguy cơ. Đây là ví dụ cấu hình, không phải con số bắt buộc cho mọi sản phẩm.

Token phải bị từ chối nếu đã hết hạn, đã được sử dụng, bị thu hồi, không khớp tài khoản hoặc sai mục đích. Sau khi phát hành token mới, tổ chức có thể thu hồi token reset cũ của cùng tài khoản để tránh nhiều liên kết cùng có quyền thay đổi mật khẩu. Giao diện nên giải thích rõ cách yêu cầu liên kết mới khi token hết hạn.

Việc kiểm tra và tiêu thụ token phải an toàn khi có nhiều yêu cầu đồng thời. Chỉ một yêu cầu được phép thành công. Có thể thực hiện bằng transaction và cập nhật có điều kiện, ví dụ chỉ cập nhật bản ghi token khi `consumed_at IS NULL` và `expires_at > now`; nếu không có đúng một bản ghi được cập nhật thì từ chối thao tác. Việc cập nhật password hash và đánh dấu token đã dùng cần nằm trong cùng transaction để tránh trạng thái nửa hoàn tất.

### Hạn chế rò rỉ token qua trình duyệt và hệ thống phụ trợ

Liên kết reset thường chứa token trong URL, vì vậy cần hạn chế nơi token có thể bị ghi lại hoặc gửi tiếp:

- Chỉ sử dụng HTTPS và tên miền chính thức. Không xây dựng URL reset từ header `Host` tùy ý do yêu cầu gửi lên cung cấp.
- Không chuyển hướng đến URL do người dùng tùy ý nhập sau khi reset; nếu cần điều hướng, chỉ chấp nhận đích nằm trong danh sách cho phép.
- Che token khỏi access log, log phân tích, hệ thống theo dõi lỗi và công cụ hỗ trợ. Tránh ghi toàn bộ query string hoặc đường dẫn có chứa token.
- Đặt `Referrer-Policy: no-referrer`, tránh tải script, ảnh, font hoặc nội dung bên thứ ba trên trang reset, và không đưa token vào dữ liệu phân tích.
- Sau khi đọc token, có thể đổi URL trên thanh địa chỉ để loại bỏ giá trị nhạy cảm khỏi lịch sử thao tác tiếp theo; việc này không thay thế kiểm soát ở máy chủ.
- Không để trang GET tự tiêu thụ token hoặc đổi mật khẩu. Một số hệ thống bảo vệ email có thể tự mở liên kết để quét an toàn; GET chỉ nên hiển thị trang và xác minh sơ bộ. Chỉ xử lý thay đổi sau thao tác gửi biểu mẫu POST rõ ràng của người dùng.

## Ngăn dò tài khoản và lạm dụng yêu cầu reset

Kẻ tấn công có thể dùng màn hình quên mật khẩu để kiểm tra một địa chỉ email có đăng ký hay không, gửi hàng loạt email gây phiền nhiễu hoặc làm cạn tài nguyên xử lý. Giao diện và API cần hạn chế các khả năng này.

### Không tiết lộ tài khoản có tồn tại

Với địa chỉ hợp lệ về cú pháp, dùng cùng thông báo, mã trạng thái và cấu trúc phản hồi dù tài khoản có tồn tại hay không. Tránh thông báo như “Không tìm thấy email này” hoặc “Tài khoản đã bị khóa”. Những khác biệt nhỏ về thời gian phản hồi cũng có thể hỗ trợ dò tài khoản; cần tránh các nhánh xử lý dễ đoán và đo kiểm thời gian phản hồi trong môi trường thực tế.

Thông báo chung không có nghĩa là phải che giấu mọi lỗi. Nếu địa chỉ nhập sai định dạng, giao diện có thể hướng dẫn sửa trước khi gửi. Nếu hệ thống không gửi được email do lỗi hạ tầng, cần có cách báo lỗi dịch vụ phù hợp mà không xác nhận tài khoản có tồn tại. Nội dung email chỉ được gửi đến kênh khôi phục đã xác minh và không xuất hiện trong phản hồi của trình duyệt.

### Giới hạn tốc độ theo nhiều chiều

Áp dụng giới hạn theo tài khoản hoặc định danh đã chuẩn hóa, địa chỉ IP, thiết bị hoặc tín hiệu rủi ro và tổng lưu lượng toàn hệ thống. Có thể dùng khoảng thời gian chờ tăng dần, CAPTCHA hoặc bước xác minh bổ sung khi có dấu hiệu tự động hóa. Ngưỡng cần được điều chỉnh theo lưu lượng bình thường, mạng dùng chung và nguy cơ thực tế.

Không khóa tài khoản chỉ vì có nhiều yêu cầu reset. Kẻ tấn công có thể cố tình gửi yêu cầu để ngăn chủ tài khoản đăng nhập, tạo ra tấn công từ chối dịch vụ. Giới hạn việc gửi email và tạo token, nhưng vẫn cho người dùng hợp lệ một con đường khôi phục rõ ràng. Thông báo rằng yêu cầu đã được tiếp nhận nên xuất hiện nhanh và nhất quán, kể cả khi hệ thống quyết định không gửi thêm email do vượt giới hạn.

Giới hạn số lần thử token và theo dõi các mẫu bất thường. Token dài, ngẫu nhiên làm cho đoán trúng gần như không thể, nhưng kiểm soát tốc độ vẫn giúp giảm tải và phát hiện lạm dụng. Tránh chỉ giới hạn theo IP vì nhiều người dùng có thể chia sẻ một IP, và kẻ tấn công có thể phân tán yêu cầu qua nhiều IP.

## Tạo mật khẩu mới mà người dùng có thể sử dụng an toàn

Màn hình đặt mật khẩu mới cần giúp người dùng chọn một bí mật mạnh mà không gây khó chịu hoặc khuyến khích hành vi không an toàn.

- Cho phép mật khẩu dài và cụm từ mật khẩu; đặt giới hạn tối đa đủ lớn để hỗ trợ trình quản lý mật khẩu và tránh cắt ngắn âm thầm.
- Không bắt buộc quy tắc thành phần máy móc như phải có một chữ hoa, một chữ số và một ký hiệu nếu quy tắc đó khiến người dùng tạo mật khẩu khó nhớ nhưng dễ đoán theo mẫu.
- Cho phép dán mật khẩu và dùng trình quản lý mật khẩu. Nút hiện/ẩn mật khẩu giúp người dùng kiểm tra lỗi nhập, đặc biệt trên thiết bị di động.
- Kiểm tra mật khẩu mới với danh sách mật khẩu phổ biến hoặc đã bị lộ theo cách bảo vệ quyền riêng tư phù hợp. Thông báo lý do từ chối và gợi ý chọn cụm từ khác.
- Hiển thị yêu cầu trước khi gửi biểu mẫu. Khi có lỗi, giữ các trường không nhạy cảm và chỉ yêu cầu nhập lại mật khẩu nếu cần; không phản hồi quá chi tiết về trạng thái tài khoản.
- Hỗ trợ trình đọc màn hình, bàn phím, nhãn trường rõ ràng và thông báo lỗi bằng văn bản, không chỉ dùng màu sắc.

Sau khi kiểm tra chính sách, máy chủ phải hash mật khẩu mới bằng cấu hình password hashing hiện hành. Ví dụ, nếu hệ thống đã phê duyệt Argon2id, hãy tạo salt mới cho mật khẩu mới và lưu định dạng hash đầy đủ theo thư viện. Không dùng SHA-256 trực tiếp để lưu mật khẩu, không tái sử dụng salt cũ và không dùng token reset làm salt hoặc pepper.

Không ép người dùng đổi mật khẩu định kỳ theo lịch cứng nếu không có căn cứ rủi ro hoặc yêu cầu áp dụng. Việc reset nên được kích hoạt bởi yêu cầu hợp lệ, dấu hiệu lộ lọt, phát hiện mật khẩu trong danh sách đã bị xâm phạm hoặc chính sách có cơ sở. Sau reset, hướng dẫn người dùng cập nhật mật khẩu trong trình quản lý mật khẩu nếu họ đang lưu thông tin cũ.

## Bảo vệ tài khoản sau khi reset

Đặt mật khẩu mới chỉ là một phần của quy trình khôi phục. Hệ thống cần quyết định cách xử lý các thông tin xác thực và phiên đã phát hành trước đó.

- Thu hồi các token reset còn hiệu lực của tài khoản để một liên kết cũ không thể được dùng tiếp.
- Thu hồi các phiên đăng nhập và refresh token hiện có theo chính sách; với hệ thống có rủi ro cao, mặc định yêu cầu đăng nhập lại trên các thiết bị. Nếu cho phép giữ phiên hiện tại, phải xác định rõ phiên nào được giữ và vì sao.
- Giữ nguyên MFA đã đăng ký. Reset mật khẩu không tự động tắt MFA hoặc xóa thiết bị xác thực. Khôi phục MFA là một quy trình riêng với xác minh và bằng chứng phù hợp.
- Gửi thông báo đến địa chỉ liên hệ đã xác minh rằng mật khẩu vừa được thay đổi, kèm hướng dẫn liên hệ hỗ trợ nếu người dùng không thực hiện thao tác. Không gửi token, mật khẩu hoặc dữ liệu xác thực trong thông báo.
- Ghi nhận sự kiện bảo mật cần thiết như yêu cầu reset, reset thành công, thất bại do token hết hạn và thu hồi phiên. Không ghi mật khẩu, token nguyên bản, hash mật khẩu hoặc URL chứa token.

Nếu người dùng mất quyền truy cập email khôi phục, không nên bỏ qua xác minh chỉ vì họ biết tên, ngày sinh hoặc một vài thông tin cá nhân dễ tìm. Cần quy trình khôi phục riêng, xác minh danh tính theo mức rủi ro, có kiểm soát chống giả mạo nhân viên hỗ trợ và lưu dấu vết phê duyệt. Câu hỏi bảo mật dựa trên thông tin cá nhân thường dễ bị đoán hoặc tìm kiếm, nên không nên là yếu tố duy nhất để cấp lại quyền truy cập.

## Ví dụ triển khai: API yêu cầu và hoàn tất reset

Ví dụ sau minh họa các kiểm tra quan trọng. Đây là pseudocode, không phải mã có thể triển khai trực tiếp:

```text
POST /password-reset-requests
    validate_identifier_format()
    apply_rate_limits(identifier, ip, device, global)

    account = find_account_by_normalized_identifier()
    if account exists and recovery_channel_is_verified(account):
        revoke_previous_reset_tokens(account)
        token = generate_cryptographically_random_token()
        save_digest_with_expiry_and_purpose(account, SHA256(token))
        enqueue_reset_email(account.verified_email, token)

    return 202, generic_message

POST /password-resets
    validate_csrf_and_request_shape()
    apply_rate_limits(token_attempt, ip, device)
    token_record = find_by_digest(SHA256(submitted_token))
    reject_if_missing_expired_consumed_or_wrong_purpose(token_record)
    validate_new_password_policy(submitted_password)

    transaction:
        consume_token_if_still_valid(token_record)
        replace_password_hash(
            token_record.account_id,
            password_hash(submitted_password, current_approved_parameters)
        )
        revoke_other_reset_tokens(token_record.account_id)
        revoke_sessions_and_refresh_tokens(token_record.account_id)

    send_password_changed_notification()
    return success_message
```

Các thao tác trong transaction cần được thiết kế để nếu token đã được một yêu cầu khác tiêu thụ thì lần gửi sau thất bại, không ghi đè mật khẩu lần nữa. Nếu việc cập nhật hash hoặc thu hồi token gặp lỗi, transaction phải rollback để không tạo trạng thái không nhất quán. Việc gửi email thông báo có thể được đưa vào hàng đợi sau khi transaction commit; hàng đợi cần cơ chế thử lại và không chứa bí mật không cần thiết.

## Kiểm thử trải nghiệm và bảo mật

Trước khi phát hành, kiểm thử cả luồng bình thường, tình huống lỗi và hành vi lạm dụng. Có thể dùng danh sách sau làm tiêu chí chấp nhận:

| Tình huống | Kết quả mong đợi |
|---|---|
| Yêu cầu reset cho email có tài khoản và email không có tài khoản | Cùng thông báo và cấu trúc phản hồi; không để lộ sự tồn tại của tài khoản |
| Người dùng mở token còn hạn, chưa dùng | Có thể đặt mật khẩu mới theo chính sách |
| Token sai, hết hạn, đã dùng hoặc sai mục đích | Từ chối an toàn và hướng dẫn yêu cầu liên kết mới |
| Hai yêu cầu gửi cùng token gần như đồng thời | Chỉ một yêu cầu tiêu thụ token và cập nhật mật khẩu thành công |
| Trình quét email tự mở liên kết bằng GET | Không tiêu thụ token và không đổi mật khẩu |
| Gửi quá nhiều yêu cầu reset | Giới hạn gửi và ghi nhận lạm dụng; không khóa tài khoản khiến chủ tài khoản bị từ chối dịch vụ |
| Người dùng gửi mật khẩu phổ biến hoặc đã bị lộ | Từ chối với hướng dẫn dễ hiểu và yêu cầu chọn mật khẩu khác |
| Reset thành công | Hash mới dùng cấu hình được phê duyệt; token cũ và phiên theo chính sách bị thu hồi; người dùng nhận thông báo |
| Trang reset tải tài nguyên bên thứ ba hoặc ghi log URL | Không làm lộ token; cấu hình header và logging được kiểm tra |
| Người dùng bật MFA trước khi reset | MFA vẫn được giữ nguyên sau khi đặt mật khẩu mới |

Theo dõi số liệu tổng hợp như tỷ lệ hoàn tất, tỷ lệ token hết hạn, thời gian từ yêu cầu đến hoàn tất, số yêu cầu bị giới hạn và số trường hợp cần hỗ trợ. Dùng số liệu này để cải thiện nội dung hướng dẫn, thời hạn token và ngưỡng chống lạm dụng. Không thu thập mật khẩu hoặc token để phân tích trải nghiệm.

## Những quyết định thiết kế cần ghi nhớ

Một quy trình reset an toàn phải đồng thời đáp ứng ba điều kiện: người dùng hợp lệ hiểu cách hoàn tất; người ngoài không thể xác định tài khoản hoặc chiếm quyền chỉ bằng cách đoán thông tin; và máy chủ chỉ chấp nhận một token đúng mục đích, còn hạn, chưa dùng để thay thế password hash. Token reset có entropy cao có thể được lưu dưới dạng digest nhanh, còn mật khẩu mới phải đi qua password hashing chuyên dụng với salt mới và tham số đã được kiểm thử.

Khi thiết kế hoặc đánh giá luồng reset, hãy lần theo toàn bộ hành trình từ màn hình đăng nhập, email, trình duyệt, API, cơ sở dữ liệu đến thông báo sau thay đổi. Một thông báo dễ hiểu, một liên kết hết hạn có cách xử lý rõ ràng và một quy trình hỗ trợ có kiểm soát đều là thành phần của bảo mật tài khoản.
