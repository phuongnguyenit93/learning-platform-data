# Giới hạn memory trên server khi xác minh mật khẩu

## 1. Vì sao memory hardness làm thay đổi thiết kế server?

Trong chương **Memory hardness**, bài **“Giới hạn memory trên server”** tập trung vào câu hỏi vận hành: **Nếu một phép kiểm tra mật khẩu được cố ý thiết kế để tiêu thụ nhiều bộ nhớ, máy chủ phải giới hạn số phép kiểm tra chạy đồng thời như thế nào?**

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu chung là lưu và xác minh mật khẩu an toàn trước việc dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, và thực hành dùng salt, hiệu chỉnh chi phí, nâng cấp hash cùng bảo vệ luồng đăng nhập.

Một **memory-hard password KDF** buộc bên kiểm tra phỏng đoán sử dụng lượng bộ nhớ đáng kể, khiến việc tính đồng thời số lượng lớn phỏng đoán trên phần cứng chuyên dụng tốn tài nguyên hơn. Đây là lợi ích bảo mật khi cơ sở dữ liệu hash bị đánh cắp. Nhưng chính máy chủ xác thực cũng phải thực hiện KDF mỗi lần người dùng nhập mật khẩu. Vì vậy, giới hạn bộ nhớ là điều kiện thiết yếu để tránh tình trạng dịch vụ bị quá tải hoặc bị lợi dụng gây từ chối dịch vụ.

Sau bài học, bạn có thể:

- Phân biệt memory hardness với việc chỉ tăng thời gian CPU.
- Tính được ngân sách bộ nhớ cho các phép hash/verify **đang thực sự chạy**, bao gồm headroom và overhead.
- Thiết kế giới hạn đồng thời, hàng đợi có sức chứa hữu hạn và cơ chế giảm tải **trước** phép KDF.
- Đọc đúng tham số Argon2id và scrypt, so sánh với bcrypt/PBKDF2.
- Đo RSS, memory limit, OOM và độ trễ dưới tải trên máy chủ/container thực tế.
- Lập kế hoạch nâng cấp hash mà vẫn duy trì khả năng đăng nhập hợp lệ.

## 2. Memory hardness bảo vệ điều gì, và không bảo vệ điều gì?

### 2.1. Dò đoán ngoại tuyến từ cơ sở dữ liệu hash

Khi một bản sao của kho password hash bị rò rỉ, kẻ tấn công có thể thử các mật khẩu ứng viên **ngoại tuyến**. Họ lấy salt và tham số từ bản ghi, tính lại KDF và so digest. Rate limiting trên endpoint đăng nhập không hạn chế được số lần tính ở phía họ.

- Với một **hash nhanh** như SHA-256 thuần, mỗi lần thử tương đối rẻ; thêm salt riêng giúp chống tính sẵn và tái sử dụng phép tính giữa các bản ghi, nhưng không làm SHA-256 thành password KDF chậm.
- Với **bcrypt hoặc PBKDF2** có chi phí phù hợp, mỗi lần thử đòi hỏi thêm công việc tính toán; tiêu thụ bộ nhớ không phải đặc tính phòng vệ nổi bật như ở Argon2id/scrypt.
- Với **Argon2id hoặc scrypt**, một phép thử còn phải sử dụng bộ nhớ theo cấu hình. Giới hạn băng thông và dung lượng bộ nhớ làm thay đổi chi phí của việc thử nhiều ứng viên song song.

Memory hardness **không** tăng entropy của mật khẩu người dùng chọn và không biến mật khẩu bị lộ thành bí mật an toàn. Mật khẩu trong nhóm phổ biến vẫn có nguy cơ bị đoán sớm; mật khẩu đã biết có thể được dùng trong credential stuffing. Vì vậy vẫn cần kiểm tra mật khẩu yếu/bị lộ, MFA hoặc passkey và chống lạm dụng luồng đăng nhập.

### 2.2. Tấn công qua giao diện đăng nhập

Khi kẻ tấn công gửi nhiều yêu cầu xác minh **trực tuyến**, mỗi yêu cầu có thể khiến máy chủ chiếm CPU và RAM. Nếu hệ thống không kiểm soát lưu lượng và số KDF đang chạy, chính cơ chế bảo vệ mật khẩu có thể trở thành một điểm gây quá tải.

```mermaid
flowchart LR
    A["Yêu cầu đăng nhập từ bên ngoài"]
    B["Rate limit / đánh giá rủi ro sớm"]
    C["Hạn mức và hàng đợi KDF"]
    D["Verify password bằng memory-hard KDF"]
    E["Kiểm tra MFA / chính sách phiên"]
    F["Phản hồi thành công / thất bại"]
    G["Backpressure / challenge / từ chối có kiểm soát"]

    A --> B
    B -- "Được tiếp nhận" --> C
    B -- "Rủi ro cao" --> G
    C -- "Có slot và tài nguyên" --> D --> E --> F
    C -- "Hết ngân sách" --> G
```

KDF càng tốn bộ nhớ, việc **chỉ giới hạn request theo IP** càng không đủ: bot phân tán có thể vẫn tạo ra số tác vụ xác minh vượt quá khả năng server. Thiết kế phải chặn hoặc điều tiết ở nhiều chiều, sau đó giới hạn **bản thân hoạt động KDF**.

