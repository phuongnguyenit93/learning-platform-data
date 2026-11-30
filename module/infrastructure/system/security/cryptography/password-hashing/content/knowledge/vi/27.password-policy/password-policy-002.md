# Quy tắc độ dài

**Độ dài mật khẩu** là một trong những yếu tố quan trọng khi thiết kế **chính sách mật khẩu** (*password policy*). Mật khẩu quá ngắn thường tạo ra không gian đoán nhỏ; trong khi những giới hạn quá khắt khe, đặc biệt là **giới hạn tối đa ngắn hoặc cắt ngắn âm thầm**, có thể khiến người dùng không thể sử dụng passphrase và mật khẩu ngẫu nhiên do password manager tạo. Một chính sách tốt cần khuyến khích bí mật **dài, độc nhất và khó đoán** mà vẫn rõ ràng, nhất quán giữa đăng ký, đăng nhập, đổi và đặt lại mật khẩu.

Bài **“Quy tắc độ dài”** thuộc chương **Chính sách mật khẩu** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là chọn độ dài tối thiểu và tối đa hợp lý, phân biệt ký tự hiển thị với byte, nhận biết giới hạn của bcrypt, xử lý Unicode và thiết kế kiểm tra phía máy chủ. Bài đồng thời liên hệ độ dài mật khẩu với **salt, work factor, Argon2id, scrypt, bcrypt, PBKDF2** và bảo vệ luồng xác minh trước dò đoán trực tuyến hoặc ngoại tuyến.

> **Nguyên tắc:** Khuyến khích mật khẩu dài nhưng **không đánh đồng số ký tự với entropy**. Không âm thầm cắt ngắn mật khẩu, không đặt giới hạn tối đa tùy tiện cản passphrase/password manager, và không dùng quy tắc độ dài làm lý do thay password hashing chuyên dụng bằng một hàm băm nhanh.

## 1. Vì sao độ dài có ý nghĩa?

Một đối thủ có thể thử các mật khẩu ứng viên bằng cách gửi request đăng nhập hoặc, nếu lấy được bảng hash, bằng cách **dò đoán ngoại tuyến** trên phần cứng của họ. Với một không gian mật khẩu được sinh **ngẫu nhiên đều**, số khả năng thường tăng theo cấp số nhân khi thêm mỗi ký tự:

\[
|\Omega|=A^L,\qquad H=\log_2|\Omega|=L\log_2 A.
\]

Trong đó:

- `A` là số ký hiệu có thể được chọn ở mỗi vị trí.
- `L` là số vị trí được chọn **độc lập và ngẫu nhiên**.
- `|\Omega|` là số chuỗi có thể có trong mô hình.
- `H` là entropy lý thuyết tính bằng bit **chỉ khi giả định phân bố đều và độc lập là đúng**.

Ví dụ minh họa: nếu một công cụ sinh mật khẩu chọn ngẫu nhiên đều trong 26 chữ cái tiếng Anh viết thường, 8 ký tự có `26^8` khả năng, còn 12 ký tự có `26^{12}` khả năng. Tỉ lệ hai không gian là `26^4`. Tuy nhiên, một người tự đặt `passwordpassword` không tạo ra 12 lựa chọn độc lập; đối thủ có thể thử đúng chuỗi này từ danh sách phổ biến.

**Độ dài là điều kiện quan trọng nhưng không đủ.** Một passphrase chọn các từ theo một câu nổi tiếng có thể dài mà dễ đoán. Một chuỗi do password manager sinh ngẫu nhiên sẽ thường khó đoán hơn chuỗi cùng độ dài được tạo theo quy tắc “tên + năm + dấu chấm than”.

### 1.1. Thực tế không giống mô hình lựa chọn đều

| Cách chọn | Ví dụ giả dùng cho thảo luận | Nhận định |
| --- | --- | --- |
| Mật khẩu rất ngắn | `cat7` | Không gian ứng viên nhỏ, dễ bị thử |
| Chuỗi dài nhưng phổ biến | `passwordpassword123` | Dài không đồng nghĩa bất ngờ |
| Tên riêng cộng năm | `ExampleName2026!` | Các cấu trúc quen thuộc dễ xuất hiện trong quy tắc đoán |
| Passphrase gồm nhiều từ được chọn ngẫu nhiên | `river lantern cactus orbit` | Có thể tốt nếu mỗi từ được lấy ngẫu nhiên từ danh sách đủ lớn |
| Mật khẩu do password manager sinh | Chuỗi ngẫu nhiên dài, độc nhất | Có thể đạt entropy cao nếu trình sinh dùng CSPRNG và thiết lập phù hợp |

Các chuỗi trong bảng chỉ để giải thích, **không phải mật khẩu nên sử dụng**. Không đưa các ví dụ cố định vào danh sách mật khẩu thực tế hoặc unit test với account production.

### 1.2. Độ dài không thay thế kiểm tra mật khẩu đã lộ

Một mật khẩu dài vẫn nên bị từ chối khi nó xuất hiện trong danh sách mật khẩu bị lộ đáng tin cậy. Kẻ tấn công thường ưu tiên các giá trị đã có trong dữ liệu rò rỉ, không đi tuần tự qua mọi chuỗi dài `L`.

Vì thế chính sách nhận mật khẩu mới cần kết hợp:

1. **Độ dài tối thiểu** phù hợp mô hình xác thực.
2. Cho phép bí mật **dài, độc nhất**, hỗ trợ passphrase và password manager.
3. Kiểm tra **danh sách mật khẩu phổ biến/đã lộ** theo cơ chế an toàn.
4. Không yêu cầu các quy tắc ký tự máy móc gây ra các biến thể dễ đoán.
5. Lưu bằng **password KDF** với salt riêng và chi phí thích hợp.

## 2. Chọn độ dài tối thiểu

Mức tối thiểu là ranh giới mà server dùng để quyết định một mật khẩu **mới** có thể được chấp nhận hay không. Không có một con số được phép sao chép máy móc cho mọi loại tài khoản: yêu cầu có thể khác giữa đăng nhập chỉ dùng mật khẩu, mật khẩu kết hợp MFA và các môi trường có tiêu chuẩn tuân thủ riêng.

Những hướng dẫn bảo mật hiện đại có xu hướng **ưu tiên độ dài, mật khẩu không nằm trong danh sách lộ và khả năng dùng password manager** hơn các quy tắc bắt buộc có chữ hoa, chữ số và ký tự đặc biệt. Khi thiết lập chính sách theo một tiêu chuẩn cụ thể, phải kiểm tra **phiên bản hiện hành** và cách tiêu chuẩn đó phân biệt mật khẩu dùng làm yếu tố độc lập với mật khẩu sử dụng cùng nhiều yếu tố xác thực.

