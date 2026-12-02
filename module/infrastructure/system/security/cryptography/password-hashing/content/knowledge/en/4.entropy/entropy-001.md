# Entropy của mật khẩu

## 1. Vì sao cần hiểu entropy khi lưu và xác minh mật khẩu?

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta học cách lưu và xác minh mật khẩu an toàn trước nguy cơ **dò đoán ngoại tuyến (offline guessing)**: phân biệt password hashing với mã hóa thông thường, lựa chọn giữa Argon2id, bcrypt, scrypt, PBKDF2, dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

Trong bức tranh đó, **entropy của mật khẩu** trả lời một câu hỏi nền tảng: *nếu chưa biết mật khẩu, kẻ tấn công không chắc phải thử bao nhiêu khả năng và nên thử những khả năng nào trước?* Câu trả lời phụ thuộc vào **cách mật khẩu được tạo hoặc được chọn**. Một chuỗi dài và có nhiều loại ký tự chưa chắc khó đoán nếu nó là mẫu phổ biến; một chuỗi được sinh ngẫu nhiên thực sự có thể có độ khó đoán cao dù cấu trúc trông đơn giản.

Hashing và entropy hỗ trợ nhau nhưng giải quyết hai khía cạnh khác nhau:

- **Entropy / khả năng khó đoán:** đặc tính của quá trình chọn mật khẩu; quyết định mức độ bất định mà kẻ tấn công phải vượt qua.
- **Password hashing chuyên dụng:** làm mỗi phép thử mật khẩu tốn thời gian và/hoặc bộ nhớ, qua đó tăng chi phí khi kẻ tấn công có bản hash.

Mục tiêu của bài học là tính được entropy lý thuyết trong các tình huống có giả định rõ, nhận ra khi phép tính đó **không áp dụng** cho mật khẩu do con người tự nghĩ, và đưa kết quả vào thiết kế chính sách mật khẩu cũng như đánh giá rủi ro rò rỉ cơ sở dữ liệu.

## 2. Entropy là gì? Ba khái niệm không nên đánh đồng

### 2.1. Entropy Shannon: độ bất định trung bình của một nguồn

Giả sử bộ sinh mật khẩu có thể tạo ra các giá trị `x` với xác suất `p(x)`. **Entropy Shannon**, đo bằng **bit**, là:

```text
H(X) = - Σ p(x) × log2(p(x))
```

Tổng được tính trên các giá trị có xác suất dương. Entropy Shannon mô tả **độ bất định trung bình của phân phối** mật khẩu, không tự động cho biết mật khẩu của một tài khoản cụ thể cần đúng bao nhiêu lần đoán.

Nếu có `N` mật khẩu khả dĩ, mỗi mật khẩu được chọn **đều xác suất**, ta có:

```text
p(x) = 1/N
H(X) = log2(N) bit
```

Mỗi bit tăng thêm nhân đôi số khả năng trong mô hình đều xác suất. Chẳng hạn tập 256 khả năng được chọn đồng đều có entropy `log2(256) = 8 bit`; tập 65.536 khả năng có `16 bit`.

### 2.2. Min-entropy: khả năng xảy ra của lựa chọn dễ đoán nhất

Trong phân tích an toàn, đôi khi cần nhìn vào **mật khẩu có xác suất cao nhất**:

```text
H∞(X) = -log2(max p(x))
```

Đó là **min-entropy**, một chỉ số thận trọng về mức bất định trước lựa chọn dễ đoán nhất. Nếu một nửa người dùng trong mô hình đều chọn cùng một mật khẩu thì `max p(x) = 0,5` và min-entropy của nguồn chỉ là `1 bit`, dù còn rất nhiều mật khẩu hiếm khác.

### 2.3. Khả năng đoán trong một ngân sách thử

Kẻ tấn công có chiến lược sẽ **thử các ứng viên phổ biến nhất trước**, thay vì liệt kê toàn bộ chuỗi theo thứ tự từ điển. Đặt `p1 ≥ p2 ≥ ...` là xác suất các mật khẩu, đã sắp xếp từ nhiều khả năng nhất đến ít khả năng nhất. Nếu kẻ tấn công được thử `q` ứng viên khác nhau, xác suất thành công trong mô hình này là:

```text
P(đoán trúng trong q lần) = p1 + p2 + ... + pq
```

Chỉ khi **phân phối đều trên N lựa chọn** thì biểu thức rút gọn thành:

```text
P(đoán trúng trong q lần) = min(q/N, 1)
```

