# Mật khẩu duy nhất

**Mật khẩu duy nhất** là mật khẩu được dùng **riêng cho một tài khoản**, không tái sử dụng ở tài khoản hay dịch vụ khác. Cùng một nguyên tắc áp dụng cho **passphrase** (cụm từ làm mật khẩu): một passphrase dài và khó đoán vẫn không nên dùng chung cho email, mạng xã hội, hệ thống công việc hoặc ngân hàng.

Trong chương **Mật khẩu và passphrase** thuộc module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, tính duy nhất là một phần quan trọng của bảo vệ thông tin xác thực. Password hashing an toàn (ví dụ Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và chi phí phù hợp) giúp giảm thiệt hại khi cơ sở dữ liệu hash bị lộ. Nhưng nếu **mật khẩu gốc đã bị đánh cắp hoặc tìm ra ở một nơi**, kẻ tấn công có thể đem chính chuỗi đó thử ở các dịch vụ khác. Khi đó, việc dịch vụ thứ hai lưu hash đúng cách không ngăn được đăng nhập bằng mật khẩu đúng.

Mục tiêu của bài là hiểu vì sao mỗi tài khoản cần một mật khẩu riêng, cách thực hiện thói quen này mà không phải ghi nhớ hàng chục chuỗi phức tạp, và cách ứng dụng hỗ trợ người dùng trong toàn bộ vòng đời mật khẩu.

## 1. Thế nào là “duy nhất”?

Nguyên tắc thực tế: **một tài khoản — một bí mật xác thực riêng**.

| Cách sử dụng | Có đáp ứng tính duy nhất? | Lý do |
| --- | --- | --- |
| Mỗi tài khoản có mật khẩu ngẫu nhiên khác nhau do password manager sinh | **Có** | Lộ mật khẩu ở tài khoản A không trực tiếp tiết lộ mật khẩu của B |
| Dùng một passphrase dài giống hệt cho email cá nhân và email công việc | **Không** | Bất kỳ bên nào bị lộ cũng có thể ảnh hưởng bên còn lại |
| Dùng `CamXanh2026!` ở A và `CamXanh2027!` ở B | **Không đủ an toàn** | Dù khác ký tự, hai chuỗi có quan hệ dễ đoán |
| Dùng cùng mật khẩu cho hai tài khoản trong cùng một ứng dụng | **Không** | Chiếm một bí mật có thể mở đường tới tài khoản còn lại |
| Dùng một mật khẩu mạnh, riêng biệt cho tài khoản chính và nhiều mật khẩu yếu cho tài khoản phụ | **Chưa tốt** | Tài khoản phụ có thể chứa dữ liệu nhạy cảm, thông tin định danh hoặc chức năng khôi phục |

Tính duy nhất nên được xét **theo từng tài khoản**, không chỉ theo tên website. Nếu một người có tài khoản thường và tài khoản quản trị trên cùng hệ thống, hai tài khoản nên có thông tin xác thực độc lập. Ngược lại, khi nhiều website dùng **một nhà cung cấp đăng nhập tập trung** (SSO) và thực sự không tạo mật khẩu riêng tại từng website, mật khẩu cần bảo vệ là mật khẩu của **tài khoản định danh trung tâm**, cùng các yếu tố xác thực bổ sung của nó.

**Không bắt buộc các mật khẩu phải khác nhau ở mọi ký tự.** Mục tiêu là chúng được **sinh độc lập và không thể suy ra từ nhau**. Trong thực hành, một trình quản lý mật khẩu sinh mật khẩu ngẫu nhiên mới cho từng tài khoản là cách dễ thực hiện nhất. Đổi mỗi mật khẩu bằng cách chỉ sửa số cuối không đạt mục tiêu này.

## 2. Vì sao tái sử dụng mật khẩu tạo hiệu ứng dây chuyền?

Giả sử người dùng dùng cùng một mật khẩu cho diễn đàn A, hộp thư B và công cụ công việc C. Diễn đàn A gặp sự cố và mật khẩu của một số người dùng bị lộ dưới dạng plaintext, bị ghi log hoặc bị tìm ra từ các hash yếu. Kẻ tấn công có thể lấy cặp định danh/mật khẩu đó rồi thử đăng nhập vào B và C.

