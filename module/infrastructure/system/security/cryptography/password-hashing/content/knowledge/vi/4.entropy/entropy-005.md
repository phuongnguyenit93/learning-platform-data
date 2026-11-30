# Entropy từ generator

Trong bảo mật mật khẩu, **entropy từ generator** mô tả mức độ khó dự đoán của mật khẩu khi ta biết **quy trình sinh** ra nó. Nếu generator sử dụng nguồn ngẫu nhiên an toàn, chọn độc lập và đồng đều từ một tập lựa chọn đã biết, ta có thể định lượng số khả năng mà kẻ tấn công cần xét. Nhưng nếu generator có quy luật, nguồn ngẫu nhiên yếu hoặc biến đổi đầu ra theo cách có thể đoán trước, số ký tự hiển thị không phản ánh đúng mức độ an toàn.

Bài này thuộc chương **Entropy** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là hiểu cách tính entropy của mật khẩu do bộ sinh tạo ra, sử dụng bộ sinh số ngẫu nhiên an toàn cho mật mã (*cryptographically secure random number generator*, CSPRNG), đánh giá sai lệch phân bố và liên hệ entropy với nguy cơ **dò đoán ngoại tuyến** đối với hash mật khẩu. Đây là một phần của toàn bộ quy trình lưu trữ và xác minh mật khẩu an toàn bằng salt, Argon2id, scrypt, bcrypt hoặc PBKDF2.

## 1. Entropy phải được gắn với cách sinh, không chỉ với chuỗi kết quả

Xét hai mật khẩu cùng dài 20 ký tự:

- Mật khẩu A do chương trình lấy 20 ký tự **độc lập và đồng đều** từ bộ chữ cái và chữ số bằng CSPRNG.
- Mật khẩu B được tạo bằng cách lấy một tên quen thuộc, thêm năm hiện tại, ký tự `!` và lặp lại mẫu cho đủ 20 ký tự.

Hai chuỗi có thể nhìn phức tạp tương đương, nhưng generator của A có một không gian kết quả rất lớn; còn B có quy luật cho phép kẻ tấn công ưu tiên thử những ứng viên giống mẫu. Không thể suy ra hai mật khẩu có entropy bằng nhau từ độ dài hay số loại ký tự.

**Phân biệt ba khái niệm:**

| Khái niệm | Diễn giải | Điều dễ nhầm |
| --- | --- | --- |
| **Không gian kết quả** | Tập mọi chuỗi mà phương pháp sinh *có thể* tạo ra | Tập lớn chưa chắc cho phân bố đồng đều |
| **Entropy của generator** | Độ bất định trong *phân bố xác suất* các kết quả do generator tạo | Không được chỉ đếm số ký tự mà bỏ qua nguồn ngẫu nhiên và quy luật sinh |
| **Độ khó đoán thực tế** | Công sức cần để tìm mật khẩu khi kẻ tấn công đã có thông tin và một chiến lược thử | Còn phụ thuộc rò rỉ dữ liệu, nguồn ngẫu nhiên, hash/KDF và năng lực thử đoán |

Một phương pháp sinh có thể tốt trong điều kiện lý tưởng nhưng trở nên yếu khi bí mật dùng làm seed bị lộ, bộ ký tự bị thu hẹp, hoặc cùng một trạng thái sinh được tái sử dụng.

## 2. Công thức entropy của generator đồng đều, độc lập

Nếu mỗi lần chọn có đúng `N` lựa chọn, tất cả đều có xác suất bằng nhau, và `L` lần chọn độc lập với nhau, số chuỗi có thể tạo ra là:

\[
S = N^L
\]

Entropy lý thuyết của đầu ra:

\[
H = \log_2(S) = L\log_2(N)\quad\text{bit}.
\]

