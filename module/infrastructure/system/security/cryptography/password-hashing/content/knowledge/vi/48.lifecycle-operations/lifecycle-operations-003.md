# Review thư viện

## Mục tiêu

Sau bài này, bạn có thể đánh giá một thư viện password hashing trước khi đưa vào hệ thống, xác định bằng chứng cần xem xét về bảo mật và khả năng bảo trì, kiểm tra tính tương thích với dữ liệu hash hiện có, và lập kế hoạch nâng cấp thư viện an toàn. Bạn cũng biết cách ghi lại quyết định chấp nhận, chấp nhận có điều kiện hoặc từ chối một thư viện.

Trong module SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING, thư viện là một phần trực tiếp của ranh giới bảo mật. Một thư viện tốt giúp triển khai đúng Argon2id, bcrypt, scrypt hoặc PBKDF2, tạo salt, mã hóa tham số và xác minh mật khẩu nhất quán. Một thư viện lỗi thời, không được duy trì hoặc có API dễ dùng sai có thể làm suy yếu toàn bộ chính sách dù ứng dụng đã chọn thuật toán phù hợp.

## 1. Vì sao phải review thư viện password hashing?

Ứng dụng thường không tự cài đặt thuật toán mật mã. Nó gọi thư viện để tạo hash và xác minh mật khẩu. Thư viện chịu trách nhiệm triển khai thuật toán, tạo hoặc xử lý salt, mã hóa tham số, kiểm tra định dạng, xử lý lỗi và có thể cả việc gọi mã native bên dưới.

Một thư viện cần được xem xét vì các lý do sau:

- Lỗi triển khai có thể khiến thuật toán không hoạt động như đặc tả.
- API cấp thấp có thể khiến ứng dụng dùng salt cố định, tham số yếu hoặc phép so sánh không an toàn.
- Một bản phát hành có lỗ hổng có thể ảnh hưởng tới mọi dịch vụ đang dùng nó.
- Thư viện ngừng duy trì có thể không nhận bản vá khi phát hiện lỗi mới.
- Định dạng hash riêng có thể gây khó khăn khi đổi ngôn ngữ, đổi nền tảng hoặc nâng cấp thư viện.
- Mã native, dependency bắc cầu hoặc gói giả mạo có thể mở rộng bề mặt tấn công.
- Hành vi xử lý đầu vào dài, Unicode và tham số được mã hóa trong hash có thể khác nhau giữa các thư viện.

Review thư viện không chỉ là đọc số phiên bản hoặc xem số lượt tải. Cần kiểm tra nguồn gốc, lịch sử bảo trì, API, cấu hình, tương thích, kết quả kiểm thử và hiệu năng trên hạ tầng thực tế. Kết quả review phải gắn với một phiên bản cụ thể, một môi trường cụ thể và một mục đích sử dụng cụ thể.

## 2. Xác định chính xác thư viện và phạm vi phụ thuộc

Trước khi đánh giá, lập danh sách thành phần thực sự tham gia vào đường đi của mật khẩu. Một ứng dụng có thể gọi wrapper cấp cao, wrapper lại gọi binding native, rồi binding sử dụng thư viện hệ thống. Nếu chỉ ghi tên package trực tiếp trong manifest, bạn có thể bỏ sót thành phần thực thi thuật toán.

Inventory nên ghi:

| Thông tin | Cần ghi nhận |
|---|---|
| Tên package | Tên chính xác trong registry của hệ sinh thái |
| Phiên bản | Phiên bản đang dùng và phiên bản dự kiến review |
| Nhà phát hành | Tổ chức hoặc maintainer chính thức |
| Nguồn package | Registry, repository hoặc kho artifact nội bộ |
| Ngôn ngữ và runtime | Ví dụ Java, Go, Rust, Python, Node.js hoặc .NET |
| Thành phần thực thi | Mã thuần, binding native, thư viện hệ thống hoặc wrapper |
| Dependency bắc cầu | Các package và thư viện được kéo vào |
| Dịch vụ sử dụng | Các ứng dụng, worker, API hoặc job có gọi thư viện |
| Mục đích sử dụng | Tạo hash, xác minh, đọc định dạng cũ hay migration |
| Chủ sở hữu | Nhóm chịu trách nhiệm cập nhật và xử lý cảnh báo |

