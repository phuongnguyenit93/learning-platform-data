# Test memory dump

Một nhóm bảo mật muốn xác nhận rằng dịch vụ đăng nhập không để password, password verifier hoặc secret xác thực tồn tại lâu trong memory sau khi request kết thúc. Nhóm tạo một tài khoản thử nghiệm bằng password tổng hợp, chạy login trong môi trường cô lập, chụp process dump tại các thời điểm xác định rồi kiểm tra các vùng nhớ có thể đọc. Kết quả giúp phát hiện password còn sót trong request buffer, object string, stack, heap, exception, log context hoặc vùng nhớ của native KDF.

**Memory dump** là bản ghi nội dung bộ nhớ của process hoặc hệ thống tại một thời điểm. Tùy công cụ, nó có thể chứa stack, heap, memory mapping, register, thread state, object runtime, native allocation và dữ liệu đã giải mã trong RAM. Core dump, full process dump, minidump, JVM heap dump và Node.js heap snapshot không có cùng phạm vi; cần biết chính xác loại artifact đang kiểm tra.

Với module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, kiểm thử memory dump tập trung vào password plaintext trong luồng đăng nhập, các bản sao sau normalization/encoding, password verifier PHC, salt, pepper, TOTP seed, reset token, session token và secret được nạp vào process. Mục tiêu là **giảm thời gian và phạm vi tồn tại của bí mật trong memory, ngăn dump không cần thiết, và bảo vệ nghiêm ngặt mọi dump được tạo ra**.

Bài **“Test memory dump”** thuộc chương **Kiểm thử bảo mật**. Bài hướng dẫn lập threat model, tạo canary chỉ dùng trong lab, chụp dump an toàn, kiểm tra bằng debugger, diễn giải kết quả theo vòng đời request, đánh giá zeroization và cấu hình chống lộ core dump.

> Chỉ thực hiện kiểm thử trên ứng dụng, process và dữ liệu thử nghiệm mà nhóm được phép kiểm soát. Không tạo hoặc phân tích dump từ máy, tài khoản hay dữ liệu production của bên khác. Mọi password và secret trong ví dụ đều là dữ liệu tổng hợp.

## 1. Mục tiêu của memory dump testing

Một memory dump test tốt trả lời được các câu hỏi:

1. Password candidate xuất hiện ở những vùng nhớ nào trong lúc login?
2. Request parser, normalization, UTF-8 encoding và KDF library có tạo bản sao của password không?
3. Sau khi verify hoàn tất, buffer nào được xóa, buffer nào còn tồn tại và trong bao lâu?
4. Password verifier PHC, salt, pepper, MFA seed và token có xuất hiện trong dump không?
5. Dump có chứa bí mật trong environment, stack, heap, TLS plaintext, exception hoặc debug context không?
6. Process có cho phép user không phù hợp tạo dump, attach debugger hoặc đọc artifact không?
7. Core dump có được ghi vào thư mục chia sẻ, hệ thống crash collection, CI artifact hoặc cloud storage không?
8. Nếu dump bị lấy cắp, tổ chức có thể xác định loại credential bị lộ và phản ứng đúng không?

Kết quả không chỉ là “tìm thấy chuỗi password hay không”. Cần xác định **thời điểm, vị trí, số bản sao, chủ sở hữu vùng nhớ, thời gian sống, quyền đọc và khả năng tái sử dụng** của dữ liệu.

## 2. Threat model: ai có thể lấy memory dump?

Memory dump thường có mức nhạy cảm tương đương hoặc cao hơn database dump. Các chủ thể cần xem xét:

| Chủ thể/đường truy cập | Khả năng | Rủi ro |
| --- | --- | --- |
| Local user có quyền đọc core | Đọc dump của process khác nếu ACL/cấu hình lỏng | Lấy password hoặc token từ heap/stack |
| Operator/SRE | Thu thập dump để debug crash | Dump được tải xuống laptop hoặc ticket không kiểm soát |
| Crash collector | Tự động nhận core/minidump | Artifact lưu lâu, nhiều người/service đọc |
| CI runner | Lưu dump khi test fail | Dump bị giữ trong artifact/backup |
| Container/node administrator | Truy cập process namespace, host dump hoặc volume | Bypass boundary của application container |
| Debugger/ptrace user | Attach process hoặc tạo full dump | Đọc memory khi request đang xử lý |
| Backup/storage operator | Đọc snapshot chứa dump | Secret tồn tại ngoài lifecycle của process |
| Attacker có RCE/local privilege | Đọc memory hoặc ép process crash | Lấy credential đang hoạt động |

Phân loại theo khả năng:

- **Application-level attacker:** có thể gửi request nhưng không có quyền đọc process memory.
- **Local unprivileged user:** có thể truy cập một số file/process nếu hệ điều hành cấu hình sai.
- **Privileged operator/root:** thường có khả năng mạnh hơn để đọc memory; cần kiểm soát quyền và audit.
- **Crash pipeline operator:** không cần shell vào máy vẫn có thể truy cập dump đã thu thập.
- **Artifact reader:** có thể lấy dump từ CI, object storage, ticket hoặc shared drive.

**Không giả định container tự bảo vệ memory dump.** Quyền trên host, runtime, orchestrator, core pattern, crash agent và persistent volume đều có thể vượt ranh giới container.

## 3. Bí mật nào cần kiểm tra?

| Loại dữ liệu | Ví dụ | Mức nhạy cảm và mục tiêu |
| --- | --- | --- |
| **Password plaintext** | Candidate trong login/reset | Bí mật cao nhất; không được log hoặc tồn tại sau khi xử lý xong |
| **Normalized/encoded password** | NFC string, UTF-8 bytes, byte buffer | Vẫn là password; normalization không làm nó bớt nhạy cảm |
| **Password verifier** | Argon2id PHC, bcrypt string | Không phải plaintext nhưng cho phép đoán offline nếu bị lấy |
| **Salt** | Salt trong PHC hoặc cột riêng | Không cần giữ bí mật; vẫn nên phân loại cùng verifier |
| **Pepper/key** | HMAC key, pepper trong KMS/secret manager | Bí mật cao; dump có thể làm mất lợi ích của pepper |
| **MFA secret** | TOTP seed, recovery secret | Có thể dùng để tạo factor hợp lệ |
| **Session/refresh token** | Opaque token hoặc JWT | Có thể bị replay nếu còn hiệu lực và verifier chấp nhận |
| **Reset/invitation token** | One-time token hoặc digest | Có thể cho phép thay password/kích hoạt account |
| **Private signing key** | JWT signing, webhook key | Có thể tạo token/chữ ký được hệ thống tin |
| **Account/PII** | Email, phone, account ID | Hỗ trợ phishing, enumeration và liên kết danh tính |

### Không nhầm memory-hard scratch space với password plaintext

Argon2id và scrypt sử dụng vùng nhớ lớn làm việc với trạng thái trung gian của KDF. Dump có thể chứa buffer, block hoặc dữ liệu phụ thuộc vào implementation. **Không được kết luận rằng toàn bộ vùng nhớ Argon2id chính là password plaintext**; cũng không được mặc định rằng nó không nhạy cảm. Kiểm thử cần phân loại theo API, implementation, thời điểm và dữ liệu thực sự quan sát được.

Password plaintext có thể xuất hiện ở:

- HTTP body sau khi TLS đã giải mã.
- Buffer của web framework/parser.
- Object string hoặc byte array do application tạo.
- Bản sao do normalization, encoding, concatenation hoặc logging context.
- Stack frame và register của hàm gọi KDF.
- Input buffer của native KDF library.
- Exception, debug snapshot hoặc request tracing nếu code vô tình gắn password vào context.

