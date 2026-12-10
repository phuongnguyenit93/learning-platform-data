# Xác minh biện pháp sửa lỗi bằng cùng điều kiện tái hiện

Một biện pháp sửa lỗi chỉ được xem là có hiệu quả khi lỗi mục tiêu không còn xuất hiện trong điều kiện có thể tái hiện trước đó, đồng thời các chức năng liên quan vẫn hoạt động đúng. Nếu lần kiểm tra sau sửa dùng tải nhẹ hơn, dữ liệu khác, cấu hình khác hoặc môi trường đã thay đổi, kết quả “không còn lỗi” chưa chứng minh bản sửa đã giải quyết nguyên nhân.

Trong kiểm thử độ tin cậy, việc xác minh cần tái sử dụng điều kiện đã làm lỗi xuất hiện: cùng hồ sơ tải, dữ liệu đầu vào, cấu hình, phụ thuộc, thời điểm hoặc trình tự fault injection, thời lượng quan sát và tiêu chí đo. Biến có chủ đích cần thay đổi là phiên bản chứa bản sửa. So sánh trước và sau trong điều kiện tương đương giúp xác định tác động của bản sửa, phát hiện hồi quy và tạo bằng chứng có thể lặp lại.

## 1. Mục tiêu của kiểm tra lại sau sửa lỗi

Khi một lỗi được phát hiện, nhóm thường đã có một kịch bản cho thấy hành vi không mong muốn. Kịch bản đó cần được giữ lại thành phép kiểm tra tái hiện (reproduction test) và dùng lại sau khi sửa.

Việc kiểm tra sau sửa cần trả lời bốn câu hỏi:

1. Lỗi ban đầu có thực sự xuất hiện với phiên bản trước sửa trong điều kiện đã ghi nhận không?
2. Với cùng điều kiện, phiên bản đã sửa có loại bỏ hành vi lỗi theo tiêu chí đã định không?
3. Biện pháp sửa có làm hỏng chức năng, dữ liệu hoặc chỉ số liên quan không?
4. Bằng chứng có đủ để phân biệt tác động của bản sửa với thay đổi ngẫu nhiên ở môi trường hoặc tải không?

Một lần chạy sau sửa không thấy lỗi là tín hiệu ban đầu. Độ tin cậy của kết luận phụ thuộc vào việc tái hiện được lỗi trước sửa, giữ điều kiện so sánh, chạy đủ số lần cần thiết và kiểm tra cả hành vi đúng lẫn tác dụng phụ.

### Phân biệt tái hiện, xác minh bản sửa và hồi quy

| Loại kiểm tra | Câu hỏi chính | Kết quả cần chứng minh |
| --- | --- | --- |
| Tái hiện lỗi | Điều kiện nào làm lỗi xuất hiện? | Phiên bản trước sửa biểu hiện đúng lỗi đã báo cáo |
| Xác minh bản sửa | Bản sửa có giải quyết lỗi trong cùng điều kiện không? | Phiên bản sau sửa không còn vi phạm tiêu chí mục tiêu |
| Kiểm thử hồi quy | Thay đổi có làm hỏng hành vi khác không? | Chức năng và SLI liên quan vẫn đạt |
| Kiểm tra độ bền của bản sửa | Lỗi có quay lại sau thời gian hoặc chu kỳ dài hơn không? | Bản sửa duy trì hiệu quả qua tải, thời gian và các chu kỳ liên quan |

Các loại kiểm tra có liên quan nhưng không thay thế nhau. Một test tái hiện lỗi có thể chứng minh vấn đề đã tồn tại; một test sau sửa có thể chứng minh đường lỗi cụ thể đã được xử lý; kiểm thử hồi quy mở rộng phạm vi để tìm tác động ngoài dự kiến.

## 2. Lưu lại điều kiện tái hiện trước khi sửa

Điều kiện tái hiện phải được ghi khi lỗi còn xuất hiện. Nếu chỉ ghi mô tả chung như “dịch vụ chậm khi tải cao”, nhóm sẽ khó dựng lại đúng tình huống và khó so sánh kết quả.

