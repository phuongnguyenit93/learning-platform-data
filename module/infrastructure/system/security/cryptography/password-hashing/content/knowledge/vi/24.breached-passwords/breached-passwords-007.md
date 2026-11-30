# Buộc đổi mật khẩu

Khi phát hiện một mật khẩu đang được sử dụng đã xuất hiện trong dữ liệu rò rỉ, một hệ thống xác thực phải quyết định **khi nào yêu cầu người dùng thay mật khẩu, cách xác minh người thực hiện và phải làm gì với các phiên đăng nhập còn hoạt động**. Nếu xử lý quá nhẹ, kẻ tấn công có thể tiếp tục dùng mật khẩu bị lộ. Nếu xử lý máy móc, hệ thống có thể khóa hàng loạt tài khoản hợp lệ, tạo đường chiếm quyền thông qua khôi phục yếu hoặc khiến người dùng liên tục thay mật khẩu mà không giải quyết được nguyên nhân.

**Buộc đổi mật khẩu** (*forced password change / forced password reset*) là một biện pháp phản ứng khi có căn cứ mật khẩu không còn đáng tin: ví dụ mật khẩu hiện tại đã bị xác nhận lộ, tài khoản có dấu hiệu bị xâm nhập hoặc một sự cố ảnh hưởng tới dữ liệu xác thực. Nó **khác với chính sách ép đổi mật khẩu theo chu kỳ** mà không có bằng chứng bị lộ.

Bài thuộc chương **Mật khẩu bị lộ**, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng tới lưu và xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2 và thực hành salt, điều chỉnh cost, nâng cấp hash, bảo vệ luồng đăng nhập. Trọng tâm ở đây là **ra quyết định buộc đổi, ngăn dùng mật khẩu đã lộ, xác minh chủ tài khoản bằng chứng đủ mạnh, thay password verifier đúng kỹ thuật và vô hiệu hóa quyền truy cập có nguy cơ**.

## 1. Vì sao mật khẩu bị lộ vẫn nguy hiểm dù đã dùng password hashing?

Một hệ thống có thể lưu verifier bằng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và work factor thích hợp. Đây là lớp phòng vệ quan trọng nếu **cơ sở dữ liệu mật khẩu bị sao chép**: đối tượng tấn công phải thử các ứng viên trên phần cứng của họ và chịu chi phí KDF cho mỗi lần đoán.

Nhưng password hashing **không bảo vệ một mật khẩu mà kẻ tấn công đã biết từ nguồn khác**. Người dùng có thể tái sử dụng mật khẩu đã lộ ở dịch vụ A cho dịch vụ B; kẻ tấn công chỉ cần thử đúng mật khẩu tại B qua giao diện đăng nhập.

| Tình huống | Nguy cơ | Vai trò của buộc đổi |
| --- | --- | --- |
| Password người dùng trùng một giá trị trong kho mật khẩu rò rỉ | Dễ bị thử đoán, đặc biệt khi dùng lại | Từ chối mật khẩu đó khi tạo mới/đổi; cân nhắc bắt thay mật khẩu đang dùng |
| Có bằng chứng một tài khoản đã bị đăng nhập trái phép | Kẻ tấn công có thể biết password hoặc có phiên/token | Buộc đặt mật khẩu mới, kết hợp thu hồi phiên và điều tra |
| Bản sao DB verifier bị lấy cắp | Có nguy cơ dò đoán ngoại tuyến; không chứng minh tất cả password đã bị giải | Đánh giá quy mô, độ mạnh KDF, mật khẩu và dấu hiệu xâm nhập để quyết định phạm vi reset |
| Password xuất hiện trong log, ticket hoặc kho plaintext nội bộ | Bí mật có thể đã bị nhiều bên truy cập | Loại bỏ nơi lộ, ứng phó sự cố và thay password bị ảnh hưởng |
| Password vẫn bí mật, chỉ đến hạn 90 ngày | Không có bằng chứng tự thân nó đã bị lộ | **Không phải lý do mặc định** để ép đổi |

**Hai hướng bảo vệ cần kết hợp:** giảm chi phí *tấn công online* bằng rate limiting/MFA và tăng chi phí *dò đoán offline* bằng password KDF chuyên dụng. Khi mật khẩu đã thật sự bị lộ, tăng work factor hoặc rehash cùng mật khẩu cũ **không làm mật khẩu trở lại bí mật**.

## 2. Khi nào nên kích hoạt buộc đổi?

Không nên dùng một tín hiệu mơ hồ làm phán quyết duy nhất cho mọi tài khoản. Hãy phân loại theo **mức độ tin cậy của bằng chứng, phạm vi ảnh hưởng và nguy cơ đối với tài khoản**.

| Tín hiệu | Cách diễn giải | Phản ứng có thể phù hợp |
| --- | --- | --- |
| Người dùng nhập mật khẩu đã có trong danh sách bị lộ tại **đăng ký/đổi mật khẩu** | Mật khẩu ứng viên không nên được chấp nhận | **Chặn tạo verifier mới** và đề nghị chọn mật khẩu khác; chưa cần đánh dấu tài khoản hiện tại bị chiếm |
| Người dùng xác nhận mật khẩu hiện tại đã bị lộ | Bí mật không còn được tin cậy | Đưa vào luồng thay đổi/khôi phục an toàn; đánh giá phiên và yếu tố khác |
| Có bằng chứng từ sự cố cho thấy **mật khẩu rõ của tài khoản cụ thể** đã bị lộ | Nguy cơ trực tiếp, độ tin cậy cao | Buộc đổi, thu hồi phiên/token theo rủi ro, thông báo |
| Hành vi đăng nhập cho thấy nhiều bằng chứng chiếm quyền | Có thể đã bị credential stuffing/session theft | Hạn chế hoạt động nhạy cảm; step-up, reset và điều tra |
| Password verifier DB bị lộ, dùng hash có salt/work factor phù hợp | Có nguy cơ offline nhưng chưa biết password nào bị giải | Đánh giá ứng phó sự cố, có thể buộc reset theo phạm vi/rủi ro; không nói tất cả mật khẩu đã bị giải |
| Chỉ có cảnh báo password giống một mẫu phổ biến, chưa chứng minh account bị chiếm | Tín hiệu dễ đoán; không phải điều tra tài khoản hoàn tất | Chặn mật khẩu đó ở lần tạo mới và quyết định can thiệp phù hợp |
| Một nhân viên hỗ trợ tự yêu cầu “đổi hết mật khẩu cho an toàn” | Chưa có đánh giá sự cố hoặc thẩm quyền | Cần phê duyệt theo policy; tránh tự tạo sự cố vận hành |

**Khác biệt then chốt:**

- **Chặn mật khẩu mới bị lộ** là hành động kiểm tra *ứng viên mật khẩu* tại thời điểm tạo hoặc đổi.
- **Buộc đổi mật khẩu hiện tại** là hành động thay đổi *trạng thái bảo mật của tài khoản*. Nó ảnh hưởng đăng nhập, phiên, thông báo và khôi phục nên phải có căn cứ và khả năng kiểm toán.

Hướng dẫn NIST hiện đại đề cao việc kiểm tra mật khẩu thường dùng hoặc đã bị lộ và yêu cầu thay đổi khi có bằng chứng authenticator bị xâm phạm, thay vì ép đổi định kỳ không có lý do.

## 3. Xác định mật khẩu đã bị lộ mà không làm lộ thêm

