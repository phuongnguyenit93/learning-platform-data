# Rate limit theo tài khoản: bảo vệ luồng đăng nhập trước dò đoán trực tuyến

**Chương:** Rate limiting  
**Chủ đề:** Rate limit theo tài khoản  
**Phạm vi module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, work factor, nâng cấp hash và bảo vệ đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **rate limit theo tài khoản** là gì, vì sao chỉ giới hạn theo IP không đủ và vì sao biện pháp này **không chặn được offline guessing** sau khi database password hash bị lộ.
2. Phân biệt **online brute force**, **password spraying**, **credential stuffing**, **account enumeration** và **từ chối dịch vụ bằng khóa tài khoản**.
3. Chọn khóa định danh tài khoản, cơ chế cửa sổ thời gian, ngưỡng, phản hồi và hình thức xử lý vượt hạn mức với đánh đổi giữa bảo mật và khả năng đăng nhập hợp lệ.
4. Thiết kế bộ đếm **phân tán, cập nhật nguyên tử**, áp dụng trước password KDF và phối hợp giới hạn số phép Argon2id/scrypt/bcrypt/PBKDF2 đồng thời.
5. Sử dụng ví dụ Python + Redis Lua minh họa cách xét hạn mức trên mọi instance mà không gặp race condition.
6. Lập kế hoạch kiểm thử, giám sát, xử lý sự cố và bảo vệ các luồng đổi mật khẩu, reset, MFA và recovery liên quan.

## 1. Rate limit theo tài khoản là gì?

**Rate limiting theo tài khoản** là chính sách hạn chế tốc độ hoặc số lần thử thao tác xác thực đối với **cùng một danh tính tài khoản**, bất kể các request đến từ bao nhiêu địa chỉ IP, trình duyệt, thiết bị hoặc máy chủ ứng dụng.

Ví dụ minh họa chính sách:

```text
Tài khoản A:
  Trong một cửa sổ có thời lượng 10 phút,
  chỉ cho phép tối đa 8 lần thử mật khẩu.

Request 1..8  -> được xét hạn mức và có thể tiếp tục verify
Request 9     -> bị điều tiết hoặc yêu cầu biện pháp bổ sung
```

Các số **8 lần và 10 phút** chỉ để minh họa thuật toán, **không phải một tiêu chuẩn bảo mật áp dụng cho mọi hệ thống**. Ngưỡng thực tế phải chọn theo mô hình tấn công, khả năng phục vụ, tỷ lệ người dùng nhập sai, mức bảo đảm yêu cầu và chính sách vận hành.

Cụm từ “theo tài khoản” quan trọng vì đối phương có thể thử mật khẩu cho **một nạn nhân từ rất nhiều IP khác nhau**. Nếu mỗi IP có ngân sách riêng, mỗi máy chỉ cần gửi vài request là có thể tránh giới hạn từng nguồn; nhưng một bộ đếm gắn với tài khoản vẫn thấy tổng số lần thử trên nạn nhân.

**Rate limiting không phải password hashing.** Password KDF làm việc thử một ứng viên khó hơn khi hash bị lộ; rate limit giới hạn những phép thử đi qua **dịch vụ online**. Hai lớp này phải cùng tồn tại.

## 2. Mô hình đe dọa: online khác offline

Một ứng dụng đăng nhập có thể phải đối mặt với nhiều kiểu thử mật khẩu:

| Kiểu tấn công | Mục tiêu/phương thức | Rate limit tài khoản giúp gì? |
| --- | --- | --- |
| **Online brute force** | Thử rất nhiều mật khẩu vào cùng tài khoản qua API | Hạn chế số cơ hội thử mà server chấp nhận |
| **Distributed brute force** | Nhiều IP/proxy cùng nhắm một tài khoản | Gộp về một ngân sách theo tài khoản |
| **Password spraying** | Thử một vài mật khẩu phổ biến trên rất nhiều tài khoản | Chỉ account limit có thể không đủ; cần giới hạn nguồn/chiến dịch toàn cục |
| **Credential stuffing** | Thử cặp username/password đã lộ từ nơi khác | Làm chậm tự động hóa; MFA/passkey rất quan trọng vì mật khẩu có thể đúng |
| **Account enumeration** | Dò tài khoản nào tồn tại qua lỗi/timing/hạn mức | Phản hồi, khóa và thiết kế key phải giảm rò rỉ |
| **Lockout DoS** | Cố nhập sai làm tài khoản nạn nhân bị khóa | Cần biện pháp phục hồi, tránh khóa cứng dễ kích hoạt |
| **Offline guessing** | Đối phương đã tải DB hash, tự thử trên phần cứng riêng | **Không kiểm soát được** hoạt động offline |

### Tại sao Argon2id chưa đủ?

Argon2id, scrypt, bcrypt và PBKDF2 đều có chi phí verify. Tăng work factor làm mỗi lần đoán mật khẩu **tốn tài nguyên hơn**, rất cần để chống offline guessing. Nhưng khi đối phương gọi API, **máy chủ cũng phải chạy KDF** cho mỗi request được chấp nhận; hàng loạt yêu cầu có thể tiêu hao CPU hoặc RAM của chính dịch vụ.

```text
Tấn công offline:
  bản sao DB -> đối phương tự chạy KDF
  => rate limit API không nhìn thấy hoạt động đó

Tấn công online:
  POST /login -> máy chủ đọc hash -> chạy KDF -> trả đúng/sai
  => account limit, source limit và KDF concurrency limit có tác dụng
```

Lớp lưu trữ nên sử dụng salt riêng và work factor được benchmark. Lớp đăng nhập phải **điều tiết request trước KDF**, kết hợp nhiều chiều với MFA/passkey, phát hiện tự động hóa và bảo vệ phiên.

## 3. Vì sao chỉ giới hạn theo IP là không đủ?

Một chính sách như “tối đa 20 request mỗi IP trong 5 phút” có tác dụng chống một nguồn gửi quá nhiều. Tuy nhiên:

- Một chiến dịch có thể dùng **botnet, proxy cư trú, IPv6** hoặc nhiều mạng để thử cùng một tài khoản.
- Các request có thể đi qua nhiều region/instance; nếu bộ đếm theo IP nằm trong RAM từng instance thì dễ vượt hạn mức khi được load balancer phân phối.
- Nhiều người dùng hợp lệ chia sẻ một IP NAT (văn phòng, ký túc xá, mạng di động); giới hạn IP quá chặt làm họ bị ảnh hưởng lẫn nhau.
- Một IP tấn công có thể thử **rất nhiều tài khoản**, mỗi tài khoản vài lần: account limit đơn lẻ khó thấy password spraying diện rộng.

**Không chọn IP hoặc account làm chiều duy nhất.** Một mô hình thực tế thường có:

```text
Per-account limit:     chặn nhiều nguồn dồn vào một tài khoản
Per-source limit:      giới hạn nguồn tạo yêu cầu hàng loạt
Per-IP+account:        giảm tốc độ một nguồn nhắm một đích
Global/tenant budget:  ngăn tài nguyên auth bị chiếm trên diện rộng
KDF concurrency limit: chặn cạn CPU/RAM dù request vẫn trong quota
Risk policy/MFA:       xử lý cặp credential bị lộ và truy cập bất thường
```

Các giới hạn trên có thể đi cùng nhưng **không thay thế nhau**. Chọn ngưỡng theo từng loại cũng phải tính NAT, địa lý, người dùng có nhu cầu hỗ trợ và tỷ lệ request hợp lệ.