**Điều kiện để áp dụng trực tiếp:** bộ lựa chọn có kích thước xác định; mỗi lựa chọn có phân bố đều; các lần chọn độc lập; không có quy tắc hoặc dữ liệu lộ lọt làm đối thủ suy đoán thêm về đầu ra. Nếu các điều kiện này không đúng, công thức có thể **ước tính quá cao** độ khó đoán.

### Ví dụ tính nhanh

| Cách sinh giả định | Số lựa chọn mỗi lượt | Số lượt | Entropy lý thuyết |
| --- | ---: | ---: | ---: |
| Mã số gồm 6 chữ số, chọn ngẫu nhiên đều | 10 | 6 | ≈ 19,9 bit |
| Mã số gồm 8 chữ số, chọn ngẫu nhiên đều | 10 | 8 | ≈ 26,6 bit |
| 16 chữ/số ngẫu nhiên, bộ `a-z A-Z 0-9` | 62 | 16 | ≈ 95,3 bit |
| 20 chữ/số ngẫu nhiên, cùng bộ 62 ký tự | 62 | 20 | ≈ 119,1 bit |
| 5 từ ngẫu nhiên, mỗi từ từ danh sách 7.776 từ | 7.776 | 5 | ≈ 64,6 bit |
| 6 từ ngẫu nhiên, cùng danh sách 7.776 từ | 7.776 | 6 | ≈ 77,5 bit |

Ví dụ với mật khẩu 20 chữ hoặc số ngẫu nhiên:

\[
H = 20\log_2(62)\approx 20\times 5{,}9542\approx 119{,}1\ \text{bit}.
\]

Điều này chỉ có nghĩa rằng **nếu thực sự** có 20 lựa chọn độc lập, đồng đều từ 62 ký tự, tập kết quả có kích thước `62^20`. Không có nghĩa là mọi mật khẩu dài 20 ký tự đều có 119,1 bit. Một chuỗi gồm chữ và số do con người tự nghĩ thường không được lấy đồng đều từ bộ 62 ký tự.

**Cách đọc số bit:** thêm 1 bit làm số khả năng tăng gấp đôi trong mô hình đồng đều; thêm khoảng 10 bit làm tăng khoảng `2^10 = 1024` lần. Số bit là thước đo không gian dự đoán, **không trực tiếp là số giây cần để phá mật khẩu**.

## 3. Nếu generator không đồng đều: Shannon entropy và min-entropy

Generator thực tế có thể tạo một số kết quả thường xuyên hơn kết quả khác. Khi đó, chỉ dùng `log₂(số chuỗi có thể có)` là không đủ. Với các đầu ra `x` có xác suất `p(x)`:

\[
H_{\text{Shannon}} = -\sum_x p(x)\log_2 p(x).
\]

Shannon entropy phản ánh mức độ bất định trung bình, hữu ích để phân tích phân bố. Tuy nhiên, trong tấn công đoán mật khẩu, đối thủ thường **thử kết quả có xác suất cao nhất trước**. Vì vậy, một đại lượng hữu ích khác là **min-entropy**:

\[
H_{\infty} = -\log_2\left(\max_x p(x)\right).
\]

Nếu generator có một kết quả xuất hiện với xác suất `1/4`, min-entropy tối đa chỉ là **2 bit**, dù tập kết quả của nó có thể chứa hàng triệu chuỗi rất hiếm. Đây là một cảnh báo quan trọng: một số chuỗi “ngẫu nhiên đẹp” không bù được việc generator liên tục phát ra mật khẩu dự đoán được.

Với phân bố **đều trên đúng `S` kết quả**, cả Shannon entropy lẫn min-entropy đều bằng `log₂(S)`. Với phân bố lệch, hai giá trị có thể khác nhau và không nên lấy số chữ số của đầu ra làm bằng chứng về entropy.

### Một ví dụ có cùng không gian nhưng khác xác suất

Giả sử một generator chỉ phát ra một trong bốn mã `A`, `B`, `C`, `D`:

- Nếu xác suất lần lượt là `1/4, 1/4, 1/4, 1/4`, min-entropy là `-\log₂(1/4) = 2` bit.
- Nếu xác suất lần lượt là `1/2, 1/4, 1/8, 1/8`, min-entropy là `-\log₂(1/2) = 1` bit, dù vẫn có bốn kết quả.

Người tấn công biết phân bố thứ hai sẽ thử `A` trước. Với mật khẩu được tạo bởi generator mà cách hoạt động đã công khai, phân bố và mức rò rỉ thông tin mới là yếu tố quyết định — không phải việc thuật toán có được giấu kín hay không.

## 4. CSPRNG: nguồn ngẫu nhiên cần có của password generator

Một generator dành cho mật khẩu nên lấy ngẫu nhiên từ **CSPRNG**, thường qua API của hệ điều hành hoặc thư viện bảo mật đã được kiểm chứng. CSPRNG khác với hàm sinh số giả ngẫu nhiên thông dụng cho mô phỏng ở chỗ nó được thiết kế chống dự đoán đầu ra ngay cả khi kẻ tấn công biết thuật toán và quan sát một phần kết quả, trong giới hạn mô hình an toàn của nó.

**Cần tránh:**

- Dùng `Math.random()` của JavaScript, `random` của Python hoặc seed là thời gian hiện tại để tạo mật khẩu bảo mật.
- Tự viết thuật toán “xáo trộn” bằng timestamp, ID người dùng hay hash của thông tin công khai rồi xem kết quả là ngẫu nhiên mật mã.
- Dùng lại trạng thái generator có thể đoán, seed yếu, seed cố định, hoặc cấp cùng seed cho nhiều thiết bị khi không có thiết kế an toàn.
- Ghi seed, mật khẩu vừa sinh hoặc trạng thái generator vào log, URL, telemetry hay kho mã nguồn.

Đầu ra dài và trông hỗn độn **không bù được seed yếu**. Ví dụ, nếu một hệ thống chỉ chọn ngẫu nhiên một seed trong `2^32` khả năng rồi từ đó sinh xác định chuỗi 40 ký tự, kẻ tấn công biết thuật toán có thể tìm theo **tối đa `2^32` giá trị seed**. Mật khẩu không tự nhận được entropy của 40 ký tự lấy độc lập; lượng bất định bị giới hạn bởi seed ban đầu và những thông tin mà kẻ tấn công đã biết.

Không cần người lập trình tự quản lý seed của bộ sinh số ngẫu nhiên hệ điều hành cho mỗi mật khẩu. Trên các nền tảng hiện đại, hãy ưu tiên API bảo mật có sẵn và luôn dùng phiên bản thư viện được duy trì.

## 5. Từ byte ngẫu nhiên đến ký tự: cẩn thận với sai lệch modulo

Ngay cả khi lấy byte từ CSPRNG, bước **ánh xạ byte sang ký tự** có thể làm kết quả lệch xác suất.

Ví dụ, bộ 62 ký tự có chỉ số `0..61`. Nếu lấy một byte ngẫu nhiên đều `0..255` và tính `byte % 62`, ta có:

\[
256 = 4\times 62 + 8.
\]

Điều này khiến tám chỉ số đầu có **5 giá trị byte** ánh xạ tới, còn 54 chỉ số còn lại chỉ có **4 giá trị byte** ánh xạ tới. Một số ký tự vì thế xuất hiện nhiều hơn khoảng 25% so với số khác. Trong ví dụ này sai lệch có thể nhỏ xét trên cả mật khẩu dài, nhưng cách làm này **không bảo đảm phân bố đều** và có thể nghiêm trọng hơn ở cấu hình khác.

