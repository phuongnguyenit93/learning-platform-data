# Tăng work factor: nâng chi phí password hashing mà không làm quá tải hệ thống

**Chương:** Parameter upgrade  
**Chủ đề:** Tăng work factor  
**Phạm vi module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **work factor** là gì và vì sao phải tăng dần theo khả năng phần cứng, mô hình đe dọa và vòng đời tài khoản.
2. Phân biệt cách điều chỉnh **Argon2id (memory/time/parallelism)**, **bcrypt (cost)**, **scrypt (N/r/p)** và **PBKDF2-HMAC (iterations/PRF)** mà không coi tất cả tham số là tương đương.
3. Đo và chọn một cấu hình password KDF theo **độ trễ thực tế, p95/p99, mức sử dụng RAM/CPU, throughput và lượng request đồng thời**, thay vì sao chép số từ ví dụ.
4. Lập chính sách **hash mới theo cấu hình hiện hành**, nhưng vẫn **xác minh hash cũ có kiểm soát** trong giai đoạn chuyển đổi.
5. Áp dụng **verify → xét needs-rehash → tạo salt/hash mới → CAS update**, không tự sửa tham số trong encoded hash và không ghi đè password vừa được thay.
6. Hiểu việc tăng work factor chỉ tăng chi phí **dò đoán mật khẩu ngoại tuyến**, không thay cho mật khẩu khó đoán, MFA/passkey, rate limiting hay bảo vệ database.
7. Thiết kế quá trình rollout nhiều phiên bản, giám sát năng lực KDF, kiểm tra metadata bất thường và test các trường hợp race, downgrade và denial of service.

## 1. Work factor là gì?

**Work factor** là tập tham số xác định chi phí tính toán của một password-based key derivation function (**password KDF**) khi hệ thống tạo hoặc xác minh password verifier.

Khi người dùng tạo mật khẩu:

~~~text
password + salt ngẫu nhiên + KDF parameters
                 ↓
        Argon2id / scrypt / bcrypt / PBKDF2
                 ↓
        encoded password verifier
~~~

Khi đăng nhập, server phải dùng **đúng thuật toán và tham số được lưu với verifier** để kiểm tra ứng viên mật khẩu. Một attacker có bản sao database verifier cũng cần thực hiện phép tính tương tự trên từng ứng viên. Vì vậy một KDF có chi phí phù hợp giúp tăng giá thành **mỗi lần thử mật khẩu ngoại tuyến**.

### Điều work factor có và không có

| Công dụng | Work factor có giúp không? | Ghi chú |
| --- | --- | --- |
| Làm chậm thử từ điển trên DB hash bị lộ | **Có** | Đây là mục tiêu cốt lõi |
| Làm tốn RAM trên phần cứng chuyên dụng | **Có với memory-hard KDF** | Argon2id/scrypt được thiết kế có yêu cầu bộ nhớ |
| Làm hai account có cùng password tạo hash khác nhau | **Không tự nó** | Vai trò chính của **salt riêng** |
| Biến password phổ biến thành bí mật có entropy cao | **Không** | Password vẫn dễ có trong từ điển |
| Ngăn đối phương thử nhiều lần qua endpoint login | **Không đủ** | Cần rate limit và kiểm soát phiên |
| Ngăn credential stuffing với password đã lộ | **Không đủ** | Password có thể đã đúng; MFA/passkey có ích |
| Bảo vệ password plaintext đang ở log/RAM | **Không** | Cần data minimization, bảo vệ log và memory |
| Thay thế mã hóa dữ liệu thông thường | **Không** | Password verifier không phải ciphertext giải mã được |

### Tại sao cần tăng theo thời gian?

Khả năng tính toán và các phương pháp thử mật khẩu của attacker có thể thay đổi. Một cấu hình được chọn khi ứng dụng ra mắt có thể không còn đáp ứng chính sách bảo mật mới. Tăng work factor là **một phần bảo trì bảo mật định kỳ**, giống nâng phiên bản thư viện hoặc xoay vòng secret; không phải thao tác làm một lần rồi quên.

Tuy vậy, **máy chủ cũng phải tính KDF khi người dùng đăng nhập**. Tăng cost không giới hạn có thể tự làm dịch vụ bị chậm hoặc bị từ chối dịch vụ. Mục tiêu là **tăng chi phí tấn công trong một ngân sách phục vụ hợp lý**.

## 2. Work factor khác thuật toán và độ dài mật khẩu

Một ví dụ:

~~~text
Cùng password "passphrase-example" nhưng:

Hash A: bcrypt cost=10
Hash B: bcrypt cost=12

Hash B đắt hơn theo tham số bcrypt,
nhưng cả hai vẫn xác minh cùng một bí mật đầu vào.

Nếu bí mật đó đã bị attacker biết,
tăng cost không làm attacker "quên" password.
~~~

Cần tách bốn yếu tố:

1. **Chất lượng password:** một passphrase ngẫu nhiên hoặc không dễ đoán tạo ra ít ứng viên khả thi hơn password phổ biến.
2. **Salt riêng:** làm từng verifier khác nhau và cản trở reuse các bảng băm tính sẵn.
3. **KDF scheme:** Argon2id, scrypt, bcrypt hoặc PBKDF2 có mô hình chi phí và đặc tính chống phần cứng chuyên dụng khác nhau.
4. **Work factor:** tham số bên trong scheme quyết định giá của mỗi phép thử.

Một chính sách mạnh cần kết hợp cả bốn. Dùng SHA-256 một vòng với một salt dài **không tương đương** Argon2id được cấu hình đúng. Ngược lại, đặt Argon2id với memory cost rất cao cũng không sửa được việc người dùng tái sử dụng password từng bị lộ ở nơi khác.

### Work factor không phải “số vòng hash” chung cho mọi KDF

Nhiều KDF có tên tham số khác nhau:

| KDF | Tham số chính | Đặc tính |
| --- | --- | --- |
| **Argon2id** | m, t, p | Memory-hard; m là bộ nhớ, t là số pass, p là mức song song |
| **scrypt** | N, r, p | Memory-hard; N/r/p ảnh hưởng bộ nhớ và lượng công việc |
| **bcrypt** | cost/log rounds | Work tăng gần theo lũy thừa hai của cost |
| **PBKDF2-HMAC** | iterations, PRF | CPU-bound theo số vòng và HMAC được chọn |

Không thể nói “Argon2id t=3 tương đương PBKDF2 3 vòng”, hay “bcrypt cost=12 tương đương scrypt N=4096” chỉ dựa trên những con số. Cần đánh giá **toàn cấu hình và môi trường tấn công**.

## 3. Tăng work factor giúp chống offline guessing như thế nào?

Giả sử database password verifier bị lộ. Attacker có thể lấy:

~~~text
account_id
salt
algorithm
work-factor parameters
encoded password hash
~~~

Những dữ liệu này thường đủ để thử một password candidate **ngoài ứng dụng**. Attacker không cần gọi login API, nên rate limit và MFA challenge của máy chủ **không chạy trên phần cứng attacker**.

### Minh họa chi phí

Nếu một thuật toán yêu cầu khối lượng công việc gấp khoảng hai lần cho mỗi candidate, với cùng hệ thống thực thi và cùng điều kiện, ngân sách thử mật khẩu có thể giảm tương ứng. Tuy nhiên:

- Attacker có thể tối ưu code hoặc dùng nhiều GPU/ASIC.
- Memory-hard KDF tạo rào cản RAM/băng thông bộ nhớ, nhưng không triệt tiêu hoàn toàn lợi thế phần cứng.
- Chi phí không tỷ lệ tuyệt đối trong mọi implementation và số lượng core.
- Một password rất phổ biến vẫn có thể bị đoán ở vài candidate đầu tiên.

Do đó, **tăng work factor làm tấn công tốn hơn, không biến offline guessing thành bất khả thi**.

### Vì sao tăng cost có tác động lên cả defender?

Với mỗi lần đăng nhập password hợp lệ về format, server thường phải chạy một phép verify KDF. Nếu chi phí mỗi phép tăng, CPU/RAM/độ trễ và số request đồng thời cũng thay đổi.

~~~text
Tấn công offline:
  attacker trả giá cho mỗi candidate → tăng KDF cost là có lợi

