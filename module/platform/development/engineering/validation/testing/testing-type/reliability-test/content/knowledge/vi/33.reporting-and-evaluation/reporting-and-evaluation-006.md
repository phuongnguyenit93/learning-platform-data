# Giải thích thử nghiệm không đạt hoặc không đủ bằng chứng

Một bài kiểm thử độ tin cậy có thể kết thúc với kết quả không đạt, nhưng cũng có thể không đủ bằng chứng để kết luận. Hai trạng thái này cần được phân biệt rõ. **Không đạt (fail)** nghĩa là bài kiểm thử hợp lệ đã quan sát được hành vi vi phạm một tiêu chí đã xác định. **Không đủ bằng chứng (inconclusive)** nghĩa là dữ liệu, điều kiện chạy hoặc phạm vi quan sát chưa đủ tin cậy để xác định hệ thống đạt hay không đạt. Gộp hai trạng thái này sẽ làm sai lệch báo cáo, che khuất rủi ro hoặc khiến nhóm đưa ra quyết định dựa trên dữ liệu chưa hoàn chỉnh.

Trong kiểm thử độ tin cậy, kết luận thường liên quan đến SLI/SLO, thời gian chạy, lỗi phụ thuộc, quá tải, failover, tính nhất quán dữ liệu và phục hồi theo RTO/RPO. Báo cáo phải nêu rõ tiêu chí nào được kiểm tra, điều gì thực sự xảy ra, bằng chứng nào hỗ trợ kết luận và giới hạn nào còn tồn tại. Trạng thái của bài kiểm thử không thay thế việc mô tả mức độ ảnh hưởng đến người dùng hoặc dữ liệu.

## 1. Phân biệt không đạt và không đủ bằng chứng

Hai kết quả có ý nghĩa khác nhau:

| Kết quả | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| PASS | Bài kiểm thử hợp lệ, đủ bằng chứng và tất cả tiêu chí bắt buộc đều đạt | Failover hoàn tất trong mục tiêu; giao dịch và dữ liệu được xác minh |
| FAIL | Bài kiểm thử hợp lệ, có bằng chứng đáng tin cậy cho thấy ít nhất một tiêu chí bắt buộc bị vi phạm | RTO đo được vượt mục tiêu; request lỗi vượt ngưỡng đã đặt |
| INCONCLUSIVE | Không thể xác định pass/fail vì bằng chứng hoặc điều kiện kiểm thử không đủ | Collector mất dữ liệu trong khoảng chuyển đổi; không xác định được thời điểm phục hồi |
| BLOCKED / NOT RUN | Bài kiểm thử không bắt đầu hoặc không thể tiếp tục theo điều kiện đã định | Môi trường chưa sẵn sàng; phụ thuộc thử nghiệm không thể tạo lỗi theo kế hoạch |

Không nên gọi một bài kiểm thử là inconclusive chỉ vì kết quả xấu hoặc khó giải thích. Nếu có bằng chứng hợp lệ cho thấy tiêu chí bị vi phạm, kết quả là fail ngay cả khi nguyên nhân gốc chưa được xác định. Ngược lại, thiếu log hoặc trace không tự động chứng minh hệ thống đã lỗi; nếu không có cách xác nhận hành vi thực tế, kết quả có thể là inconclusive.

Một bài kiểm thử cũng có thể có kết quả hỗn hợp. Ví dụ, failover đạt RTO nhưng dữ liệu không đạt RPO; hoặc dịch vụ phục hồi đúng thời gian nhưng SLI tỷ lệ thành công không đạt. Báo cáo cần ghi từng tiêu chí riêng và kết luận tổng thể theo quy tắc đã định trước. Nếu bất kỳ tiêu chí bắt buộc nào không đạt thì kết luận tổng thể là fail, đồng thời nêu rõ các tiêu chí còn lại.

## 2. Bắt đầu từ tiêu chí và điều kiện kiểm thử

Trước khi chạy, phải định nghĩa tiêu chí đạt theo cách có thể đo và kiểm tra lại. Một tiêu chí tốt xác định:

- Đối tượng đo: request, thao tác nghiệp vụ, instance, phụ thuộc, dữ liệu hoặc toàn bộ dịch vụ.
- Chỉ số: tỷ lệ thành công, độ trễ, lỗi, backlog, replication lag, RTO hoặc RPO.
- Phạm vi mẫu: request nào được tính, loại trừ nào được phép và cách xử lý retry.
- Ngưỡng: giá trị tối đa/tối thiểu hoặc điều kiện trạng thái.
- Cửa sổ đo: khoảng thời gian, số lượng mẫu hoặc chu kỳ cần bao phủ.
- Điều kiện chạy: phiên bản, cấu hình, tải, môi trường và trạng thái phụ thuộc.
- Nguồn bằng chứng: metric, log, trace, sự kiện điều phối, đối soát dữ liệu hoặc probe đầu cuối.

Ví dụ, tiêu chí “dịch vụ phải nhanh” không đủ rõ để kết luận. Một tiêu chí có thể đo được là: ít nhất 99,9% thao tác hợp lệ hoàn tất đúng hạn trong cửa sổ đã chọn, p95 không vượt ngưỡng xác định và không có giao dịch đã xác nhận bị mất. Ngưỡng thực tế phải đến từ SLO hoặc yêu cầu đã được thống nhất, không được đặt sau khi xem kết quả để hợp thức hóa bài chạy.

Với bài kiểm thử chạy dài hạn, ghi rõ tải đại diện, thời lượng, chu kỳ tài nguyên phải quan sát và số lần lặp. Với fault injection, ghi rõ loại lỗi, target, cường độ, thời điểm bắt đầu/kết thúc và điều kiện dừng. Với phục hồi, xác định mốc bắt đầu đo RTO/RPO và tiêu chí xác nhận dữ liệu nhất quán.

## 3. Khi nào kết luận FAIL?

Kết luận fail phù hợp khi bài kiểm thử được thực hiện trong điều kiện hợp lệ và có bằng chứng cho thấy một hoặc nhiều tiêu chí bị vi phạm. Các trường hợp thường gặp:

- Tỷ lệ request hoặc thao tác thành công thấp hơn ngưỡng đã định.
- p95/p99 vượt giới hạn trong cửa sổ đo bắt buộc.
- Timeout, lỗi phụ thuộc hoặc retry vượt ngưỡng và ảnh hưởng luồng nghiệp vụ.
- Circuit breaker không mở khi điều kiện đã đạt ngưỡng hoặc half-open cho quá nhiều probe.
- Failover không hoàn tất trong thời gian mục tiêu.
- Hệ thống mất dữ liệu đã xác nhận, tạo giao dịch trùng hoặc vi phạm bất biến nghiệp vụ.
- RTO hoặc RPO đo được vượt mục tiêu.
- Shutdown làm mất request/message hoặc không thoát trong grace period theo tiêu chí.
- Cấu hình lỗi được áp dụng một phần và làm dịch vụ rơi khỏi trạng thái an toàn.

Ví dụ: mục tiêu RTO của dịch vụ là không quá 30 phút. Trong diễn tập hợp lệ, sự cố được xác nhận lúc 10:00 và luồng nghiệp vụ đầu cuối chỉ hoàn tất kiểm tra lúc 10:38. Nếu mốc bắt đầu/kết thúc được định nghĩa đúng và timestamp đáng tin cậy, RTO 38 phút là bằng chứng fail. Việc chưa biết bước nào làm chậm quá trình không thay đổi kết luận đó; nguyên nhân có thể được điều tra sau.

Khi phát hiện một tiêu chí fail, cần kiểm tra phép đo có đúng định nghĩa không, nhưng không được xóa kết quả bất lợi chỉ vì nó không khớp kỳ vọng. Nếu dữ liệu xác nhận vi phạm, giữ kết quả fail và bổ sung phân tích nguyên nhân, mức ảnh hưởng và hành động tiếp theo.

## 4. Khi nào kết luận INCONCLUSIVE?

Inconclusive phù hợp khi chưa thể đưa ra kết luận đáng tin cậy vì một phần bằng chứng hoặc điều kiện kiểm thử không đáp ứng yêu cầu. Ví dụ:

- Metric collector mất dữ liệu đúng trong cửa sổ cần tính tỷ lệ lỗi.
- Đồng hồ giữa client, gateway và ứng dụng lệch đến mức không xác định được thứ tự sự kiện hoặc thời điểm phục hồi.
- Trace bị lấy mẫu và không có metric hoặc log độc lập để xác nhận số request.
- Load generator không tạo đủ tải hoặc bị quá tải trước hệ thống đang kiểm thử.
- Môi trường có thay đổi ngoài kế hoạch, khiến không thể biết kết quả đến từ cấu hình nào.
- Fault injector không xác nhận được lỗi đã được áp dụng đúng target và đúng thời lượng.
- Bài restore thiếu catalog hoặc khóa nên không thể hoàn thành bước xác minh dữ liệu.
- Không có mốc thời gian đáng tin cậy để đo RTO/RPO.
- Test harness dừng trước khi hết cửa sổ hoặc chưa bao phủ chu kỳ bắt buộc.
- Số mẫu thấp hơn mức tối thiểu đã định trước để đánh giá tỷ lệ hoặc phân vị.

