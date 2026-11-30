# Identity proofing

Một người liên hệ bộ phận hỗ trợ: “Tôi bị mất điện thoại, không truy cập được email đăng ký và quên mật khẩu. Hãy tắt MFA rồi cấp quyền đăng nhập cho tôi.” Hệ thống không thể đơn giản tin câu trả lời cho vài câu hỏi cá nhân, nhưng cũng không nên mặc định rằng người thật sẽ không bao giờ mất mọi yếu tố xác thực. **Identity proofing** giúp đánh giá và kiểm chứng các tuyên bố về danh tính trong một quy trình có kiểm soát; đối với **khôi phục tài khoản**, điều còn phải chứng minh là **quyền hợp lệ đối với chính tài khoản đang được yêu cầu khôi phục**.

Bài **“Identity proofing”** nằm trong chương **Khôi phục tài khoản** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module hướng tới lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, thực hành salt, điều chỉnh cost, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **khôi phục danh tính và quyền kiểm soát tài khoản khi bằng chứng xác thực thông thường không còn**, sao cho việc đặt lại mật khẩu, thay email hoặc khôi phục MFA không làm suy yếu toàn bộ hệ thống.

## 1. Phân biệt identity proofing, authentication và account recovery

Ba hoạt động có liên hệ nhưng không đồng nghĩa:

| Hoạt động | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Identity proofing** | “Các bằng chứng có hỗ trợ tuyên bố người này là ai hay không?” | Xác thực tính hợp lệ của bằng chứng danh tính và sự gắn kết của người trình bày với bằng chứng |
| **Authentication** | “Chủ thể đang đăng nhập có kiểm soát yếu tố xác thực được liên kết với tài khoản không?” | Password + MFA, passkey, security key |
| **Account recovery** | “Có đủ cơ sở để khôi phục quyền kiểm soát **tài khoản cụ thể** này không?” | Recovery code, yếu tố dự phòng, quy trình phục hồi có kiểm tra quyền sở hữu |
| **Authenticator binding / replacement** | “Có thể gắn yếu tố xác thực mới cho đúng tài khoản bằng cách an toàn không?” | Đăng ký passkey mới sau khi hoàn thành luồng khôi phục được phê duyệt |

**Ví dụ khác biệt quan trọng:** một người xuất trình giấy tờ tùy thân thật mang tên “Nguyễn Văn A” chưa chắc là chủ tài khoản có tên hiển thị giống vậy. Một tài khoản có thể dùng bí danh, một email doanh nghiệp được tái cấp hoặc thuộc một tổ chức, không trực tiếp trùng với tên trên giấy tờ. Ngược lại, một tài khoản diễn đàn ẩn danh có thể không thu thập danh tính pháp lý nào để đối chiếu.

Vì thế, **chứng minh danh tính pháp lý không tự động chứng minh quyền sở hữu tài khoản**, và **kiểm soát email/số điện thoại không tự động chứng minh danh tính pháp lý**. Thiết kế phải biết lúc đăng ký đã thu thập bằng chứng gì, liên kết chúng thế nào với account và sự liên kết đó còn đáng tin đến đâu.

### Identity assurance và authentication assurance

Trong khung NIST Digital Identity Guidelines:

- **IAL (Identity Assurance Level)** mô tả mức bảo đảm liên quan đến quy trình proofing danh tính.
- **AAL (Authentication Assurance Level)** mô tả mức bảo đảm của cơ chế xác thực người dùng.
- Mức assurance cần được lựa chọn theo bối cảnh và rủi ro, **không suy từ một yếu tố đơn lẻ** như “đã gửi ảnh căn cước” hay “có MFA”.

Một hệ thống có AAL cao nhưng cho phép nhân viên hỗ trợ tắt MFA chỉ bằng câu hỏi bảo mật dễ đoán sẽ tạo **đường khôi phục yếu hơn đường đăng nhập**. Ngược lại, áp dụng kiểm tra giấy tờ phức tạp cho mọi tài khoản bình luận ẩn danh có thể không phù hợp với mục đích và quyền riêng tư. Không có một quy trình proofing duy nhất tối ưu cho mọi dịch vụ.

## 2. Khi nào thực sự cần identity proofing?

**Không phải mọi yêu cầu “quên mật khẩu” đều cần kiểm tra giấy tờ tùy thân.** Nhiều tài khoản có thể phục hồi bằng một phương thức đã đăng ký trước và có độ tin cậy đủ cho rủi ro của thao tác, như recovery code, yếu tố xác thực dự phòng hoặc kênh khôi phục đã được bảo vệ phù hợp.

Identity proofing bổ sung có thể được cân nhắc khi:

1. Người dùng **mất quyền truy cập toàn bộ yếu tố** dùng để đăng nhập và kênh phục hồi thông thường.
2. Tài khoản có quyền hoặc tài sản nhạy cảm: dữ liệu tài chính, danh tính đã xác minh, quyền quản trị, quyền thay đổi thông tin người khác.
3. Có dấu hiệu **account takeover**: email hoặc số điện thoại vừa đổi, phiên lạ, nhiều lần thử reset, đối tượng vừa yêu cầu tắt MFA.
4. Tổ chức cần **tái xác lập mối liên kết danh tính–tài khoản** theo yêu cầu nghiệp vụ hoặc pháp lý đã được đánh giá.
5. Nhân viên hỗ trợ được yêu cầu thực hiện thao tác có rủi ro cao mà không còn phương thức xác thực mạnh thông thường.

Không nên áp dụng proofing chỉ vì triển khai một biểu mẫu “upload CCCD” dễ hơn thiết kế recovery code. Việc thu thập giấy tờ làm tăng **chi phí, nguy cơ lộ dữ liệu cá nhân và khả năng giả mạo bằng ảnh/video**; mức độ xử lý phải tương xứng với rủi ro.

### Ma trận lựa chọn luồng phục hồi

