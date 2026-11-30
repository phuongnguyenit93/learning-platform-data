# Breached password

**Breached password** là mật khẩu đã xuất hiện trong dữ liệu bị rò rỉ, bị công khai hoặc được ghi nhận trong các tập dữ liệu mật khẩu bị xâm phạm. Một mật khẩu có thể dài, chứa nhiều loại ký tự và vẫn **không còn phù hợp để sử dụng** nếu kẻ tấn công đã biết chính xác chuỗi đó. Trong quản lý mật khẩu, việc đánh giá “mật khẩu mạnh” vì thế không chỉ dựa vào độ dài hay độ phức tạp hình thức, mà còn xét mật khẩu có nằm trong **danh sách đã bị lộ** hay không.

Bài **“Breached password”** thuộc chương **Mật khẩu bị lộ** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là phân biệt mật khẩu bị lộ với hash mật khẩu bị đánh cắp, hiểu các kiểu tấn công tận dụng mật khẩu lộ, thực hiện **breached-password screening** an toàn tại đăng ký/đổi/đặt lại mật khẩu và phối hợp kiểm tra này với **Argon2id, bcrypt, scrypt, PBKDF2**, salt, work factor và phòng vệ đăng nhập.

> **Điểm cần nhớ:** Một mật khẩu xuất hiện trong dữ liệu rò rỉ nên được coi là **không còn an toàn để chọn làm mật khẩu mới**. Ngược lại, kết quả “không tìm thấy trong danh sách” **không chứng minh** mật khẩu chưa từng bị lộ hoặc đủ khó đoán. Kiểm tra mật khẩu lộ là **một lớp bảo vệ bổ sung**, không thay thế password hashing chuyên dụng.

## 1. Hiểu đúng thuật ngữ “breached password”

Có ít nhất ba tình huống dễ bị gộp nhầm:

1. **Mật khẩu bản rõ bị lộ:** một tập dữ liệu có chứa chuỗi mật khẩu thực tế. Đối thủ có thể dùng ngay chuỗi này để thử đăng nhập ở nhiều dịch vụ.
2. **Hash mật khẩu bị đánh cắp:** cơ sở dữ liệu xác thực lộ các hash (thường kèm salt và tham số). Đối thủ chưa chắc biết mật khẩu gốc; họ có thể thử ứng viên **ngoại tuyến** theo thuật toán của bản ghi.
3. **Thông tin tài khoản bị lộ nhưng không có mật khẩu:** email, username hoặc thông tin định danh xuất hiện trong một sự cố. Sự kiện này đáng quan tâm, nhưng **không tự chứng minh mật khẩu của tài khoản đó đã bị lộ**.

Một mật khẩu có trong danh sách lộ **không nhất thiết chứng minh tài khoản hiện tại đã bị xâm nhập**. Nó chứng minh rằng chuỗi bí mật đó không còn đủ tính bí mật để tin cậy làm mật khẩu mới. Các thông báo và xử lý sự cố cần phân biệt bằng chứng nào đã có.

### 1.1. Vì sao mật khẩu bị lộ nguy hiểm dù trông phức tạp?

Giả sử một người dùng đặt chuỗi `R3d!Planet-2024` làm mật khẩu. Nhìn bề ngoài, chuỗi có chữ hoa, chữ thường, số và ký tự đặc biệt. Nhưng nếu nó xuất hiện trong một tập dữ liệu mật khẩu bị lộ, đối thủ có thể đưa **đúng chuỗi đó** vào tập ứng viên ưu tiên và thử rất sớm.

Các mẫu dễ nhớ như `Company@2026!` hoặc thay chữ `a` bằng `@` không tự tạo đủ entropy. Độ phức tạp theo quy tắc ký tự và **khả năng đoán được thực tế** là hai khái niệm khác nhau.

### 1.2. Bảng so sánh

| Tình huống | Đối thủ biết gì? | Rủi ro chính | Phản ứng điển hình |
| --- | --- | --- | --- |
| Mật khẩu xuất hiện trong danh sách lộ | Ít nhất một chuỗi mật khẩu đã biết | Dùng chuỗi đó để đoán/credential stuffing | Không chấp nhận chuỗi này làm mật khẩu mới; khuyến nghị đổi nếu đang dùng |
| Hash có salt của một dịch vụ bị lộ | Hash, salt, metadata; chưa chắc biết mật khẩu | Offline guessing bằng KDF tương ứng | Đánh giá sự cố, có thể buộc reset và củng cố hashing |
| Email có trong dữ liệu rò rỉ | Định danh hoặc thông tin hồ sơ | Phishing, nhắm mục tiêu, credential stuffing | Cảnh báo phù hợp, MFA, giám sát; không suy luận mật khẩu đã lộ nếu thiếu bằng chứng |
| Đăng nhập thành công bất thường | Dấu hiệu tài khoản có thể đã bị chiếm | Truy cập trái phép dù hash DB chưa lộ | Điều tra, thu hồi phiên/token, xác thực lại và đổi bí mật |

## 2. Kẻ tấn công sử dụng mật khẩu bị lộ như thế nào?

Mật khẩu bị lộ tạo ra rủi ro trên **hai bề mặt tấn công khác nhau**.

### 2.1. Credential stuffing: dùng lại cặp thông tin xác thực

Trong **credential stuffing**, đối thủ thử các cặp `email/username + password` đã từng bị lộ ở dịch vụ khác. Nếu người dùng tái sử dụng cùng mật khẩu, một sự cố của dịch vụ A có thể dẫn đến truy cập trái phép ở dịch vụ B dù B không bị đánh cắp database.

```mermaid
flowchart TD
    A[Dữ liệu đăng nhập bị lộ ở dịch vụ A] --> B[Đối thủ có cặp username + password]
    B --> C[Thử trên dịch vụ B]
    C --> D{Người dùng có tái sử dụng mật khẩu?}
    D -->|Có| E[Nguy cơ đăng nhập trái phép]
    D -->|Không| F[Cặp bí mật không khớp]
    E --> G[Cần MFA, giám sát và kiểm soát đăng nhập]
```

**Dùng mật khẩu riêng cho từng dịch vụ** là biện pháp nền tảng chống lan truyền rủi ro. Password manager có thể tạo và lưu các mật khẩu ngẫu nhiên, độc lập; passkey và MFA cũng giảm phụ thuộc vào một mật khẩu đơn lẻ theo thiết kế phù hợp.

### 2.2. Password spraying và dò đoán ưu tiên

