# Thông báo đổi mật khẩu: thiết kế an toàn và đáng tin cậy

**Chương:** Đổi mật khẩu  
**Chủ đề:** Thông báo đổi mật khẩu  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; sử dụng Argon2id, bcrypt, scrypt, PBKDF2, salt và work factor; nâng cấp hash và bảo vệ toàn bộ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **vì sao thông báo sau khi đổi mật khẩu là một tín hiệu bảo mật**, đồng thời phân biệt nó với xác minh danh tính, xác thực đa yếu tố (MFA) và xác nhận yêu cầu.
2. Xác định **sự kiện nào cần thông báo**, thời điểm gửi và cách ghi nhận chính xác trạng thái thay đổi mật khẩu thành công, thất bại hoặc đang xử lý.
3. Soạn nội dung thông báo hữu ích nhưng không chứa **mật khẩu, password hash, reset token, mã OTP, pepper** hoặc thông tin riêng tư không cần thiết.
4. Thiết kế quy trình gửi bằng **transactional outbox**, hàng đợi và cơ chế retry/idempotency để không gửi sai và không mất sự kiện.
5. Xử lý tình huống **đổi email đồng thời, đổi mật khẩu ngoài ý muốn, mất kênh liên lạc, phiên đăng nhập cũ và lỗi nhà cung cấp gửi email**.
6. Xây dựng bộ kiểm thử và chỉ số vận hành cho cả tính đúng đắn, phòng spam, chống phishing và khả năng phát hiện chiếm tài khoản.

## 1. Thông báo đổi mật khẩu là gì?

**Thông báo đổi mật khẩu** là thông điệp bảo mật gửi tới người sở hữu tài khoản sau khi hệ thống **đã hoàn tất** một lần thay đổi thông tin xác thực bằng mật khẩu. Thông điệp giúp người dùng nhận biết một hành động quan trọng, đặc biệt khi **họ không chủ động thực hiện**.

Ví dụ: người dùng thay mật khẩu qua trang cài đặt tài khoản, ứng dụng xác minh điều kiện cần thiết, tạo bộ xác minh mật khẩu mới bằng Argon2id và lưu thành công. Hệ thống phát hành sự kiện `password.changed` và gửi thông báo qua email hoặc kênh bảo mật đã được người dùng đăng ký.

**Điều thông báo xác nhận**: theo trạng thái máy chủ, một hoạt động thay mật khẩu đã hoàn thành tại một thời điểm nhất định.

**Điều thông báo không xác nhận**: người nhận chắc chắn là người đã thực hiện, tài khoản không bị xâm phạm, phiên đăng nhập cũ đã bị thu hồi, hoặc email đã được giao/đọc thành công.

Thông báo không tự nó là lớp ngăn chặn. Nó chỉ giúp phát hiện sau sự kiện và cung cấp đường xử lý khi cần. Muốn ngăn thay đổi trái phép, cần **tái xác thực, kiểm tra MFA/step-up, CSRF protection, bảo vệ phiên và kiểm tra phân quyền** trước khi lưu mật khẩu mới.

### Phân biệt các loại thông điệp

| Loại thông điệp | Thời điểm | Ý nghĩa | Có được thay thế cho loại khác? |
| --- | --- | --- | --- |
| **Xác thực trước khi đổi** | Trước commit, nếu chính sách yêu cầu | Chứng minh người yêu cầu có đủ quyền | Không được thay bằng email báo sau |
| **Xác nhận yêu cầu reset** | Khi yêu cầu quên mật khẩu | Thông báo có yêu cầu khôi phục, đôi khi kèm liên kết reset riêng | Không chứng minh mật khẩu đã đổi |
| **Thông báo đổi thành công** | **Sau khi** mật khẩu mới được lưu thành công | Người dùng biết credential đã thay đổi | Không thay thế MFA/kiểm tra mật khẩu cũ |
| **Thông báo nỗ lực bất thường** | Khi phát hiện hành động rủi ro hoặc bị chặn | Phát hiện thử thay đổi đáng ngờ | Phải phân biệt rõ “thử” và “đã đổi” |
| **Thông báo lỗi hệ thống** | Khi thao tác chưa hoàn thành | Cho người dùng biết trạng thái có vấn đề | Không được gọi là “đổi thành công” |

Không nên gửi email “Mật khẩu của bạn đã thay đổi” ngay khi người dùng **nhấn nút**, nếu giao dịch DB vẫn có thể rollback hoặc thao tác chưa qua kiểm tra quyền.

## 2. Vì sao đây là một lớp phòng vệ hữu ích?

Một password KDF mạnh như Argon2id làm mỗi phép thử mật khẩu ngoại tuyến tốn CPU và bộ nhớ. Salt ngẫu nhiên riêng giảm khả năng tính trước và suy ra mật khẩu trùng. Nhưng **password hashing không ngăn tất cả cách chiếm tài khoản**.

Kẻ tấn công có thể đăng nhập bằng mật khẩu đã bị lộ từ dịch vụ khác, chiếm phiên, lừa người dùng nhập OTP hoặc lợi dụng lỗi thay mật khẩu. Khi mật khẩu đã bị đổi trái phép, thông báo qua một **kênh đã được xác minh độc lập với phiên vừa thao tác** giúp chủ tài khoản có cơ hội phát hiện sớm.

Có ba mục tiêu:

1. **Awareness:** người dùng biết một thay đổi quan trọng đã xảy ra.
2. **Detection:** người dùng có thể nhận ra sự kiện không phải do mình thực hiện.
3. **Recovery path:** thông báo chỉ dẫn nơi bắt đầu quy trình bảo vệ/khôi phục tài khoản một cách an toàn.

Bảo vệ phòng ngừa và phát hiện bổ trợ cho nhau:

```mermaid
flowchart LR
    A["Yêu cầu đổi mật khẩu"] --> B["Tái xác thực, MFA/step-up, CSRF và rate limit"]
    B --> C["Băm mật khẩu mới bằng password KDF"]
    C --> D["Commit credential mới và security event"]
    D --> E["Thu hồi/điều chỉnh phiên"]
    D --> F["Gửi thông báo qua kênh đã xác minh"]
    F --> G{"Người dùng nhận ra hành động?"}
    G -->|Có| H["Không cần làm gì thêm"]
    G -->|Không| I["Bắt đầu quy trình bảo vệ/khôi phục chính thức"]
```

**Lưu ý:** các bước liên quan phiên và sự kiện cần được thiết kế thành các thay đổi nhất quán. Sơ đồ trên minh họa các thành phần, không ngụ ý việc thông báo qua mạng được thực hiện trong cùng transaction DB.

## 3. Những sự kiện nào cần gửi thông báo?

Hệ thống thường có nhiều đường thay đổi mật khẩu. Không nên gộp tất cả thành một câu “Bạn đã đổi mật khẩu” nếu nguyên nhân thực tế khác nhau.

| Sự kiện nội bộ | Tình huống | Thông báo thích hợp |
| --- | --- | --- |
| `password.changed.by_user` | Người dùng đang đăng nhập chủ động đổi mật khẩu | “Mật khẩu tài khoản đã được thay đổi” |
| `password.reset.completed` | Người dùng hoàn tất quy trình khôi phục mật khẩu | “Mật khẩu đã được đặt lại” |
| `password.changed.by_admin` | Quản trị viên được phép thực hiện quy trình thay credential | Nêu thay đổi do quy trình hỗ trợ/quản trị; không tiết lộ dữ liệu không cần thiết |
| `password.change.attempt.denied` | Bị từ chối do không đủ quyền hoặc điều kiện xác thực | Cân nhắc cảnh báo rủi ro có kiểm soát; **không nói đã đổi thành công** |
| `password.reset.requested` | Ai đó mới yêu cầu đường reset | Nội dung riêng về **yêu cầu**, không xác nhận đã thay mật khẩu |
| `credential.rehash.completed` | Rehash hash cũ sau đăng nhập thành công, cùng mật khẩu gốc | **Thông thường không** gọi là người dùng đã đổi mật khẩu |
| `password.policy.reviewed` | Hệ thống chỉ kiểm tra chính sách password | Không phải password change event |

