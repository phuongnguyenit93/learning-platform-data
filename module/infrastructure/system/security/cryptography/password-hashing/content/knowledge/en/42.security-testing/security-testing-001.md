# Test offline cracking resistance

**Test offline cracking resistance** là quá trình đánh giá mức độ một bộ password hash có thể chống lại việc đoán mật khẩu **ngoại tuyến** khi attacker đã lấy được password hash cùng salt và tham số KDF. Trong tình huống này, attacker không cần gửi request đến login API: họ có thể chạy thử ứng viên trên máy riêng, GPU hoặc cụm máy của mình. Vì vậy, rate limiting, CAPTCHA và lockout của ứng dụng **không giới hạn trực tiếp** số phép đoán từ một bản dump đã bị lộ.

Bài thuộc chương **Kiểm thử bảo mật** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Module tập trung vào lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa có thể giải mã, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt riêng, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Mục tiêu của bài là xây dựng **một phép đánh giá có kiểm soát, có thể lặp lại và có thể chuyển thành hành động khắc phục**, không phải chỉ chạy một công cụ crack rồi nhìn số password tìm được.

> **Nguyên tắc:** chỉ thử nghiệm trên hash được tạo từ tài khoản/password giả lập hoặc dữ liệu mà tổ chức đã cho phép rõ ràng. Không lấy credential dump của bên thứ ba, dữ liệu rò rỉ công khai hay mật khẩu thật của người dùng để thử. Giữ corpus và kết quả thử nghiệm trong môi trường cách ly; không ghi plaintext password, hash đầy đủ, token hoặc pepper vào log/report thông thường.

## 1. Offline cracking là gì?

Khi database bị lộ, attacker có thể nhận được các record như:

```text
account_id | password_hash | scheme | salt/cost metadata
---------------------------------------------------------
1001      | $argon2id$... | argon2id | m/t/p + salt + tag
1002      | $2b$...       | bcrypt   | cost + salt + output
1003      | ...           | scrypt   | N/r/p + salt + digest
1004      | ...           | pbkdf2   | PRF/iterations + salt + digest
```

Attacker chọn một candidate password, chạy cùng thuật toán và tham số với salt tương ứng, rồi so kết quả hoặc gọi verifier. Nếu match, họ đã tìm được password candidate. Quá trình này diễn ra **không cần kết nối đến ứng dụng**.

```mermaid
flowchart TD
    A["Lộ password hash database"] --> B["Attacker có hash + salt + KDF metadata"]
    B --> C["Tạo candidate password"]
    C --> D["Chạy KDF với salt/cost của record"]
    D --> E{"Candidate khớp?"}
    E -->|Có| F["Tìm được password"]
    E -->|Không| G["Thử candidate tiếp theo"]
    G --> C
    F --> H["Có thể thử credential stuffing / truy cập tài khoản"]
```

**Salt không phải bí mật**: attacker thường có nó cùng hash. Salt riêng giúp mỗi password có output riêng, làm precomputed rainbow table kém hữu ích và ngăn nhận diện trực tiếp các password giống nhau qua hash giống nhau. Salt không làm candidate khó đoán hơn theo nghĩa entropy.

**KDF cost** là yếu tố khiến mỗi candidate tốn tài nguyên. Argon2id và scrypt còn chủ động dùng bộ nhớ, làm tăng chi phí cho phần cứng chuyên dụng. bcrypt và PBKDF2 chủ yếu tăng công việc CPU.

### Online guessing và offline cracking khác nhau

| Thuộc tính | Online guessing | Offline cracking |
| --- | --- | --- |
| Nơi thử candidate | Login/reset API | Máy riêng sau khi lấy hash |
| Rate limiting của app | Có thể giới hạn | Không tác động trực tiếp |
| CAPTCHA/lockout | Có thể tăng chi phí attacker | Không áp dụng |
| Tốc độ thử | Bị ảnh hưởng network/server policy | Phụ thuộc attacker hardware và KDF |
| Dữ liệu cần có | Endpoint và account | Hash, salt, metadata; có thể cần pepper |
| Biện pháp chính | Rate limit, MFA, bot defense, risk control | Password đủ mạnh, KDF phù hợp/cost cao, salt, pepper tách biệt và bảo vệ database |

Một hệ thống có thể chống online brute force tốt nhưng vẫn có password hash yếu để crack offline. Ngược lại, KDF mạnh không ngăn attacker đoán mật khẩu qua login API nếu không có rate limiting.

## 2. Mục tiêu và phạm vi kiểm thử

Một test plan tốt trả lời được:

1. **KDF hiện tại có được cấu hình đúng không?** Scheme, version, cost, salt length, tag length, text profile.
2. **Password population có dễ đoán không?** Từ mật khẩu giả lập đại diện cho các kiểu lựa chọn của người dùng.
3. **Legacy record còn tồn tại bao nhiêu?** bcrypt cost thấp, PBKDF2 iterations cũ, SHA-1/SHA-256 thuần hoặc scheme đã deprecated.
4. **Attacker budget giả định là gì?** CPU/GPU, thời gian, số thiết bị, nguồn candidate và khả năng có pepper.
5. **Kết quả có lặp lại được không?** Phiên bản tool, hardware, dataset, command/config và seed đã được ghi nhận.
6. **Khắc phục nào có tác động lớn nhất?** Nâng KDF cost, reset nhóm rủi ro, tăng chất lượng password, thêm MFA/passkey, sửa encoding hoặc loại bỏ hash cũ.

### Những gì bài kiểm thử không thể chứng minh

- Không thể chứng minh “không password nào crack được” chỉ vì một wordlist không tìm thấy candidate.
- Không thể suy ra mọi mật khẩu thật đều có entropy như test corpus tổng hợp.
- Không thể lấy số giây trên một GPU rồi áp thẳng cho attacker có phần cứng khác.
- Không thể xem rate limit là biện pháp chống offline cracking.
- Không thể kết luận KDF an toàn chỉ bằng việc chọn tên Argon2id; tham số, implementation và password population đều quan trọng.
- Không thể chứng minh pepper an toàn nếu không kiểm tra cả đường truy cập secret manager/KMS.

## 3. Threat model và attacker budget

Trước khi chạy benchmark, mô tả attacker mà tổ chức muốn đánh giá. Nếu không có budget rõ, con số “crack rate” không có ý nghĩa so sánh.

