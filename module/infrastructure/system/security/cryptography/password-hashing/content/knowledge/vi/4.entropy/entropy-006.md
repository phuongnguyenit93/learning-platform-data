# Dự đoán theo từ điển: vì sao mật khẩu có vẻ phức tạp vẫn dễ bị đoán?

## 1. Đặt vấn đề trong chủ đề Entropy

Khi đánh giá sức mạnh của mật khẩu, câu hỏi có ích nhất không chỉ là **“Mật khẩu dài bao nhiêu ký tự?”** mà còn là **“Kẻ tấn công có thể ưu tiên thử đúng mật khẩu đó sớm đến mức nào?”**. Đây là trọng tâm của **dự đoán theo từ điển** (*dictionary-based password guessing*).

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước rủi ro dò đoán ngoại tuyến, phân biệt **password hashing** với mã hóa thông thường, đồng thời hiểu cách **Argon2id, bcrypt, scrypt, PBKDF2, salt, chi phí tính toán và quy trình nâng cấp hash** làm thay đổi khả năng chống tấn công. Phân tích dự đoán theo từ điển giúp giải thích vì sao tất cả những biện pháp này vẫn phải kết hợp với việc lựa chọn mật khẩu đủ khó đoán.

**Kết quả học tập:**

- Nhận diện từ điển mật khẩu, biến thể có quy luật và cách kẻ tấn công ưu tiên ứng viên.
- Phân biệt đoán mật khẩu từ từ điển với duyệt mọi chuỗi ký tự, password spraying và credential stuffing.
- Hiểu cách **phân phối xác suất**, **entropy**, **thứ hạng phỏng đoán** và **ngân sách thử** liên quan đến nhau.
- Giải thích được ảnh hưởng của salt, KDF chậm, memory-hard KDF và điều khiển luồng đăng nhập.
- Đề xuất cách kiểm tra mật khẩu yếu và tạo passphrase ngẫu nhiên mà không áp đặt quy tắc độ phức tạp gây phản tác dụng.

## 2. Dự đoán theo từ điển là gì?

**Dictionary guessing** là việc ưu tiên thử một tập **mật khẩu hoặc thành phần mật khẩu có xác suất xuất hiện cao**, thay vì thử mọi tổ hợp ký tự theo thứ tự bất kỳ. “Từ điển” trong ngữ cảnh này không nhất thiết chỉ là từ điển ngôn ngữ tự nhiên. Nó có thể chứa mật khẩu phổ biến từng bị lộ, từ/ngữ cảnh thường gặp và các mẫu con người có xu hướng tạo ra.

Ví dụ một người đặt `TenNguoiDung2026!` để đạt yêu cầu “chữ hoa, chữ thường, số và ký tự đặc biệt”. Về hình thức, chuỗi có nhiều loại ký tự; nhưng nếu phần tên và năm có thể dự đoán từ thông tin công khai, kẻ tấn công có thể dành rất ít phỏng đoán để kiểm tra cấu trúc này. Việc thêm `!`, thay `a` bằng `@`, viết hoa chữ đầu hoặc nối năm không mặc nhiên mang lại lượng ngẫu nhiên như cách chọn ký tự độc lập, đồng xác suất.

Vì người dùng thường chọn mật khẩu theo thói quen, phân phối xác suất **không đều**: một tập nhỏ ứng viên có thể chiếm tỷ lệ đáng kể trong những mật khẩu được chọn. Tấn công theo từ điển tận dụng chính sự không đều ấy.

### So sánh các hình thức thường gặp

| Hình thức | Đầu vào của kẻ tấn công | Điểm khác biệt |
|---|---|---|
| **Dự đoán theo từ điển** | Các từ, mật khẩu phổ biến, mẫu có quy luật | Thử ứng viên **theo mức độ có khả năng được chọn**, thường ưu tiên ứng viên phổ biến trước |
| **Brute force toàn bộ không gian** | Tập ký tự và độ dài dự kiến | Duyệt mọi tổ hợp trong một phạm vi, kể cả chuỗi rất ít người chọn |
| **Password spraying** | Nhiều tài khoản và một số mật khẩu phổ biến | Chiến lược **phân phối lần thử trực tuyến** giữa nhiều tài khoản; có thể dùng từ điển rất nhỏ |
| **Credential stuffing** | Cặp định danh–mật khẩu **đã bị lộ** ở nơi khác | Kiểm tra lại mật khẩu đã biết trên dịch vụ mục tiêu; không cần suy đoán từ đầu |
| **Dò hash ngoại tuyến** | Hash, salt và tham số đã lấy từ hệ thống bị xâm phạm | Môi trường kiểm tra phỏng đoán **không qua API đăng nhập**; từ điển là một trong các chiến lược có thể dùng |