| Tình huống | Bằng chứng có thể dùng | Hướng xử lý |
| --- | --- | --- |
| Quên password, còn yếu tố khôi phục đã đăng ký | Recovery code hoặc kênh đã được đánh giá phù hợp | Dùng quy trình reset thông thường, token có hạn và dùng một lần |
| Mất một MFA, còn passkey/security key thứ hai | Yếu tố dự phòng vẫn kiểm soát được | Xác thực đủ mức rồi thay yếu tố bị mất; kiểm tra thông báo |
| Mất email nhưng vẫn đăng nhập an toàn | Phiên đủ mới + step-up bằng yếu tố khác | Thay email theo quy trình bảo vệ thay đổi thông tin liên hệ |
| Mất cả mật khẩu, email và MFA | Không còn bằng chứng sở hữu thường dùng | Chuyển sang quy trình recovery tăng cường; proofing nếu có căn cứ liên kết |
| Tài khoản chỉ dùng bí danh, không lưu danh tính thật | Không có bằng chứng pháp lý để đối chiếu | Dựa vào phương thức phục hồi đã chuẩn bị; nếu không đủ, có thể không phục hồi được |
| Tài khoản quản trị hoặc có ảnh hưởng lớn | Kênh quản trị riêng, nhiều bằng chứng độc lập | Quy trình nâng cao, phê duyệt nhiều người hoặc kiểm tra trực tiếp nếu phù hợp |

Trong mọi trường hợp, quy trình phục hồi phải có **đường kết thúc rõ ràng**: cấp lại yếu tố xác thực khi đủ điều kiện, từ chối khi không đủ cơ sở, hoặc đưa tới cơ chế hỗ trợ khác có kiểm soát. Không để một nhân viên đơn lẻ tùy ý bỏ qua các kiểm tra vì “có vẻ đáng tin”.

## 3. Mô hình đe dọa: kẻ tấn công nhắm vào recovery

Một đối tượng tấn công có thể không biết mật khẩu nhưng vẫn cố chiếm tài khoản bằng cách đi vòng qua luồng khôi phục:

| Kỹ thuật tấn công | Điểm yếu bị khai thác | Câu hỏi cần đặt ra |
| --- | --- | --- |
| **Social engineering qua helpdesk** | Nhân viên tin câu chuyện khẩn cấp hoặc tên/địa chỉ công khai | Có checklist kiểm tra độc lập và phê duyệt theo mức rủi ro không? |
| **KBA (knowledge-based authentication)** | Câu trả lời sinh nhật, tên trường, địa chỉ, tên thú cưng dễ tìm/rò rỉ | Có đang dùng câu hỏi bảo mật làm bằng chứng duy nhất không? |
| **Chiếm email hoặc SIM swap** | Một kênh phục hồi bị đối tượng kiểm soát | Có dùng email/SMS làm cơ sở duy nhất cho thay MFA và password không? |
| **Giả giấy tờ, deepfake, ảnh/video phát lại** | Proofing từ xa không kiểm tra nguồn gốc/liveness phù hợp | Bằng chứng có được xác thực và liên kết với người trình bày không? |
| **Đổi kênh phục hồi trước khi reset** | Attacker thay email/số điện thoại rồi tự gửi token đến đó | Có kiểm tra độ mới và lịch sử thay đổi kênh không? |
| **Token recovery bị lộ** | Link nằm trong log, referrer, email bị chuyển tiếp, bản sao clipboard | Token đủ mạnh, dùng một lần và có TTL không? |
| **Brute force mã khôi phục ngắn** | Không giới hạn số lần thử online | Có rate limiting theo nguồn/account/challenge và khóa token đúng không? |
| **Lạm dụng nhân sự nội bộ** | Quyền support được phép thay credential trực tiếp | Có phân quyền, hai người phê duyệt và audit kiểm soát không? |
| **Race/replay** | Cùng token được sử dụng hai lần đồng thời | Việc tiêu thụ token và cập nhật credential có nguyên tử không? |

**Mối nguy cốt lõi:** nếu con đường phục hồi yếu hơn cơ chế đăng nhập, kẻ tấn công sẽ chọn con đường phục hồi. Một tài khoản được bảo vệ bằng Argon2id với memory cost cao và passkey có thể vẫn bị chiếm nếu bộ phận hỗ trợ gắn lại MFA từ một ảnh giấy tờ không có liên kết chắc chắn với tài khoản.

## 4. Identity proofing thường gồm những bước nào?

Một cách mô tả từ các khung hướng dẫn danh tính số là:

1. **Identity resolution:** xác định/đối chiếu các thuộc tính để phân biệt danh tính đang được tuyên bố trong phạm vi nghiệp vụ.
2. **Evidence validation:** kiểm tra mức độ đáng tin, tính hợp lệ và tính xác thực của bằng chứng danh tính.
3. **Identity verification:** xác định người đang tham gia quy trình có thực sự gắn với bằng chứng đã được kiểm tra hay không.
4. **Binding to the account:** ngoài proofing, hệ thống phải xác định **đã có mối liên kết được ghi nhận, đáng tin giữa danh tính và tài khoản nào**.
5. **Decision and authenticator recovery:** đánh giá rủi ro và cho phép gắn lại yếu tố xác thực hoặc từ chối; không mặc nhiên cấp session chỉ vì proofing hoàn thành.

```mermaid
flowchart TD
    A[Yêu cầu khôi phục và mã case] --> B[Đánh giá rủi ro và phạm vi tài khoản]
    B --> C[Kiểm tra các phương thức recovery đã đăng ký]
    C --> D{Có bằng chứng đủ tin cậy?}
    D -->|Có| E[Xác minh quyền kiểm soát yếu tố]
    D -->|Không| F[Quy trình proofing tăng cường nếu có căn cứ]
    F --> G[Xác thực bằng chứng và liên kết account]
    G --> H{Đủ mức bảo đảm theo chính sách?}
    H -->|Không| I[Từ chối và cung cấp kênh hỗ trợ phù hợp]
    H -->|Có| J[Phê duyệt phục hồi có kiểm soát]
    E --> J
    J --> K[Đặt lại password / gắn authenticator mới]
    K --> L[Thu hồi token và session rủi ro, thông báo]
    L --> M[Audit và giám sát sau phục hồi]
```

Điểm quan trọng là bước **binding**. Ví dụ, nếu người dùng đã từng hoàn thành proofing khi mở tài khoản tài chính và liên kết ID xác minh với account, quy trình phục hồi có thể tham chiếu hồ sơ liên kết đã được quản lý phù hợp. Nhưng một email chưa từng xác minh hoặc tên hiển thị do người dùng tự đặt **không thể bỗng trở thành bằng chứng danh tính mạnh** khi họ cần recovery.

### Proofing không phải luôn là thu thập giấy tờ

Tùy sản phẩm, bằng chứng có thể là chứng thực từ tổ chức đáng tin, dữ liệu tài khoản được xác minh trước đó, bằng chứng danh tính được kiểm tra theo chính sách hoặc quy trình trực tiếp. Mỗi loại có độ tin cậy, khả năng bị giả mạo và rủi ro riêng.