## 3. Đọc đúng các tham số bộ nhớ của thuật toán

| Thuật toán | Tham số quan trọng | Đặc tính bộ nhớ cần hiểu | Lưu ý |
|---|---|---|---|
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | `memory_cost` thường là **tổng bộ nhớ của một phép KDF**, theo đơn vị KiB ở nhiều thư viện | `parallelism` là mức song song bên trong phép tính; không lấy memory cost nhân thêm với số lane |
| **scrypt** | `N`, `r`, `p`, đôi khi `maxmem` | Phần bộ nhớ lõi thường xấp xỉ `128 × N × r` byte; thực tế có overhead | `p` và cách hiện thực song song có thể làm đổi mức tiêu thụ thực tế |
| **bcrypt** | `cost` | Work factor chủ yếu tăng công việc CPU; không phải KDF memory-hard tương tự Argon2id/scrypt | Nhiều triển khai có giới hạn mật khẩu 72 **byte** |
| **PBKDF2** | Số vòng lặp, PRF/HMAC | Chủ yếu tăng công việc CPU, ít bộ nhớ tương đối | Có thể phù hợp yêu cầu tương thích/kiểm định, nhưng không có cùng tính memory-hard |

Một hệ thống mới thường cân nhắc **Argon2id** khi hạ tầng và thư viện đáp ứng; **scrypt** là phương án memory-hard khác. Lựa chọn cuối cùng còn phụ thuộc yêu cầu tổ chức, tương thích và kiểm định.

### 3.1. Argon2id: memory cost là gì?

Với một thư viện có đơn vị `memory_cost` là **KiB**:

```text
memory_cost = 65536 KiB = 64 MiB
time_cost   = 3
parallelism = 2
```

Đây là **ví dụ minh họa cú pháp**, không phải ngưỡng bảo mật chung. Trong kiểu API này, một phép tính dùng khoảng **64 MiB bộ nhớ thuật toán** (cộng overhead), chứ không phải `64 × 2 = 128 MiB` chỉ vì `parallelism=2`.

Tuy nhiên, nếu **20 phép Argon2id thực sự chạy đồng thời**, phần bộ nhớ thuật toán có thể xấp xỉ:

```text
20 × 64 MiB = 1280 MiB = 1,25 GiB
```

Tổng bộ nhớ tiến trình còn gồm heap của runtime, HTTP server, kết nối DB, stack, vùng đệm, bộ cấp phát và các tác vụ khác. Số đo **RSS/working set/peak memory** mới quyết định giới hạn vận hành.

### 3.2. scrypt: chú ý bộ nhớ thực tế

Với scrypt, công thức gần đúng cho phần bộ nhớ lõi là:

```text
M_scrypt ≈ 128 × N × r bytes
```

Ví dụ giả định `N = 2^15`, `r = 8`:

```text
128 × 32768 × 8 = 33.554.432 bytes = 32 MiB
```

Đây là **ước lượng thành phần chính**, không phải giới hạn RSS chính xác. Thư viện có thể cấp phát thêm bộ nhớ; việc triển khai `p` hoặc số thread khác nhau cũng có thể ảnh hưởng. Không dựa hoàn toàn vào công thức để đặt `memory limit` cho container.

### 3.3. bcrypt và PBKDF2 có thể giảm áp lực RAM, nhưng không tương đương

bcrypt và PBKDF2 thường ít cần RAM hơn ở mỗi phép tính. Điều này có thể giúp duy trì nhiều phép verify trong hạ tầng ít RAM, nhưng **không có nghĩa là chúng đạt cùng mức kháng dò đoán ngoại tuyến** với một cấu hình Argon2id/scrypt chỉ vì độ trễ trên server giống nhau.

Đối thủ có thể sử dụng phần cứng chuyên dụng với đặc điểm CPU/GPU/bộ nhớ khác máy chủ. Thời gian verify 200 ms trên một server không cho phép suy ra “mỗi phép đoán của kẻ tấn công cũng tốn 200 ms”.

## 4. Khác biệt giữa giới hạn bộ nhớ container và RAM vật lý

Khi triển khai trên VM, container hoặc Kubernetes, **ngân sách KDF phải tính theo giới hạn tài nguyên thực sự áp dụng cho tiến trình**, không theo tổng RAM của máy host.

Các khái niệm thường thấy:

| Chỉ số / cấu hình | Ý nghĩa với KDF |
|---|---|
| **RAM vật lý host** | Bộ nhớ toàn máy, có thể đang được nhiều workload chia sẻ |
| **Container/cgroup memory limit** | Giới hạn bộ nhớ tiến trình/container có thể sử dụng; vượt mức có thể dẫn đến OOM kill hoặc từ chối cấp phát |
| **RSS / working set** | Bộ nhớ đang được tiến trình sử dụng theo cách đo của hệ điều hành; cần xem xu hướng và đỉnh |
| **Memory peak** | Đỉnh tiêu thụ, quan trọng khi nhiều KDF cùng hoạt động |
| **Heap limit của runtime** | Thường không bao gồm đầy đủ bộ nhớ cấp phát từ thư viện native, nhất là vùng dùng cho Argon2id/scrypt |
| **Memory request của Kubernetes** | Phục vụ lập lịch và một số cơ chế quản lý tài nguyên; không tự tương đương với một bộ đệm RAM riêng luôn sẵn |
| **Memory limit của Kubernetes** | Khi áp dụng, đặt cận sử dụng tài nguyên; vượt cận có nguy cơ bị OOMKilled |
| **Swap** | Có thể làm độ trễ thay đổi mạnh; không coi swap là ngân sách hiệu năng ổn định cho KDF |

