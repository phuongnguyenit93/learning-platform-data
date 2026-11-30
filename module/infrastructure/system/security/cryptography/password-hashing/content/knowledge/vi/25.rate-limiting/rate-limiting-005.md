# Backoff

**Backoff** trong bảo vệ đăng nhập là cơ chế **tăng khoảng thời gian phải chờ** sau những lần xác minh thông tin đăng nhập thất bại hoặc khi xuất hiện hành vi có nguy cơ lạm dụng. Nếu một đối tượng cứ tiếp tục thử mật khẩu sai, hệ thống có thể cho phép thử ít thường xuyên hơn thay vì xử lý mọi yêu cầu ngay lập tức. Backoff giúp giảm tốc độ **dò đoán mật khẩu trực tuyến** và bảo vệ tài nguyên khi hàm xác minh mật khẩu như Argon2id hoặc scrypt có chi phí tính toán và bộ nhớ đáng kể.

Bài **“Backoff”** thuộc chương **Rate limiting** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Phạm vi bài là thiết kế delay tăng dần, chọn tín hiệu hạn chế, thực thi nhất quán giữa nhiều instance, tránh khóa tài khoản do đối thủ, xử lý lỗi và kiểm thử. Cơ chế này bổ sung cho việc lưu/xác minh mật khẩu bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2**, với salt, work factor và nâng cấp hash; nó **không thay thế** password hashing chuyên dụng.

> **Nguyên tắc:** Backoff dùng để kiểm soát **tốc độ thử trên dịch vụ**, không biến mật khẩu yếu thành khó đoán và không ngăn kẻ tấn công **dò ngoại tuyến** khi đã có bản sao database hash. Thiết kế phải cân bằng giữa **giảm lạm dụng**, **không tiết lộ tài khoản** và **không để đối thủ dễ dàng khóa người dùng hợp pháp**.

## 1. Backoff khác gì rate limiting?

**Rate limiting** là khái niệm rộng: một hệ thống hạn chế số yêu cầu hoặc công việc có thể thực hiện trong một khoảng thời gian. **Backoff** là một chiến lược phản ứng cụ thể: khoảng chờ **tăng dần** khi phát sinh thêm thất bại hoặc tín hiệu rủi ro.

| Cơ chế | Hoạt động cơ bản | Thích hợp với |
| --- | --- | --- |
| Giới hạn cố định | Ví dụ chỉ xử lý tối đa `K` yêu cầu trong một cửa sổ thời gian | Giới hạn tổng lưu lượng, giới hạn API phổ thông |
| Token bucket | Mỗi yêu cầu tiêu thụ token; token được nạp lại theo tốc độ quy định | Cho phép burst nhỏ nhưng giới hạn tốc độ dài hạn |
| Sliding window | Đo số request trong một khoảng thời gian trượt | Theo dõi mật độ yêu cầu liên tục |
| **Backoff tăng dần** | Sau các lần sai, phải chờ lâu hơn trước khi thử tiếp | Hạn chế thử mật khẩu liên tiếp, chiếm dụng KDF |
| Khóa cứng tài khoản | Chặn trong thời hạn hoặc cần quy trình mở khóa | Một số trường hợp rủi ro cao, nhưng dễ bị lạm dụng gây từ chối dịch vụ |
| Admission/concurrency control | Giới hạn số tác vụ đang chạy đồng thời | Bảo vệ RAM/CPU của Argon2id/scrypt |

Các cơ chế này **có thể kết hợp**. Ví dụ token bucket theo nguồn truy cập chặn request flood, backoff theo tài khoản/phiên làm chậm đoán mật khẩu, còn giới hạn số công việc hashing đồng thời bảo vệ RAM khi lưu lượng bất ngờ tăng.

### 1.1. Tại sao không chỉ “cho thử 5 lần rồi khóa”?

Giới hạn cứng theo tài khoản dễ bị **denial of service (DoS)**: kẻ tấn công cố nhập sai 5 lần với email của người khác để khóa tài khoản đó. Backoff có giới hạn giúp nâng chi phí thử tiếp theo mà không nhất thiết khóa tài khoản vô thời hạn. Tuy nhiên **backoff theo tài khoản một cách máy móc vẫn có thể bị lợi dụng** để trì hoãn đăng nhập của nạn nhân; vì vậy cần nhiều tín hiệu và giới hạn thời gian chờ.

## 2. Backoff bảo vệ trước những mô hình tấn công nào?

### 2.1. Brute force vào một tài khoản

Đối thủ chọn một tài khoản rồi gửi rất nhiều mật khẩu ứng viên. Nếu server xử lý ngay từng request, tốc độ chỉ bị giới hạn bởi mạng và năng lực máy chủ. Backoff khiến các lần thử kế tiếp bị trì hoãn hoặc từ chối tạm thời.

```text
Không có backoff:
  sai -> thử tiếp -> sai -> thử tiếp -> sai -> thử tiếp -> ...

Có backoff:
  sai -> sai -> sai -> chờ ngắn -> sai -> chờ dài hơn
                             -> sai -> chờ dài hơn (đến giới hạn)
```

### 2.2. Password spraying

Đối thủ thử **một số mật khẩu phổ biến trên rất nhiều tài khoản**, mỗi tài khoản chỉ nhận một vài lần thử. Nếu chỉ có backoff theo tài khoản, ngưỡng có thể không bao giờ đạt. Cần thêm tín hiệu **nguồn truy cập, mạng, thiết bị, hành vi tổng hợp và số tài khoản bị thử**, tùy kiến trúc và quy định riêng tư.

### 2.3. Credential stuffing

Đối thủ sử dụng các cặp username–password đã lộ từ dịch vụ khác. Nhiều lần thử có thể **thành công ngay** nếu người dùng tái sử dụng mật khẩu; vì vậy backoff chỉ là một lớp giảm tốc độ. Cần **MFA/passkey, mật khẩu độc nhất, phát hiện đăng nhập bất thường và kiểm soát phiên**. Không chỉ dựa vào đếm số lần mật khẩu sai.

### 2.4. Đánh vào tài nguyên password KDF

Argon2id và scrypt được chọn một phần vì tính **memory-hard**, khiến mỗi phép đoán ngoại tuyến tốn tài nguyên. Khi người dùng đăng nhập, **máy chủ cũng phải trả chi phí xác minh đó**. Nếu kẻ tấn công gửi nhiều request đồng thời, mỗi request có thể làm tăng RAM/CPU, ngay cả khi toàn bộ mật khẩu đều sai.

Backoff giảm **lưu lượng tiếp tục theo thời gian**, nhưng không đủ để xử lý **hàng nghìn request đồng thời ngay từ đầu**. Cần giới hạn KDF concurrency và admission control **trước** khi gọi hàm verify tốn bộ nhớ.

## 3. Exponential backoff có giới hạn

Một mô hình thường dùng là tăng delay theo cấp số nhân sau một số lần thất bại liên tiếp:

\[
D(n)=
\begin{cases}
0, & n<k,\\
\min(D_{\max},D_0\cdot 2^{n-k}), & n\geq k.
\end{cases}
\]

