# Những tình huống lặp lại có lợi khi tự động hóa

Sau mỗi lần thay đổi mã nguồn, nhóm phát triển cần xác minh các luồng quan trọng vẫn hoạt động: đăng nhập, tạo đơn, thanh toán, phân quyền và truy vấn dữ liệu. Nếu mỗi lần đều phải thao tác thủ công trên nhiều màn hình, việc kiểm tra tốn thời gian, dễ bỏ sót và làm chậm phản hồi. Đây là một ứng viên tốt cho tự động hóa, nhất là khi các bước, dữ liệu và kết quả mong đợi đã ổn định.

Tuy nhiên, việc một thao tác được lặp lại nhiều lần chưa đủ để kết luận nên tự động hóa. Một quy trình có thể lặp nhưng yêu cầu phán đoán của con người, thay đổi liên tục hoặc không có oracle rõ ràng. Tự động hóa một test không ổn định có thể tạo ra nhiều cảnh báo giả và chi phí bảo trì lớn hơn lợi ích.

**Tình huống lặp lại có lợi khi tự động hóa** thường có mục tiêu rõ, cách thực thi có thể tái hiện, expected result có thể kiểm tra bằng máy, được chạy đủ thường xuyên hoặc có rủi ro đủ cao, và có thể duy trì với chi phí hợp lý. Tự động hóa nên giúp nhóm nhận phản hồi sớm, bảo vệ hành vi quan trọng và giảm thao tác thủ công lặp lại.

Bài học thuộc chương **Thủ công và tự động** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách nhận diện ứng viên tự động hóa, đánh giá lợi ích và chi phí, tổ chức test ổn định và giữ con người ở những nơi cần phán đoán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao test lặp lại có thể mang lại lợi ích khi tự động hóa.
2. Đánh giá ứng viên theo tần suất chạy, rủi ro, độ ổn định, oracle, khả năng tái hiện và chi phí bảo trì.
3. Phân biệt “lặp lại” với “đáng tự động hóa”.
4. Nhận diện các nhóm test phù hợp như smoke, regression, API/contract, data-driven và compatibility checks.
5. Nhận diện các tình huống nên ưu tiên kiểm thử thủ công hoặc exploratory testing.
6. Ước lượng điểm hòa vốn giữa thực thi thủ công và đầu tư tự động hóa.
7. Chuẩn bị test data, môi trường, fixture và cleanup để automation chạy độc lập.
8. Tổ chức automation theo cấp độ, pipeline và mức độ rủi ro.
9. Kiểm soát flaky test, false positive, false negative và chi phí bảo trì.
10. Xây dựng lộ trình tự động hóa theo giá trị thay vì chạy theo tỷ lệ automation.

## 1. Khi nào một test lặp lại có giá trị tự động hóa?

Tự động hóa kiểm thử là dùng công cụ và chương trình để chuẩn bị điều kiện, thực hiện hành động, thu thập actual result, so sánh với expected và báo cáo kết quả. Mục tiêu là giảm thao tác lặp lại, tăng tốc phản hồi và thực hiện kiểm tra nhất quán.

Một ứng viên thường có các đặc điểm:

- **Tần suất đủ cao:** được chạy ở nhiều pull request, build, release hoặc lịch định kỳ.
- **Quy trình ổn định:** các bước và điều kiện không thay đổi liên tục.
- **Expected rõ:** có thể xác định PASS/FAIL bằng oracle đáng tin cậy.
- **Dữ liệu kiểm soát được:** có thể tạo, reset và cleanup.
- **Có thể tái hiện:** cùng điều kiện có thể chạy lại và giải thích kết quả.
- **Có giá trị rủi ro:** phát hiện sớm defect có hậu quả đáng kể.
- **Chi phí duy trì hợp lý:** test không dễ gãy khi thay đổi không liên quan.

Không phải mọi tiêu chí đều phải ở mức tối đa. Một test security quan trọng có thể đáng tự động hóa dù chỉ chạy theo release; một smoke test rất ngắn có thể đáng chạy ở mọi build. Quyết định cần dựa trên giá trị tổng thể.

### 1.1. Tần suất là một tín hiệu, không phải quyết định duy nhất

Test chạy hàng ngày có thể tiết kiệm nhiều thời gian khi tự động hóa. Nhưng test hiếm khi chạy vẫn có thể đáng tự động hóa nếu:

- Rủi ro thất bại rất cao.
- Kết quả cần bằng chứng nhất quán.
- Việc kiểm tra thủ công tốn nhiều công chuẩn bị.
- Có nhiều cấu hình hoặc biến thể phải xác minh.

Ngược lại, một thao tác được lặp hàng trăm lần nhưng không có expected rõ hoặc thay đổi liên tục có thể chưa phù hợp để tự động hóa ngay.

### 1.2. Giá trị nằm ở phản hồi đáng tin

Một test tự động chỉ có ích khi kết quả của nó giúp nhóm quyết định. Nếu test thường xuyên báo lỗi do timing, dữ liệu dùng chung hoặc môi trường không ổn định, nhóm có thể bỏ qua cảnh báo. Khi đó, số lượng test tự động tăng nhưng khả năng phát hiện defect thực tế giảm.