Một sự cố có thể liên tiếp chứa nhiều giai đoạn: dữ liệu hash yếu của dịch vụ A bị lấy cắp, mật khẩu được khôi phục bằng các phỏng đoán phổ biến, rồi các cặp credential thu được bị thử tại dịch vụ B. Dù liên quan, mỗi giai đoạn đòi hỏi biện pháp phòng vệ khác nhau.

## 3. Vì sao danh sách từ điển thường hiệu quả?

Có nhiều lý do khiến mật khẩu do người tự đặt mang cấu trúc dễ dự đoán:

1. **Từ quen thuộc và tên riêng:** tên, biệt danh, địa danh, sở thích, tên sản phẩm hoặc thuật ngữ thuộc môi trường làm việc.
2. **Mẫu ghép phổ biến:** từ + năm, tên + số, từ + dấu câu, viết hoa đầu từ, lặp một phần chuỗi.
3. **Thay thế ký tự có quy luật:** `o` thành `0`, `a` thành `@`, `s` thành `$`; các thay thế quen thuộc không tạo độ ngẫu nhiên độc lập như người dùng tưởng.
4. **Thói quen tái sử dụng:** mật khẩu cũ được sửa một ít để dùng ở dịch vụ mới hoặc sau khi bị bắt buộc đổi.
5. **Ràng buộc do chính sách:** buộc đổi mật khẩu quá thường xuyên hoặc ép dùng một kiểu “ít nhất một số và một ký tự đặc biệt” có thể khiến mọi người thêm hậu tố có quy luật.
6. **Ngữ cảnh có thể suy ra:** tên ứng dụng, cơ quan hoặc tài khoản đôi khi xuất hiện trong mật khẩu của chính người đó.

Về mặt xác suất, ứng viên được tạo theo các thói quen trên **không phân bố ngẫu nhiên đều**. Một chiến lược ưu tiên ứng viên có tần suất cao có thể kiểm tra phần đáng kể mật khẩu yếu trước khi chạm tới phần lớn không gian lý thuyết.

**Lưu ý:** các mẫu trong bảng và phần giải thích chỉ để nhận diện rủi ro. Không cần tải về hay triển khai công cụ dò mật khẩu để học về mô hình này; không nên thử trên tài khoản, hash hoặc dịch vụ ngoài phạm vi được phép.

## 4. Mô hình đe dọa: ngoại tuyến và trực tuyến

### 4.1. Khi kho hash bị lộ

Giả sử kho credential có một bản ghi dạng:

```text
algorithm = Argon2id
parameters = {memory_cost, time_cost, parallelism}
salt = <random-per-record-salt>
digest = <stored-result>
```

Salt và tham số có thể lưu cạnh digest; chúng **không cần là bí mật**. Nếu kẻ tấn công có bản sao dữ liệu này, họ có thể thử một mật khẩu phỏng đoán bằng đúng thông số, salt của bản ghi rồi so kết quả. **Thư viện hash chính xác vẫn có thể xác nhận một phỏng đoán đúng**; độ khó nằm ở chi phí tìm được ứng viên trùng.

```mermaid
flowchart TD
    A["Bản sao kho hash và salt bị lộ"]
    B["Tập ứng viên theo xác suất chọn mật khẩu"]
    C["Tính KDF bằng salt và tham số của từng bản ghi"]
    D{"Digest khớp?"}
    E["Ứng viên không khớp"]
    F["Mật khẩu được suy ra; tài khoản có nguy cơ"]
    G["Chi phí KDF giới hạn số lần thử khả thi"]

    A --> C
    B --> C
    C --> D
    D -- "Không" --> E
    D -- "Có" --> F
    G -. "Mỗi phép thử tốn tài nguyên" .-> C
```

**Ranh giới bảo vệ:** WAF, giới hạn tốc độ đăng nhập và CAPTCHA không giới hạn các phép thử đã được thực hiện trên máy của kẻ tấn công. Cần password hashing đủ mạnh và người dùng chọn mật khẩu khó đoán để giảm nguy cơ.

### 4.2. Khi chỉ có giao diện đăng nhập

Trong **đoán mật khẩu trực tuyến**, mỗi lần thử phải đi qua API xác thực của ứng dụng. Hệ thống có thể đặt giới hạn theo tài khoản, nguồn và tổng lưu lượng; theo dõi hành vi bất thường; yêu cầu MFA/passkey; và quản lý số phép xác minh hash đồng thời.

