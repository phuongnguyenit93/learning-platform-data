# Chống đổi liên tục

Một người dùng vừa đổi mật khẩu vì nghi ngờ tài khoản bị lộ. Vài giây sau, hàng loạt yêu cầu đổi mật khẩu khác xuất hiện từ những phiên đăng nhập không quen thuộc. Hệ thống nên làm gì? **Chặn mọi lần đổi trong 24 giờ** nghe có vẻ an toàn, nhưng lại có thể ngăn chính chủ sở hữu khôi phục tài khoản. Ngược lại, nếu không giới hạn gì, kẻ tấn công có phiên bị chiếm đoạt có thể liên tục thay credential, gây gián đoạn hoặc tiêu tốn tài nguyên password hashing của máy chủ.

**Chống đổi liên tục** là thiết kế giới hạn, xác minh và điều phối những thao tác thay đổi mật khẩu trong thời gian ngắn. Mục tiêu không phải ngăn người dùng chủ động đổi mật khẩu, mà là **ngăn lạm dụng, đảm bảo chỉ người được xác thực đủ mức có quyền thay credential, chống ghi đè khi có request cạnh tranh và vẫn duy trì đường khôi phục khẩn cấp**.

Bài học thuộc chương **Đổi mật khẩu**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng tới lưu và xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2 và thực hành salt, điều chỉnh work factor, nâng cấp hash, bảo vệ luồng đăng nhập. Bài này tập trung vào **tính an toàn của luồng đổi mật khẩu**, từ rate limiting, reauthentication, bảo vệ thao tác ghi DB đến xử lý session và giám sát.

## 1. “Đổi liên tục” có thể là hợp lệ hoặc là tấn công

Không thể phân loại thao tác chỉ bằng số lần thay đổi trong một khoảng ngắn:

| Tình huống | Nguyên nhân có thể | Rủi ro cần quan tâm |
| --- | --- | --- |
| Người dùng đổi mật khẩu rồi phát hiện đã nhập nhầm | Thao tác hợp lệ | Cooldown quá cứng gây khóa tài khoản không cần thiết |
| Người dùng vừa bị lộ mật khẩu, cần đổi lại ngay | Ứng phó sự cố hợp lệ | Chặn đổi khẩn cấp khiến người dùng bị mắc kẹt |
| Kẻ tấn công đánh cắp một session | Thao tác trái phép từ phiên còn hoạt động | Đổi credential để giành quyền hoặc cản trở chủ tài khoản |
| Hai thiết bị cùng gửi yêu cầu đổi | Race condition, retry hoặc ứng dụng gửi lặp | Kết quả cuối không xác định, ghi đè password mới |
| Bot liên tục gọi endpoint đổi mật khẩu | Lạm dụng tài nguyên | CPU/RAM cạn vì Argon2id, bcrypt, scrypt, PBKDF2 |
| Quy trình reset gửi nhiều email/token liên tiếp | Lạm dụng phương thức phục hồi | Spam, chiếm quyền qua kênh khôi phục, token state sai |
| Người dùng dùng trình quản lý mật khẩu đồng bộ chậm | Thao tác hợp lệ nhưng có retry | Trả lỗi không rõ có thể gây thêm request lặp |

Vì vậy, hệ thống cần phân biệt **lượt yêu cầu** (*attempt*), **lượt thay đổi thực sự đã commit**, **phiên/người thực hiện**, và **mức độ xác thực**. Chỉ dùng một trường `last_password_changed_at` rồi từ chối mọi request mới là không đủ.

## 2. Đổi mật khẩu và đặt lại mật khẩu là hai luồng khác nhau

**Change password** thường được bắt đầu bởi người dùng đã đăng nhập, nhiều hệ thống yêu cầu nhập mật khẩu hiện tại và xác thực lại hoặc MFA. **Reset password** sử dụng một quy trình khôi phục độc lập khi người dùng quên mật khẩu hoặc mất khả năng đăng nhập; nó cần chứng cứ khôi phục đủ mạnh, thường là token có thời hạn và chỉ dùng một lần.

| Tiêu chí | Đổi mật khẩu khi đang đăng nhập | Đặt lại mật khẩu qua khôi phục |
| --- | --- | --- |
| Điểm xuất phát | Phiên được xác thực | Chứng cứ phục hồi danh tính/tài khoản |
| Xác thực quyền thay đổi | Mật khẩu cũ/re-authentication/MFA hoặc cơ chế tương đương theo policy | Token khôi phục hợp lệ và các biện pháp xác thực bổ sung theo rủi ro |
| Rủi ro chính | Session bị đánh cắp, CSRF, thay đổi đồng thời | Đánh cắp email, dò/chiếm token, lạm dụng gửi thông báo |
| Giới hạn tần suất | Theo người dùng, phiên/nguồn và toàn hệ thống | Theo yêu cầu phát token, xác nhận token, account/nguồn/toàn hệ thống |
| Khi cần đổi khẩn cấp | Có thể cần step-up, không khóa cứng vô hạn | Có đường phục hồi an toàn không phụ thuộc mật khẩu cũ |

**Không dùng cooldown của luồng change để vô hiệu hóa hoàn toàn luồng reset hợp lệ.** Nếu đã xác định nguy cơ bị chiếm quyền, người dùng cần một con đường khôi phục được bảo vệ riêng. Ngược lại, reset cũng không được trở thành cách vượt qua mọi giới hạn và xác thực lại.

## 3. Các lớp phòng vệ chống đổi liên tục

Không một cơ chế đơn lẻ nào giải quyết đủ mọi loại tấn công:

| Lớp bảo vệ | Câu hỏi nó giải quyết |
| --- | --- |
| **Reauthentication / step-up** | Chủ thể đang giữ phiên có đủ quyền đổi mật khẩu không? |
| **MFA theo chính sách và tín hiệu rủi ro** | Có cần thêm bằng chứng khi thiết bị/IP mới hoặc hành vi bất thường không? |
| **Rate limiting trước KDF** | Có ngăn bot yêu cầu máy chủ xác minh/hash vô hạn không? |
| **Giới hạn theo account và nguồn** | Có phát hiện nhiều lần đổi tập trung hoặc từ nguồn phân tán không? |
| **Cooldown mềm và cảnh báo** | Có giảm tần suất thao tác không bình thường mà không khóa nạn nhân không? |
| **Giao dịch/CAS theo credential version** | Hai request có thể ghi đè nhau không? |
| **Vô hiệu hóa session và token cần thiết** | Sau khi đổi, phiên cũ còn lợi dụng được không? |
| **Audit và cảnh báo người dùng** | Chủ tài khoản có biết về lần đổi không mong muốn không? |
| **Luồng reset/khôi phục độc lập** | Người dùng thật có lấy lại quyền kiểm soát khi credential bị chiếm không? |

