# Salt và rainbow table

**Salt** là một giá trị ngẫu nhiên được tạo riêng khi hệ thống băm mật khẩu. Salt được kết hợp với mật khẩu trong một **hàm băm chuyên dụng cho mật khẩu** (*password hashing function*) để làm cho hai lần băm cùng một mật khẩu thường tạo ra hai kết quả khác nhau. Mục tiêu chính là chống việc dùng lại kết quả băm tính sẵn, trong đó có **rainbow table**, và hạn chế khả năng nhận biết người dùng nào đặt cùng mật khẩu chỉ bằng cách so sánh các hash trong cơ sở dữ liệu.

Trong module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, nội dung này thuộc chương **Salt** và liên quan trực tiếp đến mục tiêu lưu, xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến**. Salt là thành phần cần thiết của password storage, nhưng **không thay thế** thuật toán băm chậm như Argon2id, scrypt, bcrypt hoặc PBKDF2; nó cũng không thay thế mật khẩu khó đoán, kiểm soát đăng nhập hoặc việc nâng cấp hash.

## 1. Vấn đề của password hash không có salt

Giả sử hệ thống lưu mật khẩu theo cách không an toàn:

```text
user_A: SHA256("abc123") -> H1
user_B: SHA256("abc123") -> H1
user_C: SHA256("mot-mat-khau-khac") -> H2
```

SHA-256 là một hàm băm **xác định**: cùng dữ liệu đầu vào luôn cho cùng kết quả. Nếu cơ sở dữ liệu lộ, kẻ tấn công không cần biết mật khẩu gốc để thấy ngay `user_A` và `user_B` có cùng mật khẩu. Họ cũng có thể tra hash trong các tập giá trị băm đã tính sẵn cho những mật khẩu phổ biến.

Vấn đề gồm hai phần khác nhau:

1. **Tính liên kết của các bản ghi:** hai người dùng có cùng mật khẩu tạo cùng hash, cho phép nhóm tài khoản theo giá trị hash. Một mật khẩu đoán đúng có thể được dùng để suy ra mật khẩu của nhiều bản ghi có hash trùng.
2. **Tái sử dụng tính toán:** kẻ tấn công có thể băm trước hàng triệu mật khẩu ứng viên một lần, rồi dùng kết quả để tra cứu ở nhiều cơ sở dữ liệu hay nhiều tài khoản cùng sử dụng công thức băm không có salt.

Ngay cả khi dùng một thuật toán băm nhanh có salt theo công thức tự chế, như `SHA256(salt || password)`, tốc độ băm vẫn rất cao đối với kẻ tấn công có GPU hay phần cứng chuyên dụng. Vì vậy **thêm salt vào một hash nhanh không biến nó thành giải pháp password storage đủ mạnh**.

### Dò đoán trực tuyến và ngoại tuyến

| Kiểu tấn công | Kẻ tấn công làm gì? | Vai trò của salt |
| --- | --- | --- |
| **Trực tuyến** (*online guessing*) | Gửi mật khẩu thử tới API đăng nhập, chịu tác động của giới hạn tốc độ và giám sát | Salt không trực tiếp ngăn gửi thử; cần rate limit, phát hiện lạm dụng, MFA hoặc passkey |
| **Ngoại tuyến** (*offline guessing*) | Có bản sao hash, tự tính các ứng viên rồi kiểm tra trên máy của mình | Salt buộc tính toán theo từng salt, giảm hiệu quả tái sử dụng bảng hash tính sẵn |
| **Tra cứu hash tính sẵn** | So sánh hash bị lộ với danh sách hoặc cấu trúc tìm kiếm đã chuẩn bị trước | Salt đủ ngẫu nhiên và riêng biệt làm bảng tính sẵn dùng chung trở nên kém hữu dụng |
| **Nhận diện mật khẩu trùng** | So sánh các giá trị hash trong bảng tài khoản | Salt riêng khiến cùng mật khẩu tạo các hash khác nhau với xác suất rất cao |

Điểm quan trọng: **rate limit của máy chủ không giới hạn tốc độ dò đoán ngoại tuyến** sau khi bảng hash đã bị sao chép. Đây là lý do phải bảo vệ ngay ở dạng dữ liệu lưu trữ.

