# Không tiết lộ trạng thái tài khoản trong luồng đặt lại mật khẩu

## 1. Vì sao trang “Quên mật khẩu?” có thể làm lộ tài khoản?

Khi người dùng quên mật khẩu, ứng dụng thường yêu cầu nhập email hoặc tên đăng nhập để gửi hướng dẫn đặt lại. Một thiết kế tưởng như thân thiện có thể trả:

~~~text
Email chưa đăng ký: "Không tìm thấy tài khoản."
Email đã đăng ký: "Đã gửi liên kết đặt lại mật khẩu."
~~~

Hai thông điệp này vô tình cho phép người bất kỳ **kiểm tra một địa chỉ có tài khoản hay không**. Đây là *account enumeration* — suy ra sự tồn tại hoặc trạng thái tài khoản từ phản hồi của ứng dụng.

Rò rỉ có thể ảnh hưởng đến quyền riêng tư: việc một địa chỉ xuất hiện trên một dịch vụ có thể là thông tin nhạy cảm. Danh sách tài khoản thực còn giúp kẻ tấn công tập trung hành vi dò mật khẩu, nhồi thông tin đăng nhập bị lộ (*credential stuffing*), lừa đảo hoặc gửi thư quấy rối.

**Mục tiêu của bài:** Thiết kế luồng yêu cầu đặt lại mật khẩu sao cho người quan sát **không dễ phân biệt** email tồn tại, không tồn tại, chưa xác minh, bị khóa hoặc không đủ điều kiện chỉ từ endpoint công khai. Đồng thời vẫn cho phép **chủ tài khoản hợp lệ** hoàn tất việc đặt mật khẩu mới.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, biện pháp này bổ sung cho lưu mật khẩu bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2**, salt riêng và tham số work factor phù hợp. Password hashing chống dò đoán ngoại tuyến khi dữ liệu hash bị lộ; **chống account enumeration** bảo vệ thông tin trên giao diện xác thực trực tuyến. Hai lớp có mục tiêu khác nhau.

> **Quy tắc quan trọng:** Đối với yêu cầu reset **chưa chứng minh quyền kiểm soát tài khoản**, phản hồi công khai không nên xác nhận tài khoản có tồn tại hoặc đang ở trạng thái nào. Gửi được email cũng **không phải bằng chứng** người yêu cầu có quyền đặt lại mật khẩu.

## 2. Phân biệt các trạng thái không nên công bố cho người lạ

Một hệ thống quản lý tài khoản có thể có nhiều trạng thái:

| Trạng thái nội bộ | Hành vi nghiệp vụ có thể cần | Thông tin **không nên lộ** ở form reset công khai |
| --- | --- | --- |
| **Không có bản ghi** | Không phát hành token; có thể ghi nhận request ở mức tổng hợp | “Email này chưa tồn tại” |
| **Đang hoạt động** | Nếu đủ điều kiện, phát hành challenge reset và gửi thư | “Email có tài khoản”, “Đã gửi thư chắc chắn thành công” |
| **Chờ xác minh email** | Theo chính sách, có thể hướng tới quy trình xác minh email riêng | “Địa chỉ này đã đăng ký nhưng chưa verified” |
| **Bị khóa/tạm ngưng** | Giữ hạn chế, có thể yêu cầu hỗ trợ hoặc kiểm tra bổ sung | “Tài khoản đang bị khóa” |
| **Bắt buộc reset** | Cho phép khôi phục qua luồng được phê duyệt | “Tài khoản này đã bị xâm nhập” |
| **Đăng nhập bằng SSO, không có mật khẩu nội bộ** | Có thể hướng dẫn chung về đăng nhập bằng nhà cung cấp danh tính | “Email này dùng SSO” khi chưa được xác minh |
| **Tài khoản đã bị xóa/ẩn** | Thực thi chính sách dữ liệu và khôi phục | Tiết lộ sự tồn tại trong lịch sử |

Không có nghĩa ứng dụng phải **giấu trạng thái với chính chủ tài khoản sau khi xác minh quyền truy cập**. Ví dụ, trong một phiên đã xác thực và được phép, giao diện có thể cho biết email chưa xác minh hoặc tài khoản cần hỗ trợ. Ranh giới ở đây là **trước khi người yêu cầu chứng minh quyền truy cập hợp lệ**.

Các thông điệp nội bộ vẫn có thể phân biệt lý do để vận hành và điều tra, nhưng phải được **giới hạn quyền xem, loại bỏ dữ liệu bí mật** và không sao chép thẳng ra response.

## 3. Rò rỉ không chỉ đến từ câu thông báo

Hai response có cùng văn bản **chưa chắc không tiết lộ tài khoản**. Kẻ quan sát có thể thấy những khác biệt:

| Kênh quan sát | Ví dụ lỗi | Tại sao có thể lộ? |
| --- | --- | --- |
| **HTTP status** | Email có: 200; email không có: 404 | Status cho phép phân loại trực tiếp |
| **Response body** | Một nhánh có `{"sent":true}`, nhánh kia `{"found":false}` | JSON tiết lộ thông tin dù UI cùng thông điệp |
| **Độ dài phản hồi** | Lỗi account locked thêm đoạn giải thích dài | Có thể phân biệt theo kích thước |
| **Header/cookie** | Một nhánh có `Set-Cookie` hoặc header riêng | Quan sát được qua client hoặc proxy |
| **Redirect** | Tài khoản thật chuyển sang trang khác | Đường đi tiết lộ trạng thái |
| **Timing** | Không có account trả nhanh, có account gửi email đồng bộ rồi mới trả | Thời gian phản hồi có khác biệt hệ thống |
| **Rate limit** | Chỉ email tồn tại mới nhận 429 sau vài lần yêu cầu | Giới hạn có thể trở thành tín hiệu enumeration |
| **Endpoint gửi lại** | Chỉ tài khoản thật mới có nút hoặc response khác | Có một đường phụ tiết lộ thông tin |
| **CAPTCHA/risk challenge** | Áp dụng hoàn toàn theo trạng thái tồn tại | Sự xuất hiện của thử thách có thể làm lộ |
| **Thông báo lỗi kỹ thuật** | “Không có user_id”, “SSO-only account” | Thông tin nội bộ bị lộ |

