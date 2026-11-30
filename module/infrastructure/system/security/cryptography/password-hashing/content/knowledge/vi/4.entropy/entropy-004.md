# Passphrase

**Passphrase** (cụm từ mật khẩu) là bí mật xác thực được tạo từ nhiều từ hoặc thành phần dễ đọc, thường ngăn cách bằng dấu cách hay dấu nối. Một passphrase có thể dài và dễ ghi nhớ hơn chuỗi ký tự ngắn, nhưng **độ dài không tự động bảo đảm khó đoán**: độ an toàn phụ thuộc chủ yếu vào cách các từ được chọn, số khả năng thực sự có thể xuất hiện và khả năng của kẻ tấn công.

Trong module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, passphrase liên quan trực tiếp đến **entropy của mật khẩu** và mức độ chống **dò đoán ngoại tuyến** khi bảng password hash bị lộ. Đây là lớp bảo vệ ở phía *người dùng tạo bí mật*; máy chủ vẫn cần lưu và xác minh bằng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và chi phí phù hợp. Passphrase không thay thế password hashing, còn thuật toán hashing mạnh cũng không thể biến một bí mật rất dễ đoán thành bí mật có entropy cao.

## 1. Passphrase là gì, khác gì với một câu có nghĩa?

So sánh ba cách tạo bí mật (đều chỉ là ví dụ, **không sử dụng nguyên văn**):

| Cách chọn | Ví dụ minh họa | Đánh giá |
| --- | --- | --- |
| Mẫu ngắn, dễ đoán | `TenToi@2026` | Có chữ hoa, ký tự đặc biệt và số nhưng theo khuôn mẫu phổ biến, dễ được thử sớm |
| Một câu quen thuộc | `toi-yeu-ca-phe-moi-sang` | Dài hơn nhưng có cấu trúc ngôn ngữ và ý nghĩa; không được phép mặc định là ngẫu nhiên |
| Nhiều từ chọn độc lập bằng nguồn ngẫu nhiên an toàn | `[từ A] [từ B] [từ C] [từ D] [từ E] [từ F]` | Nếu lấy đều từ danh sách đủ lớn, có thể ước lượng số khả năng và entropy của quy trình tạo |

Một passphrase là **dễ nhớ** khi có thể đọc, liên tưởng và nhập lại; nó là **khó đoán** khi kẻ tấn công không thể ưu tiên chính xác các ứng viên có xác suất cao. Hai tính chất này có thể cùng tồn tại, nhưng không đồng nhất. Đặc biệt, lời bài hát, thành ngữ, câu trích dẫn, tên người thân, địa điểm quen thuộc, ngày sinh, câu nói trong phim hoặc mẫu từ bàn phím dù dài vẫn thường dễ bị đưa vào danh sách đoán.

Ngược lại, nhiều từ thông dụng được **rút ngẫu nhiên, độc lập** từ một danh sách đã biết có thể tạo không gian tìm kiếm rất lớn. Không cần giữ bí mật danh sách từ hay thuật toán chọn; bí mật cần bảo vệ chính là **kết quả lựa chọn cụ thể**.

## 2. Entropy của passphrase được tính như thế nào?

**Entropy**, trong ngữ cảnh tạo mật khẩu, biểu diễn lượng bất định về bí mật trước khi biết giá trị cụ thể. Với một bộ sinh chọn *đều* một trong `N` kết quả có thể xảy ra, entropy lý tưởng là:

\[
H = \log_2(N)\ \text{bit}
\]

Nếu danh sách có `W` từ khác nhau, mỗi từ được chọn **đều xác suất và độc lập**, có cho phép lặp lại, thì với `k` lần chọn:

\[
N = W^k, \qquad H = k\log_2(W)\ \text{bit}.
\]

Ví dụ, một danh sách chứa **7.776 từ** tương ứng với `6^5` kết quả của năm lần tung xúc xắc sáu mặt. Nếu mỗi lần chọn có xác suất bằng nhau, một từ đóng góp khoảng `log₂(7776) ≈ 12,925` bit. Khi tiếp tục chọn độc lập từ cùng danh sách:

| Số từ ngẫu nhiên | Số tổ hợp | Entropy lý thuyết gần đúng |
| ---: | ---: | ---: |
| 3 từ | `7.776³` | 38,8 bit |
| 4 từ | `7.776⁴` | 51,7 bit |
| 5 từ | `7.776⁵` | 64,6 bit |
| 6 từ | `7.776⁶` | 77,5 bit |
| 7 từ | `7.776⁷` | 90,5 bit |