## 2. Rainbow table là gì?

**Rainbow table** là một cấu trúc dữ liệu phục vụ việc khôi phục ứng viên đầu vào của hash bằng cách đánh đổi giữa **thời gian tính trước** và **dung lượng lưu trữ** (*time–memory trade-off*). Nó không phải một phương pháp “giải mã” hash và cũng không phải danh sách mật khẩu đơn thuần.

Một danh sách tra cứu đơn giản có thể chứa cặp `(mật khẩu ứng viên, hash)` cho mỗi mật khẩu. Rainbow table đi xa hơn: trong giai đoạn chuẩn bị, nó tạo các **chuỗi** xen kẽ giữa thao tác băm và một **hàm biến đổi đầu ra hash thành ứng viên mới** (*reduction function*). Thay vì lưu toàn bộ các phần tử trung gian, có thể chỉ lưu điểm đầu và điểm cuối của các chuỗi. Khi cần tìm một hash, thuật toán thử tái dựng các chuỗi có khả năng chứa giá trị đó.

```text
Chuẩn bị từ trước (minh họa, không phải phép mã hóa ngược):

ứng viên P0 --hash--> H0 --reduce_1--> P1
ứng viên P1 --hash--> H1 --reduce_2--> P2
ứng viên P2 --hash--> H2 --reduce_3--> P3

       lưu điểm đầu P0 và điểm cuối P3 của chuỗi
       thay vì lưu mọi cặp trung gian

Tra cứu:
hash cần kiểm tra -> thử dựng lại đường đi thích hợp
                   -> tìm chuỗi ứng viên
                   -> xác minh ứng viên bằng hàm băm gốc
```

Hàm `reduce` **không đảo ngược được hash**; nó chỉ tạo một đầu vào mới từ giá trị hash. Rainbow table thường dùng các hàm reduction khác nhau theo vị trí trong chuỗi để giảm va chạm/nhập chuỗi, rồi chấp nhận chi phí tính toán lại một phần chuỗi khi tra cứu.

### Tại sao bảng tính trước lại nguy hiểm khi không có salt?

Nếu nhiều tài khoản và nhiều hệ thống dùng cùng công thức `H = SHA256(password)`, một bảng được chuẩn bị một lần có thể dùng lại cho tất cả hash tương ứng. Chi phí tạo bảng lớn có thể được phân bổ qua số lượng lớn mục tiêu. Một mật khẩu trong tập đã bao phủ có thể được tìm mà không cần thử lại toàn bộ từ đầu cho từng người.

Rainbow table có những giới hạn: phạm vi mật khẩu, phân phối ứng viên, hàm băm, kích thước bảng và xác suất tìm được kết quả đều ảnh hưởng hiệu quả. Với mật khẩu nằm ngoài không gian bảng bao phủ, bảng không giúp khôi phục trực tiếp. Những cuộc tấn công hiện đại cũng thường dùng **dò đoán theo từ điển, quy tắc biến đổi và cracking theo mức độ ưu tiên**; thuật ngữ “rainbow table” không bao trùm mọi hình thức dò mật khẩu ngoại tuyến.

## 3. Salt làm thay đổi bài toán như thế nào?

Với salt riêng, đầu vào của hàm password hashing gồm cả mật khẩu và giá trị ngẫu nhiên:

\[
\text{storedHash}_i = \operatorname{PasswordKDF}
(\text{password}_i,\ \text{salt}_i,\ \text{params}_i)
\]

Trong đó:

- `password_i`: bí mật người dùng chọn hoặc được bộ sinh mật khẩu tạo ra.
- `salt_i`: giá trị ngẫu nhiên dành riêng cho **lần tạo hash thứ i**.
- `params_i`: tham số chi phí như mức bộ nhớ, số vòng lặp, mức song song, tùy thuật toán.
- `PasswordKDF`: hàm chuyên dùng cho mật khẩu, chẳng hạn Argon2id.

Hai người có cùng mật khẩu vẫn có thể có salt khác nhau:

```text
user_A:
  password = "vi-du-khong-dung-that"
  salt     = S_A (ngẫu nhiên)
  hash     = Argon2id(password, S_A, params) -> H_A

user_B:
  password = "vi-du-khong-dung-that"
  salt     = S_B (ngẫu nhiên, S_B khác S_A)
  hash     = Argon2id(password, S_B, params) -> H_B

Kết quả thông thường: H_A khác H_B.
```

Kẻ tấn công không còn dùng một bản ghi hash không salt tính sẵn để so khớp trực tiếp với mọi tài khoản. Nếu biết salt của từng người, họ **vẫn có thể đoán mật khẩu** bằng cách chạy lại `PasswordKDF` cho mỗi ứng viên với salt tương ứng. Nhưng chi phí tính toán phải xét đến từng salt, thay vì tái sử dụng nguyên một bảng cho tất cả.

### Vì sao không thể chuẩn bị một rainbow table chung?

Giả sử một bảng tra cứu chỉ dành cho hàm `SHA256(password)`. Sau khi hệ thống đổi thành `PasswordKDF(password, salt)` với các salt riêng, bảng cũ không còn ánh xạ trực tiếp sang hash mới. Để có bảng tính sẵn cho các giá trị salt cụ thể, kẻ tấn công phải đưa salt vào quá trình chuẩn bị. Với không gian salt đủ lớn, việc chuẩn bị trước cho **mọi salt có thể xảy ra** là không khả thi về mặt thực tế.

Ví dụ minh họa mức tăng công việc, bỏ qua tối ưu hóa và chi phí tạo bảng:

| Giả định | Không salt | Salt khác nhau trên từng bản ghi |
| --- | --- | --- |
| 1.000.000 ứng viên mật khẩu, 10.000 tài khoản | Có thể tính trước 1.000.000 giá trị hash một lần để tra nhiều tài khoản | Để kiểm tra đủ các ứng viên trên mọi tài khoản, về nguyên tắc cần các phép KDF theo từng salt, đến khoảng 10.000 × 1.000.000 phép thử |
| Hai tài khoản cùng mật khẩu | Giá trị hash bằng nhau với cùng thuật toán/tham số | Hash khác nhau với xác suất rất cao |
| Một hash bị đoán đúng | Có thể nhận ra ngay các bản ghi khác trùng hash | Không trực tiếp biết tài khoản khác có cùng mật khẩu chỉ qua so sánh hash |

Đây là mô hình giải thích **chi phí tái sử dụng tính toán**, không phải bảo đảm kẻ tấn công sẽ buộc thử hết 10 tỷ ứng viên theo đúng thứ tự. Họ có thể nhắm vào một tài khoản, ưu tiên mật khẩu phổ biến hoặc dừng khi tìm thấy ứng viên phù hợp. Với hash nhanh, ngay cả phép thử riêng cho từng salt vẫn có thể rất rẻ; vì vậy salt cần đi cùng thuật toán băm chậm.

## 4. Salt cần có các tính chất nào?

### 4.1. Ngẫu nhiên và hầu như không trùng nhau

Salt nên được sinh bằng bộ sinh số ngẫu nhiên an toàn về mật mã (*cryptographically secure random number generator*, CSPRNG). Trong các thiết kế phổ biến, salt **128 bit (16 byte)** hoặc độ dài thích hợp do thư viện password hashing hỗ trợ là lựa chọn thực tế. Khi sinh độc lập từ không gian 128 bit, xác suất vô tình trùng salt trong số lượng tài khoản thông thường là cực nhỏ.

“Duy nhất” ở đây là **mục tiêu đạt được với xác suất rất cao nhờ ngẫu nhiên đủ rộng**, không phải yêu cầu tự tạo số thứ tự theo từng tài khoản. Một salt được sinh mới ở lần đăng ký hoặc đổi mật khẩu; **cùng một người dùng đổi mật khẩu cũng cần salt mới**. Thư viện đáng tin cậy thường sinh salt tự động khi gọi API tạo hash.

Không nên dùng các giá trị sau như cơ chế sinh salt mặc định:

- Một chuỗi cố định cho toàn ứng dụng hoặc cho mọi người dùng, ví dụ `companySalt2026`.
- Email, tên người dùng hoặc ID tài khoản được dùng trực tiếp làm salt.
- Timestamp, tên máy chủ, số tăng dần hay đầu ra của bộ sinh số giả ngẫu nhiên không an toàn.
- Một salt lưu trong cấu hình rồi tái sử dụng ở mọi lần băm.

Đặc biệt, một **salt chung toàn hệ thống** tuy có thể làm hỏng bảng rainbow đã chuẩn bị cho hash không salt, nhưng khi salt chung bị biết, kẻ tấn công có thể lại chuẩn bị **một bảng mới dùng lại cho mọi tài khoản**. Điều này đánh mất lợi ích cô lập của salt riêng.

### 4.2. Salt là công khai, không phải “mật khẩu thứ hai”

**Salt không cần giữ bí mật.** Nó thường được lưu ngay cạnh hash, đôi khi nằm trong cùng một chuỗi theo định dạng mà thư viện sử dụng. Khi xác minh, hệ thống lấy salt đã lưu để tính toán từ mật khẩu người dùng nhập.

Không cần mã hóa salt để việc hashing được an toàn, và không được đánh đồng salt với **pepper**:

| Thuộc tính | Salt | Pepper |
| --- | --- | --- |
| Mục đích | Tách biệt mỗi lần băm, cản việc dùng lại bảng tính sẵn | Bổ sung bí mật ngoài cơ sở dữ liệu theo một thiết kế được kiểm chứng |
| Có bí mật không? | **Không** | **Có** |
| Phạm vi điển hình | Mỗi lần tạo hash, gần như luôn khác nhau | Có thể dùng chung cho nhóm hash tùy cách thiết kế |
| Nơi lưu | Cùng hash, trong DB hoặc chuỗi định dạng chuẩn | Kho bí mật/thiết bị quản lý khóa, tách biệt với DB |
| Có thay thế salt không? | Không áp dụng | **Không**, vẫn cần salt riêng |
| Có giải quyết mật khẩu yếu không? | Không | Không bảo đảm; phụ thuộc việc bảo vệ bí mật và thiết kế |

Pepper có thể làm giảm rủi ro trong kịch bản **chỉ lộ database**, nhưng nó bổ sung khó khăn về xoay vòng khóa và phục hồi tài khoản. Không tự nối pepper vào dữ liệu rồi coi như một KDF chuẩn; cần dùng thiết kế và thư viện đã được đánh giá.

### 4.3. Lưu đúng thông số để xác minh được

Một chuỗi Argon2id thường dùng định dạng gần với PHC string, ví dụ **sơ đồ minh họa**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Các phần thể hiện thuật toán, phiên bản, tham số chi phí, salt và kết quả băm. Chuỗi này **không phải mật khẩu mã hóa** để giải ngược. Salt và tham số được giữ lại vì lúc đăng nhập cần tái tạo đúng phép tính khi kiểm tra ứng viên.

Với bcrypt, scrypt và PBKDF2, các thư viện và framework có thể dùng định dạng khác, nhưng nguyên tắc vẫn là **lưu salt, tham số và thông tin định danh thuật toán** cùng kết quả. Khi đổi chính sách, hệ thống nhận ra hash cũ để xác minh hoặc nâng cấp.

## 5. Thực hành với Argon2id: thư viện tự quản lý salt

Ví dụ Python sử dụng gói `argon2-cffi` cho thấy cách tạo hai hash của cùng một mật khẩu và cách xác minh. Cài thư viện trong môi trường phù hợp bằng `pip install argon2-cffi`. Các tham số chỉ dùng **minh họa**; hệ thống thật phải benchmark CPU/RAM và mức đồng thời trước khi chọn.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


hasher = PasswordHasher(
    time_cost=3,        # số lượt xử lý
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,        # 16 byte = 128 bit
)


def store_new_password(password: str) -> str:
    # Mỗi lần gọi hash(), thư viện sinh salt ngẫu nhiên mới.
    # Lưu chuỗi kết quả, không lưu password.
    return hasher.hash(password)