Không cần cố làm **mọi response có số byte hoàn toàn bằng nhau** nếu không có mô hình đe dọa tương ứng, nhưng nên thống nhất một **hợp đồng phản hồi công khai** cho các kết quả nhạy cảm và thử nghiệm cả kênh bên ngoài văn bản.

### Ví dụ phản hồi công khai thích hợp

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{"message":"Nếu thông tin phù hợp, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu."}
~~~

**202 Accepted** ở đây nghĩa là ứng dụng **đã tiếp nhận yêu cầu xử lý theo chính sách**, **không** khẳng định email có tồn tại, thư đã được gửi hoặc sẽ được phát thành công. Có thể dùng một status HTTP khác nhất quán nếu kiến trúc yêu cầu; điều quan trọng là không phụ thuộc vào sự tồn tại/trạng thái tài khoản.

Với lỗi **định dạng đầu vào** (ví dụ JSON hỏng, email quá dài, thiếu trường bắt buộc), ứng dụng có thể trả 400 chung. Đây là khác biệt theo cú pháp request do người gửi tự kiểm soát, không phải bằng chứng tài khoản có tồn tại. Cần tránh để validation dựa trên **trạng thái database** rò ra thành lỗi “không hợp lệ”.

## 4. Luồng yêu cầu reset an toàn

Quy trình thường gồm **hai giai đoạn tách biệt**:

1. **Yêu cầu gửi hướng dẫn**: chưa có bằng chứng người yêu cầu kiểm soát tài khoản; phải tránh tiết lộ thông tin.
2. **Hoàn tất đặt lại**: người dùng đưa ra một **reset token** hợp lệ, có hạn, chưa dùng và gắn với đúng đối tượng; lúc này server mới có thể thay đổi credential.

~~~mermaid
flowchart TD
    A["POST /forgot-password: email hoặc định danh"] --> B["Kiểm tra cú pháp, kích thước và giới hạn tốc độ"]
    B --> C["Chuẩn hóa định danh theo chính sách và tra cứu an toàn"]
    C --> D{"Có tài khoản đủ điều kiện?"}
    D -->|"Có"| E["Tạo token CSPRNG + lưu digest/TTL + gửi mail qua kênh kiểm soát"]
    D -->|"Không"| F["Không phát token, không gửi email tới địa chỉ đó"]
    E --> G["Cùng phản hồi công khai trung tính"]
    F --> G
    G --> H["Người có email nhận link reset nếu đủ điều kiện"]
    H --> I["GET trang xem trước; POST xác nhận reset với token"]
    I --> J["Kiểm tra purpose/account/TTL/used/version"]
    J --> K["Hash mật khẩu mới bằng password KDF"]
    K --> L["Cập nhật nguyên tử, tiêu thụ token và thu hồi phiên"]
~~~

**Lưu ý timing:** Sơ đồ chỉ mô tả nghiệp vụ, không bảo đảm hai nhánh có cùng thời gian chạy. Trong hệ thống thực, không nên để việc **gửi email qua SMTP trực tiếp trong request** khiến nhánh tài khoản có tồn tại chậm hơn rõ rệt. Có thể tách công việc qua hàng đợi có giới hạn, nhưng cần đo đạc và tránh giả định rằng việc dùng hàng đợi tự động loại bỏ mọi timing leak.

### Hợp đồng cho trang “Quên mật khẩu?”

Ví dụ giao diện:

> Nếu địa chỉ này có thể sử dụng để khôi phục tài khoản, bạn sẽ nhận được email hướng dẫn. Vui lòng kiểm tra cả thư mục spam. Không thấy thư? Bạn có thể thử lại sau hoặc liên hệ bộ phận hỗ trợ qua kênh chính thức.

Thông điệp như vậy có chủ ý **không xác nhận** email được đăng ký, loại tài khoản, trạng thái bị khóa hoặc khả năng thư đến đích. Đừng hiển thị mã request nội bộ có thể suy ra user ID hay email status.

## 5. Phân biệt password-reset token với password hash

Đây là điểm dễ nhầm lẫn về kỹ thuật mật mã:

| Thuộc tính | Mật khẩu của người dùng | Reset token |
| --- | --- | --- |
| Cách sinh | Do người dùng/password manager chọn | Do server sinh bằng **CSPRNG** |
| Entropy | Có thể thấp, thường phân bố không đều | Nên cao, không thể đoán thực tế |
| Mục đích | Xác minh đăng nhập lâu dài | Cho phép **một thao tác khôi phục cụ thể** |
| Cách lưu | **Argon2id/bcrypt/scrypt/PBKDF2** với salt và cost | Thường lưu **digest của token ngẫu nhiên** cùng metadata |
| Thời hạn | Đến khi đổi/thu hồi | Hạn dùng ngắn, dùng một lần |
| Đăng nhập bằng giá trị đó? | Có, trong luồng xác thực mật khẩu hợp lệ | **Không**; token reset không phải session |

Một token kiểu `secrets.token_urlsafe(32)` được tạo từ **32 byte ngẫu nhiên = 256 bit entropy**, thường có 43 ký tự URL-safe. Vì không có tập từ điển mật khẩu thông dụng để thử, **SHA-256(token)** có thể dùng làm digest lưu trữ của token entropy cao. Ngược lại, **SHA256(password)** của mật khẩu con người quá nhanh cho mục tiêu lưu password verifier.

Đừng dùng email, user ID, timestamp hoặc một mã sáu chữ số dễ đoán làm **toàn bộ token reset**. Với mã ngắn (OTP), cần giới hạn lần thử chặt, ràng buộc challenge, TTL và cơ chế bảo vệ bổ sung; một lần SHA-256 không làm không gian mã trở nên khó đoán.

**Không tái sử dụng token** từ luồng xác minh email, đăng nhập, invitation, reset MFA hoặc reset password cho nhau. Mỗi token cần một **purpose** tường minh, người nhận/phạm vi và điều kiện tiêu thụ riêng.

## 6. Token reset cần được ràng buộc và bảo vệ như thế nào?

Một bản ghi challenge khôi phục có thể có:

~~~text
challenge_id / selector
account_id
purpose = "password-reset"
token_digest
issued_at
expires_at
consumed_at
credential_version
delivery_address_version (nếu dùng)
~~~

Đặc tính bắt buộc và những quyết định cần thống nhất:

1. **Không thể đoán:** sinh token bằng CSPRNG với entropy cao; không dùng PRNG thông thường.
2. **Chỉ cho một mục đích:** token đặt lại mật khẩu không đồng thời dùng được để xác minh email hoặc đăng nhập.
3. **Ràng buộc đúng tài khoản:** selector/challenge chỉ tới tài khoản đích; không tin user ID do client đưa vào để đổi sang tài khoản khác.
4. **Hạn dùng do server kiểm tra:** chọn TTL ngắn phù hợp trải nghiệm và mức rủi ro; không tin đồng hồ từ client.
5. **Dùng một lần:** tiêu thụ token bằng thao tác nguyên tử, không chỉ kiểm tra `used=false` rồi ghi sau.
6. **Có thể thu hồi:** gửi lại, đổi email, khóa tài khoản, đặt lại thành công hoặc nghi ngờ token bị lộ phải có chính sách làm token cũ hết hiệu lực.
7. **Không lộ bí mật trong database và log:** lưu digest hoặc verifier được bảo vệ, không log raw token và không đưa token vào analytics.
8. **Không quá tải:** giới hạn số challenge còn hiệu lực, số lần thử, số thư gửi và cơ chế retry.

### Vì sao có thể dùng selector và verifier tách biệt?

Một thiết kế thường dùng token hai phần:

~~~text
<selector-ngẫu-nhiên>.<verifier-ngẫu-nhiên>
~~~

Server tra cứu theo **selector** (không dùng để cấp quyền), rồi dùng hàm so sánh an toàn với digest của **verifier bí mật**. Tách như vậy giúp tránh việc dùng nguyên digest bí mật làm khóa tìm kiếm và dễ kiểm tra mục đích, TTL, trạng thái sau khi tra cứu.

Với token entropy cao, tra cứu theo digest qua DB index cũng có thể là thiết kế hợp lệ. Điều quan trọng là không lưu token plaintext vô thời hạn và không thực hiện phép so sánh chuỗi tự viết phụ thuộc vị trí byte đầu tiên khác nhau.

## 7. Không để email hoặc link khôi phục làm lộ thông tin

Trong luồng đặt lại, người yêu cầu reset **không nhất thiết là chủ hộp thư**. Họ có thể liên tục gửi yêu cầu cho email của người khác. Nếu có tài khoản và chính sách cho phép, thư được gửi **đến hộp thư đã xác minh của tài khoản**, không trả reset token về client.

**Không** gửi token hoặc liên kết reset trong response HTTP, log, thông báo lỗi hoặc nội dung hiển thị cho người chưa chứng minh quyền truy cập.

Email thường nên:

- Có tiêu đề trung tính: “Hướng dẫn đặt lại mật khẩu” hoặc “Có yêu cầu đặt lại mật khẩu”.
- Nêu rõ chỉ thực hiện nếu người nhận **chủ động yêu cầu**, có hướng dẫn bỏ qua nếu không phải họ.
- Chứa liên kết tới **đúng HTTPS domain** của ứng dụng; tránh open redirect tới URL do người gửi yêu cầu cung cấp.
- Có thời hạn và hướng dẫn kênh hỗ trợ chính thức.
- Không chứa mật khẩu gốc, password hash, session token hay thông tin nhạy cảm khác.
- Không hứa rằng “tài khoản đã bị đổi mật khẩu” khi chỉ mới có **yêu cầu gửi link**.

### Vì sao GET không nên thay mật khẩu hoặc tiêu thụ token ngay?

Một số dịch vụ email tự động **mở link để quét bảo mật**. Nếu chỉ cần HTTP GET là token được tiêu thụ hoặc tài khoản bị thay đổi, người dùng có thể mất cơ hội sử dụng link dù chưa hành động.

Luồng thích hợp có thể là:

1. **GET** link: mở trang đặt mật khẩu mới, không thay credential và không tiêu thụ token.
2. **POST** có chủ đích: gửi token và mật khẩu mới qua HTTPS để server xác minh và hoàn tất.

POST còn phải có biện pháp chống CSRF phù hợp với cách ứng dụng sử dụng cookie; reset token là một dạng bí mật cho thao tác này, nhưng không thay việc phân tích cross-site request, session fixation hoặc các nhánh sử dụng ambient credentials.

### Giảm lộ token qua URL

Nếu link có token trong query string, dữ liệu có thể xuất hiện trong access log, browser history, analytics, referrer và công cụ theo dõi. Cân nhắc:

- `Referrer-Policy: no-referrer` trên trang reset; `Cache-Control: no-store`.
- Không tải script/tracker/ảnh của bên thứ ba trên trang mang token; có CSP phù hợp.
- Ẩn/redact token khỏi access log, APM, trace và crash report.
- Không redirect tới URL ngoài có thể nhận token trong query hoặc referrer.
- Không nhúng token vào các trang lỗi, phản hồi hỗ trợ hay email theo dõi.
- Có thể dùng trang trung gian để chuyển token từ URL sang một trạng thái ngắn hạn được bảo vệ, nhưng phải bảo đảm bản thân bước chuyển không làm lộ token hoặc bị CSRF.

## 8. Timing side-channel khi endpoint reset tra cứu tài khoản

Một phản hồi bằng chữ giống nhau **không đủ** nếu hai nhánh có chi phí khác biệt:

~~~text
Trường hợp không có account:
    Tra cứu DB → trả kết quả chung

Trường hợp có account:
    Tra cứu DB → tạo token → ghi DB → gửi SMTP → trả kết quả chung
~~~

Nhánh thứ hai có thể chậm hơn đáng kể. TLS không che được **khoảng thời gian gửi và nhận response** khỏi chính người gửi request. Nhiễu mạng có thể làm việc đo khó hơn, nhưng chênh lệch có tính hệ thống vẫn cần được đánh giá trong mô hình đe dọa.

### Cách giảm khác biệt hợp lý

- Tránh gọi **SMTP đồng bộ** trên đường request công khai.
- Tối ưu để hai nhánh có cùng đường tiếp nhận/kiểm tra ban đầu và cùng response schema.
- Nếu dùng hàng đợi, quản lý giới hạn tài nguyên và đánh giá khác biệt phát sinh từ việc tạo/chèn job, DB index, cache hoặc trạng thái mailer.
- Đo **p50/p95/p99** của từng nhóm request thử bằng dữ liệu giả và công cụ được phép, cùng instrumentation phía server.
- Không ghi raw email/token/password vào hệ thống đo hiệu năng.
- Khi cần biện pháp cân bằng thời gian ở tầng ứng dụng, thiết kế và đánh giá cẩn thận; không coi `sleep(random_delay)` là giải pháp đủ.

