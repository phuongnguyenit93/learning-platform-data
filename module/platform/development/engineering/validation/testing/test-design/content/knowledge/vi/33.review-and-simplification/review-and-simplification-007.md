# Ước lượng chi phí thực thi, điều tra và bảo trì

Một bộ test có thể bao phủ nhiều yêu cầu nhưng vẫn khó duy trì nếu mỗi lần chạy mất quá nhiều thời gian, mỗi lỗi cần hàng giờ để xác định nguyên nhân hoặc test thường xuyên hỏng khi sản phẩm thay đổi. Khi đánh giá test design, cần nhìn xa hơn số lượng test và tỷ lệ pass: mỗi test tạo ra chi phí trong suốt vòng đời, từ chuẩn bị dữ liệu, thực thi, phân tích kết quả đến sửa đổi và duy trì.

Ước lượng chi phí giúp nhóm quyết định nên kiểm tra gì, ở cấp độ nào, tự động hóa phần nào, chạy bộ test nào trong từng pipeline và đầu tư cải thiện khả năng chẩn đoán ở đâu. Ước lượng cũng giúp giải thích vì sao một test rẻ khi chạy nhưng đắt khi bảo trì, hoặc một test chạy lâu nhưng đáng giữ vì kiểm tra rủi ro nghiêm trọng.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này tập trung vào ba nhóm chi phí: **thực thi (execution), điều tra (investigation) và bảo trì (maintenance)**. Nội dung trình bày cách xác định phạm vi chi phí, thu thập dữ liệu lịch sử, ước lượng theo nhiều kỹ thuật, tính chi phí vòng đời, so sánh phương án tự động hóa, ưu tiên test theo giá trị và rà soát để giảm chi phí mà vẫn giữ độ bao phủ có ý nghĩa.

## 1. Ba nhóm chi phí cần ước lượng

Một test case không chỉ tiêu tốn thời gian khi được chạy. Chi phí xuất hiện ở nhiều thời điểm và có thể do người, máy hoặc hạ tầng tạo ra.

| Nhóm chi phí | Nội dung | Ví dụ |
|---|---|---|
| Thực thi | Chuẩn bị, chạy, giám sát, xác minh và cleanup | Setup fixture, gọi API, chờ job, thu response |
| Điều tra | Phân loại, tái hiện, cô lập, tìm nguyên nhân và xác nhận lỗi | Đọc log, kiểm tra trace, dựng lại dữ liệu, tạo defect |
| Bảo trì | Cập nhật test, dữ liệu, framework và môi trường theo thay đổi | Sửa selector, cập nhật contract, sửa test flaky |

Cần tách effort của con người khỏi thời gian máy chạy. Một suite chạy 40 phút có thể chỉ cần 10 phút thao tác của kỹ sư nếu chạy hoàn toàn tự động; ngược lại, một test chạy 20 giây có thể đòi hỏi 15 phút chuẩn bị thủ công.

### 1.1. Chi phí thực thi

Chi phí thực thi có thể gồm:
- Chuẩn bị môi trường và cấu hình.
- Tạo fixture, dữ liệu và tài khoản.
- Khởi động dependency hoặc service.
- Thực hiện test và chờ xử lý bất đồng bộ.
- Giám sát, thu kết quả và xác minh.
- Cleanup dữ liệu và tài nguyên.
- Chi phí compute, storage, license và network.

Một phần chi phí là cố định cho cả suite; phần khác tăng theo số test hoặc số lần chạy. Khi ước lượng, hãy phân biệt chi phí setup một lần với chi phí trên mỗi test.

### 1.2. Chi phí điều tra

Chi phí điều tra phát sinh khi test fail, bị flaky hoặc cho kết quả không rõ. Nó có thể gồm:
- Đọc và phân loại lỗi.
- Xác định lỗi thuộc sản phẩm, test, dữ liệu hay môi trường.
- Tái hiện trong điều kiện có kiểm soát.
- Thu thập log, trace, screenshot và snapshot.
- Cô lập thay đổi gây lỗi.
- Tạo hoặc cập nhật defect.
- Chạy lại test và xác nhận bản sửa.
- Kiểm tra regression liên quan.

Một test có thông báo lỗi chung chung có thể rất rẻ khi chạy nhưng rất đắt khi điều tra.

### 1.3. Chi phí bảo trì

Chi phí bảo trì là công sức để giữ test còn đúng, ổn định và có thể chạy sau khi hệ thống thay đổi. Bao gồm:
- Cập nhật precondition, input và expected result.
- Điều chỉnh fixture, builder và test data.
- Cập nhật API contract, schema, locator hoặc assertion.
- Nâng cấp framework, driver và dependency.
- Sửa test flaky.
- Điều chỉnh pipeline, secrets và môi trường.
- Xử lý dữ liệu test hết hạn hoặc bị lệch.
- Review test trùng, lỗi thời hoặc không còn giá trị.

Bảo trì không chỉ là sửa code test. Việc làm rõ requirement hoặc cập nhật expected result sau thay đổi nghiệp vụ cũng là chi phí bảo trì test design.

## 2. Mô hình chi phí vòng đời

Để tránh tối ưu một bước rồi làm tăng chi phí ở bước khác, hãy xem xét tổng chi phí trong một khoảng thời gian hoặc một release.

Một mô hình khái quát:

\[
C_{lifecycle} =
C_{design} + C_{setup} + C_{execution} +
C_{investigation} + C_{retest} + C_{maintenance} +
C_{infrastructure}
\]

Trong đó:
- \(C_{design}\): phân tích requirement, chọn condition và thiết kế test.
- \(C_{setup}\): chuẩn bị môi trường, fixture và dữ liệu.
- \(C_{execution}\): chạy test và thu kết quả.
- \(C_{investigation}\): phân tích fail, flaky và kết quả không rõ.
- \(C_{retest}\): chạy lại sau sửa lỗi hoặc thay đổi.
- \(C_{maintenance}\): cập nhật test và dependency.
- \(C_{infrastructure}\): tài nguyên compute, storage, license và vận hành.

Không phải dự án nào cũng cần tính mọi khoản bằng tiền. Có thể đo bằng giờ kỹ sư, phút máy, chi phí cloud hoặc kết hợp. Điều quan trọng là định nghĩa đơn vị và phạm vi nhất quán.

### 2.1. Chi phí theo chu kỳ và theo vòng đời

Có thể báo cáo hai góc nhìn:
- **Per run/release:** chi phí của một lần chạy hoặc một đợt regression.
- **Lifecycle:** tổng chi phí trong nhiều release hoặc một khoảng thời gian xác định.

