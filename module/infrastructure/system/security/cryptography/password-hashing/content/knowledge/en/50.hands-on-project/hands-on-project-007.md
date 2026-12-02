# Thiết lập rate limiting

## Mục tiêu dự án

Trong dự án thực hành này, bạn sẽ xây dựng lớp rate limiting cho dịch vụ đăng nhập dùng password hashing. Mục tiêu là hạn chế việc đoán mật khẩu trực tuyến, giảm nguy cơ kẻ tấn công làm cạn CPU và bộ nhớ bằng cách gửi hàng loạt yêu cầu xác minh Argon2id, đồng thời giữ cho người dùng hợp lệ có thể đăng nhập.

Bạn sẽ thiết kế giới hạn theo nhiều chiều, lưu bộ đếm dùng chung giữa các instance, trả phản hồi an toàn, ghi nhận tín hiệu lạm dụng và kiểm thử cả tải bình thường lẫn tải tấn công. Dự án cũng mở rộng nguyên tắc này sang endpoint yêu cầu reset mật khẩu.

Rate limiting bảo vệ các endpoint trực tuyến. Nó không làm chậm việc dò đoán ngoại tuyến trên bản sao cơ sở dữ liệu password hash đã bị đánh cắp. Muốn chống tình huống đó, hệ thống vẫn phải dùng password hashing chuyên dụng với salt riêng và chi phí phù hợp, bảo vệ kho hash và bản sao lưu, đồng thời xử lý sự cố khi có dấu hiệu lộ dữ liệu.

## Bối cảnh và yêu cầu

Giả sử bạn phụ trách dịch vụ xác thực cho một ứng dụng có nhiều instance chạy sau load balancer. Mật khẩu được xác minh bằng thư viện Argon2id với tham số đã benchmark. Mỗi lần xác minh có thể tiêu thụ đáng kể CPU và bộ nhớ, vì vậy một bot gửi hàng nghìn request có thể gây quá tải ngay cả khi không đoán đúng mật khẩu.

Phiên bản đầu của ứng dụng chỉ giới hạn số lần đăng nhập theo địa chỉ IP. Qua kiểm thử, nhóm phát hiện các điểm yếu:

- Một IP dùng chung có thể đại diện cho nhiều nhân viên hợp lệ, nên giới hạn quá thấp làm ảnh hưởng cả văn phòng.
- Bot có thể phân tán request qua nhiều IP để né giới hạn.
- Nếu chỉ giới hạn theo tài khoản, kẻ tấn công có thể cố ý làm cạn lượt của người dùng khác và gây từ chối dịch vụ.
- Bộ đếm nằm trong bộ nhớ từng instance không có tác dụng nhất quán khi request được phân phối qua nhiều máy.
- Nếu chỉ đếm lần đăng nhập sai sau khi verify, kẻ tấn công vẫn có thể buộc máy chủ chạy password hashing rất nhiều lần.
- Nếu trả thông báo riêng cho tài khoản bị giới hạn hoặc không tồn tại, endpoint có thể để lộ thông tin tài khoản.

Hệ thống mới cần đáp ứng các yêu cầu:

1. Áp dụng giới hạn trước thao tác password verification tốn tài nguyên.
2. Kết hợp nhiều chiều: định danh tài khoản đã chuẩn hóa, IP hoặc mạng nguồn, và giới hạn tổng thể của dịch vụ.
3. Dùng kho đếm dùng chung và thao tác cập nhật nguyên tử giữa nhiều instance.
4. Tránh khóa cứng tài khoản chỉ vì có nhiều lần đăng nhập sai.
5. Không tiết lộ tài khoản tồn tại hay không qua nội dung phản hồi.
6. Có giới hạn đồng thời và bảo vệ hàng đợi để kiểm soát CPU, bộ nhớ của Argon2id.
7. Có metric, log và cảnh báo không chứa mật khẩu, hash hoặc token.
8. Có thể điều chỉnh ngưỡng dựa trên benchmark và lưu lượng thực tế.

## Kiến trúc đề xuất

Mỗi request đăng nhập đi qua các bước sau:

~~~mermaid
flowchart TD
    A[Nhận request đăng nhập] --> B[Kiểm tra định dạng và chuẩn hóa định danh]
    B --> C[Tạo khóa định danh giả danh và khóa IP]
    C --> D[Kiểm tra các token bucket dùng chung]
    D -->|Bị giới hạn| E[Trả phản hồi chung và Retry-After]
    D -->|Được phép| F[Kiểm tra giới hạn concurrency]
    F -->|Quá tải| G[Phản hồi tạm thời và không xếp hàng vô hạn]
    F -->|Còn chỗ| H[Tra cứu tài khoản]
    H --> I[Xác minh hash hoặc hash giả]
    I --> J{Thông tin hợp lệ?}
    J -->|Không| K[Ghi nhận thất bại và tín hiệu rủi ro]
    J -->|Có| L[Kiểm tra MFA và trạng thái tài khoản]
    L --> M[Cấp phiên]
    K --> N[Phản hồi đăng nhập chung]
    M --> O[Phản hồi thành công]
~~~

Rate limiter có thể được triển khai trong middleware của dịch vụ xác thực, nhưng bộ đếm phải nằm ở kho dùng chung như Redis hoặc một dịch vụ quota tương đương. Bộ đếm cục bộ trên từng instance chỉ nên dùng làm lớp bảo vệ bổ sung khi kho dùng chung tạm thời không khả dụng.

## Chọn thuật toán giới hạn

Rate limiter cần định nghĩa dung lượng cho phép, tốc độ phục hồi và cách xử lý khi vượt ngưỡng.

| Thuật toán | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| Fixed window counter | Đếm request trong từng cửa sổ thời gian cố định | Dễ triển khai, ít dữ liệu | Có thể tạo burst ở ranh giới hai cửa sổ |
| Sliding window log | Lưu thời điểm từng request trong một cửa sổ trượt | Chính xác theo cửa sổ | Tốn bộ nhớ và thao tác hơn khi lưu lượng cao |
| Sliding window counter | Kết hợp cửa sổ hiện tại và cửa sổ trước | Gần đúng cửa sổ trượt, tiết kiệm hơn log | Là phép xấp xỉ, cần hiểu cách tính |
| Token bucket | Token được nạp lại theo thời gian; mỗi request tiêu thụ token | Cho phép burst có giới hạn và kiểm soát tốc độ trung bình | Cần xử lý thời gian và cập nhật trạng thái nguyên tử |
| Leaky bucket | Request được xử lý theo tốc độ đầu ra ổn định | Làm phẳng lưu lượng | Có thể tăng độ trễ nếu hàng đợi không được giới hạn |

Trong bài thực hành, dùng token bucket cho giới hạn theo định danh và IP. Dùng giới hạn concurrency riêng cho thao tác password verification vì token bucket kiểm soát tốc độ đến, nhưng không trực tiếp giới hạn số phép tính đang chạy cùng lúc.

## Thiết kế các chiều giới hạn

Không có một ngưỡng duy nhất phù hợp cho mọi dịch vụ. Hãy kết hợp các chiều sau:

| Chiều | Khóa gợi ý | Mục đích | Rủi ro khi cấu hình sai |
|---|---|---|---|
| Định danh tài khoản | HMAC của định danh đã chuẩn hóa | Hạn chế thử nhiều mật khẩu vào một tài khoản | Có thể bị lợi dụng để làm phiền hoặc gây từ chối dịch vụ cho tài khoản |
| IP hoặc mạng nguồn | HMAC của IP hoặc prefix mạng theo chính sách | Hạn chế bot từ một nguồn | NAT, proxy doanh nghiệp hoặc mạng di động có thể gom nhiều người dùng |
| Thiết bị hoặc tín hiệu rủi ro | ID thiết bị giả danh, cookie rủi ro hoặc tín hiệu chống bot | Bổ sung ngữ cảnh khi có thể tin cậy | Dễ ảnh hưởng người dùng đổi thiết bị hoặc xóa cookie |
| Toàn dịch vụ | Một hoặc nhiều bucket tổng hợp | Bảo vệ năng lực hệ thống và nhà cung cấp | Ngưỡng quá thấp có thể gây gián đoạn diện rộng |
| Concurrency | Semaphore hoặc worker pool có giới hạn | Giới hạn số phép xác minh hash đang chạy | Nếu không có timeout và giải phóng đúng cách, slot có thể bị giữ mãi |

Định danh dùng làm khóa phải được chuẩn hóa theo đúng quy tắc của hệ thống. Ví dụ, không tự ý xóa dấu chấm hoặc phần cộng thêm trong email nếu quy tắc định danh không quy định như vậy. Không đưa email hoặc tên đăng nhập dạng rõ vào Redis key, metric label hay log. Có thể dùng HMAC-SHA-256 với secret riêng để tạo khóa giả danh ổn định; cần quản lý và luân chuyển secret đó theo quy trình.

