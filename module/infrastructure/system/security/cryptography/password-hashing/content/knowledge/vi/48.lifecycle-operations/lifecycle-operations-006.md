# Đào tạo đội vận hành password hashing

Đội vận hành chịu trách nhiệm giữ cho hệ thống xác minh mật khẩu hoạt động an toàn, ổn định và có thể khôi phục khi có sự cố. Công việc này bao gồm theo dõi hiệu năng của password KDF, quản lý cấu hình thuật toán, hỗ trợ nâng cấp verifier cũ, bảo vệ pepper và các khóa liên quan, kiểm soát thay đổi, điều tra dấu hiệu tấn công và phối hợp với đội ứng dụng khi luồng đăng nhập gặp lỗi.

Một chương trình đào tạo hiệu quả phải giúp từng vai trò biết mình được phép làm gì, cần kiểm tra bằng chứng nào, khi nào phải dừng thay đổi và lúc nào cần chuyển cấp xử lý. Người vận hành cần hiểu vì sao mật khẩu được lưu bằng password hashing chậm và có salt, vì sao không thể đổi tham số tùy tiện trên toàn bộ dữ liệu, và cách phân biệt lỗi xác minh với sự cố về năng lực hạ tầng hoặc quản lý bí mật.

## 1. Mục tiêu đào tạo

Sau chương trình, thành viên đội vận hành có thể:

- Giải thích mô hình lưu và xác minh mật khẩu, phân biệt password hashing với mã hóa có thể giải mã và hash nhanh thông thường.
- Nhận diện verifier của Argon2id, bcrypt, scrypt và PBKDF2; hiểu ý nghĩa các tham số được lưu cùng verifier.
- Kiểm tra cấu hình KDF, năng lực CPU/RAM, latency, throughput, queue và ảnh hưởng đến SLO đăng nhập.
- Thực hiện quy trình thay đổi profile KDF, nâng cấp verifier và xử lý credential legacy theo kế hoạch có thể rollback.
- Quản lý pepper và khóa liên quan theo nguyên tắc phân quyền, versioning, rotation và khôi phục.
- Phát hiện và xử lý bất thường như login flood, password spraying, credential stuffing, rò rỉ verifier hoặc pepper.
- Bảo vệ dữ liệu nhạy cảm trong log, metric, tracing, ticket, bản sao lưu và môi trường kiểm thử.
- Thu thập bằng chứng vận hành, diễn tập runbook và chuyển cấp đúng thời điểm.

Đào tạo không thay thế quyền phê duyệt hoặc quy trình thay đổi của tổ chức. Người hoàn thành bài học phải thực hiện đúng vai trò đã được cấp và dùng profile, ngưỡng, công cụ đã được phê duyệt cho môi trường của mình.

## 2. Phân vai và ranh giới trách nhiệm

Không nên giao mọi thao tác password hashing cho một nhóm không phân biệt quyền. Các vai trò dưới đây là mô hình tham khảo; một tổ chức nhỏ có thể gộp vai trò, nhưng vẫn cần giữ phân tách nhiệm vụ đối với thao tác có thể ảnh hưởng diện rộng.

| Vai trò | Trách nhiệm chính | Thao tác điển hình | Ranh giới cần giữ |
|---|---|---|---|
| Application engineer | Tích hợp thư viện KDF và luồng xác minh | Hash, verify, rehash-on-login, xử lý lỗi xác thực | Không tự thay profile production hoặc truy xuất pepper |
| SRE / Platform operator | Sức khỏe dịch vụ, năng lực và triển khai | Theo dõi latency, CPU/RAM, queue, rollout và rollback | Không đọc plaintext password hoặc xuất verifier hàng loạt |
| Security engineer | Chính sách mật khẩu và đánh giá rủi ro | Duyệt profile KDF, threat model, tiêu chí ứng cứu | Không tự ý thay đổi production ngoài quy trình được duyệt |
| Secrets / Key administrator | Quản lý pepper và khóa | Cấp quyền, tạo version, rotation, kiểm tra audit KMS/HSM | Không tự truy cập dữ liệu tài khoản nếu không cần thiết |
| Incident commander | Điều phối sự cố | Chọn mức độ, phân công, quyết định containment và truyền thông | Không tự thực hiện thao tác kỹ thuật khi thiếu người có quyền chuyên trách |
| Auditor / Compliance partner | Xác minh kiểm soát và bằng chứng | Rà soát cấu hình, quyền, log và hồ sơ thay đổi | Truy cập theo phạm vi được phê duyệt, ưu tiên dữ liệu đã khử định danh |
| Support / Helpdesk | Hỗ trợ người dùng | Hướng dẫn reset, xác minh danh tính theo quy trình | Không yêu cầu người dùng gửi mật khẩu, OTP hoặc token qua ticket |