Trong **password spraying**, đối thủ thử một số mật khẩu phổ biến trên nhiều tài khoản thay vì thử nhiều mật khẩu liên tiếp với một tài khoản. Các mật khẩu đã lộ thường là ứng viên hấp dẫn vì chúng phản ánh cách người thật lựa chọn mật khẩu.

**Điểm phòng vệ:** rate limiting theo nhiều tín hiệu, phát hiện hành vi bất thường, MFA, hạn chế enumeration và danh sách từ chối mật khẩu yếu/lộ. Khóa cứng tài khoản sau quá ít lần thử có thể bị đối thủ lợi dụng để gây từ chối dịch vụ, nên cần chính sách cân bằng.

### 2.3. Offline cracking sau khi lộ bảng hash

Nếu đối thủ có bản sao database chứa password hash, họ có thể thử ứng viên mà không cần gửi request tới API đăng nhập:

```text
Một bản ghi bị lộ:
  scheme    = argon2id
  salt      = S
  params    = m, t, p
  digest    = H

Với mỗi password_candidate trong danh sách ứng viên:
  tính Argon2id(password_candidate, S, m, t, p)
  so kết quả với H theo thuật toán/format tương ứng
```

Salt ngẫu nhiên riêng khiến kết quả tính sẵn cho bản ghi này khó dùng lại cho bản ghi khác. **Argon2id/scrypt** tạo yêu cầu tính toán và bộ nhớ; **bcrypt/PBKDF2** cũng có tham số chi phí, nhưng khác đặc tính memory hardness. Tuy nhiên, nếu mật khẩu đã nằm ở đầu danh sách ứng viên, chỉ vài lần thử có thể đủ, bất kể thuật toán mạnh đến đâu.

**Breached-password screening** nhằm giảm khả năng người dùng chọn các mật khẩu mà đối thủ thường biết hoặc thử sớm. **Password hashing** nhằm làm **mỗi lần thử** tốn tài nguyên hơn. Đây là **hai lớp kiểm soát bổ sung nhau**, không thay thế lẫn nhau.

## 3. Không đồng nhất breached-password screening với password hashing

| Câu hỏi | Kiểm tra mật khẩu lộ | Lưu và xác minh password hash |
| --- | --- | --- |
| Mục tiêu | Từ chối/đánh giá chuỗi mật khẩu đã xuất hiện trong corpus lộ | Không lưu bản rõ, tăng chi phí đoán ngoại tuyến |
| Thời điểm thường dùng | Đăng ký, đổi mật khẩu, reset; đôi khi khi người dùng nhập mật khẩu hợp lệ để đăng nhập | Mọi lần tạo hash và xác minh mật khẩu |
| Dữ liệu đầu vào | Mật khẩu người dùng **đang được xử lý** | Mật khẩu + salt + tham số cost |
| Cơ chế | Đối chiếu với tập dữ liệu hoặc dịch vụ kiểm tra phù hợp | Argon2id, scrypt, bcrypt, PBKDF2 |
| Salt | Không nhất thiết trong fingerprint phục vụ lookup | **Bắt buộc có salt riêng** trong thiết kế password storage |
| Có tự bảo vệ nếu hash DB lộ không? | Không | KDF giúp tăng chi phí tấn công; mật khẩu yếu vẫn có thể bị đoán |
| Có chứng minh mật khẩu an toàn tuyệt đối không? | Không | Không; còn phụ thuộc entropy, work factor và vận hành |

Đừng coi một kết quả “không tìm thấy trong tập lộ” là lý do cho phép lưu mật khẩu bằng `SHA256(password)`. SHA-256 thuần là hàm băm **quá nhanh** cho mật khẩu do con người chọn. Ngược lại, salt và Argon2id tốt cũng không làm chuỗi đã biết rộng rãi trở lại bí mật.

## 4. Kiểm tra mật khẩu lộ ở những điểm nào?

### 4.1. Đăng ký tài khoản

Trước khi lưu mật khẩu mới, kiểm tra các điều kiện đầu vào cần thiết:

1. Kiểm tra request, giới hạn kích thước và áp dụng rate limit.
2. Kiểm tra chính sách mật khẩu hợp lý: độ dài, tính hợp lệ, xử lý Unicode nhất quán.
3. **Kiểm tra mật khẩu có nằm trong danh sách lộ hoặc tập mật khẩu phổ biến bị cấm hay không**.
4. Nếu mật khẩu không phù hợp, **từ chối tạo tài khoản với mật khẩu đó**; cung cấp hướng dẫn dễ hiểu, không tiết lộ dữ liệu nhạy cảm.
5. Nếu đạt chính sách, tạo hash bằng **password KDF chuyên dụng** với salt mới và work factor hiện hành, rồi lưu **encoded hash**, không lưu bản rõ.

Có thể thực hiện screening **trước phép Argon2id nặng** để giảm RAM/CPU đối với mật khẩu bị từ chối; tuy nhiên không được biến endpoint thành API kiểm tra mật khẩu miễn phí không giới hạn. Vẫn phải áp dụng kiểm soát lạm dụng và không log giá trị vừa kiểm tra.

### 4.2. Đổi mật khẩu

Sau khi người dùng **xác minh mật khẩu hiện tại** hoặc thực hiện reauthentication theo chính sách, kiểm tra **mật khẩu mới** trước khi hash/lưu. Nếu mật khẩu mới bị từ chối vì đã lộ, **hash hiện tại và các phiên bản credential phải giữ nguyên**.

Không dùng kết quả screening cho mật khẩu mới để kết luận mật khẩu hiện tại sai hay đúng. Hai phép kiểm tra phục vụ hai mục tiêu khác nhau.

### 4.3. Đặt lại mật khẩu

Token reset phải khó đoán, còn hiệu lực, đúng account/purpose và **chỉ dùng một lần**. Mật khẩu mới được screening trước khi tạo hash và commit reset. Nếu mật khẩu mới không đạt chính sách, **không tiêu thụ token như một lần reset hoàn tất**.

Việc tiêu thụ token và ghi credential mới vẫn phải nguyên tử để tránh replay/race. Không gửi mật khẩu mới qua email hoặc ghi vào reset logs.

### 4.4. Khi người dùng đăng nhập

Một số hệ thống muốn đánh giá mật khẩu hiện hành đã bị lộ. Chỉ **khi người dùng vừa nhập mật khẩu và verify thành công**, hệ thống mới có sẵn bản rõ trong phạm vi xử lý ngắn để làm một phép screening bổ sung. Không thể lấy lại mật khẩu gốc từ hash trong DB để quét toàn bộ account offline.

