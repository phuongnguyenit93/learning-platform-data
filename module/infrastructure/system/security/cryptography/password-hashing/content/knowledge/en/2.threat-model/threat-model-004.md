# Brute force trong mô hình đe dọa của password hashing

**Chương:** Mô hình đe dọa  
**Chủ đề:** Brute force  
**Phạm vi:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa; hiểu vai trò của salt, chi phí tính toán, nâng cấp hash và kiểm soát luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích brute force là gì, phân biệt các cách đoán mật khẩu và nhận diện điểm khác nhau giữa tấn công **online** và **offline**.
2. Phân tích tài sản cần bảo vệ, khả năng của kẻ tấn công và hậu quả khi hệ thống lưu mật khẩu bằng hash nhanh hoặc hash thiếu salt.
3. Giải thích vì sao **Argon2id, scrypt, bcrypt, PBKDF2**, salt ngẫu nhiên và tham số chi phí làm thay đổi giá thành thử đoán nhưng không bảo đảm một mật khẩu yếu trở nên an toàn.
4. Thiết kế các lớp phòng vệ cho đăng nhập, khôi phục tài khoản, nâng cấp hash và quan sát hành vi bất thường.
5. Kiểm tra một phương án password hashing bằng các tình huống tấn công cụ thể, thay vì chỉ nhìn vào tên thuật toán.

## 1. Brute force là gì?

**Brute force (dò đoán vét cạn)** là hành vi thử nhiều giá trị mật khẩu ứng viên cho đến khi tìm được giá trị thỏa điều kiện xác thực. Nếu không biết gì về mật khẩu và không có cách thông minh hơn, kẻ tấn công có thể lần lượt thử các phần tử trong không gian mật khẩu. Trong thực tế, thứ tự thử thường bị chi phối bởi xác suất con người chọn mật khẩu: các chuỗi phổ biến, từ điển, biến thể có số hoặc ký tự đặc biệt và dữ liệu từng bị lộ thường được ưu tiên.

Cần phân biệt một số thuật ngữ gần nhau:

| Kỹ thuật | Cách thử | Điểm cần phân biệt |
| --- | --- | --- |
| Brute force thuần túy | Liệt kê nhiều tổ hợp trong một không gian ký tự hoặc một tập ứng viên | Quy mô tăng nhanh theo chiều dài và tập ký tự |
| Dictionary / rule-based guessing | Thử từ phổ biến và các biến thể có xác suất cao | Có thể thành công sớm đối với mật khẩu con người dễ đoán |
| Password spraying | Thử một vài mật khẩu phổ biến trên nhiều tài khoản | Tận dụng việc giới hạn theo *mỗi tài khoản* chưa đủ |
| Credential stuffing | Thử các cặp tên đăng nhập–mật khẩu đã bị lộ từ dịch vụ khác | Là hành vi tái sử dụng thông tin xác thực, không nhất thiết phải đoán |
| Online guessing | Gửi yêu cầu đến endpoint đăng nhập hoặc xác thực | Chịu tác động của giới hạn tốc độ, MFA, giám sát và chính sách ứng dụng |
| Offline guessing | Có dữ liệu hash bị lộ, tự kiểm tra ứng viên trên thiết bị của kẻ tấn công | Không phải gửi từng lần thử đến máy chủ; rate limit của endpoint không có tác dụng |

**Điểm cốt lõi:** hash mật khẩu không được thiết kế để “giải mã” ngược. Kẻ tấn công chọn một ứng viên, tính hoặc xác minh nó với thông tin hash đã lấy được, rồi so kết quả. Vấn đề an toàn phụ thuộc vào độ khó đoán của mật khẩu, hàm dẫn xuất mật khẩu, salt, tham số chi phí và các bí mật bổ sung có được giữ riêng hay không.

## 2. Tài sản, ranh giới tin cậy và khả năng của kẻ tấn công

