# Những điều một thử nghiệm không gặp lỗi có thể và chưa thể chứng minh

Một lần chạy thử nghiệm không ghi nhận lỗi là một kết quả tốt, nhưng ý nghĩa của nó có giới hạn. Kết quả đó cho biết hệ thống đã hoạt động như thế nào trong một cấu hình, tải, khoảng thời gian và tập điều kiện cụ thể. Nó không tự động chứng minh rằng hệ thống sẽ luôn ổn định, chịu được mọi sự cố hoặc đáp ứng SLO trong mọi hoàn cảnh.

Trong kiểm thử độ tin cậy, điều quan trọng là diễn đạt kết luận đúng với bằng chứng. Ta cần biết đã quan sát điều gì, điều kiện nào đã được kiểm tra, phép đo nào có thể phát hiện lỗi và những tình huống nào vẫn chưa được thử. Bài học này giúp phân biệt một lần chạy “không thấy lỗi” với bằng chứng đủ mạnh về khả năng vận hành, chịu lỗi và phục hồi của dịch vụ.

## 1. Kết quả “không lỗi” luôn gắn với phạm vi thử nghiệm

Một kết quả kiểm thử chỉ có ý nghĩa khi đặt trong bối cảnh của lần chạy. Ít nhất cần ghi nhận:

- **Phiên bản:** mã nguồn, cấu hình, schema dữ liệu và các thành phần phụ thuộc đã dùng.
- **Môi trường:** hạ tầng, vùng triển khai, số lượng instance, cấu hình mạng và dữ liệu thử.
- **Tải:** lưu lượng, phân bố request, kích thước dữ liệu, mức đồng thời và cách tải tăng hoặc giảm.
- **Thời lượng:** thời điểm bắt đầu, thời điểm kết thúc và các chu kỳ đã đi qua.
- **Điều kiện lỗi:** dependency nào khỏe, dependency nào bị làm chậm hoặc ngắt, sự cố nào được chủ động tạo ra.
- **Phép đo và tiêu chí:** SLI, ngưỡng cảnh báo, assertion, log, trace và kiểm tra dữ liệu nào được dùng để phát hiện lỗi.

Vì vậy, câu kết luận “hệ thống không có lỗi” quá rộng nếu đứng một mình. Một phát biểu có thể kiểm chứng hơn là:

> Với phiên bản và cấu hình đã ghi nhận, hệ thống xử lý tải 500 request/giây trong 60 phút tại môi trường thử nghiệm. Không có request lỗi được bộ kiểm tra ghi nhận; p99 latency và tỷ lệ thành công nằm trong ngưỡng đã đặt. Lần chạy không tạo sự cố cho cơ sở dữ liệu hoặc mạng, nên chưa cung cấp bằng chứng về failover và phục hồi.

Phát biểu này cho người đọc biết chính xác điều gì đã được quan sát và điều gì còn bỏ ngỏ.

## 2. Một lần chạy không ghi nhận lỗi có thể chứng minh điều gì?

Nếu phép đo và bộ kiểm tra hoạt động đúng, kết quả không lỗi có thể hỗ trợ một số kết luận giới hạn:

1. **Các luồng đã chạy hoạt động trong điều kiện được thử.** Những request, tác vụ nền hoặc thao tác dữ liệu nằm trong kịch bản đã hoàn thành theo các assertion được định nghĩa.
2. **Các SLI được đo đạt ngưỡng trong khoảng thời gian đó.** Ví dụ: tỷ lệ request thành công, p95 hoặc p99 latency, throughput, độ sâu hàng đợi và mức sử dụng tài nguyên đều nằm trong giới hạn.
3. **Hệ thống chịu được mức tải đã tạo ra.** Nếu tải đủ đại diện và được đo đúng, ta có bằng chứng về hành vi tại mức tải, kiểu request và thời lượng đã thử.
4. **Các cơ chế quan sát có thể phát hiện những lỗi thuộc phạm vi kiểm tra.** Điều này chỉ đúng khi đã xác minh rằng metric, log, trace và assertion thực sự nhận ra các tình huống lỗi mẫu.
5. **Một cơ chế chịu lỗi hoạt động trong tình huống đã được kích hoạt.** Chẳng hạn, nếu đã chủ động dừng một instance, xác nhận traffic chuyển sang instance còn lại và kiểm tra SLI trong quá trình chuyển đổi, kết quả có thể hỗ trợ kết luận về tình huống failover đó.