Đây là lý do không thể suy ra một số bit đáng tin cậy từ việc nhìn thấy một mật khẩu đơn lẻ: cần biết hoặc ước lượng **phân phối sinh mật khẩu**, cách kẻ tấn công ưu tiên ứng viên và dữ liệu họ đã biết.

### Ví dụ: cùng số ứng viên nhưng xác suất rất khác

| Mật khẩu giả định | Phân phối A: chọn đều từ 4 giá trị | Phân phối B: chọn lệch |
| --- | ---: | ---: |
| Mật khẩu 1 | 25% | 50% |
| Mật khẩu 2 | 25% | 25% |
| Mật khẩu 3 | 25% | 15% |
| Mật khẩu 4 | 25% | 10% |
| **Shannon entropy** | **2 bit** | **Khoảng 1,74 bit** |
| **Min-entropy** | **2 bit** | **1 bit** |
| **Thử ứng viên tốt nhất một lần** | **25% thành công** | **50% thành công** |

Hai nguồn đều có bốn giá trị khả dĩ, nhưng nguồn B dễ đoán hơn vì xác suất tập trung vào vài lựa chọn. Việc đếm “có bao nhiêu chuỗi hợp lệ” chưa đủ để đánh giá độ mạnh của mật khẩu người dùng tự đặt.

## 3. Công thức `độ dài × log2(kích thước bảng chữ cái)` dùng khi nào?

Giả sử mật khẩu gồm `L` ký tự, từng ký tự được chọn **độc lập**, **đồng đều**, từ một bảng chữ cái có `A` ký tự. Khi đó:

```text
N = A^L
H = log2(A^L) = L × log2(A) bit
```

Đây là mô hình hữu ích cho **mật khẩu do bộ sinh ngẫu nhiên an toàn tạo ra**. Nó **không** phải công thức xác định entropy thực tế của mật khẩu bất kỳ chỉ bằng cách đếm chữ hoa, chữ thường, chữ số và ký tự đặc biệt xuất hiện trong chuỗi.

### 3.1. Một số phép tính minh họa

| Cách sinh bí mật | Không gian lựa chọn đồng đều | Entropy lý thuyết |
| --- | --- | ---: |
| PIN 6 chữ số, mỗi chữ số ngẫu nhiên `0–9` | `10^6` | **19,93 bit** |
| PIN 8 chữ số, mỗi chữ số ngẫu nhiên `0–9` | `10^8` | **26,58 bit** |
| 10 ký tự ngẫu nhiên từ 26 chữ thường | `26^10` | **47,00 bit** |
| 12 ký tự ngẫu nhiên từ 62 chữ hoa, chữ thường và số | `62^12` | **71,45 bit** |
| 16 ký tự ngẫu nhiên từ cùng tập 62 ký tự | `62^16` | **95,27 bit** |
| 4 từ được chọn độc lập, đều từ danh sách 7.776 từ | `7776^4` | **51,70 bit** |
| 5 từ được chọn độc lập, đều từ danh sách 7.776 từ | `7776^5` | **64,62 bit** |
| 6 từ được chọn độc lập, đều từ danh sách 7.776 từ | `7776^6` | **77,55 bit** |

Các con số trên chỉ mô tả **quá trình sinh theo giả định**. Ví dụ, 12 ký tự do bộ sinh chọn đồng đều trong 62 ký tự cho khoảng 71,45 bit; 12 ký tự do người dùng tự nghĩ không mặc nhiên đạt 71,45 bit, dù trông đủ chữ hoa, chữ thường và số.

Tương tự, cụm năm từ *do người dùng tự kể thành một câu dễ nhớ* không có lý do để được gán `5 × log2(7776)` bit. Con số đó chỉ phù hợp nếu **mỗi từ thực sự được chọn ngẫu nhiên, độc lập** từ một danh sách gồm đúng 7.776 từ, với các mục có xác suất bằng nhau.

### 3.2. Hiệu ứng của việc thêm một ký tự hoặc một từ

Với cùng bộ sinh ngẫu nhiên và bảng chữ cái, mỗi ký tự mới bổ sung `log2(A)` bit lý thuyết. Với bảng chữ cái 62 ký tự, một ký tự ngẫu nhiên tăng thêm gần **5,95 bit**, tức mở rộng không gian lựa chọn lên **62 lần**. Với danh sách 7.776 từ được rút đều, mỗi từ ngẫu nhiên thêm khoảng **12,92 bit**, tức mở rộng không gian lên **7.776 lần**.