### 2.1. Ví dụ chính sách học tập

Giả sử một ứng dụng chọn:

```text
Mật khẩu mới:
  min_length_code_points = 15
  max_length_utf8_bytes   = 4096
  kiểm tra mật khẩu đã lộ = bật
  cho phép khoảng trắng    = có
  cho phép Unicode         = có, theo quy tắc nhất quán
  không yêu cầu 4 nhóm ký tự máy móc
```

Đây là **ví dụ để phân tích và viết code**, **không phải cấu hình chuẩn mặc định**. Một ứng dụng dùng MFA và một ứng dụng chỉ dùng mật khẩu có thể có yêu cầu tối thiểu khác nhau theo chuẩn mà tổ chức áp dụng. Ngưỡng phải được quyết định, công bố rõ ràng, kiểm thử với người dùng và rà soát khi chính sách thay đổi.

### 2.2. Điều gì xảy ra nếu ngưỡng quá thấp?

Các mật khẩu rất ngắn thường nằm trong tập đoán tương đối nhỏ, nhất là khi người dùng chọn từ tên, từ điển hoặc bàn phím. Nếu hash database bị lộ, đối thủ có thể thử ngoại tuyến mà không bị rate limiting của endpoint đăng nhập ngăn cản. Salt riêng và Argon2id làm từng phép thử đắt hơn, nhưng **không biến mật khẩu dễ đoán thành khó đoán**.

### 2.3. Điều gì xảy ra nếu ngưỡng quá cao?

Một ngưỡng tối thiểu quá cao có thể đẩy người dùng tới các giải pháp đối phó: nối thêm chuỗi quen thuộc, lưu mật khẩu không an toàn, dùng lại cùng passphrase ở nhiều dịch vụ hoặc bỏ dở đăng ký. Độ dài nên đủ tăng an toàn nhưng không tạo trải nghiệm phi thực tế cho nhóm người dùng được phục vụ.

**Không phải cứ tăng số tối thiểu là bảo mật tăng tuyến tính.** Mục tiêu là giảm tỷ lệ bí mật dễ đoán, đồng thời hỗ trợ cách tạo mật khẩu thực sự có entropy cao.

## 3. Quy tắc độ dài tối đa: cho phép dài, nhưng bảo vệ tài nguyên

Ứng dụng nên hỗ trợ mật khẩu/passphrase dài, tối thiểu đáp ứng yêu cầu của tiêu chuẩn mà tổ chức áp dụng; một mốc khả năng hỗ trợ thường được nhắc tới trong hướng dẫn hiện đại là **ít nhất 64 ký tự**, nhưng không nên hiểu là phải **giới hạn ở đúng 64**.

Những giới hạn kiểu “tối đa 16 ký tự” hoặc “chỉ nhập 20 ký tự đầu” thường gây hại:

- Ngăn người dùng đặt passphrase nhiều từ đủ dài.
- Hạn chế mật khẩu mạnh từ password manager.
- Có thể tạo **trùng lặp do cắt ngắn**: hai mật khẩu khác nhau ở phần cuối lại được kiểm tra như nhau.
- Gây lỗi khi di trú sang thuật toán hoặc framework mới có quy tắc nhận đầu vào khác.

**Tuy nhiên, chấp nhận đầu vào vô hạn cũng không an toàn.** Một attacker có thể gửi request body hàng chục MiB/giới hạn rất lớn, gây tốn RAM khi parse, Unicode normalization, kiểm tra danh sách lộ hoặc tính KDF.

### 3.1. Hai giới hạn cần phân biệt

| Giới hạn | Mục tiêu | Ví dụ áp dụng |
| --- | --- | --- |
| **Độ dài tối đa được phép theo password policy** | Xác định chuỗi mật khẩu được chấp nhận khi tạo mới | Cho phép mật khẩu dài và passphrase, không đặt trần quá thấp |
| **Giới hạn kỹ thuật của request/byte đầu vào** | Bảo vệ bộ nhớ, parser, KDF và log trước dữ liệu cực lớn | Chặn request body hoặc chuỗi password quá lớn ở ranh giới server |

Có thể dùng cùng một ngưỡng byte kỹ thuật để từ chối đầu vào quá dài, miễn là nó được công bố nhất quán và không làm mất yêu cầu hỗ trợ mật khẩu dài. **Không thực hiện** `password[:max]` hoặc `password.encode()[:max]` rồi dùng phần còn lại để hash; phải **chấp nhận toàn bộ hoặc từ chối rõ ràng** khi vượt giới hạn.

### 3.2. Chặn request quá lớn càng sớm càng tốt

Kiểm tra ở nhiều tầng:

1. Gateway/reverse proxy có giới hạn HTTP body và thời gian nhận dữ liệu.
2. HTTP framework giới hạn kích thước trường mật khẩu theo chính sách.
3. Tầng nghiệp vụ kiểm tra độ dài theo đơn vị đã chọn trước khi chạy KDF đắt.
4. KDF concurrency control giới hạn số phép Argon2id/scrypt đồng thời.
5. Không ghi toàn bộ input lỗi vào log/trace khi trả từ chối.

Đừng coi giới hạn body của proxy là đủ cho mọi đường gọi nội bộ, vì worker/queue/service khác có thể đi vòng tầng proxy.

## 4. “Ký tự” có thể là byte, code point hay grapheme

Trong ngôn ngữ giao diện, “15 ký tự” nghe có vẻ đơn giản. Với Unicode, khái niệm ký tự có thể được hiểu khác nhau:

1. **Byte:** đơn vị lưu trữ; cùng một ký tự Unicode có thể chiếm nhiều byte trong UTF-8.
2. **Unicode code point:** đơn vị giá trị Unicode; một ký tự có dấu nhìn thấy trên màn hình có thể gồm nhiều code point.
3. **Grapheme cluster:** nhóm code point mà người dùng thường nhìn nhận là một ký tự hiển thị; emoji phức hợp hoặc tổ hợp dấu có thể gồm nhiều code point.
4. **Code unit:** đơn vị lưu trữ của một số runtime, chẳng hạn UTF-16 code units trong JavaScript `String.length`.

### 4.1. Ví dụ với tiếng Việt

Ký tự nhìn thấy là “é” có thể biểu diễn dưới dạng:

```text
Dạng dựng sẵn:    U+00E9          "é"    -> 1 code point, 2 byte UTF-8
Dạng tổ hợp:      U+0065 U+0301   "é"    -> 2 code points, 3 byte UTF-8

Hai chuỗi có thể trông giống nhau nhưng có dãy byte khác nhau.
```