Trong đó:

- `n`: số lần **mật khẩu không khớp đã được xác minh** trong cửa sổ hoặc ngữ cảnh chính sách được xác định.
- `k`: lần thất bại bắt đầu áp dụng backoff.
- `D_0`: khoảng chờ đầu tiên, ví dụ tính bằng giây.
- `D_max`: giới hạn trên, tránh thời gian chờ tăng không kiểm soát.
- `D(n)`: khoảng chờ áp dụng sau lần thất bại thứ `n`.

Ví dụ **chỉ để học công thức**, lấy `k=3`, `D_0=2 giây`, `D_max=60 giây`:

| Lần mật khẩu không khớp `n` | Khoảng chờ sau lần đó | Ý nghĩa |
| ---: | ---: | --- |
| 1 | 0 giây | Chưa đạt ngưỡng |
| 2 | 0 giây | Chưa đạt ngưỡng |
| 3 | 2 giây | Bắt đầu backoff |
| 4 | 4 giây | Tăng gấp đôi |
| 5 | 8 giây | Tiếp tục tăng |
| 6 | 16 giây | Tăng sau thất bại |
| 7 | 32 giây | Gần chạm giới hạn |
| 8 | 60 giây | Đã chạm `D_max` |
| 9 trở đi | 60 giây | Không tăng vô hạn |

**Không nên sao chép các con số trên thành chính sách production.** Ngưỡng và khoảng chờ phải dựa trên mô hình đe dọa, trải nghiệm người dùng, tải của KDF, số lỗi gõ hợp pháp và khả năng bị lạm dụng. Một số sản phẩm chọn đường cong tăng chậm hơn, nhiều ngưỡng rủi ro hoặc quy tắc phân biệt phiên/thiết bị đáng tin cậy.

### 3.1. Tính backoff sau thất bại, không phải sau mọi request

Trong mô hình trên, `n` chỉ tăng khi **đã thực sự kiểm tra mật khẩu và nhận mismatch**. Một request bị từ chối vì **đang trong thời gian chờ** không chứng minh có thêm mật khẩu sai. Có thể đếm request bị chặn trong **metric/layer chống flood riêng**, nhưng không nên tự tăng bộ đếm mật khẩu sai mỗi lần client làm mới trang.

Tương tự:

- **DB timeout** không đồng nghĩa người dùng nhập sai mật khẩu.
- **Hash lưu bị hỏng** hoặc **thuật toán chưa hỗ trợ** không chứng minh mismatch.
- **Lỗi RAM/CPU của Argon2id/scrypt** là lỗi xác minh, không phải mật khẩu sai.
- **Account không tồn tại** không có bản ghi để verify; cần chính sách anti-enumeration riêng.

Việc phân loại đúng giúp ngăn một sự cố hạ tầng gây hàng loạt tài khoản bị kéo dài thời gian chờ.

### 3.2. Vì sao phải có `D_max`?

Nếu tăng `2^n` mà không có giới hạn, chỉ vài lần thất bại bổ sung có thể khiến thời gian chờ thành giờ hoặc ngày; thậm chí biểu thức số nguyên có thể vượt giới hạn. Backoff trong xác thực thường cần một **trần thời gian rõ ràng**, chính sách phục hồi và đường khôi phục tài khoản an toàn.

Tăng số mũ phải được **chặn trước khi tính** hoặc dùng phép nhân có kiểm soát. Không để đầu vào như một bộ đếm lỗi bị hỏng làm CPU chạy mã số học lớn hoặc ép service ghi thời điểm chờ vô hạn.

## 4. Thời gian chờ được áp dụng ở đâu?

### 4.1. Không dùng `sleep()` để giữ worker HTTP

Một cách cài đặt đơn giản nhưng nguy hiểm:

```python
# KHÔNG NÊN dùng trong handler đồng bộ:
time.sleep(delay_seconds)
return verify_password(password)
```

Nếu hàng nghìn request cùng bị backoff, chúng có thể giữ hàng nghìn thread, connection hoặc request slot trong khi chỉ “ngủ”. Đây là cơ hội DoS rất rõ.

Thiết kế thường tốt hơn:

1. Lưu một thời điểm **`not_before` / `next_allowed_at`** trong bộ trạng thái backoff.
2. Khi request tới, kiểm tra xem thời điểm hiện tại đã qua hạn hay chưa.
3. Nếu còn trong thời gian chờ, trả phản hồi giới hạn **ngay**, không gọi KDF và không giữ worker để đợi.
4. Khi đến hạn và được admission control cho phép, mới thực hiện verify.
5. Sau mismatch, cập nhật atomically số lần sai và deadline kế tiếp.

```mermaid
flowchart TD
    A[POST đăng nhập] --> B[Kiểm tra định dạng, kích thước, rate limit]
    B --> C{Backoff còn hiệu lực?}
    C -->|Có| D[Trả phản hồi giới hạn chung, không chạy KDF]
    C -->|Không| E{KDF admission có chỗ?}
    E -->|Không| F[Từ chối tạm thời hoặc điều tiết tải]
    E -->|Có| G[Đọc hash và verify theo đúng scheme]
    G --> H{Kết quả}
    H -->|Mismatch| I[Tăng trạng thái backoff nguyên tử]
    H -->|Lỗi DB hoặc KDF| J[Phân loại lỗi hệ thống, fail closed]
    H -->|Match| K[Kiểm tra MFA, account, session]
    I --> L[Phản hồi thất bại thông tin đăng nhập]
```

### 4.2. Có cần header `Retry-After`?

Khi giới hạn tạm thời, HTTP `429 Too Many Requests` có thể đi cùng `Retry-After` hoặc một thông điệp chung hướng dẫn thử lại. Nhưng việc công bố **chính xác một deadline theo tài khoản** có thể giúp đối thủ suy đoán tài khoản có tồn tại hoặc biết trạng thái bộ đếm.

Nên đánh giá:

- Với hạn chế theo **nguồn truy cập/actor**, có thể cung cấp chỉ dẫn retry phù hợp và được làm tròn.
- Với hạn chế **riêng một tài khoản**, không nên để HTTP status, header hoặc thời gian chờ tạo oracle liệt kê tài khoản.
- Không tin client tự tuân thủ `Retry-After`; thời hạn phải được **thực thi server-side**.
- Client không nên tự retry dồn dập khi nhận 429/503; cần UX rõ, không tiết lộ nội bộ.

Phản hồi 429 cho trạng thái hạn chế là hợp lý trong nhiều hệ thống, nhưng không có một cách ánh xạ cố định giải quyết được mọi mô hình đe dọa. Điểm bất biến là **không xác minh thêm mật khẩu và không cấp phiên vì request đang bị hạn chế**.

## 5. Chọn khóa backoff: account, IP hay session?

Chỉ dùng một khóa thường tạo điểm yếu. Chẳng hạn, IP có thể thay đổi hoặc được chia sẻ bởi nhiều người dùng; còn khóa theo account có thể bị đối thủ dùng để làm nạn nhân chậm đăng nhập.