Ví dụ pod chạy trên host 32 GiB RAM nhưng container chỉ có giới hạn **2 GiB**. Ngân sách phải bắt đầu từ **2 GiB**, rồi trừ bộ nhớ nền, dự phòng và các phần sử dụng chung khác. Không thể cấp phép 100 phép Argon2id dùng 64 MiB bằng lập luận host còn nhiều RAM.

**Đặc biệt với runtime có garbage collector:** bộ nhớ native do KDF cấp phát có thể không hiện đầy đủ trong số liệu heap do ứng dụng xuất ra. Khi khảo sát cần lấy cả số đo cgroup/OS và số đo runtime.

## 5. Tính ngân sách bộ nhớ và số verify đồng thời

### 5.1. Công thức thiết kế ban đầu

Đặt:

- `L`: giới hạn bộ nhớ áp dụng cho instance/container (MiB).
- `B`: bộ nhớ nền đo được của ứng dụng và các phụ thuộc cục bộ (MiB).
- `R`: phần dự phòng cho tăng tải, dao động heap, các công việc khác và bất định đo lường (MiB).
- `M`: **bộ nhớ tăng thêm ở đỉnh** khi chạy một phép KDF, được đo trong điều kiện phù hợp (MiB).
- `C`: số phép KDF được phép chạy đồng thời.

Cận trên lý thuyết theo RAM là:

```text
C_memory ≤ floor((L − B − R) / M)
```

Chỉ dùng công thức khi `L > B + R`; nếu không, ngân sách KDF hiện tại bằng **0** và hệ thống cần thay đổi thiết kế hoặc tài nguyên. Đây là **công thức lập kế hoạch**, không tự bảo đảm server không OOM: chi phí RAM không phải lúc nào cũng cộng tuyến tính tuyệt đối.

### 5.2. Ví dụ có số cụ thể

Một container xác thực có:

| Thành phần | Số liệu giả định |
|---|---:|
| Memory limit `L` | 2.048 MiB (2 GiB) |
| Memory nền đo được `B` | 620 MiB |
| Memory dự phòng `R` | 400 MiB |
| Memory tăng thêm đỉnh một phép Argon2id `M` | 70 MiB |
| Phần còn lại cho KDF | 2.048 − 620 − 400 = 1.028 MiB |

Suy ra:

```text
C_memory ≤ floor(1028 / 70) = 14 phép
```

**14 là cận tính toán theo RAM, không phải cấu hình nên đặt ngay.** CPU, băng thông RAM, độ trễ và hàng đợi có thể khiến giới hạn hiệu quả thấp hơn. Nhóm có thể thử các ngưỡng **6, 8, 10, 12** trong môi trường kiểm thử rồi chọn theo số đo p95/p99, RSS peak, CPU throttling và tỷ lệ lỗi.

Nếu ứng dụng trong giờ cao điểm tăng bộ nhớ nền từ 620 lên 850 MiB, cận theo RAM cũng thay đổi. Do đó phải đo cả **các tình huống nền nặng**, không chỉ máy rảnh.

### 5.3. Kiểm soát CPU và memory cùng lúc

Ngay cả khi RAM đủ cho 14 phép, một instance chỉ có 2 vCPU có thể bão hòa khi ít phép hơn. Số verify hợp lý phải thỏa đồng thời:

```text
C_cho_phép ≤ min(C_memory, C_cpu, C_policy)
```

Trong đó `C_cpu` được xác định bằng thử tải CPU, hiệu suất bộ nhớ và mục tiêu độ trễ; `C_policy` là giới hạn được đặt để bảo vệ dịch vụ, chống lạm dụng hoặc giữ headroom.

Không thể suy ra `C_cpu` chính xác từ một lần đo thời gian chạy khi rảnh. Với `parallelism > 1`, một phép Argon2id có thể sử dụng nhiều tài nguyên xử lý nội tại, khiến nhiều phép đồng thời tranh chấp CPU/băng thông RAM.

### 5.4. Nhớ ngân sách cho thao tác rehash

Trong một lần đăng nhập, hệ thống có thể **verify hash cũ**, rồi **tạo hash mới** với tham số hiện hành. Nếu triển khai hai phép này nối tiếp và giải phóng vùng nhớ đúng cách, đỉnh bộ nhớ của chúng không nhất thiết bằng tổng cả hai. Nhưng **chi phí CPU/thời gian** vẫn tăng, và nếu các request khác chạy đồng thời, tổng bộ nhớ đang dùng có thể tăng đáng kể.

Các tác vụ hash mới khi đăng ký, đổi mật khẩu, đặt lại mật khẩu hoặc rehash phải cùng tuân theo **ngân sách KDF**. Đừng chỉ đặt semaphore cho endpoint `/login` rồi bỏ sót các luồng tạo hash khác.

## 6. Kiến trúc admission control cho KDF

