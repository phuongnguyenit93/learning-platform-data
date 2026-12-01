# HOTP: bộ đếm và đồng bộ trạng thái

**HOTP (HMAC-Based One-Time Password)** là cơ chế tạo **mã dùng một lần** dựa trên khóa bí mật chung và một **bộ đếm sự kiện**. Thay vì đổi mã theo thời gian như TOTP, HOTP tạo mã mới khi bộ đếm tăng. Một thiết bị dạng token có nút bấm, chẳng hạn, có thể sinh một mã mỗi lần người dùng nhấn nút; bộ xác minh ở phía dịch vụ phải biết **những giá trị bộ đếm nào còn được phép chấp nhận**.

Chính đặc điểm này tạo ra bài toán cốt lõi: **thiết bị của người dùng và bộ xác minh không phải lúc nào cũng tăng bộ đếm cùng lúc**. Nếu người dùng tạo vài mã nhưng không gửi, bộ đếm của thiết bị đã đi trước trong khi bộ đếm của máy chủ vẫn đứng yên. Nếu máy chủ chỉ kiểm tra đúng một vị trí, mã hợp lệ tiếp theo sẽ bị từ chối. Ngược lại, nếu máy chủ chấp nhận quá nhiều vị trí để dễ đăng nhập, xác suất đoán trúng mã và rủi ro vận hành tăng lên.

Bài thuộc chương **Mã dùng một lần** của mô-đun **xác thực đa yếu tố (MFA)**, trình bày nguyên lý HOTP theo **RFC 4226**, ý nghĩa của trạng thái bộ đếm, cửa sổ tìm kiếm (*look-ahead window*), đồng bộ lại, chống phát lại và giới hạn thử mã. Kiến thức áp dụng chung cho thiết bị token, ứng dụng xác thực và dịch vụ định danh, **không phụ thuộc ngôn ngữ lập trình**.

## 1. HOTP dùng những dữ liệu gì?

HOTP cần hai giá trị đầu vào quan trọng:

- **`K` — Shared secret:** khóa bí mật được provision khi gắn authenticator với tài khoản. Thiết bị tạo mã và bộ xác minh phải có khóa tương ứng. Khóa không được gửi kèm mỗi mã OTP.
- **`C` — Counter:** giá trị bộ đếm nguyên không âm, được biểu diễn bằng **8 byte theo thứ tự big-endian** trong phép tính chuẩn. Các bên phải thống nhất giá trị bắt đầu và quy tắc tăng.

Đầu ra là mã gồm **`d` chữ số thập phân**, thông dụng là 6 hoặc 8 chữ số. HOTP là một cơ chế **có trạng thái** ở cả phía thiết bị và bộ xác minh; hai trạng thái liên hệ với nhau nhưng không nhất thiết bằng nhau tại mọi thời điểm.

| Thành phần | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| `K` | Khóa bí mật để tính HMAC | Giá trị ngẫu nhiên mạnh, được bảo vệ ở cả hai bên. |
| `C_device` | Chỉ số dùng để tạo mã tiếp theo ở authenticator | `103`. |
| `C_server` | Chỉ số nhỏ nhất bộ xác minh còn chấp nhận | `100`. |
| `d` | Độ dài mã thập phân | `6` chữ số. |
| `W` | Số vị trí bộ đếm máy chủ sẵn sàng tìm kiếm | `5` vị trí: 100–104. |
| `q` | Số lần thử mã mà chính sách cho phép trong một khoảng/chu kỳ kiểm soát | Giá trị do hệ thống thiết kế theo rủi ro. |

Ở bảng trên, `W` được định nghĩa là **số lượng ứng viên**; nếu `C_server=100` và `W=5` thì máy chủ kiểm tra `100, 101, 102, 103, 104`. Một số tài liệu gọi khoảng tìm kiếm này là tham số `s`. Khi thiết kế hay đọc cấu hình, cần xác nhận **`s` là số vị trí hay độ lệch tối đa** để tránh lỗi lệch một đơn vị.

### HOTP có tự là MFA không?

**Không.** HOTP mô tả **một phương thức xác minh mã**, thường được dùng để chứng minh quyền kiểm soát authenticator đang giữ `K`. Khi kết hợp với một yếu tố độc lập như mật khẩu, hệ thống **có thể** đáp ứng MFA nếu các yếu tố thực sự độc lập và việc xác minh được ràng buộc đúng phiên/tài khoản. HOTP đơn lẻ không tự biến mọi quy trình đăng nhập thành xác thực đa yếu tố.

HOTP cũng **không phải phương thức chống phishing theo origin**: một mã bị lừa lấy và chuyển ngay đến dịch vụ thật có thể vẫn được chấp nhận nếu chưa được dùng.

## 2. Công thức HOTP theo RFC 4226

Ở mức nguyên lý:

\[
\operatorname{HOTP}(K,C) =
\operatorname{DT}(\operatorname{HMAC\text{-}SHA1}(K,C))
\bmod 10^d
\]

Trong đó:

- `HMAC-SHA-1` là phép tạo **mã xác thực thông điệp** từ khóa `K` và bộ đếm `C`. Đây là lựa chọn chuẩn của **RFC 4226**; việc nhắc đến SHA-1 ở đây không có nghĩa dùng SHA-1 đơn thuần để lưu mật khẩu.
- `DT` (*dynamic truncation*) lấy một số nguyên 31-bit không âm từ kết quả HMAC 20 byte.
- `mod 10^d` giới hạn đầu ra vào khoảng có `d` chữ số sau khi bổ sung số 0 ở đầu nếu cần.

