# Password policy governance: quản trị chính sách mật khẩu từ thiết kế đến vận hành

## 1. Password policy governance là gì?

**Password policy governance** là hệ thống ra quyết định, phân công trách nhiệm, phê duyệt, triển khai, giám sát và cải tiến các **quy tắc liên quan đến mật khẩu** trong toàn bộ vòng đời tài khoản. Nó trả lời nhiều câu hỏi hơn một biểu mẫu “Mật khẩu phải dài ít nhất bao nhiêu ký tự?”.

Một chương trình quản trị cần xác định:

- **Đối tượng áp dụng**: loại tài khoản, ứng dụng, dịch vụ, API, người dùng và môi trường.
- **Mục tiêu an toàn**: giảm mật khẩu dễ đoán, hạn chế việc tái sử dụng bí mật bị lộ, chống dò đoán ngoại tuyến và bảo vệ đăng nhập trực tuyến.
- **Quy tắc kỹ thuật**: tiêu chuẩn mật khẩu mới, denylist, Argon2id/bcrypt/scrypt/PBKDF2, salt, work factor, định dạng lưu trữ và nâng cấp hash.
- **Chủ sở hữu và người phê duyệt**: ai quyết định, ai triển khai, ai kiểm thử, ai theo dõi rủi ro và ai có quyền chấp nhận ngoại lệ.
- **Thời điểm thực thi**: đăng ký, đổi/đặt lại mật khẩu, đăng nhập, quản lý phiên, khôi phục tài khoản và ứng phó sự cố.
- **Bằng chứng kiểm soát**: cấu hình được triển khai, kết quả test, benchmark KDF, log sự kiện an toàn, tỷ lệ bản ghi legacy và báo cáo ngoại lệ.
- **Vòng đời thay đổi**: đánh giá rủi ro, thử nghiệm, phát hành theo giai đoạn, rollback an toàn và loại bỏ cơ chế lỗi thời.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, nội dung học tập là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. **Governance** bảo đảm những nguyên tắc ấy trở thành quy trình **thực thi được, đo được và duy trì nhất quán**, thay vì dừng ở một đoạn code hoặc một checklist.

> **Nguyên tắc cốt lõi:** Chính sách tốt phải có **chủ sở hữu, phạm vi, phiên bản, cơ chế cưỡng chế ở server, bằng chứng kiểm chứng và quy trình thay đổi**. Một tài liệu nói “mật khẩu an toàn” không đủ nếu endpoint khác vẫn lưu `SHA256(password)`, cho phép bỏ qua denylist hoặc chấp nhận token reset đã hết hạn.

## 2. Phân biệt policy, standard, procedure và control

Các từ này thường bị dùng thay nhau, gây khó kiểm toán và phân công:

| Tầng | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Policy – chính sách** | Tổ chức **yêu cầu điều gì** và tại sao? | Mật khẩu mới không được thuộc tập mật khẩu phổ biến/bị lộ; không lưu plaintext |
| **Standard – tiêu chuẩn kỹ thuật nội bộ** | Những lựa chọn cụ thể nào được **chấp nhận**? | Ưu tiên Argon2id; chuẩn hóa định dạng verifier, giới hạn tham số; các thuật toán legacy được phép verify |
| **Procedure – quy trình** | Ai làm gì, theo thứ tự nào? | Quy trình phê duyệt thay cost, benchmark, rollout, theo dõi và rollback |
| **Control – biện pháp kiểm soát** | Hệ thống **ngăn hoặc phát hiện** vi phạm thế nào? | API từ chối mật khẩu nằm trong denylist và test tự động xác minh |
| **Evidence – bằng chứng** | Làm sao chứng minh control **thật sự hoạt động**? | Kết quả pipeline, thống kê policy revision đang chạy, record audit, báo cáo lỗi |
| **Exception – ngoại lệ** | Trường hợp nào chưa tuân thủ, ai chịu rủi ro đến khi nào? | Một ứng dụng cũ còn bcrypt có thời hạn chuyển đổi và kiểm soát bù trừ |

**Ví dụ phân biệt:**

~~~text
Policy:
  "Mật khẩu mới phải được kiểm tra với denylist được phê duyệt."

Technical standard:
  "Dùng nguồn denylist có version và cơ chế lookup đã thẩm định."

Procedure:
  "Cập nhật nguồn định kỳ, chạy test, phê duyệt, triển khai rồi giám sát."

Enforcement control:
  "Đường đăng ký/đổi/reset từ chối mật khẩu được xác định là bị chặn."

Evidence:
  "Test PASS, policy revision, thời điểm cập nhật nguồn và metric lỗi."
~~~

Một tiêu chuẩn có thể dùng thông số kỹ thuật cố định, nhưng **không nên mặc định các giá trị ví dụ của một bài học là quy định bắt buộc**. Các ngưỡng thực tế phải dựa trên hướng dẫn hiện hành, khả năng hệ thống, dữ liệu thử và quyết định phê duyệt.

## 3. Mô hình đe dọa phải định hướng chính sách

Không nên chọn quy tắc mật khẩu chỉ vì “mọi nơi đều dùng” hoặc vì một mẫu giao diện đã có sẵn.

| Đe dọa | Điều gì có thể xảy ra? | Chính sách cần kiểm soát |
| --- | --- | --- |
| **Lộ database hash** | Attacker dò đoán ngoại tuyến | Password KDF chuyên dụng, salt riêng, cost được benchmark, cấm thuật toán lưu mật khẩu nhanh |
| **Credential stuffing** | Cặp email/password đã lộ ở nơi khác được thử trên ứng dụng | Denylist, rate limit nhiều chiều, MFA/passkey và giám sát |
| **Online guessing** | Nhiều lần thử password qua API | Giới hạn tốc độ trước KDF, hạn mức tài khoản/nguồn, phản hồi không lộ account state |
| **Account enumeration** | Response/timing/429 tiết lộ sự tồn tại tài khoản | Hợp đồng lỗi chung, kiểm thử timing và rate-limit behavior |
| **Chiếm session** | Attacker vẫn dùng cookie/refresh token sau khi password đổi | Revoke session/token, auth version, xác minh lại quyền |
| **Reset token bị lộ** | Người giữ token có thể đặt mật khẩu mới | Token CSPRNG, TTL, một lần dùng, purpose binding và transaction |
| **Tài khoản admin/quyền cao** | Chiếm quyền gây hậu quả lớn | Kiểm soát tăng cường, step-up và phishing-resistant MFA khi phù hợp |
| **Lỗi cấu hình/đồng bộ** | Một node vẫn dùng cost thấp hoặc bỏ qua rule | Configuration governance, kiểm tra drift, rollout và bằng chứng |
| **KDF gây quá tải** | Bot buộc nhiều Argon2id/scrypt chạy đồng thời | Budget RAM/CPU, giới hạn đồng thời, hàng đợi hữu hạn và backpressure |

Chính sách cần ghi rõ **giả định**: người dùng có thể dùng password manager không, hệ thống có tài khoản machine-to-machine không, sản phẩm dùng SSO/passkey ở đâu, có ràng buộc quy định nào, và có hạ tầng đủ RAM để dùng Argon2id theo cấu hình dự kiến hay không.

**Không đánh đồng** mật khẩu do người dùng nhớ với **API key, client secret, reset token hoặc passkey**. Chúng cần chính sách vòng đời riêng, dù có thể dùng chung nguyên tắc quản lý bí mật và thu hồi.

## 4. Phạm vi chính sách và phân loại tài khoản

Một chính sách thống nhất phải có khả năng giải thích vì sao các nhóm tài khoản có thể cần yêu cầu khác nhau:

| Nhóm | Khả năng áp dụng | Gợi ý quản trị |
| --- | --- | --- |
| **Người dùng thông thường** | Mật khẩu cục bộ, đăng ký/đổi/reset, MFA tùy nguy cơ | Chính sách nhất quán trên web/mobile/API, hỗ trợ password manager |
| **Quản trị viên và quyền cao** | Mật khẩu hoặc SSO, MFA bắt buộc theo mức rủi ro | Ưu tiên phishing-resistant MFA, session ngắn hơn hoặc step-up khi cần |
| **Nhân viên nội bộ qua SSO** | IdP có thể quản lý password policy | Xác định bên chịu trách nhiệm; không giả định dịch vụ con áp dụng lại policy mật khẩu của IdP |
| **Tài khoản cũ đang migration** | Có hash bcrypt/PBKDF2/scrypt hoặc định dạng legacy | Verify theo scheme cũ đã phê duyệt, rehash/đặt lại, theo dõi thời hạn loại bỏ |
| **Tài khoản dịch vụ / workload** | Thường dùng token, khóa hoặc danh tính máy thay cho password người dùng | Không áp quy tắc mật khẩu người dùng một cách mù quáng; quản lý rotation và quyền riêng |
| **Tài khoản khách / tạm thời** | Có vòng đời và quyền ngắn hơn | Quy tắc hết hạn, dọn dữ liệu, không bỏ qua đăng nhập an toàn chỉ vì “tạm” |

### Quy tắc phân loại tối thiểu

Mỗi hệ thống nằm trong phạm vi phải công bố: **loại danh tính**, **nguồn xác thực có thẩm quyền**, **cách lưu verifier nếu có mật khẩu cục bộ**, **yêu cầu MFA**, **chính sách session**, và **người chịu trách nhiệm tích hợp**.

Không được để một microservice tự tạo bảng password với thuật toán khác chỉ vì không dùng chung hệ thống identity. Nếu bắt buộc có credential cục bộ, nó vẫn phải tuân thủ standard đã phê duyệt hoặc có ngoại lệ chính thức.

## 5. RACI: ai quyết định, ai thực thi?

Một ví dụ phân công (tùy cơ cấu tổ chức):

| Hoạt động | Security/AppSec | Identity/Platform | Product | SRE/Operations | Risk/Compliance |
| --- | --- | --- | --- | --- | --- |
| Định nghĩa threat model và mức kiểm soát | **Chủ trì** | Tham gia | Tham gia | Tham gia | Rà soát |
| Chọn chuẩn KDF/salt/cost | **Phê duyệt bảo mật** | **Thiết kế & triển khai** | Tham vấn UX | Benchmark/capacity | Đối chiếu yêu cầu |
| Policy UX và khôi phục | Tư vấn rủi ro | Thiết kế API | **Chịu trách nhiệm trải nghiệm** | Theo dõi | Rà soát |
| Rollout/cấu hình môi trường | Xác nhận control | **Thực thi kỹ thuật** | Phối hợp | **Vận hành** | Nhận bằng chứng |
| Điều tra drift/vi phạm | **Đánh giá rủi ro** | Khắc phục code | Thông báo tác động | Giám sát/sự cố | Ghi nhận |
| Phê duyệt ngoại lệ | Đánh giá kiểm soát bù | Lập phương án | Chấp nhận tác động sản phẩm | Đánh giá vận hành | **Phê duyệt theo thẩm quyền** |

Trong RACI chuẩn, một công việc nên xác định rõ **Responsible (thực hiện)**, **Accountable (chịu trách nhiệm cuối)**, **Consulted (được tham vấn)** và **Informed (được thông báo)**. Bảng trên mang tính minh họa vai trò, **không tự tạo một cơ cấu quyền quyết định hợp lệ** cho mọi tổ chức; cần định nghĩa một đầu mối accountable cho từng quyết định.

### Những câu hỏi không được bỏ trống

- Ai **có quyền thay** thuật toán password KDF và tham số cost?
- Ai xác nhận hạ tầng đủ RAM/CPU khi thay?
- Ai duy trì denylist và xử lý khi nguồn kiểm tra không sẵn sàng?
- Ai sở hữu endpoint registration, change, reset và login ở từng ứng dụng?
- Ai có thể phê duyệt ngoại lệ? Ngoại lệ có **ngày hết hạn** không?
- Ai nhận cảnh báo khi còn legacy SHA-256 hoặc khi test xác minh hash thất bại?

**Không nên chỉ ghi “Team Backend phụ trách tất cả”.** Nếu không có bên phê duyệt bảo mật, kiểm thử độc lập và ownership cho trạng thái vận hành, chính sách dễ trở thành tài liệu không được áp dụng nhất quán.

## 6. Những control tối thiểu cần có trong password policy

Để quản trị được, mỗi quy tắc nên có **control ID**, mô tả và cách tạo bằng chứng.

| Control ID minh họa | Yêu cầu | Điểm cưỡng chế | Bằng chứng |
| --- | --- | --- | --- |
| `PW-01` | Không lưu mật khẩu plaintext hoặc dùng mã hóa có thể giải ngược làm verifier | Credential storage | Schema review, code scan, test đọc DB |
| `PW-02` | Mật khẩu mới phải qua chính sách độ dài, blocklist/breached check | Registration/change/reset | Test trường hợp chặn, version denylist |
| `PW-03` | Dùng KDF chuyên dụng, salt riêng và cost phù hợp | Hash/verify library | Cấu hình, benchmark, mẫu format hash thử |
| `PW-04` | Verifier chứa đủ thuật toán/phiên bản/cost/salt để verify và migration | Database | Schema test, round-trip test |
| `PW-05` | Không cho bypass sang thuật toán legacy sau khi nâng cấp | Login compatibility layer | Test migration và downgrade |
| `PW-06` | Giới hạn tốc độ trước KDF, giới hạn concurrency | API login/registration/reset | Load test, telemetry 429/queue/RAM |
| `PW-07` | Không tiết lộ account state trước xác minh đủ quyền | Login/forgot password | Test status/body/timing/rate limit |
| `PW-08` | Token reset entropy cao, đúng purpose, TTL và dùng một lần | Password reset | Replay/concurrency tests |
| `PW-09` | Đổi/reset mật khẩu thu hồi phiên và token theo chính sách | Session store/gateway | Test bằng session/refresh token cũ |
| `PW-10` | MFA/step-up cho nhóm/hoạt động rủi ro cao | Authentication/session | Test MFA enforcement |
| `PW-11` | Mọi thay đổi policy có version và phê duyệt | Config/deployment | Pull request, review, change record |
| `PW-12` | Ngoại lệ có chủ sở hữu, bù trừ, thời hạn và kế hoạch đóng | Risk register | Hồ sơ exception và kiểm tra expiry |

Đây là **danh mục kiểm soát mẫu**, không phải bản chứng nhận đáp ứng NIST/ISO/PCI hay một tiêu chuẩn pháp lý cụ thể. Tổ chức cần lập bảng đối chiếu giữa control nội bộ và **phiên bản tiêu chuẩn/quy định thực sự áp dụng**.

## 7. Quy tắc mật khẩu mới: tránh chính sách gây tác dụng ngược

Những quy tắc rất cũ như “bắt buộc một chữ hoa, một chữ thường, một số, một ký tự đặc biệt và đổi mỗi tháng” **không đủ** để chứng minh mật khẩu khó đoán. Người dùng có thể tạo biến thể dự đoán được hoặc tái sử dụng.

Một hướng thiết kế có lý do bảo mật rõ ràng hơn:

1. **Độ dài tối thiểu** dựa trên mô hình rủi ro, tiêu chuẩn đang áp dụng và khả năng sản phẩm; có thể khác nhau tùy có MFA hay không.
2. **Hỗ trợ passphrase dài**, nhập bằng password manager và dán giá trị; tránh giới hạn tối đa vô lý.
3. **Denylist** chặn mật khẩu phổ biến/bị lộ hoặc liên hệ rõ với tên dịch vụ/định danh.
4. Không cắt âm thầm, không chuyển mật khẩu sang lowercase hay trim nếu ứng dụng chưa có quy tắc canonicalization được thiết kế và công bố rõ.
5. Hỗ trợ Unicode nhất quán; phân biệt độ dài **ký tự** với **byte UTF-8** và kiểm soát kích thước để tránh DoS.
6. **Không ép đổi mật khẩu theo lịch đơn thuần** nếu không có yêu cầu cụ thể; ưu tiên thay khi có bằng chứng rủi ro, sự cố, người dùng yêu cầu hoặc chính sách bắt buộc.
7. Khi người dùng chọn mật khẩu bị từ chối, cung cấp thông báo **cụ thể nhưng không làm lộ bí mật**.
8. Đánh giá tác động đến người dùng khuyết tật, bàn phím di động, đa ngôn ngữ và trình quản lý mật khẩu.

### Chính sách tối đa khác chính sách cắt mật khẩu

Ứng dụng vẫn cần **giới hạn kích thước đầu vào để bảo vệ tài nguyên**. Nhưng nếu mật khẩu vượt giới hạn, server nên **từ chối rõ ràng**, không âm thầm lấy vài chục byte đầu làm bí mật.

Với **bcrypt**, nhiều triển khai lịch sử có giới hạn khoảng **72 byte** đầu vào. Nếu hệ thống cần cho phép passphrase Unicode dài, chọn Argon2id (khi phù hợp) giúp tránh ràng buộc cụ thể này. Không tăng giới hạn cột DB chứa hash để rồi tưởng rằng giới hạn 72 byte của bcrypt đã được khắc phục — hai vấn đề khác nhau.

## 8. Chính sách password hashing: thuật toán và tham số

**Password hashing không phải mã hóa thông thường.** Ứng dụng không cần giải mã mật khẩu từ verifier; khi quên mật khẩu, dùng luồng **đặt lại**, không gửi lại mật khẩu đang lưu.

| Thuật toán | Vai trò trong governance | Tham số quan trọng |
| --- | --- | --- |
| **Argon2id** | Thường là lựa chọn ưu tiên cho hệ thống mới khi có thư viện, ngân sách RAM và chính sách hỗ trợ | Bộ nhớ `m`, số lượt `t`, song song `p`, độ dài salt/hash |
| **scrypt** | Lựa chọn password KDF dùng bộ nhớ khi Argon2id không phù hợp/khả dụng hoặc cần tương thích | `N, r, p`, độ dài đầu ra, giới hạn bộ nhớ |
| **bcrypt** | Có thể giữ để verify dữ liệu cũ hoặc dùng trong hệ thống có ràng buộc | Cost logarit, biến thể/version, giới hạn byte đầu vào |
| **PBKDF2-HMAC** | Có thể phù hợp khi có yêu cầu tương thích/quy định | PRF được phê duyệt, số vòng lặp, salt và độ dài đầu ra |
| **SHA-1/SHA-256 trực tiếp** | **Không được dùng làm password verifier mới** | Không có work factor chuyên dụng và quá nhanh trước offline guessing |

Chính sách kỹ thuật phải quy định tách biệt:

- **Preferred scheme cho mật khẩu mới**.
- **Allowed verification schemes** cho bản ghi cũ (có phiên bản và thời hạn loại bỏ).
- **Ngưỡng cost được phép đọc** từ hash legacy để tránh bản ghi chứa tham số độc hại buộc server dùng RAM/CPU quá mức.
- **Cấu hình cost cho hash mới**, thay đổi khi benchmark cho thấy cần nâng.
- **Mẫu định dạng lưu**: PHC của Argon2id, modular crypt của bcrypt hoặc format self-describing khác; phải lưu đủ salt/params để xác minh.
- **Quy tắc rehash** sau khi xác minh mật khẩu hợp lệ và **cách cập nhật nguyên tử**.

### Salt, pepper và quyền quản lý khóa

**Salt** cần ngẫu nhiên riêng cho mỗi verifier, được lưu cùng hash và **không cần giữ bí mật**. **Pepper** là bí mật hệ thống **tùy chọn**, được quản lý tách khỏi DB, ví dụ qua secret manager/HSM, với quy trình xoay vòng, khôi phục và xử lý sự cố.

Không coi việc thêm pepper là lý do bỏ salt, giảm work factor hoặc bỏ password KDF. Nếu có pepper, chính sách phải ghi rõ **cách áp dụng đã được đánh giá**, nơi quản lý khóa, cấp quyền và xử lý bản ghi khi xoay/mất khóa. Không ghi pepper vào cấu hình nguồn hoặc policy YAML chứa trong repository.

## 9. Work factor governance: benchmark và ngân sách tài nguyên

Không có một cost mặc định đúng cho mọi CPU, mức tải, container quota hoặc nhóm tài khoản. Một thay đổi từ Argon2id `m=64 MiB` lên `m=128 MiB` có thể tăng khả năng chống thử đoán nhưng cũng làm tăng RAM của mỗi phép xác minh và nguy cơ quá tải.

Một phép tính giúp capacity planning:

\[
M_{\text{KDF-core,total}}
\approx C_{\text{concurrent}}\times M_{\text{per-KDF}}.
\]

Nếu cho phép **8 phép Argon2id đồng thời** và mỗi phép dùng khoảng **64 MiB** bộ nhớ theo tham số, phần bộ nhớ KDF danh nghĩa khoảng **512 MiB**, chưa tính overhead, web worker, DB driver, runtime hoặc các thành phần khác. Đây là **ước lượng nguồn lực**, không phải chứng nhận một cấu hình có đủ bảo mật.

| Chỉ số benchmark | Dùng để quyết định |
| --- | --- |
| Thời gian tạo hash và verify | Ảnh hưởng tới đăng ký, đăng nhập và reset |
| p50/p95/p99 end-to-end | Độ trễ người dùng khi tải thật và burst |
| CPU, memory peak, queue wait | Mức đồng thời và khả năng chịu tải |
| Throughput KDF hoàn tất | Năng lực phục vụ ổn định |
| Tỷ lệ timeout, lỗi cấp phát bộ nhớ | Phát hiện cost vượt khả năng thực thi |
| Tỷ lệ rehash trong login | Phần chi phí bổ sung khi nâng cấp |
| KDF per scheme/cost | Theo dõi gánh nặng từ mật khẩu legacy |

**Quy trình thay cost:** đánh giá rủi ro → xác định cấu hình ứng viên → benchmark trên hạ tầng đại diện → rà soát tính tương thích → phê duyệt → rollout có quan sát → theo dõi kết quả → quyết định duy trì/điều chỉnh.

**Không giải quyết tải cao bằng cách đổi verifier về SHA-256 trực tiếp.** Thay vào đó giới hạn request trước KDF, kiểm soát concurrency, xử lý hàng đợi hữu hạn và điều chỉnh hạ tầng.

## 10. Governance cho vòng đời credential

Chính sách phải áp dụng cho **đúng thời điểm**, không chỉ ở form đăng ký.

