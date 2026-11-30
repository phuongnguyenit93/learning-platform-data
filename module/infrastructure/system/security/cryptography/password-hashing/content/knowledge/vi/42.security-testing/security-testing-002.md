# Test timing: phát hiện rò rỉ thời gian trong password verification

Một API đăng nhập trả lời rất nhanh khi username không tồn tại, nhưng mất vài trăm mili giây khi username có thật và password sai. Người ngoài có thể gửi nhiều request, đo thời gian phản hồi và suy ra tài khoản nào đang được đăng ký. Dù response body luôn ghi “Thông tin đăng nhập không hợp lệ”, khác biệt thời gian vẫn có thể tiết lộ thông tin.

**Timing side-channel** là kênh rò rỉ thông tin qua thời gian thực hiện một thao tác. Với password hashing, thời gian có thể phụ thuộc vào nhánh xử lý, thuật toán, work factor, trạng thái account, database/cache, pepper/KMS, MFA hoặc việc rehash. **Test timing** là hoạt động đo, so sánh và phân tích những khác biệt này để tìm đường xử lý có thể tiết lộ bí mật hoặc trạng thái xác thực.

Module **Security Cryptography Password Hashing** hướng dẫn lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2; thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài **“Test timing”** thuộc chương **Kiểm thử bảo mật**, tập trung vào cách kiểm tra timing side-channel trong password verification và các endpoint liên quan.

Nguyên tắc trung tâm: **không để thời gian phản hồi tiết lộ account tồn tại, trạng thái nhạy cảm hoặc nhánh xác minh không được phép biết**. Dùng API verify được thiết kế đúng, thực hiện công việc tương đương cho các nhánh cần che giấu, kiểm tra phân bố thời gian bằng phương pháp thống kê và giữ nguyên các biện pháp rate limiting để bài test không trở thành nguồn gây quá tải.

## 1. Timing side-channel là gì?

Trong một hệ thống, hai request có thể trả cùng status code và cùng thông điệp nhưng mất thời gian khác nhau:

| Request | Luồng xử lý | Thời gian minh họa |
| --- | --- | ---: |
| Username không tồn tại | Lookup không có row, trả lỗi ngay | 4 ms |
| Username tồn tại, password sai | Lookup row, chạy Argon2id rồi trả lỗi | 180 ms |

Nếu khác biệt này ổn định, attacker có thể thử nhiều username và phân loại account dựa trên thời gian. Các con số trên chỉ minh họa; timing thực tế chịu ảnh hưởng của network, CPU, database, cache và tải đồng thời.

Timing side-channel không chỉ xuất hiện ở password verification. Nó có thể xuất hiện trong:

- Login: account tồn tại/không tồn tại, password đúng/sai, account locked/disabled.
- Password reset: email đã đăng ký hay chưa.
- MFA: mã hợp lệ, sai hoặc factor chưa được đăng ký.
- API key lookup: key ID tồn tại, key bị revoke hoặc không hợp lệ.
- Pepper lookup: key version có sẵn hay KMS đang lỗi.
- Rehash: verifier legacy cần tạo hash mới hay đã đạt policy.
- Recovery: token tồn tại, hết hạn, đã dùng hoặc thuộc account khác.

**Không phải mọi khác biệt thời gian đều là lỗ hổng.** Cần xác định attacker quan sát được gì, giá trị nào cần bảo vệ, khác biệt có lặp lại được không và liệu có thể khai thác từ xa trong điều kiện thực tế.

## 2. Threat model cho timing test

Trước khi đo, xác định:

1. **Attacker** có thể gửi request từ Internet, mạng nội bộ hay chỉ từ một service đã xác thực?
2. **Quan sát được** status, response body, headers, connection behavior, latency hoặc số lần retry nào?
3. **Thông tin cần bảo vệ** là account existence, password match, account state, MFA enrollment, algorithm/cost hay key version?
4. **Số lần đo** attacker có thể thực hiện trước rate limit hoặc account protection?
5. **Noise** từ CDN, proxy, mobile network, autoscaling, DB cache và CPU scheduling lớn đến mức nào?
6. **Tác động** nếu thông tin bị lộ: account enumeration, targeted phishing, credential stuffing, phân loại tài khoản đặc quyền hoặc suy luận trạng thái bảo mật?

Một timing test tốt không chỉ ghi “request A chậm hơn request B”. Nó nêu rõ **hai nhóm request khác nhau ở đúng yếu tố nào**, các yếu tố khác được kiểm soát ra sao và kết quả có ý nghĩa bảo mật gì.

### Ví dụ threat model

| Thuộc tính | Ví dụ |
| --- | --- |
| Asset | Danh sách tài khoản hợp lệ |
| Entry point | Public POST /login |
| Attacker capability | Gửi username tùy chọn và password sai, đo response latency |
| Observable | Status, body, header và thời gian đến response |
| Security objective | Không phân biệt account tồn tại qua response thất bại |
| Primary risk | Account enumeration hỗ trợ phishing/credential stuffing |
| Control | Generic response, dummy KDF, rate limit và monitoring |
| Test | So sánh timing của account thử nghiệm có thật với username không tồn tại |

## 3. Những nhánh xử lý có thể làm lộ thông tin

Một flow đăng nhập có thể rẽ nhánh ở nhiều nơi:

```mermaid
flowchart TD
    A[Login request] --> B[Validate request]
    B --> C[Lookup account]
    C --> D{Account exists?}
    D -->|No| E[Unknown account path]
    D -->|Yes| F[Read verifier and account state]
    F --> G{Disabled or locked?}
    G -->|Yes| H[Locked account path]
    G -->|No| I[Password KDF verify]
    I --> J{Password match?}
    J -->|No| K[Wrong password path]
    J -->|Yes| L[MFA / rehash / session]
    E --> M[Generic failure response]
    H --> M
    K --> M
    L --> N[Authenticated or MFA challenge]
```