Nếu một người dùng chọn mật khẩu nằm ở vị trí đầu của từ điển, mật khẩu đó vẫn có thể bị đoán trong vài lần thử, đặc biệt nếu hệ thống thiếu kiểm soát. Vì vậy, **hashing mạnh và rate limiting** phải bổ sung cho nhau, không biện pháp nào tự giải quyết toàn bộ rủi ro.

### 4.3. Bảo vệ tài sản nào?

| Tài sản | Tác động nếu bị đoán được mật khẩu | Phòng vệ liên quan |
|---|---|---|
| Mật khẩu của từng tài khoản | Kẻ tấn công biết bí mật được dùng để xác thực | Mật khẩu ngẫu nhiên, không tái sử dụng, phát hiện mật khẩu bị lộ |
| Hash trong DB và bản sao lưu | Có thể được dùng để kiểm tra phỏng đoán ngoại tuyến | KDF có salt riêng, chi phí phù hợp, kiểm soát truy cập, backup an toàn |
| Phiên/token sau đăng nhập | Chiếm quyền truy cập ngay cả khi hash không bị lộ | MFA/passkey, quản lý phiên và xác minh rủi ro |
| Khả năng phục vụ của API xác thực | Hash tốn CPU/RAM có thể bị lạm dụng gây quá tải | Giới hạn đồng thời, precheck chống lạm dụng, bảo vệ tài nguyên |
| Dữ liệu nhạy cảm và tài khoản ở dịch vụ khác | Mật khẩu tái sử dụng làm lan rộng sự cố | Trình quản lý mật khẩu, mật khẩu riêng, phản ứng với lộ lọt |

## 5. Entropy nói gì về khả năng bị đoán?

### 5.1. Entropy của **quá trình chọn**, không đơn giản là chiều dài

Nếu một bộ tạo mật khẩu chọn ngẫu nhiên **đều** từ `N` kết quả khác nhau, entropy lý thuyết là:

```text
H = log2(N) bit
```

Nếu mỗi ký tự được chọn **độc lập và đồng xác suất** từ tập `A` ký tự, với chiều dài `L` cố định:

```text
N = A^L
H = L × log2(A) bit
```

Ví dụ, 12 ký tự thật sự được chọn ngẫu nhiên độc lập từ 62 ký tự (chữ hoa, chữ thường, chữ số) có entropy khoảng `12 × log2(62) ≈ 71,5 bit`.

**Không được lấy công thức này gán trực tiếp cho một mật khẩu 12 ký tự do người tự nghĩ ra.** Mật khẩu người dùng chọn không bảo đảm đều và độc lập; nhiều chuỗi dài có thể xuất hiện sớm trong từ điển.

Giá trị “71,5 bit” mô tả **quy trình sinh chuỗi** trong ví dụ, không chứng minh rằng bất kỳ mật khẩu 12 ký tự nào nhìn phức tạp cũng có 71,5 bit bảo vệ.

### 5.2. Phân phối xác suất quyết định thứ tự ưu tiên

Giả sử có tập các mật khẩu khả dĩ `w1, w2, ...`, với xác suất người dùng chọn `p(wi)`. Chiến lược ưu tiên hợp lý đối với kẻ tấn công là thử trước những giá trị có xác suất cao.

Với `K` ứng viên đầu tiên được sắp theo xác suất giảm dần, xác suất thử trúng trong `K` lần là:

```text
P_success(K) = p(w1) + p(w2) + ... + p(wK)
```

Nếu phân phối đều trên `N` mật khẩu, kết quả là `K / N` khi `K ≤ N`. Với mật khẩu do con người tạo ra, phân phối có thể tập trung: nhóm nhỏ ứng viên chiếm tỷ lệ lớn hơn nhiều so với `K/N`.

**Ví dụ mô phỏng hoàn toàn giả định** (không phải số liệu điều tra thực tế):

| Số ứng viên được ưu tiên | Tổng tỷ trọng giả định trong tập người dùng | Ý nghĩa |
|---:|---:|---|
| 10 | 3% | Một tập rất nhỏ đã có khả năng trúng đáng kể |
| 100 | 8% | Thêm ứng viên có quy luật làm tăng tỷ lệ thành công |
| 10.000 | 20% | Nguy cơ phụ thuộc cả phân phối mật khẩu và ngân sách thử |
| Phần còn lại | 80% | Không thể suy ra độ khó của từng mật khẩu chỉ từ chiều dài |