| Giai đoạn | Yêu cầu quản trị |
| --- | --- |
| **Đăng ký** | Kiểm tra mật khẩu mới, denylist, hash bằng scheme mới với salt, trạng thái email nếu cần |
| **Đăng nhập** | Verify bằng scheme/params của record, rate limit trước KDF, phản hồi chung, MFA/step-up |
| **Đổi mật khẩu** | Re-auth/step-up khi cần, kiểm tra mật khẩu mới, KDF hiện hành, cập nhật có điều kiện, revoke session theo chính sách |
| **Quên/đặt lại mật khẩu** | Không lộ trạng thái account, token reset ngẫu nhiên + TTL + một lần dùng, KDF mật khẩu mới, thu hồi phiên |
| **Rehash tăng work factor** | Verify record cũ rồi rehash từ mật khẩu người dùng vừa cung cấp hợp lệ, lưu salt mới; không coi là đổi bí mật |
| **Phát hiện credential bị lộ** | Đánh giá buộc đổi/thu hồi, MFA/session, thông báo và điều tra |
| **Khóa/xóa tài khoản** | Không cho token hoặc session cũ vượt trạng thái account; thực thi retention theo quy định |

~~~mermaid
flowchart TD
    A["Sự kiện vòng đời credential"] --> B{"Loại sự kiện?"}
    B -->|"Tạo / đổi / reset"| C["Kiểm tra mật khẩu mới + denylist"]
    B -->|"Đăng nhập"| D["Rate limit + verify hash hiện có"]
    B -->|"Nâng cost"| E["Verify credential cũ trước"]
    C --> F["Tạo verifier mới với salt và cost được phê duyệt"]
    D --> G{"Password đúng + trạng thái đủ quyền?"}
    E --> F
    F --> H["Cập nhật có điều kiện + kiểm soát session"]
    G -->|"Có"| I["MFA / cấp phiên sau kiểm tra trạng thái"]
    G -->|"Không"| J["Lỗi chung + telemetry an toàn"]
    H --> K["Ghi nhận policy revision và bằng chứng"]
~~~

Không để một endpoint “đổi mật khẩu bằng API” bỏ qua denylist chỉ vì giao diện web đã kiểm tra. **Mọi client phải đi qua cùng logic xác thực và policy server-side**.

## 11. Policy-as-code: biểu diễn chính sách có phiên bản

Một chiến lược hữu ích là giữ **phần tham số không bí mật** của chính sách dưới dạng dữ liệu có cấu trúc, được phê duyệt như code. Điều này giúp đối chiếu cùng một revision giữa các dịch vụ, kiểm tra drift và tạo test.

Ví dụ YAML **minh họa**, không phải chuẩn hoặc khuyến nghị thông số bắt buộc:

~~~yaml
policy_id: password-credentials-default
revision: "example-2026-r1"
scope:
  account_classes: [consumer]
  enforcement: server_side

new_password:
  min_length_codepoints: 15         # Ví dụ, không phải mức bắt buộc chung
  max_utf8_bytes: 1024              # Giới hạn tài nguyên minh họa
  allow_spaces: true
  allow_paste: true
  denylist_version: "approved-list-r1"
  breached_lookup_required: true

storage:
  preferred_scheme: argon2id
  argon2id:
    memory_kib: 65536              # 64 MiB, phải benchmark
    time_cost: 3
    parallelism: 1
    salt_bytes: 16
    hash_bytes: 32
  encoded_hash_max_bytes: 1024

legacy_verification:
  allowed_schemes: [argon2id, scrypt, bcrypt, pbkdf2]
  unknown_scheme: reject
  verify_parameters_against_allowlist: true
  rehash_after_success: true

login:
  rate_limit_before_kdf: true
  max_parallel_kdf_per_instance: 8
  mfa_on_high_risk: true

credential_change:
  step_up_required: true
  increment_auth_version: true
  revoke_old_sessions_on_password_change: true
  revoke_old_sessions_on_password_reset: true
~~~

**Cách đọc cấu hình:**

- Các số 15, 1024, 65536, 3, 1 và 8 được chọn **chỉ để minh họa cấu trúc và kiểm thử**, không nên copy thẳng thành production policy.
- `new_password` áp dụng cho **bí mật mới**; `legacy_verification` áp dụng cho **bản ghi đã lưu**. Tách hai phần để nâng chính sách mà không khóa nhầm mọi tài khoản cũ.
- `allowed_schemes` không có nghĩa mọi tham số của các scheme đó đều an toàn. Phải có allowlist phiên bản/cost được kiểm soát, gồm giới hạn trên để chống DoS.
- Không cất pepper, khóa ký session, API key hoặc mật khẩu thật trong YAML.
- Một khóa `mfa_on_high_risk` chỉ hữu ích nếu có logic thực sự đánh giá rủi ro và không thể bypass ở API.
- Tài liệu cấu hình cần có **owner, change record, review và khả năng xác định revision đang được triển khai**.

### Lưu policy revision vào đâu?

Có thể lưu `policy_revision_at_creation` ở metadata credential hoặc trong audit event, tùy kiến trúc. Nhưng **không thay** metadata bắt buộc của hash: thuật toán, cost và salt vẫn phải được lưu chính xác để xác minh bản ghi cũ.

Không dùng revision của chính sách **hiện tại** để tự đoán cost của một hash cũ. Một hệ thống có thể đã tạo hash ở nhiều revision, nhiều lần nâng cost và nhiều thuật toán khác nhau.

## 12. Ví dụ Python: thực thi chính sách mật khẩu mới ở server

Đoạn code sau minh họa hai trách nhiệm **tách biệt**:

1. Kiểm tra mật khẩu **được đề xuất** theo một policy version cụ thể.
2. Nếu được chấp nhận, tạo password hash bằng thư viện Argon2id.

Ví dụ dùng `argon2-cffi` và danh sách denylist **rất nhỏ để thử logic**, không phải dữ liệu breached-passwords thật. Không có mạng, không dùng tài khoản thật, và **chưa thể thay thế một dịch vụ sản xuất** có rate limit, MFA, DB, giám sát và chính sách denylist được phê duyệt.

~~~python
# Cài đặt nếu cần: python -m pip install argon2-cffi
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.low_level import Type


@dataclass(frozen=True)
class NewPasswordPolicy:
    revision: str
    min_codepoints: int
    max_utf8_bytes: int
    denylist_version: str


# Chỉ minh họa cấu trúc, không phải thông số chuẩn.
POLICY = NewPasswordPolicy(
    revision="example-2026-r1",
    min_codepoints=15,
    max_utf8_bytes=1024,
    denylist_version="approved-list-r1",
)

EXAMPLE_DENYLIST = {
    "password",
    "123456",
    "qwerty",
    "password12345",
    "matkhau12345678",
}

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; cần benchmark trên production.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def validate_new_password(
    proposed: str, policy: NewPasswordPolicy
) -> list[str]:
    """Chỉ trả mã lỗi, không trả lại mật khẩu hoặc digest."""
    if not isinstance(proposed, str):
        return ["invalid_type"]

    violations = []
    if len(proposed) < policy.min_codepoints:
        violations.append("too_short")

    try:
        encoded = proposed.encode("utf-8")
    except UnicodeEncodeError:
        return ["invalid_unicode"]

    if len(encoded) > policy.max_utf8_bytes:
        violations.append("too_large")

    # Dùng casefold cho tra denylist minh họa, KHÔNG
    # chuyển password sang lowercase trước khi hash.
    if proposed.casefold() in EXAMPLE_DENYLIST:
        violations.append("on_denylist")
    return violations


def create_verifier(
    proposed: str, policy: NewPasswordPolicy
) -> tuple[str, str]:
    issues = validate_new_password(proposed, policy)
    if issues:
        raise ValueError("Mật khẩu chưa đáp ứng chính sách.")
    # Argon2id tự sinh salt; hash PHC chứa thuật toán/cost/salt.
    return hasher.hash(proposed), policy.revision