Ví dụ **6 từ** đạt khoảng `6 × 12,925 ≈ 77,5 bit` theo **mô hình sinh ngẫu nhiên đã nêu**. Con số này chỉ mô tả bộ sinh lý tưởng, **không tự áp dụng cho một người tự nghĩ ra sáu từ**. Nếu người dùng thiên về những từ gắn với sở thích, chủ đề, ngữ pháp, vần điệu hoặc câu có nghĩa, các lựa chọn không còn đồng xác suất và độc lập; công thức `k log₂(W)` sẽ đánh giá quá cao entropy thực tế.

### Điều kiện để phép tính có ý nghĩa

1. **Danh sách được xác định rõ:** có đúng `W` lựa chọn phân biệt, không tính hai mục trùng nhau thành hai khả năng khác nhau nếu cách sinh không phân phối đều.
2. **Nguồn ngẫu nhiên có chất lượng mật mã:** dùng CSPRNG (*cryptographically secure pseudorandom number generator*) hoặc xúc xắc công bằng với cách ánh xạ đã thiết kế đúng. Không dùng `random` không bảo đảm an toàn mật mã, đồng hồ hệ thống hoặc số thứ tự dự đoán được để chọn từ.
3. **Mỗi lần chọn độc lập:** biết các từ trước không làm thay đổi cơ hội đoán từ tiếp theo. Việc cố chọn từ “hay hơn”, cùng chủ đề, không lặp hoặc dễ kể thành câu có thể làm lệch phân phối nếu không tính lại mô hình.
4. **Không thay đổi theo quy luật đoán được:** thêm hậu tố `123`, đổi một chữ thành ký hiệu hoặc chèn tên dịch vụ có thể tạo cảm giác phức tạp nhưng không tăng entropy như một lựa chọn ngẫu nhiên thực sự.
5. **Bí mật không bị lộ qua kênh khác:** công thức entropy không còn giúp gì nếu passphrase xuất hiện nguyên văn trong log, ảnh chụp màn hình, trình quản lý clipboard hoặc tin nhắn.

Một **dấu phân cách cố định**, như một dấu cách hoặc dấu `-` giữa các từ, thường không được cộng thêm bit entropy: nếu kẻ tấn công biết quy tắc ghép, dấu đó hoàn toàn dự đoán được. Tương tự, viết hoa chữ đầu của tất cả từ theo quy tắc cố định không tạo thêm lựa chọn độc lập.

## 3. Passphrase chống được gì trong mô hình tấn công?

### Dò đoán trực tuyến và dò đoán ngoại tuyến

- **Trực tuyến (online):** kẻ tấn công gửi mật khẩu thử đến endpoint đăng nhập. Rate limiting, kiểm soát lạm dụng, giám sát đăng nhập và MFA có thể làm giảm tốc độ hoặc khả năng thành công. Passphrase khó đoán vẫn là một lớp bảo vệ quan trọng.
- **Ngoại tuyến (offline):** kẻ tấn công có bản sao hash và salt từ cơ sở dữ liệu, rồi chạy thử các ứng viên trên phần cứng của họ. API đăng nhập không nhìn thấy những lần đoán này; rate limiting của endpoint không giới hạn trực tiếp tốc độ thử. An toàn phụ thuộc đồng thời vào **khả năng chống đoán của bí mật** và **chi phí xác minh một ứng viên hash**.

Hãy tưởng tượng một passphrase được chọn ngẫu nhiên theo quy trình 6 từ trong bảng trên. Kẻ tấn công có thể biết toàn bộ danh sách 7.776 từ và biết cả số từ lẫn dấu nối; họ vẫn phải tìm đúng tổ hợp đã chọn. Ngược lại, nếu người dùng đặt một câu thơ phổ biến hoặc một đoạn trích trong sách, chương trình dò đoán có thể thử câu đó sớm, dù nó dài và có nhiều từ.

### Entropy và chi phí băm là hai biến khác nhau