Một hồ sơ tái hiện nên bao gồm:

- **Phiên bản phần mềm:** commit, build ID, image digest, thư viện và phiên bản runtime.
- **Cấu hình:** config revision, timeout, retry, pool, feature flag, circuit breaker và các giá trị hiệu lực.
- **Môi trường:** loại máy, số instance, vùng, hệ điều hành, container limit, network policy và trạng thái hạ tầng.
- **Dữ liệu:** dataset hoặc snapshot, kích thước, phân bố, trạng thái ban đầu và cách tạo dữ liệu.
- **Hồ sơ tải:** tốc độ request, concurrency, tỷ lệ đọc/ghi, kích thước payload, thời gian ramp-up và thời lượng giữ tải.
- **Phụ thuộc:** phiên bản, độ trễ nền, giới hạn tốc độ, trạng thái replica và lỗi được mô phỏng.
- **Trình tự sự kiện:** thứ tự thao tác, thời điểm fault injection, thời gian chờ và bước khôi phục.
- **Định danh lần chạy:** Run ID, Experiment ID, seed ngẫu nhiên và ID giao dịch mẫu.
- **Tiêu chí lỗi:** chỉ số, ngưỡng, cửa sổ đo và bằng chứng cho thấy lỗi đã xảy ra.

Nên lưu script, dữ liệu thử và cấu hình có thể tái sử dụng cùng checksum hoặc revision ID. Secret không được đưa vào báo cáo; thay bằng tham chiếu an toàn đến secret hoặc mô tả loại credential cần dùng.

Ví dụ, nếu lỗi timeout xuất hiện khi 300 request/giây, concurrency 80, p95 độ trễ database 600 ms và client deadline 2 giây, hãy ghi đầy đủ các điều kiện đó. Chỉ ghi “tải 300 RPS” là chưa đủ vì phân bố request, thời gian giữ tải, số kết nối và độ trễ phụ thuộc cũng có thể quyết định lỗi có xuất hiện hay không.

## 3. Xác định biến cần giữ và biến được phép thay đổi

So sánh trước và sau chỉ có ý nghĩa khi các yếu tố không thuộc bản sửa được giữ tương đương. Cần phân biệt:

- **Biến độc lập chính:** phiên bản phần mềm trước sửa hoặc sau sửa.
- **Biến kiểm soát:** môi trường, cấu hình, dữ liệu, tải, phụ thuộc, thời lượng, công cụ đo và trình tự thao tác.
- **Biến kết quả:** tỷ lệ lỗi, độ trễ, số lần timeout, trạng thái dữ liệu, RTO/RPO hoặc chỉ số liên quan.
- **Biến nhiễu:** thay đổi ngoài kế hoạch như tải nền, autoscaling, cache warm-up, network jitter hoặc một triển khai khác.

| Yếu tố | Cách giữ tương đương | Vì sao quan trọng |
| --- | --- | --- |
| Dữ liệu đầu vào | Dùng cùng snapshot hoặc seed và cùng trạng thái ban đầu | Khác dữ liệu có thể thay đổi đường xử lý và độ phân bố tải |
| Cấu hình | Dùng cùng config revision và feature flags, trừ thay đổi bắt buộc của bản sửa | Tránh quy kết tác động của cấu hình cho code |
| Tải | Giữ cùng tốc độ, concurrency, payload và thời lượng | Tải nhẹ hơn có thể che lỗi |
| Phụ thuộc | Dùng cùng phiên bản, độ trễ hoặc fault profile | Thay đổi phụ thuộc có thể làm lỗi biến mất độc lập với bản sửa |
| Hạ tầng | Giữ số instance, tài nguyên, vùng và giới hạn tương đương | Năng lực khác nhau làm kết quả không so sánh được |
| Đo lường | Giữ cùng metric, sampling, clock và cách tính | Thay nguồn đo có thể tạo ra khác biệt giả |
| Trình tự | Lặp lại cùng bước và thời điểm tạo lỗi | Lỗi phụ thuộc thứ tự hoặc trạng thái có thể không tái hiện |

