# So sánh kết quả với phiên bản trước và giới hạn của cách làm này

Sau khi nâng cấp dịch vụ tìm chuyến, nhóm kiểm thử chạy lại cùng một bộ test trên bản mới và nhận thấy thời gian phản hồi p95 giảm từ 2,4 giây xuống 1,8 giây. Nhóm kết luận hiệu năng đã tốt hơn. Nhưng khi xem kỹ, bản mới chạy trên máy chủ lớn hơn, dữ liệu cache đã được làm nóng và số request lỗi tăng đáng kể. Hai kết quả không được tạo ra trong điều kiện tương đương, vì vậy chưa thể kết luận thay đổi mã nguồn đã cải thiện hiệu năng.

So sánh kết quả với phiên bản trước là một cách đánh giá hữu ích: nó giúp nhận diện thay đổi về hành vi, hiệu năng, độ ổn định và mức bao phủ sau khi sản phẩm được sửa đổi. Tuy nhiên, **kết quả tốt hơn phiên bản trước không tự động có nghĩa là đạt yêu cầu**, và kết quả giống phiên bản trước cũng không chứng minh hệ thống đúng. Phiên bản trước có thể đã chứa defect; test suite có thể bỏ sót rủi ro; môi trường và dữ liệu có thể khác nhau; một số phép đo có thể dao động tự nhiên.

Bài học thuộc chương **Căn cứ đánh giá** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Người học sẽ biết cách chọn baseline, so sánh các lần chạy công bằng, phân tích chênh lệch và diễn giải kết quả; đồng thời nhận diện giới hạn của việc dùng phiên bản trước làm căn cứ để đánh giá chất lượng.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích và cách sử dụng baseline khi so sánh kết quả giữa các phiên bản.
2. Phân biệt so sánh với phiên bản trước, so sánh với expected result và đánh giá theo tiêu chí yêu cầu.
3. Chọn baseline phù hợp và ghi rõ build, cấu hình, môi trường, dữ liệu và bộ test.
4. So sánh kết quả chức năng, trạng thái, hiệu năng, độ tin cậy và các chỉ số chất lượng.
5. Phân loại chênh lệch thành cải thiện, suy giảm, thay đổi có chủ đích, kết quả không ổn định hoặc chưa thể kết luận.
6. Kiểm soát các yếu tố gây sai lệch như môi trường, workload, dữ liệu, cache, thời gian và test flaky.
7. Giải thích các giới hạn khi phiên bản trước có defect, yêu cầu thay đổi hoặc bộ test chưa bao phủ đầy đủ.
8. Lập báo cáo so sánh có bằng chứng, ngưỡng tuyệt đối và rủi ro còn lại.

## 2. So sánh với phiên bản trước là gì?

**So sánh phiên bản (version-to-version comparison)** là việc đối chiếu kết quả kiểm thử hoặc số đo của một phiên bản với kết quả của một phiên bản tham chiếu để xác định điều gì đã thay đổi.

Phiên bản tham chiếu thường được gọi là **baseline**. Nó có thể là:

- Bản phát hành ổn định gần nhất.
- Bản build trước thay đổi đang được đánh giá.
- Bản đã được xác nhận đạt một tập tiêu chí cụ thể.
- Bản trước khi thực hiện một thay đổi có phạm vi rõ.
- Một cấu hình tham chiếu được lưu để đo hiệu năng hoặc hành vi.

Baseline không nhất thiết là commit ngay trước commit hiện tại. Một commit gần nhất có thể chưa ổn định, đang chứa defect hoặc đã được xây dựng trong điều kiện khác. Chọn baseline cần dựa trên mục đích đánh giá và bằng chứng về trạng thái của phiên bản tham chiếu.

### 2.1. Vì sao cần so sánh?

So sánh giúp trả lời:

- Thay đổi mới có làm hỏng hành vi trước đây không?
- Defect đã được sửa có thực sự biến mất?
- Hiệu năng, tài nguyên hoặc tỷ lệ lỗi thay đổi theo hướng nào?
- Một thay đổi có tác động đến các chức năng không trực tiếp liên quan không?
- Test suite mới có phát hiện được vấn đề mà suite cũ bỏ sót không?
- Có khác biệt nào cần điều tra trước khi phát hành?

Ví dụ, sau khi thay đổi truy vấn tìm chuyến, nhóm có thể so sánh p95 latency, throughput, error rate, CPU và kết quả chức năng giữa hai build. Nếu latency giảm nhưng kết quả tìm kiếm thiếu chuyến, đó không phải cải thiện chất lượng tổng thể.

### 2.2. So sánh không thay thế expected result

Có ba căn cứ đánh giá khác nhau:

| Căn cứ | Câu hỏi | Ví dụ |
|---|---|---|
| **Expected result / requirement** | Phiên bản hiện tại có đáp ứng tiêu chí đã duyệt không? | Tổng tiền phải là 750.000đ |
| **Baseline comparison** | Kết quả thay đổi thế nào so với bản tham chiếu? | Tổng tiền thay đổi từ 750.000đ thành 747.000đ |
| **Risk/acceptance assessment** | Chênh lệch đó có ảnh hưởng đến rủi ro và quyết định phát hành không? | Thay đổi 3.000đ trái quy tắc tính phí, cần chặn phát hành |

Expected result vẫn là căn cứ chính để xác định hành vi đúng. Baseline giúp phát hiện sự khác biệt, kể cả khi chưa biết ngay sự khác biệt đó tốt hay xấu.

Ví dụ, phiên bản cũ trả về mã HTTP 200 cho request sai định dạng, phiên bản mới trả 422. Khác biệt này có thể là sửa lỗi theo contract mới, không phải regression. Cần đối chiếu API contract và quyết định thay đổi để kết luận.

## 3. Chọn baseline phù hợp

Một phép so sánh chỉ có ý nghĩa khi biết kết quả tham chiếu đại diện cho điều gì.

### 3.1. Các loại baseline