**Admission control** quyết định một yêu cầu có được tiêu thụ tài nguyên KDF tại thời điểm đó hay không. Đây là lớp bảo vệ trực tiếp khi memory-hard KDF tạo nhu cầu RAM lớn.

Một chuỗi xử lý hợp lý:

1. Nhận yêu cầu và áp dụng giới hạn kích thước đầu vào, timeout, TLS và kiểm tra cú pháp cần thiết.
2. Chuẩn hóa định danh tài khoản theo quy ước hệ thống; kiểm tra chống lạm dụng theo tài khoản, nguồn, cửa sổ thời gian và tổng lưu lượng.
3. Kiểm tra trạng thái khả dụng của dịch vụ và **số slot KDF đang sử dụng**.
4. Nếu còn hạn mức, lấy slot KDF và thực hiện verify trong worker pool được quản lý.
5. Nếu hết hạn mức, đưa vào **hàng đợi có sức chứa hữu hạn** hoặc trả một phản hồi giảm tải có kiểm soát phù hợp với thiết kế sản phẩm.
6. Giải phóng tài nguyên khi công việc KDF **thực sự kết thúc**, kể cả khi client đã ngắt kết nối.
7. Ghi số liệu vận hành an toàn, hoàn tất đánh giá MFA/rủi ro và chỉ cấp phiên khi đáp ứng toàn bộ chính sách xác thực.

### 6.1. Dùng semaphore đúng cách

Một **semaphore với `K` permit** cho phép tối đa `K` tác vụ KDF cùng chạy trong một tiến trình. Nếu hệ thống có nhiều process trên cùng container, mỗi process có semaphore riêng, tổng số tác vụ đồng thời có thể là **số process × K**. Vì vậy phải tính ngân sách trên **đúng phạm vi chia sẻ memory limit**.

Ví dụ giả định: container có 4 worker process, mỗi worker cho phép 8 Argon2id đồng thời thì cận của cả container có thể là **32 phép**, không phải 8. Nếu mỗi phép dùng 64 MiB, chỉ phần thuật toán có thể lên đến 2 GiB trước overhead; cấu hình này dễ vượt limit 2 GiB.

Nếu mỗi pod là một process và có giới hạn riêng, có thể quản lý cục bộ theo pod. Nếu nhiều pod cùng dùng một nguồn tài nguyên khác (DB hoặc dịch vụ KDF), cần theo dõi thêm ngân sách liên pod và trên các dịch vụ chung.

### 6.2. Worker pool, queue và backpressure

Một hàng đợi không giới hạn chỉ **chuyển nguy cơ quá tải** từ KDF sang số request chờ, bộ nhớ lưu request, timeout và trải nghiệm người dùng. Nên đặt:

- **Giới hạn số tác vụ KDF thực sự đang chạy** dựa trên ngân sách RAM/CPU.
- **Giới hạn số yêu cầu chờ**, tuổi tối đa của request và timeout phù hợp.
- **Giới hạn thời gian thực thi** và cơ chế báo lỗi có kiểm soát; KDF native đang chạy có thể không dừng ngay dù request đã bị hủy.
- **Độ ưu tiên/fairness phù hợp** để một nhóm tài khoản hoặc nguồn lưu lượng không chiếm toàn bộ slot.
- **Cơ chế giảm tải** có thể thử lại một cách hợp lý mà không kích hoạt vòng lặp retry quá mạnh.

Không để retry từ client hoặc proxy nhân số lượng phép verify theo cấp số nhân khi dịch vụ đang bận. Cần thống nhất hành vi retry và thông báo lỗi giữa các tầng.

### 6.3. Không giải phóng permit quá sớm

Trong hệ thống bất đồng bộ, một lỗi thường gặp là request bị hủy hoặc timeout khiến code **giải phóng slot**, trong khi phép KDF native vẫn chạy trong thread. Một tác vụ mới sau đó được cấp slot, làm số KDF **thực sự** chạy vượt giới hạn.

Permit phải gắn với **vòng đời thực thi phép tính**, chỉ trả khi worker đã hoàn tất hoặc việc dừng thực sự được xác nhận. Thiết kế cancellation, timeout và semaphore cần được kiểm thử dưới tải, nhất là khi thư viện dùng threadpool native.

### 6.4. Khi không đủ RAM thì xử lý ra sao?

Không tự động **hạ work factor**, chuyển sang SHA-256 hoặc bỏ bước hash để giữ đăng nhập “nhanh” khi đầy RAM. Hành động phù hợp hơn gồm:

- Giảm số KDF chạy đồng thời, kích hoạt backpressure.
- Hạn chế yêu cầu đáng ngờ trước khi gọi verify.
- Điều chỉnh năng lực hạ tầng, cách chia worker pool và bộ nhớ dự phòng.
- Đánh giá lại tham số KDF theo quy trình bảo mật và benchmark nếu ràng buộc tài nguyên là vấn đề lâu dài.

Nếu một phép verify gặp lỗi thiếu bộ nhớ, không được xem nó như **xác minh thành công** hoặc trả về trạng thái làm lộ thông tin tài khoản. Ghi nhận lỗi kỹ thuật bằng telemetry đã kiểm soát và phản hồi an toàn.

## 7. Mã giả cho luồng đăng nhập có giới hạn KDF