## 4. Chọn đúng khóa tài khoản

Thiết kế khóa rate limit thường khó hơn phép tăng bộ đếm. Hệ thống có thể cho đăng nhập bằng email, username, số điện thoại hoặc alias; cùng một tài khoản có thể được nhắc đến qua nhiều chuỗi đầu vào.

Nếu dùng trực tiếp `login_text` làm key:

```text
victim@example.test
VICTIM@example.test
account_alias
+84 ...         # nếu sản phẩm cho đăng nhập bằng số điện thoại

=> có thể vô tình tạo nhiều bucket cho cùng một người.
```

Khi account lookup thành công, khóa rate-limit **nên dựa trên một account ID ổn định** đã được server xác nhận, sao cho mọi alias đăng nhập hợp lệ đều quy về cùng account.

### Quy trình xác định key

1. Validate kiểu và chiều dài identifier từ request để tránh abuse bộ nhớ và parser.
2. Áp dụng **quy tắc canonicalization đúng như identity store**: với email, có thể xử lý domain hoặc chuẩn hóa theo chính sách; với username, case sensitivity do ứng dụng quyết định.
3. Tìm tài khoản bằng cơ chế identity lookup có kiểm soát.
4. Nếu tài khoản tồn tại: dùng **ID nội bộ ổn định**, không phải chuỗi email chưa chuẩn hóa.
5. Nếu không tồn tại: dùng một khóa mờ dựa trên login đã chuẩn hóa hoặc nhóm xử lý unknown-account được điều tiết, kết hợp source/global quotas.
6. Giữ khóa/bộ đếm trong kho có TTL và hạn chế ghi thông tin định danh nhạy cảm ra log/cache.

**Không tự động `lower()` hay `casefold()` mọi identifier** nếu hệ thống nhận diện tài khoản có phân biệt chữ hoa/thường. Chuyển `@gmail.com` hay quy tắc dấu chấm/plus addressing theo giả định chung cũng dễ làm ánh xạ sai. Nguồn có thẩm quyền là **quy tắc canonicalization và alias mapping của chính dịch vụ**.

### Không để lookup tạo account enumeration

Nếu chính sách chỉ tạo bucket cho tài khoản tồn tại, còn username không tồn tại được miễn hạn mức, đối phương có thể nhận ra khác biệt từ status, body, timing hoặc hành vi khóa. Nên thiết kế đường unknown-account với **cơ chế hạn mức và phản hồi tương đương ở mức phù hợp**, nhưng đồng thời tránh cho kẻ tấn công tạo vô hạn key tùy ý để làm đầy Redis.

Một giải pháp là tính **opaque HMAC key** của identifier chuẩn hóa, dùng TTL ngắn và kết hợp quota nguồn/toàn cục. HMAC dùng cho key này là **khóa bảo vệ định danh bộ đếm**, không phải pepper của password hashing; cần quản lý vòng đời riêng và giới hạn ai có quyền truy cập.

### Khóa theo tenant

Trong hệ thống đa tenant, cùng email có thể là hai tài khoản khác nhau. Nếu chính sách chỉ xét tài khoản trong tenant, định danh nên gắn **tenant ID đáng tin + account ID**. Không lấy tenant tùy ý từ tham số client rồi dùng ngay mà không kiểm tra quyền/định tuyến.

Ngược lại, nếu một danh tính có quyền đăng nhập xuyên tenant, có thể cần một lớp quota **toàn danh tính** bổ sung để ngăn kẻ tấn công luân chuyển tenant và có thêm ngân sách.

## 5. Các chiến lược rate limiting theo thời gian

### 5.1. Fixed window counter

Đếm số request trong một cửa sổ thời gian cụ thể, ví dụ mỗi 10 phút. Ưu điểm là dễ cài đặt và dùng ít bộ nhớ. Hạn chế: nếu chia cửa sổ theo mốc đồng hồ cố định, đối phương có thể gửi nhiều request ngay **cuối cửa sổ này** và **đầu cửa sổ kế tiếp**.

Một biến thể tạo cửa sổ từ **lần thử đầu tiên** và đặt TTL cho key cũng đơn giản. Nó không trùng hoàn toàn với fixed window theo giờ/phút toàn cục, nhưng vẫn có rủi ro burst quanh thời điểm key hết hạn.

### 5.2. Sliding window log hoặc counter

Xem lại số lần thử trong một khoảng luôn trượt theo thời gian hiện tại. Sliding log lưu timestamp từng lần thử và chính xác hơn nhưng cần nhiều bộ nhớ/ghi; sliding counter có thể ước lượng bằng hai bucket kế tiếp.

### 5.3. Token bucket

Một tài khoản có `capacity` token và token hồi lại theo thời gian. Mỗi request cần tiêu tốn một token. Nó cho phép burst nhỏ nhưng kiểm soát tốc độ bình quân, phù hợp khi muốn không chặn đột ngột người dùng nhập sai vài lần.

```text
capacity = 5
refill   = 1 token mỗi 2 phút

Lúc đủ token: 5 request có thể được nhận trong một đợt
Sau khi hết: cần chờ token hồi lại, tùy chính sách
```

Ví dụ trên chỉ để hiểu mô hình, **không phải cấu hình được khuyến nghị**.

### 5.4. Progressive delay và rủi ro lockout

Sau nhiều lần thất bại, có thể tăng độ trễ hoặc yêu cầu step-up. Nếu chậm mỗi request bằng `sleep()` trong web worker, đối phương có thể giữ hàng nghìn kết nối và gây DoS. Phù hợp hơn là **trả kết quả điều tiết có Retry-After khi thích hợp**, hoặc đưa tác vụ vào queue có ngân sách.

Khóa tài khoản cứng sau vài lần nhập sai có thể cho kẻ tấn công một công cụ **khóa tài khoản của người khác**. Nếu có lockout, nên có thời hạn hợp lý, khả năng phục hồi/step-up an toàn, monitoring và chính sách riêng cho tài khoản đặc quyền; không để đối phương giữ tài khoản khóa mãi bằng request liên tục.

| Cơ chế | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- |
| Counter + TTL | Đơn giản, dễ triển khai phân tán | Có thể burst quanh ranh giới cửa sổ |
| Sliding window | Hạn chế burst sát ranh giới tốt hơn | Phức tạp, tăng RAM/chi phí lưu |
| Token bucket | Cho phép burst nhỏ hợp lệ, tốc độ trung bình có kiểm soát | Cần cập nhật token và thời gian nguyên tử |
| Progressive delay | Tăng chi phí online guessing | Độ trễ giữ kết nối có thể làm DoS |
| Hard account lockout | Dễ hiểu, hạn chế thử liên tục | Đối phương có thể cố ý khóa tài khoản nạn nhân |
| Risk-based step-up | Điều chỉnh theo tín hiệu rủi ro và MFA | Cần chống bypass, bảo vệ dữ liệu và UX |

## 6. Đếm mọi lần thử hay chỉ lần sai?

Một quyết định quan trọng là **khi nào bộ đếm tăng**.

**Chỉ tăng sau khi mật khẩu sai** có vẻ thân thiện với người dùng, nhưng nếu nhiều request tới cùng lúc, tất cả có thể vượt qua kiểm tra trước khi bất kỳ KDF nào trả kết quả sai:

```text
t0: 100 request đồng thời đọc failed_count = 0
t1: tất cả được phép chạy Argon2id
t2: 100 KDF cùng giữ RAM/CPU
t3: counter mới tăng sau khi verify thất bại
```

