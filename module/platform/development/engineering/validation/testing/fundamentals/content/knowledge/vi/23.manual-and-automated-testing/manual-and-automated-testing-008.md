# Chọn mức tự động hóa dựa trên rủi ro và khả năng quan sát

Không phải mọi hoạt động kiểm thử đều nên được tự động hóa, và không phải mọi kiểm thử thủ công đều có thể thay bằng một script. Một luồng thanh toán quan trọng có thể cần kiểm tra tự động mỗi lần thay đổi code, nhưng trải nghiệm người dùng lần đầu với một quy trình mới có thể cần người kiểm thử quan sát, đặt câu hỏi và khám phá những cách sử dụng chưa được dự đoán. Quyết định đúng phụ thuộc vào rủi ro nếu lỗi xảy ra, khả năng quan sát kết quả, mức độ lặp lại, độ ổn định của môi trường và chi phí duy trì.

**Tự động hóa kiểm thử** là việc dùng công cụ hoặc chương trình thực hiện một phần hay toàn bộ thao tác kiểm thử, thu thập kết quả và đánh giá điều kiện mong đợi. **Kiểm thử thủ công** là hoạt động con người trực tiếp thực hiện hoặc điều khiển kịch bản, quan sát và đánh giá kết quả. Hai cách có thể kết hợp trong cùng một chiến lược.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào cách lựa chọn mức tự động hóa phù hợp dựa trên rủi ro và khả năng quan sát, thay vì đặt mục tiêu tự động hóa càng nhiều càng tốt.

Sau bài học, người học có thể:

- Phân biệt kiểm thử thủ công, tự động hóa một phần và tự động hóa hoàn toàn.
- Đánh giá ứng viên tự động hóa theo rủi ro, tần suất, độ ổn định, khả năng quan sát và chi phí vòng đời.
- Xác định khi nào kiểm thử khám phá, đánh giá trải nghiệm hoặc điều tra lỗi cần con người trực tiếp tham gia.
- Thiết kế mức quan sát đủ để test tự động đưa ra kết luận đáng tin cậy.
- Chọn test level và thời điểm chạy phù hợp trong quy trình phát triển.
- Ước lượng lợi ích và chi phí của automation, bao gồm xây dựng, vận hành và bảo trì.
- Chuẩn bị dữ liệu, môi trường và cơ chế cleanup để test lặp lại được.
- Nhận diện flaky test, số liệu automation gây hiểu nhầm và rủi ro tự động hóa sai mục tiêu.
- Xây dựng lộ trình tự động hóa theo ưu tiên rủi ro và bằng chứng.

## 1. Mục tiêu của tự động hóa kiểm thử

Tự động hóa giúp thực hiện các phép kiểm thử có quy trình rõ ràng, lặp lại được và có thể thu thập kết quả nhất quán. Nó đặc biệt hữu ích khi một hành vi cần được xác minh thường xuyên hoặc cần chạy trên nhiều bộ dữ liệu, cấu hình hay môi trường.

Một chiến lược automation tốt có thể:

- Phát hiện regression sớm sau thay đổi code.
- Chạy lại cùng kịch bản với dữ liệu và cấu hình xác định.
- Kiểm tra nhiều tổ hợp đầu vào và giá trị biên.
- Thực hiện các thao tác lặp lại với độ chính xác ổn định.
- Kiểm tra API, dữ liệu, giao thức và tích hợp.
- Đo latency, throughput hoặc tài nguyên trong điều kiện đã định nghĩa.
- Tạo báo cáo và bằng chứng có thể truy vết.

Tuy nhiên, automation không tự tạo ra test case tốt, oracle đúng hoặc dữ liệu đáng tin cậy. Một script chạy nhanh nhưng kiểm tra sai điều kiện có thể tạo false confidence. Một suite lớn nhưng thường xuyên flaky có thể làm nhóm mất niềm tin và bỏ qua cảnh báo thật.

### 1.1. Tự động hóa là phương tiện

Mục tiêu cuối cùng là giảm rủi ro sản phẩm và tăng tốc phản hồi về chất lượng. Số lượng script, tỷ lệ test tự động hoặc số giờ chạy không phải mục tiêu độc lập.

Ví dụ:

- Tự động hóa 100 test ít rủi ro nhưng không kiểm tra luồng thanh toán quan trọng có thể không cải thiện mức bảo vệ cần thiết.
- Tự động hóa một test đầu cuối rất dài nhưng không ổn định có thể làm pipeline chậm và khó chẩn đoán.
- Một phiên kiểm thử khám phá ngắn có thể phát hiện vấn đề usability mà một bộ regression tự động không được thiết kế để nhận ra.

Vì vậy, quyết định cần bắt đầu từ câu hỏi: **rủi ro nào cần giảm, và loại bằng chứng nào giúp giảm rủi ro đó?**

## 2. Phân biệt thủ công, tự động và kết hợp

### 2.1. Kiểm thử thủ công

Người kiểm thử thực hiện thao tác, quan sát kết quả và sử dụng phán đoán để đánh giá. Công cụ có thể hỗ trợ ghi màn hình, tạo dữ liệu, truy vấn hoặc quản lý test case, nhưng con người vẫn đưa ra đánh giá chính.

Phù hợp khi:

- Cần khám phá hành vi chưa được mô tả đầy đủ.
- Cần đánh giá cảm nhận, mức dễ hiểu hoặc tính thuận tiện.
- Cần quan sát các vấn đề thị giác, nội dung hoặc tương tác bất ngờ.
- Kịch bản thay đổi liên tục và chưa đủ ổn định để mã hóa.
- Cần điều tra failure hoặc phân tích nguyên nhân chưa biết.
- Số lần chạy ít và chi phí xây automation không hợp lý.

Giới hạn:

- Tốn thời gian cho thao tác lặp.
- Kết quả có thể khác giữa người thực hiện.
- Khó mở rộng số lượng dữ liệu hoặc cấu hình.
- Dễ bỏ sót bước khi quy trình dài.
- Bằng chứng và khả năng tái lập phụ thuộc cách ghi nhận.

### 2.2. Kiểm thử tự động

Một script, framework hoặc dịch vụ thực hiện các bước và đánh giá kết quả theo điều kiện đã lập trình.

Phù hợp khi:

- Kịch bản lặp lại thường xuyên.
- Kết quả có oracle rõ.
- Dữ liệu và môi trường có thể kiểm soát.
- Cần chạy nhanh sau mỗi thay đổi.
- Cần nhiều biến thể đầu vào hoặc cấu hình.
- Cần thực hiện kiểm tra hiệu năng, giao thức hoặc dữ liệu ở quy mô lớn.

Giới hạn:

- Cần chi phí thiết kế và bảo trì.
- Dễ tạo false confidence nếu assertion yếu.
- Có thể flaky do môi trường, thời gian hoặc dữ liệu dùng chung.
- Không tự đánh giá tốt những khía cạnh mang tính cảm nhận nếu không có tiêu chí đo được.
- Cần người chịu trách nhiệm khi test fail và cập nhật hợp đồng.

### 2.3. Tự động hóa một phần

Con người quyết định mục tiêu, dữ liệu hoặc cách khám phá; công cụ hỗ trợ thực hiện thao tác, thu thập bằng chứng hoặc kiểm tra một số điều kiện.

Ví dụ:

- Người kiểm thử khám phá một luồng mới và dùng công cụ ghi lại thao tác để tạo kịch bản regression ban đầu.
- Người kiểm thử thực hiện usability session, còn công cụ thu thập thời gian hoàn thành, lỗi form và hành vi điều hướng.
- Người kiểm thử kiểm tra thủ công trên thiết bị thật, trong khi script thu thập log, network trace và thông tin phiên bản.
- Công cụ sinh dữ liệu, người kiểm thử lựa chọn các trường hợp có ý nghĩa và đánh giá kết quả bất thường.

Đây thường là lựa chọn hợp lý trong giai đoạn yêu cầu hoặc giao diện còn thay đổi.

### 2.4. Ma trận so sánh

| Tiêu chí | Thủ công | Tự động | Kết hợp |
| --- | --- | --- | --- |
| Khám phá điều chưa biết | Mạnh | Phụ thuộc kịch bản đã biết | Mạnh |
| Lặp lại chính xác | Phụ thuộc người thực hiện | Mạnh khi ổn định | Mạnh với phần được script hóa |
| Nhiều dữ liệu và cấu hình | Tốn công | Có thể mở rộng | Có thể chọn lọc |
| Đánh giá cảm nhận | Phù hợp | Hạn chế nếu không có thước đo | Phù hợp |
| Regression thường xuyên | Tốn thời gian | Phù hợp | Phù hợp |
| Chi phí ban đầu | Thường thấp hơn | Cần đầu tư | Trung bình |
| Chi phí duy trì | Tăng theo số lần lặp | Có thể cao nếu test dễ vỡ | Phụ thuộc phần tự động |
| Khả năng mở rộng | Hạn chế bởi thời gian con người | Phụ thuộc hạ tầng | Có thể cân bằng |

Không có phương pháp nào luôn tốt hơn. Cần chọn theo mục tiêu và bằng chứng cần có.

## 3. Đánh giá rủi ro trước khi chọn automation

Rủi ro kiểm thử là khả năng một defect gây hậu quả trong bối cảnh sử dụng. Có thể xem xét xác suất xảy ra, mức tác động, khả năng phát hiện, mức phơi nhiễm và khả năng khôi phục.

### 3.1. Các yếu tố rủi ro

**Tác động (impact):**

- Mất tiền hoặc tính toán sai.
- Mất, sai hoặc lộ dữ liệu.
- Người dùng không thể hoàn thành tác vụ cốt lõi.
- Vi phạm quyền, chính sách hoặc quy định.
- Dịch vụ ngừng hoạt động hoặc ảnh hưởng dây chuyền.
- Khó khôi phục dữ liệu hoặc giao dịch.

**Khả năng xảy ra (likelihood):**

- Code thay đổi thường xuyên.
- Logic phức tạp hoặc có nhiều nhánh.
- Có lịch sử defect tương tự.
- Phụ thuộc nhiều hệ thống.
- Dữ liệu hoặc trạng thái dễ biến động.
- Nhiều người dùng hoặc request đồng thời.

**Khả năng phát hiện (detectability):**

- Có thể quan sát lỗi ngay qua response hoặc trạng thái không?
- Có log, metric, trace hoặc audit đủ để xác định không?
- Failure có thể chỉ xuất hiện sau nhiều giờ hoặc ở một hệ thống khác không?
- Test có oracle độc lập để xác định kết quả đúng không?

**Mức phơi nhiễm (exposure):**

- Bao nhiêu người dùng hoặc giao dịch bị ảnh hưởng?
- Chức năng có được dùng thường xuyên không?
- Có chạy trên nhiều nền tảng, khu vực hoặc cấu hình không?

**Khả năng khôi phục (recoverability):**

- Có thể hoàn tác hoặc sửa dữ liệu không?
- Có thể retry an toàn không?
- Có cần đối soát thủ công hoặc hỗ trợ khách hàng không?

### 3.2. Ma trận ưu tiên đơn giản

Có thể dùng thang điểm 1–5 cho tác động và khả năng xảy ra:

\[
Risk\ Score = Impact \times Likelihood
\]