Đừng giả định hai package có tên gần giống nhau là cùng một dự án. Kiểm tra tên tổ chức, repository chính thức, namespace, chữ ký hoặc provenance nếu có. Cẩn trọng với package ít người dùng, tên gần giống thư viện phổ biến, bản fork không rõ nguồn hoặc wrapper tự thêm định dạng riêng.

Cần phân biệt thư viện trực tiếp và dependency bắc cầu. Ví dụ, package ứng dụng có thể gọi API Argon2id nhưng phụ thuộc một native library cũ; lỗ hổng trong thành phần native vẫn có thể ảnh hưởng tới ứng dụng. Lưu Software Bill of Materials (SBOM) hoặc danh sách dependency tương đương để biết các thành phần nào có mặt trong bản phát hành.

## 3. Tiêu chí chọn thư viện

Thư viện password hashing cần đáp ứng các tiêu chí kỹ thuật và vận hành. Không có một điểm số đơn lẻ thay thế được đánh giá rủi ro.

| Tiêu chí | Câu hỏi review | Dấu hiệu chấp nhận |
|---|---|---|
| Thuật toán | Có hỗ trợ thuật toán password hashing được chính sách cho phép không? | Hỗ trợ đúng biến thể và định dạng cần dùng |
| API | Có API hash/verify cấp cao không? | Ứng dụng không phải tự quản lý các bước mật mã dễ sai |
| Salt | Salt có được sinh tự động bằng nguồn ngẫu nhiên phù hợp không? | Salt mới cho mỗi lần tạo hash |
| Tham số | Có thể đặt và đọc lại tham số một cách rõ ràng không? | Policy có thể được cấu hình và kiểm tra |
| Định dạng | Hash có mang đủ thông tin để xác minh không? | Có thể nhận diện thuật toán, phiên bản, tham số, salt và digest |
| Xác minh | Có API verify được khuyến nghị không? | Không cần tự so sánh digest |
| Giới hạn tài nguyên | Có cách giới hạn tham số và đầu vào không tin cậy không? | Không thể ép dịch vụ cấp phát tài nguyên tùy ý |
| Bảo trì | Có maintainer, phát hành và quy trình xử lý lỗ hổng không? | Có hoạt động bảo trì và kênh thông báo bảo mật |
| Tương thích | Có hỗ trợ định dạng đang lưu và đường nâng cấp không? | Có test vector và quy trình chuyển đổi rõ |
| Nguồn gốc | Có thể xác minh package và artifact không? | Nguồn tải và artifact có thể truy vết |

Argon2id thường là lựa chọn ưu tiên cho hệ thống mới nếu thư viện được duy trì và môi trường hỗ trợ. scrypt cũng là thuật toán memory-hard. bcrypt và PBKDF2 có thể cần thiết để tương thích với hệ thống hiện hữu hoặc yêu cầu cụ thể. Việc chọn thuật toán phải theo chính sách bảo mật và yêu cầu tuân thủ của tổ chức; review thư viện xác nhận rằng triển khai thực tế đáp ứng chính sách đó.

Không chọn thư viện chỉ vì nó hỗ trợ nhiều thuật toán. Một thư viện có API rõ, bảo trì tốt và chỉ hỗ trợ một tập thuật toán nhỏ phù hợp có thể dễ kiểm soát hơn một gói lớn có nhiều chức năng không cần thiết.

## 4. Kiểm tra API và hành vi bảo mật

Ưu tiên API cấp cao có dạng tương đương `hash(password, policy)`, `verify(encoded_hash, password)` và `needs_rehash(encoded_hash, policy)`. Tên hàm thực tế phụ thuộc ngôn ngữ và thư viện. API nên giúp ứng dụng dùng đúng quy trình mà không phải tự nối thuật toán, salt, tham số và digest.

