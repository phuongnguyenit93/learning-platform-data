# Salt là gì trong password hashing?

> **Chương:** Salt
>
> **Phạm vi học phần:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — học cách lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; hiểu Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí hash, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào bản chất, công dụng, cách sử dụng và giới hạn của **salt**.

## 1. Salt là gì?

**Salt** là một giá trị bổ sung, thường là chuỗi byte ngẫu nhiên, được tạo **riêng cho từng lần tạo password hash**. Salt được đưa vào thuật toán password hashing cùng mật khẩu để tạo ra giá trị lưu trong cơ sở dữ liệu. Với hai tài khoản chọn cùng mật khẩu, hai salt khác nhau sẽ khiến kết quả hash khác nhau với xác suất áp đảo.

```text
Mật khẩu tài khoản A: "mat khau cua toi"
Salt A:             giá trị ngẫu nhiên A
Hash A:             PasswordHash("mat khau cua toi", Salt A, cost)

Mật khẩu tài khoản B: "mat khau cua toi"
Salt B:             giá trị ngẫu nhiên B
Hash B:             PasswordHash("mat khau cua toi", Salt B, cost)

Salt A khác Salt B  =>  Hash A khác Hash B (gần như chắc chắn)
```

Các chuỗi trên chỉ diễn giải nguyên lý, **không phải hash thật** và không nên dùng mật khẩu minh họa trong ứng dụng. Trong thực tế, hàm password hashing hiện đại như Argon2id thường tự sinh salt và đóng gói salt cùng thông số thuật toán vào chuỗi hash lưu trữ.

Salt có ba tính chất dễ nhớ:

1. **Khác nhau giữa các hash:** mỗi khi tạo hash mới, dùng một salt mới, độc lập với các salt trước đó.
2. **Không cần giữ bí mật:** salt thường được lưu ngay cùng hash và có thể được đọc để xác minh mật khẩu.
3. **Không thay thế mật khẩu mạnh hoặc thuật toán hash chậm:** salt làm vô hiệu hóa một số cách tận dụng kết quả tính trước, nhưng không ngăn được việc thử từng mật khẩu ứng viên với salt đã biết.

Mô hình khái niệm:

```text
stored_record = PasswordHash(password, random_salt, work_factor)
```

Đây là biểu thức mô tả; trong mã ứng dụng, nên dùng API `hash()`/`verify()` của thư viện. Không tự ghép mật khẩu và salt với SHA-256 hoặc tự thiết kế thuật toán mới để lưu mật khẩu.

## 2. Vì sao cần salt nếu đã dùng hàm băm?

Giả sử một hệ thống lưu thẳng `SHA-256(password)` cho hàng nghìn tài khoản. Vì hàm băm có tính xác định, mọi tài khoản dùng cùng mật khẩu sẽ có **cùng kết quả băm**. Kẻ tấn công lấy được bảng hash có thể nhận ra những tài khoản trùng mật khẩu và dùng các bảng tính sẵn (*rainbow table*, từ điển các hash phổ biến) để đối chiếu hàng loạt.

Salt tác động trực tiếp đến hai vấn đề này:

- **Cắt khả năng dùng chung kết quả băm giữa nhiều tài khoản:** dù hai người dùng chung mật khẩu, salt khác nhau khiến hash khác nhau. Kẻ tấn công phải thực hiện phép thử cho từng salt cụ thể thay vì dùng một kết quả thử cho toàn bộ bảng.
- **Chống tra cứu hàng loạt bằng bảng hash tính sẵn chung:** bảng ánh xạ mật khẩu → hash được tính trước mà không biết salt của từng bản ghi không còn khớp trực tiếp; muốn tính sẵn cho nhiều salt thì chi phí lưu trữ và tính toán tăng mạnh.

### Minh họa nguy cơ dò đoán ngoại tuyến

| Cách lưu | Khi hai người dùng chung mật khẩu | Điều kẻ tấn công có thể làm sau khi lấy DB |
| --- | --- | --- |
| `SHA-256(password)` | Cùng hash, lộ quan hệ trùng mật khẩu. | Dùng một danh sách hash tính trước hoặc một lượt thử cho nhiều tài khoản. |
| `SHA-256(salt + password)` với salt riêng | Thường ra hash khác nhau. | Phải thử theo từng salt, **nhưng SHA-256 vẫn quá nhanh**; không đủ để lưu mật khẩu an toàn. |
| `Argon2id(password, salt, cost)` với salt riêng | Thường ra hash khác nhau. | Phải trả chi phí CPU/bộ nhớ theo thuật toán cho từng phép đoán; đây là hướng thiết kế phù hợp. |