Một bước thường dùng là **so sánh mật khẩu ứng viên với tập mật khẩu được biết đã bị lộ**, chẳng hạn từ một kho blocklist được duy trì hoặc dịch vụ tra cứu có bảo vệ riêng tư.

### Ba phương án thường gặp

| Phương án | Điểm mạnh | Cần chú ý |
| --- | --- | --- |
| **Blocklist cục bộ** trên server | Không phải gửi thông tin ứng viên ra dịch vụ ngoài khi kiểm tra | Cập nhật dữ liệu, nguồn dữ liệu hợp lệ, hiệu năng tra cứu và quyền truy cập |
| **Dịch vụ tra cứu theo tiền tố hash** (ví dụ mô hình k-anonymity) | Không gửi trực tiếp plaintext hoặc toàn bộ hash tới dịch vụ ở mô hình range query | Phải kiểm tra cách gọi API, phía proxy/log và so khớp suffix **tại server** |
| **Tín hiệu ứng phó sự cố nội bộ** | Có thể chỉ rõ account/sự kiện và thời điểm rò rỉ | Cần chứng cứ đáng tin; tránh log/gửi lại plaintext mật khẩu |

Một danh sách bị lộ **không thể bảo đảm đã chứa tất cả mật khẩu từng bị rò rỉ**. Kết quả “không tìm thấy” không chứng minh mật khẩu an toàn tuyệt đối; kết quả “có” cho biết ứng viên nên bị từ chối, nhưng **không tự chứng minh một account cụ thể đã bị đăng nhập trái phép**.

### Ví dụ mô hình Pwned Passwords range query

Trong một mô hình tra cứu phổ biến, server tính SHA-1 cho **mật khẩu ứng viên trong bộ nhớ**, lấy **5 ký tự hex đầu** của digest làm tiền tố để tra cứu tập suffix; so khớp phần còn lại **tại server**, không gửi plaintext hay toàn bộ digest.

```text
candidate_password_bytes
    -> SHA-1 digest (hex viết hoa)
    -> prefix = 5 ký tự hex đầu
    -> tra cứu các suffix trong bucket của prefix
    -> so khớp suffix còn lại tại máy chủ
    -> nếu khớp: từ chối ứng viên / kích hoạt luồng phù hợp
```

**SHA-1 ở đây chỉ dùng làm định danh tra cứu bộ dữ liệu bị lộ, không phải thuật toán lưu password verifier.** Không được lấy `SHA-1(password)` làm hash lưu trong DB. Khi tạo verifier mới vẫn phải dùng Argon2id/scrypt/bcrypt/PBKDF2 theo chính sách.

Lưu ý riêng tư:

- Không gửi plaintext mật khẩu, toàn bộ digest, suffix hay giá trị cần so khớp đầy đủ cho một dịch vụ không được phê duyệt.
- Không đưa password/digest vào URL query, analytics, log, trace hay thông báo lỗi.
- Một tiền tố 5 ký tự có thể vẫn tạo rủi ro phân tích thống kê; **k-anonymity không phải bảo đảm bí mật tuyệt đối**. Đánh giá chính sách dữ liệu và mô hình đe dọa trước khi dùng dịch vụ ngoài.
- Với hệ thống yêu cầu riêng tư cao, blocklist cục bộ có thể phù hợp hơn nếu quản lý được dữ liệu và cập nhật.
- Thư viện và API có thể thay đổi; cần kiểm tra tài liệu chính thức trước khi tích hợp production.

## 4. Buộc đổi không đồng nghĩa tự động đổi được mật khẩu

Máy chủ **không lưu mật khẩu rõ** và không thể giải mã hash để lấy lại mật khẩu. Khi kích hoạt `password_change_required`, hệ thống mới chỉ **yêu cầu chủ tài khoản thay bí mật**, chứ chưa thay đổi được verifier.

Một trạng thái cưỡng chế hữu ích có thể gồm:

```text
account_id
password_change_required = true
required_reason = "confirmed_exposure"   # mã nội bộ, không chứa mật khẩu
required_at = timestamp
security_event_id = opaque_event_id
credential_version = previous_version + 1
auth_epoch = previous_epoch + 1
```

Đây là **mô hình khái niệm**, không phải schema bắt buộc. Ý nghĩa:

- `password_change_required` điều khiển quyền truy cập cho đến khi quy trình đổi hoàn tất.
- `required_reason` và `security_event_id` giúp audit và tránh yêu cầu thay đổi không có căn cứ; không lưu plaintext vào metadata.
- `credential_version` giúp phát hiện cập nhật cạnh tranh giữa reset, change và hash upgrade.
- `auth_epoch` hoặc phiên bản phiên tương đương giúp hạn chế phiên/token cũ tiếp tục truy cập.

**Không được dọn cờ bắt đổi chỉ vì người dùng đăng nhập thành công bằng password cũ.** Password cũ có thể chính là bí mật mà kẻ tấn công đã biết. Cờ chỉ nên được gỡ khi **một giao dịch thay đổi credential được xác thực đủ quyền thực sự commit**.

## 5. Máy trạng thái an toàn cho tài khoản phải đổi mật khẩu

Để ngăn bypass ở các API khác nhau, cần định nghĩa trạng thái và bất biến rõ ràng:

| Trạng thái | Điều được phép | Điều không được phép |
| --- | --- | --- |
| `NORMAL` | Xác thực và dùng ứng dụng theo quyền | Không có đường đặc biệt bỏ qua MFA |
| `PASSWORD_CHANGE_REQUIRED` | Truy cập thông báo bảo mật, xác thực bổ sung và luồng thay mật khẩu đã giới hạn | Không truy cập dữ liệu/tác vụ ứng dụng nhạy cảm chỉ vì password cũ khớp |
| `RECOVERY_PENDING` | Chỉ thao tác của quy trình khôi phục đã được xác thực theo policy | Không cấp phiên đầy đủ từ token/email chưa hoàn tất |
| `ROTATION_COMMITTING` (trạng thái kỹ thuật) | Hoàn tất giao dịch CAS, cập nhật verifier và token/cờ | Không có hai transaction cùng thay credential thành công từ version cũ |
| `NORMAL` sau khi đổi | Yêu cầu đăng nhập/xác thực lại theo policy; có thể thiết lập phiên mới | Không khôi phục quyền của session/token đã bị thu hồi |

```mermaid
flowchart TD
    A[Phát hiện/đánh giá password bị lộ] --> B{Đủ căn cứ buộc đổi?}
    B -->|Không| C[Giám sát, khuyến nghị hoặc kiểm tra bổ sung]
    B -->|Có| D[Đánh dấu PASSWORD_CHANGE_REQUIRED + tăng auth_epoch]
    D --> E[Thông báo qua kênh tin cậy]
    E --> F{Chủ tài khoản có bằng chứng đủ mạnh?}
    F -->|Có MFA/passkey dự phòng| G[Step-up và phiên thao tác hạn chế]
    F -->|Mất bằng chứng thường dùng| H[Quy trình khôi phục đã bảo vệ]
    H --> I{Đủ quyền phục hồi?}
    I -->|Không| J[Không cấp quyền, kênh hỗ trợ thích hợp]
    I -->|Có| G
    G --> K[Chọn mật khẩu mới: kiểm tra blocklist và policy]
    K --> L[Hash mới với salt mới]
    L --> M[Atomic CAS: cập nhật verifier, xóa cờ, thu hồi grant]
    M --> N{Commit thành công?}
    N -->|Không| O[Không ghi đè; xác thực/đọc lại trạng thái]
    N -->|Có| P[Thu hồi phiên/token cũ, thông báo, audit]
    P --> Q[Đăng nhập lại hoặc xác thực đủ mức để dùng ứng dụng]
```