Mỗi dịch vụ cần có chủ sở hữu kỹ thuật và người phê duyệt chính sách. Danh sách liên hệ on-call phải nêu rõ người có quyền thay đổi profile, người quản lý pepper, người vận hành nền tảng và người có thể điều phối sự cố ngoài giờ.

## 3. Năng lực nền tảng đội vận hành phải nắm

### 3.1. Mô hình lưu và xác minh mật khẩu

Mật khẩu do người dùng nhập được xử lý trong luồng xác thực. Khi tạo hoặc đổi mật khẩu, hệ thống tạo salt ngẫu nhiên riêng cho credential và chạy password KDF với profile được duyệt. Kết quả verifier thường chứa định danh thuật toán, tham số, salt và output hash. Khi đăng nhập, hệ thống đọc verifier, phân tích thuật toán cùng tham số, chạy verify và so sánh theo cách an toàn của thư viện.

Verifier không phải ciphertext để giải mã ra mật khẩu. Nếu cơ sở dữ liệu verifier bị đánh cắp, kẻ tấn công có thể thử đoán ngoại tuyến; salt làm mất lợi thế của bảng tra cứu dùng chung, còn KDF chậm hoặc memory-hard làm tăng chi phí mỗi lần đoán. Vì vậy, cần bảo vệ cả dữ liệu verifier lẫn năng lực xác minh trước tải bất thường.

### 3.2. Các thuật toán và ý nghĩa vận hành

| Thuật toán | Đặc điểm cần hiểu | Điều đội vận hành phải theo dõi |
|---|---|---|
| Argon2id | KDF memory-hard, kết hợp đặc tính chống tấn công qua kênh phụ và chi phí bộ nhớ | Phiên bản, memory cost, time cost, parallelism, RAM trên mỗi verify và giới hạn đồng thời |
| scrypt | KDF memory-hard, chi phí phụ thuộc N, r và p | Bộ nhớ dự kiến, giới hạn max memory, concurrency và khả năng từ chối tham số quá lớn |
| bcrypt | KDF chuyên cho mật khẩu với cost logarit; có giới hạn xử lý đầu vào theo byte trong nhiều triển khai | Cost, hành vi với mật khẩu dài hơn giới hạn triển khai, phiên bản và khả năng tương thích |
| PBKDF2 | KDF lặp nhiều vòng; cấu hình thường gồm PRF, số vòng và độ dài output | PRF, iteration count, thời gian verify, yêu cầu tương thích hoặc chính sách mật mã của môi trường |

Không so sánh trực tiếp con số cost giữa các thuật toán. Một giá trị cost của bcrypt không tương đương số vòng PBKDF2, cũng không tương đương memory/time cost của Argon2id hoặc N/r/p của scrypt. Việc chọn profile phải dựa trên chính sách bảo mật, benchmark trên phần cứng thực tế và SLO của dịch vụ.

Đội vận hành cần biết định dạng verifier của thư viện đang dùng, ví dụ chuỗi PHC cho các thuật toán hỗ trợ định dạng này. Không tự phân tích verifier bằng cách tách chuỗi tùy tiện hoặc giả định mọi bản ghi có cùng thuật toán. Dữ liệu legacy có thể chứa định dạng, encoding hoặc tham số khác nhau; bộ đọc verifier phải xử lý có giới hạn và từ chối cấu trúc không hợp lệ.

### 3.3. Salt, pepper và khóa

Salt là giá trị ngẫu nhiên, không bí mật, được lưu cùng verifier để mỗi credential có salt riêng. Pepper là bí mật bổ sung được quản lý ngoài cơ sở dữ liệu verifier, thường qua KMS, HSM hoặc dịch vụ secrets. Pepper không thay thế salt và không nên được lưu cạnh verifier trong cùng một kho dữ liệu.