Khi lập mô hình đe dọa, phải chỉ rõ kẻ tấn công **đang có quyền truy cập vào đâu**. Không thể dùng cùng một biện pháp để xử lý mọi tình huống.

| Kịch bản | Kẻ tấn công có gì? | Mục tiêu | Kiểm soát chủ yếu |
| --- | --- | --- | --- |
| A. Đoán qua form đăng nhập | Địa chỉ endpoint, danh sách tên tài khoản có thể tồn tại | Vượt qua xác thực qua nhiều lần gửi request | Rate limit nhiều chiều, phát hiện bất thường, MFA/passkey |
| B. Lộ bảng người dùng | Giá trị hash và salt đã lưu, có thể kèm tham số thuật toán | Đoán mật khẩu **offline** để đăng nhập hoặc tái sử dụng ở nơi khác | KDF chuyên dụng như Argon2id, salt riêng, mật khẩu mạnh |
| C. Lộ cả DB lẫn cấu hình ứng dụng | Dữ liệu ở kịch bản B và một phần bí mật vận hành | Giảm chi phí đoán nếu pepper hoặc khóa cũng bị lộ | Phân tách bí mật khỏi DB, hạn chế quyền, giám sát truy cập |
| D. Dùng mật khẩu bị lộ từ nơi khác | Các cặp tài khoản–mật khẩu thật từ nguồn bên ngoài | Chiếm tài khoản dùng lại mật khẩu | MFA/passkey, chặn mật khẩu bị lộ, phát hiện stuffing |
| E. Lạm dụng luồng khôi phục | Khả năng gửi yêu cầu quên mật khẩu hoặc thử mã xác minh | Đổi mật khẩu mà không biết mật khẩu cũ | Token mạnh, một lần sử dụng, hạn ngắn, giới hạn yêu cầu |

Các tài sản cần bảo vệ gồm **mật khẩu gốc**, **khả năng chứng minh danh tính**, **hash đã lưu**, **pepper nếu có**, **token đặt lại mật khẩu** và **phiên đăng nhập**. Ranh giới quan trọng nằm giữa trình duyệt và máy chủ xác thực, giữa máy chủ và cơ sở dữ liệu, cũng như giữa cơ sở dữ liệu và kho lưu bí mật.

Một tình huống đánh giá cụ thể:

> Cơ sở dữ liệu người dùng bị sao chép, nhưng máy chủ đăng nhập vẫn hoạt động và khóa/bí mật trong dịch vụ quản lý khóa chưa bị lộ. Kẻ tấn công có thể thử đoán offline trên bản sao đó; giới hạn 5 lần đăng nhập sai tại API không ngăn được thử nghiệm trên máy của họ.

Vì vậy, với kịch bản B, ưu tiên kiểm soát ở **định dạng hash và chi phí xác minh**, bên cạnh việc giảm khả năng lộ DB. Với kịch bản A, ưu tiên kiểm soát ở **luồng xác thực và các điểm có thể gửi yêu cầu**.

```mermaid
flowchart TD
    A["Kẻ tấn công muốn lấy quyền truy cập tài khoản"] --> B{"Có hash và salt bị lộ?"}
    B -->|Không| C["Thử qua đăng nhập online"]
    B -->|Có| D["Thử đoán offline trên bản sao dữ liệu"]
    C --> E["Rate limit, phát hiện bất thường, MFA/passkey"]
    D --> F["KDF chậm, tốn bộ nhớ; mật khẩu khó đoán"]
    E --> G["Giảm xác suất chiếm tài khoản"]
    F --> G
```

## 3. Chi phí dò đoán: không gian mật khẩu và tốc độ thử

Gọi:

- **N** là số ứng viên có thể có trong một không gian được giả định phân bố đều.
- **R** là số ứng viên có thể kiểm tra trong một giây theo mô hình cụ thể.
- **T** là thời gian cần để kiểm tra ứng viên.