Một request đã qua password verification nhưng **chưa thay mật khẩu** chỉ có thể nhận một **ngữ cảnh giao dịch hạn chế** (*restricted recovery/change context*). Ngữ cảnh này phải có thời hạn ngắn, chỉ cho phép những endpoint cần thiết, không là session có đủ quyền của người dùng.

Trường hợp máy chủ không có cơ chế phân quyền cho session hạn chế, có thể chọn một luồng reset riêng có grant đặc thù. Điều quan trọng là **không cấp token thông thường rồi mong giao diện frontend tự chặn các màn hình khác**: kiểm soát phải nằm tại backend/API và mọi dịch vụ kiểm tra token.

## 6. Người có mật khẩu đã lộ chưa chắc là chủ tài khoản

Một lỗi nghiêm trọng là cho phép bất kỳ ai nhập đúng mật khẩu bị lộ được **đặt ngay mật khẩu mới rồi chiếm tài khoản**. Chính kẻ tấn công có thể biết password đó và đến trước chủ tài khoản.

Khi tài khoản bị đánh dấu có mật khẩu không đáng tin, **mật khẩu cũ không còn là bằng chứng độc lập đủ mạnh để gỡ trạng thái cưỡng chế**. Tùy rủi ro và phương thức đã đăng ký, cần:

1. **Yếu tố xác thực độc lập đã liên kết từ trước**: passkey, security key, MFA phù hợp hoặc recovery code chưa dùng và đủ entropy.
2. **Luồng account recovery** với token một lần gửi qua kênh đã được đánh giá thích hợp, có rate limiting và chống chiếm kênh.
3. **Identity proofing tăng cường** khi các yếu tố thông thường đều mất, nếu tài khoản từng có căn cứ liên kết danh tính và policy yêu cầu. Không tự tin giấy tờ hoặc KBA như bằng chứng duy nhất.
4. **Phê duyệt/phục hồi đặc biệt** cho tài khoản đặc quyền khi threat model đòi hỏi.

Không được xem **email/SMS đương nhiên là bằng chứng mạnh như security key**. Kênh email có thể bị chiếm, số điện thoại có thể bị SIM swap, và phiên đăng nhập cũ có thể bị lấy cắp. Lựa chọn phải dựa trên mức assurance cần thiết, mối liên kết kênh từ trước và những dấu hiệu thay đổi gần đây.

### Bảng đối chiếu rủi ro

| Trường hợp | Có thể cấp quyền thay mật khẩu mới từ gì? | Điều không nên làm |
| --- | --- | --- |
| Password bị lộ, người dùng còn passkey/MFA độc lập | Step-up bằng yếu tố đó và grant đổi password có hạn | Chỉ yêu cầu nhập lại password đã lộ |
| Password bị lộ, mất MFA | Recovery code hoặc luồng recovery được phê duyệt | Tự động tắt MFA vì có password cũ |
| Nghi email cũng bị chiếm | Yếu tố dự phòng/khôi phục độc lập hoặc escalation | Gửi link reset đến email nguy cơ cao và mặc định tin |
| Tài khoản admin bị ảnh hưởng | Quy trình đặc quyền, phê duyệt bổ sung nếu cần | Cho support ghi trực tiếp hash vào DB không có audit |
| Không có phương thức đủ bảo đảm | Trì hoãn cấp quyền, hỗ trợ an toàn | Hạ tiêu chuẩn bằng câu hỏi tên/ngày sinh dễ đoán |

## 7. Từ lúc đánh dấu đến khi đổi: chặn đường vòng

Việc đặt một cờ trong DB chỉ có hiệu lực nếu **mọi đường cấp quyền** kiểm tra được cờ hoặc phiên bản bảo mật tương ứng. Những nơi dễ bỏ sót:

- API mobile và web dùng endpoint đăng nhập khác nhau.
- **Refresh token**: client có thể làm mới access token dù account đang ở trạng thái buộc đổi.
- Service-to-service hoặc GraphQL endpoint chỉ xác thực JWT nhưng không kiểm tra `auth_epoch`/trạng thái account.
- Session cookie sống lâu trong cache, chưa nhận được sự kiện thu hồi.
- Những thiết bị đã đăng nhập trước lúc nhận cảnh báo.
- Token hoặc luồng “remember me”, trusted device, session impersonation của support.

Một cơ chế có thể là **tăng `auth_epoch`** mỗi khi account bị đánh dấu bắt đổi và mỗi khi đổi password hoàn tất. Token phiên mang phiên bản phát hành; khi truy cập, verifier phiên/token phía server so sánh với epoch hiện hành để chặn token cũ. Đây chỉ là một mô hình; nếu ứng dụng phát hành JWT hoàn toàn stateless và không có kiểm tra/truyền phiên bản cập nhật, **không thể khẳng định token cũ đã bị thu hồi ngay lập tức**.

**Thay password không tự thu hồi tất cả phiên.** Cần triển khai session invalidation, thu hồi refresh token, thông báo đến các node và kiểm thử thời điểm quyền cũ thực sự mất hiệu lực. Chính sách có thể thu hồi toàn bộ phiên và yêu cầu đăng nhập lại sau sự cố; mọi ngoại lệ phải có lý do rõ ràng.

## 8. Mật khẩu mới phải thực sự mới và không nằm trong blocklist

Một lần buộc đổi chỉ có ý nghĩa khi password mới không tái sử dụng bí mật đang có rủi ro.

| Kiểm tra | Vì sao cần | Cần tránh |
| --- | --- | --- |
| **Password mới khác password cũ** | Không để người dùng “đổi” rồi giữ nguyên bí mật lộ | So sánh hai chuỗi hash đã dùng salt khác nhau để suy ra chúng khác |
| **Không nằm trong blocklist phổ biến/bị lộ** | Tránh chọn mật khẩu dễ bị đoán tức thì | Gửi plaintext ra dịch vụ ngoài hoặc log giá trị |
| **Đủ độ dài và chấp nhận passphrase** | Tăng khả năng chống đoán | Quy tắc độ phức tạp máy móc và giới hạn quá ngắn |
| **Không tự cắt/biến đổi** | Tránh password khác nhau được coi là giống hoặc hậu tố bị bỏ qua | Tự `strip()`, `lower()` hay cắt 72 byte không thông báo |
| **Encoding nhất quán** | Hash ở lần đăng ký, đổi và verify cùng chuỗi byte | Thay normalization Unicode mà không xét legacy |
| **Password manager** | Giúp chọn mật khẩu riêng cho từng dịch vụ | Yêu cầu người dùng ghi nhớ chuỗi phức tạp không cần thiết |
| **MFA/passkey nếu thích hợp** | Thêm phòng vệ nếu credential lại bị lộ | Coi MFA là lý do lưu hash nhanh hay bỏ kiểm tra password bị lộ |

Để phát hiện password mới trùng password cũ, có thể **verify ứng viên mới với verifier cũ** thông qua thư viện phù hợp. Vì mỗi lần verify tốn KDF, phải giới hạn số lần thử, concurrency và kiểm tra dữ liệu trước. Nếu verifier cũ bị hỏng hoặc thuật toán không được hỗ trợ, **không được giả định** ứng viên chắc chắn khác; xử lý theo policy recovery và blocklist.