Không thể giữ nguyên mọi thứ tuyệt đối vì bản sửa thường cần build mới hoặc thay đổi schema. Hãy ghi rõ khác biệt bắt buộc và lý do. Nếu bản sửa bao gồm cả thay đổi code lẫn cấu hình, kết luận chỉ áp dụng cho gói thay đổi đó; không thể khẳng định riêng code là nguyên nhân cải thiện.

## 4. Xây dựng phép so sánh trước và sau

Một quy trình so sánh cơ bản:

1. Chọn kịch bản đã tái hiện được lỗi và xác nhận tiêu chí lỗi vẫn phù hợp.
2. Khôi phục môi trường về cùng trạng thái ban đầu trước mỗi lần chạy.
3. Chạy phiên bản trước sửa để xác nhận lỗi xuất hiện trong điều kiện thử hiện tại.
4. Ghi đầy đủ metric, log, trace, trạng thái dữ liệu và mốc thời gian.
5. Triển khai phiên bản sau sửa trong cùng môi trường và cùng cấu hình kiểm soát.
6. Khôi phục lại cùng dữ liệu và trạng thái ban đầu; chạy lại chính kịch bản với cùng hồ sơ tải và fault profile.
7. So sánh chỉ số mục tiêu và các chỉ số bảo vệ, không chỉ so sánh một log lỗi.
8. Lặp lại đủ số lần để đánh giá biến thiên và kiểm tra kết quả có ổn định không.

Khi có thể, dùng hai môi trường tương đương hoặc snapshot có thể khôi phục để tránh trạng thái của lần chạy trước ảnh hưởng lần sau. Nếu phải chạy tuần tự trên cùng môi trường, cần xóa dữ liệu tạm, làm sạch queue, khôi phục cache hoặc đặt lại trạng thái cần thiết theo một quy trình có thể xác minh.

Một lần chạy trước sửa không tái hiện được lỗi có nghĩa là phép so sánh hiện tại chưa có baseline đáng tin. Không nên tiếp tục rồi kết luận bản sửa thành công chỉ vì lần chạy sau cũng không thấy lỗi. Cần tìm nguyên nhân điều kiện tái hiện đã thay đổi hoặc thiết kế lại kịch bản.

### Ví dụ bảng so sánh

| Chỉ số | Trước sửa | Sau sửa | Tiêu chí |
| --- | ---: | ---: | --- |
| Tỷ lệ timeout | Ghi kết quả đo | Ghi kết quả đo | Không vượt ngưỡng đã định |
| p95 độ trễ | Ghi kết quả đo | Ghi kết quả đo | Trong SLO |
| Số giao dịch trùng | Ghi kết quả đối soát | Ghi kết quả đối soát | Bằng 0 nếu nghiệp vụ yêu cầu |
| Throughput | Ghi kết quả đo | Ghi kết quả đo | Không suy giảm ngoài biên cho phép |
| CPU và bộ nhớ | Ghi theo cùng cửa sổ | Ghi theo cùng cửa sổ | Không tạo mức tiêu thụ bất thường |

Không điền số liệu ước đoán vào bảng. Ghi rõ đơn vị, cửa sổ, mẫu số và nguồn của từng giá trị.

## 5. Chọn tiêu chí chứng minh bản sửa hiệu quả

Tiêu chí cần bao gồm cả việc lỗi mục tiêu biến mất và các thuộc tính liên quan vẫn đúng.

### Tiêu chí chính

Đây là chỉ số gắn trực tiếp với lỗi đã báo cáo. Ví dụ:

- Tỷ lệ timeout giảm xuống dưới ngưỡng trong cùng hồ sơ tải.
- Circuit breaker mở trong thời gian mục tiêu khi phụ thuộc lỗi.
- Request đang xử lý được drain đúng thời hạn khi shutdown.
- Không mất message đã nhận hoặc tạo tác dụng nghiệp vụ trùng.
- RTO/RPO đạt mục tiêu sau khi sửa quy trình phục hồi.

### Tiêu chí bảo vệ

Một bản sửa có thể loại bỏ lỗi bằng cách làm giảm chức năng hoặc chuyển lỗi sang nơi khác. Vì vậy cần đo thêm:

- Throughput và độ trễ của các request bình thường.
- CPU, bộ nhớ, connection pool, queue depth và retry rate.
- Tính toàn vẹn dữ liệu và các bất biến nghiệp vụ.
- Hành vi fallback, lỗi trả về và khả năng retry của client.
- Tác động đến endpoint, tenant hoặc nhóm request không nằm trong lỗi ban đầu.

Ví dụ, một bản sửa timeout có thể làm số request treo giảm nhưng trả lỗi nhanh hơn cho mọi request chậm. Nếu chỉ đo số request treo, bản sửa có vẻ tốt; nếu đo thêm tỷ lệ thành công đúng hạn, có thể thấy trải nghiệm người dùng không cải thiện.

### Tiêu chí ổn định

Với lỗi tích lũy hoặc lỗi chỉ xuất hiện theo chu kỳ, cần chạy đủ lâu để kiểm tra:

- Tài nguyên có tăng dần sau mỗi chu kỳ không.
- Hàng đợi có được xử lý hết sau khi lỗi kết thúc không.
- Cache, token, lease hoặc connection có hoạt động đúng sau khi hết hạn/gia hạn không.
- Lỗi có quay lại sau nhiều lần retry, reconnect hoặc failover không.

## 6. Kiểm soát tính ngẫu nhiên và biến thiên giữa các lần chạy

Một số lỗi không xuất hiện ở mọi lần chạy. Ví dụ, race condition phụ thuộc lịch thread, timeout phụ thuộc network jitter hoặc lỗi replica chỉ xuất hiện khi có một trình tự ghi cụ thể. Khi đó, một lần chạy thành công không đủ để chứng minh bản sửa đã giải quyết lỗi.

Các cách tăng độ tin cậy:

- Lặp lại cùng kịch bản nhiều lần với cùng seed để kiểm tra khả năng tái lập.
- Sau đó dùng một tập seed khác có kiểm soát để kiểm tra độ nhạy với thứ tự hoặc dữ liệu.
- Ghi lại số lần lỗi xuất hiện trên tổng số lần chạy, thay vì chỉ ghi pass/fail cuối cùng.
- So sánh phân bố latency và error rate, không chỉ so sánh một giá trị trung bình.
- Kiểm tra tải nền và tài nguyên generator để phát hiện nút thắt ngoài hệ thống đích.
- Dùng cùng khoảng warm-up và trạng thái cache giữa các lần chạy.

Với lỗi hiếm, có thể cần nhiều lần lặp hoặc fault injection để kích hoạt đúng điều kiện. Số lần chạy nên dựa trên tần suất quan sát được, mức rủi ro và độ tin cậy mong muốn. Nếu không tái hiện được lỗi trước sửa trong các lần chạy kiểm soát, không có cơ sở mạnh để quy sự biến mất của lỗi cho bản sửa.

Nếu so sánh hai phiên bản theo thứ tự thời gian, tải nền hoặc trạng thái hạ tầng có thể thay đổi giữa các lần. Khi có thể, dùng môi trường song song tương đương hoặc chạy các lượt đối chứng theo thứ tự được kiểm soát. Ghi lại mọi khác biệt và không loại bỏ kết quả bất lợi nếu không có lý do kỹ thuật được chứng minh.

## 7. Ví dụ: xác minh sửa lỗi timeout khi phụ thuộc chậm

Giả sử một API đặt hàng đôi khi timeout khi database phản hồi chậm. Điều tra cho thấy retry không giới hạn giữ connection và làm tăng số request đang chờ.