Với IP, hãy cân nhắc mạng IPv4/IPv6 và proxy tin cậy. Chỉ lấy địa chỉ client từ header forwarded do proxy đã cấu hình tin cậy ghi đè; không tin header do client gửi tùy ý. Có thể giới hạn theo IP chính xác và prefix mạng trong một số tình huống, nhưng phải kiểm tra tác động đến mạng dùng chung.

### Hai lớp đếm khác nhau

Để vừa bảo vệ tài nguyên vừa phát hiện hành vi đoán mật khẩu, tách hai loại tín hiệu:

**Lớp admission control:** tiêu thụ token trước khi tra cứu tài khoản và chạy password verification. Lớp này đếm mọi request hợp lệ về định dạng, bất kể kết quả đúng hay sai. Nó giúp giới hạn số phép tính tốn tài nguyên và giảm chênh lệch phản hồi giữa tài khoản có và không có.

**Lớp failure signal:** sau khi xác minh, ghi nhận kết quả sai theo định danh và các tín hiệu nguồn. Lớp này phục vụ phát hiện hành vi thử nhiều mật khẩu, tăng yêu cầu CAPTCHA hoặc xác minh bổ sung, và đưa sự kiện vào hệ thống phát hiện gian lận. Không dùng bộ đếm này để khóa vĩnh viễn tài khoản chỉ vì người khác liên tục gửi mật khẩu sai.

Nếu đăng nhập thành công, có thể xóa hoặc giảm bộ đếm thất bại theo chính sách. Tuy nhiên, admission bucket vẫn tuân theo tốc độ nạp token của nó để bảo vệ năng lực xử lý. Thành công không nên tự động xóa dấu hiệu rủi ro từ các nguồn khác.

### Phản ứng theo từng chiều

Không phải bucket nào hết token cũng nên tạo cùng một hành động:

| Chiều vượt ngưỡng | Phản ứng đề xuất |
|---|---|
| IP hoặc prefix mạng | Tạm giới hạn request từ nguồn đó; nếu có nhiều người dùng hợp lệ sau NAT, chuyển sang challenge hoặc điều chỉnh ngưỡng theo tín hiệu rủi ro |
| Toàn dịch vụ | Load shed hoặc trả phản hồi tạm thời để giữ dịch vụ ổn định; không cố chạy thêm phép verify khi đã vượt ngân sách |
| Concurrency | Từ chối nhanh hoặc chờ trong hàng đợi rất ngắn có giới hạn; giải phóng slot sau mọi nhánh xử lý |
| Định danh tài khoản | Tăng mức rủi ro, yêu cầu challenge/MFA phù hợp hoặc áp dụng delay ngắn có phục hồi; tránh khóa cứng chỉ dựa vào bucket này |

Bucket định danh vẫn giúp nhận ra việc thử nhiều mật khẩu vào cùng một mục tiêu, kể cả khi bot đổi IP. Tuy nhiên, nếu chỉ cần biết tên đăng nhập của nạn nhân để làm cạn bucket rồi chặn đăng nhập, bucket đó đã trở thành công cụ DoS. Vì vậy, hãy coi nó là tín hiệu để tăng xác minh và kết hợp với nguồn, thiết bị, lịch sử đăng nhập và failure signal. Chỉ hard reject theo account dimension khi có chính sách rủi ro được phê duyệt và vẫn còn con đường khôi phục đáng tin cậy cho người dùng hợp lệ.

## Bài thực hành 1: Xác định ngưỡng ban đầu

Trước khi cấu hình, đo chi phí của password verification trên môi trường staging có phần cứng và cấu hình gần với production.

Ghi lại:

- Độ trễ p50, p95 và p99 của verify.
- CPU và bộ nhớ tăng thêm khi có nhiều phép verify đồng thời.
- Số phép verify tối đa mà dịch vụ có thể chạy mà vẫn giữ SLO.
- Lưu lượng đăng nhập bình thường theo phút và theo giờ, bao gồm giờ cao điểm.
- Phân bố số người dùng sau cùng một IP, ví dụ văn phòng hoặc mạng di động.
- Tỷ lệ người dùng nhập sai mật khẩu trong tình huống bình thường.

Ví dụ cấu hình ban đầu để đưa vào lab:

| Bucket | Capacity (burst) | Refill | Ghi chú |
|---|---:|---:|---|
| Theo định danh | 5 token | 1 token mỗi 12 giây | Hạn chế thử dồn vào một định danh |
| Theo IP | 20 token | 1 token mỗi 3 giây | Cho phép một burst nhỏ từ một nguồn |
| Theo mạng nguồn | Theo benchmark | Theo benchmark | Tăng khả năng phát hiện bot phân tán trong một dải mạng |
| Toàn dịch vụ | Theo năng lực đo được | Theo SLO | Ngăn tổng lưu lượng vượt ngân sách |
| Concurrency verify | Theo ngân sách CPU/RAM | Giải phóng sau verify | Không xếp hàng vô hạn |

Các con số trong bảng chỉ là điểm khởi đầu cho môi trường lab. Không sao chép nguyên xi vào production. Một tổ chức có mạng dùng chung, lưu lượng lớn hoặc yêu cầu độ sẵn sàng cao cần đo lại, chạy thử tải và điều chỉnh theo dữ liệu.

Đặt giới hạn tài khoản đủ để một người dùng hợp lệ có thể sửa lỗi nhập liệu. Khi có dấu hiệu thất bại lặp lại, ưu tiên challenge bổ sung hoặc thời gian chờ ngắn có thể phục hồi, thay vì khóa tài khoản lâu dài. Với IP dùng chung, tránh để một người dùng làm cạn toàn bộ quota của mọi người khác.

## Bài thực hành 2: Tạo khóa rate limit an toàn

Tạo khóa giả danh từ định danh đã chuẩn hóa. Ví dụ:

~~~text
normalized_id = normalize_identifier(input_identifier)
account_key = HMAC_SHA256(rate_limit_secret, normalized_id)

trusted_client_ip = resolve_client_ip_from_trusted_proxy_chain(request)
ip_key = HMAC_SHA256(rate_limit_secret, canonicalize_ip(trusted_client_ip))

keys = [
    "rl:login:account:" + account_key,
    "rl:login:ip:" + ip_key,
    "rl:login:global"
]
~~~

Secret dùng cho HMAC cần được lưu trong secret manager, không ghi vào mã nguồn hoặc log. Tách secret này khỏi pepper dùng trong password hashing; hai mục đích có vòng đời và phạm vi ảnh hưởng khác nhau.

Định danh không tồn tại vẫn tạo ra account key từ chính chuỗi người dùng nhập. Điều này giúp áp dụng cùng quy tắc rate limiting trước khi tra cứu tài khoản và giảm nguy cơ lộ tài khoản qua khác biệt phản hồi. Không đưa khóa HMAC vào nhãn metric có cardinality cao; dùng metric tổng hợp theo bucket hoặc loại sự kiện.

## Bài thực hành 3: Cài token bucket dùng Redis

Một token bucket lưu số token hiện có và thời điểm cập nhật gần nhất. Khi có request, hệ thống nạp lại token dựa trên thời gian trôi qua, giới hạn tối đa bằng capacity, rồi tiêu thụ một token nếu còn đủ.

Pseudocode:

~~~text
function take_token(bucket, now):
    elapsed = max(0, now - bucket.updated_at)
    bucket.tokens = min(
        bucket.capacity,
        bucket.tokens + elapsed * bucket.refill_per_second
    )
    bucket.updated_at = now

    if bucket.tokens >= 1:
        bucket.tokens = bucket.tokens - 1
        return ALLOWED
    else:
        retry_after = (1 - bucket.tokens) / bucket.refill_per_second
        return LIMITED(retry_after)
~~~

Trong môi trường nhiều instance, thao tác đọc, nạp token và ghi lại trạng thái phải nguyên tử. Nếu mỗi instance tự đọc rồi ghi, hai request đồng thời có thể cùng thấy một token và vượt giới hạn.

Bạn có thể dùng Redis Lua script để xử lý trạng thái bucket ở phía Redis. Ví dụ dưới đây minh họa một bucket; trong triển khai nhiều chiều, nên mở rộng thành một script kiểm tra toàn bộ bucket trong cùng thao tác nguyên tử hoặc dùng một primitive quota có cùng bảo đảm.

~~~lua
-- KEYS[1] = bucket key
-- ARGV[1] = capacity
-- ARGV[2] = refill tokens per second
-- ARGV[3] = request cost

local capacity = tonumber(ARGV[1])
local refill = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])

local t = redis.call("TIME")
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local values = redis.call("HMGET", KEYS[1], "tokens", "updated_at")

local tokens = tonumber(values[1]) or capacity
local updated_at = tonumber(values[2]) or now
if now < updated_at then
    now = updated_at
end

local elapsed = now - updated_at
tokens = math.min(capacity, tokens + elapsed * refill)