Điểm quan trọng: **rate limiting kiểm soát số thao tác; reauthentication kiểm soát quyền; kiểm soát phiên giới hạn hậu quả; CAS bảo vệ tính nhất quán**. Không nên dùng một ngưỡng đếm để thay thế tất cả.

## 4. Quy trình đổi mật khẩu an toàn

Một luồng trực quan có thể diễn ra theo thứ tự:

```mermaid
flowchart TD
    A[Người dùng yêu cầu đổi mật khẩu] --> B[HTTPS, CSRF nếu cần, xác thực phiên]
    B --> C[Rate limit nguồn/account/session và ngân sách KDF]
    C --> D{Được tiếp nhận?}
    D -->|Không| E[Throttling/step-up hoặc phục hồi có kiểm soát]
    D -->|Có| F[Reauthentication theo policy]
    F --> G{Đủ bằng chứng hiện tại?}
    G -->|Không| H[Từ chối, ghi nhận rủi ro]
    G -->|Có| I[Kiểm tra mật khẩu mới và chính sách]
    I --> J[Hash mới trên server với salt mới]
    J --> K[Transaction/CAS theo credential version]
    K --> L{Commit thành công?}
    L -->|Không| M[Không ghi đè; yêu cầu tải lại/xác thực lại]
    L -->|Có| N[Thu hồi phiên/token cần thiết, thông báo]
    N --> O[Giám sát sự kiện đổi thành công]
```

Để bảo đảm an toàn:

1. **Xác định người dùng từ session/tài khoản đã xác thực phía server**, không lấy `account_id` tùy ý từ body request làm người được đổi mật khẩu.
2. **Kiểm soát nguồn và rate limit trước tác vụ KDF** để tránh vừa bị spam vừa tốn CPU/RAM.
3. **Yêu cầu xác thực lại phù hợp cho hành động nhạy cảm**, đặc biệt với phiên lâu chưa xác thực hoặc tín hiệu bị chiếm quyền. Biện pháp có thể là nhập lại mật khẩu hiện tại, MFA, passkey challenge hoặc step-up khác theo thiết kế.
4. **Xác minh mật khẩu hiện tại bằng verifier đã lưu** nếu chính sách yêu cầu. Không so sánh plaintext với hash và không tạo hash mới với salt mới rồi so chuỗi.
5. **Kiểm tra mật khẩu mới** về độ dài, danh sách mật khẩu bị lộ/phổ biến và quy tắc byte/Unicode nhất quán. Không tự cắt, hạ chữ thường hay làm biến đổi âm thầm.
6. **Sinh verifier mới ở phía server** bằng Argon2id hoặc password hasher được phê duyệt, với salt mới và cost hiện hành.
7. **Cập nhật nguyên tử có điều kiện** trên phiên bản credential để tránh request cũ ghi đè request mới.
8. **Xử lý session, refresh token, thông báo, audit và xác nhận thành công** theo chính sách rủi ro.

Các bước có thể được tổ chức khác trong hệ thống cụ thể; bất biến là **không tạo quyền đổi credential chỉ từ việc có một session yếu**, không ghi mật khẩu rõ và không tạo kết quả thành công nếu DB chưa commit.

## 5. Reauthentication quan trọng hơn khóa đổi theo thời gian

Một session được tạo từ nhiều ngày trước có thể còn hiệu lực; nó **không nhất thiết** là bằng chứng đủ mới cho việc đổi mật khẩu. Nếu chỉ cần cookie còn sống là thay credential được, người đánh cắp cookie có thể khóa chủ tài khoản ra ngoài.

Một policy thực dụng có thể đánh giá:

- **Độ mới của lần xác thực**: hành động nhạy cảm có yêu cầu xác minh lại nếu phiên đã quá cũ không?
- **Yếu tố xác thực**: có cần MFA/passkey challenge khi đổi mật khẩu hoặc khi mức rủi ro tăng không?
- **Thay đổi ngữ cảnh**: thiết bị mới, địa chỉ mạng bất thường, thay đổi phương thức khôi phục hoặc nhiều lần đổi gần nhau.
- **Độ tin cậy của phiên**: phiên vừa được tạo có yếu tố xác thực nào, đang dùng quyền gì và đã qua bước step-up cần thiết chưa?

Mật khẩu hiện tại có thể được xác minh bằng `verify(stored_verifier, current_password)`. Nếu dùng MFA hoặc phương thức passwordless, cần có cách step-up tương đương theo policy thay vì mặc định mọi người đều phải biết mật khẩu cũ. **Những bằng chứng dùng để step-up không được lấy từ chính request chưa được tin cậy.**

Ví dụ về quyết định:

| Tình huống | Phản ứng hợp lý |
| --- | --- |
| Phiên vừa qua MFA, thao tác đổi mật khẩu lần đầu | Kiểm tra điều kiện, thực hiện thay đổi theo policy |
| Phiên lâu không xác thực, yêu cầu đổi liên tục | Yêu cầu reauthentication hoặc step-up |
| Nhiều yêu cầu từ phiên/nguồn mới đáng ngờ | Giới hạn, cảnh báo, kiểm tra thêm |
| Người dùng báo bị lộ mật khẩu | Cho phép **đường khẩn cấp xác thực đủ mạnh**, không bắt chờ một cooldown cứng kéo dài |
| Thiết bị bị mất, người dùng không còn phiên tin cậy | Dẫn tới quy trình khôi phục được bảo vệ riêng |

**Không áp đặt chính sách đổi mật khẩu định kỳ tùy tiện** để “tăng an toàn”. Các hướng dẫn xác thực hiện đại không khuyến khích bắt đổi theo lịch khi không có bằng chứng mật khẩu bị lộ. Giới hạn chống lạm dụng phải khác với việc cưỡng bức đổi theo chu kỳ.

## 6. Thiết kế rate limiting nhiều lớp cho endpoint đổi mật khẩu

Để chống bot, người dùng vô ý thao tác lặp và kẻ tấn công phân tán, rate limiter có thể dùng:

| Khóa giới hạn | Mục đích | Điều phải tránh |
| --- | --- | --- |
| **Nguồn IP/prefix đáng tin** | Giảm spam từ một mạng | Nhầm người dùng chung NAT với cùng một attacker |
| **Authenticated account ID** | Chặn đổi tập trung từ nhiều IP | Để attacker khóa cứng tài khoản nạn nhân bằng vài request |
| **Session/device được xác minh** | Giảm request lặp từ một phiên | Tin cookie dễ giả hoặc fingerprint làm căn cứ duy nhất |
| **Tenant/toàn cụm** | Giữ ngân sách dịch vụ khi có đợt abuse | Ngưỡng quá chặt gây ảnh hưởng cả tổ chức |
| **Số attempt reauthentication thất bại** | Hạn chế thử mật khẩu cũ hoặc MFA | Trộn với bộ đếm đổi mật khẩu thành công |
| **Số lần đổi đã commit** | Quan sát biến động credential thực tế | Tăng bộ đếm thành công trước khi DB thực sự commit |
| **Yêu cầu reset/token/email** | Chống spam luồng khôi phục | Coi reset là endpoint không bị giới hạn |

Ngưỡng ví dụ như “3 yêu cầu thay đổi/phút/phiên” hay “5 lần đổi thành công/ngày/tài khoản” **chỉ là ví dụ thiết kế để thảo luận**, không phải mức chuẩn. Tùy sản phẩm, người dùng hợp lệ có thể cần nhiều lần đổi gần nhau, nhất là sau sự cố tài khoản.

### Đếm attempt và đếm change thành công riêng

```text
Attempt limiter:
    Được dùng TRƯỚC khi verify mật khẩu cũ hoặc hash mật khẩu mới.
    Mục đích: giới hạn CPU/RAM và số lần thử.

Successful-change signal:
    Chỉ tăng SAU khi transaction đổi verifier commit thành công.
    Mục đích: phát hiện đổi bất thường, audit và kích hoạt step-up.

Failure/risk signal:
    Theo dõi reauthentication sai, token reset lỗi, nhiều thiết bị.
    Mục đích: đánh giá abuse, không cấp quyền đổi credential.
```

Nếu hai request cùng lúc đều vượt qua admission control, **đó chưa phải bảo đảm cho phép cả hai cùng commit**. Quy tắc về số lần đổi thành công, credential version và tình trạng bảo mật của account phải được kiểm tra/cập nhật **nguyên tử** tại điểm commit.

### Fixed window, sliding window và token bucket

| Thuật toán | Đặc tính | Điểm cần kiểm tra |
| --- | --- | --- |
| **Fixed window** | Đếm trong một khoảng cố định, dễ triển khai | Burst tại ranh giới cửa sổ; atomic increment và TTL |
| **Sliding window** | Đếm trong khoảng trượt, giúp quan sát spike đều hơn | Số trạng thái, TTL, chi phí lưu trữ |
| **Token bucket** | Cho phép burst nhỏ rồi bổ sung token theo nhịp | Capacity, refill rate, cập nhật nguyên tử và clock |

Với rate limiter phân tán, không dùng chuỗi `GET` → `SET` không nguyên tử. Redis script, gateway được bảo trì hoặc một dịch vụ limiter có tính nhất quán rõ ràng có thể giúp tránh lost update. Nếu kiểm tra nhiều khóa bằng các phép gọi độc lập, phải hiểu rằng những phép kiểm tra đó **không tự trở thành giao dịch nguyên tử đa khóa**, nhất là khi triển khai Redis Cluster.

## 7. Cooldown mềm thay vì khóa cứng vô thời hạn

**Cooldown** là khoảng thời gian giãn giữa các hành động. Nó hữu ích khi giúp người dùng tránh thao tác lặp nhầm, nhưng dễ phản tác dụng nếu kẻ xấu gây ra cooldown cho tài khoản người khác.

| Chính sách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Không có cooldown, chỉ reauthentication | Ít cản trở khôi phục khẩn cấp | Có thể bị lạm dụng nếu limiter/step-up yếu |
| Giãn nhịp ngắn theo phiên/nguồn | Giảm spam và accidental double-submit | Cần xử lý retry và hiển thị UI rõ |
| Cooldown mềm theo account + step-up | Giảm đổi hàng loạt, vẫn có cách tiếp tục khi đủ bằng chứng | Cần thiết kế kênh step-up an toàn |
| Khóa account cố định nhiều giờ sau vài lần đổi | Dễ lập trình | Kẻ tấn công có thể cố ý khóa nạn nhân; ngăn xử lý sự cố thật |
| Quy trình rà soát tăng cường khi rủi ro cao | Phù hợp hành động bất thường | Có thể làm tăng gánh nặng hỗ trợ và ảnh hưởng UX |

**Ưu tiên phản ứng theo rủi ro hơn một lệnh cấm đổi tuyệt đối.** Có thể thông báo rằng thao tác tiếp theo cần xác thực lại, yêu cầu MFA hoặc chuyển sang quy trình phục hồi. Đối với trường hợp có dấu hiệu bị chiếm quyền, chính sách nên có cách thực hiện một **thao tác thay đổi mật khẩu khẩn cấp, đủ mạnh và có kiểm toán** dù ngưỡng đổi bình thường đã chạm.

Cooldown không thay thế việc kiểm tra mật khẩu hiện tại, bảo vệ CSRF và giới hạn số request đắt tài nguyên. Một client cố tình gửi 1.000 yêu cầu trong thời gian chờ vẫn phải bị chặn từ sớm.

## 8. Password hashing làm thao tác đổi mật khẩu tốn tài nguyên

Trong một lần đổi mật khẩu tiêu chuẩn, máy chủ có thể phải:

1. **Verify mật khẩu hiện tại**, tính password KDF với tham số đã lưu.
2. **Kiểm tra mật khẩu mới có trùng mật khẩu hiện tại hoặc lịch sử không**, có thể phát sinh thêm phép verify nếu áp dụng chính sách lịch sử.
3. **Hash mật khẩu mới** bằng tham số hiện hành và salt mới.
4. **Commit** thay đổi và xử lý hậu kỳ.

Điều đó có nghĩa một request đổi mật khẩu **có thể tốn nhiều phép KDF** hơn một request login bình thường. Với Argon2id hoặc scrypt, bộ nhớ làm việc có thể đáng kể; với bcrypt và PBKDF2, tải CPU có thể là nút thắt.

Giả sử một lần Argon2id dùng khoảng **64 MiB** bộ nhớ làm việc. Nếu 80 request được cho phép thực hiện hash đồng thời, phép tính dung lượng đơn giản cho một pha hash trên mỗi request là:

```text
80 × 64 MiB = 5.120 MiB ≈ 5 GiB
```

Đây là **phép tính minh họa**, chưa cộng overhead và không nói 80 request sẽ thực sự dùng đúng 5 GiB ở mọi thư viện. Nếu một request tiến hành verify, kiểm tra history rồi hash mới **tuần tự**, bộ nhớ đỉnh không nhất thiết là tổng RAM của ba phép. Nếu hệ thống gọi song song nhiều phép KDF, áp lực bộ nhớ có thể khác. Cần đo peak RAM, CPU, thời gian xử lý và tải đồng thời.

Biện pháp cần có:

- **Admission control trước KDF**, giới hạn số attempt đổi mật khẩu theo nguồn/phiên/account.
- **Worker pool hoặc semaphore** giới hạn số tác vụ password hash/verify chạy cùng lúc, chia sẻ ngân sách với login, signup và reset.
- **Hàng đợi có giới hạn**, timeout và backpressure; không giữ mật khẩu ở queue bền vững chỉ để hash sau.
- **Benchmark p50/p95/p99** cho cả verify/hash mới và API end-to-end; theo dõi OOM, CPU throttling, queue length.
- **Không hạ work factor hoặc thay bằng SHA-256 nhanh** chỉ vì endpoint bị spam; giải quyết tải ở tầng rate limiting và hạ tầng.

**Rate limiting online không ngăn dò đoán offline** nếu password verifier bị lấy cắp. Dù đổi nhiều hay ít, mật khẩu mới luôn phải được lưu bằng password hasher phù hợp, salt riêng và cost đã được đánh giá.

## 9. Chống race condition: credential version và compare-and-swap

Giả sử cùng tài khoản đang có verifier `H0` và `credential_version=7`. Hai request đổi mật khẩu A và B chạy gần nhau:

```text
Thời điểm 1: A đọc H0, version=7; verify mật khẩu hiện tại -> đúng.
Thời điểm 2: B đọc H0, version=7; verify mật khẩu hiện tại -> đúng.
Thời điểm 3: A tạo verifier H_A cho mật khẩu mới A.
Thời điểm 4: B tạo verifier H_B cho mật khẩu mới B.

Nếu UPDATE không có điều kiện:
    A ghi H_A, B ghi H_B đè lên -> A tưởng đổi thành công nhưng
    mật khẩu mới A không còn đăng nhập được.

Nếu UPDATE dùng credential_version:
    A: UPDATE WHERE version=7 -> thành công, version=8.
    B: UPDATE WHERE version=7 -> 0 dòng, phải xử lý xung đột.
```

Phải tránh kiểu cập nhật “last writer wins” đối với credential. Một cách làm là **optimistic concurrency control** với `credential_version` và khóa tài khoản lấy từ session đã xác thực.

### SQL minh họa

```sql
-- Cấu trúc tối giản theo cú pháp PostgreSQL.
CREATE TABLE password_credentials (
    user_id BIGINT PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Hệ thống đã xác minh quyền đổi và tạo :fresh_verifier trước đó.
-- :expected_version là phiên bản đã đọc trước khi verify.
UPDATE password_credentials
SET password_verifier = :fresh_verifier,
    credential_version = credential_version + 1,
    changed_at = NOW()
WHERE user_id = :authenticated_user_id
  AND credential_version = :expected_version
RETURNING credential_version, changed_at;
```

**Chỉ khi UPDATE trả đúng một dòng và transaction commit thành công mới công bố rằng mật khẩu đã thay đổi.** Nếu trả 0 dòng, đó có thể là thay đổi đồng thời, record đã bị chuyển hoặc trạng thái không hợp lệ; không tự thử UPDATE không điều kiện để “chắc chắn thành công”.

Trong production, việc kiểm tra quota số lần **đổi thành công** theo account có thể cần thực hiện trong **cùng transaction hoặc thao tác nguyên tử** với thay credential. Nếu kiểm tra quota ở một nơi rồi UPDATE ở nơi khác không đồng bộ, hai request có thể cùng vượt ngưỡng dù đã có CAS. Tùy chính sách, có thể khóa ngắn một bản ghi trạng thái, kiểm tra policy và cập nhật dữ liệu liên quan cùng giao dịch; **không giữ khóa DB trong suốt thời gian chạy KDF** nếu có cách thiết kế an toàn khác.

### Xử lý request lặp và lỗi mạng

Sau khi DB commit, kết nối có thể đứt trước khi client nhận response. Client retry với mật khẩu cũ có thể thất bại vì password đã đổi. Do đó:

- **Không tự động thực hiện lại thao tác đổi** với mật khẩu đã bị stale mà không xác minh lại trạng thái.
- Có thể dùng **idempotency key được gắn với actor/session và thời gian**, nhưng không lưu plaintext password trong cache hoặc bảng idempotency. Một bản ghi kết quả trạng thái đã khử nhạy cảm có thể hỗ trợ trả lời retry theo policy.
- Khi xác định hai request cạnh tranh, trả lỗi xung đột/thông báo an toàn để người dùng tải lại, đăng nhập lại hoặc thực hiện phục hồi phù hợp.
- Bảo đảm callback thông báo và sự kiện audit không tuyên bố thành công trước khi biết transaction đã commit.

```mermaid
flowchart TD
    A[Đọc verifier H0, version 7] --> B[Verify old password + step-up]
    B --> C[Hash new password thành H1]
    C --> D[UPDATE WHERE credential_version=7]
    D --> E{Có bản ghi được cập nhật và commit?}
    E -->|Không| F[Không ghi đè; xung đột, kiểm tra lại]
    E -->|Có| G[Version 8; ghi audit/outbox]
    G --> H[Thu hồi phiên/token theo policy]
    H --> I[Thông báo thành công]
```

## 10. Ví dụ Python: điều phối đổi mật khẩu an toàn

Ví dụ sau dùng `argon2-cffi` và một số thành phần repository/auth giả định để minh họa cách sắp xếp những quyết định nhạy cảm. Nó **không phải endpoint hoàn chỉnh chạy ngay**: các interface phải được triển khai với transaction, rate limiter phân tán, chính sách xác thực lại và session management thực tế.

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class ChangeOutcome(str, Enum):
    CHANGED = "changed"
    AUTH_REQUIRED = "auth_required"
    DENIED = "denied"
    CONFLICT = "conflict"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"


