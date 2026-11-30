# Argon2id: băm mật khẩu với chi phí bộ nhớ có thể điều chỉnh

## 1. Argon2id giải quyết bài toán gì?

Khi ứng dụng cho phép đăng nhập bằng mật khẩu, máy chủ cần xác minh bí mật người dùng nhập mà **không lưu mật khẩu gốc**. Nếu cơ sở dữ liệu tài khoản bị đánh cắp, kẻ tấn công có thể sao chép các giá trị hash rồi thử mật khẩu ứng viên trên máy riêng. Đây là **dò mật khẩu ngoại tuyến** (*offline password cracking*), không chịu giới hạn số lần đăng nhập của ứng dụng.

Các hàm băm mật mã nhanh như SHA-256 rất hữu ích cho kiểm tra toàn vẹn, nhưng không phù hợp để lưu trực tiếp `SHA256(password)`: một kẻ tấn công có thể kiểm tra khối lượng lớn ứng viên, đặc biệt khi mật khẩu phổ biến hoặc bị tái sử dụng.

**Argon2id** là biến thể kết hợp của họ **Argon2**, một thuật toán dẫn xuất khóa từ mật khẩu (*password-based key derivation function*, KDF). Nó được thiết kế để mỗi lần thử mật khẩu đòi hỏi **thời gian xử lý và lượng bộ nhớ đáng kể**, khiến dò đoán hàng loạt, đặc biệt trên phần cứng xử lý song song, tốn kém hơn.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, Argon2id là một giải pháp trọng tâm để **lưu và xác minh mật khẩu trước nguy cơ dò ngoại tuyến**. Nó hoạt động cùng salt ngẫu nhiên, chính sách mật khẩu, cơ chế nâng cấp hash và các lớp bảo vệ đăng nhập.

> **Nhớ:** Argon2id **không mã hóa mật khẩu để giải mã về sau**. Hệ thống lưu một *verifier* (dữ liệu xác minh), rồi dùng thư viện để kiểm tra mật khẩu người dùng nhập. Argon2id không biến mật khẩu như `123456` thành bí mật mạnh và không thay thế MFA hay rate limiting.

## 2. Argon2id khác Argon2i và Argon2d thế nào?

Argon2 có ba biến thể thường được nhắc đến:

| Biến thể | Cách truy cập bộ nhớ | Đặc tính chính | Hướng sử dụng |
| --- | --- | --- | --- |
| **Argon2i** | Truy cập bộ nhớ theo mẫu **không phụ thuộc mật khẩu** (*data-independent*) | Giảm nguy cơ rò thông tin qua các kênh kề liên quan đến mẫu truy cập bộ nhớ | Hữu ích ở những bối cảnh cần cân nhắc nghiêm ngặt kênh kề |
| **Argon2d** | Truy cập bộ nhớ theo mẫu **phụ thuộc dữ liệu** (*data-dependent*) | Gây khó khăn cho một số cách tăng tốc việc thử đoán bằng phần cứng; mẫu truy cập có thể làm lộ thông tin qua kênh kề | Không nên chọn mặc định cho password hashing chịu nguy cơ kênh kề |
| **Argon2id** | **Kết hợp** hai kiểu truy cập | Cân bằng khả năng chống một số kiểu kênh kề và chi phí tấn công bằng phần cứng | **Thường được ưu tiên** để lưu mật khẩu trong ứng dụng |

Ở chế độ Argon2id, **nửa đầu của lượt xử lý đầu tiên** dùng kiểu truy cập bộ nhớ không phụ thuộc dữ liệu (tương tự Argon2i); phần còn lại dùng kiểu phụ thuộc dữ liệu (tương tự Argon2d). Sự kết hợp này được thiết kế để hạn chế một số kênh kề trong giai đoạn đầu và vẫn làm khó quá trình thử đoán hàng loạt.

Điều đó **không có nghĩa Argon2id miễn nhiễm mọi side-channel**. An toàn còn phụ thuộc thư viện, môi trường thực thi, thời gian xử lý, truy cập khóa bí mật và những thông tin ứng dụng để lộ.