| Yếu tố | Câu hỏi cần chốt |
| --- | --- |
| Dữ liệu attacker lấy được | Chỉ password hash? Cả salt/cost? Account metadata? Pepper? |
| Phần cứng | CPU phổ thông, GPU, nhiều GPU, cloud instance hay cluster? |
| Thời gian | 1 giờ, 24 giờ, 7 ngày hay dài hơn? |
| Candidate source | Từ điển phổ biến, biến thể, mask, password giả lập theo policy? |
| Kiến thức mục tiêu | Ngôn ngữ, quy tắc password, tên tổ chức? Chỉ dùng thông tin giả lập được phê duyệt |
| Mục tiêu | Một tài khoản giá trị cao hay tỷ lệ crack trên toàn bộ population? |
| Pepper | Attacker không có pepper, hay giả định cả secret đã bị compromise? |
| KDF metadata | Có đầy đủ PHC/encoded hash hay chỉ record custom? |

### Xây dựng nhiều kịch bản

**Scenario A — Database-only exposure:** attacker có password hash, salt và KDF metadata; pepper vẫn được giữ trong KMS/HSM và không bị lộ.

**Scenario B — Hash + metadata exposure:** attacker có cả account identifiers, password policy hints và các trường có thể hỗ trợ đoán. Không đưa dữ liệu cá nhân thật vào test; mô phỏng bằng dữ liệu tổng hợp.

**Scenario C — Pepper compromise:** giả định attacker có thể dùng pepper/key tương ứng. Đánh giá mức độ giảm bảo vệ khi secret độc lập bị lộ và quy trình rotation/reset.

**Scenario D — Legacy migration:** một phần tài khoản vẫn dùng bcrypt/PBKDF2/scrypt profile cũ hoặc thuật toán deprecated. Đo riêng từng cohort để xác định nhóm rủi ro.

### Định nghĩa budget

Ví dụ một profile lab:

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Hardware | 1 CPU server test + 1 GPU lab được cấp phép |
| Thời lượng | 2 giờ cho mỗi profile |
| Corpus | 500 account giả lập |
| Candidate sources | Dictionary nhỏ nội bộ tổng hợp, rule set giới hạn, mask theo policy giả lập |
| KDF profiles | Argon2id, bcrypt, scrypt, PBKDF2 với tham số đã ghi |
| Pepper | Scenario riêng; mặc định không xuất pepper vào lab |
| Output | Candidate count, crack coverage, elapsed time, resource usage, tool version |

Các con số này chỉ là **ví dụ lập kế hoạch**, không phải chuẩn bảo mật hoặc lời hứa về năng lực attacker.

## 4. Dùng dữ liệu tổng hợp và môi trường cách ly

Test offline cracking cần một corpus có thể đo lường nhưng không được tạo ra một bản sao mới của credential thật.

### Corpus phù hợp

- Password giả lập do test harness sinh ra;
- Password mẫu đã được viết riêng cho lab, không trùng với credential production;
- Các lớp mật khẩu có chủ đích: dễ đoán, phrase dài, random-generated, Unicode, reused-pattern giả lập;
- Hash do chính test harness tạo với salt ngẫu nhiên riêng;
- Metadata KDF được ghi lại để đối chiếu.

### Không dùng

- Dump database khách hàng hoặc nhân viên;
- File credential bị rò rỉ tải từ internet;
- Password manager export của cá nhân;
- Log production có password hoặc reset token;
- Pepper/key production;
- Wordlist chứa dữ liệu cá nhân chưa được phép sử dụng.

### Cách cô lập

1. Dùng tài khoản, database và KMS test riêng;
2. Tắt kết nối outbound không cần thiết;
3. Không mount production secret hoặc backup production;
4. Đặt quota CPU/RAM và thời hạn test;
5. Mã hóa corpus, hash file và kết quả;
6. Hạn chế người được đọc plaintext test password;
7. Xóa hoặc lưu giữ artifact theo thời hạn được duyệt.

**Một test corpus tổng hợp vẫn có thể nhạy cảm** nếu nó mô phỏng chính sách nội bộ hoặc chứa password pattern mà tổ chức không muốn công khai. Phân quyền và retention vẫn cần thiết.

## 5. Thiết kế password corpus để đánh giá

Không nên chỉ tạo 500 chuỗi ngẫu nhiên dài rồi kết luận password policy tốt. Cần có các nhóm đại diện cho nhiều cách người dùng chọn mật khẩu.

| Nhóm test | Ví dụ mô tả | Mục tiêu |
| --- | --- | --- |
| Common/simple | Từ đơn, chuỗi bàn phím, mẫu số đơn giản | Kiểm tra candidate dictionary cơ bản |
| Organization-pattern synthetic | Tên công ty giả + năm giả + ký tự | Kiểm tra pattern dễ dự đoán theo policy giả lập |
| Seasonal/date pattern | Từ giả + tháng/năm | Đo độ dễ đoán theo quy tắc phổ biến |
| Reused-pattern synthetic | Cùng mẫu với suffix thay đổi | Đánh giá rule-based mutation |
| Passphrase | Nhiều từ độc lập, đủ dài | Đo lợi ích độ dài/entropy |
| Random-generated | Chuỗi ngẫu nhiên từ CSPRNG | Làm baseline cho mật khẩu có entropy cao |
| Unicode | Tiếng Việt có dấu, composed/decomposed, emoji | Kiểm tra encoding/normalization consistency |
| Long input | Vượt giới hạn lịch sử bcrypt 72 byte | Kiểm tra truncation/profile migration |
| Legacy fixture | Hash tạo bằng cost cũ | Đánh giá cohort cần nâng cấp |

### Phân bố quan trọng hơn số lượng đơn thuần

Corpus cần ghi rõ số lượng mỗi nhóm, cách sinh và seed (nếu seed không chứa secret). Không để nhóm random-generated chiếm gần toàn bộ corpus nếu muốn đánh giá rủi ro của lựa chọn người dùng thực tế. Ngược lại, không chỉ tạo password yếu vì như vậy sẽ đánh giá quá bi quan.

### Không đưa password thật vào report

Report nên dùng:

- Tổng số mẫu;
- Số lượng theo nhóm;
- Tỷ lệ match theo nhóm;
- Thời gian và số candidate trước match;
- Hash profile/KDF policy;
- Mã fixture không định danh.

Không đưa plaintext candidate, email, username hoặc encoded hash đầy đủ vào dashboard/report thông thường. Nếu cần debug một fixture, dùng ID giả và kho test được kiểm soát.

## 6. Password entropy và giới hạn của phép đo

Entropy là cách mô tả mức độ khó đoán trong một mô hình phân bố. Nếu một chuỗi được sinh đồng đều từ alphabet có `N` ký tự và có độ dài `L`, entropy lý thuyết là:

\[
H = L \log_2(N)\ \text{bits}.
\]

Ví dụ một chuỗi 16 ký tự được chọn đồng đều từ 62 ký tự:

\[
H = 16 \log_2(62) \approx 95.3\ \text{bits}.
\]

