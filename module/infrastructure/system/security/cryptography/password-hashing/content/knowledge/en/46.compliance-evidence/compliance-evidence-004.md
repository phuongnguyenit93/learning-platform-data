# Evidence tham số KDF

Một hồ sơ tuân thủ về password hashing cần chứng minh được hệ thống đang dùng thuật toán và tham số nào để tạo, lưu và xác minh mật khẩu. Chỉ có tài liệu chính sách hoặc một ảnh chụp cấu hình chưa đủ: cấu hình có thể khác với phiên bản đang chạy, còn dữ liệu tài khoản có thể chứa nhiều thế hệ hash được tạo bởi các profile khác nhau.

Evidence tham số KDF là tập bằng chứng có thể kiểm tra lại, liên kết được yêu cầu bảo mật đã phê duyệt với mã nguồn, cấu hình triển khai, bản ghi hash thực tế, kết quả kiểm thử và hoạt động vận hành. Hồ sơ cần cho người đánh giá biết thuật toán nào được phép, tham số nào đang có hiệu lực, bao nhiêu tài khoản còn dùng profile cũ và cách tổ chức chứng minh quá trình chuyển đổi diễn ra đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định các tham số cần ghi nhận cho Argon2id, bcrypt, scrypt và PBKDF2.
- Phân biệt profile được phê duyệt, cấu hình triển khai và tham số thực tế được lưu trong từng password hash.
- Thu thập bằng chứng từ chính sách, mã nguồn, thư viện, cấu hình, dữ liệu và telemetry.
- Đối chiếu các profile đang tồn tại với yêu cầu bảo mật của tổ chức.
- Chứng minh quá trình tạo hash, xác minh, rehash và migration hoạt động đúng.
- Chuẩn bị bộ hồ sơ có nguồn gốc, thời điểm, phạm vi, tính toàn vẹn và quyền truy cập phù hợp.

## Evidence cần trả lời những câu hỏi nào?

Khi đánh giá password hashing, người kiểm tra thường cần trả lời một số câu hỏi cơ bản:

1. Tổ chức đã phê duyệt những thuật toán KDF nào và dựa trên tiêu chí nào?
2. Mỗi thuật toán có profile tham số được xác định, phiên bản và chủ sở hữu hay không?
3. Dịch vụ production đang chạy đúng phiên bản code, thư viện và cấu hình đã phê duyệt không?
4. Password hash đang lưu trong cơ sở dữ liệu thực tế sử dụng thuật toán và tham số nào?
5. Có bao nhiêu tài khoản dùng profile hiện hành, profile cũ, thuật toán không còn được phép hoặc bản ghi không đọc được?
6. Luồng đăng nhập xác minh theo tham số của bản ghi, đồng thời áp dụng giới hạn để tránh một bản ghi bất thường làm cạn tài nguyên không?
7. Khi có profile mới, ứng dụng có nâng cấp hash sau đăng nhập thành công hoặc reset mật khẩu không?
8. Ai đã phê duyệt thay đổi, thay đổi được triển khai lúc nào và kết quả sau triển khai được kiểm chứng ra sao?

Một hồ sơ tốt liên kết các câu trả lời này với bằng chứng cụ thể. Ví dụ, chính sách nói rằng profile hiện hành là Argon2id với một bộ tham số đã phê duyệt; bằng chứng triển khai xác nhận service đang chạy phiên bản code và cấu hình đó; thống kê dữ liệu cho thấy tỷ lệ bản ghi theo profile; kiểm thử chứng minh ứng dụng tạo và xác minh hash đúng; báo cáo migration cho thấy các tài khoản cũ đang được xử lý.

## Phân biệt profile chính sách với tham số thực tế

Có ba lớp cần kiểm tra riêng.

| Lớp | Nội dung | Câu hỏi cần trả lời |
|---|---|---|
| Chính sách/profile chuẩn | Thuật toán, phiên bản, tham số mục tiêu, giới hạn và ngày hiệu lực | Tổ chức yêu cầu điều gì? |
| Cấu hình triển khai | Giá trị cấu hình, feature flag, biến môi trường không nhạy cảm, phiên bản ứng dụng và thư viện | Production được cấu hình như thế nào? |
| Bản ghi password hash | Thuật toán và tham số đã được ghi vào verifier của từng tài khoản | Hệ thống thực sự đang lưu gì? |

