# Tiêu thụ OTP một lần bằng thao tác nguyên tử khi có xác minh đồng thời

## 1. Tình huống: một mã đúng, hai yêu cầu cùng thành công?

Người dùng nhập một mã dùng một lần (One-Time Password — **OTP**) để hoàn tất đăng nhập. Hầu như cùng lúc, hệ thống nhận **hai yêu cầu xác minh có cùng mã**: người dùng có thể nhấn nút hai lần, trình duyệt gửi lại request do mất mạng, hoặc có hai bên đang cố sử dụng cùng bằng chứng. Cả hai yêu cầu đến hai máy chủ ứng dụng khác nhau.

Nếu mỗi máy chủ đều thực hiện tuần tự các bước *đọc trạng thái “chưa dùng” → so khớp OTP → đánh dấu “đã dùng”*, cả hai có thể nhìn thấy trạng thái ban đầu và cùng trả về **thành công**. Mã tuy được gọi là “one-time” nhưng thực tế đã được chấp nhận hai lần.

Để ngăn tình trạng này, hệ thống cần **tiêu thụ OTP bằng một thao tác nguyên tử**: quyết định “mã hợp lệ và còn quyền sử dụng” phải được gắn với việc thay đổi trạng thái “đã tiêu thụ”, sao cho các yêu cầu cạnh tranh không thể cùng thắng.

Bài học thuộc chương **Mã dùng một lần** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung ở mức **kiến trúc bảo mật tổng quát**, không gắn với một ngôn ngữ lập trình, hệ quản trị dữ liệu hoặc nhà cung cấp nào.

Sau bài học, bạn có thể:

1. Giải thích vì sao **OTP còn hiệu lực** chưa đồng nghĩa **OTP chưa từng được dùng**.
2. Phân biệt lỗi **race condition / time-of-check-to-time-of-use (TOCTOU)** với hành vi dùng mã sai hoặc hết hạn.
3. Thiết kế điều kiện **tối đa một lần xác minh thành công** ngay cả khi có nhiều yêu cầu đồng thời, nhiều máy chủ và retry.
4. Chọn cơ chế nguyên tử phù hợp: **giao dịch và khóa bản ghi**, **cập nhật có điều kiện (compare-and-set)** hoặc **ràng buộc duy nhất**.
5. Điều chỉnh cách lưu trạng thái cho **OTP phát hành theo yêu cầu**, **TOTP**, **HOTP** và **recovery code**.
6. Kiểm tra lỗi cạnh tranh, lỗi mạng, lỗi lưu trữ và các đường phát lại trước khi đưa vào vận hành.

> **Quy tắc cốt lõi:** Một OTP **không được chấp nhận thành công lần thứ hai trong khoảng hiệu lực áp dụng**, kể cả khi hai request đến cùng lúc. Việc kiểm tra đúng mã và **ghi nhận tiêu thụ** phải tạo thành một quyết định đáng tin cậy.

## 2. “Một lần” phải được định nghĩa bằng một điều kiện bất biến

Với một mã hoặc bằng chứng `c` gắn với authenticator hoặc thử thách `a`, có thể diễn đạt yêu cầu như sau:

\[
\operatorname{SuccessfulValidations}(a,c,\text{validity interval}) \leq 1
\]

Nghĩa là **trong phạm vi mà hệ thống coi mã là cùng một OTP**, nhiều yêu cầu đến đâu cũng chỉ có **tối đa một** yêu cầu được cấp kết quả xác minh thành công. Một request không thành công có thể do:

- Mã không đúng hoặc không tương ứng với authenticator.
- Mã đã hết hạn hoặc không nằm trong cửa sổ hợp lệ.
- Mã đúng nhưng **đã được tiêu thụ** bởi một yêu cầu khác.
- Challenge đã bị hủy, thay thế, dùng cho mục đích khác hoặc không gắn với đúng phiên.
- Số lần thử đã vượt ngưỡng hoặc hệ thống không thể xác minh an toàn.

**Đúng mã + chưa hết hạn là chưa đủ.** Hệ thống còn phải kiểm tra và bảo vệ trạng thái **chưa tiêu thụ**.

### 2.1. Phân biệt mã, lần thử và phiên đăng nhập

| Đối tượng | Chức năng | Ví dụ | Điều cần quản lý |
| --- | --- | --- | --- |
| **OTP** | Bằng chứng xác minh trong một khoảng hoặc lần yêu cầu | Mã TOTP sáu chữ số, mã gửi SMS | Đúng, còn hạn, chưa dùng, chống đoán |
| **Challenge / login attempt** | Một yêu cầu xác thực cụ thể | Lần đăng nhập số 123 | Tài khoản, mục đích, thời hạn, trạng thái |
| **Authenticator** | Phương tiện gắn với tài khoản | Token HOTP, ứng dụng TOTP | Seed/khóa, định danh, bộ đếm/trạng thái |
| **Session/token** | Quyền truy cập sau xác thực | Cookie phiên, access token | Cấp sau khi đủ yếu tố, hết hạn, quyền, thu hồi |

Một **session** có thể được sử dụng nhiều lần theo thiết kế. Không được nhầm việc dùng lặp lại cookie phiên hợp lệ với việc **OTP được xác minh thành công hai lần**. Ngược lại, việc hệ thống đã cấp một phiên không cho phép tái sử dụng OTP để cấp thêm phiên không được phép.

### 2.2. Nguyên tử là gì?

Một thao tác **nguyên tử (atomic)** có hiệu lực như một quyết định không thể bị chen ngang đối với trạng thái cần bảo vệ: hai request không thể đồng thời chuyển **cùng một OTP** từ `UNUSED` sang `USED` và cả hai đều được công nhận.

Nguyên tử **không có nghĩa** toàn bộ hệ thống phải xử lý lần lượt mọi OTP. Những người dùng độc lập có thể xác minh song song; chỉ trạng thái liên quan đến **cùng OTP / authenticator / challenge** cần được phối hợp đúng.

Một cách hình dung:

```text
ISSUED hoặc ELIGIBLE
         |
         | kiểm tra đúng mã + còn hạn + chưa dùng
         | và ghi nhận sử dụng trong một quyết định nguyên tử
         v
       CONSUMED
         |
         +--> Các yêu cầu sau: REJECT / ALREADY_USED

Ngoài ra:
ISSUED --> EXPIRED / REVOKED / BLOCKED
```

Các trạng thái là **mô hình logic**. TOTP không nhất thiết có bản ghi `ISSUED` cho mỗi mã; phần triển khai sẽ khác ở mục 7.

## 3. Race condition xuất hiện như thế nào?

Xét một thiết kế sai:

```text
nếu mã_hợp_lệ và trạng_thái_otp == "chưa dùng":
    tạo_phiên_đăng_nhập()
    trạng_thái_otp = "đã dùng"
    trả_về_thành_công
```

Đoạn trên là **giả mã mô tả lỗi**, không phải mẫu triển khai được phép dùng. Hai request có thể cùng đọc `chưa dùng` trước khi request nào kịp ghi `đã dùng`.

```mermaid
sequenceDiagram
    participant A as Request A / Server A
    participant B as Request B / Server B
    participant DB as Kho trạng thái OTP
    A->>DB: Đọc mã: chưa dùng
    B->>DB: Đọc mã: chưa dùng
    DB-->>A: UNUSED
    DB-->>B: UNUSED
    A->>A: Mã đúng; quyết định SUCCESS
    B->>B: Mã đúng; quyết định SUCCESS
    A->>DB: Ghi USED
    B->>DB: Ghi USED
    Note over A,B: LỖI: cùng mã được chấp nhận 2 lần
```

Đây là **TOCTOU**: trạng thái được kiểm tra ở thời điểm T1, nhưng điều kiện có thể đã thay đổi trước khi hành động diễn ra ở T2. Vấn đề không biến mất chỉ vì từng lệnh đọc hoặc ghi riêng lẻ là nhanh.

### 3.1. Vì sao khóa trong bộ nhớ ứng dụng không đủ?

Một mutex trong một tiến trình có thể tránh hai request cùng lúc **trên chính tiến trình đó**. Nhưng nếu ứng dụng có nhiều workers, nhiều containers, nhiều vùng địa lý hoặc autoscaling, mỗi nơi có mutex riêng. Hai request đi qua hai máy khác nhau vẫn có thể cùng thắng.

Cần **cùng một cơ chế phối hợp trạng thái đáng tin cậy** cho mọi verifier có quyền chấp nhận OTP đó, chẳng hạn một giao dịch trong cơ sở dữ liệu nhất quán hoặc một phép ghi có điều kiện trên kho lưu trữ phù hợp.

### 3.2. “Chỉ xóa OTP sau khi cấp session” cũng không đủ

Thứ tự `tạo session → xóa OTP` nguy hiểm: session đã được cấp khi request khác vẫn có thể thấy mã chưa dùng. **Quyết định tiêu thụ phải được xác nhận bền vững trước khi coi xác minh OTP là thành công và cấp quyền truy cập.**

## 4. Kiến trúc tham chiếu: một nguồn trạng thái có thẩm quyền

```mermaid
flowchart LR
    C1["Client 1"] --> V1["Verifier A"]
    C2["Client 2"] --> V2["Verifier B"]
    V1 --> DB[("Kho OTP / trạng thái tiêu thụ có thao tác nguyên tử")]
    V2 --> DB
    DB --> WIN{"Một request thắng?"}
    WIN -->|Có| S["Hoàn tất bước xác thực; có thể cấp phiên"]
    WIN -->|Không| R["Từ chối mã đã dùng / điều kiện không còn đạt"]
```

Kiến trúc cần giữ những bất biến sau:

1. **Một nguồn quyết định:** mọi instance xác minh phải nhìn vào trạng thái dùng chung có thẩm quyền, không tự quyết dựa trên cache cũ.
2. **Gắn ngữ cảnh:** challenge/OTP thuộc đúng tài khoản, authenticator, mục đích và phiên hoặc giao dịch cần xác minh.
3. **Xác minh và tiêu thụ là một quyết định:** cùng thao tác hoặc cùng giao dịch bảo vệ điều kiện “chưa dùng”.
4. **Thành công sau khi commit:** không cấp kết quả xác thực đã hoàn tất trước khi ghi tiêu thụ thành công.
5. **Hết hạn và giới hạn thử:** một OTP đúng nhưng quá hạn hoặc vượt giới hạn thử vẫn không được dùng.
6. **Thất bại an toàn:** nếu kho trạng thái không thể xác nhận, không được coi OTP là hợp lệ và bỏ qua kiểm tra để bảo toàn tính sẵn sàng.

Không cần dùng kho lưu tập trung cho mọi phần của hệ thống, nhưng **trạng thái tiêu thụ của cùng một authenticator/OTP phải được kiểm soát nhất quán**. Cơ chế chống replay chỉ mạnh bằng trạng thái mà verifier thực sự tin cậy.

## 5. Mẫu 1 — OTP phát hành theo yêu cầu: giao dịch và khóa bản ghi

Loại này gồm mã xác minh gửi qua SMS hoặc kênh khác, hoặc mã dùng một lần được cấp cho **một yêu cầu cụ thể**. Mỗi challenge được gắn định danh duy nhất, tài khoản, mục đích và thời hạn.

### 5.1. Dữ liệu tối thiểu

Một bản ghi khái niệm có thể chứa:

| Trường | Ý nghĩa |
| --- | --- |
| `challenge_id` | Định danh không đoán được của yêu cầu |
| `account_id`, `factor_id` | Tài khoản và phương tiện xác minh đã đăng ký |
| `purpose` | Đăng nhập, xác nhận thao tác hoặc recovery; không trộn lẫn |
| `request_binding` | Liên kết với lần yêu cầu hoặc phiên đang chờ |
| `code_tag` | Giá trị kiểm tra mã đã được bảo vệ, **không phải OTP dạng rõ** |
| `expires_at` | Hạn cuối có thể xác minh |
| `consumed_at` | Rỗng khi chưa tiêu thụ; có thời điểm khi đã dùng |
| `failed_attempts`, `max_attempts` | Giới hạn đoán thử theo challenge, cộng các giới hạn toàn cục |
| `revoked_at` | Trạng thái bị hủy hoặc thay thế, nếu hệ thống cần |

OTP ngắn như sáu chữ số có **entropy thấp**, nên không được coi một hash thông thường không có bí mật là cách lưu trữ an toàn trong mọi tình huống: nếu kho dữ liệu lộ, kẻ tấn công có thể thử hết không gian mã ngoại tuyến. Có thể dùng **HMAC với khóa máy chủ được bảo vệ** để tạo `code_tag` gắn với challenge; khóa này phải được quản lý, phân quyền và xoay vòng theo chính sách. Đây là **mẫu thiết kế**, không thay thế đánh giá lưu trữ credentials phù hợp với hệ thống thực.

### 5.2. Giao dịch tham chiếu với khóa dòng

Mẫu dưới đây mô tả một cơ sở dữ liệu có **row-level locking và transaction**. Tên lệnh SQL ở đây mang tính minh họa; cú pháp cụ thể thay đổi theo sản phẩm.

