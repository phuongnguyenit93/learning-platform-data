# Đo hash version

## Mục tiêu

Sau bài này, bạn có thể xác định phiên bản chính sách băm đang được dùng để lưu mật khẩu, đo số lượng tài khoản theo từng phiên bản, theo dõi hiệu năng xác minh và đánh giá tiến độ nâng cấp hash. Bạn cũng biết cách thu thập số liệu mà không làm lộ mật khẩu hoặc dữ liệu xác thực.

## 1. “Phiên bản hash” gồm những gì?

Trong vận hành, cụm từ *hash version* thường bị dùng cho nhiều khái niệm khác nhau. Cần tách chúng ra để số liệu có ý nghĩa:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Thuật toán và định dạng | Cách tạo và biểu diễn hash | Argon2id, bcrypt, PBKDF2-HMAC-SHA-256 |
| Phiên bản thuật toán/biến thể | Phiên bản hoặc biến thể mà chuỗi hash ghi nhận | Argon2 `v=19`, bcrypt `$2b$` |
| Tham số tính toán | Mức chi phí cần thiết khi xác minh | Argon2 `m`, `t`, `p`; bcrypt `cost`; PBKDF2 số vòng lặp |
| Phiên bản chính sách của ứng dụng | Tập quy tắc mà hệ thống chủ động đặt tên và quản lý | `pwd-v1`, `pwd-v2`, `pwd-v3` |

Ví dụ, chuỗi Argon2id sau chứa tên thuật toán, phiên bản thuật toán và tham số:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

`v=19` là phiên bản thuật toán Argon2 được biểu diễn trong định dạng hash. Nó không tự động có nghĩa là chính sách của ứng dụng đang ở `pwd-v19`. Tương tự, chuỗi bcrypt có thể bắt đầu bằng `$2b$12$`; `$2b$` chỉ biến thể bcrypt, còn `12` là cost factor. Với PBKDF2, cách lưu thuật toán PRF, số vòng lặp, salt và độ dài đầu ra phụ thuộc định dạng mà ứng dụng sử dụng. Vì vậy, hệ thống thường cần một định dạng bao ngoài hoặc metadata để nhận diện đầy đủ.

Một **phiên bản chính sách** nên đại diện cho một cấu hình bất biến: thuật toán, biến thể, tham số, cách mã hóa và các quy tắc xác minh tương ứng. Khi cần thay đổi tham số, hãy tạo mã chính sách mới thay vì âm thầm thay đổi ý nghĩa của mã cũ. Ví dụ minh họa:

| Mã chính sách | Cấu hình được đăng ký |
|---|---|
| `pwd-v1` | PBKDF2-HMAC-SHA-256, số vòng lặp và độ dài đầu ra được cố định trong registry |
| `pwd-v2` | bcrypt, biến thể `$2b$`, cost được cố định trong registry |
| `pwd-v3` | Argon2id, phiên bản thuật toán 19, `m=65536 KiB`, `t=3`, `p=1` |

Các giá trị trong bảng chỉ minh họa cách đặt tên và quản lý cấu hình. Tham số triển khai thực tế phải được chọn bằng cách benchmark trên hạ tầng thật, dựa trên mục tiêu bảo mật, tải đăng nhập và giới hạn CPU/bộ nhớ. Không sao chép một bộ tham số mẫu vào production mà chưa đo tải.

## 2. Xây dựng inventory cho hash đang lưu

Muốn biết hệ thống còn bao nhiêu mật khẩu dùng chính sách cũ, trước hết cần một ảnh chụp inventory. Với mỗi bản ghi thông tin xác thực, hệ thống cần phân loại được:

- Chính sách hiện tại.
- Chính sách cũ vẫn còn được hỗ trợ xác minh.
- Định dạng không nhận diện được hoặc không hợp lệ.
- Bản ghi không có hash, đã vô hiệu hóa hoặc thuộc trạng thái không được tính vào mẫu số theo quy ước của hệ thống.

Nếu bảng thông tin xác thực đã có các cột metadata chuẩn hóa, có thể tổng hợp bằng truy vấn tương tự:

~~~sql
SELECT hash_scheme, hash_policy, COUNT(*) AS account_count
FROM user_credentials
WHERE password_hash IS NOT NULL
GROUP BY hash_scheme, hash_policy;
~~~