Những đường thất bại được trả cùng một thông điệp vẫn có thể khác thời gian:

- Account không tồn tại: không chạy KDF.
- Account tồn tại: chạy KDF theo verifier lưu trong database.
- Account bị khóa: có thể return trước KDF.
- Account disabled: có thể gọi service khác hoặc bỏ qua MFA.
- Verifier malformed: parser fail trước KDF.
- Pepper không truy cập được: chờ KMS rồi trả lỗi.

**Mục tiêu không phải ép tất cả mọi request trong ứng dụng mất đúng cùng số mili giây.** Mục tiêu là giảm các khác biệt có thể tiết lộ dữ liệu nhạy cảm ở những ranh giới mà attacker có thể quan sát.

## 4. Account enumeration qua thời gian phản hồi

Một lỗi phổ biến là chỉ làm response body giống nhau:

```text
Unknown account:
  lookup -> no row -> return 401

Known account + wrong password:
  lookup -> read verifier -> Argon2id verify -> return 401
```

Response đều là 401, nhưng đường thứ hai thực hiện một phép KDF tốn tài nguyên. Nếu timing distributions tách biệt rõ, attacker có thể phân loại account.

### Những nhóm cần so sánh

| Nhóm A | Nhóm B | Câu hỏi bảo mật |
| --- | --- | --- |
| Account tồn tại + password sai | Account không tồn tại | Có thể enumerate username không? |
| Account disabled | Account không tồn tại | Có thể suy ra account đã từng tồn tại không? |
| Account locked | Account tồn tại + password sai | Có thể suy ra trạng thái lock không? |
| Account có MFA | Account không có MFA, cùng password sai | Có thể suy ra MFA enrollment không? |
| Reset email đã đăng ký | Reset email chưa đăng ký | Có thể enumerate email không? |
| Token reset hợp lệ | Token sai/hết hạn | Có thể suy ra token state không? |

Chỉ test các nhóm phù hợp với threat model và response contract. Ví dụ password đúng thường dẫn tới MFA challenge hoặc session creation, nên thời gian khác với password sai có thể là hành vi nghiệp vụ dự kiến. Không nên ép hai kết quả khác nhau về quyền truy cập thành cùng response chỉ để đạt con số timing bằng nhau.

## 5. KDF timing và constant-time comparison

Password KDF được thiết kế để làm cho mỗi lần thử password có chi phí đáng kể. Trong điều kiện cùng thuật toán và cùng tham số, thời gian verify password đúng và sai thường gần nhau vì cả hai đều phải tính KDF. Tuy nhiên:

- Implementation có thể xử lý parsing/format trước khi chạy KDF.
- Một số API có thể ném exception cho mismatch, nhưng không nên giả định mọi exception path có cùng timing.
- Hash khác algorithm hoặc cost sẽ có thời gian khác nhau.
- Password input dài/ngắn có thể ảnh hưởng một phần chi phí.
- Thành công có thể kích hoạt rehash, MFA, session hoặc audit.
- Native library, CPU throttling và memory pressure tạo biến thiên.

### Dùng API verify của thư viện

Ưu tiên API verify của thư viện password hashing được duy trì và đã được đánh giá. API này thường đảm nhận việc parse format, chạy KDF với salt/cost đã lưu và so sánh kết quả theo cách phù hợp.

Không tự viết:

```python
# Không an toàn: tự tạo digest rồi so sánh bằng toán tử chuỗi.
if computed_hash == stored_hash:
    allow_login()
```

Thay vào đó, dùng hàm verify chuyên dụng:

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import secrets

hasher = PasswordHasher()

def password_matches(candidate: str, stored_verifier: str) -> bool:
    try:
        return hasher.verify(stored_verifier, candidate)
    except VerifyMismatchError:
        return False
```

Đây chỉ là ví dụ tối giản. Production vẫn cần validate format/cost allowlist, giới hạn input bytes, KDF admission control và xử lý lỗi unavailable riêng. Không biến mọi exception thành mismatch.

### Constant-time comparison

Nếu ứng dụng tự so sánh hai MAC hoặc digest có độ dài cố định, dùng hàm constant-time compare của thư viện chuẩn thay cho so sánh byte/string thông thường:

```python
import hmac

def compare_fixed_length_mac(expected: bytes, supplied: bytes) -> bool:
    if len(expected) != len(supplied):
        return False
    return hmac.compare_digest(expected, supplied)
```

compare_digest giúp giảm rò rỉ theo vị trí byte khác nhau khi so sánh dữ liệu phù hợp. Nó **không biến toàn bộ endpoint thành constant-time**, không che thời gian database lookup/KDF/MFA và không thay thế password KDF verify API.

Không dùng phép so sánh chuỗi thông thường để tự so digest, không dùng timing test như bằng chứng duy nhất rằng một thư viện có constant-time implementation. Hãy dựa vào API và tài liệu của implementation đã được chọn.

## 6. Dummy KDF cho account không tồn tại

Một biện pháp thường dùng để giảm account enumeration:

1. Nếu account tồn tại, đọc verifier và chạy password KDF verify bình thường.
2. Nếu account không tồn tại, chạy một phép verify với **dummy verifier** được tạo sẵn bằng profile KDF hiện hành.
3. Trả cùng response thất bại tổng quát cho cả hai nhánh.

Dummy verifier là hash của một secret ngẫu nhiên dùng riêng cho mục đích này. Ứng dụng không cần biết secret đó khi verify; candidate do attacker gửi sẽ hầu như luôn mismatch. Dummy verifier không phải password của một account thật và không được dùng để cấp session.

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

hasher = PasswordHasher(
    memory_cost=65536,  # KiB: ví dụ, phải benchmark
    time_cost=3,
    parallelism=1,
)

# Sinh bằng secret ngẫu nhiên trong bước provisioning/startup an toàn.
# Không dùng chuỗi dễ đoán hoặc password mặc định.
DUMMY_SECRET = secrets.token_urlsafe(32)
DUMMY_VERIFIER = hasher.hash(DUMMY_SECRET)


def run_dummy_verification(candidate: str) -> None:
    try:
        hasher.verify(DUMMY_VERIFIER, candidate)
    except VerifyMismatchError:
        pass
```