**Sinh salt.** Xác nhận thư viện tự sinh salt ngẫu nhiên mới cho mỗi hash. Không truyền salt cố định hoặc dùng ID tài khoản, timestamp, email hay giá trị cấu hình chung làm salt. Salt không cần giữ bí mật, nhưng phải đủ ngẫu nhiên và riêng cho từng bản ghi theo yêu cầu của thuật toán.

**Mã hóa tham số.** Kiểm tra định dạng kết quả có lưu hoặc cho phép truy xuất thuật toán, phiên bản, tham số, salt và digest. Định dạng tự mô tả giúp ứng dụng xác minh hash sau khi nâng cấp thư viện hoặc chuyển sang ngôn ngữ khác. Nếu thư viện dùng định dạng riêng, phải có tài liệu và test vector rõ ràng.

**Xác minh.** Dùng hàm verify được thư viện khuyến nghị. Không lấy digest ra rồi tự so sánh bằng toán tử chuỗi thông thường. API verify cần xử lý so sánh an toàn và lỗi định dạng. Xem tài liệu hoặc mã nguồn để hiểu cách thư viện xử lý mật khẩu sai, hash bị hỏng và thuật toán không được hỗ trợ.

**Tham số đầu vào.** Một hash được lưu có thể chứa tham số chi phí. Không nên tin bất kỳ tham số nào chỉ vì nó xuất hiện trong chuỗi hash. Kẻ tấn công có thể sửa bản ghi hoặc gửi dữ liệu không tin cậy tới đường xử lý; tham số cực lớn có thể khiến ứng dụng cấp phát nhiều bộ nhớ hoặc CPU. Dùng parser của thư viện, allowlist các định dạng được hỗ trợ và đặt giới hạn tài nguyên hợp lý trước khi chạy phép xác minh.

**Đầu vào mật khẩu.** Kiểm tra cách thư viện xử lý mật khẩu dài, byte encoding và Unicode. Một số triển khai bcrypt có giới hạn độ dài đầu vào theo byte; một số binding có thể cắt ngắn hoặc từ chối theo cách khác nhau. Phải hiểu hành vi chính xác, tránh hai mật khẩu khác nhau bị coi là giống nhau do cắt ngắn âm thầm. Nếu ứng dụng hỗ trợ Unicode, quy tắc chuẩn hóa và mã hóa phải nhất quán ở mọi luồng.

**Pepper.** Nếu ứng dụng dùng pepper, xem thư viện hỗ trợ tích hợp theo cách nào và ứng dụng có phải tự thực hiện bước bổ sung không. Pepper phải được quản lý ngoài database, có quyền truy cập, xoay vòng và kế hoạch khôi phục. Không coi việc thư viện có một tham số tên là secret là bằng chứng rằng pepper được quản lý an toàn.

## 5. Đánh giá chất lượng triển khai mật mã

Ưu tiên thư viện có lịch sử sử dụng đáng tin cậy, được xem xét bởi cộng đồng hoặc chuyên gia phù hợp, có test vector và tài liệu về giới hạn. Nếu có kiểm toán độc lập, đọc phạm vi, phiên bản được kiểm toán, ngày thực hiện và các phát hiện còn mở. Một cuộc kiểm toán cũ không tự động chứng minh phiên bản hiện tại không có lỗi.

Xem xét:

- Test vector chính thức hoặc bộ kiểm thử tham chiếu cho thuật toán.
- Kiểm thử sai định dạng, đầu vào rỗng, mật khẩu dài và tham số biên.
- Kiểm thử tương thích giữa các phiên bản thư viện hoặc các ngôn ngữ.
- Fuzz testing hoặc kiểm thử parser nếu thư viện xử lý định dạng hash từ dữ liệu lưu trữ.
- Xử lý lỗi và thông báo có tránh làm lộ thông tin nội bộ hay không.
- So sánh thời gian xác minh có được thực hiện theo cách phù hợp hay không.
- Mã native và binding có được cập nhật cùng thư viện chính hay không.