| Khóa/tín hiệu | Chặn được điều gì? | Rủi ro/giới hạn |
| --- | --- | --- |
| **Account/định danh đăng nhập** | Đoán nhiều mật khẩu trên cùng một account từ nhiều IP | Bị lợi dụng làm chậm/khóa nạn nhân; phải tránh liệt kê account |
| **Nguồn truy cập/IP** | Lưu lượng lớn đến từ một nguồn | NAT, mạng văn phòng, VPN có thể chia sẻ IP; botnet đổi IP |
| **Session/device token** | Hành vi lặp trong một phiên hoặc thiết bị | Cookie có thể bị xóa/đổi; device fingerprint có giới hạn riêng tư |
| **Cặp account + nguồn** | Đoán lặp một account từ một nguồn cụ thể | Botnet phân tán có thể né ngưỡng |
| **Số account khác nhau bị thử từ cùng nguồn** | Password spraying qua nhiều danh tính | Cần giới hạn bộ nhớ/cardinality và tránh lộ danh tính trong metrics |
| **Toàn dịch vụ/KDF workers** | Ngăn một đợt lưu lượng làm cạn RAM/CPU | Không phân biệt đúng người dùng hợp pháp nếu thiếu ưu tiên/phân bổ |

Một hệ thống thường kết hợp **giới hạn nhẹ theo account**, **giới hạn mạnh hơn theo actor/nguồn có tín hiệu xấu**, phát hiện hành vi spraying và **ngân sách KDF toàn dịch vụ**. Chính sách phải giảm tác động lên người dùng hợp pháp sau một vài lỗi gõ, nhất là khi nhiều người cùng dùng IP.

### 5.1. Có nên dùng email bản rõ làm Redis key?

Ví dụ `login:alice@example.com:failures` làm khóa dễ debug nhưng có thể để lộ định danh trong bản dump Redis, dashboard hoặc truy vấn vận hành. Có thể dẫn xuất khóa nội bộ dạng **HMAC của định danh đã chuẩn hóa** bằng một khóa bí mật quản lý phù hợp:

```text
normalized_login = normalize_login_per_policy(login)
opaque_key = HMAC-SHA256(server_secret, normalized_login)
redis_key = "auth:acct:" + hex(opaque_key)
```

Đây là kỹ thuật **giảm lộ định danh trong key**, không thay thế quyền truy cập Redis hay mã hóa dữ liệu nhạy cảm khi cần. Khóa HMAC phải có vòng đời/quản lý xoay vòng phù hợp và không lưu trong cùng kho lộ ra ngoài với dữ liệu mà nó bảo vệ.

Nếu account không tồn tại, hệ thống vẫn có thể áp dụng một khóa tương tự từ định danh đã chuẩn hóa để tránh khác biệt rõ ràng giữa username có/không có. Nhưng **không được tạo vô hạn trạng thái bền vững** cho chuỗi username rác: đặt TTL, giới hạn kích thước và bảo vệ trước tấn công làm đầy kho khóa.

### 5.2. Định danh phải được chuẩn hóa nhất quán

Nếu ứng dụng có quy tắc canonical hóa email/username, cùng một định danh phải tạo cùng khóa limiter giữa các request. Không tùy ý xóa dấu chấm hay phần sau `+` của mọi email, vì các nhà cung cấp có quy tắc khác nhau. Đừng để login `Alice` và `alice` vượt limiter khi hệ thống thực tế coi chúng là cùng một tài khoản.

## 6. Bộ đếm lỗi và cửa sổ thời gian

Backoff không chỉ cần một bộ đếm, mà còn cần định nghĩa **đếm lỗi trong bao lâu** và **khi nào giảm mức hạn chế**.

| Mô hình | Cách hoạt động | Lưu ý |
| --- | --- | --- |
| Bộ đếm trong **fixed window** | Đếm số thất bại trong một cửa sổ cố định | Lỗi ở sát ranh giới hai cửa sổ có thể tạo burst |
| Bộ đếm **sliding window** | Đếm lỗi trong `W` phút gần nhất | Chính xác hơn nhưng tốn trạng thái hoặc phép tính |
| TTL từ lần thất bại gần nhất | Mỗi lần sai kéo dài thời gian sống của bộ đếm | Có thể duy trì mức phạt lâu nếu bị tấn công liên tục |
| Decaying score | Điểm rủi ro giảm dần khi không có lỗi | Linh hoạt hơn nhưng khó diễn giải/kiểm thử |
| Backoff kết hợp rủi ro | Số lỗi + nguồn + MFA + hành vi bất thường | Cần kiểm soát quyết định và fairness |

Ví dụ minh họa: trong một cửa sổ 15 phút, sau ba lần mismatch bắt đầu backoff; nếu không có lỗi mới trong một khoảng phục hồi, mức phạt giảm hoặc hết hạn. Đây chỉ là ví dụ thiết kế, **không phải ngưỡng khuyến nghị phổ quát**.

**Hai deadline cần phân biệt:** `window_expires_at` để quyết định lúc nào lịch sử lỗi không còn được tính, và `next_allowed_at` để quyết định request kế tiếp có được verify hay không. Đừng tự giả định xóa bộ đếm ngay tại `next_allowed_at`, vì vậy đối thủ có thể thử vô hạn theo mỗi đợt chờ ngắn.

### 6.1. Có reset counter sau đăng nhập đúng không?

Có thể giảm hoặc xóa bộ đếm mismatch theo account sau **đăng nhập thành công đã được chấp nhận**, nhưng chính sách phải xét:

- Chỉ có **mật khẩu khớp** nhưng account còn cần MFA hoặc bị vô hiệu: có nên coi là thành công đủ để xóa toàn bộ hạn chế?
- Một đối thủ biết mật khẩu và liên tục đăng nhập thành công có thể cố xóa dấu vết của các thử nghiệm khác.
- Bộ đếm theo **nguồn tấn công** và tín hiệu spraying toàn dịch vụ thường **không nên xóa chỉ vì một account đăng nhập thành công**.
- Cần giữ **audit/metrics** về hành vi đáng ngờ ngay cả khi trạng thái backoff được reset.

Không nên xóa mọi trạng thái backoff theo account chỉ vì một client tự báo “đăng nhập thành công”. Quyết định phải dựa trên **kết quả xác thực server-side** và chính sách rõ.

## 7. Thực hành Python: hàm tính backoff có trần

Ví dụ dưới đây chỉ tính **thời gian chờ theo số lần mismatch đã xác minh**. Nó không tự làm việc với Redis, DB hoặc HTTP và không phải cấu hình production hoàn chỉnh.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class BackoffPolicy:
    start_after_failures: int = 3
    initial_seconds: int = 2
    maximum_seconds: int = 60

    def validate(self) -> None:
        if self.start_after_failures < 1:
            raise ValueError("Invalid backoff threshold")
        if self.initial_seconds < 1:
            raise ValueError("Initial delay must be positive")
        if self.maximum_seconds < self.initial_seconds:
            raise ValueError("Maximum delay must cover initial delay")


