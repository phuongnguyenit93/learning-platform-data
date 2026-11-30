# Review benchmark

Review benchmark là hoạt động đánh giá lại hiệu năng và cấu hình của password hashing theo vòng đời vận hành. Một cấu hình từng phù hợp khi hệ thống có ít người dùng có thể trở nên quá chậm khi lưu lượng đăng nhập tăng. Ngược lại, máy chủ mới hoặc thư viện được tối ưu có thể cho phép tăng chi phí tính toán để làm chậm dò đoán ngoại tuyến. Vì vậy, benchmark không nên chỉ được thực hiện một lần khi triển khai; kết quả cần được xem xét lại khi phần cứng, phần mềm, tải và yêu cầu bảo mật thay đổi.

Mục tiêu của review benchmark là tìm cấu hình có chi phí đủ cao để bảo vệ mật khẩu, đồng thời đáp ứng thời gian phản hồi và ngân sách tài nguyên của hệ thống. Việc rà soát cần đo cả thao tác tạo hash và xác minh hash, trên phần cứng gần với production, ở tải đơn lẻ và tải đồng thời. Kết quả phải gắn với phiên bản thư viện, tham số thuật toán, loại máy, giới hạn tài nguyên và đặc điểm lưu lượng để có thể so sánh ở lần rà soát sau.

Trong module password hashing, các thuật toán như Argon2id, scrypt, bcrypt và PBKDF2 có tham số chi phí khác nhau. Không thể chọn cấu hình chỉ dựa trên một con số thời gian hoặc kết quả benchmark trên máy phát triển. Cần hiểu mỗi tham số tiêu thụ CPU, bộ nhớ và mức song song ra sao, rồi kiểm tra ảnh hưởng đến toàn bộ dịch vụ xác thực khi nhiều yêu cầu đến cùng lúc.

Sau bài học, người học có thể:

- Xác định thời điểm cần review lại benchmark và cấu hình password hashing.
- Xây dựng baseline có thể so sánh qua các lần đo.
- Đo latency, throughput, CPU, bộ nhớ và hành vi dưới tải đồng thời.
- Đánh giá tham số của Argon2id, scrypt, bcrypt và PBKDF2 theo chi phí và rủi ro.
- Quyết định giữ, tăng hoặc thay đổi cấu hình dựa trên bằng chứng bảo mật và vận hành.
- Triển khai thay đổi có kiểm soát, theo dõi kết quả và lưu hồ sơ review.

## 1. Vì sao phải review benchmark trong suốt vòng đời?

Password hashing cố ý tiêu tốn tài nguyên để mỗi lần thử mật khẩu đều có chi phí. Khi database bị lấy cắp, kẻ tấn công có thể dùng hash để đoán mật khẩu ngoại tuyến. Chi phí tính toán và bộ nhớ càng cao trong phạm vi hệ thống có thể vận hành ổn định, tốc độ thử đoán thường càng giảm.

Tuy nhiên, cùng một chi phí cũng được áp dụng khi người dùng đăng nhập hợp lệ. Nếu cấu hình quá nặng, thời gian xác minh tăng, CPU hoặc bộ nhớ bị chiếm dụng và dịch vụ có thể mất khả năng đáp ứng khi nhiều người đăng nhập đồng thời. Nếu cấu hình quá nhẹ, trải nghiệm có thể nhanh nhưng hash trở nên rẻ hơn đối với kẻ tấn công.

Review benchmark giúp cân bằng hai yêu cầu này theo điều kiện thực tế hiện tại. Nó cũng phát hiện các thay đổi âm thầm: phiên bản thư viện mới có thể thay đổi hiệu năng; container có thể bị giới hạn CPU thấp hơn; máy chủ có thể chuyển sang kiến trúc khác; hoặc một nhánh xác thực cũ vẫn dùng tham số thấp hơn cấu hình chuẩn.

### Các sự kiện nên kích hoạt review