**Không nhất thiết phải chạy Argon2id dummy** trong endpoint **yêu cầu gửi reset**. Endpoint này **không xác minh mật khẩu**, nên tạo KDF giả hàng loạt có thể gây tải CPU/RAM và mở thêm bề mặt DoS. Dummy password hash có thể hữu ích cho **đăng nhập** khi cần giảm khác biệt giữa account tồn tại/không tồn tại, nhưng không tự động là lựa chọn đúng cho **forgot-password**.

### Số đo minh họa, không phải benchmark thực

| Nhóm yêu cầu giả định | p50 | p95 | Nhận xét |
| --- | ---: | ---: | --- |
| Định danh không tồn tại, trả ngay | 30 ms | 72 ms | Có thể có đường xử lý ngắn hơn |
| Định danh tồn tại, gửi SMTP đồng bộ | 240 ms | 430 ms | Thời gian gửi mail có thể tạo tín hiệu rõ |
| Cả hai trả cùng response qua luồng đã tối ưu | 42 ms | 95 ms | Vẫn phải kiểm tra thống kê và side-channel khác |

Các con số chỉ là **giả định để học cách phân tích**, không chứng minh một triển khai an toàn. Cần xét loại thông tin bị lộ, khả năng lấy mẫu, tải và các nguồn nhiễu.

## 9. Rate limiting: vừa chống lạm dụng vừa tránh lộ trạng thái

Endpoint reset thường bị khai thác để:

- **Dò email có tài khoản**.
- **Gửi mail quấy rối** (*reset bombing*) tới người khác.
- **Làm cạn tài nguyên** DB, hàng đợi, hạ tầng email hoặc KDF ở bước đặt mật khẩu.
- **Phá quy trình khôi phục**, nếu mỗi request mới tự động hủy link cũ của chủ tài khoản.

Một chính sách chống lạm dụng có thể phối hợp:

| Tín hiệu/giới hạn | Mục đích | Nguy cơ cần tránh |
| --- | --- | --- |
| IP, network, device, phiên khách | Giảm bot hoặc burst | Có thể ảnh hưởng người dùng chung NAT/VPN |
| Định danh đã chuẩn hóa | Hạn chế spam đến một mailbox | Không biến kết quả vượt ngưỡng thành tín hiệu “account có tồn tại” |
| Hạn mức theo hệ thống / nhà cung cấp email | Bảo vệ quota gửi mail, queue và tài nguyên | Không vô tình bỏ qua kiểm soát khi chuyển node |
| Cooldown gửi lại | Giảm reset bombing và hủy token liên tiếp | Không khóa tài khoản vô thời hạn chỉ vì attacker gửi request |
| Thử token sai | Chặn brute-force mã/challenge | Không công bố account state qua mã lỗi |
| CAPTCHA hoặc challenge rủi ro | Giảm một số loại tự động hóa | Không thay thế rate limit và bảo vệ token |

**Cẩn thận với 429:** Nếu một email tồn tại sau ba yêu cầu mới nhận 429, còn email không tồn tại vẫn nhận 202, attacker có thể suy ra sự tồn tại qua **rate-limit behavior**. Thiết kế giới hạn và phản hồi phải dựa vào **dữ liệu quan sát được trước khi xác nhận trạng thái account**, hoặc bảo đảm không tạo ra khác biệt nhạy cảm trên đường công khai. Hệ thống có thể vẫn ghi và thực thi hạn mức nội bộ theo định danh.

Một reset request **không nên tự đăng xuất hoặc khóa người dùng**, vì người khác có thể gửi request bằng email của họ. Chỉ sau khi **reset token hợp lệ được dùng để đặt mật khẩu mới** mới thực thi chính sách đổi credential và thu hồi session.

## 10. Đồng bộ database và hàng đợi email

Một hệ thống lớn thường gửi email bằng worker bất đồng bộ. Điều này giảm thời gian chờ SMTP trong request, nhưng tạo thêm bài toán nhất quán:

~~~mermaid
sequenceDiagram
    actor U as Người yêu cầu
    participant A as Forgot-password API
    participant D as Database
    participant Q as Mail queue/worker
    U->>A: POST định danh
    A->>A: Kiểm tra cú pháp và hạn mức
    A->>D: Tra cứu định danh và điều kiện nội bộ
    alt Account đủ điều kiện
        A->>D: Lưu digest token + expiry + version
        A->>Q: Công việc gửi mail được bảo vệ
    else Account không đủ điều kiện / không có
        A->>A: Không tạo reset token cho account này
    end
    A-->>U: Cùng phản hồi công khai trung tính
    Q-->>U: Email gửi tới hộp thư thực nếu đủ điều kiện
~~~

Đây là **luồng nghiệp vụ**, không phải cam kết rằng hai nhánh có cùng độ trễ. Khi sử dụng queue, cần lưu ý:

1. **Không để token raw trong log/trace** của API, job hoặc mailer.
2. Token raw cần tồn tại tạm thời để tạo link trong email. Nếu lưu trong job/outbox, phải **bảo vệ payload, mã hóa khi cần, hạn chế quyền truy cập và TTL**, đồng thời chỉ giữ digest để xác minh tại database.
3. Xử lý retry có giới hạn; tránh gửi nhiều email cùng token quá lâu hoặc tạo nhiều token hiệu lực ngoài ý muốn.
4. Có **transactional outbox** hoặc cơ chế đáng tin cậy tương đương để tránh DB đã ghi token nhưng công việc gửi bị mất. Outbox chứa bí mật phải được bảo vệ như dữ liệu credential nhạy cảm.
5. Với account không tồn tại, **không gửi email reset** chỉ để làm hai nhánh giống nhau; nó có thể tạo spam, lừa đảo hoặc tác dụng phụ không mong muốn.
6. Hệ thống cần quyết định cách đáp ứng khi nhà cung cấp mail lỗi: response chung không thể hứa “đã gửi thành công”; metric nội bộ và retry phải phản ánh sự cố.