Ba lớp có thể khác nhau trong giai đoạn migration. Ví dụ, profile mới đã được phê duyệt và triển khai cho hash mới, nhưng một số tài khoản chưa đăng nhập vẫn giữ bcrypt hoặc PBKDF2 cũ. Đây có thể là trạng thái chuyển đổi có kiểm soát nếu có lý do, giới hạn, biện pháp bảo vệ và thời hạn xử lý. Nếu không có inventory và kế hoạch, cùng trạng thái đó có thể là dấu hiệu hệ thống đang duy trì cấu hình lỗi thời ngoài ý muốn.

Không dùng một giá trị cấu hình duy nhất để kết luận mọi tài khoản đều có cùng tham số. Nhiều thư viện lưu thuật toán và tham số ngay trong chuỗi hash; khi xác minh, ứng dụng đọc các giá trị đó để chạy KDF tương ứng. Vì vậy, evidence cần kết hợp dữ liệu cấu hình với thống kê verifier đã lưu.

## Những tham số cần ghi nhận theo thuật toán

Một profile KDF cần có đủ thông tin để tái tạo hành vi xác minh và đánh giá chi phí. Ngoài work factor, hãy ghi nhận phiên bản thuật toán, salt, độ dài đầu ra, định dạng lưu trữ, thư viện và giới hạn parser.

### Argon2id

Argon2id là lựa chọn thường được cân nhắc cho password hashing mới vì kết hợp khả năng chống tấn công dựa trên GPU với cơ chế sử dụng bộ nhớ. Các tham số quan trọng gồm:

| Tham số | Ý nghĩa | Evidence cần có |
|---|---|---|
| Algorithm | Biến thể Argon2, thường là Argon2id | Xác nhận đúng biến thể được phê duyệt |
| Version | Phiên bản thuật toán, thường biểu diễn trong chuỗi PHC | Phiên bản được tạo và các phiên bản được phép xác minh |
| m | Bộ nhớ sử dụng, thường biểu diễn theo KiB trong PHC | Giá trị profile, giới hạn bộ nhớ và kết quả benchmark |
| t | Số vòng hoặc time cost | Giá trị profile và tác động đến latency |
| p | Mức song song hoặc số lane | Giá trị profile, số luồng và tác động tài nguyên |
| Salt | Giá trị ngẫu nhiên riêng cho bản ghi | Độ dài và nguồn sinh salt |
| Output length | Độ dài đầu ra KDF | Giá trị được triển khai và lưu |
| Encoding | Cách biểu diễn verifier, thường là PHC string | Parser, serializer và khả năng tương thích |

Ví dụ chuỗi PHC minh họa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

Trong ví dụ, thuật toán là Argon2id, phiên bản là 19, bộ nhớ là 65536 KiB, time cost là 3 và parallelism là 1. Đây chỉ là ví dụ định dạng, không phải cấu hình bắt buộc cho mọi hệ thống. Profile thực tế phải được benchmark trên phần cứng và giới hạn tài nguyên production, sau đó được phê duyệt theo chính sách hiện hành.

Evidence nên cho thấy ứng dụng không chỉ tạo đúng các tham số này mà còn đọc và xác minh đúng các bản ghi đã lưu. Cần có kiểm tra parser đối với chuỗi thiếu trường, tham số ngoài giới hạn, phiên bản không hỗ trợ và dữ liệu bị hỏng.

### bcrypt

bcrypt mã hóa thông tin thuật toán, cost, salt và checksum trong chuỗi verifier. Các yếu tố cần ghi nhận gồm:

- Biến thể/phiên bản định dạng, ví dụ tiền tố 2a, 2b hoặc biến thể được thư viện hỗ trợ.
- Cost factor, biểu diễn bằng số mũ trong chuỗi bcrypt.
- Salt được tạo ngẫu nhiên cho từng hash.
- Độ dài đầu ra và encoding của chuỗi lưu.
- Quy tắc xử lý mật khẩu dài; nhiều triển khai bcrypt có giới hạn đầu vào 72 byte.

Ví dụ cấu trúc chuỗi bcrypt:

~~~text
$2b$12$<22-character-salt><checksum>
~~~

Trong ví dụ, 2b là định danh biến thể và 12 là cost factor. Không suy luận cost bằng cách nhìn độ dài chuỗi hoặc chỉ đọc cấu hình mặc định trong thư viện. Hãy parse verifier bằng thư viện hoặc công cụ được kiểm soát và tổng hợp số lượng bản ghi theo cost.

Khi audit hệ thống bcrypt, cần kiểm tra encoding đầu vào, cách xử lý Unicode và giới hạn 72 byte của thư viện. Hai chuỗi Unicode có số ký tự tương tự có thể có độ dài byte khác nhau. Nếu ứng dụng có tiền xử lý mật khẩu, cần bằng chứng rằng hành vi đó nhất quán giữa đăng ký, đăng nhập và reset.