Tên bảng và cột ở đây là ví dụ. Chỉ dùng cách này khi metadata được cập nhật đồng thời với hash và có quy trình kiểm tra tính nhất quán. Nếu định dạng hash đã tự mô tả, hãy dùng parser của thư viện mật mã để đọc thuật toán và tham số, sau đó ánh xạ vào một registry chính sách được cho phép. Không phân loại bằng vài phép `substring` hoặc regex tự viết trên chuỗi hash: thay đổi định dạng có thể khiến hệ thống gán nhầm phiên bản.

Nếu cần lưu thêm `hash_policy` để truy vấn nhanh, hãy coi đó là metadata có kiểm soát. Khi tạo hash mới hoặc nâng cấp hash, cập nhật hash và metadata trong cùng transaction. Định kỳ đối chiếu metadata với kết quả phân tích định dạng hash để phát hiện dữ liệu lệch nhau. Với định dạng PBKDF2 tùy biến, metadata phải xác định rõ PRF, số vòng lặp, salt và độ dài đầu ra; không suy ra chính sách chỉ từ tên “PBKDF2”.

Inventory nên được tổng hợp định kỳ, chẳng hạn mỗi ngày, và lưu dưới dạng số đếm theo chính sách. Chỉ phát ra số liệu tổng hợp; không đưa chuỗi hash vào log, dashboard hay hệ thống metrics. Chuỗi hash là dữ liệu xác thực nhạy cảm vì kẻ tấn công có thể dùng nó để dò mật khẩu ngoại tuyến nếu lấy được.

## 3. Chọn số liệu cần theo dõi

Một dashboard hữu ích cần trả lời ba câu hỏi: còn bao nhiêu hash cũ, việc xác minh có ổn định không, và quá trình nâng cấp có tiến triển không?

| Số liệu | Loại | Cách dùng |
|---|---|---|
| Số tài khoản theo `hash_policy` | Gauge từ inventory | Đo quy mô của từng thế hệ hash tại một thời điểm |
| Lượt xác minh theo chính sách và kết quả | Counter | Biết chính sách cũ còn được dùng trong đăng nhập hay không |
| Thời gian xác minh và tạo hash | Histogram | Theo dõi p50, p95, p99 và phát hiện chi phí tăng bất thường |
| Lượt nâng cấp hash theo chính sách nguồn, đích và kết quả | Counter | Theo dõi số lần rehash thành công hoặc thất bại |
| Hash đang lưu thuộc định dạng không phân tích được | Gauge từ inventory | Đếm các bản ghi `unknown` tại thời điểm chụp |
| Lượt parser gặp lỗi khi xác minh | Counter theo loại lỗi | Phát hiện lỗi định dạng hoặc phiên bản chưa được hỗ trợ trong luồng đăng nhập |

Ví dụ tên metric theo phong cách Prometheus:

~~~text
password_hash_inventory{scheme="argon2id",policy="pwd-v3"} 82000
password_verify_total{policy="pwd-v2",result="success"} 1250
password_verify_duration_seconds_bucket{policy="pwd-v3",le="0.1"} 76000
password_hash_duration_seconds_bucket{policy="pwd-v3",le="0.1"} 76000
password_rehash_total{from_policy="pwd-v2",to_policy="pwd-v3",result="success"} 340
password_hash_parse_error_total{reason="unsupported_format"} 0
~~~

`password_hash_inventory` là gauge vì số bản ghi có thể tăng, giảm hoặc chuyển chính sách. Các counter ghi nhận sự kiện tích lũy. Chỉ dùng các nhãn có tập giá trị nhỏ và được kiểm soát, như tên thuật toán, mã chính sách và kết quả. Không dùng email, user ID, IP, salt, digest hoặc toàn bộ chuỗi hash làm nhãn; các giá trị đó tạo cardinality rất lớn và có thể làm lộ dữ liệu nhạy cảm.

Đo thời gian riêng cho thao tác `verify` và `hash`, vì hai thao tác có thể có đặc tính tải khác nhau. Theo dõi thêm CPU, bộ nhớ, độ dài hàng đợi và tỷ lệ timeout ở tầng dịch vụ xác thực. Với thuật toán tiêu tốn bộ nhớ như Argon2id hoặc scrypt, tăng số yêu cầu đồng thời có thể gây áp lực bộ nhớ dù thời gian của một lần xác minh riêng lẻ vẫn ổn định.

## 4. Đo tỷ lệ phiên bản và đọc kết quả

Giả sử inventory của một hệ thống có 100.000 tài khoản đủ điều kiện:

| Chính sách | Thuật toán | Số tài khoản | Tỷ lệ | Cần nâng cấp theo registry |
|---|---|---:|---:|---|
| `pwd-v3` | Argon2id | 82.000 | 82% | Không |
| `pwd-v2` | bcrypt | 14.500 | 14,5% | Có |
| `pwd-v1` | PBKDF2-HMAC-SHA-256 | 3.500 | 3,5% | Có |
| **Tổng** |  | **100.000** | **100%** |  |

Tỷ lệ của một chính sách được tính như sau:

\[
\text{Tỷ lệ chính sách} = \frac{\text{Số tài khoản dùng chính sách}}{\text{Tổng tài khoản có hash hợp lệ}} \times 100\%
\]

Trong ví dụ, 18% tài khoản vẫn dùng chính sách cũ. Đây là số lượng hash còn tồn tại, không phải số người dùng đang đăng nhập. Dashboard cần đặt cạnh inventory các counter xác minh theo chính sách để phân biệt hai tình huống: hash cũ vẫn còn trong cơ sở dữ liệu nhưng ít được dùng, hoặc hash cũ vẫn xuất hiện thường xuyên trong luồng đăng nhập.

Khi đọc dashboard, hãy kiểm tra cả số lượng tuyệt đối và tỷ lệ. Tỷ lệ hash hiện tại có thể giảm dù số tài khoản đã nâng cấp tăng, nếu tổng số tài khoản tăng nhanh hơn. Ngược lại, tỷ lệ hash cũ có thể giảm vì tài khoản bị xóa hoặc vô hiệu hóa. Vì vậy, hãy ghi rõ mẫu số, trạng thái tài khoản được tính và thời điểm chụp inventory. Nếu có thể, theo dõi thêm nhóm tài khoản theo khoảng thời gian kể từ lần đăng nhập gần nhất bằng số liệu tổng hợp để ước lượng phần hash cũ có thể còn tồn tại lâu.

Không kết luận một hash cần nâng cấp chỉ từ tên thuật toán. Registry phải đánh giá cả biến thể và tham số. Một hash bcrypt có cost thấp có thể cần nâng cấp trong khi một hash bcrypt khác đã đáp ứng chính sách của hệ thống. Tương tự, một hash Argon2id có tham số thấp hơn mục tiêu mới vẫn có thể cần rehash dù thuật toán không đổi.

## 5. Đo và thực hiện nâng cấp khi đăng nhập

Một cách phổ biến để chuyển đổi hash là *rehash on login*. Sau khi người dùng nhập đúng mật khẩu, ứng dụng đang có mật khẩu dạng rõ trong bộ nhớ của request và có thể tạo hash theo chính sách hiện tại. Không thể chuyển một hash cũ sang hash mới chỉ bằng cách băm lại chuỗi hash cũ; thao tác đó sẽ làm thay đổi cách xác minh và không tương đương với băm mật khẩu gốc.

Luồng xử lý khái quát:

~~~python
def authenticate(account, submitted_password):
    stored_hash = account.password_hash
    parsed = password_hasher.inspect(stored_hash)

    if parsed is None:
        metrics.increment("password_hash_parse_error_total",
                          reason="unsupported_format")
        return False

    started = monotonic()
    try:
        verified = password_hasher.verify(stored_hash, submitted_password)
    except InvalidHashFormat:
        metrics.increment("password_hash_parse_error_total",
                          reason="invalid_format")
        return False
    finally:
        metrics.observe("password_verify_duration_seconds",
                        monotonic() - started,
                        policy=parsed.policy_id)

    metrics.increment("password_verify_total",
                      policy=parsed.policy_id,
                      result="success" if verified else "failure")

    if not verified:
        return False

    if password_hasher.needs_upgrade(parsed, CURRENT_POLICY):
        hash_started = monotonic()
        replacement = password_hasher.hash(submitted_password,
                                            policy=CURRENT_POLICY)
        metrics.observe("password_hash_duration_seconds",
                        monotonic() - hash_started,
                        policy=CURRENT_POLICY.id)
        updated = credential_store.compare_and_swap_hash(
            account_id=account.id,
            expected_hash=stored_hash,
            new_hash=replacement,
            new_policy=CURRENT_POLICY.id,
        )
        metrics.increment("password_rehash_total",
                          from_policy=parsed.policy_id,
                          to_policy=CURRENT_POLICY.id,
                          result="success" if updated else "not_updated")

    return True
~~~