Một test automation có thể tốn nhiều công sức ban đầu nhưng rẻ hơn sau nhiều lần chạy. Một test manual có thể không cần chi phí phát triển automation nhưng lặp lại tốn thời gian ở mỗi release.

### 2.2. Chi phí trực tiếp và chi phí gián tiếp

Chi phí trực tiếp dễ đo:
- Thời gian chạy.
- Giờ kỹ sư.
- Số lần retry.
- Compute minutes.
- Storage hoặc license.

Chi phí gián tiếp khó thấy hơn:
- Pipeline bị chậm do test không ổn định.
- Developer mất tập trung khi xử lý false alarm.
- Release bị trì hoãn do kết quả không đáng tin.
- Test data bị rò rỉ giữa môi trường.
- Người mới mất thời gian hiểu suite.
- Cơ hội kiểm thử rủi ro khác bị giảm vì bộ test quá nặng.

Không cần quy đổi mọi chi phí gián tiếp thành tiền ngay lập tức. Có thể ghi thành chỉ số vận hành hoặc tác động để hỗ trợ quyết định.

## 3. Xác định đơn vị và phạm vi ước lượng

Trước khi tính, xác định rõ đang ước lượng:
- Một test case.
- Một nhóm test có chung fixture.
- Một test suite.
- Một pipeline.
- Một release.
- Một thành phần hoặc service.
- Toàn bộ hoạt động kiểm thử trong một quý hoặc năm.

### 3.1. Chọn đơn vị đo phù hợp

| Đơn vị | Dùng khi |
|---|---|
| Person-minutes/hours | Effort của kỹ sư |
| Elapsed minutes/hours | Thời gian từ bắt đầu đến kết thúc |
| Machine minutes | Tài nguyên máy được sử dụng |
| Cloud cost | Chi phí compute, storage và network |
| Investigation hours per failure | Công sức xử lý một lần fail |
| Maintenance hours per release | Công cập nhật suite theo release |
| Flaky rate | Tỷ lệ test có kết quả không ổn định |
| Re-run count | Số lần phải chạy lại |

Không cộng trực tiếp person-hours và machine-hours như cùng một đại lượng. Có thể báo cáo riêng hoặc quy đổi qua một mô hình chi phí được thống nhất.

### 3.2. Phân biệt effort và elapsed time

Ví dụ:
- Setup cần 10 phút thao tác.
- Test chạy tự động 35 phút.
- Kỹ sư xem kết quả 8 phút.
- Cleanup tự động mất 2 phút.

Elapsed time có thể là 47 phút hoặc lâu hơn nếu có queue/wait. Person effort là 18 phút nếu không cần giám sát liên tục. Hai con số trả lời hai câu hỏi khác nhau.

### 3.3. Xác định ranh giới

Cần thống nhất:
- Có tính thời gian chờ CI runner không?
- Có tính setup môi trường dùng chung không?
- Có tính công review test code không?
- Có tính thời gian developer chờ kết quả không?
- Có tính cleanup và xử lý leaked resource không?
- Có tính chi phí sandbox hoặc test account không?

Ghi ranh giới để so sánh các phương án trên cùng cơ sở.

## 4. Những yếu tố ảnh hưởng đến chi phí thực thi

Chi phí chạy test không chỉ phụ thuộc số lượng test. Một test có thể nhanh nếu chạy trong process, hoặc chậm nếu cần khởi động service, gọi dependency và chờ bất đồng bộ.

### 4.1. Mức test và số ranh giới hệ thống

Thông thường:
- Unit test có setup nhỏ và ít phụ thuộc ngoài.
- Component test có thể cần database hoặc service giả.
- Integration test khởi động nhiều dependency.
- API/E2E test đi qua nhiều lớp và cần dữ liệu thật hơn.
- Performance test có thể tiêu thụ nhiều tài nguyên và thời gian.

Đây là xu hướng, không phải quy luật tuyệt đối. Một unit test dùng thuật toán nặng có thể lâu hơn một API test đơn giản.

### 4.2. Fixture và dữ liệu

Chi phí tăng khi:
- Tạo nhiều resource và quan hệ.
- Gọi API setup qua nhiều service.
- Dữ liệu cần seed lớn.
- Cleanup phức tạp.
- Fixture dùng chung gây lock hoặc chờ.
- Data reset hoặc snapshot restore chậm.

Có thể giảm chi phí bằng fixture tối thiểu, builder rõ ràng, transaction rollback phù hợp và namespace riêng cho test.

### 4.3. Dependency và bất đồng bộ

Các yếu tố thường làm tăng elapsed time:
- Khởi động container hoặc service.
- Chờ queue, callback hoặc scheduled job.
- Retry do dependency tạm thời lỗi.
- Timeout dài.
- Rate limit.
- Sandbox response chậm.
- Test cần polling để xác nhận trạng thái cuối.

Hãy đo thời gian chờ thực tế và xác định liệu đó là yêu cầu nghiệp vụ hay chỉ là cách test đang chờ không hiệu quả.

### 4.4. Cleanup và môi trường

Cleanup chậm hoặc không xác định có thể làm tăng thời gian suite và gây rò rỉ dữ liệu. Môi trường dùng chung có thể tạo queue, lock hoặc contention. Ghi riêng setup, execution, wait và cleanup để tìm đúng nút thắt.

## 5. Ước lượng chi phí thực thi

Có thể ước lượng từ dữ liệu lịch sử hoặc phân rã công việc thành các bước.

### 5.1. Bottom-up estimation

Chia test thành hoạt động nhỏ và ước lượng từng hoạt động.

Ví dụ một API test:
| Hoạt động | Effort ước lượng |
|---|---:|
| Tạo fixture và principal | 3 phút |
| Gửi request | 1 phút |
| Chờ job hoàn tất | 0,5 phút thao tác |
| Kiểm tra response và database | 2 phút |
| Cleanup và xác minh | 2 phút |
| **Tổng person effort** | **8,5 phút** |

Elapsed time có thể cao hơn do thời gian job thực sự chạy hoặc chờ runner. Không lấy tổng person effort làm runtime của test.

### 5.2. Analogous estimation

Dùng test tương tự đã có dữ liệu:
- Cùng test level.
- Cùng số dependency.
- Cùng kiểu fixture.
- Cùng cơ chế cleanup.
- Cùng mức độ quan sát.

Điều chỉnh khi test mới có thêm ranh giới hoặc dữ liệu. Ghi rõ test tham chiếu và điểm khác nhau, tránh lấy một test không tương đồng chỉ vì tên chức năng giống nhau.

### 5.3. Parametric estimation

Khi có dữ liệu đủ ổn định, có thể dùng hệ số trung bình theo loại test.

Ví dụ:
- Unit test đơn giản: trung vị runtime 0,2 giây.
- API integration test: trung vị 4 giây.
- Browser test: trung vị 35 giây.