**Ảnh chụp giấy tờ không phải đáp án mặc định.** Kẻ tấn công có thể thu thập ảnh giấy tờ bị lộ; hình ảnh còn có thể bị chỉnh sửa hoặc được dùng lại. Nếu tổ chức cần kiểm tra tài liệu, phải có phương pháp xác thực tài liệu, kiểm tra người xuất trình, bảo vệ dữ liệu và đánh giá hiệu quả trước gian lận — không coi việc upload thành công là đã chứng minh danh tính.

## 5. Đánh giá sức mạnh từng loại bằng chứng

| Bằng chứng hoặc tín hiệu | Nó có thể chứng minh điều gì? | Không nên suy ra điều gì? |
| --- | --- | --- |
| **Recovery code đã cấp trước**, đủ entropy và chưa dùng | Người yêu cầu biết một bí mật dự phòng đã liên kết với account | Không xác minh danh tính pháp lý |
| **Passkey/security key dự phòng** | Người yêu cầu kiểm soát authenticator còn được liên kết | Không tự động chứng minh tên trên giấy tờ |
| **Email có thể nhận link** | Kiểm soát một mailbox tại thời điểm nhận | Không luôn là chủ sở hữu lâu dài; mailbox có thể bị chiếm |
| **SMS/điện thoại** | Kiểm soát số hoặc thiết bị nhận tại thời điểm đó | Không loại trừ SIM swap, chuyển số hoặc malware |
| **Thiết bị từng đăng nhập** | Tín hiệu lịch sử để tăng/giảm rủi ro | Không tự đủ quyền tắt MFA, vì thiết bị/cookie có thể bị lấy |
| **Giấy tờ danh tính được kiểm tra** | Hỗ trợ tuyên bố về danh tính theo mức proofing | Không tự khẳng định danh tính đó gắn với account |
| **Dữ liệu thanh toán/hóa đơn** | Hỗ trợ tìm hồ sơ hoặc xác minh quan hệ giao dịch | Không là bí mật mạnh; có thể bị chia sẻ hoặc lộ |
| **Câu hỏi bảo mật/KBA** | Có thể cung cấp ngữ cảnh phụ | Không nên dùng độc lập để cấp quyền vì dễ tìm/đoán |
| **Nhân viên hỗ trợ nhận xét “giọng giống”** | Gần như chỉ là cảm nhận, có thể bị giả mạo | Không phải kiểm chứng kỹ thuật đáng tin |

Một hệ thống có thể tổng hợp nhiều tín hiệu để ra quyết định theo rủi ro, nhưng **cộng nhiều bằng chứng yếu có cùng nguồn bị xâm phạm không nhất thiết tạo ra một bằng chứng mạnh**. Ví dụ, email và số điện thoại cùng bị kiểm soát thông qua một tài khoản cloud bị lộ có thể không độc lập.

### Những câu hỏi cần tự trả lời trước khi tin một nguồn

- Nguồn này có được **liên kết với tài khoản từ trước sự cố** không?
- Nó có thể bị thay đổi chỉ bằng một phiên đăng nhập thông thường không?
- Người tấn công có thể tìm/đoán/chiếm nó từ dữ liệu công khai hay rò rỉ không?
- Có thể kiểm tra lịch sử thay đổi và phát hiện một lần đổi kênh phục hồi gần đây không?
- Nếu nguồn sai, hệ thống có **tự cấp quyền cao hơn** cho người cung cấp nguồn đó không?

## 6. Không biến proofing thành đường vòng vượt MFA

Một tài khoản được bảo vệ bằng MFA có thể có password đúng nhưng mất yếu tố thứ hai. Đường khôi phục phải xử lý việc mất authenticator mà **không xem mật khẩu đúng là đủ để tắt tất cả MFA**.

Thiết kế cần phân biệt:

- **Thay một authenticator:** người dùng vẫn còn yếu tố dự phòng đủ mạnh.
- **Mất toàn bộ authenticator:** cần quy trình nâng cao hoặc proofing phù hợp; không tự động tin email/SMS nếu rủi ro cao.
- **Thay đổi kênh phục hồi:** thao tác nhạy cảm có thể cần step-up và thông báo tới kênh cũ; không cho người chiếm phiên đổi kênh rồi lập tức reset.
- **Thay đổi cấp quyền cao:** phục hồi tài khoản admin, nhân viên có thể truy cập dữ liệu khách hàng hoặc tài khoản tài chính cần biện pháp mạnh hơn một tài khoản giải trí không nhạy cảm.

```mermaid
flowchart TD
    A[Không thể hoàn tất MFA] --> B{Còn authenticator dự phòng?}
    B -->|Có| C[Verify yếu tố dự phòng]
    C --> D[Gắn yếu tố mới và thu hồi yếu tố mất]
    B -->|Không| E[Recovery case tăng cường]
    E --> F[Đối chiếu account binding, rủi ro và proofing phù hợp]
    F --> G{Đủ quyền theo policy?}
    G -->|Không| H[Từ chối hoặc hỗ trợ có kiểm soát]
    G -->|Có| D
    D --> I[Thông báo kênh cũ, giám sát phiên và audit]
```

**Không gửi một OTP SMS làm bằng chứng duy nhất để xóa MFA bảo vệ tài khoản nhạy cảm** chỉ vì SMS “dễ dùng”. Nếu policy cho phép các phương thức này cho mức rủi ro thấp hơn, phải ghi rõ giới hạn, bảo vệ chống SIM swap và thống kê sự cố.

## 7. Luồng recovery có độ bảo đảm phù hợp

Một luồng thường gặp khi người dùng quên mật khẩu nhưng còn email đã đăng ký:

1. Người dùng gửi yêu cầu reset với định danh cần xử lý.
2. Server **phản hồi đủ chung** để không tiết lộ account có tồn tại hay không; áp dụng rate limiting và chống spam email.
3. Nếu account đủ điều kiện, server sinh token khôi phục **ngẫu nhiên đủ mạnh**, ràng buộc với account, mục đích, thời hạn và trạng thái chưa dùng.
4. Token được chuyển qua kênh phục hồi phù hợp. Khi người dùng gửi lại, server kiểm tra token và quyền sử dụng bằng một thao tác **không cho replay**, có kiểm soát số lần thử.
5. Người dùng chọn mật khẩu mới. Server **hash mật khẩu bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp trước khi ghi DB**, sinh salt mới và lưu verifier với metadata.
6. Server đánh dấu token đã dùng **nguyên tử cùng thay đổi credential**, xử lý các session/token cũ theo chính sách và thông báo tới các kênh đã được xác minh.

