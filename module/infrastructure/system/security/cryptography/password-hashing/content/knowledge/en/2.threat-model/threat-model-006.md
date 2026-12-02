# Insider có quyền đọc dữ liệu

Trong một hệ thống thực tế, người có thể đọc dữ liệu tài khoản không chỉ là người dùng cuối hoặc kẻ tấn công từ Internet. Quản trị viên cơ sở dữ liệu, kỹ sư vận hành, nhà phát triển được cấp quyền hỗ trợ sự cố, nhân viên phân tích, đối tác xử lý dữ liệu và tài khoản dịch vụ đều có thể tiếp cận một phần thông tin lưu trữ. Nếu một trong các chủ thể này lạm dụng quyền, bị chiếm tài khoản hoặc vô tình làm rò rỉ bản xuất dữ liệu, thiết kế lưu mật khẩu có còn bảo vệ được người dùng không?

Đó là câu hỏi của mô hình đe dọa **“Insider có quyền đọc dữ liệu”** trong module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Phạm vi module là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, lựa chọn Argon2id/bcrypt/scrypt/PBKDF2, quản lý salt, chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Trong bài này, chúng ta xét cụ thể **quyền đọc dữ liệu được cấp hợp lệ nhưng có thể bị dùng sai mục đích**, và cách thiết kế sao cho việc đọc bảng tài khoản không đồng nghĩa với đọc được mật khẩu.

## 1. Xác định insider và quyền mà họ thực sự có

*Insider* trong mô hình đe dọa không nhất thiết là một nhân viên có ý đồ xấu. Đó là bất kỳ chủ thể nào đã nằm trong một ranh giới tin cậy của tổ chức: nhân viên, nhà thầu, nhân sự hỗ trợ, hệ thống tự động hoặc người đã chiếm được thông tin đăng nhập của một chủ thể nội bộ. Cần mô tả **năng lực truy cập**, không suy đoán động cơ hay coi tất cả nhân viên là kẻ tấn công.

Xét ứng dụng giả định có một triệu tài khoản và một bảng `users` phục vụ đăng nhập. Một tài khoản vận hành được cấp quyền `SELECT` để kiểm tra sự cố đồng bộ dữ liệu. Tài khoản này có thể đọc cột `password_hash` cùng các trường tài khoản, nhưng không có quyền `UPDATE`, không đăng nhập được vào máy chủ ứng dụng và không truy cập được kho bí mật. Đây là **đường cơ sở** của kịch bản bài học.

| Giả định | Phạm vi của insider trong kịch bản cơ sở | Hệ quả cần phân tích |
| --- | --- | --- |
| Đọc dữ liệu tài khoản | Có thể đọc `users`, bản xuất hoặc một bản sao lưu chứa verifier | Có thể sao chép hash, salt và tham số hash để thử đoán offline |
| Ghi dữ liệu tài khoản | **Không có** quyền sửa mật khẩu, hash hoặc cờ quản trị | Chưa thể tự đặt mật khẩu mới hay cấp quyền cho mình chỉ bằng truy cập DB hiện có |
| Truy cập máy chủ ứng dụng | **Không có** quyền đọc bộ nhớ tiến trình, thay mã, đọc biến môi trường | Không trực tiếp quan sát được mật khẩu trong lúc người dùng đăng nhập |
| Truy cập kho bí mật/KMS/HSM | **Không có** quyền lấy pepper hay khóa khác | Pepper được lưu cách ly có thể là lớp phòng vệ bổ sung |
| Gọi API đăng nhập công khai | Có thể như mọi người dùng khác | Vẫn chịu các kiểm soát online, chẳng hạn rate limiting và MFA |

