# Rainbow table: mối đe dọa với mật khẩu đã băm

## 1. Rainbow table là gì?

**Rainbow table** (bảng cầu vồng) là một kỹ thuật **tính toán trước** để tìm lại đầu vào có thể tạo ra một giá trị hash. Trong bối cảnh mật khẩu, kẻ tấn công chuẩn bị sẵn dữ liệu từ nhiều mật khẩu ứng viên, sau đó tận dụng dữ liệu này để dò những password hash thu được từ hệ thống bị xâm nhập.

Rainbow table đặc biệt đáng chú ý khi hệ thống sử dụng **hàm băm nhanh và không có salt**, chẳng hạn lưu trực tiếp `MD5(password)` hoặc `SHA256(password)`. Cùng một mật khẩu luôn tạo ra cùng một giá trị băm; phần tính toán trước có thể được tái sử dụng để tấn công nhiều tài khoản, nhiều cơ sở dữ liệu và nhiều lần rò rỉ.

Không nên hiểu “khôi phục mật khẩu từ hash” là **giải mã hash**. Hàm băm mật mã không có thao tác giải mã như AES. Rainbow table tìm **một đầu vào ứng viên** có hash trùng với giá trị đích bằng cách khai thác công sức đã tính toán từ trước. Với mật khẩu đủ yếu, đầu vào tìm được thường chính là mật khẩu của người dùng.

> **Thông điệp chính:** Salt ngẫu nhiên, riêng cho mỗi bản ghi ngăn việc tái sử dụng hàng loạt bảng tính trước. Thuật toán password hashing chuyên dụng như Argon2id làm mỗi lần thử mật khẩu tốn tài nguyên hơn. Cả hai cần đi cùng nhau.

## 2. Rainbow table nằm ở đâu trong mô hình đe dọa?

Giả sử ứng dụng có bảng người dùng chứa tên đăng nhập và dữ liệu xác minh mật khẩu. Kẻ tấn công lấy được bản sao bảng này từ bản sao lưu bị lộ, tài khoản cơ sở dữ liệu bị chiếm quyền hoặc lỗ hổng trong ứng dụng.

| Thành phần | Giả định trong kịch bản |
| --- | --- |
| Tài sản cần bảo vệ | Mật khẩu người dùng, tài khoản đăng nhập và những dịch vụ khác có thể bị ảnh hưởng bởi việc dùng lại mật khẩu |
| Điểm truy cập của kẻ tấn công | Bản sao dữ liệu chứa password hash; có thể biết thuật toán, tham số và salt nếu có |
| Khả năng của kẻ tấn công | Tính hash, chuẩn bị bảng trước khi có dữ liệu đích, tra cứu bảng và kiểm tra mật khẩu ứng viên **ngoại tuyến** |
| Mục tiêu | Tìm mật khẩu khớp với hash, chiếm tài khoản hoặc thử mật khẩu đó trên dịch vụ khác |
| Điều kiện khiến rainbow table hữu ích | Hash không có salt hoặc sử dụng salt cố định/tái sử dụng rộng rãi; thuật toán đủ nhanh; mật khẩu thuộc không gian đoán được |
| Ranh giới phòng vệ | Dữ liệu trong cơ sở dữ liệu đã bị lộ; mọi giới hạn yêu cầu tại màn hình đăng nhập không kiểm soát được số phép thử hash ngoại tuyến |

Đây là một dạng **offline password cracking** (dò mật khẩu ngoại tuyến). Kẻ tấn công tự thực hiện các phép tính trên máy của họ, vì thế hệ thống không nhìn thấy mỗi lần thử và không thể chặn bằng cách khóa tài khoản sau vài lần đăng nhập sai.

Rainbow table thường có lợi khi kẻ tấn công định khai thác **nhiều giá trị hash sử dụng cùng một phép băm**. Nếu mục tiêu là một hash đơn lẻ, việc đoán bằng từ điển hoặc vét cạn trực tiếp đôi khi kinh tế hơn công sức tạo bảng. Chọn kỹ thuật nào còn phụ thuộc độ yếu của mật khẩu, chi phí tính hash, dung lượng lưu trữ và dữ liệu chuẩn bị sẵn.