| Sự kiện | Vì sao cần đo lại |
| --- | --- |
| Thay đổi loại CPU, số core hoặc kiến trúc máy | Tốc độ xử lý và mức song song có thể thay đổi |
| Thay đổi RAM, giới hạn container hoặc cấu hình Kubernetes | Thuật toán memory-hard có thể chịu tác động rõ rệt |
| Nâng cấp runtime, hệ điều hành hoặc thư viện KDF | Tối ưu hóa, cách cấp phát bộ nhớ và hành vi triển khai có thể đổi |
| Tăng người dùng hoặc lưu lượng đăng nhập | Tải đồng thời có thể gây tranh chấp CPU và bộ nhớ |
| Thay đổi mô hình triển khai hoặc autoscaling | Số instance, giới hạn tài nguyên và phân bố tải thay đổi |
| Thay đổi SLO hoặc yêu cầu trải nghiệm | Ngân sách latency cho bước xác minh có thể khác |
| Phát hiện credential stuffing, brute force hoặc database leak | Cần đánh giá lại mức bảo vệ và khả năng chịu tải của luồng xác thực |
| Thay đổi thuật toán hoặc tham số mục tiêu | Phải đo hiệu năng và kiểm tra tương thích trước rollout |
| Tái cấu trúc luồng đăng nhập, MFA hoặc xác minh danh tính | Số lần gọi KDF và vị trí gọi trong luồng có thể thay đổi |
| Định kỳ theo chính sách nội bộ | Giúp phát hiện cấu hình lỗi thời dù chưa có thay đổi rõ ràng |

Tổ chức nên đặt chu kỳ review dựa trên mức độ nhạy cảm của hệ thống và tốc độ thay đổi hạ tầng. Hệ thống xác thực quan trọng có thể cần review thường xuyên hơn các dịch vụ nội bộ ít thay đổi. Bất kỳ thay đổi lớn nào về phần cứng, runtime hoặc lưu lượng đều nên được xem xét ngoài lịch.

## 2. Xác định baseline trước khi benchmark

Một lần đo chỉ có ý nghĩa khi biết nó đang được so sánh với điều gì. Baseline là bộ dữ liệu mô tả cấu hình và điều kiện đo đã được xác nhận, dùng làm mốc cho các lần review sau.

Một baseline hữu ích cần ghi:

- Thuật toán và định dạng hash được sử dụng.
- Tham số đầy đủ của thuật toán, gồm phiên bản hoặc biến thể nếu có.
- Tên thư viện, phiên bản, cấu hình build và runtime.
- Hệ điều hành, kiến trúc CPU, số core, RAM và giới hạn tài nguyên của container hoặc máy ảo.
- Cấu hình concurrency, worker, queue và giới hạn số phép xác minh đồng thời.
- Thời gian tạo hash và xác minh hash ở tải đơn lẻ.
- Phân vị latency như p50, p95 và p99 dưới tải đại diện.
- Throughput, CPU utilization, memory usage và tỷ lệ lỗi hoặc timeout.
- Cách tạo dữ liệu thử nghiệm, số lần lặp, thời gian warm-up và cách tổng hợp kết quả.
- Ngày đo, người thực hiện, môi trường và mã phiên bản ứng dụng.

Không chỉ ghi một giá trị trung bình. Trung bình có thể che khuất các yêu cầu chậm ở đuôi phân phối. Người dùng thường cảm nhận những yêu cầu có độ trễ cao, vì vậy p95 và p99 hữu ích để đánh giá trải nghiệm. Cũng cần ghi độ phân tán hoặc khoảng dao động giữa các lần chạy để nhận biết kết quả thiếu ổn định.

Baseline cần được lưu cùng cấu hình đã đo và mã benchmark. Không ghi mật khẩu thật, hash thật, salt thật hoặc token production vào bộ dữ liệu benchmark. Dùng dữ liệu giả lập; nếu cần kiểm tra luồng xác thực tích hợp, tạo tài khoản thử nghiệm và quản lý vòng đời dữ liệu theo quy trình an toàn.

## 3. Xác định câu hỏi và tiêu chí trước khi đo

Trước khi chạy benchmark, hãy xác định quyết định mà kết quả cần hỗ trợ. Ví dụ:

- Cấu hình hiện tại còn đáp ứng SLO khi lưu lượng tăng gấp đôi không?
- Có thể tăng memory cost của Argon2id mà vẫn giữ p95 trong ngân sách không?
- Phiên bản thư viện mới có cải thiện throughput hoặc giảm memory allocation không?
- Một container có thể xử lý bao nhiêu lần xác minh đồng thời trước khi p99 vượt ngưỡng?
- Việc đổi cấu hình có làm tăng nguy cơ cạn bộ nhớ hoặc gây ảnh hưởng đến dịch vụ khác không?

Đặt tiêu chí chấp nhận trước khi đo để tránh chọn kết quả theo cảm tính. Tiêu chí thường gồm:

| Nhóm tiêu chí | Ví dụ cách xác định |
| --- | --- |
| Bảo mật | Thuật toán được phê duyệt; tham số không thấp hơn ngưỡng nội bộ; salt riêng cho từng mật khẩu |
| Trải nghiệm | p95/p99 của luồng đăng nhập nằm trong ngân sách latency |
| Năng lực | Throughput đáp ứng tải dự kiến và tải đỉnh có biên dự phòng |
| Tài nguyên | CPU và RAM không vượt giới hạn an toàn; không gây OOM hoặc throttling kéo dài |
| Ổn định | Tỷ lệ timeout, lỗi và retry ở mức chấp nhận được |
| Khả năng phục hồi | Hệ thống vẫn phục vụ được khi một instance mất hoặc một vùng tăng tải |
| Vận hành | Có thể quan sát, rollback và nâng cấp hash cũ theo kế hoạch |

Không đặt ngưỡng latency riêng cho KDF mà bỏ qua toàn bộ luồng đăng nhập. Người dùng trải nghiệm tổng thời gian từ khi gửi biểu mẫu đến khi nhận kết quả, bao gồm mạng, truy vấn database, xác minh mật khẩu, MFA và tạo phiên. Benchmark KDF giúp tách phần chi phí của thuật toán, còn kiểm thử tích hợp xác nhận tác động lên SLO thực.

## 4. Thiết kế phép đo có thể lặp lại

### Phân biệt hash generation và verify

Khi tạo tài khoản hoặc đổi mật khẩu, hệ thống tạo hash mới với salt và tham số cấu hình. Khi đăng nhập, hệ thống đọc định dạng hash đã lưu rồi thực hiện verify bằng thuật toán và tham số tương ứng. Hai thao tác cần được đo riêng vì đường thực thi và tần suất có thể khác nhau.

Nếu hệ thống hỗ trợ nhiều định dạng hash cũ, cần benchmark từng nhóm định dạng. Một luồng đăng nhập có thể gặp tài khoản dùng Argon2id, tài khoản cũ dùng bcrypt và một nhóm legacy dùng PBKDF2. Đo chỉ cấu hình mới sẽ không phản ánh toàn bộ tải thực tế trong giai đoạn di trú.

### Chuẩn bị môi trường

Môi trường benchmark nên tương đương production về CPU, RAM, giới hạn container, runtime, thư viện và cách triển khai. Nếu không thể dùng môi trường giống hệt, ghi rõ khác biệt và tránh suy rộng kết quả vượt quá bằng chứng.

Trước khi đo:

1. Khóa phiên bản ứng dụng, thư viện và cấu hình thuật toán.
2. Ghi nhận loại máy, giới hạn CPU/RAM và các workload chạy đồng thời.
3. Chọn dữ liệu giả lập đại diện cho các loại hash và tham số hiện hữu.
4. Xác định số lần warm-up, số lượt đo và thời lượng mỗi đợt.
5. Đồng bộ thời gian và bật thu thập metric cần thiết.
6. Chạy thử để xác nhận công cụ đo không trở thành nút thắt.
7. Lặp lại phép đo để phát hiện dao động do tải nền hoặc trạng thái máy.

Không chạy benchmark nặng trực tiếp trên production trong giờ cao điểm nếu chưa có kế hoạch kiểm soát. Nếu cần đo trong môi trường production-like hoặc canary, giới hạn concurrency, theo dõi tài nguyên và có điều kiện dừng rõ ràng.

### Đo ở nhiều mức tải

Một lần xác minh đơn lẻ trả lời câu hỏi về latency của một yêu cầu khi máy rảnh. Nó không cho biết hệ thống sẽ hoạt động ra sao khi hàng trăm yêu cầu đến cùng lúc. Cần đo ít nhất:

- **Tải đơn lẻ:** thời gian tạo hash và verify khi không có tranh chấp đáng kể.
- **Tải đồng thời ổn định:** nhiều yêu cầu cùng lúc trong thời gian đủ dài để quan sát CPU và RAM.
- **Tải đỉnh dự kiến:** lưu lượng đăng nhập ở giờ cao điểm hoặc sau một sự kiện khiến nhiều người đăng nhập.
- **Tải tăng dần:** tăng concurrency theo từng nấc để tìm điểm p95/p99 bắt đầu vượt SLO hoặc tài nguyên tiến gần giới hạn.
- **Tải phục hồi:** quan sát hệ thống khi lưu lượng giảm sau một đợt cao điểm, bảo đảm queue và memory được giải phóng.

Nếu dịch vụ dùng autoscaling, đo cả thời gian khởi động instance và thời gian cần để hệ thống mở rộng. Không giả định autoscaling giải quyết tức thời một đợt tăng tải; KDF tiêu thụ CPU và RAM ngay trong lúc các instance mới đang khởi tạo.

### Kiểm soát yếu tố gây nhiễu