Mã sau thể hiện ranh giới kiểm soát tài nguyên. Đây là **pseudocode**, không phải chương trình có thể copy chạy production.

```text
authenticate(identifier, password, context):
    key = normalizeIdentifier(identifier)

    # Chặn/làm chậm lưu lượng rủi ro trước khi tiêu thụ RAM KDF.
    precheck = antiAbuse.evaluate(key, context)
    if precheck.denied:
        audit("login_precheck_denied", key, context)
        return genericFailureOrChallenge()

    # acquire() kiểm soát đồng thời; queue có hạn và timeout.
    permit = kdfPool.acquire(timeout=short_wait)
    if permit unavailable:
        metrics.increment("kdf_admission_rejected")
        return controlledServiceBusyResponse()

    try:
        record = credentialStore.lookup(key)
        # Với tài khoản không tồn tại, cân nhắc dummy hash cùng
        # thuật toán/chi phí được cấu hình để giảm lộ thời gian.
        stored = record.passwordHash if record exists else dummyHash

        # Thực thi trên worker có vòng đời rõ ràng.
        matches = passwordHasher.verify(password, stored)
    finally:
        # Chỉ release sau khi KDF thực sự kết thúc.
        permit.release()

    antiAbuse.recordAttempt(key, context, matches)

    if record does not exist or not matches:
        return genericLoginFailure()

    if not accountEligible(record):
        return genericLoginFailure()

    risk = evaluateRiskAndRequiredFactors(record, context)
    if not risk.completed:
        return additionalVerificationOrFailure()

    # Nâng cấp hash nếu cần trong ngân sách KDF được quản lý riêng.
    maybeUpgradeHashWithSafeConcurrency(record, password)

    return issueSessionAfterFullAuthentication(record)
```

Các chi tiết phải hoàn thiện khi triển khai thực gồm xử lý exception của thư viện, lỗi định dạng hash, nhiều process/pod, ngắt kết nối client, timeout, giới hạn hàng đợi, bảo vệ reset/MFA, điều phối rehash và ngăn liệt kê tài khoản. **Không bao giờ** ghi mật khẩu, salt kèm digest nguyên văn, OTP hoặc token phiên vào log.

Một dummy hash có chi phí gần với hash thật có thể giúp giảm khác biệt thời gian xác thực giữa tài khoản tồn tại và không tồn tại, nhưng cũng **tiêu thụ RAM/CPU**. Do đó cần tính nó trong ngân sách KDF và kết hợp chống lạm dụng sớm.

## 8. Đo memory thực tế và kiểm chứng giới hạn

### 8.1. Đo đúng môi trường chạy

Số đo đáng tin cậy nhất đến từ môi trường tương đồng production về CPU, băng thông RAM, kernel, cgroup, container runtime, số process, phiên bản thư viện và cấu hình triển khai.

Các mốc đo:

| Mốc | Dữ liệu cần ghi |
|---|---|
| Không có verify | RSS/working set nền, memory cgroup, CPU nền |
| Một phép verify | Đỉnh tăng thêm của KDF, độ trễ hash và verify |
| Nhiều phép đồng thời | Peak memory, tốc độ cấp phát, thông lượng, CPU và contention |
| Hàng đợi bắt đầu đầy | Queue depth, wait time, timeout, tỷ lệ giảm tải |
| Một pod/node bị mất | Khả năng pod còn lại phục vụ trong memory limit |
| Rehash sau đăng nhập | Chi phí verify cũ + hash mới và tác động lên p95/p99 |
| Lưu lượng xấu mô phỏng | Hệ thống có giữ memory dưới ngưỡng và duy trì dịch vụ không? |

Đừng chỉ đọc **heap metrics** của framework: thư viện Argon2id/scrypt có thể cấp phát bộ nhớ ngoài managed heap. Theo dõi **cgroup current/peak**, OOM events, RSS hoặc các chỉ số tương đương của hệ điều hành. Đồng thời xem CPU throttling và độ trễ, vì memory-hard KDF cũng dùng CPU và băng thông RAM.

### 8.2. Phương pháp thử tải

1. Xác định bộ tham số KDF và giới hạn tài nguyên trên máy thử.
2. Tạo dữ liệu tài khoản và mật khẩu **giả lập**, không dùng credential thật.
3. Đo độ trễ verify đơn lẻ sau warm-up, sau đó tăng số verify **thực sự chạy đồng thời** có kiểm soát.
4. Đo peak memory và tác động lên p95/p99 của login, không chỉ trung bình.
5. Bổ sung tác vụ đổi mật khẩu/rehash, tài khoản không tồn tại và luồng MFA để quan sát chi phí hỗn hợp.
6. Thử tình huống client timeout/ngắt kết nối khi KDF đang chạy; xác nhận permit không bị phát trả sớm.
7. Mô phỏng giảm số replica và lưu lượng xấu trong môi trường cho phép, kiểm tra giảm tải an toàn.
8. Ghi hồ sơ cấu hình, kết quả, ngân sách và mốc đánh giá lại.

Không cần thử tới mức cố tình OOM hệ thống production. Hãy dừng thử tải có kiểm soát khi đến ngưỡng đã đặt và xác minh dịch vụ giảm tải như thiết kế.

### 8.3. Những chỉ số cần đưa vào dashboard vận hành