Đăng nhập online:
  server trả giá cho mỗi lần verify → phải có capacity budget
~~~

Điều này dẫn tới một quy tắc quan trọng: **mọi lần nâng work factor đều cần benchmark và kế hoạch vận hành**.

## 4. Argon2id: tăng m, t hay p?

**Argon2id** kết hợp các đặc tính của Argon2i và Argon2d; đây thường là lựa chọn ưu tiên cho password hashing mới khi có thư viện và năng lực phù hợp.

Một encoded hash có thể có dạng:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
~~~

Các giá trị chỉ để minh họa:

- **argon2id:** variant.
- **v=19:** phiên bản thuật toán trong PHC string.
- **m=65536:** memory cost tính bằng **KiB** theo format/Argon2 API thông dụng, tương đương khoảng **64 MiB**.
- **t=3:** time cost, số pass theo định nghĩa thuật toán.
- **p=1:** parallelism/lanes.
- **salt/hash:** các giá trị được encode; placeholder trong ví dụ không phải hash có thể verify.

### Vai trò từng tham số

| Tham số | Nếu tăng thì thường xảy ra điều gì? | Rủi ro |
| --- | --- | --- |
| **m — memory** | Nâng nhu cầu bộ nhớ và băng thông bộ nhớ của phép thử | Cạn RAM khi nhiều KDF cùng chạy |
| **t — time** | Tăng công việc trên cùng bộ nhớ; thường tăng thời gian verify | Latency và CPU cao hơn |
| **p — parallelism** | Thay cách phân chia công việc giữa các lanes/threads | Không đồng nghĩa trực tiếp với “bảo mật gấp p lần”; tăng áp lực scheduler |
| **hash length** | Thay chiều dài output | Không phải núm điều chỉnh chính để chống guessing |
| **salt length** | Thay kích thước salt | Không thay cho m/t; salt cần đủ ngẫu nhiên và riêng |
| **version** | Chọn phiên bản thuật toán | Không phải tham số tăng dần tùy ý |

**Không tự tăng p để làm hash “mạnh hơn”.** Parallelism ảnh hưởng cách chạy và khả năng dùng core. Nếu được cấu hình không hợp với máy, nó có thể làm throughput hệ thống thấp hơn hoặc tạo cạnh tranh tài nguyên.

### Ví dụ mức chi phí

~~~text
Cấu hình cũ:
  Argon2id m=32768 KiB, t=2, p=1

Cấu hình minh họa mới:
  Argon2id m=65536 KiB, t=3, p=1
~~~

Ở đây memory cost tăng từ khoảng 32 MiB lên 64 MiB và số pass tăng từ 2 lên 3. Điều đó **không cho phép khẳng định tổng chi phí chính xác tăng 3 lần** trên mọi CPU; phải đo.

### Nên tăng m hay t trước?

Không có thứ tự chung cho mọi hệ thống. Nên tham khảo khuyến nghị đang có hiệu lực từ nguồn uy tín, lựa chọn cấu hình đáp ứng mô hình tấn công và đo trên hạ tầng thực.

Một hướng đánh giá:

1. Xác định ngân sách RAM/worker và số KDF đồng thời.
2. Xác định mục tiêu độ trễ và throughput khi tải cao.
3. Đề xuất một số **tuple m/t/p** được phê duyệt, không cho client hoặc DB record tùy chọn bất kỳ.
4. Benchmark tất cả tuple với đúng thư viện và phần cứng.
5. Chọn cấu hình có chi phí attacker cao nhưng nằm trong SLO của defender.
6. Lưu tuple đầy đủ vào verifier và policy version.

Không dựa vào một benchmark trên laptop cá nhân rồi áp dụng nguyên xi lên server chia sẻ CPU/memory trong container.

## 5. Bcrypt: cost tăng theo lũy thừa

Với **bcrypt**, trường cost thường được mã hóa trong prefix:

~~~text
$2b$12$<encoded-salt-and-hash>
     └─ cost=12
~~~

Mỗi lần tăng cost thêm 1 thường **gần như nhân đôi** lượng công việc lõi của bcrypt trong cùng implementation. Đây không phải cam kết latency đúng gấp đôi ở mọi máy vì còn overhead, scheduling và concurrency.

Ví dụ:

| Cost | Lượng công việc tương đối so với cost 10 |
| --- | ---: |
| 10 | 1× |
| 11 | Khoảng 2× |
| 12 | Khoảng 4× |
| 13 | Khoảng 8× |
| 14 | Khoảng 16× |

Tỷ lệ chỉ minh họa quan hệ tham số; đừng chuyển bảng này thành cam kết số mili giây.

### Vì sao tăng cost có thể ảnh hưởng mạnh tới login?

Nếu trong môi trường đo một phép verify cost=12 có độ trễ nhất định, tăng lên 13 có thể làm server phải dùng gần gấp đôi công việc cho mỗi lần thử. Với lượng đăng nhập cao, hàng đợi và p99 latency có thể tăng mạnh hơn tỷ lệ trên do CPU tranh chấp.

### Lưu ý đặc biệt: 72 byte

Nhiều triển khai bcrypt lịch sử chỉ sử dụng **72 byte đầu tiên** của password. Một số thư viện hiện đại có thể từ chối password dài hơn thay vì tự cắt.

**Cost cao hơn không sửa lỗi truncation.** Nếu một hash legacy chỉ xác minh prefix 72 byte, người dùng nhập ứng viên 100 byte và bcrypt báo đúng thì suffix có thể chưa được kiểm tra. Không rehash toàn bộ 100 byte thành Argon2id như thể suffix đã được xác minh; cần xử lý legacy bằng step-up hoặc đặt mật khẩu mới an toàn.

Với hệ thống mới, ưu tiên password KDF phù hợp passphrase dài, đặc biệt Argon2id hoặc scrypt khi có thể.

## 6. Scrypt: điều chỉnh N, r, p

**scrypt** là password KDF memory-hard, thường có các tham số:

- **N:** CPU/memory cost parameter, thường phải là lũy thừa của 2 lớn hơn 1.
- **r:** block-size parameter.
- **p:** parallelization parameter.
- **salt:** ngẫu nhiên riêng.
- **dkLen:** độ dài derived key.

Một ước lượng thường dùng cho bộ nhớ làm việc lõi là:

~~~text
Memory ≈ 128 × N × r bytes
~~~

Đây là **ước lượng**, không bao gồm mọi overhead, buffer và sự khác biệt implementation. **p** ảnh hưởng tổng lượng công việc và khả năng song song, nhưng không nên tự giả định cứ tăng p là peak memory tăng tuyến tính trong mọi thư viện.

### Ví dụ

~~~text
Cấu hình A:
  N = 2^14
  r = 8
  p = 1
  Core memory ≈ 128 × 16384 × 8 = 16 MiB

Cấu hình B:
  N = 2^15
  r = 8
  p = 1
  Core memory ≈ 32 MiB
~~~

Tăng N có thể tăng chi phí bộ nhớ và công việc, nhưng latency thực tế phải đo trên đúng provider/API.

### Những điều cần kiểm tra

1. **N/r/p có hợp lệ** theo thư viện và đặc tả không?
2. Thư viện có **maxmem hoặc memory limit** không, và giới hạn đó tính thế nào?
3. Có đủ RAM khi nhiều request chạy scrypt đồng thời?
4. Mức độ CPU/memory của từng môi trường có khác nhau không?
5. Record lưu **N/r/p, salt, dkLen và scheme version** rõ ràng chưa?
6. Có giới hạn cost **trước khi gọi scrypt** để ngăn record hỏng ép cấp phát không?
7. Nếu đang đổi N/r/p, có kế hoạch verify legacy rồi rehash không?

**Không so sánh trực tiếp N của scrypt với memory_cost của Argon2id.** Các thuật toán có cấu trúc khác nhau, cần benchmark và chính sách dựa trên mô hình tấn công.

## 7. PBKDF2-HMAC: tăng iterations và chọn PRF

**PBKDF2-HMAC** dẫn xuất khóa bằng cách lặp một hàm giả ngẫu nhiên (thường HMAC) nhiều lần:

~~~text
PBKDF2-HMAC(
  password_bytes,
  salt,
  iterations,
  dkLen,
  PRF
) → derived key
~~~