Khi đánh giá một hệ thống thật, phải kiểm chứng từng quyền thay vì mặc định bảng trên đúng. Một tài khoản DBA có thể có quyền rộng hơn `SELECT`; nhân sự vận hành có thể đọc log chứa token; bản sao lưu có thể kèm cấu hình ứng dụng; một vai trò hỗ trợ có thể khởi tạo đặt lại mật khẩu. **Quyền càng mở rộng, kết luận về tác dụng của từng lớp bảo vệ càng thay đổi.**

### Tài sản cần bảo vệ

Tài sản chính là **mật khẩu gốc** và khả năng xác thực với tư cách người dùng. Các tài sản liên quan gồm password verifier đã lưu (hash, salt, tham số), mã khôi phục, token đặt lại mật khẩu, phiên đăng nhập, bản sao lưu, log và bí mật vận hành như pepper. Mục tiêu không chỉ là giữ bí mật cột `password_hash`, mà còn là **ngăn một bản sao dữ liệu trở thành quyền đăng nhập hàng loạt**.

## 2. Sơ đồ luồng dữ liệu và ranh giới tin cậy

```mermaid
flowchart TB
    U[Người dùng] -->|Mật khẩu qua TLS| API[Ứng dụng xác thực]
    API -->|Hash và verify với thư viện chuyên dụng| AUTH[Password hasher]
    AUTH -->|Lưu hoặc đọc verifier| DB[(Cơ sở dữ liệu tài khoản)]
    DB -->|Sao lưu theo chính sách| BACKUP[(Kho backup)]
    API -->|Sự kiện đã loại dữ liệu nhạy cảm| LOG[(Hệ thống log)]
    SEC[(Kho bí mật được phân quyền riêng)] -.->|Pepper nếu sử dụng| AUTH
    INS[Insider có quyền đọc] -->|SELECT hoặc xuất dữ liệu| DB
    INS -.->|Có thể được cấp riêng| BACKUP
```

Sơ đồ phân biệt **dữ liệu xác minh** trong DB với **mật khẩu vừa nhập** trong luồng xác thực. Máy chủ phải nhận và xử lý mật khẩu tạm thời để kiểm tra; ứng dụng không cần lưu mật khẩu đó ở dạng đọc lại được. `password_hash`, salt và tham số có thể nằm trong bản ghi DB. Nếu dùng pepper, bí mật này phải được bảo vệ bằng ranh giới quyền riêng, không nằm trong cùng bản sao dữ liệu mà insider có quyền lấy.

Các điểm cần xem xét khi kẻ tấn công ở **bên trong** ranh giới mạng:

- Quyền đọc DB không giống quyền đọc bộ nhớ, nhưng có thể đủ để thực hiện **tấn công đoán mật khẩu ngoại tuyến** nếu có verifier.
- Kết nối nội bộ hoặc ổ đĩa mã hóa không ngăn người dùng có quyền hợp lệ `SELECT` nhìn thấy dữ liệu đã giải mã.
- Bản sao lưu, bản dump dùng hỗ trợ kỹ thuật và kho phân tích có thể làm tăng số bản sao chứa cùng tài sản, với quyền truy cập khác DB sản xuất.
- Log và hệ thống theo dõi có thể vô tình chứa mật khẩu rõ hoặc token nếu ứng dụng ghi toàn bộ request body, header hoặc dữ liệu lỗi.
- Insider có thể chỉ xem một phần dữ liệu; phân quyền theo nhiệm vụ, trường và phạm vi dữ liệu giúp giảm số tài khoản bị ảnh hưởng.

## 3. Đường tấn công khi insider chỉ có quyền đọc DB

Hãy theo dõi một chuỗi sự kiện giả định. Chuỗi này mô tả **hậu quả của một quyền đọc hợp lệ bị lạm dụng**, không đòi hỏi một lỗ hổng SQL injection hay vượt qua màn hình đăng nhập.