Verifier PHC, pepper và token có thể được nạp vào heap hoặc cache riêng. Vì vậy cần kiểm tra nhiều loại dữ liệu, không chỉ tìm password canary.

## 4. Phân biệt các loại dump

| Loại artifact | Phạm vi thường gặp | Điểm cần kiểm tra |
| --- | --- | --- |
| **Linux core dump** | Process memory/register/thread theo kernel và core policy | Heap, stack, mappings, core pattern, collector |
| **Full process dump** | Hầu hết memory của process theo công cụ | Password buffer, native heap, thread stacks |
| **Minidump** | Chỉ một số stream/vùng nhớ được chọn | Có thể bỏ sót heap hoặc private data |
| **JVM heap dump** | Object heap của Java VM | String, byte array, request object; không đại diện toàn bộ native memory |
| **Node.js heap snapshot** | JavaScript heap/object graph | String/object giữ password; có thể không chứa native allocations |
| **Crash report** | Metadata, stack trace và một số memory excerpt | Secret vô tình được đính kèm trong context |
| **Container/VM snapshot** | Có thể bao gồm nhiều process hoặc memory state | Phạm vi lớn, nhiều secret và tenant hơn |

Một heap dump không tương đương full process dump. Nếu ứng dụng gọi native library để chạy Argon2id, Java heap snapshot có thể không hiển thị toàn bộ native memory của KDF. Cần ghi rõ **artifact type, tool version, capture mode và vùng nhớ được bao gồm** trong báo cáo.

## 5. Nguyên tắc kiểm thử an toàn

Trước khi tạo dump:

1. Dùng environment riêng cho security test, không có kết nối production.
2. Chỉ dùng password, account, verifier, pepper và token tổng hợp.
3. Tạo canary duy nhất cho từng loại secret để phân biệt vị trí xuất hiện.
4. Không đưa canary vào command-line argument, shell history, source control, ticket hoặc log.
5. Giới hạn quyền người chạy test và người đọc dump.
6. Chỉ ghi dump vào storage tạm mã hóa, ACL riêng và retention ngắn.
7. Tắt upload tự động tới crash service bên ngoài nếu chưa có phê duyệt.
8. Không bật full dump toàn hệ thống chỉ để test một endpoint.
9. Chuẩn bị kế hoạch xóa artifact và các bản sao sau khi hoàn tất.

**Dump chính là dữ liệu nhạy cảm được tạo ra trong bài kiểm thử.** Không đính kèm raw dump vào bug tracker, chat, email hoặc CI artifact chung; chỉ chia sẻ kết quả đã khử nhạy cảm và reference có kiểm soát.

## 6. Thiết kế canary cho memory test

Một canary là chuỗi thử nghiệm duy nhất, không phải password của người dùng:

```text
PASSWORD_CANARY = "MEMDUMP-TEST-PASSWORD-7F31C9"
PHC_CANARY      = "$argon2id$v=19$m=65536,t=3,p=1$TEST_SALT$TEST_HASH"
PEPPER_CANARY   = "MEMDUMP-TEST-PEPPER-2A8E"
TOTP_CANARY     = "JBSWY3DPEHPK3PXP"
TOKEN_CANARY    = "MEMDUMP-TEST-RESET-4B20"
```

Các chuỗi trên chỉ là **marker tổng hợp để kiểm tra khả năng phát hiện**. PHC minh họa không phải verifier hợp lệ và không được dùng để đăng nhập. TOTP marker không phải secret thật. Trong test thật, có thể tạo giá trị ngẫu nhiên cho mỗi run và lưu expected marker trong test harness được bảo vệ.

### Yêu cầu với canary

- Dễ tìm bằng byte/string search, không chứa PII thật.
- Không xuất hiện trong source code, argv, environment, log hoặc telemetry.
- Mỗi loại secret có marker riêng để biết scanner phát hiện gì.
- Không dùng lại giữa các run nếu cần phân biệt dump cũ/mới.
- Không gửi marker qua message broker bền vững.
- Xóa expected marker khỏi nơi chia sẻ sau khi báo cáo hoàn tất.

Tốt nhất, external test driver giữ expected marker ở process riêng và gửi candidate qua cùng request path như password test bình thường. Nếu test build cần hook để pause/capture hoặc tạo native buffer, dùng IPC/test fixture channel được kiểm soát; không nhúng marker vào binary, argv hoặc environment của target. Ghi nhận rõ vùng nhớ của harness và mọi vùng ngoài mục tiêu.

## 7. Xác định các phase cần chụp dump

Một dump duy nhất sau khi login thành công không đủ để hiểu lifecycle. Nên dùng test hook chỉ bật trong build/test environment để chụp ở các phase:

```mermaid
sequenceDiagram
    participant T as Test harness
    participant A as Auth service
    participant K as KDF library
    T->>A: Login với synthetic canary
    A->>A: Parse + normalize password
    T->>A: Capture D1 (sau parse)
    A->>K: Verify password
    T->>K: Capture D2 (trong KDF)
    K-->>A: MATCH / MISMATCH
    A->>A: Cleanup input buffers
    T->>A: Capture D3 (sau cleanup)
    A-->>T: Response
    T->>A: Capture D4 (sau request hoàn tất)
```

| Phase | Thời điểm | Mục đích |
| --- | --- | --- |
| **D0 — idle baseline** | Process đã khởi động, chưa có login | Xác định secret/config tồn tại từ startup |
| **D1 — post-parse** | Request body đã parse/normalize | Tìm bản sao do framework và application tạo |
| **D2 — in-KDF** | KDF đang chạy | Xác nhận test có quan sát được input và native worker |
| **D3 — post-cleanup** | Verify xong, cleanup đã chạy | Đánh giá password còn trong buffer/object không |
| **D4 — post-request** | Response đã gửi và request context giải phóng | Kiểm tra thời gian sống sau request |
| **D5 — idle/GC** | Sau GC/allocator cleanup nếu runtime có | Đánh giá vùng nhớ còn giữ dữ liệu cũ |
| **D6 — crash path** | Test process crash có chủ đích trong lab | Kiểm tra crash collector và core policy |

Test hook phải bị loại khỏi production build hoặc bị khóa bởi compile-time/test configuration và quyền nội bộ. Không tạo debug endpoint cho phép client tùy ý pause process, chụp dump hoặc trả memory content.

## 8. Chuẩn bị lab trên Linux

Một lab Linux tối thiểu cần:

- Process test riêng chạy bằng user không đặc quyền.
- Executable/symbols tương ứng với binary đang chạy để debugger diễn giải stack.
- Core dump path riêng, không nằm trong web root hoặc thư mục chia sẻ.
- Disk mã hóa, ACL giới hạn và quota để dump không làm đầy filesystem.
- Core collector và retention được cấu hình cho test run.
- Network egress bị chặn ngoài các dependency mock cần thiết.
- Không có production secret, service account hoặc database credential.

### Kiểm tra chính sách core dump

Các cơ chế thường gặp trên Linux:

| Cơ chế | Tác dụng | Phạm vi |
| --- | --- | --- |
| `ulimit -c` | Giới hạn kích thước core của shell/process con | Resource limit của process |
| `RLIMIT_CORE` | Giới hạn core size | Per-process limit |
| `kernel.core_pattern` | Quy định file path hoặc pipe handler nhận core | Kernel/system policy |
| `systemd-coredump` | Thu thập và quản lý core theo cấu hình systemd | Host service |
| `PR_SET_DUMPABLE` | Điều chỉnh dumpability/ptrace access của process | Linux process attribute |
| `MADV_DONTDUMP` | Đánh dấu vùng mapping không đưa vào core dump | Một vùng memory mapping |