local allowed = 0
local retry_after = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
else
    retry_after = math.ceil((cost - tokens) / refill)
end

redis.call("HSET", KEYS[1], "tokens", tokens, "updated_at", now)
local ttl_ms = math.ceil((capacity / refill) * 2000)
redis.call("PEXPIRE", KEYS[1], ttl_ms)

return {allowed, math.floor(tokens * 100) / 100, retry_after}
~~~

Đoạn Lua là ví dụ cho một bucket và giả định capacity, refill, cost hợp lệ với refill lớn hơn 0. Trước khi dùng, hãy bổ sung kiểm tra tham số, xử lý lỗi Redis, giới hạn TTL và kiểm thử đồng thời. Nếu kiểm tra nhiều bucket bằng nhiều lệnh độc lập, một request có thể tiêu thụ token ở bucket thứ nhất rồi bị từ chối ở bucket thứ hai. Cách này bảo thủ nhưng làm quota không đồng bộ; một script nhiều khóa có thể kiểm tra tất cả trước rồi chỉ trừ token khi mọi bucket đều cho phép.

Với Redis Cluster, các khóa được xử lý trong cùng Lua script cần tương thích quy tắc hash slot của cluster. Có thể dùng hash tag cho các khóa thuộc một nhóm kiểm soát hoặc chọn dịch vụ quota hỗ trợ đa chiều. Cần cân nhắc tải lên một shard nếu mọi request đều đi qua cùng khóa global.

Không dùng đồng hồ client của từng instance làm nguồn thời gian cho bucket dùng chung. Ví dụ Lua lấy thời gian từ Redis để giảm sai lệch giữa các máy. Khi Redis không khả dụng, hành vi fail-open hay fail-closed phải được quyết định theo mức độ rủi ro và yêu cầu sẵn sàng; với endpoint xác minh mật khẩu tốn tài nguyên, nên có giới hạn cục bộ và concurrency guard làm lớp bảo vệ dự phòng, đồng thời cảnh báo ngay.

## Bài thực hành 4: Kết hợp bucket và giới hạn concurrency

Sau khi admission buckets cho phép request, dịch vụ cần lấy một slot từ worker pool hoặc semaphore dành cho password verification.

Ví dụ logic:

~~~text
if not distributed_rate_limit_allows(account_key, ip_key, global_key):
    return generic_limited_response()

slot = verify_semaphore.try_acquire(timeout = short_timeout)
if slot is unavailable:
    record_overload_signal()
    return temporary_overload_response()

try:
    account = lookup_account(normalized_identifier)
    if account exists:
        valid = password_hash_library.verify(
            submitted_password,
            account.password_hash
        )
    else:
        valid = verify_against_precomputed_dummy_hash(submitted_password)

    record_authentication_outcome(valid)
finally:
    verify_semaphore.release(slot)
~~~

Dummy hash giúp giảm khác biệt thời gian giữa tài khoản tồn tại và không tồn tại, nhưng phép verify giả cũng tiêu thụ tài nguyên. Chỉ thực hiện sau admission control và trong ngân sách concurrency. Hash giả cần cùng thuật toán và chi phí gần với cấu hình đang dùng; không dùng hash yếu hoặc một phép tính rẻ hơn rõ rệt.

Semaphore phải được giải phóng trong nhánh finally hoặc cơ chế tương đương để không giữ slot khi có exception hoặc timeout. Hàng đợi chờ slot phải có giới hạn và thời gian chờ ngắn. Hàng đợi vô hạn chỉ chuyển tấn công request flood thành tấn công làm cạn bộ nhớ.

Nếu service có nhiều loại hash với chi phí khác nhau, có thể phân nhóm worker hoặc ngân sách theo loại thuật toán để một số bản ghi legacy không chiếm toàn bộ năng lực. Cần đo thực tế trước khi áp dụng.

## Bài thực hành 5: Xử lý thất bại mà không khóa tài khoản

Sau khi verify trả về sai, ghi nhận failure signal theo định danh giả danh và nguồn. Tín hiệu này có thể kích hoạt:

- Tăng mức rủi ro cho request tiếp theo.
- Yêu cầu CAPTCHA hoặc challenge bổ sung khi có dấu hiệu tự động hóa.
- Yêu cầu MFA hoặc xác minh tăng cường nếu chính sách cho phép và người dùng đã đăng ký.
- Thời gian chờ tăng dần trong thời gian ngắn, có thể phục hồi tự động.
- Cảnh báo bảo mật khi có nhiều định danh bị thử từ cùng nguồn hoặc một định danh bị thử từ nhiều nguồn.