Các con số minh họa **mối quan hệ**, không thể dùng để ước lượng tỷ lệ tài khoản yếu của một hệ thống thật. Cần dữ liệu đánh giá phù hợp và tuân thủ yêu cầu bảo mật khi đo lường.

### 5.3. Shannon entropy, min-entropy và guessability

Có nhiều đại lượng khác nhau thường cùng được gọi là “entropy”:

- **Shannon entropy:** `H(X) = −Σ p(x) log2 p(x)` mô tả mức bất định trung bình của phân phối nguồn.
- **Min-entropy:** `H∞(X) = −log2(max p(x))` phản ánh sức nặng của giá trị có xác suất cao nhất.
- **Guessability / guesswork:** thứ hạng của mật khẩu trong chiến lược đoán và xác suất thành công trong một ngân sách `K` lần thử. Đây thường là cách trực tiếp hơn để đánh giá rủi ro đoán mật khẩu.

Một con số entropy trung bình **không đủ** để suy ra “mất bao lâu mới bị phá”. Để nói về thời gian, còn cần giả định tốc độ kiểm tra, kiểu tấn công, số bản ghi, cách chia tài nguyên, thuật toán hash và ngưỡng thành công quan tâm.

Cũng không thể biết chính xác entropy của **một chuỗi mật khẩu riêng lẻ** chỉ qua việc nhìn ký tự. Chỉ có thể ước lượng độ khó dưới một **mô hình phân phối/chiến lược đoán cụ thể**; các công cụ ước lượng độ mạnh mật khẩu cũng có thể bỏ sót ngữ cảnh riêng của người dùng.

## 6. Từ điển và quy tắc biến đổi: nhận biết tín hiệu yếu

Một mật khẩu có thể có nhiều chữ, số và dấu câu mà vẫn thuộc một mẫu dễ đoán:

| Kiểu lựa chọn | Vì sao dễ có thứ hạng thử thấp? | Hướng cải thiện |
|---|---|---|
| Một từ có trong từ điển | Nằm trong tập từ quen thuộc | Sử dụng mật khẩu tạo ngẫu nhiên bằng trình quản lý mật khẩu |
| Từ quen thuộc + năm sinh/năm hiện tại | Hậu tố có quy luật, ngữ cảnh dễ lộ | Không đưa thông tin cá nhân hoặc thời gian vào mật khẩu |
| Viết hoa chữ đầu + dấu `!` cuối | Các thao tác trang trí rất phổ biến | Không xem thay đổi hình thức là tăng entropy độc lập |
| Thay `o` → `0`, `a` → `@` | Phép thay thế có ít khả năng và dễ suy ra | Chọn mật khẩu mới không dựa vào một từ gốc dễ đoán |
| Tên dịch vụ + mật khẩu cũ | Dễ liên hệ với dữ liệu từng bị lộ | Dùng **mật khẩu riêng** cho mỗi tài khoản |
| Một câu nổi tiếng, lời bài hát hay cụm trích dẫn | Chuỗi có thể dài nhưng tồn tại nguyên văn ở nguồn công khai | Sinh cụm từ bằng từ ngẫu nhiên, thay vì tự chọn câu quen thuộc |

Tư duy đánh giá hữu ích là: **“Nếu biết tên, tổ chức, sở thích hoặc dịch vụ của người dùng, tôi có dự đoán được cách họ hình thành mật khẩu không?”**. Trong xây dựng sản phẩm, câu hỏi này được dùng để thiết kế kiểm tra mật khẩu bị lộ và chính sách hướng dẫn, không để thử trực tiếp vào tài khoản của người khác.

### Passphrase dài có luôn mạnh hơn không?

**Không, nếu được chọn theo một câu có sẵn.** Cụm từ được sáng tác theo thói quen, trích từ bài hát hoặc thành ngữ có thể có cấu trúc rất dễ dự đoán dù dài. Ngược lại, một cụm gồm **nhiều từ được chọn ngẫu nhiên độc lập** từ danh sách đủ lớn có thể vừa dễ gõ vừa đạt mức entropy tốt.

Ví dụ dùng một danh sách 7.776 từ khác nhau, **mỗi lần chọn đồng xác suất và độc lập**:

```text
Mỗi từ: log2(7776) ≈ 12,9 bit
4 từ:   4 × log2(7776) ≈ 51,7 bit
6 từ:   6 × log2(7776) ≈ 77,6 bit
```