~~~mermaid
flowchart LR
    A["Mật khẩu + salt + tham số"] --> B["Khởi tạo vùng bộ nhớ"]
    B --> C["Argon2id: giai đoạn đầu truy cập không phụ thuộc dữ liệu"]
    C --> D["Các giai đoạn tiếp: truy cập phụ thuộc dữ liệu"]
    D --> E["Kết quả dẫn xuất / password verifier"]
~~~

Argon2id được chuẩn hóa trong **RFC 9106**. Ở cấp ứng dụng, nên dùng thư viện hiện hành triển khai chuẩn thay vì tự viết thuật toán, tự xây cấu trúc bộ nhớ hay cố sao chép các bước xử lý nội bộ.

## 3. Salt, tham số và hash: những thành phần cần lưu

Một phép tạo hash Argon2id phụ thuộc vào:

- **Mật khẩu:** bí mật người dùng nhập; không lưu plaintext và không ghi log.
- **Salt:** dãy byte ngẫu nhiên riêng cho mỗi lần tạo hash; **không phải bí mật** và thường lưu cùng hash.
- **Tham số chi phí:** bộ nhớ `m`, số lượt `t` và mức song song `p`.
- **Phiên bản thuật toán và độ dài đầu ra:** cần thiết cho việc xác minh tương thích trong tương lai.

Một chuỗi lưu trữ theo kiểu **PHC string format** có dạng minh họa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

Trong đó:

| Thành phần | Ý nghĩa |
| --- | --- |
| `argon2id` | Biến thể thuật toán |
| `v=19` | Phiên bản Argon2, biểu thị bằng giá trị thập phân 19 trong định dạng |
| `m=65536` | Yêu cầu **65.536 KiB = 64 MiB** bộ nhớ cho một phép tính |
| `t=3` | Ba lượt xử lý vùng bộ nhớ (*passes*) |
| `p=1` | Một luồng xử lý logic/lane theo cấu hình của thuật toán |
| `salt-base64` | Salt được mã hóa để đưa vào chuỗi, không cần giấu |
| `hash-base64` | Kết quả Argon2id được mã hóa để lưu, không phải mật khẩu gốc |

Đây là **mẫu cấu trúc**, không phải hash hợp lệ để đưa vào cơ sở dữ liệu. Khi làm thật, hãy lưu chính chuỗi do thư viện trả về; không tự ghép chuỗi, tự cắt hay tự chuyển đổi salt.

Muốn xác minh, thư viện phải đọc **salt và tham số của bản ghi đã lưu**. Nếu tự sinh salt khác rồi băm mật khẩu người dùng nhập, kết quả thường không khớp ngay cả khi mật khẩu đúng.

## 4. Ba tham số quan trọng: m, t, p

### 4.1. Bộ nhớ `m`

`m` là tổng lượng bộ nhớ được Argon2 yêu cầu, thường được khai báo bằng **KiB** trong thư viện và chuỗi PHC. Ví dụ:

\[
m = 65\,536 \text{ KiB} = 64 \text{ MiB}.
\]

Tăng `m` làm mỗi phép thử đòi hỏi nhiều bộ nhớ hơn, khiến việc triển khai lượng lớn phép thử song song khó hoặc đắt hơn. Đây là một điểm khác biệt quan trọng giữa Argon2id và những cơ chế chủ yếu tốn CPU.

**Lưu ý:** `m` là tổng bộ nhớ của phép tính Argon2, **không phải bộ nhớ cho mỗi lane**. Không tự nhân `m` với `p` để ước lượng bộ nhớ cho một hash. Tuy nhiên, nếu có nhiều hash chạy **đồng thời**, bộ nhớ tổng của các phép tính đó cộng lại và còn có overhead của tiến trình.

### 4.2. Số lượt `t`

`t` (*time cost*) biểu thị **số lượt xử lý vùng bộ nhớ**, không phải trực tiếp số mili giây. Tăng `t` thường tăng công việc và thời gian tính, nhưng tác động đo được còn tùy CPU, RAM, băng thông bộ nhớ, `m` và `p`.

Không thể nói `t=3` nghĩa là “mất ba giây”. Đây là một tham số thuật toán, không phải đồng hồ đo thời gian.