Đây là entropy **của quá trình sinh giả định**, không phải kết luận rằng mọi password 16 ký tự do con người tự chọn có 95.3 bits. Người dùng thường chọn mẫu có cấu trúc; attacker ưu tiên các candidate có xác suất cao thay vì thử mọi chuỗi.

### Vì sao composition rules không chứng minh entropy?

Một password có chữ hoa, chữ thường, số và ký tự đặc biệt vẫn có thể là mẫu phổ biến như từ đơn + năm + dấu chấm than. Kẻ tấn công dùng rule/mask để ưu tiên những pattern đó. Độ dài, tính độc lập của passphrase và cách sinh quan trọng hơn việc chỉ đếm loại ký tự.

### Đánh giá password corpus

Nên phân tích:

- Tỷ lệ candidate tìm thấy theo thứ tự thử;
- Nhóm password nào bị tìm thấy sớm;
- Phân bố độ dài và byte length;
- Pattern lặp lại giữa các fixture;
- Tỷ lệ password được sinh ngẫu nhiên so với do người chọn;
- Ảnh hưởng của Unicode normalization;
- Password reuse trong corpus giả lập.

**Không tính entropy bằng cách chỉ đếm số lớp ký tự xuất hiện** rồi lấy số bit đó làm bằng chứng chắc chắn. Cần mô tả mô hình sinh password và giả định attacker.

## 7. So sánh KDF dưới góc nhìn offline cracking

Các KDF không làm password yếu trở nên mạnh tuyệt đối. Chúng làm mỗi candidate tốn chi phí hơn.

| Thuật toán | Đặc tính | Tham số cần ghi nhận | Điểm cần kiểm thử |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard; biến thể hybrid kết hợp cách truy cập bộ nhớ kiểu Argon2i và Argon2d | Version, memory cost, time cost, parallelism, salt/tag length | RAM/throughput, profile PHC, verifier bounds |
| **bcrypt** | CPU-hard, cost lũy thừa | Prefix/variant, cost, salt, output | 72-byte input behavior, cost cũ, thư viện |
| **scrypt** | Memory-hard | N, r, p, dkLen, salt | Memory bound, maxmem, format/version |
| **PBKDF2-HMAC** | CPU-hard, lặp PRF | PRF/hash, iterations, dkLen, salt | Iteration count, runtime/GPU throughput, policy compliance |

### Argon2id

Argon2id thường là lựa chọn mặc định tốt cho hệ thống mới khi thư viện và môi trường hỗ trợ. Memory cost làm attacker phải cấp phát nhiều RAM cho mỗi candidate; time cost tăng lượng công việc; parallelism điều chỉnh lane xử lý. Benchmark phải xem đồng thời memory bandwidth, RAM/VRAM và số phép thử đồng thời.

### bcrypt

bcrypt có hệ sinh thái lâu đời và encoded format phổ biến. Cost tăng làm thời gian CPU tăng mạnh. Cần đặc biệt kiểm tra **giới hạn input 72 byte** trong nhiều implementation/lịch sử bcrypt. Đừng cắt mật khẩu mới âm thầm hoặc rehash một candidate dài khi verifier cũ đã bỏ qua phần đuôi.

### scrypt

scrypt là KDF memory-hard. `N` và `r` ảnh hưởng đáng kể tới memory/work; `p` ảnh hưởng parallelization/workload. Cần validate tham số trước KDF và đảm bảo implementation có memory limit rõ.

### PBKDF2

PBKDF2 là KDF lặp HMAC, thường được hỗ trợ rộng và có thể phù hợp trong môi trường có yêu cầu tương thích/tiêu chuẩn cụ thể. Nó không memory-hard như Argon2id/scrypt. Cần ghi PRF và iterations, không chỉ nói “PBKDF2” chung chung.

### Không so số cost trực tiếp giữa thuật toán

Argon2id `m=65536,t=3`, bcrypt `cost=12`, scrypt `N=32768,r=8,p=1` và PBKDF2 `600000 iterations` không nằm trên một thang đo chung. So sánh bằng **benchmark trên cùng hardware, cùng môi trường, cùng budget** và phân tích khả năng attacker tối ưu phần cứng.

## 8. Salt, pepper và tính toàn vẹn của test fixture

### Salt riêng cho từng hash

Mỗi password hash mới cần salt ngẫu nhiên riêng bằng **CSPRNG**. Salt thường lưu cùng encoded hash/metadata và được dùng lại khi verify. Không dùng:

- Một salt chung toàn hệ thống;
- Username/account ID làm salt;
- Timestamp, pod ID hoặc worker ID;
- Salt cố định trong production.

Trong test vector có thể dùng salt cố định để tái lập output, nhưng fixture đó chỉ dùng trong lab; production luôn sinh salt mới.

### Kiểm tra salt uniqueness

Test harness nên kiểm tra:

- Mỗi record mới có salt;
- Salt không rỗng và có độ dài theo policy;
- Salt được lưu đúng format;
- Hai lần hash cùng password thường tạo output khác nhau vì salt khác;
- Verifier vẫn chấp nhận password đúng từ từng encoded hash.

Không kỳ vọng hai worker tạo cùng password phải tạo ra cùng chuỗi hash. Ngược lại, nếu production record có salt giống nhau hàng loạt, cần điều tra CSPRNG, code path và serialization.

### Pepper

Pepper là secret bổ sung nếu hệ thống dùng; nó cần nằm ngoài database/backup cùng hash, thường trong KMS/HSM/secret manager. Test nên có ít nhất hai kịch bản:

1. Attacker có hash/salt/cost nhưng **không có pepper**;
2. Giả định pepper/key bị compromise để hiểu blast radius và quy trình rotation/reset.

Không đưa pepper thật vào lab cracking tool hoặc report. Dùng key giả lập riêng và kiểm tra access control/key ID. Nếu pepper bị mất, verifier có thể không còn kiểm tra được record cũ; phải có kế hoạch recovery/reset.

### Hash format và metadata integrity

Encoded hash là đầu vào có cấu trúc. Test cần phát hiện:

- Scheme/prefix không khớp cột metadata;
- PHC version hoặc tham số không hỗ trợ;
- Cost vượt giới hạn;
- Salt/tag bị cắt;
- Base64/encoding lỗi;
- Record quá dài;
- Unknown scheme;
- Pepper key ID không tồn tại/không được cấp quyền.

Không fallback sang SHA-256 hoặc thử nhiều thuật toán tùy tiện nếu parse/verify thất bại.

## 9. Xây dựng kế hoạch tấn công giả lập

Một test offline cracking có thể gồm nhiều loại candidate strategy. Mỗi strategy đại diện một giả định attacker; không có một wordlist duy nhất bao phủ tất cả.