**Điều kiện tái hiện trước sửa:**

- Cùng image và cấu hình của phiên bản lỗi.
- Dataset có kích thước và phân bố cố định.
- Tải 250 request/giây, concurrency 60, giữ trong 20 phút sau warm-up.
- Database thử nghiệm được tạo độ trễ bổ sung theo profile đã lưu.
- Client deadline, timeout database và metric được ghi rõ.
- Lỗi mục tiêu là tỷ lệ timeout vượt ngưỡng, connection pool cạn hoặc p95 vượt SLO.

**Biện pháp sửa:** giới hạn số lần retry, áp dụng backoff và bảo đảm tổng thời gian retry nằm trong deadline của request.

**Xác minh sau sửa:**

1. Dùng lại dataset, config, tải và fault profile.
2. Chạy phiên bản trước sửa để xác nhận lỗi vẫn xuất hiện.
3. Chạy phiên bản sau sửa trong trạng thái ban đầu tương đương.
4. So sánh timeout, p95/p99, số lần retry, pool utilization và throughput.
5. Đối soát số đơn hàng để bảo đảm không mất hoặc tạo trùng giao dịch.
6. Kết thúc fault injection, giảm tải và xác minh backlog trở về mức nền.

Nếu timeout giảm nhưng số đơn hàng trùng tăng, bản sửa chưa đạt. Nếu cả timeout và pool utilization giảm, throughput giữ trong ngưỡng, dữ liệu đúng và kết quả lặp lại ổn định, có bằng chứng tốt hơn cho thấy biện pháp sửa hiệu quả trong điều kiện đã thử.

## 8. Ví dụ: xác minh sửa lỗi failover hoặc phục hồi

Giả sử khi một node database dừng, ứng dụng chuyển sang replica nhưng một số request ghi bị mất kết quả hoặc tạo bản ghi trùng.

Hồ sơ tái hiện cần ghi:

- Số node, topology, vai trò primary/replica và replication lag ban đầu.
- Tốc độ đọc/ghi, số giao dịch đồng thời và loại giao dịch.
- Cách dừng node, thời điểm tạo lỗi và thời gian duy trì lỗi.
- Client timeout, retry policy, idempotency key và cơ chế chọn primary.
- Tiêu chí RTO/RPO, số giao dịch xác nhận và các bất biến cần kiểm tra.

Sau khi sửa, lặp lại cùng topology, dữ liệu, tải và thời điểm dừng node. Xác minh thời gian phát hiện, chuyển vai trò, request thành công, giao dịch chưa xác định, dữ liệu mất/trùng và thời điểm dịch vụ trở lại tiêu chí. Nếu bản sửa thay đổi topology hoặc cấu hình failover bắt buộc, ghi đó là một phần của gói thay đổi và kiểm tra tương thích.

Không chỉ kiểm tra dashboard báo replica healthy. Phải đọc lại các giao dịch mẫu, đối soát dữ liệu và xác minh quyền ghi duy nhất để loại trừ split-brain.

## 9. Phân biệt bản sửa hiệu quả với việc lỗi bị che khuất

Một số thay đổi có thể làm lỗi không còn xuất hiện trong kịch bản ban đầu nhưng không xử lý nguyên nhân:

- Giảm tải hoặc tắt chức năng tạo ra lỗi.
- Tăng timeout đến mức request không báo lỗi trong thời gian quan sát nhưng tài nguyên bị giữ lâu hơn.
- Bỏ qua hoặc loại các request lỗi khỏi mẫu số SLI.
- Tăng retry khiến lỗi tạm thời ít thấy nhưng tạo tải khuếch đại.
- Thêm fallback trả kết quả mặc định không phản ánh dữ liệu thật.
- Giảm mức log/metric khiến lỗi không còn được ghi nhận.
- Thay đổi test data hoặc seed khiến đường lỗi không còn được kích hoạt.