```mermaid
flowchart TD
    A["Diễn đàn A bị lộ mật khẩu"] --> B["Kẻ tấn công thu được mật khẩu gốc"]
    B --> C["Thử cặp email / mật khẩu ở dịch vụ B, C"]
    C --> D{"Có dùng lại cùng mật khẩu?"}
    D -->|Có| E["Có thể chiếm thêm tài khoản nếu thiếu kiểm soát bổ sung"]
    D -->|Không| F["Mật khẩu lộ từ A không đăng nhập được trực tiếp"]
    E --> G["Email bị chiếm có thể dùng để đặt lại mật khẩu nơi khác"]
```

Hành vi tự động thử những cặp thông tin đăng nhập đã lộ ở nhiều ứng dụng được gọi là **credential stuffing**. Nó khác với:

- **Brute force trực tuyến:** thử nhiều mật khẩu ứng viên với endpoint đăng nhập, không nhất thiết dùng cặp tài khoản/mật khẩu bị lộ.
- **Dò đoán ngoại tuyến:** lấy bản ghi hash và salt bị đánh cắp, tính các mật khẩu ứng viên trên máy của đối tượng tấn công mà không cần tương tác với endpoint đăng nhập.
- **Phishing:** lừa người dùng tự nhập mật khẩu vào trang giả hoặc luồng không tin cậy.

Tính duy nhất làm giảm tác dụng của credential stuffing: một mật khẩu tìm được từ A sẽ không phải mật khẩu đúng của B. Tuy vậy, **không có mật khẩu nào bất khả xâm phạm**: từng tài khoản vẫn cần mật khẩu đủ khó đoán, phương thức lưu trữ an toàn và bảo vệ đăng nhập.

### Hộp thư và tài khoản định danh là điểm đặc biệt quan trọng

Nếu kẻ tấn công đăng nhập được hộp thư, họ có thể nhận thư khôi phục tài khoản từ nhiều dịch vụ khác. Bởi vậy, việc dùng mật khẩu riêng cho **email chính, tài khoản định danh/SSO, password manager và các tài khoản có quyền cao** là ưu tiên đặc biệt. Những tài khoản này nên bật MFA phù hợp; nếu có thể, ưu tiên phương thức chống phishing như passkey/WebAuthn.

Đừng coi tài khoản “ít quan trọng” là nơi có thể tái sử dụng mật khẩu. Diễn đàn nhỏ hoặc ứng dụng thử nghiệm có thể là nguồn lộ thông tin xác thực được dùng để tấn công tài khoản quan trọng hơn.

## 3. Mật khẩu mạnh và mật khẩu duy nhất giải quyết hai vấn đề khác nhau

Một mật khẩu có thể **mạnh nhưng không duy nhất**, hoặc **duy nhất nhưng yếu**:

| Tình huống | Khó đoán? | Dùng riêng? | Rủi ro chính |
| --- | --- | --- | --- |
| Chuỗi ngẫu nhiên dài nhưng dùng chung cho năm tài khoản | Thường cao | Không | Một nơi làm lộ plaintext có thể ảnh hưởng cả năm nơi |
| `Welcome2026!` chỉ dùng cho một tài khoản | Thấp | Có | Bị đoán nhanh qua danh sách ứng viên phổ biến |
| Chuỗi ngẫu nhiên dài, độc lập cho mỗi tài khoản | Thường cao | Có | Vẫn có rủi ro phishing, mã độc, lộ phiên hoặc sai sót triển khai |
| Passphrase nhiều từ tự nghĩ theo một câu nổi tiếng, dùng duy nhất | Có thể thấp | Có | Kẻ tấn công có thể thử mẫu câu phổ biến |

**Độ dài và entropy** của mật khẩu được đánh giá theo **cách tạo**. Nếu bộ sinh lấy `L` lựa chọn độc lập, đồng đều từ tập có `N` phần tử bằng CSPRNG, entropy lý thuyết là:

\[
H = L\log_2(N)\quad\text{bit}.
\]

Chẳng hạn, 20 ký tự ngẫu nhiên từ 62 chữ cái và chữ số có khoảng **119 bit** theo giả định trên. Con số này không áp dụng cho 20 ký tự được tạo theo mẫu tên + ngày sinh + dấu câu. Một passphrase gồm các từ được **chọn ngẫu nhiên độc lập** từ danh sách đủ lớn cũng có thể mạnh; cụm từ quen thuộc, lời bài hát hoặc câu trích dẫn không tương đương.