| Thuộc tính | Thay đổi ở đâu? | Có ích gì khi bảng hash bị lộ? |
| --- | --- | --- |
| **Passphrase khó đoán** | Quy trình người dùng tạo bí mật | Tăng số ứng viên mà kẻ tấn công có thể phải thử |
| **Salt ngẫu nhiên riêng** | Máy chủ sinh khi tạo hash | Giảm hiệu quả bảng tính sẵn và buộc tính toán riêng theo salt, nhưng **không thêm entropy cho mật khẩu** |
| **Chi phí Argon2id/scrypt/bcrypt/PBKDF2** | Máy chủ chọn thuật toán và tham số | Tăng thời gian/tài nguyên trên mỗi ứng viên, cần cân bằng với tải đăng nhập hợp lệ |
| **Pepper được giữ tách biệt** (nếu dùng) | Hạ tầng quản lý bí mật của máy chủ | Có thể bổ sung bảo vệ trong trường hợp chỉ lộ bảng hash, nhưng không thay thế salt hoặc mật khẩu khó đoán |
| **MFA hoặc passkey** | Thiết kế xác thực tài khoản | Bổ sung lớp xác thực hoặc giảm phụ thuộc vào mật khẩu; không làm tăng entropy toán học của passphrase |

Một mật khẩu yếu được băm bằng Argon2id vẫn có thể bị dò ra nếu kẻ tấn công đủ thời gian và tài nguyên. Một passphrase mạnh được lưu bằng SHA-256 thuần hoặc không có salt cũng làm tăng rủi ro không cần thiết. Hai phía cần phối hợp: **bí mật khó đoán** và **quy trình lưu/xác minh đúng chuẩn**.

Không có phép quy đổi cố định kiểu “77 bit tương đương bao nhiêu năm phá hash”. Thời gian tấn công phụ thuộc thuật toán, tham số, chi phí CPU/RAM của mỗi phép thử, phần cứng, phân phối mật khẩu thực tế, số tài khoản và chiến lược ưu tiên ứng viên của kẻ tấn công. Các ước lượng thời gian chỉ có giá trị khi công khai giả định.

## 4. Tạo passphrase bằng nguồn ngẫu nhiên an toàn

Một quy trình có thể kiểm tra được:

1. Chọn một **danh sách từ công khai và đáng tin cậy**, có kích thước xác định (ví dụ danh sách 7.776 từ được thiết kế để chọn bằng xúc xắc). Danh sách nên rõ ràng, dễ nhận diện từ và tránh các từ có thể gây khó nhập.
2. Chọn ngẫu nhiên từng từ bằng CSPRNG hoặc xúc xắc công bằng, sử dụng phương pháp bảo đảm các từ đồng xác suất. Lặp `k` lần và **không sửa lựa chọn theo ý thích**.
3. Ghép các từ bằng quy tắc cố định, nhất quán. Có thể dùng dấu cách nếu dịch vụ chấp nhận; khi cần dấu nối, hãy nhớ dấu nối cố định không tự cộng thêm entropy.
4. Kiểm tra passphrase có thể nhập chính xác trên thiết bị và dịch vụ đích. Không tự thêm quy luật dễ đoán để “làm đẹp”.
5. Lưu vào trình quản lý mật khẩu hoặc ghi nhớ một cách an toàn tùy mục đích. Không gửi passphrase vào chat, ticket, log hoặc công cụ phân tích để “đánh giá độ mạnh”.

Đối với bộ sinh chọn một mục bằng số ngẫu nhiên, phải tránh **thiên lệch phân phối**. Một số cách lấy số ngẫu nhiên rồi dùng phép chia lấy dư trực tiếp có thể ưu tiên vài mục nếu miền giá trị không chia hết cho `W`. Thư viện CSPRNG đáng tin cậy có API chọn đều trong một miền hữu hạn sẽ xử lý vấn đề này.

### Ví dụ Python: chọn sáu từ từ một wordlist

Ví dụ giả sử bạn đã có file `wordlist.txt` đáng tin cậy, **mỗi dòng đúng một từ**, tổng cộng 7.776 từ khác nhau. Chương trình dưới đây minh họa việc tạo passphrase; không tự sinh danh sách ngắn vài chục từ rồi áp dụng con số entropy của bảng trên.

```python
import math
import secrets
from pathlib import Path


def generate_passphrase(wordlist_path: Path, count: int = 6) -> tuple[str, float]:
    if count < 1:
        raise ValueError("count phải lớn hơn 0")

    words = wordlist_path.read_text(encoding="utf-8").splitlines()
    if (
        len(words) != 7776
        or len(set(words)) != 7776
        or any(not word or word != word.strip() or len(word.split()) != 1
               for word in words)
    ):
        raise ValueError("Cần wordlist gồm đúng 7.776 từ riêng biệt, một từ/dòng")

    # secrets.choice sử dụng nguồn ngẫu nhiên thích hợp cho bí mật.
    selected = [secrets.choice(words) for _ in range(count)]
    phrase = " ".join(selected)
    estimated_entropy = count * math.log2(len(words))
    return phrase, estimated_entropy


# Dùng trong chương trình cục bộ đáng tin cậy:
# phrase, bits = generate_passphrase(Path("wordlist.txt"), count=6)
# Đưa phrase vào giao diện riêng; KHÔNG ghi phrase vào log hoặc telemetry.
```