1. **Tiếp cận:** một tài khoản hỗ trợ có quyền đọc bảng người dùng; quyền này được cấp để xử lý một yêu cầu nghiệp vụ.
2. **Thu thập:** người dùng tài khoản đó lấy một bản xuất gồm định danh, password verifier và các tham số tương ứng. Nếu dữ liệu bị sao chép ra thiết bị khác, các kiểm soát trực tuyến của ứng dụng không còn kiểm soát bản sao.
3. **Phân tích ngoại tuyến:** bên nắm bản sao lựa chọn những mật khẩu phổ biến hoặc các ứng viên có xác suất cao, tính lại password hash theo thuật toán, salt và tham số ghi trong verifier, rồi so sánh kết quả.
4. **Khai thác kết quả:** mật khẩu nào bị đoán đúng có thể được thử trên ứng dụng hoặc các dịch vụ khác nếu người dùng sử dụng lại mật khẩu. MFA và giám sát đăng nhập có thể cản trở bước chiếm tài khoản, nhưng không xóa việc mật khẩu gốc đã bị đoán ra.

```mermaid
flowchart TD
    A[Insider đọc bản ghi tài khoản] --> B{Dữ liệu mật khẩu được lưu ra sao?}
    B -->|Plaintext hoặc mã hóa đảo ngược và có khóa| C[Có thể lấy mật khẩu gốc]
    B -->|Hash nhanh không có salt| D[Dò đoán offline với chi phí thấp]
    B -->|Password hash có salt và chi phí phù hợp| E[Dò đoán vẫn có thể xảy ra nhưng tốn tài nguyên hơn]
    E --> F{Đoán đúng mật khẩu?}
    F -->|Không| G[Chưa chiếm được bí mật bằng thử đoán đó]
    F -->|Có| H[Nguy cơ dùng mật khẩu trên các dịch vụ]
    C --> H
    D --> F
```

Điểm khác biệt quan trọng: một hệ thống chỉ giới hạn **số lần thử đăng nhập vào API** không thể giới hạn số lần tính hash trên máy của người giữ bản sao. Sau khi dữ liệu bị sao chép, người phòng thủ không thể buộc kẻ tấn công giảm tốc độ thử đoán offline. Các biện pháp lưu trữ phải làm mỗi phép thử trở nên tốn kém ngay từ đầu.

### Nếu DB lưu plaintext hoặc mật khẩu mã hóa giải được

Với cột `password = "mat-khau-vi-du"`, quyền `SELECT` đã đủ để đọc mật khẩu. Nếu ứng dụng mã hóa mật khẩu bằng khóa đối xứng, chỉ lộ DB có thể chưa đủ để giải mã khi khóa được bảo vệ riêng; nhưng một chủ thể vừa đọc được dữ liệu vừa lấy được khóa có thể giải mã hàng loạt. **Xác minh mật khẩu không đòi hỏi lấy lại mật khẩu gốc**, nên lưu trữ bằng mã hóa hai chiều thường tạo thêm bề mặt rủi ro không cần thiết.

### Nếu DB lưu SHA-256 trực tiếp

Một giá trị như `SHA-256(password)` không thể giải mã bằng thao tác trực tiếp, nhưng đây là hàm hash nhanh. Insider có thể thử nhiều ứng viên với chi phí nhỏ; nếu không có salt, các tài khoản dùng cùng mật khẩu cho kết quả hash giống nhau và có thể bị tấn công bằng các tập kết quả tính sẵn. **Hash một chiều không đồng nghĩa với hash phù hợp để lưu mật khẩu.**

### Nếu DB lưu password hash chuyên dụng

Khi ứng dụng dùng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt riêng và chi phí đủ cao, insider vẫn có thể chép verifier và thử đoán offline. Tuy nhiên, mỗi lần thử phải trải qua phép tính tốn thời gian và/hoặc bộ nhớ. Salt riêng khiến các tài khoản cùng mật khẩu cũng có verifier khác nhau và hạn chế việc dùng một kết quả đoán cho nhiều tài khoản. **Lớp bảo vệ này giảm hiệu quả của tấn công, không cam kết mật khẩu yếu sẽ không bị đoán ra.**