CPU throttling, garbage collection, cache, NUMA, tranh chấp bộ nhớ, background job, nhiệt độ CPU và tốc độ lưu trữ có thể ảnh hưởng kết quả. Ghi lại những yếu tố có liên quan. Dùng cùng cách warm-up và cùng điều kiện cho các cấu hình cần so sánh. Nếu môi trường thay đổi giữa hai lần đo, ghi nhận để người đọc không coi chênh lệch là do tham số KDF.

## 5. Chọn metric cần theo dõi

Không có một metric đơn lẻ mô tả đầy đủ hiệu năng password hashing.

| Metric | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| Latency p50 | Thời gian của yêu cầu ở giữa phân phối | Theo dõi trải nghiệm điển hình |
| Latency p95/p99 | Thời gian của nhóm yêu cầu chậm hơn | Phát hiện đuôi latency và tranh chấp dưới tải |
| Throughput | Số lần hash/verify hoàn thành trong một đơn vị thời gian | Đánh giá năng lực xử lý |
| CPU utilization | Mức sử dụng CPU của tiến trình và node | Phát hiện bão hòa hoặc throttling |
| Memory usage | Bộ nhớ thực tế và đỉnh cấp phát | Quan trọng với Argon2id và scrypt |
| Queue depth | Số yêu cầu đang chờ xử lý | Phát hiện KDF trở thành nút thắt |
| Timeout/error rate | Tỷ lệ yêu cầu không hoàn thành đúng hạn | Đánh giá ổn định và trải nghiệm |
| OOM/restart | Sự kiện hết bộ nhớ hoặc tiến trình bị khởi động lại | Phát hiện cấu hình gây rủi ro vận hành |
| CPU throttling | Thời gian bị giới hạn CPU | Giải thích latency tăng trong container |
| Cost per verification | Tài nguyên hoặc chi phí hạ tầng cho một lần verify | Đánh giá khả năng vận hành lâu dài |

Đối với thuật toán memory-hard, bộ nhớ là một phần của chi phí bảo vệ. Nếu chỉ đo CPU và latency, có thể bỏ qua nguy cơ một số lượng lớn yêu cầu đồng thời chiếm hết RAM. Cần đo memory peak trên mỗi instance và ước lượng số phép verify đồng thời an toàn.

Ví dụ, nếu mỗi phép xác minh cần một lượng bộ nhớ đáng kể, giới hạn concurrency không thể chỉ dựa trên số core. Cần tính đến bộ nhớ của ứng dụng, cache, sidecar, hệ điều hành và biên dự phòng. Không nên cho phép số phép verify đồng thời tăng không giới hạn chỉ vì request queue còn chỗ.

## 6. Review tham số theo từng thuật toán

Benchmark phải gắn với đúng ý nghĩa tham số của thuật toán. Các tham số có tên giống nhau không nhất thiết có tác động giống nhau.

### Argon2id

Argon2id có các tham số quan trọng:

- **Memory cost:** lượng bộ nhớ dùng cho một lần tính hash. Tăng memory cost làm tăng yêu cầu RAM và khiến việc chạy nhiều phép đoán song song tốn tài nguyên hơn.
- **Time cost:** số lượt xử lý bộ nhớ. Tăng tham số này thường làm tăng thời gian tính toán.
- **Parallelism:** mức song song được cấu hình cho thuật toán. Cần xem xét cùng số core thực có thể cấp cho tiến trình và tải đồng thời.

Khi review, không chỉ đo một lần verify mà cần quan sát nhiều yêu cầu cùng lúc. Memory cost cao có thể làm latency đơn lẻ chấp nhận được nhưng gây áp lực RAM khi nhiều đăng nhập đồng thời. Parallelism cao cũng không đồng nghĩa luôn nhanh hơn nếu CPU bị giới hạn hoặc nhiều yêu cầu cạnh tranh cùng tài nguyên.

Ghi đầy đủ phiên bản định dạng, memory cost, time cost và parallelism trong hồ sơ. Khi thư viện cung cấp encoded hash chứa tham số, vẫn cần kiểm tra parser và giới hạn tham số để một bản ghi bị sửa không thể yêu cầu cấp phát bộ nhớ hoặc thời gian vô hạn.

### scrypt

scrypt sử dụng các tham số như:

- **N:** chi phí CPU và bộ nhớ liên quan đến kích thước công việc.
- **r:** kích thước block và ảnh hưởng đến bộ nhớ.
- **p:** mức song song của công việc.
- **dkLen:** độ dài đầu ra.

Khi thay đổi N, r hoặc p, cần tính lại cả bộ nhớ và thời gian theo cách triển khai cụ thể. Không so sánh hai cấu hình chỉ bằng một tham số; cùng một thay đổi có thể tác động đồng thời đến CPU, RAM và khả năng song song.

### bcrypt