assert "too_short" in validate_new_password("abc", POLICY)
assert "on_denylist" in validate_new_password(
    "password12345", POLICY
)

demo_password = "passphrase-thu-nghiem-khong-dung-that"
encoded_hash, policy_revision = create_verifier(
    demo_password, POLICY
)
assert policy_revision == "example-2026-r1"
assert hasher.verify(encoded_hash, demo_password)
~~~

**Điều code đã minh họa đúng:** xác thực kiểu và giới hạn trước KDF, có revision, tách logic denylist khỏi hash, trả lỗi không chứa plaintext và dùng thư viện Argon2id thay vì tự viết thuật toán.

**Điều còn thiếu ở production:** nguồn breached-passwords đủ rộng, kiểm tra danh sách lỗi thời/timeout, chuẩn hóa Unicode được phê duyệt, xử lý context user nếu cần, kiểm tra race khi lưu DB, transaction, rate limiting trước KDF, kiểm soát đăng nhập/MFA/session, lựa chọn tham số theo chuẩn hiện hành và phép đo thực.

### Cần tránh log thế nào?

Có thể ghi audit event:

~~~json
{
  "event": "password_policy_rejected",
  "policy_revision": "example-2026-r1",
  "reason_code": "on_denylist",
  "request_id": "test-event-001"
}
~~~

**Không ghi mật khẩu, hash của mật khẩu đề xuất hoặc raw reset token** để phân tích lý do thất bại. Ngay cả digest SHA-256 của password có thể bị thử bằng từ điển nếu bị lộ cùng thông tin người dùng.

## 13. Thiết kế nguồn sự thật và kiểm soát drift

Chính sách có thể tồn tại ở nhiều nơi: trang UI, mobile app, API gateway, backend, identity provider, hệ thống đăng ký và service reset. Nếu mỗi nơi giữ một bản sao khác nhau, người dùng có thể:

- Tạo mật khẩu trên mobile nhưng bị từ chối khi login web.
- Đổi mật khẩu từ API cũ không qua denylist.
- Được phép dùng SHA-256 legacy ở một endpoint trong khi endpoint khác đã dùng Argon2id.
- Bị áp cost thấp ở một cụm máy và cost cao ở cụm khác.
- Không thể reset vì cột DB/ORM quá ngắn cho chuỗi hash mới.

### Phân chia trách nhiệm thực thi

| Lớp | Nên làm gì? | Không nên thay thế gì? |
| --- | --- | --- |
| **Frontend** | Hiển thị gợi ý, hỗ trợ UX và kiểm tra sơ bộ | Không được là nơi thực thi policy duy nhất |
| **API Gateway** | Giới hạn lưu lượng, kích thước request, bảo vệ edge | Không tự quyết định mọi quy tắc password KDF |
| **Identity backend** | **Cưỡng chế** password policy, KDF, verify, version và session revocation | Không tin flag `password_valid=true` do client gửi |
| **Database** | Lưu nguyên verifier và metadata, uniqueness/transaction/constraint | Không tự suy thuật toán hoặc băm plaintext bằng trigger tự chế |
| **Configuration service** | Phát hành policy đã phê duyệt, version và rollback | Không lưu các bí mật pepper/session key công khai |
| **Telemetry/audit** | Ghi sự kiện tổng hợp, revision, kết quả control | Không ghi plaintext password/token/pepper |

**Cần có một policy nguồn sự thật (*source of truth*)** với kiểm tra drift: các node phải biết revision đang chạy, cảnh báo khi revision lỗi thời và từ chối cấu hình không hợp lệ. Không nên chỉ kiểm tra config ở thời điểm CI rồi quên môi trường chạy thật.

## 14. Quy trình thay đổi chính sách có kiểm soát

Một lần thay đổi ví dụ: tổ chức muốn nâng công việc Argon2id do phần cứng mới có thêm RAM.

~~~mermaid
flowchart TD
    A["Đề xuất sửa policy hoặc standard"] --> B["Phân tích rủi ro, tuân thủ và UX"]
    B --> C["Benchmark KDF + kiểm tra capacity"]
    C --> D["Code/config review và phê duyệt theo RACI"]
    D --> E["Automated tests + staging load test"]
    E --> F["Canary rollout và quan sát"]
    F --> G{"SLO, bảo mật và tương thích đạt?"}
    G -->|"Có"| H["Mở rộng rollout + ghi evidence"]
    G -->|"Không"| I["Dừng/rollback phần triển khai mới an toàn"]
    H --> J["Theo dõi legacy/rehash/ngoại lệ"]
    I --> B
~~~

Hồ sơ thay đổi nên có:

1. **Mã yêu cầu**, owner, lý do thay đổi và nguy cơ nếu không làm.
2. **Phạm vi**: những nhóm tài khoản, dịch vụ và vùng chạy nào.
3. **Phiên bản trước/sau** của policy, cấu hình KDF, denylist, schema và code.
4. **Kết quả benchmark/test**: độ trễ p50/p95/p99, peak RAM, KDF concurrency, tỷ lệ lỗi, login và reset.
5. **Kế hoạch dữ liệu cũ**: verify các record legacy thế nào, khi nào rehash, thời hạn bỏ scheme.
6. **Kế hoạch rollout/rollback**: ai bấm triển khai, điều kiện dừng, làm sao không làm bản ghi mới không verify được.
7. **Trách nhiệm sau phát hành**: theo dõi, điều tra, thông báo và đóng change.

### Rollback có giới hạn trong lĩnh vực password hash

Giả sử đã có một nhóm người dùng đổi mật khẩu và được lưu hash Argon2id với tham số/định dạng mới. Nếu rollback code về phiên bản **không hiểu hash mới**, họ có thể bị khóa tài khoản.

Vì vậy, rollout nên chuẩn bị **backward-compatible reader trước**, sau đó mới bật writer tạo format mới (*expand–migrate–contract*). Rollback lý tưởng là **ngừng tạo format mới** nhưng vẫn xác minh được các record mới đã phát hành. Không “rollback” bằng cách hạ cost của mọi hash hoặc đưa người dùng về mật khẩu cũ.

## 15. Di chuyển thuật toán legacy như một chương trình quản trị

Các hệ thống lâu năm có thể lưu bcrypt với cost thấp, PBKDF2 vòng lặp cũ, scrypt cấu hình không còn phù hợp hoặc tệ hơn là SHA-256 trực tiếp. Migration cần quản trị theo **dữ liệu và người dùng thật**, không chỉ đổi giá trị env.

| Giai đoạn | Công việc | Tiêu chí hoàn thành |
| --- | --- | --- |
| **Khảo sát** | Xác định scheme/version/cost và số bản ghi theo nhóm | Có danh mục và owner, không truy xuất plaintext |
| **Chặn nợ mới** | Ngừng tạo hash bằng thuật toán lỗi thời | Mọi endpoint tạo password mới dùng writer đã phê duyệt |
| **Đọc tương thích** | Verify bản ghi cũ qua allowlist được giới hạn chi phí | Không fallback sai định dạng/thuật toán |
| **Nâng cấp cơ hội** | Sau đăng nhập thành công, rehash từ password vừa nhập với salt mới | CAS không ghi đè credential do reset khác |
| **Khôi phục cho tài khoản không hoạt động** | Đặt lại mật khẩu an toàn theo chính sách khi cần | Không phải giữ legacy verifier vô thời hạn |
| **Loại bỏ legacy** | Tắt verifier cũ khi dữ liệu, phiên và ứng dụng đã sẵn sàng | Không còn bản ghi cần đường cũ, không có node vẫn phụ thuộc |