Hãy đánh giá cả:

- Test có phát hiện lỗi cần quan tâm không?
- Khi fail, có thể tìm nguyên nhân nhanh không?
- Kết quả có lặp lại được không?
- Test có tạo side effect hoặc làm bẩn dữ liệu không?
- Test có bị vô hiệu khi sản phẩm thay đổi hợp lệ không?

## 2. Các tiêu chí đánh giá ứng viên tự động hóa

### 2.1. Tần suất và số lần thực thi dự kiến

Ghi nhận:

- Test chạy mỗi commit, pull request, nightly, release hay theo yêu cầu?
- Có bao nhiêu nhánh hoặc cấu hình cần chạy?
- Mỗi lần chạy thủ công mất bao lâu?
- Có bao nhiêu người phải tham gia?

Test chạy càng thường xuyên, lợi ích tiết kiệm thời gian càng tích lũy. Nhưng cần tính cả thời gian chuẩn bị, điều tra failure và bảo trì automation.

### 2.2. Độ ổn định của requirement và giao diện

Test phù hợp hơn khi:

- Business rule đã được thống nhất.
- API contract hoặc UI flow tương đối ổn định.
- Dữ liệu đầu vào và hậu điều kiện rõ.
- Thay đổi có quy trình thông báo và cập nhật test.

Nếu sản phẩm đang ở giai đoạn khám phá, giao diện và hành vi thay đổi hàng ngày, nên dùng exploratory/manual testing để học trước. Khi hành vi ổn định, chuyển các phát hiện lặp lại thành regression automation.

### 2.3. Oracle và khả năng xác minh

Oracle là căn cứ để đánh giá actual result. Test tự động cần có cách kiểm tra đáng tin:

- API response theo contract.
- Trạng thái trong nguồn dữ liệu có thẩm quyền.
- Invariant hoặc công thức độc lập.
- File checksum hoặc metadata.
- Metric nằm trong ngưỡng đã thống nhất.
- Event hoặc side effect được quan sát qua test interface phù hợp.

Nếu expected phụ thuộc phán đoán chủ quan như “giao diện trông tự nhiên” hoặc “luồng này dễ hiểu”, tự động hóa hoàn toàn có thể chưa phù hợp. Có thể tự động hóa các kiểm tra cấu trúc và giữ đánh giá trải nghiệm cho con người.

### 2.4. Tính tái hiện và kiểm soát điều kiện

Test có thể tái hiện khi:

- Fixture có thể tạo lại.
- Môi trường và version được xác định.
- Đồng hồ, random seed hoặc network profile được kiểm soát khi cần.
- Dependency có thể được stub hoặc sandbox.
- Test không phụ thuộc thứ tự chạy.
- Cleanup đưa hệ thống về trạng thái dự kiến.

Không tự động hóa vội một test phụ thuộc dữ liệu production thay đổi hoặc dịch vụ ngoài không kiểm soát nếu chưa có cách xử lý kết quả bất định.

### 2.5. Mức rủi ro và hậu quả

Ưu tiên các hành vi có thể gây:

- Mất hoặc sai dữ liệu.
- Sai lệch tiền, thanh toán hoặc hoàn tiền.
- Lộ dữ liệu hoặc vượt quyền.
- Hỏng workflow cốt lõi.
- Vi phạm giới hạn hoặc invariant.
- Gián đoạn dịch vụ.

Test cho rủi ro cao có thể đáng tự động hóa ngay cả khi số lần chạy không lớn, vì kiểm tra nhất quán trước release có giá trị lớn.

### 2.6. Chi phí tạo và bảo trì

Ước lượng:

- Thời gian xây test và framework.
- Chuẩn bị môi trường và fixture.
- Thời gian chạy.
- Thời gian phân tích failure.
- Số lần test cần cập nhật khi UI/API thay đổi.
- Chi phí license/hạ tầng nếu có.
- Rủi ro flaky và false alarm.

Một test UI end-to-end dài có thể tốn nhiều công bảo trì hơn một test API hoặc component bao phủ cùng business rule. Chọn tầng thấp nhất có thể kiểm tra mục tiêu một cách đáng tin, rồi giữ các journey E2E quan trọng ở tầng system.

## 3. Những tình huống lặp lại thường có lợi khi tự động hóa

### 3.1. Smoke tests sau mỗi build hoặc deployment

Smoke test xác minh các chức năng nền tảng còn hoạt động:

- Service khởi động và health endpoint đáp ứng.
- Người dùng thử có thể đăng nhập.
- API quan trọng trả response theo contract.
- Database có thể đọc/ghi trong namespace test.
- Một luồng nghiệp vụ cốt lõi chạy được.

Smoke test thường ngắn, có expected rõ và chạy thường xuyên. Tự động hóa giúp phát hiện sớm build hoặc deployment bị lỗi trước khi nhóm chạy test sâu.

### 3.2. Regression tests cho hành vi cốt lõi

Regression test bảo vệ hành vi đã hoạt động trước đó khỏi bị phá vỡ bởi thay đổi mới.

Ứng viên tốt:

- Tính tổng đơn hàng.
- Đăng ký lớp và giới hạn capacity.
- Phân quyền đọc/ghi theo role.
- Nộp bài đúng hạn.
- Retry không tạo bản ghi trùng.
- Hoàn tiền không vượt số đã thanh toán.

Các test này có thể chạy ở nhiều pull request hoặc release vì lỗi hồi quy thường có hậu quả và cần phản hồi sớm.

### 3.3. API và contract tests

API test thường có:

- Request và response có cấu trúc rõ.
- Assertion theo schema, status, field và business rule.
- Dữ liệu có thể tạo bằng fixture.
- Không cần thao tác UI.

Contract tests kiểm tra thỏa thuận giữa consumer và provider, ví dụ field bắt buộc, enum, status và semantics của response. Chúng có thể chạy thường xuyên và nhanh hơn kiểm thử toàn bộ hành trình.

### 3.4. Kiểm tra data-driven và các giá trị biên

Khi một quy tắc cần kiểm tra với nhiều input, data-driven tests rất phù hợp:

- Giá trị ngay dưới, tại và trên giới hạn.
- Nhiều loại role hoặc trạng thái.
- Các phân vùng hợp lệ và không hợp lệ.
- Các currency, locale hoặc file type được hỗ trợ.
- Nhiều tổ hợp được chọn theo pairwise/t-way.

Thay vì viết một test mới cho từng giá trị, dùng một test procedure có dữ liệu đầu vào và expected rõ cho từng row. Mỗi row phải có tên hoặc ID để biết condition nào thất bại.

### 3.5. Kiểm tra phân quyền lặp lại

Ma trận role × action × resource thường có nhiều trường hợp và dễ bị bỏ sót khi chạy thủ công. Có thể tự động hóa:

- Role được phép thực hiện hành động.
- Role bị từ chối.
- Người dùng truy cập tài nguyên của tenant khác.
- Quyền bị thu hồi.
- Session hết hạn.
- API không tiết lộ dữ liệu khi từ chối.

Test cần fixture riêng cho principal và resource. Không dùng tài khoản admin cho mọi row vì sẽ làm mất ý nghĩa của phép kiểm tra.

### 3.6. Kiểm tra migration và tính toàn vẹn dữ liệu

Các bước migration thường lặp theo release:

- Khởi tạo schema từ phiên bản trước.
- Nạp fixture đại diện.
- Chạy migration.
- Xác minh dữ liệu và quan hệ.
- Kiểm tra khả năng rollback hoặc forward recovery theo policy.

Tự động hóa giúp phát hiện migration không tương thích trước khi triển khai. Cần dùng snapshot hoặc database thử được phép; không chạy migration test phá hủy trên dữ liệu thật.

### 3.7. Compatibility checks theo ma trận cấu hình

Nếu sản phẩm hỗ trợ nhiều browser, OS, locale hoặc device, có thể tự động hóa các kiểm tra ổn định:

- Trang và API khởi động.
- Form validation cơ bản.
- Upload/download.
- Điều hướng và chức năng cốt lõi.
- Hiển thị các thành phần có tiêu chí đo được.

Không nhất thiết chạy mọi test E2E trên mọi browser ở mỗi commit. Có thể chạy smoke trên tập đại diện ở pull request, mở rộng ma trận nightly hoặc trước release.

### 3.8. Repeated performance checks

Một số performance checks có thể tự động hóa định kỳ:

- Baseline latency/throughput.
- Benchmark hàm hoặc endpoint quan trọng.
- Kiểm tra regression vượt ngưỡng.
- Theo dõi resource usage.

Điều kiện: môi trường, workload, dữ liệu và load generator phải được kiểm soát. Performance test nhạy với nhiễu; không dùng một lần chạy đơn lẻ để kết luận khi số đo có biến thiên. Báo cáo cần nêu percentile, số mẫu, thời lượng và giới hạn môi trường.

### 3.9. Kiểm tra quy trình lặp theo lịch

Các công việc định kỳ như nightly regression, kiểm tra dữ liệu tổng hợp, health checks hoặc xác minh job nền có thể tự động hóa nếu có oracle và cơ chế xử lý cảnh báo rõ. Automation không nên chỉ gửi một thông báo “failed” mà không kèm run ID, evidence và owner.

## 4. Những tình huống nên ưu tiên kiểm thử thủ công

Tự động hóa không thay thế khả năng quan sát, đặt câu hỏi và phán đoán của người kiểm thử.

### 4.1. Exploratory testing

Khi requirement còn mơ hồ hoặc người kiểm thử cần khám phá hệ thống, manual/exploratory testing thường phù hợp:

- Thử các luồng ngoài dự kiến.
- Hình thành và kiểm tra giả thuyết trong lúc chạy.
- Quan sát phản hồi và điều chỉnh bước tiếp theo.
- Khám phá lỗi tương tác chưa được mô hình hóa.

Sau phiên khám phá, những tình huống có giá trị và có thể tái hiện nên được chuyển thành test case; phần lặp lại ổn định có thể tự động hóa.

### 4.2. Usability và trải nghiệm