def backoff_seconds(
    verified_mismatches: int,
    policy: BackoffPolicy,
) -> int:
    policy.validate()
    if verified_mismatches < 0:
        raise ValueError("Negative mismatch count")
    if verified_mismatches < policy.start_after_failures:
        return 0

    # Chặn số mũ sớm, tránh 2 ** một số cực lớn nếu
    # counter hỏng hoặc bị điều khiển ngoài ý muốn.
    exponent = min(verified_mismatches - policy.start_after_failures, 32)
    delay = policy.initial_seconds * (1 << exponent)
    return min(delay, policy.maximum_seconds)


policy = BackoffPolicy()
assert [backoff_seconds(i, policy) for i in range(1, 10)] == [
    0, 0, 2, 4, 8, 16, 32, 60, 60
]
```

Điểm quan trọng:

- Hàm dùng **số lỗi đã được xác minh**; không tự tăng số lỗi theo mỗi request bị 429 hoặc theo lỗi hệ thống.
- Dùng `maximum_seconds` và chặn exponent để không sinh số cực lớn.
- Không có `time.sleep`; bên ngoài hàm phải lưu thời điểm **`next_allowed_at = now + delay`** và kiểm tra trước khi chạy KDF.
- Việc lưu/đọc/thay đổi state phải **nguyên tử giữa nhiều instance**, không chỉ nằm trong biến local Python.
- Các số trong `BackoffPolicy` là **dữ liệu bài học**, không phải tham số vận hành được khuyến nghị.

### 7.1. Jitter có tác dụng gì?

Nếu nhiều client đều bị chặn và đồng loạt retry đúng một mốc thời gian, backend có thể nhận **đợt tải đồng bộ**. *Jitter* là một biến thiên ngẫu nhiên nhỏ trong khoảng chờ nhằm dàn trải thời điểm request quay lại.

Ví dụ một phương án:

\[
D_{\text{jitter}} = D\cdot U(0.8,1.2),
\]

với `U(a,b)` là giá trị được lấy ngẫu nhiên trong khoảng `[a,b]`. Trong thực tế còn cần **giữ trần delay**, kiểm soát độ phân giải đồng hồ và bảo đảm chính sách có thể kiểm thử. Jitter có thể áp dụng trong **retry của client/service** hoặc một số cơ chế backoff server-side, nhưng **không bắt buộc** cho mọi chính sách xác thực.

Lưu ý: jitter không dùng để “ẩn” tất cả side-channel. Nó cũng không thay thế rate limit, và không nên trở thành cách phát sinh delay có thể dự đoán/tránh né. Đối với một yêu cầu bị chặn, server vẫn phải có **deadline được lưu và thực thi**.

### 7.2. Phân biệt backoff cho attacker và retry của client

Ở tầng xác thực, **server quyết định quyền được thử**, còn client chỉ được **tôn trọng hạn chế** và tránh retry quá nhanh. Thêm exponential retry ở frontend mà không có kiểm soát server-side **không ngăn bot**: đối thủ có thể gửi request trực tiếp bằng công cụ riêng.

Một request POST chứa mật khẩu **không nên được client tự retry vô hạn** trên lỗi mạng vì có thể tạo nhiều lần thử và nhiễu tín hiệu. Với 429/503, UI nên hiển thị hướng dẫn phù hợp và dùng giới hạn retry rõ, không lưu mật khẩu vào queue nền hoặc log.

## 8. Redis và tính nguyên tử của trạng thái backoff

Trong hệ thống nhiều instance, lưu `failed_attempts` trong biến của từng worker sẽ tạo khả năng bypass bằng load balancing: request gửi tới instance mới có thể thấy bộ đếm bằng 0. Cần một kho trạng thái dùng chung hoặc một cơ chế phân tán có mức nhất quán phù hợp.

Một record backoff có thể gồm:

```text
Key: auth:acct:<opaque-identifier>
Fields:
  mismatch_count       = 5
  next_allowed_at_ms   = <epoch milliseconds>
  window_expires_at_ms = <epoch milliseconds>
  policy_version       = "example-v1"
TTL:
  đủ để giữ thông tin backoff và cửa sổ theo chính sách
```

**Không** lưu mật khẩu, encoded hash, reset token hoặc cookie phiên vào Redis key/value backoff. Đối với account ID hoặc email, dùng định danh đã hạn chế truy cập; cấu hình TTL và eviction theo mô hình vận hành.

### 8.1. Hai thao tác cần bảo đảm

1. **Kiểm tra gate**: khi request đến, đọc trạng thái hạn chế và xác định có được thực hiện verify hay không.
2. **Ghi nhận mismatch**: sau khi verifier hoàn tất và cho kết quả mật khẩu không khớp, tăng bộ đếm và tính deadline mới **bằng một thao tác nguyên tử**.

Pseudocode:

```text
function allow_attempt(scope_key):
    state = shared_store.read_consistently(scope_key)
    now = authoritative_server_time()
    if state is invalid:
        return follow_limiter_failure_policy()
    if now < state.next_allowed_at:
        return DENIED_TEMPORARILY
    return ALLOWED_TO_ATTEMPT

function record_verified_mismatch(scope_key):
    ATOMIC IN SHARED STORE:
        state = load_or_initialize(scope_key)
        now = authoritative_server_time()
        state = apply_window_reset_or_decay(state, now)
        state.mismatch_count += 1
        delay = backoff_seconds(state.mismatch_count, policy)
        state.next_allowed_at = max(state.next_allowed_at, now + delay)
        set_expiry_according_to_window_and_delay(state)
        persist(state)
    return delay