Hiệu ứng nhân này chỉ tồn tại khi các lựa chọn mới tiếp tục **khó dự đoán và độc lập**. Nối thêm `123`, `!`, năm sinh hoặc tên dịch vụ có thể khiến chuỗi dài hơn nhưng kẻ tấn công thường dự đoán được quy tắc đó.

## 4. Vì sao mật khẩu con người tự chọn khó đánh giá bằng entropy lý thuyết?

Con người thường thích tên, từ có nghĩa, bàn phím liền kề, ngày tháng, quy tắc viết hoa và những biến thể dễ nhớ. Vì vậy xác suất các mật khẩu **không đồng đều**. Một số lượng nhỏ chuỗi thường xuất hiện rất nhiều lần trong dữ liệu thực tế.

Xem ba ví dụ minh họa:

- `P@ssw0rd123!` có chữ hoa, chữ thường, số và ký tự đặc biệt nhưng dựa trên từ rất phổ biến, thay `a` bằng `@` và thêm hậu tố dễ đoán.
- `TenCongTy2026!` có thể đáp ứng bộ quy tắc thành phần, nhưng thông tin về tổ chức và năm gần đây có thể được người tấn công đưa vào danh sách thử.
- Một chuỗi 16 ký tự được sinh đều từ 62 ký tự có entropy lý thuyết khoảng **95,27 bit** nhờ cách sinh, **không nhờ hình thức trông rối mắt**.

Không nên gắn cho hai chuỗi đầu một con số entropy cụ thể nếu chưa có mô hình xác suất đủ tin cậy. Các công cụ kiểm tra mật khẩu dựa trên mẫu, từ điển và dữ liệu rò rỉ có thể giúp **ước lượng khả năng đoán**, nhưng kết quả vẫn là ước lượng phụ thuộc bộ dữ liệu và giả định.

### 4.1. Một số nhầm lẫn điển hình

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Có đủ bốn nhóm ký tự thì entropy cao.” | Thành phần ký tự chưa chứng minh các ký tự được chọn ngẫu nhiên. |
| “Mật khẩu 20 ký tự luôn mạnh hơn mật khẩu 12 ký tự.” | Độ dài có ích khi tăng không gian tìm kiếm thực sự; các phần lặp hoặc mẫu đoán được không mang nhiều bất định. |
| “Đổi `a` thành `@` làm mật khẩu khó đoán đáng kể.” | Kẻ tấn công thường thử các phép thay thế quen thuộc. |
| “Một câu dài dễ nhớ tương đương nhiều từ được rút thăm.” | Câu do con người nghĩ ra mang cấu trúc ngôn ngữ và liên tưởng; các từ không nhất thiết độc lập, đồng đều. |
| “Công cụ báo 80 bit nên tài khoản chắc chắn an toàn.” | Số bit ước tính có thể sai nếu nguồn sinh không đúng giả định, mật khẩu bị lộ hoặc bị tái sử dụng. |
| “Mật khẩu đã hash rồi thì độ dễ đoán không còn quan trọng.” | Kẻ tấn công có thể thử các ứng viên trên hash bị lộ; mật khẩu phổ biến thường là các mục đầu tiên bị thử. |

**Nguyên tắc thiết kế:** Khuyến khích người dùng dùng mật khẩu **dài, duy nhất**, sinh bằng trình quản lý mật khẩu hoặc dùng cụm từ bí mật tạo bằng phép chọn từ **thật sự ngẫu nhiên**. Kiểm tra mật khẩu có trong các tập phổ biến/bị rò rỉ khi đăng ký hoặc đổi mật khẩu. Tránh ép thay đổi ký tự theo công thức hình thức chỉ để đạt “đủ loại ký tự”.

## 5. Entropy liên quan như thế nào đến thời gian dò đoán?

### 5.1. Với không gian đồng đều

Nếu có `N` mật khẩu đồng xác suất và kẻ tấn công thử mỗi ứng viên đúng một lần, số lần thử trung bình để tìm đúng mật khẩu là:

```text
E[số lần thử] = (N + 1) / 2
```

Nếu kẻ tấn công thử được `r` ứng viên/giây, thời gian trung bình **trong mô hình lý tưởng** là:

```text
T_trung_bình ≈ (N + 1) / (2 × r) giây
```

Ví dụ với PIN sáu chữ số được chọn đều, `N = 1.000.000`. Nếu một hệ thống **giả định** cho phép kẻ tấn công thử đúng 1.000 giá trị khác nhau, khả năng đoán trúng không quá `1000 / 1.000.000 = 0,1%` dưới mô hình phân phối đều. Nếu PIN do người dùng tự chọn và nhiều người chọn mã phổ biến, xác suất thành công với cùng 1.000 lần thử có thể cao hơn rất nhiều.