Cách này **không bảo vệ năng lực KDF ở thời điểm t1**.

Một lớp **admission budget** nên được cập nhật **nguyên tử trước khi chạy KDF** và tính cả những lần thử chưa biết đúng/sai. Lớp này giới hạn số phép verify được nhận trong cửa sổ, kể cả khi request đến đồng thời.

Có thể bổ sung lớp riêng ghi **kết quả sai** để đánh giá rủi ro, tăng mức điều tiết hay kích hoạt MFA. Hai bộ đếm có nhiệm vụ khác nhau:

| Bộ đếm | Khi tăng | Công dụng |
| --- | --- | --- |
| **Attempt/admission counter** | Trước khi chạy verify, gồm cả thử đúng/sai | Chặn burst và ngân sách KDF trong cửa sổ |
| **Failure counter** | Sau khi biết mật khẩu sai | Phát hiện guessing và chính sách step-up |
| **Source/global counter** | Khi request đến, trước KDF | Chặn spraying/abuse trên nhiều account |
| **Concurrent KDF gauge/semaphore** | Khi bắt đầu/kết thúc một KDF | Giới hạn phép hash đang chạy cùng lúc |

Nếu xóa **toàn bộ** counter ngay sau bất kỳ lần đăng nhập đúng nào, kẻ tấn công có cặp credential đã lộ có thể lợi dụng để được cấp thêm nhiều phép thử, và hệ thống mất dấu chiến dịch. Có thể giảm/đặt lại thành phần *failure risk* theo chính sách sau xác thực đủ mạnh, nhưng **attempt budget và audit sự kiện** không nên bị xóa tùy tiện.

**Đánh đổi:** tính cả login thành công sẽ khiến người dùng hợp lệ đăng nhập nhiều lần liên tiếp có thể bị điều tiết. Cần ngưỡng phù hợp, session reuse, hỗ trợ step-up và đường khôi phục an toàn, thay vì miễn hoàn toàn mọi login “đúng” trước khi có thể xác minh nó.

## 7. Nên đặt bước rate limit ở đâu?

Một luồng login an toàn có thứ tự đại thể:

```mermaid
flowchart TD
    A["POST /login: account identifier + password"] --> B["Validate input size, request body, TLS và nguồn"]
    B --> C["Source/global abuse gate"]
    C --> D{"Request được tiếp nhận?"}
    D -->|Không| E["Phản hồi điều tiết phù hợp"]
    D -->|Có| F["Canonicalize identifier + identity lookup"]
    F --> G["Account/unknown-identity admission budget, atomic"]
    G --> H{"Còn ngân sách?"}
    H -->|Không| E
    H -->|Có| I["Validate verifier scheme/cost, giới hạn KDF concurrency"]
    I --> J["Verify password bằng Argon2id/bcrypt/scrypt/PBKDF2"]
    J --> K{"Mật khẩu đúng?"}
    K -->|Không| L["Ghi thất bại, phản hồi chung, theo dõi rủi ro"]
    K -->|Có| M["MFA / kiểm tra trạng thái / risk controls"]
    M --> N{"Xác thực hoàn chỉnh?"}
    N -->|Không| L
    N -->|Có| O["Tùy policy: rehash và CAS; cấp phiên"]
```

Sơ đồ giả định nguồn request được tin cậy sau khi xử lý reverse proxy. Không nhận `X-Forwarded-For` từ client Internet một cách mù quáng; chỉ đọc header qua **cấu hình trusted proxy** chuẩn.

### Tại sao cần gate trước identity lookup?

Một chiến dịch username ngẫu nhiên có thể ép database lookup nhiều lần và làm nở key Redis. Source/global gate giúp hạn chế request trước khi tài nguyên đắt được dùng. Sau lookup, account budget kết hợp toàn bộ alias đúng thành một đích.

### Tại sao cần gate trước password KDF?

KDF được thiết kế đắt để chống offline guessing:

- Argon2id và scrypt sử dụng **bộ nhớ** và CPU.
- bcrypt và PBKDF2 chủ yếu làm tốn **CPU** theo cost/iterations.
- Khi hàng trăm request cùng chạy, thời gian chờ và RAM có thể tăng nhanh.

Ví dụ nếu một phép Argon2id sử dụng xấp xỉ **64 MiB** vùng nhớ làm việc, 40 phép đồng thời đòi khoảng **2,5 GiB** chỉ cho vùng KDF, chưa tính overhead. Rate limit theo tài khoản không đủ để chặn trường hợp **40 tài khoản khác nhau** cùng verify. Vì vậy cần **KDF concurrency limit toàn service/pool** và backpressure độc lập.

## 8. Thiết kế phân tán: counter phải dùng chung và cập nhật nguyên tử

Một hệ thống có nhiều application instances không được đặt counter chỉ trong RAM của từng instance, vì request sẽ được phân phối sang instance khác để nhận ngân sách mới.

```text
                    +---------------------+
Client requests --->| Reverse proxy / LB  |
                    +----------+----------+
                     /         |         \
              Instance A  Instance B  Instance C
                   \         |         /
                    +--------+--------+
                             |
                      Shared limiter
                       (ví dụ Redis)
                             |
                       Auth DB / KDF
```

Tại store dùng chung, thao tác **kiểm tra và tăng counter** phải nguyên tử:

```text
SAI (check-then-write không nguyên tử):
  A: read count = 7, threshold = 8
  B: read count = 7, threshold = 8
  A: write count = 8 -> allow
  B: write count = 8 -> allow
  => cả A/B đều được nhận dù chỉ còn một slot

ĐÚNG (atomic reservation):
  A: increment -> 8 -> allow
  B: increment -> 9 -> deny
```

Có thể dùng **Redis Lua script**, chức năng rate limit chuyên dụng của hạ tầng, hoặc transaction có đảm bảo atomic thích hợp. Không nên viết `GET`, sau đó `SET` tùy ý từ ứng dụng rồi tin rằng load balancer sẽ đảm bảo thứ tự.

### TTL và ngân sách bộ nhớ

Mỗi key cần **thời hạn sống** theo cơ chế window/refill. Một cửa sổ 10 phút không nên tạo key tồn tại mãi.

Tuy nhiên, kẻ tấn công có thể gửi hàng triệu login identifier khác nhau để tạo hàng triệu key. Phải giới hạn:

- Request toàn cục/vùng/tenant và theo nguồn **trước khi tạo key theo danh tính**.
- Chiều dài và chuẩn hóa identifier.
- TTL/bộ nhớ, chiến lược eviction và tài nguyên Redis.
- Cardinality trong metric/log; không gắn email làm label.
- Khả năng fallback khi store bị chậm hoặc bị lỗi.

Eviction ngẫu nhiên có thể làm mất bộ đếm và cấp lại ngân sách cho kẻ tấn công. Dịch vụ cần giám sát **memory pressure, evicted_keys và availability** của limiter, không chỉ số request bị deny.

## 9. Ví dụ Redis Lua: hạn mức attempt theo tài khoản

Phần này minh họa **counter có cửa sổ TTL bắt đầu từ lần thử đầu tiên**: mỗi account/unknown-identity được nhận tối đa `limit` lần trong khoảng `window_ms`. Nó là lớp **admission**, đếm trước KDF và không phụ thuộc request đó có nhập đúng mật khẩu hay không.