Luồng này chủ yếu chứng minh **quyền kiểm soát kênh recovery** đã liên kết, **không nhất thiết là identity proofing pháp lý**. Với tài khoản có yêu cầu bảo đảm cao, chỉ email reset có thể không đủ để thay yếu tố xác thực mạnh hơn; phải áp dụng policy riêng.

### Không dùng OTP ngắn như token ngẫu nhiên dài

| Loại bí mật phục hồi | Đặc điểm | Phòng vệ bắt buộc |
| --- | --- | --- |
| **Token ngẫu nhiên dài** (ví dụ 32 byte entropy) | Khó đoán ngoại tuyến nếu được sinh đúng | TTL, một lần, không log, liên kết account/mục đích |
| **Mã số ngắn** (ví dụ sáu chữ số) | Không gian đoán nhỏ | Rate limiting nghiêm ngặt, số lần thử hữu hạn, TTL ngắn, chống replay |
| **Recovery code dự phòng** | Có thể dùng ngoại tuyến hoặc khi mất MFA, đã phát trước | Entropy đủ cao, lưu trữ an toàn, mỗi mã dùng một lần và giám sát |
| **Liên kết từ email** | Token có thể lộ qua email, lịch sử trình duyệt/log | HTTPS, hạn chế referrer/analytics, cơ chế tiêu thụ an toàn |

**Hash token phục hồi không hoàn toàn giống password hashing.** Token ngẫu nhiên dài có entropy rất cao, vì vậy có thể lưu **digest hoặc HMAC có khóa** để kiểm tra mà không cần một KDF chậm như Argon2id. Ngược lại, password do con người chọn có entropy thấp cần password KDF chuyên dụng. Với mã OTP ngắn, lưu digest/HMAC chưa đủ: tấn công đoán online phải bị giới hạn nghiêm ngặt.

## 8. Ví dụ Python: cấp và xác minh token recovery một lần

Ví dụ này minh họa một **token reset mật khẩu ngẫu nhiên dài**, không phải toàn bộ identity proofing. Nó cố ý tách **cấp token**, **xác minh quyền dùng token** và **commit thay đổi credential**. Các interface DB, transport và transaction là thành phần ứng dụng phải triển khai.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets


TOKEN_BYTES = 32
TOKEN_TTL = timedelta(minutes=15)  # Chỉ minh họa; cần policy thực tế.


def token_mac(token: str, secret_key: bytes) -> bytes:
    # secret_key phải lấy từ secret manager, không hard-code hoặc log.
    return hmac.new(
        secret_key, token.encode("ascii"), hashlib.sha256
    ).digest()


@dataclass(frozen=True)
class RecoveryIssue:
    # Token rõ chỉ tồn tại ở ranh giới cấp token/dispatch, không log.
    token: str
    expires_at: datetime


def issue_recovery_token(account_id, *, repo, server_key: bytes):
    now = datetime.now(timezone.utc)
    token = secrets.token_urlsafe(TOKEN_BYTES)
    digest = token_mac(token, server_key)
    expires_at = now + TOKEN_TTL

    # Repo chỉ lưu digest + account + purpose + expiry + trạng thái.
    # Phải áp dụng rate limit, tiêu chí eligibility và policy trước đây.
    repo.create_challenge(
        account_id=account_id,
        purpose="password_reset",
        token_digest=digest,
        expires_at=expires_at,
        consumed=False,
    )
    return RecoveryIssue(token=token, expires_at=expires_at)


def use_recovery_token(
    token: str, new_password: str, *, repo, server_key, hasher
) -> bool:
    # validate request size, password policy và limiter trước khi gọi.
    if not isinstance(token, str) or len(token) > 256:
        return False
    try:
        digest = token_mac(token, server_key)
    except UnicodeEncodeError:
        return False

    # Tầng repo cần tìm challenge theo digest và đảm bảo:
    # purpose=password_reset, chưa hết hạn, chưa dùng, đúng account;
    # password verifier mới + consumed=true cập nhật CÙNG giao dịch.
    # Việc đánh dấu đã dùng chỉ ở app memory KHÔNG chống replay.
    challenge = repo.find_eligible_challenge_by_digest(
        digest, purpose="password_reset"
    )
    if challenge is None:
        return False

    new_verifier = hasher.hash(new_password)  # Argon2id + salt ngẫu nhiên.
    return repo.atomic_consume_and_replace_credential(
        challenge_id=challenge.id,
        account_id=challenge.account_id,
        token_digest=digest,
        now=datetime.now(timezone.utc),
        new_password_verifier=new_verifier,
    )
```

Các thành phần còn thiếu được chủ ý để giữ đúng trọng tâm:

- Hàm `find_eligible_challenge_by_digest` và `atomic_consume_and_replace_credential` là **API giả định**, không phải hàm có sẵn của Python hoặc ORM. Repo phải kiểm tra lại expiry, purpose, status và điều kiện account **ngay trong transaction cuối**, không chỉ ở bước lookup trước đó.
- HMAC của token ngẫu nhiên dài giúp hạn chế việc kẻ chỉ lấy bản sao DB dùng trực tiếp digest như token hợp lệ. **HMAC key phải được giữ ngoài DB**, bảo vệ vòng đời/rotation và không nằm trong log.
- Dùng `secrets.token_urlsafe(32)` tạo token có 32 byte ngẫu nhiên đầu vào; chuỗi biểu diễn có thể dài hơn 32 ký tự. Không lấy timestamp, email, số tăng dần hoặc PRNG thường làm token.
- Token khôi phục phải được **ràng buộc với mục đích và account**; không cho dùng token xác minh email để đổi mật khẩu hoặc token reset để tắt MFA.
- Việc gửi token qua email/link phải bảo vệ khỏi log, phân tích hành vi, referer, cache hoặc URL bị sao chép. Dùng HTTPS, `Referrer-Policy: no-referrer`, không tải nội dung bên thứ ba trên trang có token; cân nhắc đổi token URL thành phiên giao dịch giới hạn rồi tiêu thụ ở POST. Hạn chế email scanner làm tiêu thụ token trước người dùng.
- Có thể áp dụng kiểm tra so sánh hằng thời gian khi so sánh digest trong phần mềm. Nếu truy vấn DB bằng khóa digest cố định, truy vấn đó không thay thế kiểm tra quyền dùng và tiêu thụ nguyên tử.
- **Không tự cấp phiên đăng nhập chỉ vì link hợp lệ** nếu policy còn yêu cầu MFA, step-up hoặc thiết lập yếu tố xác thực mới.

## 9. Giao dịch nguyên tử và chống sử dụng token nhiều lần

Một lỗi thường gặp là kiểm tra token ở request A và B cùng lúc:

```text
A: đọc token chưa dùng -> hợp lệ
B: đọc token chưa dùng -> hợp lệ
A: tạo mật khẩu mới X và ghi DB
B: tạo mật khẩu mới Y và ghi DB
A và B đều nghĩ mình đã khôi phục thành công
```

Giải pháp cần một **điểm quyết định nguyên tử**: chỉ một transaction được tiêu thụ challenge và cập nhật password verifier, những transaction khác phải thất bại khi token đã dùng hoặc đã hết hạn.

Mã giả transaction:

```sql
-- Minh họa cấu trúc, KHÔNG phải câu SQL production độc lập.
BEGIN;