Các công thức này **không** tự dự đoán tốc độ tấn công thực tế. Tốc độ thay đổi theo thuật toán lưu hash, tham số KDF, phần cứng CPU/GPU, số hash cần thử, mức song song, chi phí bộ nhớ, giới hạn truy cập và kiến thức kẻ tấn công đã có.

### 5.2. Phân biệt hai đường tấn công

```mermaid
flowchart TD
    A["Kẻ tấn công muốn đoán mật khẩu"] --> B{"Có bản sao dữ liệu xác minh?"}
    B -- "Không" --> C["Tấn công trực tuyến qua API"]
    C --> D["Giới hạn lần thử, MFA, phát hiện bất thường"]
    B -- "Có" --> E["Tấn công ngoại tuyến với hash"]
    E --> F["Sắp xếp ứng viên theo xác suất"]
    F --> G["Thử với thuật toán + salt + cost đã lưu"]
    G --> H["Chi phí CPU/RAM mỗi lần thử và khả năng khó đoán quyết định rủi ro"]
```

**Tấn công trực tuyến:** Mỗi lần đoán phải đi qua API xác thực. Rate limiting, chặn lạm dụng theo tài khoản/nguồn, MFA và giám sát có thể giới hạn số cơ hội đoán hoặc chặn quyền truy cập ngay cả khi mật khẩu bị biết. Độ phức tạp hash không thay thế các lớp kiểm soát này.

**Tấn công ngoại tuyến:** Kẻ tấn công có bản sao hash, tự tạo hàng loạt ứng viên và chạy kiểm chứng trên máy của mình. Giới hạn request ở API đăng nhập **không** ngăn được vòng thử ngoại tuyến; khi đó entropy của mật khẩu, thuật toán KDF và tham số chi phí trở nên đặc biệt quan trọng.

Nếu mật khẩu bị lộ dưới dạng **rõ** qua phishing, malware, log hoặc qua dịch vụ khác mà người dùng tái sử dụng, kẻ tấn công không cần đoán giá trị đó nữa. Không có phép tính entropy lý thuyết nào bù được một bí mật đã bị tiết lộ.

### 5.3. Cách kẻ tấn công thu hẹp không gian tìm kiếm

Thay vì vét cạn ngay toàn bộ `62^12` khả năng, kẻ tấn công thường thử mật khẩu từng xuất hiện trong rò rỉ, các từ phổ biến, tên, cách viết hoa quen thuộc, hậu tố số, ngày sinh hoặc những biến thể mang thông tin mục tiêu. Khi nhiều người có xác suất chọn trùng các mẫu đó, số lượng ứng viên cần thử để đạt tỷ lệ thành công đáng kể nhỏ hơn nhiều so với không gian lý thuyết.

Đối với mật khẩu sinh ngẫu nhiên, độc lập, không dùng lại, các quy tắc dựa trên thói quen con người không mang lợi thế đáng kể so với thử ngẫu nhiên trong không gian sinh. Điều này giải thích vì sao **cách sinh ngẫu nhiên** quan trọng hơn một phép “chấm điểm” dựa trên hình dạng chuỗi.

## 6. Phân biệt entropy với salt, pepper và chi phí password hashing

Đây là điểm kết nối trực tiếp với thực hành **Argon2id, bcrypt, scrypt, PBKDF2**:

| Thành phần | Tác dụng chính | Có làm entropy của chính mật khẩu tăng không? |
| --- | --- | --- |
| **Mật khẩu sinh ngẫu nhiên, độc lập** | Tạo nhiều khả năng khó dự đoán, giảm xác suất thử trúng | **Có thể có**, theo phân phối sinh thực tế |
| **Salt ngẫu nhiên riêng cho mỗi hash** | Ngăn dùng chung hash cho cùng mật khẩu, hạn chế bảng tiền tính và buộc xử lý riêng từng salt | **Không**; salt thường được lưu công khai cùng hash |
| **Pepper bí mật, tách khỏi DB** | Có thể thêm lớp bảo vệ khi chỉ DB bị lộ và pepper vẫn bí mật | **Không** đối với nguồn sinh mật khẩu; thay đổi mô hình bí mật phía máy chủ |
| **Cost của Argon2id/bcrypt/scrypt/PBKDF2** | Tăng chi phí mỗi ứng viên mà kẻ tấn công thử | **Không**; tăng chi phí đoán, không tạo thêm lựa chọn mật khẩu |
| **Giới hạn thử trực tuyến, MFA** | Hạn chế cơ hội tấn công qua API hoặc tăng yêu cầu xác thực | **Không**; giảm nguy cơ chiếm tài khoản bằng lớp khác |
| **Mã hóa dữ liệu (encryption)** | Bảo vệ tính bí mật của dữ liệu bằng khóa giải mã | **Không**; không thay thế password hashing |