**Không coi script là một giải pháp chống lạm dụng hoàn chỉnh.** Nó chưa xử lý sliding window, tier theo rủi ro, source/global buckets, distributed KDF concurrency, Redis failover, các phiên bản ứng dụng cũ hoặc đầy đủ chống enumeration.

```lua
-- KEYS[1] = key mờ của tài khoản hoặc định danh chưa tồn tại
-- ARGV[1] = window_ms, số nguyên dương
-- ARGV[2] = allowed_attempts, số nguyên dương
local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])

if not window_ms or window_ms <= 0 or not limit or limit <= 0 then
    return redis.error_reply("Invalid limiter configuration")
end

-- Script chạy nguyên tử trong Redis.
local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
end

local remaining_ttl_ms = redis.call("PTTL", KEYS[1])
local allowed = 0
if count <= limit then
    allowed = 1
end
return {allowed, count, remaining_ttl_ms}
```

### Diễn giải đầu ra

Nếu `limit=8`, các lần 1–8 trả `allowed=1`. Lần 9 trả `allowed=0`; tất cả vẫn làm tăng count nhưng **không được chạy KDF**. Key tự hết hạn theo TTL ban đầu; request tiếp sau khi hết hạn bắt đầu cửa sổ mới.

Ở đây **các lần bị từ chối không kéo dài TTL**, tránh chính sách khóa vĩnh viễn do kẻ tấn công cứ gửi thêm request. Tuy nhiên, điều đó cũng cho phép thử lại sau khi TTL kết thúc, nên hệ thống có thể cần lớp phát hiện rủi ro nhiều cửa sổ hoặc token bucket bên cạnh.

Một vấn đề vận hành cần xử lý nếu Redis lưu key ở trạng thái **có count nhưng mất TTL** (do dữ liệu lỗi/restore/bug): ứng dụng production cần phát hiện `PTTL=-1`, không để key chặn tài khoản vô hạn. Ví dụ cố tình giữ ngắn; triển khai thật nên kiểm tra/trị trạng thái này an toàn và có alert.

## 10. Ví dụ Python: khóa HMAC mờ và gọi Lua trước KDF

Đoạn mã dưới đây minh họa cách một service gọi limiter. Tham số `limiter_key_secret` là **khóa riêng của dịch vụ rate limit**, được cấu hình an toàn; không lưu cùng password hash và không dùng làm pepper mặc định.

```python
import hashlib
import hmac

# Sử dụng redis-py:
# python -m pip install redis
# Redis client là đối tượng redis.Redis được khởi tạo qua
# cấu hình/TLS/credentials của môi trường triển khai.

WINDOW_MS = 10 * 60 * 1000  # 10 phút, CHỈ minh họa.
MAX_ATTEMPTS = 8            # CHỈ minh họa, không phải khuyến nghị chung.

LUA_RESERVE_ATTEMPT = """
local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not window_ms or window_ms <= 0 or not limit or limit <= 0 then
    return redis.error_reply("Invalid limiter configuration")
end
local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("PEXPIRE", KEYS[1], window_ms)
end
local ttl_ms = redis.call("PTTL", KEYS[1])
local allowed = 0
if count <= limit then
    allowed = 1
end
return {allowed, count, ttl_ms}
"""

def opaque_account_budget_key(
    *,
    resolved_account_id: str | None,
    normalized_login: str,
    limiter_key_secret: bytes,
    tenant_id: str,
) -> str:
    # normalized_login phải đến từ canonicalization + lookup
    # có thẩm quyền, không tự ý lower/casefold mọi username.
    if resolved_account_id is not None:
        subject = "account:" + resolved_account_id
    else:
        subject = "unknown:" + normalized_login

    # Chặn input quá lớn trước khi tạo key và ghi Redis.
    if len(subject.encode("utf-8")) > 512:
        raise ValueError("Identity input too long")

    # Domain separator, phân định các thành phần.
    tenant_bytes = tenant_id.encode("utf-8")
    subject_bytes = subject.encode("utf-8")
    if not (1 <= len(tenant_bytes) <= 65535):
        raise ValueError("Invalid tenant ID")

    payload = (
        b"auth-rate-account:v1:"
        + len(tenant_bytes).to_bytes(2, "big")
        + tenant_bytes
        + subject_bytes
    )
    tag = hmac.new(
        limiter_key_secret, payload, hashlib.sha256
    ).hexdigest()
    return "auth:rl:account:v1:" + tag

def reserve_account_attempt(redis_client, budget_key: str) -> tuple[bool, int]:
    result = redis_client.eval(
        LUA_RESERVE_ATTEMPT, 1, budget_key,
        WINDOW_MS, MAX_ATTEMPTS
    )
    allowed, count, ttl_ms = map(int, result)

    if ttl_ms < 0:
        # Bản ghi không có TTL / vừa hết hạn bất thường:
        # không cấp phép KDF bằng một bộ đếm không đáng tin.
        # Báo lỗi hạ tầng và áp dụng fail-safe policy của dịch vụ.
        raise RuntimeError("Limiter state inconsistent")

    # count chỉ dành cho telemetry nội bộ; không gửi raw ra client.
    return allowed == 1, max(0, ttl_ms)
```

Ví dụ sử dụng với luồng đăng nhập **ở mức khái niệm**:

```python
def login_handler(login_name: str, password: str, dependencies):
    # 1. Validate kích thước và source/global gate trước lookup.
    dependencies.validate_request(login_name, password)
    dependencies.enforce_source_and_global_limits()

    # 2. Identity lookup và canonicalization do hệ thống định nghĩa.
    resolved = dependencies.lookup_identity(login_name)
    normalized = dependencies.canonicalize_login(login_name)

    budget_key = opaque_account_budget_key(
        resolved_account_id=resolved.account_id if resolved else None,
        normalized_login=normalized,
        limiter_key_secret=dependencies.limiter_key_secret,
        tenant_id=dependencies.trusted_tenant_id,
    )

    # 3. Reserve nguyên tử trước password KDF.
    # Redis lỗi phải theo fail-safe policy rõ, không tự cho vô hạn.
    allowed, retry_ms = reserve_account_attempt(
        dependencies.redis, budget_key
    )
    if not allowed:
        return dependencies.generic_throttled_response(retry_ms)

    # 4. Giới hạn KDF concurrency và validate verifier cost.
    # Nhánh unknown account phải có chính sách chống enumeration.
    verified = dependencies.verify_under_kdf_budget(
        resolved, password
    )
    if not verified:
        dependencies.record_failed_attempt(resolved)
        return dependencies.generic_auth_failure()

    # 5. Mật khẩu đúng chưa phải là hoàn tất MFA.
    return dependencies.continue_mfa_and_risk_checks(resolved)
```

**Các hàm `dependencies.*` là pseudocode**, không tồn tại trong thư viện Redis. Mục tiêu là làm rõ **thứ tự điều tiết → lookup → reserve → KDF → MFA**, không đưa ra một HTTP server có thể copy nguyên vẹn vào production.

### Những yêu cầu còn thiếu trong ví dụ