Không yêu cầu người dùng thay một mật khẩu đã bị lộ bằng một mật khẩu chỉ thêm hậu tố dễ đoán kiểu `Password123!` → `Password123!!`. Tốt hơn là một password mới, riêng biệt, đủ dài và được password manager tạo/lưu.

## 9. Tạo verifier mới bằng password hasher, không sửa metadata cũ

**Password hashing là xử lý một chiều**: không có thao tác “nâng cấp” một hash cũ thành mật khẩu mới mà không biết mật khẩu mới do người dùng vừa chọn. Khi đổi:

1. Nhận mật khẩu mới qua HTTPS/TLS trong ngữ cảnh có quyền đổi.
2. Kiểm tra chính sách và blocklist **trước KDF** nếu có thể.
3. Dùng password hasher được phê duyệt để sinh salt mới và hash mới.
4. Lưu thuật toán, phiên bản, cost, salt, hash dưới dạng verifier tự mô tả hoặc metadata nhất quán.
5. Cập nhật DB nguyên tử cùng trạng thái `password_change_required`, credential version và sự kiện bảo mật.

| Thuật toán | Metadata cần bảo toàn | Lưu ý khi đổi |
| --- | --- | --- |
| **Argon2id** | Phiên bản, `m,t,p`, salt, hash | Thường được ưu tiên cho hệ thống mới khi thư viện và tài nguyên hỗ trợ |
| **scrypt** | `N,r,p`, salt, output length, hash | Memory-hard; đo RAM dưới tải đồng thời |
| **bcrypt** | Biến thể, cost, salt, hash | Chú ý giới hạn đầu vào truyền thống 72 byte; xem cách thư viện xử lý |
| **PBKDF2-HMAC** | PRF cụ thể, iterations, salt, output length, hash | Chủ yếu tăng chi phí tính toán; đo CPU và chính sách tuân thủ nếu có |

Đừng chỉ đổi `algorithm_id`, tăng cost trong chuỗi hoặc sửa salt của verifier cũ. **Lazy rehash sau đăng nhập đúng** dùng cùng mật khẩu để nâng work factor; **buộc đổi do password bị lộ** cần **mật khẩu mới**, nên một lần rehash password cũ không được xóa cờ bắt đổi.

## 10. Tính nguyên tử: không để hai thao tác cùng gỡ cờ cưỡng chế

Đối tượng tấn công và người dùng có thể đồng thời gửi yêu cầu. Một tình huống nguy hiểm:

```text
Tài khoản đang có verifier H0, credential_version=12
Security event E đánh dấu bắt buộc đổi.

Request A: người dùng hợp lệ đã qua proof, đọc version=12.
Request B: luồng cũ đọc version=12 hoặc có stale session.
Request A tạo H_A.
Request B định ghi lại H_B hoặc xóa cờ theo trạng thái cũ.

Nếu không kiểm tra version:
    B có thể ghi đè password mới hoặc dọn cờ của event E sai.

Nếu dùng CAS/transaction:
    Chỉ transaction còn đúng version và event mới được commit.
    Request stale bị từ chối hoặc yêu cầu xác minh lại.
```

**Compare-and-swap** (*CAS*) phải kiểm tra **credential version** và trạng thái bảo mật/event liên quan, không chỉ so sánh timestamp ở frontend. Bằng chứng recovery/step-up cũng phải được xác minh **đúng tài khoản, đúng thao tác, còn hạn, chưa tiêu thụ**; chỉ một transaction được phép sử dụng nó.

### SQL mô tả cập nhật có điều kiện

```sql
-- Minh họa PostgreSQL: chỉ nói lên cách kiểm tra trạng thái.
-- Phải có giao dịch và xử lý outbox/grant thực tế ở tầng ứng dụng.
CREATE TABLE password_credentials (
    account_id BIGINT PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    auth_epoch BIGINT NOT NULL DEFAULT 1,
    password_change_required BOOLEAN NOT NULL DEFAULT FALSE,
    required_event_id TEXT,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Chạy trong transaction đã xác minh grant/step-up một lần dùng:
UPDATE password_credentials
SET password_verifier = :fresh_verifier,
    credential_version = credential_version + 1,
    auth_epoch = auth_epoch + 1,
    password_change_required = FALSE,
    required_event_id = NULL,
    changed_at = NOW()
WHERE account_id = :authenticated_account_id
  AND credential_version = :expected_version
  AND password_change_required = TRUE
  AND required_event_id = :expected_security_event_id
RETURNING credential_version, auth_epoch;
```

Chỉ khi **UPDATE trả đúng một dòng và transaction commit thành công** mới báo đã hoàn tất. Nếu có grant một lần dùng, phải **tiêu thụ grant và cập nhật verifier/cờ trong cùng transaction**; nếu có chính sách session version/audit/outbox, ghi những thay đổi có tính bền vững phù hợp trong giao dịch. Không chạy riêng câu UPDATE này dựa trên request của client mà chưa xác minh quyền đổi.

Khi một sự kiện lộ mật khẩu mới xuất hiện trong lúc người dùng đang đổi, việc cập nhật event và `credential_version` cũng phải theo cùng quy tắc đồng bộ để **không xóa nhầm cảnh báo mới bằng request cũ**.

## 11. Ví dụ Python: hoàn tất buộc đổi với grant hạn chế

Ví dụ dưới minh họa **chính sách và thứ tự xử lý** bằng `argon2-cffi`. Các thành phần `auth`, `repository`, `password_policy` là interface giả định; một triển khai thực tế cần giao dịch DB, quản lý grant một lần, chống enumeration, rate limit và lỗi dependency. **Mã không phải endpoint có thể dùng production nguyên vẹn.**

```python
from enum import Enum
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class Outcome(str, Enum):
    CHANGED = "changed"
    NOT_AUTHORIZED = "not_authorized"
    REJECTED = "rejected"
    CONFLICT = "conflict"
    UNAVAILABLE = "unavailable"


# Tham số minh họa để đọc code, KHÔNG là policy production chung.
hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def complete_forced_change(
    restricted_grant,
    new_password: str,
    *,
    auth,
    repository,
    password_policy,
    admission_limiter,
) -> Outcome:
    # Chỉ lấy account_id từ grant phía server đã được xác minh.
    # Grant phải dựa trên yếu tố độc lập phù hợp với threat model;
    # password đang bị lộ KHÔNG tự đủ quyền tạo grant này.
    proof = auth.validate_restricted_grant(
        restricted_grant, purpose="forced_password_change"
    )
    if proof is None:
        return Outcome.NOT_AUTHORIZED

    if not admission_limiter.allow(proof.account_id):
        return Outcome.REJECTED

    # Kiểm tra độ dài, blocklist và chính sách trước thao tác hash tốn CPU.
    if not password_policy.accepts(new_password):
        return Outcome.REJECTED

    record = repository.read_credential(proof.account_id)
    if record is None or not record.password_change_required:
        return Outcome.CONFLICT
    if record.required_event_id != proof.bound_security_event_id:
        return Outcome.CONFLICT
    if record.credential_version != proof.bound_credential_version:
        return Outcome.CONFLICT

    # Chỉ minh họa verifier hiện hành là Argon2id hợp lệ.
    # Hệ thống hỗ trợ legacy phải dùng dispatcher cho bcrypt/scrypt/PBKDF2.
    if not repository.is_supported_argon2id_verifier(
        record.password_verifier
    ):
        return Outcome.UNAVAILABLE

    # Không cho "đổi" sang cùng password dù salt/hash mới khác.
    try:
        hasher.verify(record.password_verifier, new_password)
    except VerifyMismatchError:
        pass  # Mật khẩu mới khác mật khẩu cũ: tiếp tục.
    except (InvalidHashError, VerificationError):
        return Outcome.UNAVAILABLE  # Không coi verifier lỗi là mismatch.
    else:
        return Outcome.REJECTED  # Mật khẩu mới vẫn là password cũ.

    fresh = hasher.hash(new_password)  # Sinh salt mới.

    # Repo PHẢI trong một transaction:
    # - kiểm tra lại grant: account/purpose/TTL/consumed + proof strength;
    # - kiểm tra lại event ID + credential_version + required flag;
    # - ghi fresh verifier, xóa cờ, tăng credential_version/auth_epoch;
    # - tiêu thụ grant, tạo audit/outbox;
    # - rollback tất cả nếu bất kỳ điều kiện nào thất bại.
    committed = repository.atomic_complete_forced_change(
        account_id=proof.account_id,
        expected_event_id=proof.bound_security_event_id,
        expected_version=proof.bound_credential_version,
        grant_id=proof.grant_id,
        new_verifier=fresh,
    )
    return Outcome.CHANGED if committed else Outcome.CONFLICT
```