| Strategy | Ý tưởng | Điều cần đo |
| --- | --- | --- |
| Dictionary | Thử các từ/cụm từ phổ biến trong corpus lab | Candidate count và match coverage |
| Rule-based mutation | Biến thể hoa/thường, suffix số, ký tự thay thế | Nhóm pattern bị đoán |
| Mask | Thử theo cấu trúc/độ dài giả định | Candidate space và throughput |
| Hybrid | Ghép từ với suffix/prefix | Tác động của pattern lặp |
| Passphrase candidates | Thử các cụm từ có cấu trúc trong fixture | Độ độc lập và độ dài |
| Random search | Candidate sinh theo alphabet/budget | Chi phí tăng theo entropy giả định |
| Legacy cohort | Chạy riêng các profile KDF cũ | Tài khoản/hash policy cần nâng |

### Thứ tự thử có ý nghĩa

Attacker thường ưu tiên candidate có xác suất cao. Vì vậy, không chỉ ghi “đã thử 10 triệu candidate”; cần ghi **strategy, thứ tự, phân bố và budget**. Hai chiến dịch có cùng số candidate có thể cho crack coverage rất khác nhau.

### Kiểm soát test budget

- Đặt thời gian và số candidate tối đa;
- Đặt CPU/GPU/RAM quota;
- Dừng tự động khi hết budget;
- Không chạy đồng thời nhiều chiến dịch làm sai kết quả benchmark;
- Không dùng cloud GPU ngoài phạm vi phê duyệt;
- Lưu tool version và cấu hình;
- Không để candidate/password ra terminal history hoặc shell trace.

## 10. Chuẩn bị hash fixture cho lab

Một fixture tốt gồm **password giả**, **encoded hash được tạo bởi thư viện thật**, **policy metadata** và **nhãn nhóm test**. Không tự chế encoded hash bằng cách ghép chuỗi để mô phỏng format.

### Ví dụ cấu trúc fixture

```json
{
  "fixture_id": "lab-argon2id-0001",
  "cohort": "synthetic-passphrase",
  "scheme": "argon2id",
  "policy_id": "lab-argon2id-v1",
  "text_profile": "nfc-utf8-v1",
  "password_source": "synthetic-generator",
  "created_at": "2026-11-29T00:00:00Z",
  "password_hash": "<generated PHC string>"
}
```

Đây là schema minh họa. Nếu file fixture cần lưu plaintext test password để đối chiếu, hãy để nó trong **kho test riêng được mã hóa và phân quyền**, tách khỏi file hash input cho công cụ cracking. File hash dùng trong chiến dịch chỉ cần encoded hash/metadata và ID giả.

### Cần giữ nguyên metadata

Đối với mỗi fixture, lưu:

- Scheme và version;
- Cost parameters thực tế;
- Salt length và tag/digest length;
- Text profile/normalization;
- Thư viện và version tạo hash;
- Loại password giả lập;
- KDF creation policy ID;
- Hardware/runtime profile dùng để benchmark.

Nếu thay đổi một tham số, tạo profile mới hoặc version mới; không sửa đè kết quả cũ khiến không thể so sánh.

## 11. Benchmark KDF riêng với crack campaign

Có hai câu hỏi khác nhau:

**Benchmark KDF:** server hoặc attacker hardware thực hiện được bao nhiêu phép dẫn xuất/xác minh mỗi giây, với CPU/RAM/VRAM và concurrency nào?

**Crack campaign:** trong một tập candidate và một budget cụ thể, có bao nhiêu password fixture được tìm thấy và cần bao nhiêu candidate/thời gian?

Không trộn hai kết quả. KDF benchmark đo chi phí phép tính; crack campaign đo khả năng tìm candidate trong **mô hình password distribution và candidate strategy đã chọn**.

### Benchmark nên ghi

| Trường | Ví dụ |
| --- | --- |
| Tool/library version | argon2-cffi version, hashcat version |
| KDF profile | Argon2id m/t/p; bcrypt cost; scrypt N/r/p; PBKDF2 PRF/iterations |
| Hardware | CPU model, core quota, RAM, GPU model/VRAM |
| Runtime | OS, driver, container/cgroup limits |
| Concurrency | 1, 2, 4, 8 phép |
| Warm-up | Số lần chạy bỏ qua trước khi đo |
| Samples | Số phép verify/hash được đo |
| Statistics | p50, p95, p99, min/max |
| Resource | CPU utilization, RSS/peak memory, throttling |
| Result | ops/sec, latency, error/timeout |

### Không so benchmark trên môi trường khác nhau

Nếu Argon2id chạy trong container giới hạn 2 CPU/1 GiB RAM còn bcrypt chạy trực tiếp trên host 32 core, kết quả không phản ánh công bằng. Cần chạy cùng hardware/limits hoặc ghi rõ khác biệt và không kết luận hơn kém chỉ từ throughput thô.

### Benchmark server và attacker có mục tiêu khác nhau

Server thường tối ưu để xác minh an toàn mà vẫn đáp ứng SLO. Attacker tối ưu số candidate trên phần cứng của họ. GPU có thể cải thiện mạnh với một số KDF, nhưng memory-hard KDF làm bài toán bị giới hạn bởi memory capacity/bandwidth. **Không dùng throughput của server CPU để suy ra trực tiếp tốc độ attacker GPU**.

## 12. Dùng công cụ kiểm thử trong lab được phê duyệt

Các công cụ phổ biến như **Hashcat** hoặc **John the Ripper** có thể giúp kiểm tra định dạng, benchmark và chạy candidate campaign trên fixture tổng hợp. Chỉ dùng chúng trong môi trường được phê duyệt với hash giả do chính test harness tạo.

### Hashcat

Hashcat hỗ trợ nhiều hash mode và hardware backend. Mã mode và hỗ trợ định dạng phụ thuộc phiên bản/cấu hình cài đặt; **không đoán mode ID từ tên thuật toán**. Tra tài liệu của đúng bản cài, xác nhận fixture parse đúng và dùng một fixture lab trước khi chạy toàn bộ corpus.

Ví dụ lệnh benchmark theo mode đã xác minh:

```bash
# Chỉ benchmark mode được hỗ trợ trên máy lab.
hashcat --benchmark --hash-type MODE_ID
```

Thay `MODE_ID` bằng mode ID đã xác minh trong tài liệu của phiên bản đang cài.

Ví dụ mẫu lệnh dictionary campaign trên **file hash tổng hợp của lab**:

```bash
# lab-hashes.txt chỉ chứa fixture do nhóm test tạo.
# lab-candidates.txt là corpus candidate tổng hợp đã được phê duyệt.
hashcat --hash-type MODE_ID \
  --attack-mode 0 \
  lab-hashes.txt \
  lab-candidates.txt
```