- `kdf_active`: số tác vụ KDF đang thực thi trong phạm vi giới hạn.
- `kdf_pending`: số yêu cầu chờ, phân biệt với tác vụ đang chạy.
- `kdf_wait_duration` và `kdf_verify_duration`: độ trễ hàng đợi và phép tính KDF.
- `kdf_admission_rejected`: số yêu cầu bị từ chối do hết slot/budget.
- `memory_current`, `memory_peak`, OOM events: theo container/cgroup.
- CPU utilization, CPU throttling, p95/p99 login và tỷ lệ timeout/error.
- Tỷ lệ rehash, hash lỗi/không tương thích, và tải KDF từ luồng đổi mật khẩu.

Nhãn metrics nên có thuật toán, nhóm tham số/cấu hình và loại thao tác ở mức **không tiết lộ định danh/mật khẩu/hash**. Không tạo label theo email hoặc user ID riêng lẻ vì dễ làm tăng cardinality và lộ dữ liệu.

## 9. Ví dụ tính ngân sách bằng Python

Đoạn mã nhỏ dưới đây chỉ làm **tính toán dung lượng sơ bộ**. Nó không chạy KDF hoặc đo memory thực. Trong production, giá trị `kdf_peak_mib` phải đến từ benchmark có theo dõi cấp phát và giới hạn cgroup.

```python
from math import floor

def memory_concurrency_ceiling(
    limit_mib: int,
    baseline_mib: int,
    reserve_mib: int,
    kdf_peak_mib: int,
) -> int:
    if kdf_peak_mib <= 0:
        raise ValueError("kdf_peak_mib phải lớn hơn 0")
    if min(limit_mib, baseline_mib, reserve_mib) < 0:
        raise ValueError("Ngân sách bộ nhớ không được âm")

    available = limit_mib - baseline_mib - reserve_mib
    if available <= 0:
        return 0

    return max(0, floor(available / kdf_peak_mib))

ceiling = memory_concurrency_ceiling(
    limit_mib=2048,   # Container 2 GiB
    baseline_mib=620, # Ứng dụng và phụ thuộc
    reserve_mib=400,  # Headroom
    kdf_peak_mib=70,  # Số đo giả định cho một verify
)

assert ceiling == 14
print("Cận lý thuyết theo memory:", ceiling)
```

**Diễn giải:** kết quả 14 chỉ cho biết giới hạn trên trong một mô hình cộng bộ nhớ đơn giản. Nó **không cấp phép** chạy 14 KDF cùng lúc: phải đo cả CPU, memory bandwidth, thời gian thực thi và giới hạn của các process đang chia sẻ container.

Mã này cũng không đại diện cho peak memory khi workload hỗn hợp, tác vụ phân mảnh cấp phát hoặc thư viện giữ lại vùng nhớ sau khi hash. Phải đánh giá bằng số đo quan sát được.

## 10. Giới hạn từ hash metadata và dữ liệu không tin cậy

Chuỗi hash hiện đại thường chứa thuật toán và tham số dùng khi tạo bản ghi. Ví dụ minh họa một Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

Tham số `m=65536` theo đơn vị KiB trong biểu diễn thường gặp tương đương 64 MiB. Đây **không phải chuỗi hash hợp lệ** vì các phần `<...>` chỉ là placeholder.

Khi verify, thư viện có thể đọc **tham số đã được nhúng trong hash**, thay vì dùng tham số “mặc định hiện tại” để tính lại. Điều này cần thiết để tương thích với hash cũ, nhưng tạo một câu hỏi vận hành: **Nếu bản ghi bị hỏng hoặc bị thay bằng tham số quá lớn thì sao?**

- Dùng định dạng và parser được thư viện hỗ trợ; không tự cắt chuỗi để lấy tham số.
- Hạn chế tối đa đường cho bên ngoài điều khiển chuỗi hash được đưa vào verify.
- Đặt giới hạn chấp nhận thuật toán/phiên bản/chi phí theo chính sách, đồng thời có đường xử lý các hash hợp lệ cũ.
- Bảo đảm hash sai định dạng hoặc vượt chính sách tài nguyên được xử lý thành **lỗi có kiểm soát**, không gây cấp phát RAM không giới hạn hoặc crash toàn dịch vụ.
- Nếu phải di trú dữ liệu, xác minh metadata trước và lên kế hoạch nâng cấp tại thời điểm có mật khẩu hợp lệ.

Không hạ các bản ghi hash hiện có xuống chi phí thấp hơn để “chữa” lỗi parser hay tải server. Thay vào đó, xác định nguồn dữ liệu bất thường và áp dụng giới hạn phù hợp.

## 11. Nâng cấp work factor và tương thích phiên bản

### 11.1. Verify hash cũ bằng tham số cũ

Mục tiêu lưu hash an toàn là giữ đầy đủ **algorithm, version, cost, salt, digest**, thường trong một chuỗi tự mô tả. Khi chính sách cost thay đổi, ứng dụng vẫn phải xác minh được hash cũ bằng tham số đã lưu.

Nếu mật khẩu người dùng nhập khớp và chính sách yêu cầu nâng cấp:

1. Xác minh hash cũ bằng thư viện phù hợp.
2. Kiểm tra trạng thái tài khoản và các yêu cầu xác thực bổ sung theo chính sách.
3. Hash lại **mật khẩu vừa nhập** bằng thuật toán và cost hiện hành, với salt mới.
4. Cập nhật có điều kiện để tránh ghi đè một thay đổi credential đồng thời.
5. Theo dõi chi phí rehash và điều phối qua ngân sách tài nguyên.

Không thể chuyển hash cũ thành một hash mới tương đương chỉ bằng cách hash thêm digest cũ; hệ thống cần mật khẩu đầu vào hoặc quy trình đặt lại mật khẩu. Nếu mật khẩu đã bị lộ, tăng work factor cho cùng mật khẩu **không** xóa nguy cơ người khác biết nó.

### 11.2. Khó khăn khi tăng memory cost

Giả sử bản ghi mới chuyển từ memory cost 32 MiB lên 64 MiB. Nếu nhiều người đăng nhập sau rollout, một số request sẽ đồng thời:

- Verify hash cũ 32 MiB.
- Tạo hash mới 64 MiB.
- Thực hiện các kiểm soát login khác.

Với các KDF chạy nối tiếp đúng cách, peak của một request có thể gần bằng phép lớn hơn cộng overhead. Nhưng throughput và tổng CPU/RAM cần cho cả cụm thay đổi, đặc biệt khi có nhiều luồng đang xử lý. Phải benchmark **tải hỗn hợp có rehash**, không suy ra từ riêng phép verify mới.

**Canary và rollback:** nếu một phiên bản đã tạo hash với tham số/định dạng mới, khi rollback code cần giữ khả năng verify những hash đó. Khôi phục chính sách tạo hash cũ **không làm dữ liệu đã nâng cấp quay về phiên bản cũ**.

### 11.3. Chu kỳ rà soát

Rà soát lại khi thay phần cứng, cgroup limit, số worker, library version, cấu hình Argon2id/scrypt, yêu cầu kiểm định hoặc phân phối lưu lượng. Mỗi bản ghi quyết định nên có số liệu benchmark, giả định threat model và giới hạn tài nguyên cụ thể, không chỉ một giá trị `memory_cost`.

## 12. Tình huống thực hành: pod xác thực bị OOMKilled

Một hệ thống có ba pod xác thực. Mỗi pod:

- Memory limit: **1.024 MiB**.
- Bộ nhớ nền trong giờ cao điểm: **420 MiB**.
- Dự phòng mong muốn: **200 MiB**.
- Mỗi phép Argon2id sử dụng memory cost 64 MiB, peak đo giả định **72 MiB**.
- Có **4 process** trong mỗi pod, và mỗi process có semaphore riêng tối đa **4** phép verify.

**Tính toán ban đầu:**

```text
Ngân sách KDF ≈ 1024 − 420 − 200 = 404 MiB
Cận theo RAM ≈ floor(404 / 72) = 5 phép / pod
Giới hạn hiện tại = 4 process × 4 phép = 16 phép / pod
Riêng peak tăng thêm có thể ≈ 16 × 72 = 1152 MiB / pod
```

Con số 1.152 MiB này còn **chưa tính 420 MiB bộ nhớ nền**, nên cấu hình hiện tại có khả năng vượt xa memory limit. Việc pod bị OOMKilled dưới tải không có gì khó hiểu theo giả định trên.

**Hướng khắc phục:**

1. Xác nhận số process thực tế, thời điểm OOM, cgroup memory peak và số KDF đang chạy; không mặc định chỉ dựa vào metric heap.
2. Áp hạn mức **theo pod hoặc pool chung trong cùng phạm vi memory limit**, thay vì mỗi process tự cấp 4 permit mà không điều phối.
3. Bắt đầu thử với mức thấp hơn cận 5 phép; chọn ngưỡng thực qua benchmark CPU/RAM và yêu cầu SLO.
4. Bổ sung anti-abuse, queue có hạn, backpressure và bảo vệ retry khi admission control đã đầy.
5. Nếu thông lượng không đủ, cân nhắc tăng tài nguyên hoặc scale out dựa trên capacity đã đo, thử cả kịch bản một pod bị mất.
6. Giữ nguyên password KDF đủ mạnh trong khi xử lý cơ chế điều tiết; chỉ đánh giá thay cost bằng quy trình bảo mật và benchmark.
7. Kiểm thử kịch bản đăng nhập đồng thời, sai mật khẩu, dummy hash, đổi mật khẩu và rehash; xác nhận không OOM.

**Bài học:** giới hạn memory của container không được chia đều một cách ngầm định cho mỗi process. Mọi worker chạy KDF trong cùng phạm vi RAM phải chia sẻ một ngân sách thực tế.