| Baseline | Mục đích | Điều cần xác minh |
|---|---|---|
| **Last known good** | So sánh với phiên bản gần nhất đã được xác nhận ổn định | Tiêu chí nào đã pass, môi trường và giới hạn nào đã biết |
| **Previous release** | Đánh giá tác động từ bản phát hành hiện tại sang bản mới | Release note, cấu hình và dữ liệu có tương thích không |
| **Pre-change build** | Đo tác động của một thay đổi cụ thể | Build trước và sau có khác biệt chính nào ngoài thay đổi mục tiêu |
| **Golden/reference dataset** | So sánh output với dữ liệu chuẩn đã được xác minh | Nguồn dữ liệu, phiên bản, tính hợp lệ và phạm vi |
| **Performance baseline** | Theo dõi xu hướng latency, throughput và tài nguyên | Workload, hạ tầng, dữ liệu, công cụ và phương pháp đo |
| **Compatibility baseline** | So sánh hành vi trên môi trường hoặc nền tảng được hỗ trợ | Ma trận phiên bản, thiết bị, browser và cấu hình |

Không dùng một baseline cho mọi mục tiêu. Bản phát hành ổn định có thể phù hợp để so sánh hồi quy chức năng; một cấu hình performance được kiểm soát có thể phù hợp hơn để đánh giá hiệu năng.

### 3.2. Tiêu chí chọn baseline

Trước khi dùng baseline, xác minh:

1. **Nguồn gốc:** build/commit/tag nào tạo ra kết quả?
2. **Trạng thái:** baseline đã được xác nhận ổn định đến mức nào?
3. **Test basis:** yêu cầu và contract có cùng phiên bản không?
4. **Bộ test:** cùng test case hay có thay đổi phạm vi?
5. **Môi trường:** hạ tầng, cấu hình và dependency có tương đương không?
6. **Dữ liệu:** dataset, trạng thái ban đầu và cách seed/reset có giống nhau không?
7. **Phương pháp:** công cụ, workload, thời gian warm-up và cách tính chỉ số có nhất quán không?
8. **Giới hạn đã biết:** baseline có defect, test bị bỏ qua hoặc rủi ro chưa kiểm tra không?

Nếu một yếu tố khác nhau, không nhất thiết phải hủy phép so sánh. Cần ghi rõ khác biệt, đánh giá mức ảnh hưởng và giới hạn kết luận.

### 3.3. Vì sao không luôn chọn phiên bản ngay trước đó?

Phiên bản ngay trước đó có thể:

- Là build thử nghiệm chưa qua các kiểm tra bắt buộc.
- Chứa defect đã biết.
- Được tạo với dữ liệu hoặc cấu hình không đại diện.
- Có test suite khác hoặc phiên bản dependency khác.
- Đã thay đổi nhiều lần khiến không biết điểm xuất phát.

Ví dụ, nếu bản phát hành ổn định là 3.4.0 nhưng build 3.4.1 chưa được xác nhận và có lỗi thanh toán, so sánh bản 3.5.0 với 3.4.1 có thể làm sai lệch đánh giá. Có thể cần báo cáo cả hai: chênh lệch so với bản ngay trước và so với last known good, đồng thời giải thích mục đích của từng baseline.

## 4. Điều kiện để so sánh công bằng

Nguyên tắc quan trọng là giữ các yếu tố không thuộc phạm vi thay đổi càng tương đương càng tốt. Nếu không, khác biệt quan sát được có thể do môi trường hoặc phương pháp thay vì do phiên bản.

### 4.1. So sánh cùng test basis và cùng mục tiêu

- Dùng cùng requirement/acceptance criteria khi mục tiêu không đổi.
- Dùng cùng test case hoặc mô tả rõ ca mới/ca bị loại.
- Giữ nguyên oracle và cách đánh giá khi yêu cầu không đổi.
- Nếu yêu cầu thay đổi, tách phần so sánh hành vi cũ với phần đánh giá theo yêu cầu mới.
- Không âm thầm sửa expected để khiến phiên bản mới pass.

Khi yêu cầu đổi, cần có phiên bản test basis cho mỗi lần chạy. Một kết quả cũ được đánh giá theo yêu cầu cũ không thể tự động so sánh như thể nó được tạo theo yêu cầu mới.

### 4.2. Kiểm soát môi trường

Ghi và so sánh:

- CPU, memory, số instance và loại máy.
- Phiên bản runtime, database, operating system và thư viện.
- Cấu hình mạng, cache, connection pool và giới hạn tài nguyên.
- Feature flags, biến cấu hình và chính sách bảo mật.
- Phiên bản dịch vụ phụ thuộc và endpoint sandbox/production.
- Thiết bị, browser, locale và múi giờ nếu có liên quan.

Với performance test, thay đổi phần cứng hoặc số instance có thể ảnh hưởng lớn đến kết quả. Nếu hạ tầng bắt buộc phải khác, cần coi đó là một biến trong phép đánh giá và không gán toàn bộ cải thiện cho code.

### 4.3. Kiểm soát dữ liệu

- Dùng dataset cùng phiên bản hoặc hai bản sao tương đương.
- Đảm bảo trạng thái ban đầu giống nhau.
- Kiểm soát cache nóng/lạnh.
- Cô lập dữ liệu giữa các lần chạy.
- Dùng cùng phân bố dữ liệu và khối lượng khi đo tải.
- Không để lần chạy trước làm thay đổi fixture của lần chạy sau.

Ví dụ, một phiên bản được đo với database rỗng và phiên bản kia với hàng triệu bản ghi thì kết quả latency không thể được so sánh trực tiếp nếu chưa điều chỉnh hoặc giải thích.

### 4.4. Kiểm soát phương pháp và công cụ

Giữ nhất quán:

- Phiên bản test script và framework.
- Cách tạo tải và số lượng virtual users.
- Thời gian warm-up và khoảng đo.
- Cách tính percentile, throughput và error rate.
- Điểm bắt đầu/kết thúc của phép đo.
- Cách thu thập log, metric và trace.
- Quy tắc loại bỏ outlier hoặc request không hợp lệ.

Nếu công cụ hoặc phương pháp đổi, cần xác minh kết quả của hai phương pháp có thể so sánh được hay không. Không thay cách đo giữa chừng rồi trình bày chênh lệch như một xu hướng sản phẩm.

