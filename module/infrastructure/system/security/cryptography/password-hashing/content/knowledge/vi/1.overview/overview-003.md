# Hash mật khẩu khác mã hóa thế nào?

Trong một hệ thống đăng nhập, máy chủ cần trả lời câu hỏi **“người dùng có biết đúng mật khẩu không?”**, chứ không cần lấy lại mật khẩu ban đầu. Sự khác biệt về nhu cầu này quyết định cách bảo vệ dữ liệu: **mật khẩu đăng nhập nên được lưu bằng thuật toán password hashing chuyên dụng**, còn **mã hóa (encryption)** phù hợp khi hệ thống thật sự cần giải mã dữ liệu để sử dụng lại.

Hai kỹ thuật đều xuất hiện trong mật mã học nhưng giải quyết hai bài toán khác nhau. Hiểu nhầm chúng có thể khiến ứng dụng lưu mật khẩu ở dạng có thể khôi phục, hoặc dùng một hàm băm quá nhanh để bảo vệ trước kẻ tấn công đã đánh cắp cơ sở dữ liệu.

## 1. Mục tiêu: xác minh hay khôi phục dữ liệu?

### Mã hóa: bảo mật nội dung nhưng có thể giải mã

Mã hóa biến **bản rõ (plaintext)** thành **bản mã (ciphertext)** bằng một thuật toán và khóa. Bên có khóa thích hợp có thể giải mã để thu lại bản rõ. Chẳng hạn, dịch vụ lưu trữ cần mã hóa một tài liệu nhưng vẫn phải giải mã tài liệu để người dùng đọc; hệ thống quản lý bí mật có thể phải giải mã thông tin đăng nhập của một dịch vụ bên ngoài khi thực hiện kết nối.

Với mã hóa đối xứng, cùng một khóa bí mật (hoặc khóa được dẫn xuất liên quan) phục vụ hai chiều mã hóa và giải mã. Một ví dụ hiện đại là **AES-GCM**, cung cấp cả tính bí mật và khả năng phát hiện dữ liệu bị thay đổi khi dùng đúng cách. Khi dữ liệu cần khôi phục, bảo vệ và quản lý khóa là điều kiện cốt lõi: nếu bản mã **và** khóa bị lộ, kẻ tấn công có thể đọc lại bản rõ.

### Hash mật khẩu: kiểm tra một giá trị được nhập vào

Password hashing nhận mật khẩu và tạo ra **bản ghi hash để xác minh**. Hệ thống lưu bản ghi đó, rồi khi đăng nhập sẽ dùng mật khẩu người dùng vừa nhập để kiểm tra xem có khớp không. Quy trình xác minh **không cần thao tác “giải mã” hash để lấy lại mật khẩu**.

Điểm cần hiểu chính xác: *không có phép giải mã* không đồng nghĩa *không thể đoán ra mật khẩu*. Kẻ tấn công có thể thử các mật khẩu ứng viên và kiểm tra từng ứng viên với hash bị lộ. Vì vậy password hashing tốt phải khiến **mỗi lần thử tốn đáng kể thời gian, bộ nhớ hoặc cả hai**.

| Tiêu chí | Mã hóa (encryption) | Password hashing chuyên dụng |
| --- | --- | --- |
| Mục tiêu chính | Che giấu dữ liệu nhưng cho phép khôi phục | Xác minh một mật khẩu được cung cấp |
| Khả năng đảo chiều | Giải mã được khi có khóa phù hợp | Không có hàm giải mã trực tiếp |
| Bí mật phải bảo vệ | Khóa mã hóa | Mật khẩu người dùng; có thể thêm *pepper* riêng nếu triển khai |
| Giá trị lưu | Bản mã, cùng thông tin cần thiết như nonce/IV và tag | Chuỗi hash chứa thuật toán, tham số chi phí, salt và kết quả dẫn xuất |
| Khi dữ liệu lưu bị lấy cắp | Kẻ tấn công cần khóa để giải mã | Kẻ tấn công có thể thử đoán mật khẩu **ngoại tuyến** |
| Thuật toán phù hợp | Ví dụ: AES-GCM cho dữ liệu cần giải mã | Ví dụ: Argon2id, scrypt, bcrypt, PBKDF2 |
| Trường hợp sử dụng | Mã hóa tài liệu, bí mật cần phục hồi | Lưu thông tin xác minh mật khẩu đăng nhập |