**Cách đọc và giới hạn ví dụ:**

- `VerifyMismatchError` kế thừa `VerificationError`, nên cần bắt **trước** ngoại lệ tổng quát. Ở bước kiểm tra *password mới có trùng password cũ không*, mismatch là kết quả mong muốn. Ở bước đăng nhập/reauthentication với *password cũ*, mismatch lại phải dẫn tới từ chối.
- Khi bản ghi dùng bcrypt/PBKDF2/scrypt legacy, dùng verifier đúng định dạng và API của từng thuật toán, không ép `PasswordHasher.verify()` của Argon2id lên một hash khác.
- `repository.is_supported_argon2id_verifier` phải kiểm tra định dạng/phiên bản và giới hạn `m,t,p` **trước khi** gọi KDF để chống cost bị sửa thành cực lớn.
- `password_policy.accepts()` phải bao gồm kiểm tra mật khẩu bị lộ/phổ biến bằng cách bảo vệ dữ liệu; không tạo HTTP request làm lộ password trong log.
- `auth.validate_restricted_grant` chưa đủ nếu grant có thể bị dùng lại: quyền tiêu thụ phải được kiểm tra và cập nhật **nguyên tử bên trong repository**.
- `Outcome.CHANGED` nghĩa là transaction credential đã commit. Việc thu hồi phiên, cập nhật cache và thông báo phải có cơ chế bền vững (ví dụ `auth_epoch` + outbox) trước khi tuyên bố hoàn tất tất cả hậu quả bảo mật.

## 12. Token phục hồi và reset khi người dùng không còn yếu tố đăng nhập

Nếu password bị lộ và chủ tài khoản không có phiên/tác nhân còn tin cậy, cần một **đường account recovery độc lập**. Một luồng có thể:

1. Nhận yêu cầu reset và trả thông điệp đủ chung, không làm lộ account tồn tại.
2. Đánh giá kênh phục hồi đã liên kết **từ trước**, các lần đổi email/phone gần đây và mức rủi ro.
3. Sinh token recovery có entropy đủ cao từ CSPRNG, **ràng buộc account, purpose, TTL** và chỉ dùng một lần.
4. Chỉ lưu digest/HMAC phù hợp thay vì token rõ; không đưa token vào log, analytics, referrer hoặc email debug.
5. Xác minh token và bằng chứng bổ sung nếu policy yêu cầu; cấp một **grant hạn chế chỉ cho phép đặt password mới**.
6. Khi commit verifier mới, **tiêu thụ token/grant nguyên tử**, thu hồi session và đưa account về trạng thái phù hợp.

```mermaid
flowchart TD
    A[Account bị buộc đổi] --> B{Còn yếu tố xác thực độc lập?}
    B -->|Có| C[Step-up / MFA hoặc passkey]
    B -->|Không| D[Recovery qua kênh đã đánh giá]
    D --> E[Token/grant TTL ngắn, account + purpose, một lần]
    C --> F[Grant chỉ được đổi mật khẩu]
    E --> F
    F --> G[Kiểm tra password mới và blocklist]
    G --> H[Argon2id/scrypt/bcrypt/PBKDF2 phù hợp]
    H --> I[Transaction: đổi verifier, tiêu thụ grant, clear flag]
    I --> J[Thu hồi phiên, thông báo, yêu cầu đăng nhập lại]
```

**Token ngẫu nhiên dài và mật khẩu người dùng có mô hình bảo mật khác nhau.** Một token có entropy đủ lớn có thể lưu dạng digest hoặc HMAC để tra cứu; mật khẩu con người chọn thường entropy thấp nên phải được lưu bằng password KDF với salt và cost. Với mã OTP ngắn, cần giới hạn số lần thử online, thời hạn và chống replay đặc biệt nghiêm ngặt.

Không dùng chỉ **tên, ngày sinh, câu hỏi bảo mật** làm cách bỏ qua MFA/password bị lộ. Nếu mất mọi yếu tố, có thể cần quy trình xác minh quyền sở hữu nâng cao với bằng chứng gắn với tài khoản; một ảnh giấy tờ không tự chứng minh quyền với account bí danh.

## 13. Thu hồi session, token và bảo vệ hậu sự cố

Buộc thay password mới **không tự động làm token của kẻ tấn công mất hiệu lực**. Ngay sau một sự kiện mật khẩu bị lộ, hệ thống phải đánh giá trạng thái phiên:

| Loại quyền truy cập | Điều cần xem xét |
| --- | --- |
| **Session cookie** | Có thu hồi toàn bộ hoặc các phiên không còn tin cậy không? |
| **Refresh token/remember-me token** | Có tăng session version, thu hồi token dài hạn và phát hành lại theo policy không? |
| **Access token JWT tự chứa** | Có cơ chế kiểm tra `auth_epoch`/revocation hoặc giảm thời hạn hiệu lực không? |
| **MFA/passkey** | Có bị thay, tháo gỡ hoặc đăng ký lại bởi người không có quyền không? |
| **API key, OAuth grants, ứng dụng bên thứ ba** | Có bằng chứng chúng bị xâm phạm cần thu hồi riêng không? |
| **Recovery code và kênh liên hệ** | Có dấu hiệu bị lộ hoặc thay đổi trái phép không? |
| **Thiết bị tin cậy** | Có bị giả mạo hoặc dùng để vượt bước xác thực lại không? |

**Không phải mọi sự cố đều đòi hỏi xóa tất cả mọi loại credential của người dùng.** Ví dụ rò rỉ password có thể yêu cầu thay password và thu hồi phiên, nhưng thu hồi tất cả passkey độc lập khi chưa có bằng chứng có thể khiến nạn nhân mất đường khôi phục. Quyết định theo threat model, bảo toàn phương thức còn đáng tin và kiểm soát những yếu tố có nguy cơ.

### Outbox và tính nhất quán

Nếu DB đã commit password mới nhưng dịch vụ session gặp lỗi, hệ thống có thể tiếp tục cho phép token cũ truy cập. Một cách triển khai:

- Ghi verifier mới, `auth_epoch` và audit/outbox trong transaction.
- Các API kiểm tra `auth_epoch` để từ chối token cũ **ngay khi epoch mới có hiệu lực trong kho trạng thái nhất quán**.
- Worker outbox dọn session, token, cache, gửi thông báo qua các kênh tin cậy và retry idempotent nếu lỗi.
- Theo dõi **revocation lag** và tỷ lệ thất bại; không báo rằng “mọi thiết bị đã đăng xuất” khi chưa kiểm chứng.

Nếu các dịch vụ vẫn chấp nhận access token stateless mà không kiểm tra trạng thái revocation, phải thừa nhận giới hạn đó và đưa vào đánh giá rủi ro/kiến trúc, không coi việc đổi mật khẩu là phép thu hồi tức thời.

## 14. Buộc đổi hàng loạt sau sự cố: thứ tự và phạm vi

Khi một sự cố liên quan tới hàng nghìn hay hàng triệu tài khoản, giải pháp “bật cờ tất cả và gửi mail ngay” có thể gây quá tải, hỗ trợ khách hàng khó xử lý và khiến phishing giả email reset tăng lên.

Quy trình vận hành hợp lý:

1. **Xác định loại dữ liệu lộ:** plaintext, session token, verifier DB, pepper, metadata tài khoản hay hỗn hợp. Từ đó suy luận rủi ro hợp lý, không khẳng định mọi mật khẩu đã bị biết nếu chỉ có bản sao hash.
2. **Khoanh vùng chứng cứ và tài khoản:** đánh giá người dùng thực sự bị ảnh hưởng, loại verifier, cost đã dùng, quyền tài khoản, dấu hiệu login bất thường, mật khẩu có trong blocklist.
3. **Chặn đường bị khai thác:** sửa nguồn rò rỉ, thu hồi credential/token bị lộ khác nếu cần, bảo vệ log/backup, cập nhật quyền DB và điều tra root cause.
4. **Ưu tiên tài khoản rủi ro cao:** admin, tài khoản có dấu hiệu takeover, mật khẩu được biết đã lộ; đặt cờ/bước bảo vệ theo quyết định sự cố.
5. **Đảm bảo công suất hạ tầng:** reset sẽ tạo nhiều phép password KDF, gửi email và yêu cầu MFA. Rate limiting, queue/concurrency giới hạn và theo dõi p95/p99 phải được chuẩn bị.
6. **Thông báo từ kênh tin cậy**, không yêu cầu người dùng bấm vào một link lạ hoặc gửi lại mật khẩu qua email.
7. **Kiểm thử luồng phục hồi**, bao gồm người mất email/MFA, tài khoản không có password (passkey-only), truy cập accessibility và kênh hỗ trợ.
8. **Theo dõi sau triển khai:** phần trăm đã đổi, account vẫn bị hạn chế, số case recovery, false positive, tỉ lệ session revocation và sự kiện gian lận.

### Mẫu thông báo giảm rủi ro phishing

```text
Chúng tôi phát hiện rủi ro liên quan đến mật khẩu của tài khoản.
Để bảo vệ tài khoản, bạn cần đặt mật khẩu mới trước khi tiếp tục
sử dụng một số chức năng.

Hãy tự mở ứng dụng hoặc nhập địa chỉ website chính thức, rồi làm
theo hướng dẫn trong phần bảo mật tài khoản.

Chúng tôi sẽ không yêu cầu bạn gửi mật khẩu, mã MFA hay recovery
code qua email hoặc tin nhắn.
```

Đây là **mẫu nội dung tham khảo**. Truyền thông sự cố phải trung thực về những gì đã xác định, phạm vi bất định và các hành động thực sự đang yêu cầu. Nếu có nghĩa vụ thông báo theo quy định, đội phụ trách phải đánh giá riêng; bài học không thay thế tư vấn pháp lý.

## 15. Chống lạm dụng luồng buộc đổi

Ngay cả một chính sách đúng về mật mã vẫn có thể bị khai thác để gây **denial of service** hoặc lộ thông tin nếu triển khai thiếu kiểm soát.

| Rủi ro | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Targeted lockout** | Kẻ xấu giả tín hiệu “mật khẩu bị lộ” để khóa tài khoản nạn nhân | Chỉ hệ thống bảo mật có thẩm quyền được đặt cờ; lưu event/audit; yêu cầu chứng cứ |
| **Account enumeration** | API trả “tài khoản này đang bị buộc đổi” cho email có thật | Phản hồi công khai đủ chung, xử lý attempt identifier nhất quán |
| **Brute force qua trang reset** | Bot thử mã OTP hoặc token ngắn liên tục | Rate limit theo nguồn/account/challenge, TTL, số lần thử hữu hạn |
| **MFA bypass** | Password đã lộ được dùng để gắn yếu tố mới | Step-up/recovery bằng bằng chứng độc lập |
| **Resource exhaustion** | Bot tạo hàng nghìn lượt hash mới | Giới hạn request trước KDF, worker pool và queue giới hạn |
| **Token replay/race** | Hai request cùng tiêu thụ grant và thay password | Transaction/CAS và tiêu thụ grant một lần |
| **Stale flag clear** | Luồng cũ xóa cờ của sự cố mới | Cập nhật theo `credential_version` và `security_event_id` |
| **Phishing thông báo** | Kẻ tấn công gửi email giả yêu cầu đổi password | Hướng dẫn mở app/website chính thức, truyền thông nhất quán |
| **Lộ dữ liệu qua telemetry** | Log ghi password mới, verifier hoặc token recovery | Redaction tại nguồn, phân quyền và retention |
| **Fail-open khi recovery service lỗi** | Support bỏ qua kiểm tra để giảm số ticket | Quy trình sự cố có phê duyệt, không bypass xác thực |

Một người gửi yêu cầu “quên mật khẩu” hoặc một tool kiểm tra blocklist **không được có quyền tự động vô hiệu hóa toàn bộ tài khoản** nếu chưa có quy tắc xác nhận tín hiệu. Có thể áp dụng cảnh báo mềm hoặc giới hạn theo rủi ro trước khi thay đổi trạng thái nghiêm trọng.

## 16. Giám sát, phân biệt thành công và thất bại

Theo dõi từng giai đoạn giúp biết chính sách có giảm rủi ro hay đang làm người dùng không thể quay lại tài khoản.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `forced_change_required_total` theo lý do/tập sự cố | Bao nhiêu account bị đánh dấu, từ nguồn chứng cứ nào |
| `forced_change_completed_total` | Bao nhiêu người đã thực sự commit verifier mới |
| `time_to_rotation` | Thời gian từ khi đánh dấu đến lúc password được thay hợp lệ |
| `recovery_failure_rate` | Bao nhiêu người không đủ điều kiện hoặc gặp lỗi phục hồi |
| `MFA_step_up_failure_rate` | Có rủi ro takeover hoặc lỗi UX/hạ tầng không |
| `auth_epoch_mismatch` và `revocation_lag` | Token/phiên cũ đã bị chặn đúng chưa |
| `CAS_conflict_rate` | Có nhiều request đổi/reset cạnh tranh hoặc bug retry không |
| `password_blocklist_rejected_count` | Bao nhiêu ứng viên mới bị từ chối vì phổ biến/lộ |
| KDF p95/p99, worker count, RAM, CPU | Luồng cưỡng chế có gây quá tải không |
| Helpdesk case count và thời gian giải quyết | Có cần bổ sung phương thức recovery dự phòng không |
| Tỉ lệ người dùng hợp lệ bị hạn chế nhầm | Căn cứ phát hiện và chính sách có quá rộng không |