**Tính duy nhất không được suy ra từ entropy.** Hai tài khoản có cùng chuỗi 20 ký tự ngẫu nhiên vẫn là **tái sử dụng mật khẩu**. Cả hai tiêu chí đều cần thiết:

1. **Khó đoán:** đối thủ không dễ tìm đúng chuỗi bằng từ điển, quy luật hay dò đoán ngoại tuyến.
2. **Duy nhất:** mật khẩu bị lộ ở một tài khoản không phải mật khẩu của tài khoản khác.

## 4. Hash khác nhau không có nghĩa là mật khẩu khác nhau

Hệ thống lưu trữ an toàn thường có bước:

```text
Mật khẩu gốc + salt ngẫu nhiên riêng + tham số KDF
                  |
                  v
          Argon2id / scrypt /
          bcrypt / PBKDF2
                  |
                  v
    Bản ghi {algorithm, params, salt, hash}
```

Với salt ngẫu nhiên riêng, hai tài khoản dùng **cùng một mật khẩu gốc** thường cho ra **hash khác nhau**. Đây là tính chất mong muốn: salt làm giảm lợi ích của bảng tra hash tính trước và của việc tính chung ứng viên cho nhiều tài khoản. Nhưng nó **không tự giải quyết vấn đề tái sử dụng mật khẩu**.

Giả sử hai dịch vụ đều dùng Argon2id với salt riêng. Khi kẻ tấn công tìm được mật khẩu gốc ở dịch vụ A, họ không cần biết salt hay hash của B: họ có thể gửi mật khẩu đó vào form đăng nhập B như một người dùng bình thường. Nếu định danh khớp và tài khoản B không có lớp bảo vệ bổ sung, mật khẩu đó có thể đủ để đăng nhập.

Vì vậy:

- **Password hashing** bảo vệ bí mật ở trạng thái lưu trữ, làm chậm việc dò đoán hash bị lấy cắp.
- **Salt** giúp cô lập phép tính hash giữa các bản ghi; salt không bí mật và **không cộng thêm entropy** cho mật khẩu gốc.
- **Tham số chi phí** của Argon2id, scrypt, bcrypt hoặc PBKDF2 quyết định tài nguyên cần cho mỗi lần đoán, nhưng không ngăn việc dùng mật khẩu đã biết để đăng nhập.
- **Mật khẩu duy nhất** giúp cô lập hậu quả khi **plaintext của một mật khẩu đã bị lộ**.
- **MFA, passkey và kiểm soát truy cập** giảm thêm khả năng chiếm tài khoản ngay cả khi mật khẩu bị lộ.

Không nên tìm cách so sánh hash của hai dịch vụ để “chứng minh” người dùng không tái sử dụng: salt/thuật toán/tham số khác nhau khiến hash không thể so sánh trực tiếp theo nghĩa đó, và dịch vụ không có quyền hoặc nhu cầu thu thập mật khẩu của người dùng ở nơi khác. Chính sách tạo và quản lý mật khẩu tại phía người dùng mới là yếu tố quyết định tính duy nhất giữa các dịch vụ.

## 5. Tạo mật khẩu duy nhất ở quy mô nhiều tài khoản

Việc ghi nhớ hàng chục mật khẩu ngẫu nhiên độc lập là khó. **Password manager** giải quyết vấn đề bằng cách tạo, lưu và điền mật khẩu riêng cho từng tài khoản. Người dùng chỉ cần bảo vệ quyền truy cập vào kho mật khẩu theo thiết kế của công cụ.

Quy trình đăng ký hoặc đổi mật khẩu được khuyến nghị:

1. Mở đúng website/ứng dụng; xác minh miền và nguồn gốc màn hình đăng nhập, tránh liên kết giả mạo.
2. Yêu cầu password manager **tạo một mật khẩu mới**, không tái dùng mục có sẵn; ưu tiên chuỗi dài do CSPRNG sinh hoặc passphrase ngẫu nhiên khi cần tự gõ.
3. Lưu mật khẩu vào mục **đúng dịch vụ, đúng tài khoản**. Với cùng một dịch vụ có hai tài khoản, tạo hai mục riêng.
4. Đăng ký hoặc đổi mật khẩu trên kết nối HTTPS, không gửi mật khẩu qua tin nhắn, email hoặc hệ thống ticket.
5. Bật MFA hoặc passkey khi được hỗ trợ và lưu thông tin khôi phục một cách an toàn.
6. Đảm bảo phương thức sao lưu/khôi phục password manager phù hợp để không bị mất quyền truy cập khi đổi thiết bị.

### Mật khẩu chính của password manager

Mật khẩu chính (*master password*) là bí mật có phạm vi ảnh hưởng rộng vì nó bảo vệ kho chứa các thông tin xác thực khác. Mật khẩu này phải **duy nhất, khó đoán và không dùng ở bất kỳ tài khoản nào khác**. Nếu công cụ hỗ trợ, sử dụng MFA và cơ chế bảo vệ thiết bị/kho mật khẩu đi kèm. Có thể chọn passphrase sinh ngẫu nhiên đủ mạnh để thuận tiện ghi nhớ; cần bảo vệ quy trình khôi phục và khóa dự phòng theo hướng dẫn của nhà cung cấp.

Password manager không làm mất hoàn toàn rủi ro: mã độc trên thiết bị, trang phishing hay việc chiếm quyền kho vẫn có thể làm lộ thông tin. Nhưng dùng mật khẩu ngẫu nhiên riêng từng tài khoản thường tốt hơn nhiều so với tự chọn một mẫu chung rồi biến đổi nhẹ.

### Passphrase cũng phải duy nhất

Với tài khoản cần nhập thủ công, một passphrase gồm nhiều từ **được bốc ngẫu nhiên độc lập** có thể dễ dùng hơn chuỗi ký tự khó đọc. Ví dụ cấu trúc:

```text
<từ ngẫu nhiên 1>-<từ ngẫu nhiên 2>-...-<từ ngẫu nhiên K>
```

Độ mạnh phụ thuộc kích thước danh sách từ, cách chọn và số từ; **dấu nối cố định không tự tăng entropy**. Không dùng lại passphrase trên nhiều dịch vụ, và không lấy cùng một passphrase rồi chỉ thêm tên dịch vụ ở cuối vì quy luật có thể bị khai thác khi một biến thể bị lộ.

### Ví dụ sinh mật khẩu riêng bằng Python

```python
import secrets
import string

ALPHABET = string.ascii_letters + string.digits

def new_password(length: int = 20) -> str:
    if length < 1:
        raise ValueError("length must be positive")
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

# Mỗi lần tạo tài khoản, gọi new_password() để sinh mật khẩu mới.
# Chuyển an toàn vào password manager; không ghi log hoặc lưu bản plaintext.
```

`secrets.choice` dùng nguồn ngẫu nhiên phù hợp cho mục đích bảo mật. Ví dụ minh họa cách sinh chuỗi riêng, không phải yêu cầu tất cả dịch vụ phải chỉ cho phép chữ và số. Ứng dụng nên hỗ trợ cả mật khẩu dài và ký tự đặc biệt; tránh những quy tắc khiến người dùng phải tái sử dụng hoặc dùng mẫu dễ đoán.

## 6. Ứng dụng có thể làm gì để hỗ trợ tính duy nhất?

Một website **không thể bảo đảm** mật khẩu của người dùng chưa từng được dùng ở dịch vụ khác nếu không có thông tin ở phía dịch vụ đó; và việc tìm cách thu thập mật khẩu từ nơi khác là không phù hợp. Tuy nhiên, ứng dụng có nhiều biện pháp hỗ trợ người dùng và hạn chế credential stuffing:

| Giai đoạn | Thiết kế nên có | Lợi ích |
| --- | --- | --- |
| **Đăng ký/đổi mật khẩu** | Cho phép mật khẩu dài (chẳng hạn hỗ trợ ít nhất 64 ký tự), passphrase, dán/autofill và password manager | Người dùng dễ chọn mật khẩu ngẫu nhiên riêng |
| **Kiểm tra mật khẩu** | Từ chối mật khẩu quá phổ biến hoặc đã lộ theo cách bảo vệ riêng tư | Giảm nguy cơ dùng bí mật dễ đoán hoặc đã được biết đến |
| **Lưu trữ** | Hash bằng KDF chuyên dụng, salt riêng, tham số được đo và cập nhật; không lưu plaintext | Giảm thiệt hại nếu database hash bị lấy cắp |
| **Đăng nhập** | Giới hạn tốc độ, kiểm soát lạm dụng đa tín hiệu, phát hiện dấu hiệu credential stuffing | Giảm số lượt thử trái phép qua endpoint |
| **Xác thực bổ sung** | Hỗ trợ MFA, ưu tiên xác thực chống phishing như passkey/WebAuthn khi phù hợp | Hạn chế chiếm quyền từ mật khẩu bị lộ |
| **Khôi phục/đổi mật khẩu** | Token một lần, thời hạn ngắn, xác minh danh tính phù hợp, thông báo và thu hồi phiên khi cần | Ngăn kênh khôi phục trở thành điểm yếu |

Kiểm tra mật khẩu đã bị lộ nên dùng giải pháp hỗ trợ **bảo vệ dữ liệu mật khẩu**, chẳng hạn so sánh cục bộ với tập dữ liệu tin cậy hoặc phương thức truy vấn không tiết lộ toàn bộ mật khẩu gốc cho dịch vụ bên thứ ba. Không gửi nguyên mật khẩu tới API kiểm tra thiếu bảo đảm bảo mật; không ghi mật khẩu vào log, analytics hay phần mô tả lỗi.

Để lưu hash, các thuật toán có đánh đổi riêng:

- **Argon2id:** thường là lựa chọn tốt cho hệ thống mới; cần cấu hình bộ nhớ, lượt tính và song song dựa trên tài nguyên thực tế.
- **scrypt:** cũng có chi phí bộ nhớ; cần hiệu chỉnh tham số phù hợp tải hệ thống.
- **bcrypt:** phổ biến trong hệ thống cũ; một số triển khai chỉ xem xét **72 byte đầu** của mật khẩu nên phải tránh cắt ngầm hoặc xử lý đầu vào không nhất quán.
- **PBKDF2:** phù hợp một số yêu cầu tương thích/tuân thủ nhưng chủ yếu tăng chi phí CPU; số vòng lặp cần được hiệu chỉnh và nâng cấp.

Không dùng SHA-256 hoặc SHA-512 đơn lẻ như password KDF. Dù dùng thuật toán mạnh, hệ thống vẫn phải đánh giá giới hạn tài nguyên, bảo vệ endpoint trước lạm dụng và thiết kế **rehash** khi người dùng đăng nhập hợp lệ để nâng cấp tham số theo thời gian.

## 7. Khi phát hiện mật khẩu đã bị tái sử dụng hoặc bị lộ

Nếu có dấu hiệu một mật khẩu bị lộ qua rò rỉ dữ liệu, phishing hoặc phần mềm độc hại, mức ưu tiên không chỉ nằm ở tài khoản bị lộ mà ở **mọi tài khoản đang dùng cùng mật khẩu hay biến thể suy đoán được**.

Quy trình ứng phó hợp lý:

1. **Xác định tài khoản liên quan:** rà soát nơi đã dùng chung chính mật khẩu đó hoặc các biến thể đơn giản. Password manager có thể giúp phát hiện những mục bị trùng.
2. **Bảo vệ tài khoản có ảnh hưởng lớn trước:** hộp thư khôi phục, tài khoản định danh/SSO, tài khoản công việc, tài chính và kho mật khẩu.
3. **Đổi từng tài khoản sang mật khẩu mới, độc lập:** đừng chỉ sửa một vài ký tự trong mật khẩu cũ; mỗi nơi cần một bí mật mới.
4. **Thu hồi các phiên và token nếu phù hợp:** việc đổi mật khẩu không luôn tự vô hiệu hóa mọi phiên đã được cấp. Kiểm tra thiết bị và phiên đã đăng nhập.
5. **Bật hoặc củng cố MFA/passkey, rà soát phương thức khôi phục:** kiểm tra email/điện thoại khôi phục, thiết bị tin cậy và các thay đổi bất thường.
6. **Điều tra nguyên nhân và giám sát:** nếu bị phishing hoặc mã độc, đổi mật khẩu từ thiết bị đáng tin cậy và xử lý nguyên nhân trước khi tiếp tục sử dụng.

