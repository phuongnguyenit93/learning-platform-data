# Giới hạn của constant-time trong xác minh mật khẩu

## 1. Vấn đề: một phép so sánh an toàn không làm toàn bộ đăng nhập an toàn

Trong chương **Timing và constant-time**, bài **“Giới hạn của constant-time”** trả lời câu hỏi thực tế: **Nếu hệ thống đã dùng phép so sánh digest có thời gian không phụ thuộc nội dung bí mật, liệu luồng đăng nhập đã hết rủi ro tấn công qua thời gian chưa?**

**Chưa.** Một hàm so sánh *timing-safe* chỉ giảm rò rỉ trong **phạm vi hoạt động mà hàm đó thực hiện**. Từ lúc request đến máy chủ cho đến khi cấp phiên còn rất nhiều bước: tìm tài khoản, kiểm tra trạng thái, đọc hash, parse metadata, dẫn xuất khóa bằng password KDF, xử lý exception, kiểm tra MFA/rủi ro, truy cập DB, gọi dịch vụ bên ngoài và gửi phản hồi. Những bước này có thể có độ trễ khác nhau vì **dữ liệu hoặc trạng thái cần bảo vệ**, dù câu lệnh so sánh digest cuối cùng đã dùng đúng API.

Nội dung nằm trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**: lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt và PBKDF2**, sử dụng salt, hiệu chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Constant-time là **một lớp kiểm soát rò rỉ**, không thay thế các thành phần đó.

Sau bài này, người học có thể:

1. Giải thích chính xác ý nghĩa và phạm vi của một phép so sánh *constant-time*.
2. Nhận biết khác biệt giữa rò rỉ ở phép so sánh digest và rò rỉ của **toàn API xác thực**.
3. Dùng đúng API `hmac.compare_digest` hoặc verifier của thư viện password hashing, không tự viết so sánh nhạy cảm.
4. Phân tích nhánh **tài khoản tồn tại/không tồn tại**, hash có cost khác nhau, trạng thái MFA, lỗi parse và timeout.
5. Thiết kế kiểm soát tài nguyên KDF, chống *user enumeration* và xử lý lỗi không lộ bí mật.
6. Lập kế hoạch kiểm thử timing leakage một cách có phương pháp, không coi một lần benchmark là chứng minh tuyệt đối.

## 2. Constant-time thật sự có nghĩa gì?

### 2.1. Mục tiêu là không để thông tin bí mật điều khiển hành vi quan sát được

Trong lập trình mật mã, một thuật toán hoặc thao tác được gọi là **constant-time** theo mô hình bảo mật nhất định khi luồng điều khiển và cách truy cập dữ liệu liên quan không tiết lộ những giá trị được xem là bí mật. Với phép so sánh hai chuỗi byte **cùng độ dài cố định**, mục tiêu là tránh dừng ngay tại byte đầu tiên khác nhau.

Đoạn mã dưới đây có mô hình **dừng sớm**:

```python
# MÃ GIẢ SAI CHO VIỆC SO SÁNH DỮ LIỆU BÍ MẬT
def early_exit_equal(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    for index in range(len(a)):
        if a[index] != b[index]:
            return False
    return True
```

Nếu byte đầu khác nhau, chỉ một vòng lặp được thực hiện; nếu chỉ byte cuối khác nhau, số vòng lặp nhiều hơn. Sự khác biệt về công việc có thể làm lộ vị trí khác biệt qua các phép đo thời gian trong những bối cảnh có đủ độ nhạy và số lần quan sát.

Sử dụng một hàm so sánh chuyên dụng:

```python
import hmac

left = bytes.fromhex("00112233445566778899aabbccddeeff")
same = bytes.fromhex("00112233445566778899aabbccddeeff")
other = bytes.fromhex("00112233445566778899aabbccddee00")

assert hmac.compare_digest(left, same)
assert not hmac.compare_digest(left, other)
```

**Phạm vi cam kết:** `compare_digest` giảm rủi ro rò rỉ thời gian do **nội dung của hai byte string trong thao tác so sánh**, không bảo đảm mọi bước trước và sau nó có thời gian hoặc đường thực thi giống nhau.

### 2.2. “Constant” không nhất thiết là đúng một số nano-giây

Thời gian thực thi có thể dao động do:

- Lập lịch CPU, thay đổi tần số và tranh chấp tài nguyên.
- Cache và băng thông bộ nhớ.
- Garbage collector hoặc trình thông dịch.
- Ảo hóa, container quota và hệ điều hành.
- Độ trễ DB, network, proxy và dịch vụ khác.

Vì thế, mục tiêu bảo mật không phải tuyên bố **mọi request chạy chính xác 180 ms**, mà là hạn chế mức độ **các giá trị bí mật ảnh hưởng có hệ thống đến hành vi quan sát được**, theo mô hình tấn công phù hợp.

Không được lấy chữ “constant-time” của một hàm để khẳng định một hệ thống tuyệt đối miễn nhiễm side-channel ở mọi vi kiến trúc hoặc môi trường triển khai.

### 2.3. Những tham số nào được phép ảnh hưởng thời gian?

Cần xác định **điều gì là bí mật** trong mô hình đe dọa. Ví dụ:

| Giá trị hoặc thuộc tính | Có nhất thiết phải che bằng constant-time không? | Lưu ý |
|---|---|---|
| Nội dung digest cần so khớp | Nên tránh nhánh dừng sớm theo byte digest bí mật | Dùng thư viện/primitive phù hợp |
| Nội dung của khóa HMAC/token bí mật | Đặc biệt cần so sánh và xử lý side-channel cẩn trọng | Không dùng toán tử/loop tự viết có rò rỉ |
| Độ dài của hai buffer ở API compare | Nhiều API vẫn cần kiểm tra kiểu và độ dài | Không tự suy rằng độ dài cũng được che |
| Số vòng PBKDF2 hoặc cost bcrypt trong stored hash | Thường là metadata công khai của record, nhưng có thể tiết lộ trạng thái/tuổi credential | Không làm lộ thông tin tài khoản theo đường timing |
| Tài khoản có tồn tại hay không | Có thể là dữ liệu cần bảo vệ khỏi người chưa xác thực | Xem xét enumeration qua thông báo và timing |
| Mật khẩu ứng viên vừa được người gửi request cung cấp | Bên gửi đã biết nội dung mình gửi | Vẫn phải bảo vệ trong log, bộ nhớ và các kênh khác |