### 4.3. Mức song song `p`

`p` là **số lane** mà Argon2 sử dụng; tùy thư viện có thể được ánh xạ sang số luồng hỗ trợ tính toán đồng thời. Nó ảnh hưởng đến cách chia công việc và sử dụng tài nguyên.

Tăng `p` không mặc nhiên làm hash “mạnh hơn `p` lần” hoặc khiến độ trễ giảm tương ứng. Tác động phụ thuộc kiến trúc phần cứng, chi phí điều phối luồng và cấu hình bộ nhớ; cần đo thực tế.

### Bảng so sánh cách thay tham số

| Thay đổi | Hệ quả thường gặp | Điều cần đo |
| --- | --- | --- |
| Tăng `m` | Tăng RAM cho mỗi phép thử, có thể tăng thời gian và chi phí tấn công hàng loạt | RAM đỉnh, băng thông bộ nhớ, số xác minh đồng thời |
| Tăng `t` | Tăng công việc trên cùng vùng bộ nhớ | Độ trễ xác minh, CPU, throughput |
| Thay `p` | Thay cách phân chia công việc, số lane và khả năng dùng luồng | CPU, số luồng thực, độ trễ và độ ổn định khi có nhiều request |

**Không so sánh trực tiếp** `Argon2id t=3` với `bcrypt cost=12`: các tham số có ý nghĩa và thang đo khác nhau. Cũng không chọn duy nhất theo một phép thử trên laptop cá nhân.

## 5. Vì sao Argon2id chống dò đoán ngoại tuyến tốt hơn hash nhanh?

Giả sử attacker lấy được bản ghi tài khoản gồm chuỗi Argon2id, salt và cost. Salt không bí mật nên attacker có thể thử mật khẩu ứng viên với đúng salt; nhưng **mỗi ứng viên phải trả chi phí Argon2id**.

~~~mermaid
flowchart TD
    A["Attacker có bản sao hash và salt"] --> B["Chọn mật khẩu ứng viên"]
    B --> C["Tính Argon2id với m, t, p đã lưu"]
    C --> D{"Hash có khớp?"}
    D -->|"Không"| B
    D -->|"Có"| E["Ứng viên có thể là mật khẩu đúng"]
~~~

So sánh tác dụng của từng lớp:

| Biện pháp | Giảm rủi ro gì? | Không giải quyết được |
| --- | --- | --- |
| **Salt ngẫu nhiên riêng** | Ngăn tái sử dụng bảng hash tính trước/rainbow table trên nhiều bản ghi | Không chặn việc thử ứng viên riêng từng bản ghi |
| **Argon2id có cost phù hợp** | Tăng CPU/RAM/thời gian cho từng lần thử mật khẩu | Không loại bỏ mật khẩu dễ đoán; attacker có thời gian/tài nguyên vẫn có thể thử |
| **Mật khẩu dài, khó đoán** | Giảm xác suất một ứng viên trúng | Không bảo vệ hash nếu lưu bằng thuật toán yếu hay lộ plaintext |
| **Pepper bí mật, tùy chọn** | Có thể ngăn thử offline độc lập khi chỉ lộ DB, nếu tích hợp đúng và pepper vẫn bí mật | Không thay thế salt, cost và quản lý khóa |
| **Rate limit / MFA** | Bảo vệ đường đăng nhập trực tuyến | Không giới hạn số phép thử trên bản sao hash bị đánh cắp |

Argon2id **không đảm bảo an toàn tuyệt đối** khi mật khẩu là `123456` hoặc người dùng dùng lại mật khẩu bị lộ. Nên kiểm tra danh sách mật khẩu phổ biến/bị lộ, cho phép passphrase dài, hỗ trợ trình quản lý mật khẩu và MFA khi phù hợp.

## 6. Chọn cấu hình Argon2id cho hệ thống thực

Không tồn tại bộ tham số tốt nhất cho mọi máy chủ. Các hướng dẫn bảo mật như RFC 9106 và OWASP đưa ra cấu hình tham khảo cho những mục tiêu/tài nguyên khác nhau; khi triển khai, cần đối chiếu hướng dẫn hiện hành và **đo trên phần cứng thật**.