```text
BEGIN TRANSACTION

row = SELECT challenge_id, account_id, factor_id, purpose,
             request_binding, code_tag, expires_at, consumed_at,
             revoked_at, failed_attempts, max_attempts
      FROM otp_challenges
      WHERE challenge_id = :challenge_id
      FOR UPDATE

IF row không tồn tại:
    kết_thúc_thất_bại

IF account/purpose/request_binding không khớp:
    kết_thúc_thất_bại

IF consumed_at != NULL OR revoked_at != NULL:
    kết_thúc_thất_bại

IF thời_gian_hiện_tại >= expires_at OR failed_attempts >= max_attempts:
    kết_thúc_thất_bại

expected_tag = HMAC(khoá_bí_mật_phía_server,
                    định_danh_challenge || mã_người_dùng_nhập)

IF NOT constant_time_equal(expected_tag, row.code_tag):
    UPDATE otp_challenges
    SET failed_attempts = failed_attempts + 1
    WHERE challenge_id = :challenge_id
    COMMIT
    kết_thúc_thất_bại

UPDATE otp_challenges
SET consumed_at = thời_gian_hiện_tại
WHERE challenge_id = :challenge_id AND consumed_at IS NULL

GHI NHẬN xác_minh_otp_thành_công (nếu có) trong cùng giao dịch
COMMIT

CHỈ SAU COMMIT THÀNH CÔNG:
    hoàn_tất_trạng_thái_xác_thực_của_lần_đăng_nhập
    có_thể_cấp_phiên_nếu_đủ_mọi_yếu_tố
```

Các nhánh thất bại trong giả mã cần **kết thúc giao dịch đúng cách** (`ROLLBACK` hoặc `COMMIT` tùy có cập nhật bộ đếm hay không); mọi lỗi phải được xử lý mà không cấp phiên. Thao tác so sánh tag dùng cơ chế **so sánh hằng thời gian** thích hợp, không lộ thông báo cho biết phần nào của mã đúng.

Do bản ghi được khóa **trong toàn bộ đoạn kiểm tra và cập nhật**, yêu cầu thứ hai muốn dùng cùng challenge phải chờ. Sau khi request thứ nhất commit, request còn lại nhìn thấy `consumed_at` đã có giá trị và bị từ chối. Không để transaction mở trong lúc gọi mạng, gửi SMS hoặc xử lý lâu: các công việc đó phải tách khỏi vùng khóa cần ngắn gọn.

### 5.3. Cập nhật có điều kiện (*compare-and-set*)

Một cách khác là **một câu lệnh ghi có điều kiện** đủ ràng buộc. Phác thảo theo cú pháp kiểu SQL:

```sql
UPDATE otp_challenges
SET consumed_at = CURRENT_TIMESTAMP
WHERE challenge_id = :challenge_id
  AND account_id = :account_id
  AND purpose = :purpose
  AND request_binding = :request_binding
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
  AND failed_attempts < max_attempts
  AND code_tag = :candidate_code_tag
RETURNING challenge_id;
```

**Nếu cập nhật đúng một dòng**, request thắng quyền tiêu thụ; **nếu không cập nhật dòng nào**, không được cấp thành công. Hai request không thể cùng thay đổi bản ghi từ `NULL` sang một giá trị đã tiêu thụ khi cơ sở dữ liệu thực thi câu lệnh cập nhật đơn lẻ một cách nguyên tử và nhất quán.

Đây là **mẫu minh họa**, không phải lời đảm bảo về một hệ dữ liệu bất kỳ. Nó còn đòi hỏi:

- `candidate_code_tag` được tính từ **đúng dữ liệu ngữ cảnh** bằng khóa bí mật mà verifier quản lý.
- Giới hạn thử sai được cập nhật **nguyên tử** ở các nhánh mã sai; không cho phép đoán vô hạn chỉ vì câu lệnh xác minh trả 0 dòng.
- Cơ sở dữ liệu cung cấp **ngữ nghĩa ghi có điều kiện thích hợp**; kết quả `RETURNING` hoặc số dòng ảnh hưởng phải được kiểm tra.
- Nếu cần **so sánh hằng thời gian** nghiêm ngặt thay vì phép so sánh tag trong SQL, dùng mẫu giao dịch `SELECT ... FOR UPDATE` kết hợp so sánh ở verifier.
- Không phát hành session cho tới khi write đã **commit chắc chắn**.

### 5.4. Vì sao ràng buộc duy nhất không phải luôn là giải pháp duy nhất?

Có thể lưu bảng `otp_consumptions` với khóa duy nhất trên `challenge_id`. Khi hai transaction cùng cố thêm `challenge_id`, chỉ một lần insert được commit; lần kia nhận lỗi trùng khóa. Đây là một thiết kế phù hợp **nếu tất cả đường xác minh đều phải đi qua insert đó trước khi cấp quyền**, và transaction xử lý lỗi/rollback đúng.

Tuy nhiên, chỉ thêm unique index mà **vẫn cấp session trước khi insert commit** thì không bảo vệ được quyền truy cập. Unique constraint bảo vệ **dữ liệu**, còn logic cấp phiên phải tuân theo kết quả của thao tác nguyên tử.

## 6. Mẫu 2 — OTP đã phát: khi mất phản hồi hoặc gặp retry

Ngay cả khi hệ thống chỉ chấp nhận OTP một lần, người dùng có thể gặp trường hợp khó hiểu:

1. Request A xác minh OTP hợp lệ và ghi `CONSUMED` thành công.
2. Mạng bị ngắt trước khi trình duyệt nhận phản hồi.
3. Trình duyệt tự gửi lại Request A hoặc người dùng nhấn nút lần nữa.
4. Request B bị từ chối vì mã đã dùng.

Đó **không phải bằng chứng rằng cơ chế nguyên tử lỗi**. Ngược lại, hành vi “mã đã dùng không được chấp nhận lại” là yêu cầu bảo mật đúng.

### 6.1. Phân biệt retry vận chuyển và xác minh OTP lần hai

- **Retry vận chuyển:** người dùng muốn biết kết quả của lần xác thực đã thực hiện.
- **Xác minh lại OTP:** yêu cầu tiêu thụ một bằng chứng đã được dùng lần nữa.

Hệ thống có thể cung cấp UX tốt hơn bằng **idempotency key** hoặc `request_id` gắn với **cùng một lần đăng nhập và cùng client/phiên hợp lệ**. Khi nhận retry chính xác của request đã thành công, server có thể trả về **trạng thái kết quả đã lưu** sau khi kiểm tra đúng người gọi và quyền truy cập, **không xác minh lại OTP và không cấp thêm một phiên độc lập**.