Điều chỉnh chính thường là **iterations**. Với cùng HMAC/độ dài output và môi trường, tăng iterations thường tăng lượng công việc gần tương ứng; độ trễ thực vẫn phụ thuộc provider, CPU, concurrency và overhead.

**PRF** là một phần của scheme. PBKDF2-HMAC-SHA256 và PBKDF2-HMAC-SHA512 **không phải cùng một verifier** và không thể chuyển bằng cách sửa tên PRF trong DB.

### Ví dụ

~~~text
Legacy:
  PBKDF2-HMAC-SHA256
  iterations = 200000

Target minh họa:
  PBKDF2-HMAC-SHA256
  iterations = 600000

Salt mới + KDF chạy lại sau khi password được verify.
~~~

Các số chỉ là ví dụ minh họa; không tuyên bố đây là mức tối thiểu hiện hành. Đối với môi trường có yêu cầu tuân thủ, cần xác minh **provider, mode, phiên bản và cấu hình** được công nhận thực tế, không suy ra chứng nhận chỉ từ tên “PBKDF2”.

### PBKDF2 không giống memory-hard KDF

Tăng iterations làm tăng CPU work, nhưng PBKDF2 không có đặc tính yêu cầu bộ nhớ như Argon2id/scrypt. Khi có khả năng chọn thuật toán, phải cân nhắc điều này trong threat model về GPU/ASIC. Nếu môi trường có ràng buộc không dùng Argon2id/scrypt, PBKDF2-HMAC vẫn cần iterations phù hợp, salt và defense-in-depth.

## 8. Không thể chuyển đổi work factor bằng một con số chung

Một bảng so sánh:

| Yêu cầu | Argon2id | bcrypt | scrypt | PBKDF2-HMAC |
| --- | --- | --- | --- | --- |
| Nâng chi phí CPU | Tăng t và/hoặc cấu hình tổng thể | Tăng cost | Điều chỉnh N/r/p | Tăng iterations |
| Nâng độ khó bộ nhớ | Tăng m có kiểm soát | Không memory-hard theo kiểu Argon2id | Tăng N/r phù hợp | Không có núm memory-hard tương đương |
| Cần version/scheme | Variant + v + m/t/p | Prefix + cost | Scheme + N/r/p | PRF + iterations |
| Verify legacy | Đọc metadata cũ | Prefix/cost cũ được duyệt | Tham số cũ được duyệt | PRF/iterations cũ |
| Resource DoS khi metadata bất thường | RAM/CPU có thể tăng mạnh | CPU cao | RAM/CPU cao | CPU cao |
| Có thể chỉ sửa tham số trong DB? | **Không** | **Không** | **Không** | **Không** |

**Tăng work factor** không nhất thiết nghĩa tăng đúng một field. Một chính sách có thể đồng thời chuyển **scheme** và **tham số**: chẳng hạn bcrypt legacy → Argon2id hiện hành. Đây là migration có kiểm soát, không phải một phép sửa encoded hash.

## 9. Chọn mục tiêu bằng benchmark, không bằng cảm giác

Trước khi nâng work factor, nhóm kỹ thuật cần xác định:

- **Threat model:** attacker có thể có DB dump? dùng GPU/ASIC? credential stuffing hay password spraying?
- **Khối lượng hợp lệ:** peak logins/s, signup/s, password reset, password change và migration.
- **SLO/UX:** độ trễ đăng nhập có thể chấp nhận; chú ý p95/p99 chứ không chỉ trung bình.
- **Năng lực phần cứng:** CPU cores, RAM per container, CPU throttling, shared hosts.
- **Concurrency:** bao nhiêu KDF verify/create cùng lúc và yêu cầu nào phải được queue?
- **Chi phí vận hành:** tăng worker, số máy, giới hạn KMS/secret manager, dự phòng.
- **Ràng buộc tuân thủ:** thuật toán/provider và chính sách tham số được phê duyệt.
- **Khả năng tiếp cận:** người dùng mạng yếu hoặc thiết bị chậm có thể chịu thêm latency nếu KDF chạy client-side hay network round trips tăng.

### Những phép đo tối thiểu

| Chỉ số | Lý do |
| --- | --- |
| **p50 verify latency** | Trải nghiệm phổ biến |
| **p95/p99 verify latency** | Đuôi phân phối khi tải cao |
| **p95/p99 full login latency** | KDF không phải bước duy nhất |
| **Peak RSS/working set** | Argon2id/scrypt có thể chiếm nhiều RAM |
| **KDF in-flight / queue depth** | Phát hiện nghẽn trước khi hết RAM |
| **CPU saturation / throttling** | Cost tăng có thể làm dịch vụ chậm phi tuyến |
| **Throughput verify/s** | Năng lực phục vụ tải đăng nhập |
| **Timeout/error rate** | Mất khả dụng khi cost tăng |
| **Instance-level variation** | Các node phần cứng khác nhau có kết quả khác |
| **Rate-limit outcome** | Chiến dịch online guessing có thể thay đổi tải KDF |

Một benchmark **single-thread** không phản ánh đúng hệ thống với nhiều người dùng đồng thời. Phải thử nhiều cấu hình trong **điều kiện tải gần production**, có an toàn và giới hạn rõ.

## 10. Ví dụ lập ngân sách RAM và concurrency

Giả sử một ứng dụng thử cấu hình Argon2id có memory cost **64 MiB** cho một verify. Một phép tính sơ bộ:

~~~text
Concurrent KDF = 12
Memory cost per KDF = 64 MiB

Working memory sơ bộ:
  12 × 64 MiB = 768 MiB
~~~

**768 MiB chưa phải tổng RAM process.** Còn có:

- Python/JVM/Node runtime.
- HTTP request/response buffers.
- DB client/cache.
- Stack, thread, native-library overhead.
- Memory fragmentation.
- Logging, monitoring và tác vụ khác.
- Safety margin trước OOM kill.

Nếu container chỉ có 1 GiB RAM, cấu hình 12 verify Argon2id đồng thời có thể **quá sát giới hạn**. Đừng suy ra “1 GiB/64 MiB = 16 request an toàn” rồi cho chạy 16 request ngay.

### Một công thức gần đúng

~~~text
KDF memory budget ≈
  total container memory
  − baseline application memory
  − other workload memory
  − safety margin

max_inflight_by_memory ≲
  floor(KDF memory budget / memory_per_KDF_with_overhead)
~~~

Công thức chỉ là hướng lập kế hoạch. Concurrency thực còn bị giới hạn bởi **CPU cores, latency và throughput**, nên không được chọn theo RAM một mình.

### Độ trễ tăng làm hàng đợi tăng

Nếu lượng request tới tăng hoặc thời gian phục vụ KDF dài hơn, số request đang đợi có thể tăng. Điều này có thể làm p99 xấu đi mạnh ngay cả khi RAM chưa cạn.

Cần:

1. **Semaphore/pool** cho KDF đồng thời.
2. Queue **có giới hạn** và timeout rõ.
3. Reject/backpressure khi quá tải, không chờ vô hạn.
4. Source/account/global rate limits **trước** khi tính KDF.
5. Theo dõi pressure để chỉnh cost hoặc capacity theo quy trình có kiểm soát.

**Đừng giải quyết quá tải bằng cách tự động hạ work factor cho password hash mới trong lúc tấn công.** Điều đó khiến security posture phụ thuộc vào trạng thái tải và có thể tạo cửa sổ hạ cấp khó phát hiện.

## 11. Quy trình tăng work factor qua các giai đoạn

Một quy trình an toàn có thể được chia thành:

### Giai đoạn A — Kiểm kê hiện trạng

- Thống kê các scheme đang lưu: Argon2id, bcrypt, scrypt, PBKDF2.
- Thu thập **phân bố cost** và số record theo các profile, không lấy plaintext password.
- Xác định Unicode input profile, pepper version và library/provider version liên quan.
- Nhận diện hash malformed, unknown prefix, tham số vượt giới hạn hoặc legacy đặc biệt.
- Phân loại tài khoản đang hoạt động và tài khoản lâu không đăng nhập.

### Giai đoạn B — Định nghĩa mục tiêu