| Điểm | Mức ưu tiên tham khảo | Hướng xử lý |
| --- | --- | --- |
| 1–4 | Thấp | Kiểm tra cơ bản; cân nhắc thủ công hoặc automation khi có sẵn. |
| 5–9 | Trung bình | Có regression test phù hợp; ưu tiên tự động nếu lặp thường xuyên. |
| 10–15 | Cao | Cần bằng chứng có hệ thống, thường kết hợp tự động và review thủ công. |
| 16–25 | Rất cao | Ưu tiên test tự động ở nhiều lớp, kiểm tra phục hồi và giám sát bổ sung. |

Đây là cách sắp xếp tương đối, không phải công thức tiêu chuẩn bắt buộc. Nhóm cần điều chỉnh thang điểm theo lĩnh vực và chính sách rủi ro. Một sự cố có tác động nghiêm trọng nhưng xác suất thấp vẫn có thể cần kiểm tra chuyên biệt.

### 3.3. Rủi ro quyết định mức kiểm tra, không quyết định duy nhất cách thực hiện

Rủi ro cao không có nghĩa mọi test đều phải tự động hóa. Ví dụ, một quy trình mới xử lý hồ sơ nhạy cảm có thể cần:

- Review thủ công về quy tắc và trải nghiệm.
- Unit test tự động cho logic phân quyền.
- API integration test cho xác thực và persistence.
- Security test chuyên biệt.
- E2E test cho hành trình quan trọng.

Tự động hóa cung cấp sự lặp lại; con người đánh giá những khía cạnh chưa thể mô tả đầy đủ bằng assertion.

## 4. Khả năng quan sát quyết định test có thể kết luận hay không

Một test tự động chỉ đáng tin khi nó có thể nhận biết kết quả thực tế và so sánh với oracle. Nếu không quan sát được trạng thái hoặc side effect quan trọng, script có thể kết thúc mà không biết chức năng đã thành công hay thất bại.

**Khả năng quan sát (observability)** trong kiểm thử là mức độ mà trạng thái và hành vi của hệ thống có thể được suy ra từ các tín hiệu như response, dữ liệu, event, log, metric, trace hoặc giao diện.

### 4.1. Các nguồn quan sát

| Nguồn | Có thể xác minh | Giới hạn thường gặp |
| --- | --- | --- |
| Giá trị trả về/API response | Status, payload, error code | Không luôn chứng minh persistence hoặc side effect |
| Database | Bản ghi, quan hệ, transaction state | Không tự chứng minh UI hoặc thông báo đã cập nhật |
| Event/message | Event type, payload, key, thứ tự | Publisher spy không chứng minh broker thật đã nhận |
| Log/audit | Hành động, actor, thời điểm, lỗi | Log có thể thiếu, trễ hoặc không có tính toàn vẹn |
| Metric | Latency, throughput, error rate, resource use | Thường là số liệu tổng hợp, không đủ chi tiết từng request |
| Trace | Đường đi qua service và dependency | Phụ thuộc instrumentation và sampling |
| UI/accessibility tree | Nội dung, trạng thái điều khiển, điều hướng | Không chứng minh dữ liệu backend đã commit |
| File hoặc artifact | Nội dung, định dạng, checksum, vị trí | Không chứng minh consumer tiếp theo đã xử lý |

### 4.2. Xác định observation theo claim

Ví dụ claim: “Khi thanh toán thành công, đơn được đánh dấu PAID và event OrderPaid được phát sau khi dữ liệu được commit.”

Cần quan sát:

- Response hoặc trạng thái kết quả thanh toán.
- Bản ghi đơn trong database.
- Event được phát và payload.
- Thứ tự commit và phát event theo hợp đồng.
- Không tạo event khi transaction rollback.

Chỉ kiểm tra response 200 không đủ để chứng minh claim này.

### 4.3. Oracle phải độc lập

Test oracle là căn cứ xác định kết quả mong đợi. Oracle có thể đến từ tiêu chí chấp nhận, công thức được duyệt, schema, bất biến hoặc mô hình tham chiếu.

Không nên tính expected bằng chính hàm đang kiểm thử rồi so sánh với actual. Nếu implementation sai, expected có thể sai theo.

### 4.4. Khả năng quan sát kém là vấn đề cần xử lý

Nếu test không thể xác định một thao tác đã commit hay chưa, nhóm có thể cần:

- Thêm correlation ID.
- Cung cấp trạng thái truy vấn được.
- Ghi audit event.
- Tạo test hook hoặc fixture có kiểm soát.
- Cải thiện log có cấu trúc.
- Cung cấp metric hoặc trace ở boundary quan trọng.
- Thiết kế API hoặc event contract rõ hơn.

Không nên thêm endpoint chỉ dành cho test vào production mà không đánh giá bảo mật và vận hành. Testability cần được thiết kế có chủ đích.

## 5. Khi nào nên ưu tiên tự động hóa?

Một test candidate thường phù hợp với automation khi có nhiều yếu tố sau:

- Chạy thường xuyên trong mỗi pull request, build hoặc release.
- Kịch bản và kết quả mong đợi tương đối ổn định.
- Dữ liệu đầu vào có thể tạo và làm sạch tự động.
- Có oracle rõ ràng và quan sát được.
- Thao tác lặp lại tốn nhiều thời gian hoặc dễ sai khi làm thủ công.
- Cần chạy trên nhiều bộ dữ liệu, cấu hình hoặc trình duyệt.
- Failure có thể chẩn đoán từ assertion, log và trace.
- Chi phí xây và duy trì thấp hơn lợi ích trong vòng đời.

### 5.1. Ứng viên tốt

Ví dụ:

- Unit test cho quy tắc tính thuế và giảm giá.
- API test cho validation, quyền và response schema.
- Regression test cho defect đã được sửa.
- Kiểm tra migration và constraint database.
- Contract test cho API hoặc event giữa các nhóm.
- Smoke test sau deployment.
- Performance test cho endpoint trọng yếu.
- Kiểm tra nhiều giá trị biên và tổ hợp dữ liệu.