Không giả định `ulimit -c 0` là đủ nếu core được chuyển qua pipe handler hoặc crash collector có policy riêng. Kiểm tra cả process limit, kernel `core_pattern`, systemd-coredump và agent của container/node.

**Không bật core dump production một cách rộng rãi để kiểm thử.** Lab có thể bật dump có chủ đích cho process test; production nên có policy riêng, giới hạn quyền và giảm thiểu nội dung nhạy cảm.

## 9. Tạo core dump có kiểm soát trong lab

Chỉ thực hiện trên process test đã được xác nhận là non-production. Có hai cách thường gặp:

**Cách A — thu thập core qua systemd-coredump** (nếu host đã cấu hình dịch vụ này):

```bash
# Xem metadata của đúng PID thuộc test run.
coredumpctl info <TEST_PID>

# Ghi dump vào thư mục tạm đã được tạo với quyền riêng.
coredumpctl dump <TEST_PID> --output=/secure/memdump-run/auth-test.core

# Kiểm tra quyền file ngay sau khi tạo.
chmod 0600 /secure/memdump-run/auth-test.core
```

**Cách B — dùng GDB gcore** trên process test mà user hiện tại được phép attach:

```bash
# Thư mục này phải nằm trên volume mã hóa và chỉ test operator truy cập.
install -d -m 0700 /secure/memdump-run

# <TEST_PID> là PID của process lab, không phải PID production.
gcore -o /secure/memdump-run/auth-test <TEST_PID>

# GDB tạo file có suffix PID; xác định đúng file vừa được tạo.
chmod 0600 /secure/memdump-run/auth-test.<TEST_PID>
```

Lệnh chỉ minh họa cho Linux lab. `gcore` có thể tạm dừng process trong lúc chụp, cần quyền ptrace và có thể bị chặn bởi `PR_SET_DUMPABLE`, Yama hoặc container security policy. Không nới lỏng policy trên production để chạy lệnh này.

### Lưu ý về core pattern và giới hạn kích thước

Trên Linux, nếu `kernel.core_pattern` chuyển core qua pipe handler, giới hạn `RLIMIT_CORE` có thể không có tác dụng giống trường hợp ghi file trực tiếp. Do đó:

- Kiểm tra `core_pattern` và chương trình nhận pipe.
- Kiểm tra cấu hình systemd-coredump/collector, giới hạn size và retention.
- Kiểm tra nơi collector lưu file và ai có quyền truy cập.
- Không cho collector tự động upload dump ra dịch vụ bên ngoài trong test nếu chưa được duyệt.
- Xác nhận dump không bị sao chép sang host path, volume hoặc artifact store rộng hơn dự kiến.

Không chỉ kiểm tra file cuối cùng. **Crash handler, pipe receiver và collector đều có thể đọc toàn bộ dump trước khi áp dụng retention.**

## 10. Kiểm tra dump bằng GDB

Để phân tích đúng, dùng executable và debug symbols khớp với binary tạo ra dump. Không chạy binary khác phiên bản rồi diễn giải stack hoặc địa chỉ như thể chúng khớp.

Mở dump trong lab:

```bash
gdb -q /path/to/test-auth-service /secure/memdump-run/auth-test.core
```

Một số lệnh kiểm tra:

```text
(gdb) set pagination off
(gdb) info files
(gdb) info threads
(gdb) thread apply all bt
(gdb) info proc mappings
```

`info proc mappings` giúp nhận diện vùng địa chỉ và quyền mapping được GDB biết từ core. Để tìm canary ASCII trong một vùng đã chọn:

```text
(gdb) find /b 0xSTART, 0xEND, "MEMDUMP-TEST-PASSWORD-7F31C9"
```

Thay `0xSTART` và `0xEND` bằng địa chỉ của mapping phù hợp trong output của chính dump. Nếu tìm thấy địa chỉ, có thể xem một đoạn dữ liệu trong lab:

```text
(gdb) x/s 0xFOUND_ADDRESS
```

Không copy output chứa secret thật ra terminal log hoặc ticket. Với canary tổng hợp, ghi lại mapping/phase và số lần tìm thấy; không cần đưa toàn bộ vùng nhớ vào báo cáo.

### Search bằng strings

`strings` có thể hữu ích để tìm nhanh chuỗi ASCII in được, nhưng không đủ để chứng minh memory sạch:

```bash
strings -a -n 8 /secure/memdump-run/auth-test.core |
  grep -F 'MEMDUMP-TEST-PASSWORD-7F31C9'
```

Hạn chế:

- Không tìm được mọi chuỗi UTF-16LE, binary encoding hoặc buffer không in được.
- Có thể bỏ qua memory mapping không nằm trong core.
- Không cho biết chuỗi thuộc process object nào hoặc được giữ ở phase nào.
- Có thể có false positive nếu marker xuất hiện trong test harness, debug symbols hoặc environment.
- Không phát hiện dữ liệu đã mã hóa/biến đổi nếu scanner không biết cách giải mã.

Với password có Unicode, kiểm tra cả dạng UTF-8 bytes và representation mà runtime dùng. Không đưa password thật vào command line; shell history và process listing có thể làm lộ giá trị.

## 11. Kiểm tra trên Windows và managed runtime

Trên Windows, full user-mode dump có thể được tạo bằng công cụ debug được tổ chức phê duyệt, ví dụ Sysinternals ProcDump trong lab:

```powershell
# Chỉ dùng PID của ứng dụng test và thư mục ACL riêng.
procdump.exe -ma <TEST_PID> C:\SecureLab\memdump\auth-test.dmp
```

Tùy chế độ, `-ma` tạo full dump có thể chứa nhiều vùng nhớ nhạy cảm. Không dùng PID production, không lưu vào thư mục người dùng chung và không upload file lên ticket.

Với managed runtime:

- **JVM heap dump:** xem object `String`, `char[]`, `byte[]`, request context và cache; không đại diện toàn bộ native memory.
- **Node.js heap snapshot:** xem object/string trong V8 heap; không bảo đảm bao gồm native allocation hoặc mọi vùng nhớ process.
- **.NET dump:** phạm vi phụ thuộc loại dump và công cụ; cần kiểm tra managed heap, native memory và thread stack theo mục tiêu.
- **Crash/minidump:** có thể chỉ chứa stack/register hoặc một tập memory region; ghi rõ flags và dump type.

Không suy ra “không tìm thấy password trong heap dump” nghĩa là password không có trong native heap, stack, TLS buffer hoặc process memory. Chọn artifact phù hợp với implementation KDF.

## 12. Diễn giải kết quả theo phase

Kết quả cần gắn với phase, mapping, loại artifact và nguồn dữ liệu:

| Kết quả | Diễn giải | Hành động |
| --- | --- | --- |
| Canary không xuất hiện ở D2 | Test hook/capture/scanner có thể không quan sát đúng input | Xác minh harness trước khi kết luận |
| Canary xuất hiện ở D1/D2 | Password tồn tại trong lúc xử lý là điều có thể dự kiến | Ghi nhận số bản sao và vùng nhớ |
| Canary còn ở D3/D4 | Có thể còn object/buffer/reference sau cleanup | Xác định owner và thời gian sống; giảm copy/zeroize nếu khả thi |
| Canary còn ở D5 | Có thể còn trong allocator/runtime memory | Phân tích runtime, allocator và giới hạn zeroization |
| Canary xuất hiện ở D0 | Có thể rò qua startup config, environment, fixture hoặc test harness | Tìm nguồn trước khi đánh giá login flow |
| PHC xuất hiện | Verifier được nạp vào memory | Đánh giá quyền đọc dump và không để PHC vào log |
| Pepper xuất hiện | Key/pepper được giữ trong process memory | Giảm thời gian exposure, kiểm soát dump và secret access |
| Token/MFA seed xuất hiện | Credential có thể được replay/dùng làm factor | Phân loại exposure, kiểm tra lifetime và revocation |
| Secret xuất hiện trong log/trace context | Có đường leak ngoài KDF | Sửa logging/redaction và test lại |