- Chọn thuật toán tạo mới theo chính sách.
- Xác định tuple work factor đã benchmark trên phần cứng thật.
- Định nghĩa **policy ID** có version, ví dụ password-kdf-policy-v3.
- Phân biệt **allowed for verify** và **allowed for create**.
- Quy định trường hợp **không được tự động downgrade**.
- Quy định thời hạn và cơ chế xử lý hash legacy.

### Giai đoạn C — Kiểm thử và rollout

- Chạy benchmark p50/p95/p99 với nhiều tải đồng thời.
- Giới hạn KDF concurrency, queue và resource bounds.
- Nâng khả năng **verify format/cost mới trên mọi node cần thiết**.
- Sau đó mới bật **tạo hash mới** cho signup/change/reset.
- Bật **rehash on successful authentication** theo batch/canary.
- Giám sát authentication failures, RAM, CPU, CAS conflicts, rehash loops.

### Giai đoạn D — Hoàn tất migration

- Tiếp tục xác minh legacy hash theo allowlist có hạn.
- Hỗ trợ tài khoản lâu không đăng nhập qua reset/khôi phục được bảo vệ.
- Theo dõi tỷ lệ legacy giảm và kế hoạch loại bỏ scheme cũ.
- Không xóa code verify legacy cho tới khi dữ liệu và các nhánh hỗ trợ đã được xử lý.
- Cập nhật runbook, monitoring, dependency và kiến thức đội hỗ trợ.

Không cần thực hiện từng bước theo số ngày cố định. Mỗi tổ chức chọn cadence phù hợp; **mục đích là không tạo hash mà các node cũ không thể đọc** và không làm người dùng hợp lệ bị khóa.

## 12. Hai chính sách: verify legacy và create hiện hành

Một cách diễn đạt rõ:

~~~text
CREATE POLICY:
  Argon2id với m/t/p hiện hành
  salt CSPRNG mới
  input profile hiện hành

VERIFY ALLOWLIST:
  Argon2id version được phép với cost trong khoảng thẩm định
  bcrypt prefix/cost legacy được phép
  scrypt N/r/p legacy được phép
  PBKDF2 PRF/iterations legacy được phép
~~~

**Không tự chọn thuật toán từ một trường do client gửi.** Server đọc scheme/version/parameters từ record đã lưu, đối chiếu với allowlist rồi định tuyến đến verifier đúng.

### Vì sao verify được legacy chưa có nghĩa tiếp tục tạo legacy?

Một bcrypt hash cũ có thể cần được giữ cho người dùng chưa đăng nhập trong nhiều tháng. Nhưng khi người dùng đăng ký mới hoặc đổi mật khẩu, hệ thống nên tạo hash theo **chính sách hiện hành**. Đường verify legacy là **khả năng tương thích có điều kiện**, không phải lựa chọn tạo dữ liệu mới.

### Khi nào phải từ chối legacy?

- Scheme không có trong allowlist.
- Record hỏng/có metadata mâu thuẫn.
- Cost yêu cầu tài nguyên vượt mức chấp nhận.
- Input profile hoặc pepper scheme không còn khả dụng theo policy.
- Credential/account bị thu hồi.
- Tài khoản cần reset/step-up vì lịch sử verifier không đáng tin.

Không chuyển sang MD5/SHA-256 một vòng khi Argon2id verify lỗi. Lỗi hạ tầng không được là tín hiệu mở **algorithm downgrade**.

## 13. Rehash on login: cách nâng cost dần không cần biết mật khẩu trước

Password hash một chiều không thể biến thành hash có work factor cao hơn chỉ bằng một thao tác trên hash cũ.

~~~text
ĐÃ LƯU:
  bcrypt(password, salt_old, cost=10)

KHÔNG THỂ:
  sửa cost=10 → cost=12 rồi coi verifier hợp lệ
  hoặc suy password từ hash cũ để chạy Argon2id

CÓ THỂ:
  Khi người dùng nhập password và verify thành công,
  tạo verifier mới từ password ứng viên đó,
  với salt mới và target KDF policy.
~~~

Luồng gọi là **rehash on login** hoặc **opportunistic upgrade**.

### Thứ tự an toàn

1. Validate request size và áp dụng source/global/account rate limits.
2. Lookup account và lấy stored verifier/credential version.
3. Validate scheme/version/format/cost **trước KDF**.
4. Áp dụng Unicode input profile đã lưu và pepper scheme tương ứng.
5. Gọi **verify đúng provider/algorithm**.
6. Nếu password sai: từ chối; **không rehash**.
7. Nếu đúng: tiếp tục MFA và các điều kiện account/risk/session phù hợp.
8. Đánh giá verifier có cần nâng cost/scheme theo **policy đã phê duyệt** không.
9. Nếu cần và an toàn, hash **password ứng viên đã xác minh** với salt mới và target params.
10. Ghi atomically bằng **compare-and-swap**, không overwrite concurrent reset/change.
11. Ghi audit/metrics loại **rehash**, khác sự kiện thay password.
12. Hoàn tất cấp phiên khi credential/account state vẫn đáp ứng chính sách.

**Không gửi mật khẩu vào background queue để rehash sau vài giờ.** Nếu đã bỏ password ứng viên và chỉ còn hash cũ, không thể tạo lại verifier tương đương mà không cần người dùng cung cấp bí mật lần nữa.

## 14. Ví dụ Python: tăng Argon2id cost qua thư viện

Ví dụ sau minh họa **argon2-cffi PasswordHasher** với một policy cũ và policy mới. Cả hai chỉ là cấu hình giả để học; không dùng nguyên số cho production mà không benchmark.

~~~python
# python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Configuration used in an older deployment (fixture).
legacy_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=32768,  # KiB, ~32 MiB
    time_cost=2,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Current creation policy (illustrative).
current_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, ~64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

fixture_password = "test-only-long-passphrase"

# A verifier created with older parameters.
old_encoded_hash = legacy_hasher.hash(fixture_password)

# PasswordHasher.verify() uses stored Argon2 metadata.
assert current_hasher.verify(old_encoded_hash, fixture_password)

# Check against the current creation policy.
assert current_hasher.check_needs_rehash(old_encoded_hash)

# After successful verify and policy checks, create a new hash.
new_encoded_hash = current_hasher.hash(fixture_password)

assert current_hasher.verify(new_encoded_hash, fixture_password)
assert not current_hasher.check_needs_rehash(new_encoded_hash)

# Fresh salts mean these are different encoded verifiers.
assert old_encoded_hash != new_encoded_hash
~~~

**Không nhầm:** check_needs_rehash() chỉ đánh giá **tham số encoded Argon2 hash so với cấu hình PasswordHasher**, không xác minh mật khẩu. Trong ví dụ, mật khẩu đã được verify trước khi hash lại.

### Lưu ý khi dùng trong production

- Cần **parse/validate variant và cost bounds** trước khi library verify dữ liệu có thể bất thường.
- Không phụ thuộc mặc định thư viện thay đổi âm thầm; dùng **target policy rõ và đã benchmark**.
- Nếu encoded hash có tham số **khác nhưng cao hơn** target, check_needs_rehash có thể báo true; không tự giảm cost.
- Nếu hash legacy từng dùng **Unicode profile** khác, verify theo profile cũ trước.
- Nếu dùng **pepper**, phải verify bằng đúng key/scheme cũ và tạo verifier mới theo pepper policy hiện hành.
- Đoạn code chỉ chạy KDF, **không có DB transaction, login rate limit, MFA hay CAS**.
- Không log mật khẩu, encoded hash hay pepper trong endpoint thực.
- Nếu backend Argon2 lỗi, **fail closed**; không fallback sang SHA-256.

### Hàm verify ở ứng dụng cần xử lý lỗi đúng

~~~python
def verified_argon2_password(encoded_hash: str, candidate: str) -> bool:
    # Production: verify format/cost bound đã thành công từ adapter.
    try:
        return current_hasher.verify(encoded_hash, candidate)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError) as exc:
        # Lỗi record/backend khác với sai password.
        raise RuntimeError("Invalid/unavailable password verifier") from exc
~~~

Không bắt mọi exception rồi trả true hoặc tự gọi verifier khác. Một lỗi thực thi KDF có thể là **sự cố hạ tầng** cần alert.