### Một nguyên tắc đặc biệt: rehash không phải đổi mật khẩu

Ví dụ tài khoản có bcrypt cost cũ, người dùng đăng nhập bằng mật khẩu đang dùng; hệ thống verify và tạo hash Argon2id mới với salt mới. Đây là **nâng cấp bộ xác minh**, không phải người dùng chọn mật khẩu khác.

Nếu gửi thông báo “Mật khẩu đã thay đổi” cho mỗi lần rehash, người dùng dễ hoang mang và hệ thống tạo ra cảnh báo giả. Sự kiện rehash nên được phân loại riêng cho **audit/telemetry nội bộ**. Chỉ phát hành thông báo password change khi **bí mật mà người dùng dùng để đăng nhập thực sự được đổi hoặc đặt lại**.

### Khi tài khoản không có mật khẩu cục bộ

Một tài khoản chỉ đăng nhập qua SSO, passkey hoặc federated identity có thể **không có password verifier trong hệ thống này**. Không phát sinh `password.changed` vì một sự kiện đăng nhập SSO thông thường. Nếu thông tin xác thực được quản lý bởi nhà cung cấp danh tính, cơ chế thông báo của nhà cung cấp cần được phối hợp theo hợp đồng và phạm vi trách nhiệm.

## 4. Kênh nào nên nhận thông báo?

Thông báo bảo mật nên tới **kênh đã được tài khoản đăng ký và xác minh**, không lấy địa chỉ người nhận do request đổi mật khẩu cung cấp.

| Kênh | Ưu điểm | Hạn chế và kiểm soát |
| --- | --- | --- |
| Email đã xác minh | Phổ biến, người dùng có thể thấy ngoài ứng dụng | Email có thể bị chiếm, spam/phishing, giao trễ hoặc bounce |
| Push notification tới thiết bị đã đăng ký | Có thể nhận nhanh, thêm bối cảnh thiết bị | Thiết bị có thể đã mất/chiếm; push chỉ là tín hiệu, không phải MFA |
| Trung tâm thông báo trong ứng dụng | Có thể xem lịch sử thay đổi trong môi trường chính thức | Nếu người dùng đã mất quyền truy cập sẽ khó thấy |
| SMS (nếu chính sách hỗ trợ) | Có thể dự phòng khi email không dùng được | Rủi ro SIM swap, chuyển tiếp, chi phí và lộ nội dung trên lock screen |
| Kênh hỗ trợ/doanh nghiệp | Phù hợp trường hợp tài khoản đặc quyền, hệ thống doanh nghiệp | Cần quy định quyền xem và chính sách dữ liệu |

**Không dùng thông báo như yếu tố xác thực bổ sung**: một email đã gửi không đồng nghĩa người nhận đã phê duyệt thay đổi. Nếu bắt buộc xác minh quyền trước khi đổi, hãy dùng quy trình xác thực riêng với yếu tố phù hợp.

### Kênh tin cậy trước và sau sự kiện

Giả sử kẻ tấn công thay cả email liên hệ rồi đổi mật khẩu. Nếu thông báo chỉ gửi tới **email mới vừa được khai báo**, người sở hữu cũ có thể hoàn toàn không hay biết.

Thiết kế nên:

- Chỉ dùng địa chỉ **đã được xác minh** làm kênh liên hệ bảo mật.
- Khi email và mật khẩu thay đổi trong cùng một khoảng thời gian, xem xét gửi thông báo phù hợp tới **kênh đã xác minh trước khi thay đổi**, theo chính sách bảo mật/quyền riêng tư.
- Không chuyển hướng thông báo tới địa chỉ do request tự ý truyền lên.
- Giữ **tham chiếu an toàn hoặc bản chụp được bảo vệ** của địa chỉ nhận đã tin cậy tại thời điểm sự kiện, tránh worker đọc email mới rồi gửi sai người.
- Nếu địa chỉ cũ không còn thuộc quyền kiểm soát của chủ tài khoản, cần quy trình cập nhật/thu hồi kênh có xác minh, không mặc định mọi địa chỉ lịch sử đều còn phù hợp mãi mãi.

**Đánh đổi quyền riêng tư:** gửi tới email cũ có thể làm lộ thông tin tài khoản cho người hiện sở hữu địa chỉ được tái cấp hoặc người khác dùng chung hộp thư. Cần áp dụng chính sách thời gian lưu, xác minh quyền sở hữu và đánh giá rủi ro của hệ thống; không coi việc gửi mọi địa chỉ cũ là mặc định an toàn tuyệt đối.

## 5. Nội dung thông báo: đủ hữu ích nhưng không lộ bí mật

Một thông báo tốt trả lời được **sự kiện gì xảy ra, vào lúc nào, người nhận nên làm gì nếu không phải mình**, nhưng không đưa bí mật vào email/SMS/push.

### Nên có

- Tên dịch vụ chính thức và mô tả ngắn: “Mật khẩu tài khoản của bạn đã được thay đổi”.
- **Thời điểm sự kiện thực sự hoàn tất** (có múi giờ hoặc hiển thị UTC rõ ràng), không dùng thời điểm worker gửi email làm thời điểm đổi.
- Mô tả nguồn thay đổi ở mức đã xác thực, chẳng hạn “trong phần cài đặt bảo mật” hoặc “qua quy trình đặt lại mật khẩu”.
- Hướng dẫn nếu không phải người nhận: **truy cập ứng dụng/trang web chính thức bằng đường quen thuộc**, kiểm tra phiên đăng nhập và dùng quy trình bảo vệ tài khoản.
- Kênh hỗ trợ chính thức và mã tham chiếu sự kiện **không phải token bí mật** nếu cần phục vụ chăm sóc khách hàng.
- Ngôn ngữ dễ hiểu, có thể hiển thị được trên mobile và dễ tiếp cận.

### Không nên có

- Mật khẩu cũ hoặc mới, **kể cả che bớt** (ví dụ “bắt đầu bằng Ab…”).
- Hash Argon2id/bcrypt/scrypt/PBKDF2, salt, pepper, API key, mã OTP hoặc reset token.
- Liên kết reset có chứa token được tự tạo **chỉ để đặt vào thông báo đã đổi thành công**.
- Địa chỉ IP chính xác, vị trí GPS, user agent đầy đủ hoặc thông tin thiết bị nhạy cảm nếu không cần thiết và chưa được đánh giá quyền riêng tư.
- Thông tin định danh vượt mức cần thiết, như số giấy tờ tùy thân, toàn bộ email khác, số điện thoại hoặc dữ liệu tài chính.
- Yêu cầu “trả lời email này bằng mật khẩu/OTP để xác nhận” hoặc đe dọa giả mạo kiểu “bắt buộc nhấn link ngay để không bị khóa tài khoản”.

### Ví dụ thông báo email bằng tiếng Việt

> **Tiêu đề:** Thông báo bảo mật: mật khẩu tài khoản đã thay đổi
>
> Mật khẩu của tài khoản trên Dịch vụ đã được thay đổi thành công lúc **14:35, ngày 29/11/2026 (GMT+7)**.
>
> Nếu bạn thực hiện thao tác này, bạn không cần làm gì thêm.
>
> Nếu bạn **không** thực hiện, hãy mở ứng dụng hoặc tự nhập địa chỉ website chính thức của dịch vụ, truy cập mục **Bảo mật tài khoản** để xem các phiên đăng nhập, thực hiện khôi phục tài khoản và liên hệ hỗ trợ nếu cần.
>
> Để bảo vệ bạn, chúng tôi **không bao giờ yêu cầu gửi mật khẩu hoặc mã OTP qua email**.
>
> Mã tham chiếu: `SEC-EVT-EXAMPLE-001` *(giá trị giả lập)*.

