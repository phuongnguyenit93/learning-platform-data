# Kiểm toán luồng đặt lại mật khẩu (Audit reset flow)

Luồng đặt lại mật khẩu là một đường đi quan trọng để chiếm lại tài khoản. Nếu hệ thống chỉ kiểm tra token rồi cập nhật mật khẩu mà không lưu được bằng chứng đáng tin cậy, đội vận hành sẽ khó xác định ai đã khởi tạo yêu cầu, yêu cầu được xử lý ra sao, token có bị dùng lại hay không và tài khoản có được bảo vệ sau khi đổi mật khẩu hay không.

Bài học này trình bày cách thiết kế dấu vết kiểm toán cho toàn bộ vòng đời reset password. Mục tiêu là giúp đội phát triển chứng minh được các kiểm soát bảo mật đang hoạt động, đồng thời tránh đưa mật khẩu, token hoặc dữ liệu xác thực vào log.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Mô tả các trạng thái chính từ lúc nhận yêu cầu reset đến khi mật khẩu mới được lưu.
- Xác định sự kiện nào cần ghi nhận, trường dữ liệu nào cần có và dữ liệu nào tuyệt đối không được ghi.
- Giải thích cách lưu token reset, tiêu thụ token một lần và cập nhật password hash an toàn.
- Thu thập bằng chứng kiểm toán có thể truy vết, kiểm tra tính toàn vẹn và bảo vệ quyền riêng tư.
- Thiết kế kiểm thử để phát hiện token hết hạn, token dùng lại, race condition, rò rỉ dữ liệu và lỗi ghi audit.

## 2. Luồng reset và các điểm cần kiểm toán

Một luồng phổ biến gồm các bước sau:

1. **Tiếp nhận yêu cầu:** người dùng nhập định danh tài khoản trên trang quên mật khẩu. Phản hồi bên ngoài nên có nội dung và thời gian xử lý tương đương dù tài khoản có tồn tại hay không, nhằm hạn chế dò tìm tài khoản.
2. **Đánh giá yêu cầu:** hệ thống áp dụng giới hạn tần suất theo các tín hiệu phù hợp như tài khoản, địa chỉ mạng và thiết bị. Việc giới hạn phải hoạt động nhất quán giữa nhiều máy chủ.
3. **Tạo token:** nếu yêu cầu đủ điều kiện, hệ thống sinh token ngẫu nhiên bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG). Token cần có entropy cao, không được tạo từ email, mã tài khoản, thời gian hoặc bộ đếm có thể đoán được.
4. **Lưu và gửi token:** hệ thống lưu bản băm của token cùng tài khoản, thời điểm tạo, thời điểm hết hạn và trạng thái sử dụng; sau đó gửi liên kết qua kênh đã đăng ký.
5. **Xác minh token:** khi người dùng mở liên kết và gửi mật khẩu mới, hệ thống kiểm tra token hợp lệ, chưa hết hạn, chưa được sử dụng và đúng mục đích.
6. **Đổi mật khẩu:** trong một giao dịch nhất quán, hệ thống tiêu thụ token, tạo password hash theo chính sách hiện hành và cập nhật thông tin xác thực.
7. **Bảo vệ sau reset:** hệ thống vô hiệu hóa các token reset còn hiệu lực, thu hồi hoặc yêu cầu xác thực lại các phiên theo chính sách, rồi gửi thông báo thay đổi mật khẩu.

Mỗi bước cần để lại sự kiện đủ để trả lời ba câu hỏi: hành động gì đã xảy ra, kết quả ra sao và sự kiện thuộc về yêu cầu nào. Có thể dùng `request_id` và `correlation_id` để nối các sự kiện qua web server, dịch vụ tài khoản, hàng đợi gửi email và hệ thống log tập trung.

## 3. Bảo vệ token và mật khẩu trong quá trình reset

Token reset là một bí mật mang quyền đổi mật khẩu. Người sở hữu token hợp lệ có thể thay đổi thông tin xác thực, vì vậy token phải được bảo vệ tương tự một credential tạm thời.

Một thiết kế thực tế thường dùng token ngẫu nhiên có entropy tối thiểu 128 bit; token 256 bit từ CSPRNG là lựa chọn phổ biến. Khi lưu trữ, hệ thống có thể lưu `SHA-256(token)` thay cho token gốc. Cách này phù hợp vì token có entropy cao và không xuất phát từ mật khẩu do con người chọn. Kẻ lấy được cơ sở dữ liệu chỉ có digest sẽ không thể dễ dàng thử một không gian token đủ lớn như khi dò mật khẩu yếu.