@dataclass(frozen=True)
class ChangeResult:
    outcome: ChangeOutcome


# Cấu hình LAB: cần đo trên production-like infrastructure.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, ví dụ 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def change_password(
    session,
    old_password: str,
    new_password: str,
    *,
    limiter,
    auth,
    repo,
    password_policy,
    session_manager,
    audit,
) -> ChangeResult:
    # user_id phải lấy từ session phía server, không từ client body.
    user_id = auth.authenticated_subject(session)
    if user_id is None:
        return ChangeResult(ChangeOutcome.AUTH_REQUIRED)

    # Admission control trước mọi phép KDF. Các khóa nguồn/phiên/account
    # và giới hạn concurrent KDF được quản lý phía server.
    if not limiter.allow_password_change_attempt(session, user_id):
        return ChangeResult(ChangeOutcome.DENIED)

    if not auth.has_required_recent_reauthentication(session, user_id):
        return ChangeResult(ChangeOutcome.AUTH_REQUIRED)

    # Kiểm tra chính sách không cần hash trước để giảm tải.
    password_policy.validate_candidate(new_password)
    credential = repo.read_password_credential(user_id)
    if credential is None:
        return ChangeResult(ChangeOutcome.DENIED)

    # Trong production, repo/parser phải validate algorithm/params và
    # giới hạn tài nguyên trước khi gọi verify.
    if not repo.is_supported_verifier(credential.password_verifier):
        return ChangeResult(ChangeOutcome.DENIED)

    # Bước 1: mật khẩu HIỆN TẠI phải xác minh được.
    try:
        hasher.verify(credential.password_verifier, old_password)
    except VerifyMismatchError:
        return ChangeResult(ChangeOutcome.DENIED)
    except (InvalidHashError, VerificationError):
        # Verifier lỗi hoặc lỗi xác minh khác: fail closed; ghi mã lỗi
        # đã khử nhạy cảm ở tầng ứng dụng, không coi là password sai.
        return ChangeResult(ChangeOutcome.TEMPORARILY_UNAVAILABLE)

    # Bước 2: mật khẩu MỚI không được trùng mật khẩu hiện tại.
    # VerifyMismatchError ở bước này là kết quả mong muốn (khác nhau).
    try:
        hasher.verify(credential.password_verifier, new_password)
    except VerifyMismatchError:
        pass
    except (InvalidHashError, VerificationError):
        return ChangeResult(ChangeOutcome.TEMPORARILY_UNAVAILABLE)
    else:
        return ChangeResult(ChangeOutcome.DENIED)

    # Kiểm tra quota lần đổi thành công, tín hiệu rủi ro và chính sách
    # override/khẩn cấp phải được repo xác thực ở điểm commit.
    fresh_verifier = hasher.hash(new_password)  # Salt mới từ CSPRNG.
    changed = repo.compare_and_swap_change_with_policy(
        user_id=user_id,
        expected_version=credential.credential_version,
        new_verifier=fresh_verifier,
        actor_session_id=session.id,
    )
    if not changed:
        return ChangeResult(ChangeOutcome.CONFLICT)

    # Session revocation và outbox/audit cần bảo đảm được kích hoạt
    # bền vững khi commit; xem mục nói về giao dịch và outbox.
    session_manager.revoke_other_sessions(user_id, current=session.id)
    audit.record_password_change_event(user_id)
    return ChangeResult(ChangeOutcome.CHANGED)