## 3. Rainbow table hoạt động như thế nào?

### 3.1. Ý tưởng đánh đổi thời gian và bộ nhớ

Một “bảng tra cứu đầy đủ” có thể lưu mọi cặp `mật khẩu -> hash` trong phạm vi đã chọn. Cách này nhanh khi tra cứu nhưng tốn rất nhiều dung lượng lưu trữ.

Rainbow table dùng một kỹ thuật **đánh đổi thời gian – bộ nhớ** (*time–memory tradeoff*). Thay vì lưu tất cả cặp giá trị, nó tạo ra nhiều **chuỗi** (*chain*) bằng cách lần lượt:

1. Lấy một mật khẩu ứng viên `p`.
2. Tính `H(p)`, trong đó `H` là hàm băm mục tiêu.
3. Dùng một **hàm rút gọn** (*reduction function*, ký hiệu `Rᵢ`) để biến hash thành một ứng viên mật khẩu mới trong miền tìm kiếm.
4. Lặp lại cho đến cuối chuỗi; thường chỉ lưu **điểm đầu** và **điểm cuối** cùng thông tin cấu hình của chuỗi.

Ví dụ ký hiệu cho một chuỗi ba bước:

```text
p0 --H--> h0 --R1--> p1 --H--> h1 --R2--> p2 --H--> h2 --R3--> p3

Lưu vào bảng: (p0, p3)
```

Ở đây `R1`, `R2`, `R3` không phải hàm nghịch đảo của `H`. Chúng chỉ ánh xạ kết quả băm về miền ứng viên mật khẩu, ví dụ chuỗi gồm sáu chữ số. **Không có bước nào giải ngược một hash thành mật khẩu.**

Khác với một số kỹ thuật chuỗi băm đời trước dùng cùng phép rút gọn tại mọi vị trí, rainbow table dùng **các hàm rút gọn khác nhau theo từng cột**. Cách tổ chức này giảm tác hại của việc nhiều chuỗi nhập vào nhau, giúp bao phủ nhiều ứng viên hơn so với việc lặp cùng một hàm rút gọn.

```mermaid
flowchart LR
    A["p0: mật khẩu đầu"] -->|"H"| B["h0"]
    B -->|"R1"| C["p1"]
    C -->|"H"| D["h1"]
    D -->|"R2"| E["p2"]
    E -->|"H"| F["h2"]
    F -->|"R3"| G["p3: mật khẩu cuối"]
```

Sơ đồ chỉ minh họa một chuỗi. Bảng thực tế gồm nhiều chuỗi với điểm đầu khác nhau; điểm đầu và điểm cuối được lập chỉ mục để phục vụ tìm kiếm. Do chuỗi có thể trùng hoặc chồng lấn, độ bao phủ thực tế không đơn giản bằng số chuỗi nhân số bước.

### 3.2. Tra cứu một hash bị lộ

Giả sử kẻ tấn công có hash đích `h*`. Vì không biết hash đó thuộc vị trí nào trong chuỗi, họ thử các **vị trí có thể có**: áp dụng các hàm rút gọn tương ứng từ vị trí giả định đến cuối chuỗi, rồi xem có tạo ra điểm cuối nào đang được lưu trong bảng hay không.

Khi tìm thấy một điểm cuối khớp, kẻ tấn công tái tạo chuỗi từ điểm đầu đã lưu và kiểm tra từng ứng viên bằng `H(candidate) == h*`. Nếu không ứng viên nào khớp, đó là một trường hợp khớp điểm cuối nhưng **không tìm được mật khẩu**. Nếu có ứng viên khớp, việc dò thành công.

```mermaid
flowchart TD
    A["Hash đích h* bị lộ"] --> B["Giả định h* nằm ở từng vị trí trong chuỗi"]
    B --> C["Tính tiếp các R và H đến điểm cuối"]
    C --> D{"Điểm cuối có trong bảng?"}
    D -->|"Không"| E["Thử vị trí khác hoặc thất bại"]
    D -->|"Có"| F["Tái tạo chuỗi từ điểm đầu đã lưu"]
    F --> G{"Có ứng viên H(p) = h*?"}
    G -->|"Có"| H["Tìm thấy mật khẩu ứng viên"]
    G -->|"Không"| E
```