Điểm cuối cần được phân biệt rõ: chỉ quan sát hệ thống chạy bình thường không chứng minh rằng cơ chế failover hoạt động. Muốn kết luận về một cơ chế, thử nghiệm phải thực sự kích hoạt cơ chế ấy và xác minh kết quả của nó.

## 3. Một lần chạy không lỗi chưa thể chứng minh điều gì?

### 3.1. Không chứng minh hệ thống không bao giờ gặp lỗi

Không thể thử mọi tổ hợp tải, dữ liệu, thứ tự sự kiện, cấu hình và sự cố có thể xảy ra. Một lỗi hiếm có thể chỉ xuất hiện khi nhiều điều kiện cùng hội tụ, ví dụ một request đến đúng lúc node đổi vai trò, hàng đợi gần đầy và dependency đang phản hồi chậm.

Một kịch bản không đi qua điều kiện kích hoạt lỗi thì không thể dùng để loại trừ lỗi đó.

### 3.2. Không tự chứng minh SLO trong toàn bộ kỳ đo

SLI là chỉ số đo hành vi dịch vụ, chẳng hạn tỷ lệ request thành công hoặc latency. SLO là mục tiêu đặt cho một SLI trong một cửa sổ thời gian xác định. Một thử nghiệm kéo dài vài giờ có thể kiểm tra năng lực và giả định vận hành, nhưng không tự chứng minh một SLO theo tháng nếu phạm vi, lưu lượng và thời gian quan sát không tương đương.

Ví dụ, SLO có thể yêu cầu 99,9% request thành công trong cửa sổ 30 ngày. Một lần chạy 30 phút không có request lỗi chỉ cho biết không quan sát thấy lỗi trong 30 phút đó. Nó không thay thế phép đo SLI liên tục trong cửa sổ 30 ngày. Khi đánh giá, cần xem cả tỷ lệ lỗi, tổng số sự kiện đủ điều kiện, cách loại trừ traffic, cửa sổ đo và error budget.

### 3.3. Không chứng minh khả năng chịu lỗi nếu chưa tạo lỗi

Nếu database, cache, message broker và các dịch vụ bên ngoài đều khỏe trong suốt lần chạy, kết quả chưa cho biết hệ thống phản ứng ra sao khi một dependency mất kết nối, tăng latency, trả lỗi hoặc giới hạn tốc độ.

Tương tự, chạy nhiều instance không đủ để chứng minh failover. Cần chủ động làm một instance hoặc một vùng không còn phục vụ, sau đó xác minh traffic được chuyển, request đang xử lý được giải quyết ra sao và hệ thống có trở lại trạng thái ổn định hay không.

### 3.4. Không chứng minh dữ liệu nhất quán hoặc bền vững nếu chỉ kiểm tra phản hồi

Một API có thể trả HTTP 200 nhưng vẫn ghi dữ liệu thiếu, ghi trùng hoặc cập nhật sai thứ tự. Một request được xác nhận thành công cũng có thể bị mất sau sự cố nếu dữ liệu chưa được lưu bền vững theo cam kết.

Muốn kết luận về dữ liệu, cần kiểm tra trạng thái sau khi ghi và sau khi phục hồi: số bản ghi, khóa định danh, quan hệ giữa các bảng, thứ tự sự kiện, tính idempotent, bản ghi trùng, bản ghi thiếu và các giao dịch đã được xác nhận thành công. Với hệ thống bất đồng bộ, cần xác định rõ thời điểm dữ liệu phải hội tụ và điều kiện nào được xem là nhất quán.

### 3.5. Không chứng minh khả năng chạy dài hạn nếu thời lượng quá ngắn