```

**Lưu ý chuyên môn về ví dụ:**

- Thư viện `argon2-cffi` ném `VerifyMismatchError` (một dạng `VerificationError`) khi mật khẩu không khớp: ở bước verify **mật khẩu hiện tại** thì phải từ chối; ở bước verify **mật khẩu mới** thì đó là kết quả cho thấy hai mật khẩu khác nhau. Vì vậy phải bắt ngoại lệ này **trước** `VerificationError`, không dùng một nhánh xử lý cho cả hai mục đích.
- Khi cần kiểm tra mật khẩu mới **không trùng mật khẩu cũ**, một lần gọi `verify(old_verifier, new_password)` tốn thêm KDF và phải được giới hạn tài nguyên. Những ngoại lệ khác ngoài mismatch cần được phân loại/giám sát riêng ở implementation thật, không đưa vào nhánh thành công.
- Nếu hệ thống dùng bcrypt, scrypt hoặc PBKDF2 legacy, hàm verify phải dispatch theo algorithm identifier và tham số đã lưu; không gọi Argon2id một cách máy móc lên verifier cũ.
- Kiểm tra mật khẩu có trong danh sách bị lộ, chính sách mật khẩu dài, Unicode/byte encoding và MFA phải được triển khai bởi những thành phần có trách nhiệm rõ ràng, **không log mật khẩu**.
- `compare_and_swap_change_with_policy` cần bảo đảm trong DB rằng **credential version vẫn đúng và quy tắc commit cho phép thay đổi**; một hàm repo chỉ gọi UPDATE đơn giản nhưng không kiểm tra state có thể bỏ qua quota hoặc account protection.
- Trong production, không nên xem thao tác gọi session manager/audit sau DB là bảo đảm nguyên tử. Cần thiết kế outbox hoặc cơ chế có thể retry an toàn, như phần tiếp theo.

## 11. Sau khi đổi: phiên đăng nhập, token và thông báo

Nếu mật khẩu đã đổi mà các phiên trái phép vẫn còn hiệu lực, kẻ tấn công có session bị đánh cắp có thể tiếp tục truy cập. Một chính sách đổi mật khẩu cần nói rõ:

1. **Thu hồi những phiên đăng nhập nào?** Nhiều sản phẩm thu hồi các session khác và yêu cầu đăng nhập lại; với rủi ro cao có thể thu hồi cả phiên hiện tại sau khi hoàn tất thao tác.
2. **Refresh token, remember-me token và token dài hạn** có được vô hiệu hóa hoặc tăng phiên bản credential/session để chặn sử dụng tiếp không?
3. **Ứng dụng nhiều thiết bị** có đồng bộ trạng thái thu hồi kịp thời không? Tránh chỉ xóa cookie trên trình duyệt hiện tại trong khi token cũ ở thiết bị khác vẫn dùng được.
4. **Thông báo thay đổi** có được gửi tới kênh liên hệ đã xác minh, không đính kèm password/verifier, và có đường báo cáo thay đổi không mong muốn?
5. **Các thay đổi liên quan** như email khôi phục, MFA enrollment, passkey, thiết bị tin cậy có cần yêu cầu thêm xác thực và ghi audit độc lập không?

Không nhất thiết mọi sản phẩm thu hồi tất cả phiên trong mọi trường hợp; quyết định phụ thuộc threat model, trải nghiệm và quy định. Tuy nhiên, **cần chính sách rõ, có kiểm thử và cơ chế kiểm soát các phiên bị nghi đã chiếm đoạt**.

### Commit DB và side effect phải nhất quán

Lỗi hay gặp: DB đã lưu password mới, nhưng dịch vụ thu hồi token bị timeout hoặc sự kiện audit chưa được gửi. Hệ thống không thể coi “mật khẩu đã đổi” đồng nghĩa “mọi session đã bị thu hồi”.

Một cách tiếp cận:

- **Trong cùng transaction** cập nhật verifier/version, trạng thái quota thành công, mốc thay đổi, ghi audit/outbox có độ bền phù hợp và (nếu thiết kế cho phép) tăng `session_version`.
- **Sau commit**, worker tin cậy xử lý outbox để thu hồi các session/token và gửi thông báo; tác vụ phải idempotent và có retry.
- Với thao tác có yêu cầu thu hồi **ngay**, có thể dùng `session_version` hoặc `token_version` được kiểm tra khi xác thực mỗi request để token cũ không còn quyền trước cả khi hệ thống dọn các bản ghi session.
- Khi dependency lỗi, phải có monitoring, retry và biện pháp giảm rủi ro; **không báo rằng mọi phiên đã thu hồi nếu chưa có bằng chứng**.

Không đưa plaintext password hoặc full verifier vào outbox, queue hay hệ thống email. Chỉ lưu ID sự kiện, account, phiên bản credential/session và metadata tối thiểu cần thiết theo chính sách bảo mật.

## 12. Có nên cấm tái sử dụng mật khẩu cũ?

**Password history** là một chính sách riêng với rate limiting. Hệ thống có thể cần kiểm tra người dùng không sử dụng lại mật khẩu gần đây, đặc biệt trong môi trường có yêu cầu tuân thủ cụ thể. Nhưng cách triển khai đòi hỏi cân nhắc:

- **Không lưu danh sách mật khẩu cũ dạng rõ.** Nếu kiểm tra tái sử dụng, chỉ lưu verifier cũ cần thiết và giới hạn số bản ghi/lifetime theo policy.
- **Một mật khẩu ứng viên phải verify lần lượt với từng hash lịch sử** để xem có trùng không; không so sánh chuỗi vì mỗi hash có salt khác nhau. Với N hash lịch sử, có thể phát sinh N phép KDF tốn CPU/RAM.
- **Hash lịch sử làm tăng dữ liệu rủi ro nếu DB bị lộ.** Cân nhắc lợi ích chính sách so với lưu thêm nhiều verifier; hạn chế quyền đọc, thời hạn và số lượng.
- **Không bắt người dùng đổi mật khẩu định kỳ vô lý** chỉ để “tăng an toàn”; nó có thể khuyến khích đặt mật khẩu theo mẫu hoặc gây gánh nặng.
- **Danh sách mật khẩu phổ biến/bị lộ** có mục đích khác: ngăn chọn mật khẩu dễ đoán, không yêu cầu lưu mọi mật khẩu từng dùng.

Ví dụ logic (mã giả):

```text
after_reauthentication:
    if new_password == current_password:
        reject("Choose a different password")

    for previous_verifier in bounded_allowed_history:
        if password_hasher.verify(previous_verifier, new_password):
            reject("Previously used password")

    fresh = password_hasher.hash(new_password)
    atomic_change_with_history_and_version(fresh)
```

Trong triển khai thật, hàm `verify` có thể **ném ngoại lệ khi không khớp**, cần phân biệt mismatch với hash hỏng. Không chạy vô hạn phép verify vì một danh sách lịch sử dài do dữ liệu bị lỗi; phải giới hạn cost, thuật toán, số bản ghi và đồng thời.

**Tránh dùng “đổi liên tục để né password history” làm lý do bắt chờ lâu giữa các lần đổi**. Nếu chính sách bắt nhớ N mật khẩu gần đây, hãy kiểm tra đúng danh sách giới hạn và cập nhật history nguyên tử. Cooldown chỉ là lớp bảo vệ vận hành, không thay cho cơ chế này.

## 13. Phân biệt thay mật khẩu và nâng cấp password hash

Đôi khi verifier được **rehash sau đăng nhập thành công** để tăng work factor hoặc chuyển thuật toán, dù người dùng **không đổi mật khẩu**. Không nên tính thao tác nội bộ đó như một lần “đổi mật khẩu liên tục” của người dùng.

| Hành động | Mật khẩu gốc có đổi không? | Có tạo verifier mới không? | Có tính vào quota đổi mật khẩu? |
| --- | --- | --- | --- |
| Người dùng đổi sang mật khẩu mới | **Có** | Có, salt và policy mới | Thường có |
| Người dùng reset và đặt mật khẩu mới | Có | Có | Theo chính sách reset riêng; liên hệ signals tài khoản |
| Lazy rehash sau login thành công | **Không** | Có thể có | **Không nên** coi là user-initiated password change |
| Tăng cost bằng cách sửa metadata của hash cũ | Không | **Sai kỹ thuật** | Không được thực hiện |
| Đổi tên algorithm trong verifier bằng thay chuỗi | Không | **Sai kỹ thuật** | Không được thực hiện |

Argon2id, bcrypt, scrypt và PBKDF2 có cách lưu cost khác nhau; phải xác minh với **tham số đã lưu** rồi mới rehash thành cấu hình mới từ mật khẩu đã được xác minh. Các thao tác nội bộ cũng cần CAS để không ghi đè việc đổi mật khẩu vừa xảy ra.

Ví dụ khi login và change diễn ra đồng thời:

```text
Login: đọc verifier H0, verify đúng, dự định rehash -> H1
Change: đọc verifier H0, verify quyền, đổi sang password mới -> H2

Nếu Change commit H2 trước:
    Login rehash H1 chỉ được ghi khi H0/version chưa đổi.
    CAS fail -> KHÔNG ghi H1 đè H2.