Không nên khóa cứng tài khoản chỉ dựa vào số lần nhập sai. Kẻ tấn công có thể gửi sai mật khẩu có chủ ý để khóa tài khoản nạn nhân. Nếu cần vô hiệu hóa tài khoản, phải có tín hiệu rủi ro đủ mạnh hoặc quyết định theo quy trình bảo mật.

Phản hồi cho người dùng nên tránh tiết lộ nguyên nhân nhạy cảm. Ví dụ, thông báo chung “Không thể đăng nhập bằng thông tin đã cung cấp. Hãy kiểm tra lại hoặc thử phương thức xác minh khác” ít tiết lộ hơn thông báo “Tài khoản này đang bị khóa do có 5 lần sai”.

Đối với request bị rate limit, có thể trả HTTP 429 và header Retry-After khi phù hợp. Nếu phản hồi có thể bị dùng để dò trạng thái tài khoản, hãy giữ nội dung và cấu trúc phản hồi nhất quán. Khi dịch vụ quá tải toàn cục, HTTP 503 có thể phù hợp hơn để biểu thị tình trạng tạm thời của dịch vụ. Không trả số lần thử còn lại hoặc thông tin bucket của một tài khoản cho client.

## Bài thực hành 6: Bảo vệ endpoint reset mật khẩu

Rate limit không chỉ áp dụng cho đăng nhập. Endpoint yêu cầu reset cũng có thể bị lạm dụng để gửi email hàng loạt, dò tài khoản hoặc tiêu thụ tài nguyên.

Thiết lập riêng các bucket cho:

- Định danh đã chuẩn hóa: giới hạn số yêu cầu reset cho cùng một địa chỉ, kể cả khi tài khoản không tồn tại.
- IP hoặc mạng nguồn: hạn chế bot gửi yêu cầu từ một nguồn.
- Toàn dịch vụ và nhà cung cấp email: bảo vệ hàng đợi, quota gửi thư và chi phí.
- Endpoint hoàn tất reset: giới hạn số lần thử token, đặc biệt nếu token là mã ngắn.

Token reset dài, ngẫu nhiên (ví dụ 32 byte từ CSPRNG) có entropy cao. Với token như vậy, rate limit vẫn hữu ích để giảm tải và phát hiện lạm dụng, nhưng không thay thế tính ngẫu nhiên và thời hạn. Nếu dùng OTP ngắn, cần giới hạn số lần thử nghiêm ngặt hơn vì không gian đoán nhỏ.

Không khóa tài khoản khi có nhiều yêu cầu reset. Trả cùng thông báo cho định danh có và không có tài khoản. Chỉ gửi liên kết đến email đã xác minh. GET mở trang reset không được tiêu thụ token; POST hoàn tất mới xác minh token và cập nhật password hash trong transaction.

## Bài thực hành 7: Quan sát và cảnh báo

Tạo dashboard cho các chỉ số sau:

| Metric | Nhãn hoặc chiều phân tích | Mục đích |
|---|---|---|
| auth_requests_total | outcome, environment, service | Theo dõi tổng request đăng nhập |
| auth_rate_limited_total | dimension: account/ip/global | Biết giới hạn nào đang kích hoạt |
| password_verify_duration_seconds | algorithm, result | Đo độ trễ xác minh |
| password_verify_inflight | service, instance | Theo dõi số phép verify đang chạy |
| password_verify_queue_depth | service | Phát hiện hàng đợi tăng bất thường |
| auth_failures_total | reason category, service | Phát hiện xu hướng đăng nhập sai |
| password_reset_requests_total | outcome | Theo dõi yêu cầu reset |
| rate_limiter_backend_errors_total | backend, operation | Phát hiện Redis hoặc dịch vụ quota lỗi |

Không dùng email, username, IP đầy đủ, token hoặc hash làm label metric vì cardinality cao và có thể làm lộ dữ liệu. Có thể dùng log bảo mật có kiểm soát để điều tra một sự kiện cụ thể; log vẫn không được chứa mật khẩu, hash, token hay secret.

Thiết lập cảnh báo khi:

- Tỷ lệ request bị giới hạn tăng đột biến so với đường cơ sở.
- Một nguồn thử nhiều định danh hoặc một định danh bị thử từ nhiều nguồn.
- CPU, bộ nhớ, số phép verify đồng thời hoặc queue depth tiến gần ngưỡng.
- Độ trễ verify p95/p99 vượt SLO.
- Redis hoặc backend quota lỗi, timeout hoặc tăng độ trễ.
- Tỷ lệ lỗi đăng nhập tăng đồng thời với số request reset tăng.