Nếu phát hiện mật khẩu đang dùng nằm trong corpus lộ, có thể yêu cầu người dùng cập nhật mật khẩu, kích hoạt MFA hoặc áp dụng chính sách rủi ro. Cần thiết kế rõ khả năng trì hoãn/giới hạn truy cập, UX và ứng phó trường hợp dịch vụ screening không khả dụng; **không tự ghi đè hash khi chưa có mật khẩu mới hợp lệ**.

### 4.5. Kiểm tra định kỳ hàng loạt có giới hạn gì?

Bạn **không thể** lấy các hash Argon2id được lưu rồi suy ra mật khẩu bản rõ để tìm trong danh sách. Đó là lý do password hashing một chiều được sử dụng. Một số dịch vụ có thể cung cấp tín hiệu rủi ro cho **định danh hoặc sự cố tài khoản**, nhưng kết quả đó khác kiểm tra trực tiếp một mật khẩu cụ thể. Không nên tuyên bố đã rà soát toàn bộ mật khẩu hiện hành nếu hệ thống chỉ rà soát email trong dữ liệu rò rỉ.

## 5. Nguồn dữ liệu mật khẩu lộ và độ tin cậy

Có nhiều cách thu thập tập mật khẩu không nên cho phép sử dụng: corpus từ sự cố công khai, danh sách mật khẩu thường gặp, dữ liệu do đơn vị chuyên trách cung cấp hoặc dịch vụ tra cứu. Mỗi nguồn có phạm vi, độ cập nhật và điều kiện sử dụng khác nhau.

| Nguồn/cách triển khai | Ưu điểm | Giới hạn và rủi ro |
| --- | --- | --- |
| **Danh sách cấm nội bộ** gồm mật khẩu phổ biến/lộ | Tra cứu không phải gửi giá trị mật khẩu ra ngoài; kiểm soát độ trễ | Phải cập nhật, quản lý dung lượng và nguồn dữ liệu |
| **Tập fingerprint hash ngoại tuyến** của mật khẩu lộ | Có thể so sánh từ hash tra cứu, giảm quản lý bản rõ của corpus | Fingerprint của mật khẩu yếu vẫn có thể bị đoán; phải bảo vệ dữ liệu và giấy phép |
| **Dịch vụ tra cứu có cơ chế giảm tiết lộ**, ví dụ k-anonymity theo tiền tố hash | Corpus lớn được cập nhật bởi nhà cung cấp, không cần gửi mật khẩu bản rõ | Có phụ thuộc mạng và bên thứ ba; tiền tố hash vẫn là dữ liệu được gửi đi |
| **Tín hiệu sự cố theo account/email** | Hỗ trợ cảnh báo người dùng và điều tra | Không chứng minh một mật khẩu cụ thể đang được sử dụng đã lộ |

**Sự vắng mặt trong một corpus không có nghĩa mật khẩu chưa từng lộ.** Bộ dữ liệu có thể thiếu sự cố chưa được công khai, chưa được nhập, bị loại do chất lượng hoặc dùng quy tắc xử lý khác. Cũng có thể một mật khẩu chưa lộ nhưng vẫn rất dễ đoán.

### 5.1. “Số lần xuất hiện” có ý nghĩa gì?

Một số dịch vụ trả về số lần một chuỗi xuất hiện trong corpus. Con số này giúp đánh giá mức phổ biến **trong dữ liệu dịch vụ đã thu thập**, không phải tần suất sử dụng thật trên toàn Internet và cũng không chứng minh tài khoản hiện tại bị chiếm.

Chính sách có thể từ chối **bất kỳ mật khẩu nào có match đáng tin cậy** thay vì cho phép mật khẩu xuất hiện ít lần. Một kết quả xuất hiện `1` lần trong danh sách vẫn là tín hiệu nó không còn bí mật. Với dữ liệu có hàng giả/padding, cần phân biệt **count = 0** không phải một lần xuất hiện thật.

### 5.2. Không thu thập dữ liệu lộ bất hợp pháp hoặc thiếu kiểm soát

Không cần xây một kho mật khẩu bản rõ khổng lồ bằng cách tự tìm kiếm tài liệu đánh cắp không rõ nguồn. Hãy chọn nguồn có quyền sử dụng phù hợp, có chính sách bảo mật dữ liệu, kiểm tra provenance và quy trình cập nhật. Nếu lưu fingerprint/corpus nội bộ, áp dụng quyền truy cập tối thiểu, không dùng nó cho mục đích khác và kiểm soát sao chép.

## 6. K-anonymity theo tiền tố hash: ý tưởng và ranh giới riêng tư

Một phương pháp phổ biến để giảm việc phải gửi mật khẩu bản rõ lên dịch vụ kiểm tra là **range query** dựa trên tiền tố của fingerprint. Ví dụ một cơ chế tra cứu dùng **SHA-1** như sau:

1. Ứng dụng tạo **SHA-1 của mật khẩu đang kiểm tra trong bộ nhớ**, theo định dạng byte đã quy định.
2. Biểu diễn kết quả thành **40 ký tự hex**.
3. Chỉ gửi **5 ký tự hex đầu tiên** (`prefix`) cho endpoint tra cứu.
4. Dịch vụ trả về tập **35 ký tự hex suffix** tương ứng với prefix đó, cùng số lần xuất hiện.
5. Ứng dụng so **35 ký tự còn lại** của SHA-1 ở phía mình; không cần gửi mật khẩu hoặc toàn bộ hash lên dịch vụ.

```text
Password do người dùng vừa nhập
           |
           v
SHA-1 fingerprint trong bộ nhớ (40 ký tự hex)
  [ prefix: 5 ] [ suffix: 35 ]
        |
        | gửi CHỈ prefix qua HTTPS
        v
Dịch vụ tra cứu trả về:
  suffix_A : count_A
  suffix_B : count_B
  suffix_C : count_C
        |
        v
Client/server so suffix còn lại tại chỗ
        |
        +-- match, count > 0 -> BREACHED
        +-- không match        -> NOT_LISTED
```

Với 5 ký tự hex, có `16^5 = 1\,048\,576` tiền tố khả dĩ. Cơ chế này giảm lượng thông tin lộ so với gửi **toàn bộ mật khẩu** hoặc **toàn bộ fingerprint**, nhưng **không đảm bảo quyền riêng tư tuyệt đối**: dịch vụ vẫn biết một tiền tố hash và có thể quan sát IP, thời điểm, lượng request; một số tập mật khẩu ứng viên có thể có phân bố đặc thù.

### 6.1. Vì sao SHA-1 xuất hiện mà không trái nguyên tắc password storage?

**SHA-1 để tạo khóa tra cứu tập mật khẩu lộ** không đồng nghĩa **lưu mật khẩu người dùng bằng SHA-1**. Chức năng hai phép dùng khác nhau:

- **Không được:** `stored_password_hash = SHA1(password)` làm phương pháp xác thực người dùng, vì đây là hash nhanh, không có salt/work factor thích hợp và SHA-1 có các yếu điểm mật mã đã biết.
- **Có thể áp dụng trong giao thức screening cụ thể:** tính fingerprint SHA-1 tạm thời trong bộ nhớ để tìm một chuỗi trong **corpus đã xây dựng theo chính fingerprint đó**.
- **Vẫn bắt buộc:** sau khi mật khẩu được chấp nhận, dùng **Argon2id/scrypt/bcrypt/PBKDF2** với salt và cost phù hợp để tạo hash lưu trữ.

Đừng lấy SHA-1 fingerprint của mật khẩu mới lưu vào DB hay log vì “đã có sẵn kết quả”. Đối với mật khẩu do người dùng chọn, fingerprint không salt là một mục tiêu rất thuận tiện cho dò đoán ngoại tuyến.

### 6.2. Những cách làm sai cần tránh

- Gửi `password` trực tiếp tới một API kiểm tra không được phê duyệt.
- Gửi **toàn bộ SHA-1/SHA-256 của mật khẩu** cho dịch vụ ngoài nếu giao thức chỉ yêu cầu tiền tố.
- Đặt tiền tố hoặc fingerprint vào URL analytics, log ứng dụng hoặc tracing tùy tiện.
- Đổi số ký tự prefix mà không cập nhật hợp đồng API/corpus, hoặc coi câu trả lời rỗng do lỗi mạng là “mật khẩu an toàn”.
- Bỏ qua hàng padding có `count = 0` và coi chúng là mật khẩu đã lộ.
- Trộn lẫn định dạng hash fingerprint để tra cứu với **encoded Argon2id PHC string** dùng cho xác minh.

## 7. Thực hành Python: kiểm tra với danh sách offline

Giải pháp offline phù hợp khi ứng dụng không được gửi tín hiệu password-derived tới bên thứ ba. Để minh họa, tạo một tập fingerprint **giả** từ các mật khẩu thử nghiệm, không chứa mật khẩu thật của người dùng:

```python
import hashlib
from enum import Enum, auto


class BreachCheck(Enum):
    BREACHED = auto()
    NOT_LISTED = auto()
    UNKNOWN = auto()


def lookup_fingerprint(password: str) -> str:
    # SHA-1 CHỈ phục vụ định danh trong corpus kiểm tra.
    # Không sử dụng kết quả này làm password hash trong DB.
    return hashlib.sha1(password.encode("utf-8")).hexdigest().upper()


# Corpus chỉ cho unit test, không phải dữ liệu lộ thật.
demo_blocklist = {
    lookup_fingerprint("blocked-example-one"),
    lookup_fingerprint("blocked-example-two"),
}


def check_local(password: str, blocklist: set[str]) -> BreachCheck:
    fingerprint = lookup_fingerprint(password)
    if fingerprint in blocklist:
        return BreachCheck.BREACHED
    return BreachCheck.NOT_LISTED


assert check_local("blocked-example-one", demo_blocklist) is BreachCheck.BREACHED
assert check_local("not-on-demo-list", demo_blocklist) is BreachCheck.NOT_LISTED
```

**Giới hạn quan trọng:** tập `demo_blocklist` chỉ minh họa hàm so khớp; nó **không phải một bộ dữ liệu bảo mật có giá trị thực tế**. Đối với ứng dụng thật cần nguồn dữ liệu đã được phê duyệt, cơ chế tải/cập nhật có kiểm tra tính toàn vẹn, giới hạn bộ nhớ, quy trình khởi tạo và chính sách khi corpus không có hoặc bị lỗi. Không để việc cập nhật list vô tình làm ứng dụng ngừng toàn bộ đăng nhập.

### 7.1. Vì sao không lưu cả danh sách mật khẩu bản rõ?

Đối với fingerprint của các mật khẩu phổ biến, việc lưu hash tra cứu có thể giúp tránh quản lý một tập bản rõ ở nơi không cần thiết, nhưng **không nên hiểu đó là bí mật mạnh**: ứng viên yếu trong corpus có thể được khôi phục bằng từ điển rất nhanh. Bảo vệ quyền truy cập, giấy phép và mục đích sử dụng dữ liệu vẫn cần thiết. Một lựa chọn khác là dùng cấu trúc membership được kiểm soát như Bloom filter, nhưng phải xét **false positive** và kích thước/nguồn dữ liệu trước khi dùng để từ chối người dùng.

### 7.2. Một mô hình tri-state thay vì Boolean đơn giản

Kết quả **`NOT_LISTED`** chỉ có ý nghĩa khi lookup chạy thành công trên corpus hợp lệ. Nếu tải dữ liệu thất bại, file corrupt hoặc dịch vụ chưa có dữ liệu, phải trả **`UNKNOWN`**, không tự động gắn nhãn “không bị lộ”.

```text
BREACHED   -> tìm thấy match đáng tin cậy trong corpus
NOT_LISTED -> tra cứu thành công, không thấy match
UNKNOWN    -> không thể kiểm tra đáng tin cậy
```

Tách ba trạng thái giúp chính sách quyết định tạm hoãn đặt mật khẩu mới, sử dụng cache offline còn hợp lệ hoặc kích hoạt phương án dự phòng đã được đánh giá. Nó cũng cung cấp telemetry rõ khi dịch vụ kiểm tra bị gián đoạn.

## 8. Ví dụ minh họa range query theo tiền tố

Đoạn Python sau minh họa cách dùng **range query** dạng SHA-1 prefix, tương thích với kiểu endpoint phổ biến như `https://api.pwnedpasswords.com/range/{prefix}`. Đây là **ví dụ giáo dục, không gọi mạng trong bài học**; trước khi dùng production cần đọc tài liệu API của phiên bản dịch vụ đang tích hợp, thẩm định việc chuyển dữ liệu tới bên thứ ba và kiểm thử giới hạn/rate/response.

