# Thông tin cá nhân trong mật khẩu: tác động đến entropy và khả năng chống dò đoán

## 1. Vì sao chủ đề này quan trọng?

Một mật khẩu có thể trông dài, chứa chữ hoa, chữ thường, số và ký tự đặc biệt nhưng vẫn dễ đoán nếu được tạo từ **thông tin cá nhân**: tên, ngày sinh, số điện thoại, biệt danh, tên người thân, thú cưng, trường học, nơi làm việc hoặc những sự kiện có ý nghĩa với chủ tài khoản. Những dữ kiện ấy có thể xuất hiện trong hồ sơ công khai, bài đăng mạng xã hội, email, dữ liệu khách hàng hoặc một vụ rò rỉ trước đó.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa có thể giải mã, lựa chọn Argon2id/bcrypt/scrypt/PBKDF2, sử dụng salt, điều chỉnh chi phí và nâng cấp hash. Nhưng một KDF mạnh chỉ làm **mỗi lần thử** tốn tài nguyên hơn; nó không biến một mật khẩu có thể đoán ngay ở những lượt thử đầu tiên thành bí mật khó đoán.

Bài thuộc chương **Entropy**, tập trung vào mối quan hệ giữa thông tin cá nhân, độ bất định của mật khẩu và mô hình đe dọa khi đối thủ có thể biết một phần bối cảnh của người dùng.

Sau bài này, bạn có thể:

- Nhận diện loại thông tin cá nhân thường khiến mật khẩu bị dự đoán trước.
- Phân biệt entropy lý thuyết với độ khó đoán thực tế khi đối thủ đã có dữ liệu về chủ tài khoản.
- Phân tích rủi ro từ dữ liệu công khai, tái sử dụng mật khẩu, quy tắc biến thể và rò rỉ cơ sở dữ liệu.
- Đề xuất cách chọn mật khẩu khó đoán và cách hệ thống kiểm tra mật khẩu mà không thu thập thêm dữ liệu cá nhân không cần thiết.

## 2. Entropy không đồng nghĩa với độ dài hay số nhóm ký tự

Trong lý thuyết thông tin, entropy mô tả mức độ bất định của một biến ngẫu nhiên. Nếu mật khẩu được chọn **độc lập, ngẫu nhiên và đồng đều** từ một tập có `N` khả năng, entropy của việc chọn mật khẩu là:

\[
H = \log_2 N \quad \text{(bit)}
\]

Ví dụ, một mã gồm bốn chữ số được tạo đồng đều có `10^4` khả năng, tương đương khoảng `13,3` bit theo mô hình trên. Nếu năm từ được lấy độc lập và đồng đều từ danh sách 7.776 từ, tập khả năng có `7776^5` phần tử, tương đương khoảng `64,6` bit. **Các kết quả này chỉ đúng với giả định sinh ngẫu nhiên**; một cụm từ do con người tự chọn từ những từ quen thuộc không đương nhiên có entropy đó.

Với mật khẩu con người tự đặt, phân bố không đồng đều: một số từ, tên, năm và mẫu ký tự xuất hiện thường xuyên hơn nhiều so với các chuỗi khác. Đối thủ sẽ thử các ứng viên có xác suất cao trước. Vì vậy không thể tính đáng tin cậy entropy của mật khẩu tự chọn chỉ bằng công thức “độ dài nhân số loại ký tự” hoặc bằng cách đếm xem có bao nhiêu dấu `@`, `!`, chữ hoa.

### Entropy có điều kiện khi đối thủ biết thông tin cá nhân

Gọi `P` là mật khẩu và `A` là thông tin phụ trợ mà đối thủ biết, như tên, ngày sinh hoặc mật khẩu cũ trong một vụ rò rỉ. Có thể diễn đạt ý tưởng như sau:

\[
H(P\mid A) \leq H(P)
\]