Điểm này khác với password hashing. Mật khẩu người dùng có entropy thấp và dễ đoán nên cần hàm dẫn xuất khóa chuyên dụng như Argon2id với salt riêng và chi phí tính toán phù hợp. Token reset được sinh ngẫu nhiên với entropy cao nên hàm băm mật mã nhanh có thể dùng để tra cứu và xác minh token. Không được áp dụng cách băm nhanh cho mật khẩu người dùng.

Thông tin token nên có tối thiểu:

| Trường | Mục đích |
|---|---|
| `token_digest` | Tra cứu token đã băm; không lưu token gốc |
| `account_id` | Liên kết token với tài khoản đích |
| `purpose` | Giới hạn token chỉ dùng cho reset mật khẩu |
| `created_at`, `expires_at` | Kiểm tra thời hạn |
| `used_at` hoặc `consumed_at` | Ngăn sử dụng token lần thứ hai |
| `revoked_at` | Ghi nhận token bị thu hồi trước hạn |
| `request_id` | Liên kết với dấu vết của yêu cầu ban đầu |

Không ghi token gốc, URL reset đầy đủ, query string chứa token hoặc digest token vào audit log, application log, tracing span, analytics hay báo cáo lỗi. Hệ thống gửi email và dịch vụ theo dõi liên kết cũng cần được cấu hình để không lưu URL có token ở dạng có thể đọc lại.

Khi xác minh thành công, việc tiêu thụ token phải là thao tác nguyên tử. Ví dụ dưới đây minh họa điều kiện cập nhật trong cơ sở dữ liệu:

```sql
UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :digest
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING account_id;
```

Chỉ một yêu cầu đồng thời được phép nhận về `account_id`. Nếu không có hàng nào được trả về, token không hợp lệ, đã hết hạn, đã bị thu hồi hoặc đã được dùng. Thao tác tiêu thụ token, cập nhật password hash và ghi sự kiện audit quan trọng nên nằm trong cùng một giao dịch hoặc được nối với nhau bằng cơ chế outbox có tính bền vững. Nếu cập nhật mật khẩu thất bại, giao dịch cần rollback để không làm mất token hợp lệ một cách khó giải thích.

Mật khẩu mới phải đi qua cùng thành phần password hashing của luồng đăng ký hoặc đổi mật khẩu. Thành phần này cần tạo salt mới và dùng thuật toán, tham số theo chính sách hiện hành, ưu tiên Argon2id khi nền tảng hỗ trợ. Audit chỉ ghi tên thuật toán hoặc mã phiên bản chính sách khi cần; không ghi chuỗi hash, salt hay mật khẩu mới.

## 4. Thiết kế sự kiện audit

Audit log cần trả lời được ai hoặc thành phần nào khởi tạo hành động, hành động tác động lên tài khoản nào, kết quả là gì và hành động diễn ra trong ngữ cảnh nào. Một bộ sự kiện tối thiểu có thể gồm:

| Sự kiện | Thời điểm ghi | Thông tin cần chứng minh |
|---|---|---|
| `password_reset.request_received` | Khi nhận yêu cầu | Hệ thống đã nhận yêu cầu và gắn mã truy vết |
| `password_reset.request_limited` | Khi áp dụng rate limit | Yêu cầu bị giới hạn theo chính sách nào |
| `password_reset.token_created` | Khi tạo token | Token được tạo cho đúng mục đích và có thời hạn |
| `password_reset.delivery_queued` | Khi đưa thông báo vào hàng đợi | Hệ thống đã bàn giao yêu cầu gửi thông báo |
| `password_reset.delivery_failed` | Khi gửi thất bại | Việc gửi thất bại và mã lỗi đã chuẩn hóa |
| `password_reset.token_rejected` | Khi từ chối token | Token sai, hết hạn, đã dùng hoặc đã thu hồi |
| `password_reset.completed` | Khi đổi mật khẩu thành công | Tài khoản đã đổi credential theo chính sách |
| `password_reset.sessions_revoked` | Khi thu hồi phiên | Các phiên hoặc refresh token cũ đã được xử lý |
| `password_reset.admin_initiated` | Khi quản trị viên khởi tạo reset | Danh tính quản trị viên, lý do và phê duyệt liên quan |