### 6.1. Vì sao salt không thể cứu mật khẩu quá yếu?

Giả sử hai người dùng đều chọn `123456`, và hệ thống dùng Argon2id với **salt ngẫu nhiên riêng** cho mỗi tài khoản. Hai giá trị hash được lưu sẽ khác nhau, nhưng nếu kẻ tấn công có bản sao DB thì họ vẫn có thể thử ứng viên `123456` đối với từng hash. Salt khiến các phép tính phải tính riêng theo salt và ngăn tái sử dụng kết quả trực tiếp giữa các hash; salt **không** biến `123456` thành một mật khẩu khó đoán.

Đừng cộng số bit của salt vào số bit entropy của mật khẩu để kết luận người dùng có mật khẩu mạnh hơn. Số bit ngẫu nhiên của salt phục vụ một cơ chế phòng vệ khác.

### 6.2. Vì sao cost tăng không có nghĩa entropy tăng?

Với một mật khẩu có `N` khả năng đồng đều, tăng cost không làm `N` lớn hơn. Nó làm mỗi lần kiểm thử mất nhiều tài nguyên hơn. Có thể hình dung rủi ro qua hai trục:

```text
Khả năng bị đoán theo q lần thử: phụ thuộc phân phối mật khẩu
Thời gian/tài nguyên cho q lần thử: phụ thuộc KDF, cost và phần cứng
```

Ví dụ, **Argon2id** là lựa chọn phổ biến cho hệ thống mới vì có tham số thời gian, bộ nhớ và mức song song. **scrypt** cũng hướng đến tính chất *memory-hard*; **bcrypt** thường điều chỉnh chi phí CPU theo cost; **PBKDF2** chủ yếu tăng số vòng HMAC theo chính sách tương thích. Bốn thuật toán không “sinh entropy” cho mật khẩu. Chúng cố gắng tăng giá thành dò đoán khi hash bị lộ, với mức bảo vệ và ràng buộc tài nguyên khác nhau.

Trong vận hành, chọn tham số bằng **benchmark trên hạ tầng thực** và đo cả độ trễ, RAM, CPU, số lượt xác minh đồng thời, nguy cơ bị lạm dụng để gây quá tải. Cost rất cao có thể làm máy chủ chậm hoặc cạn tài nguyên; cost quá thấp làm thử mật khẩu rẻ hơn cho kẻ tấn công.

### 6.3. Vì sao hashing khác encryption?

**Encryption** cho phép giải mã với khóa tương ứng; **password hashing** là phép biến đổi để kiểm chứng mật khẩu mà không cần lấy lại mật khẩu rõ. Một dịch vụ đăng nhập lưu hash bằng KDF và salt riêng, thay vì lưu mật khẩu đã mã hóa bằng một khóa giải mã dùng chung. Khi hash bị lộ, kẻ tấn công không giải mã trực tiếp nhưng có thể **đoán rồi xác minh** từng ứng viên; entropy của nguồn sinh mật khẩu vẫn quyết định xác suất họ ưu tiên đúng ứng viên.

## 7. Tạo mật khẩu có entropy cao bằng nguồn ngẫu nhiên an toàn

### 7.1. Dùng CSPRNG, không dùng lựa chọn ngẫu nhiên thông thường

Để số bit tính được phản ánh nguồn sinh thực tế, phải dùng **bộ tạo số ngẫu nhiên an toàn mật mã (CSPRNG)**, chọn đều từng phần tử và không tiết lộ trạng thái sinh. Tránh dùng bộ sinh số giả ngẫu nhiên không dành cho bảo mật (chẳng hạn `random` mặc định trong nhiều ngôn ngữ) để tạo mật khẩu.

Ví dụ Python sau dùng thư viện chuẩn `secrets`:

```python
import math
import secrets
import string

ALPHABET = string.ascii_letters + string.digits  # 62 ký tự


def generate_password(length: int = 16) -> str:
    if length < 1:
        raise ValueError("length phải dương")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def theoretical_entropy_bits(length: int) -> float:
    if length < 1:
        raise ValueError("length phải dương")
    return length * math.log2(len(ALPHABET))


# Mô hình: lựa chọn độc lập, đồng đều từ 62 ký tự bằng CSPRNG.
# theoretical_entropy_bits(16) ~ 95,27 bit.
# Không ghi giá trị mật khẩu được sinh vào log hoặc analytics.
```

Hàm `secrets.choice` chọn từng ký tự bằng nguồn ngẫu nhiên phù hợp mục đích bảo mật. Nếu thay `secrets.choice` bằng “tự chọn một chuỗi trông ngẫu nhiên”, kết luận `length × log2(62)` không còn được bảo đảm.

Ứng dụng thực tế nên tạo và lưu mật khẩu **duy nhất cho từng dịch vụ** trong trình quản lý mật khẩu. Không hiển thị mật khẩu lên log, telemetry, hoặc dùng mật khẩu mẫu trong tài liệu làm mật khẩu thật.

### 7.2. Cụm từ bí mật từ danh sách từ cố định

Một cách khác là lấy **nhiều từ bằng phép chọn đều và độc lập** từ một danh sách từ đủ lớn, được quản lý ổn định và không trùng mục. Ví dụ với danh sách 7.776 từ:

```text
1 từ  : log2(7776) ≈ 12,92 bit
4 từ  : 4 × log2(7776) ≈ 51,70 bit
5 từ  : 5 × log2(7776) ≈ 64,62 bit
6 từ  : 6 × log2(7776) ≈ 77,55 bit
```

Phép tính đúng khi mỗi từ thực sự được chọn ngẫu nhiên; tự kể một câu dễ nhớ, đặt tên người thân vào giữa hay thêm số năm vào cuối không thể tự xem là phép rút từ ngẫu nhiên. Dấu cách dùng để nối các từ là quy tắc công khai, không tự tạo thêm entropy nếu luôn có cùng một kiểu nối.

Nếu hệ thống giới hạn độ dài mật khẩu, nên đánh giá và nâng giới hạn phù hợp để người dùng có thể chọn passphrase dài, thay vì bắt buộc họ cắt bỏ từ hoặc biến đổi chuỗi theo mẫu dễ đoán. Với mật khẩu đi qua **bcrypt**, cần đặc biệt kiểm tra giới hạn đầu vào 72 **byte** ở nhiều bản triển khai; cắt thầm lặng có thể khiến phần đuôi không được kiểm chứng. Lựa chọn thư viện, API và chính sách đầu vào phải xử lý tình huống này rõ ràng.

### 7.3. Entropy cao vẫn cần quản lý bí mật đúng cách

Mật khẩu được sinh an toàn vẫn có thể bị lộ qua phishing, phần mềm độc hại, thiết bị chia sẻ hoặc sử dụng lại ở nhiều dịch vụ. Vì vậy phải kết hợp **mật khẩu riêng biệt**, trình quản lý mật khẩu, MFA/passkeys khi phù hợp và cơ chế khôi phục tài khoản an toàn. Độ khó đoán chỉ là một thành phần của an toàn xác thực.

## 8. Áp dụng entropy trong thiết kế và vận hành hệ thống

### 8.1. Khi người dùng tạo hoặc đổi mật khẩu

Thiết kế luồng theo hướng **khuyến khích độ dài, tính duy nhất và khó đoán**. Hỗ trợ trình quản lý mật khẩu và dán mật khẩu, kiểm tra mật khẩu phổ biến hoặc đã bị rò rỉ, không để lọt mật khẩu vào log/URL, tránh quy tắc thay ký tự hình thức và không tự ý `trim()` hoặc biến đổi mật khẩu.

Nếu UI có thanh đánh giá độ mạnh, nên diễn đạt đó là **ước lượng khả năng bị đoán**. Không tuyên bố “mật khẩu này có chính xác X bit entropy” nếu không kiểm soát được cách người dùng tạo mật khẩu. Đưa ra hướng dẫn hành động như “dùng mật khẩu dài và duy nhất” hoặc “dùng trình quản lý mật khẩu” thay vì chỉ chấm điểm.

### 8.2. Khi thiết kế bảng lưu mật khẩu

Chỉ lưu chuỗi hash theo định dạng thư viện chuẩn, trong đó có thể chứa thuật toán, phiên bản, salt, tham số và giá trị hash. Hash mật khẩu bằng KDF chuyên dụng như Argon2id; hỗ trợ xác minh hash cũ khi di trú từ bcrypt, scrypt hoặc PBKDF2. Không lưu mật khẩu rõ, không tự dùng SHA-256 trực tiếp hay mã hóa có thể giải mã làm cơ chế kiểm chứng mật khẩu.