### 5.2. Ứng viên cần cân nhắc

- Luồng UI thay đổi thường xuyên.
- Kịch bản phụ thuộc dữ liệu bên ngoài không ổn định.
- Oracle chưa rõ hoặc cần đánh giá chủ quan.
- Test có nhiều bước setup thủ công khó tái lập.
- Test chỉ chạy một lần và chi phí tự động hóa cao.
- Kết quả dễ bị ảnh hưởng bởi môi trường dùng chung.

Những test này có thể bắt đầu bằng kiểm thử thủ công có ghi chép, sau đó tự động hóa phần ổn định nhất.

### 5.3. Ứng viên không nên tự động hóa ngay

- Yêu cầu chưa rõ và nhóm chưa thống nhất kết quả đúng.
- Chưa biết hành vi nào cần kiểm tra.
- Không có dữ liệu hoặc môi trường hợp pháp, an toàn để chạy.
- Không thể quan sát kết quả cần thiết.
- Test đang kiểm tra một quy trình sẽ bị loại bỏ hoặc thiết kế lại ngay.

Trước khi viết script, cần làm rõ yêu cầu, oracle và khả năng quan sát. Tự động hóa một quy trình chưa hiểu rõ chỉ làm cho sự mơ hồ chạy nhanh hơn.

## 6. Khi nào kiểm thử thủ công vẫn quan trọng?

### 6.1. Kiểm thử khám phá (exploratory testing)

Người kiểm thử vừa học hệ thống, vừa thiết kế và thực hiện các phép thử dựa trên quan sát mới. Cách này hữu ích khi:

- Tính năng mới chưa có đủ kịch bản.
- Có nhiều cách kết hợp thao tác bất ngờ.
- Cần khám phá lỗi usability hoặc workflow.
- Cần điều tra một failure khó tái hiện.

Kết quả khám phá nên được ghi lại: mục tiêu, dữ liệu, thao tác, quan sát, giả thuyết và phát hiện. Những đường đi quan trọng có thể được chuyển thành regression test tự động sau đó.

### 6.2. Usability và trải nghiệm

Người dùng có thể hoàn thành tác vụ nhưng vẫn thấy khó hiểu, mất niềm tin hoặc không biết bước tiếp theo. Các vấn đề này thường cần quan sát con người:

- Nhãn và thông báo có dễ hiểu không?
- Người dùng có nhận ra trạng thái đang xử lý không?
- Luồng có gây nhầm lẫn hoặc yêu cầu thao tác thừa không?
- Lỗi có hướng dẫn cách khắc phục không?
- Nội dung có phù hợp ngữ cảnh và ngôn ngữ không?

Một số chỉ số như thời gian hoàn thành, tỷ lệ bỏ dở hoặc số lần nhấp có thể thu thập tự động, nhưng việc diễn giải nguyên nhân thường cần đánh giá của con người.

### 6.3. Đánh giá thị giác và thiết bị thực

Một số kiểm tra cần con người xem trên thiết bị, trình duyệt hoặc điều kiện hiển thị thực tế, đặc biệt khi đánh giá:

- Bố cục và khả năng đọc.
- Nội dung bị cắt hoặc chồng lấp.
- Tương tác cảm ứng.
- Hành vi bàn phím và hỗ trợ tiếp cận.
- Âm thanh, camera hoặc phần cứng chuyên dụng.

Automation có thể kiểm tra layout, accessibility tree hoặc screenshot diff, nhưng vẫn cần review khi tiêu chí có yếu tố cảm nhận hoặc thay đổi thiết kế.

### 6.4. Điều tra failure và kiểm thử ngẫu hứng có mục tiêu

Khi một test tự động fail, con người có thể cần xem trace, log, dữ liệu và môi trường để xác định:

- Defect thật.
- Test flaky.
- Dữ liệu sai.
- Môi trường không sẵn sàng.
- Thay đổi hợp đồng chưa được cập nhật.

Không nên tự động retry đến khi xanh rồi bỏ qua lần fail đầu. Cần lưu bằng chứng và xác định nguyên nhân.

## 7. Chọn mức tự động hóa theo test level

Các lớp kiểm thử có chi phí, tốc độ và phạm vi khác nhau. Một chiến lược cân bằng thường tự động hóa nhiều ở lớp nhỏ, nhanh và ổn định; dùng số lượng chọn lọc ở lớp tích hợp và đầu cuối; đồng thời giữ hoạt động thủ công để khám phá và đánh giá.

### 7.1. Unit test

Unit test thường là ứng viên tốt cho automation:

- Chạy nhanh và thường xuyên.
- Dữ liệu đầu vào kiểm soát được.
- Oracle có thể rõ ràng.
- Failure thường dễ khoanh vùng.

Ví dụ: tính phí, kiểm tra quyền trong domain policy, chuyển trạng thái, xử lý giá trị biên.

### 7.2. Component và service test

Kiểm tra một thành phần qua interface, có thể dùng dependency thật hoặc test double. Automation phù hợp khi boundary và contract ổn định.

Cần ghi rõ dependency nào được thay thế. Một test dùng fake repository không chứng minh database thật hoạt động đúng.

### 7.3. API và contract test

Thường phù hợp với automation vì:

- Request/response có cấu trúc.
- Có thể kiểm tra schema, status và error.
- Dễ tạo nhiều bộ dữ liệu.
- Có thể chạy trong CI.

Các kiểm tra bảo mật, quyền, idempotency và compatibility cũng có thể tự động hóa theo contract.

### 7.4. Integration test

Nên tự động hóa các ranh giới quan trọng:

- Service với database.
- Service với message broker.
- Adapter với provider sandbox.
- Serialization, transaction và retry.

Test cần môi trường có thể tái tạo và cleanup đáng tin cậy. Không nên chạy quá nhiều integration test nặng ở mọi bước nếu chúng làm pipeline chậm mà không tăng bằng chứng tương ứng.

### 7.5. End-to-end test

E2E có thể tự động hóa một số hành trình quan trọng, ví dụ đăng nhập, tạo đơn, thanh toán sandbox và xem xác nhận. Tuy nhiên:

- Số lượng nên được chọn lọc.
- Tránh lặp lại mọi nhánh logic đã được kiểm tra ở unit/API.
- Giữ dữ liệu và môi trường cô lập.
- Ưu tiên selector theo role/label thay vì cấu trúc DOM nội bộ.
- Có trace và screenshot khi fail.

Các kịch bản UI khám phá, trải nghiệm và đánh giá nội dung vẫn cần con người.

### 7.6. Performance, security và accessibility

Đây là các miền có thể kết hợp:

- Automation để đo tải, phát hiện pattern lỗi, kiểm tra policy và rule.
- Manual review để đánh giá kết quả, cấu hình, threat model hoặc trải nghiệm tiếp cận.
- Kiểm tra chuyên biệt với công cụ phù hợp cho các claim rủi ro cao.

Một công cụ tự động không thể chứng minh toàn bộ bảo mật hoặc khả năng tiếp cận. Cần xác định phạm vi của từng phép kiểm tra.

## 8. Khả năng quan sát và testability cần được thiết kế

Automation dễ thất bại khi hệ thống không cung cấp tín hiệu cần thiết để phân biệt thành công, thất bại và trạng thái chưa xác định.

### 8.1. Thiết kế trạng thái rõ

Nếu một quy trình bất đồng bộ có các trạng thái NEW, PROCESSING, COMPLETED và FAILED, cần có cách truy vấn trạng thái theo ID. Test có thể chờ trạng thái đích với timeout thay vì sleep cố định.

### 8.2. Correlation ID và trace

Correlation ID giúp liên kết request, log, event và xử lý ở nhiều service. Khi test fail, nhóm có thể tìm đúng luồng thay vì đọc toàn bộ log dùng chung.

### 8.3. Event và audit

Event hoặc audit record có thể cung cấp bằng chứng về một side effect. Cần xác định:

- Event có được phát đúng một lần về mặt nghiệp vụ không?
- Payload có đủ thông tin cần thiết không?
- Event có được phát trước hay sau commit?
- Có thể truy vấn trạng thái xử lý không?
- Retry có tạo duplicate không?

### 8.4. Đồng hồ và thời gian

Test liên quan thời hạn, hết hạn hoặc retry cần kiểm soát thời gian. Có thể dùng clock abstraction hoặc thời gian cố định trong test để tránh phụ thuộc đồng hồ thực và múi giờ môi trường.

### 8.5. Test hook an toàn

Một số hệ thống cung cấp test fixture, seed API hoặc cơ chế reset trạng thái. Cần bảo đảm:

- Chỉ dùng trong môi trường phù hợp.
- Không mở quyền ghi dữ liệu test ra production.
- Không tiết lộ dữ liệu nhạy cảm.
- Có cơ chế dọn dữ liệu.
- Có thể truy vết ai tạo dữ liệu và khi nào.

## 9. Dữ liệu và môi trường quyết định độ ổn định của automation

Một test tự động chỉ lặp lại được khi dữ liệu và môi trường được kiểm soát đủ tốt.

### 9.1. Dữ liệu kiểm thử

Nên:

- Tạo fixture có mục đích rõ.
- Dùng ID riêng cho từng test hoặc test run khi phù hợp.
- Chuẩn bị cả dữ liệu hợp lệ, không hợp lệ và biên.
- Kiểm tra tiền điều kiện trước khi thực hiện.
- Lưu seed cho dữ liệu ngẫu nhiên.
- Cleanup theo quan hệ phụ thuộc.
- Không dùng dữ liệu production thật nếu không có phê duyệt và biện pháp bảo vệ.

### 9.2. Môi trường

Ghi lại:

- Build hoặc commit đang kiểm thử.
- Phiên bản database, browser, runtime và dependency.
- Cấu hình feature flag.
- Endpoint và dịch vụ sandbox.
- Múi giờ, locale và clock.
- Tài nguyên và mức tải.
- Credential hoặc secret theo cơ chế quản lý an toàn.

Không đưa token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm vào log hoặc fixture công khai.

### 9.3. Cô lập test

Test chạy song song có thể xung đột nếu dùng chung tài khoản, đơn hàng, queue hoặc resource. Có thể cô lập bằng:

- Namespace hoặc schema riêng.
- Tenant hoặc account riêng.
- Queue/topic riêng.
- Dữ liệu có test run ID.
- Lock có thời hạn nếu resource không thể chia sẻ.

### 9.4. Cleanup và phục hồi

Cleanup phải an toàn và có thể lặp. Nếu test fail giữa chừng, môi trường không nên bị để lại ở trạng thái làm sai các test sau. Với thao tác không thể đảo ngược, hãy dùng sandbox, giả lập hoặc fixture được thiết kế cho test.

## 10. Chi phí và lợi ích của tự động hóa

Automation có chi phí ban đầu và chi phí duy trì. Một test chỉ thực sự có lợi khi tổng chi phí vòng đời thấp hơn lợi ích mà nó mang lại trong thời gian sử dụng.

### 10.1. Chi phí cần tính

- Phân tích yêu cầu và thiết kế test.
- Viết script và framework.
- Chuẩn bị môi trường và dữ liệu.
- Tích hợp vào CI/CD.
- Chạy test và lưu artifact.
- Điều tra failure.
- Sửa test khi contract hoặc UI thay đổi.
- Nâng cấp framework, browser hoặc dependency.
- Quản lý flaky test và dữ liệu dùng chung.