Kỹ thuật này tiết kiệm chỗ lưu so với giữ toàn bộ cặp mật khẩu–hash, đổi lại phải thực hiện thêm phép tính khi truy vấn. Nó **không đảm bảo** tìm ra một mật khẩu bất kỳ: bảng chỉ bao phủ một phần không gian ứng viên và có thể chứa các chuỗi giao nhau.

## 4. Vì sao hash không có salt nguy hiểm?

Xét một dịch vụ lưu `SHA256(password)` cho mỗi tài khoản. Nếu An và Bình dùng cùng mật khẩu, hai bản ghi có cùng hash. Kẻ tấn công có thể:

- Phát hiện những tài khoản trùng mật khẩu thông qua hash trùng nhau.
- Chuẩn bị bảng hoặc dữ liệu dò đoán trước khi đánh cắp cơ sở dữ liệu.
- Dùng lại kết quả tính toán trên nhiều bản ghi, thậm chí trên nhiều dịch vụ cùng thuật toán và cùng cách xử lý mật khẩu.

Ví dụ minh họa:

| Tài khoản | Cách tạo hash | Kết quả quan sát |
| --- | --- | --- |
| An | `SHA256("matkhau-yeu")` | `H` |
| Bình | `SHA256("matkhau-yeu")` | `H` — trùng An |
| Chi | `SHA256("matkhau-khac")` | `H2` — khác |

`H` và `H2` là ký hiệu, không phải giá trị SHA-256 cụ thể. Ở mô hình này, nếu bảng tính trước đã tìm được `"matkhau-yeu"` cho `H`, nó có thể được tận dụng cho cả An và Bình.

Một lỗi gần tương tự là sử dụng **salt cố định cho tất cả người dùng**, ví dụ `SHA256("salt-toan-he-thong" + password)`. Cách này thay đổi hash so với công thức không salt, nhưng mọi tài khoản vẫn dùng chung một phép biến đổi; bảng tính trước có thể được tạo riêng cho salt chung đó. Salt dự đoán được từ ID hoặc tên người dùng cũng không đáp ứng yêu cầu **salt ngẫu nhiên, duy nhất trên thực tế**.

## 5. Salt ngăn rainbow table bằng cách nào?

**Salt** là giá trị ngẫu nhiên được sinh độc lập cho từng lần tạo password hash. Một bản ghi lưu cả salt và hash; salt **không cần bí mật**.

Về mặt khái niệm:

```text
An:   HashPassword("matkhau-yeu", salt_A, cost) -> verifier_A
Bình: HashPassword("matkhau-yeu", salt_B, cost) -> verifier_B

salt_A != salt_B  =>  verifier_A thường khác verifier_B
```

Nếu có salt riêng, kết quả tính trước cho `salt_A` không thể dùng trực tiếp để dò `verifier_B` có `salt_B`. Muốn lập bảng sẵn để tái sử dụng trên số lượng lớn salt ngẫu nhiên, kẻ tấn công phải bao phủ rất nhiều khả năng salt; chi phí này trở nên không thực tế khi salt đủ dài và sinh đúng cách.

**Điều salt không làm được:** Nếu đã đánh cắp một bản ghi gồm salt và hash, kẻ tấn công vẫn có thể thử từng mật khẩu ứng viên với **salt đã biết**. Salt làm mất lợi thế của việc dùng lại bảng tính trước trên nhiều bản ghi; nó **không tăng độ khó đoán của bản thân mật khẩu** và không chặn dò từ điển cho một tài khoản cụ thể.

Một ứng dụng nên để thư viện password hashing tự sinh salt từ nguồn ngẫu nhiên mật mã, thường ở mức ít nhất 128 bit theo cấu hình thư viện; khi người dùng đổi hoặc đặt lại mật khẩu thì tạo salt mới. Không dùng timestamp, tên người dùng, số thứ tự hoặc cùng một hằng số cho mọi tài khoản làm salt.

## 6. Vì sao chỉ thêm salt vào SHA-256 vẫn chưa đủ?