Không tự kết luận thư viện an toàn chỉ vì repository có nhiều test. Kiểm tra test đang chạy trên phiên bản nào, test có bao phủ API ứng dụng gọi hay không, có chạy trong CI không và có kết quả gần đây không. Test của thuật toán không thay thế kiểm thử tích hợp trong ứng dụng, nơi có thể phát sinh lỗi từ cách cấu hình, lưu metadata hoặc xử lý dữ liệu.

Nếu mã nguồn công khai, việc đọc mã có thể giúp hiểu luồng xử lý nhưng không thay thế đánh giá chuyên môn về mật mã. Tránh tự sửa thuật toán hoặc thêm lớp bọc mật mã mới khi chưa có review phù hợp.

## 6. Bảo trì, vòng đời và phản ứng lỗ hổng

Một thư viện phù hợp hôm nay có thể trở thành rủi ro nếu bị bỏ bảo trì. Kiểm tra:

- Dự án còn maintainer hoạt động và có kênh liên hệ bảo mật không?
- Có chính sách công bố lỗ hổng và hướng dẫn báo cáo riêng tư không?
- Phiên bản đang dùng còn được hỗ trợ không?
- Có lịch sử bản vá bảo mật và ghi chú phát hành rõ ràng không?
- Có cam kết tương thích hoặc chính sách deprecation không?
- Dependency bắc cầu có còn được hỗ trợ không?
- Có thể theo dõi thông báo CVE hoặc advisory từ nhà phát hành và registry không?

Tần suất phát hành cao không đồng nghĩa chất lượng tốt, và ít phát hành không tự động có nghĩa dự án bị bỏ rơi. Hãy xem xét thời gian phản hồi vấn đề, chất lượng changelog, hoạt động review, người duy trì và tình trạng hỗ trợ của phiên bản đang dùng.

Thiết lập chủ sở hữu theo dõi advisory. Khi có lỗ hổng, đánh giá mức độ ảnh hưởng dựa trên phiên bản, cấu hình, đường gọi API và khả năng khai thác trong môi trường thực tế. Không chỉ dựa vào điểm CVSS. Ghi lại quyết định: cập nhật ngay, giảm thiểu tạm thời, thay thế thư viện hoặc chấp nhận rủi ro trong thời hạn được phê duyệt.

Một thư viện không còn được hỗ trợ cần có kế hoạch loại bỏ. Kế hoạch phải tính đến định dạng hash đang lưu, khả năng xác minh tương thích, thời gian chuyển đổi và nhóm tài khoản ít hoạt động. Không gỡ thư viện cũ trước khi ứng dụng có thể xác minh hoặc xử lý hợp lệ các bản ghi cũ còn tồn tại.

## 7. Kiểm tra nguồn gốc và chuỗi cung ứng phần mềm

Thư viện mật mã là thành phần nhạy cảm, vì vậy phải xác minh package được lấy từ nguồn đúng và không bị thay thế.

Các bước cần xem xét:

1. Xác định repository và package registry chính thức của dự án.
2. Kiểm tra tên package, namespace, maintainer và lịch sử phát hành.
3. Dùng lockfile để cố định phiên bản và dependency đã được giải quyết.
4. Xác minh checksum, chữ ký hoặc provenance nếu hệ sinh thái hỗ trợ.
5. Lưu SBOM hoặc danh sách dependency của artifact phát hành.
6. Quét advisory và lỗ hổng trong cả dependency trực tiếp lẫn bắc cầu.
7. Kiểm tra quy trình build, publish và quyền phát hành package.
8. Theo dõi thay đổi bất thường trong dependency, maintainer hoặc repository.

Không cài package chỉ vì kết quả tìm kiếm đầu tiên có tên gần giống thư viện chính thức. Tránh tải binary từ nguồn không rõ, sử dụng file build không thể truy vết hoặc dùng bản fork chưa được đánh giá. Nếu thư viện có thành phần native, ghi rõ nền tảng, phiên bản binary và nguồn build; hành vi có thể khác nhau giữa Windows, Linux, macOS hoặc kiến trúc CPU.