Nhân viên vận hành phải biết nơi lưu pepper, cách ứng dụng lấy quyền sử dụng, version nào đang hoạt động và quy trình khôi phục khi KMS/HSM gặp sự cố. Không ghi pepper vào biến môi trường dễ bị dump, log, ticket, file cấu hình hoặc pipeline CI. Không sao chép pepper vào máy cá nhân để thử nghiệm.

### 3.4. Đường đi xác minh và các giới hạn tài nguyên

Một lần đăng nhập có thể bao gồm tra cứu tài khoản, đọc verifier, kiểm tra giới hạn tần suất, chờ worker, chạy KDF, cập nhật verifier nếu cần rehash, phát hành session và các bước MFA. Cần phân biệt thời gian của KDF với tổng thời gian đăng nhập để tìm đúng nguyên nhân khi latency tăng.

Argon2id và scrypt tiêu thụ bộ nhớ đáng kể theo profile. Khi tăng concurrency, tổng RAM có thể tăng gần theo số phép verify đồng thời nhân với bộ nhớ mỗi phép, ngoài overhead của tiến trình. Bcrypt và PBKDF2 chủ yếu tạo áp lực CPU theo cấu hình. Một attacker có thể lợi dụng endpoint đăng nhập để tiêu hao tài nguyên nếu hệ thống không có admission control, rate limit, queue bound và giới hạn tham số verifier.

## 4. Ma trận năng lực theo vai trò

Dùng ma trận sau để xác định nội dung cần học và quyền thực hành. Mức 1 là nhận biết, mức 2 là thao tác theo runbook, mức 3 là thiết kế hoặc phê duyệt trong phạm vi được giao.

| Năng lực | Engineer | SRE / Platform | Security | Key admin | Incident commander | Support |
|---|---:|---:|---:|---:|---:|---:|
| Giải thích KDF, salt và verifier | 3 | 2 | 3 | 2 | 2 | 1 |
| Đọc profile Argon2id/bcrypt/scrypt/PBKDF2 | 2 | 2 | 3 | 1 | 2 | 1 |
| Theo dõi latency, CPU, RAM và queue | 2 | 3 | 2 | 1 | 2 | 1 |
| Triển khai rehash-on-login | 3 | 2 | 2 | 1 | 1 | 0 |
| Thay đổi profile KDF production | 2 | 2 | 3 | 1 | 2 | 0 |
| Rotation pepper / xử lý key incident | 1 | 2 | 2 | 3 | 2 | 0 |
| Điều tra verifier dump | 2 | 2 | 3 | 2 | 3 | 0 |
| Hỗ trợ reset và giao tiếp người dùng | 1 | 1 | 2 | 0 | 2 | 3 |
| Thu thập evidence và audit trail | 2 | 3 | 3 | 3 | 3 | 1 |

Ma trận không cấp quyền tự động. Quyền production phải được quản lý trong hệ thống IAM và quy trình phê duyệt riêng. Người có mức năng lực cao vẫn chỉ được thao tác trong phạm vi vai trò và quyền hiện hành.

## 5. Lộ trình đào tạo

Chương trình có thể triển khai thành các buổi ngắn kết hợp lab. Thời lượng cụ thể phụ thuộc kinh nghiệm của đội và mức độ phức tạp của hệ thống.

| Chặng | Nội dung | Hoạt động | Bằng chứng hoàn thành |
|---|---|---|---|
| 1. Nền tảng | Password hashing, salt, pepper, verifier và offline guessing | Giải thích một luồng hash/verify trên dữ liệu giả | Bài kiểm tra khái niệm và sơ đồ luồng |
| 2. Thuật toán | Argon2id, bcrypt, scrypt, PBKDF2 và định dạng verifier | Đọc profile mẫu, nhận diện tham số không hợp lệ | Bảng diễn giải verifier mẫu |
| 3. Hiệu năng | Benchmark, SLO, concurrency, memory pressure và queue | Đọc dashboard và phân tích tình huống latency | Báo cáo phân tích metric giả lập |
| 4. Vòng đời | Rehash, migration, legacy credential và rollout | Thực hiện migration trên fixture tổng hợp | Kế hoạch rollout và rollback |
| 5. Secrets | Pepper, KMS/HSM, versioning và rotation | Diễn tập rotation trên môi trường lab | Checklist key lifecycle và audit record giả lập |
| 6. Ứng cứu | Credential stuffing, verifier dump, pepper compromise và login outage | Tabletop exercise và xử lý runbook | Timeline, quyết định và báo cáo sau diễn tập |
| 7. Vận hành thường nhật | Change management, access review, evidence và handover | Rà soát hồ sơ thay đổi và bàn giao ca | Hồ sơ hoàn chỉnh theo mẫu tổ chức |