Đây là minh họa cơ chế, không phải triển khai production hoàn chỉnh. Trong hệ thống thật, dummy verifier nên được tạo bằng CSPRNG và quản lý vòng đời rõ ràng; không ghi secret dùng để tạo nó vào log/config công khai. Ứng dụng phải bỏ kết quả match của dummy path và **không bao giờ** coi dummy match là xác thực thành công.

### Dummy KDF không bảo đảm timing giống hệt

Nó chỉ giúp loại bỏ khác biệt lớn kiểu “không account thì không chạy KDF”. Vẫn có thể còn khác biệt do:

- Database hit/miss, index/cache và connection pool.
- Verifier legacy dùng bcrypt, PBKDF2 hoặc scrypt với cost khác.
- Account locked/disabled có thể rẽ nhánh sớm.
- Pepper/KMS key lookup và cache.
- Rehash, MFA, risk engine và session store.
- Request validation, rate limiting và network scheduling.

Không tuyên bố dummy KDF làm endpoint constant-time tuyệt đối. Cần đo distributions end-to-end và đánh giá khả năng phân biệt trong threat model.

### Account locked/disabled

Nếu policy yêu cầu không tiết lộ account đang bị khóa hoặc disabled, không nên return ngay một response khác biệt trước khi chạy KDF trong khi password sai của account bình thường phải chạy KDF. Có thể dùng dummy verifier cho nhánh bị khóa/disabled rồi trả cùng response thất bại tổng quát. Cần kiểm soát KDF concurrency và rate limit vì attacker có thể cố tình nhắm vào các account này để tiêu tốn tài nguyên.

Nếu có yêu cầu nghiệp vụ phải thông báo rõ cho người dùng sau khi họ đã chứng minh quyền sở hữu account, hãy thực hiện ở một bước đã xác thực (ví dụ sau password và MFA đúng), không tiết lộ trạng thái qua lần thử password sai.

### Chi phí và DoS

Dummy KDF tiêu tốn CPU/RAM giống KDF thật. Attacker có thể gửi nhiều username ngẫu nhiên để buộc server chạy dummy KDF hàng loạt. Vì vậy phải:

- Rate limit theo nguồn và global capacity.
- Giới hạn concurrency KDF.
- Validate kích thước input trước KDF.
- Dùng bounded queue hoặc reject sớm.
- Theo dõi tỷ lệ unknown-account requests và dummy KDF utilization.
- Không giảm cost dummy xuống thấp hơn đáng kể chỉ để tiết kiệm tài nguyên.

Nếu hệ thống đang quá tải, từ chối có kiểm soát bằng 429/503 theo policy; không bỏ dummy KDF rồi âm thầm mở lại timing leak mà không đánh giá.

## 7. Heterogeneous hashes: legacy algorithm có thể làm lộ trạng thái

Trong quá trình migration, database có thể chứa:

| Account cohort | Verifier | Thời gian tương đối |
| --- | --- | --- |
| Account mới | Argon2id profile hiện hành | Memory-hard, theo profile mới |
| Account legacy | bcrypt cost cũ | CPU cost theo bcrypt |
| Account legacy khác | PBKDF2 iterations cũ | CPU cost theo số vòng |
| Account migrated | scrypt profile mới | Memory-hard, theo N/r/p |

Nếu timing của các nhóm khác nhau đáng kể, attacker có thể suy ra **cohort thuật toán hoặc trạng thái migration**, ngay cả khi không biết password. Đôi khi thông tin này không nhạy cảm; đôi khi nó tiết lộ account cũ, tài khoản đặc quyền hoặc mức bảo vệ khác nhau.

### Giảm khác biệt giữa các cohort

- Đặt kế hoạch migration có thời hạn, dùng rehash-on-login sau password verify đúng.
- Không để verifier legacy yếu bị hỗ trợ vô thời hạn.
- Với account không tồn tại, dùng dummy verifier theo policy đã chọn.
- Kiểm thử timing của từng cohort với cùng endpoint/network.
- Cân nhắc response normalization hoặc minimum-work strategy nếu threat model yêu cầu và capacity cho phép.
- Không tạo dummy KDF cho mỗi cohort một cách mù quáng; tổng chi phí có thể làm tăng DoS.

### Không thể chỉ chọn hash chậm nhất cho mọi nhánh

Chạy một KDF rất đắt cho account không tồn tại có thể làm nhánh unknown chậm hơn mọi account thật, tạo một tín hiệu khác và mở rộng DoS. Nếu có nhiều cost profile, phải thiết kế theo dữ liệu thực, đo distributions và tính ngân sách toàn hệ thống.

Một hướng dài hạn là giảm số profile được hỗ trợ, chuyển dần về một baseline hiện hành và đặt deadline cho legacy. Khi còn nhiều profile, phải chấp nhận rằng timing equalization có giới hạn và dùng thêm các kiểm soát khác.

## 8. Response normalization và minimum response time

Ngoài công việc KDF tương đương, có thể chuẩn hóa một số khía cạnh của response:

- Status code và error code chung cho password mismatch/unknown account.
- Body không cho biết username có tồn tại hay account bị khóa.
- Header và redirect nhất quán.
- Không hiển thị thông tin chi tiết từ database, KMS hoặc verifier parser.
- Reset request luôn trả thông điệp chung dù email có đăng ký hay không.

### Có nên sleep để mọi response mất cùng thời gian?

Một số hệ thống đặt thời gian phản hồi tối thiểu, ví dụ chờ tới mốc đã chọn rồi mới trả response. Cách này có hạn chế:

- Attacker có thể gửi nhiều request và làm thread/connection bị giữ lâu.
- Network jitter và queueing vẫn làm phân bố khác nhau.
- Nếu thời gian KDF vượt mốc, request vẫn chậm hơn.
- Mốc cố định có thể bị suy ra và đo tương đối.
- sleep không thay thế việc chạy đúng KDF hoặc response normalization.

**Không dùng sleep làm control chính.** Ưu tiên cùng cấu trúc response, công việc tương đương ở nhánh cần che giấu, rate limit và test timing. Nếu áp dụng minimum response time, phải benchmark, giới hạn số request đang chờ và đánh giá nguy cơ DoS.

## 9. Password length và timing

KDF nhận password bytes làm input. Độ dài input có thể ảnh hưởng thời gian ở một mức nhất định, đặc biệt với password rất dài hoặc các bước tiền xử lý.

Một chính sách input an toàn cần:

- Giới hạn số byte tối đa trước KDF để bảo vệ tài nguyên.
- Không cắt password để ép vào giới hạn.
- Không tự trim hoặc thay đổi Unicode normalization.
- Giữ cùng input semantics giữa đăng ký, login, change và reset.
- Kiểm thử boundary values và Unicode.
- Xem xét giới hạn bcrypt 72 byte của nhiều implementation legacy; đó là input behavior, không phải độ dài verifier.

Nếu request vượt input cap, endpoint có thể từ chối sớm. Cần bảo đảm thông báo không tiết lộ account existence và test hành vi nhất quán giữa known/unknown account. Không cố chạy KDF với chuỗi hàng trăm megabyte chỉ để làm timing bằng nhau.

## 10. Những loại timing test cần thực hiện

Không có một bài test duy nhất bao quát tất cả. Có thể chia:

| Loại test | Đo gì? | Mục tiêu |
| --- | --- | --- |
| **Unit/microbenchmark** | Thời gian API verify, compare hoặc parser | Phát hiện nhánh code bất thường trong môi trường kiểm soát |
| **Integration timing** | Database lookup, KMS và KDF cùng service | Tìm chênh lệch giữa các cohort/nhánh |
| **Black-box endpoint timing** | Latency từ client đến response | Đánh giá khả năng attacker quan sát từ xa |
| **Load/concurrency timing** | Latency dưới tải và khi hết KDF slot | Kiểm tra admission control, queue và retry |
| **Regression timing** | So sánh trước/sau release hoặc policy change | Phát hiện thay đổi timing không mong muốn |
| **Cross-region/network timing** | Khác biệt qua CDN, proxy hoặc region | Xem kết quả có tồn tại trong môi trường triển khai |

### Unit test không thay black-box test

Một unit test có thể cho thấy API verify đúng/sai có thời gian tương tự trên máy phát triển, nhưng không thấy database cache hit/miss hoặc response khác nhau ở API gateway. Ngược lại, black-box test có thể bị network noise che mất một nhánh code timing-sensitive.

Nên dùng nhiều tầng: unit/integration để tìm nguyên nhân, black-box để đánh giá khả năng quan sát thực tế và load test để đánh giá tác động khi có nhiều request.

## 11. Thiết kế phép đo có thể lặp lại

Một phép đo timing nên có protocol rõ:

1. Dùng môi trường staging cô lập, cấu hình gần production.
2. Tạo account thử nghiệm và password synthetic; không dùng credential thật.
3. Xác định hai nhóm chỉ khác yếu tố đang kiểm tra.
4. Giữ cùng client, region, TLS path, connection reuse và payload size nếu phù hợp.
5. Warm up ứng dụng, runtime, DB connection pool và cache.
6. Randomize thứ tự request để tránh nhóm A luôn chạy trước nhóm B.
7. Thu thập đủ mẫu qua nhiều batch; không kết luận từ một hoặc vài request.
8. Ghi latency bằng monotonic high-resolution clock.
9. Phân tích median, p90/p95, spread và effect size; xem cả histogram/distribution.
10. Lặp lại vào thời điểm và tải khác nhau; lưu phiên bản code/config.

### Các yếu tố cần kiểm soát

| Yếu tố | Vì sao ảnh hưởng? | Cách kiểm soát |
| --- | --- | --- |
| CPU frequency/throttling | KDF CPU-bound có thể chậm hơn | Dùng node/pod ổn định, ghi CPU quota |
| RAM pressure | Argon2id/scrypt có thể chịu ảnh hưởng allocator/swap | Theo dõi RSS, memory pressure, swap |
| Database cache | Known/unknown lookup có thể khác | Warm-up và test cache-cold/cache-warm riêng |
| Connection pool | Request đầu tiên có thể chờ connection | Dùng cùng client và pool ổn định |
| TLS handshake | Tạo connection mới làm tăng latency | Reuse connection hoặc test handshake riêng |
| CDN/proxy | Có thể cache/rate limit hoặc thêm queue | Dùng cùng route và ghi nhận headers |
| GC/runtime | Pause tạo outlier | Thu nhiều batch, không bỏ outlier tùy tiện |
| Background jobs | Cạnh tranh CPU/RAM/DB | Ghi tải nền và lặp lại nhiều lần |
| Rate limiter | Có thể làm nhóm request bị delay khác nhau | Dùng test quota được phê duyệt, không tắt control production |
| Autoscaling | Cold start và pod placement khác nhau | Ghi pod/region version, warm-up trước |

## 12. Thống kê timing: median, percentile và phân bố

Latency là biến ngẫu nhiên. Một lần đo không thể chứng minh hai nhánh bằng thời gian. Cần xem toàn bộ phân bố:

- **Median (p50):** trung tâm của mẫu, ít nhạy với outlier hơn mean.
- **p90/p95/p99:** phần đuôi; hữu ích khi hệ thống có queueing hoặc tải biến thiên.
- **Spread/IQR:** độ phân tán của dữ liệu.
- **Effect size:** độ lớn khác biệt giữa hai nhóm so với biến thiên.
- **Confidence interval:** mức bất định của ước lượng.