Đây chỉ là dữ liệu minh họa. Dự án cần tính từ lịch sử thực tế, phân nhóm theo test level và môi trường. Dùng median hoặc percentile khi phân phối có outlier lớn.

### 5.4. Three-point estimation

Khi còn bất định, ước lượng ba điểm:
- O (Optimistic): điều kiện thuận lợi.
- M (Most likely): trường hợp có khả năng cao nhất.
- P (Pessimistic): điều kiện bất lợi hợp lý.

Một công thức PERT thường dùng:

\[
E = \frac{O + 4M + P}{6}
\]

Độ phân tán ước lượng có thể tham khảo:

\[
\sigma = \frac{P - O}{6}
\]

Đây là mô hình ước lượng, không phải bảo đảm thống kê. Cần nêu giả định và cập nhật khi có dữ liệu thực tế.

## 6. Ước lượng chi phí điều tra

Điều tra bắt đầu khi kết quả cần được giải thích. Không phải mọi test fail đều là defect của sản phẩm. Có thể là:
- Product defect.
- Test defect.
- Test data defect.
- Environment/dependency failure.
- Timing/race condition.
- Requirement hoặc expected result chưa rõ.

Chi phí điều tra phụ thuộc khả năng tái hiện, chất lượng evidence và độ rõ của ownership.

### 6.1. Các bước điều tra điển hình

1. Xác nhận test có thực sự fail hay chỉ bị timeout/blocked.
2. Phân loại loại lỗi ban đầu.
3. Thu thập run ID, build, environment và fixture.
4. Kiểm tra log, trace, response và state snapshot.
5. Tái hiện lỗi bằng dữ liệu có kiểm soát.
6. Cô lập thay đổi hoặc dependency liên quan.
7. Xác định nguyên nhân và phạm vi ảnh hưởng.
8. Ghi defect hoặc cập nhật test nếu test sai.
9. Chạy lại test và regression liên quan.
10. Lưu kết luận và evidence.

Mỗi bước có thể do người khác nhau thực hiện. Hãy đo tổng effort và thời gian chờ riêng nếu cần.

### 6.2. Vì sao test khó điều tra?

- Assertion chỉ ghi “expected true”.
- Không có fixture ID hoặc correlation ID.
- Dữ liệu bị cleanup trước khi capture.
- Log không liên kết giữa các service.
- Test phụ thuộc thời gian hoặc random seed không được ghi.
- Failure chỉ xuất hiện khi chạy song song.
- Test dùng shared environment nhưng không ghi trạng thái.
- Expected result không truy vết được về requirement.

Thiết kế test tốt nên chuẩn bị sẵn bằng chứng cần thu thập khi fail, thay vì chỉ thêm log sau khi có incident.

### 6.3. Effort và thời gian giải quyết

Phân biệt:
- **Time to detect:** từ khi lỗi xuất hiện đến khi test báo.
- **Time to triage:** thời gian phân loại ban đầu.
- **Time to reproduce:** thời gian tạo lại lỗi.
- **Time to diagnose:** thời gian tìm nguyên nhân.
- **Time to fix/verify:** thời gian sửa và xác minh.
- **Elapsed resolution time:** toàn bộ thời gian lịch, gồm cả chờ người hoặc dependency.

Một lỗi có thể cần 30 phút kỹ sư nhưng mất hai ngày lịch vì chờ sandbox hoặc người sở hữu service.

## 7. Ước lượng chi phí điều tra từ lịch sử

Dùng dữ liệu các lần fail trước để tìm mức effort điển hình.

### 7.1. Chỉ số cơ bản

| Chỉ số | Cách hiểu |
|---|---|
| Failure count | Số lần test cần điều tra |
| Triage time | Thời gian phân loại |
| Reproduction rate | Tỷ lệ có thể tái hiện |
| Mean/median diagnosis time | Thời gian tìm nguyên nhân |
| Re-run count | Số lần chạy lại để xác nhận |
| False alarm rate | Tỷ lệ cảnh báo không phải product defect |
| Flaky rate | Tỷ lệ test cho kết quả không ổn định |
| Defect escape | Lỗi sản phẩm lọt qua test và được phát hiện sau |

Mean có thể bị kéo lên bởi một số sự cố rất dài; median và percentile giúp hiểu trường hợp thường gặp và trường hợp đuôi.

### 7.2. Tách nguyên nhân

Không gộp tất cả test fail vào một loại. Hãy phân loại:
- Product defect.
- Automation/test defect.
- Environment.
- Data/fixture.
- Requirement ambiguity.
- Flaky/timing.
- External dependency.

Nếu một suite có nhiều failure do môi trường, tăng số test không giải quyết được nguyên nhân. Cần đầu tư vào độ ổn định môi trường hoặc khả năng cô lập.

### 7.3. Ví dụ tính effort điều tra

Trong một tháng:
- 12 lần fail cần triage.
- 5 lần là product defect, trung bình 40 phút.
- 4 lần là test/data issue, trung bình 25 phút.
- 3 lần là environment issue, trung bình 15 phút.

Tổng effort:

\[
5 \times 40 + 4 \times 25 + 3 \times 15 = 345\text{ phút}
\]

Tương đương 5 giờ 45 phút. Đây là effort triage/diagnosis được ghi nhận, chưa tính thời gian sửa sản phẩm và regression nếu chúng được theo dõi riêng.

## 8. Đo chất lượng chẩn đoán

Một test có khả năng chẩn đoán tốt giúp người điều tra trả lời nhanh:
- Test nào fail?
- Điều kiện nào fail?
- Expected và actual khác nhau ở đâu?
- Fixture và principal nào được dùng?
- Service nào tham gia?
- Thời điểm và build nào?
- Có side effect nào đã xảy ra?
- Làm sao tái hiện?

### 8.1. Diagnostic completeness

Có thể review một test theo checklist:
- Có Test Case ID và Requirement/Condition ID?
- Có Run ID, build và environment?
- Có fixture/data ID?
- Có request/operation/correlation ID?
- Có expected và actual?
- Có log/trace reference?
- Có snapshot trước/sau khi cần?
- Có phân biệt lỗi test và lỗi sản phẩm?

Không nhất thiết mọi test cần mọi loại evidence. Chọn evidence theo rủi ro và kiến trúc.

### 8.2. Assertion có thông tin

Kém hữu ích:
~~~text
Assertion failed: expected true
~~~

Hữu ích hơn:
~~~text
TC-ORD-014: expected order.status=CANCELLED
actual order.status=PAYMENT_PENDING
orderId=O-TEST-204
runId=RUN-2026-041
correlationId=CORR-204
~~~