### 4.5. Chạy lặp và kiểm soát thứ tự

Đặc biệt với performance và hệ thống có biến thiên:

- Chạy nhiều lần trong điều kiện tương đương.
- Ghi phân phối và độ dao động, không chỉ một giá trị.
- Có warm-up và trạng thái cache nhất quán.
- Cân nhắc luân phiên thứ tự chạy baseline/current để giảm ảnh hưởng thời gian hoặc tải nền.
- Theo dõi tài nguyên của load generator.
- Ghi các lần chạy bất thường và lý do loại trừ.

Chạy lặp không sửa được một thiết kế phép thử sai. Nó chỉ giúp ước lượng biến thiên khi điều kiện và phương pháp hợp lệ.

## 5. So sánh kết quả chức năng

Với test chức năng, so sánh thường tập trung vào output, trạng thái, side effect và hành vi quan sát được.

### 5.1. So sánh theo test case

Một bảng so sánh có thể gồm:

| Trường | Baseline | Phiên bản mới |
|---|---|---|
| Test ID | TC-PRICE-001 | TC-PRICE-001 |
| Build | 3.4.0 | 3.5.0 |
| Expected | Discount 80.000đ, total 750.000đ | Cùng test basis nếu yêu cầu không đổi |
| Actual | Discount 80.000đ, total 750.000đ | Discount 83.000đ, total 747.000đ |
| Status | PASS | FAIL |
| Difference | Không có sai lệch so với expected | Cơ sở tính giảm có thể đã bao gồm phí giao |

Chênh lệch phải được đối chiếu với expected và yêu cầu. Baseline chỉ giúp nhận ra phiên bản mới thay đổi; nó không phải nguồn quyết định tổng tiền đúng.

### 5.2. So sánh cấu trúc dữ liệu

Với API hoặc dữ liệu, có thể so:

- Trường được thêm, xóa hoặc đổi kiểu.
- Giá trị và đơn vị.
- Nullability và default.
- Thứ tự hoặc tính duy nhất khi contract yêu cầu.
- Trạng thái cuối và side effect.
- Mã lỗi và schema lỗi.

Không nên so sánh toàn bộ JSON theo byte nếu thứ tự field, timestamp hoặc ID được phép thay đổi. Cần chuẩn hóa những phần không có ý nghĩa đối với mục tiêu và giữ lại những khác biệt có ý nghĩa nghiệp vụ.

### 5.3. Phân loại khác biệt chức năng

| Loại khác biệt | Diễn giải | Hành động |
|---|---|---|
| Hành vi mới đúng theo yêu cầu | Thay đổi có chủ đích | Cập nhật test basis và expected đã duyệt |
| Regression | Hành vi cũ bị sai trái với yêu cầu còn hiệu lực | Ghi defect, phân tích tác động |
| Defect cũ được sửa | Sai lệch trước đây biến mất | Confirmation test và cập nhật trạng thái defect |
| Khác biệt không xác định | Không rõ là thay đổi có chủ đích hay lỗi | Điều tra, hỏi owner, không tự kết luận |
| Khác biệt do môi trường/dữ liệu | Điều kiện chạy không tương đương | Kiểm soát lại điều kiện hoặc giới hạn kết luận |

## 6. So sánh kết quả hiệu năng và số đo

Performance comparison cần chú ý đơn vị, phân phối, workload và nhiễu.

### 6.1. Các chỉ số thường so sánh

| Chỉ số | Ý nghĩa khi so sánh |
|---|---|
| p50/p90/p95/p99 latency | Thời gian phản hồi ở các phân vị |
| Throughput | Số giao dịch/request hoàn tất trong một đơn vị thời gian |
| Error rate | Tỷ lệ request/giao dịch lỗi |
| CPU/memory/I/O | Tài nguyên dùng để tạo ra kết quả |
| Queue depth | Mức backlog ở hàng đợi |
| Database query time | Thời gian truy vấn và tải database |
| Saturation | Mức gần giới hạn của tài nguyên/hệ thống |

Không chỉ so p95. Một phiên bản có thể giảm latency bằng cách từ chối nhiều request hơn, giảm chất lượng kết quả hoặc bỏ qua một bước xử lý. Phải xem cả throughput, error rate, tính đúng và tài nguyên.

### 6.2. Tính phần trăm thay đổi

Với chỉ số có ý nghĩa tăng/giảm tuyến tính và baseline khác 0, phần trăm thay đổi có thể tính:

\[
\text{Relative change (\%)} =
\frac{\text{Current} - \text{Baseline}}{\text{Baseline}} \times 100
\]

Ví dụ p95 latency giảm từ 2,4 giây xuống 1,8 giây:

\[
\frac{1.8 - 2.4}{2.4} \times 100 = -25\%
\]

Latency giảm 25% so với baseline trong phép đo này. Đây chỉ là mô tả chênh lệch; chưa đủ để chứng minh yêu cầu hiệu năng đạt hoặc thay đổi code là nguyên nhân.

Với chỉ số mà giá trị thấp hơn là tốt (latency, error rate), số âm thường biểu thị giảm; với chỉ số cao hơn là tốt (throughput trong cùng điều kiện), số dương thường biểu thị tăng. Cần ghi rõ chiều tốt/xấu để tránh diễn giải nhầm.

### 6.3. Trường hợp baseline bằng 0

Không thể chia cho baseline bằng 0 để tính phần trăm thay đổi. Ví dụ, số defect bảo mật nghiêm trọng tăng từ 0 lên 1 không có một tỷ lệ phần trăm hữu hạn có ý nghĩa. Hãy báo chênh lệch tuyệt đối, mức độ và bối cảnh:

- Baseline: 0 finding nghiêm trọng.
- Current: 1 finding nghiêm trọng.
- Delta: +1 finding.
- Impact: theo phân loại và phạm vi ảnh hưởng.

### 6.4. Dùng ngưỡng tuyệt đối cùng với so sánh tương đối

Giả sử yêu cầu p95 không vượt quá 2 giây:

| Baseline | Current | So sánh | Đánh giá theo ngưỡng |
|---:|---:|---|---|
| 3,0 giây | 2,5 giây | Cải thiện 16,7% | Vẫn FAIL vì vượt 2 giây |
| 2,2 giây | 1,9 giây | Cải thiện 13,6% | Đạt p95 nếu các tiêu chí khác cũng đạt |
| 1,5 giây | 1,8 giây | Suy giảm 20% | Vẫn dưới 2 giây nhưng cần điều tra nếu ngưỡng regression cho phép thấp hơn |

So sánh tương đối cho biết xu hướng; ngưỡng tuyệt đối cho biết yêu cầu có đạt hay không. Cả hai đều cần thiết.

### 6.5. So sánh phân phối, không chỉ một con số

Hai lần chạy có thể có cùng p95 nhưng khác hình dạng phân phối. Nên xem:

- p50 để hiểu trải nghiệm điển hình.
- p90/p95/p99 để hiểu phần đuôi.
- Histogram hoặc phân phối thô khi có thể.
- Số mẫu và thời gian đo.
- Error rate và request timeout.
- Phân nhóm theo endpoint, khu vực hoặc loại tác vụ.

Không lấy trung bình của các p95 từ nhiều lần chạy để coi đó là p95 tổng hợp. Nếu cần phân tích tổng thể, dùng dữ liệu mẫu phù hợp hoặc phương pháp thống kê được xác định rõ.

## 7. So sánh độ tin cậy và kết quả phi chức năng khác

### 7.1. Reliability và availability

Có thể so sánh:

- Tỷ lệ giao dịch thành công.
- Số lần gián đoạn và thời lượng.
- Tỷ lệ lỗi theo nhóm.
- Số lần retry và kết quả cuối.
- Thời gian phục hồi.
- Mức mất dữ liệu so với RPO.

Phải dùng cùng định nghĩa đo. Ví dụ, uptime tính theo health endpoint không nhất thiết phản ánh khả năng khách hoàn tất giao dịch.

### 7.2. Security findings

So sánh số lượng finding có thể hữu ích, nhưng cần xét:

- Mức severity và khả năng khai thác.
- Tài sản và luồng bị ảnh hưởng.
- Finding mới, đã sửa, tái xuất hiện hoặc được phân loại lại.
- Phạm vi scanner và quy tắc scan.
- False positive và cách xác minh.

Giảm số finding không nhất thiết đồng nghĩa bảo mật tốt hơn nếu scanner bị tắt rule hoặc phạm vi quét bị thu hẹp. Một finding nghiêm trọng mới có thể quan trọng hơn nhiều finding thấp đã đóng.

### 7.3. Usability và accessibility

So sánh kết quả giữa các phiên bản có thể gồm:

- Tỷ lệ hoàn thành tác vụ.
- Thời gian hoàn thành.
- Số lỗi hoặc lần cần trợ giúp.
- Điểm đánh giá và phản hồi định tính.
- Lỗi accessibility được xác nhận theo tiêu chí đã chọn.

Nhóm người tham gia, nhiệm vụ, hướng dẫn và bối cảnh cần tương đương. Mẫu người dùng khác nhau có thể tạo chênh lệch không liên quan đến giao diện. Dữ liệu định tính cũng cần được giải thích, không chỉ cộng số comment.

### 7.4. Coverage và test suite

So sánh số lượng test pass hoặc code coverage cần kèm phạm vi:

- Test case nào được thêm/xóa/thay đổi?
- Requirement/risk nào mới có bằng chứng?
- Có test nào blocked hoặc not run?
- Code coverage đo line, branch hay loại khác?
- Test mới có assertion hữu ích hay chỉ chạy qua mã?

Coverage tăng không tự động chứng minh chất lượng tăng. Nếu thêm test không có assertion hoặc bỏ các test khó, tỷ lệ coverage có thể đẹp hơn trong khi rủi ro thực tế tăng.

## 8. Phân tích chênh lệch giữa hai phiên bản

Không nên dừng ở việc đánh dấu “khác nhau”. Cần phân loại, xác minh và tìm phạm vi ảnh hưởng.

### 8.1. Các nhóm kết quả

| Nhóm | Ý nghĩa |
|---|---|
| **New failure** | Test trước đây pass, hiện tại fail |
| **Fixed failure** | Test trước đây fail, hiện tại pass |
| **Unchanged pass** | Cả hai phiên bản đều pass |
| **Unchanged failure** | Cả hai phiên bản đều fail |
| **Newly added test** | Test chưa tồn tại trong baseline |
| **Removed/retired test** | Test không còn chạy trong phiên bản hiện tại |
| **Flaky/inconsistent** | Kết quả thay đổi giữa các lần chạy tương đương |
| **Inconclusive/blocked** | Không đủ điều kiện để kết luận |
| **Intentional behavior change** | Khác biệt được yêu cầu và phê duyệt |

### 8.2. Ma trận so sánh test

| Baseline | Current | Phân loại sơ bộ | Việc cần làm |
|---|---|---|---|
| PASS | PASS | Không có regression quan sát được | Xem xét các giới hạn bao phủ |
| PASS | FAIL | Có thể là regression | Kiểm tra test, môi trường, expected và thay đổi |
| FAIL | PASS | Có thể đã sửa defect | Xác nhận defect và chạy regression liên quan |
| FAIL | FAIL | Defect còn tồn tại hoặc cùng điều kiện chưa được xử lý | Điều tra nguyên nhân và mức độ |
| NOT RUN | PASS/FAIL | Không có baseline so sánh | Đánh giá theo expected và ghi test mới |
| PASS/FAIL | BLOCKED | Không thể so sánh lần này | Khắc phục blocker hoặc ghi rủi ro |

Đây là phân loại sơ bộ. PASS ở cả hai phiên bản không chứng minh hành vi đúng nếu test case có oracle sai hoặc không kiểm tra rủi ro cần thiết.

### 8.3. Quy trình điều tra một chênh lệch