Salt không thể ngăn việc dò đoán **ngoại tuyến** nếu mật khẩu quá yếu. Khi đã lấy được salt và hash, đối thủ có thể chọn một mật khẩu ứng viên, tính password hash với salt đó và kiểm tra xem có khớp không. Vì vậy cần kết hợp salt với **thuật toán password hashing chuyên dụng có work factor** (ưu tiên Argon2id trong nhiều hệ thống mới; cân nhắc scrypt, bcrypt hoặc PBKDF2 theo ràng buộc triển khai).

## 3. Salt nên có đặc điểm gì?

| Thuộc tính | Khuyến nghị thực hành | Vì sao |
| --- | --- | --- |
| **Được tạo ngẫu nhiên** | Dùng bộ sinh số ngẫu nhiên an toàn mật mã (*CSPRNG*) hoặc để thư viện hash tự tạo. | Giảm nguy cơ salt có cấu trúc dễ trùng, đoán hoặc tái sử dụng. |
| **Riêng cho từng hash** | Tạo salt mới cho mỗi lần đặt/đổi mật khẩu và rehash. | Tránh một salt chung khiến nhiều tài khoản có thể bị xử lý bằng cùng kết quả tính trước. |
| **Đủ dài** | 16 byte (128 bit) ngẫu nhiên là mức thông dụng, mạnh cho việc tránh trùng salt; tuân theo yêu cầu của thuật toán/thư viện. | Không gian 2^128 giá trị khiến khả năng trùng ngẫu nhiên cực nhỏ ở quy mô ứng dụng thông thường. |
| **Được lưu nguyên vẹn** | Lưu cùng hash hoặc theo định dạng do thư viện quy định. | Verify phải dùng đúng salt đã tạo hash ban đầu. |
| **Không cần mã hóa để giấu salt** | Cho phép salt xuất hiện trong chuỗi hash; vẫn bảo vệ truy cập cơ sở dữ liệu. | Bảo mật của password hashing không dựa vào việc salt bí mật. |

**Lưu ý về xác suất trùng:** Salt ngẫu nhiên có thể trùng về mặt toán học, nhưng với 128 bit được sinh đúng cách, xác suất đó cực thấp ngay cả khi hệ thống lưu rất nhiều mật khẩu. Ta không cần một cơ sở dữ liệu quản lý salt toàn cục để đảm bảo tính duy nhất tuyệt đối trong các ứng dụng thông thường. Điều quan trọng là dùng CSPRNG đáng tin cậy và không cố tình tái sử dụng salt.

### Salt không được suy ra từ tài khoản

Không nên chọn các giá trị dưới đây làm salt:

```text
Sai: salt = "password-salt"             # Một salt cố định cho mọi tài khoản
Sai: salt = email                       # Dữ liệu dự đoán được, có thể thay đổi
Sai: salt = user_id                     # Có thể tuần tự và không ngẫu nhiên
Sai: salt = current_date                # Nhiều người dùng chia sẻ cùng ngày
Sai: salt = random() không an toàn       # Không đảm bảo tính chất mật mã
Đúng: để API password hashing tự tạo salt bằng CSPRNG
```

Salt không bắt buộc phải **không đoán được** sau khi đã lưu (vì nó vốn công khai), nhưng sinh bằng CSPRNG với độ dài thích hợp là cách đơn giản, đáng tin cậy để tránh lặp và tránh cấu trúc dễ khai thác. Không nhầm yêu cầu này với việc tạo *token đặt lại mật khẩu*: reset token phải giữ bí mật và không thể dự đoán.

### Salt được tạo lúc nào?

- **Đăng ký:** sinh salt mới khi tạo hash cho mật khẩu đầu tiên.
- **Đổi hoặc đặt lại mật khẩu:** sinh salt mới cho hash mới, kể cả nếu người dùng tình cờ chọn lại mật khẩu cũ.
- **Tăng work factor/chuyển thuật toán:** sau khi đã xác minh mật khẩu hợp lệ, tạo hash mới với salt mới và thông số hiện hành.
- **Đăng nhập thông thường:** **không tạo salt mới để kiểm tra**; verifier đọc salt đã gắn với hash đang lưu. Chỉ tạo salt mới khi có bước rehash.

## 4. Salt được lưu và dùng khi đăng nhập như thế nào?

Với Argon2id, chuỗi hash thường có định dạng PHC chứa cả thuật toán, phiên bản, tham số chi phí, salt và kết quả hash. Ví dụ dưới đây chỉ là **cấu trúc minh họa**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Trong đó `m` biểu thị bộ nhớ (KiB với cách dùng phổ biến), `t` là số lượt xử lý và `p` là mức song song. Salt và kết quả hash thường được biểu diễn dưới dạng chuỗi mã hóa an toàn cho lưu trữ; **mã hóa biểu diễn** như Base64 không đồng nghĩa với mã hóa giữ bí mật.