**Không thể lấy hash cũ rồi giải mã để có plaintext**, vì password hashing không phải mã hóa thuận nghịch. Tạo `Argon2id(old_sha256_hash)` cũng **không phải** `Argon2id(password)` theo nghĩa thông thường. Để có verifier cho mật khẩu hiện tại, cần mật khẩu người dùng vừa nhập hợp lệ hoặc luồng đặt lại.

Nếu **mật khẩu đã bị lộ**, việc rehash cùng mật khẩu chỉ làm lại cách lưu, **không vô hiệu hóa bí mật mà attacker biết**. Phải yêu cầu đổi/đặt lại mật khẩu và cân nhắc thu hồi session/refresh token.

## 16. Quản lý ngoại lệ: không để “tạm thời” trở thành vĩnh viễn

Một ngoại lệ có thể xuất hiện khi hệ thống cũ chưa nâng cấp được runtime hoặc phải đáp ứng ràng buộc kỹ thuật riêng. Governance phải biến ngoại lệ thành **rủi ro được nhìn thấy và có thời hạn**, thay vì âm thầm bỏ rule.

Hồ sơ ngoại lệ tối thiểu:

| Trường | Nội dung cần ghi |
| --- | --- |
| **Exception ID và phạm vi** | Dịch vụ, environment, nhóm tài khoản, control không tuân thủ |
| **Lý do** | Ràng buộc thực tế, bằng chứng về việc chưa triển khai được |
| **Tác động rủi ro** | Khả năng và hậu quả, nhất là nếu DB/hash bị lộ hoặc login bị lạm dụng |
| **Chủ sở hữu rủi ro** | Người chịu trách nhiệm giải quyết và báo cáo |
| **Biện pháp bù trừ** | MFA/step-up, giới hạn truy cập, giám sát, hạn chế use case hoặc giảm quyền |
| **Phê duyệt** | Người có thẩm quyền theo RACI, ngày và bằng chứng |
| **Thời hạn hết hiệu lực** | Ngày rà soát/gia hạn, không để mở vô hạn |
| **Kế hoạch loại bỏ** | Mốc nâng cấp runtime/thư viện/schema và điều kiện đóng |

**Ngoại lệ không phải “mật khẩu lưu SHA-256 vẫn chấp nhận được vì có rate limit”.** Rate limit chỉ tác động lên thử đoán trực tuyến, trong khi SHA-256 trực tiếp vẫn rất nhanh nếu database bị sao chép. Với một rủi ro nghiêm trọng, cần cân nhắc chặn tạo credential mới, buộc reset hoặc cô lập hệ thống thay vì chấp nhận kéo dài.

## 17. Governance về bảo vệ đăng nhập và phiên

Chính sách mật khẩu phải bao phủ luồng xác thực **sau khi hash đã được tạo**:

### Đăng nhập

- Giới hạn tốc độ **trước password KDF** theo nhiều chiều: IP tin cậy, định danh, cặp, tenant/global.
- Không để 429, HTTP status, thông báo và timing vô tình xác nhận tài khoản tồn tại.
- Nếu dùng dummy hash cho account không tồn tại để giảm lệch timing, kiểm soát CPU/RAM và biết rằng nó không bảo đảm toàn endpoint constant-time.
- Sau password match, yêu cầu MFA/step-up theo nhóm rủi ro; không cấp phiên sớm khi yếu tố bổ sung chưa đạt.
- Phải quản lý trạng thái tài khoản bị khóa/disabled, không coi password đúng là đủ để cấp quyền.

### Đổi và đặt lại mật khẩu

- Với **đổi mật khẩu đã đăng nhập**: xác minh lại quyền phù hợp, kiểm tra mật khẩu mới, cập nhật hash và thu hồi phiên/token theo chính sách.
- Với **đặt lại mật khẩu**: token ngẫu nhiên entropy cao, hạn dùng, đúng purpose và dùng một lần; không lộ trạng thái tài khoản qua trang công khai.
- Chỉ thu hồi session khi có **thay đổi credential được ủy quyền**, không khi kẻ lạ mới gửi một yêu cầu “quên mật khẩu” để tránh DoS.
- Nếu dùng JWT, xác định cơ chế revoke trước expiry: token version/introspection/denylist hoặc giới hạn cửa sổ còn hiệu lực được chấp nhận.
- Refresh token, “Remember me”, WebSocket và API key có thể cần xử lý riêng; không hứa đăng xuất toàn bộ nếu còn loại credential chưa thu hồi.

### Session sau thay đổi

Nếu chính sách giữ phiên hiện tại sau đổi mật khẩu, **xoay session ID/token**, gắn version mới, tránh session fixation và kiểm tra trạng thái ngay trước cấp phiên. Nếu nghi ngờ session bị chiếm, ưu tiên thu hồi toàn bộ phiên cũ và yêu cầu xác thực lại.

## 18. Evidence, audit và đo hiệu quả chính sách

Governance chỉ đáng tin khi hệ thống có thể trả lời: **quy tắc nào đang chạy, ở đâu, và chúng ta biết bằng cách nào?**

| Chỉ số/bằng chứng | Ý nghĩa |
| --- | --- |
| **Policy revision theo service/region** | Phát hiện nơi chưa cập nhật hoặc cấu hình bị drift |
| **Số credential theo scheme/cost** | Theo dõi migration và rủi ro legacy |
| **Độ tuổi nguồn denylist** | Biết mức cập nhật và tỷ lệ lỗi tra cứu |
| **Tỷ lệ password change bị từ chối theo reason code** | Xác định UX khó hiểu hoặc rule quá chặt; không log password |
| **KDF p50/p95/p99, CPU/RAM, queue wait** | Xác nhận work factor vận hành được và không tạo DoS |
| **Login 401/429, MFA fail, refresh replay** | Phát hiện lạm dụng và nguy cơ chiếm tài khoản |
| **Tỷ lệ reset token replay/expired** | Kiểm tra hiệu lực TTL/one-time và phát hiện vấn đề |
| **Session revoke propagation** | Đo thời gian token cũ bị từ chối sau đổi/reset |
| **Ngoại lệ sắp hết hạn / đã quá hạn** | Bảo đảm rủi ro không bị chấp nhận vô thời hạn |
| **CI/CD security tests và change approval** | Chứng minh control được kiểm tra trước phát hành |

### Ví dụ tiêu chí vận hành có thể kiểm chứng

Không nên ghi chung chung “mọi mật khẩu phải được bảo vệ tốt”. Thay bằng các câu có thể kiểm tra:

- “**100%** endpoint tạo mật khẩu mới gọi policy validator phía server trước khi tạo hash” — cần test và danh mục endpoint.
- “**100%** mật khẩu mới dùng writer theo scheme được phê duyệt” — cần cấu hình và kiểm chứng format dữ liệu mới.
- “Mọi thay đổi password dẫn tới **auth_version tăng** và token cũ bị từ chối trong thời gian được chính sách công bố” — cần kiểm thử token cũ qua API thật.
- “Không còn ứng dụng có ngoại lệ **quá hạn** mà không được xử lý/escalate” — cần báo cáo risk register.

**Mục tiêu 100%** là một tiêu chí đề xuất có tính nguyên tắc; cách xác minh trên môi trường nhiều node cần nêu rõ giới hạn đo và quyền truy cập dữ liệu.

Không biến audit thành kho mật khẩu, password hash, token hoặc pepper. Sự kiện có thể lưu **policy revision, control ID, reason code, thời gian, service và request ID** theo chính sách bảo vệ dữ liệu; chỉ dùng identifier ở mức cần thiết với phân quyền và retention phù hợp.

## 19. Kiểm thử policy governance từ đơn vị đến tổ chức