Thông báo lỗi nên hiển thị giá trị cần thiết nhưng không làm lộ secret hoặc dữ liệu nhạy cảm.

### 8.3. Evidence trước cleanup

Nếu cleanup xóa fixture ngay khi test fail, điều tra có thể mất trạng thái cần thiết. Có thể capture snapshot tối thiểu trước cleanup hoặc dùng chế độ giữ dữ liệu khi fail trong môi trường test cô lập.

Chế độ giữ dữ liệu cần:
- TTL rõ.
- Namespace riêng.
- Không lưu secret.
- Có quyền truy cập giới hạn.
- Cleanup thủ công hoặc janitor sau điều tra.

## 9. Ước lượng chi phí bảo trì

Test tồn tại càng lâu thì càng có nhiều khả năng chịu ảnh hưởng từ thay đổi. Bảo trì cần được ước lượng theo tần suất thay đổi và mức độ phụ thuộc.

### 9.1. Nguồn phát sinh bảo trì

- Requirement và acceptance criteria thay đổi.
- API request/response schema thay đổi.
- UI layout hoặc locator thay đổi.
- Database schema hoặc test data model thay đổi.
- Event contract thay đổi.
- Framework/driver/dependency nâng cấp.
- Browser hoặc OS thay đổi.
- Service endpoint hoặc authentication flow thay đổi.
- Test bị flaky.
- Test trùng hoặc không còn giá trị.
- Pipeline và environment thay đổi.

### 9.2. Test có mức bảo trì khác nhau

Một unit test thuần logic thường ít phụ thuộc môi trường ngoài. Browser E2E test có thể phụ thuộc locator, rendering, browser version và network. Tuy nhiên, test unit cũng có thể tốn bảo trì nếu kiểm tra quá nhiều chi tiết implementation hoặc mock quá sâu.

Không đánh giá maintenance cost chỉ theo test level. Hãy xem coupling, ownership, data lifecycle và độ ổn định của contract.

### 9.3. Chỉ số bảo trì

- Maintenance hours per release.
- Số test cần sửa sau mỗi thay đổi.
- Tỷ lệ test bị obsolete.
- Flaky test repair hours.
- Số lần dependency upgrade gây lỗi.
- Tỷ lệ test dùng fixture/shared helper cần thay đổi.
- Thời gian từ thay đổi contract đến cập nhật test.
- Số test bị disable quá hạn.

## 10. Phân tích độ nhạy với thay đổi

Một test có thể tốn ít chi phí chạy nhưng rất nhạy với thay đổi không liên quan.

### 10.1. Dấu hiệu coupling cao

- Assertion kiểm tra nhiều chi tiết nội bộ không thuộc contract.
- Test phụ thuộc thứ tự field trong response khi thứ tự không có ý nghĩa.
- Test dựa vào CSS class hoặc vị trí pixel không ổn định.
- Test tạo fixture qua nhiều service không cần thiết.
- Mock phản ánh implementation thay vì behavior.
- Một thay đổi nhỏ làm hàng chục test fail.

### 10.2. Chọn mức abstraction phù hợp

- Kiểm tra business outcome ở API/contract khi đó là mục tiêu.
- Dùng unit test cho logic quyết định thuần.
- Chỉ dùng browser interaction khi UI behavior là điều cần chứng minh.
- Dùng stable test ID hoặc semantic locator.
- Dùng factory/builder cho fixture, nhưng giữ điều kiện quyết định hiện rõ trong test.

Không loại bỏ assertion quan trọng chỉ để giảm maintenance. Mục tiêu là giảm coupling không cần thiết, giữ kiểm tra có giá trị.

### 10.3. Change impact và chi phí cập nhật

Khi một field API đổi tên, cần xác định:
- Bao nhiêu test phụ thuộc field đó?
- Bao nhiêu fixture hoặc builder cần sửa?
- Bao nhiêu contract consumer bị ảnh hưởng?
- Có thể thay đổi ở helper chung hay cần cập nhật từng test?
- Có test nào đang kiểm tra field không còn thuộc contract?

Mapping dependency và traceability giúp ước lượng phạm vi trước khi thay đổi.

## 11. Chi phí của test flaky

Flaky test là test có thể pass hoặc fail trong điều kiện sản phẩm và đầu vào không đổi, do timing, race, dữ liệu, môi trường hoặc yếu tố không xác định.

Flaky test gây chi phí ở ba lớp:
- Execution: chạy lại nhiều lần.
- Investigation: phân loại false alarm và tái hiện khó.
- Maintenance: sửa đồng bộ, timeout, fixture và môi trường.

### 11.1. Đo flaky rate

Một cách đo đơn giản:

\[
Flaky\ Rate =
\frac{\text{Số lần kết quả không ổn định}}
{\text{Tổng lần chạy trong điều kiện tương đương}}
\times 100\%
\]

Cần định nghĩa thế nào là một lần chạy tương đương và phân biệt flaky với failure thật do dữ liệu hoặc môi trường thay đổi.

### 11.2. Chi phí retry

Nếu test được retry tự động, runtime pipeline có thể tăng và failure thật có thể bị che. Ghi:
- Số lần retry.
- Kết quả từng attempt.
- Lý do retry.
- Tỷ lệ pass sau retry.
- Số test được đánh dấu flaky.
- Thời gian kỹ sư xử lý.

Không tính một test pass sau retry là hoàn toàn ổn định nếu attempt đầu fail không giải thích được.

### 11.3. Ưu tiên xử lý flaky

Ưu tiên theo:
- Tần suất fail.
- Mức độ quan trọng của requirement/risk.
- Số pipeline bị ảnh hưởng.
- Thời gian điều tra.
- Khả năng che giấu defect.
- Chi phí chạy lại.

Test flaky ở luồng thanh toán hoặc quyền truy cập cần được xử lý sớm hơn test phụ ít rủi ro, ngay cả khi tần suất tương đương.

## 12. Tính chi phí tự động hóa và điểm hòa vốn

Tự động hóa có chi phí ban đầu và chi phí vận hành. Không nên kết luận tự động hóa luôn rẻ hơn manual.

### 12.1. Các khoản chi phí

**Automation build cost:**
- Phân tích và thiết kế.
- Viết automation.
- Xây dựng fixture/helper.
- Thiết lập pipeline.
- Tạo diagnostics.
- Review và ổn định ban đầu.

**Automation recurring cost:**
- Chạy test và compute.
- Review kết quả.
- Điều tra fail.
- Sửa test khi product thay đổi.
- Nâng cấp framework.
- Duy trì dữ liệu và môi trường.

**Manual recurring cost:**
- Chuẩn bị dữ liệu.
- Thực hiện bước.
- Kiểm tra kết quả.
- Ghi evidence.
- Lặp lại theo release.