Ví dụ cấu hình ứng dụng có thể đem đi benchmark:

~~~text
Argon2id
memory_cost = 65536 KiB   # 64 MiB
time_cost   = 3
parallelism = 1
salt_len    = 16 byte
hash_len    = 32 byte
~~~

Đây là **ứng viên thử nghiệm**, không phải tuyên bố “mức tối ưu” hay chuẩn bắt buộc. Chọn cấu hình cần xem xét đồng thời:

1. **Độ trễ một lần xác minh:** thời gian chạy KDF ở tải nhẹ.
2. **p95/p99 toàn tuyến đăng nhập:** gồm tra cứu DB, xác thực, mạng, hàng đợi và kiểm tra MFA.
3. **Bộ nhớ mỗi phép thử:** số phép KDF được chạy cùng lúc trên mỗi instance.
4. **Thông lượng và burst:** số yêu cầu tại giờ cao điểm, lưu lượng từ bot và khi một nút trong cụm bị lỗi.
5. **Khả năng tăng chi phí trong tương lai:** cấu hình và định dạng cho phép xác minh hash cũ rồi nâng cấp an toàn.

### Ví dụ ngân sách bộ nhớ

Nếu cấu hình yêu cầu **64 MiB** cho mỗi phép thử, **24** phép thử chạy đồng thời có thể sử dụng khoảng:

\[
24 \times 64\text{ MiB} = 1536\text{ MiB} = 1{,}5\text{ GiB}.
\]

Đây là **ước lượng phần bộ nhớ KDF**, chưa tính overhead thư viện, runtime, luồng, network, cache và các tiến trình khác. Nếu chạy trên container giới hạn 2 GiB, chỉ nhìn số này đã thấy cần cân nhắc giới hạn đồng thời và ngân sách cho phần còn lại. Không suy ra 24 request đồng thời là luôn an toàn trên máy có 2 GiB RAM.

### Benchmark nên làm gì?

- Đo nhiều lần tạo hash và xác minh trên máy có cấu hình tương đương production, với dữ liệu thử không nhạy cảm.
- Đo **p50/p95/p99**, RAM, CPU, số thread và độ dài hàng đợi dưới tải tăng dần.
- Thử các đợt đăng nhập đồng loạt và nhiều yêu cầu sai mật khẩu, không chỉ một request tuần tự.
- Giới hạn tối đa số phép Argon2id đang chạy; áp dụng rate limit và kiểm tra đầu vào **trước** khi tốn tài nguyên băm.
- Ghi lại phiên bản thư viện, các tham số và ngày đo để có căn cứ rà soát.

## 7. Thực hành Python với thư viện argon2-cffi

Đoạn mã sau minh họa thao tác **tạo hash**, **xác minh** và **phát hiện cần nâng cấp hash**. Thư viện tự tạo salt ngẫu nhiên và trả về chuỗi tự mô tả, phù hợp để lưu ở trường `password_hash`.

~~~python
# Cài đặt: pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.low_level import Type
from argon2.exceptions import InvalidHashError, VerificationError

# Tham số để minh họa, cần benchmark trước khi dùng production.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_new_password(password: str) -> str:
    # Thư viện tự sinh salt bằng nguồn ngẫu nhiên an toàn.
    # Ứng dụng chỉ lưu chuỗi trả về, không lưu password.
    return hasher.hash(password)


def verify_and_plan_upgrade(
    submitted_password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, submitted_password)
    except (VerificationError, InvalidHashError):
        return False, None

    # Chỉ chạy sau khi mật khẩu được xác minh thành công.
    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(submitted_password)
    return True, None


example_hash = hash_new_password("mat-khau-vi-du-khong-dung-that")
valid, upgraded = verify_and_plan_upgrade(
    "mat-khau-vi-du-khong-dung-that", example_hash
)
assert valid
assert upgraded is None
~~~

Trong ví dụ, `upgraded is None` vì bản ghi vừa tạo bằng chính cấu hình đang dùng. Nếu ứng dụng đã tăng cost so với thời điểm lưu hash cũ, `check_needs_rehash()` có thể trả về `True` và hàm tạo một hash mới với **salt mới**.