| Cấp kiểm thử | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| **Unit – password validation** | Mật khẩu ngắn, quá dài, nằm trong denylist, passphrase Unicode | Chấp nhận/từ chối theo revision; không âm thầm truncate |
| **Unit – KDF** | Tạo hash mới, verify đúng/sai, salt khác, cost đúng | Hash nguyên vẹn, không dùng digest nhanh trực tiếp |
| **Compatibility** | Verify bcrypt/scrypt/PBKDF2/Argon2id theo format lưu | Không đoán scheme hoặc fallback khi hash mới không khớp |
| **Migration** | Verify legacy, rehash sau thành công, CAS trong race | Không ghi đè password vừa đổi/reset |
| **API integration** | Registration/change/reset ở web/mobile/API | Không đường nào bypass denylist hoặc work factor |
| **Rate limit** | Nhiều IP, account không tồn tại, NAT, bot phân tán | Throttle công bằng trước KDF, hạn chế enumeration |
| **Session** | Đổi/reset rồi dùng cookie/refresh/JWT cũ | Từ chối đúng trong phạm vi và thời gian đã công bố |
| **Data storage** | Đọc lại PHC/modular hash dài hơn bcrypt 60 ký tự | Không cắt hoặc lowercase hash |
| **Load/performance** | Burst Argon2id/scrypt, rehash sau login | RAM/CPU, queue, p95/p99 trong ngân sách |
| **Configuration** | Một node nhận revision cũ/không hợp lệ | Phát hiện drift, từ chối config không hợp lệ hoặc cảnh báo |
| **Exception** | Ngoại lệ hết hạn/chưa phê duyệt | Cảnh báo và xử lý theo quy trình |
| **Incident rehearsal** | DB hash bị lộ, token reset bị rò hoặc stuffing | Có playbook và đo khả năng revoke/khôi phục |

**Không chỉ test ở frontend.** Attacker có thể gọi thẳng API, bỏ qua JavaScript kiểm tra mật khẩu và gửi request tới phiên bản service cũ. Những control quan trọng phải được cưỡng chế và kiểm thử ở backend.

### Bằng chứng cần giữ có giới hạn

Các báo cáo nên giữ **kết quả test, phiên bản config, environment, thời điểm, người phê duyệt và mã thay đổi**, không giữ dữ liệu credential của người dùng thật. Với test mật khẩu, dùng chuỗi giả, nguồn test an toàn và tài khoản thử do nhóm kiểm thử kiểm soát.

## 20. Ứng phó sự cố và cập nhật chính sách

Một sự cố có thể buộc chương trình governance thay đổi nhanh, nhưng vẫn cần kiểm soát rủi ro:

| Sự cố | Hành động ưu tiên | Thay đổi chính sách có thể phát sinh |
| --- | --- | --- |
| **Lộ database hash** | Xác định scheme/cost/salt, phạm vi, ngăn truy cập, đánh giá reset và thông báo | Nâng cost, loại legacy, bổ sung kiểm soát backup |
| **Lộ mật khẩu plaintext ở hệ thống khác** | Kiểm tra nguy cơ reuse, theo dõi stuffing, khuyến nghị đổi/force reset nếu có bằng chứng | Bổ sung denylist, MFA/passkey, phát hiện rủi ro |
| **Credential stuffing tăng mạnh** | Giới hạn trước KDF, bật bảo vệ theo rủi ro, điều tra thành công bất thường | Sửa rate limit đa chiều, telemetry và alert |
| **Pepper key bị lộ** | Xác định phạm vi, bảo vệ key mới, đánh giá rotation và credential | Quy trình quản trị khóa và kế hoạch migration |
| **Reset token bị lộ** | Hủy challenge/token còn hạn, điều tra, bảo vệ URL/log/outbox | Điều chỉnh TTL, dùng một lần, redaction và phương thức gửi |
| **Ứng dụng lưu hash bị cắt hoặc cost quá thấp** | Khoanh vùng dữ liệu và release, khắc phục schema/cấu hình | Bổ sung round-trip tests, guardrail CI/CD |
| **Session vẫn hợp lệ sau reset** | Thu hồi token còn tác dụng, sửa gateway/cache, điều tra quyền truy cập | Quy định SLO revoke và kiểm thử nhiều node |

### Không nhầm nâng hash với đổi bí mật

Nếu mật khẩu của người dùng **đã được attacker biết**, việc tạo một hash Argon2id mới **từ đúng mật khẩu cũ** không làm mật khẩu ấy trở nên bí mật. Cần **đổi/đặt lại mật khẩu** và xử lý những phiên có nguy cơ. Việc nâng cost là biện pháp bảo vệ dữ liệu lưu trữ cho tương lai, không thể thu hồi thông tin đã lộ.

## 21. Một tình huống thực tế: nâng chuẩn từ bcrypt sang Argon2id

Giả sử sản phẩm có ba dịch vụ web, mobile API và quản trị viên. Web đang dùng bcrypt cost cũ, mobile API còn endpoint reset trực tiếp ghi mật khẩu dạng hash SHA-256, trong khi admin đã dùng Argon2id.

**Nếu chỉ ban hành tài liệu:** nhóm có thể đổi bcrypt sang Argon2id ở web nhưng quên mobile reset; khi đó chính sách tồn tại trên giấy nhưng control chưa áp dụng toàn bộ phạm vi.

Chương trình governance nên triển khai:

1. **Inventory:** liệt kê từng endpoint tạo/verify/reset password, format DB, thuật toán, work factor và owner. Ưu tiên sửa ngay đường tạo hash bằng SHA-256 trực tiếp.
2. **Decision:** phê duyệt Argon2id làm scheme cho mật khẩu mới, xác định allowlist legacy cho verify và tiêu chí xóa nó.
3. **Design:** mở rộng cột verifier nếu cần, dùng PHC hoặc format có đầy đủ metadata, chọn salt và cost thông qua benchmark.
4. **Compatibility:** đưa code đọc được cả bcrypt và Argon2id đến mọi node trước khi ghi hash Argon2id, không fallback tùy tiện.
5. **Enforcement:** mọi đường register/change/reset dùng chung policy validator và password hash writer; không chỉ kiểm tra ở UI.
6. **Migration:** khi login bằng bcrypt thành công, rehash bằng Argon2id và cập nhật có điều kiện; với tài khoản không hoạt động có quy trình đặt lại an toàn.
7. **Protection:** giới hạn login trước KDF, áp dụng MFA cho quyền cao và thu hồi session khi đổi/reset.
8. **Evidence:** CI tests, benchmark, tỷ lệ record legacy, báo cáo exception, cảnh báo drift và kiểm tra token cũ qua API.
9. **Closeout:** chỉ bỏ bcrypt verifier khi đã xử lý dữ liệu legacy và chắc chắn không còn node cần đường xác minh ấy.

### Quyết định rollback cần ghi trước

Nếu canary tạo một lượng hash Argon2id mới rồi p95 login xấu đi, rollback **không được vô tình mất khả năng verify** các hash mới. Có thể tạm dừng writer mới, giảm tỷ lệ canary hoặc tăng capacity, nhưng các node phục vụ vẫn phải hiểu các định dạng đã phát hành.

## 22. Các sai lầm governance thường gặp

**“Có regex mật khẩu trong frontend là đã có chính sách.”** Sai. Người dùng có thể gọi trực tiếp API; các endpoint khác cũng có thể bỏ qua regex.

**“Nâng độ dài tối thiểu là đủ chống credential stuffing.”** Không. Cặp mật khẩu đã lộ có thể đúng ngay lần đầu; cần MFA/passkey, denylist, rate limit và giám sát.

**“Policy phải ép đổi mật khẩu hằng tháng cho mọi người mới an toàn.”** Không phải mặc định tốt. Cần căn cứ rủi ro/tiêu chuẩn áp dụng; đổi quá thường xuyên có thể thúc đẩy biến thể dễ đoán.