Khi vét cạn hết không gian, `T ≈ N / R`. Nếu mật khẩu được chọn **đều và ngẫu nhiên** từ không gian đó, thời gian trung bình để gặp đúng giá trị xấp xỉ `N / (2 × R)`. Đây chỉ là phép tính minh họa. Trong thực tế, mật khẩu không phân bố đều, tốc độ có thể thay đổi theo phần cứng, số luồng xử lý, thuật toán, tham số và giới hạn hệ thống.

**Ví dụ minh họa (không phải số đo thực tế của thuật toán):** một mã gồm 6 chữ số có `10^6 = 1.000.000` khả năng. Nếu một hệ thống trực tuyến cho phép đều đặn 10 lần thử mỗi giây trên cùng tài khoản và không có bảo vệ khác, kẻ tấn công có thể thử hết trong khoảng 27,8 giờ; thời gian trung bình theo giả định ngẫu nhiên là khoảng 13,9 giờ. Hệ thống phải giới hạn việc thử đoán, thay vì dựa vào việc người dùng tự đặt mã khó đoán.

Ở kịch bản **offline**, `R` phụ thuộc rất mạnh vào định dạng hash:

- Hash tổng quát rất nhanh (ví dụ dùng SHA-256 trực tiếp cho mật khẩu) cho phép tính nhiều ứng viên với chi phí thấp. SHA-256 rất hữu ích cho các bài toán khác, nhưng **không đủ làm password hashing độc lập**.
- Hàm dẫn xuất mật khẩu chuyên dụng (*password KDF*) tạo chi phí trên **mỗi lần thử**. Argon2id và scrypt còn yêu cầu bộ nhớ đáng kể, làm việc mở rộng thử đoán song song trở nên đắt hơn.
- Kẻ tấn công vẫn có thể dùng nhiều máy hoặc nhiều bộ xử lý. Không thể lấy thời gian một lần xác minh trên máy chủ rồi suy ra chắc chắn thời gian phá một mật khẩu ngoài thực tế.

Độ dài chỉ là một phần của khả năng chống đoán. `Password123!` có thể dài hơn một chuỗi ngẫu nhiên ngắn nhưng thường vẫn nằm rất sớm trong danh sách mật khẩu được thử. **Mật khẩu dài, khó đoán, duy nhất cho từng dịch vụ** và trình quản lý mật khẩu giúp giảm nguy cơ này.

## 4. Vì sao salt quan trọng, và salt không làm được gì?

Salt là dữ liệu ngẫu nhiên được tạo **riêng cho mỗi mật khẩu khi hash**. Một bản ghi thường lưu định dạng hash bao gồm tên thuật toán, tham số chi phí, salt và kết quả dẫn xuất. Salt **không phải bí mật** và có thể nằm ngay cạnh hash.

Giả sử hai người dùng có cùng mật khẩu `VíDụ-ChỉĐểMinhHọa`:

- Nếu dùng hash không có salt, kết quả thường giống nhau, tiết lộ việc hai tài khoản dùng cùng mật khẩu và cho phép tái sử dụng kết quả tính trước.
- Nếu mỗi bản ghi có salt riêng, kết quả thường khác nhau; bảng tính trước dùng chung cho mọi tài khoản trở nên kém hiệu quả.
- Nếu kẻ tấn công đã biết salt của **một** tài khoản, họ vẫn có thể thử từng mật khẩu ứng viên với salt đó. Salt **không thay thế** mật khẩu mạnh hoặc KDF tốn chi phí.

Nên để thư viện password hashing đáng tin cậy tạo salt bằng bộ sinh số ngẫu nhiên an toàn; kích thước 16 byte (128 bit) là lựa chọn thông dụng. Không tự tạo salt từ tên đăng nhập, thời gian hiện tại, ID tuần tự hoặc một chuỗi cố định dùng chung.