Nghĩa là, **biết thêm thông tin không làm tăng entropy có điều kiện trung bình** của mật khẩu. Nếu mật khẩu được cấu tạo từ thông tin đó, tập ứng viên mà đối thủ cần ưu tiên có thể thu hẹp đáng kể. Tuy nhiên, entropy Shannon không trực tiếp cho biết số phép thử tối ưu để tìm ra một mật khẩu cụ thể; khi đánh giá tấn công bằng cách đoán, cần xem thêm **thứ tự thử, xác suất mật khẩu nằm trong những lượt đầu và ngân sách của đối thủ**.

Ví dụ minh họa với dữ kiện giả định:

| Mẫu tạo mật khẩu | Vì sao tưởng là mạnh? | Vì sao rủi ro? |
| --- | --- | --- |
| `Linh2001!` | Có chữ hoa, chữ thường, số và ký tự đặc biệt. | Nếu `Linh` là tên và `2001` là năm sinh, các thành phần không phải ngẫu nhiên đối với người biết chủ tài khoản. |
| `CunNho2026@` | Có nhiều ký tự và ký hiệu. | Nếu `CunNho` là tên thú cưng công khai, phần bí mật còn lại thường chỉ là một biến thể có quy luật. |
| `CongTyX#2026` | Dài hơn mật khẩu đơn giản. | Tên đơn vị và năm hiện tại có thể dễ suy ra từ hồ sơ công việc. |
| `Linh2001!!` | Thêm một dấu `!` so với ví dụ đầu. | Thêm dấu theo mẫu quen thuộc không bổ sung lượng bất định tương đương một ký tự được chọn ngẫu nhiên thực sự. |
| Chuỗi do trình quản lý mật khẩu tạo ngẫu nhiên | Có thể khó nhớ hoặc ít “ý nghĩa”. | Không gắn với dữ kiện về chủ tài khoản; độ khó đoán dựa trên bộ sinh ngẫu nhiên và kích thước không gian chọn. |

Những chuỗi trong bảng chỉ là **ví dụ giả định**, không nên dùng làm mật khẩu thật.

## 3. Những loại thông tin cá nhân dễ bị tận dụng

| Nhóm dữ kiện | Ví dụ nguồn mà đối thủ có thể biết | Rủi ro khi dùng trong mật khẩu |
| --- | --- | --- |
| **Định danh** | Tên, họ, biệt danh, email, tên người dùng. | Có sẵn trong biểu mẫu đăng nhập hoặc hồ sơ công khai; dễ ghép với số và ký hiệu. |
| **Mốc thời gian** | Ngày sinh, năm sinh, ngày cưới, ngày tốt nghiệp, năm thành lập. | Có ít mẫu biểu diễn quen thuộc; nếu mốc sự kiện bị lộ, yếu tố này không còn bất định. |
| **Quan hệ** | Tên người thân, người yêu, con cái, bạn bè, thú cưng. | Có thể xuất hiện trên ảnh, thẻ tên hoặc bài đăng; người quen có lợi thế đặc biệt. |
| **Nơi chốn và tổ chức** | Trường học, công ty, đội thể thao, địa phương. | Có thể suy ra từ email doanh nghiệp, CV, hồ sơ việc làm và lịch sử hoạt động. |
| **Thông tin liên hệ** | Số điện thoại, địa chỉ, biển số hoặc một phần mã định danh. | Có thể bị lộ qua danh bạ, giấy tờ, giao dịch hoặc các bộ dữ liệu từng rò rỉ. |
| **Sở thích và sự kiện** | Ca sĩ yêu thích, nhân vật, đội bóng, chuyến du lịch. | Đối thủ có thể dựa trên các dấu vết mà chủ tài khoản thường chia sẻ. |
| **Mật khẩu cũ và quy tắc sửa đổi** | Đổi tên dịch vụ, thay năm, tăng số đuôi, thêm `!`. | Một mật khẩu bị lộ trước đó có thể giúp suy ra các mật khẩu sau. |

Điểm quan trọng là **bối cảnh của người dùng có thể trở thành đầu vào cho mô hình đoán mật khẩu**. Một thông tin tự nó không phải bí mật (ví dụ tên công ty) vẫn có thể làm giảm độ khó đoán khi được sử dụng làm thành phần chính của mật khẩu.