### scrypt

scrypt là KDF sử dụng bộ nhớ với ba tham số chính:

| Tham số | Ý nghĩa | Evidence cần có |
|---|---|---|
| N | Cost của thuật toán ROMix, thường là lũy thừa của hai | Giá trị N hoặc log2(N), cùng kiểm tra giới hạn |
| r | Block size parameter | Giá trị và ảnh hưởng đến bộ nhớ |
| p | Parallelization parameter | Giá trị và ảnh hưởng đến tài nguyên |
| Salt | Salt riêng của bản ghi | Độ dài, nguồn sinh và cách lưu |
| dkLen | Độ dài đầu ra | Giá trị được yêu cầu bởi ứng dụng |
| maxmem | Giới hạn bộ nhớ của một số API/thư viện | Giới hạn triển khai và hành vi khi vượt ngưỡng |

Chi phí bộ nhớ của scrypt phụ thuộc chủ yếu vào N và r; không được đánh giá chỉ dựa vào p hoặc tổng số vòng. Evidence cần ghi nhận đầy đủ bộ tham số, giới hạn bộ nhớ của thư viện và kết quả thử tải với concurrency thực tế.

Một số định dạng lưu trữ dùng PHC string, một số thư viện dùng định dạng riêng. Không giả định mọi chuỗi scrypt đều có cùng cấu trúc. Hồ sơ phải nêu chính xác serializer/parser và phiên bản thư viện được sử dụng.

### PBKDF2

PBKDF2 thường được cấu hình với hàm giả ngẫu nhiên (PRF), số vòng lặp, salt và độ dài đầu ra:

- PRF, ví dụ HMAC-SHA-256 hoặc HMAC-SHA-512.
- Iteration count.
- Salt length và cách sinh salt.
- Derived key length (dkLen).
- Encoding và metadata để nhận biết thuật toán, phiên bản profile.
- Thư viện, phiên bản runtime và cách xử lý đầu vào.

Ví dụ metadata minh họa:

~~~json
{
  "algorithm": "PBKDF2",
  "prf": "HMAC-SHA-256",
  "iterations": 600000,
  "salt_length_bytes": 16,
  "dk_length_bytes": 32,
  "profile_id": "pbkdf2-sha256-v2"
}
~~~

Các con số trong ví dụ chỉ minh họa cách ghi nhận metadata. Chúng không thay thế profile được phê duyệt và benchmark. PBKDF2 không có một chuỗi lưu trữ phổ quát được mọi thư viện dùng giống nhau; do đó, cần lưu định danh thuật toán và tham số rõ ràng, tránh dựa vào một giá trị mặc định không được ghi nhận.

### Thông tin chung cho mọi KDF

Ngoài tham số riêng của thuật toán, evidence nên ghi nhận:

- Profile ID và phiên bản policy.
- Thời điểm tạo hash và thời điểm thay đổi profile nếu có.
- Phiên bản ứng dụng và thư viện KDF.
- Cách sinh salt và nguồn ngẫu nhiên.
- Quy tắc chuẩn hóa/encoding đầu vào mật khẩu.
- Độ dài đầu ra, định dạng lưu và parser.
- Pepper ID nếu kiến trúc có pepper; chỉ ghi mã định danh, không ghi giá trị secret.
- Giới hạn tham số tối thiểu/tối đa mà ứng dụng chấp nhận khi xác minh.
- Trạng thái profile: current, legacy, deprecated hoặc blocked.

## Nguồn evidence và giá trị chứng minh

Không phải mọi tài liệu đều chứng minh cùng một điều. Hãy ghi rõ nguồn và giới hạn của từng bằng chứng.