```python
import hashlib
import urllib.error
import urllib.request


_HEX = set("0123456789ABCDEF")
_MAX_RESPONSE_BYTES = 1024 * 1024


def check_range_prefix(password: str) -> BreachCheck:
    # Dùng chung BreachCheck đã định nghĩa ở phần tra cứu offline.
    # Không đưa password hay toàn bộ digest lên HTTP hoặc vào log.
    sha1_hex = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = sha1_hex[:5], sha1_hex[5:]

    url = "https://api.pwnedpasswords.com/range/" + prefix
    request = urllib.request.Request(
        url,
        headers={
            "Add-Padding": "true",
            "User-Agent": "password-screening-example",
        },
    )

    try:
        # Giới hạn độ dài dữ liệu nhận và timeout để không treo request.
        with urllib.request.urlopen(request, timeout=3) as response:
            payload = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(payload) > _MAX_RESPONSE_BYTES:
            return BreachCheck.UNKNOWN

        found = False
        for row in payload.decode("ascii").splitlines():
            parts = row.strip().upper().split(":", 1)
            if len(parts) != 2:
                return BreachCheck.UNKNOWN
            remote_suffix, count_text = parts
            if (
                len(remote_suffix) != 35
                or any(ch not in _HEX for ch in remote_suffix)
                or not count_text.isdecimal()
            ):
                return BreachCheck.UNKNOWN

            # Padding rows thường có count = 0; không coi là lộ.
            if remote_suffix == suffix and int(count_text) > 0:
                found = True

        return BreachCheck.BREACHED if found else BreachCheck.NOT_LISTED

    except (urllib.error.URLError, TimeoutError, UnicodeError, ValueError):
        # Không được coi lỗi mạng/parsing là NOT_LISTED.
        return BreachCheck.UNKNOWN
```

**Ý nghĩa riêng tư:** request trong ví dụ **chỉ chứa 5 ký tự tiền tố SHA-1**, không chứa password hoặc suffix. Nhưng máy chủ ngoài vẫn nhận tiền tố, IP và thời điểm; cân nhắc cache kết quả range query, giảm metadata truy vấn, quản trị egress và lựa chọn offline nếu chính sách quyền riêng tư yêu cầu.

**Lưu ý về tính chắc chắn:** ví dụ đã tách `UNKNOWN` để xử lý lỗi mạng và parse; vẫn cần triển khai kiểm tra status/content-type, giới hạn tốc độ, verify chứng thư TLS qua thư viện HTTP phù hợp, retry giới hạn và quan sát lỗi. Không tự động bật verbose HTTP logging để debug vì có thể đưa tiền tố hash và metadata truy vấn vào nhật ký.

### 8.1. Có nên gửi truy vấn trực tiếp từ trình duyệt?

Nếu browser gọi thẳng bên thứ ba, dịch vụ đó có thể quan sát IP của người dùng và các metadata của client. Nếu backend gọi, nhà cung cấp có thể chỉ thấy IP máy chủ nhưng tổ chức phải bảo vệ quá trình chuyển dữ liệu và tuân thủ chính sách. Không có lựa chọn đúng cho mọi tổ chức; cần đánh giá riêng tư, UX, độ sẵn sàng và mức độ tin cậy của nhà cung cấp. Không gửi **mật khẩu bản rõ** ở cả hai thiết kế.

### 8.2. Cached range response có lợi ích gì?

Nếu nhiều mật khẩu cần kiểm tra tình cờ có cùng tiền tố, cache các tập suffix theo prefix giúp tránh gửi cùng query liên tục. Tuy nhiên cache phải được giới hạn kích thước/TTL, có nguồn dữ liệu đáng tin cậy, tránh bị đầu độc và không chứa mật khẩu bản rõ. Đừng để cached “không tìm thấy” tồn tại mãi khi corpus mới được cập nhật.

## 9. Chính sách khi mật khẩu đã bị lộ

Một hệ thống nên phân biệt **lựa chọn mật khẩu mới** với **đang sử dụng mật khẩu hiện có**.

| Điểm phát hiện | Hành động nên cân nhắc | Không nên làm |
| --- | --- | --- |
| Đăng ký | Từ chối mật khẩu đã nằm trong danh sách; hướng dẫn chọn mật khẩu khác độc lập | Tạo account với hash yếu để “cho qua” |
| Đổi mật khẩu | Giữ nguyên hash cũ khi new password bị từ chối; yêu cầu mật khẩu mới khác | Xóa mật khẩu hiện tại hoặc đổi hash từ giá trị chưa đạt policy |
| Reset mật khẩu | Không hoàn tất/tiêu thụ reset token cho mật khẩu mới không đạt; cho chọn lại trong thời hạn | Đánh dấu reset thành công dù không lưu được hash hợp lệ |
| Login vừa xác minh đúng | Thông báo rủi ro, có thể buộc đổi mật khẩu/step-up tùy chính sách | Tự công khai cụ thể nguồn lộ, ghi bản rõ hoặc làm lộ mật khẩu |
| Sự cố hash DB đã bị lộ | Đánh giá phạm vi, bảo vệ phiên, có thể buộc reset và truyền thông | Tin rằng rehash DB hiện tại thu hồi được bản hash cũ đã bị đánh cắp |

### 9.1. Phản hồi cho người dùng

Một thông điệp hữu ích nhưng không gây lộ thông tin quá mức:

> “Mật khẩu này đã được ghi nhận trong các danh sách mật khẩu không an toàn. Vui lòng chọn mật khẩu khác chưa từng dùng cho tài khoản khác. Bạn có thể dùng trình quản lý mật khẩu để tạo một mật khẩu ngẫu nhiên.”

Không khẳng định “tài khoản của bạn đã bị hack” chỉ vì password screening có match. Cũng không nên cung cấp danh sách ứng viên mật khẩu “gần giống” đã lộ hoặc nội dung bí mật trong log/toast. Nếu kiểm tra sử dụng bên thứ ba, có thể thông báo rõ trong chính sách quyền riêng tư.

### 9.2. Không dùng “độ phức tạp” để vượt qua cảnh báo

Nếu mật khẩu bị lộ, việc thêm một dấu `!` hoặc năm hiện tại theo một quy tắc dễ đoán có thể vẫn bị dự đoán. Khuyến khích mật khẩu **độc nhất, dài và được sinh ngẫu nhiên**, hoặc passphrase tạo từ từ ngữ được chọn ngẫu nhiên với phương pháp đáng tin cậy. Không yêu cầu thay đổi mật khẩu theo chu kỳ ngắn một cách máy móc nếu không có lý do, vì có thể thúc đẩy biến thể dự đoán được.

## 10. Khi dịch vụ screening không khả dụng

Lỗi kiểm tra là một tình huống vận hành riêng, **không phải** bằng chứng mật khẩu an toàn hoặc bị lộ.

```text
Mật khẩu mới đạt policy cơ bản
             |
             v
Tra cứu danh sách lộ
       /      |       \
 BREACHED  NOT_LISTED  UNKNOWN
    |         |          |
 từ chối   có thể      áp dụng chính sách
            tiếp tục    degraded mode đã duyệt
                      (cache/retry/hoãn xử lý...)
```