## 4. Verifier được lưu thế nào để hạn chế thiệt hại?

Ví dụ dưới đây mô tả **cấu trúc**, không phải hash có giá trị xác thực. Phần giữa các dấu `<...>` chỉ là chỗ giữ chỗ để minh họa:

```text
users
  id: 42
  email: user42@example.test
  password_hash: "$argon2id$v=19$m=<memory>,t=<iterations>,p=<parallelism>$<salt>$<hash>"

secrets-service (nếu triển khai pepper)
  password_pepper: <bí mật lưu ngoài DB, quyền truy cập tách biệt>
```

Những thuộc tính cần kiểm tra:

| Thành phần | Có cần giữ bí mật khỏi người đọc DB? | Tác dụng và giới hạn |
| --- | --- | --- |
| **Salt ngẫu nhiên riêng cho từng hash** | Không | Ngăn hash trùng nhau giữa các tài khoản và hạn chế bảng tra cứu/tính sẵn; không thay thế work factor |
| **Thuật toán, phiên bản và tham số chi phí** | Không | Cho phép verify, quản trị và nâng cấp cấu hình; không phải bí mật để “giấu thuật toán” |
| **Giá trị password hash** | Nên hạn chế đọc | Là verifier; nếu lộ có thể bị dùng để đoán offline, nên cần chống dò đoán từ thiết kế |
| **Pepper** (tùy chọn) | **Có** | Bí mật bảo vệ thêm, phải giữ ngoài DB và phân quyền riêng; lộ cùng DB sẽ mất lợi ích bổ sung |
| **Mật khẩu gốc** | Không được lưu lâu dài | Chỉ xử lý tạm thời trong luồng đăng ký/xác thực; tuyệt đối tránh lưu trong DB, backup, log |

Về chọn thuật toán: **Argon2id** thường được ưu tiên cho hệ thống mới khi hạ tầng và thư viện hỗ trợ; nó cho phép điều chỉnh chi phí bộ nhớ và thời gian. **scrypt** là lựa chọn dùng nhiều bộ nhớ khác. **bcrypt** có lịch sử triển khai rộng nhưng cần lưu ý giới hạn đầu vào, thường là 72 byte; phải biết cách thư viện xử lý mật khẩu dài và cấu hình cost. **PBKDF2** chủ yếu tăng chi phí tính toán qua số vòng lặp và có thể cần trong những môi trường yêu cầu thuật toán/triển khai cụ thể. Các khuyến nghị tham số phụ thuộc thời điểm, tài nguyên và hoàn cảnh tuân thủ; hãy tham khảo tài liệu hiện hành và benchmark trước khi đưa vào sản xuất.

Với mọi thuật toán, thư viện uy tín nên đảm nhiệm sinh salt, mã hóa verifier, xác minh và phát hiện hash cần nâng cấp. Không tự thiết kế cơ chế ghép chuỗi, không xem Base64 hay nhiều vòng SHA-256 tự viết là một giải pháp password hashing phù hợp.

**Pepper** đòi hỏi thiết kế cẩn thận. Nó có thể được áp dụng thông qua cơ chế đã được đánh giá, chẳng hạn một bước HMAC bằng khóa bí mật được bảo vệ riêng theo kiến trúc của hệ thống. Cần tính đến cách thay đổi/thu hồi pepper và ảnh hưởng đến đăng nhập khi khóa mất hoặc bị lộ. Nếu insider đồng thời đọc được pepper từ biến môi trường, file cấu hình, backup hoặc dịch vụ quản lý bí mật, lợi ích của việc tách riêng sẽ bị vô hiệu hóa. Pepper **không** thay salt, không thay work factor, và không được mặc định là có trong mọi thư viện.

## 5. Kiểm soát rủi ro theo từng lớp