| Nguồn | Bằng chứng có thể cung cấp | Giới hạn cần lưu ý |
|---|---|---|
| Chính sách password hashing | Thuật toán và profile được phê duyệt, owner, ngày hiệu lực | Không chứng minh production đã áp dụng |
| Mã nguồn và pull request | Cách tạo, xác minh, parse, kiểm tra tham số và rehash | Branch chưa triển khai không chứng minh code đang chạy |
| Dependency lockfile/SBOM | Phiên bản thư viện KDF và dependency liên quan | Không chứng minh cấu hình runtime hoặc hành vi thực tế |
| Deployment manifest/config snapshot | Phiên bản image, biến cấu hình không nhạy cảm, feature flag và rollout | Có thể chưa phản ánh giá trị đang chạy nếu cấu hình được thay đổi ngoài pipeline |
| Runtime metadata | Version ứng dụng, profile ID, phiên bản thư viện và trạng thái instance | Cần xác định nguồn telemetry đáng tin cậy và phạm vi instance |
| Thống kê password hash | Phân bố thuật toán và tham số thực tế trong verifier | Dữ liệu nhạy cảm; cần trích xuất và tổng hợp có kiểm soát |
| Unit/integration test | Tạo hash, xác minh, parser, giới hạn tham số, rehash và tương thích | Test pass không chứng minh toàn bộ tài khoản production đã chuyển đổi |
| Benchmark/load test | Cơ sở chọn work factor và giới hạn concurrency | Kết quả chỉ áp dụng cho môi trường và phương pháp đã mô tả |
| Log/metrics | Hoạt động verify, lỗi, profile và tiến độ migration | Không được chứa mật khẩu, pepper, token hoặc nhãn có cardinality không giới hạn |
| Change record/approval | Ai phê duyệt, khi nào, lý do và kết quả rollout | Cần liên kết với commit, artifact và deployment thực tế |

Một hồ sơ có thể dùng nhiều nguồn để chứng minh cùng một yêu cầu. Ví dụ, policy xác định profile mục tiêu; code cho thấy hàm tạo hash nhận profile đó; runtime cho thấy phiên bản code đang hoạt động; thống kê verifier cho thấy bản ghi mới được tạo đúng profile; benchmark giải thích tại sao tham số đó đáp ứng cả an toàn và năng lực xử lý.

## Thu thập evidence từ hệ thống đang chạy

### 1. Xác định phạm vi kiểm tra

Ghi rõ hệ thống, môi trường, region, cụm dịch vụ, database, loại tài khoản và khoảng thời gian. Phân biệt production với staging, test và dữ liệu demo. Xác định các hệ thống xác thực phụ như admin portal, mobile backend, service account hoặc ứng dụng cũ.

Một kết quả thống kê từ một shard không thể đại diện cho toàn bộ database nếu dữ liệu phân tán. Cần ghi rõ shard/partition đã kiểm tra, số bản ghi được quét, thời điểm snapshot và các nguồn dữ liệu không thể truy cập.

### 2. Kiểm tra phiên bản triển khai

Thu thập deployment ID, image digest, commit SHA, phiên bản thư viện KDF và thời điểm triển khai. Nếu cấu hình được lấy từ secret manager hoặc feature flag service, ghi lại ID/version và metadata có thể chia sẻ an toàn.

Không đính kèm giá trị pepper, password, API key hoặc secret manager payload vào evidence. Nếu cần chứng minh secret đã được cấu hình, dùng secret ID, version ID, quyền truy cập và audit event; không xuất nội dung secret.

### 3. Trích xuất thống kê verifier

Thực hiện truy vấn read-only hoặc chạy công cụ audit trên snapshot được kiểm soát. Công cụ cần parse định dạng hash theo thư viện hoặc parser đã được kiểm thử, sau đó chỉ xuất thống kê tổng hợp.

Một schema thống kê có thể gồm:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| algorithm | argon2id | Phân nhóm thuật toán |
| profile_id | argon2id-prod-v3 | Liên kết với policy |
| algorithm_version | 19 | Xác định phiên bản |
| memory_kib | 65536 | Tham số bộ nhớ |
| time_cost | 3 | Tham số thời gian |
| parallelism | 1 | Mức song song |
| salt_length_bytes | 16 | Kiểm tra salt |
| output_length_bytes | 32 | Kiểm tra đầu ra |
| record_count | 125000 | Số verifier trong nhóm |
| observed_at | timestamp | Thời điểm trích xuất |

Các trường ví dụ phải thay đổi theo thuật toán. Với bcrypt, có thể thay bằng variant và cost; với scrypt, dùng N, r, p và dkLen; với PBKDF2, dùng PRF, iterations, salt length và dkLen.

Không cần xuất username, email, password hash hoặc salt vào bảng báo cáo. Nếu phải điều tra một bản ghi cụ thể, dùng công cụ nội bộ có kiểm soát truy cập và chỉ chia sẻ mã tham chiếu giả danh hóa.

### 4. Phân loại kết quả

Sau khi parse, phân nhóm bản ghi thành:

- Profile hiện hành và được phê duyệt.
- Profile cũ còn được phép xác minh trong thời gian migration.
- Thuật toán hoặc tham số đã bị deprecated.
- Tham số vượt giới hạn policy hoặc parser không nhận diện.
- Bản ghi thiếu metadata hoặc không hợp lệ.
- Bản ghi không thể đọc do format/version không được hỗ trợ.