Inconclusive không có nghĩa là hệ thống đạt. Nó cũng không nhất thiết có nghĩa hệ thống fail. Báo cáo phải nêu câu hỏi nào chưa thể trả lời, vì sao bằng chứng thiếu, phần nào vẫn có thể kết luận và cần làm gì để có kết quả đáng tin cậy.

Ví dụ: trong bài failover, metric phía server cho thấy tỷ lệ lỗi thấp, nhưng client load generator mất kết nối và không ghi được kết quả trong 90 giây. Nếu không có nguồn độc lập để xác định người dùng có nhận được phản hồi hay không, không thể dùng metric server để tuyên bố SLI đầu cuối đạt. Kết quả cho SLI người dùng là inconclusive; các chỉ số server còn đủ dữ liệu có thể được báo cáo riêng.

## 5. Phân biệt lỗi hệ thống với lỗi của phép thử

Không phải mọi lỗi trong lúc chạy đều là lỗi của sản phẩm. Cũng không được mặc định lỗi thuộc test harness để loại khỏi báo cáo. Cần xác định thành phần nào gặp lỗi và liệu điều kiện thử nghiệm có còn hợp lệ hay không.

| Quan sát | Câu hỏi điều tra | Cách phân loại có thể phù hợp |
| --- | --- | --- |
| Load generator ngừng gửi request | Generator hết CPU/mạng hay dịch vụ từ chối kết nối? | Inconclusive nếu tải không đạt kế hoạch; fail nếu dịch vụ gây lỗi theo tiêu chí |
| Collector không nhận metric | Ứng dụng không phát metric hay pipeline telemetry bị lỗi? | Inconclusive cho chỉ số bị thiếu nếu không có nguồn thay thế |
| Fault injector mất heartbeat | Điều kiện lỗi còn áp dụng không; watchdog có gỡ được không? | Fail nếu cơ chế an toàn không gỡ theo tiêu chí; inconclusive nếu không xác định được tác động |
| Môi trường bị triển khai ngoài kế hoạch | Phiên bản và cấu hình nào đã chạy trong cửa sổ đo? | Inconclusive nếu không thể tách dữ liệu theo phiên bản |
| Phụ thuộc thử nghiệm không sẵn sàng từ đầu | Test có được thiết kế để kiểm tra sự cố đó không? | Blocked nếu precondition không đạt; fail nếu khả năng phụ thuộc là chính đối tượng kiểm thử |
| Log thiếu ở một instance | Có metric hoặc trace khác xác nhận kết quả không? | Inconclusive cho phần không thể xác minh; có thể kết luận riêng các phần đủ bằng chứng |

Điều quan trọng là xác định phạm vi ảnh hưởng của lỗi đo lường. Nếu chỉ một trường log bị thiếu nhưng metric và dữ liệu giao dịch vẫn xác nhận đầy đủ tiêu chí, bài kiểm thử có thể vẫn kết luận được. Nếu thiếu đúng dữ liệu cần để tính SLI, kết luận cho SLI đó phải là inconclusive.

## 6. Kiểm tra độ đầy đủ và độ tin cậy của bằng chứng

Trước khi kết luận, kiểm tra bộ bằng chứng theo các khía cạnh:

1. **Độ phủ:** có đủ các thành phần, vùng, loại request và khoảng thời gian cần kiểm tra không?
2. **Tính liên tục:** có khoảng trống telemetry, mất log, collector restart hoặc sự kiện bị drop không?
3. **Tính nhất quán:** timestamp, timezone, version, experiment ID và request/operation ID có thể đối chiếu không?
4. **Tính độc lập:** có nguồn thứ hai để xác nhận các sự kiện quan trọng như client timeout, failover hoặc commit dữ liệu không?
5. **Tính toàn vẹn:** checksum, manifest, số lượng bản ghi và thứ tự sự kiện có hợp lệ không?
6. **Tính đại diện:** tải, dữ liệu, cấu hình và môi trường có phản ánh điều kiện đã định không?
7. **Khả năng tái lập:** người khác có thể hiểu cách tạo lỗi, chạy test và tính kết quả từ bằng chứng đã lưu không?