def verify_and_upgrade(
    password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None


# Ví dụ chỉ để kiểm tra nguyên tắc, không dùng mật khẩu thật:
sample_password = "chi-la-vi-du-khong-dung-cho-tai-khoan"
first = store_new_password(sample_password)
second = store_new_password(sample_password)

assert first != second  # do salt khác nhau
assert hasher.verify(first, sample_password)
assert hasher.verify(second, sample_password)
```

Mặc dù `first` và `second` khác nhau, cả hai xác minh cùng mật khẩu ví dụ thành công. Đó là hành vi **đúng và mong đợi**. Khi xác minh, `hasher.verify` đọc salt và tham số từ chuỗi lưu trữ rồi tính phép kiểm tra tương ứng; người lập trình không nên tự sinh salt mới ở bước xác minh.

Trong dịch vụ thật, kết quả `verify_and_upgrade` cần được tích hợp với cơ sở dữ liệu và điều khiển lỗi phù hợp:

1. **Đăng ký/đổi mật khẩu:** lấy mật khẩu hợp lệ, gọi `store_new_password`, lưu chuỗi hash định dạng chuẩn. Không log mật khẩu, salt/hash toàn phần hoặc request body nhạy cảm.
2. **Đăng nhập:** tra bản ghi cần thiết, gọi `verify_and_upgrade` với mật khẩu nhập và hash đã lưu; chỉ cấp phiên khi xác minh thành công. Với tài khoản không tồn tại, thiết kế xử lý lỗi và độ trễ phù hợp để giảm lộ thông tin về tài khoản.
3. **Nâng cấp hash:** nếu có `new_hash`, thay hash theo thao tác cập nhật có điều kiện, ví dụ chỉ cập nhật khi hash trong DB vẫn bằng giá trị đã đọc. Như vậy không ghi đè một lần đổi mật khẩu xảy ra đồng thời.
4. **Mật khẩu sai hoặc hash lỗi:** không cấp phiên, không cập nhật hash; phản hồi cho người dùng phải đủ chung để tránh liệt kê tài khoản. Hệ thống có thể ghi mã lỗi kỹ thuật, nhưng không ghi đầu vào bí mật.

Nếu đơn giản gọi `hash(password)` ở đăng nhập rồi so sánh hai chuỗi hash bằng nhau, kiểm tra sẽ **sai** vì salt mới làm chuỗi kết quả thay đổi. Hãy luôn dùng API xác minh của thư viện.

### Nếu không dùng Argon2id?

| Thuật toán | Salt và xác minh | Lưu ý liên quan đến rainbow table |
| --- | --- | --- |
| **Argon2id** | Thư viện tạo salt riêng, lưu tham số thời gian/bộ nhớ/song song, xác minh bằng API có sẵn | Salt cản tra cứu trước; cơ chế tốn bộ nhớ làm mỗi phép thử đắt hơn |
| **scrypt** | Sinh salt độc lập, lưu `N`, `r`, `p` cùng kết quả; xác minh qua thư viện tin cậy | Salt cản dùng lại bảng tính sẵn; cấu hình chi phí CPU/RAM phù hợp |
| **bcrypt** | Thư viện thường tự sinh salt và mã hóa cost vào chuỗi hash | Salt riêng cản dùng lại bảng; nhiều triển khai có giới hạn đầu vào khoảng 72 byte, cần kiểm tra cách xử lý mật khẩu dài |
| **PBKDF2-HMAC** | Sinh salt bằng CSPRNG, lưu thuật toán PRF và số vòng lặp, so sánh kết quả an toàn | Salt vẫn cần thiết nhưng PBKDF2 chủ yếu tốn CPU, nên phải chọn và cập nhật số vòng lặp phù hợp |

Không sử dụng chung một con số vòng lặp để kết luận thuật toán nào mạnh hơn. Mỗi thuật toán có tham số, đặc tính tài nguyên và mức hỗ trợ phần cứng khác nhau.

## 6. Các giới hạn của salt và những hiểu nhầm phổ biến

**Hiểu nhầm 1: “Salt giấu mật khẩu vì người tấn công không biết salt.”** Sai. Salt thường được lưu công khai trong hash; lợi ích của nó đến từ việc **mỗi bản ghi có một salt khác nhau**, khiến dữ liệu tiền tính toán khó dùng lại.

**Hiểu nhầm 2: “Đã có salt nên dùng SHA-256 trực tiếp vẫn ổn.”** Sai. SHA-256 thuần là hàm rất nhanh, không được thiết kế để làm chậm thử mật khẩu; cần một hàm password hashing chuyên dụng với chi phí cấu hình được.

**Hiểu nhầm 3: “Salt dài làm mật khẩu có thêm 128 bit entropy.”** Sai. Mật khẩu người dùng vẫn có độ khó đoán vốn có. Salt giúp các hash độc lập và cản bảng tính sẵn; nó **không thêm 128 bit vào bí mật của người dùng**.

**Hiểu nhầm 4: “Hai hash khác nhau chứng tỏ hai mật khẩu khác nhau.”** Sai. Có salt ngẫu nhiên, hai hash khác nhau vẫn có thể tương ứng với **cùng một mật khẩu**. Vì vậy không dùng cách so sánh chuỗi hash giữa người dùng để kiểm tra họ có mật khẩu giống nhau hay không.

**Hiểu nhầm 5: “Tạo salt mới khi đăng nhập sẽ tăng bảo mật.”** Sai. Salt khi xác minh phải là **salt đã dùng để tạo hash đang lưu**. Salt mới chỉ được sinh khi tạo một hash mới, chẳng hạn đổi mật khẩu hoặc rehash sau khi xác minh thành công.

**Hiểu nhầm 6: “Salt ngăn mọi dạng cracking và credential stuffing.”** Sai. Với salt đã biết, kẻ tấn công vẫn thử từng ứng viên. Salt không ngăn người dùng chọn mật khẩu quá phổ biến, không bảo vệ mật khẩu bản rõ bị ghi log, và không chặn thử thông tin đăng nhập đã lộ trên website khác.

**Hiểu nhầm 7: “Hash có salt được bảo vệ như mật khẩu đã mã hóa.”** Sai. Password hashing không cung cấp chức năng giải mã. Các hệ thống cần xác minh thì lưu hash; các hệ thống cần khôi phục bí mật, như kho password manager, cần mô hình mã hóa và quản lý khóa thích hợp.

## 7. Nâng cấp từ hash không có salt hoặc salt dùng chung

Một hệ thống cũ có thể đang lưu `MD5(password)`, `SHA256(password)` hoặc hash có một salt chung. Không nên cố “thêm salt” bằng cách băm hash cũ một lần rồi tuyên bố dữ liệu an toàn tương đương Argon2id với mật khẩu gốc. **Hash cũ đã bị lộ vẫn có thể tiếp tục bị khai thác**, và một lớp băm bên ngoài không xóa được các rủi ro lịch sử.

Quy trình di trú khả thi tùy loại dữ liệu hiện có:

1. Xác định định dạng và thuật toán của hash cũ trong cơ sở dữ liệu. Chuẩn bị logic xác minh tương thích **chỉ cho những định dạng còn được phép hỗ trợ tạm thời**, với kiểm soát giới hạn và xử lý lỗi phù hợp.
2. Khi người dùng đăng nhập, dùng quy trình cũ để **xác minh mật khẩu vừa nhập**. Nếu thành công, hệ thống có mật khẩu gốc trong thời gian ngắn để tạo **hash mới bằng Argon2id/scrypt/... với salt mới**.
3. Ghi hash mới cùng metadata theo định dạng chuẩn, bằng thao tác cập nhật có điều kiện để tránh ghi đè thay đổi đồng thời.
4. Với tài khoản không đăng nhập hoặc hash cũ quá rủi ro, yêu cầu đặt lại mật khẩu an toàn. Không thể khôi phục mật khẩu gốc từ hash để tự chuyển đổi đúng nghĩa nếu người dùng không cung cấp lại.
5. Lên kế hoạch ngừng chấp nhận định dạng yếu, rà soát bản sao lưu/log đã chứa hash cũ và theo dõi tỷ lệ tài khoản đã chuyển đổi.

Khi có thông tin mới về lỗ hổng hoặc thay đổi năng lực phần cứng, hệ thống có thể tăng tham số chi phí. **Rehash** sau xác minh thành công sử dụng lại **mật khẩu vừa nhập**, nhưng sinh **salt mới** theo chính sách và thư viện hiện tại. Không lấy hash cũ làm “mật khẩu” đầu vào cho hàm mới rồi xem là di trú hoàn tất.

## 8. Đặt salt vào toàn bộ hệ thống bảo vệ đăng nhập

Salt chỉ giải quyết một phần của mô hình đe dọa. Thiết kế đầy đủ cần kết hợp:

| Lớp bảo vệ | Nguy cơ được giảm | Salt đóng vai trò gì? |
| --- | --- | --- |
| Mật khẩu ngẫu nhiên dài / passphrase khó đoán | Mật khẩu phổ biến bị thử sớm | Salt không thay thế entropy của bí mật |
| Argon2id, scrypt, bcrypt hoặc PBKDF2 có chi phí phù hợp | Thử nhiều ứng viên ngoại tuyến với tốc độ cao | Salt cản chia sẻ tính toán giữa các bản ghi; KDF tăng chi phí mỗi lần thử |
| Rate limiting, giám sát và chống lạm dụng | Dò đoán **trực tuyến** qua API | Salt không trực tiếp hạn chế request |
| MFA và passkey | Chiếm tài khoản qua mật khẩu đã biết, phishing tùy cơ chế | Salt không cung cấp yếu tố xác thực thứ hai |
| Không log mật khẩu/hash/token | Lộ bản rõ hoặc bản sao hash qua telemetry/debug | Salt không bảo vệ mật khẩu bị ghi nguyên văn |
| Phân quyền DB, bảo vệ sao lưu và quản lý bí mật | Đánh cắp hash/pepper/khóa | Giảm cơ hội kẻ tấn công lấy dữ liệu để dò ngoại tuyến |
| Rehash và chính sách nâng cấp | Thuật toán/tham số trở nên lỗi thời | Sinh salt mới khi tạo hash theo chính sách mới |

Khi hiệu chỉnh chi phí, đừng chỉ nghĩ “chậm hơn sẽ tốt hơn”. Argon2id và scrypt có thể tiêu thụ nhiều RAM trên mỗi tác vụ. Hệ thống cần kiểm thử độ trễ với tải đăng nhập hợp lệ, mức đồng thời và kịch bản bị gửi nhiều request gây nghẽn. Dùng rate limit và kiểm soát tài nguyên phù hợp để tránh biến hàm băm có chi phí cao thành điểm bị lợi dụng gây từ chối dịch vụ.

## 9. Bài tập áp dụng và tiêu chí đánh giá

### Tình huống: ba cách lưu hash

Một dịch vụ có 10.000 tài khoản và nhiều người dùng vô tình chọn cùng một mật khẩu. Nhóm phát triển cân nhắc ba phương án:

- **A:** `SHA256(password)`, không salt.
- **B:** `SHA256(globalSalt || password)`, một salt chung cho toàn hệ thống.
- **C:** `Argon2id(password, randomSaltPerHash, params)`, sinh salt mới cho mỗi lần băm.

Hãy so sánh:

| Câu hỏi | A | B | C |
| --- | --- | --- | --- |
| Hash của hai người dùng cùng mật khẩu có trùng không? | Có | Có, nếu cùng salt chung | Thông thường không |
| Bảng tính sẵn cho SHA-256 không salt có dùng trực tiếp không? | Có thể | Không trực tiếp, nhưng có thể tính bảng mới cho salt chung | Không trực tiếp, cần xét salt riêng |
| Có thể tái sử dụng tính toán cho nhiều tài khoản không? | Rất dễ | Vẫn dễ sau khi biết salt chung | Khó hơn vì mỗi salt khác nhau |
| Mỗi phép thử có cơ chế chi phí password hashing không? | Không | Không | Có, theo tham số Argon2id |
| Phù hợp để lưu mật khẩu hiện đại? | Không | Không | Có thể, nếu cấu hình và vận hành đúng |

**Kết luận của tình huống:** C giải quyết đồng thời việc cô lập salt và làm phép thử tốn tài nguyên hơn. Nhưng nếu người dùng đặt mật khẩu dễ đoán hoặc ứng dụng làm lộ mật khẩu qua log, C vẫn không bảo đảm an toàn tuyệt đối.

### Câu hỏi tự kiểm tra

**Câu 1.** Hai tài khoản dùng cùng một mật khẩu nhưng hash lưu khác nhau. Có thể kết luận tài khoản nào dùng mật khẩu mạnh hơn không?

**Giải thích:** Không. Salt khác nhau có thể tạo hash khác nhau cho cùng mật khẩu. Hash không cung cấp phép đo trực tiếp độ mạnh của mật khẩu gốc.

**Câu 2.** Vì sao lưu salt ngay cạnh hash không làm mất lợi ích của salt?

**Giải thích:** Salt không phải bí mật. Nó làm cho mỗi hash phụ thuộc vào một giá trị riêng, phá khả năng dùng chung bảng đã tính trước. Kẻ tấn công biết salt vẫn phải tính theo salt đó cho từng ứng viên.

**Câu 3.** Nếu toàn bộ tài khoản sử dụng cùng salt ngẫu nhiên 128 bit được sinh một lần lúc cài hệ thống, điểm yếu còn lại là gì?

**Giải thích:** Độ ngẫu nhiên của salt chung không giúp cô lập các tài khoản. Sau khi biết salt này, kẻ tấn công vẫn có thể tái sử dụng hash tính sẵn cho nhiều tài khoản và nhận diện mật khẩu trùng.

**Câu 4.** Có nên tạo salt mới mỗi lần người dùng nhập mật khẩu để đăng nhập không?

**Giải thích:** Không. Xác minh cần salt đã lưu với hash. Chỉ sinh salt mới khi **tạo hash mới** như đăng ký, đổi mật khẩu hoặc rehash sau khi xác minh.

**Câu 5.** Thêm salt cho SHA-256 có đủ để chống thử mật khẩu ngoại tuyến với phần cứng mạnh không?

**Giải thích:** Không. Salt chống bảng tính sẵn dùng chung nhưng SHA-256 vẫn quá nhanh. Cần hàm password hashing chuyên dụng, cấu hình chi phí thích hợp, cùng mật khẩu khó đoán và bảo vệ luồng đăng nhập.

### Checklist khi review thiết kế

- [ ] Tạo salt mới bằng CSPRNG cho **mỗi lần tạo hash**, không dùng chung toàn hệ thống.
- [ ] Thư viện password hashing tin cậy chịu trách nhiệm sinh, lưu và diễn giải salt; ứng dụng không tự thiết kế công thức nối chuỗi.
- [ ] Chuỗi lưu trữ chứa thuật toán/phiên bản, tham số chi phí, salt và hash để hỗ trợ xác minh/nâng cấp.
- [ ] Có thử nghiệm chứng minh băm cùng mật khẩu hai lần tạo các chuỗi khác nhau và cả hai đều xác minh thành công.
- [ ] Không dùng hash nhanh thuần hoặc hash nhanh chỉ nối salt làm cơ chế lưu mật khẩu.
- [ ] Tính toán và đo mức chi phí băm trên hạ tầng thật, bao gồm tải đồng thời và giới hạn tài nguyên.
- [ ] Mật khẩu, hash và token không bị ghi vào log, trace hoặc bản sao dữ liệu kém bảo vệ.
- [ ] Có lộ trình di trú hash yếu, rehash và đặt lại mật khẩu an toàn khi cần.

**Salt làm cho kết quả password hashing phụ thuộc vào từng lần tạo hash, khiến rainbow table và các bảng hash tính sẵn khó tái sử dụng trên nhiều tài khoản.** Nó không làm mật khẩu tự nhiên mạnh hơn và không ngăn việc thử một ứng viên với salt đã biết. Thiết kế password storage an toàn cần kết hợp salt ngẫu nhiên riêng, thuật toán chuyên dụng với chi phí phù hợp, quy trình nâng cấp hash và bảo vệ toàn bộ luồng đăng nhập.