**Lưu ý triển khai:**

- Không ghi mật khẩu trong code thật, log hoặc công cụ APM. Giá trị ví dụ ở trên chỉ để minh họa.
- Không chuyển hash sang loại mã hóa khác hoặc tự viết phép kiểm tra string. Hãy dùng `verify()` của thư viện.
- Xử lý thông điệp lỗi ở endpoint đăng nhập theo cách không tiết lộ tài khoản có tồn tại hay không; với hash hỏng, cần ghi nhận lỗi vận hành mà không lộ bí mật.
- Không trả hash đã lưu về trình duyệt. Ứng dụng chỉ cần lưu hash ở máy chủ và cung cấp kết quả xác thực.
- Nếu ứng dụng có **chuẩn hóa Unicode** cho mật khẩu, phải áp dụng nhất quán trước cả `hash()` và `verify()`; thay đổi quy tắc trên hash đã lưu cần kế hoạch tương thích.
- Giới hạn kích thước đầu vào ở mức hợp lý để tránh yêu cầu khổng lồ gây quá tải, nhưng hỗ trợ passphrase dài và **không cắt mật khẩu âm thầm**.

## 8. Sử dụng kết quả trong đăng ký và đăng nhập

### Khi đăng ký hoặc đặt lại mật khẩu

1. Kiểm tra mật khẩu mới theo chính sách về độ dài, blocklist và kiểu ký tự được hỗ trợ.
2. Áp dụng quy tắc Unicode nhất quán nếu hệ thống có quy định.
3. Dùng `hash_new_password(password)` để tạo chuỗi Argon2id có salt mới.
4. Lưu chuỗi đó trong database; không lưu plaintext, không đưa hash vào log.
5. Khi người dùng đổi/đặt lại mật khẩu, quản lý trạng thái credential và thu hồi phiên theo chính sách.

### Khi đăng nhập

1. Kiểm tra giới hạn tốc độ, kích thước yêu cầu và tín hiệu lạm dụng trước bước Argon2id tốn tài nguyên.
2. Lấy bản ghi hiện hành, xác nhận tài khoản và phương thức mật khẩu có trạng thái được phép.
3. Gọi `verify_and_plan_upgrade(password, stored_hash)`.
4. Nếu sai mật khẩu, phản hồi chung; nếu đúng, **kiểm tra lại trạng thái/phiên bản credential khi cấp phiên** để tránh cuộc đua với việc đổi mật khẩu.
5. Tiếp tục MFA và điều kiện chính sách trước khi cấp session/token.
6. Nếu có hash mới do nâng cấp, thực hiện cập nhật có điều kiện bằng phiên bản bản ghi để không ghi đè một lần đổi mật khẩu khác.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as API đăng nhập
    participant D as Database
    participant K as Argon2id
    U->>A: Nhập tài khoản và mật khẩu qua TLS
    A->>A: Rate limit, kiểm tra đầu vào
    A->>D: Lấy trạng thái và hash hiện hành
    D-->>A: PHC hash + credential version
    A->>K: verify(hash đã lưu, mật khẩu nhập)
    K-->>A: Đúng / sai
    alt Sai
        A-->>U: Thông báo lỗi chung
    else Đúng
        A->>D: Xác nhận lại trạng thái/phiên bản
        A->>A: MFA, chính sách rủi ro
        A-->>U: Cấp phiên nếu đủ điều kiện
    end
~~~

Không nên dùng cache “mật khẩu đã đúng” để bỏ qua việc xác minh khi có một **yêu cầu đăng nhập mới**. Phiên đã xác thực có cơ chế riêng và phải hỗ trợ thu hồi khi credential bị thay đổi.

## 9. Nâng cấp hash khi thay tham số

Khả năng nâng cấp lâu dài là ưu điểm của định dạng hash chứa thuật toán và tham số. Khi phần cứng hoặc mức đe dọa thay đổi, ta có thể tăng bộ nhớ/số lượt mà vẫn xác minh được hash tạo từ cấu hình trước.

Ví dụ:

~~~text
Hash cũ: $argon2id$v=19$m=32768,t=2,p=1$...$...
Hash mới: $argon2id$v=19$m=65536,t=3,p=1$...$...
~~~