Hai kiểu xử lý cần cân nhắc:

- **Fail closed cho việc thiết lập mật khẩu mới:** nếu không kiểm tra được, tạm thời không cho đặt mật khẩu mới hoặc dùng một corpus offline dự phòng đủ tin cậy. Ưu điểm là giữ chính sách từ chối mật khẩu lộ; nhược điểm là có thể chặn đăng ký/reset và ảnh hưởng khả năng phục hồi tài khoản.
- **Fail open có kiểm soát khi screening không khả dụng:** chỉ nếu chính sách rủi ro đã cho phép, vẫn sử dụng **password KDF mạnh** và các kiểm soát khác, ghi metric `SCREENING_UNAVAILABLE`, tìm cách khắc phục, và có thể yêu cầu đánh giá lại khi thích hợp. Không được mô tả kết quả là “đã kiểm tra và an toàn”.

**Đặc biệt với reset khẩn cấp:** sự phụ thuộc tuyệt đối vào một API bên ngoài có thể khiến người dùng không khôi phục được tài khoản khi dịch vụ đó lỗi. Nên thiết kế đường dự phòng, cache hoặc corpus nội bộ trước; quyết định cuối cùng phụ thuộc yêu cầu bảo mật/khả dụng của sản phẩm.

**Không dùng** lỗi screening để từ chối một login đã được verify đúng theo cách khiến dịch vụ bên thứ ba trở thành điểm lỗi đơn cho tất cả đăng nhập, trừ khi tổ chức đã có chính sách rủi ro rõ ràng và lộ trình vận hành phù hợp.

## 11. Kết hợp screening với Argon2id trong đường ghi mật khẩu

Pseudocode sau minh họa vị trí kiểm tra trước khi tạo hash, nhưng không giả vờ rằng screening là một thư viện hashing:

```python
from enum import Enum, auto
from argon2 import PasswordHasher
from argon2.low_level import Type


class PasswordPolicyResult(Enum):
    ACCEPTED = auto()
    KNOWN_BREACHED = auto()
    SCREENING_UNAVAILABLE = auto()
    REJECTED_BY_POLICY = auto()


# Tham số minh họa; phải benchmark, không copy mặc định lên production.
new_password_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB, ví dụ
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def evaluate_new_password(password: str, breach_checker) -> PasswordPolicyResult:
    # Chỉ là điều kiện kích thước phục vụ minh họa, không phải policy đủ.
    if not isinstance(password, str) or len(password) > 4096 or len(password) < 12:
        return PasswordPolicyResult.REJECTED_BY_POLICY

    result = breach_checker(password)
    if result is BreachCheck.BREACHED:
        return PasswordPolicyResult.KNOWN_BREACHED
    if result is BreachCheck.UNKNOWN:
        return PasswordPolicyResult.SCREENING_UNAVAILABLE
    return PasswordPolicyResult.ACCEPTED


def prepare_password_update(password: str, checker) -> tuple[
    PasswordPolicyResult, str | None
]:
    verdict = evaluate_new_password(password, checker)
    if verdict is not PasswordPolicyResult.ACCEPTED:
        return verdict, None
    # Salt mới do thư viện tự sinh; chỉ trả encoded hash tự mô tả.
    return verdict, new_password_hasher.hash(password)
```

Trong code production, `len(password)` đếm ký tự Python chứ không phải byte; phải xác định nhất quán cách xử lý Unicode và giới hạn byte/kích thước request của framework. Con số 12 chỉ là điều kiện **minh họa**, không thay thế chính sách mật khẩu đầy đủ. Không để ngoại lệ từ `breach_checker` bị nhầm thành `NOT_LISTED`; cần map sang `UNKNOWN` và giám sát an toàn. Đồng thời, mọi lỗi tạo hash Argon2id phải **fail closed**: không fallback sang SHA-256/MD5.

### 11.1. Sau bước chuẩn bị hash còn những gì?

Đối với **đăng ký**: bảo đảm unique constraint tại DB, ghi account ở trạng thái phù hợp, tránh đua tạo account trùng. Đối với **đổi mật khẩu**: verify current password hoặc reauthentication phù hợp, cập nhật hash bằng **compare-and-swap** để tránh ghi đè thao tác đổi đồng thời. Đối với **reset**: xác minh token **one-time**, consume token và cập nhật hash mới trong **cùng transaction**.

Chỉ khi DB đã xác nhận commit mới thông báo thành công và thực thi chính sách revocation/notification. Một lỗi mạng quanh `COMMIT` có thể tạo trạng thái không xác định; không tự khẳng định mật khẩu đã đổi, cũng không lặp side effect mù quáng.

### 11.2. Có nên lưu kết quả screening cạnh hash?

Có thể ghi **metadata rủi ro tối thiểu** như `password_policy_version` hoặc mã kiểm tra đã thực hiện, nếu phục vụ audit và được thiết kế quyền riêng tư. **Không** lưu mật khẩu bản rõ, SHA-1 fingerprint không salt của mật khẩu người dùng, một phần password, hoặc toàn bộ range response như một phần record tài khoản. Đừng coi trạng thái `NOT_LISTED` là sự bảo đảm bền vững suốt đời của mật khẩu.

## 12. Bảo vệ riêng tư và logging trong hệ thống screening

Hệ thống có thể dùng một cơ chế screening đúng về logic nhưng lại làm lộ password do ghi log hoặc gọi API sai. Các ranh giới cần kiểm tra:

| Bề mặt | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Form/HTTP request | Mật khẩu mới nằm trong body | TLS, không ghi request body vào log/analytics |
| Browser | Trình thu thập dữ liệu của bên thứ ba đọc input | Tránh third-party script không cần thiết trên trang mật khẩu; chống XSS |
| Backend tracing/APM | Tự động ghi giá trị biến và exception | Redaction tại nguồn, cấu hình loại trừ secret |
| API tra cứu | Gửi password hoặc full hash ra ngoài | Chỉ gửi thông tin được giao thức cho phép, đánh giá chính sách egress |
| Cache | Lưu fingerprint, prefix gắn với account hoặc dữ liệu quá lâu | Cache theo prefix không chứa mật khẩu, TTL và quyền truy cập phù hợp |
| Database | Lưu SHA-1 fingerprint không salt để “audit” | Không lưu; chỉ lưu Argon2id/scrypt/bcrypt/PBKDF2 encoded hash và metadata cần thiết |
| Metrics | Label dùng email, username hoặc một phần password | Chỉ dùng nhãn cố định như `BREACHED`, `NOT_LISTED`, `UNKNOWN` |
| Exception/Debug | Stack trace in request object | Redaction và kiểm tra middleware/SDK |