**Quy tắc lựa chọn:** nếu hệ thống chỉ cần biết mật khẩu được nhập có đúng hay không, hãy dùng password hashing. Nếu quy trình nghiệp vụ bắt buộc phải lấy lại giá trị gốc, hãy đánh giá việc mã hóa và quản lý khóa; không cố dùng hash cho dữ liệu cần giải mã.

## 2. Password hashing hoạt động trong luồng đăng nhập

Khi **đăng ký hoặc đổi mật khẩu**, máy chủ thực hiện các bước sau:

1. Nhận mật khẩu qua kết nối bảo vệ bằng TLS/HTTPS; chỉ giữ bản rõ trong phạm vi xử lý cần thiết.
2. Gọi thư viện password hashing chuyên dụng. Thư viện tạo **salt ngẫu nhiên riêng** cho mỗi bản ghi và áp dụng thuật toán cùng tham số chi phí đã cấu hình.
3. Lưu **chuỗi hash đã được định dạng** vào cơ sở dữ liệu, không lưu mật khẩu bản rõ hay mật khẩu mã hóa có thể giải mã.

Khi **đăng nhập**, máy chủ lấy chuỗi hash đã lưu, rồi gọi hàm `verify(stored_hash, candidate_password)`. Thư viện đọc thuật toán, salt và tham số từ bản ghi để tính toán và so khớp. Nếu hợp lệ, ứng dụng mới tiếp tục thiết lập phiên đăng nhập; nếu sai, từ chối xác thực.

```mermaid
flowchart TD
    A[Người dùng tạo mật khẩu] --> B[Thư viện tạo salt ngẫu nhiên]
    B --> C[Password hashing với tham số chi phí]
    C --> D[(Lưu chuỗi hash trong CSDL)]
    E[Người dùng nhập mật khẩu khi đăng nhập] --> F[Đọc chuỗi hash đã lưu]
    D --> F
    F --> G[verify: tính toán lại theo salt và tham số đã lưu]
    E --> G
    G --> H{Khớp?}
    H -->|Có| I[Xác thực thành công]
    H -->|Không| J[Từ chối đăng nhập]
```

Một chuỗi hash Argon2id có cấu trúc minh họa như sau (phần salt và kết quả đã rút gọn):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Ở đây `m` biểu thị chi phí bộ nhớ (đơn vị KiB), `t` biểu thị số lượt xử lý, `p` là mức song song. Chuỗi lưu thường **công khai tên thuật toán, các tham số và salt**; việc giữ bí mật các thông tin này không phải cơ chế bảo vệ chính. Giá trị mật khẩu mới là thứ không được lưu lại. Không nên tự tách chuỗi này để viết phép so sánh thủ công: hàm `verify` của thư viện sẽ xử lý định dạng và phép so khớp thích hợp.

## 3. Vì sao SHA-256 thông thường không đủ để lưu mật khẩu?

Các hàm băm mật mã thông dụng như SHA-256, SHA-512 được thiết kế để tính toán **nhanh**. Tính chất đó hữu ích cho kiểm tra toàn vẹn dữ liệu, chữ ký số hoặc các giao thức mật mã khác, nhưng lại bất lợi khi bảo vệ mật khẩu do con người chọn.