**Không đặt tiêu chí tuyệt đối “password không bao giờ xuất hiện trong dump D2”** nếu thiết kế phải truyền password vào KDF. Acceptance criteria cần tập trung vào việc password chỉ tồn tại trong khoảng cần thiết, các bản sao có thể kiểm soát được, được xóa khi có thể và dump bị bảo vệ.

Một scanner không tìm thấy canary chỉ là bằng chứng trong phạm vi bytes và encoding đã quét. Nó không chứng minh toàn bộ memory đã sạch.

## 13. Zeroization: xóa buffer có ý nghĩa gì?

Zeroization là ghi đè dữ liệu nhạy cảm trong buffer khi không còn cần thiết. Hiệu quả phụ thuộc ngôn ngữ, runtime, compiler, allocator, thư viện KDF và cách buffer được copy.

| Runtime/cách lưu | Giới hạn thường gặp |
| --- | --- |
| Immutable string | Không thể ghi đè nội dung tại chỗ bằng API thông thường |
| Mutable byte buffer | Có thể ghi đè buffer cụ thể, nhưng không xóa các bản sao đã tạo |
| Native input buffer | Có thể zeroize sau KDF nếu code kiểm soát được lifetime |
| Runtime heap/allocator | Memory được giải phóng có thể vẫn còn bytes cho tới khi tái sử dụng |
| Stack/register | Không phải lúc nào application cũng có thể xóa mọi bản sao |
| KDF scratch memory | Phụ thuộc implementation có clear vùng làm việc hay không |

### Cẩn trọng với Python

Ví dụ minh họa:

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

hasher = PasswordHasher()
# Test harness cung cấp canary bytes và một PHC hợp lệ từ fixture tổng hợp.
# Không hard-code canary hoặc lấy password từ argv/environment.
candidate = bytearray(test_harness.take_password_canary())
test_phc = test_harness.take_valid_test_phc()

try:
    # bytes(candidate) tạo thêm một bản sao immutable.
    password_bytes = bytes(candidate)
    try:
        hasher.verify(test_phc, password_bytes)
    except VerifyMismatchError:
        pass
    finally:
        # Xóa buffer mutable mà ứng dụng kiểm soát.
        candidate[:] = b"\x00" * len(candidate)
        del password_bytes
        del test_phc
finally:
    # Không đảm bảo xóa được mọi bản sao do Python/C extension tạo ra.
    candidate[:] = b"\x00" * len(candidate)
```

Đây là ví dụ về **giới hạn** chứ không phải bảo đảm zeroization hoàn chỉnh. `bytes(candidate)` tạo immutable copy; Python string/bytes không cung cấp bảo đảm xóa nội dung ngay tại chỗ; extension có thể tạo thêm bản sao trong native memory. `del` chỉ giảm reference count, không chứng minh vùng nhớ đã bị ghi đè. Đừng quảng cáo rằng đoạn Python này xóa sạch password khỏi process.

### C với libsodium

Khi ứng dụng kiểm soát một mutable buffer native, dùng API zeroization được thiết kế để tránh compiler loại bỏ thao tác ghi đè:

Hàm `test_fixture_password_buffer(&password_len)` bên dưới là interface giả định của test harness: trả về buffer test-only và ghi độ dài qua con trỏ; thay bằng cơ chế cấp phát buffer của dự án.

```c
#include <sodium.h>
#include <stddef.h>

int hash_test_password(void) {
    /* Buffer do test harness cấp trong memory; hàm này sở hữu và sẽ xóa nó. */
    size_t password_len = 0;
    unsigned char *password_buf = test_fixture_password_buffer(&password_len);
    char verifier[crypto_pwhash_STRBYTES];
    int result;

    if (password_buf == NULL || password_len == 0) {
        return -1;
    }

    if (sodium_init() < 0) {
        sodium_memzero(password_buf, password_len);
        return -1;
    }

    result = crypto_pwhash_str(
        verifier,
        (const char *)password_buf,
        (unsigned long long)password_len,
        crypto_pwhash_OPSLIMIT_INTERACTIVE,
        crypto_pwhash_MEMLIMIT_INTERACTIVE
    );

    sodium_memzero(password_buf, password_len);

    if (result != 0) {
        sodium_memzero(verifier, sizeof verifier);
        return -1;
    }

    /* Chỉ dùng verifier trong test harness; không in ra log. */
    sodium_memzero(verifier, sizeof verifier);
    return 0;
}
```

Đoạn C minh họa xóa buffer do ứng dụng sở hữu; KDF library, compiler, runtime, stack/register hoặc framework có thể đã tạo bản sao khác. Kiểm tra tài liệu phiên bản libsodium và behavior của API thực tế. Không xem một lần gọi `sodium_memzero` là chứng minh toàn process không còn secret.

## 14. Kiểm soát dump trên Linux

Các lớp kiểm soát có mục tiêu khác nhau:

| Kiểm soát | Tác dụng | Không giải quyết được |
| --- | --- | --- |
| `RLIMIT_CORE=0` / `ulimit -c 0` | Ngăn hoặc giới hạn core theo resource limit | Pipe handler/collector và các cách dump khác cần kiểm tra riêng |
| `PR_SET_DUMPABLE=0` | Tắt dumpability và hạn chế ptrace theo Linux policy | Không ngăn root/kernel-level access hoặc mọi crash snapshot từ host |
| `MADV_DONTDUMP` | Loại một mapping được chọn khỏi core dump | Không ngăn ptrace, debugger hoặc process đọc mapping |
| File ACL/mode | Hạn chế người đọc dump file | Không bảo vệ nếu collector đã upload/copy ra nơi khác |
| Encrypted volume | Bảo vệ dữ liệu lưu trữ khi không được mount/unlock | Không ngăn process/operator có quyền đọc volume |
| Short retention | Giảm thời gian artifact tồn tại | Không thu hồi bản sao đã tải xuống |

### PR_SET_DUMPABLE

Linux process có thể gọi `prctl(PR_SET_DUMPABLE, 0)` để làm process non-dumpable theo cơ chế của kernel. Điều này cũng ảnh hưởng khả năng attach bằng ptrace; công cụ như GDB/gcore có thể không attach được. Vì vậy, test cần có hai lượt riêng:

1. **Lượt quan sát:** process test cho phép dump có kiểm soát để kiểm tra canary và lifecycle.
2. **Lượt hardening:** process bật dumpability restriction; xác minh user không có quyền không thể tạo core/attach theo threat model.

Không bật restriction rồi dùng việc GDB thất bại làm bằng chứng rằng password đã được zeroize. Đây là kiểm soát quyền dump, không phải xóa secret khỏi memory.

### MADV_DONTDUMP

`madvise(address, length, MADV_DONTDUMP)` có thể đánh dấu một memory mapping để Linux bỏ vùng đó khỏi core dump. Cách dùng phù hợp hơn khi ứng dụng cấp phát một mapping riêng cho secret buffer; địa chỉ/độ dài cần đáp ứng yêu cầu alignment và kernel support.

**Không áp dụng mù quáng lên một phần heap allocator dùng chung.** Mapping có thể chứa object khác, page alignment có thể làm phạm vi rộng hơn dự kiến và hành vi phụ thuộc kernel. Kiểm tra bằng cách tạo dump trong lab rồi xác minh vùng mapping thực sự bị loại.

`MADV_DONTDUMP` không mã hóa memory, không ngăn root/ptrace đọc vùng nhớ nếu quyền cho phép và không xóa bytes sau khi dùng. Đây là lớp giảm dữ liệu trong core dump, không phải biện pháp thay thế zeroization hoặc access control.

### mlock không có nghĩa là không vào core

`mlock()`/`mlockall()` yêu cầu kernel giữ page trong RAM và tránh swap theo chính sách hệ điều hành. **mlock không tự loại page khỏi core dump**. Không dùng nó như một tuyên bố “secret không xuất hiện trong dump”; cần kết hợp dump policy, mapping exclusion nếu phù hợp và kiểm thử thực tế.

## 15. Cấu hình core dump trong production

Một policy production nên trả lời:

- Có cần core dump cho auth process không, hay chỉ crash metadata/stack đã giảm thiểu?
- Nếu cần dump, có thể dùng restricted collector với encryption, ACL, audit và retention ngắn không?
- Ai được phê duyệt tạo hoặc đọc dump?
- Collector có loại trừ vùng memory nhạy cảm được không?
- Dump có được gửi tới SaaS/vendor support, cloud object storage hoặc CI artifact không?
- Có data residency, legal hold và incident retention requirements không?
- Làm sao xóa mọi bản sao sau thời hạn, bao gồm replica/snapshot?

### Ví dụ systemd service hardening

Một số thiết lập có thể dùng trong unit test hoặc deployment policy sau khi đánh giá tác động:

```ini
[Service]
LimitCORE=0
```

`LimitCORE=0` là ví dụ hạn chế core theo resource limit của service. Nếu host dùng pipe core handler, systemd-coredump hoặc crash agent, cần kiểm tra cấu hình tương ứng; không giả định một dòng unit file đã vô hiệu hóa mọi loại dump.

### Ví dụ Linux process policy

```c
#include <sys/prctl.h>
#include <sys/resource.h>