bcrypt có cost factor điều khiển số vòng công việc theo cấp số nhân. Tăng cost thường làm thời gian tính toán tăng đáng kể. Review cần đo trên phần cứng thực tế và ghi phiên bản thư viện, định dạng hash cùng cách xử lý đầu vào.

Một số triển khai bcrypt có giới hạn độ dài đầu vào, thường được mô tả theo byte. Cần kiểm tra tài liệu của thư viện đang dùng, đặc biệt với mật khẩu Unicode hoặc mật khẩu dài do password manager tạo ra. Không tự cắt mật khẩu im lặng khi vượt giới hạn vì hai chuỗi khác nhau có thể bị xử lý như nhau. Nếu cần thay đổi hành vi, phải có kế hoạch tương thích và kiểm thử tài khoản hiện hữu.

### PBKDF2

PBKDF2 có tham số số vòng lặp, PRF và độ dài đầu ra. Số vòng lặp càng cao thường làm tăng thời gian tính toán. Review phải ghi rõ PRF, số vòng, phiên bản thư viện và cách lưu metadata.

PBKDF2 thường tiêu thụ CPU và có đặc tính khác với các KDF memory-hard như Argon2id và scrypt. Khi so sánh, không dùng latency bằng nhau để kết luận mức chống tấn công tương đương. Cần xét yêu cầu bảo mật, khuyến nghị hiện hành, phần cứng của đối thủ và mục tiêu triển khai.

### Không so sánh cấu hình khác mục tiêu

Benchmark có thể giúp trả lời “cấu hình nào đáp ứng ngân sách latency tốt hơn”, nhưng không tự chứng minh hai cấu hình có mức bảo vệ tương đương. Khi so sánh thuật toán, cần ghi rõ mục tiêu bảo mật, tham số, đặc tính bộ nhớ và giới hạn tương thích. Ưu tiên cấu hình đáp ứng yêu cầu bảo mật trước, sau đó tối ưu trong tập cấu hình đạt yêu cầu.

## 7. Đọc kết quả và đưa ra quyết định

Kết quả benchmark cần được đánh giá theo cả bảo mật, trải nghiệm và năng lực. Một cấu hình có latency thấp nhất chưa chắc là cấu hình phù hợp nếu nó làm giảm chi phí chống dò đoán dưới mức được phê duyệt. Một cấu hình có chi phí cao nhất cũng chưa chắc phù hợp nếu gây timeout hoặc làm sập dịch vụ trong giờ cao điểm.

Có thể phân loại kết quả như sau:

| Kết quả | Hướng quyết định |
| --- | --- |
| Cấu hình đạt yêu cầu bảo mật, latency và tài nguyên ổn định | Giữ cấu hình; lưu baseline mới và ngày review tiếp theo |
| Còn dư ngân sách latency/RAM và cấu hình thấp hơn mức mục tiêu | Đánh giá tăng chi phí KDF, benchmark lại và thử nghiệm rollout |
| Latency p95/p99 vượt SLO hoặc tài nguyên gần bão hòa | Tìm nguyên nhân, kiểm tra concurrency và capacity; không vội hạ chi phí bảo mật |
| Tham số không còn đạt chính sách bảo mật | Lập kế hoạch nâng cấp, di trú hash và xử lý tài khoản không hoạt động |
| Kết quả dao động lớn hoặc không tái lập | Cải thiện môi trường và phương pháp đo trước khi ra quyết định |
| Thư viện hoặc thuật toán không còn được chấp nhận | Chọn định dạng đích, kiểm thử tương thích và lập kế hoạch chuyển đổi |

Nếu cần giảm tham số vì giới hạn vận hành, đây phải là ngoại lệ có đánh giá rủi ro, người phê duyệt và thời hạn. Trước tiên, kiểm tra khả năng tối ưu số instance, concurrency, queue, rate limit, cache dữ liệu không nhạy cảm và giới hạn tài nguyên. Không hạ tham số chỉ để che một vấn đề capacity chưa được điều tra.

## 8. Ví dụ phân tích một lần review

Một dịch vụ đăng nhập hiện dùng Argon2id. Lần benchmark trước được thực hiện trên máy 8 core và 16 GB RAM. Hạ tầng mới chuyển sang container có giới hạn 2 core và 4 GB RAM, trong khi lưu lượng đăng nhập cao điểm tăng gấp ba. Sau triển khai, p99 của endpoint đăng nhập tăng và một số instance ghi nhận memory pressure.

Nhóm vận hành không nên kết luận ngay rằng memory cost phải giảm. Họ cần:

1. Xác nhận tham số Argon2id và phiên bản thư viện hiện tại có giống baseline không.
2. Đo riêng thời gian verify, thời gian truy vấn database và tổng latency endpoint.
3. Ghi nhận CPU throttling, memory peak, queue depth, concurrency và số instance.
4. Chạy benchmark ở container có cùng giới hạn tài nguyên với production.
5. Đo tải đơn lẻ, tải ổn định và tải đỉnh đại diện.
6. Thử các cấu hình nằm trong ngưỡng bảo mật đã được phê duyệt và so sánh p95/p99 cùng memory peak.
7. Kiểm tra giới hạn số phép verify đồng thời và khả năng autoscaling.

Giả sử kết quả cho thấy từng phép verify vẫn đáp ứng latency khi chạy đơn lẻ, nhưng khi concurrency cao thì RAM tiến gần giới hạn và queue tăng. Nhóm có thể giữ nguyên tham số KDF, giới hạn số phép verify đồng thời trên mỗi instance, điều chỉnh số instance và kiểm tra lại năng lực. Nếu benchmark vẫn cho thấy cấu hình không thể đáp ứng SLO, nhóm cần đánh giá các lựa chọn trong chính sách bảo mật, ghi nhận rủi ro và phê duyệt ngoại lệ có thời hạn nếu phải thay đổi tham số.

Sau điều chỉnh, cần chạy lại cùng bộ đo và so sánh với baseline. Không kết luận thành công chỉ vì p99 giảm; phải xác nhận memory peak, error rate, timeout, throughput và mức bảo vệ vẫn đạt tiêu chí.

## 9. Triển khai thay đổi benchmark có kiểm soát

Khi review dẫn đến thay đổi tham số hoặc thư viện, cần có kế hoạch rollout và tương thích với hash đã lưu.

### Chuẩn bị

- Chọn định dạng hash đích và tham số đã được benchmark.
- Xác nhận thư viện có thể verify các định dạng cũ cần hỗ trợ.
- Lưu metadata thuật toán và tham số trong định dạng hash có version.
- Đặt giới hạn cho tham số đọc từ hash để tránh bản ghi độc hại gây tiêu thụ tài nguyên bất thường.
- Xác định ngưỡng latency, CPU, RAM, error rate và điều kiện rollback.
- Chuẩn bị dashboard, cảnh báo và hướng dẫn cho người trực.

### Triển khai theo giai đoạn

1. Cập nhật tạo tài khoản và đổi mật khẩu để sử dụng cấu hình mới.
2. Triển khai verify có khả năng đọc cả định dạng cũ và mới.
3. Với đăng nhập thành công, kiểm tra hash có cần nâng cấp không; nếu cần, tạo salt mới và lưu định dạng mới.
4. Triển khai cho một nhóm nhỏ hoặc một phần traffic trước.
5. Theo dõi latency, throughput, CPU, memory, queue, timeout và lỗi xác minh.
6. Mở rộng dần khi kết quả ổn định và các tiêu chí chấp nhận đạt.
7. Đặt thời hạn cho định dạng cũ; theo dõi số tài khoản chưa di trú và kế hoạch xử lý.

Không thể tự động nâng cấp hash nếu người dùng không cung cấp mật khẩu hợp lệ. Với tài khoản không đăng nhập, tổ chức có thể tiếp tục hỗ trợ định dạng cũ trong thời hạn được kiểm soát, yêu cầu đặt lại mật khẩu hoặc áp dụng quy trình khác đã được đánh giá. Nếu hash bị lộ trong sự cố, rehash bằng mật khẩu cũ không loại bỏ nguy cơ mật khẩu đã bị đoán; cần xử lý đặt lại mật khẩu theo phạm vi ảnh hưởng.

### Rollback và tương thích

Rollback ứng dụng không nhất thiết phải đảo ngược mọi hash đã được nâng cấp. Thiết kế verify cần hỗ trợ định dạng mới và cũ trong giai đoạn chuyển đổi. Nếu phiên bản ứng dụng cũ không hiểu định dạng mới, rollout có thể làm người dùng không đăng nhập được. Vì vậy, triển khai theo thứ tự tương thích: đưa khả năng đọc định dạng mới vào trước, sau đó mới bắt đầu ghi định dạng mới.

Nếu phải rollback tham số vì lỗi hiệu năng, cần xác định cách xử lý hash đã được tạo với tham số mới. Không hạ giới hạn parser đến mức không thể verify các hash hợp lệ đã ghi. Kế hoạch rollback phải bao gồm ứng dụng, định dạng hash, cấu hình và dữ liệu; không chỉ là thao tác quay lại phiên bản binary.

## 10. Bảo vệ hệ thống trước tải xác minh bất thường