Không chỉ so sánh mean. Một nhóm có thể có median gần nhau nhưng p95 khác đáng kể do cache miss hoặc queue.

### Cẩn trọng với p-value

Kiểm định thống kê có thể phát hiện khác biệt nhỏ khi số mẫu lớn, nhưng **khác biệt có ý nghĩa thống kê chưa chắc có ý nghĩa khai thác bảo mật**. Ngược lại, không tìm thấy ý nghĩa thống kê không chứng minh timing bằng nhau; có thể mẫu quá ít hoặc noise quá lớn.

Khi cần, dùng Mann–Whitney U, permutation test hoặc bootstrap confidence interval để đánh giá phân bố. Xác định trước số mẫu, effect size cần phát hiện và tiêu chí dừng. Tránh chạy kiểm định lặp lại rồi chỉ chọn kết quả có lợi.

### Không đặt ngưỡng mili giây tùy tiện

Không có quy tắc phổ quát kiểu “chênh dưới 5 ms là an toàn”. Một attacker có thể lấy nhiều mẫu, giảm noise hoặc đo trong cùng datacenter. Đánh giá phải dựa trên threat model, khả năng lặp lại, số request khả dụng và độ lớn effect.

## 13. Python: đo latency endpoint theo thứ tự ngẫu nhiên

Ví dụ dùng thư viện HTTP client để so sánh **account thử nghiệm tồn tại + password sai** với **username thử nghiệm không tồn tại**. Chỉ chạy trên staging hoặc môi trường được phép; cấu hình rate limit test riêng nhưng vẫn giữ giới hạn an toàn. Không dùng tài khoản hoặc mật khẩu production.

```python
import random
import statistics
import time

import requests


BASE_URL = "https://staging.example.test"
LOGIN_PATH = "/api/login"
KNOWN_TEST_USER = "timing-known-user@example.test"
UNKNOWN_TEST_USER = "timing-never-registered@example.test"
SYNTHETIC_WRONG_PASSWORD = "synthetic-wrong-password-for-timing-test"
SAMPLES_PER_GROUP = 200
WARMUP_PER_GROUP = 10


def send_login(session, username):
    started = time.perf_counter_ns()
    response = session.post(
        BASE_URL + LOGIN_PATH,
        json={
            "username": username,
            "password": SYNTHETIC_WRONG_PASSWORD,
        },
        timeout=10,
    )
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000

    # Chỉ giữ response metadata tổng quát; không lưu body/header thô.
    try:
        public_code = response.json().get("code")
    except (ValueError, AttributeError):
        public_code = None

    return elapsed_ms, (response.status_code, public_code)


def percentile(values, percent):
    ordered = sorted(values)
    index = round((len(ordered) - 1) * percent / 100)
    return ordered[index]


def summarize(values):
    return {
        "n": len(values),
        "p50_ms": round(statistics.median(values), 3),
        "p95_ms": round(percentile(values, 95), 3),
        "p99_ms": round(percentile(values, 99), 3),
    }


with requests.Session() as session:
    # Warm-up cả hai nhóm trước khi thu mẫu.
    for _ in range(WARMUP_PER_GROUP):
        send_login(session, KNOWN_TEST_USER)
        send_login(session, UNKNOWN_TEST_USER)

    samples = {"known_wrong": [], "unknown": []}
    public_results = {"known_wrong": set(), "unknown": set()}

    schedule = (
        ["known_wrong"] * SAMPLES_PER_GROUP
        + ["unknown"] * SAMPLES_PER_GROUP
    )
    random.shuffle(schedule)

    for group in schedule:
        username = (
            KNOWN_TEST_USER
            if group == "known_wrong"
            else UNKNOWN_TEST_USER
        )
        elapsed_ms, public_result = send_login(session, username)
        samples[group].append(elapsed_ms)
        public_results[group].add(public_result)

    print("known_wrong:", summarize(samples["known_wrong"]))
    print("unknown:", summarize(samples["unknown"]))
    print(
        "same_public_result:",
        public_results["known_wrong"] == public_results["unknown"],
    )
```

### Cách đọc kết quả

- same_public_result kiểm tra status/code tổng quát, không chứng minh toàn bộ response giống nhau.
- So sánh p50/p95/p99 và phân bố hai nhóm; không kết luận chỉ từ một lần chạy.
- Chạy nhiều batch, đổi thứ tự, giữ cùng network path và xem outlier.
- Nếu status/body/header khác nhau, đó có thể là enumeration leak độc lập với timing.
- Không in username thật, password, verifier, cookie hoặc authorization header vào báo cáo.

Đo endpoint cần tránh giữ response body hoặc headers thô trong dataset nếu chúng có thể chứa dữ liệu nhạy cảm. Dùng account synthetic và chỉ xuất metadata đã chọn.

## 14. Python: kiểm tra response contract

Timing chỉ là một phần. Response thất bại cho known/unknown account cũng cần được kiểm tra:

```python
def assert_generic_login_failure(known_result, unknown_result):
    # Kết quả đã được chuẩn hóa trước khi đưa vào test.
    assert known_result.status_code == unknown_result.status_code
    assert known_result.public_error_code == unknown_result.public_error_code
    assert known_result.redirect_target == unknown_result.redirect_target


def assert_no_secret_fields(event):
    forbidden = {
        "password",
        "password_candidate",
        "password_verifier",
        "pepper",
        "session_token",
        "reset_token",
    }
    assert forbidden.isdisjoint(event.keys())
```

Đây là pseudocode cho test contract; field cụ thể phụ thuộc API. Không nên so sánh cookie/session header một cách máy móc nếu response success/failure khác nghiệp vụ. Test đúng cặp **thất bại cần che giấu** và xác nhận các khác biệt công khai có chủ đích được tài liệu hóa.

## 15. Kiểm thử timing của password reset

Password reset là một điểm account enumeration thường gặp:

```text
POST /password-reset
  email đã đăng ký     -> lookup -> tạo token -> gửi email -> response
  email chưa đăng ký   -> lookup -> response ngay
```