Đây là pseudocode; tên hàm và ngoại lệ cần thay bằng API của thư viện đang dùng. `inspect` và `needs_upgrade` phải dựa trên parser/registry đáng tin cậy. `verify` phải dùng salt và tham số được lưu trong hash. Chỉ tạo hash mới sau khi xác minh thành công.

Hàm `compare_and_swap_hash` minh họa cập nhật có điều kiện: chỉ thay hash nếu giá trị đang lưu vẫn bằng hash đã xác minh. Điều này tránh ghi đè một thay đổi mật khẩu vừa diễn ra ở request khác. Nếu thao tác không cập nhật được vì bản ghi đã thay đổi, ghi nhận kết quả `not_updated` và xử lý theo trạng thái mới của tài khoản; không ghi đè mù quáng. Hash mới và metadata chính sách phải được lưu nguyên tử.

Không bắt buộc đăng xuất hoặc từ chối đăng nhập chỉ vì rehash gặp lỗi tạm thời sau khi mật khẩu đã được xác minh. Chính sách xử lý lỗi phải bảo đảm an toàn cho tài khoản và được thiết kế rõ ràng; tối thiểu cần ghi nhận lỗi có kiểm soát, không ghi mật khẩu/hash vào log và không làm mất hash hiện tại. Theo dõi riêng số lần rehash thất bại để phát hiện sự cố lưu trữ hoặc cấu hình.

Rehash on login chỉ nâng cấp tài khoản có đăng nhập. Tài khoản không hoạt động có thể tiếp tục giữ hash cũ trong thời gian dài. Vì vậy, đừng đánh giá tiến độ chỉ bằng số lần rehash thành công. Hãy đối chiếu counter với inventory: inventory cho biết số hash cũ còn tồn tại, counter cho biết tốc độ chuyển đổi đang diễn ra. Với tài khoản không đăng nhập trong thời gian dài, có thể cần một chính sách hết hạn phiên bản hoặc yêu cầu đặt lại mật khẩu theo quy trình sản phẩm và khôi phục tài khoản đã được phê duyệt.

## 6. Dùng benchmark để giải thích biến động

Khi thay đổi thuật toán hoặc tham số, hãy benchmark trên cấu hình máy chủ gần với production. Đo thời gian tạo hash và xác minh ở tải bình thường lẫn tải đồng thời dự kiến. Với Argon2id và scrypt, đo cả mức sử dụng bộ nhớ và số request đồng thời an toàn. Với bcrypt và PBKDF2, theo dõi tác động của cost hoặc số vòng lặp lên CPU và độ trễ.

So sánh cùng loại thao tác, cùng cấu hình máy và cùng mức tải. Một lần đo đơn lẻ trên máy phát triển không đủ để kết luận chính sách mới phù hợp. Chọn ngân sách độ trễ và tài nguyên cho dịch vụ xác thực, sau đó kiểm tra p95/p99 khi triển khai. Nếu độ trễ tăng đột biến, hãy xem liệu nguyên nhân đến từ tham số hash, tải đồng thời, giới hạn bộ nhớ, hàng đợi hay sự thay đổi hạ tầng.

Không giảm tham số bảo mật chỉ để làm đẹp dashboard hoặc đạt một con số độ trễ. Nếu chính sách mới vượt ngân sách, hãy đánh giá năng lực hạ tầng, giới hạn concurrency, tối ưu đường đi của request và điều chỉnh kế hoạch triển khai. Mọi thay đổi tham số cần được đăng ký thành phiên bản chính sách mới để inventory và số liệu lịch sử vẫn có thể so sánh.

## 7. Cảnh báo và tiêu chí vận hành

Thiết lập cảnh báo theo các điều kiện có ý nghĩa với hệ thống:

- Có hash không nhận diện được hoặc lỗi phân tích định dạng tăng đột ngột.
- Tỷ lệ xác minh thất bại hoặc lỗi xác minh tăng bất thường so với đường cơ sở.
- p95/p99 của `verify` hoặc `hash` vượt ngân sách đã xác định.
- Bộ nhớ, CPU hoặc hàng đợi của dịch vụ xác thực tiến gần giới hạn vận hành.
- Tỷ lệ rehash thất bại tăng, hoặc inventory của chính sách cũ không giảm theo kế hoạch.
- Số lượng hash theo chính sách thay đổi bất thường sau một lần phát hành hoặc migration.