-- Khóa bản ghi recovery challenge để ngăn tiêu thụ đồng thời.
SELECT id, account_id, expires_at, consumed_at
FROM recovery_challenges
WHERE id = :challenge_id
  AND purpose = 'password_reset'
FOR UPDATE;

-- Trong transaction: đối chiếu digest, thời hạn theo DB time,
-- trạng thái chưa dùng, account state, policy và giới hạn khác.
-- Nếu không đủ điều kiện -> ROLLBACK.

UPDATE password_credentials
SET password_verifier = :new_verifier,
    credential_version = credential_version + 1
WHERE user_id = :verified_account_id;

UPDATE recovery_challenges
SET consumed_at = CURRENT_TIMESTAMP
WHERE id = :challenge_id
  AND consumed_at IS NULL;

-- Chỉ commit khi các UPDATE mong đợi đều thành công, không có xung đột.
COMMIT;
```

**Không sao chép đoạn SQL này để chạy mà thiếu kiểm tra số dòng, điều kiện account và transaction isolation.** Mục đích là minh họa ý tưởng khóa và commit nhất quán. Triển khai thật nên khóa/chọn challenge, xác minh các điều kiện ở thời điểm commit, cập nhật password và token, tăng phiên bản credential/session, ghi outbox/audit và kiểm tra kết quả thao tác trước khi xác nhận thành công.

Khi DB commit nhưng mạng gián đoạn, client có thể retry. Request sau phải thấy token **đã dùng** và không được tạo thêm lần đổi mật khẩu không xác thực; API có thể đưa người dùng về đăng nhập/khôi phục lại theo quy trình, thay vì “tự thử tiếp bằng token cũ”.

## 10. Quy trình hỗ trợ thủ công khi người dùng mất mọi yếu tố

Helpdesk là một phần nhạy cảm của hệ thống xác thực: nhân viên có thể được phép tiếp nhận yêu cầu, nhưng **không nên mặc nhiên có quyền trực tiếp đổi password, tắt MFA hoặc thay email chỉ dựa vào lời kể**.

Một quy trình có kiểm soát có thể gồm:

1. **Mở case có mã theo dõi** và xác định thao tác được yêu cầu: reset password, thay email, thay MFA hay khôi phục toàn bộ.
2. **Đánh giá rủi ro account**: tài sản, quyền quản trị, thay đổi liên hệ gần đây, yêu cầu từ vùng/thiết bị bất thường và lịch sử recovery.
3. **Kiểm tra phương thức phục hồi đã đăng ký** mà người yêu cầu còn sử dụng được, tránh chuyển ngay sang thu thập giấy tờ.
4. Khi cần, **proofing theo chính sách**: xem xét bằng chứng có thể kiểm tra và liên kết trước đó với account; xác thực người trình bày, tránh dữ liệu dễ tìm trên mạng làm bằng chứng duy nhất.
5. **Phê duyệt theo quyền hạn**: tài khoản có rủi ro cao có thể cần người kiểm tra độc lập thứ hai, không cho một nhân viên vừa tự xác minh vừa tự phê duyệt.
6. **Thực hiện thay đổi trong hệ thống có ghi audit**, không gửi password tạm qua chat/email hoặc sửa DB thủ công.
7. **Thu hồi yếu tố/phiên đáng ngờ**, yêu cầu đăng ký lại authenticator phù hợp, thông báo qua các kênh được tin cậy từ trước.
8. **Đóng case và xem xét gian lận** nếu có dấu hiệu lặp, nhiều case cho cùng account hoặc yêu cầu từ một nguồn bất thường.

### Quyền hỗ trợ nên được phân lớp

| Vai trò | Quyền hợp lý | Không nên được phép |
| --- | --- | --- |
| Agent tuyến đầu | Tiếp nhận, giải thích quy trình, tạo case, hướng dẫn kênh chính thức | Đọc mật khẩu, xem token rõ, tự tắt MFA |
| Người thực hiện proofing được đào tạo | Kiểm tra bằng chứng trong công cụ bảo vệ dữ liệu | Sao chép tài liệu về thiết bị cá nhân, gửi ảnh qua chat riêng |
| Người phê duyệt nâng cao | Đánh giá quyết định có chứng cứ và lý do | Tự bỏ qua toàn bộ bước kiểm tra không có giám sát |
| Dịch vụ credential | Tiêu thụ phê duyệt hợp lệ, sinh token/reset/gắn authenticator | Tự tin dữ liệu do client gửi về quyền account |
| Security/audit | Giám sát thay đổi và điều tra gian lận | Xem bí mật rõ không cần thiết hoặc lưu trữ vĩnh viễn |

**Một “admin override” không có kiểm tra quyền, giới hạn, lịch sử và giám sát là một đường bypass bảo mật.** Với trường hợp khẩn cấp, cơ chế override phải có quy trình chuyên biệt, phê duyệt phù hợp, tính thời hạn và khả năng truy vết.

## 11. Bảo vệ dữ liệu cá nhân trong proofing

Identity proofing có thể thu thập các dữ liệu nhạy cảm: ảnh giấy tờ, thông tin liên hệ, hình ảnh/video, dữ liệu đối chiếu và lịch sử giao dịch. Những dữ liệu này **không nên đi vào password database, log đăng nhập hoặc kho phân tích thông thường**.

Các nguyên tắc triển khai:

- **Data minimization:** chỉ thu thập dữ liệu thực sự cần cho mức bảo đảm/loại tài khoản; không mặc định yêu cầu giấy tờ với mọi người dùng.
- **Purpose limitation:** bằng chứng proofing dùng để phục hồi xác thực, không được tự động tái sử dụng cho quảng cáo hoặc mục đích khác.
- **Thời hạn lưu rõ ràng:** quyết định lưu kết quả xác minh và bằng chứng gốc khác nhau; cân nhắc xóa dữ liệu gốc sớm khi không còn cần và có thể thực hiện theo ràng buộc áp dụng.
- **Truy cập tối thiểu và audit:** mã hóa dữ liệu khi lưu/truyền, phân quyền xem tài liệu, log mọi lần nhân sự truy cập bằng chứng.
- **Đánh giá nhà cung cấp:** khi dùng dịch vụ eKYC/identity verification bên ngoài, phải xem dữ liệu nào được gửi, bên nào lưu, chuyển đi đâu, quyền xóa/kiểm tra và cơ chế chống giả mạo.
- **Không xem dữ liệu sinh trắc là “mật khẩu mới”:** thông tin sinh trắc khó thay đổi khi lộ và cần được xử lý theo các yêu cầu riêng.
- **Chống gian lận có kiểm tra sai sót:** bằng chứng bị từ chối có thể do chất lượng ảnh, khả năng tiếp cận hay lỗi kỹ thuật; cần đường khiếu nại/phục hồi phù hợp thay vì mặc định kết luận người dùng gian lận.

Tài khoản không liên kết danh tính pháp lý hoặc chỉ dùng bí danh cần được thiết kế phương thức khôi phục phù hợp **từ lúc đăng ký**, thay vì buộc upload giấy tờ không thể đối chiếu khi sự cố đã xảy ra.

## 12. Không tiết lộ account và bằng chứng qua API recovery

Yêu cầu reset thường bắt đầu với một email hoặc username. Nếu API trả “không có tài khoản này” cho email A nhưng “đã gửi link” cho email B, người ngoài có thể **liệt kê tài khoản**. Nếu API còn trả “email đã đổi hôm qua” hoặc “MFA đang bật”, họ có thêm thông tin cho social engineering.

Các cơ chế cần kết hợp:

| Kiểm soát | Mục đích |
| --- | --- |
| **Phản hồi chung** cho request reset | Không xác nhận công khai account tồn tại |
| **Rate limit theo IP, attempted identifier và toàn dịch vụ** | Chống spam email/SMS, dò token và enumeration |
| **Giới hạn số challenge còn sống** | Tránh vô hạn token/đường reset đang tồn tại |
| **Token TTL và one-time** | Hạn chế replay và giá trị token bị lộ |
| **Kiểm soát referrer, log, analytics, cache** | Tránh token recovery lộ khỏi kênh dự kiến |
| **Không tự động thay email/số điện thoại khi request reset** | Ngăn chiếm kênh khôi phục |
| **Cảnh báo thay đổi nhạy cảm** | Giúp chủ tài khoản nhận ra thay MFA/email/password bất thường |
| **Giới hạn số KDF chạy đồng thời** | Chống việc reset/password change làm cạn CPU/RAM |

Đối với những thao tác như đổi email/phone hoặc tắt MFA, phản hồi/thời gian xử lý cũng cần được kiểm tra để không tạo đường enumeration hoặc xác nhận một phần dữ liệu account từ xa.

### Không xử lý thất bại bằng việc hạ bảo mật

Nếu dịch vụ identity proofing hoặc secret manager gặp sự cố, **không tự động chuyển sang xác minh chỉ bằng tên, sinh nhật hoặc HMAC token không được kiểm tra**. Nếu không thể xác định quyền sở hữu account theo chính sách, phải dừng thay đổi credential, xử lý sự cố hạ tầng và cho người dùng thông tin hỗ trợ phù hợp.

## 13. Sau khi proofing thành công, làm gì với password verifier?

**Identity proofing không tiết lộ mật khẩu cũ và không “giải mã” được password hash.** Khi người dùng được phê duyệt khôi phục, hệ thống phải để họ **đặt mật khẩu mới** hoặc liên kết authenticator mới trong một phiên giao dịch recovery ngắn hạn, phạm vi quyền hạn giới hạn.

Quy trình:

1. Xác minh quyết định recovery thuộc **đúng account**, chưa hết hạn, chưa được sử dụng, được phát hành bởi thành phần có quyền theo policy.
2. Cho người dùng nhập mật khẩu mới theo chính sách: độ dài phù hợp, không bị lộ/phổ biến, không cắt âm thầm, encoding/Unicode nhất quán.
3. Tạo password verifier mới bằng thư viện chuyên dụng, ưu tiên **Argon2id** cho hệ thống mới khi phù hợp; scrypt, bcrypt hoặc PBKDF2 có thể dùng với điều kiện tương thích/tuân thủ và cấu hình đánh giá đúng.
4. Sinh **salt mới**, ghi thuật toán, cost, salt, hash trong verifier tự mô tả hoặc metadata nhất quán. Không dùng SHA-256 một vòng và không lưu password rõ.
5. Cập nhật password và trạng thái challenge **trong transaction**, tăng credential/session version, xử lý những recovery code hoặc yếu tố cũ có nguy cơ lộ theo chính sách.
6. Hủy hoặc thu hồi các session/refresh token không còn đáng tin; đăng ký MFA/passkey mới theo luồng bảo vệ phù hợp.
7. Thông báo tới các kênh đã được xác minh từ trước, giám sát hoạt động sau phục hồi và hỗ trợ xử lý khiếu nại.

```mermaid
flowchart LR
    A[Proofing hoặc recovery challenge đạt yêu cầu] --> B[Phê duyệt đúng account và mục đích]
    B --> C[Người dùng chọn mật khẩu mới]
    C --> D[Argon2id và salt ngẫu nhiên mới]
    D --> E[Verifier mới]
    E --> F[Atomic update + consume challenge]
    F --> G[Thu hồi session/token rủi ro]
    G --> H[Đăng ký lại MFA và thông báo]