Nếu áp dụng cơ chế job giả (*no-op*) để cân bằng thời gian, hãy đánh giá khả năng bị bot đẩy lượng lớn job vô ích vào queue. Không hy sinh khả năng phục vụ chỉ để che một chênh lệch chưa được đo lường.

## 11. Ví dụ Python: forgot-password không phân biệt tài khoản qua response

Ví dụ sau mô phỏng một hệ thống trong **SQLite ở bộ nhớ**. Đoạn code:

- Dùng `argon2-cffi` để lưu mật khẩu bằng password KDF chuyên dụng.
- Sinh reset token gồm **selector công khai** và **verifier bí mật ngẫu nhiên**.
- Chỉ lưu **SHA-256 digest của verifier ngẫu nhiên**, không lưu token raw vào bảng credential.
- Trả **cùng thông điệp** khi địa chỉ có tài khoản đủ điều kiện hoặc không có tài khoản.
- Lưu token có thời hạn, ràng buộc mục đích và `credential_version`.
- Dùng transaction để đặt lại mật khẩu, tiêu thụ token một lần và thu hồi session.

**Giới hạn của demo:** Chưa có HTTP, SMTP thật, rate limiter, kiểm soát CSRF, chuẩn hóa email đầy đủ, transactional outbox, MFA, quản lý cache/JWT hoặc chính sách mật khẩu nâng cao. Dù response giống nhau, **code demo không được coi là đã kiểm chứng timing-safe qua mạng**.

~~~python
# Cài đặt: python -m pip install argon2-cffi
import hashlib
import hmac
import secrets
import sqlite3
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; chỉ minh họa, cần benchmark.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

db = sqlite3.connect(":memory:", isolation_level=None)
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")
db.executescript("""
CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    email_key TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    credential_version INTEGER NOT NULL DEFAULT 1,
    auth_version INTEGER NOT NULL DEFAULT 1,
    account_state TEXT NOT NULL DEFAULT 'ACTIVE'
);
CREATE TABLE reset_challenges (
    selector TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES accounts(id),
    purpose TEXT NOT NULL,
    verifier_digest BLOB NOT NULL,
    credential_version INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    consumed_at INTEGER
);
CREATE TABLE sessions (
    token_digest BLOB PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES accounts(id),
    auth_version INTEGER NOT NULL,
    revoked_at INTEGER
);
""")

GENERIC_REQUEST_RESPONSE = (
    "Nếu thông tin phù hợp, chúng tôi sẽ gửi "
    "hướng dẫn đặt lại mật khẩu."
)
MIN_PASSWORD_BYTES = 12  # Chỉ điều kiện demo, không phải chính sách chuẩn.

# Giả lập mailer nội bộ: KHÔNG được trả outbox hoặc raw token qua API.
_demo_mail_outbox = []


def start_password_reset(email_key: str, now: int) -> str:
    # Production: rate limit + validate/canonicalize email TRƯỚC lookup.
    # Giả định email_key là định danh canonical đã được kiểm chứng.
    account = db.execute(
        """SELECT id, credential_version
           FROM accounts
           WHERE email_key = ? AND account_state = 'ACTIVE'""",
        (email_key,),
    ).fetchone()

    if account is not None:
        selector = secrets.token_urlsafe(12)
        secret_part = secrets.token_urlsafe(32)
        secret_digest = hashlib.sha256(
            secret_part.encode("ascii")
        ).digest()

        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute(
                """INSERT INTO reset_challenges(
                    selector, user_id, purpose, verifier_digest,
                    credential_version, expires_at, consumed_at)
                   VALUES (?, ?, ?, ?, ?, ?, NULL)""",
                (
                    selector, account["id"], "password-reset",
                    secret_digest, account["credential_version"],
                    now + 20 * 60,
                ),
            )
            db.commit()
        except Exception:
            db.rollback()
            raise

        # Chỉ mailer nội bộ được nhận token; demo không gửi email thật.
        _demo_mail_outbox.append(
            (email_key, selector + "." + secret_part)
        )

    # CÙNG phản hồi ở cả hai nhánh. Không trả token hoặc "account_exists".
    return GENERIC_REQUEST_RESPONSE


def parse_reset_token(token: str):
    if not isinstance(token, str) or not token.isascii():
        return None
    selector, separator, secret_part = token.partition(".")
    if (
        separator != "."
        or len(selector) != 16  # token_urlsafe(12)
        or len(secret_part) != 43  # token_urlsafe(32)
    ):
        return None
    return selector, hashlib.sha256(
        secret_part.encode("ascii")
    ).digest()


def complete_password_reset(
    raw_token: str, new_password: str, now: int
) -> bool:
    # Production: giới hạn lần thử token, kiểm tra mật khẩu theo policy,
    # blocklist và kích thước input trước khi chạy KDF.
    parsed = parse_reset_token(raw_token)
    if parsed is None or len(new_password.encode("utf-8")) < MIN_PASSWORD_BYTES:
        return False
    selector, submitted_digest = parsed

    challenge = db.execute(
        """SELECT r.user_id, r.purpose, r.verifier_digest,
                  r.credential_version, r.expires_at, r.consumed_at,
                  a.credential_version AS account_credential_version,
                  a.account_state
           FROM reset_challenges AS r
           JOIN accounts AS a ON a.id = r.user_id
           WHERE r.selector = ?""",
        (selector,),
    ).fetchone()
    valid = (
        challenge is not None
        and challenge["purpose"] == "password-reset"
        and challenge["consumed_at"] is None
        and challenge["expires_at"] > now
        and challenge["account_state"] == "ACTIVE"
        and challenge["credential_version"]
            == challenge["account_credential_version"]
        and hmac.compare_digest(
            challenge["verifier_digest"], submitted_digest
        )
    )
    if not valid:
        return False

    # Tính KDF tốn CPU/RAM ở ngoài transaction để tránh giữ lock lâu.
    new_hash = hasher.hash(new_password)

    db.execute("BEGIN IMMEDIATE")
    try:
        # Kiểm tra LẠI mọi điều kiện bảo mật sau thời gian tính Argon2id.
        latest = db.execute(
            """SELECT r.user_id, r.purpose, r.verifier_digest,
                      r.credential_version, r.expires_at, r.consumed_at,
                      a.credential_version AS account_credential_version,
                      a.account_state
               FROM reset_challenges AS r
               JOIN accounts AS a ON a.id = r.user_id
               WHERE r.selector = ?""",
            (selector,),
        ).fetchone()

        still_valid = (
            latest is not None
            and latest["purpose"] == "password-reset"
            and latest["consumed_at"] is None
            and latest["expires_at"] > now
            and latest["account_state"] == "ACTIVE"
            and latest["credential_version"]
                == latest["account_credential_version"]
            and hmac.compare_digest(
                latest["verifier_digest"], submitted_digest
            )
        )
        if not still_valid:
            db.rollback()
            return False

        changed = db.execute(
            """UPDATE accounts
               SET password_hash = ?,
                   credential_version = credential_version + 1,
                   auth_version = auth_version + 1
               WHERE id = ?
                 AND credential_version = ?
                 AND account_state = 'ACTIVE'""",
            (new_hash, latest["user_id"], latest["credential_version"]),
        )
        if changed.rowcount != 1:
            db.rollback()
            return False

        consumed = db.execute(
            """UPDATE reset_challenges SET consumed_at = ?
               WHERE selector = ? AND consumed_at IS NULL
                 AND expires_at > ?""",
            (now, selector, now),
        )
        if consumed.rowcount != 1:
            db.rollback()
            return False

        # Các challenge khác của cùng account không còn hợp lệ.
        db.execute(
            """UPDATE reset_challenges SET consumed_at = ?
               WHERE user_id = ? AND consumed_at IS NULL""",
            (now, latest["user_id"]),
        )
        db.execute(
            """UPDATE sessions SET revoked_at = ?
               WHERE user_id = ? AND revoked_at IS NULL""",
            (now, latest["user_id"]),
        )
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