### 10.2. Lợi ích cần tính

- Thời gian thực hiện thủ công được tiết kiệm.
- Regression được phát hiện sớm hơn.
- Nhiều cấu hình được kiểm tra hơn.
- Giảm lỗi thao tác lặp.
- Có bằng chứng nhất quán qua nhiều build.
- Giảm chi phí failure phát hiện muộn.

### 10.3. Ước lượng điểm hòa vốn

Một mô hình đơn giản:

\[
Net\ Benefit = Manual\ Cost\ Avoided - Automation\ Lifecycle\ Cost
\]

Nếu một test thủ công mất 20 phút và chạy 30 lần trong một tháng, chi phí thao tác là 600 phút/tháng. Nếu automation cần 8 giờ xây dựng và 1 giờ bảo trì mỗi tháng, thời gian tiết kiệm có thể bù chi phí sau một số chu kỳ. Nhưng phép tính cần tính thêm thời gian điều tra flaky test, hạ tầng và giá trị phát hiện lỗi sớm.

Điểm hòa vốn không chỉ là số phút. Với test rủi ro cao, lợi ích có thể nằm ở việc phát hiện regression trước release hoặc tránh sự cố có tác động lớn.

### 10.4. Không tự động hóa chỉ vì test dễ viết

Một test ít rủi ro, hiếm khi chạy và có UI thay đổi liên tục có thể không đáng tự động hóa ngay. Một test API ổn định chạy hàng trăm lần trong CI có thể đáng đầu tư hơn.

## 11. Xây dựng chiến lược chạy trong CI/CD

Không phải test tự động nào cũng cần chạy ở mọi thời điểm. Hãy chọn suite theo mục đích và thời gian phản hồi cần thiết.

### 11.1. Trước khi merge

Thường ưu tiên:

- Unit test.
- Static checks và lint.
- API/component test nhanh.
- Contract test quan trọng.
- Một số smoke test hoặc security checks cơ bản.

Mục tiêu là phản hồi nhanh để developer biết thay đổi có phá vỡ hành vi cốt lõi không.

### 11.2. Sau merge hoặc build tích hợp

Có thể chạy:

- Integration test database và broker.
- Contract verification rộng hơn.
- Regression test trọng yếu.
- Kiểm tra migration.
- Test cấu hình và adapter.

### 11.3. Theo lịch hoặc trước release

Có thể chạy:

- E2E hành trình quan trọng.
- Performance/load test.
- Compatibility trên nhiều browser/device.
- Security test chuyên biệt.
- Test dài, test soak hoặc resilience.

Một số test có thể chạy định kỳ và chạy lại theo trigger rủi ro. Không nên đẩy tất cả vào pull request nếu chúng khiến phản hồi quá chậm.

### 11.4. Smoke test sau deployment

Smoke test xác minh các chức năng thiết yếu hoạt động sau khi triển khai. Chúng nên ngắn, ổn định, có dữ liệu an toàn và không tạo side effect khó hoàn tác.

Ví dụ: health check, đăng nhập test account, đọc một tài nguyên mẫu, gọi một API cốt lõi và xác minh dependency quan trọng sẵn sàng.

### 11.5. Gating theo rủi ro

Có thể đặt ngưỡng:

- Test cốt lõi phải Pass trước merge.
- Integration test phải Pass trước release.
- Failure ở suite không bắt buộc cần phân loại và ghi nhận rõ.
- Test bị skip hoặc inconclusive không được xem như Pass.
- Rủi ro còn lại cần người có thẩm quyền chấp nhận theo quy trình.

## 12. Flaky test và độ tin cậy của automation

**Flaky test** là test có thể Pass hoặc Fail không ổn định khi code và điều kiện liên quan không thay đổi đáng kể.

### 12.1. Nguyên nhân phổ biến

- Sleep cố định hoặc chờ sai điều kiện.
- Dữ liệu dùng chung giữa test.
- Test chạy song song gây race.
- Dependency hoặc mạng không ổn định.
- Đồng hồ, timezone hoặc locale khác nhau.
- Selector UI phụ thuộc cấu trúc DOM.
- Random data không lưu seed.
- Cleanup không đầy đủ.
- Test phụ thuộc thứ tự chạy.
- Oracle không rõ hoặc assertion quá rộng.

### 12.2. Điều tra flaky test

1. Lưu log, trace, screenshot và seed của lần fail.
2. So sánh môi trường và build giữa lần Pass/Fail.
3. Kiểm tra dữ liệu ban đầu và trạng thái dùng chung.
4. Xác định timeout, race hoặc dependency bên ngoài.
5. Chạy lại có kiểm soát để tái hiện, không retry vô hạn.
6. Sửa nguyên nhân gốc hoặc cô lập test.
7. Theo dõi tỷ lệ flaky sau khi sửa.

### 12.3. Không che flaky test bằng retry vô điều kiện

Retry có thể giúp phân biệt lỗi tạm thời nhưng cũng có thể che defect. Nếu dùng retry:

- Giới hạn số lần.
- Ghi lại lần fail đầu.
- Phân loại nguyên nhân.
- Không chuyển failure quan trọng thành Pass mà không điều tra.
- Theo dõi tỷ lệ retry và xu hướng.

Test không ổn định cần được sửa, cô lập hoặc đánh dấu rõ trạng thái. Một suite nhiều flaky test làm giảm niềm tin vào mọi cảnh báo.

## 13. Đánh giá chất lượng automation

Đừng chỉ đo số lượng test tự động hoặc tỷ lệ automation. Cần đo khả năng tạo bằng chứng và giảm rủi ro.