int restrict_process_dumps(void) {
    struct rlimit limit = {0, 0};

    if (setrlimit(RLIMIT_CORE, &limit) != 0) {
        return -1;
    }

    if (prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) != 0) {
        return -1;
    }

    return 0;
}
```

Đây là ví dụ Linux-specific. Cần kiểm thử tương thích với crash reporting, debugger, process supervisor, container runtime và yêu cầu vận hành. Nếu ứng dụng cần crash diagnostics, thiết kế collector riêng với scope/retention/approval; không bật dump rộng chỉ để giữ debug tiện lợi.

## 16. Bảo vệ dump artifact

Vì dump có thể chứa password và token, quản lý artifact theo quy trình xử lý credential:

1. Ghi vào volume mã hóa riêng, không nằm trong web root hoặc home directory chung.
2. Tạo thư mục với quyền owner-only; file dump có ACL giới hạn.
3. Không cho người dùng ứng dụng web hoặc developer không liên quan đọc file.
4. Tắt auto-upload, sync client, desktop indexing và backup ngoài phạm vi test.
5. Ghi audit ai tạo, ai đọc, ai copy, ai xóa dump.
6. Dùng tên artifact không chứa account/email/password; chỉ dùng test run ID.
7. Chỉ xuất report đã khử nhạy cảm, không xuất memory bytes.
8. Đặt retention ngắn và xác minh việc xóa file/volume.
9. Xử lý replica, snapshot, crash collector cache và bản copy của debugger.
10. Nếu có legal/incident hold, giữ theo đúng phạm vi và phê duyệt thay vì xóa tự động.

**Xóa file không đồng nghĩa mọi bản sao đã biến mất.** SSD wear leveling, filesystem snapshot, object versioning, backup và crash collector có thể giữ dữ liệu. Với artifact tạm mã hóa bằng key riêng cho từng run, cryptographic erasure bằng hủy key/volume có thể giúp giảm rủi ro; vẫn phải xác minh snapshot và bản sao theo nền tảng.

## 17. Secret trong process: giảm thời gian exposure

Một số secret cần tồn tại trong process để thực hiện xác thực. Mục tiêu thực tế là giảm số bản sao, phạm vi người có thể đọc và thời gian sống:

- Chỉ đọc password candidate khi request đã qua giới hạn body/rate và sẵn sàng xử lý.
- Tránh đưa password vào generic request context, logger, tracing baggage hoặc error object.
- Hạn chế normalization/encoding/copy không cần thiết; nếu phải tạo bản sao, quản lý lifecycle.
- Dùng mutable buffer và API zeroization phù hợp khi runtime cho phép.
- Không cache plaintext password hoặc giữ trong session/job object.
- Không lưu password trong queue, retry payload, dead-letter queue hoặc crash annotation.
- Giảm thời gian giữ PHC/token/secret trong biến và cache; chỉ nạp pepper khi cần nếu kiến trúc cho phép.
- Phân quyền process/debugger/ptrace và crash collector.
- Tách auth process khỏi workload không cần quyền đọc credential.
- Không để test hook hoặc memory inspection endpoint tồn tại trong production.

### Pepper và secret manager

Nếu pepper được nạp vào process từ secret manager/KMS, nó có thể nằm trong memory trong suốt thời gian process chạy. Không thể kỳ vọng memory dump của process đó không bao giờ chứa pepper nếu implementation giữ key trong RAM. Hãy:

- Hạn chế process và operator có quyền đọc dump.
- Dùng KMS/HSM API để giảm thời gian key material xuất hiện trong application memory nếu mô hình hỗ trợ.
- Không log secret, key bytes hoặc request/response của secret manager.
- Theo dõi access tới secret manager và dump collector.
- Có kế hoạch rotate pepper nếu dump có khả năng bị lộ.

Không thay pepper trong verifier cũ bằng cách đổi metadata. Pepper rotation thường cần password đúng khi login để rehash, hoặc một quy trình reset phù hợp.

## 18. Logging, tracing và exception cũng là memory leak surface

Memory dump không phải đường duy nhất. Password có thể được giữ hoặc sao chép trong:

| Thành phần | Ví dụ lỗi |
| --- | --- |
| Request logger | Log toàn bộ JSON body login |
| APM/tracing | Gắn password vào span attribute/baggage |
| Exception | Exception message chứa request object hoặc candidate |
| Debugger watch | Watch expression giữ object/string lâu hơn |
| Metrics label | Đưa email/account/token vào label |
| Audit event | Ghi PHC, TOTP seed hoặc reset token |
| Crash annotation | Thêm request body vào crash metadata |
| Support bundle | Tự động thu environment/config/process snapshot |

Kiểm thử cần rà cả dump lẫn logs/traces/metrics/support bundle. Một test có thể tìm canary trong dump nhưng không thấy ở logger; vẫn phải kiểm tra collector, error report và artifact pipeline.

**Redaction nên diễn ra trước khi dữ liệu được serialize hoặc gửi ra ngoài.** Không dựa vào việc che password trên giao diện log viewer nếu raw payload vẫn được lưu ở backend.

## 19. Quy trình kiểm thử end-to-end

Một quy trình lặp lại được nên có các bước:

1. **Scope:** xác nhận service/build, runtime, KDF library, endpoint và environment được phép test.
2. **Inventory:** liệt kê password, verifier, pepper, MFA, token và secret có thể xuất hiện trong process.
3. **Canary:** tạo marker ngẫu nhiên chỉ dùng trong test run.
4. **Baseline:** capture D0 trước khi gửi login.
5. **In-flight:** chạy login và capture D1/D2 bằng test hook đã được kiểm soát.
6. **Cleanup:** để request hoàn tất, gọi cleanup/zeroization theo thiết kế và capture D3/D4.
7. **Post-request:** capture D5 nếu cần đánh giá allocator/runtime behavior.
8. **Crash path:** trong process lab riêng, thử crash có chủ đích và xác minh collector/core policy.
9. **Scan:** tìm canary ở các mapping/encoding cần thiết, đồng thời rà logs/traces/metrics/artifact.
10. **Classify:** phân loại từng phát hiện là expected-in-flight, residual-after-cleanup, unexpected secret, test harness artifact hoặc false positive.
11. **Remediate:** sửa lifecycle/copy/logging/dump policy nếu cần.
12. **Retest:** chạy lại cùng test case với canary mới và xác minh acceptance criteria.
13. **Cleanup:** xóa dump, canary và các bản sao theo retention; lưu report đã khử nhạy cảm.

### Ma trận capture tối thiểu

| Run | KDF | Capture | Điều cần xác minh |
| --- | --- | --- | --- |
| A | Argon2id | D0, D1, D2, D3, D4 | Input copies và cleanup |
| B | bcrypt | D1, D2, D3, D4 | Input handling và cost path |
| C | scrypt | D1, D2, D3, D4 | Input handling và memory-hard worker |
| D | PBKDF2 | D1, D2, D3, D4 | Input buffer và repeated PRF work |
| E | Argon2id + pepper | D0, D1, D2, D3, D4 | Pepper load/lifetime |
| F | Login + MFA | D1, D2, D3, D4 | TOTP/recovery/token lifecycle |
| G | Login thất bại | D1, D2, D3, D4 | Candidate cleanup trên mismatch |
| H | Crash test | D2, D6 | Collector, core access và retention |

Không cần chạy mọi thuật toán trong mọi phase nếu implementation dùng cùng wrapper; nhưng phải chứng minh các adapter legacy và các đường code riêng đã được bao phủ.

## 20. Acceptance criteria

Acceptance criteria phải được xác định trước khi test. Một ví dụ:

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Canary validity | Canary được phát hiện ở phase dự kiến D1/D2; test không bị false negative do capture sai |
| Request handling | Password không xuất hiện trong log, trace, metrics, exception hoặc crash annotation |
| Post-cleanup | Buffer do application sở hữu được zeroize; không còn reference không cần thiết |
| Runtime copies | Bản sao không kiểm soát được được ghi nhận như limitation, có biện pháp giảm thiểu |
| PHC verifier | Không bị log/export; dump vẫn được phân loại là dữ liệu nhạy cảm |
| Pepper/key | Chỉ có mặt khi cần; dump access được hạn chế và có rotation plan |
| MFA/session/reset | Không có token/seed ngoài lifecycle cần thiết; session/reset token không bị log |
| Dump policy | User không có quyền không thể tạo/đọc dump theo threat model |
| Collector | ACL, encryption, audit, retention và upload path đã xác minh |
| Artifact cleanup | File, snapshot, replica và bản copy được xử lý theo retention |
| Reproducibility | Có build/runtime/library/tool version, test run ID và report |

### Không dùng tiêu chí “canary không tồn tại ở bất kỳ dump nào”

Trong D1/D2, password candidate cần được chuyển vào KDF nên có thể xuất hiện trong memory. Một core dump đúng thời điểm có thể chứa input buffer. Mục tiêu là:

- Không có bí mật trong vùng/đường lưu trữ không cần thiết.
- Giảm bản sao và thời gian sống.
- Zeroize các buffer mà ứng dụng sở hữu sau khi dùng.
- Giới hạn dumpability/collector access.
- Không giữ dump lâu hoặc phát tán artifact.

Với D3/D4, có thể đặt tiêu chí chặt hơn cho application-owned buffer. Tuy nhiên, runtime allocator có thể giữ page đã giải phóng; test phải phân biệt buffer còn sống với bytes cũ còn trong page chưa được tái sử dụng.

## 21. False positive, false negative và giới hạn scanner

### False positive

- Canary xuất hiện trong test harness, debug symbols hoặc fixture embedded.
- Test marker còn trong environment/argv dù ứng dụng đã cleanup.
- Chuỗi trùng hợp với một phần metadata hoặc dữ liệu không liên quan.
- Dump chứa nhiều process/shared mapping hơn dự kiến.

### False negative

- Scanner chỉ tìm ASCII nhưng password được encode UTF-16LE hoặc representation khác.
- Mapping nhạy cảm bị loại khỏi core hoặc dump không bao gồm native memory.
- Secret bị nén, mã hóa, chia nhỏ hoặc biến đổi.
- Dump bị truncate hoặc capture không đúng phase.
- Memory page không có trong artifact do dump flags/policy.
- Canary đã được compiler/runtime copy theo dạng không scanner nhận ra.

**Không kết luận “memory sạch” chỉ từ một lệnh grep/strings.** Dùng test hook, GDB mapping inspection, runtime-aware heap tooling, source review và log/trace scanning để tạo nhiều bằng chứng độc lập.

## 22. Kiểm thử MADV_DONTDUMP trong lab

Nếu ứng dụng dùng một mapping riêng cho secret buffer, có thể kiểm thử cơ chế Linux loại mapping khỏi core. Ví dụ dưới đây chỉ tạo vùng nhớ thử nghiệm:

Hai hàm `test_harness_copy_marker` và `test_harness_pause_until_capture_complete` là hook giả định, chỉ tồn tại trong test build.

```c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <unistd.h>
#include <stddef.h>
#include <sodium.h>