**“Chỉ cần Argon2id, không cần governance.”** Sai. Argon2id cần cost đúng, bảo vệ tài nguyên, metadata, kế hoạch nâng cấp, giới hạn đăng nhập và quản lý vòng đời.

**“Salt phải giữ bí mật.”** Không. Salt cần ngẫu nhiên và riêng cho mỗi hash, có thể lưu cùng verifier; pepper mới là bí mật tùy chọn cần quản lý khóa.

**“Một cấu hình KDF dùng được cho tất cả hạ tầng.”** Không. RAM/CPU, tải, thư viện và yêu cầu tuân thủ có thể khác; benchmark và phê duyệt theo hệ thống.

**“Dùng `auth_version` trong JWT là đã revoke token.”** Không nếu API không đối chiếu với version hiện hành hoặc cache vẫn chấp nhận bản cũ.

**“Đổi password hash tức là mọi session tự hết hiệu lực.”** Sai. Session, refresh token và API key cần cơ chế thu hồi riêng.

**“Bật chính sách mới là mọi hash cũ mạnh lên.”** Sai. Cần verify theo format cũ rồi rehash từ mật khẩu hợp lệ hoặc đặt lại.

**“Ngoại lệ không cần ngày hết hạn vì hệ thống legacy rất khó sửa.”** Sai. Nếu không có owner và deadline, nợ bảo mật dễ tồn tại vô hạn.

**“Kết quả test PASS ở CI là đã biết production đang dùng cấu hình mới.”** Không. Còn deployment drift, phiên bản thư viện, config runtime và nhiều node.

**“Rollback luôn chỉ cần deploy code cũ.”** Nguy hiểm. Code cũ có thể không hiểu định dạng verifier mới đã ghi trong DB.

**“Có dashboard lỗi đăng nhập là đủ bằng chứng tuân thủ password policy.”** Không. Cần mapping control, version, tests, định dạng hash, ngoại lệ và bằng chứng thu hồi session.

## 23. Checklist triển khai Password policy governance

- [ ] Xác định threat model, phạm vi ứng dụng/tài khoản và các yêu cầu pháp lý hoặc chuẩn nội bộ đang áp dụng.
- [ ] Phân công chủ sở hữu, người phê duyệt cuối, người vận hành và người kiểm thử; ghi RACI rõ ràng.
- [ ] Tách policy/standard/procedure/control/evidence/exception trong tài liệu quản trị.
- [ ] Đưa quy tắc mật khẩu mới vào server-side validation ở registration, change và reset.
- [ ] Hỗ trợ passphrase, password manager và Unicode nhất quán; tránh truncate mật khẩu.
- [ ] Dùng denylist mật khẩu phổ biến/bị lộ, có nguồn, phiên bản và xử lý khi nguồn lỗi.
- [ ] Cấm lưu plaintext hoặc SHA-256 trực tiếp làm password verifier; sử dụng password KDF có salt riêng và cost được benchmark.
- [ ] Xác định preferred scheme, allowed legacy schemes, allowlist cost và giới hạn tài nguyên verify.
- [ ] Lưu thuật toán, salt, cost và version đủ để verify các record cũ và nâng cấp an toàn.
- [ ] Quản lý pepper nếu có bên ngoài DB/repository, với chính sách khóa và rotation.
- [ ] Rate limit trước KDF, giới hạn KDF đồng thời và bảo vệ phản hồi khỏi account enumeration.
- [ ] Có chính sách MFA/passkey và step-up cho nhóm hoặc thao tác rủi ro cao.
- [ ] Token reset có entropy cao, đúng mục đích, TTL, dùng một lần; không lộ trạng thái tài khoản.
- [ ] Khi đổi/reset, cập nhật có điều kiện và thu hồi session/refresh token theo chính sách.
- [ ] Có policy-as-code version, phê duyệt thay đổi, release theo giai đoạn và rollback tương thích.
- [ ] Theo dõi drift, tỷ lệ legacy, kết quả benchmark, denylist age, login errors và exception.
- [ ] Mọi ngoại lệ có owner, rủi ro, bù trừ, người phê duyệt và deadline.
- [ ] Kiểm thử API, database readback, concurrency, multi-node/session revoke và khả năng chịu tải.
- [ ] Giữ evidence đủ cho audit mà không log password, password hash, reset token, session secret hoặc pepper.
- [ ] Có playbook ứng phó sự cố, kịch bản nâng cost, di chuyển thuật toán và xử lý tài khoản bị lộ.

## 24. Câu hỏi tự kiểm tra

1. **Password policy governance khác một regex kiểm tra mật khẩu thế nào?** Governance bao gồm chủ sở hữu, phê duyệt, cưỡng chế, bằng chứng, thay đổi, ngoại lệ và giám sát xuyên suốt nhiều hệ thống.
2. **Policy, standard và control có vai trò gì?** Policy nêu yêu cầu; standard cụ thể hóa giải pháp; control thực thi hoặc phát hiện vi phạm.
3. **Tại sao phải ghi policy revision?** Để xác định phiên bản quy tắc được áp dụng, kiểm tra drift, truy vết thay đổi và hỗ trợ migration.
4. **Vì sao nên phân biệt preferred scheme với legacy verification scheme?** Để ngăn tạo hash yếu mới nhưng vẫn verify an toàn dữ liệu cũ trong giai đoạn chuyển đổi.
5. **Một mật khẩu đã bị lộ có thể trở nên an toàn chỉ bằng tăng Argon2id cost không?** Không. Cần đổi/thu hồi bí mật mà attacker đã biết.
6. **Salt và pepper khác nhau thế nào về governance?** Salt ngẫu nhiên riêng, không cần bí mật; pepper là khóa bí mật tùy chọn phải bảo vệ và có vòng đời quản lý riêng.
7. **Vì sao cost phải benchmark?** Vì nó tiêu tốn CPU/RAM của cả server và attacker; cần cân bằng rủi ro offline với tải đăng nhập thật.
8. **Tại sao chỉ test frontend không đủ?** API khác hoặc client tự tạo request có thể bypass kiểm tra phía giao diện.
9. **Vì sao thay cấu hình writer KDF có thể gây lỗi rollback?** Vì đã có bản ghi định dạng mới mà code cũ không đọc/verify được.
10. **Ngoại lệ tốt cần gì?** Phạm vi, rủi ro, owner, biện pháp bù trừ, phê duyệt, thời hạn và kế hoạch loại bỏ.
11. **Nếu vừa đổi mật khẩu mà JWT cũ còn được API chấp nhận, thiếu control nào?** Thiếu cơ chế thu hồi/đối chiếu phiên bản token hoặc policy đã chấp nhận một cửa sổ hiệu lực cần được làm rõ.
12. **Metric nào cho thấy policy trên giấy chưa được thực thi ở tất cả node?** Sự khác biệt policy revision, hash scheme/cost giữa các dịch vụ, drift cảnh báo và test endpoint không đồng nhất.

**Ghi nhớ:** **Password policy governance** biến nguyên tắc mật khẩu an toàn thành **hệ thống kiểm soát có chủ sở hữu, phiên bản, phê duyệt, thực thi, kiểm thử và bằng chứng**. Nó liên kết **chọn mật khẩu không bị lộ**, **password KDF với salt/cost phù hợp**, **đăng nhập được bảo vệ**, **thu hồi phiên**, **nâng cấp hash** và **ứng phó sự cố**. Một chính sách chỉ thực sự hữu ích khi các endpoint và môi trường áp dụng nhất quán, ngoại lệ được quản lý và mỗi thay đổi có thể được kiểm chứng.