Đánh giá người dùng có hiểu thông báo, tìm được chức năng, hoàn thành nhiệm vụ và cảm thấy quy trình hợp lý thường cần con người. Có thể tự động kiểm tra accessibility rule, label hoặc focus order, nhưng không thể chỉ dựa vào script để kết luận trải nghiệm tổng thể tốt.

### 4.3. Giao diện thay đổi nhanh

Trong giai đoạn thiết kế đang thay đổi liên tục, automation UI có thể cần sửa mỗi ngày. Manual testing giúp phản hồi nhanh về bố cục, nội dung và luồng trước khi đóng băng hành vi.

### 4.4. Đánh giá nội dung hoặc quyết định chủ quan

Một số nội dung cần chuyên gia đánh giá:

- Tính rõ ràng của thông báo.
- Chất lượng bản dịch.
- Tính phù hợp của tài liệu.
- Cách trình bày thông tin.
- Mức độ dễ hiểu của quy trình.

Có thể tự động hóa kiểm tra kỹ thuật như encoding, thiếu key hoặc format; đánh giá ý nghĩa vẫn cần reviewer phù hợp.

### 4.5. Test một lần hoặc ít lặp

Một kiểm tra one-off, ít rủi ro, chi phí setup lớn và không có khả năng tái sử dụng có thể không đáng tự động hóa. Dùng script nhỏ hoặc manual checklist có thể hợp lý hơn.

## 5. Tính điểm ưu tiên và ước lượng điểm hòa vốn

Không có công thức duy nhất cho mọi tổ chức. Có thể dùng mô hình định hướng để so sánh các ứng viên.

### 5.1. Các yếu tố chấm điểm

| Yếu tố | Câu hỏi |
| --- | --- |
| Frequency | Test được chạy bao nhiêu lần trong một chu kỳ? |
| Risk | Defect lọt qua có hậu quả lớn không? |
| Stability | Requirement, UI/API và môi trường có ổn định không? |
| Oracle | Có thể xác định PASS/FAIL tự động không? |
| Repeatability | Có thể reset và tái hiện điều kiện không? |
| Execution effort | Chạy thủ công tốn bao nhiêu thời gian? |
| Maintenance effort | Automation dễ gãy hoặc cần cập nhật thường xuyên không? |
| Diagnostic value | Khi fail có thể xác định nguyên nhân nhanh không? |

Nhóm có thể chấm từng yếu tố theo thang đã thống nhất, nhưng phải giữ lý do và không giả vờ rằng điểm số là phép đo chính xác tuyệt đối.

### 5.2. Mô hình chi phí đơn giản

Gọi:

- \(R\): số lần dự kiến chạy test trong kỳ.
- \(C_m\): chi phí một lần chạy thủ công, gồm chuẩn bị và ghi nhận.
- \(C_a\): chi phí một lần chạy tự động, gồm giám sát và xử lý kết quả thông thường.
- \(C_d\): chi phí ban đầu để thiết kế, viết và tích hợp automation.
- \(C_{maint}\): chi phí bảo trì trong kỳ.

Ước lượng:

\[
Cost_{manual} = R \times C_m
\]

\[
Cost_{automation} = C_d + R \times C_a + C_{maint}
\]

Tự động hóa có lợi về chi phí trực tiếp khi:

\[
R \times C_m > C_d + R \times C_a + C_{maint}
\]

Nếu \(C_m > C_a\), điểm hòa vốn gần đúng:

\[
R > \frac{C_d + C_{maint}}{C_m - C_a}
\]

Đây là mô hình đơn giản. Cần tính thêm giá trị phát hiện sớm defect, giảm thời gian release, khả năng chạy nhiều cấu hình, chi phí false alarm và hậu quả nếu lỗi lọt qua.

### 5.3. Ví dụ ước lượng

Giả sử:

- Một lần kiểm tra thủ công mất 20 phút.
- Một lần chạy tự động và xem kết quả mất 2 phút.
- Xây test mất 8 giờ.
- Bảo trì trong chu kỳ dự kiến 2 giờ.

Chênh lệch mỗi lần chạy là 18 phút. Tổng đầu tư ban đầu và bảo trì là 10 giờ, tương đương 600 phút. Điểm hòa vốn trực tiếp xấp xỉ:

\[
R > 600 / 18 \approx 34
\]

Nếu test dự kiến chạy 100 lần trong kỳ, lợi ích thời gian có thể đáng kể. Nhưng nếu UI thay đổi liên tục khiến bảo trì tăng lên 20 giờ, phép tính cần cập nhật. Đừng dùng số lần chạy dự kiến quá lạc quan để biện minh cho automation.

### 5.4. Lợi ích ngoài thời gian

Automation có thể tạo thêm giá trị:

- Phản hồi trong vài phút thay vì chờ người kiểm thử.
- Chạy ngoài giờ làm việc.
- Kiểm tra nhiều biến thể dữ liệu nhất quán.
- Giảm thao tác thủ công lặp.
- Lưu evidence và lịch sử run.
- Phát hiện regression sớm hơn.

Giá trị này cần được cân nhắc cùng chi phí bảo trì và độ tin cậy.

## 6. Quy trình chọn và chuyển test sang automation

### Bước 1 – Lập danh sách test đang lặp