int secret_mapping_test(void) {
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        return -1;
    }

    void *region = mmap(
        NULL, (size_t)page_size,
        PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS,
        -1, 0
    );
    if (region == MAP_FAILED) {
        return -1;
    }

    /* Harness ghi marker tổng hợp vào mapping; không hard-code secret. */
    test_harness_copy_marker(region, (size_t)page_size);

    /* Mapping riêng, page-aligned; chỉ có hiệu lực nếu kernel hỗ trợ. */
    if (madvise(region, (size_t)page_size, MADV_DONTDUMP) != 0) {
        sodium_memzero(region, (size_t)page_size);
        munmap(region, (size_t)page_size);
        return -1;
    }

    /* Hook test-only tạm dừng tại đây để harness chụp core. */
    test_harness_pause_until_capture_complete();
    sodium_memzero(region, (size_t)page_size);
    munmap(region, (size_t)page_size);
    return 0;
}
```

Đây là minh họa Linux-specific, cần build flags và headers phù hợp. Kiểm tra return code, kernel support và mapping trong core; không giả định thành công của `madvise` nghĩa là mọi tool/host snapshot đều bỏ qua vùng nhớ. Không dùng `MADV_DONTDUMP` trên vùng heap dùng chung nếu chưa hiểu page ownership.

## 23. Kết hợp memory dump test với password hashing test

Memory dump test cần kết hợp các bài kiểm tra password hashing khác:

- **Verifier format:** PHC hợp lệ, algorithm/version/cost đúng; không ghi verifier vào log.
- **Salt lifecycle:** mỗi verifier có salt riêng; salt không phải secret nhưng verifier vẫn nhạy cảm.
- **Pepper:** key không xuất hiện trong log/trace; dump có thể chứa key nếu process cần dùng.
- **Unicode normalization:** test password Unicode và các byte representation; mọi bản normalize vẫn là password.
- **Input limits:** giới hạn bytes/length trước khi KDF để tránh cấp phát bất thường.
- **KDF resource bounds:** PHC cost được preflight trước khi gọi KDF; dump không nên là cách duy nhất phát hiện memory exhaustion.
- **Password verification:** mismatch và match đều chạy cleanup.
- **Lazy rehash:** password candidate không bị giữ trong queue sau request; rehash chỉ xảy ra sau match và dùng CAS.
- **Session/recovery:** token và MFA seed không được log hoặc đưa vào crash context.
- **Concurrency:** nhiều request đồng thời không làm tăng bản sao password ngoài thiết kế hoặc tạo core dump không kiểm soát.

Nếu dump có verifier PHC, attacker có thể thử password offline. Nếu dump có pepper cùng verifier, tác động có thể nghiêm trọng hơn. Nếu dump có plaintext password, xử lý như credential compromise cho account test và kiểm tra có cùng đường code chứa secret thật hay không.

## 24. Khi phát hiện secret trong dump

Phản ứng theo loại dữ liệu và phạm vi:

1. Dừng chia sẻ/download dump và giới hạn quyền truy cập.
2. Xác định dump nào, process nào, phase nào, build/runtime nào và ai đã truy cập.
3. Kiểm tra canary hay secret thật; không paste giá trị vào incident ticket.
4. Nếu chỉ canary tổng hợp: ghi nhận finding, sửa test hoặc implementation và retest.
5. Nếu password plaintext thật có thể đã lộ: xử lý theo credential compromise policy; reset password, revoke sessions và kiểm tra password reuse theo mức exposure.
6. Nếu PHC verifier thật bị lộ: đánh giá algorithm/cost, password strength, pepper exposure, phạm vi dump và khả năng offline guessing; lập kế hoạch thông báo/credential reset theo risk policy.
7. Nếu pepper/private key/TOTP seed bị lộ: rotate/revoke theo loại secret và đánh giá mọi credential phụ thuộc.
8. Nếu session/reset/refresh token bị lộ: revoke token/family và xác minh token đã được replay hay chưa.
9. Bảo toàn audit/control-plane evidence; không xóa chứng cứ đang có legal/incident hold.
10. Xác định các bản sao: core collector, host cache, CI, object storage, snapshot, laptop và support bundle.
11. Sau containment, sửa dump policy/lifecycle/logging và chạy lại test bằng canary mới.

**Rehash cùng password không xử lý được plaintext password đã lộ.** Người biết password vẫn có thể đăng nhập; cần đổi password thật và xử lý session/factor liên quan. Nếu chỉ verifier bị lộ, đánh giá rủi ro offline guessing thay vì mặc định mọi trường hợp đều giống plaintext compromise.

## 25. Báo cáo kết quả kiểm thử

Một báo cáo hữu ích cần đủ thông tin để tái hiện nhưng không chứa bí mật:

| Trường | Nội dung |
| --- | --- |
| Test run ID | ID ngẫu nhiên của lần kiểm thử |
| Scope | Service/build/environment được duyệt |
| Runtime | OS/kernel, language/runtime, container settings |
| KDF | Algorithm family, library version, policy ID; không lưu password |
| Dump artifact | Core/full/minidump/heap snapshot, capture flags |
| Capture phase | D0–D6 và timestamp tương đối |
| Scanner | GDB/strings/runtime tool, version và encoding đã quét |
| Finding | Canary type, mapping/phase, count và classification |
| Cleanup | Buffer/secret cleanup đã chạy, kết quả kiểm tra |
| Dump controls | RLIMIT, PR_SET_DUMPABLE, MADV_DONTDUMP, collector policy |
| Artifact handling | Storage class, ACL, retention, deletion result |
| Limitations | Mapping không có, encoding chưa scan, native memory chưa quan sát |
| Remediation | Thay đổi cần làm, owner và retest reference |

Không đưa vào báo cáo: password, raw PHC, salt+hash, pepper bytes, TOTP seed, token, raw dump hoặc full memory excerpt. Dùng marker class/ID và kết quả tổng hợp.

## 26. Tình huống thực tế

### Tình huống A — Password còn trong Python heap sau request

Dump D4 vẫn chứa canary sau khi login trả response.

**Phân tích:** có thể còn reference trong request object, exception context, closure, cache hoặc immutable string. Kiểm tra object ownership và các bản sao; giảm scope, tránh giữ request body và xác định giới hạn zeroization của runtime.

### Tình huống B — Canary chỉ xuất hiện trong D2

Scanner tìm thấy marker khi KDF đang chạy nhưng không thấy ở D3/D4 trong các vùng application-owned.

**Phân tích:** phù hợp với input cần thiết trong lúc verify. Ghi rõ mapping, implementation và giới hạn scanner; không tuyên bố mọi native/runtime copy đã được xóa nếu không có bằng chứng.

### Tình huống C — Password nằm trong crash annotation

Core dump không có canary nhưng crash service nhận request body trong metadata.

**Phân tích:** đường leak nằm ở crash reporting chứ không phải memory mapping. Redact trước khi tạo annotation và kiểm tra crash pipeline/artifact retention.

### Tình huống D — GDB attach thất bại

Tester bật `PR_SET_DUMPABLE=0`, sau đó không thể dùng gcore.

**Phân tích:** dumpability restriction đang hoạt động theo policy; điều đó không chứng minh memory đã sạch. Dùng lượt quan sát riêng có dump cho phép trong lab, sau đó test hardening bằng negative access test.

### Tình huống E — MADV_DONTDUMP không loại vùng heap dự kiến

Ứng dụng gọi madvise trên địa chỉ object nằm trong heap allocator chung, nhưng canary vẫn xuất hiện ở core.

**Phân tích:** mapping/page ownership hoặc alignment không đúng kỳ vọng. Dùng mapping riêng page-aligned cho vùng nhạy cảm có lifecycle rõ, xác minh trong core và không coi madvise là biện pháp bảo vệ ptrace.

### Tình huống F — PHC và pepper cùng có trong dump

Dump của auth process chứa verifier PHC và pepper đã nạp từ secret manager.

**Phân tích:** verifier cho phép offline guessing; pepper có thể làm giảm hiệu quả của bảo vệ bổ sung nếu bị lộ cùng database. Giới hạn dump access, giảm key lifetime nếu kiến trúc cho phép và đánh giá rotation/credential risk.

### Tình huống G — JVM heap dump không thấy native KDF memory

Heap snapshot không chứa canary ở thời điểm KDF đang chạy.

**Phân tích:** KDF có thể chạy trong native library với buffer ngoài managed heap hoặc capture sai phase. Cần loại dump bao phủ native process memory và test hook phù hợp.

### Tình huống H — Core dump được upload tự động

Process test ghi core vào pipe handler, collector upload artifact tới bucket dùng chung.

**Phân tích:** local file ACL không bảo vệ bản copy ở bucket. Tắt upload trong lab, kiểm tra collector path, bucket ACL, audit, versioning và retention.

### Tình huống I — Mọi buffer đã free nhưng canary còn trong dump

Sau free/GC, scanner vẫn tìm thấy bytes cũ trong page.

**Phân tích:** allocator có thể chưa ghi đè vùng nhớ. Phân biệt object còn sống với stale bytes trong free region; dùng explicit zeroization cho buffer do ứng dụng kiểm soát và giảm dump exposure.

### Tình huống J — Dump được gửi qua support ticket

Kỹ sư tải full dump về laptop rồi đính kèm ticket vendor.

**Phân tích:** dump đã rời khỏi trust boundary. Thu hồi quyền/link, xác định người nhận và retention, yêu cầu xử lý artifact theo incident process; lần sau chia sẻ stack trace và report đã khử nhạy cảm trước.

## 27. Bộ kiểm thử memory dump

Các test sử dụng canary tổng hợp và process lab:

```text
01. Scope/approval xác nhận đúng service, build và test environment.
02. Không có production DB, account, secret hoặc service credential trong lab.
03. Canary được tạo riêng cho mỗi run và không nằm trong argv.
04. Canary không được ghi vào shell history, source control hoặc log.
05. D0 baseline được capture trước request.
06. D1 post-parse được capture đúng phase.
07. D2 in-KDF được capture đúng phase.
08. D3 post-cleanup được capture sau cleanup.
09. D4 post-request được capture sau response.
10. D5 post-GC/idle được capture nếu runtime hỗ trợ.
11. D6 crash path chỉ chạy trên process lab.
12. Canary phát hiện được ở phase dự kiến để chứng minh scanner hoạt động.
13. ASCII canary được scan trong các mapping phù hợp.
14. UTF-8/UTF-16 representation được kiểm tra theo runtime.
15. Scanner ghi nhận mapping/count mà không xuất raw secret.
16. Test harness/environment false positive được loại trừ.
17. Password không xuất hiện trong request logger.
18. Password không xuất hiện trong trace/span/baggage.
19. Password không xuất hiện trong exception/crash annotation.
20. Password candidate không được lưu trong cache/session/queue.
21. App-owned mutable input buffer được zeroize sau verify.
22. Mismatch path cũng chạy cleanup.
23. Match path cũng chạy cleanup.
24. Python immutable string limitation được ghi nhận nếu runtime dùng.
25. Native KDF buffer/copy behavior được xem xét theo library version.
26. PHC verifier không bị log hoặc export.
27. Pepper/key không xuất hiện ngoài scope cần thiết.
28. TOTP seed/recovery/session/reset token không bị log.
29. GDB/core artifact dùng binary/symbols khớp.
30. Core file nằm trong encrypted path và ACL owner-only.
31. Core collector không upload ngoài scope test.
32. RLIMIT_CORE/ulimit/core_pattern được kiểm tra.
33. PR_SET_DUMPABLE hardening được negative-test riêng.
34. MADV_DONTDUMP được xác minh bằng dump thực tế nếu sử dụng.
35. mlock không bị hiểu nhầm là loại khỏi core dump.
36. Windows full dump/managed heap dump được phân biệt theo scope.
37. Crash collector, CI artifact và support bundle được kiểm tra.
38. Dump access được audit theo actor/time/artifact ID.
39. Retention và cleanup bao gồm snapshot/replica/copy.
40. Rehash/credential response không làm password candidate sống lâu hơn policy.
41. PHC/pepper/token finding có classification và incident response.
42. Negative test xác minh user không phù hợp không đọc/attach/dump được.
43. Test report không chứa raw dump, password, PHC hoặc key bytes.
44. Remediation được retest bằng canary mới.
45. Artifact cleanup/deletion được xác minh và ghi nhận.
```

## 28. Bảng kiểm production

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Dump policy có được phê duyệt? | Có owner, threat model và retention |
| Auth process có thật sự cần full core? | Có lý do và scope cụ thể |
| Core collector có được bảo vệ? | ACL, encryption, audit, restricted access |
| Dump có tự upload? | Destination/retention được kiểm soát |
| Có kiểm soát ptrace/debugger? | Quyền tối thiểu, audit và hardening |
| Có giới hạn core size? | RLIMIT/core_pattern/collector được kiểm tra |
| Secret mapping có cần MADV_DONTDUMP? | Có mapping riêng và test chứng minh |
| App-owned password buffer được cleanup? | Zeroization và lifecycle test |
| Immutable runtime có limitation? | Có documented risk và giảm copy/lifetime |
| Password có bị log/trace? | Canary test không tìm thấy ở output |
| Pepper/MFA/token có trong process? | Exposure được phân loại và bảo vệ |
| Dump artifact có retention? | TTL, deletion và snapshot cleanup |
| Có test cả mismatch và match? | Hai đường đều cleanup |
| Có test crash path? | Chỉ trong lab, collector được kiểm soát |
| Có incident runbook? | Password/token/key compromise được phân biệt |

## 29. Ghi nhớ

- **Memory dump là dữ liệu nhạy cảm.** Có thể chứa password plaintext, verifier PHC, pepper, MFA seed, token, PII và nội dung TLS đã giải mã.
- **Phân biệt core dump, full process dump, minidump và managed heap snapshot.** Không tìm thấy secret trong một loại artifact không chứng minh toàn process sạch.
- **Dùng canary tổng hợp và capture theo phase.** So sánh idle, post-parse, in-KDF, post-cleanup, post-request và crash path.
- **Password có thể được copy nhiều lần.** Request parser, normalization, encoding, immutable string và native KDF wrapper đều có thể tạo representation riêng.
- **Zeroization có giới hạn theo runtime.** Xóa một buffer không xóa bản sao khác; free/GC không bảo đảm bytes đã bị ghi đè.
- **Argon2id scratch memory không đồng nghĩa plaintext password.** Phân tích theo implementation và dữ liệu quan sát, không suy diễn từ memory-hardness.
- **PR_SET_DUMPABLE, RLIMIT_CORE và MADV_DONTDUMP có mục tiêu khác nhau.** Kiểm tra core handler/collector; mlock không tự loại memory khỏi dump.
- **Bảo vệ artifact từ đầu tới cuối.** Encryption, ACL, audit, retention, upload path và bản sao đều phải được kiểm soát.
- **Không đưa password vào log, trace, queue hoặc crash annotation.** Redact trước khi serialize/gửi dữ liệu ra ngoài.
- **Nếu dump thật bị lộ, phản ứng theo loại credential.** Plaintext password, PHC verifier, pepper, MFA seed và session token có cách containment khác nhau.

### Tài liệu tham khảo

- [Linux man-pages — core(5)](https://man7.org/linux/man-pages/man5/core.5.html): core file, core pattern, resource limits và điều kiện tạo dump.
- [Linux man-pages — prctl(2)](https://man7.org/linux/man-pages/man2/prctl.2.html): PR_SET_DUMPABLE và process attributes.
- [Linux man-pages — madvise(2)](https://man7.org/linux/man-pages/man2/madvise.2.html): MADV_DONTDUMP và memory advice.
- [Linux man-pages — getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html): RLIMIT_CORE và resource limits.
- [systemd — systemd-coredump](https://www.freedesktop.org/software/systemd/man/latest/systemd-coredump.html): thu thập, lưu trữ và truy xuất core dump.
- [GDB Manual — Examining the Stack](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Stack.html): stack/thread inspection.
- [GDB Manual — Searching Memory](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Searching-Memory.html): lệnh find để tìm dữ liệu trong vùng nhớ.
- [Microsoft Sysinternals — ProcDump](https://learn.microsoft.com/sysinternals/downloads/procdump): tạo dump process trên Windows.
- [Python — Data model](https://docs.python.org/3/reference/datamodel.html): object lifetime và giới hạn quản lý memory của Python.
- [Python — bytearray](https://docs.python.org/3/library/stdtypes.html#bytearray-objects): mutable byte sequence.
- [libsodium — Memory management](https://doc.libsodium.org/memory_management): sodium_memzero, memory locking và secret memory.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password verifier, salt, pepper và KDF.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): loại bỏ password, token và secret khỏi log.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id và tham số memory/time/parallelism.