**Cẩn trọng:** Không được thiết kế “đã tiêu thụ nhưng ai biết mã và idempotency key đều nhận lại session/token”. Kết quả được truy xuất phải bị ràng buộc an toàn với lần yêu cầu gốc. Nếu không bảo đảm được ràng buộc này, phương án an toàn hơn là yêu cầu **một OTP mới**.

### 6.2. Ba trạng thái phản hồi phải phân biệt

| Trạng thái thực tế | Tình huống | Cách xử lý |
| --- | --- | --- |
| **Commit chưa xảy ra** | Giao dịch rollback trước khi tiêu thụ | Có thể xác minh lại nếu OTP còn hạn/chưa dùng và chính sách cho phép |
| **Commit đã xảy ra** | OTP đã được tiêu thụ, phản hồi bị mất | Không cho xác minh lại; phục hồi kết quả theo request đã ràng buộc hoặc dùng OTP mới |
| **Không biết commit có xảy ra không** | Lỗi mạng giữa verifier và kho lưu | Phải **truy vấn trạng thái có thẩm quyền** trước khi quyết định; không đoán thành công/thất bại |

Nguyên tắc này liên quan **độ bền của transaction**: chỉ dựa vào việc client nhận lỗi timeout không nói được transaction ở kho dữ liệu đã commit hay chưa.

## 7. TOTP: không có bản ghi cấp mã riêng cho mỗi bước thời gian

**Time-based One-Time Password (TOTP)** dựa trên một secret đã chia sẻ và giá trị thời gian. Verifier có thể tính mã hợp lệ cho một vài bước thời gian quanh hiện tại để bù sai lệch đồng hồ. Không nhất thiết có một bản ghi “đã cấp mã TOTP số 123” trước khi người dùng nhập.

Điều đó làm cách tiêu thụ khác OTP do server phát hành: verifier phải **ghi nhớ OTP/đơn vị thời gian nào đã được chấp nhận** cho **authenticator cụ thể**.

### 7.1. Điều kiện xác minh TOTP

Một lần xác minh đúng cần:

1. Xác định `factor_id` đã đăng ký với tài khoản, không lẫn seed của người khác.
2. Chọn cửa sổ thời gian và sai lệch đồng hồ được cho phép theo chính sách.
3. Xác minh giá trị mã trên **đúng authenticator**.
4. Kiểm tra mã tương ứng **chưa được sử dụng thành công** trong khoảng hiệu lực.
5. Ghi nhận tiêu thụ một cách **nguyên tử**, rồi mới cấp thành công.
6. Áp dụng giới hạn thử sai ở cấp tài khoản/authenticator, không chỉ trong một request.

**Chính xác của TOTP không chỉ là công thức tính mã.** RFC 6238 nêu rõ verifier **không được chấp nhận lần thử thứ hai của một OTP sau khi đã xác minh thành công lần đầu**.

### 7.2. Hai cách biểu diễn trạng thái

| Mô hình | Trạng thái được lưu | Ưu điểm | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Bước thời gian cuối được chấp nhận** | `last_accepted_step` cho từng authenticator | Gọn, có thể cập nhật điều kiện để chỉ tăng | Có thể từ chối các mã hợp lệ của bước cũ; cần xử lý sai lệch, đồng bộ và trùng mã |
| **Tập bước/giá trị đã tiêu thụ còn hiệu lực** | Các giá trị đã được chấp nhận, lưu bằng tag được bảo vệ kèm thời hạn | Diễn đạt trực tiếp “mã này chưa được dùng” trong cửa sổ | Cần ràng buộc duy nhất, cleanup, tránh lưu OTP rõ |

Với mô hình `last_accepted_step`, có thể dùng logic **chỉ tăng bộ đếm**:

```text
matched_step = bước_thời_gian_được_xác_minh_hợp_lệ

UPDATE authenticator_state
SET last_accepted_step = matched_step
WHERE factor_id = :factor_id
  AND last_accepted_step < matched_step

THÀNH CÔNG CHỈ KHI đúng một bản ghi được cập nhật.
```

Đây là giả mã: phải xử lý giá trị ban đầu chưa có step, trạng thái bị khóa/revoked và time-window trước khi ghi. Cách “chỉ tăng” có thể **cố ý từ chối** một OTP của bước thời gian trước vẫn còn trong cửa sổ sau khi đã chấp nhận một bước mới hơn. Đây thường là đánh đổi an toàn nhưng cần mô tả trong UX, kiểm thử đồng hồ lệch và tương thích thiết bị.

### 7.3. Tại sao “unique theo time step” chưa bao quát hết?

TOTP sáu chữ số có không gian mã hữu hạn. **Hiếm nhưng có thể** hai bước thời gian khác nhau tạo ra cùng chuỗi số. Khi cửa sổ xác minh chồng lấn, một verifier không được tái chấp nhận **cùng OTP còn hiệu lực** chỉ vì lần sau tìm thấy nó ở một time step khác.

Vì vậy, nếu dùng bảng tiêu thụ theo `(factor_id, step)`, cần định nghĩa cách:

- Chọn bước khớp trong số các bước được cho phép.
- Ngăn cùng giá trị OTP đã chấp nhận được công nhận lần hai **trong khoảng còn hiệu lực**.
- Ràng buộc một lần tiêu thụ với đúng authenticator và chính sách time window.
- Duy trì cơ chế nguyên tử khi các yêu cầu đồng thời chọn **các bước khớp khác nhau**.

Một phương án là lưu **tag HMAC của mã đã chấp nhận gắn với factor** trong suốt khoảng còn hiệu lực và dùng **ràng buộc duy nhất hoặc conditional insert** khi tiêu thụ; kết hợp kiểm tra bước thời gian và giới hạn retry. Không lưu TOTP dạng rõ trong key, log hoặc bảng. Hạn dùng của tag phải bao phủ **toàn bộ khoảng mà mã có thể còn được chấp nhận**, kể cả độ lệch cho phép.

### 7.4. Thay đổi đồng hồ và thời gian hết hạn

- Đồng hồ verifier và authenticator cần sai lệch trong mức cho phép.
- Cửa sổ quá rộng làm tăng số mã có thể được thử và làm phức tạp chống replay.
- Các verifier song song phải dùng chính sách cửa sổ nhất quán, tránh nơi này chấp nhận mã đã bị nơi khác đánh dấu đã dùng.
- Khi đồng bộ đồng hồ hoặc hạ tầng thời gian có sự cố, không được tự “nới cửa sổ vô hạn” để giữ tỷ lệ đăng nhập thành công.

**Không suy ra rằng vì mã TOTP hiển thị mới trên ứng dụng nên lần thử của cùng một mã đã sử dụng trước đó sẽ hợp lệ.** Cùng một mã trong cùng khoảng hiệu lực phải tuân theo trạng thái tiêu thụ.