Nếu tầng tạo password hash dùng một dãy byte, còn tầng verify áp dụng normalization khác, cùng một mật khẩu được người dùng nhìn thấy có thể **không khớp** với bản ghi. Điều đó có thể dẫn tới lỗi đăng nhập không giải thích được.

### 4.2. Bảng đối chiếu

| Giá trị minh họa | Số code point trong Python `len()` | Số byte UTF-8 | Số ký tự nhìn thấy thường gặp |
| --- | ---: | ---: | ---: |
| `A` | 1 | 1 | 1 |
| `é` dựng sẵn | 1 | 2 | 1 |
| `e` + dấu sắc kết hợp | 2 | 3 | 1 |
| `🔐` | 1 | 4 | 1 |

Bảng chỉ minh họa cho các giá trị trên, không phải quy tắc cho mọi emoji. Chuỗi emoji có modifier, *zero-width joiner* hoặc nhiều code point có thể biểu diễn một hình trên màn hình nhưng dài hơn nhiều byte.

### 4.3. Định nghĩa chính sách rõ ràng

Hệ thống có thể chọn một cách đo dùng được và nhất quán, ví dụ:

- Ngưỡng tối thiểu tính theo **Unicode code point** sau một quy tắc xử lý đầu vào đã định nghĩa.
- Ngưỡng kỹ thuật tối đa tính theo **số byte UTF-8** cần xử lý.
- Thông điệp UI dùng từ ngữ dễ hiểu, có hỗ trợ khi người dùng nhập ký tự Unicode phức tạp.

Một hệ thống thiên về UX có thể đếm grapheme cluster cho một số phản hồi giao diện, nhưng **không được** để frontend và backend có hai quy tắc quyết định trái ngược. Nếu chính sách quy định đếm ký tự hiển thị, cần thư viện segmentation Unicode được duy trì và kiểm thử theo phiên bản.

## 5. Unicode normalization, khoảng trắng và tính nhất quán

Không nên âm thầm sửa mật khẩu người dùng bằng các thao tác:

```python
# Những thao tác này có thể thay đổi bí mật, KHÔNG nên tự áp dụng:
password = password.strip()
password = password.lower()
password = password.replace(" ", "")
```

Khoảng trắng ở đầu/cuối có thể là một phần cố ý của passphrase; thay đổi chữ hoa/thường có thể biến hai bí mật khác nhau thành một. Nếu sản phẩm chọn **Unicode normalization**, phải có chính sách rõ và áp dụng **đúng cùng quy tắc** ở đăng ký, verify, đổi và reset.

### 5.1. Khi nào normalization là vấn đề?

Một ứng dụng cũ có thể đã hash nguyên byte UTF-8 không normalize. Một bản triển khai mới áp dụng `NFC` trước verify sẽ thay đổi cách diễn giải mật khẩu cũ, khiến một số người dùng không thể đăng nhập hoặc tạo ra những tương đương không được dự tính. Cần đánh giá migration: không có mật khẩu bản rõ trong database để “normalize lại” toàn bộ bản ghi cũ.

**Không tự đoán nhiều biến thể normalization và thử tất cả** để “sửa login” nếu chưa được đánh giá mật mã, tương thích và chống oracle. Có thể dùng cách kiểm soát phiên bản định dạng, xử lý legacy rõ ràng hoặc yêu cầu reset an toàn khi cần.

### 5.2. Mã hóa mật khẩu và mã hóa hash là khác nhau

Password hash thường được lưu dưới chuỗi như `$argon2id$...`, chứa metadata, salt và kết quả KDF. Chuỗi đó có thể là ASCII/PHC format; trong khi **mật khẩu nhập vào có thể là Unicode**. Đừng nhầm việc Base64 hóa salt/hash với việc mã hóa byte của mật khẩu đầu vào.

## 6. Giới hạn bcrypt khoảng 72 byte: bẫy quan trọng

Nhiều triển khai bcrypt truyền thống chỉ xử lý tối đa **72 byte đầu vào** của mật khẩu. Một số thư viện tự **cắt ngắn âm thầm**, số khác có thể **từ chối** đầu vào vượt giới hạn, tùy phiên bản/API. Điều này khác hoàn toàn với việc nói “72 ký tự”: ký tự Unicode có thể dài nhiều byte.

Giả sử:

```text
P1 = 72 byte đầu giống nhau + "A"
P2 = 72 byte đầu giống nhau + "B"
```

Trong một triển khai bcrypt **âm thầm bỏ phần sau 72 byte**, hai chuỗi có thể bị xử lý như cùng một mật khẩu. Người dùng tưởng phần khác ở cuối làm bí mật thay đổi nhưng hệ thống thực tế không kiểm tra phần đó.

### 6.1. Không sửa bằng cách tự cắt ngắn

```python
# KHÔNG LÀM THẾ NÀY:
bcrypt_input = password.encode("utf-8")[:72]
```

Cách trên tạo ra hành vi nguy hiểm có thể dự đoán trước. Nếu vẫn phải dùng bcrypt do yêu cầu tương thích:

- Biết rõ **hợp đồng của thư viện bcrypt** đang dùng về byte length, truncation và encoding.
- Không âm thầm chấp nhận chuỗi dài rồi chỉ hash phần đầu; công bố và kiểm tra quy tắc một cách nhất quán nếu buộc phải có giới hạn.
- Xem xét di trú sang **Argon2id** hoặc KDF thích hợp khác để hỗ trợ mật khẩu dài tốt hơn.
- Nếu có thiết kế pre-hashing trước bcrypt, phải theo cơ chế được nghiên cứu/duy trì, có **domain separation, encoding, xử lý độ dài và phiên bản** rõ ràng; không tự phát ghép `SHA256(password)` vào bcrypt vì có thể gây lỗi tương thích và cách diễn giải dữ liệu.

**Quan trọng với legacy:** nếu hệ thống cũ đã có hash bcrypt mà việc verify trước đây dùng quy tắc truncate, bạn không thể tùy ý thay quy tắc giữa chừng rồi xem mọi password dài là sai. Cần phân tích cơ chế hiện tại và migration sau verify thành công sang KDF mới, hoặc reset an toàn cho trường hợp không còn xác minh tương thích.

### 6.2. Argon2id, scrypt, PBKDF2 có miễn nhiễm giới hạn input không?

Không. Chúng thường xử lý byte đầu vào theo giao diện thư viện và không có giới hạn bcrypt 72 byte theo cách nêu trên, nhưng vẫn tồn tại **giới hạn bộ nhớ, độ dài dữ liệu, API, encoding, phiên bản và chính sách ứng dụng**. Không nên chuyển sang giả định “Argon2id cho phép input vô hạn”. Tầng request cần kiểm soát kích thước và tài nguyên trước KDF.