Nếu email đã đăng ký khiến API chờ mail provider hoặc tạo token, thời gian có thể khác rõ rệt.

### Biện pháp

- Trả thông điệp chung: “Nếu thông tin phù hợp, hướng dẫn khôi phục sẽ được gửi”.
- Tạo response path có cấu trúc tương tự cho account tồn tại/không tồn tại.
- Đưa gửi email vào outbox/queue sau khi ghi trạng thái cần thiết; không chờ provider trong request nếu thiết kế cho phép.
- Giới hạn request theo source và account key; tránh email/SMS flooding.
- Không log email/token hoặc đưa chúng vào trace baggage.
- Không để token bị consume bởi GET hoặc email scanner.
- Test latency known/unknown cùng response contract và cùng network path.

Không được tạo reset token cho account không tồn tại rồi lưu vào một account giả chỉ để cân bằng timing. Nếu dùng dummy work, phải bảo đảm không tạo side effect có thể cấp quyền hoặc gửi thông báo sai.

## 16. Timing của account state và MFA

Một số trạng thái account nhạy cảm:

- Disabled bởi quản trị viên.
- Locked do risk policy.
- Chưa đăng ký MFA.
- Bị yêu cầu password reset.
- Đang bị điều tra hoặc hạn chế đăng nhập.

Nếu từng trạng thái trả lỗi hoặc timing khác nhau, có thể làm lộ trạng thái nội bộ. Cần xác định trạng thái nào được phép công khai và trạng thái nào phải gộp.

### Không đồng nhất mọi trạng thái nghiệp vụ

Một user nhập đúng password có thể nhận MFA challenge; một user nhập sai password nhận failure. Khác biệt đó là cần thiết để thực hiện xác thực đa yếu tố. Nhưng với password sai, không nên tiết lộ account có MFA hay không.

Tương tự, account bị disabled có thể cần xử lý khác về audit hoặc recovery, nhưng response công khai có thể vẫn là lỗi đăng nhập chung. Nội bộ cần ghi audit event phân loại an toàn; không buộc public API tiết lộ lý do.

## 17. Timing trong algorithm migration và parameter upgrade

Khi database chứa nhiều loại verifier, thời gian verify có thể phản ánh scheme/cost:

- bcrypt cost 10 và cost 14 có thời gian khác nhau.
- PBKDF2 iterations khác nhau có chi phí CPU khác nhau.
- Argon2id memory/time/parallelism khác nhau ảnh hưởng latency và RAM.
- scrypt N/r/p khác nhau ảnh hưởng memory/CPU.

Điều này có thể làm lộ trạng thái migration hoặc policy cohort. Nhưng cố chạy một KDF bổ sung cho mọi account có thể làm tăng gấp đôi tải và tạo DoS.

### Chiến lược

1. Inventory scheme/profile ở mức tổng hợp, không xuất full verifier.
2. Duy trì allowlist read có thời hạn; writer chỉ dùng profile hiện hành.
3. Rehash-on-login sau verify đúng và CAS update.
4. Dùng dummy verifier cho unknown account theo policy đã chọn.
5. Kiểm thử các cohort thực tế và đo effect size.
6. Đặt deadline reset/recovery cho account dormant nếu cần loại bỏ legacy.
7. Không tự downgrade verifier mạnh hơn sau rollback.

Timing test không quyết định profile nào an toàn; đó là bài toán cryptographic policy và capacity benchmark. Timing chỉ cho biết các profile có tạo ra tín hiệu quan sát được trong endpoint hay không.

## 18. Side-channel khác ngoài thời gian KDF

Timing test nên quan sát toàn endpoint, nhưng không được bỏ qua các kênh khác:

| Kênh | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| Response body | “Email không tồn tại” vs “Đã gửi link” | So sánh error code/schema/message |
| HTTP status | 404 vs 200/202 | Kiểm tra contract giữa known/unknown |
| Header | Retry-After, redirect, cookie khác nhau | So sánh allowlist header |
| Connection | Đóng socket hoặc keep-alive khác nhau | Test cùng client/network |
| Retry behavior | Known account bị delay/lock khác | Đo nhiều lần và xem rate-limit policy |
| Resource usage | Unknown path bỏ KDF, known path chạy KDF | Metrics và internal span đã lọc |
| Error detail | Verifier malformed khác password mismatch | Không trả parser detail ra ngoài |
| Cache behavior | Account lookup hit/miss | Test cache warm/cold riêng |

Một response có thể không rò timing nhưng vẫn lộ account qua status code hoặc body. Test timing phải kết hợp response contract, header review và log/trace redaction.

## 19. Kiểm thử dưới tải và chống DoS

Timing behavior thay đổi dưới tải. Khi CPU/RAM gần ngưỡng:

- Argon2id/scrypt có thể tăng latency do memory pressure.
- bcrypt/PBKDF2 có thể tăng queue wait do CPU saturation.
- Unknown-account dummy KDF có thể chiếm capacity.
- Rate limiter có thể thêm delay khác nhau.
- Retry storm làm cả hai nhóm request biến động mạnh.

Load test cần đo:

- KDF active operations và admission rejects.
- Queue wait, p50/p95/p99.
- CPU throttling, RSS, memory pressure.
- Known/unknown timing distributions.
- Tỷ lệ 429/503 và retry.
- DB pool wait, KMS latency và session store errors.

**Không tắt rate limit hoặc tăng KDF concurrency vô hạn để thu đủ mẫu.** Dùng staging có ngân sách rõ và tải tổng hợp; nếu pool đầy, kiểm tra response behavior khi admission reject. Không để timing test tự tạo outage.

## 20. Timing regression trong CI/CD

Timing test trong CI cần phân biệt hai nhóm:

- **Deterministic contract tests:** kiểm tra status/body/header/error code, không phụ thuộc timing chính xác.
- **Performance/security timing tests:** chạy trong runner ổn định hoặc staging, thu mẫu nhiều lần và so sánh distribution với baseline.