## 8. HOTP: bộ đếm cũng phải cập nhật nguyên tử

**HMAC-based One-Time Password (HOTP)** dùng một **counter** thay vì thời gian. Verifier có thể kiểm tra một khoảng counter phía trước để xử lý trường hợp token tạo mã nhưng chưa được dùng.

Nếu hai request cùng xác minh HOTP hợp lệ và đều đọc counter cũ, cả hai có thể cùng chấp nhận mã trước khi counter được tăng. Vì vậy, **việc xác minh mã và tiến counter là một quyết định nguyên tử**.

Ví dụ logic:

```text
BEGIN TRANSACTION
    LOCK authenticator_state FOR factor_id
    kiểm_tra_factor_chưa_bị_thu_hồi
    tìm counter khớp trong khoảng cho phép
    nếu không khớp hoặc vượt giới hạn thử: từ_chối
    chỉ cho phép counter khớp CAO HƠN counter đã tiêu thụ
    cập_nhật last_accepted_counter = counter khớp
COMMIT
sau commit mới chấp nhận xác minh
```

Một **conditional update** hoặc CAS có thể thay khóa dòng nếu kho dữ liệu bảo đảm thao tác cập nhật **theo đúng trạng thái hiện tại**. Nếu request A tiêu thụ counter cao hơn trước, request B đang chờ với counter cũ **không được chấp nhận** khi nó tới lượt.

HOTP cần quy trình **đồng bộ lại bộ đếm** khi thiết bị và verifier lệch nhau. Đây là luồng nhạy cảm: không nên cho phép người dùng quay counter về trước tùy ý hoặc bỏ qua bảo vệ xác minh. Chi tiết cửa sổ look-ahead và resynchronization cần đối chiếu RFC 4226.

## 9. Recovery code: mỗi mã chỉ sử dụng được một lần

**Recovery codes** là phương thức dự phòng khi authenticator chính không có sẵn. Một số hệ thống cung cấp nhiều mã dự phòng, mỗi mã có thể sử dụng độc lập **đúng một lần**.

Cách quản lý có thể dùng:

```text
recovery_codes:
    account_id
    code_verifier
    consumed_at = NULL

Yêu cầu xác minh:
    tìm mã hợp lệ của đúng tài khoản
    kiểm tra chưa dùng + chưa thu hồi
    UPDATE consumed_at với điều kiện consumed_at IS NULL
    chấp nhận CHỈ KHI update commit thành công
```

Nếu mã được lưu bằng hash, quy trình phải chọn **phương pháp phù hợp với entropy của recovery codes** và mối đe dọa rò rỉ database. Recovery code nên được sinh với **độ ngẫu nhiên đủ mạnh**; có thể lưu dạng verifier không hồi phục được khi thiết kế phù hợp.

Khi một mã được dùng:

- Vô hiệu hóa **chính mã đó** ngay lập tức.
- Ghi nhận và thông báo sự kiện quan trọng cho chủ tài khoản.
- Áp dụng giới hạn thử sai và chính sách recovery đầy đủ.
- Không để người dùng chỉ cần đoán hoặc chọn lại mã cũ để khôi phục.

Một tập recovery codes được in trên giấy có thể hỗ trợ phục hồi, nhưng **không phải vì thế mỗi mã là một “yếu tố sở hữu”**. Recovery là một **đường thay thế có rủi ro riêng** cần được bảo vệ tương xứng.

## 10. Những cách triển khai thường không bảo đảm nguyên tử

| Cách triển khai | Vấn đề | Thay thế phù hợp |
| --- | --- | --- |
| `SELECT used=false`, xác minh, rồi `UPDATE used=true` không khóa/giao dịch | Hai request cùng đọc trạng thái cũ | Giao dịch khóa dòng hoặc conditional update |
| Chỉ lưu `used` trong bộ nhớ của một máy chủ | Multi-instance và restart làm mất tính nhất quán | Kho trạng thái có thẩm quyền dùng chung |
| Kiểm tra OTP rồi cấp session trước khi đánh dấu đã dùng | Có cửa sổ cấp quyền trùng lặp | Commit tiêu thụ trước khi cấp quyền |
| Dùng distributed lock có thời hạn nhưng không có CAS trên bản ghi | Lock hết hạn hoặc chủ lock bị lỗi có thể cho hai bên cùng tiếp tục | Conditional write/unique constraint; fencing nếu cần |
| Đọc từ cache/replica có độ trễ đồng bộ để quyết định `unused` | Verifier có thể đọc trạng thái cũ | Đọc/ghi nhất quán ở nguồn quyết định |
| Tạo bản ghi `used` nhưng không có ràng buộc duy nhất | Hai insert có thể đều thành công | Unique key đúng phạm vi và kiểm tra kết quả commit |
| Chỉ lưu TOTP `last_step` mà bỏ qua trùng giá trị trong cửa sổ | Có thể chấp nhận cùng mã khi nhiều step trùng nhau | Chính sách chọn step và dedupe giá trị/bước nhất quán |
| Chỉ so hạn sử dụng, không ghi trạng thái tiêu thụ | Mã đúng còn hạn có thể dùng nhiều lần | TTL **và** single-use state |
| Dùng check “mã đã dùng chưa” nhưng không giới hạn đoán thử | Không chống brute-force OTP | Bộ đếm/throttling phía server đồng bộ |
| Nếu DB timeout thì “cho qua OTP” | Bỏ hoàn toàn kiểm soát chống replay | Fail closed, hiển thị lỗi và phương án retry an toàn |

### 10.1. Redis và kho key-value có thể dùng không?

Có thể, nếu **phép ghi điều kiện là nguyên tử trên kho có thẩm quyền**. Ví dụ, đối với một tag OTP đã được xác minh hợp lệ, có thể dùng thao tác kiểu `SET key value NX EX ttl` để chỉ **request đầu tiên** tạo key thành công; các request còn lại thất bại vì key đã tồn tại.

```text
kiểm_tra_OTP_có_hợp_lệ_về_mặt_mật_mã_và_thời_gian

key = "consumed:" || factor_id || ":" || HMAC(secret, OTP)
won = atomic_SET_if_absent(key, "used", ttl=remaining_validity)

chỉ chấp nhận nếu won == TRUE
```

Đây là **mẫu tư duy**, chưa phải triển khai đủ production. Cần xét giới hạn thử sai, binding, thời hạn bao phủ toàn bộ cửa sổ hợp lệ, không lộ OTP trong key, và **độ bền của kết quả khi có failover**.