**Chỉ dùng metadata đã khử nhạy cảm cho metrics/log**: không lưu mật khẩu gốc, mật khẩu mới, toàn bộ verifier, token phục hồi, OTP hoặc pepper. Ngay cả thuật toán/cost không bí mật cũng không nên được đưa vào log rộng rãi cùng account ID nếu không cần.

Không dùng chỉ số “số email đã gửi” làm bằng chứng số tài khoản đã an toàn. **Chỉ khi verifier mới commit, grant được tiêu thụ, trạng thái account được cập nhật và các kiểm soát phiên cần thiết có hiệu lực** mới có thể coi quá trình phục hồi đạt mốc phù hợp.

## 17. Những sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách đúng |
| --- | --- | --- |
| Ép mọi người đổi sau đúng 90 ngày, không có dấu hiệu rò rỉ | Tăng gánh nặng, dễ tạo mật khẩu theo mẫu | Buộc đổi khi có chứng cứ compromise hoặc policy chuyên biệt có căn cứ |
| Chỉ rehash cùng mật khẩu cũ sau khi phát hiện password bị lộ | Bí mật vẫn như cũ, attacker vẫn biết | Yêu cầu **password mới** và kiểm tra blocklist |
| Password cũ khớp là được đặt password mới ngay | Kẻ tấn công cũng có thể biết password bị lộ | Xác thực độc lập/step-up hoặc recovery an toàn |
| Bắt đổi nhưng vẫn cấp full access token | Dễ bypass cưỡng chế qua API/refresh | Restricted context và kiểm tra state ở backend |
| Dọn cờ bắt đổi chỉ vì login thành công | Password lộ vẫn dùng tiếp được | Chỉ xóa cờ trong commit đổi credential hợp lệ |
| Chỉ xóa cookie ở thiết bị đang dùng | Session/token cũ trên thiết bị khác vẫn hoạt động | Revocation/auth epoch theo kiến trúc thực |
| Gửi mật khẩu tạm qua email | Tạo mật khẩu rõ mới và phishing surface | Token/grant một lần để người dùng tự chọn password |
| Ghi token reset nguyên vẹn vào DB/log | Token bị lấy sẽ bị replay | Token đủ entropy, lưu digest/HMAC, TTL và tiêu thụ nguyên tử |
| Sửa cost/algorithm của hash cũ để “đổi” | Không tạo verifier cho password mới | Hash mới từ password mới với salt mới |
| Tin rằng SHA-1 trong range query là cách lưu password | Hash nhanh không chống offline guessing | SHA-1 chỉ dùng định danh tra cứu; verifier dùng KDF chuyên dụng |
| Bật cờ cưỡng chế dựa trên request nặc danh không kiểm tra | Dễ bị targeted lockout | Chỉ nguồn tín hiệu được duyệt/có chứng cứ |
| Password verifier DB bị lộ thì khẳng định mọi mật khẩu đã bị giải | Không được chứng minh bởi chỉ việc có bản sao hash | Đánh giá rủi ro offline và truyền thông sự cố chính xác |
| Lưu password mới trong queue để xử lý khi tải hạ | Tạo kho plaintext có thể bị lộ | Hash trong thành phần tin cậy, giới hạn concurrency |
| Thiếu CAS khi reset và change xảy ra đồng thời | Luồng cũ ghi đè password mới/xóa sự kiện mới | Transaction + credential version + event ID |
| Quên đường phục hồi cho người mất email/MFA | Người thật không thể gỡ cưỡng chế | Recovery theo mức assurance, không bypass MFA |

## 18. Tình huống thực tế

### Tình huống A — Mật khẩu xuất hiện trong blocklist lúc đăng ký

Người dùng vừa nhập một mật khẩu phổ biến đã biết bị lộ. Chưa có tài khoản để đánh dấu cưỡng chế.

**Xử lý:** từ chối ứng viên và đề nghị chọn mật khẩu khác. Không lưu plaintext, không tạo password verifier cho giá trị bị từ chối, không tuyên bố account đã bị hack.

### Tình huống B — Mật khẩu đang sử dụng có bằng chứng đã lộ

Hệ thống xác định một mật khẩu đang dùng thuộc tập bị lộ và cần buộc thay theo policy.

**Xử lý:** đặt trạng thái hạn chế từ nguồn bảo mật có quyền, yêu cầu bằng chứng xác thực độc lập hoặc recovery phù hợp, thay bằng password mới không nằm trong blocklist và thu hồi các phiên có rủi ro.

### Tình huống C — Bản sao password DB bị đánh cắp

DB chứa Argon2id với salt và work factor đã được đánh giá. Chưa có bằng chứng password rõ của mọi account đều bị giải.

**Xử lý:** đánh giá sự cố, nguồn lộ, cost, yếu tố người dùng, hoạt động login và phạm vi cưỡng chế. Có thể quyết định reset rộng vì rủi ro nhưng phải tránh tuyên bố không có cơ sở rằng toàn bộ mật khẩu đã bị giải.

### Tình huống D — Đối tượng biết password cũ, chủ tài khoản có security key

Kẻ tấn công đăng nhập bằng password đã lộ và cố đổi password ngay. Chính sách yêu cầu security key dự phòng.

**Xử lý:** không cấp quyền thay chỉ từ password cũ. Chỉ người qua step-up bằng yếu tố độc lập được cấp grant hạn chế để đổi; thông báo và theo dõi dấu hiệu cố vượt MFA.

### Tình huống E — Người dùng mất email và MFA

Tài khoản bị bắt đổi nhưng chủ tài khoản không còn kênh reset quen thuộc.

**Xử lý:** recovery code/yếu tố dự phòng hoặc identity proofing tăng cường có bằng chứng liên kết nếu policy hỗ trợ. Nếu không đủ chứng cứ, không hạ tiêu chuẩn bằng KBA dễ đoán chỉ để gỡ cờ.

### Tình huống F — Hai sự kiện bảo mật xảy ra chồng nhau

Event E1 đánh dấu password cần thay. Người dùng mở trang đổi; sau đó E2 xác định nguy cơ mới và cập nhật trạng thái.

**Xử lý:** transaction đổi từ grant gắn E1 phải kiểm tra `required_event_id` và `credential_version`. Nếu E2 đã thay đổi trạng thái, request cũ không được tự xóa cờ; cần xác minh lại theo policy.

### Tình huống G — Đổi thành công nhưng refresh token cũ vẫn dùng được

DB đã có verifier mới, người dùng nhận thông báo, nhưng app trên thiết bị bị chiếm đoạt vẫn gọi refresh API.

**Xử lý:** auth epoch/refresh token revocation phải được kiểm tra ở backend; theo dõi lag, có cơ chế outbox/retry và xác nhận hiệu lực thu hồi trước khi hứa đã đăng xuất mọi phiên.

### Tình huống H — Email cảnh báo bị lợi dụng để phishing

Kẻ tấn công gửi email giả nói “mật khẩu của bạn bị lộ, bấm vào link và nhập lại mật khẩu”.

**Xử lý:** thông báo chính thức hướng dẫn người dùng **tự mở app hoặc website quen thuộc**; không yêu cầu gửi mật khẩu/OTP qua email. Hỗ trợ xác minh thông báo bằng kênh tin cậy.