Salt phải **ngẫu nhiên riêng cho mỗi lần hash**; pepper, nếu sử dụng, phải được quản lý tách khỏi cơ sở dữ liệu. Lựa chọn thuật toán và cost nên có kế hoạch nâng cấp, đo tài nguyên và kiểm soát số tác vụ hash/verify chạy đồng thời.

### 8.3. Khi đánh giá rò rỉ hash

Không thể kết luận “an toàn vì hash không giải mã được”. Rủi ro phụ thuộc vào **mức độ dễ đoán của mật khẩu thực tế**, chất lượng salt, thuật toán, cost, khả năng kẻ tấn công khai thác nguồn khác và thời gian họ có thể dành cho thử đoán.

Một quy trình đánh giá có thể xem xét:

1. Loại dữ liệu nào bị truy cập: mật khẩu rõ, hash, salt, cấu hình hay cả pepper.
2. Các thuật toán và tham số lưu trong dữ liệu, cùng tỷ lệ hash legacy/cost yếu.
3. Mức độ phổ biến của mật khẩu yếu theo chính sách và việc sử dụng danh sách mật khẩu rò rỉ.
4. Phạm vi người dùng, tài khoản đặc quyền, dấu hiệu reuse hoặc chiếm tài khoản.
5. Phản ứng phù hợp: hạn chế lạm dụng, vô hiệu hóa phiên, buộc đặt lại mật khẩu khi cần, thông báo và nâng cấp cơ chế lưu.

Đối với tài khoản có hash cũ, chỉ **rehash** sang cấu hình mới khi có mật khẩu người dùng vừa nhập hợp lệ hoặc sau quy trình đặt lại mật khẩu an toàn. Không thể biến hash cũ thành hash mới của **mật khẩu gốc** bằng một phép chuyển đổi không biết mật khẩu đó.

## 9. Bài tập có lời giải

### Bài 1 — So sánh hai bộ sinh ngẫu nhiên

**Đề bài:** Bộ sinh A tạo 12 ký tự độc lập từ 62 ký tự. Bộ sinh B tạo 5 từ độc lập từ danh sách 7.776 từ. Tính entropy lý thuyết và lựa chọn nào có không gian lớn hơn.

**Lời giải:**

```text
H(A) = 12 × log2(62)      ≈ 71,45 bit
H(B) =  5 × log2(7776)    ≈ 64,62 bit
ΔH   = H(A) - H(B)        ≈  6,83 bit
N(A) / N(B)               ≈ 2^6,83 ≈ 113 lần
```

Trong mô hình đều và độc lập đã nêu, A có không gian lựa chọn lớn hơn khoảng **113 lần**. Kết quả **không** có nghĩa mọi mật khẩu 12 ký tự do con người tự chọn đều mạnh hơn mọi passphrase 5 từ do con người tự nghĩ.

### Bài 2 — Nhìn vào phân phối, không chỉ số lượng

**Đề bài:** Một bộ sinh giả định có bốn mật khẩu với xác suất lần lượt `1/2`, `1/4`, `1/8`, `1/8`. Nếu kẻ tấn công thử từ phổ biến nhất, xác suất thành công sau hai lần thử là bao nhiêu? Entropy Shannon bằng bao nhiêu?

**Lời giải:**

```text
P(thành công sau 2 lần) = 1/2 + 1/4 = 75%
H = -(1/2×log2(1/2) + 1/4×log2(1/4)
      + 1/8×log2(1/8) + 1/8×log2(1/8))
  = 1,75 bit
```

Min-entropy của nguồn là `-log2(1/2) = 1 bit`. Cùng bốn ứng viên nhưng nếu chọn đều thì entropy Shannon là `2 bit`, và hai lần thử có xác suất thành công `50%` thay vì `75%`.

### Bài 3 — Salt có tăng entropy mật khẩu không?

**Đề bài:** Một người dùng chọn PIN sáu chữ số đồng đều. Hệ thống thêm salt ngẫu nhiên 128 bit rồi lưu Argon2id. Có thể tuyên bố mật khẩu đạt `19,93 + 128 = 147,93 bit` entropy không?