Một sự kiện telemetry an toàn (dữ liệu giả):

```json
{
  "event": "new_password_screening",
  "result": "KNOWN_BREACHED",
  "policy_version": "example-v1",
  "component": "password_policy",
  "correlation_id": "request-example-42",
  "lookup_latency_ms": 84
}
```

Không ghi mật khẩu, fingerprint, salt, encoded hash, reset token, email hoặc toàn bộ URL dịch vụ tra cứu. Nếu cần theo dõi trường hợp theo account, dùng cơ chế định danh hạn chế quyền truy cập và không để tăng cardinality metric vô hạn.

## 13. Phát hiện mật khẩu lộ và phản ứng khi có sự cố thật

Nếu sản phẩm phát hiện một mật khẩu đang sử dụng thuộc tập lộ hoặc nghi ngờ bảng hash của **chính sản phẩm** bị truy cập trái phép, cần phân biệt **chính sách mật khẩu** với **incident response**.

### 13.1. Khi người dùng vừa chọn một mật khẩu đã lộ

Đây thường là **quyết định policy**: từ chối mật khẩu mới, giải thích cách chọn mật khẩu khác và khuyến khích password manager. Không tự cho rằng hệ thống của mình bị breach hay account đã bị takeover.

### 13.2. Khi có dấu hiệu credential stuffing

Có thể quan sát nhiều lần thử đăng nhập với các cặp credential từ các nguồn khác nhau. Phản ứng gồm rate limiting đa tín hiệu, bảo vệ MFA, phân tích login bất thường và cảnh báo cho account liên quan. Đừng để lỗi quá nhiều request làm hệ thống tự hạ chi phí hashing hoặc gây lockout hàng loạt không kiểm soát.

### 13.3. Khi database hash của sản phẩm bị lộ

Đối thủ có thể thử đoán mật khẩu **ngoại tuyến**, kể cả khi API đăng nhập đã chặn tất cả request. Cần đánh giá:

1. Dữ liệu nào lộ: encoded hash, salt, metadata, pepper hay bí mật khác?
2. Thuật toán và cost nào đang tồn tại: Argon2id, bcrypt, scrypt, PBKDF2 hay hash cũ như MD5/SHA-1?
3. Có bằng chứng các mật khẩu đã bị đoán hoặc tài khoản bị truy cập không?
4. Có cần **bắt buộc reset**, thu hồi session/refresh token, tăng MFA hoặc cảnh báo người dùng theo mức rủi ro và nghĩa vụ liên quan?
5. Cần bảo vệ backup/log/khóa bí mật nào, đánh giá đường rò rỉ và sửa nguyên nhân gốc?

**Rehash database hiện tại không thu hồi được bản hash đã bị đánh cắp.** Nếu đối thủ giữ bản sao cũ, họ vẫn có thể thử nó trong tương lai. Việc bắt buộc đặt lại mật khẩu, kiểm soát đăng nhập và thông báo thích hợp có thể quan trọng hơn việc chỉ tăng `memory_cost` trên bản hash mới.

### 13.4. Vì sao không thể tự động “thay mật khẩu” cho người dùng?

Ứng dụng không biết mật khẩu bản rõ từ hash đã lưu. Không có thuật toán chuẩn để giải ngược Argon2id hoặc bcrypt rồi tạo một mật khẩu mới tương đương. Khi cần di trú từ hash cũ, có thể **rehash sau đăng nhập thành công** bằng mật khẩu người dùng vừa nhập, hoặc đưa account qua **luồng reset có bằng chứng xác thực độc lập**.

## 14. Bài tập tình huống

### Tình huống A: mật khẩu “phức tạp” nhưng có trong corpus

Người dùng tạo mật khẩu chứa 16 ký tự, chữ hoa/thường, số và dấu câu. Hệ thống kiểm tra thấy chuỗi này trong tập mật khẩu bị lộ.

**Phân tích:** Không nên chấp nhận chỉ vì đạt quy tắc ký tự. Việc chuỗi đã xuất hiện khiến nó trở thành ứng viên để đoán sớm. Hướng dẫn chọn mật khẩu mới **độc nhất**, nên dùng password manager hoặc passphrase được sinh ngẫu nhiên.

### Tình huống B: SHA-1 cho screening có phải lưu mật khẩu bằng SHA-1?

Một lập trình viên thấy mã kiểm tra tạo `SHA1(password)` và lo rằng nó vi phạm yêu cầu dùng Argon2id.

**Phân tích:** SHA-1 trong giao thức này là **fingerprint tạm thời để tra cứu corpus**, không phải hash lưu trữ. Sau khi screening, mật khẩu vẫn phải được hash bằng Argon2id/scrypt/bcrypt/PBKDF2 với salt và chi phí phù hợp. Không giữ fingerprint SHA-1 trong DB/log.

### Tình huống C: dịch vụ bên ngoài trả timeout

Khi đăng ký, API kiểm tra mật khẩu lộ trả lỗi mạng. Code hiện tại viết `except Exception: return False` rồi coi `False` là “không bị lộ”.

**Phân tích:** Đó là **lỗi phân loại**. Kết quả phải là `UNKNOWN`, sau đó áp dụng degraded-mode/fail-closed hoặc fallback offline theo chính sách đã được duyệt. Không đánh dấu `NOT_LISTED` khi thực tế không có bằng chứng.

### Tình huống D: hai người dùng có cùng mật khẩu nhưng salt khác

Hai người dùng chọn cùng một chuỗi có trong danh sách mật khẩu bị lộ. Do hệ thống dùng salt riêng, hash Argon2id của họ khác nhau. Một kỹ sư cho rằng bộ kiểm tra mật khẩu lộ phải so hash Argon2id với corpus.

**Phân tích:** Các hash Argon2id khác nhau vì salt, nên không thể so chuỗi hash lưu trực tiếp với corpus fingerprint không salt. Screening phải thực hiện trên mật khẩu **đang được người dùng nhập** trước khi hash mới, hoặc qua một giao thức tra cứu được thiết kế riêng.

### Tình huống E: một hash database bị lộ, không có plaintext

Hệ thống phát hiện snapshot DB chứa Argon2id hash và salt bị tải trái phép. Không có bằng chứng mật khẩu bản rõ đã xuất hiện trong corpus công khai.

**Phân tích:** Đây vẫn là **sự cố nghiêm trọng cần đánh giá** vì đối thủ có thể crack ngoại tuyến. “Không thấy mật khẩu trong corpus” không xóa rủi ro; cần điều tra, bảo vệ phiên, đánh giá reset và khắc phục nguồn rò rỉ.