Không phải hệ thống nào cũng cần một event riêng cho từng bước. Có thể gộp các sự kiện ít quan trọng nếu vẫn giữ được khả năng truy vết và điều tra. Với thao tác do quản trị viên thực hiện, cần ghi actor là quản trị viên, vai trò, lý do, kênh thực hiện và mã phê duyệt hoặc ticket nếu quy trình yêu cầu.

Một bản ghi audit có cấu trúc có thể trông như sau:

```json
{
  "schema_version": 1,
  "event_id": "evt_01JRESET8M2",
  "occurred_at": "2026-11-29T11:30:00Z",
  "action": "password_reset.completed",
  "actor": {
    "type": "user",
    "id": "usr_7f31"
  },
  "subject": {
    "account_ref": "acct_91a2"
  },
  "outcome": "success",
  "reason_code": "valid_single_use_token",
  "request_id": "req_4b82",
  "correlation_id": "corr_6d19",
  "channel": "web",
  "credential_policy_version": "pwd-policy-2026-03",
  "password_hash_scheme": "argon2id"
}
```

Các mã định danh trong ví dụ là dữ liệu giả. Trong hệ thống thật, `account_ref` nên là mã nội bộ hoặc giá trị giả danh phù hợp. Không cần đưa email hoặc tên người dùng vào mọi sự kiện nếu mã tài khoản đã đủ để truy vết qua hệ thống được phân quyền.

Các trường thường hữu ích gồm:

- `event_id`, `schema_version`, `occurred_at`: định danh duy nhất, phiên bản cấu trúc và thời điểm chuẩn hóa UTC.
- `action`, `outcome`, `reason_code`: hành động, kết quả và nguyên nhân theo danh mục mã ổn định.
- `actor`, `subject`: bên thực hiện và tài khoản chịu tác động. Với yêu cầu chưa xác định được tài khoản, actor có thể là `anonymous_requester` và subject có thể để trống.
- `request_id`, `correlation_id`: liên kết các bước trong cùng một quy trình.
- `channel`, `service`, `environment`: xác định nguồn và hệ thống phát sinh sự kiện.
- `credential_policy_version`, `password_hash_scheme`: cho biết chính sách credential được áp dụng mà không tiết lộ giá trị bí mật.
- `source_context`: chỉ chứa thông tin mạng hoặc thiết bị thực sự cần cho điều tra và được chính sách quyền riêng tư cho phép.

`reason_code` cần được chuẩn hóa, ví dụ `expired`, `already_consumed`, `invalid_token`, `rate_limited`, `delivery_provider_error` và `policy_denied`. Không đưa thông báo lỗi thô từ nhà cung cấp, stack trace hoặc dữ liệu do người dùng nhập vào trường này. Mã lý do nên ổn định để có thể tổng hợp theo thời gian và so sánh giữa các phiên bản dịch vụ.

## 5. Phân biệt phản hồi người dùng và bằng chứng nội bộ

Để tránh dò tìm tài khoản, trang quên mật khẩu nên trả về một thông báo chung, chẳng hạn: “Nếu thông tin phù hợp với tài khoản, hướng dẫn đặt lại mật khẩu sẽ được gửi.” Thông báo không xác nhận email có tồn tại hay không. Thời gian phản hồi cũng nên được thiết kế để giảm khác biệt dễ quan sát giữa các nhánh xử lý.

Hệ thống nội bộ vẫn có thể cần ghi nhận yêu cầu bị bỏ qua vì tài khoản không tồn tại, tài khoản không đủ điều kiện hoặc đang bị giới hạn. Nếu lưu lý do chi tiết, các sự kiện đó phải được giới hạn quyền truy cập và chỉ giữ dữ liệu cần thiết. Không đưa lý do nội bộ vào phản hồi HTTP, nội dung email hoặc thông báo hiển thị cho người gửi yêu cầu.

Audit log cũng cần được tách khỏi log gỡ lỗi. Log gỡ lỗi phục vụ chẩn đoán và thường có vòng đời ngắn hơn; audit log phục vụ truy vết hành động quan trọng và phải có quyền truy cập, chính sách lưu giữ, tính toàn vẹn và quy trình xuất bằng chứng rõ ràng. Không dùng một log debug nhiều dữ liệu làm nguồn bằng chứng tuân thủ duy nhất.

## 6. Bảo đảm tính toàn vẹn và khả năng truy vết