Salt xử lý vấn đề **tính trước và tái sử dụng kết quả**. Nhưng SHA-256, SHA-3 và nhiều hàm băm thông thường được tối ưu để chạy nhanh. Sau khi có cơ sở dữ liệu và salt, kẻ tấn công vẫn có thể thử rất nhiều mật khẩu ứng viên với chi phí thấp, đặc biệt trên phần cứng chuyên dụng.

Do đó, lưu `SHA256(salt + password)` là một cải tiến so với lưu `SHA256(password)` đối với rainbow table, **nhưng không phải cơ chế lưu mật khẩu đạt yêu cầu**. Cách đúng là dùng thuật toán password hashing chuyên dụng:

| Thuật toán | Vai trò đối với tấn công ngoại tuyến | Lưu ý |
| --- | --- | --- |
| **Argon2id** | Cho phép điều chỉnh thời gian, bộ nhớ và song song; bộ nhớ lớn làm tăng chi phí tính đồng thời nhiều ứng viên | Thường là lựa chọn ưu tiên cho hệ thống mới nếu môi trường hỗ trợ |
| **scrypt** | Dùng nhiều bộ nhớ, tăng chi phí thử song song | Cần cấu hình tham số phù hợp với tải và tài nguyên |
| **bcrypt** | Có tham số `cost` để tăng lượng công việc mỗi phép thử | Cần chú ý giới hạn đầu vào khoảng 72 byte ở các triển khai phổ biến và xác nhận hành vi thư viện |
| **PBKDF2** | Tăng chi phí CPU bằng số vòng lặp; không có cơ chế tốn bộ nhớ tương đương Argon2id | Phù hợp khi có ràng buộc tương thích hoặc tiêu chuẩn; cấu hình vòng lặp phải được cập nhật |

Các thuật toán này vẫn dùng **salt riêng cho bản ghi**. Tham số chi phí cần được hiệu chỉnh bằng đo đạc trên hạ tầng thật, với tải đăng nhập và khả năng chịu đựng tấn công gây cạn tài nguyên. Không có một cấu hình tối ưu bất biến cho mọi hệ thống.

Vì sao giải pháp hai lớp quan trọng:

- **Salt riêng:** phá khả năng tái sử dụng một bảng rainbow chung cho nhiều hash.
- **Hash chậm / tốn bộ nhớ:** khiến ngay cả việc dò ứng viên cho **một bản ghi với salt đã biết** cũng tốn kém hơn.
- **Mật khẩu khó đoán:** làm giảm xác suất một thử đoán thành công. Không thuật toán nào biến mật khẩu như `123456` thành bí mật mạnh.

## 7. Phân biệt rainbow table với các kiểu dò mật khẩu khác

| Kỹ thuật | Cách thực hiện | Dùng tính toán trước? | Salt riêng có ngăn hoàn toàn? |
| --- | --- | --- | --- |
| **Rainbow table** | Dựng và lưu điểm đầu/cuối các chuỗi hash–reduction, rồi tra cứu hash mục tiêu | Có, đây là lợi thế cốt lõi | Phá khả năng tái sử dụng bảng rộng rãi, nhưng không ngăn thử từng ứng viên |
| **Bảng hash tra cứu đầy đủ** (*lookup table*) | Lưu trực tiếp nhiều cặp `password -> hash` | Có, nhưng lưu nhiều hơn | Phải tạo dữ liệu tương ứng với từng salt, nếu muốn có lợi thế tra cứu |
| **Dictionary attack** | Thử danh sách mật khẩu phổ biến, biến thể và tổ hợp có khả năng cao | Có thể có dữ liệu từ điển sẵn; hash thường được tính lúc tấn công | Không; vẫn thử được từng ứng viên với salt của bản ghi |
| **Brute force** | Liệt kê ứng viên trong một không gian được xác định | Không nhất thiết | Không; salt không làm tăng entropy của mật khẩu |
| **Online password guessing** | Gửi từng ứng viên qua API đăng nhập | Không cần hash bị lộ | Salt không trực tiếp kiểm soát số yêu cầu; cần giới hạn tốc độ, MFA và phát hiện bất thường |

