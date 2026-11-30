# Hoàn thiện hồ sơ password security

## Mục tiêu dự án

Bạn là kỹ sư phụ trách bảo mật tài khoản cho một dịch vụ web có đăng ký, đăng nhập và đặt lại mật khẩu. Nhóm phát triển cần một hồ sơ kỹ thuật đủ rõ để triển khai, vận hành và kiểm tra việc lưu trữ mật khẩu.

Trong dự án này, bạn sẽ đưa ra quyết định về thuật toán băm, tham số chi phí, cấu trúc dữ liệu, luồng xác minh, nâng cấp hash cũ và các kiểm soát bảo vệ đăng nhập. Kết quả là một **hồ sơ password security** có thể bàn giao cho lập trình viên và người vận hành.

Sau khi hoàn thành, bạn cần có thể:

- Giải thích vì sao mật khẩu phải được băm bằng hàm chuyên dụng thay vì mã hóa hoặc SHA-256 thông thường.
- Chọn và biện minh cho Argon2id, bcrypt, scrypt hoặc PBKDF2 theo yêu cầu hệ thống.
- Lưu salt và tham số cùng hash theo định dạng có thể nhận diện và nâng cấp.
- Xây dựng luồng đăng ký, đăng nhập và đổi mật khẩu có kiểm soát.
- Di trú hash cũ khi người dùng đăng nhập thành công mà không cần biết mật khẩu gốc.
- Kiểm thử tính đúng đắn, giới hạn tài nguyên và khả năng xử lý sự cố.

## 1. Bối cảnh và mô hình đe dọa

Giả sử dịch vụ có các chức năng:

1. Người dùng đăng ký bằng email và mật khẩu.
2. Người dùng đăng nhập bằng mật khẩu, có thể kết hợp MFA.
3. Người dùng đổi mật khẩu khi đang đăng nhập.
4. Người dùng đặt lại mật khẩu qua liên kết gửi đến kênh đã xác minh.
5. Hệ thống đang có một số tài khoản cũ dùng bcrypt hoặc PBKDF2; tài khoản mới phải dùng thuật toán hiện tại.

### Tài sản cần bảo vệ

| Tài sản | Rủi ro chính | Yêu cầu |
|---|---|---|
| Mật khẩu người dùng | Lộ qua database, log, trace hoặc bản sao lưu | Không lưu và không ghi log mật khẩu rõ |
| Password hash và salt | Bị đánh cắp rồi dò ngoại tuyến | Dùng hàm băm mật khẩu có chi phí cao, salt riêng từng tài khoản |
| Reset token | Bị lấy cắp để chiếm tài khoản | Token ngẫu nhiên mạnh, dùng một lần, có hạn dùng và chỉ lưu dạng hash |
| Phiên đăng nhập | Bị tái sử dụng sau khi đổi mật khẩu | Có cơ chế thu hồi hoặc tăng phiên bản thông tin xác thực |
| Tài nguyên máy chủ | Bị tiêu hao bởi đăng nhập hàng loạt | Giới hạn tốc độ và số phép băm chạy đồng thời |

### Kịch bản cần xử lý

- Kẻ tấn công lấy được bản sao chỉ đọc của database và thử đoán mật khẩu ngoại tuyến.
- Kẻ tấn công gửi nhiều yêu cầu đăng nhập để đoán mật khẩu trực tuyến hoặc làm cạn CPU/RAM.
- Một hash cũ dùng thuật toán hoặc tham số yếu vẫn còn trong database.
- Một hash bị hỏng, không nhận diện được hoặc có tham số bất thường.
- Người dùng đổi mật khẩu trong lúc một yêu cầu đăng nhập khác đang xác minh hash cũ.
- Reset token bị dùng lại hoặc được gửi cho địa chỉ không tồn tại.

Giả định TLS được bật, quyền truy cập database được giới hạn, secret được quản lý riêng và hệ thống có cơ chế bảo vệ phiên. Password hashing làm giảm thiệt hại khi hash database bị lộ; nó không thay thế các kiểm soát này và không bảo vệ được mật khẩu rõ nếu ứng dụng, thiết bị người dùng hoặc log đã bị xâm nhập.

## 2. Chọn thuật toán và tham số

### Quyết định cho hệ thống