Người mới nên hoàn thành nền tảng và lab trước khi được đưa vào lịch on-call. Người đã có kinh nghiệm có thể được đánh giá đầu vào để rút ngắn phần lý thuyết, nhưng vẫn phải chứng minh khả năng thực hiện runbook và nhận diện rủi ro của hệ thống cụ thể.

## 6. Runbook mà đội phải thực hành

### 6.1. Kiểm tra sức khỏe password verification

Mục tiêu là xác định liệu dịch vụ đang đáp ứng SLO và có đủ năng lực xử lý verify hay không.

1. Xác nhận phạm vi: dịch vụ, môi trường, vùng triển khai và khoảng thời gian.
2. Kiểm tra tỷ lệ đăng nhập thành công/thất bại, latency end-to-end và latency KDF riêng nếu có instrumentation.
3. Kiểm tra CPU, RSS, memory pressure, throttling, số worker đang chạy và độ dài queue.
4. Phân tách tải hợp lệ, lỗi credential, rate limit và lỗi phụ thuộc như database hoặc KMS.
5. Đối chiếu thay đổi gần nhất: profile KDF, library version, deployment, autoscaling hoặc chính sách rate limit.
6. Nếu có nguy cơ quá tải, áp dụng admission control và rate limit theo runbook; không tự giảm profile KDF trên diện rộng để xử lý sự cố.
7. Ghi lại dashboard, thời điểm, phạm vi ảnh hưởng và quyết định xử lý.

Metric nên dùng nhãn có cardinality thấp như service, environment, algorithm family, profile version và outcome. Không gắn username, email, password, salt, verifier, token, IP đầy đủ hoặc request body vào metric label.

### 6.2. Thay đổi profile KDF

Thay đổi profile có thể ảnh hưởng CPU, RAM, latency, dung lượng queue và khả năng xác minh credential. Trước khi triển khai cần:

- Có lý do bảo mật hoặc vận hành được ghi nhận và người phê duyệt.
- Benchmark hash và verify trên loại máy, container limit và runtime gần với production.
- Đánh giá concurrency và peak memory, không chỉ đo một request đơn lẻ.
- Kiểm tra tương thích với mọi phiên bản ứng dụng đang chạy và định dạng verifier đã tồn tại.
- Xác định cách nhận diện verifier cần nâng cấp, chiến lược rehash và metric theo dõi tiến độ.
- Đặt ngưỡng rollback, phạm vi canary và người có quyền quyết định dừng.

Triển khai theo canary hoặc cohort nhỏ. Theo dõi p50/p95/p99, throughput, CPU, RAM, queue wait, timeout và lỗi verify. Mở rộng từng bước khi các chỉ số nằm trong ngưỡng đã phê duyệt. Nếu vượt ngưỡng, dừng rollout và thực hiện phương án rollback đã kiểm thử.

Không hạ chi phí KDF toàn hệ thống chỉ để giảm latency khi chưa đánh giá tác động an ninh. Nếu cần giảm tải khẩn cấp, ưu tiên kiểm soát lưu lượng, giới hạn đồng thời, mở rộng năng lực hoặc cô lập nguồn tấn công theo runbook.

### 6.3. Rehash và migration verifier

Rehash-on-login thường là cách nâng cấp dần credential: sau khi mật khẩu cũ được xác minh thành công, ứng dụng kiểm tra verifier có còn phù hợp profile hiện hành hay không. Nếu cần, ứng dụng tính verifier mới từ mật khẩu vừa được người dùng cung cấp và cập nhật có kiểm soát.

Quy trình cần bảo đảm:

1. Chỉ rehash sau khi verify credential cũ thành công.
2. Tạo salt mới và dùng profile đích đã được phê duyệt.
3. Cập nhật có kiểm soát đồng thời với thay đổi mật khẩu hoặc reset khác; dùng optimistic locking/CAS hoặc cơ chế tương đương để tránh ghi đè credential mới hơn.
4. Không ghi plaintext password vào queue, log hoặc job nền để rehash sau.
5. Ghi metric về số verifier cần nâng cấp, số lần thử, số lần commit, conflict và lỗi bằng nhãn tổng hợp.
6. Xác định cách xử lý tài khoản không đăng nhập trong thời gian dài: giữ legacy có kiểm soát, yêu cầu reset hoặc áp dụng chính sách theo rủi ro.