### 12.2. Công thức điểm hòa vốn

Giả sử:
- \(C_b\): chi phí xây dựng automation.
- \(C_m\): effort manual cho một chu kỳ.
- \(C_a\): effort vận hành và review automation cho một chu kỳ.
- \(C_u\): effort bảo trì automation trung bình mỗi chu kỳ.

Nếu \(C_m > C_a + C_u\), số chu kỳ hòa vốn gần đúng:

\[
N_{break-even} =
\frac{C_b}{C_m - C_a - C_u}
\]

Nếu mẫu số bằng hoặc nhỏ hơn 0, automation không hòa vốn theo giả định hiện tại. Có thể vẫn có lợi ích khác như chạy nhanh hơn, tăng tần suất, giảm lỗi thao tác hoặc cung cấp evidence nhất quán; cần đánh giá riêng.

### 12.3. Ví dụ minh họa

Giả sử regression manual cần 3 giờ mỗi release, chạy 12 release trong năm. Automation cần:
- 18 giờ xây dựng ban đầu.
- 0,4 giờ vận hành/review mỗi release.
- 6 giờ bảo trì trong năm, tương đương 0,5 giờ mỗi release.

Chi phí manual trong năm:

\[
3 \times 12 = 36\text{ giờ}
\]

Chi phí automation trong năm:

\[
18 + (0,4 \times 12) + 6 = 28,8\text{ giờ}
\]

Chênh lệch tiết kiệm trong năm đầu:

\[
36 - 28,8 = 7,2\text{ giờ}
\]

Điểm hòa vốn gần đúng:

\[
N = \frac{18}{3 - 0,4 - 0,5} \approx 8,6\text{ chu kỳ}
\]

Ví dụ giả định các lần chạy có quy mô tương tự và không tính chi phí cơ hội khác. Dự án cần dùng số liệu thật và xem xét thay đổi tần suất release.

### 12.4. Khi nào không nên tự động hóa?

Có thể chưa nên tự động hóa khi:
- Chức năng thay đổi liên tục và chưa ổn định.
- Test chỉ chạy một lần hoặc rất hiếm.
- Oracle chưa rõ hoặc khó quan sát.
- Setup/cleanup tự động quá đắt.
- Test phụ thuộc đánh giá cảm quan của con người.
- Chi phí bảo trì lớn hơn lợi ích dự kiến.
- Một test manual ngắn có thể xác minh rủi ro thấp hiệu quả hơn.

Có thể tự động hóa một phần, chẳng hạn chuẩn bị fixture và thu evidence, trong khi đánh giá kết quả vẫn do người thực hiện.

## 13. Chọn test theo giá trị và chi phí

Khi bộ test lớn hơn thời gian hoặc tài nguyên cho phép, cần chọn test theo giá trị, rủi ro và chi phí.

Một cách xem xét là:

\[
Test\ Value =
\frac{\text{Risk reduction hoặc information value}}
{\text{Lifecycle cost}}
\]

Đây là cách tư duy, không phải một chỉ số khách quan nếu các thành phần chưa được định nghĩa. Không nên so sánh các giá trị số tùy ý giữa team.

### 13.1. Các yếu tố giá trị

- Mức độ rủi ro được kiểm tra.
- Khả năng phát hiện lỗi trước production.
- Phạm vi người dùng hoặc giao dịch được bảo vệ.
- Độ mới của vùng code thay đổi.
- Lịch sử defect.
- Khả năng tái sử dụng.
- Tốc độ phản hồi cho developer.
- Chất lượng bằng chứng.

### 13.2. Các yếu tố chi phí

- Runtime.
- Setup/cleanup.
- Điều tra false alarm.
- Maintenance.
- Hạ tầng.
- Flaky retry.
- Thời gian chờ và contention.

### 13.3. Giữ test quan trọng dù runtime cao

Không loại bỏ test chỉ vì chậm. Một test kiểm tra data migration, quyền xuyên tenant hoặc tính toàn vẹn payment có thể có giá trị cao. Thay vào đó, xem xét:
- Chạy ở pipeline phù hợp.
- Tối ưu fixture hoặc dữ liệu.
- Giảm dependency không cần thiết.
- Chạy song song an toàn.
- Dùng smoke/targeted suite sớm và full regression ở giai đoạn phù hợp.

## 14. Phân tầng suite để cân bằng feedback và chi phí

Không phải mọi test cần chạy ở mọi commit. Có thể phân tầng theo tốc độ, rủi ro và mục tiêu.

| Suite | Mục tiêu | Thời điểm thường phù hợp |
|---|---|---|
| Fast/unit | Feedback nhanh cho logic | Mỗi commit hoặc thay đổi liên quan |
| Component/API | Kiểm tra contract và tích hợp cục bộ | Pull request hoặc build |
| Integration | Kiểm tra dependency thật | CI theo nhánh hoặc lịch |
| E2E/critical journey | Chứng minh luồng nghiệp vụ quan trọng | Release candidate và lịch |
| Performance/resilience | Tải, failover và phục hồi | Theo lịch hoặc trước release |
| Exploratory/manual | Tình huống cần đánh giá của con người | Theo risk và thay đổi |

Đây là gợi ý tổ chức. Một hệ thống có thể cần integration test ngay ở pull request nếu rủi ro của thay đổi cao.

### 14.1. Test selection theo thay đổi

Dựa trên dependency mapping và traceability:
- Xác định component thay đổi.
- Tìm requirement/condition liên quan.
- Tìm test case kiểm tra chúng.
- Bổ sung test smoke và regression có liên quan.
- Chạy full suite theo policy release.

Test selection giúp giảm runtime mà vẫn giữ đường truy vết đến risk. Không chỉ chọn test theo tên file hoặc folder.

### 14.2. Regression suite tối thiểu

Suite tối thiểu cần được xác định bằng risk và lịch sử defect, không chỉ bằng runtime. Ghi rõ:
- Các luồng critical.
- Các invariant.
- Các security boundary.
- Các integration contract.
- Các defect đã từng tái phát.
- Các test bắt buộc trước release.

## 15. Tối ưu runtime và concurrency

Chạy song song có thể giảm elapsed time nhưng không nhất thiết giảm tổng machine cost hoặc person effort.

### 15.1. Điều kiện để chạy song song

- Fixture và namespace độc lập.
- Không dùng chung mutable resource.
- Test không phụ thuộc thứ tự.
- Port, file path và queue được cô lập.
- Quota đủ cho số worker.
- Database có capacity phù hợp.
- Cleanup không xóa tài nguyên test khác.

### 15.2. Đánh đổi của parallelism