Khi xác minh mật khẩu, thư viện đọc thông số/salt từ bản ghi đã lưu, tính toán theo thuật toán tương ứng rồi kiểm tra ứng viên. Một cách diễn giải trực quan:

```mermaid
flowchart TD
    A["Đăng ký: nhận mật khẩu"] --> B["Thư viện sinh salt ngẫu nhiên"]
    B --> C["Hash bằng Argon2id + salt + cost"]
    C --> D["Lưu chuỗi hash gồm thông số, salt, kết quả"]
    E["Đăng nhập: nhận mật khẩu ứng viên"] --> F["Lấy chuỗi hash đã lưu"]
    D --> F
    F --> G["Thư viện đọc salt và cost từ hash"]
    G --> H["Verify mật khẩu ứng viên"]
    E --> H
    H --> I{"Khớp?"}
    I -- "Không" --> J["Trả lỗi xác thực chung"]
    I -- "Có" --> K["Kiểm tra MFA, trạng thái tài khoản rồi tạo phiên"]
```

Giả sử hash được lưu trong cột `password_hash`, ứng dụng có thể chỉ cần một cột chứa chuỗi PHC. Không phải tạo thêm trường `salt` nếu thư viện đã nhúng salt đúng chuẩn; việc tự tách/ghép chuỗi có thể làm mất metadata phục vụ xác minh và nâng cấp hash sau này.

Salt cũng **không phải mật khẩu**, nên không nên yêu cầu người dùng nhớ hay gửi salt riêng ở mỗi lần đăng nhập. Người dùng chỉ nhập mật khẩu; phía server dùng hash lưu trữ để tìm đúng salt.

## 5. Thực hành: để Argon2id sinh salt tự động

Ví dụ Python 3.10+ dùng thư viện `argon2-cffi`:

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Các tham số minh họa; cần benchmark và giới hạn tải đồng thời trong thực tế.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB, đơn vị KiB
    parallelism=1,
    salt_len=16,        # Thư viện tạo 16 byte salt bằng nguồn an toàn
    hash_len=32,
)


def create_password_hash(password: str) -> str:
    # Mỗi lần hash() gọi thư viện sẽ sinh salt mới.
    return hasher.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    # verify() tự lấy salt và tham số từ encoded_hash.
    try:
        return hasher.verify(encoded_hash, password)
    except (VerificationError, InvalidHashError):
        return False


password = "Cay xanh giua troi dem 2026!"
stored_hash_a = create_password_hash(password)
stored_hash_b = create_password_hash(password)

assert stored_hash_a != stored_hash_b  # Cùng mật khẩu, khác salt ngẫu nhiên.
assert verify_password(password, stored_hash_a)
assert verify_password(password, stored_hash_b)
assert not verify_password("nhap sai", stored_hash_a)
```

Ba điểm cần quan sát:

1. Cả `stored_hash_a` và `stored_hash_b` xác minh được **cùng một mật khẩu** nhưng không bằng nhau, bởi chúng mang salt ngẫu nhiên khác nhau.
2. Khi `verify_password()` được gọi, không có dòng lệnh tự tạo salt; thư viện lấy salt **đã lưu** từ `encoded_hash`.
3. Cơ sở dữ liệu chỉ lưu chuỗi hash; ứng dụng không ghi mật khẩu gốc hoặc salt riêng ra log. Chuỗi ví dụ chỉ phục vụ kiểm tra, không phải mật khẩu sản xuất.

### Nếu cần minh họa riêng cách sinh salt

Python cung cấp `secrets` để tạo byte ngẫu nhiên an toàn:

```python
import secrets