**Đổi mật khẩu không đảo ngược việc hash từng bị đánh cắp.** Nếu một bản sao database cũ còn nằm trong tay đối thủ, họ vẫn có thể thử tìm mật khẩu từ hash cũ. Điều quan trọng là **không dùng lại mật khẩu đó ở bất cứ đâu**. Sau thay đổi, hệ thống nên cập nhật hash bằng KDF/salt thích hợp, xử lý phiên theo chính sách, đồng thời giữ cơ chế kiểm tra sự cố.

Không cần ép người dùng đổi mật khẩu theo lịch cố định chỉ để tăng tính duy nhất khi không có dấu hiệu rủi ro hoặc yêu cầu áp dụng đặc biệt. Việc đổi liên tục bằng mẫu tăng số hoặc thay năm có thể làm bảo mật kém đi. Nên đặt lại khi có bằng chứng hoặc nghi ngờ lộ lọt, khi thay đổi quyền truy cập, hoặc khi chính sách cụ thể yêu cầu.

## 8. Bài tập tình huống: ba tài khoản, một mật khẩu

**Bối cảnh:** một nhân viên có tài khoản diễn đàn cá nhân, email cá nhân và ứng dụng quản trị nội bộ. Cả ba đều dùng mật khẩu `GreenRiver2026!`. Diễn đàn lưu hash bcrypt, email lưu Argon2id và ứng dụng nội bộ dùng một cơ chế password KDF có salt riêng. Một bản dump dữ liệu diễn đàn bị đánh cắp; kẻ tấn công tìm được mật khẩu gốc của người này từ hash.

**Hãy dự đoán điều gì xảy ra:**

1. Khác thuật toán hash có bảo vệ email và ứng dụng nội bộ khỏi mật khẩu gốc vừa bị lộ không?
2. Salt riêng cho từng tài khoản có làm việc thử trực tiếp mật khẩu ở hai dịch vụ còn lại thất bại không?
3. Nếu email có MFA nhưng ứng dụng nội bộ không có, tác động có thể khác nhau thế nào?
4. Sau khi biết sự cố, chỉ đổi mật khẩu diễn đàn là đủ hay chưa?

**Phân tích:**

- Khác biệt giữa bcrypt, Argon2id và các KDF khác chỉ ảnh hưởng tới việc **tính/kiểm tra hash**, không khiến mật khẩu gốc vừa lộ trở nên sai ở dịch vụ khác.
- Salt riêng giúp chống tra cứu hash được tính sẵn và cô lập công sức dò đoán trên từng bản ghi; nó không thay đổi bí mật mà người dùng nhập.
- MFA có thể ngăn một số đăng nhập trái phép ngay cả khi mật khẩu đúng bị lộ; mức bảo vệ phụ thuộc loại MFA và cách triển khai. Passkey/WebAuthn có khả năng chống phishing tốt hơn mật khẩu với nhiều cơ chế MFA thông thường.
- Cần thay **từng tài khoản** bằng bí mật mới, độc lập; xem xét thu hồi phiên và rà soát các tài khoản khác có cùng mật khẩu/biến thể. Bảo vệ email và tài khoản quản trị là ưu tiên cao.

**Thiết kế cải thiện:** sử dụng password manager để sinh ba mật khẩu độc lập, hỗ trợ MFA/passkey, bổ sung kiểm soát credential stuffing và đảm bảo mọi dịch vụ lưu mật khẩu bằng password KDF được hiệu chỉnh. Việc một dịch vụ dùng hash tốt không bù được rủi ro tái sử dụng giữa các dịch vụ.

## 9. Những ngộ nhận thường gặp

**“Tôi dùng mật khẩu rất dài, tái sử dụng không sao.”** Mật khẩu dài có thể chống đoán tốt, nhưng khi plaintext đã lộ ở một nơi, độ dài không còn giúp dịch vụ khác phân biệt người thật với kẻ đang nhập đúng mật khẩu.

**“Tôi đổi năm, ký tự cuối hoặc thêm tên website là đã dùng mật khẩu khác.”** Những biến thể có quy luật thường có thể được dự đoán từ một mật khẩu đã lộ; nên tạo chuỗi mới độc lập.