Mỗi cảnh báo cần có hướng dẫn xác minh, người nhận và bước giảm tác động. Không tự động khóa tài khoản hàng loạt chỉ dựa trên một metric rate limit.

## Bài thực hành 8: Kiểm thử

Tạo kiểm thử đơn vị cho token bucket và kiểm thử tích hợp với Redis dùng chung. Sau đó chạy kiểm thử tải trên staging với tài khoản giả lập.

| Ca kiểm thử | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| Burst trong capacity | Gửi request nhanh hơn refill nhưng không vượt capacity | Các request trong burst được cho phép |
| Vượt capacity | Gửi thêm request khi bucket hết token | Request bị giới hạn và có retry time hợp lý |
| Token nạp lại | Chờ một khoảng thời gian đã biết rồi gửi lại | Số token phục hồi theo refill rate, không vượt capacity |
| Hai instance cùng dùng Redis | Phân phối request đồng thời qua nhiều instance | Tổng số request được phép phù hợp với cùng một bucket |
| Account bucket | Gửi nhiều mật khẩu cho cùng định danh từ nhiều IP | Account dimension kích hoạt giới hạn |
| IP bucket | Gửi nhiều định danh từ cùng một nguồn | IP dimension kích hoạt giới hạn |
| Tài khoản không tồn tại | Gửi định danh không có trong cơ sở dữ liệu | Phản hồi không tiết lộ trạng thái tài khoản; admission limit vẫn hoạt động |
| Mạng dùng chung | Nhiều người dùng hợp lệ cùng IP đăng nhập | Giới hạn không làm gián đoạn hàng loạt; cần điều chỉnh theo lưu lượng |
| Bot phân tán | Gửi request từ nhiều nguồn vào cùng một định danh | Account bucket và failure signal phát hiện hoạt động |
| Concurrency saturation | Tạo nhiều request verify đồng thời | Số phép verify không vượt ngân sách; hàng đợi có giới hạn |
| Redis timeout | Làm backend quota chậm hoặc tạm mất kết nối trong staging | Fallback đúng chính sách, có cảnh báo, không tạo tải vô hạn |
| Reset flood | Gửi nhiều yêu cầu reset cùng định danh và nhiều IP | Giới hạn gửi; không khóa tài khoản; phản hồi chung |
| Token replay | Gửi lại cùng token reset | Chỉ một lần hoàn tất thành công |
| Đăng nhập thành công sau thất bại | Thử sai rồi đăng nhập đúng | Failure signal được xử lý theo chính sách; admission bucket vẫn nạp token bình thường |
| Đồng hồ lệch | Mô phỏng thời gian client lệch nhau | Bucket dùng nguồn thời gian dùng chung, không bị nạp token bất thường |

### Kiểm thử tải

Chạy ít nhất ba nhóm tải:

1. **Tải bình thường:** mô phỏng giờ cao điểm với tỷ lệ đúng/sai gần thực tế. Xác nhận p95/p99 và tỷ lệ giới hạn không gây cản trở người dùng hợp lệ.
2. **Tải burst:** gửi request ngắn hạn vượt tốc độ bình thường. Xác nhận token bucket hấp thụ burst trong capacity rồi giới hạn phần vượt.
3. **Tải đối kháng:** thử nhiều mật khẩu vào một tài khoản, nhiều tài khoản từ một IP và một tài khoản từ nhiều IP. Xác nhận các chiều giới hạn phối hợp và concurrency giữ CPU/RAM trong ngân sách.

Không chạy kiểm thử gây tải trên production nếu chưa có phê duyệt, cửa sổ thử nghiệm và giới hạn tác động. Dùng tài khoản, dữ liệu và nguồn tải được kiểm soát.

## Bài thực hành 9: Xử lý sự cố rate limiter

**Tình huống A — Người dùng hợp lệ bị giới hạn**

1. Kiểm tra dimension nào kích hoạt: account, IP, network, global hay concurrency.
2. Xác minh IP có phải NAT/proxy dùng chung và header forwarded có đến từ proxy tin cậy không.
3. So sánh ngưỡng với lưu lượng nền và tỷ lệ nhập sai bình thường.
4. Điều chỉnh bucket hoặc áp dụng challenge phù hợp theo phê duyệt; không tắt toàn bộ rate limiter.
5. Theo dõi tỷ lệ đăng nhập thành công và số request bị giới hạn sau điều chỉnh.