## 15. API check_needs_rehash: hữu ích nhưng không đủ cho policy

Một số thư viện hoặc framework cung cấp chức năng:

- argon2-cffi: **PasswordHasher.check_needs_rehash()**.
- PHP: **password_needs_rehash()**.
- Spring Security PasswordEncoder: **upgradeEncoding()** với semantics tùy implementation.
- Framework khác: cơ chế **needs_update / must_update / needs_rehash** tương ứng.

Các API có thể so sánh algorithm/options hoặc định dạng với cấu hình hiện hành. Nhưng **true không đồng nghĩa “hash cũ yếu hơn” trong mọi trường hợp**.

### Ví dụ cần tránh downgrade

~~~text
Stored:
  Argon2id m=131072 KiB, t=3, p=1

Target trên một node cũ:
  Argon2id m=65536 KiB, t=3, p=1

API có thể báo "parameters differ".
ĐỪNG tự rehash sang m thấp hơn chỉ vì khác cấu hình.
~~~

Bản ghi có cost cao hơn target phải được đánh giá theo policy toàn diện và capacity; nếu quá tốn RAM để verify có thể cần giải pháp phục hồi có kiểm soát, không chạy KDF tùy ý.

### Không phải mọi tuple có thứ tự mạnh/yếu đơn giản

Với Argon2id, tăng m nhưng giảm t hoặc đổi p không có phép so sánh phổ quát chỉ bằng từng con số. Với scrypt, N/r/p cũng cần xét như toàn cấu hình. Vì vậy policy nên đánh giá **approved configurations**, không dùng biểu thức “cost_a > cost_b” chung cho mọi KDF.

### Vì sao tránh rehash loop?

Nếu node A dùng target khác node B, chúng có thể liên tục rehash cùng một account mỗi lần login:

~~~text
Node A tạo hash cost A
Node B thấy khác target B → rehash sang B
Node A thấy khác target A → rehash sang A
...
~~~

Giải pháp: **một chính sách target version chung**, verify-before-create rollout, và không cho node cũ ghi theo policy lỗi thời. Theo dõi rehash rate tăng bất thường.

## 16. Compare-and-swap: tránh ghi đè password vừa đổi

Tăng work factor nghĩa là cập nhật credential record. Khi có request song song, việc ghi hash mới có thể đụng với **password change/reset**.

~~~text
T0 Login A đọc hash cũ, credential_version=11
T1 Reset B đặt password mới, ghi credential_version=12
T2 Login A verify password cũ thành công (theo snapshot)
T3 A tính hash cost mới từ password cũ
T4 Nếu A ghi UPDATE mù → password mới bị ghi đè
~~~

Một **CAS update** cần điều kiện version và verifier cũ:

~~~sql
-- Minh họa theo cú pháp SQL hỗ trợ điều kiện cập nhật.
UPDATE account_credentials
SET password_verifier = :new_encoded_hash,
    password_scheme = :new_scheme,
    password_input_profile = :new_profile,
    verifier_revision = verifier_revision + 1
WHERE account_id = :account_id
  AND verifier_revision = :observed_revision
  AND password_verifier = :observed_hash;
~~~

Nếu ảnh hưởng **0 dòng**, không tự ghi đè bằng password cũ. Có thể giữ bản mới và hoãn rehash. Trước khi cấp session, cần kiểm tra credential/account state theo chính sách để không dùng bằng chứng đã bị thu hồi.

### Nên dùng verifier_revision hay credential_version?

Một số ứng dụng dùng credential_version để vô hiệu hóa phiên sau khi password **thực sự đổi**. Nếu mỗi lần tăng cost/re-hash cũng tăng credential_version đó, ứng dụng có thể vô tình đăng xuất toàn bộ người dùng.

Có thể tách:

- **verifier_revision:** thay đổi bản ghi lưu hash, kể cả rehash cùng password.
- **password_secret_version:** chỉ đổi khi bí mật người dùng được đổi/reset.
- **session/authenticator version:** phục vụ thu hồi quyền theo policy.

Nếu không tách, phải hiểu side effect và dùng một quy tắc nhất quán. Quan trọng là **vẫn có CAS** chống concurrent password change.

## 17. Không nâng password hash được khi không có plaintext đã xác minh

Một câu hỏi thực tế: “Chúng ta có 2 triệu bcrypt hash cũ, có thể chạy một batch job để nâng tất cả sang Argon2id tối nay không?”

**Không**, nếu hệ thống chỉ lưu verifier một chiều và không có plaintext password. Không thể lấy bcrypt hash rồi biến thành một Argon2id verifier **cho cùng mật khẩu gốc** theo cách thông thường.

### Những lựa chọn an toàn

| Tình huống | Cách tiếp cận |
| --- | --- |
| Người dùng đăng nhập thường xuyên | **Rehash on login** sau verify và policy |
| Người dùng đổi/reset password | Tạo verifier mới theo target |
| Tài khoản lâu không đăng nhập | Giữ legacy verify theo policy hoặc yêu cầu reset khi trở lại |
| Hash legacy yếu và có nguy cơ bị lộ | Đánh giá forced reset, thông báo, MFA và xử lý sự cố |
| Thuật toán không còn được phép verify | Đường recovery/reset có xác thực, không mở fast-hash fallback |
| Cần chuyển sang KDF khác | Xác minh password rồi tạo hash mới, không băm hash cũ như password |

### Vì sao không dùng Argon2id(bcrypt_hash)?

~~~text
SAI:
  new_hash = Argon2id(old_bcrypt_hash)

Khi user nhập password thật:
  Argon2id(password) != Argon2id(old_bcrypt_hash)
~~~

Hệ thống có thể tạo một cơ chế **nested/stacked hashing** riêng nếu thiết kế và thẩm định đầy đủ, nhưng nó **không phải rehash bình thường** và có nhiều rủi ro tương thích, format, cost và migration. Không tự bịa ra cách lồng các hash để tránh yêu cầu password từ người dùng.

## 18. Work factor và pepper/Unicode migration phải được phân biệt

Tăng work factor có thể diễn ra cùng lúc với thay đổi khác:

~~~text
Stored:
  bcrypt, cost=11
  input_profile=utf8-raw-v0
  pepper_scheme=pepper-v1

Target:
  Argon2id, m/t/p hiện hành
  input_profile=utf8-nfc-v1
  pepper_scheme=pepper-v2
~~~

Đây là **nhiều migration khác nhau**, cần được xử lý như một bản nâng credential có policy rõ.

### Unicode input profile

Password KDF xử lý bytes. Các biểu diễn Unicode có thể nhìn giống nhưng khác bytes:

~~~text
é (U+00E9)       → UTF-8 C3 A9
e + U+0301        → UTF-8 65 CC 81
~~~

Nếu record cũ dùng raw UTF-8 và target dùng NFC, phải **verify theo profile cũ**, rồi mới dùng ứng viên vừa xác minh để tạo hash mới theo profile mới. Không thử raw/NFC/NFKC/lowercase cho tới khi một nhánh thành công.

### Pepper key version

Pepper thường là bí mật được quản lý ngoài DB trong secret manager/KMS/HSM. Nếu rotate key:

- Verify theo đúng pepper scheme và key version của record cũ.
- Tạo verifier mới theo scheme/key mới **sau khi xác minh thành công**.
- Ghi metadata key version mới bằng CAS.
- Nếu KMS lỗi hoặc key cũ không khả dụng, fail closed theo chính sách.
- Không để một trường do client gửi tự quyết định pepper key hoặc algorithm.

**check_needs_rehash** của KDF thường không biết Unicode profile và pepper policy nằm ngoài encoded hash. Ứng dụng phải đánh giá thêm các trường đó.

### Bcrypt legacy bị cắt 72 byte

Nếu một verifier cũ chỉ xét prefix 72 byte, việc verify ứng viên dài hơn không chứng minh suffix. Không tự rehash toàn bộ password ứng viên dài sang Argon2id như thể đó là bí mật gốc. Sử dụng **step-up hoặc đặt password mới** được bảo vệ khi cần.

## 19. Guardrail: record cost không được phép gây KDF DoS

Khi password verifier lưu parameters, một record hỏng hoặc bị chỉnh sửa có thể yêu cầu lượng tài nguyên phi lý:

~~~text
Argon2id:
  m=999999999 KiB, t=999

scrypt:
  N/r/p vượt hạn mức cho phép

bcrypt:
  cost rất lớn

PBKDF2:
  iterations cực cao
~~~

Không thể chỉ dựa vào “record đang ở DB nên dữ liệu phải hợp lệ”. Migration lỗi, corruption, admin mistake hoặc sự cố integrity vẫn có thể xảy ra.

### Trước mỗi lần verify

1. Giới hạn kích thước record và input.
2. Parse định dạng bằng thư viện/adapter đã được review.
3. Verify **algorithm/version/prefix/input profile** nằm trong allowlist.
4. Kiểm tra parameters thuộc **approved range hoặc approved tuple**.
5. Giới hạn KDF concurrency và tổng tài nguyên.
6. Chỉ sau đó mới gọi verifier KDF.
7. Nếu record bất thường: fail closed, ghi telemetry mã lỗi và cung cấp recovery an toàn.

**Không “sửa” tham số cost trong encoded hash rồi chạy verify.** Digest được tính theo tham số gốc; sửa text metadata sẽ làm format không nhất quán hoặc verifier không còn khớp.

### Hash cost quá thấp và quá cao đều cần policy

- **Quá thấp nhưng thuộc legacy allowlist:** có thể verify và nâng cấp sau khi thành công.
- **Không thuộc policy:** reject hoặc đưa vào migration/recovery theo quy trình.
- **Quá cao:** có thể không verify được trong ngân sách RAM/CPU an toàn; không tự hạ thành hash mới khi chưa có password hợp lệ.

Một policy không nên chấp nhận mọi tham số chỉ vì chúng được library parse thành công.

## 20. Kết hợp rate limiting để tránh tự gây quá tải

Tăng work factor khiến **mỗi request vào KDF đắt hơn**, nên lớp online protection cần được điều chỉnh tương ứng.

~~~mermaid
flowchart TD
    A["POST login"] --> B["Validate input size / TLS / source"]
    B --> C["Source/global admission"]
    C --> D["Resolve account alias + lookup"]
    D --> E["Account attempt budget atomic trước KDF"]
    E --> F{"Quota còn?"}
    F -->|Không| X["Throttling / từ chối chung"]
    F -->|Có| G["Validate KDF scheme/format/cost"]
    G --> H["Acquire KDF concurrency slot"]
    H --> I["Verify bằng Argon2id/bcrypt/scrypt/PBKDF2"]
    I --> J{"Password đúng?"}
    J -->|Không| Y["Thất bại chung + risk telemetry"]
    J -->|Có| K["MFA + account/session policy"]
    K --> L["Xét rehash theo target policy"]
    L --> M["CAS update nếu cần"]
    M --> N["Cấp quyền theo policy"]
~~~

Chỉ tăng counter sau khi verify sai có thể để **nhiều request đồng thời chạy KDF trước khi bị chặn**. Vì thế một **admission budget atomic trước KDF** cần kết hợp source/global limits và KDF concurrency cap.

### Đừng hard-lock nạn nhân vì tăng cost

Nếu tăng work factor rồi đặt ngưỡng “3 lần sai khóa tài khoản cả ngày”, attacker có thể cố ý làm người dùng hợp lệ mất quyền. Rate limit phải cân bằng **online guessing** với **account lockout denial of service**; có thể dùng điều tiết, step-up và phương án recovery đã được xác minh.

### Password spraying vẫn là vấn đề

Per-account limit một mình không chặn chiến dịch thử một mật khẩu trên hàng nghìn tài khoản. Cần source/global/tenant budgets, phát hiện bot và MFA/passkey. Work factor cao **không thay thế** những lớp đó, nhất là khi mật khẩu đã bị lộ.

## 21. Theo dõi tiến độ nâng work factor

Một chiến dịch rehash cần có dữ liệu vận hành nhưng **không thu password hoặc toàn bộ verifier**.

| Metric/event | Câu hỏi trả lời |
| --- | --- |
| **password_scheme_distribution** | Bao nhiêu account còn bcrypt/PBKDF2 legacy? |
| **password_cost_profile_distribution** | Bao nhiêu record thuộc các nhóm cost được phê duyệt? |
| **password_rehash_attempt_total** | Có bao nhiêu lần định rehash? |
| **password_rehash_success_total** | Có bao nhiêu CAS update thành công? |
| **password_rehash_conflict_total** | Có cạnh tranh với đổi/reset password không? |
| **password_rehash_deferred_total** | Bao nhiêu lần hoãn do policy/nguồn lực? |
| **password_kdf_verify_duration_seconds** | p50/p95/p99 theo scheme/cost band |
| **password_kdf_inflight** | Đang có bao nhiêu KDF đồng thời? |
| **password_kdf_queue_depth** | Có nghẽn vì work factor mới? |
| **password_kdf_memory_pressure** | Có tiến sát memory budget/OOM? |
| **password_limiter_denied_total** | Quota đang chặn bao nhiêu request? |
| **password_policy_drift_total** | Có node nào dùng target policy khác? |
| **password_verifier_invalid_total** | Có record hỏng/scheme lạ? |

Metric labels nên là **nhóm hữu hạn** như scheme, policy_version, region, outcome, cost_bucket. Không đưa password, plaintext, pepper, raw email hay encoded hash vào nhãn metrics/log rộng rãi.

### Dấu hiệu cần cảnh báo

- p99 login tăng mạnh ngay sau khi bật cost mới.
- KDF pool bị saturation hoặc Redis limiter lỗi.
- Tỉ lệ timeout/login failures tăng trên một vùng hạ tầng.
- Một account bị rehash lặp lại liên tục giữa các instances.
- Tỉ lệ legacy hash không giảm sau nhiều lần login.
- CAS conflicts bất thường, có thể do race hoặc logic kiểm tra version.
- Metadata cost bất thường, có thể do migration lỗi hoặc tampering.
- KMS pepper timeout làm auth thất bại.

**Số hash đã rehash không phải chỉ số duy nhất của thành công.** Hệ thống vẫn phải hoạt động ổn định, tránh mất tương thích, không lộ dữ liệu và không cấp session sai policy.

## 22. Kế hoạch rollout an toàn nhiều phiên bản

Một môi trường có thể có auth instances đang dùng phiên bản thư viện và policy khác nhau. Phải tách **khả năng đọc** và **khả năng ghi**:

### Pha 1 — Verify trước

- Mọi instance cần thiết đều hỗ trợ verify các format/cost mới.
- Record parser và cost bounds được cập nhật.
- KDF concurrency/resource budgets sẵn sàng.
- Unit/integration tests với hash legacy và target đã chạy.
- Metrics theo dõi p95/p99 và memory pressure đã bật.
- Chưa cho các node mới tạo format mà node cũ không thể verify.

### Pha 2 — Bật tạo mới

- Signup, password change và reset tạo hash theo target policy.
- Rehash on login được bật cho một nhóm account/canary.
- Chỉ các instance có policy version hiện hành được **ghi** verifier mới.
- Theo dõi tỷ lệ rehash, lỗi login, CAS conflicts, capacity.
- Dừng rollout nếu gây latency/availability ngoài ngân sách.

### Pha 3 — Sunset legacy

- Duy trì verify legacy được phép trong giai đoạn chuyển đổi.
- Định nghĩa chính sách cho tài khoản lâu không hoạt động.
- Tổ chức reset/recovery có xác thực nếu scheme cũ không thể giữ lâu hơn.
- Xóa code legacy khi có căn cứ dữ liệu và phê duyệt.
- Cập nhật tài liệu vận hành và security incident runbook.

### Rollback có bẫy

Nếu hệ thống mới bắt đầu tạo một hash mà bản triển khai cũ không hỗ trợ, rollback đơn giản về code cũ có thể khiến người dùng đăng nhập thất bại. **Kiểm thử backward compatibility** trước khi bật ghi format mới; có thể giữ khả năng verify mới trong đường rollback thay vì trở về binary cũ nguyên trạng.

Không tự đổi prefix hoặc giảm cost encoded hash để ép provider cũ chấp nhận.

## 23. Một playbook benchmark có thể áp dụng