Thu thập từ regression suite, checklist release, smoke test, báo cáo thủ công và incident. Ghi tần suất, thời gian, risk, người thực hiện và các lần fail trước.

### Bước 2 – Làm rõ test objective và expected

Mỗi ứng viên phải có:

- Objective.
- Preconditions.
- Input và test data.
- Steps.
- Expected result.
- Oracle/evidence.
- Cleanup.

Nếu test chưa có expected rõ, hãy cải thiện thiết kế trước khi tự động hóa.

### Bước 3 – Đánh giá tính ổn định

Kiểm tra requirement, API/UI, dữ liệu, môi trường và dependency. Xác định yếu tố động và cách kiểm soát. Không che sự bất ổn bằng retry vô hạn hoặc tăng timeout tùy tiện.

### Bước 4 – Chọn tầng tự động hóa

Chọn tầng phù hợp với mục tiêu:

- Unit cho logic nhỏ.
- Component cho hành vi của một thành phần.
- API/integration cho contract và tương tác service.
- UI/E2E cho một số hành trình người dùng cốt lõi.

Ưu tiên kiểm tra ở tầng thấp nhất có thể xác minh mục tiêu đáng tin. Dùng E2E cho những rủi ro chỉ quan sát được khi nhiều thành phần kết hợp.

### Bước 5 – Chuẩn bị dữ liệu và môi trường

Tạo fixture độc lập, namespace riêng, stub/mock/fake phù hợp, secret reference an toàn và cleanup rõ. Ghi build, version và cấu hình cần thiết để tái hiện.

### Bước 6 – Xây một pilot nhỏ

Chọn một test có giá trị rõ và phạm vi vừa phải. Đo:

- Thời gian viết.
- Thời gian chạy.
- Tỷ lệ flaky.
- Thời gian điều tra failure.
- Chi phí cập nhật sau thay đổi.
- Defect thực tế được phát hiện.

### Bước 7 – Tích hợp pipeline

Đặt test ở thời điểm phù hợp:

- Pull request: test nhanh, phản hồi sớm.
- Merge/main: regression và integration cần thiết.
- Nightly: ma trận rộng hoặc test lâu hơn.
- Pre-release: test risk cao và journey quan trọng.

Không chạy mọi test ở mọi giai đoạn nếu điều đó làm pipeline quá chậm hoặc tạo nhiễu.

### Bước 8 – Review và bảo trì

Theo dõi flaky test, failure không liên quan sản phẩm, thời gian chạy và chi phí sửa. Loại bỏ hoặc thiết kế lại test không còn giá trị. Automation là tài sản cần được review như code sản phẩm.

## 7. Phân tầng automation và chiến lược chạy

### 7.1. Test nhanh ở tầng thấp

Unit và component tests thường nhanh, ít phụ thuộc môi trường và phù hợp chạy thường xuyên. Chúng có thể bao phủ nhiều phân vùng dữ liệu, nhánh và boundary.

### 7.2. Integration/API tests cho ranh giới

Dùng để kiểm tra:

- Request/response contract.
- Database transaction.
- Queue và event.
- Authentication/authorization.
- Retry và idempotency.

Có thể stub dependency ngoài phạm vi, nhưng cần có contract/integration tests bổ sung với dependency thật hoặc sandbox khi rủi ro yêu cầu.

### 7.3. E2E cho hành trình quan trọng

E2E thường chậm và dễ phụ thuộc UI, browser, network, dữ liệu và nhiều service. Giữ số lượng có chủ đích:

- Đăng nhập và hoàn thành nhiệm vụ cốt lõi.
- Đặt hàng/thanh toán trong sandbox.
- Nộp bài và xem trạng thái.
- Một số luồng phân quyền quan trọng.

Không cần kiểm tra mọi tổ hợp dữ liệu qua UI nếu API/component test đã xác minh quy tắc đó.

### 7.4. Lịch chạy theo giá trị

| Thời điểm | Nhóm test thường phù hợp |
| --- | --- |
| Mỗi commit/pull request | Unit, component, lint/static checks, smoke API nhanh |
| Sau merge | Integration và regression trọng yếu |
| Nightly | Ma trận dữ liệu/config rộng, browser compatibility, test lâu |
| Trước release | Risk-based regression, E2E cốt lõi, migration và security checks theo scope |
| Theo lịch vận hành | Synthetic checks, health và performance baseline có kiểm soát |

Lịch thực tế phụ thuộc tốc độ pipeline, rủi ro và tài nguyên. Ghi rõ test nào là release gate và test nào cung cấp tín hiệu theo dõi.

## 8. Dữ liệu, môi trường và khả năng chạy lặp

### 8.1. Test phải tự chuẩn bị trạng thái cần thiết

Không nên giả định test trước đã tạo user hoặc record. Mỗi test cần:

- Tạo fixture hoặc yêu cầu trạng thái ban đầu.
- Dùng ID duy nhất hoặc namespace theo run.
- Xác minh setup thành công.
- Thực hiện test.
- Thu evidence.
- Cleanup đúng phạm vi.

Nếu test cố ý phụ thuộc chuỗi sự kiện, hãy mô tả nó là scenario có thứ tự và có cơ chế khôi phục rõ.