1. Xác nhận kết quả và bằng chứng của cả hai lần chạy.
2. Xác minh build, test case, test data, môi trường và cấu hình.
3. Kiểm tra thay đổi code, requirement, dependency và feature flag.
4. Xác định khác biệt có chủ đích hay không.
5. Đối chiếu expected với test basis hiện tại.
6. Tái hiện trong điều kiện kiểm soát.
7. Xác định phạm vi ảnh hưởng và test bổ sung cần chạy.
8. Ghi kết luận, mức độ tin cậy và rủi ro còn lại.

Không tự động tạo defect cho mọi khác biệt. Có thể đó là thay đổi được phê duyệt, dữ liệu khác nhau, test flaky hoặc lỗi của chính test.

## 9. Ví dụ xuyên suốt: so sánh hai phiên bản dịch vụ tính giá

Giả sử hệ thống có quy tắc đã duyệt:

- Mã SAVE10 giảm 10% trên tiền hàng.
- Mức giảm tối đa 100.000đ.
- Phí giao hàng không được giảm.
- Phần lẻ được làm tròn xuống đến đồng nguyên.

Test case TC-PRICE-001 dùng:

- Tiền hàng: 800.000đ.
- Phí giao: 30.000đ.
- Mã: SAVE10.

Expected:

~~~text
discount = min(floor(800000 * 10 / 100), 100000)
         = 80000

total = 800000 - 80000 + 30000
      = 750000
~~~

### 9.1. Kết quả so sánh

| Thuộc tính | Baseline 3.4.0 | Current 3.5.0 | Expected |
|---|---:|---:|---:|
| Discount | 80.000đ | 83.000đ | 80.000đ |
| Shipping fee | 30.000đ | 30.000đ | 30.000đ |
| Total | 750.000đ | 747.000đ | 750.000đ |
| Status | PASS | FAIL | PASS khi actual khớp expected |

Phiên bản mới khác baseline và khác expected. Nhóm cần điều tra công thức có thể đã cộng phí giao vào cơ sở tính giảm. Sau khi xác nhận, ghi defect và bổ sung test với phí giao dương.

### 9.2. Không nhầm cải thiện tương đối với đạt yêu cầu

Giả sử cùng lúc nhóm đo p95 API báo giá:

| Chỉ số | Baseline | Current | Ngưỡng đã duyệt |
|---|---:|---:|---:|
| p95 latency | 2,4 giây | 1,8 giây | ≤ 2,0 giây |
| Error rate | 0,1% | 1,2% | < 0,5% |
| Total price correctness | 100% trong mẫu test | Có một ca sai | Tất cả ca bắt buộc đúng |

Latency có vẻ cải thiện và đạt ngưỡng riêng. Nhưng error rate vượt ngưỡng và một phép tính giá sai. Không thể kết luận phiên bản mới đạt chất lượng tổng thể.

### 9.3. Báo cáo kết luận đúng mức

Một kết luận phù hợp:

> Trên workload và môi trường đã ghi nhận, p95 của API báo giá giảm từ 2,4 giây xuống 1,8 giây. Tuy nhiên, error rate tăng từ 0,1% lên 1,2%, vượt ngưỡng 0,5%. TC-PRICE-001 cũng fail vì khoản giảm được tính là 83.000đ thay vì 80.000đ. Kết quả cho thấy cải thiện latency nhưng có regression về độ tin cậy và tính đúng giá; cần điều tra trước khi phát hành.

Kết luận này mô tả các bằng chứng riêng biệt, tránh gom mọi chỉ số thành một đánh giá “tốt hơn” hoặc “xấu hơn”.

## 10. Giới hạn của việc dùng phiên bản trước làm căn cứ

So sánh baseline là công cụ phát hiện thay đổi, không phải phép chứng minh chất lượng tuyệt đối. Cần hiểu các giới hạn sau.

### 10.1. Baseline có thể đã chứa defect

Nếu phiên bản trước sai, phiên bản mới giữ nguyên hành vi sai sẽ được đánh giá là “không thay đổi”. Một suite chỉ so sánh với baseline có thể tiếp tục pass trong khi cả hai phiên bản đều vi phạm yêu cầu.

**Cách giảm rủi ro:** luôn đối chiếu với requirement, oracle và tiêu chí chất lượng hiện tại; dùng baseline đã được xác minh ở mức phù hợp; ghi defect đã biết.

### 10.2. Yêu cầu có thể đã thay đổi

Hành vi khác phiên bản trước có thể là đúng nếu chính sách hoặc acceptance criteria thay đổi. Ngược lại, hành vi giống bản cũ có thể sai theo yêu cầu mới.

**Cách giảm rủi ro:** version hóa test basis; phân biệt regression với intentional change; không dùng expected cũ nếu yêu cầu đã được thay thế.

### 10.3. Bộ test có thể không bao phủ rủi ro

Hai phiên bản đều pass cùng một suite không chứng minh các chức năng chưa được kiểm tra là đúng. Suite có thể thiếu nhánh, dữ liệu biên, quyền, concurrency hoặc thuộc tính phi chức năng.

**Cách giảm rủi ro:** đánh giá coverage theo requirement/risk; phân tích incident và thay đổi; bổ sung test condition thay vì chỉ tăng số lượng test.

### 10.4. Môi trường và dữ liệu có thể khác

Hạ tầng, cache, database, dataset, dependency hoặc workload khác nhau có thể làm kết quả khác dù code không đổi.

**Cách giảm rủi ro:** kiểm soát điều kiện, lưu metadata, dùng dataset tương đương và ghi rõ giới hạn. Khi không thể kiểm soát, tránh kết luận nguyên nhân trực tiếp.

### 10.5. Phép đo có nhiễu và biến thiên

Performance, usability và reliability có thể thay đổi giữa các lần chạy do tải nền, mạng, scheduler, cache, người tham gia hoặc yếu tố ngẫu nhiên.

**Cách giảm rủi ro:** chạy lặp, xem phân phối, dùng phương pháp thống kê phù hợp, xác định mức biến thiên chấp nhận được và không kết luận từ một mẫu đơn lẻ.

### 10.6. Test có thể flaky hoặc oracle sai

Test pass/fail không ổn định có thể tạo chênh lệch giả. Expected bị lỗi thời hoặc tự tham chiếu có thể khiến cả hai phiên bản pass sai.