Lệnh atomic trên **một Redis primary** không tự đảm bảo trạng thái vừa ghi đã được sao chép bền vững sang primary kế tiếp khi replication bất đồng bộ hoặc failover. Nếu yêu cầu bảo đảm nghiêm ngặt rằng “một mã không bao giờ được tái chấp nhận” qua lỗi cụm/multi-region, phải chọn cơ chế lưu trữ và xác nhận commit **đáp ứng mức nhất quán/độ bền yêu cầu**, không chỉ dựa vào tính atomic của một câu lệnh khi cụm khỏe mạnh.

### 10.2. Chạy nhiều vùng địa lý

Một mô hình active-active dùng replication **eventual consistency** có thể cho hai region cùng nhìn mã chưa dùng và cùng cấp thành công. Giải pháp có thể là **điều phối về một nguồn quyết định**, **single-writer theo authenticator** hoặc dùng cơ sở dữ liệu cung cấp conditional write nhất quán phù hợp.

Không được khắc phục bằng cách “đồng bộ trạng thái sau khi đăng nhập” vì lúc đó quyền truy cập có thể đã được cấp ở cả hai nơi.

## 11. Chống đoán thử phải dùng chung ranh giới nguyên tử

OTP thường chỉ có một lượng giá trị hữu hạn; ví dụ mã sáu chữ số có tối đa một triệu tổ hợp. Nếu verifier cho thử liên tục, OTP có thể bị đoán đúng trước khi hết hạn.

**Single-use không thay thế rate limiting**. Đặc biệt, một thiết kế chỉ ghi `used` khi mã đúng nhưng không cập nhật thất bại ở nơi dùng chung có thể cho rất nhiều request đoán thử qua nhiều instances.

Chính sách nên xét:

- Giới hạn thử **theo challenge** và **theo tài khoản/authenticator**.
- Giới hạn tốc độ hoặc phát hiện hành vi bất thường theo IP/thiết bị khi phù hợp, nhưng không dựa vào IP duy nhất.
- Cập nhật bộ đếm lần sai **nguyên tử**, tránh hai request sai cùng thấy một lần thử còn lại.
- Hạn sử dụng ngắn phù hợp; thu hồi mã cũ khi phát mã mới theo chính sách.
- Chống enumeration và thông báo lỗi nhất quán; không lộ “mã đúng nhưng đã dùng” cho đối tượng không được phép tra cứu.
- Chính sách tạm ngưng/khôi phục hợp lý để không biến lockout thành công cụ gây từ chối dịch vụ cho người dùng hợp lệ.

**Không giữ lock database trong lúc gửi email/SMS**, chờ người dùng nhập mã hoặc gọi dịch vụ ngoài. Tạo/thay challenge cần giao dịch riêng, còn **xác minh và tiêu thụ** cần giao dịch ngắn, rõ ràng.

## 12. Cấp quyền sau khi tiêu thụ: kết quả OTP không phải toàn bộ MFA

Một OTP đúng chỉ chứng minh **bước xác minh tương ứng**. Hệ thống vẫn phải kiểm tra **các yếu tố khác** và trạng thái của **cùng lần đăng nhập** trước khi cấp session.

```mermaid
flowchart TD
    A["Nhận mã + context của login attempt"] --> B{"Đúng account, factor, purpose, hạn và số lần thử?"}
    B -- Không --> X["Từ chối"]
    B -- Có --> C["So khớp mã và thử tiêu thụ nguyên tử"]
    C --> D{"Commit tiêu thụ thành công?"}
    D -- Không --> X
    D -- Có --> E["Cập nhật login attempt: OTP factor completed"]
    E --> F{"Các yếu tố và policy đều đạt?"}
    F -- Không --> G["Chờ yếu tố còn thiếu hoặc từ chối"]
    F -- Có --> H["Tạo phiên mới theo quyền được phép"]
```

Nếu **ghi tiêu thụ OTP** và **ghi trạng thái hoàn tất xác thực** nằm trong cùng cơ sở dữ liệu, có thể đặt chúng trong một giao dịch. Nếu việc tạo session/token nằm ở một dịch vụ khác, không nên coi chuỗi cập nhật đa hệ thống là atomic chỉ vì chạy liên tiếp. Cần thiết kế **trạng thái xác thực đã commit**, kết quả request có thể truy vấn có kiểm soát, giao tiếp đáng tin và bù lỗi phù hợp.

**Không “hoàn tác trạng thái consumed”** chỉ vì bước tạo session gặp lỗi: cho phép OTP đã dùng được dùng lại dễ mở cửa replay. Thay vào đó, hỗ trợ retry an toàn dựa trên request gốc hoặc yêu cầu OTP mới.

## 13. Ma trận kiểm thử đồng thời và lỗi vận hành

Chỉ thực hiện trên **tài khoản, thiết bị và môi trường lab/staging được phép**, không thử trên tài khoản người khác hoặc hệ thống production khi chưa phê duyệt. Dùng OTP giả/test và nhật ký đã loại bỏ secrets.

| Mã kiểm thử | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **C1** | Hai request cùng mã hợp lệ, tới cùng instance gần như đồng thời | **Tối đa một** request được xác minh thành công |
| **C2** | Hai request cùng mã, đi qua hai instances khác nhau | Cũng chỉ **một** request thành công |
| **C3** | Nhiều request gần đồng thời với cùng challenge | Không có hơn một commit tiêu thụ/cấp quyền không được phép |
| **C4** | Mã đúng được gửi lại sau khi lần đầu thành công | Bị từ chối là mã đã dùng, hoặc chỉ phục hồi kết quả retry đã ràng buộc an toàn |
| **C5** | Cùng OTP nhưng thử cho account, purpose hoặc login attempt khác | Không vượt qua kiểm tra context/binding |
| **C6** | Hai OTP khác nhau của hai users độc lập | Không bị khóa toàn hệ thống vô lý; mỗi trường hợp theo trạng thái riêng |
| **C7** | Nhiều mã sai đồng thời ngay sát giới hạn thử | Bộ đếm/lockout không cho vượt chính sách |
| **T1** | TOTP hợp lệ cùng time step gửi hai lần | Lần thứ hai không được chấp nhận |
| **T2** | TOTP ở ranh giới cửa sổ và lệch đồng hồ cho phép | Không tái chấp nhận cùng mã; xử lý cửa sổ nhất quán |
| **T3** | Cùng mã TOTP có thể khớp hơn một time step trong cửa sổ | Dedupe không cho cùng giá trị được chấp nhận hai lần |
| **H1** | Hai HOTP requests cùng dựa vào counter cũ | Chỉ một lần tiêu thụ tiến counter thành công |
| **R1** | Recovery code được dùng rồi thử lại | Mã cũ bị từ chối; mã khác chưa dùng vẫn hoạt động theo chính sách |
| **F1** | DB lỗi trước commit | Không báo OTP thành công, không cấp session dựa trên kết quả chưa commit |
| **F2** | DB commit thành công nhưng phản hồi tới client mất | Không chấp nhận OTP lại; có xử lý retry an toàn |
| **F3** | Một instance/region failover sau khi ghi consumed | Không làm mất trạng thái tiêu thụ đã được xác nhận theo SLA bảo mật |
| **F4** | Kho trạng thái không truy cập được | **Fail closed**, có thông báo và đường thử lại hợp lệ |
| **P1** | OTP đúng nhưng yếu tố thứ nhất chưa đạt | Không cấp phiên đã xác thực đa yếu tố |
| **P2** | Request đã tiêu thụ mã nhưng thao tác đặc quyền khác mục đích | Không được dùng OTP đó để cấp quyền cho mục đích khác |