## 7. Độ dài và password hashing là hai lớp bảo vệ

Password storage phải dùng **hàm password hashing chuyên dụng** vì đối thủ có thể lấy được bảng hash và thử ứng viên ngoại tuyến. Quy tắc độ dài ảnh hưởng số ứng viên có thể đoán; KDF và work factor ảnh hưởng **chi phí mỗi phép thử**.

| Thuật toán | Đặc điểm liên quan | Điều cần chú ý với độ dài |
| --- | --- | --- |
| **Argon2id** | Cost `m/t/p`, memory-hard; encoded hash chứa salt/tham số | Thường phù hợp ứng dụng mới; cần giới hạn input, KDF concurrency và benchmark |
| **scrypt** | `N/r/p`, memory-hard | Giữ salt/params/độ dài digest; kiểm soát input và RAM |
| **bcrypt** | Cost có thể tăng; nhiều triển khai có ranh giới 72 byte | Không cắt ngắn âm thầm; xử lý legacy và Unicode theo byte |
| **PBKDF2-HMAC** | Chi phí chủ yếu theo iterations và PRF | Tương thích trong môi trường phù hợp; phải giữ metadata và kiểm soát input |
| **MD5, SHA-1, SHA-256 thuần** | Hàm băm rất nhanh, không có work factor dành cho mật khẩu | **Không dùng lưu mật khẩu**, kể cả khi yêu cầu tối thiểu rất dài |

### 7.1. Salt có giải quyết mật khẩu ngắn không?

Salt riêng ngẫu nhiên là bắt buộc trong password storage hiện đại: nó khiến hash của hai tài khoản cùng mật khẩu thường khác nhau và giảm tái sử dụng bảng tính trước. Nhưng salt thường **không bí mật** và không biến `123456` thành một bí mật khó đoán. Đối thủ có hash và salt vẫn có thể thử các ứng viên.

### 7.2. Work factor có thay thế độ dài không?

Không. Tăng Argon2id memory/time cost, bcrypt cost hoặc PBKDF2 iterations làm mỗi phép thử tốn tài nguyên hơn, nhưng một password phổ biến vẫn có thể được tìm thấy bằng rất ít ứng viên. Một chính sách chỉ tăng work factor mà không từ chối mật khẩu yếu/lộ là chưa đủ.

### 7.3. Độ dài digest/hash không bằng độ dài mật khẩu

Khi API trả một hash 32 byte hoặc một chuỗi PHC 100 ký tự, những con số ấy nói về **định dạng lưu trữ**, không phải độ dài/entropy của mật khẩu đầu vào. Không nên dùng độ dài encoded hash để đoán mật khẩu mạnh hay yếu.

## 8. Thực hành Python: kiểm tra độ dài không cắt ngắn

Ví dụ sau mô tả **chính sách minh họa** với ngưỡng code point tối thiểu và byte UTF-8 tối đa. Nó nhận hoặc từ chối **toàn bộ chuỗi**, không tự cắt đầu vào. Trong production cần bổ sung giới hạn request body, kiểm tra breached password, quản lý Unicode và rate limiting.

```python
from dataclasses import dataclass
from enum import Enum, auto


class PasswordLengthResult(Enum):
    ACCEPTED = auto()
    TOO_SHORT = auto()
    TOO_LARGE = auto()
    INVALID_TYPE = auto()


@dataclass(frozen=True)
class PasswordLengthPolicy:
    min_code_points: int = 15
    max_utf8_bytes: int = 4096

    def validate(self) -> None:
        if self.min_code_points < 1 or self.max_utf8_bytes < 1:
            raise ValueError("Invalid password length policy")
        if self.max_utf8_bytes < self.min_code_points:
            raise ValueError("Max bytes must allow basic min-length input")


def validate_new_password_length(
    password: object, policy: PasswordLengthPolicy
) -> PasswordLengthResult:
    policy.validate()
    if not isinstance(password, str):
        return PasswordLengthResult.INVALID_TYPE

    # Không strip/lower/truncate và không tự normalize âm thầm.
    if len(password) < policy.min_code_points:
        return PasswordLengthResult.TOO_SHORT

    try:
        num_bytes = len(password.encode("utf-8"))
    except UnicodeEncodeError:
        return PasswordLengthResult.INVALID_TYPE

    if num_bytes > policy.max_utf8_bytes:
        return PasswordLengthResult.TOO_LARGE
    return PasswordLengthResult.ACCEPTED


example_policy = PasswordLengthPolicy()
assert validate_new_password_length(
    "correct-horse-example-only", example_policy
) is PasswordLengthResult.ACCEPTED
assert validate_new_password_length(
    "short", example_policy
) is PasswordLengthResult.TOO_SHORT
assert validate_new_password_length(
    "a" * 4097, example_policy
) is PasswordLengthResult.TOO_LARGE
```

**Lưu ý:** `len(password)` trong Python đếm **Unicode code point**, không phải số byte UTF-8 hoặc số grapheme người dùng nhìn thấy. Mô hình này chọn rõ hai đơn vị: minimum theo code point và maximum theo byte. Những con số 15/4096 được chọn để minh họa logic, không phải mức chuẩn buộc tất cả hệ thống dùng.

### 8.1. Cải thiện hiệu suất khi input cực lớn

Đoạn code ở trên sẽ mã hóa cả chuỗi thành UTF-8 để đếm byte. Với input cực lớn, phải có **giới hạn request body trước** khi vào code; nếu không, việc tạo một bản sao chuỗi byte có thể tiêu tốn bộ nhớ đáng kể. Có thể tối ưu thêm theo framework, nhưng không tối ưu bằng cách **cắt ngắn nội dung trước hash**.

### 8.2. Trường hợp Unicode normalization

```python
import unicodedata


composed = "\u00e9"
decomposed = "e\u0301"
assert composed != decomposed
assert len(composed) == 1
assert len(decomposed) == 2
assert unicodedata.normalize("NFC", decomposed) == composed
```

Đây là **minh họa khác biệt Unicode**, **không phải yêu cầu tự động gọi NFC trong mọi ứng dụng**. Nếu chọn chuẩn hóa, phải thống nhất nơi thực hiện, cách đếm độ dài, phiên bản xử lý và các quy tắc khi xác minh hash cũ.

## 9. Ví dụ Node.js: không nhầm String.length với byte