**Cách giảm rủi ro:** điều tra flaky, xác minh oracle độc lập và kiểm tra test có thực sự phân biệt hành vi đúng/sai không.

### 10.7. Thay đổi có thể có chủ đích nhưng làm mất khả năng so sánh trực tiếp

Một phiên bản mới có thể đổi API, schema, thuật toán, giao diện hoặc cách đo. Nếu cấu trúc đầu ra không còn tương đương, so sánh byte-by-byte hoặc số đo cũ có thể không còn ý nghĩa.

**Cách giảm rủi ro:** định nghĩa phép ánh xạ giữa kết quả cũ và mới, dùng tiêu chí tương đương theo nghiệp vụ, hoặc thiết lập baseline mới có phê duyệt.

### 10.8. Cải thiện một chỉ số có thể làm xấu chỉ số khác

Latency giảm nhưng error rate tăng; throughput tăng nhưng dữ liệu sai; số security finding giảm do scanner không chạy đủ rule; test chạy nhanh hơn vì một số ca bị bỏ qua.

**Cách giảm rủi ro:** đánh giá nhiều chỉ số bắt buộc và kiểm tra tính đúng, không tối ưu một metric đơn lẻ.

### 10.9. So sánh không xác định nguyên nhân

Nếu phiên bản mới thay đổi đồng thời code, database, cache, hạ tầng và dependency, chênh lệch quan sát được không cho biết yếu tố nào gây ra nó.

**Cách giảm rủi ro:** thu hẹp phạm vi thay đổi, dùng phép thử có kiểm soát, trace/profiling, thử nghiệm tách biệt hoặc triển khai canary phù hợp. Phân biệt tương quan với nguyên nhân.

### 10.10. Một phiên bản không đại diện cho xu hướng dài hạn

So sánh hai điểm có thể bị ảnh hưởng bởi một lần chạy bất thường. Nó không đủ để khẳng định hiệu năng đang cải thiện hay suy giảm qua nhiều tháng.

**Cách giảm rủi ro:** theo dõi chuỗi kết quả qua nhiều build/release với cùng phương pháp và metadata; phân tích xu hướng thay vì chỉ chọn hai điểm thuận lợi.

## 11. Khi nào so sánh trực tiếp không phù hợp?

Không nên ép so sánh trực tiếp khi:

- Yêu cầu hoặc nghiệp vụ đã thay đổi căn bản.
- API/schema cũ và mới không còn cùng semantics.
- Dataset không thể tạo tương đương và ảnh hưởng đáng kể đến kết quả.
- Môi trường đã đổi kiến trúc/hạ tầng mà không có cách hiệu chỉnh đáng tin.
- Phương pháp đo hoặc công cụ đã thay đổi mà chưa được đối chiếu.
- Baseline có defect nghiêm trọng hoặc trạng thái không xác định.
- Test suite cũ không còn chạy được hoặc không có oracle hợp lệ.

Trong các trường hợp này, có thể:

1. So sánh phần hành vi còn tương đương.
2. Tách báo cáo theo test basis cũ và mới.
3. Dùng tiêu chí tuyệt đối đã duyệt thay cho chênh lệch tương đối.
4. Thiết lập baseline mới và lưu lý do thay thế.
5. Đánh dấu kết quả INCONCLUSIVE nếu không đủ bằng chứng.

Không nên che giấu việc mất khả năng so sánh. Ghi rõ tại sao và phần nào vẫn có thể đánh giá.

## 12. So sánh output giữa hai phiên bản (differential testing)

**Differential testing** là cách đưa cùng một đầu vào hoặc một tập đầu vào tương đương vào hai implementation/phiên bản rồi so sánh kết quả để tìm khác biệt. Nó đặc biệt hữu ích khi có thể chạy song song hai phiên bản hoặc so với một implementation tham chiếu.

### 12.1. Quy trình cơ bản

1. Chọn input đại diện và input biên.
2. Chuẩn hóa môi trường và trạng thái cần thiết.
3. Gửi cùng input đến hai phiên bản trong điều kiện tương đương.
4. Thu output, trạng thái và side effect.
5. Chuẩn hóa trường không có ý nghĩa so sánh như ID ngẫu nhiên hoặc timestamp nếu được phép.
6. So sánh phần có ý nghĩa theo contract/nghiệp vụ.
7. Phân loại khác biệt và điều tra.

### 12.2. Ví dụ so sánh hai hàm tính giá