Hai chuỗi là **minh họa**, không phải hash hợp lệ. Luồng nâng cấp an toàn:

1. Dùng metadata trong hash cũ để **xác minh mật khẩu** bằng thư viện được hỗ trợ.
2. Nếu mật khẩu đúng và chính sách hiện hành yêu cầu cấu hình mới, tạo hash mới từ **mật khẩu người dùng vừa gửi**, với salt ngẫu nhiên mới.
3. Cập nhật theo kiểu compare-and-swap: chỉ thay hash khi bản ghi vẫn là phiên bản vừa xác minh.
4. Khi cập nhật thành công, các lượt đăng nhập sau dùng hash mới; nếu có cập nhật đồng thời, không ghi đè giá trị mới hơn.
5. Với tài khoản lâu không đăng nhập, có thể hỗ trợ hash cũ trong giai đoạn chuyển đổi có kiểm soát hoặc dùng luồng đặt lại mật khẩu theo chính sách.

Không lưu mật khẩu plaintext hoặc gửi vào hàng đợi để “rehash sau”. Không thể tạo hash Argon2id đúng cho một mật khẩu **chỉ từ chuỗi hash cũ** nếu không có mật khẩu gốc. Cũng không được nhầm **rehash cùng mật khẩu** với **vô hiệu hóa mật khẩu đã lộ**: nếu một người khác biết bí mật đó thì họ vẫn có thể đăng nhập, trừ khi người dùng đổi hoặc hệ thống thu hồi credential.

### Vì sao không tự động hạ work factor?

`check_needs_rehash()` thường chỉ nhận ra hash cũ **khác cấu hình hiện tại**; bản thân hàm không thể quyết định cấu hình hiện tại mạnh hơn hay yếu hơn. Nếu thư viện thay mặc định hoặc triển khai lùi cấu hình, việc rehash có thể vô tình làm yếu bản ghi.

Hãy quản lý tham số theo phiên bản chính sách bảo mật, kiểm tra trước khi triển khai và chỉ nâng cấp theo thay đổi **có chủ đích**.

## 10. Giới hạn tài nguyên và xử lý đầu vào không đáng tin cậy

Argon2id được thiết kế để tốn tài nguyên. Điều này giúp chống dò ngoại tuyến nhưng cũng tạo một bề mặt bị lạm dụng khi nhiều yêu cầu đăng nhập đồng thời.

| Nguy cơ | Hướng giảm thiểu |
| --- | --- |
| Bot gửi nhiều mật khẩu sai | Rate limit trước KDF, giám sát theo nhiều tín hiệu, giới hạn số phép Argon2id đang chạy |
| Nhiều request KDF dùng RAM cùng lúc | Bounded worker pool, semaphore, backpressure và ngân sách RAM trên mỗi instance |
| Hash/metadata bất thường chứa cost rất lớn | Chỉ chấp nhận thuật toán, phiên bản và khoảng tham số được phép; không cấp phát tài nguyên vô hạn theo bản ghi thiếu tin cậy |
| User không tồn tại trả quá nhanh, lộ trạng thái tài khoản | Phản hồi chung; cân nhắc dummy hash/timing cân bằng, kết hợp rate limit vì dummy hash cũng tiêu thụ tài nguyên |
| Đăng nhập thành công cần rehash thêm lần nữa | Tính vào capacity planning; giám sát tỷ lệ rehash và độ trễ trong giai đoạn di chuyển |
| Thư viện, runtime hoặc cấu hình thay đổi | Benchmark lại trên môi trường tương đương production và giám sát rollout |

Nếu dùng dummy hash để giảm khác biệt thời gian giữa tài khoản tồn tại và không tồn tại, hãy nhớ nó cũng tiêu hao CPU/RAM. Không đặt dummy hash cấu hình quá lớn mà thiếu rate limit; cũng không thể loại bỏ mọi kênh lộ tài khoản chỉ nhờ một phép băm giả.

Khi một node bị quá tải, cần cơ chế từ chối/thử lại có kiểm soát thay vì để hàng đợi đăng nhập phát triển vô hạn. Độ trễ p95/p99, RSS/RAM đỉnh, CPU và số request đang chờ là tín hiệu vận hành quan trọng.