Thời gian và mã tham chiếu trên là **dữ liệu minh họa**, không phải sự kiện thực. Trong ứng dụng, template cần lấy thời gian từ event đã commit và định dạng theo locale/timezone người dùng hoặc ghi rõ UTC.

### Ví dụ push notification

```text
Tiêu đề: Có thay đổi bảo mật
Nội dung: Mật khẩu tài khoản đã được thay đổi.
          Nếu không phải bạn, hãy mở ứng dụng để kiểm tra.
```

Push nên tránh hiển thị quá nhiều dữ liệu vì có thể bị đọc trên màn hình khóa. Không dùng push payload làm nơi vận chuyển password hash, reset token hoặc secret.

## 6. Giảm nguy cơ phishing từ chính thông báo

Email “mật khẩu vừa thay đổi” là chủ đề mà kẻ tấn công dễ mạo danh. Một thiết kế tốt cần giảm khả năng người dùng nhấp vào liên kết giả.

Các thực hành nên áp dụng:

1. **Tên người gửi và miền gửi chính thức** nhất quán; cấu hình email authentication như SPF, DKIM và DMARC theo hạ tầng gửi thư của tổ chức.
2. Không nhúng đường dẫn rút gọn hoặc URL chuyển hướng không được kiểm soát.
3. Nếu có liên kết hỗ trợ, dùng **HTTPS trên tên miền thuộc quyền kiểm soát và allowlist**, tránh URL do người dùng hoặc event payload tự đặt.
4. Không yêu cầu mật khẩu, mã OTP hoặc dữ liệu khôi phục qua email, chat hoặc điện thoại.
5. Hướng dẫn người dùng **tự mở ứng dụng hoặc nhập URL chính thức** nếu nghi ngờ email.
6. Nội dung, kiểu chữ và thương hiệu phải nhất quán; nhưng **logo đẹp không phải bằng chứng email thật**.
7. Nếu muốn cung cấp nút “Đây không phải tôi”, không nên biến nó thành **đường đổi mật khẩu hoặc đảo ngược thay đổi chỉ bằng một nhấp chuột** không xác thực.

Nút “Không phải tôi” có thể mở trang hướng dẫn bảo mật chính thức. Nếu có quy trình khôi phục tự động, nó cần **chứng minh quyền sở hữu và bảo vệ chống lạm dụng riêng**, tránh tạo đường chiếm tài khoản mới.

## 7. Thời điểm gửi: sự kiện phải phản ánh dữ liệu đã commit

Đây là quy tắc quan trọng nhất trong triển khai:

**Chỉ phát hành sự kiện “đổi mật khẩu thành công” sau khi trạng thái credential mới đã được commit thành công**, hoặc ghi event vào cùng giao dịch như thay đổi credential.

Nếu ứng dụng gửi email trước rồi DB transaction rollback, người dùng nhận thông báo sai. Nếu DB commit rồi chương trình crash trước bước gửi email, thông báo có thể bị mất. Giải pháp phổ biến là **transactional outbox**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth service
    participant D as Database
    participant W as Outbox worker
    participant M as Nhà cung cấp gửi thư

    U->>A: Yêu cầu đổi mật khẩu
    A->>A: Tái xác thực / MFA / validate / tạo hash mới
    A->>D: Transaction: cập nhật credential + security event/outbox
    D-->>A: Commit thành công
    A-->>U: Đổi mật khẩu thành công
    W->>D: Đọc outbox sự kiện đã commit
    W->>M: Gửi thông báo với idempotency key (nếu hỗ trợ)
    M-->>W: Kết quả chấp nhận/gửi
    W->>D: Cập nhật trạng thái delivery / retry nếu cần
```

**Transaction DB không bao gồm việc gửi email qua Internet.** Không nên giữ transaction/lock DB mở trong lúc gọi API nhà cung cấp email. Việc gửi bất đồng bộ làm giảm độ trễ của đổi mật khẩu và cho phép retry độc lập.

### Những thay đổi cần đồng bộ về mặt bảo mật

Cùng với cập nhật password verifier, hệ thống thường cần:

- Tăng **credential version** hoặc cập nhật `password_changed_at`.
- Xác lập chính sách thu hồi/tiếp tục phiên hiện có.
- Ghi **audit/security event** và **notification outbox** một cách bền vững.
- Duy trì ràng buộc giao dịch chống race giữa hai yêu cầu đổi/reset mật khẩu.

Nếu session revocation phụ thuộc vào một cơ sở dữ liệu hoặc dịch vụ khác, hệ thống cần cơ chế nhất quán/đồng bộ rõ. Chỉ phát hành email không thay cho việc thu hồi phiên khi chính sách yêu cầu.

## 8. Transactional outbox: tránh mất hoặc gửi sai thông báo

### 8.1. Thiết kế dữ liệu minh họa

```text
accounts:
  account_id
  password_verifier
  credential_version
  password_changed_at
  session_version

security_events:
  event_id
  account_id
  event_type
  occurred_at
  actor_type
  correlation_id

notification_outbox:
  event_id
  template_id
  recipient_ref_or_protected_snapshot
  delivery_channel
  status                    # pending / processing / sent / failed
  attempt_count
  next_attempt_at
  created_at
```

Đây là **schema khái niệm**, không phải bảng có thể áp dụng nguyên vẹn vào mọi hệ quản trị. Trong hệ thống đa tenant, cần thêm ràng buộc tenant/account phù hợp. Không ghi plaintext password, reset token hoặc hash vào event payload. Tham chiếu người nhận phải được lấy từ **kênh đã xác minh**, không từ dữ liệu tùy ý của request.

Một event có **ID bất biến** giúp deduplicate giữa outbox, queue và nhà cung cấp gửi. Cần tách:

- **Security event:** khẳng định sự kiện đổi mật khẩu đã commit, dùng cho audit.
- **Delivery state:** thư đã được tạo/gửi/chấp nhận/chuyển phát hay thất bại; đây là trạng thái của hệ thống thông báo, không phải của mật khẩu.

Không ghi `status=sent` đồng nghĩa người dùng đã **nhận và đọc** thông báo. Nhà cung cấp email có thể chấp nhận yêu cầu gửi nhưng thư vẫn bị lọc spam, trì hoãn hoặc bounce.

### 8.2. Pseudocode cập nhật nguyên tử

```text
change_password(account, old_password, new_password, auth_context):
    require_current_authenticated_session(auth_context)
    require_recent_reauthentication_or_approved_step_up(auth_context)
    require_csrf_protection_for_browser_flows()
    enforce_rate_limit_and_password_input_policy()

    current = load_credential_with_version(account)
    require(verify_password(current.verifier, old_password))
    require(new_password_satisfies_policy(new_password))
    require(new_password_is_not_same_as_current_if_policy_requires())

    new_verifier = argon2id_hash(new_password, fresh_salt, approved_m_t_p)
    trusted_recipient = snapshot_verified_security_channel(account)
    event_id = create_unique_event_id()

    BEGIN TRANSACTION
        # Kiểm tra credential vẫn là bản đã verify.
        changed = update_credential_if_version_matches(
            account, current.version, new_verifier,
            increment_credential_version=True,
            update_session_revocation_state=True
        )
        if not changed:
            ROLLBACK
            raise CredentialChangedConcurrently

        insert_security_event(
            event_id, account, type="password.changed.by_user",
            occurred_at=database_timestamp(), actor=auth_context.actor
        )
        insert_notification_outbox(
            event_id, template="password-change-success",
            recipient=trusted_recipient,
            status="pending"
        )
    COMMIT

    return "password_change_committed"