### Từng bước tính, ở mức khái niệm

1. Biểu diễn bộ đếm `C` thành **8 byte, big-endian**.
2. Tính `HMAC-SHA-1(K, C_bytes)` để có chuỗi 20 byte.
3. Lấy **4 bit thấp** của byte cuối làm `offset`.
4. Bắt đầu từ `offset`, lấy 4 byte liên tiếp của HMAC, bỏ bit dấu cao nhất để thu số **31-bit không âm**.
5. Lấy số đó modulo `10^d`.
6. Định dạng thành chuỗi thập phân **đúng `d` chữ số**; mã bắt đầu bằng `0` vẫn phải giữ số 0.

```text
Khóa chung K       Bộ đếm C
     |                 |
     |         Biểu diễn 8 byte big-endian
     |                 |
     +-------> HMAC-SHA-1 <-------+
                     |
               20 byte HMAC
                     |
             Dynamic truncation
                     |
                 31-bit value
                     |
                 mod 10^d
                     |
          Mã HOTP d chữ số
```

**Đây không phải phép mã hóa dữ liệu.** Mã số ngắn không cho phép khôi phục khóa nếu HMAC được sử dụng đúng, nhưng vì không gian mã chỉ có `10^d` khả năng nên **verifier phải giới hạn số lần thử**.

### Kiểm tra bằng test vector công khai

RFC 4226 công bố ví dụ dùng `K` là 20 byte ASCII `12345678901234567890` và mã 6 chữ số:

| Bộ đếm `C` | HOTP 6 chữ số |
| ---: | --- |
| 0 | `755224` |
| 1 | `287082` |
| 2 | `359152` |
| 3 | `969429` |
| 4 | `338314` |

Những giá trị này dùng để **kiểm chứng khả năng triển khai đúng chuẩn**, không phải khóa nên dùng cho tài khoản thật. Trong môi trường production, khóa phải được sinh từ nguồn ngẫu nhiên mật mã phù hợp, không chọn một chuỗi dễ đoán như ví dụ RFC. RFC 4226 yêu cầu khóa đủ mạnh, tối thiểu 128 bit và khuyến nghị 160 bit.

## 3. Hai bộ đếm: vì sao lệch trạng thái?

Đặt:

- `C_device`: vị trí **authenticator sẽ dùng để tạo mã kế tiếp**.
- `C_server`: vị trí **bộ xác minh sẽ bắt đầu tìm mã hợp lệ kế tiếp**.

Một thiết bị HOTP thông thường tăng bộ đếm **sau mỗi lần tạo mã**, kể cả khi người dùng không gửi mã đó lên dịch vụ. Máy chủ chỉ nên tăng bộ đếm **khi đã xác minh và tiêu thụ một mã hợp lệ**, không tăng chỉ vì nhận một lần nhập sai.

### Ví dụ: tạo ba mã mà không sử dụng

Giả sử ban đầu hai bên đều ở `C=100`:

| Sự kiện | Counter dùng để tạo mã trên thiết bị | `C_device` sau sự kiện | `C_server` |
| --- | ---: | ---: | ---: |
| Bắt đầu | — | 100 | 100 |
| Người dùng tạo mã, không gửi | 100 | 101 | 100 |
| Tạo mã lần hai, vẫn không gửi | 101 | 102 | 100 |
| Tạo mã lần ba, vẫn không gửi | 102 | 103 | 100 |
| Tạo và gửi mã tiếp theo | **103** | **104** | 100, chờ xác minh |

Nếu máy chủ chỉ kiểm `HOTP(K,100)` thì mã từ vị trí `103` sẽ bị từ chối dù authenticator là thật và còn giữ đúng `K`.

**Nguyên nhân không phải đồng hồ lệch.** HOTP là **event-based**, nên việc chỉnh giờ thiết bị thường không sửa được sai khác bộ đếm. Điều cần giải quyết là **đồng bộ trạng thái sự kiện**.

### Những nguyên nhân lệch bộ đếm khác

- Người dùng nhấn nút nhiều lần khi nhìn màn hình nhưng chỉ dùng mã cuối.
- Mã được tạo rồi không gửi do mất mạng, đóng màn hình hoặc hết phiên.
- Authenticator bị restore từ bản sao lưu có bộ đếm **cũ**, trong khi máy chủ đã tiến xa hơn.
- Máy chủ cập nhật counter thành công nhưng phản hồi đăng nhập bị mất; người dùng tưởng mã chưa dùng và nhập lại.
- Hệ thống có nhiều máy chủ xác minh nhưng dùng trạng thái counter không được đồng bộ nhất quán.
- Hai thiết bị cùng dùng chung seed và bộ đếm nhưng mỗi thiết bị tự tăng riêng, gây xung đột.

Phải phân biệt **lệch theo chiều thiết bị đi trước** (thường có thể tìm trong look-ahead window) với **thiết bị bị lùi về quá khứ** (mã cũ phải bị từ chối để chống replay).

## 4. Cửa sổ tìm kiếm (*look-ahead window*)

Để chịu được việc thiết bị tạo một số mã không được gửi, verifier có thể thử một nhóm giá trị bộ đếm liên tiếp **từ vị trí đang chờ trở đi**.

Với `C_server=100` và `W=5`:

```text
Máy chủ giữ C_server = 100

Ứng viên được phép:
  HOTP(K,100)
  HOTP(K,101)
  HOTP(K,102)
  HOTP(K,103)
  HOTP(K,104)

Mã gửi lên khớp vị trí 103
  -> xác minh thành công
  -> đánh dấu mã tại 103 đã được tiêu thụ
  -> cập nhật C_server = 104

Lần xác minh tiếp theo:
  bắt đầu từ 104, không còn nhận các vị trí <= 103
```

**Quy tắc cập nhật:**

\[
C_{\text{server,new}} = C_{\text{matched}} + 1
\]

Không được cập nhật thành `C_server+1` một cách máy móc nếu mã thực tế khớp tại vị trí xa hơn. Nếu ví dụ trên chỉ đặt `C_server=101`, người dùng tiếp tục tạo mã `104` và khoảng cách vẫn tồn tại; tệ hơn là những vị trí cũ có thể vô tình được chấp nhận lại.

### Điều gì xảy ra khi mã không khớp?

Nếu không có ứng viên nào khớp, xác minh **thất bại**; không thay đổi `C_server` chỉ vì mã sai. Áp dụng giới hạn thử và ghi sự kiện tối thiểu, không log giá trị OTP/seed.

### Cửa sổ quá nhỏ hoặc quá lớn

| Lựa chọn | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| `W=1` | Chỉ một vị trí, diện thử đoán nhỏ. | Dễ mất đồng bộ nếu người dùng tạo mã mà không gửi. |
| `W` vừa phải | Chấp nhận số lần tạo mã bị bỏ qua có giới hạn. | Tăng số ứng viên máy chủ chấp nhận; cần rate limiting. |
| `W` rất lớn | Ít cần hỗ trợ đồng bộ lại khi thiết bị đi trước nhiều. | Làm tăng xác suất đoán trúng, chi phí kiểm tra và nguy cơ bất thường khó phát hiện. |

Giá trị `W` **không có một con số đúng cho mọi hệ thống**. Cần đánh giá cách thiết bị phát sinh mã, người dùng có thể nhấn nhầm bao nhiêu lần, mức độ rủi ro tài khoản và khả năng cung cấp quy trình đồng bộ lại an toàn.

## 5. Luồng xác minh HOTP trên máy chủ

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Authenticator HOTP
    participant C as Client / ứng dụng
    participant V as MFA Verifier
    participant S as Kho trạng thái credential
    U->>A: Yêu cầu mã HOTP
    A->>A: Tạo HOTP(K,C_device) và tăng C_device
    A-->>U: Hiển thị mã d chữ số
    U->>C: Nhập mã
    C->>V: Nộp mã kèm phiên/challenge
    V->>S: Nạp credential, K, C_server, policy
    V->>V: Kiểm tra rate limit, trạng thái và cửa sổ
    V->>V: Tìm C_matched phù hợp
    alt Mã hợp lệ, trạng thái chưa bị tiêu thụ
        V->>S: Cập nhật nguyên tử C_server=C_matched+1
        S-->>V: Thành công
        V-->>C: Xác minh được yếu tố cho giao dịch này
    else Không khớp / hết hạn phiên / lỗi trạng thái
        V-->>C: Từ chối không tiết lộ thông tin nhạy cảm
    end
```

Sơ đồ trên là **luồng chức năng**, không phải giao thức mạng bắt buộc. TOTP, push và WebAuthn có luồng bằng chứng khác; không thay thuật toán của chúng vào cửa sổ HOTP.

### Pseudocode độc lập ngôn ngữ

```text
verify_hotp(account, credential_id, submitted_code, transaction):
    # 1. Kiểm tra giao dịch trước khi tiêu thụ mã
    require transaction.valid
    require transaction.bound_to(account)
    require transaction.not_expired_and_not_consumed

    # 2. Kiểm soát tấn công online
    enforce_rate_limit(account, credential_id, transaction, source_context)

    # 3. Đọc trạng thái credential theo cách an toàn
    credential = load_active_credential(credential_id, account)
    require credential.method == HOTP
    expected_counter = credential.next_counter
    window_size = credential.policy.lookahead_window

    # 4. Tìm mã khớp trong các vị trí cho phép
    match = NONE
    for offset in 0 .. window_size-1:
        candidate_counter = expected_counter + offset
        candidate = HOTP(credential.secret, candidate_counter)
        if secure_equal(candidate, submitted_code):
            match = candidate_counter
            break

    if match == NONE:
        record_failed_attempt_without_otp()
        return DENIED

    # 5. Tiêu thụ mã VÀ xác nhận giao dịch trong một thao tác nhất quán
    success = atomically_consume_hotp_and_verify_transaction(
        credential_id=credential_id,
        counter_was=expected_counter,
        counter_now=match+1,
        transaction_id=transaction.id,
        require_transaction_still_pending=true
    )
    if not success:
        return DENIED_OR_RETRY_WITH_FRESH_CHALLENGE

    # 6. Chỉ trả kết quả cho giao dịch đã được xác nhận
    record_success_without_otp_or_seed()
    return VERIFIED_FOR_THIS_TRANSACTION