Khi đánh giá một sự cố rò rỉ password hash có salt, câu hỏi không nên dừng ở “rainbow table còn hoạt động không?”. Một mật khẩu yếu vẫn có thể bị tìm ra nhanh bằng từ điển hoặc thử đoán có mục tiêu. Các biện pháp chống rainbow table vì vậy chỉ là một phần của mô hình phòng vệ.

## 8. Ví dụ an toàn: cùng mật khẩu nhưng hai hash khác nhau

Đoạn Python sau dùng `argon2-cffi` để quan sát tính chất của salt trong hệ thống thực tế. Thư viện tự sinh salt và đóng gói thuật toán, tham số, salt cùng kết quả vào chuỗi lưu trữ. Không cần tự nối salt hoặc tự viết hàm băm.

```python
# Cài thư viện: pip install argon2-cffi
from argon2 import PasswordHasher

hasher = PasswordHasher()  # Chọn tham số thực tế sau khi benchmark.
password = "vi-du-mat-khau-khong-dung-that"

# Tạo hai bản ghi độc lập cho cùng một mật khẩu.
record_a = hasher.hash(password)
record_b = hasher.hash(password)

assert record_a != record_b            # Salt ngẫu nhiên khác nhau.
assert hasher.verify(record_a, password)
assert hasher.verify(record_b, password)

print("Hai bản ghi khác nhau:", record_a != record_b)
```

Kết quả mong đợi là `Hai bản ghi khác nhau: True`. Trong ứng dụng, chỉ lưu chuỗi `record_a` hoặc `record_b` tương ứng với tài khoản. Mật khẩu dùng trong đoạn mã chỉ là dữ liệu minh họa; không ghi mật khẩu thật vào mã nguồn, log hoặc bản sao lưu.

Một chuỗi Argon2id thường chứa dạng `$argon2id$...$salt$hash`. Việc salt được lưu công khai cùng hash là **thiết kế bình thường**: khi xác minh, thư viện dùng chính salt và tham số đã lưu; tạo một salt mới tại bước xác minh sẽ cho kết quả không khớp.

## 9. Phòng vệ và xử lý hệ thống cũ

### Khi thiết kế hệ thống mới

1. Dùng thư viện password hashing được duy trì; ưu tiên Argon2id khi phù hợp, hoặc scrypt, bcrypt, PBKDF2 theo ràng buộc cụ thể.
2. Để thư viện tạo salt ngẫu nhiên, độc lập cho mỗi hash và lưu cùng thông tin thuật toán, phiên bản, tham số chi phí.
3. Đo độ trễ, bộ nhớ và CPU trong tình huống nhiều yêu cầu xác thực đồng thời; điều chỉnh chi phí và giới hạn tài nguyên để tránh quá tải.
4. Áp dụng chính sách mật khẩu hợp lý, ngăn mật khẩu đã biết là phổ biến hoặc bị lộ; khuyến khích trình quản lý mật khẩu và MFA.
5. Bảo vệ lưu lượng đăng nhập bằng TLS; giới hạn tốc độ, giám sát bất thường và không để lộ mật khẩu trong log hay thông báo lỗi.

### Khi phát hiện hệ thống đang lưu hash nhanh hoặc không salt

Không thể tự đổi một bản ghi `SHA256(password)` thành Argon2id đúng chuẩn **nếu không biết mật khẩu gốc**. Cách nâng cấp thực tế là:

1. Hỗ trợ xác minh bản ghi cũ trong giai đoạn chuyển đổi được kiểm soát.
2. Sau khi người dùng đăng nhập thành công với mật khẩu họ vừa nhập, tạo hash mới bằng thuật toán mạnh, salt ngẫu nhiên và cấu hình hiện hành.
3. Cập nhật bản ghi có điều kiện để không vô tình ghi đè một lần đổi mật khẩu khác; bỏ đường xác minh cũ cho tài khoản đã nâng cấp.
4. Với tài khoản không quay lại đăng nhập, sử dụng luồng đặt lại mật khẩu an toàn; đặt thời hạn ngừng hỗ trợ hash cũ theo chính sách.