KDF tiêu tốn tài nguyên có thể trở thành mục tiêu gây cạn tài nguyên nếu endpoint đăng nhập cho phép gửi số lượng lớn yêu cầu. Review benchmark phải xem xét khả năng chống lạm dụng của toàn bộ luồng.

Các biện pháp cần phối hợp:

- Rate limit theo tài khoản, nguồn và tín hiệu rủi ro; tránh chỉ giới hạn theo IP vì nhiều người có thể dùng chung mạng.
- Giới hạn concurrency của phép xác minh và dùng queue có kích thước hữu hạn.
- Đặt timeout và cơ chế từ chối có kiểm soát khi quá tải.
- Theo dõi số yêu cầu verify đang chạy, số yêu cầu chờ và memory peak.
- Dùng thông báo lỗi đăng nhập không tiết lộ tài khoản có tồn tại hay không.
- Giám sát credential stuffing và brute force, đồng thời tránh khóa tài khoản theo cách dễ bị lợi dụng để từ chối dịch vụ.
- Kiểm tra giới hạn kích thước đầu vào và hành vi thư viện với mật khẩu rất dài.
- Giới hạn tham số KDF được đọc từ dữ liệu lưu trữ để bản ghi bị sửa không thể yêu cầu chi phí tùy ý.

Rate limit trực tuyến không bảo vệ hash đã bị lấy đi để dò đoán ngoại tuyến. Ngược lại, KDF có chi phí cao cũng không thay thế rate limit vì endpoint xác minh có thể bị lạm dụng để tiêu thụ tài nguyên. Hai lớp kiểm soát giải quyết hai bề mặt khác nhau và cần được đánh giá cùng nhau.

## 11. Hồ sơ và bằng chứng của một lần review

Một review có thể kiểm tra lại cần lưu quyết định và điều kiện tạo ra quyết định. Hồ sơ tối thiểu gồm:

| Thành phần | Nội dung |
| --- | --- |
| Mục tiêu review | Sự kiện kích hoạt, câu hỏi cần trả lời và phạm vi hệ thống |
| Baseline | Thuật toán, tham số, thư viện, runtime, phần cứng và kết quả lần trước |
| Phương pháp | Dữ liệu thử, warm-up, số lần lặp, concurrency, thời lượng và công cụ |
| Kết quả | p50/p95/p99, throughput, CPU, RAM, queue, timeout, lỗi và OOM |
| Đánh giá bảo mật | Ngưỡng tối thiểu, đặc tính KDF, định dạng hash và rủi ro của cấu hình |
| Quyết định | Giữ, tăng, thay đổi, di trú hoặc ngoại lệ có thời hạn |
| Phê duyệt | Owner dịch vụ, bảo mật, vận hành và người phê duyệt ngoại lệ |
| Kế hoạch rollout | Giai đoạn, canary, giám sát, điều kiện dừng và rollback |
| Xác minh | Kết quả sau triển khai, chênh lệch với baseline và ngày review tiếp theo |

Không lưu mật khẩu thật hoặc hash người dùng vào báo cáo benchmark. Kết quả có thể chứa thông tin về cấu hình hạ tầng hoặc bảo mật nội bộ, vì vậy cần kiểm soát quyền truy cập, thời hạn lưu và tính toàn vẹn. Nếu cần đính kèm log, hãy loại bỏ token, secret và dữ liệu nhận dạng không cần thiết.

### Mẫu kết luận review

~~~text
Review ID:
Ngày và người thực hiện:
Sự kiện kích hoạt:
Phạm vi và môi trường:
Thuật toán / phiên bản thư viện:
Tham số hiện tại:
Tham số đề xuất:
Phần cứng và giới hạn tài nguyên:
Latency p50 / p95 / p99:
Throughput:
CPU / memory peak:
Queue / timeout / error rate:
Tiêu chí bảo mật:
Tiêu chí hiệu năng:
Quyết định:
Rủi ro còn lại:
Người phê duyệt:
Kế hoạch rollout / rollback:
Kết quả xác minh:
Ngày review tiếp theo:
~~~

## 12. Những sai lầm thường gặp khi review benchmark