```

Trong Redis, các thao tác như cập nhật bộ đếm và deadline có thể được gộp bằng **Lua script** hoặc cơ chế atomic phù hợp; với DB quan hệ có thể dùng transaction và kiểm soát cạnh tranh. Nếu dùng Redis `TIME` trong script, cần bảo đảm các điều kiện phiên bản/triển khai phù hợp; đừng dựa vào đồng hồ của nhiều instance vốn có thể lệch nhau rồi cộng trừ deadline không nhất quán.

### 8.2. Vì sao chỉ atomic increment chưa đủ?

Nếu chỉ gọi `INCR failures` rồi tính deadline trong application và `SET next_allowed_at` độc lập, hai request đồng thời có thể ghi đè deadline của nhau. Một request cũ tính delay ngắn có thể hoàn tất sau request mới tính delay dài và làm **rút ngắn thời gian hạn chế**.

Đối với trạng thái chia sẻ, cập nhật nên bảo đảm **deadline không lùi lại** ngoài quy tắc giảm/xóa hợp lệ. Nếu dùng `max(previous, candidate)`, cần định nghĩa riêng khi cửa sổ hết hạn hoặc khi một bước xác thực thành công được phép reset, tránh giữ delay vô hạn chỉ vì state cũ.

### 8.3. Kiểm tra gate cũng có race

Hai request có thể cùng thấy `next_allowed_at <= now` và cùng bắt đầu verify trước khi bất kỳ request nào ghi mismatch. Vì vậy **atomic update sau mismatch không bảo đảm giới hạn số tác vụ KDF đồng thời**.

Các lựa chọn bổ sung:

- **In-flight admission/reservation** nguyên tử với giới hạn đồng thời theo account/actor, có TTL/lease và cleanup khi worker chết.
- **Semaphore/concurrency limit toàn dịch vụ** cho Argon2id/scrypt.
- **Token bucket** hoặc tầng rate limiter trước khi gọi KDF.
- Timeout, giới hạn request body, connection pool và chính sách hàng đợi.

Lease phải có thời hạn, giải phóng có kiểm soát và không để một request bị crash khóa tài khoản mãi. Nếu không muốn độ phức tạp của reservation theo account, tối thiểu cần global/per-source admission đủ mạnh để bảo vệ KDF.

## 9. Backoff khi dùng Argon2id, bcrypt, scrypt, PBKDF2

Backoff không thay đổi thuật toán password hashing. Một verifier vẫn phải sử dụng đúng encoded hash, salt và tham số đã lưu:

| Thuật toán | Chi phí đặc trưng | Hệ quả cho rate limiting |
| --- | --- | --- |
| **Argon2id** | Bộ nhớ `m`, thời gian `t`, song song `p` | Cần giới hạn hashing concurrency và giám sát RAM |
| **scrypt** | `N, r, p`; memory-hard | Cần cân đối số phép verify đồng thời với ngân sách RAM/CPU |
| **bcrypt** | Cost tăng số vòng xử lý theo cấu trúc bcrypt | CPU worker vẫn có thể bị nghẽn dưới lưu lượng login lớn |
| **PBKDF2-HMAC** | PRF và số iterations | CPU-bound; vẫn cần admission/rate limit |
| **MD5/SHA-256 thuần** | Hash tổng quát rất nhanh | **Không phù hợp lưu mật khẩu**, kể cả nếu endpoint có backoff |

Hash phải được tạo bằng **salt ngẫu nhiên riêng cho mỗi lần tạo**, lưu đủ thuật toán/chi phí để verify và thực hiện rehash khi chính sách đã thay đổi. Backoff **chỉ giới hạn số lần thử online**. Nếu đối thủ đánh cắp DB rồi chạy ứng viên ngoại tuyến, họ không gọi endpoint nên không chịu bất kỳ delay nào do server áp đặt.

### 9.1. Ngân sách RAM thực tế

Giả sử cấu hình Argon2id của ứng dụng dùng `memory_cost = 65536 KiB`, tương đương **64 MiB** bộ nhớ làm việc theo tham số. Nếu có 20 phép verify chạy đồng thời, riêng phần RAM theo tham số đã gần:

\[
20\times 64\ \text{MiB}=1280\ \text{MiB}\approx1.25\ \text{GiB}.
\]

Chưa kể runtime, thư viện, request buffer, số thread và các thành phần ứng dụng. Đây là **ví dụ tính toán**, không phải tham số production được khuyến nghị. Nên đo p50/p95/p99, peak RSS, CPU, hàng đợi và số phép đang chạy để tìm mức admission phù hợp.

### 9.2. Khi backoff chưa có tác dụng thì sao?

Những request đầu tiên trước ngưỡng `k` vẫn có thể kích hoạt KDF. Vì vậy cần **limiter theo nguồn, admission control và giới hạn kích thước request ngay từ đầu**, không chờ tới lần sai thứ ba mới bảo vệ tài nguyên.

### 9.3. Không giảm work factor để xử lý cao điểm

Giảm Argon2id `m/t`, scrypt `N` hoặc PBKDF2 iterations để “tăng tốc login” khi máy chủ quá tải có thể làm suy yếu các hash được **tạo mới** nếu cấu hình bị chia sẻ và làm quá trình vận hành khó kiểm toán. Nên xử lý bằng quản lý concurrency, năng lực hạ tầng, queue và chính sách retry thay vì hạ mức bảo vệ một cách tự động.

## 10. Tránh account enumeration và lockout do đối thủ

Backoff có thể trở thành một **kênh rò rỉ thông tin** khi chỉ áp dụng cho tài khoản tồn tại. Ví dụ, nếu một username được trả 429 sau một số thử sai, còn username không tồn tại luôn trả 401 nhanh, đối thủ có thể đoán tên tài khoản hợp lệ.

### 10.1. Mismatch và account không tồn tại là khác nhau ở nội bộ

`PASSWORD_MISMATCH` chỉ có thể được xác nhận khi verifier đã chạy với một bản ghi hợp lệ và báo không khớp. `ACCOUNT_NOT_FOUND` là kết quả lookup khác. Bên ngoài, hai trường hợp nên có **thông điệp thất bại chung** để không lộ danh tính.

Muốn giảm khác biệt về backoff, hệ thống có thể:

- Tính key limiter từ định danh người dùng nhập vào bằng quy tắc nhất quán, kể cả khi account chưa tồn tại.
- Kết hợp actor/source limiter để áp dụng hạn chế không phụ thuộc hoàn toàn vào account có thật.
- Đánh giá chênh lệch HTTP status, header, response time và cách reset trạng thái.
- Giới hạn số key được tạo từ username ngẫu nhiên/không tồn tại để chống tấn công bộ nhớ.

**Không cần biến account-not-found thành một bản ghi tài khoản giả có thể đăng nhập.** Có thể cân nhắc chạy KDF với hash giả được chuẩn bị trước nhằm giảm timing enumeration, nhưng phải giới hạn RAM và concurrency: phép verify giả có chi phí thật và có thể bị dùng làm DoS.

### 10.2. Tránh để đối thủ “giam” tài khoản vào backoff

Nếu mỗi mismatch kéo dài thêm thời hạn theo account và đối thủ cứ thử sai từ xa, tài khoản nạn nhân có thể **không bao giờ được phép đăng nhập**. Các phương án giảm rủi ro:

1. **Trần delay** và giới hạn tác động của lỗi do một actor không đáng tin cậy gây ra.
2. Kết hợp mức phạt **theo actor/account+source** thay vì chỉ một khóa account toàn cục.
3. Có luồng **step-up/MFA đã đăng ký** hoặc xác thực lại qua cơ chế mạnh cho người dùng hợp pháp khi phù hợp; đừng dễ dàng bỏ qua tất cả chống lạm dụng.
4. Theo dõi tỷ lệ từ chối người dùng hợp pháp, đặc biệt trên IP chia sẻ, thiết bị mới và mạng di động.
5. Chỉ tăng bộ đếm password mismatch sau phép verify hợp lệ; quản lý request bị chặn trước KDF bằng bộ đếm chống flood riêng.

Không có phương án hoàn toàn loại bỏ đánh đổi giữa ngăn brute force và bảo đảm khả dụng. Thiết kế cần kiểm thử tác động lên **nạn nhân chủ đích** thay vì chỉ benchmark tốc độ tấn công.

## 11. Phân loại lỗi khi áp dụng backoff

Một bài học vận hành quan trọng: **không cộng mọi lỗi đăng nhập vào cùng bộ đếm mật khẩu sai**.

| Kết quả nội bộ | Có tăng `password_mismatch_count`? | Hành động riêng |
| --- | --- | --- |
| Verify hash hợp lệ, mật khẩu sai | Thông thường **có** | Tính lại backoff, theo dõi brute force |
| Mật khẩu đúng và chính sách hoàn tất | Theo policy có thể giảm/xóa mức phạt | Kiểm tra MFA, account và session trước cấp quyền |
| Không có account | **Không phải mismatch thực** | Áp dụng policy actor/định danh nhằm chống enumeration |
| Hash malformed hoặc scheme không được hỗ trợ | **Không** | Fail closed, cảnh báo dữ liệu và migration |
| Database timeout/không kết nối | **Không** | Lỗi khả dụng, không quy trách nhiệm cho người dùng |
| Argon2id/scrypt hết RAM hoặc verifier lỗi | **Không** | KDF capacity incident, giới hạn concurrency |
| Request bị 429 trước verify | **Không** đối với mismatch counter | Ghi metric `RATE_LIMIT_DENIED` riêng |
| MFA không đạt | Không tự nhập với password mismatch | Theo dõi và hạn chế bước MFA riêng |
| Reset token đã dùng/hết hạn | Không phải mật khẩu sai | Bảo vệ luồng reset riêng, chống replay |

**Lưu ý:** Những request gây tải vẫn có thể được tính vào **limiter theo request** dù không có password mismatch. Mục đích là phân tách ý nghĩa: hạn chế lưu lượng là một chuyện, chứng minh người dùng gõ sai mật khẩu là chuyện khác.

### 11.1. Khi Redis/rate limiter không khả dụng

Nếu dịch vụ lưu trạng thái backoff bị lỗi, ứng dụng phải có **failure policy** được phê duyệt:

- Với luồng đăng nhập nhạy cảm, có thể **fail closed** hoặc áp dụng limiter dự phòng đủ hạn chế để không mở cửa brute force.
- Một **limiter local ngắn hạn** có thể giảm mức tấn công trong một số kiến trúc, nhưng không cung cấp tính nhất quán đa instance và không nên được mô tả là tương đương Redis.
- Không mặc định “Redis lỗi thì bỏ hết hạn chế” trong khi vẫn cho verify không giới hạn; như vậy một sự cố limiter biến thành thời điểm thuận lợi cho tấn công.
- Cần giảm tải có kiểm soát, cảnh báo, SLO và đường phục hồi để không khóa toàn bộ người dùng vì sự cố kéo dài.

Quyết định fail-open/fail-closed phải dựa trên mô hình đe dọa và khả năng phục vụ thực tế, không phải một nhánh `except: pass` viết tạm.

### 11.2. Khi DB hoặc KDF lỗi

Lỗi xác minh không được chuyển thành mismatch. Ví dụ sau minh họa **phân loại**, không phải endpoint có thể copy chạy production:

```text
result = verify_password_with_stored_scheme(...)