Để chọn work factor mới, có thể tiến hành theo thứ tự:

### Bước 1: Chọn các cấu hình ứng viên

Ví dụ giả:

~~~text
Argon2id Candidate A:
  m=32768 KiB, t=3, p=1

Argon2id Candidate B:
  m=65536 KiB, t=3, p=1

Argon2id Candidate C:
  m=65536 KiB, t=4, p=1
~~~

Không dùng cả ba như một danh sách khuyến nghị chính thức. Đây là **tập thử nghiệm để so capacity**; security target cần đối chiếu nguồn hướng dẫn có hiệu lực.

### Bước 2: Kiểm tra môi trường thực

- Dùng CPU, RAM, container limits và OS tương đương production.
- Ghi số workers, số cores, governor/cgroup và mức cạnh tranh tài nguyên.
- Warm-up và thử nhiều request nối tiếp lẫn đồng thời.
- Tách hash mới, verify hash cũ và verify hash mục tiêu.

### Bước 3: Đo

- Latency distribution của từng candidate.
- Throughput mỗi instance và KDF in-flight.
- Peak RSS và memory overhead ngoài thông số m.
- p95/p99 full login khi chạy cùng database, MFA và monitoring.
- Tác động lên signup, password reset và change password.

### Bước 4: Kiểm thử tải bất thường

- Nhiều account đăng nhập đồng thời.
- Một account bị thử từ nhiều nguồn, kiểm tra rate limit.
- Nhiều account giả, kiểm tra source/global limits trước dummy KDF.
- KDF queue đầy, kiểm tra reject/backpressure.
- Redis/KMS/DB chậm, kiểm tra fail-safe.
- Record có tham số quá lớn, kiểm tra reject **trước khi cấp RAM**.

### Bước 5: Chọn và version policy

- Chọn tuple được phê duyệt và phù hợp capacity.
- Viết vào configuration dưới một **policy ID/version** rõ.
- Triển khai verify-before-create và rehash on login bằng CAS.
- Giám sát với canary, sau đó mở rộng.

**Không chạy load test trên production với password người dùng thật hoặc tạo tấn công gây gián đoạn.** Dùng dữ liệu giả và môi trường được phép; mọi con số benchmark phải có nguồn đo và điều kiện tương ứng.

## 24. Kiểm thử nâng work factor và migration

### Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Hash hiện hành mới tạo | Có scheme/cost/salt đúng target |
| Hash cùng password hai lần | Encoded hash khác nhau do salt mới |
| Verify hash cũ với đúng password | Thành công nếu thuộc legacy allowlist |
| Verify hash cũ với password sai | Thất bại, **không** rehash |
| Argon2id cũ m/t thấp | Được xác định cần upgrade nếu policy cho phép |
| Argon2id cost cao hơn target | Không tự downgrade dù API nói khác target |
| Argon2id m/t/p sai hoặc quá lớn | Chặn trước KDF, fail closed |
| Bcrypt legacy cost cũ | Verify đúng variant/provider theo policy |
| Bcrypt input vượt 72 byte legacy | Không rehash suffix chưa được kiểm chứng |
| scrypt N/r/p legacy | Verify đúng tham số đã lưu |
| scrypt cost bất thường | Không cấp phát bộ nhớ vô hạn |
| PBKDF2 PRF/iterations legacy | Verify đúng metadata; tạo hash mới theo target |
| Record algorithm không thuộc allowlist | Không thử MD5/SHA-256 fallback |
| Format hoặc encoding hash hỏng | Lỗi nội bộ riêng, không coi là password mismatch |
| Input profile raw/NFC khác nhau | Verify theo profile record, không thử mọi cách |
| Pepper key version cũ/hỏng | Đúng key hoặc fail closed |
| KMS/pepper outage | Không bỏ pepper hoặc cấp session tùy tiện |
| User đăng nhập và reset password cùng lúc | Rehash CAS không ghi đè password mới |
| User đổi password đồng thời rehash | Chỉ thay đổi có version hiện hành commit |
| Rehash nhưng MFA chưa hoàn tất | Không tự cấp full session |
| Hai nodes dùng target khác | Phát hiện policy drift, tránh rehash loop |
| Old node nhận format hash mới | Tương thích trước khi bật create target |
| Rollback sau khi hash mới đã được lưu | Có đường verify/chiến lược duy trì |
| p95/p99 login dưới peak load | Nằm trong SLO đã duyệt |
| RAM và CPU khi nhiều KDF | Không vượt giới hạn, queue/backpressure hoạt động |
| Source/account/global limits | Chặn guessing và KDF DoS trước verify |
| Dormant legacy account | Có quy trình verify hoặc reset hợp lệ |
| Audit event rehash | Không giả làm password changed |
| Logs/traces/metrics | Không chứa plaintext password, hash đầy đủ hoặc pepper |
| Password verifier DB bị lộ giả định | Threat model vẫn dựa KDF/salt/entropy, không tưởng rate limit offline |
| Credential stuffing với password đúng | MFA/risk policy vẫn được áp dụng |

### Kiểm thử race bằng kịch bản

~~~text
Request A:
  read hash + verifier_revision=7
  verify old password → true
  start Argon2id rehash

Request B:
  reset password → commit verifier_revision=8

Request A:
  CAS WHERE verifier_revision=7 → affected rows=0
  KHÔNG ghi đè password của B
~~~

### Kiểm thử downgrade

~~~text
Node A policy target mới → hash cost cao hơn
Node B policy target cũ → needs-rehash trả true vì params khác

Kết quả yêu cầu:
  B không tự ghi cost thấp hơn
  cảnh báo policy drift
~~~

Các test phải dùng **password giả, salt và verifier fixture**, không sao chép dữ liệu xác thực thật từ production.

## 25. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Tăng cost theo ý thích, không benchmark | Login chậm, CPU/RAM saturation | Chọn theo latency/resource budget |
| Chỉ đo verify một request | Không thấy p99/queue khi cao tải | Load test đồng thời |
| Coi m=65536 là 65536 byte | Nhầm đơn vị, cấu hình sai | Đọc tài liệu API; thường KiB cho Argon2 |
| Tăng p của Argon2id là bảo mật gấp p lần | Hiểu sai tham số/parallelism | Benchmark tuple m/t/p |
| So Argon2 t với bcrypt cost trực tiếp | Không cùng ý nghĩa | Đánh giá theo thuật toán |
| Tăng bcrypt cost mà bỏ qua 72-byte legacy | Suffix vẫn có thể không được kiểm tra | Policy legacy và reset/step-up |
| Tăng PBKDF2 iterations bằng cách sửa text DB | Hash không tương ứng | Tạo verifier mới từ password đã verify |
| Thay scrypt N/r/p trong record rồi verify | Digest không khớp | Rehash với salt mới |
| Lấy salt cố định để tiện migration | Làm yếu password storage | CSPRNG salt mới mỗi hash |
| Rehash khi password còn chưa verify | Có thể biến input attacker thành credential | Verify trước khi tạo hash mới |
| Update rehash không CAS | Ghi đè password change/reset | Version/old-hash conditional update |
| Hash old verifier bằng KDF mới để “migrate” | Không tương đương password gốc | Rehash on login/reset |
| Trả true từ check-needs-rehash như verify | Auth bypass | Tách check vs verify |
| API check true là tự hạ cost | Downgrade không có chủ đích | Policy quyết định hướng nâng cấp |
| Dùng defaults khác giữa nhiều instances | Rehash loop/policy drift | Target version thống nhất |
| Tạo hash mới trước khi old node đọc được | Login lỗi ngẫu nhiên | Verify-first rollout |
| Không giới hạn KDF concurrency | Memory-hard KDF gây DoS | Semaphore, queue, rate limits |
| Chỉ rate limit account | Password spraying diện rộng lọt | Source/global protection |
| Chỉ tăng counter sau verify sai | Burst KDF concurrent | Admission atomic trước KDF |
| Lưu encoded hash plaintext trong metrics | Rò dữ liệu xác thực | Aggregated metrics có quyền |
| KMS lỗi thì bỏ pepper | Hạ cấp xác thực | Fail closed |
| Đổi Unicode profile không version | Mật khẩu cũ login sai | Verify theo old profile, migrate có kiểm soát |
| Giữ legacy verify vô hạn không kế hoạch | Nợ bảo mật kéo dài | Thời hạn, monitoring, recovery |
| Coi KDF cost là tất cả | Vẫn có phishing, credential reuse | MFA/passkey và defense-in-depth |