Thay `MODE_ID` bằng mode ID đã xác minh; tên file là ví dụ trong thư mục lab.

Không đặt password/hash production vào command line hoặc shell history. Không gửi kết quả có plaintext candidate vào ticket/dashboard rộng quyền. Với dữ liệu lab, chỉ giữ số lượng match và fixture ID; nếu cần xem plaintext đã tìm thấy để xác minh test, dùng kho riêng có quyền truy cập hẹp.

### John the Ripper

John the Ripper có thể benchmark định dạng được hỗ trợ và chạy wordlist trên fixture. Cần kiểm tra build/format support (ví dụ bản Jumbo) và format đúng; không tự chuyển đổi chuỗi hash bằng cách cắt bỏ metadata để ép công cụ nhận.

```bash
# Kiểm tra benchmark của format đã được xác minh trên fixture.
john --test --format=FORMAT_NAME

# Campaign chỉ trên file fixture tổng hợp và wordlist lab.
john --format=FORMAT_NAME \
  --wordlist=lab-candidates.txt \
  lab-hashes.txt
```

Thay `FORMAT_NAME` bằng format name đã xác minh trong build đang dùng.

### Kiểm tra parser trước khi chạy campaign

1. Tạo một fixture với password giả đã biết;
2. Verify fixture bằng thư viện ứng dụng;
3. Kiểm tra tool nhận đúng scheme/format;
4. Chạy một candidate đúng và một candidate sai trong lab;
5. Xác nhận kết quả khớp với verifier của ứng dụng;
6. Chạy chiến dịch có budget;
7. Lưu tool version, mode/format, hardware và candidate strategy.

**Nếu tool không hỗ trợ một format**, không được kết luận hash đó không thể crack. Chỉ ghi `unsupported_by_tool` và dùng một verifier/benchmark phù hợp khác.

## 13. Ví dụ Python: tạo và kiểm tra fixture Argon2id

Ví dụ dưới đây dùng `argon2-cffi` để tạo hash cho một password **giả lập**, rồi thử một danh sách candidate nhỏ do nhóm test kiểm soát. Mục đích là chứng minh cách xây dựng fixture và ghi nhận coverage, không phải công cụ kiểm tra credential production.

```python
from time import perf_counter
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

# Chỉ là dữ liệu giả được tạo riêng cho lab.
synthetic_passwords = {
    "lab-001": "LabOnly-Blue-River-2031!",
    "lab-002": "Synthetic-Passphrase-Cedar-Window",
}

# Mỗi lần hash tự sinh salt mới.
records = {
    fixture_id: hasher.hash(password)
    for fixture_id, password in synthetic_passwords.items()
}

# Candidate set giả lập; không lấy từ tài khoản hoặc dump thật.
candidates = [
    "Welcome123!",
    "LabOnly-Blue-River-2031!",
    "Summer2026!",
    "Synthetic-Passphrase-Cedar-Window",
]

matches = []
attempts = 0
started = perf_counter()

for fixture_id, encoded_hash in records.items():
    for candidate in candidates:
        attempts += 1
        try:
            matched = hasher.verify(encoded_hash, candidate)
        except VerifyMismatchError:
            matched = False
        if matched:
            # Chỉ ghi fixture ID, không in candidate hoặc encoded hash.
            matches.append(fixture_id)
            break

elapsed = perf_counter() - started
print({
    "fixtures": len(records),
    "candidate_count": len(candidates),
    "attempts": attempts,
    "matches": len(matches),
    "matched_fixture_ids": matches,
    "elapsed_seconds": round(elapsed, 3),
})
```

**Lưu ý:** code cố ý dùng password giả viết trong file lab. Không chép đoạn này rồi thay bằng danh sách password thật. Trong một harness thực tế, candidate/fixture secret nên được cấp từ test secret store và không được in ra log. Với campaign lớn, cần giới hạn thời gian, số candidate và concurrency.

### Vì sao dùng verify() thay vì hash rồi so chuỗi?

`hasher.hash(candidate)` thường tạo salt mới, nên encoded output khác với stored hash ngay cả khi password đúng. `hasher.verify(stored_hash, candidate)` sử dụng salt và tham số trong record để xác minh. Cùng nguyên tắc đó áp dụng cho bcrypt/scrypt/PBKDF2: dùng verifier đúng format, không so raw hash được tạo mới bằng salt khác.

## 14. Đo latency và throughput có ý nghĩa

Một campaign cần ghi **thời gian trên mỗi profile và concurrency**. Ví dụ đo lặp lại một số lần verify fixture:

```python
from time import perf_counter
from statistics import median
from argon2 import PasswordHasher, Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

fixture_password = "LabOnly-Generated-Password-For-Benchmark"
stored = hasher.hash(fixture_password)

# Warm-up để tránh đo lần khởi tạo đầu tiên.
for _ in range(3):
    hasher.verify(stored, fixture_password)

durations = []
for _ in range(30):
    start = perf_counter()
    hasher.verify(stored, fixture_password)
    durations.append(perf_counter() - start)

ordered = sorted(durations)
p50 = median(ordered)
p95 = ordered[int(0.95 * (len(ordered) - 1))]
p99 = ordered[int(0.99 * (len(ordered) - 1))]

print({
    "samples": len(durations),
    "p50_ms": round(p50 * 1000, 2),
    "p95_ms": round(p95 * 1000, 2),
    "p99_ms": round(p99 * 1000, 2),
})
```

Đây là phép đo đơn giản, chưa đo concurrency, CPU/RAM, cgroup throttling hoặc attacker GPU. Với 30 mẫu, p95/p99 chỉ có ý nghĩa hạn chế; benchmark chính thức cần nhiều mẫu hơn và môi trường ổn định. Không so kết quả từ máy khác nhau nếu không ghi rõ hardware/runtime.

## 15. Chỉ số cần báo cáo

Một báo cáo có thể chia thành bốn nhóm:

### KDF profile

- Scheme, version và policy ID;
- Cost parameters;
- Salt/tag length;
- Số record theo profile;
- Tỷ lệ record legacy/deprecated;
- Tỷ lệ metadata không hợp lệ hoặc không được hỗ trợ.

### Crack campaign

- Số fixture tổng;
- Candidate strategy và candidate count;
- Số fixture được tìm thấy;
- Crack coverage tổng và theo nhóm;
- Candidate rank/attempt count khi tìm thấy;
- Elapsed time và budget đã dùng;
- Số fixture chưa tìm thấy (không có nghĩa là không thể crack).

### Resource benchmark

- p50/p95/p99 KDF latency;
- Candidate verification throughput;
- CPU utilization/throttling;
- RSS/peak RAM;
- GPU/VRAM utilization nếu được dùng;
- Concurrency, queue wait và error rate.