SBOM giúp biết thành phần nào có trong artifact, nhưng không tự chứng minh package an toàn. Cần kết hợp nguồn gốc, trạng thái hỗ trợ, kết quả quét, quy trình build và kiểm tra cấu hình.

## 8. Tương thích định dạng hash và dữ liệu hiện có

Trước khi nâng cấp hoặc thay thư viện, phải hiểu định dạng hash đang được lưu. Một định dạng tự mô tả thường chứa tên thuật toán, phiên bản, tham số, salt và digest. Một số hệ thống dùng metadata bên ngoài hoặc định dạng riêng; khi đó cần biết chính xác cách ánh xạ.

Lập bảng tương thích:

| Dữ liệu hiện có | Thư viện hiện tại | Thư viện mới | Câu hỏi cần trả lời |
|---|---|---|---|
| Argon2id encoded hash | Verify được | Verify được hay không? | Phiên bản và cách giải mã định dạng có tương thích? |
| bcrypt hash | Verify được | Verify được hay không? | Có hỗ trợ đúng prefix và giới hạn đầu vào không? |
| scrypt hash | Verify được | Verify được hay không? | Tham số memory/time có được đọc đúng? |
| PBKDF2 metadata riêng | Verify được | Verify được hay không? | PRF, số vòng lặp, salt và độ dài đầu ra có đầy đủ? |
| Định dạng legacy | Có thể chỉ thư viện cũ đọc được | Có bộ chuyển đổi hoặc đường verify riêng không? | Có kế hoạch loại bỏ và kiểm soát thời hạn không? |

Dùng test vector tổng hợp để kiểm tra thư viện mới có thể xác minh các định dạng cũ. Không lấy hash production đưa vào kho test hoặc gửi cho nhà cung cấp. Có thể tạo fixture với mật khẩu giả, salt giả lập theo test và hash được tạo bởi thư viện hiện tại trong môi trường kiểm thử.

Không thể nâng cấp hash đúng cách bằng cách lấy chuỗi hash cũ làm mật khẩu đầu vào cho thuật toán mới. Khi người dùng xác minh thành công, ứng dụng mới có mật khẩu gốc trong bộ nhớ của request để tạo hash theo chính sách mới. Vì vậy, migration thường kết hợp hỗ trợ xác minh định dạng cũ trong một thời gian với rehash on login. Tài khoản không đăng nhập cần một kế hoạch riêng.

## 9. Benchmark và kiểm tra tài nguyên

Một thư viện có thể đúng về chức năng nhưng không phù hợp với hạ tầng hoặc tải của dịch vụ. Benchmark phải đo trên cấu hình máy gần production và sử dụng cùng phiên bản thư viện dự kiến triển khai.

Đo tối thiểu:

- Thời gian tạo hash và xác minh riêng biệt.
- p50, p95 và p99 ở tải bình thường và tải đồng thời dự kiến.
- CPU, bộ nhớ và số request có thể xử lý song song.
- Hành vi khi đầu vào quá dài hoặc hash chứa tham số ngoài giới hạn.
- Tác động của runtime, binding native và kiến trúc CPU.
- Thời gian khởi động hoặc nạp thư viện nếu có ảnh hưởng tới autoscaling.

Với Argon2id và scrypt, đặc biệt chú ý bộ nhớ cho mỗi phép xác minh và concurrency. Với bcrypt và PBKDF2, đánh giá chi phí CPU khi tăng cost hoặc số vòng lặp. Không dùng kết quả benchmark từ máy phát triển để kết luận tải production. Ghi rõ loại máy, CPU, RAM, hệ điều hành, runtime, số request đồng thời, thời gian đo và cấu hình hash.

Đặt ngưỡng tài nguyên và độ trễ cho dịch vụ. Nếu thư viện mới làm p99 tăng hoặc bộ nhớ vượt ngân sách, xem xét giới hạn concurrency, cấu hình worker, nâng cấp hạ tầng hoặc đánh giá lại phương án. Không tự ý giảm tham số bảo mật để đạt độ trễ mong muốn mà không cập nhật policy và phê duyệt rủi ro.

## 10. Quy trình review trước khi phê duyệt