Không nên trích xuất toàn bộ mật khẩu hoặc verifier để chạy một batch rehash ngoài luồng. Nếu không có plaintext password, hệ thống không thể đơn giản chạy lại KDF trên verifier cũ để tạo verifier mới cho cùng mật khẩu. Khi verifier cũ bị coi là không còn chấp nhận được, có thể cần yêu cầu người dùng reset mật khẩu theo kế hoạch và đánh giá mức độ rủi ro.

### 6.4. Pepper rotation

Pepper rotation phải được thiết kế trước khi cần dùng. Hồ sơ thiết kế cần nêu version, nơi lưu, quyền truy cập, cách ứng dụng chọn key version, thời gian overlap và điều kiện kết thúc version cũ.

Nếu verifier có metadata về pepper version, ứng dụng có thể xác định version cần dùng để verify. Khi người dùng đăng nhập thành công, có thể nâng cấp verifier sang version hiện hành nếu thiết kế cho phép và người dùng cung cấp plaintext trong request. Rotation không được giả định là chỉ đổi secret trong KMS rồi mọi verifier cũ tự động hợp lệ với secret mới.

Khi pepper bị nghi lộ, đánh giá phạm vi truy cập và thời gian phơi nhiễm, bảo toàn audit KMS/HSM, ngăn sử dụng trái phép, lập kế hoạch chuyển version và xác định cohort cần reset. Nếu không thể xác minh credential cũ sau khi thu hồi key, có thể phải buộc reset mật khẩu. Mọi thao tác cần phối hợp với Security, Key admin, Application owner và Incident commander.

## 7. Bảo vệ môi trường và dữ liệu trong đào tạo

Lab phải dùng tài khoản giả lập, mật khẩu tổng hợp và secret riêng của môi trường lab. Không sao chép production database, verifier dump, pepper, reset token hoặc dữ liệu người dùng thật vào môi trường đào tạo.

Các quy tắc bắt buộc:

- Không yêu cầu người học gửi mật khẩu thật trong bài tập, chat, ticket hoặc ảnh chụp màn hình.
- Không dùng verifier production làm fixture. Tạo verifier giả bằng mật khẩu tổng hợp và profile không gắn với người dùng thật.
- Không đưa pepper production vào notebook, shell history, file cấu hình hoặc biến môi trường của máy học viên.
- Không ghi request body của login, register, password change hoặc reset vào log lab.
- Giới hạn quyền đọc fixture, artifact và log; xóa dữ liệu lab theo lịch đã định.
- Không thử tải lớn hoặc tấn công credential trên production khi chưa có phê duyệt và cửa sổ kiểm thử.
- Không gửi token reset hoặc OTP qua kênh hỗ trợ; dùng fixture và mã giả lập.

Nếu cần thực hành điều tra verifier dump, tạo bộ dữ liệu tổng hợp có thuật toán, salt và tham số giả lập. Bài tập tập trung vào nhận diện loại verifier, đánh giá phạm vi và xây dựng kế hoạch ứng phó, không yêu cầu crack mật khẩu người dùng.

## 8. Giám sát và chỉ số vận hành

Đội vận hành cần biết dashboard nào phản ánh sức khỏe xác minh mật khẩu và ai chịu trách nhiệm xử lý cảnh báo. Một bộ metric tham khảo:

| Metric | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `password_verify_duration_seconds` | Thời gian KDF verify | Theo dõi phân vị và thay đổi theo profile |
| `login_request_duration_seconds` | Thời gian toàn bộ luồng đăng nhập | Đối chiếu với KDF duration để tách nguyên nhân |
| `password_verify_total` | Số lần verify theo outcome | Phân biệt success, mismatch, malformed verifier và error |
| `password_rehash_total` | Kết quả rehash | Theo dõi attempt, commit, conflict và failure |
| `password_rehash_backlog` | Số verifier thuộc cohort cần nâng cấp | Ước lượng tiến độ migration theo baseline rõ ràng |
| `password_verify_queue_depth` | Số công việc đang chờ | Phát hiện bão hòa worker hoặc admission control |
| `password_verify_memory_bytes` | Bộ nhớ sử dụng hoặc ước lượng theo profile | Theo dõi memory pressure khi dùng KDF memory-hard |
| `pepper_key_operation_total` | Hoạt động truy cập key theo kết quả và version | Phát hiện lỗi KMS/HSM hoặc truy cập bất thường |