### Control effectiveness

- Salt uniqueness/format validation;
- Pepper key separation/access test;
- Cost guard rejection;
- Unsupported/deprecated scheme handling;
- Unicode/text profile consistency;
- Rate limit/MFA/session controls (đánh giá riêng với offline cracking);
- Remediation owner, due date và retest status.

### Tính crack coverage

Nếu có `N` fixture và `C` fixture được tìm thấy trong budget:

\[
\text{Crack coverage} = \frac{C}{N}\times 100\%.
\]

Ví dụ 18/500 fixture được tìm thấy:

\[
\frac{18}{500}\times 100\%=3.6\%.
\]

Con số 3.6% chỉ mô tả corpus và candidate budget đã thử. Nó **không** có nghĩa 96.4% tài khoản thật an toàn hoặc không thể crack. Cần tách coverage theo nhóm password, KDF profile và candidate strategy.

### Candidate rank

Nếu một fixture được tìm thấy ở candidate thứ 12, nó có thể dễ đoán hơn fixture được tìm thấy ở candidate thứ 900. Candidate rank giúp hiểu **mức ưu tiên của mẫu đoán**, nhưng phụ thuộc thứ tự wordlist/rule/mask. Ghi rõ strategy và thứ tự để người khác diễn giải được.

## 16. So sánh profile KDF trên cùng một budget

Để so Argon2id, bcrypt, scrypt và PBKDF2:

1. Tạo password fixture giống nhau về population nhưng mỗi scheme có salt riêng;
2. Chọn tham số theo policy/benchmark được phê duyệt cho từng KDF;
3. Chạy cùng candidate strategy và cùng thời gian/budget trên hardware tương đương;
4. Đo candidate throughput, resource usage và crack coverage;
5. Chạy concurrency test để xác định tác động của memory/CPU;
6. Ghi giới hạn của tool support cho từng scheme;
7. Không diễn giải cost number giữa thuật toán như cùng một đơn vị.

### Bảng kết quả minh họa

| Profile | Verify latency p50 | Candidate throughput lab | RAM/worker ước lượng | Crack coverage trong budget |
| --- | ---: | ---: | ---: | ---: |
| Argon2id lab profile A | 180 ms | 5.5/s | 64 MiB + overhead | 3.6% |
| bcrypt lab profile B | 95 ms | 10.5/s | Thấp hơn memory-hard KDF | 3.6% |
| scrypt lab profile C | 150 ms | 6.7/s | 32 MiB + overhead | 3.6% |
| PBKDF2 lab profile D | 70 ms | 14.2/s | Thấp hơn memory-hard KDF | 3.6% |

**Tất cả số liệu trên là giả định minh họa**, không phải kết quả benchmark thật hoặc khuyến nghị cost. Nếu candidate strategy không tìm được khác biệt trong corpus nhỏ, điều đó không chứng minh các KDF tương đương. Khả năng chống offline cracking còn phụ thuộc phần cứng attacker, memory bandwidth, GPU optimization, password distribution và tham số cụ thể.

### So sánh công bằng

Không hạ cost một thuật toán chỉ để latency bằng thuật toán khác. Hãy chọn current policy phù hợp threat model và khả năng server, rồi benchmark **chi phí của attacker** và **chi phí của verifier**. Một KDF có latency server thấp hơn không tự động có khả năng chống crack tốt hơn.

## 17. Kiểm tra Unicode, byte length và normalization

Một candidate password là chuỗi ký tự; KDF xử lý byte. Nếu hai node chuẩn hóa Unicode khác nhau, cùng nội dung người dùng nhìn thấy có thể thành byte sequence khác nhau.

Các fixture nên có:

- Tiếng Việt có dấu;
- Ký tự composed và decomposed (ví dụ chữ có dấu được biểu diễn bằng một code point hoặc tổ hợp);
- Emoji và ký tự ngoài BMP;
- Khoảng trắng đầu/cuối;
- Password dài tính theo ký tự và theo byte;
- Input có ký tự null/control nếu policy có xử lý;
- Password vượt giới hạn bcrypt 72 byte trong profile legacy.

### Text profile phải được version hóa

Record có thể ghi `raw-utf8-v1` hoặc `nfc-utf8-v1` theo policy. Khi verify, dùng đúng quy tắc của record. Không tự thêm trim, lowercase hoặc normalization mới vào một hệ thống cũ mà không có migration plan.

### Bcrypt 72 byte

Nhiều implementation bcrypt xử lý tối đa 72 byte; behavior với input dài có thể là truncate hoặc reject tùy thư viện/version. Test cần xác định behavior lịch sử của hệ thống. Nếu hai password khác nhau sau byte thứ 72 nhưng verifier cũ coi như nhau, không rehash mù một candidate dài sang KDF mới vì điều đó có thể biến một trong nhiều chuỗi tương đương thành credential mới. Có thể yêu cầu người dùng đặt mật khẩu mới theo flow đã xác minh.

## 18. Test legacy hash và thuật toán deprecated

Offline cracking resistance không chỉ là current policy. Một database có thể còn nhiều profile lịch sử.

| Legacy profile | Rủi ro cần đánh giá | Hành động |
| --- | --- | --- |
| Plain SHA-256/SHA-1(password) | Rất nhanh, dễ thử candidate | Ưu tiên migration/reset, không tiếp tục tạo mới |
| MD5 hoặc hash nhanh khác | Rất nhanh, không phù hợp password storage | Loại bỏ theo migration plan |
| bcrypt cost thấp | CPU work thấp hơn current policy | Rehash sau verify thành công hoặc reset theo rủi ro |
| PBKDF2 iterations thấp | Ít vòng HMAC hơn policy hiện hành | Nâng iterations sau verify, giữ PRF/metadata đúng |
| scrypt profile cũ | Memory/work thấp hoặc parameters không được kiểm soát | Validate, benchmark và migration |
| Argon2i/Argon2d legacy | Cần xem mục tiêu/implementation/version | Chuyển sang Argon2id theo policy |
| Record format custom không rõ | Có thể sai encoding/cost hoặc mất metadata | Xác minh adapter, yêu cầu reset nếu không thể verify an toàn |

### Không crack được không có nghĩa là legacy an toàn

Một campaign budget ngắn không tìm ra candidate không biến SHA-256 thuần thành password KDF an toàn. **Thuật toán nhanh vẫn cho attacker thử rất nhiều candidate** ngoài budget lab. Dựa vào đặc tính thuật toán và threat model để phân loại, không chỉ dựa trên số password tìm được trong một lần chạy.

### Migration không thể hash lại hash cũ