Ưu tiên **Argon2id** cho hash mới. Argon2id kết hợp khả năng chống dò đoán bằng GPU/ASIC nhờ chi phí bộ nhớ với đặc tính giảm rủi ro từ các kiểu tấn công side-channel. Thư viện phải tự sinh salt ngẫu nhiên bằng nguồn an toàn và lưu chuỗi hash theo định dạng PHC.

Bảng dưới đây là điểm khởi đầu cho phòng lab và quá trình benchmark. Đây không phải bộ tham số dùng chung cho mọi máy chủ. Hãy đo trên cấu hình triển khai thật, sau đó chọn mức chi phí phù hợp với ngân sách độ trễ, RAM và lưu lượng đăng nhập.

| Thuật toán | Cấu hình bắt đầu để thử nghiệm | Khi cân nhắc | Điểm cần kiểm tra |
|---|---|---|---|
| Argon2id | memory 64 MiB, time cost 3, parallelism 4, salt 16 byte, output 32 byte | Lựa chọn mặc định cho hệ thống mới khi thư viện hỗ trợ | RAM tiêu thụ theo số phép băm đồng thời; độ trễ p95 |
| scrypt | N = 2^17, r = 8, p = 1 | Khi cần hàm băm memory-hard và môi trường chưa hỗ trợ Argon2id | Bộ nhớ tăng theo N và r; giới hạn đồng thời |
| bcrypt | Cost 12 làm mốc benchmark | Tương thích với hệ thống cũ hoặc thư viện chỉ hỗ trợ bcrypt | Giới hạn đầu vào 72 byte của bcrypt; cost càng cao thì thời gian càng tăng |
| PBKDF2-HMAC-SHA-256 | 600.000 vòng làm mốc benchmark | Môi trường cần triển khai theo yêu cầu tương thích hoặc tiêu chuẩn đã chọn | PBKDF2 chủ yếu tăng chi phí CPU; lưu số vòng và salt cùng hash |

Một vài nguyên tắc bắt buộc:

- Không dùng MD5, SHA-1 hoặc SHA-256 trực tiếp để lưu mật khẩu. Đây là các hàm băm nhanh, phù hợp với mục đích khác và giúp kẻ tấn công thử được rất nhiều phỏng đoán mỗi giây.
- Không mã hóa mật khẩu bằng khóa có thể giải mã lại. Hệ thống xác minh cần so khớp bằng password hash.
- Mỗi mật khẩu phải có salt ngẫu nhiên riêng. Không tự tạo salt từ email, user ID, thời gian hoặc một giá trị cố định dùng chung.
- Để thư viện sinh salt và tạo chuỗi hash chuẩn. Không tự cắt ghép chuỗi hash theo định dạng riêng nếu thư viện đã cung cấp định dạng có thể tự mô tả.
- Tham số chi phí phải được lưu trong chuỗi hash hoặc metadata phiên bản tương ứng để có thể xác minh và nâng cấp về sau.
- Pepper có thể bổ sung một lớp bảo vệ nếu được quản lý trong secret manager/HSM tách khỏi database. Pepper không thay thế salt; cần có kế hoạch phiên bản và xoay khóa trước khi bật.

Ví dụ chuỗi Argon2id theo định dạng PHC có cấu trúc như sau:

~~~text
$argon2id$v=19$m=65536,t=3,p=4$<salt-base64>$<hash-base64>
~~~

Chuỗi này cho biết thuật toán, phiên bản, tham số, salt và kết quả hash. Giá trị trong dấu ngoặc nhọn chỉ là chỗ giữ chỗ, không phải hash hợp lệ để dùng trong hệ thống.

### Benchmark trước khi chốt

Chạy benchmark trên máy có cấu hình gần môi trường production và ghi lại:

- Phiên bản runtime, thư viện, loại CPU và lượng RAM.
- Thời gian trung vị và p95 cho một lần hash và một lần verify.
- RAM tiêu thụ khi chạy 1, 5, 10 và số lượng yêu cầu đồng thời dự kiến.
- Tỷ lệ lỗi hoặc timeout khi tải tăng.
- Độ trễ đăng nhập tổng thể khi kết hợp rate limit, truy vấn database và MFA.

Chọn tham số sao cho một lần xác minh đủ tốn kém để làm chậm việc dò ngoại tuyến, nhưng máy chủ vẫn xử lý được lưu lượng hợp lệ. Đặt giới hạn số phép băm đồng thời; nếu chỉ tăng tham số mà không tính RAM và concurrency, hệ thống có thể tự gây từ chối dịch vụ.