Một hệ thống phải xác định rõ **bí mật cần bảo vệ** và **bề mặt quan sát của đối thủ** trước khi chọn biện pháp. Không phải mọi phép xử lý đều cần “bằng thời gian”, nhưng các nhánh theo trạng thái tài khoản có thể tạo thông tin phụ không mong muốn.

## 3. Hai tầng rò rỉ khác nhau

Có thể chia bề mặt timing thành hai tầng.

**Tầng A — thao tác mật mã cục bộ:** phép so sánh digest, xử lý MAC, thuật toán xác minh một giá trị bí mật hoặc đường chạy bên trong thư viện. Ở đây, một primitive constant-time đúng loại có tác dụng trực tiếp.

**Tầng B — quy trình ứng dụng:** đọc DB, tìm tài khoản, chọn hash/KDF, kiểm tra quota, khóa tài khoản, MFA, log, phát hành cookie, gọi API ngoài, ném exception và trả HTTP. Một hàm so sánh timing-safe **không tự che được** chênh lệch do các bước này.

```mermaid
flowchart TD
    A["HTTP login request"]
    B["Anti-abuse / validate input"]
    C["Lookup user + credential"]
    D{"Có tài khoản?"}
    E["Không có record hoặc dùng dummy hash"]
    F["Có stored hash thật"]
    G["Đọc scheme/cost, kiểm tra giới hạn"]
    H["Password KDF / verify"]
    I["So sánh digest timing-safe"]
    J["MFA, trạng thái tài khoản, session"]
    K["HTTP response"]
    A --> B --> C --> D
    D -- "Không" --> E --> G
    D -- "Có" --> F --> G
    G --> H --> I --> J --> K
```

Sơ đồ cố ý đặt phép so sánh ở gần cuối. **Ngay cả khi I hoàn toàn constant-time, các bước C, D, G, H, J và K vẫn có thể khác nhau.**

Với nhiều thư viện Argon2id/bcrypt, việc dẫn xuất và so sánh digest được gói trong một API `verify`, không có hai bước mà ứng dụng cần tự tách như sơ đồ khái niệm. Khi thiết kế thực tế, **ưu tiên API verify chính thức**.

## 4. Giới hạn số 1: dữ liệu có độ dài hoặc kiểu khác nhau

### 4.1. Hàm timing-safe vẫn có thể tiết lộ độ dài

Ví dụ với Python, `hmac.compare_digest` được thiết kế để giảm khác biệt thời gian phụ thuộc **nội dung**, nhưng tài liệu của nó không hứa che mọi khác biệt liên quan **độ dài hoặc kiểu** của đối số.

Điều này có nghĩa:

- Phải dùng hai giá trị thuộc loại dữ liệu tương thích, ưu tiên **bytes** đối với digest.
- Nên dùng các digest có **độ dài cố định** và đã được kiểm tra.
- Nếu stored digest bị thiếu hoặc sai định dạng, không gọi API như thể đó là digest hợp lệ.
- Không diễn giải việc kiểm tra độ dài trước compare là một phép so sánh constant-time của toàn bộ request.

Ví dụ ở tầng primitive:

```python
import hmac

def equal_fixed_digest(actual: bytes, expected: bytes) -> bool:
    # Giả định scheme có digest 32 byte cố định.
    if not isinstance(actual, bytes) or not isinstance(expected, bytes):
        return False
    if len(actual) != 32 or len(expected) != 32:
        return False

    return hmac.compare_digest(actual, expected)
```

Đây là cách kiểm tra **kiểu và độ dài** trước khi so sánh digest. Nó **không** che thời gian khác biệt nếu record sai định dạng; lỗi record cần được xử lý an toàn ở tầng ứng dụng.

### 4.2. Node.js: timingSafeEqual cũng yêu cầu đầu vào phù hợp

Ở Node.js, `crypto.timingSafeEqual(a, b)` có API cho phép so sánh hai buffer/typed-array tương thích, và yêu cầu hai đầu vào có **cùng độ dài byte**. Hàm có thể ném lỗi nếu độ dài khác. Cần xử lý điều kiện đó trước và không để một exception trở thành đường phản hồi tiết lộ dữ liệu.

Ví dụ minh họa cho **digest 32 byte**, không phải một luồng login hoàn chỉnh:

```javascript
const { timingSafeEqual } = require("node:crypto");

function equalDigest32(actual, expected) {
  if (!Buffer.isBuffer(actual) || !Buffer.isBuffer(expected)) {
    return false;
  }
  if (actual.length !== 32 || expected.length !== 32) {
    return false;
  }
  return timingSafeEqual(actual, expected);
}
```

**Không tự tạo “miếng đệm” để làm hai chuỗi mật khẩu thô dài bằng nhau** rồi gọi timingSafeEqual: điều đó không thay thế password KDF và có thể biến đổi ngữ nghĩa mật khẩu. Việc cố giấu chiều dài bằng cách tự viết adapter còn có thể tạo side-channel khác.

### 4.3. Constant-time không đảm bảo chuỗi và Unicode được xử lý nhất quán

Nếu nơi tạo hash dùng UTF-8 nhưng đường verify âm thầm `trim()`, chuẩn hóa Unicode hoặc dùng encoding khác, digest sẽ thay đổi hoặc hai mật khẩu khác nhau trở nên tương đương. So sánh cuối cùng timing-safe **không sửa được sai lầm xử lý đầu vào**.

- Xác định rõ chính sách encoding trước khi KDF.
- Không tự bỏ dấu cách, viết thường hoặc chuẩn hóa Unicode nếu scheme tạo hash ban đầu không làm vậy.
- Khi đổi quy tắc, giữ metadata/version và kiểm thử hash legacy.
- Với bcrypt, lưu ý nhiều triển khai chỉ xử lý tối đa **72 byte** đầu vào hoặc từ chối vượt ngưỡng; constant-time compare không khôi phục suffix từng bị bỏ qua.