if result == MATCH:
    continue_account_policy_and_mfa()
elif result == MISMATCH:
    backoff_store.record_verified_mismatch(...)
    return generic_invalid_credentials()
elif result in {INVALID_HASH, DB_UNAVAILABLE, KDF_EXECUTION_ERROR}:
    emit_safe_operational_event(result)
    return temporarily_unavailable_fail_closed()
```

Chỉ khi verifier **hoàn tất đáng tin cậy** và trả mismatch mới có lý do tăng bộ đếm nhập sai mật khẩu. Thông điệp công khai vẫn cần ngăn username enumeration; mã lỗi hạ tầng không được chứa hash, định danh máy chủ, schema DB hoặc stack trace.

## 12. Backoff trong luồng đổi và đặt lại mật khẩu

Backoff không chỉ áp dụng cho `POST /login`.

### 12.1. Đổi mật khẩu khi đã đăng nhập

Endpoint đổi mật khẩu thường yêu cầu **current password** để reauthenticate. Đây là một điểm thử mật khẩu trực tuyến của chính tài khoản. Cần rate limit và backoff phù hợp cho **số lần current password mismatch**; đồng thời bảo vệ CSRF, session, MFA/step-up và giới hạn request.

Nếu current password verify gặp lỗi DB/KDF, **không** coi là người dùng nhập sai rồi tự khóa tài khoản. Khi người dùng quên mật khẩu hiện tại, phải có **luồng reset/recovery độc lập**, không bỏ qua xác minh chỉ vì họ đã có session.

### 12.2. Yêu cầu gửi email đặt lại mật khẩu

Endpoint “quên mật khẩu” không xác minh mật khẩu hiện tại, nên limiter nên tập trung vào **số yêu cầu khôi phục, nguồn truy cập, account/email target và nguy cơ spam**. Phản hồi cần tránh lộ account có tồn tại.

Không nên cho một người không xác thực khóa vô hạn quyền nhận email reset của người dùng khác chỉ bằng cách liên tục bấm “gửi lại”.

### 12.3. Kiểm tra reset token

Token reset phải khó đoán, có thời hạn, scope và **one-time use**. Rate limit/backoff theo actor giảm thử token trực tuyến, nhưng **không thay thế tính ngẫu nhiên của token và atomic consume**. Request có token sai/hết hạn là lỗi khôi phục, không phải `PASSWORD_MISMATCH`.

### 12.4. Kiểm tra mật khẩu đã lộ

Khi đăng ký, đổi hoặc reset, hệ thống có thể kiểm tra mật khẩu mới với danh sách breached password. Đường screening có thể dùng nguồn offline hoặc dịch vụ ngoài và cần rate limit/timeout phù hợp. Nếu dịch vụ screening lỗi, trạng thái là **UNKNOWN**, không được tự kết luận mật khẩu “không bị lộ”. Backoff của login và lỗi screening phải có metric/policy riêng, không gộp vào failed-password count.

## 13. Quan sát và đánh giá backoff trong production

Backoff hiệu quả phải giảm tấn công **mà không gây khổ cho người dùng hợp pháp**. Nên thiết kế số liệu từ đầu.

| Nhóm chỉ số | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Bảo vệ online guessing | Tỷ lệ request bị 429, số mismatch, tần suất theo actor | Có giảm thử nhanh và phát hiện abuse không? |
| Hiệu năng | Số KDF đồng thời, p50/p95/p99 verify, RAM peak, OOM | Có bảo vệ Argon2id/scrypt khỏi overload không? |
| Fairness/UX | Tỷ lệ người dùng bị chờ, thời gian chờ thực tế, hoàn tất login sau chờ | Có quá nhiều false positives không? |
| Enumeration | Khác biệt HTTP status/header/latency giữa account có/không có | Có tạo tín hiệu cho đối thủ không? |
| Rate limiter | Redis latency/errors, số keys, memory/evictions, policy version | Trạng thái có nhất quán/khả dụng không? |
| Attack patterns | Số account bị thử từ một actor, phân bố mạng, bursts | Phát hiện spraying/botnet thay vì chỉ account brute force |
| Recovery | Số lần reset/step-up hợp lệ sau hạn chế | Người thật có đường phục hồi an toàn không? |

**Không** dùng email/username, IP đầy đủ có thể nhận dạng, mật khẩu, encoded hash hoặc token làm metric label có cardinality lớn. Nếu cần điều tra theo account, dùng log sự kiện giới hạn quyền và định danh nội bộ/pseudonymous theo chính sách riêng tư.

### 13.1. Sự kiện audit an toàn

```json
{
  "event": "authentication_backoff",
  "outcome": "ATTEMPT_DELAYED",
  "scope": "account_and_source",
  "policy_version": "example-v1",
  "wait_bucket": "8-15s",
  "correlation_id": "example-request-18"
}
```

Đây là **dữ liệu giả**, không bao gồm danh tính, password hay hash. Có thể dùng **bucket thời gian chờ** thay vì log chính xác deadline gắn với account vào nơi không cần thiết. Với hệ thống observability, cần cấu hình redaction cả request body, headers nhạy cảm, SQL parameters và URL reset.

### 13.2. Thử nghiệm chính sách thay vì đoán

Trước khi tăng delay, nên so sánh:

- Tốc độ thử thành công của traffic lạm dụng và tỷ lệ request bị ngăn.
- Người dùng hợp pháp gõ nhầm vài lần, mobile network thay đổi, IP chung tại doanh nghiệp/trường học.
- Độ trễ lúc nhiều request đầu tiên đồng thời chưa chạm backoff.
- Kết quả khi botnet luân phiên account/IP hoặc sử dụng danh sách credential có tỷ lệ đúng cao.
- Mức tăng các yêu cầu reset, support tickets, và khóa không đáng có.

Thử trên dữ liệu giả và môi trường được phép; không cần thực hiện tấn công vào tài khoản thật để đánh giá hiệu quả.

## 14. Những lỗi triển khai phổ biến

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng `sleep()` trong handler | Chiếm worker/thread, dễ bị DoS | Lưu deadline và từ chối/điều tiết không blocking |
| Chỉ lưu bộ đếm trong memory của một instance | Request qua instance khác bỏ qua hạn chế | Shared state/distributed limiter |
| Không giới hạn exponential delay | Khóa quá lâu, số mũ tràn hoặc chiếm tài nguyên | `D_max`, saturation và recovery policy |
| Chỉ limit theo IP | NAT ảnh hưởng người hợp pháp, botnet đổi IP | Kết hợp account, actor, hành vi, ngân sách toàn service |
| Chỉ limit theo account | Đối thủ có thể gây trì hoãn cho nạn nhân | Giới hạn trần, đánh giá actor/source, step-up phù hợp |
| Tăng mismatch count khi DB/KDF lỗi | Gây lockout sai và che lỗi backend | Phân loại mismatch vs operational failure |
| Tăng lỗi sau mọi 429 | Client gửi lại làm mức phạt leo thang dù không được verify | Tách flood/request counter khỏi verified mismatch |
| `INCR` và `SET deadline` không nguyên tử | Race làm mất lần sai hoặc rút ngắn deadline | Atomic update, transaction/Lua/CAS |
| Chỉ atomic update sau verify, không chặn concurrency | Nhiều KDF có thể chạy đồng thời trước khi ghi state | Admission reservation và KDF semaphore |
| Trả 429 chỉ cho account tồn tại | Tạo oracle liệt kê username | Nhất quán public response và mô hình key/actor |
| Dùng Redis key chứa email bản rõ | Rò định danh qua dashboard/backup | Opaque key, TTL, quyền truy cập tối thiểu |
| Trust header IP bất kỳ từ client | Đối thủ tự thay `X-Forwarded-For` để né limiter | Chỉ tin header do proxy tin cậy tạo; cấu hình mạng rõ |
| Redis lỗi thì cho verify vô hạn | Sự cố limiter làm mất kiểm soát lạm dụng | Failure policy, fallback có giới hạn, alert |
| Coi backoff thay cho KDF mạnh | Hash DB lộ vẫn có thể bị crack ngoại tuyến | Argon2id/scrypt/bcrypt/PBKDF2, salt, cost, rehash |
| Retry client tự động và liên tục | Tạo request storm, tăng tải và lockout | Hướng dẫn retry có giới hạn, UX phù hợp |

## 15. Kiểm thử backoff có tính đến đồng thời

Một bộ test tốt phải kiểm tra **hành vi của policy và tính nhất quán state**, không chỉ phép tính `2^n`.

### 15.1. Bảng kịch bản

| Kịch bản | Kỳ vọng |
| --- | --- |
| Hai lần mismatch đầu theo ví dụ `k=3` | Delay = 0 |
| Mismatch lần 3/4/5 | Delay lần lượt 2/4/8 giây theo policy minh họa |
| Mismatch số lượng rất lớn | Delay không vượt 60 giây; số học không overflow |
| Request tới trong khi `next_allowed_at` còn hiệu lực | Không chạy verifier/KDF; trả giới hạn an toàn |
| Request bị 429 lặp lại | Không tăng `verified_mismatch_count` chỉ vì 429 |
| KDF trả `MATCH` | Không tăng mismatch; đi qua account/MFA policy |
| Hash malformed, DB timeout hoặc KDF OOM | Fail closed; metric lỗi hệ thống, không tăng mismatch |
| Hai mismatch đồng thời | Atomic state không mất lần tăng, deadline không bị ghi lùi |
| Nhiều request đồng thời chưa chạm ngưỡng | Admission limit ngăn tất cả chạy KDF không giới hạn |
| Request qua hai instance | Shared state tạo cùng giới hạn thay vì reset ở từng instance |
| Counter hết TTL/decay theo policy | Có thể phục hồi hợp lệ, không bị kẹt vô hạn |
| Người dùng hợp pháp trên IP chung | Không bị khóa cứng hàng loạt do traffic người khác |
| Đối thủ liên tục nhập sai account nạn nhân | Có trần và đường phục hồi, không mở khóa tùy tiện |
| Account không tồn tại vs account tồn tại | Không có khác biệt thông tin công khai dễ khai thác |
| Redis bị ngắt kết nối | Failure policy được áp dụng; không verify vô hạn ngoài ý muốn |
| Client gửi `X-Forwarded-For` giả | Không thể điều khiển trusted source identity |
| Đổi current password hoặc thử reset token | Limiter đúng loại, không nhập lẫn counter |

### 15.2. Unit test cho hàm delay

```python
def test_backoff_calculation() -> None:
    p = BackoffPolicy(
        start_after_failures=3,
        initial_seconds=2,
        maximum_seconds=60,
    )

    assert backoff_seconds(0, p) == 0
    assert backoff_seconds(2, p) == 0
    assert backoff_seconds(3, p) == 2
    assert backoff_seconds(4, p) == 4
    assert backoff_seconds(8, p) == 60
    assert backoff_seconds(1_000_000, p) == 60