**“Hai dịch vụ lưu hash khác nhau nên dù dùng chung mật khẩu vẫn an toàn.”** Hash thường khác do salt và thuật toán, nhưng dịch vụ xác minh từ chính mật khẩu gốc được gửi khi đăng nhập. Biết chuỗi gốc có thể đủ để đăng nhập.

**“Tài khoản ít quan trọng có thể dùng lại mật khẩu.”** Những tài khoản này vẫn có thể bị lộ và trở thành nguồn thông tin xác thực để tấn công nơi khác.

**“Mật khẩu duy nhất tự bảo vệ trước phishing.”** Mật khẩu riêng chỉ giảm khả năng một vụ lộ ảnh hưởng nhiều tài khoản. Tài khoản vừa bị phishing vẫn cần bảo vệ bằng phương thức chống phishing, kiểm soát phiên và phản ứng sự cố.

**“Chỉ cần máy chủ yêu cầu mật khẩu đủ phức tạp là đảm bảo duy nhất.”** Máy chủ không có căn cứ đầy đủ để biết người dùng đã dùng bí mật ấy ở nơi khác. Hệ thống nên hỗ trợ password manager, kiểm tra giá trị đã lộ và bảo vệ đăng nhập.

## 10. Checklist thực hành và câu hỏi tự kiểm tra

**Cho người sử dụng:**

- [ ] Mỗi tài khoản có mật khẩu hoặc passphrase riêng được tạo độc lập; không dùng một mẫu rồi biến đổi nhẹ?
- [ ] Email chính, tài khoản công việc/SSO, tài khoản có quyền cao và password manager có bí mật riêng, đủ mạnh?
- [ ] Password manager có được bảo vệ, có cách khôi phục phù hợp và được dùng để sinh/lưu các mật khẩu mới?
- [ ] Các tài khoản quan trọng đã bật MFA hoặc passkey nơi được hỗ trợ?
- [ ] Khi phát hiện mật khẩu bị lộ, đã đổi tất cả tài khoản dùng chung, kiểm tra phiên và kênh khôi phục?

**Cho người thiết kế hệ thống:**

- [ ] Đăng ký và đổi mật khẩu cho phép chuỗi dài, hỗ trợ dán/autofill/password manager và tránh cắt ngầm?
- [ ] Có kiểm tra mật khẩu phổ biến/đã lộ bằng giải pháp bảo vệ riêng tư và không lưu plaintext trong log?
- [ ] Có KDF chuyên dụng, salt riêng, tham số chi phí phù hợp, metadata để xác minh và nâng cấp hash?
- [ ] Có biện pháp ngăn credential stuffing, bảo vệ phiên và khôi phục tài khoản, hỗ trợ MFA/passkey?
- [ ] Có quy trình phản ứng khi rò rỉ dữ liệu, yêu cầu đổi mật khẩu và thu hồi phiên theo mức độ rủi ro?

**Câu hỏi tự kiểm tra:**

1. Phân biệt “mật khẩu khó đoán” với “mật khẩu duy nhất”. Vì sao cần cả hai?
2. Vì sao hai bản ghi Argon2id có salt riêng và hash khác nhau **không chứng minh** hai người dùng đặt mật khẩu khác nhau?
3. Nếu đối thủ đã biết mật khẩu gốc của A, việc B dùng KDF có tham số mạnh có ngăn họ nhập mật khẩu đó ở B không?
4. Một passphrase ngẫu nhiên đủ mạnh nhưng được dùng chung cho email và tài khoản quản trị có rủi ro gì?
5. Nếu nghi ngờ lộ một mật khẩu từng dùng ở nhiều nơi, nên xử lý tài khoản, mật khẩu, phiên và MFA theo thứ tự nào?

**Ghi nhớ:** mật khẩu duy nhất giúp **cô lập hậu quả của một lần lộ bí mật**. Mỗi tài khoản nên có một mật khẩu ngẫu nhiên riêng hoặc passphrase được chọn ngẫu nhiên độc lập, được quản lý an toàn. Kết hợp tính duy nhất với entropy đủ cao, password hashing có salt và chi phí phù hợp, MFA/passkey, kiểm soát credential stuffing và quy trình nâng cấp hash sẽ giảm đáng kể rủi ro chiếm tài khoản dây chuyền.