| Lợi ích | Chi phí/rủi ro |
|---|---|
| Giảm elapsed time | Tăng machine concurrency |
| Feedback nhanh hơn | Contention ở database hoặc sandbox |
| Tăng throughput | Khó điều tra race |
| Sử dụng runner tốt hơn | Setup/teardown chạy đồng thời |
| Có thể tăng số test mỗi giờ | Rate limit hoặc quota bị vượt |

### 15.3. Amdahl và giới hạn tăng tốc

Nếu một phần suite không thể song song, tăng số worker sẽ có lợi ích giảm dần. Ngoài phần tuần tự, bottleneck có thể nằm ở database, queue hoặc dependency ngoài.

Đo elapsed time theo mức concurrency, theo dõi queue time và error rate. Không tăng worker chỉ dựa vào giả định rằng nhiều máy hơn luôn nhanh hơn.

### 15.4. Tối ưu bằng cách giảm công việc thừa

Các cách thường hiệu quả:
- Không tạo lại fixture dùng chung bất biến nếu có thể reuse an toàn.
- Dùng test data nhỏ theo condition.
- Loại sleep cố định, thay bằng polling có deadline.
- Tránh gọi external service nếu fake/stub đủ cho mục tiêu test.
- Giữ integration test ở nơi cần bằng chứng thật.
- Cleanup theo namespace thay vì reset toàn bộ môi trường.
- Dùng cache có invalidation rõ ràng.

## 16. Ước lượng chi phí theo release

Một release thường có nhiều suite và nhiều loại effort. Có thể tạo bảng dự báo rồi cập nhật bằng actual.

### 16.1. Mẫu bảng ước lượng

| Nhóm | Số lượng | Effort/test | Tổng effort | Runtime dự kiến |
|---|---:|---:|---:|---:|
| Unit | 240 | 0,2 phút | 48 phút | 2 phút song song |
| API/component | 60 | 2 phút | 120 phút | 12 phút |
| Integration | 25 | 5 phút | 125 phút | 25 phút |
| E2E critical | 12 | 8 phút | 96 phút | 40 phút |
| Manual exploratory | 6 phiên | 45 phút | 270 phút | 270 phút |

Các số liệu chỉ minh họa. “Effort/test” và “runtime” không nhất thiết cộng trực tiếp vì một số test chạy song song hoặc có setup dùng chung.

### 16.2. Thêm investigation và maintenance

Bảng release nên có dự phòng cho:
- Tỷ lệ test fail lịch sử.
- Effort triage trung bình.
- Tỷ lệ flaky.
- Số lần rerun.
- Thay đổi contract dự kiến.
- Số fixture cần cập nhật.
- Dependency upgrade.
- Thời gian review evidence.

Đừng chỉ dự báo runtime rồi kết luận toàn bộ test effort.

### 16.3. Cập nhật forecast bằng actual

Sau mỗi release:
- So sánh estimate và actual.
- Phân tích sai lệch.
- Ghi nguyên nhân.
- Cập nhật baseline.
- Điều chỉnh hệ số theo loại test.
- Không dùng một release bất thường làm chuẩn duy nhất.

## 17. Mẫu ghi nhận chi phí theo test

Có thể lưu dữ liệu ở test management system, CI report hoặc bảng theo dõi.

~~~text
Test Case ID: TC-PAY-RETRY-006
Requirement ID: REQ-PAY-009
Risk ID: RSK-PAY-03
Test Level: API Integration
Automation: Automated

Execution:
  setup_person_minutes: 2.0
  runtime_seconds: 14
  wait_seconds: 5
  verification_person_minutes: 1.0
  cleanup_seconds: 3
  retry_count: 0

Investigation:
  failure_count: 2
  median_triage_minutes: 8
  reproduction_rate: 100%
  last_failure_class: product_defect

Maintenance:
  changes_last_3_releases: 1
  maintenance_minutes: 25
  flaky_incidents: 0

Evidence:
  run_id: RUN-2026-041
  build_id: BUILD-245
  fixture_id: FIX-PAY-RETRY-006
  trace_reference: TRACE-006
~~~

Không nhất thiết mọi trường phải được thu thập ngay. Bắt đầu với các số liệu có thể lấy tin cậy, sau đó mở rộng khi chúng hỗ trợ quyết định.

## 18. Ví dụ so sánh hai phương án test

Giả sử một quy tắc quan trọng cần kiểm tra trên mỗi release.

| Tiêu chí | Manual API check | Automated API test |
|---|---:|---:|
| Chi phí tạo ban đầu | 0,5 giờ | 10 giờ |
| Effort mỗi lần chạy | 20 phút | 3 phút review/vận hành |
| Runtime máy | Không đáng kể | 20 giây |
| Maintenance mỗi release | 2 phút | 8 phút |
| Điều tra khi fail | 10 phút | 6 phút nếu diagnostics tốt |
| Khả năng chạy song song | Hạn chế | Cao nếu fixture cô lập |
| Tần suất phù hợp | Ít lần | Nhiều lần |

Nếu chỉ chạy một lần, manual có thể rẻ hơn. Nếu chạy thường xuyên và automation ổn định, phương án tự động có thể tiết kiệm effort và tạo feedback nhanh hơn. Cần tính cả số lần chạy dự kiến, maintenance và điều tra thực tế.

### 18.1. Không chỉ so sánh chi phí

Còn cần so sánh:
- Độ tin cậy của expected result.
- Phạm vi dữ liệu.
- Khả năng phát hiện defect.
- Thời gian feedback.
- Khả năng tái lập.
- Evidence.
- Risk còn lại.

Một phương án rẻ hơn nhưng không kiểm tra được side effect quan trọng có thể không đáp ứng mục tiêu.

## 19. Tối giản bộ test mà vẫn giữ coverage

Tối giản không phải xóa test chậm hoặc giảm số lượng cho đẹp báo cáo. Cần loại bỏ chi phí không tạo thêm giá trị kiểm chứng.

### 19.1. Tìm test trùng lặp

Hai test có thể trùng nếu:
- Cùng condition.
- Cùng lớp dữ liệu.
- Cùng expected.
- Cùng mức test.
- Cùng ranh giới và side effect.

Tuy nhiên, hai test cùng request nhưng khác test level có thể cung cấp bằng chứng khác nhau. Ví dụ unit test xác minh policy function và API test xác minh wiring/authentication.

### 19.2. Gộp test có kiểm soát

Có thể gộp các case tương tự bằng parameterized/data-driven test nếu:
- Expected vẫn rõ cho từng dữ liệu.
- Khi fail biết row nào thất bại.
- Không tạo state dependency giữa các lần lặp.
- Setup/cleanup vẫn độc lập.
- Traceability của từng condition không mất.