- Phải có **source/global gate** dùng store phân tán hoặc cơ chế tương đương trước khi tạo key unknown-account.
- Nên có **cơ chế nhận diện account qua mọi alias** và quy tắc canonicalization thống nhất.
- Đối với key unknown-account, cần hạn chế số key được tạo nhằm chống **Redis memory exhaustion**.
- Cần có **KDF concurrency/semaphore** độc lập, không chỉ account limit.
- Xử lý `PTTL=-1/-2`, Redis reconnect, failover, timeout và key eviction theo chính sách fail-safe.
- Cần lựa chọn phản hồi và thời gian cho unknown account sao cho không tạo enumeration dễ khai thác.
- Nếu dùng Redis Cluster, scripts nhiều khóa cần tuân thủ slot constraints; ví dụ chỉ dùng **một key** mỗi lần.
- Các giá trị `WINDOW_MS`, `MAX_ATTEMPTS` chỉ minh họa; phải kiểm thử/benchmark và phê duyệt trước production.
- Không ghi key HMAC, email hay login raw vào metric labels hoặc log phân phối rộng.
- Request bị từ chối do quota không chạy KDF, nhưng có thể cần thống kê riêng, cơ chế giải thích và khôi phục cho người dùng thực.

### Tại sao dùng HMAC tạo tên key?

Tên Redis key có thể lộ qua backup, telemetry hoặc công cụ vận hành. Nếu tên key là `auth:rl:victim@example.test`, một nhân viên hoặc hệ thống phụ có quyền xem cache có thể đọc danh sách tài khoản đang bị thử đăng nhập.

HMAC với khóa riêng làm key trở nên khó ánh xạ sang account/email nếu không có bí mật. Tuy nhiên, nó **không phải kiểm soát truy cập thay thế**: Redis vẫn phải có TLS, authentication, quyền hạn và retention; HMAC key cũng cần quản lý/rotation an toàn. Việc đổi khóa HMAC có thể làm ngân sách đang dùng được cấp lại, cần tính trong rollout.

## 11. Chống account lockout DoS

Một vấn đề kinh điển của rate limit theo tài khoản là đối phương **biết username nạn nhân** và cố tình gửi nhiều mật khẩu sai. Nếu server khóa tài khoản trong nhiều ngày, đối phương có thể ngăn nạn nhân đăng nhập dù chưa biết mật khẩu.

Các cách giảm rủi ro:

1. **Ưu tiên điều tiết ngắn hạn hoặc giảm tốc**, thay vì lock vĩnh viễn do số lần thử sai.
2. Xem xét **step-up mạnh** khi rủi ro cao: passkey, MFA đã đăng ký hoặc quy trình khôi phục đã được bảo vệ. Không dùng CAPTCHA như bằng chứng duy nhất về danh tính.
3. Cho người dùng xem/nhận **security notification về hoạt động bất thường**, nhưng giới hạn spam và không yêu cầu họ nhấp link đáng ngờ.
4. Phân biệt nguồn tấn công đã biết và request từ phiên/thiết bị được tin cậy, nhưng không tạo ngoại lệ yếu mà kẻ tấn công dễ giả.
5. Có **kênh hỗ trợ/khôi phục an toàn** cho tài khoản thật bị ảnh hưởng, với quy trình kiểm tra quyền độc lập.
6. Đặt ngân sách theo nhiều chiều, để nguồn gây chiến dịch bị giới hạn trước khi có thể khóa nhiều tài khoản.
7. Với tài khoản đặc quyền, sử dụng chính sách xác thực mạnh hơn và giám sát; không mặc định hard-lock khiến tài khoản khẩn cấp không thể vận hành.

**Không công khai reset hoặc “mở khóa” chỉ dựa vào việc biết email.** Nếu một endpoint cho xóa bộ đếm account limit không có xác thực, đối phương có thể mở lại chính ngân sách đang chặn họ.

Tương tự, không gửi link có quyền đổi mật khẩu chỉ vì account bị throttled. Account limit là **dấu hiệu số lần thử**, không chứng minh chủ tài khoản đã yêu cầu khôi phục.

## 12. User enumeration: lỗi nội dung, mã HTTP và timing

Phản hồi “Tài khoản này đang bị giới hạn sau 8 lần thử” chỉ xuất hiện với username tồn tại có thể cho kẻ tấn công biết account đó có thật. Cần cân nhắc:

- Với login sai, dùng thông điệp **không tiết lộ mật khẩu sai hay tài khoản không tồn tại**.
- Tránh body, response size hoặc status phân biệt rõ giữa account không tồn tại và tồn tại, khi mô hình rủi ro yêu cầu che giấu.
- Không dùng thông tin trong response để công bố **chính xác ngưỡng, failed count hay thời điểm khóa của nạn nhân**, nếu nó hỗ trợ enumeration/abuse.
- Đo latency của nhánh account tồn tại chạy Argon2id và nhánh unknown không chạy KDF.
- Nếu dùng dummy hash để giảm chênh lệch, phải áp dụng source/global gate và **KDF concurrency limit**; không chạy Argon2id vô hạn cho username ngẫu nhiên chỉ để “bằng thời gian”.
- Với API HTTP, `429 Too Many Requests` và `Retry-After` có thể hữu ích, nhưng **chỉ có lợi khi áp dụng nhất quán theo chính sách**; kết hợp với account-existence privacy thay vì công bố trạng thái account.

**Không có một công thức trả mã HTTP phù hợp mọi kiến trúc**. Một số dịch vụ cần công khai throttling rõ cho client hợp lệ, nhưng phải đánh giá nguy cơ enumeration và tránh để phản hồi chỉ khác với account thật. Nếu chọn generic failure cho login, vẫn ghi mã nội bộ `THROTTLED` để support và observability biết nguyên nhân.

### Timing-safe compare không đủ

`hmac.compare_digest` giúp so sánh derived key/token giảm rò rỉ theo nội dung, nhưng toàn bộ login vẫn có DB lookup, rate-limit store, KDF, MFA và session issuance. Chênh lệch thời gian có thể đến từ bất kỳ bước nào.

Phải kiểm thử **end-to-end**, không chỉ kiểm tra phép so sánh digest cục bộ.

## 13. Rate limit và password KDF: quản lý sức chứa

Giả sử mỗi request login hợp lệ về định dạng chạy Argon2id. Có hai ngân sách khác nhau:

- **Ngân sách an ninh:** một account được phép thử bao nhiêu mật khẩu trong khoảng thời gian?
- **Ngân sách tài nguyên:** có thể chạy bao nhiêu KDF cùng lúc mà không cạn RAM/CPU hay làm p99 quá cao?

Nếu Argon2id sử dụng 64 MiB và hạ tầng dành 512 MiB cho các tác vụ KDF (chỉ là ví dụ), một phép chia giản lược gợi ý không thể chạy số lượng rất lớn cùng lúc. Tuy nhiên, giới hạn thực tế phải trừ **runtime overhead, DB, cache, safety margin** và khả năng tăng thời gian xử lý khi CPU tranh chấp. Đừng lấy `512/64=8` làm cấu hình production tự động.

### Các bước chọn capacity

1. Đo hash và verify **trên phần cứng production tương đương**, gồm p50/p95/p99 và RAM thực tế.
2. Thử tải login/register/change/reset đồng thời, vì chúng có thể dùng cùng worker/CPU pool.
3. Đặt **semaphore/queue hữu hạn** cho password KDF, không chỉ rate limit theo account.
4. Xác định hành vi **khi quá tải**: từ chối sớm, trả thông báo retry phù hợp, không thả request chờ vô hạn.
5. Theo dõi timeouts, queue depth, KDF in-flight, RSS, CPU, lỗi từ limiter store và tỷ lệ login thành công.
6. Khi tăng work factor, xem lại capacity và account quota. Tăng `m` hoặc `iterations` có thể làm dịch vụ cần ít phép verify đồng thời hơn.