### Tình huống F: gửi toàn bộ mật khẩu tới API

Một nhóm muốn đơn giản hóa kiểm tra bằng cách gửi `POST {"password": "..."}` trực tiếp tới một nhà cung cấp không có hợp đồng bảo vệ dữ liệu phù hợp.

**Phân tích:** Không nên làm vậy. Password bản rõ rời ranh giới tin cậy và có thể bị lộ qua provider, logging hoặc telemetry. Chọn giải pháp offline hoặc giao thức giảm tiết lộ như prefix range query sau khi đánh giá quyền riêng tư và yêu cầu pháp lý/tổ chức.

### Tình huống G: reset token bị tiêu thụ trước khi screening

Người dùng mở link reset hợp lệ, nhập mật khẩu mới nằm trong danh sách lộ. Backend đánh dấu token đã dùng, sau đó mới trả “Mật khẩu không an toàn”.

**Phân tích:** Sai luồng. Password policy phải được kiểm tra trước khi hoàn tất reset; token chỉ được tiêu thụ **cùng transaction ghi hash mới** khi tất cả điều kiện đạt. Không được để người dùng mất quyền khôi phục vì một lần nhập mật khẩu không đạt policy.

## 15. Ma trận kiểm thử và những bất biến

| Test | Kỳ vọng |
| --- | --- |
| Mật khẩu có match trong blocklist | `BREACHED`; từ chối khi tạo hash mới |
| Mật khẩu không có trong corpus hợp lệ | `NOT_LISTED`; tiếp tục các kiểm tra policy khác |
| Corpus offline bị hỏng hoặc chưa tải | `UNKNOWN`; không mặc định là an toàn |
| Range API timeout/HTTP error | `UNKNOWN`; áp dụng fallback theo chính sách |
| Range response có suffix khớp nhưng count = 0 | **Không** được kết luận `BREACHED` từ hàng padding |
| Range response malformed hoặc quá lớn | Từ chối parse, không coi là `NOT_LISTED` |
| Unicode/password nhiều byte | Cùng chính sách encoding khi screening và khi tạo hash |
| Password mới bị từ chối khi đổi | Hash cũ/version không thay đổi |
| Password mới bị từ chối khi reset | Token chưa được tiêu thụ thành một lần reset thành công |
| Password được chấp nhận | Encoded hash bằng KDF chuyên dụng, salt mới, đúng cost |
| Lỗi Argon2id OOM sau screening | Không fallback SHA-256, không ghi hash yếu |
| Hai request đổi mật khẩu đồng thời | CAS/version ngăn ghi đè mật khẩu mới |
| Hash DB bị rò rỉ | Kích hoạt quy trình incident response, không coi screening âm tính là đủ |
| Request/trace/metrics | Không có password, SHA-1 fingerprint, encoded hash hoặc token |

Những bất biến thiết kế có thể viết gọn:

\[
\begin{aligned}
\text{Screening = BREACHED}&\Rightarrow\text{không chấp nhận mật khẩu mới},\\
\text{Screening = UNKNOWN}&\not\Rightarrow\text{mật khẩu an toàn},\\
\text{Mật khẩu mới được lưu}&\Rightarrow\text{KDF chuyên dụng + salt riêng},\\
\text{Hash đang lưu}&\not\Rightarrow\text{có thể suy ra plaintext để screening},\\
\text{Reset chưa hoàn tất}&\Rightarrow\text{không consume token thành công}.
\end{aligned}
\]

## 16. Checklist triển khai breached-password screening

- [ ] Xác định rõ **breached password**, **hash DB bị lộ**, **account/email có trong sự cố** là các tình huống khác nhau.
- [ ] Screening được thực hiện ở **đăng ký, đổi mật khẩu và reset** trước khi lưu credential mới.
- [ ] Có nguồn corpus được phê duyệt, quy trình cập nhật/kiểm tra toàn vẹn và giới hạn dữ liệu/giấy phép.
- [ ] **Không gửi mật khẩu bản rõ** hoặc toàn bộ fingerprint tới API ngoài khi giao thức chỉ cần tiền tố.
- [ ] Nếu dùng range query, xử lý đúng prefix/suffix, count, padding, timeout và response malformed; kết quả gồm `BREACHED`, `NOT_LISTED`, `UNKNOWN`.
- [ ] Không dùng SHA-1/SHA-256 fingerprint screening làm **hash mật khẩu lưu trữ**.
- [ ] Mật khẩu được chấp nhận vẫn dùng Argon2id/scrypt/bcrypt/PBKDF2 với salt mới và chi phí đã benchmark.
- [ ] Có chính sách rõ cho `UNKNOWN`, cache/fallback/offline và ảnh hưởng đến đăng ký/khôi phục tài khoản.
- [ ] Đường kiểm tra có giới hạn rate/input size/concurrency, không mở endpoint dò miễn phí vô hạn hoặc DoS KDF.
- [ ] Không log mật khẩu, fingerprint, tiền tố gắn với account, hash, token hoặc request body nhạy cảm.
- [ ] Phản hồi người dùng giải thích nên dùng mật khẩu **độc nhất** mà không khẳng định account đã bị chiếm nếu thiếu bằng chứng.
- [ ] Có chính sách MFA/passkey, phát hiện credential stuffing và chống username enumeration trên luồng login.
- [ ] Khi gặp breach thực sự của DB/hash, có quy trình xử lý sự cố, reset, thu hồi phiên và truyền thông thích hợp.
- [ ] Không cố giải ngược hash cũ để screening hàng loạt; chỉ kiểm tra mật khẩu đang được xử lý khi có căn cứ.
- [ ] Có test offline list, range API, padding count=0, network failure, Unicode, concurrent change/reset, OOM và log redaction.

**Kết luận:** Một **breached password** không còn là bí mật đáng tin cậy, dù nó trông phức tạp hoặc được lưu bằng một password KDF mạnh. Kiểm tra mật khẩu lộ giúp giảm việc chọn những bí mật mà đối thủ biết hoặc ưu tiên thử; **Argon2id/scrypt/bcrypt/PBKDF2 với salt và cost phù hợp** giúp nâng chi phí đoán mật khẩu nếu hash bị lấy cắp. Thiết kế an toàn phải kết hợp cả hai với **mật khẩu độc nhất, MFA, kiểm soát đăng nhập, bảo vệ riêng tư khi screening, quy trình reset và phản ứng sự cố**, đồng thời nhớ rằng kết quả “không tìm thấy” không bao giờ là lời bảo đảm mật khẩu chưa từng bị lộ.