Không gộp các case có risk hoặc side effect khác nhau chỉ để giảm số test method.

### 19.3. Loại test obsolete

Trước khi retire:
- Kiểm tra requirement còn hiệu lực không.
- Kiểm tra risk có được kiểm tra nơi khác không.
- Xem defect history.
- Xác định test có evidence duy nhất không.
- Cập nhật traceability và version.
- Ghi người review và lý do.

Không xóa test chỉ vì nhiều lần pass. Test regression có thể có giá trị chính vì nó bảo vệ khỏi lỗi đã từng xảy ra.

### 19.4. Giữ coverage ở cấp condition/risk

Sau khi gộp hoặc xóa test, rà soát:
- Mọi critical condition vẫn có test.
- Risk quan trọng vẫn có bằng chứng.
- Boundary và negative path không biến mất.
- Test execution vẫn đủ cho exit criteria.
- Không có orphan requirement hoặc condition.

## 20. Review chi phí và bảo trì định kỳ

Một lần review định kỳ có thể phát hiện test suite đang tăng chi phí.

### 20.1. Các câu hỏi review

- Test nào chiếm nhiều runtime nhất?
- Test nào thường fail nhưng ít tìm ra product defect?
- Test nào có median triage time cao?
- Test nào cần sửa mỗi lần UI/API thay đổi?
- Fixture nào dùng chung và gây xung đột?
- Test nào không có owner?
- Test nào đã disabled quá lâu?
- Có test nào kiểm tra cùng condition bằng cùng bằng chứng?
- Có rủi ro quan trọng chưa được test?
- Có thể chuyển test sang cấp rẻ hơn mà vẫn giữ mục tiêu không?

### 20.2. Pareto analysis

Có thể xếp hạng test theo tổng chi phí hoặc số lần điều tra để tìm nhóm nhỏ tạo phần lớn gánh nặng. Ví dụ, 15 test browser có thể chiếm 70% runtime hoặc một nhóm flaky có thể chiếm phần lớn triage.

Pareto giúp chọn nơi bắt đầu cải thiện. Nó không có nghĩa nên xóa các test đắt nhất; hãy xác định nguyên nhân và giá trị bảo vệ trước.

### 20.3. Ownership

Mỗi suite hoặc nhóm test nên có owner chịu trách nhiệm:
- Độ đúng của test.
- Traceability.
- Runtime và reliability.
- Fixture lifecycle.
- Maintenance backlog.
- Review obsolete/duplicate.
- Chỉ số và mục tiêu cải thiện.

Owner không nhất thiết tự sửa mọi lỗi nhưng cần đảm bảo có người nhận xử lý.

## 21. Chọn hành động cải thiện theo nguyên nhân

| Vấn đề quan sát | Hướng cải thiện |
|---|---|
| Runtime cao do setup lặp | Reuse fixture bất biến hoặc tối ưu setup |
| Runtime cao do sleep | Poll theo điều kiện với deadline |
| Cleanup chậm | Cleanup theo namespace, xóa đúng resource |
| Triage lâu | Thêm assertion context, correlation ID và snapshot |
| Flaky do timing | Clock control, synchronization và wait condition |
| Flaky do shared data | Per-test namespace và isolation |
| Maintenance cao do locator | Semantic locator hoặc stable test ID |
| Maintenance cao do mock coupling | Mock contract boundary, không mock implementation detail |
| Test trùng | Review condition và evidence trước khi gộp |
| Suite quá nặng cho PR | Chọn targeted suite theo dependency/risk |
| Full suite chạy lâu | Phân tầng pipeline và parallelism an toàn |
| False alarm do môi trường | Health check, dependency readiness và phân loại blocked |

Mỗi hành động nên có baseline, mục tiêu, owner và cách đo sau thay đổi.

## 22. Các rủi ro khi tối ưu chi phí

Tối ưu sai có thể làm giảm chất lượng kiểm thử:
- Giảm timeout khiến test fail giả.
- Retry tự động che defect.
- Bỏ assertion để test chạy nhanh.
- Dùng fixture chung làm test phụ thuộc.
- Chỉ chạy smoke suite và bỏ regression critical.
- Mock dependency quan trọng khiến test không kiểm tra integration.
- Xóa test chậm mà không xem risk.
- Bỏ cleanup để giảm runtime.
- Giảm log đến mức không thể điều tra.

Mọi tối ưu cần đánh giá tác động đến expected result, risk coverage và khả năng chẩn đoán.

### 22.1. Định nghĩa guardrail

Trước khi tối ưu, ghi các điều không được suy giảm:
- Critical condition vẫn được kiểm tra.
- Expected result và side effect assertion được giữ.
- Test độc lập và deterministic.
- Cleanup vẫn được xác minh.
- Evidence đủ cho điều tra.
- Không tăng false negative hoặc che giấu failure.

### 22.2. Đo trước và sau

So sánh cùng điều kiện:
- Cùng commit hoặc dataset tương đương.
- Cùng runner/resource.
- Cùng suite scope.
- Cùng concurrency.
- Cùng cache state nếu ảnh hưởng.
- Cùng định nghĩa effort và runtime.

Báo cả mức thay đổi và trade-off, không chỉ nêu phần trăm runtime giảm.

## 23. Bộ test case mẫu cho chi phí và khả năng bảo trì

| Test ID | Tình huống cần đánh giá | Expected |
|---|---|---|
| COST-01 | Đo setup, run, verify và cleanup riêng | Có số liệu theo từng giai đoạn |
| COST-02 | So sánh person effort với elapsed time | Hai đại lượng được báo riêng |
| COST-03 | Ước lượng từ ba điểm | Có giả định O/M/P và range |
| COST-04 | Tính investigation effort theo failure class | Không gộp product/test/environment |
| COST-05 | Test fail có diagnostic context | Có ID, expected/actual và evidence |
| COST-06 | Fixture được giữ khi điều tra theo policy | Có TTL và cleanup sau đó |
| COST-07 | Đo maintenance sau API contract change | Ghi số test và effort cần sửa |
| COST-08 | Flaky test được retry | Attempt và nguyên nhân được lưu |
| COST-09 | Tính automation break-even | Tính cả build, recurring và maintenance |
| COST-10 | Chọn test cho pull request | Critical risk và dependency liên quan vẫn được cover |
| COST-11 | Chạy suite song song | Không xung đột fixture hoặc cleanup |
| COST-12 | Gộp test parameterized | Traceability và failure isolation vẫn rõ |
| COST-13 | Retire test obsolete | Không mất coverage duy nhất |
| COST-14 | Tối ưu runtime | Không giảm expected assertions hoặc risk coverage |
| COST-15 | Review test có triage time cao | Có nguyên nhân và hành động cải thiện |
| COST-16 | So sánh estimate và actual | Sai lệch được giải thích và cập nhật baseline |