Một bản ghi có đầy đủ trường vẫn chưa đủ nếu người có quyền cao có thể âm thầm sửa hoặc xóa nó. Hệ thống audit nên áp dụng các kiểm soát sau:

1. **Ghi nối tiếp:** ứng dụng chỉ có quyền tạo bản ghi; quyền sửa hoặc xóa bị giới hạn cho quy trình quản trị được kiểm soát.
2. **Tập trung hóa:** chuyển bản ghi đến kho log tập trung qua kênh xác thực và mã hóa. Tài khoản dịch vụ ghi log cần tách khỏi tài khoản vận hành ứng dụng.
3. **Chống sửa đổi:** dùng kho lưu trữ bất biến hoặc cơ chế phát hiện sửa đổi. Nếu dùng hash chain hoặc chữ ký, cần lưu điểm neo ở hệ thống độc lập để việc viết lại toàn bộ chuỗi khó bị che giấu.
4. **Đồng bộ thời gian:** máy chủ đồng bộ thời gian và ghi timestamp theo UTC; lưu ý phân biệt thời điểm sự kiện xảy ra với thời điểm hệ thống nhận được log.
5. **Kiểm soát truy cập:** chỉ nhóm có nhiệm vụ điều tra hoặc tuân thủ mới được đọc dữ liệu nhạy cảm. Việc truy cập, xuất hoặc thay đổi cấu hình audit cũng cần được ghi nhận.
6. **Lưu giữ có thời hạn:** xác định thời hạn lưu và xóa theo chính sách nội bộ, hợp đồng và yêu cầu pháp lý áp dụng. Không tự đặt một thời hạn chung cho mọi môi trường.
7. **Giám sát độ trễ và thất thoát:** cảnh báo khi hàng đợi audit tăng, bộ chuyển tiếp lỗi, thiếu event hoặc dữ liệu đến kho tập trung chậm bất thường.

Đối với thao tác đổi mật khẩu, có thể dùng transactional outbox: giao dịch cập nhật credential đồng thời thêm một bản ghi sự kiện vào bảng outbox. Một tiến trình riêng chuyển bản ghi này đến kho audit và đánh dấu đã gửi. Cách này tránh trường hợp đổi mật khẩu đã commit nhưng event bị mất do lỗi mạng khi gửi log. Tiến trình chuyển tiếp cần hỗ trợ retry và idempotency để gửi lại không tạo nhiều kết quả nghiệp vụ khác nhau.

Nếu hệ thống không thể ghi bền vững sự kiện bắt buộc, hành vi xử lý phải được định nghĩa trước. Với sự kiện hoàn tất đổi mật khẩu, việc cập nhật credential và outbox nên cùng commit hoặc cùng rollback. Lỗi chuyển tiếp từ outbox đến kho tập trung cần được retry và cảnh báo; không được âm thầm bỏ sự kiện.

## 7. Thu thập bằng chứng tuân thủ

Bằng chứng cần giúp người đánh giá xác minh cả thiết kế lẫn hoạt động thực tế. Một gói bằng chứng cho reset flow có thể bao gồm:

| Nhóm bằng chứng | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Thiết kế | Sơ đồ luồng, mô hình trạng thái token, mô tả quyền | Quy trình có các bước kiểm soát cần thiết không? |
| Cấu hình | Thời hạn token, rate limit, chính sách password hashing, cấu hình thu hồi phiên | Cấu hình triển khai có khớp chính sách đã duyệt không? |
| Triển khai | Phiên bản dịch vụ, commit hoặc bản phát hành, phê duyệt thay đổi | Kiểm soát đang chạy thuộc phiên bản nào? |
| Kiểm thử | Kết quả test token hết hạn, dùng lại, race condition, log redaction | Các trường hợp quan trọng đã được kiểm tra chưa? |
| Vận hành | Mẫu audit đã khử dữ liệu, dashboard, cảnh báo, báo cáo hàng đợi | Hệ thống có tạo và chuyển sự kiện ổn định không? |
| Quản trị | Phân quyền đọc log, lịch sử truy cập, chính sách lưu giữ | Ai có thể xem hoặc thay đổi bằng chứng? |
| Xử lý sự cố | Ticket điều tra, timeline, kết quả khắc phục | Khi có bất thường, đội ngũ có thể tái dựng sự kiện không? |