Một bài kiểm tra ngắn có thể bỏ qua các vấn đề tích lũy theo thời gian như rò rỉ bộ nhớ, file descriptor không được giải phóng, hàng đợi tăng dần, connection pool cạn, log hoặc dữ liệu tạm chiếm hết dung lượng, tác vụ định kỳ chạy sai và suy giảm hiệu năng sau nhiều chu kỳ.

Thời lượng phù hợp phụ thuộc vào đặc tính hệ thống. Cần bao phủ các chu kỳ quan trọng như tác vụ theo giờ, batch theo ngày, vòng đời token, luân chuyển log hoặc thời điểm tăng tải. Chạy lâu hơn nhưng không theo dõi các chỉ số tích lũy vẫn có thể bỏ sót vấn đề.

### 3.6. Không chứng minh RTO/RPO nếu chưa thực hiện phục hồi

RTO (Recovery Time Objective) là mục tiêu về thời gian khôi phục dịch vụ sau gián đoạn. RPO (Recovery Point Objective) là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng khoảng thời gian dữ liệu.

Nếu thử nghiệm không tạo sự cố và không thực hiện quy trình phục hồi, ta chưa có số đo thực tế cho hai mục tiêu này. Thời điểm tiến trình khởi động lại cũng không nhất thiết là thời điểm dịch vụ đã phục hồi: hệ thống chỉ nên được xem là phục hồi khi đáp ứng lại tiêu chí phục vụ đã thống nhất và các kiểm tra dữ liệu cần thiết đã hoàn tất.

## 4. Vì sao không quan sát thấy lỗi vẫn chưa có nghĩa xác suất lỗi bằng không?

Có thể dùng một mô hình thống kê đơn giản để hiểu giới hạn của số lần thử. Giả sử mỗi cơ hội xảy ra lỗi là độc lập, có cùng xác suất lỗi và bộ kiểm tra phát hiện được mọi lỗi thuộc loại đang xét. Nếu thử n lần mà không gặp lỗi, một quy tắc gần đúng thường dùng là cận trên 95% cho xác suất lỗi vào khoảng 3/n.

Ví dụ:

| Số cơ hội thử độc lập | Không ghi nhận lỗi | Cận trên gần đúng 95% |
|---:|---:|---:|
| 100 | 0 | 3% |
| 1.000 | 0 | 0,3% |
| 100.000 | 0 | 0,003% |

Đây là cách diễn giải thống kê cho một loại sự kiện trong các giả định đã nêu, không phải dự báo trực tiếp tỷ lệ lỗi của toàn bộ dịch vụ. Request thực tế thường có tương quan: nhiều request dùng chung một node, một kết nối database, một phiên bản cấu hình hoặc cùng một đợt tăng tải. Khi đó, 100.000 request không nhất thiết tương đương 100.000 cơ hội độc lập.

Kết quả cũng phụ thuộc vào khả năng phát hiện lỗi. Nếu assertion chỉ kiểm tra mã HTTP mà không kiểm tra dữ liệu sau ghi, lỗi mất dữ liệu có thể xảy ra mà lần chạy vẫn được báo là thành công. Số lượng mẫu lớn không bù được một phép đo sai hoặc một loại lỗi chưa được quan sát.

Do đó, khi dùng số liệu không lỗi, hãy nêu rõ đơn vị đếm, giả định độc lập, cách chọn mẫu và phạm vi lỗi mà phép đo có thể phát hiện.

## 5. Mỗi loại thử nghiệm tạo ra một loại bằng chứng