Một quy trình review có thể thực hiện theo các bước sau:

1. **Xác định nhu cầu.** Ghi thuật toán, runtime, nền tảng, định dạng hash và yêu cầu tương thích.
2. **Xác minh nguồn.** Kiểm tra repository, maintainer, registry, chữ ký hoặc provenance.
3. **Đánh giá bảo trì.** Kiểm tra phiên bản hỗ trợ, advisory, changelog, quy trình công bố lỗi và dependency.
4. **Đánh giá API.** Xác nhận cách sinh salt, hash, verify, đọc tham số và xử lý lỗi.
5. **Đánh giá bảo mật.** Xem test vector, kiểm thử parser, giới hạn tài nguyên và hành vi đầu vào.
6. **Kiểm tra tương thích.** Dùng fixture tổng hợp đại diện cho mọi định dạng hash còn được hỗ trợ.
7. **Benchmark.** Đo hiệu năng và tài nguyên ở tải dự kiến.
8. **Thử tích hợp.** Chạy trên môi trường thử nghiệm với cấu hình tương tự production.
9. **Ghi quyết định.** Chấp nhận, chấp nhận có điều kiện hoặc từ chối, kèm lý do và chủ sở hữu.
10. **Theo dõi sau triển khai.** Theo dõi advisory, lỗi xác minh, độ trễ và kế hoạch nâng cấp.

Không cần tất cả tiêu chí đều có cùng mức trọng số. Với thư viện nằm trên đường xác minh mật khẩu, nguồn gốc, khả năng bảo trì, hành vi verify, giới hạn tài nguyên và tương thích dữ liệu là các tiêu chí quan trọng. Nếu một tiêu chí bắt buộc không đạt, không nên bù bằng điểm tốt ở tiêu chí ít quan trọng hơn.

## 11. Lập hồ sơ review và quyết định

Một bản ghi review nên đủ để người khác hiểu tại sao thư viện được chọn và điều kiện nào cần duy trì.

| Trường hồ sơ | Nội dung |
|---|---|
| Library ID | Tên package và namespace chính xác |
| Version reviewed | Phiên bản được đánh giá |
| Algorithm/purpose | Thuật toán và chức năng sử dụng |
| Source/provenance | Repository, registry, chữ ký hoặc provenance |
| Maintenance status | Maintainer, phiên bản hỗ trợ, advisory đã kiểm tra |
| API review | Hash, verify, salt, format, error handling |
| Compatibility | Định dạng cũ được xác minh và các trường hợp chưa hỗ trợ |
| Benchmark | Kết quả độ trễ, CPU, bộ nhớ và concurrency |
| Dependencies | Dependency trực tiếp, bắc cầu và SBOM |
| Findings | Rủi ro, thiếu sót và biện pháp xử lý |
| Decision | Accepted, accepted with conditions hoặc rejected |
| Owner/review date | Người chịu trách nhiệm và ngày review tiếp theo |

Ví dụ quyết định:

~~~text
Library: password-hasher-wrapper
Version reviewed: 4.2.1
Purpose: Argon2id hash and verify
Source: Official package registry linked to the project repository
Compatibility: Existing Argon2id and bcrypt fixtures verified
Security review: No unresolved critical advisory found in the review date
Performance: Meets the approved latency and memory budget in staging
Conditions:
- Keep the current lockfile and SBOM in the release record.
- Review transitive native dependency updates before production rollout.
- Reassess when a security advisory is published or support status changes.
Decision: ACCEPTED WITH CONDITIONS
Owner: Identity Platform
Next review: Next scheduled dependency review
~~~

Đây chỉ là mẫu minh họa, không phải kết quả review của một package thật. Không ghi trạng thái “không có lỗ hổng” nếu chưa kiểm tra nguồn advisory, phiên bản và ngày kiểm tra. Ghi rõ giới hạn bằng chứng và các điều kiện còn mở.

## 12. Nâng cấp thư viện an toàn

Nâng cấp thư viện password hashing cần phối hợp thay đổi dependency, code, policy và dữ liệu credential.