**Lời giải:** **Không.** Entropy của PIN vẫn khoảng **19,93 bit** theo phân phối sinh PIN. Salt ngẫu nhiên 128 bit là dữ liệu công khai cần thiết để tránh các hash cùng mật khẩu giống nhau và giảm hiệu quả tiền tính/chia sẻ phép tính giữa các salt. Kẻ tấn công có thể đọc salt trong bản hash và kiểm tra từng ứng viên PIN; salt **không biến thành 128 bit bí mật bổ sung của PIN**.

### Bài 4 — Tăng chi phí hashing có sửa được mật khẩu yếu không?

**Đề bài:** Một tổ chức đang lưu hash theo cấu hình cost thấp. Họ tăng tham số Argon2id sau benchmark. Điều gì thay đổi?

**Lời giải:** Chi phí thời gian/bộ nhớ của **mỗi phép thử** tăng, làm cuộc dò đoán ngoại tuyến tốn kém hơn và có thể tăng tải hệ thống khi verify. **Phân phối mật khẩu do người dùng chọn không thay đổi**, do đó không thể nói “entropy đã tăng X bit” chỉ vì tăng cost. Tổ chức vẫn cần ngăn mật khẩu phổ biến, hỗ trợ mật khẩu mạnh, điều chỉnh giới hạn đăng nhập trực tuyến và theo dõi tải.

### Bài 5 — Phân biệt hai tình huống rủi ro

**Đề bài:** Một tài khoản có mật khẩu sinh ngẫu nhiên dài, nhưng mật khẩu đó bị lộ qua phishing. Một tài khoản khác dùng mật khẩu phổ biến nhưng chưa bị lộ trực tiếp; cơ sở dữ liệu hash của dịch vụ bị đánh cắp. Tình huống nào cần biện pháp nào?

**Lời giải:** Với mật khẩu bị lộ rõ, cần thay đổi/thu hồi bí mật, bảo vệ phiên và áp dụng MFA/passkeys khi phù hợp; độ mạnh ngẫu nhiên trước đó không ngăn việc dùng một bí mật đã biết. Với hash bị lộ, phải đánh giá độ dễ đoán, KDF, salt, cost và khả năng thử ngoại tuyến; ưu tiên xử lý hash yếu, mật khẩu phổ biến, reset và nâng cấp khi cần. Không được thay thế đánh giá mô hình đe dọa bằng duy nhất một điểm entropy.

## 10. Tự kiểm tra và tiêu chí hoàn thành

Trước khi chuyển sang chủ đề khác, hãy tự trả lời các câu hỏi sau:

1. Entropy Shannon, min-entropy và xác suất đoán trúng trong `q` lần thử khác nhau ở đâu?
2. Vì sao `H = L × log2(A)` chỉ đúng với những giả định cụ thể về bộ sinh?
3. Vì sao một mật khẩu tự nghĩ có bốn nhóm ký tự không được mặc nhiên gán số bit theo bảng chữ cái?
4. Nếu cùng một mật khẩu được hash với hai salt khác nhau, điều gì thay đổi và điều gì không thay đổi?
5. Vì sao tăng Argon2id cost không làm entropy của mật khẩu tăng?
6. Vì sao rate limiting có tác dụng với đoán trực tuyến nhưng không bảo vệ trực tiếp khi kẻ tấn công đã có bản sao hash?
7. Làm thế nào tạo mật khẩu bằng CSPRNG hoặc nhiều từ ngẫu nhiên mà vẫn giữ được giả định đồng đều, độc lập?
8. Khi đánh giá rò rỉ hash, ngoài độ dài mật khẩu còn phải kiểm tra những dữ kiện nào?

**Tiêu chí đạt:** Bạn có thể (a) tính chính xác entropy lý thuyết của bộ sinh có phân phối xác định, (b) giải thích giới hạn của ước lượng entropy đối với mật khẩu người dùng tự chọn, (c) phân tích riêng **khả năng đoán trúng** và **chi phí mỗi lần thử**, và (d) biến phân tích đó thành quyết định về trình quản lý mật khẩu, salt, Argon2id/bcrypt/scrypt/PBKDF2, chính sách đăng nhập và kế hoạch nâng cấp hash.

### Tài liệu để đọc thêm

- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): hướng dẫn lựa chọn và xử lý mật khẩu, chặn các mật khẩu phổ biến/bị lộ, cơ chế xác thực và hạn chế thử đoán.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thực hành kiểm soát luồng đăng nhập và phòng chống đoán mật khẩu trực tuyến.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn KDF, salt, pepper, chi phí và nâng cấp hash.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): tham số và cơ chế Argon2, nền tảng khi phân tích giá thành thử mật khẩu ngoại tuyến.