```

**Một lần login rehash không được thay đổi chính sách session/password-change quota như thể người dùng vừa đổi mật khẩu.** Audit nên phân biệt `password_changed` với `password_hash_upgraded`.

## 14. Thông báo, phản hồi lỗi và khả năng quan sát

Endpoint đổi mật khẩu có thể vô tình tiết lộ dữ liệu nếu trả các thông báo quá chi tiết hoặc ghi log không kiểm soát. Hãy phân biệt dữ liệu **công khai với người dùng đã được xác thực** và **metadata nội bộ**:

| Tình huống | Phản hồi công khai nên cân nhắc | Ghi nhận nội bộ |
| --- | --- | --- |
| Vượt ngưỡng attempt | Thử lại sau hoặc thực hiện step-up theo policy | Nguồn/tài khoản giả danh, lớp limiter, trạng thái tài nguyên |
| Mật khẩu hiện tại không khớp | Thông báo đủ chung, hướng dẫn nhập lại | `reauth_failed` và tín hiệu abuse |
| Password mới không đạt policy | Giải thích quy tắc cần sửa, không log password | Mã lý do policy, không giữ chuỗi thực |
| Xung đột phiên bản credential | Yêu cầu tải lại/xác minh lại, không giả thành công | `credential_conflict`, version đã khử nhạy cảm |
| DB/secret service lỗi | Thông báo tạm thời không xử lý được | Mã dependency, correlation ID, cảnh báo |
| Đổi thành công | Xác nhận và giải thích ảnh hưởng tới session | Audit password change, actor và dấu thời gian |

**Không log** mật khẩu cũ/mới, password verifier, pepper, OTP hoặc reset token. Chỉ ghi account ID đã quản lý quyền, mã sự kiện, phiên bản credential, yếu tố xác thực và correlation ID ở mức cần thiết. Tránh đưa nguyên username/email vào Redis key hoặc analytics nếu có thể dùng khóa giả danh phù hợp.

Nếu người dùng bấm đổi nhiều lần do UI phản hồi chậm, hệ thống nên khóa nút theo trạng thái request ở phía client **để cải thiện trải nghiệm**, nhưng vẫn phải áp dụng rate limit và CAS trên server: client có thể bị bỏ qua hoặc bị sửa.

Theo dõi cả **đổi thất bại** và **đổi đã commit**; việc nhiều lần đổi thành công liên tiếp từ các phiên khác nhau là tín hiệu cảnh báo mạnh hơn nhiều request bị rate limit. Tuy nhiên, không coi mọi lần đổi liên tiếp đều là tấn công: phải đối chiếu với khôi phục khẩn cấp, đặc điểm tenant, thay đổi phần mềm và lỗi retry.

## 15. Các tình huống cần xử lý

### Tình huống A — Người dùng cần đổi ngay lần thứ hai

Sau khi thay mật khẩu, người dùng phát hiện password manager lưu sai. Chính sách cứng “không được đổi trong 24 giờ” khiến họ không sửa được.

**Đánh giá:** giới hạn này có nguy cơ tự gây từ chối dịch vụ. Dùng xác thực lại/step-up để cho phép thao tác hợp lệ, hoặc có đường khôi phục an toàn; không khóa cứng không ngoại lệ.

### Tình huống B — Session của nạn nhân bị đánh cắp

Một session lâu chưa qua MFA cố đổi mật khẩu nhiều lần. Nếu API chỉ kiểm tra cookie còn hạn, kẻ tấn công có thể thay credential và giữ phiên khác.

**Đánh giá:** hành động nhạy cảm phải có reauthentication theo policy, MFA/step-up nếu cần, giám sát rủi ro và thu hồi session/token phù hợp khi đổi thành công.

### Tình huống C — Hai tab đổi mật khẩu cùng lúc

Hai tab đều đọc verifier version 10 và đều verify mật khẩu cũ thành công. Tab A đổi sang mật khẩu A, tab B đổi sang mật khẩu B.

**Đánh giá:** CAS `WHERE credential_version=10` chỉ cho phép một tab cập nhật. Tab thua không được ghi đè, phải thông báo xung đột và hướng dẫn xác minh lại.

### Tình huống D — Bot gửi hàng nghìn request với mật khẩu cũ sai

Bot không biết mật khẩu hiện tại, nhưng mỗi request vẫn khiến máy chủ chạy Argon2id để kiểm tra.

**Đánh giá:** admission trước KDF, rate limit nguồn/phiên/account, worker pool và queue giới hạn. Không đợi tới khi hash sai mới giới hạn tất cả request.

### Tình huống E — Redis limiter không hoạt động

Rate limiter phân tán gặp sự cố. Ứng dụng mặc định cho phép vô hạn request đổi mật khẩu.

**Đánh giá:** đó là lựa chọn fail-open nguy hiểm cho endpoint tốn KDF và nhạy cảm. Cần chính sách suy giảm có kiểm soát: deny tạm, limiter cục bộ chặt đã đánh giá, hoặc yêu cầu xác thực bổ sung; giám sát và khôi phục.

### Tình huống F — Mật khẩu mới trùng với mật khẩu cũ

Người dùng gửi một chuỗi mới có cùng nội dung mật khẩu hiện tại; ứng dụng tạo salt mới nên hash mới nhìn khác hash cũ.

**Đánh giá:** không so chuỗi verifier mới và cũ. So sánh bí mật theo chính sách hoặc verify mật khẩu ứng viên với verifier cũ sau khi đã reauthenticate; tránh thực hiện KDF dư thừa mà không có giới hạn.

### Tình huống G — History không cập nhật trong cùng transaction

Hai lần đổi đồng thời làm một verifier cũ được bỏ qua khỏi danh sách history, dẫn đến người dùng có thể tái sử dụng mật khẩu mà policy cấm.

**Đánh giá:** cập nhật history và credential trong transaction có kiểm soát, kiểm tra version/quota tại commit, giới hạn số verifier lịch sử và chi phí verify.

### Tình huống H — Hash upgrade ở login ghi đè password mới

Luồng login đọc hash cũ, xác minh đúng và bắt đầu rehash, trong lúc người dùng đổi sang mật khẩu mới ở phiên khác.

**Đánh giá:** login rehash phải dùng CAS theo verifier/version cũ và bị từ chối khi version đã đổi. Không xóa lịch sử thay mật khẩu hoặc session state do thao tác upgrade nội bộ.

### Tình huống I — Đổi thành công nhưng phiên cũ vẫn còn hoạt động

DB đã cập nhật hash mới, nhưng dịch vụ session gặp timeout và token bị đánh cắp vẫn còn dùng được.

**Đánh giá:** cần invalidation theo version hoặc cơ chế outbox/retry an toàn; kiểm chứng token/session thực sự bị thu hồi và cảnh báo nếu chưa hoàn tất.

### Tình huống J — Reset email liên tục để phá người dùng

Người xấu kích hoạt hàng trăm email reset rồi tìm cách khóa nút đổi mật khẩu qua cooldown liên kết.

**Đánh giá:** đặt limiter riêng cho yêu cầu phát token, kiểm tra token và change, chống spam/kênh enumerate, không để email spam tự động khóa đường đổi/khôi phục hợp lệ.

## 16. Bảng kiểm triển khai và kiểm thử

| Câu hỏi | Dấu hiệu hoàn tất |
| --- | --- |
| Có phân biệt change, reset và hash upgrade không? | Mỗi loại có policy, quota, audit khác nhau |
| Người được đổi lấy từ session server không? | Không nhận account ID tự khai làm chủ thể đổi |
| Có bảo vệ HTTPS, CSRF theo ngữ cảnh và reauthentication? | Phiên phải đủ mới/đủ yếu tố cho thao tác nhạy cảm |
| Có giới hạn attempt trước các phép KDF không? | Rate limiter và worker pool kiểm soát CPU/RAM |
| Có giới hạn source, account, session và toàn hệ thống không? | Không dựa một khóa duy nhất dễ né/làm DoS |
| Có kiểm soát lỗi limiter phân tán không? | Atomic counter, TTL và chính sách khi Redis lỗi |
| Cooldown có chặn mất đường khôi phục khẩn cấp không? | Có step-up hoặc recovery xác thực đủ mạnh |
| Mật khẩu mới có được hash với salt mới không? | Dùng password hasher và cost hiện hành |
| Có phân biệt password mismatch với verifier lỗi? | Fail closed và telemetry tách biệt |
| Có tránh race khi hai request cùng đổi không? | CAS/credential version; transaction kiểm tra quota thành công |
| Có tránh race giữa login rehash và password change không? | Rehash cũng dùng CAS; không ghi đè mật khẩu mới |
| Có xử lý history không lưu plaintext không? | Verifier giới hạn, chi phí verify được kiểm soát |
| Có thu hồi session/token theo policy sau commit không? | Session/token version hoặc outbox/retry bền vững |
| Có giám sát và thông báo đổi bất thường không? | Audit không chứa password, thông báo qua kênh xác minh |
| Có xử lý retry khi mạng đứt sau commit không? | Không mù quáng đổi lại; đối chiếu trạng thái và idempotency |
| Có hỗ trợ user hợp lệ đổi lại ngay khi cần không? | Không khóa cứng chỉ vì hai lần đổi gần nhau |

### Bộ test gợi ý

```text
01. Một lần đổi hợp lệ, đủ reauthentication      -> COMMIT một verifier mới
02. Mật khẩu hiện tại sai                        -> DENY, không hash/ghi credential mới
03. Session hết độ mới, chưa step-up             -> AUTH_REQUIRED
04. Nhiều request cùng nguồn trong ít giây       -> throttle trước KDF
05. Nhiều nguồn cùng nhắm một account            -> account/risk limiter có tác dụng
06. Người dùng đổi hai lần hợp lệ sau sự cố       -> không khóa cứng vô lý
07. Hai request cùng credential_version         -> chỉ một commit, request còn lại CONFLICT
08. Login lazy rehash cạnh tranh với change      -> không ghi đè mật khẩu đã đổi
09. Tham số verifier/cost bất thường             -> DENY trước KDF không giới hạn
10. DB UPDATE trả 0 dòng                         -> không báo đổi thành công
11. Mất response sau DB commit                   -> retry không ghi đè hoặc lặp mù
12. Phiên khác/token cũ sau đổi                  -> không còn quyền theo chính sách
13. Session revoke service lỗi                   -> outbox/retry hoặc token version giảm rủi ro
14. Redis limiter lỗi                            -> chính sách suy giảm đã xác định
15. Mật khẩu mới trùng cũ                        -> policy xử lý đúng dù salt khác
16. Nhiều hash history                           -> giới hạn vòng verify và dữ liệu lưu
17. Account không tồn tại/không có password      -> không tạo credential từ request đổi
18. Log, trace, queue, email                      -> không chứa password/verifier
19. Reset token được gửi lặp                     -> limiter riêng, không làm hỏng change
20. MFA step-up chưa hoàn tất                     -> không commit thay đổi
```

## 17. Ghi nhớ

- **Chống đổi liên tục không phải cấm đổi mật khẩu.** Phải ngăn bot và phiên bị chiếm quyền, nhưng vẫn cho phép chủ tài khoản thay mật khẩu khẩn cấp qua xác thực đủ mạnh.
- **Giới hạn request trước KDF**, phối hợp theo nguồn/phiên/account/toàn cụm và giới hạn concurrency, vì verify mật khẩu cũ, kiểm tra history và hash mới đều tốn tài nguyên.
- **Reauthentication/MFA quyết định quyền đổi; quota quyết định tần suất.** Hai cơ chế bổ sung nhau, không thay thế nhau.
- **Không dùng cooldown cứng tạo targeted lockout.** Ưu tiên step-up, giãn nhịp có kiểm soát và luồng recovery tách biệt.
- **Cập nhật credential bằng transaction và CAS/credential version.** Điều này ngăn hai request đổi hoặc login rehash ghi đè một mật khẩu vừa được cập nhật.
- **Sau khi đổi cần xử lý session/token, audit và thông báo**, không chỉ ghi verifier mới. Thiết kế version/outbox để không bỏ sót thu hồi phiên khi dependency lỗi.
- **Không ghi mật khẩu rõ hoặc giảm work factor để giảm tải.** Dùng Argon2id/bcrypt/scrypt/PBKDF2 cấu hình phù hợp, salt mới, bảo vệ log và giới hạn tài nguyên trên máy chủ.

### Tài liệu tham khảo

- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): yêu cầu xác thực lại cho chức năng nhạy cảm, phòng chống thử đoán và xử lý lỗi.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset password, token dùng một lần, rate limiting và khôi phục an toàn.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): quản lý session, làm mới/thu hồi khi có thay đổi thông tin xác thực nhạy cảm.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): salt, Argon2id/scrypt/bcrypt/PBKDF2, work factor và rehash an toàn.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): hướng dẫn về mật khẩu, giới hạn thử xác thực, tái xác thực và vòng đời credential.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): tham số Argon2id, mục tiêu memory-hard và chi phí mỗi phép hash.