Đối với người dùng tiếng Việt, việc bỏ dấu, viết hoa chữ cái đầu, đổi tên theo biệt danh, thêm năm âm lịch/dương lịch hoặc dùng dạng viết tắt vẫn là những quy tắc có thể đoán nếu xuất phát từ thông tin đã biết. Các phép biến đổi như `a` → `@`, `o` → `0`, thêm `123` hay thêm dấu `!` ở cuối là thói quen thường gặp, không nên coi chúng là nguồn ngẫu nhiên đáng tin cậy.

## 4. Mô hình đe dọa: cùng một mật khẩu, đối thủ khác nhau

Khi đánh giá mật khẩu, phải xác định **đối thủ biết gì**. Không phải ai cũng có cùng tập thông tin.

| Đối thủ | Dữ liệu sẵn có có thể có | Hệ quả trong việc đánh giá |
| --- | --- | --- |
| Người lạ, không biết tài khoản | Danh sách mật khẩu phổ biến, xu hướng đặt mật khẩu. | Ưu tiên các mẫu phổ biến nhất. |
| Người biết định danh đăng nhập | Tên tài khoản, email, tên tổ chức, thông tin hồ sơ. | Các mật khẩu chứa định danh hoặc tổ chức trở nên dễ ưu tiên hơn. |
| Người đã xem hồ sơ công khai | Ngày kỷ niệm, thú cưng, nơi làm việc, quan hệ và sở thích. | Một số biến thể “cá nhân hóa” có thể xuất hiện sớm trong thứ tự thử. |
| Người quen hoặc kẻ đã có dữ liệu bị lộ | Thông tin riêng hơn, mật khẩu cũ, cách viết quen dùng. | Khả năng suy ra quy tắc biến thể tăng lên; việc chỉ thay vài ký tự có thể không đủ. |
| Kẻ đã lấy được bảng password hash | Hash, salt, thuật toán, tham số chi phí và có thể cả email/tên. | Có thể thử ngoại tuyến mà không cần gửi yêu cầu đăng nhập; các dữ kiện đi kèm giúp ưu tiên ứng viên. |

Trong **dò đoán trực tuyến**, đối thủ bị giới hạn bởi endpoint, rate limit, khả năng phát hiện và MFA. Trong **dò đoán ngoại tuyến**, sau khi có hash, đối thủ có thể thử trên phần cứng riêng mà không tạo log đăng nhập thất bại ở hệ thống nạn nhân. Một mật khẩu dựa trên ngày sinh hay tên thú cưng vẫn có nguy cơ bị tìm ra sớm dù hash được bảo vệ bằng thuật toán tốt.

```mermaid
flowchart TD
    A["Thông tin công khai, dữ liệu bị lộ, hiểu biết cá nhân"] --> B["Dự đoán các mẫu mật khẩu có khả năng cao"]
    C["Bản hash và salt bị lộ từ cơ sở dữ liệu"] --> D["Kiểm tra ứng viên trên phần cứng của đối thủ"]
    B --> D
    D --> E{"Một ứng viên khớp?"}
    E -- "Chưa" --> B
    E -- "Có" --> F["Mật khẩu có thể đã bị tìm ra"]
    F --> G["Rủi ro chiếm tài khoản hoặc thử ở dịch vụ khác"]
```

Sơ đồ mô tả bản chất của rủi ro, không phải quy trình cần thực hành trên tài khoản thật. Salt khiến các bản hash khác nhau không thể được thử lại bằng cùng một kết quả tính sẵn, nhưng **không che giấu thông tin cá nhân** đã được dùng để tạo mật khẩu. Khi người dùng đặt mật khẩu dễ đoán, việc tăng chi phí của một phép thử chỉ tăng giá của từng lần thử, không loại bỏ xác suất đoán đúng sớm.

### Ví dụ: hai tài khoản cùng dùng Argon2id

Giả sử cả A và B đều được lưu bằng Argon2id với salt ngẫu nhiên riêng và tham số được cấu hình hợp lý:

- **A** đặt mật khẩu bằng tên mình, năm sinh và dấu `!`. Một người có đủ thông tin về A có thể nghĩ ngay đến loại mẫu này.
- **B** dùng một mật khẩu dài, duy nhất do trình quản lý mật khẩu sinh bằng bộ sinh ngẫu nhiên mật mã. Mật khẩu không gắn với các thông tin về B.

Argon2id buộc đối thủ phải trả chi phí cho từng ứng viên ở **cả hai** trường hợp. Nhưng với A, một số ứng viên có xác suất được thử sớm; với B, biết tên, năm sinh hay email không trực tiếp giúp dự đoán chuỗi ngẫu nhiên. Đây là lý do lựa chọn mật khẩu và cách lưu password hash cần được kết hợp, thay vì được xem như hai lựa chọn thay thế.

## 5. Đánh giá mức độ khó đoán mà không tự tạo cảm giác an toàn

Một bộ đánh giá mật khẩu tốt cần xét các **mẫu dự đoán được**, không chỉ kiểm tra có đủ chữ hoa/số/ký tự đặc biệt. Ví dụ, một mật khẩu gồm hai từ phổ biến, tên người dùng và năm sinh có thể qua bộ lọc ký tự đơn giản mà vẫn thuộc nhóm dễ đoán.

Trong hệ thống đăng ký/đổi mật khẩu, có thể phối hợp:

1. **Chặn mật khẩu phổ biến hoặc đã xuất hiện trong dữ liệu rò rỉ** bằng danh sách cấm được cập nhật phù hợp và cơ chế truy vấn bảo vệ quyền riêng tư nếu sử dụng dịch vụ bên ngoài.
2. **Phát hiện sự trùng lặp hiển nhiên với định danh tài khoản đã có** (ví dụ username hoặc phần email được dùng cho đăng nhập), đồng thời tránh từ chối nhầm dựa trên các đoạn ký tự quá ngắn.
3. **Dùng bộ ước lượng độ khó đoán dựa trên mẫu** như một tín hiệu hỗ trợ, không coi điểm số hoặc số bit ước tính là bảo đảm chống mọi mô hình đối thủ.
4. **Khuyến khích mật khẩu dài, duy nhất**, cho phép người dùng dán từ trình quản lý mật khẩu, và cung cấp MFA để giảm hậu quả nếu mật khẩu đã bị lộ.
5. **Không thu thập thêm ngày sinh, tên người thân, số điện thoại hay dữ liệu riêng tư** chỉ để kiểm tra xem chúng có xuất hiện trong mật khẩu hay không. Có thể thực hiện kiểm tra có giới hạn dựa trên dữ liệu tối thiểu mà dịch vụ đã có quyền sử dụng.

Một kiểm tra dựa trên chuỗi con cũng có giới hạn: mật khẩu có thể chứa thông tin cá nhân đã được viết tắt, bỏ dấu, mã hóa bằng biệt danh hay biến thể mà bộ kiểm tra không nhận ra. Ngược lại, một chuỗi ngẫu nhiên có thể vô tình chứa vài ký tự trùng với tên người dùng. Vì thế, không nên xây dựng một hệ thống ép buộc hoặc chấm điểm dựa trên quá nhiều giả định về đời tư của người dùng.

### Tại sao không nên chỉ tăng yêu cầu “độ phức tạp”?

Hãy so sánh hai cách tạo mật khẩu:

- Người dùng nghĩ ra tên thú cưng, thêm năm và dấu đặc biệt để thỏa chính sách.
- Trình quản lý mật khẩu chọn ngẫu nhiên một chuỗi đủ dài, riêng cho dịch vụ.

Cách thứ nhất có thể thỏa điều kiện có chữ/số/ký hiệu nhưng vẫn phụ thuộc thông tin công khai. Cách thứ hai làm cho việc biết chủ tài khoản là ai **ít giúp dự đoán chuỗi**. Chính sách hợp lý cần coi trọng tính khó đoán, độ dài, tính duy nhất và trải nghiệm nhập mật khẩu hơn là những quy tắc biến đổi dễ bắt chước.