Mỗi bằng chứng nên kèm tên hệ thống và môi trường, khoảng thời gian, chủ sở hữu, thời điểm thu thập, nguồn tạo, phiên bản chính sách liên quan và mã kiểm tra toàn vẹn của tệp nếu quy trình yêu cầu. Dữ liệu mẫu phải được giả lập hoặc khử định danh. Khi xuất audit log để đánh giá, cần ghi lại ai xuất, phạm vi truy vấn, thời điểm xuất và nơi lưu bản xuất.

Một ảnh chụp dashboard đơn lẻ không chứng minh được toàn bộ luồng. Nên kết hợp cấu hình, kết quả kiểm thử, bản ghi sự kiện liên quan và bằng chứng kiểm soát quyền truy cập. Người đánh giá phải có thể nối các bằng chứng bằng `request_id`, `correlation_id`, phiên bản triển khai hoặc mã ticket mà không cần tiếp xúc với token hay mật khẩu thật.

## 8. Kiểm thử audit reset flow

Kiểm thử cần xác minh cả kết quả nghiệp vụ và dấu vết được tạo ra. Bảng dưới đây là bộ trường hợp tối thiểu có thể điều chỉnh theo kiến trúc thực tế:

| Trường hợp | Kết quả nghiệp vụ mong đợi | Bằng chứng cần có |
|---|---|---|
| Yêu cầu với tài khoản tồn tại | Yêu cầu được xử lý theo chính sách | Event tiếp nhận và event tạo/gửi token nếu đủ điều kiện |
| Yêu cầu với tài khoản không tồn tại | Phản hồi bên ngoài tương đương nhánh hợp lệ | Event nội bộ không tiết lộ qua API hoặc email |
| Vượt rate limit | Yêu cầu bị giới hạn | Event `request_limited` với reason code và request ID |
| Token hợp lệ | Cho phép đặt mật khẩu mới một lần | Event hoàn tất, chính sách hash được áp dụng |
| Token hết hạn | Từ chối đổi mật khẩu | Event `token_rejected` với reason `expired` |
| Token đã dùng hoặc đã thu hồi | Từ chối lần dùng tiếp theo | Event `token_rejected` với reason phù hợp |
| Hai yêu cầu dùng cùng token đồng thời | Chỉ một yêu cầu thành công | Một lần tiêu thụ token thành công; lần còn lại bị từ chối |
| Gửi email thất bại | Không làm lộ token trong log; có thể retry theo chính sách | Event delivery failure và trạng thái retry |
| Lỗi cập nhật password hash | Giao dịch không để token ở trạng thái tiêu thụ sai lệch với credential | Kết quả rollback và event lỗi đã chuẩn hóa |
| Lỗi chuyển audit event | Event còn trong outbox hoặc hàng đợi bền vững | Chỉ số retry, cảnh báo và bằng chứng gửi lại |
| Sau khi reset thành công | Phiên cũ được xử lý theo chính sách | Event thu hồi phiên và thông báo người dùng |
| Kiểm tra log | Không xuất hiện password, hash, salt, token hoặc reset URL | Kết quả quét log đã khử dữ liệu |

Ngoài kiểm thử chức năng, cần kiểm tra tải để xác nhận rate limit và hàng đợi audit vẫn hoạt động khi có nhiều yêu cầu đồng thời. Kiểm thử phục hồi nên xác minh sự kiện trong outbox được gửi tiếp sau khi tiến trình chuyển tiếp khởi động lại. Khi kiểm thử, chỉ dùng tài khoản, email và token giả lập trong môi trường được phép.

## 9. Theo dõi vận hành và điều tra bất thường

Các chỉ số hữu ích gồm số yêu cầu reset theo khoảng thời gian, tỷ lệ bị rate limit, số token bị từ chối theo reason code, tỷ lệ gửi thông báo thất bại, thời gian từ yêu cầu đến hoàn tất, độ trễ outbox và số sự kiện chưa chuyển đến kho tập trung. Cần đặt ngưỡng dựa trên lưu lượng bình thường của hệ thống và đánh giá lại sau thay đổi lớn.

Một số dấu hiệu cần điều tra:

- Một tài khoản nhận nhiều yêu cầu reset trong thời gian ngắn.
- Một nguồn mạng hoặc thiết bị thử reset cho nhiều tài khoản.
- Tỷ lệ token hết hạn, sai hoặc đã dùng tăng đột biến.
- Có nhiều lần reset thành công bất thường hoặc reset ngay sau các lần đăng nhập đáng ngờ.
- Hàng đợi audit tăng liên tục, event đến trễ hoặc có khoảng thời gian bị thiếu dữ liệu.
- Một tài khoản đặc quyền khởi tạo reset mà thiếu ticket hoặc phê duyệt theo quy trình.