### 13.1. Kiểm thử cạnh tranh thế nào cho đúng?

Không chỉ chạy tuần tự hai request rồi kết luận “an toàn”. Phải tạo **khả năng giao nhau về thời gian** trong môi trường thử nghiệm, cho các request tranh chấp cùng trạng thái. Để chứng minh đầy đủ hơn, cần lặp nhiều lần và kiểm tra ở **hai tầng**:

1. **Kết quả trả về:** có bao nhiêu request được báo thành công.
2. **Trạng thái thực:** có bao nhiêu sự kiện xác minh được commit và có bao nhiêu phiên/quyền được cấp.

Kiểm tra **cả hai** vì một response có thể bị mất, trong khi transaction đã commit; hoặc ứng dụng có thể trả thất bại sau khi đã cấp quyền vì lỗi khác.

### 13.2. Bằng chứng đạt yêu cầu

Một báo cáo kiểm thử nên ghi:

- Loại OTP, mô hình lưu trữ, số instances và đặc tính nhất quán.
- Số request cạnh tranh, số lần thành công, số commit tiêu thụ, số phiên được cấp.
- Thời điểm, tình trạng hết hạn, chính sách sai lệch đồng hồ, bộ đếm thử.
- Kết quả khi failover, timeout và retry.
- Logs cho biết có hay không tranh chấp, từ chối vì đã dùng, lỗi kho lưu.

**Không cần và không nên lưu OTP còn hạn, seed, recovery code, session cookie hoặc token rõ** trong tài liệu kiểm thử.

## 14. Vận hành: giám sát, xử lý lỗi và ứng phó

| Tín hiệu | Có thể gợi ý | Cần làm gì? |
| --- | --- | --- |
| Nhiều lần từ chối mã đã tiêu thụ | Retry hợp lệ, click hai lần hoặc replay | Kiểm tra request IDs, thời điểm và ngữ cảnh, tránh tự coi mọi trường hợp là tấn công |
| Hai yêu cầu cùng báo xác minh thành công với một mã | **Sự cố bảo đảm single-use** | Điều tra giao dịch, kho dữ liệu, phạm vi yếu tố và phiên đã cấp |
| Tăng độ trễ/lock contention | Giao dịch OTP giữ lock quá lâu, hotspot tài khoản | Đo thời gian transaction, tách các gọi mạng và tối ưu phạm vi lock |
| Sai lệch kết quả giữa instances/regions | Cache/replication không nhất quán | Kiểm tra cơ chế read/write, failover và nguồn có thẩm quyền |
| Retry liên tục sau timeout | Phản hồi mất hoặc UX không rõ | Trạng thái request có thể truy vấn an toàn, thông báo phù hợp |
| Tăng số lần thử OTP sai | Brute-force, lỗi đồng hồ hoặc lỗi trải nghiệm | Rate limit, điều tra hoạt động, không khóa bừa toàn bộ |
| Mã hợp lệ bị từ chối gần ranh giới thời gian | Clock skew/time-window quá hẹp hoặc state dedupe | Kiểm tra NTP, time policy và thuật toán tiêu thụ |

### 14.1. Khi phát hiện OTP đã được chấp nhận nhiều lần

1. **Khoanh vùng** authenticator, challenge, hệ thống và thời gian ảnh hưởng.
2. **Ngăn cấp quyền thêm** qua đường xác minh lỗi; không tắt kiểm tra tiêu thụ để “giữ đăng nhập hoạt động”.
3. **Kiểm tra và thu hồi các phiên không hợp lệ** được cấp từ những lần xác minh trùng, theo chính sách ứng phó.
4. **Sửa điều kiện nguyên tử** hoặc kiến trúc replication/cache gây lỗi.
5. **Kiểm thử hồi quy** C1–C4, F1–F3 và các trường hợp TOTP/HOTP phù hợp.
6. **Theo dõi tái diễn**, cập nhật quy trình phản ứng và yêu cầu thông báo nếu có dữ liệu/tài khoản bị ảnh hưởng.

OTP nguyên tử không thay thế bảo vệ session, chống phishing hoặc recovery. Một mã chỉ dùng một lần vẫn có thể bị **chuyển tiếp thời gian thực trong lần đầu**, hoặc một token phiên có thể bị đánh cắp **sau** khi MFA thành công.

## 15. Bài tập thực hành và câu hỏi suy luận

### Bài tập 1 — Chỉ ra lỗi TOCTOU

Một hệ thống thực hiện `SELECT status` → kiểm tra mã → cấp session → `UPDATE status=used`. Hai yêu cầu đến hai instances cùng lúc. Vẽ timeline để giải thích vì sao có thể có hai lần thành công, rồi đề xuất một transaction hoặc conditional update thích hợp.

### Bài tập 2 — Thiết kế bảng OTP challenge

Thiết kế các trường tối thiểu cho OTP phát theo yêu cầu đăng nhập. Chỉ ra trường nào ràng buộc tài khoản/mục đích/phiên, trường nào xác định hết hạn và tiêu thụ, trường nào giới hạn đoán thử. Giải thích vì sao không lưu OTP sáu chữ số ở dạng rõ hoặc chỉ dùng hash không có bảo vệ thêm.

### Bài tập 3 — Dự đoán kết quả hai request

Request A và B cùng mã hợp lệ:

- A bắt đầu transaction và khóa bản ghi.
- B bắt đầu và đợi bản ghi.
- A commit `consumed_at`.
- B tiếp tục.

Hỏi B nhìn thấy trạng thái nào và vì sao B không được báo thành công?

### Bài tập 4 — So sánh TOTP và HOTP

Giải thích tại sao TOTP không nhất thiết có bản ghi cấp mã từng lần, còn HOTP cần duy trì counter. Đề xuất một dạng trạng thái nguyên tử cho mỗi loại. Nêu trường hợp **cùng mã TOTP khớp nhiều bước** trong một cửa sổ.

### Bài tập 5 — Retry khi mạng bị ngắt