**Pepper** là một bí mật bổ sung của hệ thống, khác với salt. Nếu dùng pepper, nó phải được giữ **bên ngoài DB** trong kho bí mật phù hợp, với chính sách truy cập và xoay vòng. Pepper có thể tăng sức chống chịu khi chỉ DB bị lộ, nhưng làm phát sinh bài toán vận hành, mất bí mật và di chuyển hash khi xoay vòng. Không được giả định pepper giúp ích nếu nó cũng bị kẻ tấn công lấy được.

## 5. Chọn thuật toán hash phù hợp cho mật khẩu

| Thuật toán | Đặc tính cần biết | Lưu ý khi phòng brute force |
| --- | --- | --- |
| **Argon2id** | KDF chống thử đoán bằng chi phí thời gian **và bộ nhớ**; kết hợp đặc tính của Argon2i/Argon2d | Lựa chọn mặc định tốt cho hệ thống mới khi môi trường hỗ trợ; đo tải và điều chỉnh `memory_cost`, `time_cost`, `parallelism` |
| **scrypt** | KDF tốn bộ nhớ, có tham số chi phí CPU/bộ nhớ | Phương án phù hợp khi Argon2id không có sẵn; cấu hình phải được kiểm thử theo giới hạn tài nguyên |
| **bcrypt** | Hash mật khẩu có salt, chi phí điều chỉnh bằng work factor | Vẫn có thể phù hợp với hệ thống đang dùng; cần lưu ý giới hạn đầu vào **72 byte** ở nhiều triển khai và cách thư viện xử lý đầu vào dài |
| **PBKDF2** | KDF dựa trên HMAC với số vòng lặp điều chỉnh được | Có giá trị trong môi trường cần tương thích hoặc ràng buộc tiêu chuẩn; không memory-hard như Argon2id/scrypt |
| **MD5/SHA-1/SHA-256 trực tiếp** | Hash tổng quát, tính rất nhanh | **Không dùng trực tiếp để lưu mật khẩu**, kể cả khi nối thêm salt |

Không tự thiết kế thuật toán hash riêng, lặp SHA-256 theo công thức tùy ý hoặc “mã hóa hai chiều rồi giải mã để so sánh”. **Mã hóa** yêu cầu khóa để khôi phục bản rõ; **password hashing** dùng phép dẫn xuất một chiều để xác minh ứng viên mà không cần phục hồi mật khẩu gốc.

Chi phí của KDF phải đáp ứng hai mục tiêu cùng lúc: mỗi lần thử đoán đủ đắt đối với kẻ tấn công, còn hệ thống có thể xác minh các phiên đăng nhập hợp lệ trong giới hạn độ trễ và tài nguyên. Không có một bộ tham số cố định luôn tối ưu cho mọi ứng dụng.

Cách điều chỉnh chi phí:

1. Chọn một thư viện đã được duy trì và một cấu hình khởi điểm theo hướng dẫn hiện hành của thư viện hoặc tiêu chuẩn an toàn.
2. Benchmark thao tác hash và verify trên phần cứng triển khai thật, đo p95/p99 của độ trễ, CPU, bộ nhớ và số yêu cầu đồng thời.
3. Tính bộ nhớ cực đại theo mức đồng thời. Ví dụ, cấu hình tiêu thụ khoảng 64 MiB cho mỗi phép xác minh có thể cần khoảng **3,2 GiB** nếu 50 phép chạy đồng thời, chưa tính overhead khác. Cần đặt giới hạn đồng thời để không biến chi phí KDF thành điểm gây cạn tài nguyên.
4. Chốt và ghi nhận phiên bản thuật toán, tham số, cơ chế nâng cấp và ngân sách tài nguyên trong cấu hình vận hành.
5. Định kỳ đo lại và nâng chi phí khi phần cứng hoặc mức đe dọa thay đổi, đồng thời bảo đảm các hash cũ tiếp tục xác minh được.

## 6. Ví dụ Python: hash, verify và nâng cấp khi đăng nhập