Không tự động sửa hoặc loại bỏ bản ghi không hợp lệ trong bước thu thập evidence. Giữ nguyên nguồn dữ liệu theo quy trình bảo toàn, ghi nhận số lượng và điều tra bằng công cụ được kiểm soát. Một bản ghi lạ có thể là dữ liệu lỗi, ứng dụng cũ hoặc dấu hiệu can thiệp vào database.

### 5. Đối chiếu với policy

So sánh số lượng theo từng profile với danh sách profile được phê duyệt. Đặt câu hỏi:

- Có hash mới nào được tạo bằng profile ngoài danh sách không?
- Có bản ghi mới dùng cost thấp hơn mức tối thiểu không?
- Có bản ghi dùng tham số vượt quá giới hạn tài nguyên không?
- Tỷ lệ bản ghi legacy có giảm theo kế hoạch không?
- Có tài khoản nào chưa thể xác minh vì thư viện hoặc parser không còn hỗ trợ không?
- Có khác biệt giữa các region, phiên bản ứng dụng hoặc shard không?

Một kết quả thống kê chỉ có ý nghĩa khi có mẫu số rõ ràng. Ví dụ, báo cáo 98% profile hiện hành cần nêu rõ 2% còn lại là bao nhiêu bản ghi, thuộc cohort nào và đang được xử lý ra sao.

## Đảm bảo parser và verifier an toàn

Password hash được lưu trong database thường được ứng dụng đọc lại khi đăng nhập. Nếu parser tin tưởng tuyệt đối mọi tham số trong bản ghi, dữ liệu bị sửa hoặc hỏng có thể yêu cầu lượng CPU/bộ nhớ rất lớn và tạo từ chối dịch vụ.

Evidence cần cho thấy:

- Chỉ các thuật toán và phiên bản nằm trong allowlist mới được chấp nhận.
- Các tham số được parse có kiểu dữ liệu, đơn vị và giới hạn hợp lệ.
- Có giới hạn trên về memory cost, time cost, parallelism, iterations, N/r/p và output length.
- Bản ghi sai định dạng, thiếu trường hoặc dùng thuật toán không hỗ trợ được xử lý theo cách an toàn.
- Lỗi parse không khiến hệ thống bỏ qua xác minh hoặc chấp nhận đăng nhập.
- Hệ thống ghi nhận loại lỗi bằng mã ổn định mà không ghi toàn bộ hash hoặc secret.
- Các profile legacy chỉ được xác minh trong phạm vi và thời hạn được phê duyệt.

Không dùng giới hạn trên để âm thầm hạ tham số của một hash. Nếu một bản ghi có tham số vượt giới hạn, ứng dụng cần từ chối hoặc đưa vào luồng xử lý phù hợp, ghi nhận sự kiện và yêu cầu reset/khôi phục theo chính sách. Việc thay đổi tham số xác minh mà không có mật khẩu gốc sẽ làm thay đổi kết quả và có thể tạo lỗi xác thực.

Cần phân biệt giới hạn của parser với profile tạo hash mới. Parser có thể cần hỗ trợ một số profile legacy trong giai đoạn chuyển đổi, nhưng không có nghĩa ứng dụng tiếp tục tạo hash mới theo các profile đó.

## Evidence cho vòng đời hash

Một hệ thống password hashing cần chứng minh cả bốn hoạt động: tạo hash, xác minh, nâng cấp và xử lý lỗi.

### Tạo hash mới

Bằng chứng nên xác nhận:

- Đăng ký, đổi mật khẩu và reset mật khẩu đều gọi cùng profile tạo hash đã phê duyệt.
- Salt mới được tạo bằng nguồn ngẫu nhiên phù hợp cho mỗi verifier.
- Thuật toán và tham số được ghi trong định dạng có thể nhận diện hoặc metadata tương đương.
- Pepper, nếu có, được lấy từ nơi quản lý secret và không lưu chung với hash.
- Mã nguồn không có nhánh fallback tạo hash bằng thuật toán yếu khi cấu hình thiếu.

### Xác minh hash

Kiểm tra ứng dụng chọn đúng verifier theo định dạng bản ghi, xử lý đầu vào nhất quán và so sánh kết quả an toàn. Một bản ghi cũ được phép xác minh trong giai đoạn migration cần được nhận diện bằng profile ID hoặc metadata đã kiểm tra.

Test cần có cả mật khẩu đúng, sai, rỗng, Unicode, độ dài biên và các trường hợp định dạng không hợp lệ. Với bcrypt, cần kiểm tra hành vi giới hạn byte của thư viện đang dùng. Không đưa mật khẩu thật vào test fixture hoặc báo cáo.