| Loại thử nghiệm | Bằng chứng có thể thu được | Điều vẫn chưa được chứng minh nếu thiếu bước bổ sung |
|---|---|---|
| Kiểm thử tải và hiệu năng | Throughput, latency, tỷ lệ lỗi và mức sử dụng tài nguyên tại các mức tải đã chạy | Khả năng chịu tải vượt ngưỡng, hành vi khi quá tải kéo dài hoặc khi dependency suy giảm |
| Kiểm thử chạy dài hạn | Xu hướng tài nguyên, độ ổn định và vấn đề tích lũy qua các chu kỳ đã quan sát | Độ ổn định trong mọi mùa vụ, mọi chu kỳ hoặc mọi cấu hình |
| Fault injection | Phản ứng với loại lỗi được chủ động tạo ra, như timeout, mất kết nối hoặc dừng instance | Phản ứng với các lỗi chưa tạo, lỗi kết hợp hoặc phạm vi ảnh hưởng lớn hơn |
| Kiểm thử failover | Khả năng chuyển traffic hoặc vai trò trong tình huống failover cụ thể | Phục hồi dữ liệu, tính đúng đắn của mọi giao dịch đang chạy hoặc failover ở vùng khác |
| Kiểm tra nhất quán dữ liệu | Mức độ đầy đủ, duy nhất, đúng thứ tự và khả năng đối soát của dữ liệu được kiểm tra | Tính bền vững trong mọi kiểu sự cố hoặc với dữ liệu chưa nằm trong tập kiểm tra |
| Diễn tập phục hồi | Thời gian phục hồi đo được và điểm dữ liệu khôi phục trong kịch bản đã chạy | RTO/RPO cho mọi thảm họa, vùng triển khai hoặc quy trình khôi phục khác |

Các loại thử nghiệm bổ trợ cho nhau. Một bài kiểm tra tải không thay thế fault injection; một bài kiểm tra failover không thay thế đối soát dữ liệu; và một lần phục hồi thành công không tự chứng minh SLO trong vận hành thường ngày.

## 6. Thiết kế thử nghiệm để kết luận có giá trị

### Bước 1: Viết câu hỏi và giả thuyết có thể kiểm chứng

Tránh mục tiêu chung chung như “xác nhận hệ thống ổn định”. Hãy mô tả hành vi cần xác minh, điều kiện kích hoạt và kết quả mong đợi.

Ví dụ:

- Khi một instance ứng dụng dừng đột ngột, traffic được chuyển sang instance khỏe trong vòng 60 giây.
- Khi database tăng latency, tỷ lệ request lỗi không vượt ngưỡng thử nghiệm và hàng đợi không tăng liên tục.
- Sau khi khôi phục từ backup, các giao dịch đã xác nhận thành công có thể được đối soát và mức mất dữ liệu nằm trong RPO đã đặt.

### Bước 2: Chọn SLI, SLO và ngưỡng của lần thử

Chọn chỉ số phản ánh trải nghiệm và trạng thái nội bộ. Một tập đo có thể gồm:

- Tỷ lệ request thành công và tỷ lệ lỗi theo loại.
- p50, p95, p99 latency, kèm thời gian timeout.
- Throughput, số request đồng thời và độ sâu hàng đợi.
- CPU, memory, disk I/O, network, số kết nối và trạng thái connection pool.
- Tỷ lệ retry, số lần circuit breaker mở và thời gian dependency không sẵn sàng.
- Số bản ghi được tạo, cập nhật, xác nhận, đối soát và phát hiện trùng hoặc thiếu.

Phải xác định cửa sổ đo và ngưỡng trước khi chạy. Một SLI trung bình có thể che khuất các đợt latency rất cao; vì vậy nên xem phân vị và biểu đồ theo thời gian, không chỉ nhìn một con số tổng hợp cuối bài.

### Bước 3: Tạo tải gần với hành vi thực tế

Mô tả phân bố request, tỷ lệ đọc/ghi, kích thước payload, số người dùng đồng thời, thời điểm tăng tải và thời gian giữ tải. Bao gồm cả tải nền và đỉnh tải nếu chúng có ý nghĩa với dịch vụ.

Kịch bản quá tải nên tăng tải có kiểm soát để tìm điểm bão hòa. Quan sát cách hệ thống từ chối hoặc xếp hàng công việc, giới hạn retry, bảo vệ dependency và phục hồi sau khi tải giảm. Một hệ thống không báo lỗi trong thời gian ngắn ở tải thấp chưa cung cấp bằng chứng về hành vi khi quá tải.

### Bước 4: Chọn lỗi cần chủ động tạo