## 11. Argon2id so với bcrypt, scrypt và PBKDF2

| Thuật toán | Khả năng điều chỉnh chi phí | Điểm mạnh | Giới hạn/lưu ý |
| --- | --- | --- | --- |
| **Argon2id** | Thời gian, **bộ nhớ**, song song | Lựa chọn hiện đại cân bằng nhiều mối đe dọa và hỗ trợ tham số bộ nhớ | Cần quản lý RAM và giới hạn đồng thời |
| **scrypt** | CPU/bộ nhớ qua `N, r, p` | Cũng có thiết kế tiêu thụ bộ nhớ | Tham số khác Argon2id; phải tính tài nguyên và kiểm thử tải |
| **bcrypt** | `cost` tăng khối lượng tính toán | Được dùng lâu năm, có nhiều thư viện hỗ trợ | Nhiều triển khai giới hạn khoảng **72 byte** mật khẩu đầu vào; chủ yếu điều chỉnh thời gian |
| **PBKDF2** | Số vòng lặp với PRF như HMAC-SHA-256 | Tương thích trong môi trường có ràng buộc tiêu chuẩn hoặc API | Ít tốn bộ nhớ, cần số vòng lặp được cập nhật theo khuyến nghị hiện hành |

Không phải hệ thống dùng bcrypt/PBKDF2 đều “hỏng”. Độ an toàn phụ thuộc tham số, thư viện, chính sách mật khẩu và khả năng vận hành. Tuy nhiên, khi xây ứng dụng mới và có thư viện đáng tin cậy, **Argon2id thường là lựa chọn ưu tiên**.

Nếu di chuyển từ bcrypt/PBKDF2/scrypt sang Argon2id, hãy lưu rõ loại thuật toán của bản ghi cũ để xác minh bằng đúng cơ chế, rồi **nâng cấp khi người dùng đăng nhập thành công**. Cần tránh tự dùng Argon2id trực tiếp lên chuỗi hash cũ như thể đó là mật khẩu gốc. Với bcrypt cũ, kiểm tra kỹ giới hạn **72 byte** và cách thư viện xử lý đầu vào Unicode hoặc quá dài; không âm thầm cắt mật khẩu khi chuyển đổi.

## 12. Những hiểu nhầm thường gặp

**“Argon2id chỉ là SHA-256 lặp nhiều lần.”** Sai. Đây là password KDF được thiết kế với cấu trúc sử dụng bộ nhớ và cơ chế truy cập phức tạp hơn, không thể thay bằng vòng lặp SHA-256 tự viết.

**“Salt phải được giữ bí mật.”** Sai. Salt có thể nằm trong PHC string; nhiệm vụ của nó là khiến mỗi hash có bài toán riêng, không phải làm khóa bí mật.

**“Tăng `p` từ 1 lên 4 nghĩa là dùng RAM gấp bốn lần.”** Không đúng về định nghĩa. `m` mô tả tổng bộ nhớ cho một phép Argon2; `p` là số lane. Số phép thử chạy **đồng thời** mới làm tổng bộ nhớ toàn hệ thống cộng dồn.

**“Argon2id với `m=65536` luôn mất đúng một khoảng thời gian.”** Sai. `m` là KiB, `t` là số lượt, còn độ trễ phụ thuộc phần cứng và tải thực tế.

**“Chỉ cần Argon2id thì mật khẩu `123456` an toàn.”** Sai. Attacker thường thử mật khẩu rất phổ biến trước. Cost làm mỗi phép thử đắt hơn nhưng không làm bí mật dễ đoán trở nên ngẫu nhiên.

**“Thay đổi cấu hình làm hash cũ tự được nâng cấp.”** Sai. Hash cũ chứa metadata chi phí cũ và thường được xác minh theo thông số đó, cần rehash có kiểm soát.

**“Rehash làm mật khẩu từng bị lộ không còn hợp lệ.”** Sai nếu vẫn dùng cùng mật khẩu. Phải đổi hoặc vô hiệu hóa mật khẩu và xử lý phiên bị ảnh hưởng.