```

### 15.3. Fault-injection cho state store

```text
GIVEN account A có mismatch_count = 4
AND hai request mật khẩu sai hoàn tất verify gần đồng thời
WHEN cả hai ghi nhận mismatch qua shared store
THEN mismatch_count cuối = 6
AND deadline phản ánh policy cho mức lỗi cuối
AND không request nào được ghi đè deadline dài bằng deadline ngắn

GIVEN Redis timeout khi kiểm tra gate
WHEN request đăng nhập đến
THEN hệ thống áp dụng failure policy đã phê duyệt
AND không mặc định cho KDF chạy vô hạn
AND không tiết lộ chi tiết Redis qua response
```

Nên dùng **fake clock** và test double cho state store, không gọi `sleep` nhiều giây để chờ thực trong unit test. Integration test dùng Redis/DB thử nghiệm để kiểm tra atomicity và TTL, load test đánh giá KDF memory/concurrency với dữ liệu giả.

## 16. Bài tập tình huống

### Tình huống A: delay không giới hạn

Hệ thống áp dụng `D(n) = 1 × 2^n` giây, không có trần. Đối thủ có thể tiếp tục gửi mật khẩu sai cho email của nạn nhân để tăng `n`.

**Phân tích:** Delay có thể trở thành rất lớn và tạo DoS cho nạn nhân. Cần trần thời gian, decay/recovery và chính sách hạn chế theo actor để giảm việc một bên không xác thực kéo dài tình trạng khóa.

### Tình huống B: backoff bằng `sleep`

Một endpoint login gọi `time.sleep(30)` khi account vượt ngưỡng, sau đó mới trả lỗi. Hàng nghìn request tương tự cùng tới.

**Phân tích:** Các worker bị giữ khi ngủ, có thể cạn thread/connection. Thay bằng `next_allowed_at` trong state store và trả phản hồi giới hạn ngay; chỉ thực hiện KDF khi được phép.

### Tình huống C: người dùng chung IP

Một cơ quan có hàng trăm nhân viên đi qua cùng public IP. Một máy bị nhiễm mã độc gửi nhiều login lỗi khiến mọi người bị chặn theo IP.

**Phân tích:** IP-only limit có false positive lớn. Kết hợp account/source/session và hành vi, xem mức hạn chế theo actor và ngưỡng phù hợp; không bỏ giới hạn hoàn toàn vì IP có thể là tín hiệu hữu ích.

### Tình huống D: Redis lỗi và fallback

Rate limiter bị mất kết nối, backend chạy nhánh `except: pass` và tiếp tục verify Argon2id cho mọi request không giới hạn.

**Phân tích:** Một sự cố Redis làm mất lớp chống brute force và có thể khiến KDF OOM. Cần failure policy có giới hạn, admission control còn hoạt động, cảnh báo và phương án khôi phục.

### Tình huống E: IP giả qua header

Ứng dụng dùng thẳng `X-Forwarded-For` do client cung cấp làm key limiter. Bot thay giá trị này ở mỗi request.

**Phân tích:** Rate limiting có thể bị bypass vì nguồn truy cập không đáng tin cậy. Chỉ tin danh tính nguồn do **reverse proxy được quản lý** gắn theo cấu hình; không dùng một header bất kỳ từ Internet làm sự thật.

### Tình huống F: rate limit chặn online, database bị lộ

Một nhóm cho rằng đã có exponential backoff nên có thể lưu mật khẩu bằng SHA-256 thuần để login nhanh hơn.

**Phân tích:** Sai. Backoff chỉ tác động request online; đối thủ có DB sẽ thử ngoại tuyến không chịu limiter. Phải dùng password hashing chuyên dụng với salt/work factor, đồng thời giữ bảo vệ online.

### Tình huống G: 429 tiết lộ account

Email có thật nhận 429 sau một số lần thử sai, còn email không tồn tại luôn nhận 401 với độ trễ thấp; nội dung thông báo của cả hai đều chung.

**Phân tích:** Mã HTTP và thời gian phản hồi vẫn có thể trở thành oracle liệt kê account. Cần đánh giá toàn bộ hành vi, key policy cho định danh chưa tồn tại, limiter theo nguồn và giới hạn state cardinality.

## 17. Checklist triển khai Backoff

- [ ] Xác định mục tiêu chống brute force, spraying, credential stuffing và bảo vệ KDF; không coi backoff là giải pháp offline cracking.
- [ ] Chọn policy backoff có **ngưỡng, thời gian đầu, hệ số tăng, trần delay và cơ chế phục hồi** rõ ràng.
- [ ] Bộ đếm mismatch chỉ tăng sau **phép xác minh mật khẩu không khớp thành công**; tách lỗi DB/KDF/hash invalid và request bị 429.
- [ ] Không giữ worker bằng `sleep`; lưu deadline và trả response giới hạn không blocking.
- [ ] Dùng nhiều tín hiệu account/actor/source và giới hạn KDF concurrency; không chỉ giới hạn theo IP hoặc account.
- [ ] State backoff nhất quán giữa nhiều instance, cập nhật count/deadline nguyên tử và có TTL/retention phù hợp.
- [ ] Kiểm soát in-flight requests trước khi chạy Argon2id/scrypt để tránh race lúc chưa cập nhật mismatch count.
- [ ] Bảo vệ khỏi account enumeration qua status, header, timing và sự khác biệt giữa account có/không có.
- [ ] Có trần/step-up/recovery để đối thủ không dễ khóa tài khoản nạn nhân vô thời hạn.
- [ ] Chỉ tin IP/header từ proxy đáng tin, không để client tự quyết định key limiter.
- [ ] Có failure policy khi Redis/DB/rate limiter lỗi; không âm thầm bỏ toàn bộ hạn chế.
- [ ] Mọi hash được lưu bằng Argon2id/scrypt/bcrypt/PBKDF2 với salt mới và cost thích hợp; không fallback hash nhanh khi quá tải.
- [ ] Có limiter riêng cho đổi current password, gửi reset email và kiểm tra reset token; không gộp sai counter.
- [ ] Ghi metric/audit an toàn, không log mật khẩu, encoded hash, token, pepper hoặc định danh không cần thiết.
- [ ] Kiểm thử công thức, saturation, TTL, clock, race, multi-instance, outage, NAT, spraying, account enumeration và false-positive UX.

**Kết luận:** Backoff là cơ chế **làm chậm việc thử mật khẩu trực tuyến một cách có điều kiện**, không phải cách băm hay mã hóa mật khẩu. Một thiết kế hiệu quả phải có **trần delay, trạng thái nguyên tử, nhiều tín hiệu hạn chế, không blocking, kiểm soát tài nguyên KDF và đường phục hồi cho người dùng thật**. Khi kết hợp với **Argon2id/scrypt/bcrypt/PBKDF2**, salt riêng, work factor, MFA và chính sách nâng cấp hash, backoff giúp bảo vệ **luồng đăng nhập** mà không tạo thêm lỗ hổng khóa tài khoản hoặc lộ thông tin tài khoản.