Hàm cho phép **lặp lại từ**: nếu mỗi lần chọn độc lập với xác suất đều nhau, việc một từ vô tình xuất hiện hai lần vẫn là một kết quả hợp lệ. `estimated_entropy` là con số dành cho **quy trình sinh**, chỉ đúng khi danh sách và nguồn ngẫu nhiên đáp ứng giả định. Trong ứng dụng thực tế, cần lấy wordlist từ nguồn uy tín, xác minh định dạng và tính toàn vẹn; file `wordlist.txt` không được chương trình tự tạo ra bằng các từ tùy ý rồi khẳng định đạt 77,5 bit.

**Không in passphrase ra terminal được ghi hình hoặc thu log, không đưa vào telemetry hay báo lỗi**, và không dùng các dịch vụ web không tin cậy để sinh/kiểm tra bí mật. Ngay cả máy cục bộ cũng cần kiểm soát công cụ ghi màn hình, lịch sử clipboard, bản sao lưu và quyền truy cập.

### Tạo bằng xúc xắc, không cần phần mềm sinh số ngẫu nhiên

Một danh sách 7.776 mục có thể được đánh số bằng năm chữ số từ `1` đến `6`, tương ứng với `6^5` kết quả. Tung năm viên xúc xắc sáu mặt công bằng (hoặc tung một viên năm lần), đọc năm kết quả theo thứ tự để lấy **một từ**. Lặp lại cho từng từ của passphrase.

Ví dụ chuỗi chỉ số `1-4-6-2-5` dùng để **tra một mục** trong danh sách; nó không phải một từ bí mật có thể sử dụng độc lập. Không tự chọn một chuỗi số mình thích, không loại bỏ các từ trùng xuất hiện, và không sửa thứ tự cho thành câu có nghĩa. Sự độc lập của các lần tung là lý do ta có thể cộng entropy giữa các từ.

## 5. Chọn passphrase cho tình huống thực tế

### Tài khoản cá nhân và mật khẩu chính của trình quản lý mật khẩu

Với nhiều tài khoản trực tuyến, trình quản lý mật khẩu có thể tạo và lưu **mật khẩu ngẫu nhiên riêng cho từng dịch vụ** mà người dùng không cần nhớ. Passphrase đặc biệt hữu ích khi một bí mật phải **nhập thủ công thường xuyên**, như mật khẩu chính của trình quản lý mật khẩu hoặc khi đăng nhập trên thiết bị chưa đồng bộ.

Đối với bí mật có giá trị cao, nên cân nhắc passphrase gồm nhiều từ chọn ngẫu nhiên từ danh sách đủ lớn (chẳng hạn năm hoặc sáu từ, hoặc nhiều hơn nếu mô hình đe dọa yêu cầu). Đây là **định hướng theo mô hình tạo ngẫu nhiên**, không phải chuẩn bảo đảm mọi passphrase năm hoặc sáu từ đều an toàn. Mật khẩu phải **duy nhất cho từng tài khoản**; dùng lại một passphrase mạnh ở nhiều nơi vẫn tạo nguy cơ chiếm dây chuyền nếu nó lộ từ một dịch vụ.

### Ghi nhớ mà không làm mất tính ngẫu nhiên

Sau khi tạo passphrase, có thể luyện gõ và ghi nhớ bằng liên tưởng hình ảnh nối các từ **đã được chọn**. Không đổi từ theo câu chuyện muốn kể hoặc chọn lại toàn bộ chỉ vì cụm từ nghe kỳ lạ. Liên tưởng giúp nhớ **đầu ra** của quy trình sinh, trong khi entropy đến từ **đầu vào ngẫu nhiên** của quy trình đó.

Nếu người dùng có nhu cầu hỗ trợ tiếp cận, có thể chọn danh sách từ dễ đọc, dễ phát âm, phù hợp ngôn ngữ và thiết bị. Khi đổi danh sách, phải tính lại entropy theo **số lựa chọn thực sự** và độ đồng đều; không giữ nguyên giá trị của danh sách 7.776 từ nếu danh sách mới nhỏ hơn.