Cách thông dụng để tránh modulo bias là **rejection sampling**: chỉ chấp nhận byte trong vùng có số phần tử chia hết cho kích thước bảng chữ; lấy lại byte ngoài vùng đó. Với 62 ký tự, chỉ giữ các byte từ `0` đến `247`, rồi mới dùng `byte % 62`. Mỗi ký tự khi ấy nhận đúng bốn giá trị byte chấp nhận. Thư viện như `secrets.choice()` hoặc `secrets.randbelow()` trong Python xử lý việc chọn số nguyên ngẫu nhiên có phân bố phù hợp; ứng dụng không cần tự hiện thực cơ chế này.

### Ví dụ: sinh mật khẩu ngẫu nhiên trong Python

```python
import secrets
import string

ALPHABET = string.ascii_letters + string.digits  # 62 ký tự

def generate_password(length: int = 20) -> str:
    if length < 1:
        raise ValueError("length must be positive")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

# Ví dụ sử dụng: tạo chuỗi mới và lưu bằng password manager.
# Không print mật khẩu thật, ghi log hoặc đưa vào analytics.
```

Mỗi lần gọi `secrets.choice` chọn đều trong bảng chữ với nguồn ngẫu nhiên bảo mật. Mặc định 20 lần chọn độc lập, không có quy tắc bổ sung, nên công thức `20 × log₂(62)` được áp dụng cho phương pháp này. Nếu trang web đích yêu cầu một bộ ký tự khác, cần điều chỉnh **bộ lựa chọn và chính sách sinh** rồi tính lại entropy theo phương pháp thực tế.

### Ví dụ: sinh passphrase từ danh sách từ

```python
import secrets

def generate_passphrase(words: list[str], count: int = 6) -> str:
    if count < 1:
        raise ValueError("count must be positive")
    if len(words) < 2 or len(set(words)) != len(words):
        raise ValueError("use a vetted list of distinct words")

    return "-".join(
        words[secrets.randbelow(len(words))]
        for _ in range(count)
    )

# Truyền vào danh sách từ đã kiểm tra nguồn gốc,
# số lượng, tính duy nhất và cách tách từ khi sử dụng.
```

Nếu có `W` từ riêng biệt và các lượt chọn độc lập, đều, entropy lý thuyết là `count × log₂(W)`. Chẳng hạn danh sách 7.776 từ và sáu lượt chọn có khoảng **77,5 bit**. Số từ được chọn **không cần khác nhau**: bốc lại một từ đã xuất hiện vẫn là một kết quả hợp lệ của phép thử độc lập. Nếu có thêm quy tắc cấm lặp hoặc thay đổi trọng số của từng từ, phải phân tích lại phân bố đầu ra thay vì tiếp tục dùng công thức cũ.

Đoạn mã minh họa nguyên lý chọn từ; để sử dụng thực tế, danh sách cần được xác thực, không có từ trùng, có cách mã hóa và trình bày thống nhất, đồng thời bảo đảm việc lưu hoặc ghi nhớ passphrase không làm lộ bí mật. Việc thêm dấu nối `-` cố định chỉ giúp phân tách từ, **không tự tăng entropy**.

## 6. Chính sách ký tự và bước biến đổi có thể thay đổi entropy

Trên thực tế, generator thường có các tùy chọn như “bỏ ký tự dễ nhầm”, “ít nhất một chữ số”, “một ký tự đặc biệt”, “không có hai ký tự giống nhau”, hoặc “chỉ cho phép một số ký tự của hệ thống đích”. Các tùy chọn này ảnh hưởng tới **tập kết quả hợp lệ** và đôi khi cả **phân bố xác suất**.