## 5. Giới hạn số 2: thời gian tìm tài khoản khác nhau

Giả sử ứng dụng có logic đơn giản sau:

```text
# MÃ GIẢ CÓ NGUY CƠ LIỆT KÊ TÀI KHOẢN
record = database.find_user(identifier)
if record is None:
    return "Sai thông tin đăng nhập"

matches = password_library.verify(record.hash, candidate_password)
if not matches:
    return "Sai thông tin đăng nhập"
```

Dù **hai nhánh trả cùng một thông báo**, đường “tài khoản không tồn tại” bỏ qua KDF. Nếu KDF mất hàng chục hoặc hàng trăm mili-giây, đối thủ có thể nhận thấy một chênh lệch có hệ thống khi đo nhiều lần.

Đây là một dạng **user enumeration qua timing**. Nó không nhất thiết tiết lộ mật khẩu, nhưng có thể tiết lộ tài khoản tồn tại, được đăng ký từ trước hoặc đang dùng scheme hash khác.

### 5.1. Dummy hash là một biện pháp có điều kiện

Một lựa chọn triển khai là giữ một **dummy password hash hợp lệ, tạo sẵn** theo thuật toán/cost được chính sách phê duyệt. Khi tài khoản không tồn tại, ứng dụng thực hiện một phép verify với dummy hash để giảm khác biệt về công việc.

```text
record = credential_store.lookup(normalized_identifier)

if record exists:
    hash_to_check = record.password_hash
else:
    hash_to_check = PRECOMPUTED_DUMMY_HASH

matches = approved_verifier.verify(hash_to_check, candidate_password)

if not record exists or not matches:
    return generic_failure()

continue_risk_checks_and_required_factors()
```

**Điều không nên làm:** gọi `hash(candidate_password)` để tạo dummy hash mới cho từng request. Việc này vừa có thể tốn thêm chi phí, vừa sinh salt mới vô ích và không trực tiếp tái tạo đường verify mong muốn.

**Nhưng dummy hash không biến toàn bộ API thành constant-time:**

- Tra cứu DB có thể khác giữa hit/miss, cache hit/cache miss và trường hợp hệ thống lỗi.
- Tài khoản thật có thể chứa hash bcrypt cũ, PBKDF2 cost thấp hoặc Argon2id cost khác dummy.
- Một số trạng thái như account locked, password expired, reset required, MFA enrolled và user disabled có thể tạo nhánh khác.
- Dummy hash tiêu tốn **RAM/CPU thật**, nên phải nằm trong giới hạn KDF để chống DoS.
- Nếu phải hỗ trợ nhiều scheme legacy, không có một dummy hash duy nhất chắc chắn khớp mọi profile thời gian.

Do đó đây chỉ là **biện pháp giảm tín hiệu**, cần kết hợp thông báo lỗi thống nhất, chống lạm dụng, xử lý account policy và thử nghiệm đo thực tế.

### 5.2. Cần tránh nhầm mục tiêu

Không nên để nỗ lực cân bằng timing làm người dùng hợp lệ mất khả năng đăng nhập hoặc khiến API bỏ qua giới hạn tài nguyên. Nếu dịch vụ đang quá tải, phản hồi giảm tải có kiểm soát an toàn hơn là cố chạy KDF không giới hạn để “đủ đều thời gian”.

Mục tiêu là giảm khả năng suy ra các **bí mật hoặc trạng thái nhạy cảm từ khác biệt quan sát**, không phải cố làm mọi kết quả kinh doanh có cùng thời gian ở bất cứ giá nào.

## 6. Giới hạn số 3: password KDF và các profile chi phí khác nhau

### 6.1. Constant-time compare không thay thế password KDF

So sánh digest timing-safe chỉ ảnh hưởng **bước đối chiếu cuối**. Nó không làm một bản ghi `SHA256(salt || password)` trở nên khó đoán ngoại tuyến, và không thay thế Argon2id, bcrypt, scrypt hoặc PBKDF2 với chi phí phù hợp.

| Thuật toán | Vai trò khi xác minh | Giới hạn liên quan timing |
|---|---|---|
| **Argon2id** | Password KDF memory-hard; verifier đọc variant/version/memory/time/parallelism và salt | Timing của toàn thao tác còn phụ thuộc cost, phần cứng, tài nguyên và đường lỗi; không suy ra toàn HTTP constant-time |
| **bcrypt** | Password KDF chủ yếu tăng chi phí CPU; verifier đọc cost và salt | Cost khác nhau ảnh hưởng thời gian; phải kiểm tra hành vi byte đầu vào, phiên bản và legacy |
| **scrypt** | Password KDF memory-hard với N/r/p | Memory/CPU và concurrency có thể ảnh hưởng mạnh; metadata phải bị giới hạn trước KDF |
| **PBKDF2** | Dẫn xuất bằng PRF/HMAC theo iterations, salt | Số vòng lặp khác nhau tạo chênh lệch thời gian; khi tự so digest dùng primitive phù hợp |

Argon2id được thiết kế có cân nhắc khả năng kháng nhiều loại tấn công kênh kề, nhưng **không có nghĩa mọi library binding, parser và luồng xác thực Argon2id đều constant-time dưới mọi môi trường**. Việc đánh giá timing side-channel cần xét thuật toán, implementation và hệ thống vận hành.

### 6.2. Cùng chức năng, khác tham số, khác độ trễ

Ví dụ giả định một kho lưu đồng thời:

| Nhóm tài khoản | Stored hash | Tham số minh họa | Dự kiến ảnh hưởng |
|---|---|---|---|
| A | bcrypt legacy | cost thấp hơn | Verify có thể nhanh hơn |
| B | bcrypt hiện hành | cost cao hơn | Verify có thể chậm hơn |
| C | Argon2id | memory/time được nâng | Chi phí và biến động theo RAM/CPU khác |
| D | PBKDF2 | iterations cũ | Thời gian khác profile mới |