```

**Đây là pseudocode giải thích ý tưởng, không phải một implementation production.** Trong hệ thống thật, **cập nhật counter và chuyển trạng thái giao dịch** phải có ranh giới nguyên tử/điều phối lỗi nhất quán để tránh tình huống credential đã tiêu thụ mã nhưng hai request cùng được nâng quyền. Thiết kế transaction, lỗi mạng, timeout và đồng thời cần được kiểm chứng theo cơ sở dữ liệu/hạ tầng cụ thể.

### Những điều verifier không được làm

- Không trả khóa `K`, mã kỳ vọng hoặc bộ đếm chi tiết cho client.
- Không tự tăng counter chỉ vì mã được gửi lên hoặc nhập sai.
- Không lùi `C_server` để “cho người dùng đăng nhập lại” sau một lỗi.
- Không dùng một global counter chung cho mọi tài khoản/thiết bị.
- Không cho cùng một mã ở cùng vị trí bộ đếm được chấp nhận lần hai.
- Không cấp phiên đầy đủ trước khi chính sách MFA hoàn tất.
- Không cho client tự khai `mfa_verified=true` thay cho kết quả từ verifier.

## 6. Đồng bộ lại khi thiết bị đi quá xa

Nếu `C_device` nằm **ngoài cửa sổ look-ahead**, việc nhập mã đúng từ thiết bị có thể vẫn thất bại. Thay vì mở cửa sổ lên hàng nghìn vị trí cho mọi lần login, nên có một **luồng resynchronization riêng**, được bảo vệ bằng nhận diện người dùng và chính sách rủi ro.

### Quy trình đồng bộ lại điển hình

1. Xác nhận người yêu cầu có **quyền thao tác với đúng tài khoản và authenticator**, ví dụ qua một phiên đã đủ tin cậy, một yếu tố dự phòng hoặc quy trình hỗ trợ được phê duyệt.
2. Tạo phiên đồng bộ lại riêng, có **thời hạn, giới hạn thử, audit và ngữ cảnh tài khoản**.
3. Yêu cầu **hai mã HOTP liên tiếp** được tạo mới từ cùng authenticator, theo đúng thứ tự mà giao diện hướng dẫn.
4. Tìm một vị trí bộ đếm phù hợp với **cả cặp mã liên tiếp**, trong phạm vi resync được cho phép và có giới hạn.
5. Sau khi xác minh thành công, cập nhật trạng thái phía server đến **vị trí sau mã thứ hai**, bằng thao tác nguyên tử.
6. Vô hiệu hóa phiên resync, ghi audit, thông báo và đưa người dùng trở lại luồng xác thực thông thường.

Ví dụ nếu hai mã được tạo từ `C=180` và `C=181`, sau khi kiểm chứng, bộ xác minh đặt bộ đếm tiếp theo thành `182`. Điều kiện này **không chứng minh mọi cuộc tấn công đều bị ngăn**, nhưng việc kiểm tra hai mã liên tiếp giúp giảm nguy cơ một mã đoán ngẫu nhiên trùng một vị trí trong phạm vi tìm kiếm lớn.

**Hai mã liên tiếp chỉ là một mẫu quy trình resync, không phải giấy phép bỏ qua xác minh danh tính.** Nếu chỉ cần nhập hai mã trên giao diện công khai với cửa sổ rất lớn, kẻ tấn công vẫn có thể thử đoán hoặc gây từ chối dịch vụ. Resync cần giới hạn thử, xác thực người yêu cầu, giám sát và quy tắc riêng cho tài khoản có rủi ro cao.

### Khi không nên tự động đồng bộ lại

- Authenticator vừa được khôi phục từ bản sao lưu cũ và có dấu hiệu counter **lùi** về vị trí đã tiêu thụ.
- Có nhiều dấu hiệu chiếm tài khoản hoặc thay thiết bị không được phê duyệt.
- Yêu cầu resync đến từ nguồn bất thường, số lần thử cao hoặc thiết bị bị thu hồi.
- Dịch vụ không thể xác định chính xác credential nào cần cập nhật.
- Dữ liệu counter giữa các bản sao máy chủ đang **không nhất quán**.

Trong các trường hợp này, dùng quy trình **thu hồi và đăng ký authenticator mới** hoặc hỗ trợ có xác minh danh tính thích hợp, thay vì hạ bộ đếm máy chủ xuống để nhận lại mã cũ.

## 7. Tác động của cửa sổ tìm kiếm đến khả năng đoán mã

Mã HOTP 6 chữ số có tối đa **1.000.000** giá trị. Nếu verifier kiểm tra một mã nhập vào so với **`W` vị trí counter**, có nhiều cơ hội khớp hơn so với kiểm một vị trí.

Với mã được phân bố gần đều và các phép thử khó dự đoán, một ước lượng bảo thủ cho `q` lần thử là:

\[
P(\text{ít nhất một lần trúng}) \lesssim
\min\left(1,\frac{qW}{10^d}\right)
\]

Đây là **ước lượng/cận trên trực giác**, không phải công thức thay thế cho phân tích trong RFC. Nó chưa bao gồm khóa bị lộ, phishing, nhiều tài khoản, tương quan giữa các lần thử hoặc chính sách khóa/rate limit. Cách đếm `W` phải nhất quán với số ứng viên thực tế.

Ví dụ minh họa:

| Cấu hình | `q` lần thử | `W` ứng viên | Cận gần đúng với mã 6 chữ số |
| --- | ---: | ---: | ---: |
| Kiểm đúng vị trí tiếp theo | 10 | 1 | `10 / 1.000.000 = 0,001%` |
| Cho phép thiết bị đi trước tối đa 4 bước | 10 | 5 | `50 / 1.000.000 = 0,005%` |
| Cửa sổ quá rộng | 100 | 100 | `10.000 / 1.000.000 = 1%` |

**Bài học:** mở rộng `W` hoặc cho phép thêm nhiều lần thử đều làm tăng cơ hội đoán đúng. Không thể bù đắp một chính sách rate limit quá yếu chỉ bằng việc gọi mã là “one-time”.

### Giới hạn thử phải được triển khai ở phía server

Nên kết hợp:

- Giới hạn số lần thử theo **tài khoản và credential**.
- Tương quan nguồn truy cập, thiết bị và hành vi bất thường; không chỉ dựa vào một IP.
- Giới hạn riêng cho **enrollment, verification và resynchronization**.
- Thời gian chờ tăng dần hoặc biện pháp kiểm soát thích ứng, có cân nhắc khả năng bị lợi dụng để khóa oan người dùng.
- Audit và cảnh báo khi có nhiều lần thử không hợp lệ, thay đổi counter bất thường hoặc yêu cầu resync dồn dập.

Không gửi số lần thử còn lại, vị trí counter gần đúng hoặc mã kỳ vọng trong phản hồi nếu chúng làm tăng khả năng suy đoán của kẻ tấn công.

## 8. Chống replay và lỗi đồng thời

Một mã HOTP đã xác minh **phải được tiêu thụ**, nghĩa là bộ xác minh không nhận lại cùng vị trí counter trong các lần thử sau. Đây là ý nghĩa thực tế của “one-time”, chứ không phải việc mã tự biến mất sau 30 giây.

### Replay sau khi đã chấp nhận

Nếu verifier chấp nhận mã từ `C=103` và cập nhật `C_server=104`, thì các mã thuộc `C≤103` phải bị từ chối. Kể cả mã từ `C=102` chưa từng được gửi, nó vẫn không còn hợp lệ sau khi máy chủ đã nhảy qua vị trí đó.

### Hai yêu cầu đến gần như đồng thời

Giả sử hai request cùng gửi **mã của `C=103`**:

```text
Trạng thái ban đầu: C_server = 100