Ví dụ sau sử dụng thư viện `argon2-cffi` với Argon2id. Tham số `64 MiB / 3 passes / 1 lane` chỉ **minh họa kỹ thuật**: phải benchmark và đối chiếu khuyến nghị hiện hành trước khi sử dụng thực tế.

```python
# Cài đặt thư viện trong môi trường dự án: python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,   # Đơn vị KiB: 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def hash_password(raw_password: str) -> str:
    # Thư viện tự tạo salt mới bằng nguồn ngẫu nhiên an toàn.
    # Chỉ lưu giá trị trả về, không lưu raw_password.
    return hasher.hash(raw_password)

def verify_and_maybe_rehash(
    raw_password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, raw_password)
    except (VerificationError, InvalidHashError):
        return False, None

    # Chỉ nâng cấp sau khi mật khẩu đã được xác minh thành công.
    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(raw_password)
    return True, None
```

Cách tích hợp chức năng này vào luồng thực tế:

1. Tìm bản ghi người dùng theo định danh đã chuẩn hóa; áp dụng rate limit và các biện pháp chống tự động hóa ở lớp xác thực.
2. Gọi `verify_and_maybe_rehash` với mật khẩu vừa được người dùng gửi qua kết nối bảo mật.
3. Nếu sai, trả về lỗi đăng nhập **chung**, ghi nhận lần thất bại và áp dụng chính sách giới hạn thử tiếp.
4. Nếu đúng, hoàn thành các bước xác thực còn lại (ví dụ MFA/risk challenge), sau đó mới cấp phiên đăng nhập.
5. Nếu có hash mới, ghi trở lại DB **theo điều kiện hash cũ chưa bị thay đổi** (*compare-and-swap*), để tránh ghi đè khi có đăng nhập song song hoặc người dùng vừa đổi mật khẩu.

Chuỗi được lưu từ Argon2id có thể mang định dạng như `$argon2id$v=19$m=65536,t=3,p=1$...`, chứa thông tin cần cho verify và hỗ trợ nâng cấp dần. Đừng tự tách trường hoặc so sánh chuỗi hash bằng phép so sánh thông thường; sử dụng API verify của thư viện. Ví dụ chỉ minh họa phần password hashing, **chưa phải** một endpoint đăng nhập hoàn chỉnh với rate limit, giám sát, quản lý phiên và khôi phục tài khoản.

## 7. Phòng brute force qua endpoint đăng nhập

Một KDF tốt làm chậm việc xử lý mật khẩu, nhưng **không thay thế** lớp phòng vệ online. Ngược lại, một dịch vụ có rate limit mạnh vẫn có thể bị tấn công offline nếu bảng hash bị sao chép.

```mermaid
flowchart TD
    A["Yêu cầu đăng nhập qua TLS"] --> B["Chuẩn hóa định danh và tra trạng thái giới hạn"]
    B --> C{"Đã vượt chính sách rủi ro?"}
    C -->|Có| D["Giãn nhịp / challenge / từ chối tạm thời"]
    C -->|Chưa| E["Tra tài khoản và verify bằng password KDF"]
    E --> F{"Mật khẩu hợp lệ?"}
    F -->|Không| G["Ghi nhận thất bại, phản hồi lỗi chung"]
    F -->|Có| H["MFA / kiểm tra rủi ro nếu cần"]
    H --> I{"Hoàn tất xác thực?"}
    I -->|Không| G
    I -->|Có| J["Cấp phiên an toàn; cập nhật hash nếu cần"]
```

Các lớp kiểm soát nên phối hợp:

- **Giới hạn thử đoán theo nhiều chiều:** tài khoản, nguồn truy cập, nhóm địa chỉ, thiết bị/phiên và dấu hiệu tự động hóa. Chỉ giới hạn theo IP dễ bị né bằng nhiều nguồn; chỉ khóa theo tài khoản dễ bị lạm dụng để gây từ chối dịch vụ cho người dùng thật.
- **Giãn nhịp và challenge thích ứng:** tăng thời gian chờ, yêu cầu kiểm tra bổ sung hoặc tạm từ chối sau hành vi đáng ngờ. Tránh cơ chế khóa vĩnh viễn chỉ vì vài lần sai.
- **MFA và passkey:** thêm một yếu tố độc lập hoặc xác thực chống phishing giúp giảm tác động của mật khẩu bị đoán hoặc tái sử dụng. Cần bảo vệ cả cơ chế recovery để không tạo đường vòng.
- **Phản hồi nhất quán:** không tiết lộ qua thông báo, mã lỗi hoặc thời gian phản hồi rằng tài khoản có tồn tại hay không; tuy nhiên cách làm giảm rò rỉ thời gian cần cân đối với chi phí KDF và nguy cơ DoS.
- **Phát hiện hành vi:** nhiều tài khoản bị thử từ một nguồn, nhiều nguồn cùng thử một tài khoản, tỷ lệ lỗi tăng đột biến, đăng nhập thành công sau chuỗi thất bại hoặc đổi hành vi địa lý/thiết bị.
- **Vận hành phân tán:** bộ đếm rate limit cần dùng chung giữa các instance và có quy tắc hết hạn thích hợp. Thao tác kiểm tra, tăng bộ đếm phải chống điều kiện đua.
- **Bảo vệ tài khoản sau đăng nhập:** theo dõi sự kiện đăng nhập bất thường, bảo vệ đổi mật khẩu, cấp phiên, token khôi phục và thông báo cho chủ tài khoản khi thích hợp.

Một ví dụ thiết kế sai: “Khóa tài khoản sau 5 lần sai trong 24 giờ, không có cơ chế mở khóa hợp lý”. Kẻ tấn công có thể cố ý thử sai với hàng nghìn người dùng để khiến họ bị khóa. Một thiết kế tốt phối hợp giãn nhịp, hạn mức nhiều chiều, phát hiện rủi ro và cơ chế phục hồi an toàn.

## 8. Các ngộ nhận và lỗi thiết kế thường gặp

| Ngộ nhận / lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| “Có HTTPS là hết brute force” | HTTPS bảo vệ truyền tải, không giới hạn số lần thử hoặc tốc độ đoán offline | Kết hợp TLS với xác thực và lưu hash an toàn |
| “Có rate limit nên hash SHA-256 trực tiếp cũng ổn” | Rate limit của API mất tác dụng khi DB hash bị lộ | Dùng password KDF thích hợp |
| “Thêm salt thì không thể dò đoán” | Salt thường được lưu công khai cùng hash; mỗi ứng viên vẫn có thể thử | Salt riêng **và** KDF có chi phí phù hợp |
| “Hash lại với cùng một salt cho mọi tài khoản cho tiện” | Tăng khả năng tính lại kết quả hàng loạt và tiết lộ trùng mật khẩu | Salt ngẫu nhiên riêng cho từng bản ghi |
| “Bcrypt nhận đầu vào dài bao nhiêu cũng như nhau” | Một số cách triển khai giới hạn 72 **byte**, có thể làm mất phần cuối mật khẩu | Kiểm tra giới hạn, xử lý đầu vào dài theo khuyến nghị thư viện; không tự cắt âm thầm |
| “Dùng KDF càng nặng càng tốt” | Có thể gây nghẽn đăng nhập hoặc tạo điều kiện DoS qua các yêu cầu rẻ đối với kẻ tấn công | Benchmark, giới hạn đồng thời, áp dụng chống lạm dụng |
| “So sánh hash bằng `==` là đủ” | Không phản ánh đúng định dạng hash có salt/chi phí; so sánh thủ công dễ sai và có rủi ro thời gian | Gọi API verify của thư viện |
| “Chỉ bảo vệ form đăng nhập” | Kẻ tấn công có thể chuyển sang API mobile, reset mật khẩu hoặc mã OTP | Bao phủ mọi điểm xác thực và phục hồi |