Các số cost không thể được so trực tiếp giữa thuật toán. **Độ trễ khác nhau theo account** có thể trở thành tín hiệu về **tuổi bản ghi, scheme hoặc trạng thái di trú**, ngay cả khi mọi digest đều được so bằng một primitive timing-safe.

Tuy nhiên, không được “cân bằng thời gian” bằng cách **verify hash cũ với cost mới**. Mỗi bản ghi phải được xác minh theo **đúng scheme, salt và cost đã tạo ra nó**. Sau khi xác minh thành công mới có thể tạo hash mới với tham số hiện hành và salt mới.

### 6.3. Có thể cố gắng đồng bộ mọi cost không?

Có thể cân nhắc biện pháp giảm chênh lệch giữa các đường đi, nhưng chúng có đánh đổi:

- Thêm dummy công việc hoặc delay cố định có thể tăng tải, bị bot lợi dụng và không loại hết chênh lệch.
- Chuẩn hóa tất cả hash mới theo một scheme/cost là định hướng dài hạn tốt cho vận hành, **không xóa các bản ghi legacy ngay lập tức**.
- Nâng cấp hash khi login thành công có thể giảm phân tán profile qua thời gian, nhưng bản thân thao tác rehash tạo thêm tải và đôi khi có chênh lệch phản hồi.
- Nếu policy cần che một trạng thái tài khoản, phải thiết kế **toàn bộ luồng** và đánh giá rủi ro thực tế, không chỉ thay một phép so sánh.

Không cố chạy nhiều KDF khác nhau vô điều kiện cho mọi request chỉ để ép độ trễ “như nhau”; cách này có thể làm tăng bề mặt DoS và không tạo bảo đảm constant-time.

## 7. Giới hạn số 4: metadata, lỗi và nhánh xử lý ngoài compare

### 7.1. Parse hash và các trường chi phí

Một hash Argon2id tự mô tả có thể có dạng:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

Đây là **mẫu cú pháp**, không phải hash hợp lệ vì `<...>` là placeholder. Bản ghi lưu thường chứa thuật toán, phiên bản, work factor, salt và digest. Khi verifier đọc metadata, các trường thiếu/sai định dạng hoặc tham số cực lớn có thể kích hoạt nhánh lỗi khác một lần verify bình thường.

**Không bỏ validation để cố làm đều thời gian.** Kiểm tra schema và giới hạn tài nguyên *trước* khi chạy KDF là biện pháp cần thiết để tránh DoS.

Một hệ thống có thể trả cùng thông báo thất bại cho client, nhưng vẫn cần phân biệt nội bộ:

- Mật khẩu không khớp với một hash hợp lệ.
- Hash hỏng, sai version, cost không được hỗ trợ.
- Worker pool hết slot, thiếu RAM, timeout hoặc KDF bị lỗi.
- Tài khoản đang bị khóa hoặc chưa đáp ứng chính sách khác.

Sự khác biệt này cần được ghi bằng telemetry an toàn, không đưa password, hash nguyên vẹn hoặc token vào log.

### 7.2. Kết quả “mật khẩu đúng” chưa phải được cấp phiên

Sau verify còn các bước như account eligible, MFA, đăng nhập rủi ro cao, thiết bị mới, yêu cầu đổi mật khẩu, consent hoặc phát hành phiên. Một số nhánh chỉ được phép chạy cho tài khoản hợp lệ; trong trường hợp này không phải lúc nào cũng hợp lý để mô phỏng tất cả các bước cho request sai mật khẩu.

Phải bảo vệ thông tin cần bảo mật theo ngữ cảnh. Ví dụ, ở giao diện đăng nhập công khai nên tránh thông báo cho người không được phép rằng “tài khoản X có MFA” hoặc “X bị khóa” nếu đó là thông tin không cần tiết lộ. Nhưng không được bỏ MFA để tạo đường chạy đều hơn.

### 7.3. Timing leak ở token và MAC khác password hash

Khi xác minh một **HMAC hoặc token bí mật**, so sánh dừng sớm với MAC kỳ vọng có thể trực tiếp tạo kênh xác minh từng byte dưới một số mô hình truy cập. Vì vậy, dùng các primitive timing-safe là nguyên tắc đặc biệt quan trọng.

Với **password hash có KDF chậm**, phần so sánh digest có thể là một phần rất nhỏ của tổng thời gian. Điều đó **không cho phép dùng so sánh dừng sớm** vì thiết kế đúng cần có các thành phần an toàn, nhưng giúp hiểu vì sao nguy cơ có thể khác nhau giữa API verify password, API HMAC và endpoint reset-token.

Không dùng hàm so sánh digest của password hash để thay cho việc **xác thực chữ ký MAC, quản lý khóa, kiểm tra hạn dùng hoặc chống replay** ở các hệ thống token.

## 8. Giới hạn số 5: DB, cache, hệ điều hành và hạ tầng mạng

Ngay cả khi code không có nhánh rõ ràng theo giá trị bí mật, phép đo thời gian end-to-end vẫn có thể bị ảnh hưởng:

| Nguồn khác biệt | Ví dụ | Bài học |
|---|---|---|
| **DB lookup** | User có tồn tại, index khác nhau, dữ liệu chưa nằm trong cache | Thử đường account hit/miss ở nhiều điều kiện |
| **Caching** | Credential hoặc policy đã được cache, hay phải đọc từ DB | Một hệ thống có thể lộ tín hiệu do cache dù compare an toàn |
| **CPU scheduler** | Process bị preempt trong khi chạy KDF | Độ trễ không đồng nhất là bình thường; phải dùng thống kê |
| **Memory contention** | Argon2id/scrypt nhiều phép cùng cấp phát RAM | Timing KDF phụ thuộc tải, số worker và memory limit |
| **GC và cấp phát** | Runtime pause hoặc cấp phát đối tượng khác nhau | Chỉ số heap không bao quát mọi thư viện native |
| **Network/proxy** | RTT, TLS, retry, load balancer, cold start | Đo từ xa nhiễu hơn, nhưng nhiễu không bảo đảm an toàn |
| **Logging/telemetry** | Một nhánh gửi sự kiện hoặc truy vấn bổ sung | Cần xem cả đường ghi/đẩy telemetry |
| **Error handling** | Exception, stack trace, phản hồi HTTP khác status/size | Có thể tạo kênh phụ ngoài thời gian |