Đối với bcrypt, cost tăng gần theo `2^cost` nên mỗi mức cost cao hơn có thể tăng tải CPU mạnh. PBKDF2 tăng CPU theo `iterations`. Scrypt và Argon2id còn có ngân sách RAM. **Rate limit không thay thế validate cost của record**: một hash metadata bị sửa thành `m` quá lớn có thể DoS chỉ với một lần verify được admission.

## 14. Rate limit ở MFA, reset và recovery có gì khác?

Những đường xác thực khác nhau có **phạm vi bí mật và khả năng lạm dụng khác nhau**:

| Luồng | Loại thử đoán | Bộ đếm/cơ chế cần cân nhắc |
| --- | --- | --- |
| Password login | Mật khẩu người dùng | Account attempts + source/global + KDF concurrency |
| TOTP/OTP verify | Mã ngắn, có hạn dùng | Account + challenge/session, giới hạn tổng lần thử, chống replay |
| Recovery code | Mã dự phòng một lần, entropy cao | Account + recovery flow + source, atomic consume |
| Forgot-password request | Gửi liên kết hoặc email reset | Account/đích liên hệ + source + chống mail bombing/enumeration |
| Reset-token verification | Token một lần | Flow/token attempt budget, TTL, tiêu thụ nguyên tử |
| Password change | Mật khẩu cũ/step-up và tạo hash mới | Rate limit thao tác nhạy cảm + KDF budget, CSRF protection |
| Đăng ký | Tạo hash mới, email/challenge | Source/global KDF budget và chống tạo tài khoản hàng loạt |

**Không dùng chung một counter duy nhất** cho mọi loại thao tác nếu một cuộc tấn công ở forgot-password có thể khiến người dùng bị khóa khỏi login hợp lệ. Có thể chia quota theo `purpose` và giữ một lớp **abuse risk tổng hợp** cho toàn tài khoản.

Mỗi loại bí mật có thể yêu cầu giới hạn khác nhau. Recovery code CSPRNG đủ dài không có cùng không gian ứng viên như OTP 6 chữ số; password KDF cũng khác digest của token ngẫu nhiên 256 bit.

### Không để recovery trở thành đường bypass quota

Nếu nạn nhân đang bị throttled và ứng dụng tự cho phép “đăng nhập bằng email reset” không có rate limit, đối phương có thể chuyển sang lạm dụng email và đường khôi phục. Luồng recovery phải có **chính sách xác thực, chống enumeration và rate limit riêng**, nhưng vẫn cho người dùng bị khóa nhầm một cách phục hồi an toàn.

## 15. Lỗi hạ tầng limiter: fail open hay fail closed?

Giới hạn đăng nhập thường nằm trong Redis hoặc một dịch vụ điều tiết. Điều gì xảy ra nếu Redis timeout?

**Fail open vô điều kiện** (`limiter unavailable -> allow all`) tạo cửa sổ cho brute force và tấn công KDF DoS. **Fail closed vô điều kiện** (`limiter unavailable -> deny all`) bảo vệ quota nhưng có thể gây mất khả năng đăng nhập ngay cả cho người dùng hợp lệ.

Không có lựa chọn tuyệt đối cho mọi dịch vụ. Cần **chính sách rủi ro đã phê duyệt** và tuyến vận hành:

- Với hành động nhạy cảm hoặc rủi ro cao, ưu tiên **không cấp phép xác thực nếu không đủ bảo vệ**.
- Có thể triển khai **local emergency source/global limiter** và trần KDF concurrency rất chặt trong outage, nhưng không coi nó tương đương account limit phân tán; ghi nhận chế độ degraded và có thời hạn.
- Dùng monitoring và alert cho Redis timeout, eviction, PTTL bất thường, lỗi script, replication/failover.
- Không reset mọi bộ đếm mỗi khi một instance khởi động lại.
- Khi failover, đánh giá tính nhất quán và nguy cơ mất các cập nhật mới; một Redis Lua atomic trên node đang chạy **không đồng nghĩa** hệ thống có consistency tuyệt đối qua mọi failover.
- Đừng đưa mật khẩu, raw username hoặc toàn bộ counter keys vào log sự cố.

Cấu hình limiter là một phần của **an ninh hệ thống xác thực**, phải được review/rollout/canary và có kế hoạch rollback như code authentication.

## 16. Chính sách ngưỡng và UX

Một bộ số như “5 lần sai rồi khóa 15 phút” nghe dễ hiểu, nhưng có thể làm người dùng thật mất quyền truy cập vì typo, password manager chưa cập nhật hoặc kẻ tấn công cố gây lockout.

Một cách tiếp cận thực tế là phân tầng:

| Mức rủi ro | Tín hiệu ví dụ | Biện pháp |
| --- | --- | --- |
| Thấp | Vài lần thử trong mức sử dụng bình thường | Cho verify, ghi telemetry tối thiểu |
| Vừa | Nhiều lần thử trong cửa sổ, nguồn lạ | Chậm lại/throttling, cảnh báo nếu cần |
| Cao | Nhiều nguồn cùng tấn công một account | Điều tiết account nghiêm hơn, step-up/hỗ trợ |
| Diện rộng | Một nguồn/chiến dịch nhắm hàng nghìn account | Source/global controls, phân tích bot/spraying |
| Khẩn cấp | KDF CPU/RAM hoặc limiter store quá tải | Reject sớm, backpressure, chế độ an ninh dự phòng |

**Không nhất thiết công khai tất cả ngưỡng cho client**, nhưng người dùng hợp lệ nên có thông điệp dễ hiểu và đường hỗ trợ. Một ví dụ:

> “Hiện chưa thể xử lý thêm yêu cầu đăng nhập. Vui lòng thử lại sau hoặc sử dụng tùy chọn xác minh/khôi phục chính thức nếu cần.”

Nếu dùng `Retry-After`, chỉ cung cấp giá trị phù hợp chính sách và không tiết lộ trạng thái nhạy cảm của một account qua sự khác biệt phản hồi. Đừng biến trang thông báo thành nơi cho kẻ tấn công kiểm tra “nạn nhân đã bị khóa chưa”.

### Hỗ trợ tài khoản đặc quyền

Tài khoản admin/break-glass cần chính sách đặc biệt để vừa chống brute force vừa đảm bảo khả năng ứng phó sự cố. Các biện pháp như **phương thức MFA mạnh, giới hạn nguồn đáng tin, quy trình khẩn cấp có audit và giám sát riêng** thường quan trọng hơn việc chỉ tăng số lần lockout. Không tạo một username bí mật có quyền bypass tất cả limiter.

## 17. Logging, metrics và phát hiện chiến dịch

Một limiter tốt cần có tín hiệu vận hành nhưng **không làm lộ định danh hoặc bí mật** qua monitoring.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `auth_attempts_total` | Tổng yêu cầu xác thực được tiếp nhận theo endpoint/loại |
| `auth_rate_limited_total` | Tổng request bị deny bởi account/source/global quota |
| `auth_kdf_inflight` | Số phép password KDF đang chạy |
| `auth_kdf_queue_depth` | Số yêu cầu đang đợi ngân sách KDF |
| `auth_verify_duration_seconds` | Phân phối thời gian verify theo thuật toán/work factor |
| `auth_limiter_error_total` | Lỗi Redis/script/timeout/TTL và failover |
| `auth_limiter_evictions_total` | Tình trạng key bị eviction do bộ nhớ |
| `auth_login_failure_total` | Thất bại có phân loại nội bộ và rate limit |
| `auth_password_spray_signals_total` | Số tín hiệu chiến dịch trên nhiều tài khoản |
| `auth_account_recovery_flow_total` | Mức sử dụng khôi phục hợp lệ và bất thường |
| `auth_throttling_false_positive_reports` | Phản ánh tác động UX/support |