Request A: đọc 100, tìm thấy mã tại 103
Request B: đọc 100, cũng tìm thấy mã tại 103

NẾU cùng ghi mà không kiểm soát:
  A có thể được chấp nhận
  B cũng có thể được chấp nhận   <- replay/race

ĐÚNG:
  Một request cập nhật nguyên tử 100 -> 104
  Request còn lại thấy trạng thái đã đổi, không được tiêu thụ lại mã 103
```

Cần **khóa giao dịch, compare-and-swap hoặc cơ chế lưu trữ có tính nhất quán tương đương**. Chỉ lưu counter trong bộ nhớ của từng máy chủ ứng dụng là không đủ nếu có nhiều instance cùng nhận request.

### Nếu bộ xác minh cập nhật counter nhưng kết quả trả về bị mất

Người dùng có thể tưởng login thất bại và nhập lại mã vừa dùng. Máy chủ **phải từ chối mã đó** vì đã được tiêu thụ. Giao diện nên hướng dẫn tạo mã **tiếp theo** hoặc thử lại qua phiên được quản lý thích hợp; không rollback counter chỉ để cho phép tái sử dụng mã.

Một lần xác minh MFA nên gắn với **authentication transaction** cụ thể. Bộ xác minh phải bảo đảm một request đã hoàn tất không thể dùng để cấp nhiều phiên ngoài ý định, kể cả khi có lỗi mạng hoặc retry từ client.

## 9. Đăng ký authenticator và quản lý trạng thái bộ đếm

Ngay từ khi **enrollment**, hệ thống phải định nghĩa rõ khóa và bộ đếm ban đầu.

### Các bước an toàn

1. Người dùng được xác thực đủ mạnh để **thêm một yếu tố xác thực mới**.
2. Hệ thống sinh **`K` ngẫu nhiên mật mã** và một trạng thái counter khởi đầu cho credential cụ thể.
3. Secret được provision đến authenticator qua một kênh thích hợp, tránh log, analytics và ảnh chụp ngoài ý muốn.
4. Người dùng tạo mã HOTP đầu tiên để chứng minh authenticator đã nhận đúng secret và trạng thái.
5. Verifier kiểm tra mã và cập nhật counter đến **vị trí chưa dùng tiếp theo**.
6. Chỉ sau khi xác minh thành công mới đánh dấu credential **active**; ghi sự kiện enrollment và gửi thông báo bảo mật.
7. Cung cấp phương thức dự phòng và quy trình recovery riêng, có chính sách phù hợp rủi ro.

### Phải lưu thông tin gì?

| Dữ liệu | Lưu ý |
| --- | --- |
| **Credential ID và owner account** | Không nhầm credential giữa các tài khoản. |
| **Shared secret `K`** | Bảo vệ bằng mã hóa lưu trữ, phân quyền dịch vụ và quản lý khóa phù hợp. |
| **Next expected counter** | Trạng thái bền vững, cập nhật nguyên tử và không được lùi. |
| **Độ dài mã/thuật toán/`W`** | Cấu hình nhất quán giữa authenticator và verifier. |
| **Trạng thái active/revoked** | Thiết bị bị thu hồi không được dùng lại. |
| **Thông tin audit/khóa/thử sai** | Tối thiểu hóa dữ liệu; không log seed hoặc mã. |

Vì verifier cần tính `HMAC(K,C)` cho các counter ứng viên nên **không thể thay `K` chỉ bằng băm một chiều như cách lưu mật khẩu**. Điều đó làm bảo vệ secret phía máy chủ đặc biệt quan trọng. Nếu cơ sở dữ liệu seed HOTP bị lộ, kẻ tấn công có thể tạo các mã hợp lệ trong tương lai.

**Mỗi authenticator nên có credential riêng** với khóa và trạng thái độc lập. Sao chép cùng secret/counter sang hai thiết bị rồi để cả hai tự tăng sẽ tạo ra sai khác trạng thái khó quản lý và làm tăng bề mặt mất khóa. Khi thay thiết bị, ưu tiên **enroll credential mới, revoke credential cũ** theo quy trình.

## 10. HOTP và TOTP: khác nhau ở “yếu tố chuyển động”

HOTP và TOTP đều tạo OTP từ một khóa bí mật và một giá trị thay đổi, nhưng cách chọn giá trị đó khác nhau.

| Tiêu chí | HOTP — RFC 4226 | TOTP — RFC 6238 |
| --- | --- | --- |
| Giá trị thay đổi | **Counter sự kiện `C`**. | **Bước thời gian `T`** tính từ đồng hồ. |
| Cách tạo mã mới | Thông thường mỗi lần người dùng yêu cầu/nhấn nút. | Tự thay mã khi sang khoảng thời gian mới. |
| Vấn đề đồng bộ | **Counter thiết bị so với counter verifier**. | **Đồng hồ và bước thời gian** của thiết bị so với verifier. |
| Cửa sổ chấp nhận | Look-ahead window cho các counter chưa dùng. | Các bước thời gian lân cận được phép để bù lệch giờ/trễ mạng. |
| Sau khi chấp nhận | Tiến counter máy chủ qua vị trí đã tiêu thụ. | Chống tái sử dụng mã trong bước thời gian đã được chấp nhận theo chính sách. |
| Mã có tự hết hạn theo thời gian? | **Không theo thuật toán HOTP thuần túy.** | Mã gắn với thời gian và cửa sổ chấp nhận. |
| Kiểm soát bắt buộc | Rate limit, chống replay, cập nhật counter nguyên tử, resync an toàn. | Rate limit, chống replay, đồng bộ thời gian, cửa sổ thời gian phù hợp. |
| Phishing resistance | Không. | Không. |

**Đừng áp dụng cơ chế sửa sai khác đồng hồ của TOTP để chữa lệch HOTP**, và cũng không dùng phép tìm counter rộng của HOTP để xử lý TOTP. Một hệ thống có thể hỗ trợ cả hai phương thức nhưng cần lưu **loại credential** và chọn đúng verifier.

**HOTP không tự hết hạn theo giây/phút.** Dịch vụ vẫn có thể gắn **thời hạn cho phiên challenge/đăng nhập** và yêu cầu người dùng tạo mã mới khi bắt đầu giao dịch mới. Tuy nhiên, thời hạn challenge là quy tắc ứng dụng, không tự thay thế việc tiến counter và chống replay.

## 11. Mô hình đe dọa HOTP

| Đe dọa | Vì sao HOTP bị ảnh hưởng? | Biện pháp |
| --- | --- | --- |
| **Dò mã trực tuyến** | Mã 6–8 chữ số có không gian giá trị hữu hạn; cửa sổ càng rộng càng nhiều ứng viên. | Giới hạn thử nhiều chiều, `W` hợp lý, audit và phát hiện lạm dụng. |
| **Phishing thời gian thực** | Kẻ tấn công lừa người dùng nhập mã rồi chuyển đến dịch vụ thật trước khi mã được dùng. | Ưu tiên WebAuthn/FIDO2 khi cần phishing resistance; tuyên truyền, bảo vệ session và giao dịch. |
| **Replay hoặc race** | Hai request cùng mã có thể cùng được chấp nhận khi trạng thái không nguyên tử. | Counter monotonic, lock/CAS và transaction binding. |
| **Lộ seed `K`** | Kẻ tấn công có thể sinh các mã tương lai. | Provision an toàn, mã hóa, phân quyền, secret lifecycle và revoke. |
| **Mất đồng bộ** | Thiết bị tạo nhiều mã chưa gửi hoặc restore từ bản sao cũ. | Look-ahead vừa phải, resync bảo vệ, không hạ counter. |
| **Đánh cắp thiết bị** | Người khác kiểm soát authenticator có thể tạo mã. | Bảo vệ thiết bị, yêu cầu yếu tố bổ sung theo policy, thu hồi nhanh khi mất. |
| **Đường phục hồi yếu** | Kẻ tấn công có thể reset HOTP bằng bước xác minh yếu. | Recovery có xác minh danh tính, audit và thông báo. |
| **Lỗi nhân bản trạng thái** | Các verifier dùng counter cũ khác nhau gây replay hoặc từ chối người dùng. | Kho trạng thái nhất quán, cập nhật nguyên tử, kiểm soát backup/restore. |
| **Chiếm phiên sau MFA** | HOTP ở thời điểm đăng nhập không tự bảo vệ cookie/token đã cấp. | Session protection, reauthentication và revocation. |

Một mã HOTP được tính đúng chưa chứng minh toàn bộ quy trình đăng nhập an toàn. Verifier phải **xác minh đúng account/credential, chống lạm dụng, cập nhật trạng thái đúng và chỉ trả kết quả cho giao dịch được phép**.

## 12. Các tình huống cần phân tích

### Tình huống A — Thiết bị đi trước ba bước

**Đầu vào:** `C_server=100`, `W=5`, mã gửi từ `C=103`.

**Kỳ vọng:** verifier kiểm vị trí `100–104`, chấp nhận mã hợp lệ tại `103` và lưu `C_server=104`. Lần dùng tiếp theo không nhận lại mã từ `103`.

**Sai lầm:** chỉ tăng server lên `101`, hoặc mở cửa sổ thành một phạm vi cực lớn “cho chắc”.

### Tình huống B — Người dùng nhập lại mã vừa thành công

**Đầu vào:** mã `C=103` đã được tiêu thụ, `C_server=104`.

**Kỳ vọng:** từ chối mã cũ. Nếu client chưa nhận được phản hồi thành công do mạng lỗi, hướng dẫn người dùng tạo mã mới và kiểm tra trạng thái phiên, thay vì chấp nhận mã cũ lần nữa.

### Tình huống C — Người dùng bấm token quá nhiều lần

**Đầu vào:** counter của thiết bị đi trước quá `W` vị trí; mã không khớp.

**Kỳ vọng:** từ chối đăng nhập bình thường; cung cấp **resync workflow** có xác minh danh tính, rate limit và audit. Không âm thầm tăng `W` toàn hệ thống.

### Tình huống D — Hai request dùng cùng một mã

**Đầu vào:** hai yêu cầu gửi mã hợp lệ gần như đồng thời đến hai instance verifier.

**Kỳ vọng:** chỉ **một** yêu cầu tiêu thụ thành công mã và cập nhật counter. Yêu cầu còn lại phải thất bại hoặc thử lại theo trạng thái mới mà không cấp quyền bằng mã đã dùng.

### Tình huống E — Khôi phục database từ snapshot cũ

**Đầu vào:** snapshot ghi `C_server=200`, trước sự cố trạng thái thật đã đến `C_server=260`.

**Rủi ro:** quay về counter cũ có thể khiến những mã đã tiêu thụ trước đó được phép dùng lại.

**Kỳ vọng:** phục hồi trạng thái có kiểm soát bằng log/replication đáng tin cậy và bảo đảm counter **không lùi**, hoặc **thu hồi và đăng ký lại authenticator** nếu không khôi phục được tính toàn vẹn. Không mặc định một bản backup cũ là trạng thái an toàn để tiếp tục xác minh OTP.

### Tình huống F — Hai thiết bị dùng chung seed

**Đầu vào:** hai thiết bị sao chép cùng `K` nhưng bộ đếm tăng độc lập.

**Rủi ro:** một thiết bị có thể đẩy counter server vượt mã kế tiếp của thiết bị kia; không thể thu hồi một thiết bị mà giữ nguyên seed chung an toàn.

**Kỳ vọng:** mỗi thiết bị được đăng ký với **credential ID, `K` và counter riêng**. Khi mất thiết bị, thu hồi đúng credential bị ảnh hưởng.

## 13. Ma trận kiểm thử cho một HOTP verifier

Một phép kiểm thử đạt chuẩn không chỉ kiểm rằng mã đúng thì đăng nhập được. Cần kiểm cả **trạng thái trước/sau** và trường hợp nhiều yêu cầu cạnh tranh.

| Trường hợp | Điều kiện thử | Kỳ vọng |
| --- | --- | --- |
| Mã khớp tại vị trí đang chờ | `C_received=C_server` | Chấp nhận; counter mới tăng một vị trí. |
| Mã khớp trong cửa sổ | `C_received=C_server+3`, `W≥4` | Chấp nhận; counter mới bằng vị trí khớp + 1. |
| Mã nằm ngoài cửa sổ | `C_received≥C_server+W` | Từ chối; không tăng counter. |
| Mã thuộc quá khứ | `C_received<C_server` | Từ chối; không cho replay. |
| Mã sai | Không khớp bất kỳ ứng viên nào | Từ chối, tăng bộ đếm lỗi/rate limit; không tăng counter HOTP. |
| Mã có số `0` ở đầu | Mã dự kiến bắt đầu bằng `0` | So sánh đúng chuỗi `d` chữ số, không làm rơi số `0`. |
| Challenge hết hạn | Mã đúng nhưng transaction hết hạn | Từ chối xác thực; không cấp phiên mới. |
| Sai tài khoản/credential | Mã thuộc thiết bị khác | Từ chối và ghi sự kiện tối thiểu. |
| Hai request cùng mã | Concurrent requests tới nhiều instance | Tối đa một lần chấp nhận. |
| Verifier restart | Khởi động lại sau khi mã đã được tiêu thụ | Counter được giữ bền vững, không lùi. |
| Resync hợp lệ | Hai mã liên tiếp thuộc cùng thiết bị, đúng quy trình | Cập nhật đến counter sau mã thứ hai. |
| Resync không đủ quyền | Chỉ biết tài khoản/mật khẩu nhưng chưa đạt yêu cầu phục hồi | Từ chối thao tác thay đổi trạng thái. |
| Credential bị thu hồi | Mã tính đúng từ seed cũ | Từ chối do credential không active. |
| Nhiều lần thử sai | Vượt ngưỡng đã cấu hình | Áp dụng rate limit/chống lạm dụng, không lộ thông tin nhạy cảm. |

### Dùng test vector trước khi thử đồng bộ

Thứ tự kiểm chứng nên là:

1. So HOTP của bộ sinh và bộ xác minh với **test vector công khai RFC 4226** để loại lỗi encode counter/HMAC/dynamic truncation.
2. Kiểm tra giá trị bắt đầu và cách tăng counter ở authenticator.
3. Kiểm tra cửa sổ `W` và quy tắc chọn vị trí khớp.
4. Kiểm tra cập nhật trạng thái nguyên tử, replay, timeout và lỗi mạng.
5. Kiểm tra resync và recovery.
6. Kiểm tra rate limiting, audit và vận hành nhiều instance.

Tất cả kiểm thử dùng **seed và tài khoản thử nghiệm**, không dùng khóa thực hoặc hệ thống không được cấp quyền.

## 14. Vận hành HOTP trong hệ thống thực

### Theo dõi những gì?

- Số lần xác minh thành công/thất bại **theo phương thức**.
- Tần suất mã hợp lệ ở các **độ lệch counter** lớn so với trạng thái máy chủ.
- Số lượng yêu cầu resynchronization, tỉ lệ thành công và các lần bị từ chối.
- Số sự kiện replay/race, rate limiting và credential bị revoke.
- Lỗi khác biệt giữa các instance verifier, độ trễ lưu counter và sai khác trạng thái sau failover.
- Sự cố enrollment, thay thiết bị, mất thiết bị và quy trình recovery.

Có thể ghi metadata như `credential_id` đã giả danh hóa, kết quả, độ lệch counter theo nhóm thống kê, request ID và thời điểm. **Không log seed, mã OTP thực tế, nội dung provisioning QR hoặc token phiên.** Quyền xem và thời hạn lưu log phải được thiết kế theo chính sách quyền riêng tư.

### Các nguyên tắc triển khai

- Đóng gói trạng thái counter **theo từng authenticator**, không theo một bộ đếm toàn hệ thống.
- Duy trì trạng thái **bền vững và không giảm** qua restart, failover và restore.
- Bảo vệ `K` khi sinh, provision, lưu và thu hồi; kiểm soát phân quyền cho verifier.
- Thiết kế giới hạn số lần thử cho cả login thông thường và resync.
- Có chính sách riêng cho thiết bị mất, hỏng, bị clone hoặc báo mất khóa.
- Bảo vệ session sau khi MFA thành công; không bỏ qua step-up cho hành động nhạy cảm.
- Nếu cần chống phishing, ưu tiên phương thức **có ràng buộc origin** như WebAuthn/FIDO2 thay vì chỉ tăng độ dài mã HOTP.
- Tách **sự cố kỹ thuật** (như counter đi trước) khỏi **dấu hiệu chiếm đoạt** (seed bị lộ hoặc thiết bị bị thu hồi); không coi mọi trường hợp mã sai đều là lỗi đồng bộ.

## 15. Checklist kiến thức

- [ ] Giải thích được HOTP là mã sự kiện, dùng `K` và bộ đếm `C`, không tự đổi theo đồng hồ.
- [ ] Biết `HOTP(K,C)` dựa trên HMAC-SHA-1, dynamic truncation và `mod 10^d` theo RFC 4226.
- [ ] Biết counter được biểu diễn thành **8 byte big-endian** và mã phải giữ những số `0` ở đầu.
- [ ] Phân biệt `C_device` (vị trí tạo mã kế tiếp) với `C_server` (vị trí còn được phép kiểm tra).
- [ ] Biết vì sao tạo mã không gửi khiến thiết bị **đi trước** bộ xác minh.
- [ ] Xác định rõ ý nghĩa cửa sổ `W` và các vị trí server sẽ kiểm.
- [ ] Sau khi khớp ở `C_matched`, cập nhật `C_server=C_matched+1` chứ không tăng sai một bước.
- [ ] Khi mã sai, không tăng counter server.
- [ ] Một mã đã được chấp nhận không thể được sử dụng lại; cập nhật phải nguyên tử khi có nhiều request.
- [ ] Biết khi nào cần **resync** riêng và vì sao không mở cửa sổ vô hạn.
- [ ] Hiểu hai mã liên tiếp dùng trong resync phải được bảo vệ bằng chính sách xác minh người yêu cầu và giới hạn thử.
- [ ] Biết vì sao cửa sổ và số lần thử càng lớn càng tăng khả năng đoán trúng OTP.
- [ ] Hiểu HOTP khác TOTP về cơ chế đồng bộ và thời hạn nội tại của mã.
- [ ] Bảo vệ shared secret, counter, authenticator registry, transaction và session.
- [ ] Không tự coi HOTP chống phishing hoặc chống chiếm phiên sau MFA.
- [ ] Có kế hoạch thu hồi/thay authenticator, xử lý restore counter và giám sát lạm dụng.
- [ ] Có thể mô tả đầy đủ luồng HOTP bằng thuật ngữ bảo mật **không phụ thuộc ngôn ngữ lập trình**.

**Kết luận:** HOTP chỉ sinh mã đúng khi thiết bị và verifier chia sẻ cùng **khóa `K`** và hiểu đúng **bộ đếm `C`**. Khó khăn thực tế không nằm ở HMAC, mà ở việc **giữ trạng thái tiến về phía trước**: cho phép thiết bị đi trước một khoảng hợp lý, cập nhật server đến vị trí sau mã đã dùng, ngăn replay và tránh race giữa các instance. Một hệ thống HOTP đáng tin cậy cần cả mật mã đúng chuẩn, quản lý secret, giới hạn thử, resync bảo vệ, trạng thái bền vững và bảo vệ phiên sau khi xác thực.

### Tài liệu tham khảo

- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226)
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