Để phát hiện, hãy so sánh cả hành vi người dùng, dữ liệu và tài nguyên. Kiểm tra rằng test vẫn có khả năng phát hiện lỗi bằng cách chạy đối chứng với phiên bản trước sửa trong cùng điều kiện. Giữ một negative control phù hợp khi có thể: kịch bản không liên quan đến bản sửa phải tiếp tục cho kết quả như dự kiến.

Nếu bản sửa thay đổi tiêu chí hoặc cách đo, phải ghi phiên bản tiêu chí và giải thích tác động. Không sửa ngưỡng sau khi xem kết quả chỉ để chuyển trạng thái từ fail sang pass.

## 10. Khi không thể tái hiện lại lỗi trước sửa

Đôi khi lỗi ban đầu không còn xuất hiện ngay cả với phiên bản cũ. Có thể do dữ liệu, trạng thái phụ thuộc, thời điểm, seed, tải nền hoặc môi trường đã thay đổi. Trong trường hợp này:

1. Kiểm tra config revision, image/build, dữ liệu và trạng thái ban đầu có đúng không.
2. Kiểm tra generator có tạo đủ tải và giữ đúng profile không.
3. Kiểm tra fault injector đã áp dụng đúng target, cường độ và thời lượng không.
4. Kiểm tra metric/log có độ phủ và timestamp hợp lệ không.
5. So sánh hạ tầng, phiên bản phụ thuộc, cache, replica và các tác vụ nền.
6. Tìm điều kiện kích hoạt còn thiếu từ timeline hoặc bằng chứng lỗi cũ.
7. Khôi phục lại điều kiện hoặc thiết kế một kịch bản xác định hơn.

Nếu vẫn không thể tái hiện, kết luận xác minh bản sửa là **chưa đủ bằng chứng (inconclusive)** đối với lỗi đó. Có thể báo cáo các kiểm tra khác đã đạt, nhưng không tuyên bố nguyên nhân đã được khắc phục chỉ vì lỗi không xuất hiện.

## 11. Kiểm tra phạm vi hồi quy

Biện pháp sửa thường tác động đến nhiều đường xử lý hơn lỗi ban đầu. Phạm vi hồi quy nên được chọn từ nguyên nhân gốc, thành phần được sửa và các hợp đồng liên quan.

Ví dụ:

- Sửa retry cần kiểm tra timeout, idempotency, circuit breaker, rate limit và tải phụ thuộc.
- Sửa connection pool cần kiểm tra reconnect, graceful shutdown, pool exhaustion và hiệu năng dưới tải.
- Sửa logic failover cần kiểm tra replica lag, quyền ghi, consistency, RTO/RPO và khôi phục node cũ.
- Sửa xử lý queue cần kiểm tra ack/nack, retry, dead-letter, deduplication và backlog.
- Sửa config reload cần kiểm tra giá trị mặc định, reload lỗi, last-known-good và các instance chưa đồng bộ.

Kiểm tra hồi quy có thể gồm unit/integration test cho logic cụ thể, test đầu cuối cho luồng nghiệp vụ và soak/fault test cho hành vi phụ thuộc thời gian. Không cần chạy mọi bài kiểm thử dài hạn cho mọi thay đổi nhỏ, nhưng các rủi ro trực tiếp từ bản sửa phải được bao phủ.

## 12. Đánh giá kết quả và quyết định

Kết quả nên được phân loại theo tiêu chí đã xác định trước:

| Kết quả | Điều kiện | Hành động |
| --- | --- | --- |
| PASS | Lỗi tái hiện ở bản trước sửa; bản sau sửa không vi phạm tiêu chí; hồi quy bắt buộc đạt; bằng chứng đủ | Ghi nhận bản sửa hiệu quả trong phạm vi đã kiểm tra |
| FAIL | Bản sau sửa vẫn tái hiện lỗi hoặc vi phạm tiêu chí chính/bảo vệ | Giữ bằng chứng, phân tích nguyên nhân và tiếp tục sửa |
| INCONCLUSIVE | Không tái hiện được baseline, điều kiện khác biệt hoặc bằng chứng thiếu | Khôi phục điều kiện, cải thiện instrumentation hoặc chạy lại |
| BLOCKED | Không thể tạo môi trường, dữ liệu, quyền hoặc phụ thuộc theo kế hoạch | Ghi precondition chưa đạt và sắp xếp lại lần chạy |