**Phân biệt ba nhận định:**

- “Có dao động thời gian” **không chứng minh** một side-channel có thể khai thác.
- “Thời gian giữa hai nhóm có chênh lệch ổn định trong kiểm thử” là **tín hiệu cần điều tra**, nhưng chưa tự chứng minh có thể suy ra bí mật trong điều kiện đối thủ thật.
- “Mạng có nhiều nhiễu” **không chứng minh** tấn công timing từ xa là bất khả thi; đối thủ có thể thu nhiều mẫu hoặc đứng trong mạng gần hơn.

Kết quả đánh giá phải gắn với threat model, vị trí quan sát, quyền truy cập và năng lực lấy mẫu của đối thủ.

## 9. Ví dụ Python: recompute đúng và compare digest có phạm vi

Để minh họa cơ chế mà không phải tự cài đặt password hashing production, ví dụ sau dùng **PBKDF2-HMAC-SHA-256** của thư viện chuẩn. Nó chỉ trình bày hàm tạo và verify một record theo một profile cố định.

Khi tạo hash, salt được sinh riêng. Khi verify, chương trình **dùng lại salt và iterations đã lưu**, tính lại digest và so bằng `hmac.compare_digest`. Việc giới hạn schema, chiều dài và cost giúp không dùng các tham số không đáng tin để tiêu thụ CPU vô hạn.

```python
import base64
import binascii
import hashlib
import hmac
import secrets

# Cấu hình để minh họa API, KHÔNG phải benchmark/chính sách production.
ITERATIONS = 240_000
SALT_SIZE = 16
DIGEST_SIZE = 32
MAX_PASSWORD_BYTES = 2048

def password_bytes(value: str) -> bytes:
    raw = value.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password input quá dài")
    return raw

def b64encode(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")

def b64decode_fixed(value: str, expected_size: int) -> bytes:
    if not isinstance(value, str) or len(value) > 128:
        raise ValueError("Encoding không hợp lệ")
    raw = base64.b64decode(value, validate=True)
    if len(raw) != expected_size:
        raise ValueError("Độ dài dữ liệu không hợp lệ")
    return raw

def create_hash(password: str) -> dict:
    salt = secrets.token_bytes(SALT_SIZE)  # Salt MỚI tại lúc tạo.
    digest = hashlib.pbkdf2_hmac(
        "sha256", password_bytes(password), salt,
        ITERATIONS, dklen=DIGEST_SIZE,
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "version": 1,
        "iterations": ITERATIONS,
        "salt": b64encode(salt),
        "digest": b64encode(digest),
    }

def verify_hash(candidate: str, record: dict) -> bool:
    try:
        if not isinstance(record, dict):
            return False
        if record.get("scheme") != "pbkdf2-hmac-sha256":
            return False
        if type(record.get("version")) is not int or record["version"] != 1:
            return False
        if type(record.get("iterations")) is not int:
            return False
        # Ở production: dùng allowlist profile có kiểm soát cho legacy.
        if record["iterations"] != ITERATIONS:
            return False

        salt_saved = b64decode_fixed(record["salt"], SALT_SIZE)
        digest_saved = b64decode_fixed(record["digest"], DIGEST_SIZE)
        candidate_digest = hashlib.pbkdf2_hmac(
            "sha256", password_bytes(candidate), salt_saved,
            record["iterations"], dklen=DIGEST_SIZE,
        )
        return hmac.compare_digest(candidate_digest, digest_saved)
    except (ValueError, TypeError, KeyError, binascii.Error):
        return False

record = create_hash("vi-du-mat-khau-khong-su-dung-that")
assert verify_hash("vi-du-mat-khau-khong-su-dung-that", record)
assert not verify_hash("mat-khau-sai", record)
```

### 9.1. Code đã giảm rò rỉ gì?

- So sánh **digest 32 byte** bằng primitive chuyên dụng, thay vì vòng lặp dừng sớm.
- Hai digest được chuẩn hóa về byte và kiểm tra kích thước.
- Không lấy số vòng lặp tùy ý từ một record rồi gọi KDF ngay.
- Salt chỉ được sinh khi tạo hash; bước verify dùng **salt đã lưu**.

### 9.2. Code chưa bảo đảm điều gì?

- Không che thời gian của **parse schema** khi record bị lỗi.
- Không che khác biệt giữa **user tồn tại và không tồn tại** vì không có bước DB lookup và dummy verifier.
- Không hạn chế số request đồng thời, rate limiting, timeout, MFA hoặc cấp phiên.
- Không bảo đảm PBKDF2 với số iterations minh họa đáp ứng tiêu chuẩn của tổ chức.
- Không chứng minh hoạt động toàn hàm Python được biên dịch/thực thi constant-time ở mọi môi trường.
- Không phân loại lỗi kỹ thuật cho telemetry thực tế; chỉ trả `False` để minh họa fail-closed.

Với sản phẩm thực tế, **ưu tiên password-hashing framework có cơ chế lưu/verify đã được kiểm thử**. Khi dùng Argon2id/bcrypt/scrypt/PBKDF2, đừng tự viết parser, HMAC compare hoặc định dạng record mới nếu thư viện đã có chức năng phù hợp.

## 10. Ví dụ với Argon2id: dùng verifier của thư viện

Argon2id có thể được lưu theo chuỗi PHC tự mô tả. Thư viện `argon2-cffi` cung cấp verifier đọc salt/parameters từ hash đã lưu. Ví dụ:

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

hasher = PasswordHasher()

stored_hash = hasher.hash("mat-khau-gia-lap")

try:
    matches = hasher.verify(stored_hash, "mat-khau-gia-lap")