# Mô phỏng dữ liệu hợp lệ thuộc hệ thống kiểm thử.
now = int(time.time())
old_password = "old-passphrase-demo-only"
new_password = "new-passphrase-demo-only"
db.execute(
    """INSERT INTO accounts(id, email_key, password_hash)
       VALUES (1, ?, ?)""",
    ("learner@example.test", hasher.hash(old_password)),
)

result_existing = start_password_reset("learner@example.test", now)
result_missing = start_password_reset("unknown@example.test", now)
assert result_existing == result_missing == GENERIC_REQUEST_RESPONSE
assert len(_demo_mail_outbox) == 1  # Chỉ mailer nội bộ thấy thông tin.

email_for_demo, raw_token = _demo_mail_outbox.pop()
assert email_for_demo == "learner@example.test"
assert complete_password_reset(raw_token, new_password, now + 60)
assert not complete_password_reset(raw_token, new_password, now + 61)

stored_hash = db.execute(
    "SELECT password_hash FROM accounts WHERE id = 1"
).fetchone()["password_hash"]
assert hasher.verify(stored_hash, new_password)
try:
    assert not hasher.verify(stored_hash, old_password)
except VerificationError:
    pass  # Mật khẩu cũ đã không còn khớp.

db.close()
~~~

### Tại sao ví dụ không tự động “timing-safe” dù trả cùng thông điệp?

Nhánh có tài khoản đã tạo token, ghi DB và thêm công việc email; nhánh không có tài khoản thì không. Một endpoint HTTP thực phải **đánh giá đường thời gian, giới hạn tốc độ và mô hình hàng đợi** để giảm khả năng phân biệt. Ví dụ chỉ chứng minh **hợp đồng response** và cơ chế sử dụng token; không chứng minh an toàn side-channel trong Internet thực.

Trong hệ thống thực, nên dùng **transactional outbox được bảo vệ**, mailer và retry có kiểm soát, không giữ raw reset token trong danh sách toàn cục như demo. Cần bảo vệ dữ liệu mail job vì nó tạm chứa bí mật đủ quyền reset.

### Phân biệt lỗi xác thực token với lỗi kỹ thuật

Hàm `complete_password_reset()` trả `False` cho token không hợp lệ, hết hạn, đã dùng hoặc bản ghi không còn ở trạng thái cho phép. Giao diện có thể hiển thị **một thông điệp chung cho các trường hợp token không dùng được**, kèm đường yêu cầu link mới; không lộ user state.

Lỗi hạ tầng/DB hoặc KDF cần được **giám sát riêng**, không nên biến mọi exception thành “mật khẩu sai” rồi che mất sự cố vận hành. Không log token raw, password hoặc digest từ bảng như dữ liệu debug.

## 12. Vì sao reset thành công phải thu hồi session cũ?

Nếu người dùng đặt lại mật khẩu vì quên hoặc nghi ngờ bị chiếm tài khoản, attacker có thể đang có một **session cookie, access token hoặc refresh token** hợp lệ. Tạo Argon2id hash mới **không tự vô hiệu hóa** các token đã phát hành.

Do đó, sau khi người dùng dùng token reset hợp lệ:

1. Kiểm tra mật khẩu mới theo chính sách và hash bằng KDF hiện hành với **salt mới**.
2. Thay password hash và tăng `credential_version`/`auth_version` theo một thao tác nhất quán.
3. Tiêu thụ reset token; làm các token khôi phục cũ của tài khoản hết hiệu lực.
4. Thu hồi session server-side và refresh token/token family thuộc phạm vi chính sách.
5. Với JWT tự chứa, kiểm tra version/introspection/denylist hoặc công bố rõ cửa sổ hiệu lực còn lại đến `exp`; chỉ thay password hash không làm JWT cũ mất chữ ký.
6. Gửi **thông báo bảo mật** rằng mật khẩu đã được đặt lại, không chứa password/token; nếu người dùng không thực hiện, chỉ dẫn kênh xử lý sự cố.

**Không thu hồi session khi mới có yêu cầu reset** nếu người yêu cầu chưa chứng minh quyền kiểm soát. Người khác có thể liên tục nhập email của nạn nhân để buộc họ bị đăng xuất, gây **denial of service**.

Ví dụ ở phần 11 tăng `auth_version` và đánh dấu session đã thu hồi trong transaction. Nếu hệ thống có nhiều node/cache/JWT, phải kiểm chứng mọi API thực thi version/thu hồi đúng; code ví dụ không tự triển khai toàn bộ hệ thống đó.

## 13. Xử lý account state mà không vô tình mở khóa tài khoản

Một rủi ro khác: luồng reset mật khẩu vô tình biến tài khoản **SUSPENDED** thành **ACTIVE** chỉ vì token hợp lệ.