~~~python
def expected_total(item_amount, shipping_fee):
    discount = min(item_amount * 10 // 100, 100_000)
    return item_amount - discount + shipping_fee

def compare_versions(old_fn, new_fn, cases):
    differences = []
    for case in cases:
        old_result = old_fn(**case)
        new_result = new_fn(**case)
        if old_result != new_result:
            differences.append({
                "input": case,
                "old": old_result,
                "new": new_result,
            })
    return differences
~~~

Đây là mẫu minh họa, không phải harness hoàn chỉnh. Nếu phiên bản cũ được dùng làm oracle thì có nguy cơ mang defect cũ sang kết luận. Với phép tính giá, cần so cả hai phiên bản với công thức nghiệp vụ độc lập đã được duyệt.

### 12.3. Chuẩn hóa có kiểm soát

Một số khác biệt có thể được bỏ qua nếu không thuộc mục tiêu:

- Request ID hoặc trace ID ngẫu nhiên.
- Timestamp tạo bản ghi nếu chỉ cần so sánh nội dung nghiệp vụ.
- Thứ tự phần tử nếu contract không bảo đảm thứ tự.
- Giá trị đo có tolerance được phê duyệt.

Không được chuẩn hóa các khác biệt quan trọng như số tiền, trạng thái, quyền, số lượng bản ghi hoặc nội dung bảo mật chỉ để hai output giống nhau. Quy tắc chuẩn hóa cần được review và ghi lại.

## 13. Báo cáo so sánh giữa các phiên bản

Một báo cáo hữu ích cần cho người đọc biết phiên bản nào được so, mục tiêu nào, điều kiện nào, khác biệt gì và kết luận có giới hạn ra sao.

### 13.1. Thông tin bắt buộc

- Baseline build/version và current build/version.
- Requirement/test basis và phiên bản áp dụng.
- Test suite/test case version.
- Môi trường, cấu hình, dependency và dataset.
- Workload/phương pháp/công cụ nếu là phép đo.
- Kết quả từng test hoặc metric ở cả hai phiên bản.
- Chênh lệch tuyệt đối và tương đối khi có ý nghĩa.
- Phân loại khác biệt và bằng chứng.
- Giới hạn so sánh, test chưa chạy và rủi ro còn lại.

### 13.2. Mẫu bảng chênh lệch

| Test/metric | Baseline | Current | Delta | Đánh giá | Hành động |
|---|---|---|---|---|---|
| TC-PRICE-001 | PASS | FAIL | Regression nghi vấn | Actual khác expected | Tạo/điều tra defect |
| TC-AUTH-007 | FAIL | PASS | Đã cải thiện | Xác nhận defect đã sửa | Confirmation + regression |
| Search p95 | 2,4 giây | 1,8 giây | -25% | Cải thiện latency, cần xem error rate | Đối chiếu ngưỡng và tải |
| Error rate | 0,1% | 1,2% | +1,1 điểm phần trăm | Suy giảm | Điều tra |
| Test blocked | 2 | 4 | +2 | Thiếu bằng chứng ở current | Gỡ blocker |

Với tỷ lệ, phân biệt **phần trăm thay đổi tương đối** và **điểm phần trăm**. Error rate tăng từ 0,1% lên 1,2% là tăng 1,1 điểm phần trăm; tương đối là tăng 1.100% so với baseline. Hai cách diễn đạt trả lời hai câu hỏi khác nhau.

### 13.3. Mẫu kết luận

Một kết luận tốt có thể theo cấu trúc:

1. **Phạm vi:** hai build, test suite, môi trường và dữ liệu nào đã được so.
2. **Kết quả:** cải thiện, suy giảm và khác biệt chức năng nào quan sát được.
3. **Đối chiếu:** tiêu chí tuyệt đối nào đạt/chưa đạt.
4. **Độ tin cậy:** các yếu tố môi trường, nhiễu hoặc test flaky ảnh hưởng ra sao.
5. **Rủi ro còn lại:** test nào blocked/not run và vùng nào chưa bao phủ.
6. **Hành động/đề xuất:** điều tra, sửa, chạy lại hoặc xin quyết định chấp nhận rủi ro.

Tránh kết luận một câu như “bản mới tốt hơn bản cũ” khi chỉ có một metric hoặc điều kiện so sánh chưa tương đương.

## 14. Tích hợp so sánh vào quy trình phát triển

### 14.1. Trong pull request/CI

Có thể chạy:

- Unit/component test liên quan.
- Static analysis và kiểm tra contract.
- Targeted regression theo dependency.
- So sánh benchmark nhanh nếu thay đổi ảnh hưởng performance.

CI nên báo cả kết quả và metadata để developer biết chênh lệch thuộc test nào, build nào và điều kiện nào.

### 14.2. Trước release

Chạy bộ hồi quy quan trọng, system test và các phép kiểm phi chức năng theo rủi ro. So sánh với last known good hoặc previous release, đồng thời đánh giá theo tiêu chí hiện tại.

### 14.3. Sau deploy/canary

So sánh tín hiệu vận hành của nhóm canary với baseline phù hợp:

- Error rate.
- Latency percentile.
- Throughput.
- Tỷ lệ giao dịch hoàn tất.
- Số incident hoặc cảnh báo.

Phải xem xét khác biệt traffic, cohort người dùng, thời điểm và cấu hình. Canary có thể cung cấp bằng chứng vận hành nhưng không thay thế các kiểm thử cần thực hiện trước phát hành.

### 14.4. Lưu trữ baseline

Baseline cần được quản lý có phiên bản:

- Build/commit/tag.
- Test suite và test data version.
- Environment/configuration snapshot.
- Tool/workload version.
- Kết quả thô và báo cáo.
- Known defects, blocked tests và giới hạn.
- Người xác nhận và ngày tạo.

Không ghi đè baseline cũ khi tạo baseline mới. Giữ lịch sử giúp nhóm hiểu xu hướng và điều tra khi một quyết định trước đây cần được xem lại.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Coi phiên bản trước là chuẩn đúng tuyệt đối | Defect cũ tiếp tục được chấp nhận | Đối chiếu với requirement và oracle hiện tại |
| Chọn build ngay trước mà không xác minh | Baseline có thể không ổn định hoặc đã lỗi | Chọn last known good/pre-change phù hợp và ghi trạng thái |
| So sánh trên môi trường khác nhau | Gán nhầm ảnh hưởng của hạ tầng cho code | Kiểm soát hoặc ghi rõ biến môi trường |
| Chỉ nhìn p95 hoặc average | Bỏ qua error rate, throughput và phần đuôi | Xem nhiều chỉ số và phân phối |
| Sửa expected để giống baseline | Bỏ qua thay đổi yêu cầu hoặc defect | Xác minh test basis trước khi cập nhật |
| Gộp chênh lệch có chủ đích với regression | Tạo defect sai hoặc bỏ qua lỗi thật | Phân loại theo quyết định và yêu cầu |
| So sánh byte-by-byte output có trường ngẫu nhiên | Tạo false failure | Chuẩn hóa có kiểm soát |
| Bỏ qua test blocked/not run | Báo cáo bao phủ quá mức | Báo trạng thái riêng và rủi ro |
| Chỉ chạy một lần đo | Kết luận từ nhiễu | Chạy lặp, xem phân phối và độ dao động |
| Gán nguyên nhân cho một thay đổi khi nhiều biến cùng đổi | Kết luận nhân quả thiếu căn cứ | Cô lập biến và dùng bằng chứng bổ sung |

## 16. Bài tập thực hành

### Bài 1 – Chọn baseline

Nhóm có ba bản: 4.1.0 là release ổn định; 4.1.1 là hotfix chưa hoàn tất kiểm thử; 4.2.0 là bản đang đánh giá. Nên chọn baseline nào và cần ghi chú gì?

**Gợi ý:** 4.1.0 có thể là last known good và previous release phù hợp; 4.1.1 có thể được dùng thêm để phân tích chênh lệch giữa các bước nếu mục tiêu cụ thể. Ghi rõ build, known defects, test basis, môi trường và lý do chọn.

### Bài 2 – Phân biệt relative và absolute

p95 giảm từ 3,0 giây xuống 2,5 giây; yêu cầu là p95 không vượt 2 giây. Kết luận thế nào?

**Đáp án:** Cải thiện tương đối khoảng 16,7%, nhưng vẫn không đạt ngưỡng tuyệt đối 2 giây. Cần tiếp tục tối ưu hoặc có quyết định rủi ro phù hợp.

### Bài 3 – So sánh có công bằng không?

Baseline chạy với 2 instance và dataset nhỏ; current chạy với 4 instance và dataset lớn. p95 current thấp hơn. Có thể kết luận code mới nhanh hơn không?

**Đáp án:** Chưa. Hạ tầng và dữ liệu khác nhau, cần kiểm soát hoặc thiết kế phép đo tách biệt để phân tích ảnh hưởng. Ghi giới hạn và tránh gán nguyên nhân cho code.

### Bài 4 – Baseline có defect

Hai phiên bản đều cho phép khách A xem vé của B. Suite cũ pass cả hai. Điều đó chứng minh gì?

**Đáp án:** Chỉ chứng minh suite hiện tại không phát hiện khác biệt giữa hai phiên bản. Nó không chứng minh quyền truy cập đúng; cần đối chiếu yêu cầu bảo mật và bổ sung test với hai tài khoản độc lập.

### Bài 5 – Phân loại chênh lệch

API cũ trả 200 cho input không hợp lệ; API mới trả 422 theo contract đã cập nhật. Đây có phải regression không?

**Đáp án:** Không nhất thiết. Nếu contract mới đã được phê duyệt và client liên quan đã cập nhật, đây có thể là intentional change. Cần kiểm tra tương thích và tác động đến consumer.

### Bài 6 – Đọc kết quả hiệu năng

Throughput tăng 20%, nhưng error rate tăng từ 0,1% lên 1,2%. Có thể gọi là cải thiện không?

**Đáp án:** Chưa thể kết luận tổng thể. Cần xem ngưỡng error rate, loại request lỗi, latency, tính đúng và workload. Throughput tăng có thể do hệ thống xử lý nhiều request hơn nhưng từ chối nhiều giao dịch hơn.

### Bài 7 – Xử lý test flaky

Một test pass ở baseline, fail ở current, nhưng chạy lại current ba lần cho kết quả pass/fail/pass. Bước tiếp theo là gì?

**Gợi ý:** Không kết luận ngay là regression. Thu thập log, môi trường, dữ liệu, timing và dependency; điều tra flaky hoặc race condition; chạy trong điều kiện kiểm soát và phân loại khi có đủ bằng chứng.

### Bài 8 – Viết kết luận có giới hạn

Current có p95 tốt hơn, nhưng performance test dùng hạ tầng khác và một test bảo mật bị blocked. Hãy viết hai câu kết luận trung thực.

**Gợi ý:** Nêu p95 quan sát thấp hơn trong cấu hình current, nhưng không thể quy cải thiện cho code do hạ tầng khác. Test bảo mật blocked nên rủi ro tương ứng chưa có bằng chứng; cần xử lý trước quyết định phát hành hoặc ghi người chấp nhận rủi ro.

## 17. Checklist so sánh kết quả với phiên bản trước

- [ ] Mục tiêu so sánh được xác định: regression, hiệu năng, độ tin cậy hay mục tiêu khác.
- [ ] Baseline có build/version, trạng thái và lý do chọn rõ.
- [ ] Test basis và phiên bản yêu cầu được ghi cho từng lần chạy.
- [ ] Cùng test case hoặc khác biệt suite được mô tả rõ.
- [ ] Expected result vẫn có oracle hợp lệ và độc lập.
- [ ] Môi trường, cấu hình, dependency và công cụ được kiểm soát/ghi nhận.
- [ ] Dataset, trạng thái ban đầu, cache và workload tương đương khi cần.
- [ ] Phương pháp đo, warm-up, thời gian và số lần chạy được xác định.
- [ ] Chỉ số được xem cùng nhau: latency, throughput, error rate, tài nguyên và tính đúng.
- [ ] Chênh lệch được phân loại thành regression, fix, intentional change, flaky hoặc inconclusive.
- [ ] So sánh tương đối đi kèm ngưỡng tuyệt đối.
- [ ] Baseline defects, test gaps và known limitations được ghi.
- [ ] Test blocked/not run không bị tính thành pass.
- [ ] Kết luận không gán nguyên nhân nếu chưa có bằng chứng.
- [ ] Báo cáo nêu giới hạn và rủi ro còn lại.
- [ ] Baseline mới được version hóa, không ghi đè lịch sử cũ.

## 18. Ghi nhớ

**So sánh với phiên bản trước giúp nhận diện thay đổi, nhưng không tự xác định chất lượng tuyệt đối.** Baseline là điểm tham chiếu; expected result, yêu cầu hiện tại và rủi ro mới là căn cứ để đánh giá hành vi có đúng hay không.

Một phép so sánh đáng tin cần baseline được chọn có lý do, test basis rõ, môi trường/dữ liệu/phương pháp tương đương, kết quả có thể tái lập và chênh lệch được phân loại. Với số đo, hãy xem phân phối và nhiều chỉ số; với chức năng, hãy đối chiếu output và trạng thái với oracle; với bảo mật và coverage, hãy xét phạm vi và chất lượng bằng chứng.

Giới hạn quan trọng nhất là **hai phiên bản giống nhau không chứng minh cả hai đều đúng; phiên bản mới tốt hơn một metric không chứng minh toàn hệ thống tốt hơn; và chênh lệch không tự chỉ ra nguyên nhân**. Hãy báo cáo điều đã quan sát, điều chưa thể kết luận và rủi ro còn lại để hỗ trợ quyết định phát hành có căn cứ.