```

**Pseudocode không chạy trực tiếp.** Bước xác minh mật khẩu cũ và tạo hash mới nên diễn ra **ngoài transaction khóa DB dài**, còn bước cập nhật phải có **compare-and-swap** theo credential version để ngăn trạng thái cũ ghi đè mật khẩu mới. Đối với kênh nhận, nếu snapshot được đọc trước transaction thì cần kiểm tra lại phiên bản/kênh trong cùng transaction hoặc dùng ràng buộc phù hợp để tránh gửi sang địa chỉ sai khi email thay đổi đồng thời.

`database_timestamp()` tượng trưng cho thời gian sự kiện được ghi nhận nhất quán; hệ thống cần lưu UTC hoặc timestamp có offset chuẩn, định dạng giờ địa phương chỉ khi render thông báo.

### 8.3. Vì sao outbox tốt hơn “commit rồi gọi send()”?

Xét ba tình huống:

| Thiết kế | Sự cố | Hậu quả |
| --- | --- | --- |
| Gửi email **trước commit** | DB rollback | Thông báo sai rằng mật khẩu đã đổi |
| Commit DB rồi gọi send trực tiếp | Service crash giữa hai bước | Mật khẩu đổi nhưng có thể mất thông báo |
| Commit credential và outbox **cùng transaction** | Service crash sau commit | Outbox còn sự kiện để worker gửi sau |

Outbox không bảo đảm “gửi chính xác một lần” trên toàn hệ thống mạng. Worker có thể gửi thành công rồi crash trước khi đánh dấu `sent`, dẫn tới **gửi lại**. Vì vậy phải thiết kế **at-least-once delivery**, ID bền vững, retry có giới hạn và giảm trùng lặp.

## 9. Retry, idempotency và thứ tự thông báo

### Retry an toàn

Worker nên:

1. Lấy một batch event `pending` đã commit với lease/lock phù hợp.
2. Kiểm tra channel/template và bảo đảm ID sự kiện có thật.
3. Tạo nội dung từ **dữ liệu sự kiện đáng tin**, không dùng mật khẩu hoặc request body gốc.
4. Gọi nhà cung cấp với **idempotency key ổn định** nếu nhà cung cấp hỗ trợ.
5. Ghi trạng thái nhận từ nhà cung cấp, lịch thử tiếp theo hoặc lỗi.
6. Dùng exponential backoff có jitter, giới hạn số lần retry, dead-letter queue và cảnh báo khi vượt ngưỡng.

Không giả định `HTTP 200` từ provider chứng minh người nhận đã đọc email; thường nó chỉ cho biết yêu cầu gửi đã được tiếp nhận.

### Idempotency nhiều lớp

- **Thay mật khẩu:** retry của request đổi mật khẩu không được tạo nhiều lần thay đổi không cần thiết hoặc bỏ qua xác minh; thiết kế key/idempotency cho lệnh đổi mật khẩu phải có bảo vệ riêng.
- **Security event:** mỗi lần thay đổi credential thực sự nên có một `event_id` duy nhất.
- **Delivery attempt:** dùng `event_id + channel + recipient_ref + template_version` làm cơ sở xác định thông báo logic khi phù hợp.
- **Provider:** nếu hỗ trợ idempotency key, truyền key nhất quán. Nếu không hỗ trợ, vẫn phải chấp nhận khả năng gửi trùng và giám sát.

Thông báo gửi trùng có thể gây phiền nhưng **không được phép** tạo thêm thay đổi mật khẩu, token xác thực hoặc khôi phục tự động.

### Thứ tự

Hai lần thay đổi mật khẩu có thể xảy ra liên tiếp. Email của sự kiện sau có thể đến **trước** email sự kiện trước vì retry hoặc mạng. Vì thế phải ghi **thời điểm sự kiện gốc** rõ ràng và tránh lời văn “đây là mật khẩu hiện tại” hoặc “phiên hiện tại chắc chắn đã được thu hồi” nếu không có dữ liệu để chứng minh.

Ví dụ:

```text
Sự kiện E1: mật khẩu thay đổi lúc 09:10 (email bị chậm)
Sự kiện E2: mật khẩu thay đổi lúc 09:15 (email gửi nhanh)