**Các quy tắc cần có:**

- Kiểm tra `account_state` và eligibility trước khi phát hành token và **kiểm tra lại khi tiêu thụ**.
- Không sửa trạng thái khóa tài khoản, trạng thái pháp lý, yêu cầu MFA hoặc kiểm tra gian lận chỉ vì mật khẩu được thay.
- Nếu có chính sách hỗ trợ tài khoản bị khóa, sử dụng **luồng khôi phục riêng** với các bước xác minh phù hợp, không trả trạng thái đó ở forgot-password công khai.
- Với tài khoản **SSO-only**, không tự tạo mật khẩu cục bộ qua reset nếu không có chính sách chuyển đổi danh tính rõ ràng.
- Nếu email thay đổi, cần ràng buộc token với **email version hoặc challenge version**; token gửi tới hộp thư cũ không nên vô tình dùng được sau khi địa chỉ được thay.
- Nếu tài khoản bị xóa hoặc khôi phục theo chính sách dữ liệu, tránh dùng challenge còn tồn tại để “tái sinh” account không được phép.

**Xác minh quyền kiểm soát hộp thư** không phải bằng chứng đủ để gỡ mọi hạn chế của tài khoản. Cần phân biệt **đặt mật khẩu mới**, **khôi phục quyền truy cập** và **mở khóa nghiệp vụ**.

## 14. Kiểm thử chống lộ trạng thái tài khoản

Một bộ test hiệu quả cần so sánh nhiều loại tài khoản **do đội kiểm thử kiểm soát**, không dùng email thật của người khác. Không chỉ kiểm tra UI; phải xem cả HTTP và tác dụng phụ phía server.

| Trường hợp thử | Kết quả mong đợi |
| --- | --- |
| Email tồn tại và đủ điều kiện | Response công khai chung; chỉ gửi link tới mailbox đích được phép |
| Email không tồn tại | **Cùng response/status/schema**; không phát token reset |
| Email đang chờ xác minh | Không công bố trạng thái từ endpoint công khai |
| Tài khoản bị khóa/vô hiệu hóa | Không công bố lý do; không tự mở khóa qua reset |
| Tài khoản SSO-only | Không tiết lộ SSO-only trước xác minh quyền truy cập |
| Email đã thay đổi | Token cũ bị thu hồi hoặc không còn khớp phiên bản email |
| Gửi lại nhiều lần | Giới hạn spam nhưng không tạo tín hiệu “email này có account” |
| Chỉ email có account bị 429 | **Phát hiện lỗi enumeration**; sửa chính sách phản hồi/giới hạn |
| Hai nhóm có thời gian xử lý khác biệt | Đánh giá timing có hệ thống; dùng metric phía server xác định nguyên nhân |
| API trả cùng text nhưng khác status/header | **Phát hiện lỗi**; chuẩn hóa response theo chính sách |
| Token giả, token sai mục đích | Không đặt lại mật khẩu, không lộ trạng thái account |
| Token hết hạn | Không chấp nhận; có đường yêu cầu link mới |
| Token được dùng hai lần | Chỉ một thao tác thay credential được thực hiện |
| Hai request reset đồng thời | Không tạo hai lần cập nhật credential hợp lệ từ cùng token |
| Reset mới được yêu cầu khi có link cũ | Theo chính sách cooldown/thu hồi; không để attacker gây khóa khôi phục liên tục |
| SMTP/mail queue lỗi | Không hứa email đã gửi; retry và giám sát nội bộ |
| Trình quét email tự mở link | GET không tự tiêu thụ token hoặc thay password |
| Link xuất hiện trong referrer/log | **Phát hiện lỗi**; cấu hình redaction và trang reset phù hợp |
| Reset thành công, thử mật khẩu cũ | Không đăng nhập được bằng credential cũ |
| Reset thành công, dùng session/refresh cũ | Bị từ chối theo chính sách thu hồi |
| Account bị khóa ngay trong lúc tính KDF | Không commit thay đổi không được phép hoặc mở khóa ngoài ý muốn |

### Đo timing như thế nào?

Đo **nhiều mẫu** từ mỗi nhóm thử dưới tải đại diện, xen kẽ thứ tự request để tránh lệch do cache, CPU hoặc thời điểm; đo p50/p95/p99 nếu cỡ mẫu đủ. Phía server nên có metric tra cứu, queue wait, gửi mail job và thời gian response. Nhiễu mạng có thể lớn; không kết luận an toàn chỉ từ mười request tương đương.

Không phải mọi khác biệt mili giây đều khai thác được, nhưng một chênh lệch lớn, lặp lại và tương quan với tài khoản tồn tại có thể đáng điều tra. **Không gửi loạt request dò tài khoản trên dịch vụ ngoài khi chưa được cho phép**.

## 15. Những sai lầm phổ biến

**“UI dùng một câu chung thì đã chặn account enumeration.”** Chưa chắc. HTTP status, JSON, header, redirect, timing, rate-limit và endpoint phụ vẫn có thể làm lộ.

**“Không có account thì trả 404 cho đúng REST.”** Với forgot-password công khai, trả 404 theo tồn tại có thể biến endpoint thành công cụ dò tài khoản. Phải thiết kế hợp đồng bảo mật phù hợp thay vì chỉ theo ý nghĩa CRUD.

**“Gửi SMTP trực tiếp rồi trả cùng câu là an toàn.”** Không nhất thiết. Một nhánh có thời gian gửi thư, nhánh kia không có, tạo timing khác nhau.

**“Cứ chạy Argon2id giả với email không tồn tại là đã constant-time.”** Sai. Forgot-password không cần verify mật khẩu; KDF giả có thể tăng rủi ro DoS và không che hết khác biệt khác.

**“Ngẫu nhiên delay là đủ chống dò trạng thái.”** Sai. Thêm jitter không loại bỏ chênh lệch có hệ thống nếu có đủ phép đo.

**“Chỉ tài khoản tồn tại mới cần rate limit.”** Nguy hiểm: sự khác biệt throttling có thể tiết lộ account; phải thiết kế cả chống lạm dụng và tính kín đáo.

**“Mỗi yêu cầu reset phải xóa mọi session để an toàn.”** Sai. Người lạ có thể làm nạn nhân bị đăng xuất vô hạn. Thu hồi session theo chính sách **sau khi reset token hợp lệ được dùng**.