Password hashing xử lý phần **giá trị mật khẩu khi verifier bị đọc trái phép**. Mô hình đe dọa insider còn cần các lớp bảo vệ làm giảm khả năng đọc, sao chép, lan truyền và lạm dụng dữ liệu.

### Lớp 1 — Phân quyền và giới hạn dữ liệu

- Áp dụng **least privilege**: dịch vụ đăng nhập cần quyền đọc/ghi verifier phù hợp; công cụ hỗ trợ khách hàng hoặc phân tích nghiệp vụ không nên mặc định thấy cột `password_hash`.
- Tách vai trò đọc số liệu, quản trị DB, vận hành hệ thống và quản lý bí mật. Tránh một tài khoản có thể đồng thời lấy bản xuất verifier, đọc kho pepper và thao tác đặt lại mật khẩu.
- Hạn chế **cột, hàng và khoảng thời gian** theo nhu cầu công việc; ưu tiên view hoặc API hỗ trợ trả về đúng thông tin cần dùng, loại bỏ trường xác thực.
- Dùng quyền truy cập có thời hạn cho tình huống khẩn cấp (*break-glass*), có lý do, phê duyệt và ghi nhận rõ ràng khi phù hợp với tổ chức.
- Quản lý quyền trên bản sao lưu, ảnh chụp DB và môi trường thử nghiệm chặt như trên dữ liệu sản xuất; giảm số bản sao tồn tại và hạn chế xuất dữ liệu không cần thiết.

Tách dữ liệu xác thực khỏi dữ liệu phân tích là biện pháp có hiệu quả thực tế: nhiều nhóm cần biết số người dùng đăng nhập hoặc trạng thái tài khoản, nhưng **không cần** cột chứa verifier để làm việc đó.

### Lớp 2 — Chống dò đoán ngoại tuyến ở bản ghi đã lộ

- Lưu bằng password hashing chuyên dụng cùng **salt ngẫu nhiên riêng** cho từng hash; lưu tham số/phiên bản để xác minh đúng và hỗ trợ chuyển đổi về sau.
- Đo thời gian và mức tiêu thụ bộ nhớ của mỗi phép hash trên máy chủ thực tế; chọn chi phí đủ lớn trong giới hạn tải đăng ký, đăng nhập, đổi mật khẩu và nguy cơ từ chối dịch vụ.
- Có quy trình **rehash sau xác minh thành công** khi thuật toán hoặc tham số cũ không còn phù hợp. Nếu một tài khoản không đăng nhập lâu, cân nhắc yêu cầu đặt lại mật khẩu theo kế hoạch thay vì giữ cấu hình yếu mãi mãi.
- Nếu dùng pepper, đặt trong ranh giới quyền riêng, quản lý vòng đời khóa và đánh giá rõ đối tượng nào có thể lấy được pepper trong từng sự cố.

### Lớp 3 — Giới hạn truy cập vào bản sao và hệ thống phụ trợ

- Loại bỏ mật khẩu gốc, token đặt lại mật khẩu, phiên đăng nhập và bí mật khỏi log request, telemetry, traceback, cảnh báo và các bản xuất hỗ trợ.
- Bảo vệ backup bằng quyền truy cập tách biệt, giới hạn sao chép/tải xuống, mã hóa dữ liệu lưu trữ và quy trình xóa bản sao hết hạn.
- Sử dụng mã hóa khi truyền và mã hóa khi lưu như lớp bổ trợ. Nhớ rằng **mã hóa ổ đĩa hoặc TDE không che dữ liệu khỏi người đã được quyền đọc qua DB**.
- Giám sát việc xuất dữ liệu hàng loạt, truy vấn bất thường, truy cập ngoài giờ hoặc truy cập từ nguồn lạ; đưa log kiểm toán vào hệ thống hạn chế quyền sửa/xóa.

### Lớp 4 — Bảo vệ bước chiếm tài khoản nếu mật khẩu bị đoán đúng