Người dùng có thể nhận E2 trước E1.
Nội dung nên ghi: "Đã có lần thay đổi lúc 09:10/09:15",
không dùng thứ tự hộp thư để kết luận trạng thái credential mới nhất.
```

## 10. Đổi mật khẩu phải đi cùng bảo vệ phiên

Thông báo chỉ nói người dùng biết một thay đổi. Hệ thống còn phải quyết định **phiên nào được tiếp tục dùng** sau thay đổi.

Có thể áp dụng theo chính sách:

- Thu hồi **các phiên và refresh token khác** sau khi người dùng chủ động đổi mật khẩu.
- Giữ phiên hiện tại đã qua step-up hoặc yêu cầu đăng nhập lại, tùy mức rủi ro và UX đã thiết kế.
- Với **reset mật khẩu** hoặc thay đổi bị nghi chiếm quyền, xem xét thu hồi rộng hơn và yêu cầu xác thực lại.
- Tăng `session_version`/`credential_version`, kiểm tra tại nơi cấp token và các request cần bảo vệ; token tự chứa không được kiểm tra trạng thái có thể tiếp tục hợp lệ tới khi hết hạn.
- Không quên mobile app, browser lâu không dùng, token làm mới và các cơ chế đăng nhập tự động.

Nếu email viết “Chúng tôi đã đăng xuất tất cả thiết bị” nhưng hệ thống **chưa thực sự thu hồi**, đó là thông báo sai và có thể gây cảm giác an toàn giả. Chỉ tuyên bố những bảo vệ đã được thực thi và có thể xác minh.

### Luồng đổi mật khẩu khác reset mật khẩu

| Thuộc tính | Đổi mật khẩu khi đang đăng nhập | Reset qua quên mật khẩu |
| --- | --- | --- |
| Điểm bắt đầu | Có phiên đăng nhập | Có yêu cầu khôi phục |
| Cơ sở xác thực | Thường mật khẩu hiện tại và/hoặc tái xác thực/step-up | Token reset entropy cao, hết hạn và một lần dùng theo chính sách |
| Hash mới | Password KDF hiện hành, salt mới | Password KDF hiện hành, salt mới |
| Notification | “Đã thay đổi mật khẩu” | “Đã đặt lại mật khẩu” |
| Bảo vệ phiên | Thu hồi/giữ theo chính sách đổi mật khẩu | Đánh giá thu hồi phiên mạnh hơn |
| Nếu không phải người dùng | Tài khoản có thể đang bị chiếm | Kênh khôi phục có thể bị chiếm; cần phản ứng nhanh |

Kẻ tấn công không nên có thể dùng một email thông báo như **reset token mới**. Thông báo thành công không chứa khả năng tự động đảo ngược thao tác.

## 11. Nội dung và chiến lược khi người nhận nói “không phải tôi”

Một thông báo hữu ích phải dẫn tới quy trình **khôi phục an toàn** chứ không đưa người nhận vào một đường xác thực yếu khác.

### Phản ứng có thể đề xuất

1. Mở ứng dụng hoặc tự nhập website chính thức, không nhập mật khẩu vào trang từ link đáng ngờ.
2. Kiểm tra hoạt động bảo mật và các phiên đăng nhập nếu còn quyền truy cập.
3. Sử dụng **luồng khôi phục tài khoản chính thức** nếu không đăng nhập được; không yêu cầu support cung cấp mật khẩu gốc.
4. Thu hồi phiên bất thường, đổi mật khẩu qua kênh đáng tin, rà soát MFA/phương thức khôi phục và thông tin liên hệ.
5. Liên hệ bộ phận hỗ trợ qua địa chỉ đã biết; cung cấp **mã tham chiếu sự kiện không nhạy cảm** nếu cần.

### Những việc hệ thống không nên cho phép

- Chỉ cần biết `event_id` trong email để hoàn tác password change.
- Một liên kết “đổi lại mật khẩu cũ” không có xác thực và token được bảo vệ.
- Dùng email là yếu tố duy nhất để vượt qua toàn bộ chính sách MFA mà không có mô hình phục hồi được đánh giá.
- Gửi mật khẩu mới, mã khôi phục hoặc token qua phản hồi email.
- Tự động khóa vĩnh viễn tài khoản chỉ vì ai đó báo cáo hoặc bấm “không phải tôi” mà thiếu bước xác minh, tạo nguy cơ bị đối phương quấy rối/DoS.

**Không nên hứa rằng người dùng sẽ khôi phục ngay lập tức** nếu quy trình có xác minh bổ sung, thời gian chờ hoặc các điều kiện bảo vệ tài khoản đặc quyền.

## 12. Thông báo và tính riêng tư của người dùng

Bảo mật không chỉ là chọn thuật toán KDF. Bản thân thông báo có thể tiết lộ rằng ai đó có tài khoản hoặc đã thực hiện hành động nhạy cảm.

### Giảm dữ liệu hiển thị

| Dữ liệu | Có nên gửi? | Lý do |
| --- | --- | --- |
| Sự kiện “mật khẩu đã đổi” | Có, cho kênh được phép | Mục đích chính của thông báo |
| Thời điểm với múi giờ rõ | Thường có | Giúp người dùng đối chiếu hoạt động |
| Tên dịch vụ và vùng cài đặt | Có thể | Tạo ngữ cảnh |
| IP và vị trí suy đoán chính xác | Thận trọng | Có thể sai, lộ riêng tư và tạo tin tưởng giả |
| Loại thiết bị/trình duyệt tổng quát | Chỉ khi đáng tin, hữu ích và được phê duyệt | User agent có thể giả mạo |
| Mật khẩu cũ/mới hoặc gợi ý mật khẩu | **Không** | Làm lộ bí mật |
| Password hash, salt, pepper | **Không** | Không cần cho người nhận; hash là dữ liệu nhạy cảm |
| Reset token/mã OTP | **Không** trong thông báo hoàn tất | Tạo rủi ro chiếm quyền |
| Mã sự kiện không chứa secret | Có thể | Hỗ trợ tra cứu nội bộ có phân quyền |

Đối với email chung, điện thoại có thông báo màn hình khóa hoặc một kênh dùng chung trong gia đình/doanh nghiệp, có thể dùng thông điệp **ngắn và ít dữ liệu**. Hệ thống phải có chính sách bảo vệ PII, retention và quyền truy cập vào lịch sử notification.

### Chú ý khi đổi địa chỉ email

Khi email bảo mật vừa thay đổi, quyết định gửi tới địa chỉ cũ hay mới cần có **quy tắc đã xác định**; không dựa trên việc worker đọc “email mới nhất” tại thời điểm gửi. Nếu chọn giữ bản chụp email cũ cho một sự kiện bảo mật, phải bảo vệ bản chụp (mã hóa/quyền truy cập/TTL) vì nó cũng là dữ liệu cá nhân.

## 13. Chống spam và không tạo điểm tấn công mới

Thông báo đôi khi bị lạm dụng để quấy rối, làm đầy hộp thư hoặc xác định tài khoản có tồn tại.

### Các nguy cơ

- Kẻ tấn công gửi hàng loạt yêu cầu **sai mật khẩu cũ**, hy vọng ứng dụng gửi mỗi lần một email “đổi mật khẩu”.
- Client tự điền `notify_email` để chuyển thư tới nạn nhân không liên quan.
- Endpoint reset không kiểm soát số lần gửi email, cho phép abuse hoặc mail bombing.
- Một hàng đợi bị retry liên tục tạo nhiều thông báo cho cùng sự kiện.
- Nội dung email phản ánh trực tiếp username/display name chưa được escape, dẫn tới injection trong HTML/template.
- Thông báo chứa URL do người dùng cung cấp, dẫn người nhận tới trang phishing.
- Một event không được xác thực phát hành ngoài luồng commit rồi gửi cảnh báo giả.

### Kiểm soát

1. Gửi **success notification** chỉ từ **sự kiện credential commit đáng tin**, không từ một request thất bại.
2. Rate limit ở đường đổi/reset và hệ thống thông báo; không được để rate limit thông báo làm mất vĩnh viễn **security event gốc**.
3. Sanitize/escape dữ liệu động trong email HTML; sử dụng template được version hóa và allowlist URL.
4. Không cho client chọn kênh nhận thành công tùy ý; tham chiếu từ dữ liệu tài khoản đã xác minh.
5. Hạn chế retry, deduplicate và cảnh báo backlog/nhà cung cấp gửi lỗi.
6. Tách các cảnh báo **nỗ lực bất thường** khỏi thông báo thành công để không gây hoang mang và không tạo công cụ spam dễ dùng.
7. Đánh giá chống enumeration trên cả response, thời gian, tần suất email và side effects.

Với người dùng thực hiện đổi mật khẩu nhiều lần liên tiếp, có thể cần **gom hoặc xếp thứ tự thông báo** vì UX, nhưng không được xóa dấu vết audit của từng lần đổi thành công. Việc gom có thể làm mất khả năng đối chiếu thời điểm; nên có chính sách rõ và giữ bản ghi sự kiện độc lập.

## 14. Xử lý lỗi gửi thông báo

Một điểm cần thống nhất với sản phẩm: **mật khẩu đã đổi thành công thì lỗi email không có nghĩa mật khẩu chưa đổi**.

| Sự cố | Trạng thái credential | Cách xử lý thông báo |
| --- | --- | --- |
| DB transaction rollback | Chưa đổi | **Không phát hành** sự kiện thành công |
| DB commit + outbox thành công, mail provider tạm lỗi | Đã đổi | Retry/backoff, theo dõi backlog; không rollback mật khẩu |
| Worker crash trước khi gửi | Đã đổi | Event vẫn pending để worker khác xử lý |
| Worker gửi rồi crash trước khi đánh dấu sent | Đã đổi | Có thể gửi trùng; idempotency/dedup nếu có |
| Địa chỉ email bounce | Đã đổi | Đánh dấu delivery thất bại, áp dụng kênh dự phòng đã được phép |
| User không đọc hoặc thư vào spam | Đã đổi | Không được mặc định “người dùng đã biết”; có thể cho xem lịch sử trong ứng dụng |
| Địa chỉ liên hệ đã đổi trong lúc queue | Đã đổi | Gửi theo recipient snapshot/ref được xác minh theo chính sách |
| Provider nhận yêu cầu, trạng thái delivery chưa rõ | Đã đổi | Không tuyên bố “delivered”; theo dõi receipt khi có |

Ở UI, có thể hiện “Mật khẩu đã được cập nhật. Chúng tôi sẽ gửi thông báo tới kênh bảo mật đã đăng ký.” **Chỉ nói “đã gửi email” khi hệ thống thực sự có dữ liệu xác nhận chấp nhận gửi**, và ngay cả khi đó không đồng nghĩa đã giao đến hộp thư.

Nếu notification service lỗi kéo dài, cần alert cho đội vận hành; có thể cân nhắc biện pháp kiểm soát rủi ro hoặc hỗ trợ tài khoản bị thay đổi đáng ngờ, nhưng không tự hồi phục mật khẩu cũ bằng cách giải mã hash hay giữ một bản rõ dự phòng.

## 15. Quan hệ với password hashing và tham số chi phí

Thông báo và password hashing phục vụ hai vai trò khác nhau:

- **Password KDF** bảo vệ bộ xác minh trong DB trước dò đoán ngoại tuyến bằng salt và work factor.
- **Notification** giúp phát hiện sự kiện thay credential; không làm một mật khẩu yếu trở nên khó đoán.
- **Session controls/MFA** bảo vệ đường đăng nhập và giảm tác động của mật khẩu bị lộ hoặc phiên bị chiếm.
- **Audit event** tạo chứng cứ nội bộ về thay đổi; không thay thế việc gửi thông báo tới chủ tài khoản.

Khi đổi mật khẩu hợp lệ, hệ thống nên tạo **một password verifier mới** bằng thuật toán được phê duyệt và salt mới:

| Thuật toán | Khi tạo mật khẩu mới | Chú ý |
| --- | --- | --- |
| **Argon2id** | Thường ưu tiên khi thư viện và môi trường hỗ trợ | Benchmark `m/t/p`, giới hạn RAM/KDF concurrent |
| **scrypt** | Phương án memory-hard nếu cần | Benchmark `N/r/p`, kiểm soát RAM |
| **bcrypt** | Tương thích với hệ thống hiện có hoặc ràng buộc kỹ thuật | Cost phù hợp, chú ý giới hạn 72 **byte** và Unicode |
| **PBKDF2-HMAC** | Khi yêu cầu tương thích/tuân thủ cụ thể | PRF, iterations và salt; không memory-hard |
| **SHA-256 trực tiếp** | **Không dùng** làm verifier mật khẩu | Quá nhanh trước offline guessing |

**Thông báo không được chứa kết quả KDF.** Salt có thể công khai trong record, nhưng không có lý do nghiệp vụ để đưa password verifier ra email. Pepper phải giữ riêng ngoài DB và hoàn toàn không có trong thông báo.

### Work factor không dùng để tạo ra delay gửi email

Việc tăng `m/t/p` hay số vòng PBKDF2 chỉ tác động chi phí **hash/verify**. Notification worker không cần chạy KDF để gửi email. Không dùng `sleep` hoặc một lần Argon2id giả để trì hoãn thông báo nhằm “chống spam”; hãy áp dụng điều tiết và queue phù hợp.

## 16. Ví dụ phân lớp: command, event và notification

Ví dụ kiến trúc Python-like sau **chỉ là pseudocode**, trình bày việc tách nhiệm vụ. Các đối tượng `credential_store`, `event_store`, `outbox`, `security_policy`, `mail_provider` cần có implementation riêng.

```python
def change_password_command(account_id, old_password, new_password, session):
    security_policy.require_active_session(session, account_id)
    security_policy.require_recent_step_up(session)
    security_policy.require_request_integrity(session)
    security_policy.check_rate_limit(account_id, session)
    security_policy.check_new_password_policy(new_password)

    snapshot = credential_store.load(account_id)
    if not password_verifier.verify(snapshot.verifier, old_password):
        raise AuthenticationRejected()

    # Không log old_password hoặc new_password.
    new_hash = password_verifier.create_argon2id(
        new_password,
        fresh_random_salt=True,
        policy="current",
    )

    # Cần kênh thông báo đã xác minh và ràng buộc version.
    recipient = notification_directory.trusted_channel_snapshot(account_id)
    event_id = event_ids.new()

    with database.transaction() as tx:
        updated = credential_store.compare_and_swap(
            tx=tx,
            account_id=account_id,
            expected_version=snapshot.credential_version,
            new_verifier=new_hash,
            increment_credential_version=True,
            update_session_revocation_state=True,
        )
        if not updated:
            raise ConcurrentCredentialChange()

        event_store.append(
            tx=tx, event_id=event_id, account_id=account_id,
            event_type="password.changed.by_user",
            occurred_at=tx.database_time(),
        )
        outbox.enqueue(
            tx=tx, event_id=event_id,
            template_id="password-change-success-v1",
            trusted_recipient=recipient,
        )

    return {"status": "changed", "event_id": event_id}