Muốn nâng password hash, cần password candidate đã được verify đúng để tạo hash mới theo current policy. Không thể lấy chuỗi encoded hash cũ rồi hash nó bằng Argon2id và gọi đó là nâng cấp password. Nếu người dùng không đăng nhập trong thời gian dài, có thể áp dụng reset/recovery theo risk policy.

## 19. Test pepper và key separation

Nếu hệ thống dùng pepper, cần kiểm tra cả hiệu quả thiết kế lẫn quyền truy cập:

1. Password hash database không chứa raw pepper;
2. Record tham chiếu key ID/version cần thiết, nếu format thiết kế yêu cầu;
3. Auth service có quyền dùng key theo purpose, không cần quyền quản trị key;
4. Backup/analytics/CI test không có production pepper;
5. Rotation có đường verify record cũ trong thời gian chuyển tiếp;
6. Mất KMS hoặc thiếu key phải fail closed, không bỏ pepper;
7. Key compromise có playbook reset/rehash phù hợp.

### Hai kịch bản phải báo riêng

**DB-only compromise:** attacker có encoded hash/salt/cost nhưng không có pepper. Kết quả test cần mô tả giả định này.

**DB + pepper compromise:** attacker có cả hai. Không cộng thêm lợi ích pepper trong kết luận nếu kịch bản attacker đã lấy được secret.

Không cố tình export pepper để “mô phỏng” trong công cụ cracking. Dùng key test riêng trong lab và chỉ báo trạng thái giả định.

## 20. Khắc phục theo kết quả

Một test report tốt phải chỉ rõ hành động, không dừng ở số crack coverage.

| Finding | Mức ưu tiên thường cân nhắc | Khắc phục |
| --- | --- | --- |
| Hash nhanh như SHA-256/MD5 | Khẩn cấp | Migration/reset, chặn tạo mới, xử lý exposure |
| Cost KDF thấp hơn policy | Cao | Rehash sau verify hoặc reset; update creation policy |
| Password corpus dễ đoán | Cao | Cải thiện password guidance, blocklist mật khẩu phổ biến, passphrase/password manager, MFA |
| Salt dùng chung/không ngẫu nhiên | Cao | Sửa CSPRNG/serialization, migration record |
| Pepper lưu chung database | Cao | Tách secret, rotation/recovery plan |
| bcrypt input truncation không rõ | Cao | Xác định legacy semantics, không rehash mù, reset khi cần |
| Unicode mismatch giữa node | Cao | Text profile rõ, cross-runtime test vectors |
| KDF metadata không có guard | Cao | Validate trước KDF, giới hạn memory/iterations |
| Legacy records không thể verify | Tùy cohort | Recovery/reset có xác minh, không fallback hash nhanh |
| Benchmark chưa tái lập | Trung bình | Chuẩn hóa hardware/tool/dataset/budget và rerun |

### Ưu tiên theo mức phơi lộ

Nếu hash dump thực tế đã bị lấy, xử lý không chỉ là nâng cost cho hash mới. Cần đánh giá **password cũ đã bị lộ**, password reuse, session đang hoạt động, refresh token, MFA và dữ liệu khác trong dump. Có thể cần revoke session, reset nhóm tài khoản rủi ro cao và theo dõi credential stuffing.

## 21. Báo cáo kết quả và retest

Một báo cáo kiểm thử nên có cấu trúc:

### Executive summary

- Mục tiêu và phạm vi;
- Kết luận ngắn theo threat model;
- Các finding quan trọng;
- Tác động lên người dùng/hệ thống;
- Khuyến nghị ưu tiên.

### Methodology

- Corpus tổng hợp và nhóm password;
- KDF profile/version/cost;
- Tool/library version;
- Hardware/runtime;
- Candidate strategies;
- Budget/timebox;
- Pepper assumptions;
- Cách tính coverage và latency.

### Results

- Số fixture và số match;
- Coverage theo cohort;
- Candidate rank/attempt count theo nhóm;
- Throughput và resource usage;
- Legacy profile;
- Metadata/encoding/salt validation;
- Limitations và unsupported tool format.

### Remediation

- Finding;
- Severity/risk rationale;
- Owner;
- Action;
- Due date;
- Rollback/compatibility plan;
- Retest evidence.

### Không công bố plaintext trong báo cáo

Không ghi candidate/password tìm được trong executive summary, ticket phổ thông hoặc dashboard. Nếu cần người quản trị xử lý một fixture cụ thể, dùng fixture ID và quy trình secret handling riêng. Không đưa raw hash hoặc pepper vào ảnh chụp màn hình.

### Retest sau thay đổi

Sau khi nâng KDF cost hoặc password policy:

1. Tạo corpus mới theo cùng cách sinh;
2. Giữ một subset fixture bất biến để so sánh regression;
3. Tạo hash mới theo policy mới với salt mới;
4. Chạy cùng attacker budget/candidate strategies;
5. Benchmark server verification latency và resource capacity;
6. Kiểm tra legacy migration và cross-version verify;
7. So sánh crack coverage, candidate rank, throughput và p95/p99;
8. Ghi rõ phần nào cải thiện do KDF, phần nào do password population.

Không so hash output trực tiếp giữa các lần tạo vì salt mới làm output khác nhau; so **metadata policy và khả năng verify**.

## 22. Tình huống thực hành: hash audit tìm thấy nhóm legacy dễ đoán

**Bối cảnh giả định:** nhóm security tạo 500 tài khoản lab. 300 fixture dùng Argon2id current profile, 100 dùng bcrypt cost cũ, 70 dùng PBKDF2 iterations thấp và 30 dùng SHA-256 thuần từ một ứng dụng legacy. Password được tạo từ bốn nhóm: common-pattern synthetic, passphrase, random-generated và Unicode.

Sau chiến dịch hai giờ trên hardware lab được cấp:

| Cohort | Fixtures | Match trong budget | Nhận xét |
| --- | ---: | ---: | --- |
| Argon2id current | 300 | 4 | Các match chủ yếu ở common-pattern synthetic |
| bcrypt legacy | 100 | 17 | Tốc độ candidate cao hơn profile hiện tại trong lab |
| PBKDF2 legacy | 70 | 14 | Iterations thấp làm candidate throughput tăng |
| SHA-256 thuần | 30 | 26 | Hash nhanh, rủi ro nghiêm trọng |

**Các con số hoàn toàn giả định**, chỉ để minh họa cách phân tích. Không thể suy ra một tỷ lệ crack thực tế cho mọi tổ chức từ bảng này.

### Phân tích kết quả