- Áp dụng MFA hoặc cơ chế xác thực mạnh hơn cho các tài khoản phù hợp; cân nhắc phương án chống lừa đảo khi yêu cầu mức bảo đảm cao.
- Giới hạn tốc độ và theo dõi đăng nhập bất thường để ngăn thử mật khẩu **online** và phát hiện dấu hiệu chiếm tài khoản.
- Trả thông báo lỗi đăng nhập không tiết lộ có tồn tại tài khoản hay không; thiết kế quy trình đặt lại mật khẩu bằng token ngẫu nhiên, có hạn sử dụng, sử dụng một lần và lưu bảo vệ thích hợp.
- Quản lý phiên, thiết bị và thông báo hoạt động bất thường. Nếu mật khẩu đã lộ, xem xét thu hồi phiên đang tồn tại theo phạm vi và chính sách ứng phó.

Không có lớp nào ở trên tự thay thế toàn bộ các lớp khác. Chẳng hạn, MFA có thể chặn đăng nhập bằng mật khẩu đã đoán ra, nhưng không làm việc thử đoán hash ngoại tuyến trở nên tốn kém hơn. Tương tự, Argon2id không ngăn một vai trò hỗ trợ có quyền quản trị đặt lại mật khẩu cho người khác thông qua một luồng nghiệp vụ sai.

## 6. Phân tích ba trường hợp mở rộng quyền

**Trường hợp A — Insider chỉ có quyền đọc `users.password_hash`.** Đây là trường hợp nền. Khả năng chính là mang verifier đi để thử đoán ngoại tuyến. Password hashing với salt và chi phí phù hợp có tác dụng trực tiếp; least privilege, giới hạn bản xuất và audit làm giảm khả năng lấy dữ liệu. Nếu có pepper nằm ngoài quyền của insider, nó tạo thêm rào cản, tùy cách triển khai.

**Trường hợp B — Insider đọc DB và log của ứng dụng.** Nếu log có mật khẩu gốc hoặc token đặt lại, người đó có thể không cần đoán hash. Ưu tiên là loại bỏ thông tin nhạy cảm khỏi đường đi của log và kiểm soát các quyền đọc log. Chỉ cải thiện work factor của Argon2id không giải quyết được đường rò rỉ này.

**Trường hợp C — Insider có quyền vào tiến trình ứng dụng hoặc kho bí mật.** Đối tượng có thể lấy pepper, sửa mã xác thực, truy cập mật khẩu khi người dùng đang nhập hoặc thao tác các luồng phục hồi. Mô hình đe dọa lúc này khác trường hợp chỉ đọc DB, phải bổ sung phân quyền triển khai, kiểm soát thay đổi, quản lý bí mật, cách ly runtime, phê duyệt thay đổi nhạy cảm và giám sát. Hash vẫn là lớp bảo vệ quan trọng, nhưng **không thể cam kết bảo vệ trước chủ thể kiểm soát toàn bộ luồng xác thực**.

| Năng lực của insider | Biện pháp bảo vệ có tác dụng đáng kể | Điều còn phải lo |
| --- | --- | --- |
| Chỉ đọc bảng tài khoản | Argon2id/scrypt/bcrypt/PBKDF2 cấu hình đúng, salt riêng, hạn chế quyền đọc, audit | Mật khẩu yếu vẫn có thể bị đoán offline; bản sao đã xuất có thể tồn tại lâu |
| Đọc DB và kho backup | Phân quyền backup riêng, quản lý bản xuất, mã hóa và lưu giữ có kiểm soát | Rủi ro lan rộng qua nhiều bản sao, dữ liệu cũ có cấu hình hash yếu |
| Đọc DB và log chứa dữ liệu nhạy cảm | Loại bỏ/masking dữ liệu nhạy cảm, quyền đọc log tối thiểu | Có thể lộ mật khẩu hoặc token trực tiếp dù password hash mạnh |
| Đọc DB và pepper | Phân tách quyền quản lý bí mật, giám sát truy cập khóa, kế hoạch xoay khóa | Lợi ích phòng vệ bổ sung của pepper có thể mất |
| Điều khiển máy chủ xác thực hoặc luồng đặt lại | Phân quyền triển khai, kiểm soát thay đổi, giám sát, bảo vệ runtime và recovery | Có thể vượt qua những giả định của mô hình chỉ đọc DB |