### Tương thích đầu vào: khoảng trắng, Unicode và giới hạn độ dài

Passphrase thường dài hơn mật khẩu thông thường. Hệ thống xác thực nên hỗ trợ độ dài đủ lớn, bảo toàn dấu cách và ký tự mà chính sách cho phép, đồng thời giải thích rõ hành vi xử lý khoảng trắng đầu/cuối. **Không âm thầm cắt ngắn** dữ liệu trước khi băm hoặc so sánh; thao tác như vậy có thể khiến hai passphrase khác nhau cho cùng đầu vào hashing.

Unicode cần được xử lý **nhất quán** giữa đăng ký và đăng nhập. Hai chuỗi trông giống nhau có thể có biểu diễn mã Unicode khác nhau; nếu ứng dụng áp dụng chuẩn hóa ký tự, quy tắc phải được xác định và áp dụng nhất quán trong toàn bộ luồng xác minh, thay đổi mật khẩu và di trú. Không nên tự ý chuyển thành chữ thường hoặc xóa mọi dấu/space vì làm mất các phân biệt mà người dùng tưởng có trong bí mật của mình.

Đặc biệt với **bcrypt**, nhiều triển khai có giới hạn đầu vào khoảng 72 **byte** (không phải 72 ký tự), nên passphrase dài hoặc có ký tự đa byte có thể bị ảnh hưởng. Cần biết hành vi của phiên bản thư viện đang dùng: triển khai có thể cắt ngắn hoặc báo lỗi. Không ngầm cắt bớt passphrase để né giới hạn; hãy chọn API và chính sách xử lý mật khẩu dài một cách minh bạch, bảo đảm hành vi xác minh nhất quán. Argon2id hoặc scrypt có thể là lựa chọn thuận tiện hơn cho hệ thống mới có hỗ trợ phù hợp.

## 6. Hệ thống phải lưu và xác minh passphrase ra sao?

Passphrase vẫn là **mật khẩu**. Khi đăng ký hay đổi bí mật, hệ thống nên tạo salt ngẫu nhiên riêng cho lần băm và lưu **hash có tham số**, không lưu passphrase thuần, không mã hóa để lấy lại sau này. Khi đăng nhập, đưa chính xác dữ liệu đã được xử lý theo chính sách nhất quán vào API `verify` của thư viện password hashing.

```text
Người dùng tạo passphrase khó đoán
      |
      v
Nhập qua kênh TLS đến máy chủ
      |
      v
Kiểm tra độ dài / chuẩn hóa đã định nghĩa nhất quán (nếu có)
      |
      v
Argon2id / scrypt / bcrypt / PBKDF2 + salt riêng + tham số chi phí
      |
      v
Lưu chuỗi hash đã định dạng: thuật toán + tham số + salt + kết quả

Đăng nhập: nhận passphrase -> cùng chính sách xử lý -> verify(hash đã lưu)
           -> thành công: có thể rehash nếu cần nâng cấp tham số
```

- **Không ghi** passphrase vào log đăng nhập, log debug, trace, báo lỗi, bản sao request hoặc các công cụ hỗ trợ. Một lần lộ bản rõ có thể làm vô hiệu lợi ích entropy và thuật toán băm.
- **Đo chi phí băm trên hạ tầng thực tế:** Argon2id/scrypt sử dụng bộ nhớ; bcrypt/PBKDF2 chủ yếu điều chỉnh chi phí tính toán. Không chọn tham số khiến nhiều yêu cầu đồng thời làm cạn CPU/RAM; đặt kiểm soát tải và rate limit cho endpoint đăng nhập.
- **Nâng cấp hash theo thời gian:** khi chính sách thuật toán/chi phí thay đổi, sau lần xác minh thành công có thể rehash bằng chính passphrase vừa nhập và cập nhật an toàn. Không thể lấy lại passphrase từ hash cũ để chuyển đổi trực tiếp nếu người dùng chưa xác thực.
- **Kết hợp lớp bảo vệ khác:** MFA, passkey khi khả thi, kiểm tra mật khẩu bị lộ, giám sát đăng nhập bất thường và quy trình reset an toàn. Chúng giúp giảm rủi ro thực tế nhưng không được tính như những bit entropy bổ sung vào passphrase.

## 7. Sai lầm thường gặp và cách đánh giá