Trong JavaScript, `String.length` đếm **UTF-16 code units**, nên với một số emoji nó không bằng số Unicode code point. `Buffer.byteLength(password, "utf8")` cho biết số byte UTF-8; `Array.from(password).length` đếm code point nhưng không đếm grapheme cluster.

```javascript
function getPasswordLengths(password) {
  if (typeof password !== "string") {
    throw new TypeError("Password must be a string");
  }
  return {
    utf16CodeUnits: password.length,
    codePoints: Array.from(password).length,
    utf8Bytes: Buffer.byteLength(password, "utf8"),
  };
}

const info = getPasswordLengths("🔐");
console.assert(info.utf16CodeUnits === 2);
console.assert(info.codePoints === 1);
console.assert(info.utf8Bytes === 4);
```

Nếu frontend dùng `password.length >= 15` nhưng backend dùng `len(password) >= 15`, chúng có thể **bất đồng** về một mật khẩu chứa emoji. Định nghĩa chính sách ở server và kiểm thử với chuỗi Unicode mẫu; frontend chỉ nên hỗ trợ hiển thị hướng dẫn, không trở thành nguồn quyết định cuối cùng.

### 9.1. Đừng tự “làm cho số đếm khớp” bằng cách bỏ dấu

Việc xóa dấu tiếng Việt, thay emoji bằng ký tự khác hoặc ép ASCII để có con số thống nhất **làm biến đổi bí mật**. Nếu sản phẩm có yêu cầu hạn chế tập ký tự do hệ thống cũ, cần trình bày giới hạn một cách rõ ràng và thiết kế migration, không âm thầm thay dữ liệu người dùng.

## 10. Kết hợp kiểm tra độ dài với Argon2id

Sau khi mật khẩu mới đạt chính sách, dùng password KDF để tạo hash. Ví dụ Python với `argon2-cffi` (`python -m pip install argon2-cffi`):

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB, tham số minh họa
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def prepare_new_password_hash(password: str) -> str:
    result = validate_new_password_length(password, example_policy)
    if result is not PasswordLengthResult.ACCEPTED:
        raise ValueError("New password does not satisfy length policy")

    # Cần kiểm tra mật khẩu đã lộ và những policy khác ở tầng service.
    # Thư viện tự sinh salt mới, trả PHC string chứa cost và salt.
    return hasher.hash(password)


def verify_existing_password(stored_hash: str, password: str) -> bool:
    # Chỉ dùng cho định dạng Argon2 tương thích; lỗi dữ liệu/KDF
    # phải được phân loại riêng ở tầng service.
    return bool(hasher.verify(stored_hash, password))