Giả sử cơ sở dữ liệu tài khoản bị rò rỉ và kẻ tấn công có được chuỗi hash. Họ không cần gửi yêu cầu đến máy chủ: họ có thể tải danh sách mật khẩu phổ biến, biến thể tên/ngày sinh, rồi tính hash của từng ứng viên trên phần cứng của mình. Đây là **dò đoán ngoại tuyến (offline password guessing)**. Cơ chế giới hạn số lần đăng nhập của ứng dụng không chặn được quá trình này vì ứng dụng không còn nằm trên đường thử đoán.

- `SHA256(password)` vừa nhanh vừa cho cùng đầu ra với cùng đầu vào. Nếu hai người dùng đặt cùng mật khẩu, hash của họ giống nhau; bảng hash tính sẵn cũng có thể được tái sử dụng.
- `SHA256(salt || password)` với salt ngẫu nhiên riêng cho từng người khắc phục việc trùng hash và hạn chế tái sử dụng bảng tính sẵn, **nhưng SHA-256 vẫn quá nhanh** cho bài toán lưu mật khẩu.
- Argon2id, scrypt, bcrypt và PBKDF2 được thiết kế để tăng chi phí thử đoán bằng cách thực hiện nhiều công việc hơn cho **mỗi** mật khẩu ứng viên. Argon2id và scrypt còn có thể yêu cầu lượng bộ nhớ đáng kể, khiến việc thử đoán quy mô lớn đắt đỏ hơn.

Chẳng hạn một mã PIN gồm 8 chữ số chỉ có tối đa `10^8` khả năng nếu không có hạn chế bổ sung. Thuật toán hash nhanh cho phép kiểm tra rất nhiều ứng viên trong thời gian ngắn; thuật toán password hashing làm tăng chi phí mỗi phép thử nhưng **không biến mật khẩu yếu thành mạnh**. Mật khẩu dài, khó đoán và không tái sử dụng vẫn cần thiết.

## 4. Salt và pepper có vai trò gì?

**Salt** là chuỗi byte ngẫu nhiên được tạo **riêng cho từng mật khẩu**, thường có độ dài tối thiểu 16 byte theo thông lệ triển khai. Salt được đưa vào quá trình dẫn xuất hash. Hai tài khoản dùng cùng một mật khẩu nhưng có hai salt khác nhau sẽ có bản ghi hash khác nhau (với xác suất áp đảo).

Salt giải quyết ba vấn đề thực tế: làm cho hash của mật khẩu trùng nhau không còn trùng nhau, ngăn dùng một bảng hash tính sẵn cho mọi tài khoản, và buộc người tấn công phải thực hiện công việc riêng đối với từng salt. **Salt không phải khóa bí mật**: nó được phép lưu chung với hash và không cần mã hóa riêng. Hãy để thư viện uy tín tự tạo salt bằng bộ sinh số ngẫu nhiên an toàn; không dùng tên người dùng, thời gian hiện tại hoặc một chuỗi cố định thay cho salt ngẫu nhiên.

**Pepper** là một bí mật bổ sung có thể áp dụng ở mức hệ thống, được giữ **tách khỏi cơ sở dữ liệu hash** (chẳng hạn trong hệ thống quản lý khóa/bí mật). Khác với salt, pepper phải được bảo mật; nếu bị lộ, lợi ích tăng thêm của nó biến mất. Pepper là biện pháp bổ sung có điều kiện: cần cân nhắc quy trình xoay vòng khóa, khôi phục khi mất bí mật và ảnh hưởng đến xác minh các mật khẩu cũ. Không tự chế cách ghép pepper tùy tiện vào hash khi chưa có thiết kế và thư viện phù hợp.

| Yếu tố | Có cần bí mật? | Có nên riêng cho từng mật khẩu? | Vai trò |
| --- | --- | --- | --- |
| Salt | Không | Có, ngẫu nhiên và độc lập | Chống hash trùng và bảng tính sẵn dùng chung |
| Pepper (tùy chọn) | Có | Không nhất thiết | Thêm một bí mật nằm ngoài CSDL bị rò rỉ |
| Tham số chi phí | Không | Có thể thống nhất theo phiên bản cấu hình | Quy định mức tài nguyên cần để thử một ứng viên |