**Metric labels nên là nhóm hữu hạn** như `dimension=account/source/global`, `algorithm=argon2id/bcrypt`, `outcome=throttled/allowed`, `tenant_tier` hoặc `region`. Không đưa email, account ID, IP chi tiết, password hoặc full Redis key làm **nhãn metrics**: vừa lộ PII vừa tạo high cardinality.

Security audit nội bộ có thể cần account/tenant pseudonym để liên kết sự kiện, nhưng phải kiểm soát quyền, retention, bảo vệ dữ liệu và không log mật khẩu hay password hash.

### Dấu hiệu đáng theo dõi

- Một tài khoản có nhiều request sai từ **nhiều nguồn độc lập**.
- Một nguồn thử nhiều tài khoản với **cùng vài mật khẩu phổ biến** (không ghi mật khẩu để làm metric; phát hiện bằng phương pháp phù hợp quyền riêng tư).
- Tỷ lệ account throttled tăng ngay sau một thay đổi config hoặc triển khai.
- Một nhóm account bị khóa liên tiếp bởi nguồn có dấu hiệu cố ý gây DoS.
- Redis mất TTL/evictions nhiều khiến số lần được phép đột ngột tăng.
- KDF saturation dù rate limit tài khoản không bị chạm: có thể là tấn công phân tán qua nhiều account.

## 18. Ma trận kiểm thử rate limit theo tài khoản

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Cùng account thử lần 1 đến ngưỡng | Các lần trong quota được nhận |
| Lần tiếp theo vượt ngưỡng | Bị điều tiết **trước password KDF** |
| Request trong cửa sổ từ nhiều IP khác nhau | Dùng **chung** ngân sách theo account |
| Cùng account qua email và username alias | Nếu ánh xạ cùng account, dùng cùng counter |
| Hai tài khoản khác nhau | Account quota độc lập, vẫn chịu source/global limits |
| Tài khoản không tồn tại | Không miễn hạn mức và không tạo enumeration rõ |
| Email/username khác chữ hoa/thường | Canonicalization đúng theo identity store |
| Input username rất dài/Unicode lạ | Validate trước khi tạo key; không gây cấp phát lớn |
| Hai request cùng lúc tranh slot cuối | Chỉ **một** request được admission |
| 100 request đồng thời khi counter thất bại còn 0 | Không 100 KDF cùng vượt gate |
| Instance A và B cùng xử lý account | Counter phân tán nhất quán |
| Request sau khi TTL hết | Cửa sổ mới theo đúng thuật toán |
| Request bị deny liên tục | Không kéo dài TTL vô hạn nếu chính sách không quy định |
| Key count còn nhưng mất TTL | Phát hiện trạng thái bất thường, alert/fail-safe |
| Redis bị eviction | Không cấp vô hạn quota mà không có giám sát/biện pháp dự phòng |
| Redis timeout/failover | Ứng dụng dùng chính sách degraded/fail-safe đã phê duyệt |
| Nhiều login thành công liên tiếp | Chính sách không bị bypass bằng reset counter tùy tiện |
| Account bị cố ý thử sai hàng loạt | Không lock vĩnh viễn; có recovery/step-up an toàn |
| Một IP sau NAT có nhiều người dùng | Chính sách source không khóa oan hàng loạt |
| Một nguồn thử 10.000 account mỗi account 1 lần | Source/global policy phát hiện spraying |
| Nhiều account khác nhau cùng chạy Argon2id | KDF concurrency/memory budget vẫn được bảo vệ |
| Argon2id hash cost metadata cực lớn | Chặn trước KDF dù account còn quota |
| Login sai với account tồn tại/không tồn tại | Không dễ rò qua HTTP/timing/throttling |
| Thay đổi password hoặc reset đang diễn ra | Quota theo flow, session, credential version nhất quán |
| OTP/MFA/recovery codes | Có quota riêng và atomic consume khi cần |
| Đổi tenant hoặc login alias | Không tạo bypass không chủ đích |
| Forwarded IP headers do client giả | Không tin header nếu không đi qua trusted proxy |
| Log và metrics | Không chứa password, raw identifier không cần thiết, hash hoặc secret |
| Load test có queue/throttling | p95/p99 và tỷ lệ từ chối nằm trong ngân sách vận hành |
| Kiểm thử sau deploy | Config version, canary và rollback có kiểm soát |

### Kiểm thử đua tranh và tải

Cần tách hai loại:

1. **Correctness/concurrency test:** gửi nhiều request giả tới Redis key có vài slot còn lại; đếm số kết quả `allowed`, kiểm tra không vượt quota.
2. **Capacity/load test:** đo tổng số phép KDF đồng thời, RSS/CPU, thời gian hàng đợi và thời gian trả response ở các mức tải đã cho phép.

Một concurrency test của Redis **không tự chứng minh** hệ thống không bị DoS. Một load test vài phút **không tự chứng minh** quota ổn định qua failover/restore. Cần kiểm thử từng lớp và ghi rõ giả định.

## 19. Các lỗi triển khai thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Chỉ limit theo IP | Botnet có thể phân tán nguồn và nhắm cùng account | Kết hợp per-account |
| Chỉ limit theo account | Password spraying trên nhiều account ít lần vẫn lọt | Kết hợp source/global |
| Key bằng username nhập thô | Alias/case khác nhau tạo ngân sách mới | Canonicalize và dùng account ID |
| Không rate limit unknown account | Có thể leak account enumeration và abuse lookup | Unknown/source/global budget nhất quán |
| Tạo Redis key cho username tùy ý không giới hạn | Memory/cardinality DoS | Source gate, input limit, TTL và memory policy |
| Counter để trong RAM từng instance | Load balancer giúp vượt hạn mức | Shared store/atomic limit |
| `GET` rồi `SET` | Race cho nhiều request vượt slot cuối | Lua/transaction/limiter atomic |
| Chỉ tăng counter sau verify sai | Burst đồng thời qua trước khi thấy failure | Admission counter trước KDF |
| Reset toàn bộ counter khi có một login đúng | Mất dấu abuse và tạo bypass khi có credential đúng | Phân biệt attempt vs failure risk |
| Khóa tài khoản vĩnh viễn sau 5 lần sai | Dễ bị kẻ khác gây lockout DoS | Điều tiết có hạn, step-up/recovery |
| Dùng `sleep()` trong hàng nghìn HTTP worker | Chiếm connection/worker, DoS | Reject/backpressure hoặc queue hữu hạn |
| Cho KDF chạy vô hạn vì mỗi account còn quota | Nhiều account vẫn làm cạn CPU/RAM | KDF concurrency limit toàn cục |
| Tin `X-Forwarded-For` client gửi | Giả nguồn và bypass rate limit | Trusted proxy configuration |
| Redis lỗi thì allow vô hạn | Cửa sổ brute force/DoS khi limiter down | Fail-safe/degraded policy |
| Redis key eviction không được giám sát | Counter biến mất, cấp lại quota | Alert/điều chỉnh memory & store |
| Trả account-specific lockout message | User enumeration | Phản hồi thống nhất theo threat model |
| Gắn account/email/IP làm Prometheus label | Lộ PII và high cardinality | Dùng dimension/outcome hữu hạn |
| Chỉ đo trung bình verify | p99/queue/memory pressure không được phát hiện | Benchmark đuôi phân phối và load |
| Coi rate limit là giải pháp chống offline brute force | Đối phương không gọi API khi đã có DB dump | Password KDF + salt + password policy |