**“SHA-256 lưu password cũng được vì đã dùng SHA-256 lưu token.”** Sai. Token CSPRNG entropy cao và mật khẩu do con người chọn có mô hình dò đoán khác nhau. Mật khẩu cần Argon2id/bcrypt/scrypt/PBKDF2.

**“Token hết hạn vẫn nên chấp nhận nếu email thật.”** Sai. Server phải thực thi TTL, purpose, trạng thái dùng một lần và điều kiện account.

**“Chỉ có một người dùng nên kiểm tra used=false rồi update sau cũng được.”** Sai trong hệ thống đồng thời; một token phải được tiêu thụ nguyên tử để chống replay và race.

**“Người mở link reset đã tự động đăng nhập và có quyền đầy đủ.”** Không mặc nhiên. Đặt lại mật khẩu và cấp phiên/MFA là các quyết định bảo mật riêng.

**“Password reset phải tự mở khóa cả tài khoản bị đình chỉ.”** Không. Reset password không thay trạng thái tài khoản theo nghiệp vụ trừ khi có luồng và quyền riêng được xác minh.

## 16. Checklist triển khai chống tiết lộ trạng thái

- [ ] Xác định các trạng thái tài khoản **không công bố** trên form reset công khai.
- [ ] Sử dụng cùng hợp đồng status/body/headers/redirect cho yêu cầu có và không có account đủ điều kiện.
- [ ] Không trả các trường như `account_exists`, `email_sent`, `is_locked` hoặc `sso_only` dựa trên DB.
- [ ] Đánh giá timing và side-channel ở nhánh tra cứu, gửi email, cache, captcha và giới hạn tốc độ.
- [ ] Không gửi SMTP đồng bộ trong request công khai nếu tạo chênh lệch nhạy cảm; dùng queue có kiểm soát khi thích hợp.
- [ ] Áp dụng rate limit theo IP/network/định danh cùng chính sách không cho phép dò tài khoản qua 429.
- [ ] Có cooldown gửi lại, hạn mức mail và cơ chế chống reset bombing mà không khóa người dùng vô hạn.
- [ ] Sinh reset token entropy cao bằng CSPRNG; lưu digest/selector và metadata, không lưu plaintext token trong DB.
- [ ] Ràng buộc token với tài khoản, mục đích, expiry, credential version và email version nếu cần.
- [ ] Chỉ gửi token đến địa chỉ khôi phục hợp lệ; không trả raw token trong HTTP response hoặc log.
- [ ] Tránh lộ token qua URL log, referrer, third-party trackers, analytics và redirect.
- [ ] GET chỉ hiển thị trang; POST có chủ đích mới thay đổi mật khẩu/tiêu thụ token.
- [ ] Kiểm tra TTL, consumed status và account eligibility khi dùng token; recheck trong giao dịch trước commit.
- [ ] Băm mật khẩu mới bằng Argon2id hoặc KDF được phê duyệt với salt mới và cost được benchmark.
- [ ] Tiêu thụ token một lần, tăng credential/auth version, thu hồi session/refresh token cũ phù hợp chính sách.
- [ ] Không dùng reset password để vô tình mở khóa tài khoản bị suspended hoặc tạo mật khẩu cho SSO-only account.
- [ ] Có quy trình giám sát SMTP/outbox, an toàn payload job, retry và cleanup challenge hết hạn.
- [ ] Dùng test tự động cho account thật/giả/trạng thái đặc biệt, timing, replay, concurrency và các token cũ.

## 17. Câu hỏi tự kiểm tra

1. **Tại sao không nên trả “Email chưa đăng ký” trong quên mật khẩu?** Vì người ngoài có thể dùng endpoint để lập danh sách tài khoản có thật.
2. **Hai response cùng nội dung đã đủ chống enumeration chưa?** Chưa; còn status, body schema, header, redirect, timing, throttling và đường phụ.
3. **202 Accepted có nghĩa chắc chắn đã gửi email không?** Không; trong thiết kế này chỉ cho biết yêu cầu được tiếp nhận theo chính sách.
4. **Reset token có thể lưu bằng SHA-256 digest dù mật khẩu không nên không?** Có, nếu token được sinh ngẫu nhiên đủ entropy bằng CSPRNG; mật khẩu con người phải dùng password KDF chuyên dụng.
5. **Vì sao không cần tự chạy Argon2id dummy cho mọi yêu cầu reset vào email không tồn tại?** Vì bước yêu cầu reset không xác minh mật khẩu; KDF giả có thể tạo gánh nặng RAM/CPU mà không giải quyết mọi timing leak.
6. **Chỉ email tồn tại mới bị 429 sau năm lần yêu cầu có vấn đề gì?** Nó có thể trở thành tín hiệu để phân biệt tài khoản có tồn tại.
7. **Một reset request do người lạ gửi có nên làm tất cả session của tài khoản bị đăng xuất không?** Không; điều đó tạo DoS. Thu hồi sau khi reset được ủy quyền và hoàn tất theo chính sách.
8. **Vì sao nên tách GET trang reset và POST xác nhận?** Để trình quét link trong email không tự động tiêu thụ token hoặc thay đổi credential.
9. **Phải làm gì sau khi reset password thành công?** Hash mật khẩu mới bằng KDF có salt/cost, tiêu thụ token, xử lý các challenge cũ, thu hồi session/refresh token, thông báo bảo mật phù hợp.
10. **Nếu account bị đình chỉ, token reset có nên tự kích hoạt lại account không?** Không, trừ một quy trình khôi phục riêng được ủy quyền và kiểm tra đầy đủ.
11. **Tại sao phải kiểm tra lại token và credential version trong transaction?** Để tránh race với một yêu cầu reset hoặc thay đổi trạng thái khác trong thời gian tính password KDF.

**Ghi nhớ:** Trong luồng **đặt lại mật khẩu**, việc **không tiết lộ trạng thái tài khoản** đòi hỏi phản hồi công khai trung tính **và** kiểm soát các kênh phụ như timing, 429, header, redirect và email. Chỉ người có **reset token ngẫu nhiên, hợp lệ, chưa dùng, đúng mục đích** mới được thay credential. Mật khẩu mới phải lưu bằng **password KDF có salt và work factor phù hợp**, đồng thời token reset và các session cũ cần được thu hồi đúng chính sách.