## 5. Thuật toán nào phù hợp để hash mật khẩu?

Các thuật toán dưới đây đều phù hợp hơn hash tổng quát tính toán nhanh, nhưng có đặc tính và giới hạn khác nhau.

| Thuật toán | Đặc tính nổi bật | Điều cần lưu ý |
| --- | --- | --- |
| **Argon2id** | Thiết kế hiện đại, điều chỉnh được thời gian, bộ nhớ và độ song song; cân bằng các dạng tấn công liên quan đến bộ nhớ và kênh kề | Thường là lựa chọn ưu tiên cho ứng dụng mới khi nền tảng và thư viện hỗ trợ |
| **scrypt** | Hàm dẫn xuất khóa tiêu tốn bộ nhớ, có tham số điều chỉnh chi phí | Phương án phù hợp khi không thể sử dụng Argon2id; cần chọn tham số theo ngân sách tài nguyên |
| **bcrypt** | Được hỗ trợ rộng rãi, có tham số `cost` để tăng số vòng xử lý | Có giới hạn đầu vào thường gặp **72 byte**; cách xử lý mật khẩu dài và encoding cần được thư viện quy định rõ, không âm thầm cắt chuỗi |
| **PBKDF2** | Dùng hàm giả ngẫu nhiên dựa trên HMAC với nhiều vòng lặp; có hệ sinh thái và tiêu chuẩn hỗ trợ rộng | Chủ yếu tăng **chi phí CPU**, ít chống lại lợi thế phần cứng song song bằng các thiết kế tiêu tốn bộ nhớ; thường được chọn khi có ràng buộc tương thích/tuân thủ |

Đừng chọn chi phí theo một con số cố định cho mọi hệ thống. Với Argon2id, điều chỉnh `memory_cost`, `time_cost`, `parallelism` sau khi đo trên hạ tầng thật; với bcrypt là `cost`, với PBKDF2 là số vòng lặp. Mức chi phí phải đủ cao để làm chậm thử đoán, nhưng vẫn cho phép hệ thống xử lý lượng đăng nhập hợp lệ khi tải lớn. Các giá trị nên được rà soát và tăng dần khi phần cứng hoặc khuyến nghị bảo mật thay đổi.

Một lưu ý quan trọng: **dẫn xuất khóa từ mật khẩu** và **lưu hash để xác thực mật khẩu** có thể cùng sử dụng KDF như Argon2id/PBKDF2, nhưng mục đích đầu ra khác nhau. Trường hợp cần khóa mã hóa từ mật khẩu người dùng, phải thiết kế riêng cách dùng khóa dẫn xuất, salt, thuật toán mã hóa và bảo vệ tính toàn vẹn; không coi chuỗi hash lưu trong CSDL như một khóa mã hóa dùng chung.

## 6. Ví dụ triển khai: đăng ký, xác minh và nâng cấp hash

Ví dụ Python dưới đây dùng thư viện `argon2-cffi` để minh họa giao diện đúng của **password hashing chuyên dụng**. Tham số `memory_cost=65536` nghĩa là khoảng **64 MiB** cho một lần tính toán, `time_cost=3` là ba lượt xử lý; đây là cấu hình **minh họa**, phải đo tải và điều chỉnh trước khi dùng thực tế.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,   # KiB (64 MiB)
    parallelism=1,
)


def hash_for_registration(password: str) -> str:
    # Thư viện tự tạo salt mới và trả về chuỗi hash có tham số.
    return hasher.hash(password)


def verify_for_login(candidate: str, stored_hash: str) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, candidate)
    except VerifyMismatchError:
        return False, None
    except (VerificationError, InvalidHashError):
        # Dữ liệu hash không hợp lệ hoặc lỗi xác minh: từ chối truy cập.
        # Ghi nhận lỗi nội bộ bằng telemetry an toàn, không log mật khẩu.
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        # Chỉ tính hash mới sau khi đã xác minh mật khẩu thành công.
        return True, hasher.hash(candidate)
    return True, None