| Quy tắc của generator | Ảnh hưởng cần phân tích |
| --- | --- |
| Giảm bảng chữ từ 62 xuống 58 ký tự | Nếu vẫn chọn độc lập và đều, entropy mỗi ký tự trở thành `log₂(58)` thay vì `log₂(62)` |
| Luôn đặt một số ở cuối | Vị trí số được biết trước; không còn `L` lượt chọn độc lập từ cùng bộ ký tự |
| Yêu cầu có ít nhất một số | Tập chuỗi hợp lệ khác với toàn bộ `62^L` chuỗi; phải tính số kết quả và xác suất thật của thuật toán |
| Sinh mật khẩu rồi từ chối chuỗi không đạt yêu cầu | Nếu bắt đầu từ phân bố đều và chỉ kiểm tra điều kiện cố định, phân bố trên tập chấp nhận vẫn đều; entropy là log₂ kích thước tập được chấp nhận |
| Lấy mật khẩu đầu ra rồi thay ký tự theo vị trí cố định | Các phép biến đổi có thể gộp nhiều đầu vào thành cùng đầu ra, không tự tăng bất định |
| Tự chọn theo “mẫu dễ nhớ” sau khi sinh | Người dùng có thể làm đầu ra dự đoán được hơn và thay đổi mô hình xác suất ban đầu |

Một nguyên tắc quan trọng là **bước biến đổi xác định không thể tạo thêm entropy từ hư không**. Nếu mật khẩu 20 ký tự được tạo từ một bộ seed dễ đoán rồi chuyển sang chữ in hoa, chèn dấu hoặc đảo ký tự theo công thức công khai, người tấn công có thể thử trực tiếp các seed và tái tạo tất cả đầu ra.

Ngược lại, cách sinh sử dụng ngẫu nhiên bổ sung thật sự, không bị lộ, **có thể** thêm bất định; nhưng phải đánh giá phương pháp sinh cụ thể. Không suy ra mức bit chỉ từ số ô tích trong giao diện generator.

### Vì sao “phải có đủ bốn nhóm ký tự” chưa phải mô hình entropy

Ví dụ chính sách “ít nhất một chữ hoa, một chữ thường, một số, một ký tự đặc biệt” chỉ là **điều kiện chấp nhận**. Nếu generator đặt lần lượt bốn nhóm vào bốn vị trí cố định và dùng ký tự dễ đoán cho các vị trí còn lại, phân bố khác xa việc chọn đồng đều từng ký tự từ toàn bộ bảng chữ. Nếu generator chọn đều từ toàn bộ các chuỗi hợp lệ, ta có một phân bố khác và có thể đếm tập hợp đó. Hai phương án cùng thỏa chính sách nhưng có entropy khác nhau.

Với mục tiêu an toàn và dễ sử dụng, thường nên hỗ trợ mật khẩu dài, mật khẩu do trình quản lý sinh và passphrase. Không nên dựa duy nhất vào các yêu cầu hình thức để đánh giá bí mật mạnh hay yếu; còn cần loại trừ mật khẩu phổ biến hoặc đã lộ và tránh tái sử dụng mật khẩu.

## 7. Entropy từ generator liên hệ thế nào với password hashing?

Khi người dùng đăng ký, ứng dụng không nên lưu mật khẩu gốc. Hệ thống lưu một **password hash có salt riêng và tham số chi phí** bằng thuật toán thích hợp. Những thành phần này cùng bảo vệ tài khoản nhưng giải quyết các vấn đề **khác nhau**:

| Thành phần | Vai trò | Điều không nên suy diễn |
| --- | --- | --- |
| Entropy của mật khẩu do generator tạo | Làm đối thủ khó dự đoán **mật khẩu đúng** | Không chống được phishing hoặc lộ plaintext qua log |
| Salt ngẫu nhiên, riêng cho mỗi bản ghi | Giảm hiệu quả bảng tra sẵn và việc tái sử dụng phép tính giữa tài khoản | Salt được lưu công khai; **không cộng** số bit của salt vào entropy bí mật của mật khẩu |
| Argon2id/scrypt | Tăng chi phí tính toán và bộ nhớ khi kiểm tra một ứng viên | Không biến mật khẩu yếu thành mật khẩu có entropy cao |
| bcrypt/PBKDF2 | Tăng chi phí kiểm tra ứng viên theo cơ chế của từng thuật toán | Không có cùng đặc tính kháng thử song song như các KDF có chi phí bộ nhớ; cần xem xét giới hạn riêng |
| Pepper được quản lý tách biệt (nếu có) | Có thể cản dò đoán từ bản dump database đơn thuần trong mô hình đe dọa phù hợp | Không thay salt/KDF; nếu pepper bị lộ thì lợi ích có thể mất |
| MFA/passkey và kiểm soát đăng nhập | Giảm một số khả năng chiếm tài khoản qua kênh trực tuyến và phishing | Không làm quá trình thử hash ngoại tuyến đã bị đánh cắp trở nên bất khả thi |