### Rehash và migration

Khi người dùng xác minh thành công với profile cũ, ứng dụng có thể gọi cơ chế tương tự needs-rehash để quyết định nâng cấp. Evidence nên cho thấy:

- Điều kiện kích hoạt rehash được định nghĩa và kiểm thử.
- Rehash dùng profile hiện hành và salt mới.
- Cập nhật bản ghi có kiểm soát cạnh tranh khi nhiều lần đăng nhập xảy ra đồng thời.
- Nếu rehash lỗi, ứng dụng không coi xác minh thất bại thành thành công hoặc làm mất verifier đang hoạt động.
- Metric ghi nhận số lần rehash thành công/thất bại theo profile, không theo tài khoản.
- Tài khoản không hoạt động có chính sách migration riêng, ví dụ reset bắt buộc khi đến hạn hoặc khi mức độ rủi ro yêu cầu.

Không thể biết mật khẩu của tài khoản không đăng nhập chỉ từ hash hiện có. Vì vậy, migration theo đăng nhập có thể không bao giờ hoàn tất nếu không có thời hạn và quy trình xử lý cohort còn lại.

### Xử lý lỗi và tài khoản không tồn tại

Luồng đăng nhập có thể dùng dummy hash để giảm khác biệt thời gian giữa tài khoản tồn tại và không tồn tại. Nếu có, evidence cần cho thấy dummy hash dùng profile được kiểm soát, được tính vào ngân sách tài nguyên và không trở thành đường bỏ qua rate limit.

Không log password, hash đầy đủ, salt, pepper, session cookie, reset token hoặc access token. Metric nên dùng nhãn có tập giá trị hữu hạn như algorithm, profile_id, operation và result. Không đưa account ID, email hoặc IP riêng lẻ vào label có cardinality không giới hạn.

## Benchmark làm căn cứ cho tham số

Policy nên giải thích tại sao profile được chọn phù hợp với môi trường. Evidence benchmark cần nêu rõ:

- CPU, RAM, kiến trúc, số core và giới hạn container.
- Hệ điều hành, runtime, phiên bản thư viện và compiler/build nếu có liên quan.
- Thuật toán, phiên bản và bộ tham số được đo.
- Thời gian warm-up, số lần lặp, kích thước mẫu và cách tính p50/p95/p99.
- Mức đồng thời, throughput, queue depth và tỷ lệ lỗi.
- CPU utilization, memory peak/RSS và ảnh hưởng đến các dịch vụ cùng máy.
- Ngân sách độ trễ đăng nhập và giới hạn tài nguyên đã dùng làm tiêu chí.
- Kết quả trên workload gần production và phương pháp kiểm soát biến động.

Không so sánh trực tiếp số cost giữa Argon2id, bcrypt, scrypt và PBKDF2 như thể chúng có cùng thang đo. Ví dụ cost 12 của bcrypt không tương đương 12 vòng của PBKDF2 hay một giá trị time cost của Argon2id. Cần benchmark từng thuật toán theo cấu hình thực tế và tiêu chí an toàn được phê duyệt.

Khi môi trường production thay đổi phần cứng, quota CPU, giới hạn RAM hoặc runtime, kết quả benchmark cũ có thể không còn đại diện. Hồ sơ nên ghi ngày benchmark, điều kiện môi trường và sự kiện cần đánh giá lại profile.

## Evidence cho thay đổi và phê duyệt

Mỗi lần thay thuật toán, tham số, thư viện hoặc parser cần một change record liên kết được:

1. Lý do thay đổi và rủi ro cần xử lý.
2. Profile cũ và profile mới, gồm đầy đủ tham số.
3. Benchmark hoặc phân tích năng lực làm căn cứ.
4. Người đề xuất, người review bảo mật và người phê duyệt.
5. Commit SHA, build artifact/image digest và dependency version.
6. Kế hoạch rollout, canary, rollback và migration.
7. Kết quả test trước triển khai.
8. Kết quả quan sát sau triển khai và thời điểm kết thúc rollout.
9. Số lượng bản ghi còn dùng profile cũ và kế hoạch xử lý.
10. Ngoại lệ được chấp thuận, owner và ngày hết hạn.

Nếu một profile legacy được giữ lại, ngoại lệ cần nêu lý do, phạm vi tài khoản, biện pháp giảm thiểu, thời hạn và người chịu trách nhiệm. Tránh ngoại lệ không có ngày kết thúc hoặc không có metric theo dõi.

## Bảo vệ evidence và chuỗi nguồn gốc