Đừng đặt cảnh báo chỉ vì số tài khoản cũ còn lớn nếu kế hoạch chuyển đổi chủ động cho phép người dùng nâng cấp khi đăng nhập. Hãy đặt mục tiêu rõ ràng, ví dụ: không có hash thuộc định dạng không hỗ trợ; p95 xác minh nằm trong ngân sách; tỷ lệ hash dùng chính sách hiện tại tăng theo từng giai đoạn; và số hash cũ còn lại có chủ sở hữu cùng thời hạn xử lý. Các ngưỡng cụ thể phải dựa trên đường cơ sở và yêu cầu dịch vụ.

Khi rollout chính sách mới, nên ghi nhận inventory ban đầu, triển khai bộ xác minh hỗ trợ cả định dạng cũ và mới, bật tạo hash mới theo chính sách hiện tại, rồi theo dõi rehash on login. Chỉ gỡ hỗ trợ xác minh định dạng cũ sau khi inventory về 0 hoặc sau khi đã xử lý các tài khoản còn lại bằng một quy trình được xác định. Giữ khả năng khôi phục dữ liệu và theo dõi lỗi sau mỗi giai đoạn triển khai.

## 8. Thực hành đọc một báo cáo hash version

Giả sử báo cáo ngày hôm nay cho thấy:

- `pwd-v3` tăng từ 78.000 lên 82.000 tài khoản.
- `pwd-v2` giảm từ 18.000 xuống 14.500 tài khoản.
- `pwd-v1` giữ nguyên ở 3.500 tài khoản.
- Counter rehash từ `pwd-v2` sang `pwd-v3` ghi nhận 3.400 lần thành công trong ngày.
- Counter rehash từ `pwd-v1` sang `pwd-v3` không tăng.

Hãy phân tích theo thứ tự:

1. Xác minh hai ảnh chụp inventory có cùng định nghĩa tài khoản và cùng cách tính mẫu số.
2. Kiểm tra thay đổi của `pwd-v2` có phù hợp với số rehash thành công, tài khoản mới, tài khoản bị xóa và các thay đổi trạng thái hay không.
3. Kiểm tra counter xác minh theo `pwd-v1`. Nếu vẫn có đăng nhập thành công bằng chính sách này, cần tìm hiểu vì sao luồng nâng cấp không chạy hoặc không cập nhật được.
4. Kiểm tra metric lỗi, độ trễ và tài nguyên để bảo đảm việc nâng cấp không làm suy giảm dịch vụ đăng nhập.
5. Ghi lại số hash cũ còn tồn tại, tốc độ giảm và thời điểm dự kiến xử lý nhóm tài khoản không hoạt động.

Số liệu trong ví dụ không tự chứng minh migration thành công. Counter sự kiện có thể được phát lại hoặc tăng trong khi cập nhật cơ sở dữ liệu thất bại nếu cách ghi nhận không gắn với kết quả lưu trữ. Vì vậy, metric `rehash success` chỉ nên tăng sau khi cập nhật hash và metadata đã thành công; inventory vẫn là phép đối chiếu cuối cùng về trạng thái đang lưu.

## 9. Checklist triển khai

- [ ] Có registry chính sách bất biến, mô tả thuật toán, biến thể và tham số của từng mã.
- [ ] Có parser từ thư viện phù hợp để phân loại hash; định dạng lạ được đánh dấu `unknown`.
- [ ] Inventory được tổng hợp định kỳ và có mẫu số được định nghĩa rõ.
- [ ] Metrics đo số lượng theo chính sách, lượt xác minh, độ trễ, rehash và lỗi định dạng.
- [ ] Nhãn metrics có cardinality thấp; log và dashboard không chứa mật khẩu hoặc chuỗi hash.
- [ ] Hash mới và metadata chính sách được cập nhật nguyên tử; rehash dùng cập nhật có điều kiện.
- [ ] Chỉ rehash sau khi xác minh mật khẩu thành công.
- [ ] Benchmark và ngưỡng cảnh báo phản ánh tải, CPU và bộ nhớ của môi trường triển khai.
- [ ] Có kế hoạch cho tài khoản không hoạt động và chỉ gỡ định dạng cũ khi đã xử lý hết các bản ghi còn lại.

Khi đo hash version đúng cách, đội vận hành biết chính xác hệ thống còn lưu những thế hệ hash nào, chúng đang được sử dụng ra sao và việc nâng cấp ảnh hưởng thế nào đến dịch vụ đăng nhập. Những dữ liệu đó giúp chuyển đổi chính sách có kiểm soát mà vẫn giữ được khả năng xác minh mật khẩu của tài khoản hiện hữu.