Không dùng số trace đã lấy mẫu làm mẫu số đầy đủ cho SLI. Trace hỗ trợ điều tra một số request; metric counter hoặc dữ liệu sự kiện được thiết kế cho đếm đầy đủ mới phù hợp làm nguồn tính tỷ lệ nếu pipeline của nó được xác minh. Nếu metric và log cùng phụ thuộc một collector bị lỗi, chúng không phải hai nguồn độc lập.

Với RTO/RPO, lưu mốc bắt đầu sự cố, thời điểm bắt đầu restore, điểm dữ liệu nhất quán mới nhất và thời điểm luồng nghiệp vụ đạt tiêu chí. Với failover, lưu mốc phát hiện, bắt đầu chuyển đổi, lưu lượng đi qua vùng dự phòng và kết quả đầu cuối. Với tính nhất quán, lưu các truy vấn đối soát, số giao dịch, bất biến nghiệp vụ và kết quả kiểm tra sau phục hồi.

## 7. Báo cáo kết quả theo từng tiêu chí

Một kết luận tổng thể không nên che khuất những phần đạt hoặc chưa xác định. Có thể dùng ma trận:

| Tiêu chí | Mục tiêu | Kết quả đo | Bằng chứng | Trạng thái |
| --- | --- | --- | --- | --- |
| Tỷ lệ thao tác thành công | Theo SLO đã chọn | Giá trị đo được | Metric client và kết quả thao tác | PASS/FAIL/INCONCLUSIVE |
| Độ trễ p95 | Ngưỡng đã định | Giá trị đo được | Histogram và timestamp | PASS/FAIL/INCONCLUSIVE |
| Failover | Hoàn tất trong RTO | Thời gian đo được | Sự kiện điều phối và probe đầu cuối | PASS/FAIL/INCONCLUSIVE |
| Tính toàn vẹn dữ liệu | Không mất/trùng ngoài quy tắc | Kết quả đối soát | Query, checksum và bất biến nghiệp vụ | PASS/FAIL/INCONCLUSIVE |
| RPO | Không vượt mục tiêu | Khoảng dữ liệu mất đo được | Điểm khôi phục nhất quán | PASS/FAIL/INCONCLUSIVE |
| RTO | Không vượt mục tiêu | Thời gian đến khi dịch vụ phục vụ | Timeline và giao dịch đầu cuối | PASS/FAIL/INCONCLUSIVE |

Nếu một tiêu chí không áp dụng, ghi N/A cùng lý do đã được thống nhất. Không để ô trống vì người đọc không biết tiêu chí bị bỏ qua, chưa chạy hay mất dữ liệu.

Kết luận tổng thể nên theo quy tắc đã định trước. Ví dụ:

- **PASS:** tất cả tiêu chí bắt buộc đạt và bằng chứng đủ.
- **FAIL:** ít nhất một tiêu chí bắt buộc không đạt trong bài kiểm thử hợp lệ.
- **INCONCLUSIVE:** không có vi phạm đã được xác nhận, nhưng một hoặc nhiều tiêu chí bắt buộc không thể đánh giá vì thiếu bằng chứng hoặc điều kiện.
- **BLOCKED/NOT RUN:** bài kiểm thử không được thực hiện đầy đủ do precondition hoặc điều kiện vận hành.

Nếu một tiêu chí đã fail rõ ràng nhưng tiêu chí khác inconclusive, tổng thể vẫn là fail; đồng thời ghi các tiêu chí chưa thể kết luận. Nếu chưa có tiêu chí fail nhưng một tiêu chí bắt buộc inconclusive, không thể kết luận pass.

## 8. Ví dụ phân loại kết quả trong kiểm thử độ tin cậy

### Ví dụ A: SLO bị vi phạm với dữ liệu đầy đủ

Mục tiêu là tỷ lệ thao tác thành công đúng hạn ít nhất 99,9%. Client ghi nhận đầy đủ 100.000 thao tác hợp lệ, trong đó 99.700 thao tác thành công đúng hạn. Các ID được đối chiếu với gateway và ứng dụng; collector không có khoảng trống. Tỷ lệ đo được là 99,7%, thấp hơn mục tiêu. Đây là FAIL, dù một số thao tác backend có thể hoàn tất sau deadline.

### Ví dụ B: Không đủ dữ liệu client trong lúc failover