- **Chỉ đo trên máy phát triển.** Kết quả không phản ánh giới hạn CPU/RAM và tải production.
- **Chỉ đo một yêu cầu.** Bỏ qua tranh chấp tài nguyên khi nhiều đăng nhập đồng thời.
- **Chỉ ghi thời gian trung bình.** Không thấy p95/p99, timeout hoặc các đợt latency tăng đột biến.
- **So sánh cấu hình có mức bảo mật khác nhau như thể tương đương.** Latency thấp hơn không tự chứng minh khả năng chống dò đoán tương đương.
- **Tăng tham số mà không tính concurrency.** Memory-hard KDF có thể gây cạn RAM khi nhiều phép verify chạy cùng lúc.
- **Giảm tham số ngay khi endpoint chậm.** Có thể che khuất nguyên nhân ở database, CPU throttling, queue hoặc autoscaling.
- **Bỏ qua hash cũ.** Tải thực tế có thể còn bao gồm nhiều định dạng và tham số khác nhau.
- **Nâng cấp thư viện nhưng không kiểm thử tương thích.** Hash cũ hoặc định dạng mới có thể không được verify đúng.
- **Không giới hạn tham số đọc từ hash.** Một bản ghi bị sửa có thể kích hoạt cấp phát bộ nhớ hoặc thời gian xử lý quá lớn.
- **Không lưu điều kiện đo.** Lần review sau không thể so sánh kết quả hoặc xác định nguyên nhân chênh lệch.
- **Coi rollback là quay lại binary.** Dữ liệu hash đã được ghi theo định dạng mới có thể vẫn tồn tại.

## 13. Bài tập áp dụng

Một dịch vụ xác thực đang dùng Argon2id với cấu hình đã được benchmark cách đây một năm. Hiện hệ thống chuyển sang container có giới hạn RAM thấp hơn, số lượt đăng nhập giờ cao điểm tăng gấp đôi và p99 của endpoint đăng nhập bắt đầu vượt SLO. Dashboard cho thấy CPU throttling và memory pressure, nhưng chưa có dữ liệu riêng cho thời gian verify.

Hãy lập kế hoạch review benchmark:

1. Những thông tin baseline nào cần thu thập lại trước khi chạy đo?
2. Cần đo riêng những thao tác và mức tải nào?
3. Vì sao chỉ giảm memory cost có thể là quyết định sai?
4. Những metric nào giúp phân biệt KDF chậm với database chậm hoặc CPU bị throttling?
5. Nếu đề xuất thay đổi tham số, cần rollout và kiểm chứng những gì?

**Gợi ý trả lời:** Thu thập thuật toán, tham số, phiên bản thư viện, runtime, CPU/RAM, giới hạn container, concurrency và baseline p50/p95/p99. Đo hash generation, verify đơn lẻ, tải đồng thời ổn định, tải đỉnh và tải tăng dần. Theo dõi thời gian verify tách khỏi truy vấn database, CPU throttling, memory peak, queue depth, throughput, timeout và lỗi. Giảm memory cost có thể làm giảm chi phí chống dò đoán ngoại tuyến; cần thử các lựa chọn trong ngưỡng bảo mật được duyệt và xem xét concurrency, capacity, số instance trước. Rollout theo canary, hỗ trợ verify hash cũ/mới, theo dõi metric, đặt điều kiện dừng và xác minh kết quả trước khi mở rộng.

## 14. Checklist hoàn tất một lần review

- [ ] Có lý do và phạm vi review rõ ràng.
- [ ] Baseline ghi đủ thuật toán, tham số, thư viện, runtime và phần cứng.
- [ ] Môi trường đo đại diện cho production hoặc ghi rõ khác biệt.
- [ ] Đã đo riêng hash generation và verify.
- [ ] Đã đo tải đơn lẻ, tải đồng thời và tải đỉnh dự kiến.
- [ ] Có p50, p95, p99, throughput, CPU, RAM và queue.
- [ ] Đã kiểm tra timeout, error rate, throttling và OOM.
- [ ] Đã đánh giá đặc tính tham số theo từng thuật toán.
- [ ] Cấu hình đề xuất đáp ứng yêu cầu bảo mật trước khi tối ưu hiệu năng.
- [ ] Đã xem xét concurrency, rate limit và khả năng chịu tải bất thường.
- [ ] Đã kiểm tra tương thích hash cũ và định dạng mới.
- [ ] Có kế hoạch rollout, canary, điều kiện dừng và rollback.
- [ ] Có người phê duyệt, rủi ro còn lại và ngày review tiếp theo.
- [ ] Bằng chứng không chứa mật khẩu, hash người dùng hoặc secret thật.

Review benchmark là một phần của vận hành an toàn password hashing. Khi điều kiện đo được ghi lại, tải đồng thời được kiểm tra và quyết định dựa trên cả yêu cầu bảo mật lẫn SLO, tổ chức có thể duy trì chi phí KDF phù hợp theo thời gian. Kết quả review cần dẫn đến cấu hình có thể vận hành, có thể quan sát và có kế hoạch nâng cấp hash hiện hữu, thay vì chỉ là một con số thời gian trên máy benchmark.