Nếu nghi ngờ password hash đã bị lộ, đánh giá mức độ ảnh hưởng theo thuật toán, salt, chi phí và tuổi đời dữ liệu; thu hồi phiên khi phù hợp, yêu cầu đặt lại mật khẩu cho tài khoản chịu ảnh hưởng và chủ động xử lý nguy cơ dùng lại mật khẩu. **Không coi việc thêm salt vào cơ sở dữ liệu sau sự cố là đã vô hiệu hóa dữ liệu hash mà kẻ tấn công từng lấy được.**

Một số hệ thống bổ sung **pepper** — bí mật chung được quản lý bên ngoài cơ sở dữ liệu. Pepper có thể tăng khả năng chống dò khi chỉ lộ cơ sở dữ liệu, nhưng phức tạp trong triển khai và xoay vòng; nó không thay thế salt và thuật toán password hashing chuyên dụng.

## 10. Những hiểu nhầm thường gặp

**“Rainbow table là danh sách mọi mật khẩu và hash tương ứng.”** Không hẳn. Đó là mô tả của bảng tra cứu đầy đủ. Rainbow table dùng các chuỗi với hàm rút gọn theo cột và chỉ lưu một phần thông tin để tiết kiệm bộ nhớ.

**“Hàm reduction đảo được SHA-256.”** Sai. Reduction chỉ biến một giá trị hash thành một ứng viên theo quy tắc đã định. Việc khớp chỉ được xác nhận bằng cách băm lại ứng viên.

**“Có salt thì không thể dò mật khẩu nữa.”** Sai. Salt công khai giúp chống tính trước và tái sử dụng kết quả; kẻ tấn công vẫn có thể đoán ngoại tuyến với salt của tài khoản đó.

**“Bcrypt, Argon2id hoặc PBKDF2 chỉ cần dùng đúng tên thuật toán là đủ.”** Sai. Cấu hình chi phí, chất lượng thư viện, salt và quy trình nâng cấp đều ảnh hưởng đến khả năng bảo vệ.

**“Giới hạn năm lần đăng nhập sai sẽ ngăn rainbow table.”** Sai trong kịch bản cơ sở dữ liệu đã bị sao chép. Hạn chế đăng nhập chỉ kiểm soát thử đoán trực tuyến.

## 11. Câu hỏi tự kiểm tra

1. **Tại sao hash không salt thuận lợi cho rainbow table?** Vì cùng một mật khẩu và cùng thuật toán tạo ra cùng hash, nên dữ liệu tính trước có thể tái sử dụng trên nhiều tài khoản.
2. **Rainbow table lưu gì để giảm dung lượng?** Chủ yếu điểm đầu và điểm cuối các chuỗi hash–reduction, thay vì giữ tất cả cặp mật khẩu–hash.
3. **Nếu salt nằm cùng bản ghi hash thì có vô dụng không?** Không. Salt không cần bí mật; nhiệm vụ của nó là làm cho các bản ghi dùng các phép biến đổi khác nhau và ngăn tái sử dụng bảng tính trước.
4. **Một hệ thống dùng SHA-256 với salt 128 bit có an toàn trước mọi kiểu dò ngoại tuyến?** Không. Rainbow table khó tái sử dụng nhưng SHA-256 vẫn nhanh, nên dò từ điển theo từng salt vẫn có thể hiệu quả.
5. **Tại sao cần cả salt và Argon2id?** Salt giảm lợi thế tính trước trên nhiều bản ghi; Argon2id tăng chi phí thử từng mật khẩu và có thể sử dụng đáng kể bộ nhớ.
6. **Nếu hash cũ bị lộ, chỉ nâng cấp hash trong cơ sở dữ liệu là đủ chưa?** Chưa. Bản sao mà kẻ tấn công giữ vẫn có thể bị dò; cần đánh giá sự cố và có thể phải yêu cầu đặt lại mật khẩu.

**Ghi nhớ:** Rainbow table cho thấy cái giá của việc lưu password hash **nhanh, không salt hoặc dùng salt chung**. Phòng vệ đúng là salt ngẫu nhiên độc lập, thuật toán password hashing có chi phí thích hợp, mật khẩu khó đoán và quy trình vận hành an toàn, đặc biệt khi dữ liệu xác thực bị rò rỉ.