### 13.1. Chỉ số hữu ích

- Tỷ lệ test ổn định qua các lần chạy.
- Thời gian phản hồi từ commit đến kết quả.
- Tỷ lệ failure được xác nhận là defect thật.
- Thời gian trung bình để điều tra failure.
- Mức bao phủ các rủi ro và yêu cầu trọng yếu.
- Số defect được phát hiện trước release.
- Chi phí bảo trì theo suite.
- Tỷ lệ test bị skip, quarantined hoặc retry.
- Mức độ tái lập của test data và môi trường.

### 13.2. Chỉ số dễ gây hiểu nhầm

- Số script được viết.
- Tỷ lệ dòng code có test.
- Số lần test chạy mà không phân loại kết quả.
- Tỷ lệ Pass khi nhiều test đang bị skip.
- Số lượng E2E mà không xét thời gian và độ ổn định.

Code coverage giúp tìm code chưa được thực thi nhưng không chứng minh assertion đủ mạnh. Tỷ lệ test Pass chỉ có ý nghĩa khi suite có oracle và observation phù hợp.

### 13.3. Theo dõi theo rủi ro

Một dashboard hữu ích có thể nhóm test theo:

- Chức năng nghiệp vụ.
- Mức tác động nếu lỗi.
- Test level.
- Manual/automated/hybrid.
- Trạng thái và độ ổn định.
- Khoảng trống bằng chứng.
- Owner và ngày review gần nhất.

Nhờ đó, nhóm thấy vùng rủi ro cao nào chưa có bằng chứng và suite nào đang tốn chi phí bảo trì.

## 14. Quy trình quyết định mức tự động hóa

Có thể áp dụng quy trình sau cho từng nhóm test candidate.

### Bước 1: Xác định mục tiêu và rủi ro

Viết rõ failure cần phát hiện, tác động và tần suất có thể xảy ra.

### Bước 2: Xác định claim và oracle

Kết quả đúng là gì? Nguồn nào làm căn cứ? Có thể viết assertion rõ không?

### Bước 3: Đánh giá khả năng quan sát

Có thể đọc kết quả từ response, database, event, UI hoặc metric không? Nếu chưa, cần cải thiện testability trước.

### Bước 4: Đánh giá tính lặp lại

Kịch bản có ổn định không? Dữ liệu và môi trường có thể chuẩn bị, cô lập và cleanup không?

### Bước 5: So sánh chi phí vòng đời

Ước lượng công sức xây dựng, chạy, điều tra và bảo trì so với số lần thực hiện và lợi ích giảm rủi ro.

### Bước 6: Chọn hình thức

- Manual: cần khám phá, đánh giá chủ quan hoặc kịch bản hiếm.
- Automated: lặp lại thường xuyên, oracle rõ, kết quả quan sát được.
- Hybrid: con người khám phá và đánh giá; công cụ hỗ trợ thao tác, thu thập hoặc regression.

### Bước 7: Chọn test level và lịch chạy

Đặt test ở unit, component, contract, integration hoặc E2E phù hợp với claim. Chọn thời điểm chạy để cân bằng tốc độ phản hồi và chi phí.

### Bước 8: Theo dõi và điều chỉnh

Đo độ ổn định, giá trị phát hiện defect, chi phí bảo trì và khoảng trống rủi ro. Có thể chuyển một test từ manual sang automated khi hành vi đã ổn định, hoặc đưa test về manual khi oracle không còn phù hợp với script.

## 15. Ví dụ thực hành: chọn automation cho quy trình checkout

Giả sử checkout gồm kiểm tra giỏ hàng, áp dụng khuyến mãi, thanh toán, tạo đơn và gửi xác nhận.

### 15.1. Phân rã rủi ro

| Khu vực | Rủi ro | Khả năng quan sát | Hướng kiểm thử |
| --- | --- | --- | --- |
| Tính tổng tiền | Cao | Công thức và response rõ | Unit/API automation |
| Mã khuyến mãi | Trung bình–cao | Điều kiện và error code rõ | Decision table automation; manual review nội dung |
| Thanh toán | Rất cao | Cần transaction, provider response và webhook | Unit + contract + sandbox integration |
| Tạo đơn | Cao | Database và trạng thái có thể truy vấn | API/database integration |
| Email xác nhận | Trung bình | Event và delivery status có thể quan sát | Template automation + sandbox; manual content review |
| Trải nghiệm checkout | Trung bình–cao | Một phần định lượng, một phần cảm nhận | E2E smoke + exploratory/usability |

### 15.2. Chiến lược

- Tự động hóa công thức và các điều kiện giá trị biên ở unit/API.
- Dùng bảng quyết định cho nhóm khuyến mãi.
- Kiểm tra contract và sandbox cho gateway.
- Kiểm tra persistence và transaction bằng integration test.
- Tự động hóa một hành trình E2E thành công và một số nhánh lỗi quan trọng.
- Dùng manual exploratory testing cho cách người dùng xử lý giỏ hàng, thông báo và phục hồi sau lỗi.
- Review thủ công nội dung email, trong khi tự động kiểm tra template và dữ liệu gửi.

### 15.3. Bằng chứng và giới hạn

Nếu gateway sandbox không mô phỏng đầy đủ quy trình đối soát production, báo cáo phải nêu giới hạn đó. E2E thành công không chứng minh mọi phương thức thanh toán, mọi loại thẻ hoặc mọi callback đều hoạt động. Các claim còn lại cần contract, integration hoặc kiểm tra vận hành tương ứng.

## 16. Ví dụ thực hành: một form quản trị thay đổi thường xuyên

Một form quản trị có nhiều trường phụ thuộc và giao diện đang được thiết kế lại mỗi tuần.

### 16.1. Giai đoạn khám phá

Ưu tiên manual testing:

- Khám phá cách người dùng hiểu trường và quy tắc.
- Kiểm tra luồng thao tác và thông báo.
- Tìm các tổ hợp dữ liệu bất ngờ.
- Ghi lại hành vi đã được xác nhận.

### 16.2. Giai đoạn ổn định

Khi hợp đồng dữ liệu đã rõ:

- Tự động hóa API validation.
- Tự động hóa các quy tắc liên trường.
- Tạo fixture hợp lệ và không hợp lệ.
- Viết một số UI smoke test theo role/label.

### 16.3. Sau khi refactor giao diện

Giữ API regression ổn định; review thủ công phần bố cục và trải nghiệm; cập nhật UI test nếu hợp đồng tương tác thực sự thay đổi. Không sửa selector theo cấu trúc DOM mới nếu người dùng vẫn tương tác qua cùng vai trò và tên hiển thị.

## 17. Quản trị và trách nhiệm duy trì automation

Automation cần owner và vòng đời như một phần của sản phẩm.

### 17.1. Ownership

Mỗi suite hoặc nhóm test nên có người/nhóm chịu trách nhiệm:

- Cập nhật khi yêu cầu hoặc contract đổi.
- Điều tra failure.
- Quản lý fixture và môi trường.
- Review flaky test.
- Loại bỏ test lỗi thời.
- Theo dõi khoảng trống rủi ro.

### 17.2. Version hóa

Quản lý phiên bản:

- Test code.
- Test data và fixture.
- Schema hoặc contract.
- Browser/runtime/container image.
- Cấu hình pipeline.
- Tài liệu về môi trường và dependency.

Khi test fail, cần biết chính xác phiên bản nào đã được dùng.

### 17.3. Quản lý test bị cách ly

Nếu test flaky được đưa vào quarantine:

- Ghi lý do và owner.
- Xác định ảnh hưởng tới release.
- Đặt thời hạn review.
- Giữ bằng chứng các lần fail.
- Không xem test quarantine như test Pass.

Quarantine là biện pháp tạm thời có quản lý, không phải nơi lưu test lỗi vô thời hạn.

## 18. Những sai lầm thường gặp

- **Tự động hóa theo số lượng:** tăng script nhưng không giảm rủi ro quan trọng.
- **Tự động hóa quá sớm:** yêu cầu và oracle chưa rõ.
- **Bỏ qua khả năng quan sát:** script chạy nhưng không biết kết quả nghiệp vụ.
- **Chỉ dựa vào E2E:** suite chậm và khó xác định nguyên nhân.
- **Không có manual exploration:** bỏ sót vấn đề chưa được mô tả trong kịch bản.
- **Bỏ qua chi phí bảo trì:** không tính thời gian cập nhật selector, fixture và môi trường.
- **Dùng retry để che flaky:** làm giảm tín hiệu failure thật.
- **Dùng code coverage làm mục tiêu:** dòng code chạy qua nhưng assertion yếu.
- **Không cô lập dữ liệu:** test phụ thuộc thứ tự hoặc trạng thái test khác.
- **Không quản lý secret:** credential bị lộ trong log hoặc fixture.
- **Không phân biệt skip và pass:** báo cáo tạo cảm giác bao phủ cao hơn thực tế.
- **Không nêu giới hạn sandbox:** kết quả test bị suy rộng thành bằng chứng production.

## 19. Checklist chọn mức tự động hóa

### Rủi ro và mục tiêu

- [ ] Failure cần phát hiện và tác động đã được mô tả.
- [ ] Chức năng có mức ưu tiên dựa trên likelihood, impact và recoverability.
- [ ] Claim có liên kết với yêu cầu hoặc rủi ro.

### Oracle và khả năng quan sát

- [ ] Expected result có căn cứ độc lập.
- [ ] Có nguồn quan sát phù hợp: response, state, database, event, log hoặc UI.
- [ ] Có thể phân biệt Pass, Fail, Error và Inconclusive.
- [ ] Side effect và bất biến quan trọng có thể xác minh.

### Khả năng tự động hóa

- [ ] Kịch bản đủ ổn định và có thể lặp lại.
- [ ] Dữ liệu và môi trường có thể chuẩn bị, cô lập và cleanup.
- [ ] Automation có thể chạy ở test level phù hợp.
- [ ] Chi phí xây dựng, vận hành và bảo trì đã được ước lượng.
- [ ] Có owner cho suite và quy trình xử lý failure.

### Kết hợp và duy trì

- [ ] Các khía cạnh khám phá hoặc cảm nhận vẫn có hoạt động manual phù hợp.
- [ ] Test tự động được phân tầng theo thời điểm chạy.
- [ ] Flaky test được điều tra, không bị che bằng retry vô hạn.
- [ ] Skip, quarantine và giới hạn môi trường được báo cáo.
- [ ] Mức bao phủ được đánh giá theo rủi ro thay vì số lượng script.

## Kết luận

Chọn mức tự động hóa là quyết định dựa trên rủi ro, oracle, khả năng quan sát, tính lặp lại và chi phí vòng đời. Automation phù hợp với các kiểm tra thường xuyên, có kết quả rõ và dữ liệu/môi trường kiểm soát được; manual testing vẫn cần cho khám phá, trải nghiệm, đánh giá chủ quan và điều tra. Nhiều tình huống hiệu quả nhất là kết hợp: con người xác định và đánh giá điều chưa biết, công cụ thực hiện regression và thu thập bằng chứng lặp lại. Hãy chọn test level và lịch chạy theo mục tiêu, cải thiện observability khi chưa thể kết luận, quản lý flaky test và đo giá trị theo rủi ro được giảm. Một chiến lược tốt không tối đa hóa số script; nó tạo ra bằng chứng đáng tin cậy với chi phí có thể duy trì.