### Thử đoán ngoại tuyến và chi phí mỗi ứng viên

Giả sử một password hash bị lộ cùng salt và tham số. Đối thủ có thể tính KDF trên các mật khẩu ứng viên và đối chiếu hash. Với một generator đồng đều có `S` kết quả, nếu đối thủ **không biết thêm gì về đầu ra** và thử không lặp, số ứng viên cần thử trung bình khoảng:

\[
\mathbb{E}[G] = \frac{S+1}{2}.
\]

Nếu mỗi giây đối thủ thử được `R` ứng viên trong môi trường của họ, thời gian trung bình lý tưởng xấp xỉ `(S+1)/(2R)` giây. **Không dùng công thức này để cam kết thời gian phá thực tế**: mật khẩu do con người tạo thường không đồng đều, các ứng viên được ưu tiên theo xác suất, phần cứng có thể thay đổi, và kẻ tấn công có thể biết một phần mật khẩu hoặc nguồn sinh.

Chi phí KDF và entropy của mật khẩu có tác dụng bổ sung:

- Một mật khẩu generator đủ mạnh khiến đối thủ phải xét không gian rộng.
- Argon2id hoặc một password KDF được cấu hình phù hợp khiến mỗi phép thử tốn tài nguyên.
- Salt làm các bản ghi không chia sẻ được một kết quả thử theo cách thuận lợi như với hash không salt.
- Giới hạn tốc độ đăng nhập bảo vệ **thử đoán trực tuyến**, nhưng không chặn việc thử trên bản sao hash nằm ngoài hệ thống.

Chính vì vậy, chọn generator an toàn và chọn KDF an toàn là **hai quyết định độc lập cần phối hợp**. Thực hành tốt cũng cần bảo vệ luồng đăng nhập, tránh ghi mật khẩu vào log, hỗ trợ xác thực đa yếu tố, và có chiến lược **nâng cấp hash** khi tham số đã lỗi thời.

## 8. Đánh giá một generator trước khi dùng

Trước khi khuyến nghị một công cụ hoặc triển khai password generator nội bộ, có thể thực hiện kiểm tra theo các câu hỏi sau:

1. **Nguồn ngẫu nhiên là gì?** Có sử dụng API CSPRNG được nền tảng cung cấp, thay vì `Math.random`, timestamp, seed cố định hay thuật toán tự chế không?
2. **Seed có đủ bất định?** Đầu ra có phụ thuộc vào một PIN, số nguyên nhỏ, dữ liệu có thể dự đoán hay bí mật được tái sử dụng không?
3. **Ánh xạ sang ký tự có đồng đều?** Các lựa chọn có được chọn không thiên lệch như `secrets.choice`/`randbelow`, hay dùng phép modulo trực tiếp gây bias?
4. **Các lượt chọn có độc lập?** Có quy luật vị trí, bắt buộc mẫu, cấm lặp hoặc thêm hậu xử lý khiến công thức `L log₂(N)` không còn đúng không?
5. **Có ghi lại đầu ra hoặc trạng thái sinh?** Mật khẩu, seed, bản preview, clipboard, log, lịch sử trình duyệt và các hệ thống giám sát có được xử lý an toàn không?
6. **Đầu ra có phù hợp nơi sử dụng?** Dịch vụ đích chấp nhận độ dài/bảng ký tự, Unicode và khoảng trắng thế nào? Có giới hạn thư viện như **72 byte của một số triển khai bcrypt** cần tránh cắt ngầm không?
7. **Người dùng có lưu và dùng mật khẩu an toàn?** Có hỗ trợ password manager, tạo bí mật riêng từng tài khoản, dán/autofill và passphrase thật sự được chọn ngẫu nhiên không?