Không nên fail mọi pull request chỉ vì một lần đo lệch vài mili giây trên shared CI runner. Thay vào đó:

1. Dùng runner hoặc environment có cấu hình tương đương.
2. Warm-up và lặp nhiều batch.
3. So sánh với baseline cùng hardware/runtime.
4. Theo dõi effect size và confidence interval.
5. Dùng ngưỡng cảnh báo có lý do, không phải con số tùy tiện.
6. Review thủ công khi có khác biệt lặp lại và có thể khai thác.
7. Giữ test response contract ở CI thường xuyên; chạy black-box timing suite ở pipeline bảo mật hoặc staging định kỳ.

Một thay đổi code có thể cải thiện hiệu năng hợp lệ nhưng làm khác biệt known/unknown tăng lên. CI timing regression giúp phát hiện; threat model quyết định mức độ nghiêm trọng.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ làm response body giống nhau | Timing vẫn tiết lộ account existence | So sánh cả thời gian và các observable khác |
| Return ngay khi account không tồn tại | Nhánh unknown nhanh hơn KDF thật | Dummy KDF hoặc chiến lược equalization có đánh giá |
| Cho rằng dummy KDF tạo constant-time tuyệt đối | Bỏ sót DB/cache/cohort/MFA differences | Đo end-to-end và nêu giới hạn |
| Dùng phép so sánh thông thường để so digest | Có thể lộ vị trí byte khác nhau | Dùng verify API hoặc constant-time compare |
| Tự viết password verification | Dễ sai parser, salt, cost và compare | Dùng thư viện chuyên dụng |
| Sleep cố định để cân bằng | Tăng DoS, noise và queueing | Ưu tiên công việc tương đương và bounded capacity |
| Dùng hash chậm nhất cho mọi unknown account | Unknown path có thể chậm hơn, tăng DoS | Chọn dummy policy có benchmark và test |
| Bỏ rate limit khi test | Test tạo hành vi không đại diện và có thể gây outage | Staging, test quota được phê duyệt |
| Đo một request rồi kết luận | Network noise/outlier gây kết luận sai | Randomized samples, nhiều batch và thống kê |
| Chỉ so sánh mean | Bỏ qua tail latency và phân bố lệch | Median, percentiles, spread và effect size |
| Coi không significant là an toàn | Có thể thiếu power hoặc mẫu | Confidence interval và power-aware design |
| Trộn account cohort | Khác scheme/cost bị hiểu nhầm là account enumeration | Phân tầng theo profile và test riêng |
| Gộp unavailable thành mismatch | Che lỗi KMS/KDF và làm sai lockout | Phân loại kết quả nội bộ |
| Đưa password vào trace để debug | Tạo kênh rò rỉ nghiêm trọng | Chỉ ghi enum và timing |
| Test bằng tài khoản thật | Rủi ro lộ credential và ảnh hưởng người dùng | Synthetic fixtures trong môi trường được phép |

## 22. Ma trận kiểm thử Test timing

| Ca kiểm thử | So sánh | Kỳ vọng |
| --- | --- | --- |
| Account tồn tại, password sai vs account không tồn tại | Latency và response contract | Không có khác biệt dễ khai thác; cùng error contract |
| Account locked vs unknown | Timing/status/body/header | Không tiết lộ trạng thái lock nếu policy yêu cầu che giấu |
| Account disabled vs unknown | Timing và response | Không lộ account state |
| Reset email tồn tại vs không tồn tại | Latency và body/status | Thông điệp chung, timing được đánh giá |
| MFA enrolled vs not enrolled, password sai | Timing/response | Không lộ MFA enrollment trước khi password đúng |
| Password đúng vs sai | Flow nghiệp vụ | Success/MFA có thể khác; không có bypass hoặc compare leak |
| Verifier Argon2id profile cũ vs mới | Timing cohort | Khác biệt được biết, có kế hoạch migration |
| bcrypt cost khác nhau | Latency và CPU | Profile đúng; không có downgrade/fallback |
| PBKDF2 iterations khác nhau | Latency và CPU | Profile đúng, cohort được theo dõi |
| scrypt N/r/p khác nhau | Latency và RSS | Không vượt capacity hoặc gây OOM |
| Verifier malformed | Response và timing | Không leak parser detail; không fail-open |
| Pepper/KMS unavailable | Response/error class | Unavailable, không giả thành mismatch hoặc bỏ pepper |
| Dummy verifier path | Known wrong vs unknown | Giảm chênh lệch fast-path; không cấp quyền từ dummy match |
| Password input ngắn/dài trong giới hạn | Timing và semantics | Không cắt/normalize; giới hạn nhất quán |
| Input vượt byte cap | Known vs unknown | Reject an toàn, không tiết lộ account |
| Rate limit đạt ngưỡng | 429, Retry-After, latency | Có quota rõ, không account enumeration |
| KDF capacity đầy | 503/queue behavior | Reject có kiểm soát, không downgrade |
| Rehash sau login | p50/p95/p99 | Không làm lộ cohort ngoài threat model; CAS đúng |
| Cache warm vs cold | Endpoint timing | Khác biệt được hiểu và kiểm soát |
| Load đồng thời | KDF active, RSS, queue, p99 | Không OOM hoặc retry storm |
| Regression sau release | Distribution so baseline | Phát hiện chênh lệch lặp lại |
| Log/trace/metrics | Secret scanning trên dữ liệu giả | Không có password, verifier, pepper hoặc token |

## 23. Tình huống tự đánh giá

### Tình huống A — Username không tồn tại nhanh hơn

API trả 401 trong 5 ms cho username không tồn tại và 180 ms cho username có thật nhưng password sai.

**Câu hỏi:** Có thể khai thác gì?

**Gợi ý trả lời:** Account enumeration. Attacker có thể phân loại username/email hợp lệ bằng timing. Cần generic response, dummy KDF hoặc công việc tương đương có kiểm soát, rate limiting và test distributions.