## 3. Thiết kế dữ liệu lưu trữ

Một bản ghi tài khoản có thể chứa các trường sau:

| Trường | Kiểu gợi ý | Mục đích |
|---|---|---|
| user_id | UUID hoặc khóa chính hiện có | Định danh tài khoản |
| password_hash | Text | Chuỗi hash tự mô tả, gồm thuật toán, salt và tham số |
| password_changed_at | Timestamp | Thời điểm người dùng đặt mật khẩu gần nhất |
| hash_updated_at | Timestamp | Thời điểm hash được tạo hoặc nâng cấp gần nhất |
| auth_version | Integer | Phiên bản thông tin xác thực để thu hồi phiên khi cần |
| password_reset_required | Boolean | Đánh dấu tài khoản cần đặt lại mật khẩu |

Không cần thêm cột salt riêng nếu định dạng hash do thư viện sử dụng đã chứa salt. Tránh lưu mật khẩu rõ, mật khẩu đã mã hóa có thể giải mã, câu hỏi bảo mật dạng rõ hoặc bản sao mật khẩu trong log.

Ví dụ một bản ghi minh họa:

~~~json
{
  "user_id": "9d9b1d3c-7e2c-4d3e-9f4c-2f8a4f1a1001",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$<salt>$<digest>",
  "password_changed_at": "2026-11-01T10:00:00Z",
  "hash_updated_at": "2026-11-01T10:00:00Z",
  "auth_version": 4,
  "password_reset_required": false
}
~~~

Đây là dữ liệu giả lập để minh họa cấu trúc. Khi triển khai, dùng giá trị hash do thư viện sinh ra và lưu timestamp theo chuẩn thống nhất.

## 4. Triển khai hash và xác minh

Ví dụ sau dùng Python với hai thư viện:

- **argon2-cffi** để tạo và xác minh Argon2id.
- **bcrypt** để minh họa xác minh hash bcrypt cũ trong giai đoạn di trú.

Cài thư viện trong môi trường dự án bằng trình quản lý dependency đang sử dụng. Khóa phiên bản đã kiểm thử trong lockfile.

### 4.1. Tạo hash mới