Evidence về password hashing có thể chứa dữ liệu nhạy cảm ngay cả khi không có mật khẩu rõ. Hash có thể bị dò đoán ngoại tuyến; danh sách tài khoản và số lượng verifier có thể tiết lộ quy mô hệ thống. Vì vậy, hồ sơ cần được quản lý như dữ liệu bảo mật.

Một artifact evidence nên có metadata:

| Trường | Mô tả |
|---|---|
| Evidence ID | Mã định danh duy nhất |
| Control/requirement | Yêu cầu hoặc kiểm soát được chứng minh |
| Source system | Hệ thống tạo ra bằng chứng |
| Environment/scope | Production, region, service, shard hoặc cohort |
| Collected at | Thời điểm thu thập có múi giờ |
| Collector | Người hoặc service account thực hiện |
| Tool/version | Công cụ và phiên bản dùng để trích xuất |
| Query/script revision | Commit hoặc checksum của công cụ truy xuất |
| Record count | Số bản ghi hoặc số dòng tổng hợp |
| Redaction | Các trường đã được loại bỏ hoặc giả danh hóa |
| Integrity digest | Hash của artifact sau khi đóng gói |
| Storage location | Vị trí lưu có kiểm soát truy cập |
| Retention | Thời hạn lưu trữ và điều kiện hủy |

Tạo checksum cho artifact đã hoàn tất giúp phát hiện thay đổi sau khi thu thập. Hash file evidence không chứng minh dữ liệu nguồn là đúng; cần thêm thông tin nguồn, thời điểm, phương pháp thu thập và quyền truy cập. Nếu hệ thống yêu cầu chữ ký số hoặc kho lưu trữ bất biến, dùng cơ chế được tổ chức phê duyệt.

Không đưa giá trị secret, password, hash production, salt hoặc token vào manifest. Khi cần lưu một mẫu verifier để kiểm thử parser, ưu tiên dữ liệu tổng hợp được tạo riêng. Nếu phải giữ mẫu production cho điều tra, lưu trong khu vực hạn chế, mã hóa, có audit access và thời hạn rõ ràng; báo cáo thông thường chỉ chứa thống kê.

## Ví dụ bộ evidence hoàn chỉnh

Giả sử một dịch vụ có 120.000 tài khoản. Policy đã phê duyệt Argon2id cho hash mới, nhưng dữ liệu vẫn còn một số bản ghi bcrypt và PBKDF2 từ hệ thống cũ.

Một báo cáo tổng hợp có thể trình bày:

| Nhóm verifier | Số bản ghi | Trạng thái | Hành động |
|---|---:|---|---|
| Argon2id profile hiện hành | 108.000 | Current | Tiếp tục giám sát |
| Argon2id profile trước đây | 4.000 | Legacy allowed | Rehash sau đăng nhập |
| bcrypt profile cũ | 5.000 | Deprecated | Migration có thời hạn |
| PBKDF2 profile cũ | 2.500 | Deprecated | Migration có thời hạn |
| Không parse được/không rõ profile | 500 | Investigation | Cách ly xử lý và xác minh nguồn |

Các con số trên chỉ là dữ liệu giả lập để minh họa cấu trúc báo cáo. Một báo cáo thực tế cần xác nhận tổng số bản ghi, số tài khoản bị khóa/đã xóa, tài khoản dịch vụ, bản ghi trùng và phạm vi shard đã quét.

Bộ evidence tương ứng có thể gồm:

- Policy password hashing đã được phê duyệt, có version và ngày hiệu lực.
- Pull request và commit triển khai Argon2id profile hiện hành.
- SBOM hoặc dependency lockfile xác nhận phiên bản thư viện.
- Deployment record cho các instance production.
- Báo cáo tổng hợp verifier theo thuật toán và profile.
- Kết quả test tạo hash, xác minh, parser, rehash và xử lý lỗi.
- Báo cáo benchmark trên phần cứng production tương đương.
- Dashboard/metric về verify, rehash, lỗi và số lượng profile legacy.
- Change record và approval cho ngoại lệ còn tồn tại.
- Manifest ghi nguồn, phạm vi, thời điểm, checksum và nơi lưu evidence.

Báo cáo nên giải thích rõ 500 bản ghi chưa parse được đang được xử lý như thế nào. Không được bỏ chúng khỏi mẫu số rồi tuyên bố 100% các bản ghi còn lại đạt chuẩn mà không ghi nhận phần bị loại trừ.

## Mẫu manifest evidence

Ví dụ sau minh họa cách mô tả một artifact thống kê. Các giá trị là giả lập và không chứa password hash thực.