salt = secrets.token_bytes(16)
assert len(salt) == 16
```

Đoạn này chỉ cho thấy **một salt 128 bit được tạo như thế nào**, không phải yêu cầu bổ sung vào ví dụ Argon2id phía trên. Tránh tự truyền salt thủ công khi thư viện cấp cao đã xử lý đúng. Tuyệt đối không thay `secrets` bằng hàm random thông thường dùng cho mô phỏng hoặc trò chơi.

## 6. Salt tương tác với các thuật toán password hashing ra sao?

| Thuật toán | Salt dùng thế nào? | Điều cần chú ý |
| --- | --- | --- |
| **Argon2id** | Thư viện thường sinh salt ngẫu nhiên và lưu cùng thuật toán/chi phí trong chuỗi PHC. | Đây là lựa chọn ưu tiên cho nhiều hệ thống mới; điều chỉnh bộ nhớ, thời gian, song song theo tải thực tế. |
| **scrypt** | Hàm dùng salt riêng và tham số `N`, `r`, `p`; thư viện hoặc ứng dụng cần giữ salt/metadata đúng cách. | Là thuật toán memory-hard; dùng thư viện chuẩn để mã hóa đầy đủ thông số và kết quả. |
| **bcrypt** | Salt được tích hợp trong chuỗi bcrypt hash cùng cost. | Không cần cột salt riêng; chú ý giới hạn đầu vào 72 byte ở nhiều triển khai. |
| **PBKDF2-HMAC** | Salt là đầu vào chuẩn cùng số vòng lặp và PRF. | Cần lưu salt, thuật toán và số vòng lặp để verify; thường không memory-hard như Argon2id/scrypt. |

**Salt và work factor giải quyết hai vấn đề khác nhau:** salt hạn chế lợi ích của việc tính trước và dùng lại kết quả giữa nhiều hash; work factor làm **mỗi lần thử** tốn nhiều tài nguyên hơn. Với Argon2id/scrypt, chi phí bộ nhớ còn làm giảm hiệu quả của việc thử đoán hàng loạt trên phần cứng song song. Không chỉ cần “có salt”; còn cần chọn thuật toán và tham số chống dò đoán phù hợp.

Ví dụ: nếu cấu hình Argon2id dùng 64 MiB cho một phép hash, 30 lần xác minh đồng thời có thể cần khoảng 1,9 GiB RAM dành riêng cho vùng nhớ hashing, chưa tính các bộ phận khác. Vì vậy tăng chi phí phải đi cùng giới hạn lưu lượng đăng nhập, số yêu cầu chạy song song và giám sát tài nguyên. Đây là quyết định vận hành, không liên quan đến việc salt phải bí mật.

## 7. Phân biệt salt với pepper và các giá trị khác

| Giá trị | Có bí mật không? | Lưu ở đâu? | Mục đích |
| --- | --- | --- | --- |
| **Salt** | **Không cần bí mật.** | Thường lưu cùng password hash trong database. | Tạo hash khác nhau ngay cả khi mật khẩu giống nhau; hạn chế precomputation và tái sử dụng kết quả thử. |
| **Pepper** | **Phải bí mật.** | Secret manager/HSM hoặc vị trí tách biệt database. | Tăng một lớp bảo vệ nếu chỉ bảng dữ liệu bị lộ; cần kế hoạch quản lý/xoay vòng bí mật. |
| **Mật khẩu người dùng** | **Phải bí mật.** | Chỉ tồn tại tạm lúc nhập/xử lý; không lưu bản rõ. | Yếu tố chứng minh người dùng nắm bí mật. |
| **Khóa mã hóa** | **Phải bí mật.** | Hệ thống quản lý khóa thích hợp. | Mã hóa/giải mã dữ liệu; khác nhiệm vụ password hashing một chiều. |
| **Nonce/IV trong mã hóa** | Tùy chế độ; thường không cần bí mật nhưng có quy tắc dùng riêng. | Theo định dạng/giao thức mã hóa. | Đảm bảo tính chất an toàn cho phép mã hóa cụ thể; không thay thế salt của password hash. |

**Không dùng pepper như một salt cố định** cho toàn bộ tài khoản. Nếu áp dụng pepper, vẫn cần salt riêng và thuật toán có chi phí phù hợp. Vì pepper là bí mật chung, việc mất hoặc phải xoay vòng pepper tác động tới toàn bộ quy trình xác minh; chỉ triển khai khi có phương án quản lý và khôi phục thực tế.

## 8. Những sai lầm phổ biến về salt

| Hiểu sai hoặc cách làm sai | Cách hiểu đúng |
| --- | --- |
| “Salt phải được giấu như mật khẩu.” | Salt có thể nằm ngay cạnh hash; tính an toàn không phụ thuộc vào việc che giấu salt. |
| “Cùng mật khẩu thì hash phải giống nhau để đối chiếu.” | Với salt riêng, hash thường khác nhau; dùng `verify(password, stored_hash)`, không tạo hash mới rồi so sánh chuỗi. |
| “Lấy email làm salt là đủ.” | Email và định danh thường dự đoán được, thay đổi được và không bảo đảm tính ngẫu nhiên/riêng biệt cần thiết. |
| “Một salt bí mật dùng chung cho cả hệ thống cũng giống salt riêng.” | Không; salt cố định phá lợi ích chống dùng lại kết quả giữa các tài khoản. Bí mật chung là khái niệm pepper, yêu cầu quản lý khác. |
| “Đã salt rồi thì SHA-256 an toàn cho password.” | Salt không làm SHA-256 chậm; dùng password hashing chuyên dụng có work factor. |
| “Mỗi lần xác minh tạo một salt mới.” | `verify` phải dùng salt gốc của hash đã lưu, nếu không sẽ không khớp. |
| “Muốn nâng cấp hash chỉ cần hash lại chuỗi hash cũ với salt mới.” | Phải verify mật khẩu người dùng vừa nhập, rồi hash **chính mật khẩu đó** bằng thuật toán/cost/salt mới. |
| “Salt ngăn mọi tấn công vào đăng nhập.” | Salt chủ yếu giảm lợi thế của dò đoán offline; cần thêm TLS, rate limiting, MFA và bảo vệ phiên để chống các hướng tấn công khác. |

### Tình huống 1: hai tài khoản chọn cùng mật khẩu

Giả sử người dùng A và B cùng chọn một mật khẩu yếu. Với Argon2id và salt riêng, hai hàng `password_hash` khác nhau. Điều đó ngăn đối thủ chỉ nhìn hash để kết luận trực tiếp rằng hai người dùng cùng mật khẩu. **Tuy nhiên**, nếu đối thủ đoán đúng mật khẩu yếu, họ vẫn có thể verify ứng viên đó trên cả hai bản ghi bằng từng salt tương ứng. Salt không cứu được mật khẩu quá phổ biến.

### Tình huống 2: cơ sở dữ liệu cũ có hash không salt

Hệ thống cũ lưu `SHA-256(password)` và muốn chuyển sang Argon2id. Chỉ có hash cũ trong database thì **không biết mật khẩu gốc**; không thể tạo đúng `Argon2id(password, new_salt, cost)` từ hash cũ. Cách chuyển đổi là giữ verifier cho bản ghi cũ trong giai đoạn quá độ, xác minh mật khẩu vừa nhập, rồi tạo Argon2id hash mới với salt mới và cập nhật có điều kiện. Những tài khoản không còn đăng nhập có thể cần quy trình đặt lại mật khẩu.

### Tình huống 3: salt vô tình bị lộ trong sao lưu

Nếu một bản sao lưu lộ chuỗi hash có chứa salt, đó là tình huống nghiêm trọng vì kẻ tấn công có thể thực hiện dò đoán ngoại tuyến. Nhưng **salt bị đọc không phải lỗi thiết kế độc lập**: salt vốn được giả định công khai. Các biện pháp ứng phó cần tập trung vào đánh giá mức độ lộ hash, độ mạnh thuật toán/cost, mật khẩu yếu và tài khoản bị ảnh hưởng; có thể cần buộc đổi mật khẩu, thu hồi phiên và tăng lớp bảo vệ tùy mức độ sự cố.

## 9. Checklist tự kiểm tra thiết kế

Một triển khai salt trong authentication nên trả lời được các câu hỏi sau:

1. Salt có do thư viện password hashing đáng tin cậy tự tạo hoặc lấy từ CSPRNG không?
2. Mỗi lần tạo hash, kể cả đổi mật khẩu hoặc rehash, có salt riêng mới không?
3. Salt có đủ độ dài theo khuyến nghị của thuật toán/thư viện (thường khoảng 16 byte trở lên) không?
4. Hash lưu trong database có đủ thông tin về thuật toán, salt, tham số để verify và nâng cấp sau này không?
5. Mã đăng nhập có gọi `verify()` với **hash đã lưu**, thay vì tạo salt mới hoặc hash mới rồi so sánh chuỗi không?
6. Thuật toán có work factor đủ mạnh chống offline guessing và được benchmark theo tải thực tế không?
7. Có giới hạn tốc độ, hạn mức tính hash đồng thời, MFA khi phù hợp và bảo vệ phiên đăng nhập không?
8. Có quy trình chuyển đổi bản ghi hash cũ mà không cần khôi phục, ghi log hoặc lưu mật khẩu gốc không?

**Kết luận:** Salt là một giá trị ngẫu nhiên, riêng cho từng password hash và không cần giữ bí mật. Nó bảo vệ trước việc tính trước hoặc dùng lại kết quả đoán giữa nhiều tài khoản. Cấu trúc an toàn cần có **salt + thuật toán password hashing chuyên dụng + work factor phù hợp**, kết hợp chính sách mật khẩu và các biện pháp bảo vệ luồng đăng nhập.

**Tài liệu tham khảo:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) và [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Đối chiếu tài liệu chính thức của thư viện và yêu cầu triển khai hiện hành trước khi chọn tham số cho production.