Tên metric là ví dụ; cần điều chỉnh theo hệ thống telemetry hiện có. Không tạo nhãn theo từng tài khoản hoặc từng request. Dashboard cần hiển thị thời gian, môi trường, phiên bản triển khai, profile KDF, traffic volume và ngưỡng SLO.

Khi có cảnh báo, người trực cần xác định đó là thay đổi tải, lỗi thư viện, thay đổi profile, sự cố database, KMS/HSM hay hành vi tấn công. Không kết luận credential stuffing chỉ từ số lần đăng nhập thất bại; cần đối chiếu nguồn, phân bố tài khoản, mẫu thời gian và các tín hiệu bảo mật khác theo quyền truy cập.

## 9. Các tình huống sự cố cần diễn tập

### 9.1. Login flood làm cạn tài nguyên KDF

**Dấu hiệu:** queue tăng, p95/p99 login latency tăng, CPU hoặc RAM tiến gần giới hạn, tỷ lệ timeout tăng.

**Hành động:** xác định vùng và cohort bị ảnh hưởng; bật hoặc điều chỉnh rate limit/admission control theo runbook; kiểm tra nguồn lưu lượng; tăng năng lực nếu có thể; xác nhận KDF worker không vượt giới hạn RAM; giữ nguyên profile bảo mật trừ khi có quyết định được phê duyệt. Theo dõi tác động đến người dùng hợp lệ và cập nhật incident commander.

### 9.2. Phát hiện verifier database bị truy cập trái phép

**Dấu hiệu:** cảnh báo truy cập dữ liệu bất thường, dump ngoài quy trình, credential export không được phê duyệt hoặc dấu hiệu exfiltration.

**Hành động:** kích hoạt incident process; bảo toàn log và bằng chứng; xác định bảng, bản sao lưu và khoảng thời gian bị ảnh hưởng; đánh giá thuật toán, tham số, salt và tình trạng pepper; thu hồi quyền truy cập bị lạm dụng; đánh giá nguy cơ dò đoán ngoại tuyến và xác định biện pháp reset theo mức rủi ro. Không gửi verifier hoặc mật khẩu cho nhóm điều tra qua ticket không bảo vệ.

### 9.3. Pepper hoặc KMS/HSM bị sự cố

**Dấu hiệu:** verify lỗi hàng loạt với credential dùng pepper, KMS latency tăng, key access denied hoặc audit ghi nhận hành vi bất thường.

**Hành động:** phân biệt sự cố khả dụng với nghi ngờ lộ khóa; kiểm tra version và quyền truy cập; dùng quy trình khôi phục được phê duyệt; tránh xóa key cũ trước khi đánh giá ảnh hưởng đến verifier hiện có; nếu có dấu hiệu compromise, phối hợp security để rotation và reset theo kế hoạch.

### 9.4. Profile mới gây tăng latency hoặc lỗi verify

**Dấu hiệu:** canary có latency hoặc error tăng, worker memory tăng, một số phiên bản ứng dụng không đọc được verifier mới.

**Hành động:** dừng mở rộng rollout; xác định phiên bản và cohort bị ảnh hưởng; kiểm tra parser, thư viện và giới hạn tài nguyên; rollback cấu hình hoặc binary theo kế hoạch; xác minh verifier đã ghi có thể tiếp tục verify; ghi nhận số credential cần xử lý lại. Không xóa hoặc viết lại hàng loạt verifier trong lúc chưa xác định nguyên nhân.

## 10. Quy trình change management và bàn giao ca

Mỗi thay đổi liên quan password hashing cần có hồ sơ đủ để người khác tái dựng quyết định. Hồ sơ tối thiểu gồm:

- Mục đích thay đổi và rủi ro đang xử lý.
- Dịch vụ, môi trường, cohort và phiên bản bị tác động.
- Profile hiện tại và profile đích, gồm algorithm, version và tham số.
- Kết quả benchmark, capacity estimate và tác động SLO.
- Kế hoạch canary, tiêu chí tiếp tục/dừng, rollback và người phê duyệt.
- Ảnh hưởng đến verifier legacy, rehash, pepper và tương thích thư viện.
- Kế hoạch giám sát sau triển khai và thời gian giữ người trực.
- Kết quả triển khai, lỗi phát sinh, quyết định cuối cùng và liên kết evidence.

Khi bàn giao ca, người trực cần nêu rõ alert đang mở, rollout đang diễn ra, cohort legacy còn lại, tình trạng queue, KMS/HSM, key version hiện hành, thay đổi vừa thực hiện và người đang sở hữu hành động tiếp theo. Không đưa bí mật vào ghi chú bàn giao.

## 11. Bài thực hành trong môi trường lab

### Lab A — Đọc verifier và xác định profile

**Đầu vào:** bộ verifier tổng hợp, gồm nhiều thuật toán và tham số giả lập.

**Nhiệm vụ:** phân loại thuật toán, tìm version và tham số, nhận diện salt và output, xác định bản ghi có định dạng không hợp lệ hoặc vượt giới hạn parser. Người học phải giải thích vì sao không thể so sánh trực tiếp cost giữa các thuật toán.

**Đạt yêu cầu khi:** không nhầm verifier với ciphertext; không yêu cầu plaintext; xác định được trường hợp cần từ chối an toàn và chuyển xử lý.

### Lab B — Đọc dashboard khi KDF quá tải

**Đầu vào:** dashboard giả lập có login latency, KDF duration, CPU, RAM, queue depth, rate limit và traffic.

**Nhiệm vụ:** xác định điểm nghẽn, phân biệt KDF compute với queue wait và các phụ thuộc khác; đề xuất containment và ngưỡng tiếp tục rollout.

**Đạt yêu cầu khi:** đưa ra quyết định dựa trên nhiều chỉ số, giữ nguyên profile nếu chưa có phê duyệt và nêu được tác động tới người dùng hợp lệ.

### Lab C — Kế hoạch rehash-on-login

**Đầu vào:** cohort verifier giả lập với nhiều version và profile cũ.

**Nhiệm vụ:** thiết kế state và metric cho attempt, verify success, rehash, commit, conflict và failure; xử lý trường hợp user đổi mật khẩu đồng thời với rehash.

**Đạt yêu cầu khi:** chỉ rehash sau verify thành công; dùng cập nhật có điều kiện; không đưa plaintext vào job nền; xác định cohort không hoạt động cần chính sách riêng.

### Lab D — Pepper version rotation

**Đầu vào:** KMS/HSM lab với hai key version và verifier fixture có metadata version.

**Nhiệm vụ:** mô tả rollout, overlap, cập nhật credential khi người dùng đăng nhập, điều kiện thu hồi key cũ và phương án khi key không khả dụng.

**Đạt yêu cầu khi:** không giả định đổi key làm verifier cũ tự chuyển đổi; bảo vệ quyền truy cập; có phương án reset khi không thể tiếp tục verify.

### Lab E — Điều tra credential incident

**Đầu vào:** timeline giả lập về verifier export, login anomaly, key access và deployment.

**Nhiệm vụ:** phân loại mức độ, lập timeline, xác định dữ liệu và tài khoản bị ảnh hưởng, đưa ra containment, recovery và thông báo nội bộ.

**Đạt yêu cầu khi:** giữ bằng chứng, giới hạn truy cập dữ liệu, không crack mật khẩu người dùng, nêu rõ giả định và chuyển cấp đúng vai trò.

## 12. Đánh giá và xác nhận năng lực

Đánh giá nên kết hợp kiến thức, thao tác có giám sát và tình huống ứng cứu. Một bài trắc nghiệm đơn lẻ không chứng minh người học có thể xử lý sự cố production.