## 6. Chọn mật khẩu không phụ thuộc thông tin cá nhân

### Mật khẩu ngẫu nhiên bằng trình quản lý mật khẩu

Với tài khoản thông thường, trình quản lý mật khẩu có thể tạo và lưu một mật khẩu **ngẫu nhiên, dài, khác nhau cho mỗi dịch vụ**. Người dùng không cần tự gắn một dữ kiện dễ nhớ vào mật khẩu.

Ví dụ Python chỉ để minh họa cách sinh chuỗi ngẫu nhiên bằng thư viện chuẩn:

```python
import secrets

# Sinh 24 byte từ CSPRNG và mã hóa thành chuỗi URL-safe.
# Độ bất định của nguồn ngẫu nhiên là 24 * 8 = 192 bit
# nếu CSPRNG hoạt động đúng.
generated_password = secrets.token_urlsafe(24)

# Lưu trong trình quản lý mật khẩu qua cơ chế an toàn.
# Không đưa generated_password vào log, analytics hoặc URL.
```

Độ khó đoán trong ví dụ dựa trên **24 byte ngẫu nhiên** chứ không dựa trên việc chuỗi cuối cùng có bao nhiêu dấu hoặc chữ hoa. Chương trình thực tế cũng cần kiểm tra giới hạn độ dài của hệ thống đích và xử lý bí mật an toàn trong bộ nhớ, giao diện và kênh truyền.

### Passphrase với các từ được chọn ngẫu nhiên

Nếu người dùng cần **ghi nhớ** mật khẩu chính của trình quản lý, có thể cân nhắc một passphrase gồm nhiều từ được **chọn ngẫu nhiên và độc lập** từ danh sách đủ lớn. Tự chọn tên người thân, tên nơi chốn và một câu thơ yêu thích rồi nối lại không tương đương việc bốc ngẫu nhiên từ danh sách.

Ví dụ minh họa: chọn đều năm từ từ danh sách 7.776 từ tạo `7776^5` khả năng, khoảng `64,6` bit theo mô hình lựa chọn ngẫu nhiên. Con số sẽ khác nếu số từ, danh sách hoặc phương pháp chọn thay đổi; nó không áp dụng cho cụm từ tự nghĩ ra. Với passphrase, ưu tiên độ dài và cách sinh khó đoán; sử dụng một phương pháp tạo được kiểm chứng và tránh lấy câu nổi tiếng, lời bài hát hoặc cụm liên quan tới hồ sơ cá nhân.

### Những thói quen không nên dùng

- Dùng ngày sinh, tên người thân, tên công ty hoặc số điện thoại làm thành phần chính.
- Dùng cùng một mật khẩu cho nhiều dịch vụ hoặc chỉ thay đuôi theo tên dịch vụ/năm.
- Dùng chuỗi liên tiếp trên bàn phím, mẫu lặp, thay thế ký tự dễ đoán để “đủ phức tạp”.
- Dùng câu trả lời cho câu hỏi bảo mật dựa trên thông tin cá nhân như một lớp xác thực đáng tin cậy.
- Dán hoặc gửi mật khẩu để nhờ người khác, chatbot hay công cụ trực tuyến chấm entropy.

Nếu một mật khẩu dựa trên thông tin cá nhân đã được dùng ở nhiều nơi, việc sửa một vài ký tự thường không đủ. Nên tạo **mật khẩu mới, ngẫu nhiên, duy nhất** cho từng dịch vụ và thay đổi những mật khẩu đã lộ hoặc có căn cứ nghi ngờ bị lộ.

## 7. Liên hệ với salt, KDF và vòng đời mật khẩu

Các lớp bảo vệ giải quyết các vấn đề khác nhau:

| Kiểm soát | Nguy cơ chính được giảm | Giới hạn |
| --- | --- | --- |
| Mật khẩu ngẫu nhiên, duy nhất | Khó suy ra từ dữ kiện cá nhân; hạn chế tái sử dụng khi dịch vụ khác bị lộ. | Cần cách lưu và khôi phục an toàn, thường qua trình quản lý mật khẩu. |
| Salt ngẫu nhiên riêng cho mỗi hash | Ngăn các hash giống nhau cho cùng mật khẩu và cản việc dùng chung bảng kết quả tính sẵn. | Không ngăn đoán mật khẩu dễ đoán của một tài khoản cụ thể. |
| Argon2id, scrypt, bcrypt, PBKDF2 với tham số thích hợp | Tăng chi phí của **mỗi** phép thử ngoại tuyến. | Không bảo đảm mật khẩu dễ đoán không bị tìm ra; tăng chi phí cũng tiêu tốn tài nguyên máy chủ. |
| Pepper được giữ ngoài cơ sở dữ liệu | Có thể thêm rào cản nếu bản hash bị lộ nhưng pepper vẫn được bảo vệ. | Quản lý khóa và xoay vòng phức tạp; không thay thế KDF hay salt. |
| Rate limit, phát hiện bất thường | Hạn chế dò đoán trực tuyến qua endpoint đăng nhập. | Không áp dụng trực tiếp cho các phép thử ngoại tuyến trên bản hash bị đánh cắp. |
| MFA và phiên an toàn | Giảm khả năng chiếm tài khoản chỉ bằng mật khẩu bị lộ. | Không ngăn bản thân mật khẩu bị đoán; còn phụ thuộc phương thức MFA và quy trình khôi phục. |

Đối với hệ thống lưu password hash, một quy trình phù hợp là:

```mermaid
flowchart TD
    A["Đăng ký / đổi mật khẩu"] --> B["Kiểm tra mật khẩu yếu, đã lộ và mẫu quá dễ đoán"]
    B --> C["Password KDF có salt ngẫu nhiên, chi phí được hiệu chỉnh"]
    C --> D["Lưu định dạng hash gồm thuật toán, tham số, salt"]
    D --> E["Đăng nhập: verify với mật khẩu người dùng nhập"]
    E --> F{"Verify đúng và chính sách cho phép?"}
    F -- "Không" --> G["Lỗi chung, ghi nhận bảo mật, giới hạn thử"]
    F -- "Có" --> H["Kiểm tra cần nâng cấp hash"]
    H --> I["Cập nhật hash có điều kiện nếu cần"]
    I --> J["MFA / kiểm tra rủi ro trước khi cấp phiên"]
```

Khi cấu hình KDF thay đổi, hệ thống có thể xác minh hash cũ rồi **rehash sau khi người dùng nhập đúng mật khẩu**; không thể lấy trực tiếp mật khẩu gốc từ hash cũ để chuyển đổi. Nếu nghi ngờ mật khẩu của tài khoản đã bị lộ, chỉ tăng cost hoặc thay salt cho cùng mật khẩu không loại bỏ việc mật khẩu ấy có thể bị kẻ tấn công biết: cần quy trình đặt lại mật khẩu và đánh giá phiên hoạt động.

Để tránh lộ thông tin cá nhân không cần thiết, chính sách mật khẩu chỉ nên xử lý những dữ liệu tối thiểu, dùng thông báo hướng dẫn mang tính tổng quát và **không ghi mật khẩu/giá trị kiểm tra mật khẩu vào log**. Không đưa mật khẩu rõ tới dịch vụ bên ngoài nếu không có thiết kế bảo vệ quyền riêng tư được đánh giá.

## 8. Thực hành đánh giá tình huống

**Tình huống 1 — Mật khẩu đạt “đủ loại ký tự”.** Người dùng giả định tên Linh, sinh năm 2001 và đặt `Linh2001!@#`. Bộ kiểm tra chỉ đếm nhóm ký tự cho điểm rất cao.

**Phân tích:** nhiều thành phần có thể suy từ thông tin cá nhân và dấu kết thúc theo mẫu quen thuộc. Cần ưu tiên mật khẩu ngẫu nhiên hoặc passphrase được sinh ngẫu nhiên, đồng thời xem lại bộ đánh giá dựa trên mẫu.

**Tình huống 2 — Công ty bị lộ cơ sở dữ liệu.** Các hash dùng Argon2id và salt riêng, nhưng nhiều người dùng đặt mật khẩu gồm tên công ty và năm hiện tại.