### 8.2. Kiểm soát dữ liệu dùng chung

Test chạy song song có thể tranh chấp:

- Account.
- Inventory/capacity.
- Queue.
- Email inbox.
- File name hoặc storage key.
- Database row.

Dùng namespace riêng, fixture riêng hoặc lock có giới hạn. Không cleanup tài nguyên của test khác.

### 8.3. Thời gian và ngẫu nhiên

Nếu test phụ thuộc thời gian, dùng clock abstraction hoặc fixture timestamp. Nếu dùng random data, lưu seed và input khi fail. Tránh test dựa vào thời gian hệ thống hoặc dữ liệu ngẫu nhiên không được ghi nhận.

### 8.4. Dependency ngoài

Chọn mock/stub/fake cho test cần cô lập; dùng sandbox hoặc dependency thật cho test tích hợp. Báo cáo cần nói rõ phần nào đã được thay thế. Một test chạy với stub không chứng minh provider thật hoạt động.

## 9. Flaky tests và false confidence

### 9.1. Flaky test là gì?

Flaky test có lúc PASS, lúc FAIL trong điều kiện được cho là tương đương mà không có thay đổi sản phẩm giải thích được.

Nguyên nhân thường gặp:

- Race condition hoặc đồng bộ sai.
- Sleep cố định không phù hợp.
- Dữ liệu dùng chung.
- Dependency ngoài không ổn định.
- Locator UI thay đổi.
- Clock/timezone không kiểm soát.
- Resource contention.
- Assertion dựa vào thứ tự không được đảm bảo.

### 9.2. Retry không phải cách sửa gốc

Retry có thể hữu ích để thu thêm evidence hoặc xử lý lỗi tạm thời theo policy, nhưng retry vô hạn khiến failure thật bị che. Nếu test chỉ PASS sau vài lần retry, cần điều tra nguyên nhân và phân loại rõ.

Không nên tự động chuyển test flaky thành PASS mà không lưu các lần fail. Theo dõi tỷ lệ retry, lần fail đầu, môi trường và evidence.

### 9.3. Quarantine có kiểm soát

Nếu test gây nhiễu pipeline, có thể tạm cách ly theo quy trình:

- Ghi lý do và owner.
- Ghi risk đang không được gate.
- Có thời hạn hoặc điều kiện đưa lại.
- Theo dõi defect liên quan.
- Không coi test quarantined là coverage đã đạt.

Quarantine không nên trở thành nơi chứa test lỗi vô thời hạn.

### 9.4. False confidence

Một suite có hàng nghìn test vẫn có thể bỏ sót defect nếu:

- Expected sai hoặc quá dễ dãi.
- Test chỉ kiểm tra status code.
- Dùng stub cho tất cả dependency.
- Dữ liệu không đại diện.
- Không có negative/security tests.
- Automation không chạy trên build thực tế.

Đánh giá automation bằng khả năng bảo vệ risk và phát hiện defect, không chỉ số lượng test hoặc tỷ lệ tự động hóa.

## 10. Bảo trì test tự động

### 10.1. Khi requirement thay đổi

Review:

- Objective còn đúng không?
- Expected và oracle có cần cập nhật?
- Test có còn đại diện risk?
- Có test cũ trở nên trùng hoặc lỗi thời?

Không cập nhật expected chỉ để phù hợp actual mới nếu chưa có thay đổi requirement được duyệt.

### 10.2. Khi UI/API thay đổi

Ưu tiên selector/contract ổn định:

- Dùng semantic locator hoặc test ID có quản lý.
- Tránh phụ thuộc CSS class ngẫu nhiên.
- Dùng API schema/version rõ.
- Tách test data khỏi code test.
- Giữ helper nhỏ và có tên theo nghiệp vụ.

### 10.3. Khi test chậm

Đo thời gian theo từng bước:

- Setup.
- Khởi tạo môi trường.
- Thực thi.
- Chờ bất đồng bộ.
- Thu evidence.
- Cleanup.

Tối ưu nguyên nhân thật: giảm setup trùng, chuyển test xuống tầng thấp phù hợp, chạy song song có cô lập, hoặc bỏ bước không thuộc objective. Không giảm assertion quan trọng chỉ để tăng tốc.

### 10.4. Khi test không còn giá trị

Có thể xóa hoặc thiết kế lại nếu:

- Requirement không còn áp dụng.
- Test trùng với test khác có bằng chứng tốt hơn.
- Không phát hiện risk mới và chi phí cao.
- Test không thể ổn định dù đã xử lý nguyên nhân.
- Tầng test khác bảo vệ cùng mục tiêu hiệu quả hơn.

Quyết định cần được review và giữ traceability cho risk quan trọng.

## 11. Chỉ số đánh giá hiệu quả automation

Không dùng một chỉ số duy nhất. Có thể theo dõi:

| Chỉ số | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| Automation execution time | Thời gian chạy | Cần so với thời gian phản hồi mong muốn |
| Flaky rate | Tỷ lệ run không ổn định | Cao cho thấy test hoặc môi trường thiếu ổn định |
| Maintenance effort | Công bảo trì | So với lợi ích lặp lại |
| Defect detection | Defect thực tế được phát hiện | Đánh giá theo severity/risk, không chỉ số lượng |
| Escaped defects | Defect lọt qua test | Giúp nhận diện khoảng trống coverage/oracle |
| Failure diagnosis time | Thời gian hiểu failure | Test tốt cần evidence và message hữu ích |
| Coverage by risk | Risk có test phù hợp | Không đồng nhất với line/branch coverage |
| Reuse across pipeline | Số nơi test được dùng | Phải đảm bảo cùng điều kiện và mục tiêu |

Tỷ lệ automation cao không tự động chứng minh chất lượng cao. Một nhóm có ít test nhưng bao phủ đúng risk và có verdict đáng tin có thể hiệu quả hơn nhóm có rất nhiều test UI flaky.

## 12. Ví dụ xuyên suốt: tự động hóa regression cho đăng ký lớp

### 12.1. Hành vi cần bảo vệ

Quy tắc:

- Học viên ACTIVE được đăng ký lớp OPEN còn chỗ.
- Không vượt capacity.
- Không có hai registration CONFIRMED cho cùng học viên/lớp.
- Retry cùng idempotency key không tạo bản ghi trùng.
- Người không có quyền không xem được registration của người khác.

Các hành vi này chạy thường xuyên sau thay đổi backend và có rủi ro dữ liệu/quyền.

### 12.2. Phân loại ứng viên

| Test | Tần suất | Oracle | Rủi ro | Khuyến nghị |
| --- | --- | --- | --- | --- |
| Đăng ký khi còn chỗ | Mỗi PR/release | Rõ | Cao | Tự động hóa API/integration |
| Lớp vừa đầy | Mỗi PR | Rõ | Cao | Data-driven boundary test |
| Retry cùng key | Mỗi PR/release | Rõ | Cao | Tự động hóa với fault injection |
| Hai request tranh chỗ cuối | Nightly/release | Invariant rõ, cần điều khiển concurrency | Cao | Tự động hóa chuyên biệt |
| Người khác truy cập registration | Mỗi PR/release | Rõ | Rất cao | Tự động hóa authorization matrix |
| Đánh giá thông báo có dễ hiểu không | Theo thiết kế | Cần phán đoán | Trung bình | Manual review, có thể hỗ trợ kiểm tra kỹ thuật |

### 12.3. Một test tự động cho retry

**Objective:** retry cùng idempotency key không tạo registration thứ hai.

**Arrange:**

- Tạo học viên A ACTIVE.
- Tạo lớp L-101 OPEN còn chỗ.
- Đảm bảo chưa có registration của A.
- Cấu hình fault proxy hoặc test double để response đầu bị mất sau điểm xử lý đã xác định.

**Act:**

1. Gửi request đăng ký với key K-TEST-01.
2. Mô phỏng response không tới client sau khi server đã xử lý.
3. Retry cùng payload và cùng key.

**Assert:**

- Có đúng một registration cho A/L-101.
- Trạng thái cuối theo contract.
- Retry trả kết quả nhất quán.
- Không phát event xác nhận trùng.
- Capacity không bị giảm hai lần.

### 12.4. Vì sao test này đáng tự động hóa?

- Có thể chạy lại trên mỗi thay đổi liên quan đăng ký.
- Expected dựa trên invariant rõ.
- Tình huống mất response khó tái hiện thủ công.
- Lỗi có thể tạo dữ liệu trùng và sai capacity.
- Có thể dùng fixture và fault injection để kiểm soát điều kiện.

### 12.5. Điều test này chưa chứng minh

Nếu dùng stub cho database hoặc event broker, test chưa chứng minh transaction và delivery thật. Cần integration test bổ sung ở ranh giới cần xác minh. Nếu concurrency được mô phỏng bằng hai request tuần tự, test chưa chứng minh race condition; cần test concurrency riêng.

## 13. Bài tập thực hành: chọn ứng viên tự động hóa

Một nhóm có các hoạt động kiểm thử:

| Hoạt động | Đặc điểm |
| --- | --- |
| A. Kiểm tra API tính tổng đơn hàng | Chạy mỗi pull request; rule ổn định; expected chính xác |
| B. Đánh giá giao diện mới có dễ hiểu không | Chỉ có thiết kế thử nghiệm; nội dung thay đổi hàng ngày |
| C. Kiểm tra quyền truy cập theo 8 role và 4 loại tài nguyên | Chạy trước mỗi release; expected theo policy |
| D. Kiểm tra thủ công một báo cáo hiếm khi thay đổi | Chạy một lần mỗi năm; setup automation tốn nhiều ngày |
| E. Kiểm tra retry sau timeout của payment sandbox | Chạy trước release; có thể mô phỏng timeout; rủi ro tài chính cao |
| F. Khám phá hành vi trên thiết bị mới chưa có trong ma trận | Chưa biết đầy đủ expected; cần quan sát |

### Câu hỏi

1. Hoạt động nào nên ưu tiên tự động hóa?
2. Hoạt động nào nên ưu tiên manual/exploratory?
3. Có hoạt động nào nên kết hợp hai cách?
4. Với hoạt động C, nên tổ chức dữ liệu và assertion ra sao?
5. Với hoạt động E, cần kiểm tra side effect nào?
6. Nếu test tự động thường xuyên fail do environment timeout không ổn định, xử lý thế nào?