```

Hai hàm có một khác biệt quan trọng:

- `prepare_new_password_hash` áp dụng **chính sách mới** khi tạo hoặc thay mật khẩu.
- `verify_existing_password` kiểm tra **mật khẩu của tài khoản đã tồn tại theo hash đã lưu**, không tự từ chối trước khi verify chỉ vì mật khẩu cũ ngắn hơn ngưỡng hiện tại.

Trong ứng dụng thực, `hasher.verify` có thể ném ngoại lệ khi mismatch, hash sai định dạng hoặc KDF lỗi; phải phân loại theo API thư viện thay vì bắt mọi lỗi rồi trả “mật khẩu sai”. Nếu có dữ liệu bcrypt/scrypt/PBKDF2 lịch sử, dùng verifier đúng thuật toán với allowlist và lộ trình migration.

### 10.1. Vì sao không áp dụng min length mới trước mọi lần đăng nhập?

Giả sử người dùng tạo tài khoản nhiều năm trước với mật khẩu 10 ký tự, hợp lệ theo chính sách cũ. Chính sách mới yêu cầu 15 ký tự. Nếu endpoint đăng nhập từ chối **ngay khi thấy `len(password) < 15`**, người dùng không còn cơ hội xác minh mật khẩu cũ để được hướng dẫn nâng cấp.

Thiết kế tốt hơn:

1. Cho phép **verify legacy credential theo chính sách xác thực hiện hành** và giới hạn kỹ thuật an toàn.
2. Khi mật khẩu đúng, yêu cầu người dùng **thay bằng mật khẩu mới đạt chính sách** theo luồng đã xác thực.
3. Tạo hash mới bằng KDF hiện hành với salt mới và cập nhật DB có điều kiện.
4. Với tài khoản không thể xác minh hoặc người dùng quên mật khẩu, dùng luồng reset an toàn.

**Phân biệt kích thước request bất thường với độ dài ngắn theo policy mới.** Hệ thống vẫn được phép chặn input cực lớn ở ranh giới kỹ thuật trước verify; nhưng không nên biến việc thay đổi ngưỡng tối thiểu thành một cơ chế khóa mọi account cũ không báo trước.

## 11. Độ dài trong đăng ký, đổi mật khẩu và reset

| Luồng | Giá trị cần kiểm tra theo policy mới | Điều kiện khác |
| --- | --- | --- |
| **Đăng ký** | Mật khẩu sẽ được lưu lần đầu | Kiểm tra breached list, KDF salt mới, DB unique constraint |
| **Đổi mật khẩu** | **Mật khẩu mới** | Trước đó xác minh current password hoặc step-up phù hợp; CAS chống ghi đè |
| **Đặt lại mật khẩu** | **Mật khẩu mới** | Reset token có thời hạn, đúng account, chỉ dùng một lần; consume và ghi hash cùng transaction |
| **Đăng nhập tài khoản hiện hữu** | Giới hạn kích thước đầu vào an toàn; không áp đặt lại min length mới như bước tạo password | Verify theo hash và scheme đã lưu, MFA/rate limiting; lên kế hoạch nâng cấp khi cần |
| **Thêm password cho account SSO/passkey** | Password mới nếu chính sách cho phép thiết lập | Xác thực lại bằng cơ chế phù hợp; không yêu cầu “mật khẩu cũ” chưa tồn tại |

### 11.1. Đổi mật khẩu

Với người đang đăng nhập, phải **xác minh mật khẩu hiện tại** (hoặc bước xác thực lại được chính sách phê duyệt) trước khi thay đổi. Không áp dụng min length mới cho **mật khẩu hiện tại trước verify**, vì người dùng có thể đang sử dụng credential hợp lệ theo chính sách cũ. Chỉ áp dụng min length mới cho **mật khẩu thay thế**.

Sau khi kiểm tra, hash mật khẩu mới với salt mới, lưu đúng encoded hash và tăng credential version bằng **compare-and-swap** để chống yêu cầu đổi song song. Không log mật khẩu cũ/mới để phân tích độ dài.

### 11.2. Reset mật khẩu

Người dùng quên mật khẩu hiện tại cần dùng một **luồng khôi phục khác**. Token reset phải khó đoán, hết hạn, có scope và **one-time use**. Nếu mật khẩu mới quá ngắn hoặc quá dài, trả hướng dẫn rõ ràng nhưng **không được tiêu thụ token như một lần reset thành công**.

Chỉ sau khi tất cả kiểm tra và hash KDF hoàn tất mới cập nhật password hash, tiêu thụ token và thay đổi phiên bản credential trong một transaction nhất quán. Khi DB chưa xác nhận commit, không tự tuyên bố đặt lại thành công.

### 11.3. Có nên buộc đổi theo định kỳ?

Độ dài và chất lượng mật khẩu không tự nhiên xấu đi sau đúng 30/60/90 ngày. Việc bắt đổi theo lịch cứng có thể khiến người dùng thêm số tháng hoặc năm, tạo những chuỗi dự đoán được. Có lý do **cụ thể** để buộc đổi khi có bằng chứng bí mật bị lộ, tài khoản bị xâm nhập hoặc chính sách/rủi ro yêu cầu; không cần xem thay đổi định kỳ là thay thế cho độ dài, kiểm tra breached password và MFA.

## 12. Độ dài và giới hạn tải của KDF

Độ dài input có thể tác động đến giai đoạn parse, encoding, normalization, so khớp danh sách lộ và đôi khi đường xử lý của thư viện. Ngoài ra Argon2id/scrypt còn có **chi phí RAM/CPU theo tham số được cấu hình**, độc lập với việc người dùng chọn mật khẩu 20 hay 40 ký tự trong nhiều trường hợp.

Một cấu hình Argon2id minh họa:

```text
memory_cost = 65536 KiB (~64 MiB)
time_cost   = 3
parallelism = 1
```

Nếu 16 phép hash đồng thời dùng cấu hình này, riêng ngân sách bộ nhớ làm việc theo tham số gần bằng:

\[
16\times64\ \text{MiB}=1024\ \text{MiB}=1\ \text{GiB}.
\]

Đây là **phép tính minh họa**; tổng RAM thực tế còn có overhead của runtime, request, connection pool và hệ thống khác. Không lấy số trên làm hướng dẫn tham số mặc định: phải benchmark trên môi trường triển khai và đánh giá số request đồng thời.

### 12.1. Ba lớp phòng vệ trước DoS

1. **Giới hạn đầu vào:** HTTP body, kích thước mật khẩu theo byte, thời gian parse và bộ nhớ cấp phát.
2. **Giới hạn tốc độ:** rate limit/backoff theo actor/account/nguồn với chính sách chống account enumeration.
3. **Giới hạn concurrency:** semaphore/admission control cho số tác vụ KDF đồng thời, có timeout và nguồn tài nguyên dự phòng phù hợp.

Không giải quyết quá tải bằng cách lưu SHA-256 thuần thay cho Argon2id, hoặc chấp nhận mật khẩu yếu khi KDF hết RAM. Nếu không thể tạo/verify hash đáng tin cậy, phải **fail closed** và phân biệt lỗi vận hành với mật khẩu sai.

### 12.2. Lưu ý về giới hạn do thư viện và framework

Ngay cả khi policy cho phép nhiều ký tự, thư viện khác có thể áp dụng giới hạn riêng: bcrypt khoảng 72 byte ở nhiều triển khai; framework có thể giới hạn HTTP body, database column hoặc input field; driver có thể cắt text sai nếu schema thiết kế quá ngắn. Cần **kiểm thử end-to-end** từ UI qua API, hashing, DB và verify, không chỉ xem kết quả của `len(password)` trong một helper.

## 13. Thông báo lỗi và trải nghiệm người dùng

Thông báo nên giúp người dùng hiểu **đơn vị và điều kiện độ dài** mà không tiết lộ giá trị mật khẩu:

| Trường hợp | Phản hồi hữu ích |
| --- | --- |
| Mật khẩu mới dưới ngưỡng | “Mật khẩu cần dài hơn. Hãy dùng một cụm từ dài hoặc mật khẩu do trình quản lý tạo.” |
| Mật khẩu vượt giới hạn kỹ thuật | “Mật khẩu vượt quá kích thước được hỗ trợ. Vui lòng chọn chuỗi ngắn hơn.” |
| Mật khẩu nằm trong danh sách lộ | “Mật khẩu này đã được ghi nhận là không an toàn; hãy chọn mật khẩu khác chưa dùng ở nơi khác.” |
| Mật khẩu hiện tại không khớp | “Không thể xác minh mật khẩu hiện tại.” |
| Dịch vụ KDF/DB không hoạt động | “Tạm thời không thể thực hiện thao tác. Vui lòng thử lại sau.” |

Nếu hệ thống chọn một quy tắc độ dài cụ thể, UI nên công bố **ngưỡng tương ứng** một cách nhất quán; các câu trên chỉ là ví dụ nội dung. **Không** hiện nguyên mật khẩu trong lỗi, toast, analytics hoặc exception. Với đăng nhập, phản hồi phải tránh lộ tài khoản tồn tại hay không qua nội dung, mã HTTP và thời gian.

### 13.1. Hỗ trợ password manager và thao tác paste

Chính sách tốt nên cho phép paste và autofill để người dùng dùng password manager. Cấm paste, buộc gõ thủ công hoặc yêu cầu ký tự đặc biệt một cách máy móc có thể làm tăng lỗi nhập và tạo động cơ sử dụng lại mật khẩu.

### 13.2. Cảnh báo Caps Lock và hiển thị mật khẩu

UI có thể hỗ trợ nút hiển thị/ẩn mật khẩu và cảnh báo Caps Lock phù hợp, nhưng không ghi lại nội dung ô mật khẩu hoặc tự gửi giá trị này vào telemetry. Những hỗ trợ này cải thiện khả năng nhập đúng bí mật dài mà không thay thế xác minh phía máy chủ.

## 14. Quy tắc độ dài và xử lý dữ liệu legacy

Hệ thống từng dùng MD5, SHA-1 hoặc bcrypt có thể có mật khẩu ngắn, giới hạn input cũ hoặc quy tắc biến đổi khác. Khi nâng cấp, phải giải quyết **hai chiều tương thích**:

1. **Xác minh mật khẩu hiện tại** theo format thật sự đã lưu và thuộc danh sách được cho phép trong giai đoạn migration.
2. **Tạo mật khẩu mới** theo chính sách hiện hành, password KDF được duyệt, salt riêng và work factor được benchmark.

Một quy tắc migration thực tế:

```mermaid
flowchart TD
    A[Người dùng đăng nhập bằng mật khẩu hiện tại] --> B[Giới hạn kích thước request và rate limit]
    B --> C[Đọc hash và scheme hiện hữu]
    C --> D{Có verifier legacy được phép?}
    D -->|Không| E[Recovery/reset theo chính sách]
    D -->|Có| F[Verify nguyên tắc cũ an toàn]
    F --> G{Mật khẩu khớp?}
    G -->|Không| H[Từ chối xác thực]
    G -->|Lỗi hệ thống| I[Fail closed và báo mã lỗi nội bộ]
    G -->|Có| J{Mật khẩu cần nâng cấp policy?}
    J -->|Có| K[Yêu cầu mật khẩu mới đủ dài, không bị lộ]
    K --> L[Argon2id hash mới với salt và cost hiện hành]
    L --> M[Cập nhật có điều kiện]
    J -->|Không| N[Kiểm tra MFA/account rồi cấp phiên]
    M --> N