**“Argon2id cho phép bỏ giới hạn tốc độ đăng nhập.”** Sai. Password hashing chủ yếu tăng chi phí dò ngoại tuyến, còn rate limit/MFA bảo vệ đường đăng nhập trực tuyến.

## 13. Checklist khi triển khai Argon2id

- [ ] Dùng thư viện Argon2id uy tín, được duy trì; không tự triển khai hàm mật mã.
- [ ] Lưu PHC string hoặc định dạng tương đương chứa đủ thuật toán, phiên bản, salt và tham số.
- [ ] Tạo salt ngẫu nhiên mới mỗi khi tạo/đổi/đặt lại password hash.
- [ ] Chọn `m, t, p` sau khi benchmark cả độ trễ KDF và tải đăng nhập đồng thời.
- [ ] Giới hạn RAM/CPU mỗi instance, số phép KDF song song, rate limit và timeout.
- [ ] Xác minh bằng API thư viện với tham số trong hash đã lưu; không tự sinh salt khi verify.
- [ ] Có quy trình nâng cấp hash theo phiên bản cấu hình, chỉ rehash sau khi xác minh thành công.
- [ ] Không dùng cache mật khẩu plaintext; không ghi mật khẩu, hash hoặc dữ liệu trung gian vào log.
- [ ] Từ chối hash không hợp lệ và cost ngoài phạm vi hỗ trợ; theo dõi lỗi vận hành tách khỏi phản hồi công khai.
- [ ] Có blocklist mật khẩu bị lộ, hỗ trợ passphrase dài và xử lý Unicode nhất quán.
- [ ] Bảo vệ đường đăng nhập bằng TLS, rate limit, MFA và quản lý phiên/thu hồi credential.
- [ ] Có kế hoạch xử lý rò rỉ password hash, kể cả trường hợp mật khẩu yếu hoặc đã bị kẻ tấn công biết.

## 14. Tự kiểm tra kiến thức

1. **Argon2id có mục tiêu gì khi băm mật khẩu?** Làm phép thử mật khẩu tốn thời gian và bộ nhớ để giảm lợi thế dò đoán ngoại tuyến, đồng thời hỗ trợ xác minh mà không lưu mật khẩu gốc.
2. **Argon2id khác Argon2i và Argon2d ra sao?** Nó kết hợp kiểu truy cập bộ nhớ không phụ thuộc dữ liệu ở giai đoạn đầu với kiểu phụ thuộc dữ liệu ở phần còn lại.
3. **Ba tham số `m, t, p` lần lượt biểu thị gì?** Bộ nhớ, số lượt và độ song song; `t` không phải số giây, `m` thường là KiB.
4. **Vì sao hai tài khoản dùng cùng mật khẩu vẫn có hash khác nhau?** Mỗi lần tạo hash có salt ngẫu nhiên riêng.
5. **Thư viện cần dùng salt nào khi xác minh?** Salt và tham số của bản ghi hash đã lưu, không phải salt sinh mới.
6. **24 lượt Argon2id đồng thời dùng 64 MiB/lượt yêu cầu khoảng bao nhiêu bộ nhớ cho phần KDF?** Khoảng 1,5 GiB, chưa tính overhead.
7. **Tại sao phải dùng `check_needs_rehash()` sau verify thành công?** Để biết hash được tạo bằng cấu hình khác chính sách hiện hành, rồi nâng cấp có kiểm soát mà không lưu mật khẩu gốc.
8. **Nếu mật khẩu đã lộ, chỉ tăng bộ nhớ Argon2id và rehash có đủ không?** Không. Bí mật cũ vẫn hợp lệ nếu không được thay hoặc vô hiệu hóa.

**Ghi nhớ:** Argon2id là một **password KDF có thể điều chỉnh bộ nhớ, số lượt và độ song song**, giúp tăng chi phí dò mật khẩu ngoại tuyến. Để dùng an toàn, cần salt ngẫu nhiên, cấu hình được benchmark dưới tải, API xác minh chuẩn, kế hoạch nâng cấp hash và những lớp bảo vệ luồng đăng nhập ngoài thuật toán băm.