Các con số chỉ đúng nếu việc chọn **thật sự ngẫu nhiên**, danh sách đã biết nhưng không bị thu hẹp, và mọi tổ hợp có xác suất bằng nhau. Dấu nối giữa từ là định dạng công khai, không phải nguồn entropy bí mật. Người dùng **tự nghĩ** ra sáu từ họ thích thì không tự động đạt mức 77,6 bit.

## 7. Minh họa tạo mật khẩu ngẫu nhiên đúng cách

Một chương trình có thể dựa vào bộ sinh ngẫu nhiên mật mã để tạo mật khẩu, thay vì dùng giờ hệ thống, tên người dùng hoặc quy luật thay ký tự.

Ví dụ Python **minh họa khâu tạo** passphrase; danh sách từ phải được quản lý riêng, có nguồn tin cậy và đủ lớn:

```python
import secrets

def generate_passphrase(wordlist: list[str], count: int = 6) -> str:
    # Ví dụ yêu cầu danh sách gồm 7.776 từ khác nhau.
    if len(wordlist) != 7776 or len(set(wordlist)) != 7776:
        raise ValueError("Wordlist phải có 7776 từ riêng biệt")

    if count < 1:
        raise ValueError("count phải dương")

    return "-".join(secrets.choice(wordlist) for _ in range(count))

# wordlist được nạp từ nguồn đáng tin cậy của ứng dụng.
# passphrase = generate_passphrase(wordlist)
```

Trong ví dụ này, `secrets.choice` dùng nguồn ngẫu nhiên phù hợp cho bí mật; lựa chọn từng từ độc lập. Không dùng `random.choice` của bộ sinh số ngẫu nhiên thông thường để tạo mật khẩu cần giữ bí mật.

**Điểm vận hành:** danh sách từ phải có mục đích và nguồn rõ ràng; nếu có từ dễ nhầm lẫn, vấn đề nhập liệu/ngôn ngữ cần được thiết kế. Không xuất passphrase ra console, nhật ký, hệ thống telemetry hoặc kiểm thử dùng dữ liệu thật. Có thể cho người dùng dùng trình quản lý mật khẩu sinh chuỗi ký tự ngẫu nhiên nếu không cần nhớ passphrase.

Đây **không phải** một cách thay password hashing: ngay cả mật khẩu được sinh ngẫu nhiên vẫn phải lưu bằng KDF chuyên dụng có salt riêng.

## 8. KDF và salt ảnh hưởng đến “ngân sách đoán” như thế nào?

Một kẻ tấn công có ngân sách thời gian, điện năng và phần cứng hữu hạn. KDF chuyên dụng làm **mỗi lần kiểm tra** phỏng đoán tốn công hơn.

| Biện pháp | Tác động tới đoán theo từ điển | Điều không làm được |
|---|---|---|
| **Salt ngẫu nhiên riêng cho bản ghi** | Không thể dùng chung một digest tính sẵn để kiểm tra mọi tài khoản; làm giảm hiệu quả bảng tra cứu tính sẵn | Không tăng entropy của mật khẩu và không giấu bản thân salt |
| **Argon2id** | Đặt chi phí thời gian và bộ nhớ cho từng thử; lựa chọn phù hợp khi thư viện/hạ tầng hỗ trợ | Không cứu được mật khẩu rất dễ đoán nếu đối thủ có đủ ngân sách |
| **scrypt** | KDF memory-hard, tăng nhu cầu tài nguyên cho mỗi lần thử | Không thay việc kiểm tra mật khẩu yếu hoặc bị lộ |
| **bcrypt** | Làm chậm phép thử theo work factor | Có giới hạn đầu vào theo byte ở nhiều triển khai; không mặc nhiên memory-hard như Argon2id/scrypt |
| **PBKDF2** | Tăng công việc CPU theo số vòng lặp; có ích khi yêu cầu tương thích/tuân thủ | Thiếu thuộc tính memory-hard tương tự Argon2id/scrypt |
| **Pepper phía máy chủ (tùy chọn)** | Thêm bí mật ngoài DB, khiến kẻ chỉ lấy được bản sao DB gặp khó khăn hơn nếu thiết kế đúng | Không bảo vệ nếu pepper cũng lộ; có chi phí quản lý và xoay khóa |

Để giải thích tác động chi phí, chỉ xét một **mô hình trừu tượng**: nếu có `K` ứng viên cần thử và một năng lực xác minh `R` ứng viên/giây, thời gian quét chúng được xấp xỉ:

```text
T ≈ K / R
```