### Tình huống I — Hệ thống có account passkey-only

Một đợt ứng phó sự cố áp dụng “mọi tài khoản phải thay mật khẩu” nhưng có account không có password credential.

**Xử lý:** tách theo loại authenticator và phạm vi ảnh hưởng thực tế; không tự tạo password credential hay khóa account passkey-only vì cờ dành cho password.

### Tình huống J — Password mới chỉ thêm một dấu chấm than

Người dùng đổi từ một mật khẩu từng bị lộ sang biến thể gần như giống hệt, có thể vẫn nằm trong danh sách bị lộ.

**Xử lý:** kiểm tra blocklist/độ mạnh ứng viên, khuyến khích password manager và mật khẩu riêng. Không cho rehash cùng password cũ để “hoàn thành” yêu cầu.

## 19. Bảng kiểm triển khai

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Có phân biệt forced change do compromise với rotation định kỳ không? | Chỉ cưỡng chế theo sự kiện/policy có căn cứ |
| Có phân biệt mật khẩu ứng viên bị lộ với account đã bị xâm nhập không? | Quy tắc chặn ứng viên khác với quyết định đánh dấu account |
| Có kiểm tra blocklist mà không gửi plaintext ra ngoài không? | Local blocklist hoặc range query phù hợp với chính sách riêng tư |
| Có chặn full access khi `password_change_required=true` không? | Backend và refresh API kiểm tra state/epoch |
| Có ngữ cảnh/grant chỉ dùng để đổi password không? | TTL ngắn, scope hẹp, không cấp quyền ứng dụng |
| Có bằng chứng độc lập khi password hiện tại bị lộ không? | Step-up/MFA, passkey hoặc recovery theo risk |
| Có luồng cho người mất email/MFA không? | Không tự fail-open, có escalation/khôi phục phù hợp |
| Có kiểm tra mật khẩu mới không trùng cũ và không bị lộ không? | API verify cũ đúng và blocklist bảo vệ riêng tư |
| Có hash mới trên server bằng salt mới và cost phù hợp không? | Argon2id/scrypt/bcrypt/PBKDF2 theo policy |
| Có cập nhật cờ, verifier, version và grant nguyên tử không? | CAS, event ID, transaction và kiểm tra số dòng |
| Có ngăn login rehash xóa cờ buộc đổi không? | Lazy rehash không được coi là đổi password |
| Có thu hồi session/refresh token và đánh giá API key không? | Chính sách revocation rõ, theo dõi độ trễ có hiệu lực |
| Có chống account enumeration và targeted lockout không? | Chỉ security service có quyền đặt cờ, response hạn chế thông tin |
| Có rate limit trước KDF và giới hạn concurrent reset không? | Không tiêu CPU/RAM vô hạn khi bị spam |
| Có thông báo không khuyến khích click link phishing không? | Hướng dẫn mở kênh chính thức và không gửi mật khẩu/OTP |
| Có log/audit không chứa password, full hash hoặc token không? | Chỉ mã sự kiện, nguồn có quyền và trạng thái phù hợp |
| Có quy trình rollout cho sự cố lớn không? | Ưu tiên rủi ro, kiểm thử công suất và người dùng không có MFA |
| Có đánh giá false positive và khả năng phục hồi không? | Không khóa nhầm vô thời hạn, có kênh hỗ trợ |

### Các bài kiểm thử gợi ý

```text
01. Mật khẩu mới nằm trong blocklist -> REJECT trước khi hash.
02. Mật khẩu mới khác cũ, đủ policy -> sinh verifier mới, salt mới.
03. Mật khẩu mới giống cũ -> REJECT dù salt mới cho hash khác.
04. Account bị cờ buộc đổi, password cũ đúng -> KHÔNG full access.
05. Account bị cờ buộc đổi, không có proof độc lập -> KHÔNG đổi.
06. Proof/grant không thuộc đúng account/purpose -> REJECT.
07. Grant hết hạn hoặc đã dùng -> REJECT.
08. Hai request cùng grant -> chỉ một transaction commit.
09. Event ID thay đổi khi đang đổi -> request cũ không clear flag.
10. Login lazy rehash cùng lúc forced change -> không clear flag/overwrite.
11. Password candidate malformed/quá dài -> giới hạn input trước KDF.
12. Verifier cost bất thường -> fail closed trước KDF.
13. Đổi thành công -> credential_version và auth_epoch tăng.
14. Refresh token cũ -> bị chặn theo cơ chế revocation.
15. Redis/rate-limit service lỗi -> policy giảm tải không fail-open vô hạn.
16. User mất MFA/email -> đi recovery, không bypass bằng password lộ.
17. Reset account không tồn tại -> không rò rỉ qua response.
18. Passkey-only account -> không áp dụng cờ password vô nghĩa.
19. Log/analytics/email -> không chứa password, verifier, reset token.
20. DB commit lỗi -> không tuyên bố đổi thành công, không xóa cờ.
21. Event từ nguồn không có quyền -> không thể tự đánh dấu account.
22. Bulk forced change -> theo dõi p95/p99, CPU/RAM và case recovery.
```

## 20. Ghi nhớ

- **Buộc đổi mật khẩu khi có căn cứ mật khẩu bị lộ hoặc tài khoản bị compromise**, không phải máy móc ép đổi theo lịch. Phân biệt chặn một ứng viên mật khẩu rò rỉ với việc cưỡng chế account đang tồn tại.
- **Không chỉ rehash mật khẩu cũ.** Password đã lộ phải được thay bằng bí mật mới, không nằm trong blocklist, được hash bằng password KDF với salt mới và cost phù hợp.
- **Password bị lộ không còn là bằng chứng độc lập đủ tin cậy để cho phép đổi mật khẩu.** Yêu cầu MFA/passkey/step-up hoặc khôi phục đủ mạnh theo mô hình đe dọa.
- **Backend phải chặn full access và refresh token** khi tài khoản ở trạng thái bắt đổi; dùng ngữ cảnh/grant hạn chế chỉ cho bước khôi phục.
- **Cập nhật password verifier, cờ cưỡng chế, version và grant một lần bằng transaction/CAS.** Không để request cũ xóa cờ của sự cố mới, không để lazy rehash ghi đè password vừa đổi.
- **Thu hồi phiên/token có nguy cơ và truyền thông chống phishing**, giám sát độ trễ revocation, false positive, KDF load và người dùng không thể phục hồi.
- **Rate limiting bảo vệ kênh online; Argon2id, scrypt, bcrypt, PBKDF2 bảo vệ verifier trước dò đoán offline.** Không lớp nào thay thế lớp còn lại khi ứng phó sự cố.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): kiểm tra password thường dùng/bị lộ, nguy cơ authenticator compromise và vòng đời xác thực.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, work factor, chuyển đổi/rehash và yêu cầu bảo vệ verifier.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thông báo lỗi chung, MFA, chống online guessing và xác thực lại ở thao tác nhạy cảm.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token phục hồi, chống enumeration, sử dụng một lần và reset password an toàn.
- [OWASP — Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): phòng ngừa credential stuffing, phát hiện tự động hóa và các lớp giảm rủi ro.
- [Have I Been Pwned — Pwned Passwords API](https://haveibeenpwned.com/API/v3#PwnedPasswords): mô hình tra cứu range theo tiền tố hash để kiểm tra mật khẩu đã xuất hiện trong dữ liệu rò rỉ.