~~~yaml
evidence:
  id: AUTH-KDF-2026-Q4-001
  requirement: password-hash-parameters
  collected_at: "2026-11-29T10:30:00Z"
  collector: security-audit-job
  source:
    service: authentication-api
    environment: production
    scope:
      regions:
        - ap-southeast-1
      shards_scanned: 4
      records_scanned: 120000
  implementation:
    release: auth-api-2026.11.4
    commit: "7f3a2c1"
    kdf_library: "approved-library"
    library_version: "4.2.1"
  result:
    argon2id_current: 108000
    argon2id_legacy: 4000
    bcrypt_deprecated: 5000
    pbkdf2_deprecated: 2500
    unparsed: 500
  artifacts:
    - name: verifier-profile-summary.csv
      sha256: "synthetic-digest-for-example"
      contains_secrets: false
  approval:
    owner: identity-security
    review_status: approved
~~~

Manifest thực tế cần dùng checksum tính từ artifact thật, release/commit thật, phạm vi đã xác minh và người chịu trách nhiệm thực. Không sao chép các giá trị minh họa thành bằng chứng của production.

## Checklist trước khi bàn giao cho auditor

- [ ] Có policy được phê duyệt nêu thuật toán, profile, tham số và ngày hiệu lực.
- [ ] Có owner và version cho từng profile KDF.
- [ ] Có commit, build artifact và dependency version của implementation đang chạy.
- [ ] Có deployment evidence cho tất cả môi trường thuộc phạm vi.
- [ ] Có thống kê verifier thực tế theo thuật toán và tham số.
- [ ] Có mẫu số, phạm vi shard và thời điểm snapshot rõ ràng.
- [ ] Có phân loại current, legacy, deprecated, unparsed và blocked.
- [ ] Có test tạo hash, xác minh, parser, giới hạn tham số và rehash.
- [ ] Có bằng chứng benchmark và rationale chọn work factor.
- [ ] Có telemetry cho verify, rehash, lỗi và tiến độ migration.
- [ ] Không có password, pepper, token hoặc secret trong artifact thông thường.
- [ ] Hash production và dữ liệu tài khoản được bảo vệ theo chính sách truy cập.
- [ ] Artifact có nguồn, thời điểm, công cụ, checksum và retention.
- [ ] Ngoại lệ có owner, phạm vi, biện pháp giảm thiểu và ngày hết hạn.
- [ ] Báo cáo nêu rõ giới hạn evidence và các phần chưa kiểm chứng.

## Tự kiểm tra

**1. Vì sao policy đã phê duyệt Argon2id chưa đủ để chứng minh production đang dùng Argon2id?**

Policy chỉ chứng minh yêu cầu được đặt ra. Cần thêm bằng chứng code và thư viện đang chạy, cấu hình triển khai, cùng thống kê các verifier thực tế để xác nhận việc áp dụng.

**2. Những tham số nào cần có trong evidence của Argon2id?**

Ít nhất gồm biến thể, version, memory cost, time cost, parallelism, salt length, output length và định dạng lưu. Cần thêm profile ID, phiên bản thư viện và giới hạn parser để hiểu cách ứng dụng xử lý bản ghi.

**3. Có thể đưa toàn bộ password hash production vào báo cáo auditor không?**

Thông thường không cần. Hash có thể bị dùng để dò đoán ngoại tuyến. Nên cung cấp thống kê tổng hợp, mẫu tổng hợp và metadata đã làm sạch; mẫu production chỉ được lưu trong khu vực điều tra hạn chế khi thực sự cần.

**4. Vì sao cần thống kê cả hash legacy?**

Vì profile mới chỉ có thể áp dụng cho hash mới hoặc sau khi ứng dụng có mật khẩu gốc. Nếu không biết số lượng và cohort legacy, tổ chức không thể chứng minh migration đang tiến triển hoặc xác định rủi ro còn tồn tại.

**5. Một chuỗi hash có tham số memory cost rất lớn nên được xử lý như thế nào?**

Parser cần kiểm tra allowlist và giới hạn trên trước khi chạy KDF. Bản ghi vượt giới hạn phải được ghi nhận, điều tra và xử lý theo chính sách; không âm thầm hạ tham số hoặc bỏ qua bước xác minh.

**6. Checksum của file evidence chứng minh được điều gì?**

Checksum giúp phát hiện artifact bị thay đổi sau khi tính digest. Nó không tự chứng minh nguồn dữ liệu, tính đúng đắn của truy vấn hoặc việc thu thập đầy đủ; cần kèm nguồn, phạm vi, thời điểm, công cụ và quyền truy cập.