Công thức này không cung cấp tốc độ thực tế của một KDF: `R` phụ thuộc thuật toán, tham số, phần cứng, số luồng, bộ nhớ và cấu trúc tấn công. Nâng cost có thể giảm `R` của kẻ tấn công **và** tăng độ trễ đăng nhập hợp lệ. Vì vậy cần benchmark trên hạ tầng thật, chọn tham số đủ mạnh và kiểm soát số phép verify đồng thời để tránh cạn RAM/CPU.

**Salt không được dùng chung** giữa các bản ghi. Dùng salt ngẫu nhiên mới khi tạo hoặc cập nhật hash; định dạng hash nên chứa salt, thuật toán và tham số để xác minh và nâng cấp sau này. Không dùng SHA-256/MD5 thuần hoặc mã hóa có thể giải mã làm phương án lưu mật khẩu.

### Ví dụ mối quan hệ giữa chi phí và xác suất thành công

Giả sử trong một mô hình giả định, `10.000` ứng viên đầu mang tổng xác suất `20%`. Nếu chỉ đủ ngân sách cho `100` ứng viên, kẻ tấn công không thể đạt mức xác suất dành cho `10.000` ứng viên, dù có từ điển đó. Nếu KDF quá rẻ, ngân sách kiểm tra lớn hơn nhiều; nếu người dùng chọn mật khẩu nằm trong 10 ứng viên đầu, ngay cả KDF tương đối đắt vẫn không thể thay thế việc chọn mật khẩu tốt.

Bởi vậy, **entropy của nguồn mật khẩu** và **chi phí kiểm tra mỗi phỏng đoán** là hai biến bổ sung nhưng không đồng nhất.

## 9. Giảm xác suất chọn mật khẩu dễ đoán

### 9.1. Chính sách mật khẩu ở đăng ký và thay đổi

- **Chặn những mật khẩu đã biết bị lộ và mật khẩu phổ biến**, dùng tập dữ liệu cập nhật và nguồn xử lý phù hợp. Việc đối chiếu phải bảo vệ quyền riêng tư: không ghi mật khẩu rõ, không gửi toàn bộ mật khẩu cho bên thứ ba không đáng tin.
- **Khuyến khích mật khẩu dài và passphrase ngẫu nhiên**, cho phép dán từ trình quản lý mật khẩu và không cắt ngầm. Độ dài là một tín hiệu có ích nhưng không đủ để đánh giá riêng.
- **Không ép các quy tắc hình thức quá cứng** dẫn tới hậu tố có quy luật; nếu mật khẩu đủ mạnh và không nằm trong danh sách yếu/bị lộ, việc có hay không có dấu `!` không quyết định toàn bộ bảo mật.
- **Tránh buộc đổi mật khẩu theo lịch một cách máy móc** khi không có bằng chứng bị lộ hoặc chính sách đặc thù yêu cầu, vì người dùng có thể lặp lại chuỗi với biến thể dễ đoán.
- **Ngăn dùng lại mật khẩu khi nghi bị lộ** và hướng dẫn đặt mật khẩu riêng cho từng dịch vụ. Không giữ bản rõ mật khẩu cũ để kiểm tra trùng.

Khi triển khai kiểm tra mật khẩu yếu, nên chọn thiết kế cho phép cập nhật danh sách một cách an toàn và cân bằng báo nhầm, khả năng dùng được và hiệu quả chống đoán. Không nên tuyên bố một mật khẩu “an toàn tuyệt đối” chỉ vì không xuất hiện trong danh sách hiện có.

### 9.2. Bảo vệ luồng đăng nhập

- Áp dụng giới hạn theo **tài khoản, nguồn và tổng ngân sách tài nguyên**, không chỉ IP.
- Theo dõi mô hình thử nhiều tài khoản bằng ít mật khẩu (password spraying), nhiều lần thất bại trên cùng tài khoản, và lưu lượng phân tán kéo dài.
- Ưu tiên **passkey/WebAuthn** và **MFA chống phishing** phù hợp với mức rủi ro; bảo vệ cả luồng khôi phục tài khoản.
- Trả thông báo xác thực thất bại tương đối đồng nhất để giảm khả năng liệt kê tài khoản; không đưa mật khẩu hoặc hash vào log.
- Áp dụng giới hạn đồng thời cho các phép verify Argon2id/scrypt đòi hỏi nhiều bộ nhớ; không dùng việc nâng cost KDF như thay thế duy nhất cho chống bot.

### 9.3. Nếu kho hash bị đánh cắp