Không nên chỉ dựa vào một tín hiệu để kết luận có tấn công. Kết hợp các sự kiện liên quan, kiểm tra thay đổi triển khai, xác minh trạng thái nhà cung cấp gửi email và đối chiếu thời gian giữa các hệ thống. Quy trình điều tra phải hạn chế truy cập dữ liệu cá nhân và ghi lại mọi lần xuất dữ liệu.

## 10. Các lỗi thiết kế thường gặp

- **Ghi token vào log để tiện debug:** token có thể bị lấy từ hệ thống log và dùng để chiếm tài khoản. Hãy redaction ở tầng ứng dụng, reverse proxy, tracing và dịch vụ email.
- **Chỉ ghi event thành công:** đội điều tra không biết yêu cầu đã bị giới hạn, token bị từ chối hay nhà cung cấp gửi thông báo gặp lỗi. Hãy ghi các kết quả quan trọng bằng reason code ổn định.
- **Ghi email và IP đầy đủ ở mọi nơi:** dữ liệu cá nhân lan rộng, tăng rủi ro khi log bị truy cập trái phép. Chỉ thu thập trường cần thiết, giả danh khi phù hợp và đặt quyền truy cập cùng thời hạn lưu giữ.
- **Tiêu thụ token và đổi mật khẩu ở hai giao dịch rời rạc:** lỗi hoặc yêu cầu đồng thời có thể tạo trạng thái không nhất quán. Hãy dùng giao dịch nguyên tử hoặc thiết kế idempotent có kiểm soát.
- **Cho phép token sống quá lâu hoặc dùng nhiều lần:** cửa sổ tấn công tăng. Đặt thời hạn ngắn theo rủi ro, giới hạn một lần sử dụng và thu hồi token cũ khi hoàn tất.
- **Chỉ ghi log trong bộ nhớ của ứng dụng:** tiến trình dừng có thể làm mất bằng chứng. Dùng outbox hoặc hàng đợi bền vững và giám sát việc chuyển tiếp.
- **Đánh đồng audit log với metric:** metric tổng hợp không thể thay thế sự kiện chi tiết cần cho điều tra; ngược lại, audit log không nên được dùng làm công cụ duy nhất để đo sức khỏe dịch vụ.
- **Không kiểm tra phiên sau reset:** kẻ đã chiếm một phiên cũ có thể tiếp tục truy cập dù mật khẩu đã đổi. Cần xác định và kiểm thử chính sách thu hồi session, refresh token và thông báo bảo mật.

## 11. Checklist trước khi đưa vào vận hành

- [ ] Phản hồi quên mật khẩu không tiết lộ tài khoản có tồn tại hay không.
- [ ] Token được sinh bằng CSPRNG, có entropy cao, đúng mục đích, thời hạn ngắn và chỉ dùng một lần.
- [ ] Cơ sở dữ liệu chỉ lưu digest token; token gốc không xuất hiện trong log hoặc tracing.
- [ ] Việc tiêu thụ token và cập nhật password hash có tính nguyên tử.
- [ ] Mật khẩu mới được băm bằng chính sách hiện hành, có salt riêng; không ghi hash hoặc salt vào audit.
- [ ] Sự kiện có timestamp UTC, event ID, request/correlation ID, outcome và reason code ổn định.
- [ ] Sự kiện quan trọng được chuyển bền vững đến kho tập trung; có retry, idempotency và cảnh báo khi thất thoát.
- [ ] Kho audit có kiểm soát truy cập, khả năng phát hiện sửa đổi và chính sách lưu giữ được phê duyệt.
- [ ] Các phiên cũ được xử lý theo chính sách sau reset và người dùng nhận thông báo phù hợp.
- [ ] Bộ kiểm thử bao gồm token hết hạn, token dùng lại, yêu cầu đồng thời, lỗi ghi audit và kiểm tra rò rỉ bí mật.
- [ ] Gói bằng chứng có nguồn, thời gian, chủ sở hữu, phiên bản chính sách và dữ liệu đã được khử định danh.

Một luồng reset có thể được xem là có khả năng kiểm toán khi người có thẩm quyền tái dựng được chuỗi sự kiện và xác minh từng kiểm soát bằng bằng chứng có nguồn gốc rõ ràng, trong khi các bí mật xác thực vẫn được giữ ngoài hệ thống log.