Một bản sửa có thể pass ở kịch bản cụ thể nhưng chưa được chứng minh cho mọi tải hoặc mọi môi trường. Phạm vi kết luận phải tương ứng với những điều kiện đã kiểm tra. Ví dụ, nếu chỉ kiểm tra ở 250 request/giây, không nên tuyên bố đã xác minh ở 1.000 request/giây.

## 13. Bằng chứng cần lưu

Mỗi lần xác minh nên lưu:

- Mã lỗi/ticket và mô tả hành vi ban đầu.
- Run ID, phiên bản trước sửa và sau sửa, commit/build/image digest.
- Config revision, môi trường, hạ tầng và phiên bản phụ thuộc.
- Dataset/snapshot, seed, hồ sơ tải và script tái hiện.
- Fault profile, thời điểm bắt đầu/kết thúc và trạng thái phục hồi.
- Tiêu chí, ngưỡng, cửa sổ đo và cách tính chỉ số.
- Metric trước/sau, log, trace, timeline và các ID tương quan.
- Kết quả kiểm tra dữ liệu, giao dịch, queue và bất biến nghiệp vụ.
- Số lần chạy, số lần lỗi xuất hiện và mọi lần chạy không hợp lệ.
- Khác biệt ngoài kế hoạch, giới hạn và lý do kết luận.
- Hành động tiếp theo, chủ sở hữu và tiêu chí xác minh còn lại.

Nên lưu bằng chứng gốc của cả bản trước sửa và sau sửa. Không ghi đè kết quả cũ bằng lần chạy mới; dùng Run ID và version để liên kết. Báo cáo cần đủ thông tin để một người khác dựng lại điều kiện và kiểm tra phép so sánh.

## 14. Checklist xác minh biện pháp sửa lỗi

- [ ] Lỗi ban đầu có kịch bản tái hiện và tiêu chí đo rõ ràng.
- [ ] Phiên bản trước sửa tái hiện lỗi trong lần đối chứng hiện tại.
- [ ] Dữ liệu, tải, cấu hình, phụ thuộc, hạ tầng và thời lượng được giữ tương đương.
- [ ] Khác biệt bắt buộc do bản sửa được ghi rõ.
- [ ] Phiên bản sau sửa chạy cùng kịch bản và cùng điều kiện kiểm soát.
- [ ] Chỉ số chính chứng minh lỗi mục tiêu không còn vi phạm tiêu chí.
- [ ] Chỉ số bảo vệ, dữ liệu và chức năng liên quan không suy giảm ngoài giới hạn.
- [ ] Đã lặp đủ số lần phù hợp với mức biến thiên và rủi ro.
- [ ] Fault injection, load generator và telemetry được xác minh hoạt động đúng.
- [ ] Kiểm thử hồi quy bao phủ các đường xử lý chịu ảnh hưởng từ bản sửa.
- [ ] Nếu baseline không tái hiện hoặc bằng chứng thiếu, kết luận được ghi INCONCLUSIVE.
- [ ] Bằng chứng trước/sau, Run ID và phiên bản được lưu để tái lập.

Xác minh bản sửa bằng cùng điều kiện tái hiện giúp biến một kết luận “có vẻ đã hết lỗi” thành bằng chứng có thể kiểm tra. Khi baseline được tái hiện, biến kiểm soát được giữ tương đương, tiêu chí chính và tiêu chí bảo vệ được đo cùng nhau, nhóm có thể đánh giá đúng hiệu quả của biện pháp sửa và phát hiện sớm hồi quy hoặc giới hạn chưa được kiểm chứng.