### 23.1. Test tính đúng của mô hình chi phí

Nếu dùng bảng tính hoặc script tính tổng, tạo case có giá trị đã biết:
- Không có lần fail.
- Có một failure.
- Có nhiều lần retry.
- Maintenance bằng 0.
- Mẫu số break-even bằng 0 hoặc âm.
- Một phần effort dùng chung cho suite.
- Runtime song song khác tổng machine time.

Expected phải kiểm tra công thức và cách xử lý trường hợp biên. Không để chia cho 0 hoặc cộng trùng chi phí setup.

## 24. Mẫu báo cáo ước lượng chi phí

~~~text
Scope:
  release: REL-2026-04
  component: order-service
  test_baseline: TEST-BASELINE-12

Execution:
  planned_tests: 180
  expected_elapsed_minutes: 42
  person_effort_hours: 5.5
  machine_minutes: 68
  setup_effort_minutes: 35
  cleanup_effort_minutes: 20

Investigation:
  historical_failures: 14
  expected_triage_hours: 2.5
  median_diagnosis_minutes: 18
  flaky_incidents: 3
  blocked_dependencies: 1

Maintenance:
  expected_test_update_hours: 4
  fixture_update_hours: 1.5
  framework/environment_hours: 1
  maintenance_owner: QA-platform

Assumptions:
  runner_capacity: 4 workers
  sandbox_available: true
  test_data_version: FIXTURE-18

Risks:
  payment retry tests depend on provider sandbox
  browser suite has known intermittent timing issue

Decision:
  critical suite: run on release candidate
  fast suite: run on every pull request
  blocked tests: resolve or record approved exception
~~~

Mẫu này là khung tham khảo. Chỉ đưa vào báo cáo các con số có nguồn, có phạm vi và có cách tính được giải thích.

## 25. Quy trình ước lượng và cập nhật chi phí

1. Xác định phạm vi test, release và khoảng thời gian.
2. Phân loại test theo level, risk và dependency.
3. Tách setup, execution, wait, verification và cleanup.
4. Thu thập runtime, effort và machine cost từ lịch sử.
5. Ước lượng investigation theo failure class và diagnostic quality.
6. Ước lượng maintenance theo change frequency và coupling.
7. Dùng bottom-up, analogous, parametric hoặc three-point phù hợp.
8. Ghi giả định, bất định và contingency.
9. So sánh manual/automation khi cần.
10. Chọn suite theo risk, dependency và feedback time.
11. Thực thi và thu actual.
12. Phân tích sai lệch và cập nhật baseline.
13. Review test đắt, flaky, trùng hoặc obsolete.
14. Xác minh tối ưu không làm mất coverage và evidence.

### 25.1. Cập nhật ước lượng theo dữ liệu thực tế

Ước lượng ban đầu là giả định. Sau mỗi chu kỳ, hãy cập nhật bằng:
- Median runtime theo loại test.
- P90/P95 elapsed time cho suite.
- Effort triage theo failure class.
- Maintenance hours theo release.
- Flaky rate và retry count.
- Chi phí setup/cleanup.
- Tỷ lệ test bị obsolete hoặc cần sửa.

Không dùng dữ liệu từ môi trường khác mà không ghi rõ khác biệt.

### 25.2. Ghi nhận độ bất định

Với các phần chưa rõ:
- Dùng range thay vì một con số chính xác giả tạo.
- Nêu dependency hoặc quyết định còn chờ.
- Tách estimate có dữ liệu và estimate dựa trên giả định.
- Ghi contingency và trigger để cập nhật.
- Không cộng một buffer tùy ý nhiều lần ở các lớp khác nhau.

## 26. Checklist review chi phí thực thi, điều tra và bảo trì

**Phạm vi và cách đo**
- Đã xác định phạm vi là test case, suite, pipeline hay release?
- Person effort, elapsed time và machine time được tách?
- Setup, wait, verification và cleanup được ghi riêng?
- Ranh giới chi phí trực tiếp/gián tiếp được nêu?
- Đơn vị và kỳ đo nhất quán?

**Execution**
- Runtime dựa trên dữ liệu lịch sử hoặc giả định rõ?
- Fixture và dependency có ảnh hưởng đến thời gian?
- Có phân biệt suite setup với per-test setup?
- Cleanup và retry có được tính?
- Parallelism có thể gây contention hoặc tăng machine cost?

**Investigation**
- Failure được phân loại theo product, test, data, environment và flaky?
- Có đo triage/reproduction/diagnosis riêng khi cần?
- Assertion và evidence đủ để tái hiện?
- Fixture có thể được giữ an toàn khi điều tra?
- False alarm và retry có được theo dõi?

**Maintenance**
- Có tính cập nhật requirement, fixture, contract và framework?
- Test coupling và change impact được xem xét?
- Flaky test có owner và backlog?
- Test obsolete/duplicate được review trước khi retire?
- Có đo maintenance hours theo release?

**Automation và tối ưu**
- Tính cả build cost và recurring maintenance?
- Break-even dùng giả định và số lần chạy thực tế?
- Test được chọn theo risk và value?
- Không loại test critical chỉ vì chậm?
- Gộp test vẫn giữ expected và traceability?
- Tối ưu không làm giảm evidence hoặc cleanup?

**Báo cáo**
- Estimate và actual được so sánh?
- Range và bất định được ghi?
- Có owner, baseline và thời điểm cập nhật?
- Các gap hoặc blocked dependency được thể hiện?
- Guardrail về risk coverage và chất lượng được giữ?

## 27. Kết luận

Ước lượng chi phí test cần nhìn toàn bộ vòng đời. Chi phí thực thi cho biết cần bao nhiêu thời gian và tài nguyên để tạo kết quả; chi phí điều tra cho biết nhóm mất bao nhiêu công sức để hiểu một lần fail; chi phí bảo trì cho biết cần bao nhiêu effort để test tiếp tục đúng và ổn định khi hệ thống thay đổi.

Hãy tách person effort, elapsed time và machine cost; dùng dữ liệu lịch sử cùng giả định rõ; phân loại failure; đo flaky và maintenance; và tính cả chi phí ban đầu lẫn recurring khi cân nhắc automation. Khi tối giản hoặc tối ưu suite, giữ các condition và risk quan trọng, expected result, traceability và evidence. Một bộ test tốt không nhất thiết là bộ test rẻ nhất hoặc ngắn nhất, mà là bộ test tạo đủ bằng chứng cho quyết định với chi phí vòng đời có thể hiểu, dự báo và cải thiện.