1. SHA-256 thuần cần ưu tiên migration/reset vì đây không phải password KDF phù hợp, kể cả nếu một vài fixture không match.
2. bcrypt/PBKDF2 legacy cần được phân loại theo cost, không chỉ theo tên thuật toán; ưu tiên nâng sau khi verify hoặc reset khi risk cao.
3. Argon2id current vẫn có 4 fixture bị tìm thấy: KDF không thể bù cho password quá dễ đoán.
4. Passphrase và random-generated cần phân tích riêng; không gộp tất cả thành một tỷ lệ.
5. Unicode fixture cần verify cross-runtime để chắc chắn cùng byte profile.
6. Nếu pepper không bị lộ trong scenario DB-only, ghi rõ giả định này trong report; chạy scenario pepper compromise riêng bằng key giả.

### Kế hoạch khắc phục

**Bước 1:** chặn mọi đường tạo SHA-256 password hash mới và triển khai verifier/migration có kiểm soát.

**Bước 2:** đặt Argon2id làm current creation policy theo benchmark server và capacity; giữ verifier legacy có allowlist trong thời gian migration.

**Bước 3:** rehash bcrypt/PBKDF2 sau password verify thành công bằng salt mới và CAS; không hash chuỗi hash cũ.

**Bước 4:** reset các tài khoản không thể verify an toàn, có input truncation mơ hồ hoặc thuộc nhóm exposure cao.

**Bước 5:** cải thiện password guidance, blocklist password phổ biến và khuyến khích password manager/passphrase; triển khai MFA/passkey.

**Bước 6:** bảo vệ backup/pepper, audit quyền đọc hash và session revocation nếu có khả năng dump đã bị lộ.

**Bước 7:** retest cùng budget và candidate strategies, đồng thời kiểm tra login latency/RAM/worker capacity.

### Câu hỏi thảo luận

1. Vì sao 4 fixture bị crack trong Argon2id cohort không tự chứng minh Argon2id cost sai?
2. Vì sao SHA-256 thuần cần migration ngay cả khi test budget không crack hết?
3. Làm sao phân biệt cải thiện do KDF với cải thiện do password population?
4. Khi nào nên rehash sau login và khi nào nên yêu cầu reset?
5. Nếu pepper không bị lộ trong scenario DB-only, cần ghi giả định gì trong report?
6. Vì sao cần retest cả offline cracking và server-side latency/resource sau khi tăng cost?

## 23. Checklist kiểm thử và câu hỏi tự đánh giá

### Checklist test plan

- [ ] Có threat model xác định dữ liệu attacker có thể lấy, hardware, thời gian, candidate source và pepper assumptions?
- [ ] Chỉ dùng password/hash tổng hợp hoặc dữ liệu có ủy quyền rõ ràng?
- [ ] Corpus có nhóm common-pattern, passphrase, random, Unicode, long input và legacy fixture?
- [ ] Có ghi rõ phân bố, cách sinh, seed không bí mật và fixture ID?
- [ ] Hash được tạo bằng thư viện thật, salt CSPRNG riêng và metadata đúng?
- [ ] Đã phân biệt online guessing với offline cracking và không tính rate limit vào offline budget?
- [ ] Đã test Argon2id, bcrypt, scrypt, PBKDF2 với profile/parameters đầy đủ?
- [ ] Không so cost number trực tiếp giữa các thuật toán?
- [ ] Có benchmark CPU/GPU/RAM/VRAM và p50/p95/p99 trên hardware/runtime được ghi nhận?
- [ ] Có candidate strategy và budget giới hạn, tái lập được?
- [ ] Tool support/format/mode được xác minh; unsupported format không bị hiểu nhầm là uncrackable?
- [ ] Có kiểm tra salt uniqueness, text profile, Unicode, bcrypt 72-byte behavior?
- [ ] Pepper được giả định tách biệt và không đưa production secret vào lab?
- [ ] Có guard record cost/size trước KDF và xử lý unknown/deprecated scheme fail closed?
- [ ] Có tách kết quả crack campaign khỏi KDF benchmark?
- [ ] Report chỉ có aggregate/fixture ID, không có plaintext, raw hash, token hoặc pepper?
- [ ] Có severity, owner, due date, remediation và retest plan?
- [ ] Sau migration có test cross-version verify, CAS, session/revocation và worker capacity?
- [ ] Nếu hash dump thực tế bị lộ, có playbook reset/revoke session/notify theo risk?
- [ ] Corpus, output, temporary files và tool artifacts có retention/xóa phù hợp?

### Câu hỏi tự kiểm tra

1. Offline cracking khác online guessing ở điểm nào?
2. Vì sao rate limiting không ngăn attacker thử hash từ database dump?
3. Salt giúp chống điều gì và không giúp điều gì?
4. Vì sao một wordlist không tìm được password không chứng minh password không thể crack?
5. Entropy lý thuyết của chuỗi random khác password do con người tự chọn ra sao?
6. Vì sao Argon2id/scrypt được gọi là memory-hard?
7. bcrypt cost và PBKDF2 iterations tác động tới tài nguyên chính nào?
8. Tại sao không so trực tiếp Argon2id m/t/p với bcrypt cost hoặc PBKDF2 iterations?
9. Pepper khác salt thế nào và cần được quản lý ở đâu?
10. Tại sao password corpus cần nhiều nhóm thay vì chỉ random strings?
11. Crack coverage 3.6% trong lab có ý nghĩa gì và không chứng minh điều gì?
12. Vì sao cần ghi hardware, tool version, candidate strategy và budget?
13. Một tool báo unsupported format có nghĩa hash đó an toàn không?
14. Tại sao bcrypt input 72 byte cần test theo lịch sử thư viện?
15. Vì sao Unicode normalization phải là một phần của fixture?
16. Khi nào rehash sau login là phù hợp và vì sao không hash encoded hash cũ?
17. Nếu pepper bị lộ cùng backup, giả định threat model thay đổi thế nào?
18. Vì sao tăng KDF cost phải benchmark cả attacker resistance và server capacity?
19. Những chỉ số nào cần đưa vào report để nhóm khác có thể tái lập?
20. Sau khi tìm thấy password yếu trong fixture, remediation nào cần xem xét ngoài nâng KDF?

**Ghi nhớ:** kiểm thử offline cracking resistance phải đánh giá cả **password population, KDF profile và attacker budget**. Argon2id/scrypt tăng chi phí bằng memory-hardness; bcrypt/PBKDF2 tăng công việc CPU; salt CSPRNG riêng bảo đảm mỗi record có salt riêng; pepper chỉ có giá trị khi được bảo vệ độc lập. Hãy dùng corpus tổng hợp, campaign có giới hạn, benchmark tái lập, report aggregate và remediation cụ thể. Không để một lần chạy wordlist hoặc một tỷ lệ crack nhỏ tạo cảm giác an toàn giả. Kết hợp KDF phù hợp, mật khẩu khó đoán/passphrase, MFA/passkey, bảo vệ database/backup và quy trình migration để giảm rủi ro từ bản hash bị đánh cắp.