Một điểm quan trọng khác: **không ghi mật khẩu gốc, mã OTP hoặc token khôi phục vào log**. Khi cần giám sát, log sự kiện tối thiểu: thời điểm, loại thất bại, định danh nội bộ hoặc giá trị đã hạn chế nhận dạng, nguồn truy cập và quyết định của bộ kiểm soát, theo chính sách quyền riêng tư của hệ thống.

## 9. Nâng cấp hash khi hệ thống thay đổi

Hệ thống đang dùng bcrypt, scrypt hoặc PBKDF2 không nhất thiết phải buộc mọi người đặt lại mật khẩu ngay lập tức chỉ để chuyển sang Argon2id. Một chiến lược thông dụng:

1. Lưu hoặc nhận diện **định dạng và tham số** của hash hiện tại theo từng bản ghi; dùng đúng cơ chế verify tương ứng.
2. Khi đăng nhập thành công, kiểm tra liệu bản ghi có cần chuyển sang thuật toán/tham số mới không.
3. Tính hash mới bằng chính mật khẩu vừa được xác minh, salt mới do thư viện sinh, rồi cập nhật có điều kiện.
4. Với tài khoản không đăng nhập trong thời gian dài, chuẩn bị quy trình đổi mật khẩu/khôi phục có bảo vệ; không thể suy ra mật khẩu gốc chỉ từ hash cũ để tự chuyển đổi.
5. Đảm bảo mọi điểm **đặt và đổi mật khẩu** từ nay dùng cấu hình mới, kiểm thử rollback và theo dõi tỷ lệ hash còn cũ.

Nếu hệ thống từng lưu hash nhanh hoặc không có salt, phải đánh giá mức độ rủi ro theo khả năng bị lộ dữ liệu và sức mạnh mật khẩu; trong trường hợp rủi ro cao, có thể phải kích hoạt quy trình đổi mật khẩu bắt buộc và bảo vệ tài khoản bổ sung. Không giả định “rehash lại chuỗi hash cũ” tương đương với việc hash mật khẩu gốc bằng KDF mới.

## 10. Kiểm chứng phòng vệ bằng kịch bản cụ thể

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Hai tài khoản tạo cùng mật khẩu | Hash lưu khác nhau nhờ salt độc lập; mỗi tài khoản vẫn xác minh đúng |
| Đúng mật khẩu / sai mật khẩu | Verify trả kết quả chính xác, dữ liệu sai không làm rò rỉ chi tiết nội bộ |
| Dữ liệu hash bị lỗi hoặc sai định dạng | Thất bại an toàn, có khả năng điều tra, không bỏ qua xác thực |
| Đăng nhập sai liên tục vào một tài khoản | Có giãn nhịp/giới hạn hoặc challenge thích hợp; không dễ khóa tài khoản vĩnh viễn |
| Một nguồn thử một mật khẩu trên nhiều tài khoản | Cơ chế phát hiện spraying không phụ thuộc duy nhất vào bộ đếm mỗi tài khoản |
| Nhiều nguồn phân tán thử cùng tài khoản | Bộ đếm và giám sát hoạt động nhất quán qua nhiều instance |
| DB hash và salt giả định bị lộ | Đội phòng thủ đánh giá khả năng dò đoán offline, mức chi phí KDF và mật khẩu yếu; không dựa vào rate limit API |
| Hash cũ xác minh thành công | Chỉ sau verify thành công mới nâng cấp; dữ liệu mới mang tham số hiện hành |
| Thử nhiều đăng nhập đồng thời | Bộ nhớ/CPU của KDF và hàng đợi vẫn trong ngân sách; không gây cạn tài nguyên dễ dàng |
| Quên mật khẩu, OTP, token đặt lại | Có thời hạn, giới hạn thử, một lần sử dụng khi phù hợp và không tiết lộ trạng thái tài khoản |