except VerifyMismatchError:
    matches = False
except (InvalidHashError, VerificationError):
    # Lỗi dữ liệu/KDF: cần ghi nhận nội bộ, không cấp phiên.
    matches = False

assert matches
```

Hàm `verify` giúp tránh phải tự dùng `hash(password)` với salt mới rồi so chuỗi, hoặc tự ghép salt/digest. **Nhưng không được diễn giải API verify là bảo đảm cho toàn luồng login:** kiểm tra metadata bị thay, giới hạn số KDF chạy đồng thời, account lookup, rate limiting và MFA vẫn thuộc trách nhiệm thiết kế ứng dụng.

Đặc biệt, chuỗi hash tự mô tả có thể chứa cost cao; một bản ghi lỗi hoặc bị can thiệp không được phép khiến server cấp phát RAM vô hạn. Cần xác định profile/giới hạn được phép và cách xử lý legacy ở tầng quản lý credential.

## 11. Có nên thêm sleep hoặc random delay để “chống timing”?

Một cách chữa cháy phổ biến là:

```text
# Ý tưởng thiếu bảo đảm — KHÔNG thay cho kiểm soát timing
if login_failed:
    sleep(random_delay())
return generic_failure()
```

Thêm độ trễ ngẫu nhiên có thể làm số đo của một yêu cầu nhiễu hơn, **nhưng không chứng minh loại bỏ chênh lệch có hệ thống**. Nếu nhóm A luôn nhanh hơn nhóm B trước khi thêm jitter, đối thủ có nhiều mẫu có thể vẫn phân biệt được phân bố thời gian. Jitter cũng tăng thời gian chờ, chiếm connection/worker hoặc gây các tác dụng phụ khác.

**Delay cố định tới một mốc thời gian** cũng có giới hạn:

- Khi backend bị tải cao hơn mốc, thời gian vẫn phân biệt.
- Những nhánh có chi phí thực khác nhau có thể tiêu thụ CPU/RAM khác nhau và vẫn gây side-channel ở nơi khác.
- Chờ cố định không sửa việc **trả HTTP status, body, header hoặc cookie khác nhau**.
- Bot có thể tận dụng lượng công việc bị kéo dài để tăng áp lực tài nguyên.

Nếu sử dụng delay như một biện pháp bổ trợ cho UX hoặc giảm tín hiệu, phải đánh giá tác động chống DoS, kiểm thử thống kê và **không quảng bá đó là bằng chứng constant-time**. Biện pháp căn bản vẫn là kiến trúc xác thực và các primitive đúng.

## 12. Cách kiểm thử và diễn giải timing leakage

Kiểm thử timing là công việc **thống kê và phân tích nguyên nhân**, không phải một khẳng định đơn giản từ vài phép đo.

### 12.1. Đặt giả thuyết về bí mật và đối thủ

Ví dụ có thể kiểm tra:

- Đối thủ chưa xác thực phân biệt được **identifier tồn tại hay không** bằng thời gian phản hồi không?
- Có phân biệt được **hash legacy và hash mới** từ bên ngoài không, và thông tin đó có nhạy cảm theo threat model không?
- Có đường lỗi parse hash làm phản hồi khác biệt quá rõ khi dữ liệu bị lỗi không?
- Có hàm tự viết dùng so sánh dừng sớm với **MAC/token bí mật** không?

Cần xác định **đối thủ đo từ internet, trong mạng nội bộ hay cùng host**, được thử bao nhiêu request, bị rate limiting thế nào và có biết nhãn của các tài khoản thử nghiệm hay không.

### 12.2. Môi trường thử có kiểm soát

Sử dụng **tài khoản và mật khẩu giả lập** trong môi trường được cấp phép. Đánh giá cả:

1. Tài khoản tồn tại với password sai.
2. Tài khoản không tồn tại.
3. Tài khoản có hash legacy và hash hiện hành.
4. Hash hợp lệ và record lỗi (trong môi trường kiểm thử).
5. Các trạng thái bị khóa, yêu cầu reset, MFA cần hoàn tất.
6. Hệ thống không tải, tải bình thường và tải cao.
7. Cache nóng/lạnh, nhiều instance và tình huống DB có độ trễ.

Kiểm tra nội bộ thời gian **KDF, tra cứu DB, queue wait, xử lý policy** để tìm nguyên nhân, đồng thời đo từ phía client để đánh giá tín hiệu có thể quan sát từ xa.

### 12.3. Không dùng giá trị trung bình duy nhất

Thu thập đủ mẫu trong điều kiện tương đương, phân bố xen kẽ các nhóm để hạn chế thiên lệch do warm-up, và so sánh **phân bố** thời gian (median, tail, độ dao động, khoảng tin cậy hoặc phương pháp thống kê thích hợp). Chênh lệch 1–2 mẫu chưa nói lên điều gì. Ngược lại, cùng một phản hồi có body giống hệt vẫn có thể có timing khác biệt.

**Không có con số cố định** như “chênh dưới 5 ms thì an toàn”. Ngưỡng liên quan đến mức nhiễu, số lần đo đối thủ có thể thu, vị trí quan sát và giá trị thông tin bị lộ.

### 12.4. Phân biệt kiểm chứng cục bộ và hệ thống

- **Primitive constant-time:** có thể được đánh giá bằng tài liệu, mã nguồn đã kiểm toán, phân tích ở mức triển khai và các công cụ chuyên dụng phù hợp.
- **Luồng HTTP:** cần đo từ bên ngoài và trace nội bộ; quan sát được sự khác biệt chưa chắc là side-channel khai thác được.
- **Không phát hiện khác biệt trong thử nghiệm:** chỉ nói rằng **thử nghiệm đó không phát hiện** một tín hiệu theo điều kiện đặt ra; không chứng minh hệ thống không có timing side-channel ở mọi môi trường.

Đặc biệt với Python/JavaScript, không dùng một vòng lặp viết ở cấp ngôn ngữ để tự tuyên bố constant-time. Các trình thông dịch/JIT, runtime và compiler có thể thay đổi hành vi; nên ưu tiên primitive của thư viện mật mã đáng tin.

## 13. Vận hành an toàn khi giảm timing leakage

Nếu cố đồng bộ mọi nhánh bằng cách chạy password KDF cho cả các request không hợp lệ, server có thể bị bot làm cạn tài nguyên. Thiết kế phải tính **hai phía của rủi ro**: rò rỉ thông tin qua timing và từ chối dịch vụ do tính toán đắt tiền.

```mermaid
flowchart TD
    A["Nhận request"]
    B["Giới hạn input và anti-abuse sớm"]
    C{"Đủ điều kiện xử lý?"}
    D["Từ chối/challenge an toàn"]
    E["Lấy permit của KDF pool"]
    F{"Còn slot?"}
    G["Backpressure kiểm soát"]
    H["Đọc record hoặc dummy"]
    I["Verify theo scheme/cost đã được duyệt"]
    J["Phân loại mismatch / lỗi kỹ thuật nội bộ"]
    K["MFA/risk/account policy khi thích hợp"]
    L["Phản hồi không lộ bí mật"]
    A --> B --> C
    C -- "Không" --> D
    C -- "Có" --> E --> F
    F -- "Không" --> G
    F -- "Có" --> H --> I --> J --> K --> L