### Ví dụ tự kiểm tra mô hình đe dọa

Giả sử đội hỗ trợ muốn xuất danh sách 20.000 tài khoản để xử lý lỗi email. Bản xuất được đề nghị gồm `user_id`, `email`, `created_at`, `password_hash` và `last_login_at`. Một thiết kế tốt nên trả lời:

1. Công việc hỗ trợ email có cần `password_hash` không? **Không**. Loại bỏ cột này trong view/API xuất dữ liệu.
2. Nếu một bản xuất cũ đã chứa verifier thì sao? **Đánh giá phạm vi truy cập, nơi lưu bản sao và khả năng dò đoán offline**; không mặc định mật khẩu đã an toàn chỉ vì dữ liệu là hash.
3. Nếu hash hiện tại là SHA-256 không salt? **Ưu tiên chuyển đổi sang password hasher chuyên dụng**, đánh giá khả năng phải đặt lại mật khẩu hoặc xử lý theo chính sách sự cố, thay vì chỉ siết giao diện đăng nhập.
4. Nếu đang dùng Argon2id, có thể bỏ qua sự cố không? **Không**. Cần kiểm tra độ mạnh của cấu hình, phạm vi tài khoản, quyền đọc liên quan, dấu hiệu lạm dụng và thời gian tồn tại bản sao.

## 7. Phát hiện và phản ứng khi nghi ngờ lạm dụng quyền đọc

Khả năng phát hiện và phản ứng quyết định mức độ thiệt hại sau khi một insider đọc dữ liệu. Các tín hiệu đáng chú ý gồm truy vấn hoặc bản xuất với số lượng tài khoản không phù hợp nhiệm vụ, truy cập bảng xác thực từ công cụ phân tích, tải backup không thuộc ca trực, yêu cầu quyền vượt nhu cầu và thay đổi bất thường trên tài khoản vận hành.

Một quy trình ứng phó có thể theo thứ tự:

1. **Khoanh vùng và bảo toàn chứng cứ:** xác định tài khoản, quyền đã sử dụng, các bảng/cột, khoảng thời gian, log truy cập và đường đi của bản xuất; bảo toàn log đáng tin cậy theo quy trình điều tra.
2. **Ngăn tiếp diễn:** thu hồi hoặc giới hạn quyền bị lạm dụng, vô hiệu hóa thông tin truy cập bị chiếm, hạn chế tải bản sao lưu và chặn đường xuất dữ liệu tương ứng.
3. **Đánh giá dữ liệu bị lộ:** phân biệt plaintext, hash nhanh không salt, password hash có salt và cấu hình mạnh; xác minh việc có lộ pepper, token, log hoặc khóa liên quan hay không.
4. **Giảm hậu quả cho tài khoản:** tùy mức độ rủi ro, yêu cầu đặt lại mật khẩu, thu hồi phiên, tăng kiểm tra đăng nhập, thông báo cho các bên bị ảnh hưởng theo quy trình phù hợp; khuyến nghị đổi mật khẩu ở dịch vụ khác nếu có nguy cơ dùng lại.
5. **Khắc phục nguyên nhân:** giới hạn quyền lâu dài, bỏ cột nhạy cảm khỏi báo cáo, kiểm soát log/backup, nâng cấp password hasher và kiểm tra rằng các bản sao không cần thiết đã được xử lý.