```

**Cách tích hợp:** khi đăng ký, lưu kết quả `hash_for_registration` vào cột `password_hash`. Khi đăng nhập, truy xuất hash theo định danh tài khoản và gọi `verify_for_login`. Nếu trả về `(True, new_hash)`, phát hành phiên đăng nhập theo chính sách ứng dụng và cập nhật bản ghi hash sang `new_hash`; nên cập nhật **có điều kiện theo hash cũ** để tránh ghi đè một lần đổi mật khẩu diễn ra đồng thời. Nếu `new_hash` là `None`, không cần ghi lại CSDL. Luồng khôi phục mật khẩu dùng **token đặt lại có thời hạn, một lần dùng**, sau đó tạo hash mới từ mật khẩu mới, chứ không gửi “mật khẩu hiện tại” cho người dùng.

Định dạng hash thường mang theo tham số cũ, nên quá trình nâng cấp có thể diễn ra **dần dần ở lần đăng nhập hợp lệ tiếp theo**. Đối với bản ghi quá cũ hoặc thiếu điều kiện xác minh an toàn, ứng dụng có thể yêu cầu đặt lại mật khẩu. Không được giả định rằng đổi cấu hình mặc định sẽ tự động thay đổi mọi hash đã lưu.

Trong một ứng dụng hoàn chỉnh còn cần xử lý tình huống không tìm thấy tài khoản, lỗi định dạng hash, tính cạnh tranh khi cập nhật dữ liệu và giới hạn tài nguyên khi có nhiều lượt xác minh đồng thời. Đoạn code trên trình bày riêng phần hash/verify, không bao trùm toàn bộ dịch vụ đăng nhập.

## 7. Hash mật khẩu bảo vệ điều gì và không bảo vệ điều gì?

Xét ba tình huống độc lập:

1. **Kẻ tấn công chỉ lấy được bản sao bảng người dùng:** nếu bảng chỉ chứa hash Argon2id đủ mạnh, salt độc lập và mật khẩu người dùng khó đoán, quá trình thử đoán ngoại tuyến khó khăn hơn đáng kể. Tuy nhiên, mật khẩu phổ biến vẫn có thể bị tìm ra.
2. **Kẻ tấn công có thể gửi yêu cầu đăng nhập liên tục:** cần **rate limiting**, cơ chế chống thử đoán tự động và theo dõi dấu hiệu bất thường. Thuật toán hash không tự chặn được các yêu cầu trực tuyến.
3. **Kẻ tấn công chiếm máy chủ ứng dụng hoặc lấy được phiên đăng nhập đang hoạt động:** password hashing không thay thế bảo vệ máy chủ, quản lý phiên, kiểm soát truy cập hoặc xác thực đa yếu tố (MFA).

Các lớp bảo vệ nên kết hợp gồm: TLS/HTTPS để bảo vệ mật khẩu khi truyền; hashing chuyên dụng để hạn chế thiệt hại khi CSDL rò rỉ; giới hạn tốc độ và phòng chống liệt kê tài khoản ở luồng xác thực; MFA ở các tài khoản cần bảo vệ cao; xử lý phiên và đặt lại mật khẩu an toàn. Không ghi mật khẩu vào log, URL, sự kiện phân tích, thông báo lỗi hoặc công cụ theo dõi sự cố.

Ngoài ra, chọn chi phí hash quá cao có thể làm cạn CPU/RAM khi nhiều đăng nhập xảy ra cùng lúc. Việc hiệu chỉnh tham số phải tính cả **tài nguyên tiêu thụ đồng thời**, không chỉ độ trễ của một lần `verify` đơn lẻ.

## 8. Các ngộ nhận và lỗi thiết kế thường gặp

| Ngộ nhận hoặc cách làm sai | Vấn đề | Cách làm đúng |
| --- | --- | --- |
| “Mật khẩu mã hóa bằng AES an toàn hơn hash vì mạnh hơn.” | Ứng dụng có khả năng giải mã toàn bộ mật khẩu nếu khóa bị lộ. | Dùng password hashing khi chỉ cần xác minh, không cần lấy lại bản rõ. |
| “Dùng SHA-256 hai lần là đủ.” | Hash nhanh vẫn cho phép thử số lượng lớn ứng viên. | Dùng Argon2id/scrypt/bcrypt/PBKDF2 với chi phí phù hợp. |
| “Salt phải được giấu kín.” | Salt không phải bí mật; che giấu salt không giải quyết vấn đề dò đoán. | Tạo salt ngẫu nhiên riêng và lưu kèm hash. |
| “Chỉ cần một salt chung cho cả hệ thống.” | Hai mật khẩu giống nhau vẫn có thể tạo cùng hash; tấn công trên nhiều tài khoản dễ tái sử dụng. | Dùng salt khác nhau cho từng bản ghi mật khẩu. |
| “Có hash rồi thì không cần bảo vệ API đăng nhập.” | Kẻ tấn công vẫn có thể thử mật khẩu trực tuyến. | Thêm giới hạn tốc độ, giám sát và bảo vệ phiên. |
| “Hash xong là không bao giờ phải nâng cấp.” | Chi phí phù hợp hôm nay có thể quá thấp sau vài năm. | Lưu định dạng có tham số, tăng chi phí và rehash sau xác minh thành công. |
| “Quên mật khẩu thì đọc lại từ CSDL.” | Đòi hỏi hệ thống lưu bí mật có thể khôi phục. | Phát hành quy trình đặt lại mật khẩu với token an toàn. |

## 9. Tự kiểm tra hiểu biết

**Tình huống A:** hai người dùng chọn cùng mật khẩu nhưng hệ thống dùng Argon2id với hai salt ngẫu nhiên độc lập. Chuỗi hash của họ có cần giống nhau không? **Không.** Salt khác nhau dẫn tới kết quả khác nhau, dù mật khẩu gốc giống nhau.

**Tình huống B:** một đội phát triển thay `SHA256(password)` bằng `SHA256(salt || password)` rồi tuyên bố đã chống được dò đoán ngoại tuyến. Kết luận có đúng không? **Không.** Salt ngăn tái sử dụng hash tính sẵn trên nhiều bản ghi, nhưng không làm mỗi lần tính SHA-256 đủ tốn kém. Cần một thuật toán password hashing chuyên dụng.

**Tình huống C:** một dịch vụ cần lấy lại khóa API của đối tác để gọi API thay mặt người dùng. Có nên chỉ lưu hash của khóa đó không? **Không.** Vì chương trình cần dùng lại giá trị gốc, đây là bài toán lưu bí mật có thể khôi phục; cần mã hóa và quản lý khóa/bí mật phù hợp. Nó khác mục tiêu xác minh mật khẩu đăng nhập của người dùng.

**Tình huống D:** sau khi cấu hình Argon2id tăng chi phí, các bản ghi cũ có tự mạnh lên không? **Không.** Chúng vẫn dùng tham số trong hash cũ cho đến khi được rehash, thường sau lần đăng nhập thành công hoặc một đợt đặt lại mật khẩu có kiểm soát.

Điểm cần ghi nhớ là **mã hóa phục vụ việc giải mã khi được phép; password hashing phục vụ xác minh mà không cần khôi phục mật khẩu**. Chất lượng bảo vệ mật khẩu phụ thuộc đồng thời vào thuật toán chậm phù hợp, salt riêng, tham số chi phí được đo đạc, chính sách mật khẩu và sự an toàn của toàn bộ luồng đăng nhập.