### Lời giải định hướng

**1. Ưu tiên tự động hóa:** A, C và E. A có tần suất cao và oracle chính xác; C có ma trận quyền lớn, lặp lại và rủi ro cao; E có tình huống khó tạo thủ công và hậu quả lớn.

**2. Ưu tiên manual/exploratory:** B, D và F. B còn thay đổi và cần phán đoán trải nghiệm; D ít lặp nên có thể không hòa vốn; F cần khám phá để hình thành test basis.

**3. Kết hợp:** B có thể tự động kiểm tra accessibility, layout constraints hoặc link/label sau khi giao diện ổn định, trong khi usability vẫn cần người dùng/reviewer. F sau khi khám phá có thể chuyển phát hiện ổn định thành regression.

**4. Hoạt động C:** tạo fixture cho từng role và resource owner/tenant; dùng data-driven matrix; assert cả quyền được phép và bị từ chối; kiểm tra response không lộ dữ liệu và persisted state không đổi khi bị từ chối.

**5. Hoạt động E:** kiểm tra số giao dịch, refund/authorization reference, order state, idempotency key, event/outbox và thông báo; bảo đảm retry không tạo side effect trùng. Dùng sandbox và dữ liệu giả.

**6. Environment timeout:** lưu failure đầu và trace; xác minh readiness, dependency, network và resource; phân biệt environment BLOCKED với product FAIL; ổn định môi trường hoặc kiểm soát stub/fault injection; không retry vô hạn để che failure.

## 14. Những sai lầm thường gặp khi tự động hóa

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tự động hóa mọi thao tác lặp | Tăng chi phí cho test ít giá trị | Đánh giá risk, oracle và maintenance |
| Chạy theo tỷ lệ automation | Có nhiều test nhưng không bảo vệ đúng risk | Theo dõi defect detection và risk coverage |
| Tự động hóa khi requirement chưa ổn định | Test gãy liên tục | Manual/exploratory trước, automation sau |
| Chỉ assert status code | PASS giả khi dữ liệu sai | Kiểm tra state và invariant quan trọng |
| E2E cho mọi condition | Pipeline chậm và khó chẩn đoán | Chọn tầng test phù hợp |
| Dùng dữ liệu dùng chung | Test ảnh hưởng lẫn nhau | Fixture/namespace riêng |
| Retry để che flaky | Bỏ sót defect và mất tín hiệu | Điều tra nguyên nhân gốc |
| Không lưu evidence | Khó phân tích failure | Gắn run ID, trace và actual |
| Không bảo trì test | Automation trở thành gánh nặng | Review và loại bỏ test lỗi thời |
| Stub toàn bộ dependency | Không có bằng chứng tích hợp thật | Bổ sung contract/integration checks |
| Tự động hóa đánh giá chủ quan | Kết luận không đáng tin | Giữ con người ở bước phán đoán |

## 15. Checklist quyết định tự động hóa

### Giá trị

- [ ] Test có tần suất hoặc rủi ro đủ lớn?
- [ ] Thực thi thủ công tốn thời gian hoặc dễ bỏ sót?
- [ ] Automation giúp phản hồi sớm hoặc mở rộng cấu hình?
- [ ] Có người sở hữu và sử dụng kết quả?

### Thiết kế

- [ ] Objective và expected rõ?
- [ ] Oracle độc lập và có thể kiểm tra bằng máy?
- [ ] Requirement/API/UI đủ ổn định?
- [ ] Test data, environment và cleanup có thể kiểm soát?
- [ ] Có thể chạy độc lập và tái hiện?

### Chi phí và vận hành

- [ ] Đã ước lượng chi phí xây, chạy, điều tra và bảo trì?
- [ ] Điểm hòa vốn hoặc lợi ích risk đã được xem xét?
- [ ] Chọn tầng test phù hợp?
- [ ] Pipeline có lịch chạy và release gate rõ?
- [ ] Flaky rate và failure diagnosis được theo dõi?

### Giới hạn

- [ ] Phần nào được mock/stub/fake đã được ghi?
- [ ] Có kiểm thử tích hợp thật ở ranh giới quan trọng?
- [ ] Phán đoán usability/nội dung vẫn có người đánh giá?
- [ ] Test không được tính là coverage nếu đang quarantine hoặc chưa thực thi?
- [ ] Có kế hoạch cập nhật hoặc loại bỏ test lỗi thời?

**Ghi nhớ:** tự động hóa có lợi khi test được chạy đủ thường xuyên hoặc bảo vệ rủi ro quan trọng, có objective và oracle rõ, dữ liệu/môi trường kiểm soát được và chi phí bảo trì hợp lý. Ưu tiên smoke, regression, API/contract, boundary, permission matrix và các tình huống retry khó tái hiện. Giữ exploratory, usability và đánh giá chủ quan cho con người; sau khi khám phá, chuyển các phát hiện ổn định thành regression phù hợp. Đo giá trị bằng phản hồi đáng tin và risk được bảo vệ, không chỉ bằng số lượng script.