## 20. Bài tập tình huống

Một dịch vụ dùng Argon2id để lưu mật khẩu, mỗi lần verify tốn lượng RAM đáng kể. Dịch vụ có 6 instance và người dùng có thể đăng nhập bằng username hoặc email.

Nhóm vận hành đang xem xét ba phương án:

- **A:** mỗi instance chỉ giữ counter IP trong RAM; 20 request/IP trong 5 phút.
- **B:** một Redis counter theo **raw email string**, chỉ tăng khi verify mật khẩu sai; lock tài khoản 24 giờ khi quá 5 lần sai.
- **C:** bộ đếm admission **atomic theo account ID sau alias resolution**, source/global budgets trước lookup, KDF concurrency limit, failure-risk telemetry và cơ chế phục hồi có xác thực.

### Câu hỏi 1. Vì sao A có thể bị vượt qua dễ dàng?

**Gợi ý:** Request trải trên nhiều IP và 6 instance có các ngân sách không đồng bộ; một account có thể nhận tổng số request rất lớn dù từng IP/instance chưa vượt limit.

### Câu hỏi 2. B có những lỗi nào?

**Gợi ý:** Raw email dễ tạo nhiều key qua alias/case; tăng sau khi verify không chặn burst KDF đồng thời; lock 24 giờ dễ bị kẻ tấn công kích hoạt để khóa nạn nhân.

### Câu hỏi 3. Vì sao C cần cả source và account limiter?

**Gợi ý:** Account limiter chặn nhiều nguồn dồn vào một đích; source/global limiter chặn một chiến dịch thử trên nhiều tài khoản và bảo vệ tài nguyên trước lookup.

### Câu hỏi 4. Vì sao cần atomically increment trước KDF?

**Gợi ý:** Nếu hai request đọc cùng số counter trước khi ghi, cả hai có thể được cho phép. Atomic reservation bảo đảm slot cuối được phân bổ một lần, tránh burst qua gate.

### Câu hỏi 5. Nếu 500 request vào 500 tài khoản hợp lệ, mỗi tài khoản mới một lần, account limit có ngăn KDF memory pressure không?

**Gợi ý:** Không. Mọi account đều còn quota, nhưng tổng 500 phép Argon2id có thể cạn RAM. Cần KDF concurrency và global capacity limit.

### Câu hỏi 6. Nếu Redis bị lỗi, có thể `catch Exception: return allowed` không?

**Gợi ý:** Không nên fail open vô hạn. Cần chính sách fail-safe/degraded được phê duyệt, alert và trần KDF chặt, cân bằng an ninh với khả năng phục vụ.

### Câu hỏi 7. Vì sao không nhất thiết reset attempt counter sau mật khẩu đúng?

**Gợi ý:** Attempt counter giới hạn công việc server đã tiếp nhận trong cửa sổ và phát hiện burst. Reset mù quáng có thể phá ngân sách, nhất là nếu đối phương có cặp credential đúng.

### Câu hỏi 8. Nếu database password hash bị sao chép, liệu Redis account limiter có ngăn kẻ tấn công thử trên GPU riêng?

**Gợi ý:** Không. Đó là offline guessing; cần Argon2id/scrypt/bcrypt/PBKDF2 phù hợp, salt riêng, mật khẩu mạnh và bảo vệ database.

## 21. Câu hỏi tự kiểm tra

**1. Rate limit theo tài khoản chống kiểu tấn công nào?**  
Chủ yếu giới hạn online guessing nhiều lần vào cùng một tài khoản, kể cả khi các request đến từ nhiều IP.

**2. Rate limit theo IP có thay thế per-account không?**  
Không. IP có thể thay đổi/phân tán hoặc dùng chung qua NAT. Hai chiều cần phối hợp.

**3. Key của per-account limiter nên lấy từ đâu?**  
Từ account ID ổn định đã được server xác thực qua identity lookup; unknown account cần chính sách key riêng và source/global guard.

**4. Vì sao không nên dùng raw email trực tiếp làm Redis key?**  
Vì lộ thông tin định danh trong cache/backup và có thể tạo nhiều bucket cho alias/case khác nhau. Có thể dùng HMAC key với khóa riêng.

**5. Vì sao chỉ đếm lần sai sau verify dễ bị burst?**  
Nhiều request đồng thời có thể qua gate trước khi bất kỳ phép KDF nào hoàn thành và ghi failure. Admission phải cập nhật nguyên tử **trước** KDF.

**6. Một counter nguyên tử có đủ ngăn DoS trên Argon2id không?**  
Không. Nhiều tài khoản vẫn có thể dùng đồng thời lượng RAM lớn. Cần KDF concurrency limit và capacity planning.

**7. Hard lockout dài có nguy cơ gì?**  
Đối phương chỉ cần thử sai để khóa tài khoản người khác, gây từ chối dịch vụ.

**8. Tại sao unknown account cần rate limit?**  
Để chống flooding/lookup abuse và tránh việc “chỉ tài khoản thật mới bị limit” tạo tín hiệu account enumeration.

**9. `429` và `Retry-After` có luôn đúng cho mọi hệ thống đăng nhập không?**  
Không. Cần cân nhắc UX và nguy cơ enumeration; phản hồi phải nhất quán theo chính sách và không công khai trạng thái nhạy cảm của account.

**10. Rate limit có bảo vệ hash bị lộ khỏi đoán offline không?**  
Không. Đối phương tự kiểm tra ứng viên ngoài API; password KDF, salt và chất lượng mật khẩu mới là lớp phòng vệ cốt lõi.

## Ghi nhớ cốt lõi

**Rate limit theo tài khoản giới hạn tổng số lần thử mật khẩu online nhắm cùng một danh tính, bất kể nguồn IP.** Hãy chuẩn hóa định danh đúng theo identity store, gom alias về account ID, đặt **admission counter atomic trước KDF**, phối hợp source/global budget và KDF concurrency limit. Tránh khóa tài khoản vĩnh viễn vì có thể tạo DoS; chống user enumeration, kiểm tra tính nhất quán của limiter phân tán và xử lý outage theo fail-safe policy. **Rate limiting không thay thế Argon2id/scrypt/bcrypt/PBKDF2, salt hay work factor**, vì nó không thể ngăn đối phương đã có bản sao DB hash thử mật khẩu ngoại tuyến.

## Tài liệu tham khảo

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — đăng nhập, login throttling, account lockout, MFA và chống enumeration.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — password spraying, credential stuffing và các lớp phòng thủ kết hợp.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, work factor và migration.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html) — giới hạn tài nguyên, bảo vệ dịch vụ trước lưu lượng lạm dụng.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — chính sách giới hạn thử xác thực, authenticator management và các biện pháp liên quan.
- [Redis documentation — EVAL](https://redis.io/docs/latest/commands/eval/) — thực thi Lua script nguyên tử và các lưu ý của Redis.
- [Redis documentation — INCR](https://redis.io/docs/latest/commands/incr/) — bộ đếm nguyên tử và pattern rate limiting.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — đặc tính CPU/RAM của Argon2id trong password hashing.