Lập danh sách dependency và kiểu lỗi có thể ảnh hưởng đến dịch vụ. Tùy kiến trúc, có thể kiểm tra timeout, mất kết nối, tăng độ trễ, phản hồi lỗi, giới hạn tốc độ, dừng tiến trình, mất node hoặc chuyển vùng.

Với từng lỗi, xác định:

- Thành phần và phạm vi bị tác động.
- Cách tạo lỗi và cách xác nhận lỗi thực sự đã xảy ra.
- Hành vi mong đợi của ứng dụng: retry, timeout, circuit breaker, fallback hoặc failover.
- SLI cần theo dõi trong khi lỗi diễn ra.
- Điều kiện dừng thử nghiệm và cách đưa hệ thống về trạng thái bình thường.

Nếu chỉ tạo lỗi nhưng không xác nhận mức độ lỗi đã đạt đến thành phần cần thử, kết quả có thể không có giá trị. Ví dụ, làm chậm một proxy không chứng minh ứng dụng đã xử lý đúng timeout của database nếu request chưa bao giờ đi đến database.

### Bước 5: Kiểm tra dữ liệu trước, trong và sau sự cố

Với thao tác ghi, lưu lại tập giao dịch có định danh để có thể đối chiếu. Kiểm tra các trường hợp:

- Một giao dịch được gửi lại do client timeout có tạo bản ghi trùng hay không.
- Giao dịch đã được xác nhận có còn tồn tại sau failover hoặc phục hồi hay không.
- Sự kiện có bị mất, phát lại hoặc xử lý sai thứ tự hay không.
- Dữ liệu cuối cùng có hội tụ theo quy tắc nhất quán đã thiết kế hay không.
- Các bản ghi liên quan có giữ được ràng buộc và quan hệ sau phục hồi hay không.

Phân biệt rõ giao dịch đã được xác nhận, đang xử lý và chưa được xác nhận tại thời điểm xảy ra sự cố. Chính sách xử lý ba nhóm này có thể khác nhau và cần được phản ánh trong tiêu chí kiểm thử.

### Bước 6: Đo phục hồi theo tiêu chí dịch vụ

Ghi lại mốc bắt đầu gián đoạn, thời điểm phát hiện, thời điểm bắt đầu khôi phục, thời điểm traffic trở lại và thời điểm dịch vụ đáp ứng đầy đủ tiêu chí. RTO nên được tính đến khi dịch vụ thực sự đạt lại mức phục vụ đã thống nhất.

Để đánh giá RPO, xác định điểm dữ liệu mới nhất có thể khôi phục và so sánh với các giao dịch đã được xác nhận trước sự cố. Ghi rõ dữ liệu nào bị mất, dữ liệu nào được phát lại và kết quả đối soát. Không suy ra RPO chỉ từ thời gian hoàn tất thao tác restore.

### Bước 7: Lưu bằng chứng đủ để người khác kiểm tra lại

Một báo cáo có thể tái kiểm chứng nên chứa phiên bản ứng dụng và cấu hình, mô tả môi trường, đặc điểm tải, thời lượng, danh sách lỗi đã tạo, timestamp của các mốc quan trọng, SLI theo thời gian, log/trace liên quan và kết quả đối soát dữ liệu. Ghi rõ các bước không chạy được, phép đo thiếu hoặc sai lệch của môi trường.

## 7. Ví dụ: API thanh toán không có lỗi trong lần chạy bình thường

Giả sử một API thanh toán chạy 30 phút ở mức 40% tải đỉnh. Tất cả request trong báo cáo đều thành công và p99 latency nằm dưới ngưỡng. Database, cache và cổng thanh toán bên ngoài đều hoạt động bình thường. Bộ kiểm tra chỉ xác nhận mã phản hồi và thời gian phản hồi.

Kết quả này hỗ trợ nhận định rằng API xử lý được mẫu tải đã tạo trong 30 phút theo các phép đo hiện có. Tuy nhiên, nó chưa trả lời được:

- Điều gì xảy ra khi cổng thanh toán timeout nhưng client gửi lại request?
- Hệ thống có tránh tạo giao dịch hoặc trừ tiền hai lần không?
- Traffic có chuyển sang instance khác khi một node dừng không?
- Hàng đợi có tăng không giới hạn khi database chậm không?
- Các giao dịch đã xác nhận có còn nguyên sau khi khôi phục không?
- Dịch vụ có trở lại mức phục vụ yêu cầu trong RTO và giữ dữ liệu trong RPO không?

Để có bằng chứng rộng hơn, có thể mở rộng kế hoạch thành các lượt riêng: chạy tải nền và tải đỉnh; giữ tải đủ lâu để quan sát xu hướng tài nguyên và các tác vụ định kỳ; tạo timeout hoặc giới hạn tốc độ ở dependency; dừng một instance để kiểm tra failover; gửi lại các giao dịch có cùng khóa idempotency; sau đó thực hiện quy trình phục hồi và đối soát dữ liệu.

Giả sử mục tiêu của kịch bản phục hồi là RTO không quá 5 phút và RPO không quá 1 phút. Báo cáo phải ghi mốc gián đoạn, mốc dịch vụ đạt lại tiêu chí, điểm dữ liệu khôi phục và danh sách giao dịch đối soát. Nếu dịch vụ hoạt động lại sau 3 phút nhưng mất dữ liệu của 4 phút trước sự cố, RTO đạt mục tiêu còn RPO không đạt. Không thể gộp hai kết quả thành một nhận định “phục hồi thành công”.

## 8. Cách viết kết luận kiểm thử

Kết luận tốt nên tách ba phần: **đã quan sát**, **có thể kết luận** và **chưa có bằng chứng**.

| Phần | Câu hỏi cần trả lời |
|---|---|
| Đã quan sát | Phiên bản, môi trường, tải, thời lượng, lỗi đã tạo, SLI và kết quả kiểm tra dữ liệu là gì? |
| Có thể kết luận | Hành vi nào đã được xác minh trong đúng các điều kiện đó? |
| Chưa có bằng chứng | Dependency, mức tải, kiểu lỗi, cửa sổ thời gian, dữ liệu hoặc quy trình phục hồi nào chưa được kiểm tra? |

Có thể dùng mẫu sau trong báo cáo:

**Phạm vi:** [phiên bản, môi trường, cấu hình, tải và thời lượng].

**Kết quả đo:** [SLI, ngưỡng, số lượng mẫu, lỗi được phát hiện và kết quả kiểm tra dữ liệu].

**Kết luận được hỗ trợ:** [hành vi đã được xác minh trong phạm vi thử nghiệm].

**Giới hạn:** [điều kiện chưa thử, phép đo chưa có hoặc giả định còn tồn tại].

**Bước kiểm tra tiếp theo:** [kịch bản cần chạy để thu thập bằng chứng còn thiếu].

Tránh các câu tuyệt đối như “hệ thống không có lỗi”, “đã bảo đảm độ tin cậy” hoặc “đã chứng minh phục hồi an toàn” nếu bằng chứng chỉ đến từ một lần chạy bình thường. Hãy dùng cách diễn đạt có phạm vi như “không ghi nhận lỗi thuộc các assertion đã định nghĩa trong tải và thời lượng đã thử” hoặc “failover đạt tiêu chí trong kịch bản dừng một instance”.

## 9. Ghi nhớ

Một thử nghiệm không gặp lỗi chứng minh rằng lỗi đã không được phát hiện trong phạm vi quan sát của lần thử. Giá trị của kết quả phụ thuộc vào tính đại diện của tải, độ bao phủ điều kiện, chất lượng phép đo và khả năng kiểm tra dữ liệu.

Để đánh giá độ tin cậy, cần kết hợp kiểm thử tải, chạy dài hạn, fault injection, failover, kiểm tra nhất quán dữ liệu và diễn tập phục hồi. Mỗi thử nghiệm bổ sung một phần bằng chứng. Kết luận cuối cùng phải chỉ ra bằng chứng nào hỗ trợ SLI/SLO, bằng chứng nào xác nhận khả năng chịu lỗi, và RTO/RPO đã được đo trong kịch bản nào.