## 13. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Nhân `memory_cost` Argon2id với `parallelism` rồi kết luận memory mỗi phép | Ước lượng sai bộ nhớ thuật toán | Hiểu `memory_cost` theo API và đo memory peak thực tế |
| Chỉ đo thời gian verify đơn lẻ | Không nhìn thấy peak và tranh chấp khi nhiều request đến | Thử tải nhiều mức đồng thời, đo cgroup/RSS và p95/p99 |
| Mỗi process có semaphore riêng nhưng tính như một semaphore toàn pod | Tổng số KDF vượt ngân sách container | Điều phối hạn mức theo phạm vi memory limit |
| Hàng đợi request không giới hạn | OOM do request pending hoặc timeout kéo dài | Bounded queue, backpressure, admission control |
| Trả permit khi HTTP request timeout dù KDF vẫn chạy | Số KDF thực vượt giới hạn, có nguy cơ OOM | Gắn permit với vòng đời tác vụ KDF thật |
| Chỉ nhìn heap của Java/Node/Python | Bỏ sót bộ nhớ native do thư viện mật mã cấp phát | Đo OS/cgroup memory current, peak và OOM |
| Không tính dummy hash và rehash | Đỉnh tải cao hơn dự toán khi login lỗi hoặc sau rollout | Tính chung mọi đường tạo/verify KDF |
| Hạ cost khi nhận nhiều yêu cầu đáng ngờ | Giảm sức chống dò đoán ngoại tuyến | Rate limit, step-up, worker pool, queue và capacity planning |
| Nghĩ có nhiều RAM nên không cần giới hạn KDF | CPU/băng thông RAM vẫn có thể bão hòa và memory đột biến | Ràng buộc đồng thời theo cả RAM, CPU và SLO |
| Dùng SHA-256 thuần để tiết kiệm RAM | Không còn bảo vệ phù hợp trước đoán mật khẩu offline | Chọn password KDF đúng loại, quản lý tài nguyên server |
| Tin rằng memory-hard KDF thay thế MFA | Mật khẩu đã lộ vẫn có thể được dùng để đăng nhập | MFA/passkey, chống credential stuffing và quản lý phiên |

## 14. Checklist nghiệm thu và câu hỏi tự kiểm tra

**Checklist:**

- [ ] Kho mật khẩu dùng password hashing chuyên dụng với salt ngẫu nhiên riêng; không lưu mật khẩu có thể giải mã.
- [ ] Tham số Argon2id/scrypt được hiệu chỉnh bằng benchmark trên hạ tầng tương đồng production.
- [ ] Đã xác định **memory limit thực sự**, baseline, headroom và memory tăng thêm mỗi phép KDF.
- [ ] Số tác vụ KDF đồng thời được giới hạn theo phạm vi tài nguyên chung, kể cả nhiều process và nhiều luồng hash/rehash.
- [ ] Hàng đợi có giới hạn, timeout và backpressure được kiểm thử; permit chỉ giải phóng khi tác vụ KDF hoàn tất.
- [ ] Theo dõi peak memory, OOM events, CPU throttling, độ trễ KDF, login p95/p99 và tỷ lệ giảm tải.
- [ ] Có chống lạm dụng sớm theo tài khoản, nguồn và mức tổng thể; không phụ thuộc một bộ đếm IP duy nhất.
- [ ] Luồng tài khoản không tồn tại, hash lỗi và dummy hash đều được tính vào ngân sách.
- [ ] Việc nâng cấp hash giữ tương thích định dạng cũ/mới, tạo salt mới, cập nhật có điều kiện và có kế hoạch rollback code.
- [ ] Có MFA/passkey hoặc kiểm tra bổ sung phù hợp với rủi ro, bảo vệ cả luồng khôi phục tài khoản.
- [ ] Không đưa mật khẩu, OTP, token, hash đầy đủ vào log/telemetry.

**Câu hỏi tự kiểm tra:**

1. Vì sao một KDF memory-hard giúp tăng chi phí của kẻ tấn công ngoại tuyến nhưng cũng tạo rủi ro DoS cho máy chủ?
2. Với `memory_cost=64 MiB` và `parallelism=4` trong API Argon2id thông dụng, có nên tính 256 MiB cho một phép không? Tại sao?
3. Container 2 GiB, baseline 620 MiB, reserve 400 MiB, peak một verify 70 MiB: cận lý thuyết theo RAM là bao nhiêu? Vì sao không dùng ngay làm cấu hình?
4. Nếu pod có bốn process, mỗi process có semaphore 8 permit, tổng đồng thời tối đa theo pod là bao nhiêu?
5. Vì sao việc giải phóng semaphore khi request bị cancel, trong khi thread KDF chưa dừng, có thể làm hệ thống vượt ngân sách?
6. Vì sao cần đo cgroup/RSS chứ không chỉ heap của ngôn ngữ lập trình?
7. Khi tăng memory cost của Argon2id, cần xử lý hash cũ thế nào để vẫn cho phép đăng nhập?
8. Vì sao trong lúc quá tải không nên tự hạ password KDF xuống SHA-256?
9. Nếu dùng PBKDF2 thay Argon2id để giảm RAM, đâu là đánh đổi cần được đánh giá trong threat model?
10. Vì sao không thể dự đoán chính xác năng lực dò đoán của kẻ tấn công chỉ từ thời gian verify trên máy chủ?

**Ghi nhớ:** memory hardness chỉ mang lại lợi ích thực tế khi hệ thống chọn **KDF, salt và chi phí phù hợp**, đồng thời kiểm soát được **bộ nhớ do nhiều phép KDF chạy cùng lúc**. Hãy tính ngân sách từ memory limit thực, đo peak theo tải, giới hạn worker pool và hàng đợi trước khi gặp OOM, rồi xây dựng cơ chế nâng cấp hash và bảo vệ đăng nhập nhất quán.