**Tình huống B — Bot phân tán vượt qua IP limit**

1. Tìm các định danh bị thử lặp lại từ nhiều nguồn bằng dữ liệu giả danh có kiểm soát.
2. Kiểm tra account bucket, failure signal, device/risk signal và tổng lưu lượng.
3. Tăng cường challenge hoặc giới hạn theo định danh trong thời gian ngắn nếu có căn cứ.
4. Bảo vệ năng lực verify bằng global rate limit và concurrency cap.
5. Lưu bằng chứng và rà soát ngưỡng sau khi sự kiện kết thúc.

**Tình huống C — Redis rate limiter không khả dụng**

1. Kiểm tra health, latency, connection pool, memory và lỗi script.
2. Xác định hệ thống đang fail-open hay fail-closed theo cấu hình đã phê duyệt.
3. Kích hoạt giới hạn cục bộ và concurrency cap nếu backend dùng chung không hoạt động.
4. Giảm tải hoặc tạm giới hạn lưu lượng nếu năng lực verify sắp vượt ngân sách.
5. Khôi phục backend, kiểm tra trạng thái bucket và xác nhận không có một lượng request tồn đọng được giải phóng cùng lúc.
6. Ghi nhận thời gian ảnh hưởng, số request bị từ chối và thay đổi cấu hình.

**Tình huống D — CPU hoặc bộ nhớ tăng cao**

1. Đối chiếu số request admitted, verify inflight, queue depth và độ trễ Argon2id.
2. Kiểm tra xem limiter có đặt sau bước verify hay không; nếu có, sửa thứ tự xử lý.
3. Giảm tốc độ admission hoặc concurrency theo runbook vận hành đã duyệt.
4. Kiểm tra request lặp, tài khoản không tồn tại và phép verify dummy có đang vượt ngân sách.
5. Chỉ thay đổi tham số Argon2id sau benchmark và đánh giá bảo mật; không hạ chi phí hash một cách tùy tiện để xử lý sự cố tải.

## Tiêu chí nghiệm thu dự án

Bạn hoàn thành dự án khi có thể chứng minh:

- Request được giới hạn trước khi chạy password verification.
- Bucket account, IP và global hoạt động nhất quán giữa ít nhất hai instance.
- Thao tác cập nhật token bucket không bị race condition.
- Concurrency và hàng đợi verify có giới hạn rõ ràng.
- Phản hồi không tiết lộ tài khoản tồn tại hay không.
- Người dùng hợp lệ sau NAT không bị ảnh hưởng quá mức trong tải bình thường.
- Nhiều IP không thể dễ dàng né giới hạn theo định danh.
- Thất bại lặp lại tạo tín hiệu rủi ro mà không tự động khóa tài khoản dài hạn.
- Endpoint reset có rate limit riêng và không để lộ token.
- Metric, log và cảnh báo không chứa mật khẩu, password hash, token hoặc secret.
- Có runbook xử lý Redis lỗi, bot phân tán, false positive và quá tải Argon2id.
- Ngưỡng cuối cùng có căn cứ từ benchmark và kiểm thử tải, không chỉ dựa vào con số mẫu.

## Sản phẩm cần bàn giao

Lưu các đầu ra sau trong workspace của dự án thực hành:

1. Sơ đồ kiến trúc rate limiter và vị trí của admission control, password verification, failure signal.
2. Bảng cấu hình bucket gồm capacity, refill rate, phạm vi áp dụng và lý do chọn ngưỡng.
3. Middleware hoặc module rate limiting dùng kho đếm dùng chung.
4. Cấu hình concurrency cap và giới hạn hàng đợi password verification.
5. Kiểm thử đơn vị, tích hợp đa instance và kiểm thử tải trên staging.
6. Dashboard hoặc bản mô tả metric, cảnh báo và ngưỡng vận hành.
7. Runbook xử lý Redis lỗi, false positive, bot phân tán và quá tải xác minh hash.
8. Báo cáo nghiệm thu ghi rõ số liệu benchmark, p95/p99, mức sử dụng CPU/RAM và các giới hạn còn tồn tại.

Không đưa thông tin định danh thật, mật khẩu, password hash hoặc secret vào tài liệu bàn giao. Dùng tài khoản và dữ liệu giả lập, đồng thời ghi rõ mọi ngưỡng minh họa cần được hiệu chỉnh trước khi áp dụng production.