```

Một số account có hash bcrypt cũ và mật khẩu nhiều byte đã từng bị **cắt ngắn**. Không nên cố giả định toàn bộ mật khẩu đã được xác minh nếu chỉ có 72 byte đầu được đưa vào bcrypt; đánh giá rủi ro, di trú/reset và thông báo phù hợp. Không biến độ dài “khớp” theo cắt ngắn thành bằng chứng chắc chắn chủ tài khoản biết toàn bộ bí mật mà họ từng nhập.

### 14.1. Cập nhật metadata không đồng nghĩa nâng cấp bảo mật

Không đổi `$2b$` thành `$argon2id$` hoặc nâng `m/t` bằng cách sửa chuỗi hash trong DB. Hash mới phải được tạo từ **mật khẩu vừa được xác minh và được chọn theo policy mới**; cập nhật bằng transaction/CAS để không ghi đè một lần đổi đồng thời.

### 14.2. Giới hạn cột DB chứa hash không phải giới hạn mật khẩu

Một cột `VARCHAR(60)` có thể đủ cho nhiều bcrypt encoded hash nhưng không đủ cho Argon2id PHC string dài hơn. Đừng nhầm **độ dài mật khẩu nhập** với **độ dài chuỗi encoded hash**. Schema/ORM phải hỗ trợ hash tự mô tả với thuật toán, cost, salt và digest; không âm thầm cắt chuỗi DB vì thiết kế cũ.

## 15. Kiểm thử chính sách độ dài

Một bộ kiểm thử tốt cần kiểm tra cả **ranh giới**, **Unicode**, **legacy verification** và **tính nhất quán giữa các luồng**:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Mật khẩu có độ dài bằng `min - 1` | Bị từ chối khi **tạo mới**, không ghi hash |
| Mật khẩu có độ dài đúng `min` | Vượt bước kiểm tra độ dài; còn phải qua policy khác |
| Mật khẩu dài hơn `min` | Được xét bình thường, không bị cắt |
| Chuỗi Unicode dựng sẵn/tổ hợp | Kết quả theo chính sách Unicode đã chọn và nhất quán |
| Emoji chiếm nhiều byte | Min/Max tính đúng đơn vị; không lấy UTF-16 code units nhầm với code points |
| Chuỗi có khoảng trắng đầu/cuối | Không tự trim rồi đổi mật khẩu |
| Độ dài byte đúng ngưỡng tối đa | Được xét đầy đủ theo policy |
| Độ dài byte vượt ngưỡng tối đa | Từ chối rõ; **không hash phần đầu** |
| Password manager tạo mật khẩu dài | Form, API, hash và DB xử lý nguyên vẹn |
| Bcrypt input vượt 72 byte | Hành vi được xác định theo thư viện/migration, không truncate âm thầm trong app |
| Tài khoản legacy với mật khẩu dưới `min` mới | Vẫn có luồng verify/migrate/reset an toàn, không chặn vô cớ |
| Password mới bị phát hiện đã lộ | Từ chối dù đủ dài |
| KDF hết RAM | Không fallback hash nhanh; phân loại lỗi hệ thống |
| Request body cực lớn | Bị chặn trước KDF; không log toàn bộ payload |
| Hai yêu cầu đổi mật khẩu đồng thời | CAS ngăn ghi đè credential mới |

### 15.1. Unit test cho ngưỡng minh họa

```python
def test_password_length_boundaries() -> None:
    p = PasswordLengthPolicy(min_code_points=15, max_utf8_bytes=4096)

    assert validate_new_password_length(
        "a" * 14, p
    ) is PasswordLengthResult.TOO_SHORT

    assert validate_new_password_length(
        "a" * 15, p
    ) is PasswordLengthResult.ACCEPTED

    assert validate_new_password_length(
        "x" * 4096, p
    ) is PasswordLengthResult.ACCEPTED

    assert validate_new_password_length(
        "x" * 4097, p
    ) is PasswordLengthResult.TOO_LARGE

    # 15 emoji: 15 code points nhưng 60 byte UTF-8.
    assert validate_new_password_length(
        "🔐" * 15, p
    ) is PasswordLengthResult.ACCEPTED

    assert validate_new_password_length(
        None, p
    ) is PasswordLengthResult.INVALID_TYPE