### Tình huống B — Dummy KDF gây OOM

Nhóm thêm Argon2id dummy verifier cho mọi username không tồn tại. Bot gửi hàng nghìn username ngẫu nhiên làm server hết RAM.

**Câu hỏi:** Biện pháp nào cần đi kèm?

**Gợi ý trả lời:** Rate limit, global/per-pod KDF concurrency cap, bounded queue, request-size limit, monitoring và reject sớm. Không hạ cost dummy tùy tiện.

### Tình huống C — Legacy bcrypt và Argon2id

Account mới dùng Argon2id 64 MiB; account cũ dùng bcrypt. Timing khác nhau rõ dù response body giống nhau.

**Câu hỏi:** Dummy verifier cho unknown account đã giải quyết hết chưa?

**Gợi ý trả lời:** Chưa. Nó giảm fast-path unknown nhưng không che cohort legacy. Cần đo theo scheme/cost, migration có thời hạn, rehash-on-login và đánh giá threat model.

### Tình huống D — compare_digest được dùng sai phạm vi

Nhóm dùng hmac.compare_digest cho digest nhưng kết luận endpoint đã constant-time.

**Câu hỏi:** Kết luận thiếu gì?

**Gợi ý trả lời:** Constant-time compare chỉ áp dụng cho phép so sánh dữ liệu phù hợp; endpoint còn DB lookup, parser, KDF, KMS, MFA và response branching. Cần test end-to-end và dùng password verify API.

### Tình huống E — Fixed sleep

Một endpoint sleep 200 ms cho mọi response thất bại. Trong tải cao, worker bị giữ và server quá tải.

**Câu hỏi:** Vì sao đây là control yếu?

**Gợi ý trả lời:** Sleep không làm KDF path tương đương, network jitter vẫn còn và giữ connection/thread tạo DoS. Ưu tiên equal-work, bounded capacity và response normalization.

### Tình huống F — Test chỉ có 10 mẫu

Nhóm đo 10 request mỗi loại, thấy median gần nhau và kết luận an toàn.

**Câu hỏi:** Thiếu gì?

**Gợi ý trả lời:** Mẫu quá ít để đánh giá distribution/tail và effect size. Cần warm-up, randomize, nhiều batch, cùng network path, confidence interval và kiểm thử dưới tải đại diện.

### Tình huống G — Reset API trả thông điệp chung

Body giống nhau nhưng email tồn tại chờ mail provider 300 ms, email không tồn tại trả trong 3 ms.

**Câu hỏi:** Cần thay đổi gì?

**Gợi ý trả lời:** Không chờ gửi email trong request; dùng outbox/queue, giữ response contract và kiểm thử latency known/unknown. Không tạo side effect cho account giả chỉ để cân bằng.

### Tình huống H — KMS lỗi bị ghi là password sai

Pepper KMS timeout khiến endpoint trả cùng 401 với password mismatch và tăng failed-login counter.

**Câu hỏi:** Vấn đề là gì?

**Gợi ý trả lời:** Không thể kết luận password sai nếu KDF không chạy đúng. Nội bộ phải phân loại unavailable, không lockout account sai lý do; response công khai có thể dùng lỗi dịch vụ chung theo contract.

## 24. Checklist triển khai timing test

1. **Threat model:** xác định attacker, observable, asset và tác động của account/state enumeration.
2. **Chọn cặp so sánh:** chỉ thay một yếu tố mỗi lần, ví dụ known-wrong và unknown.
3. **Synthetic fixtures:** không dùng account/password production.
4. **Response contract:** status, body, redirect và header không tiết lộ trạng thái ngoài policy.
5. **Verify API:** dùng thư viện KDF chuyên dụng, không tự so hash bằng phép so sánh chuỗi.
6. **Constant-time compare:** dùng API constant-time cho MAC/digest fixed-length khi cần.
7. **Dummy KDF:** đánh giá cho unknown account, profile được benchmark và kết quả dummy không thể cấp session.
8. **Heterogeneous cohort:** đo bcrypt/PBKDF2/scrypt/Argon2id theo profile, có kế hoạch loại bỏ legacy.
9. **Input policy:** giới hạn bytes, Unicode và bcrypt legacy semantics; không truncate.
10. **Measurement design:** warm-up, randomize, monotonic clock và nhiều batch.
11. **Statistics:** median, p95/p99, spread, effect size và confidence interval; không chỉ mean/p-value.
12. **Network realism:** cùng region/proxy/TLS path; test cache warm/cold và tải nền riêng.
13. **Rate limiting:** giữ control, dùng staging quota có phê duyệt; không tạo DoS.
14. **KDF admission:** bounded concurrency, queue hữu hạn và resource budget.
15. **Reset/MFA/state:** kiểm tra enumeration qua reset, lock, disabled và MFA enrollment.
16. **Failure taxonomy:** mismatch khác malformed, KMS unavailable, rate-limited và capacity error.
17. **Regression:** so distribution với baseline sau release/policy change.
18. **Observability:** không ghi password, verifier, pepper, token hoặc PII vào log/trace.
19. **Tài liệu hóa:** lưu environment, version, profile, số mẫu và giới hạn kết luận.
20. **Remediation:** ưu tiên sửa nguyên nhân nhánh nhanh/chậm; retest sau khi sửa.

**Test timing là kiểm thử một kênh quan sát, không phải cuộc thi làm mọi request có cùng số mili giây.** Với password hashing, hãy tập trung vào account enumeration, nhánh verify, profile KDF legacy, reset và trạng thái xác thực; dùng thư viện verify đúng, dummy work có kiểm soát, response contract nhất quán và đo nhiều mẫu theo phương pháp thống kê. Kết hợp rate limiting, KDF admission control, migration có thời hạn và telemetry không chứa bí mật sẽ giảm khả năng attacker suy ra thông tin từ thời gian mà vẫn giữ được khả năng vận hành của hệ thống.