OTP đã commit tiêu thụ thành công nhưng response mất. Thiết kế UX để người dùng không bị kẹt: kiểm tra trạng thái yêu cầu đã ràng buộc, không tiết lộ session cho người không được phép, hoặc yêu cầu OTP mới. Vì sao không nên “đặt lại unused” cho mã cũ?

### Bài tập 6 — Hai vùng địa lý

Mỗi region có một bản sao trạng thái OTP với replication chậm. Giải thích vì sao hai region có thể cùng cho qua một mã và đề xuất cách dùng một nguồn quyết định nhất quán. Nêu các tác động về latency và availability phải chấp nhận.

### Bài tập 7 — Recovery code

Một mã dự phòng được gửi đồng thời tới hai endpoint recovery. Nếu cả hai cùng chấp nhận nhưng chỉ có một bản ghi `used` cuối cùng, đó có phải kiểm soát đúng không? Hãy giải thích và sửa mô hình commit.

### Bài tập 8 — Đặt tiêu chí kiểm thử

Viết một checklist kiểm thử gồm: cùng mã cạnh tranh, mã hết hạn, mã sai vượt giới hạn, request khác mục đích, TOTP giáp ranh time window, lỗi kho lưu, failover và cấp session trước commit. Đối với mỗi ca, nêu **kết quả response** và **bằng chứng dữ liệu thực tế** cần kiểm tra.

### Câu hỏi tự đánh giá

1. Lỗi TOCTOU trong xác minh OTP là gì?
2. Vì sao TTL không bảo đảm OTP chỉ dùng một lần?
3. Một mutex trong một máy chủ có đủ khi hệ thống có nhiều instances không?
4. `SELECT FOR UPDATE` bảo vệ điều gì khi nằm trong đúng giao dịch?
5. Một conditional update được coi là thắng khi nào?
6. Vì sao phải kiểm tra số dòng được cập nhật hoặc kết quả insert duy nhất?
7. TOTP có trạng thái tiêu thụ khác OTP do server cấp thế nào?
8. Cần lưu gì để HOTP không tái chấp nhận counter cũ?
9. Khi commit thành công nhưng response bị mất, có nên dùng lại OTP không?
10. Redis `SET NX` có bảo đảm chống replay qua mọi failover không?
11. Vì sao cập nhật số lần nhập sai cần nguyên tử?
12. OTP đã tiêu thụ thành công có đồng nghĩa mọi yêu cầu MFA để cấp phiên đã đạt không?

## 16. Gợi ý đáp án và tiêu chí đánh giá

**Bài tập 1:** Hai requests cùng thấy `UNUSED` trước khi bên nào ghi, rồi cả hai có thể cấp session. Đặt việc kiểm tra và chuyển trạng thái trong một transaction có khóa bản ghi hoặc conditional update, chỉ cho phép **một commit thành công**.

**Bài tập 3:** B sau khi được mở khóa phải đọc trạng thái đã được commit từ A: `consumed_at` khác `NULL`. B bị từ chối, dù mã vẫn đúng và chưa hết hạn.

**Bài tập 4:** TOTP được tính từ secret và thời gian; cần quản lý step/OTP đã chấp nhận. HOTP dựa vào counter, nên phải tiến bộ đếm theo một thao tác nguyên tử và không quay lại. Cửa sổ TOTP có thể chứa hai bước tạo **cùng chuỗi mã**, nên chỉ khóa một `step` chưa đủ chống mọi trường hợp dùng lại giá trị mã.

**Bài tập 5:** Không cho OTP cũ trở lại `UNUSED`. Phân biệt kết quả transaction với kết quả giao nhận response; phục hồi trạng thái của **cùng request** qua một cơ chế có ràng buộc an toàn hoặc yêu cầu mã mới.

**Bài tập 6:** Eventual consistency cho phép hai region đọc `unused` độc lập. Cần single-writer hoặc kho conditional-write với mức nhất quán đủ mạnh; chấp nhận chi phí độ trễ hoặc availability theo kiến trúc.

**Bài tập 7:** Không đúng: **hai lần chấp nhận** là vi phạm single-use dù dữ liệu cuối cùng chỉ có một `used`. Phải kiểm soát điều kiện tiêu thụ **trước** khi trả thành công hay cấp quyền.

Một lời giải đạt yêu cầu phải chỉ rõ:

1. **Phạm vi duy nhất** được bảo vệ (challenge/factor/mã/cửa sổ hiệu lực).
2. **Điểm commit/linearization** quyết định ai được thắng.
3. **Điều kiện thất bại** cho request đến sau hoặc request không đúng ngữ cảnh.
4. **Thứ tự cấp quyền:** sau khi trạng thái tiêu thụ đã commit, không trước đó.
5. **Bằng chứng kiểm thử đồng thời** ở cả response và trạng thái/phiên thực.

## 17. Tổng kết

Mã dùng một lần chỉ thực sự “một lần” khi hệ thống bảo đảm **một lần tiêu thụ thành công được ghi nhận nguyên tử** trong mọi tình huống xác minh đồng thời. Việc kiểm tra mã đúng, còn hạn và “chưa dùng” bằng các thao tác rời rạc là nguyên nhân điển hình của **race condition**.

Với OTP cấp theo yêu cầu, có thể dùng **giao dịch khóa bản ghi**, **cập nhật có điều kiện** hoặc **unique constraint** gắn với đúng ngữ cảnh. Với **TOTP**, cần lưu và đồng bộ trạng thái bước/giá trị đã chấp nhận; với **HOTP**, phải tiến counter nguyên tử; với **recovery codes**, mỗi mã phải được vô hiệu hóa sau lần dùng đầu. Dù chọn kho dữ liệu nào, các verifier phải dựa vào **nguồn trạng thái nhất quán**, không cấp session trước khi tiêu thụ được commit, và **thất bại an toàn** khi không thể xác minh kết quả.

Cuối cùng, single-use chỉ xử lý **replay của bằng chứng OTP**. Đánh giá MFA hoàn chỉnh còn phải xem chống phishing, bảo vệ phiên/token, giới hạn đoán thử, thay authenticator và quy trình khôi phục tài khoản.

### Tài liệu tham khảo

- [IETF RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): bước thời gian, cửa sổ kiểm tra và yêu cầu không chấp nhận lại mã đã xác minh.
- [IETF RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): xác minh dựa trên counter, look-ahead và đồng bộ.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): OTP authenticators, replay resistance, verifier và yêu cầu mức bảo đảm.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, authenticator lifecycle và chống phát lại.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, OTP, recovery và rủi ro triển khai.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác minh, giới hạn thử sai và các kiểm soát liên quan.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): ràng buộc bằng chứng với mục đích và hành động nhạy cảm.