def notification_worker(outbox_item):
    # Chỉ event đã commit và recipient tin cậy được phép dùng.
    event = event_store.load_committed(outbox_item.event_id)
    message = templates.render_password_changed(
        event_time=event.occurred_at,
        locale=notification_preferences.locale(event.account_id),
        reference_id=event.public_reference_id,
    )
    mail_provider.send(
        recipient=outbox_item.protected_recipient,
        message=message,
        idempotency_key=outbox_item.event_id,
    )
    outbox.mark_delivery_attempt(outbox_item, outcome="provider_accepted")
```

### Những lưu ý bắt buộc nếu chuyển thành code thật

- Pseudocode chưa giải quyết tất cả cách bảo vệ race khi email thay đổi đồng thời. Cần **ràng buộc phiên bản của trusted channel** và/hoặc chụp lại trong transaction.
- Nếu `old_password` của tài khoản legacy bcrypt từng bị cắt 72 byte, phải xác minh theo **chính sách legacy** có kiểm soát; không coi suffix chưa được xác minh là đúng khi tạo mật khẩu mới.
- Không gửi email ở bên trong `database.transaction()`.
- Worker phải có cơ chế lease/lock, retry, deduplication, xử lý lỗi provider, backoff, DLQ và khả năng gửi trùng; code trên chưa thể hiện đầy đủ.
- Tránh hiển thị `event_id` nội bộ nếu ID này có thể tiết lộ cấu trúc hệ thống hoặc bị dùng sai như quyền truy cập. Có thể ánh xạ một **mã tham chiếu công khai không phải secret**.
- Thứ tự cấp phiên/MFA phải theo chính sách; ví dụ không chứa toàn bộ luồng HTTP/authentication.
- Tài khoản có thể bị chiếm session nên **recent reauth/step-up thực chất** quan trọng hơn việc chỉ tin `is_logged_in`.

## 17. Trường hợp biên trong vận hành thực tế

### 17.1. Người dùng tự đổi mật khẩu rồi đóng trình duyệt

Nếu credential và outbox đã commit, notification worker **vẫn phải gửi** mà không phụ thuộc phiên HTTP còn tồn tại. Không gắn sự kiện chỉ trong bộ nhớ của request.

### 17.2. Thao tác đổi mật khẩu thành công nhưng response HTTP timeout

Client có thể không nhận được phản hồi dù DB đã commit. Nếu client retry, hệ thống cần xử lý xung đột/idempotency theo chính sách; **không gửi thông báo thành công mới** nếu không có một thay đổi credential mới thực sự.

### 17.3. Đổi mật khẩu và đổi email gần đồng thời

Nếu worker lấy email tại lúc gửi, có thể gửi tới email **mới chưa xác minh** hoặc bỏ quên kênh bảo mật đã đăng ký lúc thay đổi. Cần xử lý snapshot/reference, kiểm tra version và chính sách kênh cũ/mới.

### 17.4. Tài khoản bị khóa hoặc đình chỉ

Một lần đổi mật khẩu được phép hay không phải do **authorization policy**, không do notification service quyết định. Nếu thay đổi được commit trong luồng hỗ trợ/quản trị hợp lệ, template nên nói rõ loại thay đổi ở mức được phép; không tuyên bố “bạn đã tự thực hiện”.

### 17.5. Không còn kênh nhận khả dụng

Nếu người dùng mất quyền truy cập email và không có kênh dự phòng, không vì thế mà gửi thông báo vào một địa chỉ chưa xác minh do request đề xuất. Lưu security event bền vững, dùng các kênh đáng tin còn khả dụng, và áp dụng quy trình khôi phục/chỉnh sửa contact riêng.

### 17.6. Một người đổi mật khẩu trên nhiều thiết bị

Hai yêu cầu có thể dùng credential snapshot cũ. **Compare-and-swap** giúp một yêu cầu không ghi đè mật khẩu vừa đổi bởi yêu cầu khác. Mỗi lần commit thành công tạo một event riêng; request thất bại do version conflict không được tạo success notification.

### 17.7. Thông báo được giao trễ nhiều giờ

Email cần ghi **thời điểm thay đổi** (event timestamp), không phải chỉ thời điểm gửi. Điều này giúp người dùng hiểu thông báo là của sự kiện nào và giảm nhầm lẫn khi có nhiều lần thay đổi.

### 17.8. Đổi mật khẩu do nhân viên hỗ trợ

Không được dựa vào việc nhân viên đã đăng nhập trang admin để bỏ mọi điều kiện phê duyệt. Tùy vai trò, quy trình có thể bắt buộc dual control, audit, reset bắt buộc ở lần đăng nhập tiếp và thông báo theo template riêng. **Không cung cấp mật khẩu gốc hoặc mật khẩu mới qua email hỗ trợ**.

## 18. Ma trận kiểm thử chức năng và bảo mật

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Đổi mật khẩu hợp lệ, DB commit | Sinh một security event và outbox item tương ứng |
| Mật khẩu cũ sai hoặc thiếu step-up | Không cập nhật verifier, **không** gửi thông báo “đã đổi” |
| Chính sách mật khẩu mới không đạt | Không commit, không phát sinh success notification |
| Lỗi transaction trước commit | Không tồn tại event thành công |
| Commit DB thành công nhưng mail provider lỗi | Mật khẩu mới vẫn có hiệu lực, outbox chờ retry |
| Service crash ngay sau commit | Worker vẫn tìm được outbox event |
| Worker gửi xong rồi crash trước ACK | Retry không tạo thêm password change; xử lý gửi trùng |
| Hai request đổi mật khẩu đua nhau | CAS ngăn ghi đè mật khẩu mới và tạo thông báo sai |
| HTTP timeout khiến client retry | Không tự tạo thêm sự kiện nếu không có thay đổi credential mới |
| Hash cũ được rehash sang Argon2id nhưng password không đổi | Không gửi email “bạn đã đổi mật khẩu” |
| Reset mật khẩu thành công | Gửi thông báo **đặt lại mật khẩu**, phân loại khác yêu cầu reset |
| Yêu cầu reset nhưng token chưa dùng | Không gọi là mật khẩu đã thay đổi |
| Email contact vừa được đổi | Recipient theo kênh đã xác minh và policy snapshot/version |
| Client truyền `notify_email=attacker@example` | Bỏ qua, không cho chọn đích bất kỳ |
| Email verified bị bounce | Ghi delivery failure, cảnh báo/tùy chọn kênh dự phòng được phép |
| Thông báo tới địa chỉ cũ có rủi ro tái cấp | Chính sách retention/ownership bảo vệ quyền riêng tư |
| Nội dung email và push | Không chứa plaintext password, hash, salt, pepper, token, OTP |
| Email có trường tên hiển thị chứa HTML | Render escaped, không thực thi HTML/script hoặc nhúng URL lạ |
| Domain/link hỗ trợ trong template | Chỉ URL chính thức HTTPS từ cấu hình allowlist |
| Sự kiện có timestamp UTC | Hiển thị đúng múi giờ và phân biệt event time/delivery time |
| Provider chấp nhận email nhưng chưa delivered | Không coi “đã nhận/đã đọc”; trạng thái telemetry chính xác |
| Người dùng chọn “không phải tôi” | Chuyển vào luồng bảo vệ/khôi phục có xác thực, không auto-undo |
| Session/refresh token cũ | Thu hồi/giới hạn theo policy; không tuyên bố đã thu hồi khi chưa thực thi |
| Nhiều request sai liên tiếp | Không gửi success email spam; áp dụng rate limit và telemetry |
| Người dùng không tồn tại | Không rò enumeration qua nội dung HTTP/email gửi tới bên thứ ba |
| Tài khoản SSO không có password local | Không tạo password-change event giả |
| Log/tracing/analytics | Không ghi secret, email snapshot không được phép hoặc raw password verifier |
| Worker backlog tăng, lỗi liên tục | Alert, retry/backoff và dead-letter theo ngưỡng |
| Tài khoản đa tenant | Event/recipient/template thuộc đúng tenant và quyền truy cập |

### Kiểm thử bảo mật bổ sung

- **Kiểm thử race**: đồng thời đổi mật khẩu, reset, đổi email, thu hồi phiên và chạy notification worker.
- **Kiểm thử bất đồng bộ**: crash/restart trong khoảng commit–publish, giữa provider ACK–mark sent.
- **Kiểm thử template**: HTML injection, Unicode lạ, địa chỉ URL giả, locale không hỗ trợ và dữ liệu thiếu.
- **Kiểm thử phân quyền**: người dùng A không đổi mật khẩu hoặc kích hoạt thông báo cho B; nhân viên hỗ trợ chỉ được thực hiện luồng đã được phép.
- **Kiểm thử privacy**: kiểm tra email vào hộp thư chia sẻ, push trên lock screen, retention recipient snapshot và dữ liệu audit.
- **Kiểm thử khả năng chịu tải**: số lượng event lớn không làm tắc DB transaction hoặc chiếm tài nguyên KDF, worker có backpressure.
- **Kiểm thử phản hồi sự cố**: mô phỏng đổi mật khẩu trái phép, người dùng nhận thông báo và vào quy trình bảo vệ chính thức.

Không sử dụng email hoặc mật khẩu thật của người dùng làm fixture. Hệ thống kiểm thử nên dùng hộp thư và tài khoản giả được kiểm soát.

## 19. Chỉ số quan sát và cảnh báo

Thông báo có giá trị khi hệ thống vận hành biết được **sự kiện nào đã commit nhưng chưa gửi thành công**.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `password_change_committed_total` | Số lần thay đổi credential thực sự đã commit |
| `password_change_outbox_pending` | Số thông báo bảo mật đang chờ gửi |
| `notification_dispatch_delay_seconds` | Độ trễ từ event commit đến khi provider chấp nhận |
| `notification_delivery_failure_total` | Số lỗi gửi theo provider/kênh hoặc phân loại lỗi |
| `notification_retry_total` | Tần suất retry, phát hiện lỗi kéo dài hoặc idempotency kém |
| `notification_dead_letter_total` | Số event không xử lý được sau giới hạn retry |
| `password_change_unrecognized_reports` | Tín hiệu người dùng báo “không phải tôi”, cần điều tra |
| `credential_version_conflict_total` | Số xung đột khi thay đổi credential |
| `session_revocation_failure_total` | Lỗi thu hồi hoặc đồng bộ trạng thái phiên |
| `password_change_alert_latency` | Thời gian từ thay đổi đến lúc thông báo được gửi/chấp nhận |

Các chỉ số nên được gắn **correlation ID/event ID không nhạy cảm**, không gắn mật khẩu, hash hoặc token làm nhãn metric. Tránh dùng email đầy đủ làm label vì gây lộ PII và cardinality quá lớn.

**Không bịa một ngưỡng SLA chung**. Ngưỡng cảnh báo cần được xác định theo mức quan trọng của dịch vụ và kênh: ví dụ outbox backlog tăng liên tục, thư bảo mật chậm đáng kể so với mục tiêu tổ chức hoặc tỷ lệ lỗi provider tăng bất thường.

Nếu dùng nhiều phương tiện (email + push), theo dõi trạng thái từng kênh thay vì chỉ một cờ “sent” chung.

## 20. Các sai lầm thường gặp

| Sai lầm | Vấn đề | Cách khắc phục |
| --- | --- | --- |
| Gửi thông báo khi request bắt đầu | DB có thể rollback; người dùng nhận thông báo sai | Phát hành sự kiện từ commit/outbox |
| Gửi email ngay trong DB transaction | Giữ lock lâu, phụ thuộc provider, tăng lỗi | Tách outbox và worker |
| Dùng gửi email thất bại để rollback password change đã commit | Trạng thái người dùng và hệ thống không nhất quán | Credential commit độc lập, retry notification |
| Không có cơ chế khôi phục event khi service crash | Mất thông báo bảo mật | Transactional outbox |
| Mỗi lần retry lại thay đổi password hash | Tạo nhiều thay đổi không có yêu cầu mới | Retry **delivery**, không lặp command thay mật khẩu |
| Gọi rehash bcrypt → Argon2id là đổi mật khẩu | Tạo cảnh báo giả | Phân loại rehash là event nội bộ riêng |
| Gửi tới email do request cung cấp | Có thể gửi cho bên thứ ba hoặc phishing | Dùng kênh verified từ server |
| Gửi tới email mới chưa được xác minh | Kẻ tấn công che thay đổi khỏi chủ tài khoản | Chính sách recipient snapshot và kênh tin cậy |
| Luôn gửi mọi email lịch sử | Có thể lộ thông tin khi địa chỉ đã tái cấp | Giới hạn thời gian, xác minh quyền, chính sách privacy |
| Đưa password hash/OTP trong thông báo | Tăng bề mặt lộ credential | Nội dung sự kiện tối thiểu |
| “Nhấn để hoàn tác” không có xác thực | Tạo đường chiếm tài khoản mới | Quy trình recovery có kiểm soát |
| Tin provider ACK là người dùng đã đọc | Kết luận sai về nhận thức của chủ tài khoản | Tách accepted, delivered, opened (nếu có và phù hợp privacy) |
| Email viết đã đăng xuất thiết bị nhưng server chưa thu hồi | Tạo cảm giác an toàn giả | Chỉ tuyên bố trạng thái đã thực thi |
| Không chống spam tại đường đổi/reset | Dễ bị mail bombing và enumeration | Rate limit, tín hiệu cảnh báo riêng và dedup |
| Không có monitoring/alert cho outbox tồn đọng | Mất khả năng phát hiện thông báo không được gửi | Theo dõi delay, retry, DLQ |
| Coi thông báo là MFA | Không chứng minh người nhận đã cho phép thay đổi | Tái xác thực/step-up trước commit |

## 21. Bài tập tình huống

Một ứng dụng quản lý tài khoản sử dụng Argon2id với salt ngẫu nhiên riêng và tham số đã benchmark. Người dùng có phiên đăng nhập trên laptop và điện thoại. Luồng đổi mật khẩu ở laptop xác minh mật khẩu cũ và MFA, rồi cập nhật hash mới.

Ứng dụng gặp ba sự cố:

- Sau commit DB, nhà cung cấp email tạm thời trả lỗi.
- Người dùng thay đổi email liên hệ gần thời điểm đổi mật khẩu.
- Một nhân viên đề xuất đặt một liên kết “hoàn tác đổi mật khẩu” trong email, chỉ cần nhấp là quay lại mật khẩu cũ.

### Câu hỏi 1. Có nên khôi phục mật khẩu cũ vì email không gửi được?

**Gợi ý:** Không. Nếu DB commit thành công, mật khẩu mới đã có hiệu lực. Cần giữ sự kiện bền vững và retry gửi thông báo; không giải mã hoặc lưu lại mật khẩu cũ.

### Câu hỏi 2. Làm sao bảo đảm thông báo không bị mất khi auth service crash sau commit?

**Gợi ý:** Ghi credential mới và outbox event trong cùng DB transaction. Worker xử lý event đã commit bất đồng bộ; nếu crash, event pending vẫn còn.

### Câu hỏi 3. Nếu email thay đổi trong khi worker đợi gửi, cần lấy địa chỉ nào?

**Gợi ý:** Theo chính sách kênh đã xác minh tại thời điểm sự kiện và ràng buộc version/snapshot. Không đọc tùy tiện “email mới nhất” hoặc địa chỉ từ request; lưu ý quyền riêng tư của email cũ.

### Câu hỏi 4. Vì sao liên kết “hoàn tác” không xác thực nguy hiểm?

**Gợi ý:** Ai đọc/forward được email cũng có thể thao tác thay credential, tạo đường takeover mới. Recovery phải có xác thực và chính sách riêng, không cho phép giải mã password hash để phục hồi mật khẩu cũ.

### Câu hỏi 5. Nếu người dùng đăng nhập sau đổi mật khẩu nhưng phiên điện thoại cũ vẫn hoạt động, email có được viết “tất cả phiên đã bị thu hồi” không?

**Gợi ý:** Không. Thông báo phải phản ánh chính xác chính sách và trạng thái thực tế; cần kiểm tra session/refresh-token revocation và credential version.

### Câu hỏi 6. Nếu hệ thống tự nâng bcrypt hash cũ thành Argon2id khi đăng nhập đúng, có cần gửi “Mật khẩu vừa đổi” không?

**Gợi ý:** Không. Đó là rehash của cùng mật khẩu, không phải sự kiện người dùng chọn bí mật khác.

### Câu hỏi 7. Kẻ tấn công liên tục nhập sai mật khẩu cũ. Có nên gửi success notification cho mỗi lần thử?

**Gợi ý:** Không. Chỉ commit thành công mới sinh success event. Nỗ lực bất thường có thể có cảnh báo khác với rate limit và chính sách chống spam.

## 22. Câu hỏi tự kiểm tra

**1. Thông báo đổi mật khẩu nên phát hành khi nào?**  
Sau khi thay đổi credential thực sự đã commit thành công hoặc khi event được ghi nguyên tử cùng transaction; không ngay lúc người dùng nhấn nút.

**2. Thông báo có thể thay thế yêu cầu nhập mật khẩu hiện tại hoặc MFA khi đổi mật khẩu không?**  
Không. Nó là lớp phát hiện/phản ứng sau sự kiện, không phải chứng minh quyền thao tác.

**3. Vì sao transactional outbox phù hợp hơn gọi email provider trước commit?**  
Vì event và credential được ghi cùng transaction; rollback không tạo thông báo sai và worker có thể retry sau crash.

**4. Nếu mail provider lỗi sau commit, trạng thái mật khẩu nên là gì?**  
Vẫn là mật khẩu mới đã commit; lỗi thông báo được retry/monitor độc lập.

**5. Salt và password hash có nên xuất hiện trong email thông báo không?**  
Không. Salt có thể công khai về mặt mật mã, nhưng email không cần cả salt lẫn password verifier; không tăng bề mặt lộ dữ liệu.

**6. Email tới địa chỉ nào nếu người dùng vừa đổi email?**  
Theo chính sách kênh bảo mật đã xác minh, với snapshot hoặc versioning nhất quán và cân nhắc quyền riêng tư; không tùy tiện dùng trường từ request.

**7. Khi rehash từ bcrypt sang Argon2id mà mật khẩu không đổi, có nên gửi thông báo đổi mật khẩu?**  
Thông thường không. Đó là nâng cấp verifier nội bộ.

**8. Một thông báo “Mật khẩu đã đổi” có chứng minh người nhận đã đọc không?**  
Không. Provider nhận lệnh gửi không đồng nghĩa thư đã được giao hay đọc.

**9. Chỉ cần nhấn nút “Tôi không thực hiện” trong email có đủ để khôi phục tài khoản không?**  
Không. Đường khôi phục phải có xác thực riêng, không thể dựa vào event ID hoặc một nhấp chuột không bảo vệ.

**10. Vì sao cần gắn thông báo với thu hồi phiên?**  
Mật khẩu đã đổi không tự vô hiệu hóa mọi session/refresh token. Phải có chính sách revocation và thực thi nhất quán.

## Ghi nhớ cốt lõi

**Thông báo đổi mật khẩu là tín hiệu bảo mật sau một thay đổi credential đã hoàn tất, không phải bước xác thực hoặc password hashing.** Hãy phát hành nó từ sự kiện **đã commit**, ưu tiên transactional outbox, gửi bất đồng bộ bằng kênh **đã xác minh**, bảo vệ event ID/recipient snapshot và chấp nhận retry/idempotency. Nội dung phải rõ ràng, chống phishing, **không chứa mật khẩu, hash, OTP hay token**, đồng thời cung cấp cách xử lý khi người dùng không nhận ra hành động. Thông báo chỉ có ích khi đi cùng **tái xác thực, MFA, Argon2id hoặc password KDF phù hợp, session revocation, rate limit, quyền truy cập DB và quy trình khôi phục đáng tin cậy**.

## Tài liệu tham khảo

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — tái xác thực cho thao tác nhạy cảm, bảo vệ xác thực, thông báo và giảm user enumeration.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — thiết kế luồng reset, token, thông báo và bảo vệ khôi phục tài khoản.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — quản lý, thu hồi và giới hạn phiên sau sự kiện bảo mật.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — hash mật khẩu bằng Argon2id/scrypt/bcrypt/PBKDF2, salt, pepper, work factor và nâng cấp verifier.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — nguyên tắc quản lý authenticator và thay đổi thông tin xác thực.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — bảo vệ yêu cầu thay đổi trạng thái trong ứng dụng web.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — cơ sở kỹ thuật của thuật toán Argon2id dùng khi tạo password verifier mới.