## 26. Bài tập tình huống

Một ứng dụng có **500.000 tài khoản**. Database chứa ba nhóm verifier:

- **A:** bcrypt cost=10, chiếm 40% account.
- **B:** Argon2id m=32768 KiB, t=2, p=1, chiếm 45%.
- **C:** Argon2id m=65536 KiB, t=3, p=1, chiếm 15%.

Nhóm bảo mật muốn tạo hash mới bằng Argon2id m=65536 KiB, t=3, p=1. Auth service có nhiều instance, có phiên bản cũ chưa biết format mới, và một số tài khoản nhiều tháng không đăng nhập.

### Câu hỏi 1. Có thể tăng work factor cho 500.000 account ngay trong DB bằng UPDATE không?

**Gợi ý:** Không. Không có password gốc nên không thể tự đổi KDF parameters của hash cũ. Dùng rehash on login hoặc password reset có xác thực.

### Câu hỏi 2. A và B có thể được nâng cấp theo luồng nào?

**Gợi ý:** Verify password theo scheme/cost cũ được phép; nếu đúng và đủ policy, tạo Argon2id target với salt mới và CAS update.

### Câu hỏi 3. C có cần rehash không?

**Gợi ý:** Nếu C thực sự đáp ứng mọi target metadata/input profile/pepper policy, không cần rehash chỉ vì hash được tạo từ lâu.

### Câu hỏi 4. Vì sao phải nâng verify capability trước khi bật hash mới?

**Gợi ý:** Nếu một instance cũ không hiểu hash mới, người dùng có thể login thành công ở node mới nhưng thất bại ở node cũ.

### Câu hỏi 5. Nếu p99 login tăng mạnh sau khi bật target mới, nên kiểm tra gì?

**Gợi ý:** CPU throttling, KDF in-flight, queue depth, RSS, admission rate, chi phí verify/rehash, nguồn tải và phân bố policy giữa instances. Không tự động hạ cost cho mọi login khi bị tấn công.

### Câu hỏi 6. Nếu tài khoản dormant không đăng nhập, migration sẽ hoàn tất bằng cách nào?

**Gợi ý:** Không thể rehash khi không biết password. Có thể giữ verify legacy có hạn hoặc yêu cầu password reset/step-up khi người dùng quay lại.

### Câu hỏi 7. Nếu người dùng đổi mật khẩu đồng thời một request login đang rehash, điều gì bảo vệ record mới?

**Gợi ý:** CAS dựa trên verifier_revision/credential_version, kèm kiểm tra trạng thái trước cấp session.

### Câu hỏi 8. Có nên nâng bcrypt cost từ 10 lên 14 thay vì chuyển Argon2id không?

**Gợi ý:** Tùy ràng buộc và lộ trình migration, nhưng phải so sánh tradeoff: bcrypt CPU-only, 72-byte legacy, cost tăng gần lũy thừa và khả năng tương thích. Không có đáp án chung nếu thiếu threat model/capacity.

### Câu hỏi 9. Nếu một record Argon2id m=131072 KiB được app cũ đánh dấu needs-rehash vì target m=65536 KiB, có nên ghi lại không?

**Gợi ý:** Không tự downgrade chỉ vì parameters khác. Cần policy review và kiểm tra ngân sách verify an toàn.

### Câu hỏi 10. Nếu phần lớn người dùng dùng mật khẩu đã lộ, tăng cost có giải quyết được credential stuffing không?

**Gợi ý:** Không đủ. Work factor chống offline guessing, còn credential stuffing có thể dùng password đúng. Cần MFA/passkey, phát hiện abuse, login throttling và reset/notification theo sự cố.

## 27. Câu hỏi tự kiểm tra

**1. Work factor là gì?**  
Các tham số quyết định chi phí tính toán/bộ nhớ của password KDF khi hash và verify.

**2. Vì sao tăng cost không chỉ có lợi cho server?**  
Server cũng phải chạy KDF cho mỗi lần login; cost tăng ảnh hưởng latency, RAM/CPU và throughput.

**3. Argon2id có những tham số công việc chính nào?**  
m (memory), t (time/passes), p (parallelism).

**4. Tăng bcrypt cost từ 12 lên 13 có ý nghĩa gì?**  
Thường gần như nhân đôi công việc lõi, không phải tăng chính xác 1 đơn vị thời gian hoặc bảo mật.

**5. Ước lượng bộ nhớ lõi của scrypt dựa trên gì?**  
Khoảng 128 × N × r bytes, chưa tính overhead và implementation details.

**6. PBKDF2 tăng cost bằng cách nào?**  
Chủ yếu tăng iterations, đồng thời phải biết PRF và dkLen của verifier.

**7. Có thể đổi tham số m/t/p trong PHC string để tăng work factor không?**  
Không. Phải tính verifier mới từ password đã xác minh với tham số mới.

**8. Rehash on login làm gì?**  
Sau verify đúng, tạo hash mới với salt và target policy, rồi cập nhật DB có điều kiện.

**9. Vì sao cần CAS khi rehash?**  
Để không ghi đè password vừa đổi/reset ở request khác.

**10. Tăng cost có chống offline guessing hoàn toàn không?**  
Không. Nó tăng giá mỗi lần thử nhưng không tăng entropy mật khẩu và không loại bỏ phần cứng tấn công.

**11. Có nên chạy Argon2id verify với metadata memory_cost rất lớn không?**  
Không. Validate format/cost/resource limits trước KDF.

**12. KDF concurrency limit giúp gì?**  
Ngăn hàng trăm verify memory-hard cùng làm cạn RAM/CPU, kể cả khi mỗi account còn quota.

**13. Khi nào được xóa hỗ trợ bcrypt legacy?**  
Khi kế hoạch migration/recovery đã xử lý các record còn tồn tại và được phê duyệt; không chỉ vì hash mới dùng Argon2id.

**14. Check-needs-rehash true có tự động nghĩa hash yếu hơn không?**  
Không. Có thể chỉ là tham số khác target; policy phải tránh downgrade.

**15. Vì sao cần đo p95/p99 thay vì chỉ trung bình?**  
Vì tranh chấp CPU/RAM và queue có thể làm một nhóm người dùng gặp latency rất cao dù trung bình còn ổn.

## Ghi nhớ cốt lõi

**Tăng work factor là nâng chi phí mỗi lần đoán mật khẩu ngoại tuyến bằng cách điều chỉnh tham số của password KDF, nhưng chính máy chủ cũng phải trả chi phí đó khi xác minh.** Với Argon2id, đánh giá m/t/p; với bcrypt, hiểu cost tăng gần lũy thừa; với scrypt, xét N/r/p và RAM; với PBKDF2-HMAC, xét iterations/PRF. Chọn **cấu hình đã benchmark trên hạ tầng thật**, có rate limit và KDF concurrency budget. Duy trì **verify legacy + create current**, chỉ rehash từ **password đã verify**, tạo salt mới và dùng **CAS** chống ghi đè. Không chỉnh metadata cost trong hash, không tự downgrade, không để phiên bản ứng dụng tạo rehash loop và không giả định tăng cost giải quyết credential stuffing hoặc lộ plaintext. Kết hợp salt, mật khẩu khó đoán, MFA/passkey, giới hạn đăng nhập và quản lý phiên để bảo vệ toàn bộ vòng đời mật khẩu.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn Argon2id/scrypt/bcrypt/PBKDF2, work factor và nâng cấp hash.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limiting, MFA và chống account enumeration.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — khác biệt giữa password guessing, spraying và credential stuffing.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — phiên bản Argon2, memory/time/parallelism và đặc tính memory-hard.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — mô hình scrypt và tham số N/r/p.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC, salt và iteration count.
- [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — hash, verify và check_needs_rehash.
- [PHP password_needs_rehash](https://www.php.net/manual/en/function.password-needs-rehash.php) — đánh giá algorithm/options so với target policy.
- [Spring Security Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html) — migration password encoders và encoded format.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets và yêu cầu bảo vệ verifier.