Gateway và server ghi nhận request, nhưng client agent bị restart và mất bộ đếm trong khoảng chuyển vùng. Không có log độc lập hoặc dữ liệu giao dịch đủ để xác định số thao tác người dùng thất bại. Các thành phần có thể đã phục hồi, nhưng SLI đầu cuối không tính được. Kết quả cho tiêu chí SLI là INCONCLUSIVE. Báo cáo cần nêu thời gian mất dữ liệu và bổ sung instrumentation hoặc chạy lại với nguồn đo đáng tin cậy.

### Ví dụ C: RTO vượt mục tiêu nhưng nguyên nhân chưa rõ

Mục tiêu RTO dịch vụ là 30 phút. Timeline và probe đầu cuối đầy đủ cho thấy dịch vụ chỉ đạt tiêu chí sau 42 phút. Đây là FAIL. Nguyên nhân có thể chưa rõ do thời gian chờ cấp quyền, restore database hoặc xử lý backlog, nhưng thiếu phân tích nguyên nhân không làm thay đổi phép đo RTO.

### Ví dụ D: Không tạo được điều kiện thử nghiệm

Kịch bản yêu cầu ngắt một kết nối phụ thuộc trong môi trường cô lập, nhưng tài khoản thử nghiệm không có quyền trên target và injector không áp dụng được lỗi. Nếu mục tiêu của bài là kiểm tra phản ứng sau khi lỗi xảy ra, bài chưa thực sự bắt đầu và kết quả là BLOCKED. Nếu mục tiêu bao gồm xác minh quyền và cơ chế injector, lỗi quyền có thể là FAIL theo tiêu chí đó. Phải phân loại theo mục tiêu đã định trước.

### Ví dụ E: Restore job thành công nhưng dữ liệu sai

Full và incremental đều được áp dụng mà không có lỗi công cụ, nhưng đối soát phát hiện giao dịch đã xác nhận bị thiếu. Nếu kiểm tra dữ liệu là tiêu chí bắt buộc và bằng chứng đối soát đáng tin cậy, bài restore là FAIL. Trạng thái “restore completed” chỉ mô tả job; nó không chứng minh dữ liệu khôi phục đúng.

## 9. Hành động tiếp theo theo từng kết quả

### Khi FAIL

- Giữ nguyên dữ liệu và bằng chứng gốc của lần chạy.
- Ghi tiêu chí vi phạm, mức chênh so với mục tiêu và phạm vi ảnh hưởng.
- Phân tích timeline, thành phần liên quan và điều kiện kích hoạt.
- Xác định nguyên nhân đã được chứng minh và giả thuyết còn cần kiểm tra; không trộn hai loại.
- Tạo hành động khắc phục có chủ sở hữu, mức ưu tiên và cách xác minh.
- Chạy lại sau thay đổi trong điều kiện tương đương để xác nhận tiêu chí đã đạt.

Không xóa hoặc ghi đè kết quả fail bằng một lần chạy lại thành công. Báo cáo cần giữ lịch sử để thể hiện vấn đề đã xảy ra và thay đổi nào đã cải thiện hệ thống.

### Khi INCONCLUSIVE

- Nêu rõ tiêu chí nào không thể đánh giá và khoảng thời gian hoặc dữ liệu bị thiếu.
- Xác định nguyên nhân thiếu bằng chứng: instrumentation, collector, đồng hồ, generator, môi trường hay quy trình.
- Chỉ rõ phần nào vẫn có thể kết luận từ nguồn độc lập.
- Bổ sung điểm đo, điều kiện chạy hoặc cơ chế lưu bằng chứng.
- Chạy lại phần bị ảnh hưởng hoặc toàn bộ bài nếu không thể tách riêng một cách hợp lệ.

Không tự động đổi inconclusive thành pass khi không tìm thấy lỗi. Thiếu bằng chứng là một giới hạn thực tế cần được xử lý.

### Khi BLOCKED hoặc NOT RUN

- Ghi precondition chưa đạt hoặc lý do bài không bắt đầu.
- Xác định điều kiện cần để chạy: quyền, môi trường, dữ liệu, target, cấu hình hoặc lịch.
- Không dùng kết quả blocked để đánh giá năng lực hệ thống.
- Lập lịch lại khi điều kiện đã sẵn sàng và giữ nguyên phạm vi mục tiêu.

## 10. Cấu trúc báo cáo có thể kiểm tra lại

Một báo cáo kết quả nên có các phần:

1. **Mục tiêu và phạm vi:** dịch vụ, luồng công việc, rủi ro và tiêu chí bắt buộc.
2. **Điều kiện chạy:** môi trường, phiên bản, cấu hình, tải, dữ liệu và phụ thuộc.
3. **Phương pháp:** cách tạo tải/lỗi, thời lượng, cửa sổ đo và cách tính chỉ số.
4. **Kết quả:** trạng thái tổng thể và trạng thái từng tiêu chí.
5. **Timeline:** các mốc quan trọng như bắt đầu lỗi, phát hiện, failover, restore và phục hồi.
6. **Bằng chứng:** liên kết hoặc định danh metric, log, trace, probe, manifest và kết quả đối soát.
7. **Giới hạn:** khoảng trống dữ liệu, giả định, sai lệch môi trường và phạm vi chưa kiểm tra.
8. **Diễn giải:** mức ảnh hưởng, nguyên nhân đã xác nhận, giả thuyết và rủi ro còn lại.
9. **Hành động tiếp theo:** khắc phục, bổ sung đo lường, chạy lại hoặc chấp nhận rủi ro theo quy trình.

Mỗi lần chạy nên có Run ID duy nhất. Ghi phiên bản ứng dụng, config revision, test script/version, generator, thời gian UTC, Experiment ID và ID tương quan. Các thông tin này giúp phân biệt kết quả giữa nhiều lần chạy và tránh ghép nhầm bằng chứng.

## 11. Những sai lầm báo cáo thường gặp

- Gọi inconclusive là pass vì dashboard không hiển thị lỗi.
- Gọi mọi test harness error là fail của sản phẩm mà chưa xác định phạm vi.
- Gọi fail là inconclusive chỉ vì chưa tìm được nguyên nhân gốc.
- Dùng metric server để khẳng định trải nghiệm client khi client telemetry bị mất.
- Dùng trace đã lấy mẫu làm mẫu số của tỷ lệ thành công.
- Đánh giá RTO ở thời điểm process hoặc restore job hoạt động thay vì lúc dịch vụ phục vụ được.
- Không phân biệt tiêu chí bắt buộc, tùy chọn và không áp dụng.
- Chỉ báo cáo trạng thái tổng thể, che khuất tiêu chí fail hoặc thiếu bằng chứng.
- Thay đổi ngưỡng sau khi xem dữ liệu nhưng không ghi lại lý do và phiên bản tiêu chí.
- Chạy lại rồi ghi đè kết quả cũ, làm mất lịch sử lỗi.
- Không lưu timestamp, cấu hình, tải và dữ liệu đầu vào nên không thể tái lập.

## 12. Checklist trước khi phát hành kết luận

- [ ] Tiêu chí đạt, ngưỡng, mẫu số và cửa sổ đo đã được định nghĩa trước.
- [ ] Điều kiện môi trường, phiên bản, cấu hình và tải phù hợp với kế hoạch.
- [ ] Test harness tạo đủ tải và không trở thành nút thắt không được tính đến.
- [ ] Metric, log, trace và dữ liệu đối soát có độ phủ cần thiết.
- [ ] Khoảng trống telemetry, sampling, clock skew và sự kiện đến muộn đã được đánh giá.
- [ ] Mỗi tiêu chí có kết quả riêng: PASS, FAIL, INCONCLUSIVE hoặc N/A có lý do.
- [ ] Kết luận FAIL có bằng chứng vi phạm tiêu chí trong bài kiểm thử hợp lệ.
- [ ] Kết luận INCONCLUSIVE nêu rõ câu hỏi chưa trả lời và dữ liệu cần bổ sung.
- [ ] RTO/RPO được tính từ các mốc và điểm dữ liệu nhất quán đã thống nhất.
- [ ] Dữ liệu, giao dịch và bất biến nghiệp vụ được kiểm tra sau failover/restore.
- [ ] Báo cáo giữ nguyên kết quả cũ, Run ID và bằng chứng để có thể tái lập.
- [ ] Hành động tiếp theo có chủ sở hữu và tiêu chí xác minh.

Một báo cáo đáng tin cậy giải thích được vì sao kết quả là pass, fail hay chưa đủ bằng chứng. Khi tiêu chí được định nghĩa trước, dữ liệu được kiểm tra về độ đầy đủ và mỗi kết luận gắn với bằng chứng cụ thể, nhóm có thể phân biệt lỗi thực của hệ thống với giới hạn của phép thử, đồng thời đưa ra hành động tiếp theo phù hợp.