```

Trong thực tế, một số kiểm tra schema hoặc account lookup có thể cần thực hiện trước khi lấy slot; sơ đồ thể hiện **các thành phần kiến trúc**, không ấn định mọi thứ tự cho mọi hệ thống.

### 13.1. Hạn chế công việc KDF đồng thời

- Với **Argon2id/scrypt**, ngân sách RAM mỗi phép cần được nhân với số phép thực sự chạy cùng lúc; đo cả overhead.
- Với **bcrypt/PBKDF2**, CPU/độ trễ và khả năng phục vụ dưới tải thường là giới hạn chính.
- KDF pool cần có **giới hạn đồng thời, queue hữu hạn và timeout/backpressure**.
- Nếu HTTP request bị hủy nhưng phép KDF native vẫn chạy, permit **không được trả sớm**.
- Dummy hash, đăng ký, đổi mật khẩu và rehash cũng tiêu thụ ngân sách.

Không hạ cost của password KDF hoặc chuyển sang SHA-256 thuần chỉ vì muốn việc “cân bằng thời gian” rẻ hơn. Khi đổi cost, cần benchmark bảo mật và khả năng phục vụ.

### 13.2. Bảo vệ các đường recovery và MFA

- Không để kết quả “tài khoản không tồn tại” lộ thông qua quá trình **quên mật khẩu** hoặc gửi mã MFA.
- Tránh phản hồi quá cụ thể ở màn hình công khai; nhưng vẫn cung cấp UX rõ ràng trong những ngữ cảnh đã xác thực.
- Token reset phải có entropy, thời hạn, phạm vi sử dụng và cơ chế xác minh an toàn. Constant-time compare **không thay thế** quản lý token.
- MFA/passkey giảm nguy cơ khi mật khẩu bị đoán hoặc lộ; constant-time không thể chặn người đã biết đúng mật khẩu đăng nhập mà không có lớp xác thực bổ sung.

## 14. Tình huống thực hành: cùng thông báo nhưng khác thời gian

Một ứng dụng sử dụng Argon2id cho tài khoản mới và bcrypt cho tài khoản cũ. Khi nhập sai mật khẩu, API luôn trả:

```json
{"error":"Thông tin đăng nhập không hợp lệ"}
```

Đội phát triển tin rằng API an toàn trước timing attack vì trong nhánh password hash có dùng so sánh digest timing-safe.

Nhóm kiểm thử (với tài khoản giả lập trong môi trường được cấp phép) thấy:

| Nhánh | Công việc thực hiện | Rủi ro cần xem xét |
|---|---|---|
| Identifier không có trong DB | DB lookup rồi trả lỗi | Có thể lộ sự tồn tại tài khoản |
| Identifier có bcrypt legacy | DB lookup, bcrypt verify | Độ trễ có thể khác Argon2id |
| Identifier có Argon2id | DB lookup, memory-hard verify | Độ trễ phụ thuộc m/t/p và tải RAM |
| Identifier có hash hỏng | Parse thất bại rồi trả lỗi | Có thể có đường lỗi ngắn và lỗi vận hành |
| Identifier đúng mật khẩu nhưng cần MFA | Thực hiện thêm policy và challenge | Cần tránh lộ trạng thái trước khi được phép |

**Nhận định:** So sánh digest an toàn ở một chỗ **không xử lý được** khác biệt đường đi này. Tuy nhiên, không được chỉ từ một bảng thời gian giả định mà kết luận có thể suy ra mật khẩu. Cần đặt threat model, đánh giá tài khoản tồn tại có phải bí mật cần che, lấy mẫu và kiểm tra khả năng phân biệt từ bên ngoài.

**Giải pháp theo thứ tự hợp lý:**

1. Giữ verifier chuẩn cho từng scheme và cost gốc, không tự chuyển sang cost khác khi verify.
2. Thống nhất phản hồi thất bại công khai, rà soát HTTP status/header/body và các nhánh login.
3. Đánh giá dùng dummy hash ở đường tài khoản không tồn tại, có giới hạn KDF pool.
4. Khoanh vùng các profile legacy; rehash từ mật khẩu được xác minh hợp lệ với **salt mới** để dần giảm phân tán cost.
5. Với hash hỏng, fail-closed, ghi telemetry nội bộ và cung cấp khôi phục an toàn khi cần; không bỏ qua validation.
6. Đo end-to-end dưới các mức tải, không dùng một lần benchmark ở máy cá nhân để cam kết timing-safe.
7. Duy trì rate limiting, MFA/passkey, giới hạn CPU/RAM và giám sát login.

**Không nên làm:** thêm một `sleep(random())` rồi kết luận rằng API trở thành constant-time, hoặc bắt mọi request vô điều kiện thực hiện nhiều KDF khiến máy chủ dễ bị DoS.

## 15. Những hiểu nhầm thường gặp

| Hiểu nhầm | Điều đúng |
|---|---|
| “Dùng `compare_digest` thì toàn bộ login constant-time” | Chỉ thao tác compare được giảm rò rỉ nội dung theo phạm vi API |
| “Dùng cùng một thông báo lỗi thì không thể enumerate user” | Thời gian, HTTP status, header và nhánh phụ vẫn có thể khác |
| “Digest cùng loại mà độ dài khác cũng hoàn toàn constant-time” | Kiểm tra kiểu/độ dài có thể bị quan sát; cần validation và thiết kế threat model |
| “Network jitter khiến mọi timing attack từ xa vô dụng” | Nhiễu làm khó đo nhưng không chứng minh an toàn |
| “Chỉ cần sleep vài mili-giây để che timing” | Delay không loại chênh lệch có hệ thống và có thể tăng tải |
| “Password hash mạnh thì không cần timing-safe compare” | KDF và primitive so sánh bảo vệ những khâu khác nhau |
| “Timing-safe compare thay Argon2id/scrypt/bcrypt/PBKDF2 được” | Một phép so digest không tăng chi phí dò đoán ngoại tuyến |
| “Dummy hash luôn làm mọi tài khoản có thời gian giống nhau” | DB, legacy cost, MFA, cache và tài nguyên vẫn khác |
| “Constant-time cũng che được chi phí cost lưu trong hash” | Metadata/cost có thể ảnh hưởng thời gian và trạng thái tài khoản |
| “Chạy mọi KDF cho mọi request là phương án chắc chắn nhất” | Dễ gây DoS; không nhất thiết xóa các khác biệt còn lại |
| “Thử nghiệm không thấy chênh lệch nghĩa là không có side-channel” | Chỉ là không phát hiện trong điều kiện thử nghiệm |
| “bcrypt/Argon2id `verify` bảo đảm toàn HTTP endpoint an toàn” | Thư viện không kiểm soát DB, MFA, session, proxy và phản hồi ứng dụng |

## 16. Checklist và câu hỏi tự kiểm tra

**Checklist:**

- [ ] Đã xác định rõ **bí mật cần che** và đối thủ đo được những gì ở endpoint đăng nhập.
- [ ] Không tự viết so sánh digest/MAC bằng vòng lặp dừng sớm; dùng primitive hoặc API verify chuẩn.
- [ ] Với digest tự quản lý, kiểm tra kiểu và độ dài cố định trước khi so sánh phù hợp.
- [ ] Không nhầm việc dùng `compare_digest` với tuyên bố **toàn bộ login constant-time**.
- [ ] Kiểm tra nhánh tài khoản tồn tại/không tồn tại, DB lookup và user enumeration.
- [ ] Nếu dùng dummy hash, có đo chi phí và giới hạn đồng thời; không tạo hash dummy mới cho mỗi lần login.
- [ ] Hash được verify theo **salt, thuật toán và cost đã lưu**, có kiểm tra metadata và policy legacy.
- [ ] Đã rà soát Unicode, encoding, giới hạn bcrypt 72 byte và thay đổi scheme.
- [ ] Không biến lỗi hash hỏng, cost cao, hết RAM hoặc timeout thành đăng nhập thành công.
- [ ] Có rate limiting nhiều chiều, KDF worker pool, bounded queue và backpressure.
- [ ] Giữ MFA/passkey, bảo vệ recovery/session, kiểm soát phản hồi lỗi công khai.
- [ ] Kiểm thử timing trên dữ liệu giả lập ở cả mức hàm và HTTP, có nhiều mẫu và threat model.
- [ ] Theo dõi chênh lệch timing, tài nguyên và lỗi theo thống kê an toàn; không log mật khẩu/hash đầy đủ.
- [ ] Có lộ trình rehash scheme/cost cũ bằng salt mới sau xác minh hợp lệ.

**Câu hỏi tự kiểm tra:**

1. Constant-time comparison có mục tiêu ngăn kiểu rò rỉ nào từ phép so sánh dữ liệu bí mật?
2. Vì sao `hmac.compare_digest` không bảo đảm một API đăng nhập hoạt động constant-time từ đầu đến cuối?
3. Nếu một endpoint trả cùng thông báo sai mật khẩu nhưng bỏ qua KDF cho tài khoản không tồn tại, có thể lộ điều gì?
4. Vì sao một dummy hash không thể che hết khác biệt giữa bcrypt cost cũ và Argon2id memory-hard?
5. `timingSafeEqual` trong Node.js xử lý thế nào khi buffer có độ dài khác nhau, và ứng dụng cần làm gì?
6. Tại sao không nên sử dụng các vòng lặp Python/JavaScript tự viết rồi tuyên bố constant-time?
7. Vì sao thêm random delay không phải bằng chứng loại bỏ timing side-channel?
8. Nếu cost của hash lưu trong DB lớn bất thường, vì sao phải validate trước KDF dù điều đó làm nhánh lỗi nhanh hơn?
9. Khác biệt giữa việc dùng salt **cũ khi verify** và salt **mới khi rehash** là gì?
10. Nên đánh giá một chênh lệch timing ở mạng internet bằng những dữ liệu và giả định nào?
11. Vì sao constant-time compare không tăng độ an toàn trước offline password cracking khi dùng SHA-256 thuần?
12. Vì sao cần bảo vệ cả password reset, MFA, session và chống DoS khi đã dùng verifier chuẩn?

**Ghi nhớ:** *Constant-time* không phải thuộc tính tự lan từ một hàm sang cả hệ thống. Phép so sánh digest timing-safe có vai trò quan trọng, đặc biệt khi đối chiếu dữ liệu bí mật, nhưng **không che các nhánh lookup, parsing, cost KDF, MFA, DB, cache hoặc network**. Hãy dùng thư viện password hashing chuyên dụng với salt/cost phù hợp, chọn verifier đúng, phân tích timing theo threat model và kiểm thử nhiều tầng; đồng thời kiểm soát tài nguyên, ngăn liệt kê tài khoản, bảo vệ phiên và có kế hoạch nâng cấp hash an toàn.