```

### 15.2. Kiểm thử end-to-end quan trọng hơn một hàm helper

Một mật khẩu có thể qua `validate_new_password_length` nhưng thất bại khi đi qua frontend, JSON serializer, ORM hoặc thư viện hashing. Trong integration test:

1. Tạo mật khẩu thử nghiệm **không phải bí mật thật** ở các mốc boundary.
2. Gửi qua toàn bộ luồng đăng ký/đổi/reset.
3. Xác minh encoded hash được lưu **nguyên vẹn** và login bằng mật khẩu gốc thành công.
4. Xác nhận hai mật khẩu khác nhau ở **ký tự cuối** phải được hệ thống xử lý đúng, không bị cắt như nhau.
5. Kiểm tra rằng dữ liệu mật khẩu và hash không xuất hiện trong log, trace, URL, telemetry hoặc thông báo lỗi.

Nếu test thực hiện nhiều phép Argon2id, phải đặt giới hạn đồng thời và môi trường kiểm soát, không thử gây OOM thật trên production.

## 16. Tình huống thực hành

### Tình huống A: “Cứ đủ 8 ký tự là mạnh”

Một ứng dụng cho mọi tài khoản chỉ cần 8 ký tự và không kiểm tra mật khẩu đã lộ. Nhóm kết luận độ dài này đủ vì đã dùng Argon2id.

**Phân tích:** Hash mạnh làm mỗi phép thử ngoại tuyến tốn chi phí, nhưng mật khẩu phổ biến vẫn bị đoán sớm. Cần xem lại chính sách tối thiểu theo phương thức xác thực/chuẩn được áp dụng, hỗ trợ mật khẩu dài và kiểm tra mật khẩu lộ, không chỉ dựa vào thuật toán KDF.

### Tình huống B: passphrase bị cắt còn 20 ký tự

Giao diện cho nhập passphrase dài nhưng backend tự giữ 20 ký tự đầu và hash phần đó để “tránh quá tải”.

**Phân tích:** Cắt ngắn làm nhiều mật khẩu khác nhau có cùng phần đầu được xem như một; người dùng tưởng phần cuối tăng bảo vệ nhưng không được kiểm tra. Phải chấp nhận nguyên vẹn hoặc từ chối rõ ràng nếu vượt giới hạn kỹ thuật hợp lý.

### Tình huống C: bcrypt 72 byte với mật khẩu tiếng Việt

Một hệ thống cũ dùng bcrypt và đặt `max_length = 72` theo số ký tự Unicode. Người dùng tạo mật khẩu 50 ký tự có dấu, khiến byte UTF-8 có thể vượt 72.

**Phân tích:** Giới hạn bcrypt lịch sử thường tính **byte**, không phải số ký tự. Cần xác minh hành vi thư viện, không cho phép cắt ngắn âm thầm và có kế hoạch di trú sang thuật toán xử lý password dài rõ ràng hơn.

### Tình huống D: chính sách mới khóa tài khoản cũ

Ứng dụng nâng độ dài tối thiểu từ 10 lên 15. Bộ xác minh đăng nhập kiểm tra min length mới trước khi gọi thư viện verify, nên tất cả tài khoản cũ 10 ký tự bị từ chối.

**Phân tích:** Min length mới phải áp dụng cho **mật khẩu mới được chọn**. Tài khoản cũ cần một lộ trình verify phù hợp, yêu cầu nâng cấp sau xác thực hoặc reset; không tự kết luận mật khẩu cũ sai chỉ vì thiếu ký tự theo policy mới.

### Tình huống E: JavaScript và Python đếm khác nhau

Frontend dùng `String.length` để yêu cầu 15 ký tự, còn backend Python dùng `len(password)`. Một mật khẩu chứa emoji tạo ra hai kết quả.

**Phân tích:** JavaScript đếm UTF-16 code units; Python thường đếm Unicode code points. Cần thống nhất đơn vị đo, thông điệp và test; backend vẫn là nơi quyết định.

### Tình huống F: mật khẩu rất dài gây nghẽn dịch vụ

Endpoint đăng ký cho phép gửi request body không giới hạn và chạy nhiều phép Argon2id song song trên các chuỗi hàng chục MiB.

**Phân tích:** Không giới hạn input gây cạn RAM/CPU ngay cả khi mật khẩu đã chọn mạnh. Cần giới hạn body và byte UTF-8, rate limit, KDF concurrency/admission và chính sách lỗi. Không giảm độ mạnh KDF hoặc cắt ngắn bí mật để “chữa cháy”.

### Tình huống G: passphrase dài nhưng bị lộ

Người dùng chọn một câu dài nổi tiếng xuất hiện trong danh sách mật khẩu đã lộ. Ứng dụng chỉ kiểm tra độ dài nên chấp nhận.

**Phân tích:** Độ dài không chứng minh tính bất ngờ. Nên từ chối mật khẩu có match trong danh sách lộ đáng tin cậy, khuyến khích passphrase tạo bằng các từ **được chọn ngẫu nhiên** hoặc mật khẩu riêng do password manager sinh.

## 17. Checklist triển khai quy tắc độ dài

- [ ] Xác định độ dài tối thiểu dựa trên **mô hình xác thực và chuẩn áp dụng**, không copy một ngưỡng ví dụ không có căn cứ.
- [ ] Hỗ trợ mật khẩu/passphrase **dài**, tối thiểu đáp ứng yêu cầu khả năng hỗ trợ của tiêu chuẩn; không đặt trần ngắn tùy tiện.
- [ ] Có giới hạn **kích thước byte kỹ thuật** để chống DoS, kiểm tra trước KDF và không cắt ngắn âm thầm.
- [ ] Nêu rõ đơn vị đo: byte UTF-8, Unicode code point, grapheme cluster hay code unit; frontend/backend nhất quán.
- [ ] Có chính sách Unicode normalization rõ nếu áp dụng, kiểm thử mật khẩu có dấu tiếng Việt và emoji.
- [ ] Không tự `trim`, `lower`, bỏ dấu hoặc rút gọn mật khẩu.
- [ ] Đánh giá **bcrypt ~72 byte** theo đúng thư viện/version; không dùng truncation làm “quy tắc độ dài” ẩn.
- [ ] Kết hợp kiểm tra **mật khẩu phổ biến/đã lộ**, không ép nhiều nhóm ký tự máy móc gây biến thể dễ đoán.
- [ ] Hỗ trợ paste, autofill, password manager và passphrase; không bắt buộc gõ thủ công.
- [ ] Mật khẩu mới luôn được băm bằng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp với **salt riêng**, work factor và định dạng lưu trữ tự mô tả.
- [ ] Quy tắc min length mới áp dụng cho **lúc tạo/thay mật khẩu**, không phá luồng xác minh các bản ghi legacy trước khi migration.
- [ ] Có giới hạn tốc độ và **concurrency** cho KDF, không fallback MD5/SHA-256 khi quá tải.
- [ ] Đăng ký/đổi/reset xác minh đầy đủ trước commit; đổi mật khẩu dùng current-password step-up/CAS, reset token có one-time use.
- [ ] Không log mật khẩu, digest tra cứu, encoded hash hoặc reset token; giám sát lỗi theo mã sự kiện an toàn.
- [ ] Kiểm thử min/max boundary, Unicode, byte length, trailing spaces, password manager, bcrypt truncation, legacy login, KDF failures và DB storage.

**Kết luận:** **Quy tắc độ dài** không phải một công thức “càng dài càng tốt” tách biệt khỏi cách người dùng tạo mật khẩu và cách hệ thống vận hành. Chính sách hiệu quả đặt một **ngưỡng tối thiểu phù hợp**, hỗ trợ **mật khẩu dài và độc nhất**, không cắt ngắn, có giới hạn kích thước kỹ thuật và nhất quán với Unicode. Kết hợp điều đó với **kiểm tra mật khẩu đã lộ, Argon2id/scrypt/bcrypt/PBKDF2, salt riêng, work factor, rate limiting và quy trình đổi/reset an toàn** mới giúp giảm rủi ro dò đoán mật khẩu cả trực tuyến lẫn ngoại tuyến.