1. Khoanh vùng dữ liệu, phiên bản thuật toán, tham số và cách quản lý salt/pepper trong sự cố.
2. Điều tra và xử lý nguyên nhân lộ dữ liệu, thu hẹp quyền truy cập DB/backup, bảo vệ hệ thống vận hành.
3. Đánh giá mức độ rủi ro dựa trên chất lượng hash và nguy cơ mật khẩu yếu/tái sử dụng; xử lý người dùng bị ảnh hưởng theo chính sách sự cố.
4. Yêu cầu đặt mật khẩu mới khi cần, thúc đẩy mật khẩu riêng và MFA/passkey; xem xét thu hồi phiên/token đáng ngờ.
5. Nâng cấp hash cũ bằng mật khẩu người dùng nhập trong luồng xác thực hợp lệ, hoặc qua quy trình đặt lại mật khẩu. **Không thể chuyển một digest yếu sang một hash mới tương đương mà không biết mật khẩu gốc** chỉ bằng “hash thêm lần nữa”.

Nâng chi phí KDF sau khi đã lộ bản sao cũ không thay đổi công việc dò đoán trên **bản sao cũ** đó. Việc nâng cấp có tác dụng bảo vệ các bản ghi mới và giảm thiệt hại nếu xảy ra rò rỉ tiếp theo.

## 10. Đánh giá hệ thống bằng kịch bản thực tế

Giả sử một nền tảng lưu mật khẩu bằng bcrypt, có salt riêng và work factor đã đánh giá ở thời điểm triển khai. Chính sách hiện tại buộc tối thiểu 10 ký tự, có chữ hoa, số và dấu câu. Một nhóm người dùng chọn từ dễ đoán kết hợp tên năm; hệ thống không kiểm tra mật khẩu phổ biến, chưa có MFA, và có bản sao lưu chứa hash bị lộ.

**Chẩn đoán:** chi phí bcrypt làm chậm đoán ngoại tuyến và salt ngăn dùng bảng hash tính sẵn chung, nhưng không làm các mật khẩu có quy luật trở thành ngẫu nhiên. Chính sách loại ký tự tạo cảm giác phức tạp mà không giải quyết nguồn phân phối mật khẩu. Bản sao lưu bị lộ cần được xử lý như sự cố, bất kể hash có salt.

**Thiết kế cải thiện:**

- Dùng bộ kiểm tra mật khẩu phổ biến/bị lộ cho đăng ký và đổi mật khẩu; hỗ trợ trình quản lý mật khẩu và passphrase tạo ngẫu nhiên.
- Đánh giá lại tham số bcrypt trên hạ tầng thật và lên kế hoạch nâng cấp nếu cần, cân nhắc Argon2id cho bản ghi mới theo điều kiện môi trường.
- Bổ sung MFA/passkey, rate limiting theo nhiều chiều và giám sát xác thực đáng ngờ để giảm rủi ro khi mật khẩu đã bị suy ra.
- Bảo vệ, giới hạn truy cập và kiểm tra bản sao lưu; thực hiện quy trình ứng phó tương ứng mức ảnh hưởng.
- Nâng cấp hash tại đăng nhập hợp lệ hoặc khi người dùng đổi mật khẩu; đặc biệt chú ý bảo vệ luồng xác thực tài khoản nhạy cảm.

### Đánh giá theo mô hình thay vì đếm ký tự

Đặt ba giả thuyết cần kiểm chứng:

| Giả thuyết | Dấu hiệu đánh giá an toàn | Hành động mong muốn |
|---|---|---|
| Mật khẩu do người dùng tạo có xu hướng chứa mẫu từ/ngữ cảnh | Tỷ lệ mật khẩu bị từ chối bởi bộ kiểm tra mật khẩu phổ biến trong môi trường đánh giá có quản trị dữ liệu | Điều chỉnh hướng dẫn chọn mật khẩu, không thu thập mật khẩu thật vào phân tích |
| KDF hiện tại đã được benchmark nhưng thông số không được rà soát theo thời gian | Hồ sơ tham số, tuổi của cấu hình, độ trễ, RAM/CPU trên hạ tầng hiện hành | Lập chính sách nâng cấp chi phí có kiểm soát |
| Kiểm soát trực tuyến chưa phát hiện thử phân tán | Sự kiện thử bất thường giả lập hợp lệ trong môi trường kiểm thử; tỷ lệ báo nhầm với lưu lượng thực | Bổ sung tín hiệu nhiều chiều và xác thực tăng cường |