### Tình huống thực tế: generator 24 ký tự nhưng seed chỉ 32 bit

Một nhóm phát triển làm bộ sinh mật khẩu “24 ký tự, gồm chữ hoa, chữ thường, số và ký tự đặc biệt”. Họ sử dụng một thuật toán giả ngẫu nhiên với seed là số nguyên 32 bit, sau đó xuất ra 24 ký tự. Bộ phận sản phẩm quảng bá mật khẩu có “trên 140 bit entropy” vì lấy `24 × log₂(kích thước bảng chữ)`.

**Phân tích:** phép tính trên đã mặc định 24 lựa chọn độc lập và đều. Thực tế, sau khi cố định seed thì toàn bộ chuỗi được sinh **xác định**; với tối đa `2^32` seed khả dĩ, số đầu ra khác nhau không vượt quá `2^32`, nên entropy của kết quả cũng không vượt quá **32 bit**. Nếu seed dự đoán được theo thời gian, mức bất định đối với đối thủ còn thấp hơn.

**Cách sửa:** sử dụng CSPRNG của hệ điều hành/thư viện đáng tin cậy để lấy ngẫu nhiên cho mỗi lượt chọn; bỏ seed tự đặt, dùng phép ánh xạ đồng đều; kiểm tra định dạng và độ dài mà ứng dụng đích hỗ trợ; đánh giá entropy từ **phương pháp thực tế**. Dù generator được sửa, backend vẫn cần lưu mật khẩu bằng KDF có salt riêng và bảo vệ luồng đăng nhập.

## 9. Câu hỏi tự kiểm tra

1. Vì sao 20 ký tự ngẫu nhiên từ 62 ký tự có khoảng 119 bit entropy, nhưng một mật khẩu dài 20 ký tự do người dùng tự nghĩ thường không thể mặc định nhận 119 bit?
2. Một generator chọn đều sáu từ từ danh sách 7.776 từ có entropy lý thuyết bao nhiêu? Điều kiện nào khiến kết quả này sai?
3. Hai generator đều tạo ra 1.000 chuỗi khác nhau; một bộ sinh đều, một bộ sinh có một chuỗi xuất hiện trong 50% số lần. Vì sao kích thước tập kết quả không đủ để so sánh độ khó đoán?
4. Tại sao lấy `byte % 62` có thể làm sai phân bố, và rejection sampling giải quyết vấn đề đó như thế nào?
5. Nếu một generator chỉ có 32 bit seed nhưng tạo chuỗi rất dài, entropy của mật khẩu có thể vượt quá 32 bit chỉ nhờ chuỗi dài không?
6. Khi database hash bị đánh cắp, vai trò của entropy mật khẩu, salt, chi phí KDF và giới hạn đăng nhập khác nhau thế nào?

**Ghi nhớ:** entropy cao của mật khẩu do generator tạo chỉ có cơ sở khi mô hình sinh được nêu rõ: **nguồn ngẫu nhiên bảo mật, chọn lựa đủ đa dạng, phân bố phù hợp và không có quy luật/seed bị lộ**. Công thức `L log₂(N)` là kết quả của những giả định đó, không phải phép đo độ mạnh bằng cách đếm ký tự. Trong hệ thống xác thực, một generator tốt cần đi cùng password hashing có salt, tham số chi phí phù hợp, khả năng nâng cấp hash và các biện pháp bảo vệ luồng đăng nhập.