```

Nếu đang chuyển đổi từ bcrypt/PBKDF2/scrypt cũ, recovery là cơ hội tạo verifier bằng thuật toán mới **từ mật khẩu mới**, không cần biết hoặc tái sử dụng mật khẩu cũ. Không sửa metadata của hash cũ để giả lập một phép chuyển đổi.

## 14. Những lỗi thiết kế và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Xem ảnh giấy tờ là bằng chứng đủ quyền sở hữu account | Người trùng tên hoặc có giấy tờ bị lộ có thể xin chiếm account | Kiểm tra mối liên kết danh tính–tài khoản và người trình bày |
| Dùng câu hỏi bảo mật/KBA làm xác thực duy nhất | Dữ liệu cá nhân thường đoán/tìm/lộ được | Bằng chứng độc lập mạnh hơn, không dựa vào KBA đơn lẻ |
| Email/SMS luôn đủ để tắt mọi MFA | Email/SIM có thể bị chiếm | Recovery theo mức rủi ro và assurance cần thiết |
| Thay email mới rồi gửi link reset ngay về email đó | Đường chiếm kênh và takeover | Reauth/step-up cho thay kênh, xem lịch sử thay đổi |
| Support tự sửa mật khẩu trong DB | Không có proofing, audit, salt/algorithm đúng | Công cụ phục hồi có phân quyền, phê duyệt và transaction |
| Gửi password tạm qua email/chat | Password rõ bị sao chép và lưu lại | Token một lần để người dùng tự đặt password mới |
| Lưu raw recovery token trong DB hoặc log | Ai đọc được dữ liệu có thể replay | Chỉ lưu digest/HMAC, TTL, không log token rõ |
| Đánh dấu token “đã dùng” sau UPDATE riêng biệt | Hai request song song đều có thể dùng | Atomic consume + credential update |
| Tạo token dựa trên timestamp/email | Token có thể dự đoán | CSPRNG và đủ entropy |
| Chỉ có một mã SMS ngắn, không giới hạn thử | Brute force online | Rate limiting và số lần thử hữu hạn |
| Proofing xong cấp thẳng session admin | Bỏ qua authenticator binding và step-up | Phiên giao dịch recovery tối thiểu, thiết lập MFA phù hợp |
| Lưu vô hạn ảnh ID/video proofing | Rủi ro dữ liệu cá nhân và truy cập nội bộ | Minimization, retention, phân quyền và audit |
| Không có đường khôi phục cho account bí danh | Không thể đối chiếu giấy tờ khi mất toàn bộ yếu tố | Cấp recovery code/passkey dự phòng từ đầu; chính sách không thể phục hồi rõ ràng |
| Bỏ qua lỗi service proofing bằng “manual override” | Đường bypass hệ thống | Quy trình ngoại lệ có kiểm toán và phê duyệt độc lập |

## 15. Tình huống áp dụng

### Tình huống A — Tài khoản dùng bí danh, mất email và MFA

Người dùng khẳng định tài khoản diễn đàn thuộc về mình, sẵn sàng gửi ảnh căn cước. Nhưng hệ thống chưa từng thu thập danh tính thật và không có liên kết tin cậy giữa tên giấy tờ với account.

**Phân tích:** giấy tờ không tự chứng minh quyền account. Hãy tìm recovery code/yếu tố dự phòng đã cấp trước; nếu không có đủ bằng chứng, có thể phải từ chối khôi phục theo policy. Thiết kế tương lai nên phát recovery codes ngay từ khi đăng ký MFA.

### Tình huống B — Tài khoản có giấy tờ xác minh, nhưng ảnh ID bị lộ

Người liên hệ gửi ảnh giấy tờ đúng tên và ngày sinh mà dịch vụ lưu; yêu cầu chuyển email và tắt MFA ngay.

**Phân tích:** ảnh có thể bị đánh cắp. Cần validation, kiểm tra liên kết account, xác thực người trình bày và đánh giá rủi ro thay kênh; không cho một ảnh đơn lẻ bypass MFA.

### Tình huống C — Mất SIM, email vẫn còn

Người dùng còn kiểm soát email nhưng mất thiết bị nhận SMS OTP. Một kẻ tấn công có thể khai thác SIM swap để nhận SMS tương tự.

**Phân tích:** đánh giá mức bảo đảm của email đã được liên kết, recovery code hoặc yếu tố dự phòng khác. Không coi chỉ việc nhận SMS trên số cũ là đủ khi chính số này đang nằm trong sự cố.

### Tình huống D — Support bị gây áp lực bởi “người nổi tiếng”

Người gọi nói tài khoản đang bị tấn công và yêu cầu bỏ qua tất cả xác minh vì cần lấy lại trong vài phút.

**Phân tích:** tính khẩn cấp không chứng minh danh tính. Support phải tạo case, kiểm tra bằng chứng theo quy trình, cấp phê duyệt phù hợp và không tự ghi đè credential.

### Tình huống E — Token reset bị click hai lần

Link reset mở trên hai tab. Cả hai đều gửi mật khẩu mới khác nhau gần như đồng thời.

**Phân tích:** chỉ một giao dịch được tiêu thụ token và cập nhật verifier. Tab còn lại nhận trạng thái token đã dùng hoặc không còn hợp lệ; không cho last-writer-wins.

### Tình huống F — Email đã đổi ngay trước yêu cầu reset

Một session đáng ngờ đổi email khôi phục từ A sang B, vài giây sau bắt đầu reset password qua B.

**Phân tích:** thời điểm và mức bảo đảm của lần đổi email là tín hiệu rủi ro. Có thể yêu cầu step-up, kiểm tra thêm hoặc giữ quyền thay kênh trong giới hạn có kiểm soát; thông báo tới kênh cũ khi an toàn và phù hợp.

### Tình huống G — Account admin không còn yếu tố đăng nhập

Người quản trị mất security key và password manager; chỉ còn khả năng nhắn tin với một đồng nghiệp.

**Phân tích:** mối quan hệ đồng nghiệp không phải quyền reset admin tự động. Cần phương án khôi phục đặc biệt cho tài khoản đặc quyền, có nhiều bên phê duyệt/bằng chứng độc lập theo policy, log và kiểm soát quyền sau phục hồi.

### Tình huống H — Kẻ tấn công có bản sao password DB

Đối tượng lấy được hash/salt của hàng nghìn tài khoản và thử đoán ngoại tuyến. Họ cũng yêu cầu gửi email reset hàng loạt.

**Phân tích:** Argon2id/scrypt/bcrypt/PBKDF2 phù hợp làm phép dò đoán offline tốn chi phí; rate limiting giúp chặn spam/reset online. Hai lớp **không thay thế nhau**, và recovery token không được lưu rõ trong cùng DB.

### Tình huống I — Dịch vụ eKYC tạm ngưng

Hệ thống cần kiểm tra danh tính bổ sung nhưng nhà cung cấp ngừng hoạt động. Support muốn bỏ bước đó cho mọi account.

**Phân tích:** không fail-open đối với thao tác có rủi ro cao. Áp dụng đường dự phòng đã được phê duyệt nếu có; nếu không đủ bảo đảm, hoãn thay đổi và thông báo rõ quy trình hỗ trợ.

## 16. Bảng kiểm thiết kế và kiểm thử

| Câu hỏi | Tiêu chí hoàn tất |
| --- | --- |
| Có tách proofing, authentication và account recovery không? | Luồng và quyền của mỗi hoạt động được định nghĩa riêng |
| Có chứng minh liên kết giữa danh tính và tài khoản không? | Không suy quyền account chỉ từ tên/giấy tờ |
| Có chọn mức bảo đảm theo rủi ro không? | Account thông thường và account đặc quyền có quy trình khác khi cần |
| Có recovery code/yếu tố dự phòng không? | Giảm phụ thuộc vào helpdesk, KBA và SMS |
| Có chống dùng KBA làm căn cứ duy nhất? | Câu hỏi cá nhân không tự đủ quyền reset |
| Có xử lý mất email + mất MFA không? | Luồng escalation có thể kết luận đủ/không đủ chứng cứ |
| Có kiểm tra thay đổi kênh recovery gần đây không? | Không để đổi email rồi reset ngay thiếu step-up |
| Có bảo vệ token recovery không? | CSPRNG, TTL, purpose, digest/HMAC, không log, one-time |
| Có dùng transaction nguyên tử khi tiêu thụ token không? | Không replay hoặc hai reset thành công cùng token |
| Có giới hạn online guessing và request reset không? | Source/account/global rate limiting, OTP short code limit |
| Có chống enumeration không? | Phản hồi yêu cầu reset không công bố account tồn tại |
| Có phân quyền và audit helpdesk không? | Không cho nhân viên tự tắt MFA không có chứng cứ |
| Có bảo vệ dữ liệu proofing và giới hạn lưu trữ không? | Không đưa ảnh ID vào password DB/log, có retention |
| Có hash password mới trước khi lưu không? | Verifier mới với salt ngẫu nhiên và cost hiện hành |
| Có thu hồi session/token và quản lý MFA sau recovery không? | Không chỉ thay password rồi bỏ phiên cũ hoạt động |
| Có xử lý account không gắn danh tính thật không? | Không mặc định yêu cầu giấy tờ không thể đối chiếu |
| Có cơ chế xử lý khi proofing thất bại không? | Không fail-open, có hỗ trợ/khiếu nại theo policy |

### Bộ kiểm thử gợi ý

```text
01. Token hợp lệ đúng account/purpose, chưa hết hạn -> đủ điều kiện reset
02. Token hết hạn                              -> bị từ chối
03. Token đã dùng                              -> bị từ chối
04. Hai request dùng một token đồng thời       -> chỉ một giao dịch commit
05. Token xác minh email dùng để reset          -> bị từ chối
06. Mã OTP ngắn bị thử nhiều lần               -> rate limit và giới hạn thử
07. Account không tồn tại trong reset request   -> phản hồi công khai chung
08. Email khôi phục vừa bị thay                -> step-up/risk policy
09. Bằng chứng ID không có liên kết account     -> không cấp quyền recovery
10. Passkey/recovery code dự phòng hợp lệ       -> áp dụng chính sách thay authenticator
11. KBA trả lời đúng nhưng thiếu bằng chứng    -> không tự động tắt MFA
12. Support request đặc quyền                  -> kiểm tra quyền và phê duyệt độc lập
13. Dịch vụ proofing/KMS lỗi                   -> không bỏ kiểm tra để tiếp tục
14. Password mới                              -> hash và salt mới trước DB commit
15. Session cũ sau recovery                    -> xử lý thu hồi theo policy
16. Log/analytics/referrer                     -> không chứa token, password, verifier
17. Identity evidence hết hạn hoặc không rõ    -> từ chối hoặc escalation phù hợp
18. User mất toàn bộ factor, account bí danh    -> recovery outcome theo policy minh bạch
```

## 17. Ghi nhớ

- **Identity proofing, authentication và account recovery khác nhau.** Chứng minh danh tính không tự động chứng minh người đó có quyền với một tài khoản cụ thể; phải có bằng chứng liên kết.
- **Recovery là phần của bề mặt tấn công xác thực.** Nếu helpdesk, email reset hoặc tắt MFA yếu hơn đăng nhập, đối tượng tấn công có thể đi vòng qua password hashing và MFA.
- **Không mặc định giấy tờ, KBA, email hoặc SMS là bằng chứng đủ cho mọi account.** Chọn phương thức theo rủi ro, bằng chứng đã liên kết và mức assurance cần đạt.
- **Chuẩn bị recovery từ trước:** passkey/security key dự phòng, recovery code đủ entropy, kênh liên hệ đã xác minh và quy trình hỗ trợ minh bạch.
- **Bảo vệ token phục hồi** bằng ngẫu nhiên mật mã, thời hạn, một lần dùng, ràng buộc account/mục đích, giới hạn online và giao dịch nguyên tử. Token entropy cao khác mật khẩu do con người chọn.
- **Proofing không thay thế password hashing.** Sau recovery, mật khẩu mới phải được hash bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp, salt mới và tham số được đánh giá; không lưu plaintext.
- **Giảm thiểu dữ liệu và bảo vệ phiên sau khi phục hồi:** giới hạn thu thập giấy tờ/ảnh, audit quyền hỗ trợ, thu hồi session/token rủi ro và thiết lập lại MFA theo chính sách.

### Tài liệu tham khảo

- [NIST SP 800-63A-4 — Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): identity resolution, evidence validation, identity verification và mức bảo đảm identity proofing.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator binding, recovery, mức bảo đảm xác thực và vòng đời tài khoản.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token reset, thời hạn, sử dụng một lần, chống enumeration và rate limiting.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): xử lý yếu tố MFA bị mất, backup/recovery codes, thay yếu tố và social engineering.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, bảo vệ thao tác nhạy cảm và quản lý rủi ro đăng nhập.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing, salt, cost và nâng cấp verifier sau reset.