Một kế hoạch nâng cấp nên gồm:

**Lập baseline.** Ghi phiên bản thư viện hiện tại, thuật toán, định dạng hash, policy ID, số lượng bản ghi theo phiên bản và các dịch vụ sử dụng. Xác định có bản ghi nào chỉ thư viện cũ mới xác minh được không.

**Đánh giá bản mới.** Đọc release notes, advisory, thay đổi API, thay đổi native dependency, giới hạn đầu vào và hành vi định dạng. Không giả định nâng phiên bản patch luôn không ảnh hưởng tới dữ liệu.

**Kiểm thử tương thích.** Chạy test vector tổng hợp cho tất cả định dạng còn được hỗ trợ. Kiểm tra xác minh mật khẩu đúng/sai, lỗi parse, tham số bị từ chối và hành vi với mật khẩu dài/Unicode.

**Triển khai xác minh trước.** Nếu cần, phát hành phiên bản có thể xác minh cả định dạng cũ và mới trước khi bắt đầu tạo hash mới. Giữ đường xác minh cũ trong thời gian chuyển đổi đã được phê duyệt.

**Bật tạo hash mới.** Sau khi xác minh tương thích, chuyển đăng ký, đổi và reset mật khẩu sang policy mới. Theo dõi lỗi và hiệu năng trong rollout từng giai đoạn.

**Rehash khi đăng nhập.** Sau khi mật khẩu được xác minh thành công, kiểm tra xem bản ghi có cần nâng cấp không. Tạo hash mới từ mật khẩu vừa xác minh, rồi cập nhật có điều kiện để tránh ghi đè thay đổi đồng thời. Không ghi mật khẩu hoặc hash vào log.

**Đối chiếu inventory.** Theo dõi số lượng hash theo policy cũ và mới. Chỉ gỡ hỗ trợ định dạng cũ sau khi các bản ghi còn lại đã được xử lý theo kế hoạch, bao gồm tài khoản không hoạt động.

**Đóng thay đổi.** Lưu release record, kết quả kiểm thử, benchmark, inventory sau triển khai, các lỗi phát sinh và phê duyệt loại bỏ thư viện cũ.

Nếu nâng cấp để xử lý lỗ hổng nghiêm trọng, thời gian chuyển đổi cần dựa trên đánh giá rủi ro và mức độ ảnh hưởng. Có thể cần vô hiệu hóa một đường xử lý, giới hạn tính năng hoặc yêu cầu reset mật khẩu với nhóm bị ảnh hưởng. Không chờ rehash tự nhiên hoàn tất nếu lỗ hổng khiến dữ liệu hiện có có nguy cơ cao.

## 13. Ví dụ pseudocode dùng abstraction của ứng dụng

Ứng dụng nên cô lập thư viện cụ thể sau một abstraction nhỏ để có thể review và thay thế dependency có kiểm soát.

~~~python
class PasswordService:
    def hash_new_password(self, password):
        return approved_hasher.hash(
            password,
            policy=current_policy,
        )

    def verify_password(self, encoded_hash, password):
        parsed = approved_hasher.inspect(encoded_hash)

        if parsed is None or not policy_registry.is_supported(parsed):
            raise UnsupportedPasswordHash()

        enforce_hash_parameter_limits(parsed)
        return approved_hasher.verify(encoded_hash, password)

    def needs_upgrade(self, encoded_hash):
        parsed = approved_hasher.inspect(encoded_hash)
        if parsed is None or not policy_registry.is_supported(parsed):
            raise UnsupportedPasswordHash()

        return approved_hasher.needs_rehash(
            encoded_hash,
            policy=current_policy,
        )
~~~

Đây là pseudocode. API thực tế phải được kiểm tra theo tài liệu thư viện. Các nguyên tắc cần giữ:

- Chỉ dùng thư viện và phiên bản đã được phê duyệt.
- Policy hiện tại được cấu hình tập trung và có phiên bản.
- Hash được parse bằng API chính thức.
- Định dạng và tham số phải thuộc tập được hỗ trợ.
- Tham số được giới hạn trước khi chạy phép xác minh tốn tài nguyên.
- Mật khẩu không xuất hiện trong log hoặc exception message.
- Có thể thay thư viện sau khi chạy lại bộ kiểm thử tương thích.