Không kiểm tra sức mạnh bằng cách chạy thử từ điển mật khẩu trên các tài khoản thật hoặc dump dữ liệu không được phép. Đánh giá có thể dùng dữ liệu tổng hợp, bộ kiểm thử riêng và tiêu chí thống kê đã được thẩm định.

## 11. Sai lầm cần tránh

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Có chữ hoa, số và `!` nên không thể bị đoán theo từ điển” | Kiểu thay thế/kết hợp có quy luật vẫn nằm trong tập ưu tiên |
| “12 ký tự nghĩa là luôn có 71,5 bit entropy” | Công thức đó chỉ đúng với 12 ký tự **ngẫu nhiên độc lập** từ tập 62 ký tự |
| “Salt giúp mật khẩu của người dùng ngẫu nhiên hơn” | Salt tách kết quả hash và cản bảng tính sẵn; không thay phân phối mật khẩu đầu vào |
| “Hash được mã hóa thêm là đủ” | Mã hóa DB là lớp bổ sung; lưu mật khẩu vẫn cần password KDF đúng loại |
| “Argon2id khiến mật khẩu phổ biến trở nên an toàn” | KDF tăng chi phí mỗi lần thử, không xóa khả năng mật khẩu bị chọn sớm |
| “Một câu dài dễ nhớ chắc chắn mạnh” | Câu trích dẫn hoặc chuỗi tự đặt có thể dễ dự đoán; passphrase mạnh cần quá trình chọn ngẫu nhiên |
| “MFA cho phép bỏ qua bảo vệ mật khẩu đã lưu” | Mật khẩu vẫn là một bí mật có thể bị tái sử dụng ở nơi khác; cần lưu hash và bảo vệ người dùng |
| “Tăng cost hôm nay sửa được DB dump từ tuần trước” | Bản dump cũ vẫn có tham số và hash cũ; phải đánh giá ứng phó với dữ liệu đã lộ |

## 12. Câu hỏi tự kiểm tra và checklist

**Tự kiểm tra:**

1. Vì sao một mật khẩu 16 ký tự gồm tên người dùng, năm và dấu câu có thể dễ bị dự đoán hơn một mật khẩu ngẫu nhiên ngắn hơn?
2. Điểm khác nhau giữa `H = L × log2(A)` và xác suất đoán trúng trong `K` lần là gì?
3. Vì sao salt nên riêng cho từng bản ghi ngay cả khi mọi bản ghi đã dùng Argon2id?
4. Điều gì thay đổi giữa đoán mật khẩu ngoại tuyến từ hash và thử mật khẩu trực tuyến vào API đăng nhập?
5. Vì sao việc tự chọn sáu từ quen thuộc không đồng nghĩa với entropy của sáu từ được lấy ngẫu nhiên từ danh sách 7.776 từ?
6. Tại sao tăng chi phí password hashing cần đồng thời tính toán ngân sách tài nguyên khi đăng nhập cao điểm?

**Checklist áp dụng:**

- [ ] Chính sách mật khẩu không dựa duy nhất vào độ dài và số loại ký tự.
- [ ] Có kiểm tra mật khẩu yếu/bị lộ theo phương pháp bảo vệ quyền riêng tư và cập nhật định kỳ.
- [ ] Hỗ trợ mật khẩu riêng, trình quản lý mật khẩu và passphrase được sinh bằng nguồn ngẫu nhiên mật mã.
- [ ] Sử dụng password hashing chuyên dụng (Argon2id, scrypt, bcrypt hoặc PBKDF2 theo yêu cầu) với tham số đã đánh giá.
- [ ] Mỗi lần tạo hash sử dụng salt ngẫu nhiên riêng; bản ghi chứa thuật toán, cost, salt và digest để nâng cấp.
- [ ] Có kiểm soát tốc độ, giới hạn phép verify đồng thời, giám sát hành vi và MFA/passkey thích hợp.
- [ ] Kho hash/backup được bảo vệ, đồng thời có quy trình nâng cấp hash và ứng phó rò rỉ credential.

**Ghi nhớ:** từ điển không “phá” tính chất mật mã của Argon2id hay bcrypt. Nó tận dụng xác suất **người dùng chọn một số mật khẩu cao hơn hẳn những mật khẩu khác**. Để chống đoán mật khẩu, hệ thống phải giảm xác suất ứng viên dễ đoán được chọn, tăng chi phí kiểm tra ngoại tuyến bằng KDF có salt đúng cách và bảo vệ luồng đăng nhập trực tuyến bằng nhiều lớp.