Để đánh giá rủi ro định kỳ, theo dõi những chỉ số như: tỷ lệ đăng nhập thất bại, số tài khoản bị thử trên mỗi nguồn, số nguồn thử vào một tài khoản, số lần challenge/rate limit được kích hoạt, độ trễ p95/p99 của verify, mức dùng bộ nhớ khi đồng thời cao, tỷ lệ hash sử dụng thuật toán cũ và xu hướng mật khẩu bị phát hiện trong danh sách đã lộ. Dữ liệu giám sát không nên chứa mật khẩu gốc.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Một dịch vụ giới hạn 3 lần đăng nhập sai mỗi phút. Nếu kẻ tấn công có bản sao bảng `users` gồm hash và salt, chính sách này có làm giảm tốc độ thử offline không?

**Đáp án:** Không. Kẻ tấn công tính ứng viên trên hệ thống của họ mà không gửi request đến dịch vụ. Biện pháp phù hợp là password KDF có chi phí đủ cao, salt riêng, mật khẩu khó đoán và bảo vệ dữ liệu/bí mật.

**Câu 2.** Vì sao hai người dùng dùng cùng mật khẩu vẫn nên có hai giá trị hash khác nhau?

**Đáp án:** Salt riêng ngăn việc dùng một kết quả hash hoặc bảng tính trước cho tất cả tài khoản, đồng thời hạn chế lộ thông tin về mật khẩu trùng nhau.

**Câu 3.** Vì sao không tăng `memory_cost` của Argon2id lên mức cao nhất có thể?

**Đáp án:** Vì hệ thống phải xác minh yêu cầu hợp lệ trong mức tài nguyên cho phép. Tham số quá lớn có thể làm quá tải CPU/bộ nhớ hoặc bị khai thác gây DoS khi có nhiều yêu cầu song song.

**Câu 4.** Phương án nào giúp chống credential stuffing tốt hơn: chỉ tăng vòng lặp PBKDF2 hay kết hợp passkey/MFA, phát hiện hành vi và giới hạn thử?

**Đáp án:** Phương án thứ hai. Credential stuffing thường sử dụng mật khẩu **đã đúng** bị lộ từ nơi khác, nên chỉ tăng chi phí hash không ngăn được việc đăng nhập nếu thiếu các kiểm soát bổ sung.

**Câu 5.** Khi nâng cấp bcrypt lên Argon2id, có thể lấy chuỗi hash bcrypt đã lưu làm “mật khẩu” đưa qua Argon2id rồi coi như đã chuyển đổi hoàn toàn không?

**Đáp án:** Không. Muốn nâng cấp đúng cách, cần xác minh mật khẩu gốc do người dùng nhập rồi tạo Argon2id hash mới từ **mật khẩu gốc**. Nếu không có mật khẩu gốc, phải đợi lần đăng nhập hoặc dùng quy trình đặt lại mật khẩu có bảo vệ.

## Tóm tắt kiến thức trọng tâm

Brute force là mối đe dọa đối với cả **luồng xác thực trực tuyến** lẫn **cơ sở dữ liệu hash bị lộ**. Online guessing cần giới hạn tốc độ, giám sát, MFA/passkey và bảo vệ tất cả đường xác thực. Offline guessing cần mật khẩu khó đoán, **salt ngẫu nhiên riêng** và **password KDF có chi phí phù hợp** như Argon2id. Nâng cấp hash khi đăng nhập thành công và đo tải trước khi tăng tham số là cách duy trì an toàn mà vẫn giữ hệ thống hoạt động ổn định. Không có một biện pháp đơn lẻ nào thay thế được mô hình đe dọa đầy đủ.

## Tài liệu đối chiếu

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — thuật toán, salt, pepper và work factor.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — kiểm soát đăng nhập, lỗi xác thực và phòng thử đoán.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — thiết kế và tham số kỹ thuật của Argon2.