**Phân tích:** hệ thống đã tăng chi phí thử đoán nhờ KDF, nhưng các mẫu dễ dự đoán vẫn có thể nằm sớm trong tập ứng viên. Cần ứng phó rò rỉ theo mức độ rủi ro, yêu cầu đặt lại mật khẩu khi cần, kiểm soát đăng nhập bất thường và hỗ trợ MFA. Việc “băm lại cùng mật khẩu” không đủ khi mật khẩu có thể đã bị đoán.

**Tình huống 3 — Kiểm tra thông tin cá nhân quá mức.** Ứng dụng yêu cầu người dùng cung cấp ngày sinh, tên người thân và tên thú cưng chỉ để từ chối mật khẩu chứa các dữ kiện ấy.

**Phân tích:** cơ chế này làm phát sinh dữ liệu cá nhân mới và tăng rủi ro bảo mật/quyền riêng tư. Nên dùng danh sách mật khẩu yếu/đã lộ, bộ đánh giá mẫu phù hợp và dữ liệu định danh tối thiểu vốn đã có, thay vì thu thập thêm dữ liệu riêng tư.

**Tình huống 4 — Chỉ thay số đuôi mỗi năm.** Một mật khẩu bị lộ từ dịch vụ cũ, còn mật khẩu hiện tại chỉ đổi tên ứng dụng và số năm.

**Phân tích:** đối thủ có thể biết quy tắc cá nhân từ mật khẩu cũ. Phương án an toàn là đặt một mật khẩu mới, ngẫu nhiên và riêng cho dịch vụ; đổi những nơi đã tái sử dụng, kiểm tra khả năng chiếm phiên và bật MFA nếu có.

### Checklist thiết kế và hướng dẫn người dùng

- [ ] Không đánh đồng độ dài/số loại ký tự với entropy thực tế của mật khẩu tự chọn.
- [ ] Giải thích vì sao tên, ngày sinh, thú cưng, trường học và dữ liệu công khai làm tăng khả năng bị dự đoán.
- [ ] Khuyến khích trình quản lý mật khẩu, mật khẩu dài, ngẫu nhiên và riêng cho từng tài khoản.
- [ ] Kiểm tra mật khẩu yếu hoặc đã lộ; không dùng dữ liệu cá nhân nhạy cảm mới thu thập chỉ để chấm mật khẩu.
- [ ] Dùng KDF chuyên dụng với salt riêng và chi phí hợp lý; có kế hoạch nâng cấp hash.
- [ ] Bảo vệ đăng nhập trực tuyến bằng rate limit, MFA, giám sát và quản lý phiên.
- [ ] Không lưu, gửi, phân tích hoặc log mật khẩu rõ ngoài phạm vi xác thực cần thiết.
- [ ] Chuẩn bị quy trình thay mật khẩu và thu hồi phiên nếu xảy ra lộ dữ liệu xác thực.

## 9. Tổng kết

Thông tin cá nhân làm cho mật khẩu **dễ được ưu tiên trong các lượt thử đoán** khi đối thủ đã biết chủ tài khoản là ai. Entropy lý thuyết của một chuỗi chọn ngẫu nhiên khác với khả năng chống đoán của một chuỗi do con người tạo theo thói quen; việc thay ký tự, thêm năm hay dấu đặc biệt không tự động bổ sung mức bất định tương ứng. Cách phòng vệ tốt là sinh mật khẩu ngẫu nhiên, dài và duy nhất, kết hợp lưu bằng KDF dành cho mật khẩu có salt và tham số phù hợp, đồng thời bảo vệ luồng đăng nhập và quyền riêng tư của người dùng.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — hướng dẫn về chính sách mật khẩu, kiểm tra mật khẩu yếu và an toàn đăng nhập.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, pepper, password KDF và nâng cấp hash.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — lựa chọn và bảo vệ bí mật xác thực.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing](https://www.rfc-editor.org/rfc/rfc9106) — cơ sở kỹ thuật của Argon2.