Không tạo abstraction quá phức tạp hoặc tự cài đặt lại thuật toán bên trong wrapper. Mục đích là thống nhất cách gọi và policy, đồng thời làm rõ điểm phụ thuộc.

## 14. Tình huống thực hành: thư viện ngừng duy trì

Một dịch vụ đang dùng thư viện hash cũ. Repository không có bản phát hành mới trong thời gian dài, maintainer không phản hồi issue bảo mật và một dependency native đã hết hỗ trợ. Dịch vụ vẫn tạo hash bcrypt và xác minh bình thường.

Hãy đánh giá theo các câu hỏi:

1. Phiên bản hiện tại có advisory hoặc lỗi đã biết nào ảnh hưởng tới API được dùng không?
2. Có thể xác minh nguồn gốc package và dependency native không?
3. Định dạng hash đang lưu có được thư viện thay thế hỗ trợ không?
4. Có test vector tổng hợp cho tất cả biến thể và tham số hiện tại không?
5. Có thể triển khai thư viện mới theo giai đoạn, giữ verify cũ và tạo hash mới không?
6. Những tài khoản không đăng nhập trong thời gian chuyển đổi sẽ được xử lý thế nào?
7. Ai phê duyệt thời hạn hỗ trợ tạm thời và rủi ro còn lại?

Một kế hoạch hợp lý là chọn thư viện thay thế có nguồn gốc và bảo trì rõ ràng, kiểm tra API và định dạng, tạo bộ fixture tương thích, benchmark trên staging, triển khai khả năng verify trước, sau đó chuyển luồng tạo hash và rehash khi đăng nhập. Theo dõi inventory cho tới khi không còn bản ghi cần thư viện cũ. Nếu có lỗ hổng đang bị khai thác, bổ sung biện pháp khẩn cấp theo đánh giá ảnh hưởng và không xem migration dài hạn là biện pháp xử lý tức thời.

## 15. Checklist review thư viện

- [ ] Đã xác định package, phiên bản, nhà phát hành và nguồn artifact chính xác.
- [ ] Đã kiểm tra dependency trực tiếp, dependency bắc cầu và thành phần native.
- [ ] Thư viện còn được duy trì và phiên bản được hỗ trợ.
- [ ] Có kênh nhận advisory và quy trình xử lý lỗ hổng.
- [ ] API hash/verify cấp cao được dùng theo khuyến nghị.
- [ ] Salt được sinh ngẫu nhiên riêng cho mỗi hash.
- [ ] Định dạng lưu trữ giữ đủ thuật toán, phiên bản, tham số, salt và digest.
- [ ] Có giới hạn cho định dạng và tham số không tin cậy.
- [ ] Hành vi với mật khẩu dài, Unicode và giới hạn byte đã được hiểu.
- [ ] Có test vector và kiểm thử tương thích cho dữ liệu hiện có.
- [ ] Đã benchmark CPU, bộ nhớ, độ trễ và concurrency.
- [ ] Có lockfile, SBOM và bằng chứng nguồn gốc package phù hợp.
- [ ] Có quyết định review, phát hiện, điều kiện chấp nhận và chủ sở hữu.
- [ ] Có kế hoạch nâng cấp, rehash và xử lý tài khoản không hoạt động.
- [ ] Có ngày review tiếp theo và sự kiện kích hoạt review sớm.

Review thư viện password hashing là hoạt động liên tục trong vòng đời ứng dụng. Mỗi lần thay phiên bản, dependency, runtime hoặc chính sách hash đều có thể ảnh hưởng đến bảo mật và khả năng xác minh dữ liệu cũ. Khi quyết định dựa trên nguồn gốc, bảo trì, API, tương thích, benchmark và bằng chứng kiểm thử, tổ chức có thể giữ thư viện đáng tin cậy và nâng cấp mà không làm gián đoạn tài khoản hiện hữu.