| Nhận định | Vì sao có vấn đề? | Cách suy nghĩ đúng |
| --- | --- | --- |
| “Càng dài thì chắc chắn càng khó đoán” | Một câu quen thuộc có thể có xác suất cao trong danh sách thử | Xem **cách sinh** và phân phối ứng viên, không chỉ số ký tự |
| “Sáu từ bất kỳ tương đương 77,5 bit” | Công thức chỉ đúng cho sáu lần chọn đều, độc lập từ danh sách 7.776 từ | Không gán entropy lý thuyết cho cụm từ do con người tự đặt |
| “Thêm `!2026` làm entropy tăng mạnh” | Đây là hậu tố phổ biến, dễ được thử theo quy tắc | Ưu tiên các lựa chọn ngẫu nhiên thực sự; không cộng bit tùy tiện |
| “Có salt nghĩa là mật khẩu mạnh hơn” | Salt không làm bí mật người dùng khó đoán hơn | Salt giảm khả năng dùng lại bảng hash tính sẵn; entropy đến từ bí mật |
| “Băm Argon2id rồi thì passphrase yếu cũng ổn” | Kẻ tấn công vẫn có thể thử các ứng viên, nhất là từ danh sách phổ biến | Dùng đồng thời passphrase khó đoán và cấu hình hashing phù hợp |
| “Dùng chung passphrase mạnh cho mọi nơi để dễ nhớ” | Lộ bí mật ở một nơi đe dọa các nơi khác | Mỗi tài khoản một mật khẩu riêng; dùng trình quản lý mật khẩu |
| “Có MFA thì không cần giữ bí mật mật khẩu” | MFA có thể bị lừa đảo, bị vô hiệu hoặc bị lỗi khi khôi phục | Duy trì passphrase an toàn cùng các yếu tố bổ sung |

### Bài tập tự kiểm tra

**Câu 1.** Hai người chọn sáu từ bằng cách tự nghĩ ra một câu dễ nhớ. Một người khác dùng bộ sinh đều từ 7.776 từ để lấy sáu từ, có thể lặp. Có thể gán cùng entropy khoảng 77,5 bit cho cả ba người không?

**Giải thích:** Không. Chỉ quy trình thứ ba đáp ứng giả định để dùng `6 log₂(7776)`. Hai câu tự đặt phụ thuộc thói quen ngôn ngữ, trí nhớ và lựa chọn có thiên lệch; không đủ cơ sở để đưa ra cùng một con số.

**Câu 2.** Một hệ thống dùng Argon2id với salt riêng, nhưng middleware ghi passphrase thuần mỗi khi đăng nhập thất bại. Passphrase dài có bảo vệ người dùng trước người đọc được log không?

**Giải thích:** Không, nếu bản rõ đã bị lộ. Password hashing bảo vệ dữ liệu lưu để xác minh, không bảo vệ bản sao passphrase nằm trong log. Cần loại bỏ việc ghi bí mật ở các tầng ứng dụng và quan sát.

**Câu 3.** Một nhóm muốn giảm danh sách từ xuống 1.024 mục để dễ phát âm, vẫn sinh sáu từ đều và độc lập. Entropy lý thuyết bằng bao nhiêu?

**Giải thích:** `log₂(1024) = 10` bit/từ nên sáu từ có **60 bit**. Việc thay wordlist thay đổi không gian tìm kiếm; không thể giữ con số khoảng 77,5 bit của danh sách 7.776 từ.

**Câu 4.** Người dùng có passphrase ngẫu nhiên mạnh, nhưng hệ thống đang lưu bằng SHA-256 thuần. Chỉ cần tăng số từ của passphrase là đủ để bỏ qua việc nâng cấp lưu trữ không?

**Giải thích:** Không. Bộ sinh passphrase và cơ chế lưu trữ giải quyết hai phần khác nhau của rủi ro. Hệ thống phải dùng password hashing chuyên dụng có salt và tham số chi phí, đồng thời bảo vệ luồng đăng nhập và tránh rò rỉ bản rõ.

Passphrase có giá trị khi **được tạo theo quy trình khó dự đoán, được nhập và lưu nhất quán, và không bị sao chép ra những kênh không an toàn**. Khi phân tích entropy, hãy luôn bắt đầu từ câu hỏi “Bí mật được sinh như thế nào?”; khi phân tích password storage, hãy tiếp tục với câu hỏi “Nếu hash bị lấy cắp, mỗi lần đoán tốn bao nhiêu tài nguyên và có cách nào khác để lộ mật khẩu thuần không?”.