| Thành phần đánh giá | Nội dung | Tiêu chí đạt |
|---|---|---|
| Kiến thức nền | KDF, salt, pepper, verifier, offline guessing | Giải thích đúng và không nhầm hash với encryption |
| Đọc cấu hình | Thuật toán, tham số, version và format | Nhận diện profile hợp lệ theo danh mục nội bộ |
| Phân tích vận hành | Latency, CPU/RAM, queue và SLO | Tìm được nguyên nhân có bằng chứng |
| Change exercise | Canary, migration, rollback | Thực hiện đúng trình tự và tiêu chí dừng |
| Secrets exercise | Key version, access review và rotation | Bảo vệ key và ghi lại audit trail |
| Incident tabletop | Verifier dump, pepper compromise, login flood | Điều phối đúng vai trò và bảo toàn bằng chứng |
| Privacy review | Log, metric, ticket và lab fixture | Không để lộ credential hoặc dữ liệu cá nhân không cần thiết |

Tổ chức cần quy định ngưỡng điểm, số lần thực hành, người đánh giá và thời hạn hiệu lực năng lực. Người chưa đạt phần thao tác production chỉ được tiếp tục học trong môi trường lab hoặc làm việc dưới giám sát phù hợp. Khi thay đổi thư viện, thuật toán, quy trình pepper hoặc kiến trúc đăng nhập, cần đánh giá lại nội dung đào tạo liên quan.

## 13. Duy trì kiến thức và cải tiến chương trình

Đào tạo password hashing là hoạt động liên tục vì cấu hình, phần cứng, thư viện, threat landscape và yêu cầu vận hành có thể thay đổi. Chủ sở hữu chương trình nên:

- Rà soát tài liệu khi thay đổi profile KDF, thư viện, runtime, KMS/HSM hoặc login architecture.
- Cập nhật runbook sau incident, diễn tập hoặc thay đổi SLO.
- Tổ chức diễn tập định kỳ với các tình huống quá tải KDF, verifier exposure, pepper rotation và rehash conflict.
- Đưa bài học từ post-incident review vào lab và checklist.
- Kiểm tra quyền production và danh sách on-call theo chu kỳ của tổ chức.
- Theo dõi các chỉ số đào tạo như tỷ lệ hoàn thành, kết quả lab, lỗi thao tác trong diễn tập và thời gian xử lý tình huống.
- Gỡ bỏ tài liệu, profile và hướng dẫn đã lỗi thời khỏi nơi người vận hành thường tra cứu.

Không đánh giá chất lượng đào tạo chỉ bằng số giờ học. Bằng chứng quan trọng hơn là người vận hành có thể đọc tín hiệu, làm theo quy trình, nhận ra giới hạn quyền và phối hợp xử lý tình huống mà không làm lộ bí mật hoặc tạo thay đổi ngoài kiểm soát.

## 14. Checklist sẵn sàng vận hành

- [ ] Mỗi dịch vụ có owner kỹ thuật, owner chính sách và danh sách on-call rõ ràng.
- [ ] Vai trò và quyền production được tách biệt, có quy trình phê duyệt thay đổi.
- [ ] Nhân viên hiểu KDF, salt, pepper, verifier và khác biệt giữa Argon2id, bcrypt, scrypt, PBKDF2.
- [ ] Profile KDF được quản lý tập trung, có version, benchmark và giới hạn parser/tài nguyên.
- [ ] Dashboard phân biệt login latency, KDF duration, queue wait, CPU và memory pressure.
- [ ] Runbook cho health check, profile rollout, rehash, pepper rotation và incident đã được diễn tập.
- [ ] Rehash không cần lưu hoặc chuyển plaintext password sang job nền.
- [ ] Cập nhật verifier có bảo vệ trước ghi đè do reset hoặc thay đổi mật khẩu đồng thời.
- [ ] Pepper được quản lý trong KMS/HSM hoặc secrets system phù hợp; quyền truy cập có audit.
- [ ] Lab chỉ dùng dữ liệu và secret giả lập; không đưa production credential vào môi trường đào tạo.
- [ ] Log, metric, trace, ticket và artifact không chứa password, salt, verifier hoặc pepper ngoài phạm vi được phép.
- [ ] Có tiêu chí đánh giá năng lực, người phê duyệt và kế hoạch cập nhật đào tạo.
- [ ] Có hồ sơ change, rollback, bàn giao ca và evidence cho các thao tác quan trọng.

Đội vận hành sẵn sàng khi từng vai trò hiểu trách nhiệm của mình, thực hiện được runbook trong môi trường an toàn và biết cách chuyển cấp khi vượt quá quyền hoặc năng lực được giao. Điều đó giúp hệ thống duy trì xác minh mật khẩu an toàn trong cả vận hành thường ngày, migration và sự cố.