~~~python
from argon2 import PasswordHasher, Type

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # KiB, tương đương 64 MiB
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_hash(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("password must be a string")

    # Giới hạn đầu vào là chính sách bảo vệ tài nguyên của ví dụ.
    # Không cắt ngắn mật khẩu vì sẽ làm thay đổi thông tin xác thực.
    if len(password.encode("utf-8")) > 1024:
        raise ValueError("password is too long")

    # Thư viện tự sinh salt ngẫu nhiên cho từng lần gọi.
    return password_hasher.hash(password)
~~~

Hai lần gọi với cùng một mật khẩu phải tạo ra hai chuỗi hash khác nhau do salt khác nhau. Cả hai chuỗi vẫn phải xác minh được cùng mật khẩu gốc.

Không tự trim hoặc chuyển đổi chữ hoa/thường của mật khẩu. Nếu sản phẩm quyết định chuẩn hóa Unicode, quyết định đó phải được thiết kế nhất quán từ lúc tạo mật khẩu đến lúc xác minh và phải được áp dụng tương thích với dữ liệu cũ.

### 4.2. Xác minh và nâng cấp tham số Argon2id

~~~python
from argon2.exceptions import InvalidHashError, VerificationError

def verify_argon2id(password: str, stored_hash: str):
    try:
        password_hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False, None

    replacement_hash = None
    if password_hasher.check_needs_rehash(stored_hash):
        replacement_hash = password_hasher.hash(password)

    return True, replacement_hash
~~~

Thư viện xử lý việc đọc salt và tham số từ chuỗi hash đã lưu. Khi xác minh thành công, **check_needs_rehash** cho biết hash hiện tại có cần nâng cấp theo cấu hình mới hay không. Chỉ tạo hash thay thế sau khi mật khẩu đã được xác minh.

Không so sánh chuỗi hash mới với chuỗi hash cũ để xác minh: salt ngẫu nhiên khiến chúng khác nhau. Hãy dùng hàm verify của thư viện.

### 4.3. Xác minh bcrypt cũ trong giai đoạn di trú

Ví dụ sau cho thấy cách giữ bộ xác minh bcrypt tạm thời. Mọi mật khẩu được xác minh thành công bằng bcrypt sẽ được băm lại bằng Argon2id.

~~~python
import bcrypt

def verify_legacy_bcrypt(password: str, stored_hash: str):
    password_bytes = password.encode("utf-8")

    # bcrypt chỉ xử lý tối đa 72 byte đầu vào.
    # Với đầu vào dài hơn, yêu cầu đặt lại mật khẩu để tránh nâng cấp
    # một thông tin xác thực có ngữ nghĩa không rõ ràng.
    if len(password_bytes) > 72:
        return False, None, "RESET_REQUIRED"

    try:
        valid = bcrypt.checkpw(
            password_bytes,
            stored_hash.encode("ascii"),
        )
    except (ValueError, TypeError):
        return False, None, "INVALID_HASH"

    if not valid:
        return False, None, "INVALID_PASSWORD"

    return True, password_hasher.hash(password), "UPGRADED"
~~~

Trong hệ thống thật, bộ định tuyến xác minh cần nhận diện định dạng hash bằng prefix hoặc metadata đã được kiểm soát. Không cho client gửi tên thuật toán hay tham số để quyết định cách xác minh.

Với hash bcrypt cũ, hãy xác minh chính xác theo hành vi của phiên bản thư viện và hệ thống đã tạo hash đó. Nếu hệ thống cũ từng cắt đầu vào ở 72 byte, cần kiểm tra riêng khả năng tương thích và chính sách buộc reset. Không tự động băm lại một chuỗi hash cũ như thể nó là mật khẩu gốc.

### 4.4. Quy tắc xử lý kết quả xác minh

| Kết quả | Xử lý |
|---|---|
| Hash hiện tại hợp lệ, đúng mật khẩu | Cho phép bước tiếp theo của đăng nhập; nâng cấp hash nếu cần |
| Hash hiện tại hợp lệ, sai mật khẩu | Từ chối đăng nhập và tăng bộ đếm giới hạn tốc độ |
| Hash cũ hợp lệ, đúng mật khẩu | Tạo Argon2id mới rồi cập nhật có điều kiện |
| Hash sai định dạng hoặc thuật toán không hỗ trợ | Ghi nhận sự kiện kỹ thuật an toàn, không cho đăng nhập; đưa tài khoản vào luồng phục hồi phù hợp |
| Tài khoản được đánh dấu reset bắt buộc | Yêu cầu hoàn tất luồng đặt lại mật khẩu |
| Database cập nhật hash thất bại | Không giả vờ đã nâng cấp; xử lý lỗi theo chính sách và không ghi đè hash mới hơn |

Khi cập nhật hash sau đăng nhập, dùng transaction hoặc cập nhật có điều kiện theo hash cũ, ví dụ:

~~~sql
UPDATE users
SET password_hash = :new_hash,
    hash_updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND password_hash = :old_hash;
~~~

Nếu số dòng cập nhật bằng 0, dữ liệu đã thay đổi bởi một yêu cầu khác. Đọc lại bản ghi và xác minh trạng thái hiện tại trước khi tiếp tục; tuyệt đối không ghi đè một mật khẩu mới vừa được người dùng đặt.

## 5. Hoàn thiện các luồng tài khoản

### Đăng ký

1. Kiểm tra đầu vào theo chính sách độ dài và giới hạn request.
2. Cho phép passphrase dài và ký tự Unicode; không cắt ngắn mật khẩu.
3. Từ chối mật khẩu nằm trong danh sách mật khẩu phổ biến hoặc đã bị lộ theo nguồn kiểm tra được phê duyệt.
4. Tạo Argon2id hash bằng salt ngẫu nhiên của thư viện.
5. Lưu hash và timestamp trong transaction.
6. Không ghi mật khẩu, reset token hoặc hash đầy đủ vào log.

### Đăng nhập

1. Chuẩn hóa định danh tài khoản theo quy tắc đã công bố; không tự chuẩn hóa mật khẩu.
2. Áp dụng rate limit theo tài khoản và nguồn gửi yêu cầu. Dùng thêm giới hạn tổng thể để giảm tấn công phân tán.
3. Lấy password hash từ database và xác minh bằng thuật toán được nhận diện từ bản ghi.
4. Trả thông báo chung cho trường hợp tài khoản không tồn tại và mật khẩu sai để giảm khả năng dò tài khoản.
5. Nếu xác minh hash cũ thành công, tạo hash Argon2id và cập nhật có điều kiện.
6. Hoàn tất MFA nếu tài khoản yêu cầu, sau đó tạo phiên mới và xoay session identifier.
7. Ghi log sự kiện thành công/thất bại cùng mã tương quan và thông tin cần thiết; không ghi thông tin bí mật.

Không chạy một lượng hash không giới hạn cho mọi request. Có thể dùng một hash giả với chi phí tương đương khi tài khoản không tồn tại để giảm chênh lệch thời gian, nhưng phải benchmark và giới hạn concurrency để tránh biến biện pháp này thành điểm gây cạn tài nguyên.

### Đổi mật khẩu khi đang đăng nhập

- Yêu cầu xác minh mật khẩu hiện tại hoặc một bước xác thực mạnh tương đương.
- Kiểm tra mật khẩu mới theo chính sách và danh sách mật khẩu bị chặn.
- Tạo hash mới bằng cấu hình hiện tại.
- Cập nhật hash, **password_changed_at** và tăng **auth_version** trong cùng transaction.
- Thu hồi các phiên khác theo chính sách sản phẩm; phiên hiện tại cần được xoay hoặc xác thực lại.

### Đặt lại mật khẩu

- Tạo token bằng bộ sinh số ngẫu nhiên mật mã, đủ dài và khó đoán (ví dụ 32 byte ngẫu nhiên).
- Chỉ lưu hash của token trong database; token rõ chỉ xuất hiện trong liên kết gửi qua kênh đã xác minh.
- Token phải có hạn dùng, chỉ dùng một lần và được tiêu thụ nguyên tử khi đặt lại thành công.
- Phản hồi yêu cầu reset nên tránh tiết lộ email có tồn tại hay không.
- Sau khi đặt mật khẩu mới, tạo Argon2id hash, tăng **auth_version**, vô hiệu hóa reset token còn hiệu lực và thu hồi phiên cũ theo chính sách.
- Không gửi mật khẩu mới qua email hoặc kênh hỗ trợ.

Reset token có entropy cao là bearer token ngẫu nhiên; lưu hash nhanh của token có thể phù hợp vì không gian tìm kiếm quá lớn. Quy tắc này không áp dụng cho mật khẩu do con người chọn, vốn cần hàm băm mật khẩu chuyên dụng.

## 6. Kế hoạch di trú hash cũ

Di trú theo từng tài khoản giúp tránh phải yêu cầu toàn bộ người dùng đổi mật khẩu cùng lúc.

| Giai đoạn | Việc thực hiện | Bằng chứng cần lưu |
|---|---|---|
| 1. Kiểm kê | Phân loại prefix, thuật toán, phiên bản thư viện và tham số hash hiện có | Số lượng bản ghi theo thuật toán/phiên bản, không kèm mật khẩu |
| 2. Chuẩn bị | Triển khai bộ xác minh tương thích cho từng định dạng cũ đã xác nhận | Kiểm thử fixture hash cũ hợp lệ và không hợp lệ |
| 3. Chuyển đổi | Chỉ khi đăng nhập thành công, băm mật khẩu vừa xác minh bằng Argon2id | Số hash đã nâng cấp và số lỗi cập nhật |
| 4. Phục hồi | Đưa hash hỏng, không hỗ trợ hoặc trường hợp không thể xác minh an toàn vào luồng reset | Số tài khoản cần reset và trạng thái xử lý |
| 5. Theo dõi | Đo số tài khoản còn dùng từng thuật toán cũ | Dashboard số lượng theo thuật toán, không có dữ liệu bí mật |
| 6. Kết thúc | Gỡ bộ xác minh cũ khi không còn bản ghi cần hỗ trợ hoặc sau hạn chuyển đổi đã công bố | Biên bản kết thúc và kiểm tra số dư bằng 0 |

Nguyên tắc di trú:

- Không thể chuyển đổi một hash cũ sang Argon2id nếu không có mật khẩu rõ. Chờ lần đăng nhập thành công hoặc yêu cầu reset.
- Không dùng hash cũ làm đầu vào để tạo hash mới; cách đó tạo một lớp hash lồng nhau và vẫn giữ nguyên điểm yếu của mật khẩu gốc.
- Hash chỉ được cập nhật sau khi xác minh thành công.
- Cập nhật bằng điều kiện theo giá trị hash cũ để tránh ghi đè thay đổi đồng thời.
- Nếu dùng pepper, ghi nhận phiên bản pepper và lập kế hoạch xoay khóa. Không lưu pepper trong cùng database với hash.
- Không xóa bộ xác minh cũ trước khi đã thống kê, xử lý và kiểm tra các tài khoản còn phụ thuộc.

## 7. Kiểm soát vận hành và giám sát

### Giới hạn tài nguyên

Argon2id và scrypt tiêu thụ RAM có chủ đích. Nếu một lần hash dùng 64 MiB thì 100 phép hash đồng thời có thể cần khoảng 6,4 GiB chỉ cho phần bộ nhớ thuật toán, chưa tính ứng dụng và hệ điều hành. Vì vậy:

- Đặt giới hạn số tác vụ hash đồng thời theo ngân sách RAM thực tế.
- Giới hạn tốc độ đăng nhập theo tài khoản, IP và toàn hệ thống.
- Áp dụng timeout, hàng đợi có giới hạn và cơ chế từ chối tải có kiểm soát.
- Không để người dùng điều khiển memory cost, time cost hoặc số vòng lặp.
- Benchmark lại khi đổi runtime, thư viện, CPU hoặc cấu hình máy chủ.

### Log và cảnh báo

Có thể ghi nhận: kết quả đăng nhập, mã lỗi nội bộ, thuật toán hash được dùng, số lần nâng cấp hash, độ trễ p50/p95, số request bị rate limit và số reset token hết hạn.

Không ghi nhận: mật khẩu, token rõ, cookie/session secret, pepper, hoặc toàn bộ password hash. Nếu cần điều tra một bản ghi, dùng user ID nội bộ và quyền truy cập có kiểm soát.

Cảnh báo khi:

- Tỷ lệ đăng nhập thất bại tăng đột biến.
- Số request bị rate limit hoặc số lần khóa tạm thời tăng cao.
- Độ trễ p95 của verify vượt ngưỡng vận hành.
- RAM hoặc độ dài hàng đợi hash tiến gần giới hạn.
- Số hash dùng thuật toán cũ không giảm theo kế hoạch.
- Có nhiều hash sai định dạng hoặc lỗi xác minh bất thường.

## 8. Kế hoạch kiểm thử

Thực hiện kiểm thử ở môi trường không chứa mật khẩu thật. Dùng fixture hash giả lập và tài khoản kiểm thử.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Tạo hash hai lần cho cùng một mật khẩu | Hai hash khác nhau do salt riêng |
| T02 | Xác minh đúng mật khẩu Argon2id | Thành công |
| T03 | Xác minh sai mật khẩu | Thất bại, không tạo phiên |
| T04 | Hash có tham số cũ nhưng mật khẩu đúng | Thành công và sinh hash mới nếu cần |
| T05 | Hash Argon2id sai định dạng | Thất bại an toàn, không làm tiến trình crash |
| T06 | Hash bcrypt cũ hợp lệ và mật khẩu đúng | Thành công, tạo hash Argon2id mới |
| T07 | Hash bcrypt với mật khẩu đầu vào vượt 72 byte | Chuyển sang yêu cầu reset theo chính sách di trú |
| T08 | Hash dùng thuật toán không hỗ trợ | Không xác minh bằng fallback tùy tiện; yêu cầu phục hồi |
| T09 | Hai yêu cầu đồng thời cùng nâng cấp một hash | Không ghi đè thay đổi mật khẩu mới hơn |
| T10 | Đăng nhập tài khoản không tồn tại và tài khoản sai mật khẩu | Thông báo bên ngoài không tiết lộ tài khoản tồn tại |
| T11 | Gửi nhiều lần đăng nhập sai | Rate limit được kích hoạt |
| T12 | Reset token đã hết hạn hoặc đã dùng | Bị từ chối |
| T13 | Kiểm tra log sau đăng ký, đăng nhập và reset | Không có mật khẩu, token rõ hoặc hash đầy đủ |
| T14 | Tải đồng thời ở mức dự kiến | Độ trễ và RAM nằm trong ngân sách đã định |

### Kiểm tra hiệu năng

Đặt ngưỡng trước khi chạy thử, ví dụ p95 verify không vượt ngân sách độ trễ đăng nhập của sản phẩm và RAM không vượt giới hạn của nhóm dịch vụ. Chạy ở mức tải bình thường, tải đỉnh dự kiến và tải vượt ngưỡng để xác nhận hệ thống từ chối có kiểm soát. Ghi lại cấu hình và kết quả để có thể so sánh sau này.

## 9. Các bước thực hiện và sản phẩm bàn giao

Thực hiện dự án theo thứ tự:

1. **Viết quyết định bảo mật:** mô tả tài sản, kịch bản tấn công, thuật toán được chọn và lý do.
2. **Chốt tham số:** chạy benchmark, ghi nhận độ trễ/RAM và chọn giới hạn concurrency.
3. **Thiết kế lưu trữ:** xác định schema, định dạng hash, timestamp và cơ chế thu hồi phiên.
4. **Triển khai:** hoàn thành tạo hash, xác minh, đăng ký, đăng nhập, đổi mật khẩu và reset.
5. **Di trú:** hỗ trợ xác minh định dạng cũ đã kiểm kê, nâng cấp khi đăng nhập thành công và xử lý tài khoản cần reset.
6. **Kiểm thử:** chạy các trường hợp T01–T14, kiểm tra tải và rà soát log.
7. **Bàn giao:** điền hồ sơ dưới đây, đính kèm kết quả benchmark và bằng chứng kiểm thử.

### Mẫu hồ sơ password security

Sao chép mẫu này vào tài liệu bàn giao của dự án và điền bằng kết quả thực tế:

~~~markdown
# Password Security Dossier

## Phạm vi
- Dịch vụ:
- Môi trường:
- Chủ sở hữu:
- Ngày đánh giá:

## Mô hình đe dọa
- Tài sản:
- Kịch bản tấn công:
- Giả định và giới hạn:

## Quyết định thuật toán
- Thuật toán cho hash mới:
- Thư viện và phiên bản:
- Memory cost:
- Time cost:
- Parallelism:
- Salt length:
- Hash length:
- Lý do chọn:

## Kết quả benchmark
- Cấu hình máy:
- Verify p50:
- Verify p95:
- RAM ở tải dự kiến:
- Giới hạn hash đồng thời:
- Ngưỡng cảnh báo:

## Lưu trữ và luồng xác thực
- Định dạng password_hash:
- Trường metadata:
- Rate limit:
- MFA:
- Quy tắc thu hồi phiên:
- Quy trình reset:

## Di trú
- Các định dạng cũ:
- Số tài khoản theo định dạng:
- Quy tắc nâng cấp:
- Tài khoản cần reset:
- Điều kiện gỡ verifier cũ:

## Kiểm thử và vận hành
- Kết quả T01–T14:
- Kết quả kiểm thử tải:
- Log đã rà soát:
- Cảnh báo đã cấu hình:
- Vấn đề còn mở:
- Người phê duyệt:
~~~

## 10. Tiêu chí nghiệm thu

Hồ sơ được xem là hoàn thành khi đáp ứng tất cả điều kiện sau:

- [ ] Có mô hình đe dọa và xác định rõ tài sản cần bảo vệ.
- [ ] Chọn thuật toán phù hợp, ghi rõ lý do và tham số đã benchmark.
- [ ] Hash mới dùng salt ngẫu nhiên riêng cho từng mật khẩu.
- [ ] Chuỗi hash hoặc metadata lưu đủ thông tin để nhận diện thuật toán và tham số.
- [ ] Không lưu mật khẩu rõ, không dùng hash nhanh thông thường và không có đường giải mã mật khẩu.
- [ ] Luồng đăng nhập xử lý hash sai định dạng, mật khẩu sai và tài khoản không tồn tại an toàn.
- [ ] Hash cũ chỉ được nâng cấp sau khi xác minh thành công; cập nhật không ghi đè mật khẩu mới hơn.
- [ ] Luồng đổi/reset mật khẩu có token dùng một lần, thời hạn và cơ chế thu hồi phiên.
- [ ] Có rate limit và giới hạn concurrency cho tác vụ băm.
- [ ] Các kiểm thử T01–T14 có kết quả và bằng chứng.
- [ ] Mẫu Password Security Dossier đã được điền bằng số liệu thực tế và có người chịu trách nhiệm.

Nếu một tiêu chí chưa đạt, ghi rõ nguyên nhân, tác động, biện pháp khắc phục, người phụ trách và thời hạn xử lý. Không đánh dấu nghiệm thu chỉ dựa trên việc mã nguồn đã chạy thành công; cần có kết quả kiểm thử và benchmark tương ứng.