Không thể “rút lại” một bản sao dữ liệu đã bị tải ra ngoài. Việc đổi quyền DB sau sự cố chỉ chặn những lần đọc mới. Nếu trước đó mật khẩu được lưu ở dạng rõ, phải giả định bí mật có thể đã bị tiết lộ và đưa việc đặt lại mật khẩu vào kế hoạch phản ứng. Nếu là password hash, mức độ khẩn cấp phụ thuộc thuật toán, tham số, chất lượng mật khẩu, phạm vi dữ liệu và dấu hiệu thực tế, chứ không chỉ dựa vào tên thuật toán.

## 8. Bảng kiểm đánh giá thiết kế trước khi triển khai

| Câu hỏi đánh giá | Dấu hiệu thiết kế đã xử lý tốt |
| --- | --- |
| Ai có quyền đọc verifier trong DB, backup, log, môi trường thử nghiệm? | Danh sách vai trò, lý do truy cập và phạm vi dữ liệu được ghi nhận; quyền không cần thiết đã loại bỏ |
| Nếu toàn bộ bảng `users` bị sao chép, mật khẩu gốc có lộ ngay không? | Không lưu plaintext hay mật khẩu mã hóa có thể giải mã như cơ chế xác minh mặc định |
| Verifier đang dùng loại hash nào? | Có password hasher chuyên dụng, salt riêng, tham số phù hợp và thư viện được duy trì |
| Chi phí tính toán được chọn như thế nào? | Có benchmark theo tải hệ thống, quan sát chi phí CPU/bộ nhớ và lộ trình nâng cấp |
| Nếu dùng pepper, ai có thể đọc được? | Bí mật nằm ngoài DB, quyền tách biệt và có kế hoạch xử lý mất/lộ khóa |
| Có trường nhạy cảm trong log hoặc bản xuất hỗ trợ không? | Có cơ chế giảm dữ liệu, kiểm tra nội dung log, giới hạn quyền và thời gian giữ |
| Có phát hiện được hành vi đọc/xuất lượng lớn bất thường không? | Có audit đáng tin cậy, cảnh báo theo bối cảnh và quy trình phản ứng |
| Nếu mật khẩu bị đoán đúng, còn kiểm soát nào? | MFA/biện pháp xác thực bổ sung, rate limiting, theo dõi phiên và phục hồi tài khoản an toàn |

## 9. Điều cần ghi nhớ

- **Đừng chỉ hỏi “DB có bị hack không?”** Hãy hỏi ai có quyền đọc DB một cách hợp lệ, họ có thể lấy được cột nào và dữ liệu được sao chép đến đâu.
- **Password hashing giảm hậu quả khi verifier bị đọc.** Salt riêng và work factor phù hợp cản trở việc dò đoán ngoại tuyến; không loại bỏ hoàn toàn rủi ro từ mật khẩu yếu.
- **Phân quyền giảm phạm vi tiếp cận.** Người hỗ trợ nghiệp vụ thường không cần đọc verifier; giảm quyền theo cột, bản sao và nhiệm vụ giúp giảm số tài khoản chịu tác động.
- **Pepper chỉ hữu ích khi ranh giới quyền thực sự tách biệt.** Đặt pepper cùng DB, log hoặc cùng bộ backup mà insider đọc được sẽ phá vỡ giả định bảo vệ.
- **Không nhầm các lớp kiểm soát.** TLS/TDE, MFA, rate limiting, audit, password hashing và quản lý bí mật bảo vệ những đường tấn công khác nhau và cần phối hợp.
- **Luôn cập nhật mô hình khi quyền thay đổi.** Người chỉ đọc DB, người đọc cả log và người điều khiển runtime ứng dụng là ba năng lực khác nhau, với rủi ro và biện pháp giảm thiểu khác nhau.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): thuật toán lưu mật khẩu, salt, pepper, work factor và nâng cấp hash.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): giới hạn dữ liệu nhạy cảm trong log, kiểm soát truy cập và bảo vệ nhật ký.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): password verifier, yêu cầu chống dò đoán offline và quản lý xác thực.
