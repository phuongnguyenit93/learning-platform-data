# Kiểm chứng tính năng mới và kiểm chứng hành vi cần giữ nguyên

## 1. Một thay đổi cần hai câu hỏi kiểm thử

Một hệ thống đặt phòng họp đang hoạt động ổn định. Nhóm bổ sung tính năng **đặt phòng định kỳ** để nhân viên có thể đặt cùng một phòng vào mỗi thứ Hai trong sáu tuần. Sau khi triển khai, test cho tính năng mới có thể xác nhận sáu booking được tạo đúng lịch. Nhưng thay đổi này cũng chạm vào logic lịch, kiểm tra xung đột, quyền đặt phòng, thông báo và bộ lọc danh sách. Một lần chạy thành công cho tính năng mới chưa chứng minh các luồng đặt phòng đơn lẻ vẫn hoạt động như trước.

Vì vậy, khi phần mềm được thêm tính năng hoặc sửa đổi, nhóm cần trả lời hai câu hỏi:

1. **Hành vi mới có hoạt động đúng theo yêu cầu không?** Đây là mục tiêu kiểm chứng tính năng mới hoặc hành vi đã thay đổi.
2. **Những hành vi vốn phải tiếp tục đúng có còn hoạt động không?** Đây là mục tiêu của kiểm thử hồi quy (regression testing).

Khi một defect đã được sửa, còn có một câu hỏi cụ thể hơn: **trường hợp từng thất bại đã thực sự được sửa chưa?** Hoạt động này thường gọi là kiểm thử xác nhận (confirmation testing/retesting). Retest xác minh lỗi cụ thể đã được khắc phục; regression testing kiểm tra các khu vực có thể bị ảnh hưởng bởi thay đổi.

Trong chương **Mục đích các lượt chạy** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này tập trung vào việc chọn và tổ chức các lượt chạy kiểm thử để xác minh tính năng mới và bảo vệ hành vi hiện có.

Sau bài học, bạn có thể:

1. Phân biệt kiểm thử tính năng mới, confirmation testing/retesting và regression testing.
2. Xác định mục tiêu, test basis, phạm vi, điều kiện và tiêu chí kết thúc của từng lượt chạy.
3. Phân tích tác động thay đổi để chọn các test case hồi quy phù hợp.
4. Ưu tiên kiểm thử theo rủi ro, quan hệ phụ thuộc, lịch sử defect và mức độ ảnh hưởng.
5. Tổ chức smoke test, targeted regression và full regression trong pipeline hoặc trước phát hành.
6. Chuẩn bị build, môi trường, dữ liệu và trạng thái ban đầu để kết quả có thể lặp lại.
7. Đánh giá Pass, Fail, Blocked, Not Run và flaky test mà không phóng đại mức bao phủ.
8. Báo cáo bằng chứng cho hành vi mới, lỗi đã sửa và hành vi cần giữ nguyên.

**Tình huống xuyên suốt (giả định học tập):** một ứng dụng đặt phòng họp có web UI, Booking API, database, Calendar Provider và Notification Service. Nhóm bổ sung đặt phòng định kỳ và sửa lỗi hủy booking tại đúng mốc thời gian. Quy tắc, ID và số liệu trong bài chỉ là ví dụ; dự án thực tế phải dùng yêu cầu và baseline đã được phê duyệt.

## 2. Ba mục đích cần phân biệt

### 2.1. Kiểm chứng tính năng mới hoặc hành vi đã thay đổi

Hoạt động này kiểm tra chức năng mới có đáp ứng yêu cầu, acceptance criteria và thiết kế được duyệt hay không.

Ví dụ với đặt phòng định kỳ:

- Người dùng chọn tần suất, ngày kết thúc và khung giờ.
- Hệ thống tạo đúng các booking trong chuỗi.
- Các ngày không hợp lệ hoặc vượt giới hạn bị từ chối.
- Nếu một ngày bị xung đột, hệ thống xử lý theo quy tắc đã chốt.
- Người dùng có thể xem, sửa hoặc hủy chuỗi theo phạm vi được hỗ trợ.

Test basis chính là yêu cầu mới, acceptance criteria, API contract, mô hình dữ liệu/trạng thái và quy tắc tương tác liên quan.

### 2.2. Confirmation testing / retesting

**Kiểm thử xác nhận** chạy lại trường hợp đã phát hiện failure sau khi có bản sửa, nhằm xác minh defect cụ thể đã được khắc phục trong điều kiện đã ghi nhận.

Ví dụ: trước đây hủy booking đúng 120 phút trước giờ bắt đầu bị từ chối sai. Sau khi sửa, chạy lại test với cùng loại tài khoản, booking, thời điểm và oracle để xác minh hành vi đã đúng.

Retest cần tập trung vào:

- Điều kiện kích hoạt defect.
- Dữ liệu và trạng thái ban đầu.
- Build có chứa bản sửa.
- Expected đã được xác nhận.
- Bằng chứng mới và kết quả so với lần Fail trước.

Retest Pass xác nhận trường hợp đã kiểm tra trong điều kiện đó. Nó không chứng minh các khu vực liên quan khác không bị ảnh hưởng.

### 2.3. Regression testing

**Kiểm thử hồi quy** kiểm tra các hành vi vốn đã hoạt động và cần tiếp tục đúng sau một thay đổi. Thay đổi có thể là thêm tính năng, sửa defect, refactor, nâng cấp thư viện, thay schema, đổi cấu hình hoặc triển khai hạ tầng.

Ví dụ, thêm đặt phòng định kỳ có thể ảnh hưởng:

- Đặt một lần.
- Kiểm tra phòng trống và xung đột.
- Hủy một booking đơn lẻ.
- Phân quyền owner/admin.
- Hiển thị danh sách và bộ lọc.
- Đồng bộ Calendar Provider.
- Gửi thông báo và xử lý retry.

Regression không chỉ chạy lại tất cả test cũ một cách máy móc. Mục tiêu là chọn tập test đủ để kiểm tra những hành vi có nguy cơ bị ảnh hưởng, dựa trên phân tích thay đổi và rủi ro.

### 2.4. Bảng so sánh

| Góc nhìn | Tính năng mới/thay đổi | Confirmation / retest | Regression |
| --- | --- | --- | --- |
| Câu hỏi chính | Hành vi mới có đáp ứng yêu cầu không? | Defect cụ thể đã được sửa chưa? | Hành vi hiện có có còn đúng sau thay đổi không? |
| Test basis | Yêu cầu/acceptance criteria mới hoặc được sửa | Defect report và expected có thẩm quyền | Yêu cầu hiện hành và các hành vi cần giữ |
| Phạm vi | Luồng mới và các điều kiện của nó | Trường hợp từng thất bại và điều kiện liên quan trực tiếp | Khu vực bị ảnh hưởng trực tiếp/gián tiếp và rủi ro |
| Thời điểm | Khi tính năng có thể được kiểm tra | Sau khi có bản sửa | Sau mọi thay đổi có nguy cơ gây side effect |
| Ví dụ | Tạo chuỗi sáu booking | Hủy tại đúng mốc 120 phút | Đặt một lần vẫn hoạt động, không tạo lịch trùng |
| Kết luận | Tính năng mới đạt trong phạm vi đã thử | Failure cụ thể không còn tái hiện trong điều kiện đã thử | Các hành vi được chọn vẫn đạt trong phạm vi regression |

Một lượt chạy có thể chứa cả ba mục đích nếu được phân loại rõ theo test case và kết quả. Tuy nhiên, báo cáo nên tách được **tính năng mới**, **retest** và **regression** để người đọc hiểu bằng chứng đang hỗ trợ claim nào.

## 3. Phân biệt test run, test case và test suite

### 3.1. Test case là gì?

**Test case** mô tả một điều kiện cần kiểm tra, dữ liệu, precondition, bước thực thi và kết quả kỳ vọng. Ví dụ TC-RECUR-VALID-01 kiểm tra tạo một chuỗi booking hợp lệ.

### 3.2. Test suite là gì?

**Test suite** là tập hợp test case được nhóm theo chức năng, mục tiêu, rủi ro hoặc cấp độ. Ví dụ:

- NewFeature_RecurringBooking
- Retest_CancellationBoundary
- Regression_CoreBooking
- Regression_Notifications

Suite có thể được tổ chức lại theo release hoặc pipeline.

### 3.3. Test run là gì?

**Test run** là một lần thực thi một tập test case trên build, cấu hình, dữ liệu và môi trường cụ thể. Cùng một suite chạy trên hai build khác nhau là hai test run khác nhau.

Một test run cần ghi tối thiểu:

- Run ID và mục đích.
- Build/commit và cấu hình.
- Environment và test data.
- Danh sách test case/version.
- Người hoặc pipeline thực thi.
- Thời điểm bắt đầu/kết thúc.
- Kết quả, evidence, defect và giới hạn.

Không nên dùng “suite đã Pass” nếu chưa xác định suite version, build và lần chạy cụ thể.

## 4. Xác định test basis và tiêu chí kết luận

### 4.1. Nguồn căn cứ cho tính năng mới

Trước khi chạy test, cần xác nhận:

- Requirement ID và phiên bản.
- Acceptance criteria.
- API contract/schema.
- Data model và state transition.
- Quy tắc nghiệp vụ và ngoại lệ.
- Quyền, vai trò và giới hạn.
- Yêu cầu phi chức năng nếu tính năng có tác động.

Ví dụ đặt phòng định kỳ cần làm rõ: tần suất nào được hỗ trợ, số lần tối đa, xử lý ngày nghỉ, timezone, xung đột một phần, quyền hủy cả chuỗi hay từng lần.

### 4.2. Nguồn căn cứ cho retest

Defect report nên có:

- Requirement/test basis đã tạo expected.
- Steps và dữ liệu tái hiện.
- Build và môi trường ban đầu.
- Actual failure.
- Mức độ tái hiện.
- Bản sửa hoặc commit được xác định.

Nếu expected trong defect report sai hoặc yêu cầu đã đổi, phải cập nhật căn cứ trước khi retest. Không nên tiếp tục xác minh theo một expected đã lỗi thời.

### 4.3. Nguồn căn cứ cho regression

Regression cần biết:

- Các yêu cầu hiện hành phải được giữ.
- Quan hệ phụ thuộc giữa module và service.
- Các vùng code/config/schema bị thay đổi.
- Các luồng có lịch sử defect.
- Những rủi ro có thể lan qua giao diện hoặc dữ liệu dùng chung.
- Các tiêu chí phát hành bắt buộc.

Một test case cũ không tự động còn hợp lệ nếu yêu cầu đã thay đổi. Hãy kiểm tra version và oracle trước khi dùng nó làm bằng chứng regression.

### 4.4. Oracle và expected phải độc lập, rõ ràng

Với cả ba mục đích, cần biết vì sao expected là đúng. Ví dụ “đặt định kỳ sáu tuần” phải có quy tắc xác định ngày nào được tạo, cách xử lý ngày lễ và điều kiện dừng. Không tự suy ra quy tắc từ hành vi code hiện tại.

Nếu yêu cầu chưa rõ:

- Ghi câu hỏi và người có thẩm quyền trả lời.
- Đánh dấu test là pending clarification nếu chưa có oracle.
- Có thể tiếp tục các test độc lập đã rõ.
- Không mở defect chỉ vì actual khác giả định cá nhân.

## 5. Kiểm thử tính năng mới có hệ thống

### 5.1. Đi từ luồng chính đến điều kiện biên

Với một tính năng mới, có thể phân tích theo nhóm:

1. **Happy path:** đầu vào hợp lệ và luồng chính.
2. **Validation:** thiếu trường, sai định dạng, giá trị ngoài miền.
3. **Boundary:** giá trị nhỏ nhất/lớn nhất, mốc thời gian và giới hạn số lượng.
4. **State transition:** trạng thái trước/sau và hành động không hợp lệ.
5. **Permission:** role được phép và không được phép.
6. **Integration:** API, database, queue và external provider.
7. **Error handling:** timeout, lỗi phụ thuộc, retry và partial failure.
8. **Non-functional:** hiệu năng, bảo mật, accessibility hoặc compatibility theo rủi ro.

### 5.2. Ví dụ yêu cầu đặt phòng định kỳ

Các quy tắc giả định:

- Nhân viên có quyền tạo chuỗi định kỳ hằng tuần.
- Chuỗi có tối đa sáu lần đặt.
- Mỗi lần có cùng thời lượng và cùng phòng.
- Nếu một ngày bị chiếm, hệ thống báo rõ ngày xung đột; quy tắc tạo phần còn lại phải được product owner xác nhận.
- Mỗi booking được tạo có ID riêng và liên kết với series ID.
- Người dùng có thể xem chuỗi và hủy từng lần theo quyền được cấp.

Những quy tắc này là căn cứ ví dụ. Nếu sản phẩm thực tế cho phép bỏ qua ngày xung đột hoặc từ chối cả chuỗi, expected phải phản ánh quyết định đã duyệt.

### 5.3. Ma trận test condition cho tính năng mới

| Nhóm | Điều kiện | Điểm cần xác minh |
| --- | --- | --- |
| Happy path | Tạo chuỗi sáu lần, không có xung đột | Số booking, ngày, giờ, series ID và trạng thái |
| Giới hạn | Tạo chuỗi vượt số lần tối đa | Validation và không tạo dữ liệu ngoài ý muốn |
| Biên | Chuỗi chỉ có một lần | Hành vi có tương thích quy tắc |
| Ngày tháng | Chuỗi đi qua cuối tháng/năm | Ngày được tính đúng |
| Timezone | Người dùng và server có timezone khác nhau | Thời điểm tuyệt đối và hiển thị đúng |
| Xung đột | Một ngày bị chiếm | Kết quả theo chính sách đã chốt |
| Quyền | Viewer tạo hoặc hủy chuỗi | Bị từ chối, không có side effect |
| Retry | Client gửi lại cùng yêu cầu sau timeout | Không tạo chuỗi trùng |
| Hủy | Hủy một occurrence hoặc cả chuỗi | Phạm vi thay đổi đúng |
| Tích hợp | Calendar Provider hoặc Notification Service lỗi | Trạng thái đồng bộ và phục hồi đúng |

### 5.4. Test case mẫu cho tính năng mới

**TC-RECUR-VALID-01 — Tạo chuỗi đặt phòng định kỳ hợp lệ**

- **Mục tiêu:** xác minh người dùng tạo được chuỗi booking theo acceptance criteria.
- **Test basis:** REQ-RECUR-01, AC-RECUR-01 và API contract v2 (giả định).
- **Preconditions:** tài khoản Employee có quyền; ROOM-A còn trống trong cả sáu khoảng; môi trường và timezone đã ghi.
- **Input:** thứ Hai trong sáu tuần liên tiếp, 09:00–10:00, cùng phòng ROOM-A.
- **Steps:** đăng nhập → mở chức năng định kỳ → nhập tần suất và ngày kết thúc → xem trước chuỗi → xác nhận → truy vấn các booking theo series ID.
- **Expected:** đúng sáu booking được tạo; từng booking có ngày/giờ đúng, series ID chung, booking ID riêng và trạng thái theo contract; giao diện hiển thị đúng chuỗi.
- **Evidence:** request/response, series ID, booking IDs, dữ liệu cuối, screenshot và build.
- **Status ban đầu:** Not Run.

### 5.5. Không chỉ kiểm tra giao diện

Một test UI có thể xác nhận người dùng nhập được tần suất, nhưng cần kiểm tra thêm:

- API nhận đúng recurrence rule.
- Database lưu series và occurrence đúng.
- Không tạo booking trùng.
- Retry không tạo thêm series.
- Event và notification tương ứng được phát đúng số lần.
- Hủy một occurrence không vô tình hủy cả chuỗi.

Tính năng mới thường chạm nhiều lớp. Chọn điểm quan sát phù hợp với claim cần chứng minh.

## 6. Confirmation testing / retest sau khi sửa defect

### 6.1. Mục đích và phạm vi

Retest trả lời: **failure đã báo có còn xảy ra sau bản sửa không?**

Ví dụ defect: hủy booking đúng 120 phút trước giờ bắt đầu bị từ chối, mặc dù acceptance criteria cho phép tại đúng mốc này.

Retest nên:

- Dùng lại điều kiện và dữ liệu kích hoạt defect.
- Chạy trên build có bản sửa.
- Giữ oracle theo requirement đã xác nhận.
- Thu thập actual mới.
- Ghi rõ nếu môi trường hoặc điều kiện đã thay đổi.

### 6.2. Test case mẫu cho retest

**TC-RETEST-CANCEL-BOUNDARY-01 — Hủy booking đúng mốc 120 phút**

- **Defect:** BUG-CANCEL-017 (giả định).
- **Test basis:** AC-CANCEL-04, yêu cầu owner được hủy khi còn ít nhất 120 phút.
- **Preconditions:** booking Confirmed, tài khoản đúng owner, startAt là 10:00 theo timezone đã chốt.
- **Input:** gửi yêu cầu hủy tại 08:00:00.
- **Steps:** tạo booking → xác minh trạng thái Confirmed → đặt clock test theo mốc → gửi yêu cầu hủy → đọc response và trạng thái cuối.
- **Expected:** yêu cầu được chấp nhận và booking chuyển Cancelled.
- **Evidence:** build sửa, clock, request ID, response và record cuối.
- **Kết luận:** Pass nếu failure cụ thể không còn xảy ra trong điều kiện đã ghi; Fail nếu vẫn tái hiện.

### 6.3. Khi nào retest không đủ?

Retest không thay thế regression nếu bản sửa có thể ảnh hưởng:

- Các mốc thời gian lân cận.
- Quyền hủy của Admin/owner.
- Hủy chuỗi định kỳ.
- Notification và Calendar sync.
- Retry hoặc giao dịch đồng thời.
- Các luồng dùng chung hàm tính thời gian.

Retest xác minh defect cụ thể; regression tìm side effect có thể xuất hiện ở nơi khác.

## 7. Regression testing: giữ hành vi hiện có

### 7.1. Regression không có nghĩa chạy mọi test sau mọi thay đổi

Một bộ full regression lớn có thể tốn nhiều giờ hoặc nhiều ngày, cần môi trường phức tạp và tạo kết quả khó triage. Với thay đổi nhỏ, nhóm có thể chọn targeted regression dựa trên impact analysis. Với thay đổi sâu, rủi ro cao hoặc trước release, phạm vi có thể mở rộng.

Lựa chọn phải có căn cứ:

- Thành phần và file đã thay đổi.
- API/schema hoặc contract liên quan.
- Dependency graph.
- Shared component được nhiều luồng dùng.
- Test từng phát hiện defect trong vùng đó.
- Severity nếu hành vi bị hỏng.
- Mức độ thay đổi và độ tin cậy của test suite.

### 7.2. Phân tích tác động thay đổi (change impact analysis)

Một quy trình tham khảo:

1. Đọc change request, commit hoặc mô tả bản sửa.
2. Xác định module, API, schema, config và dependency bị ảnh hưởng.
3. Liên kết các requirement và risk liên quan.
4. Tìm test case bao phủ trực tiếp các thành phần đó.
5. Mở rộng tới các luồng dùng chung hoặc phụ thuộc dữ liệu.
6. Bổ sung test cho failure mode mới do thay đổi tạo ra.
7. Ghi rõ test nào được chọn, loại trừ và lý do.

~~~mermaid
flowchart TD
    A["Thay đổi code / config / schema / requirement"] --> B["Xác định thành phần và dependency"]
    B --> C["Liên kết requirement, risk và lịch sử defect"]
    C --> D["Chọn test trực tiếp bị ảnh hưởng"]
    D --> E["Mở rộng sang luồng dùng chung và vùng lân cận"]
    E --> F["Ưu tiên theo rủi ro"]
    F --> G["Chạy targeted regression hoặc full regression"]
    G --> H["Đánh giá kết quả và khoảng trống"]
~~~

### 7.3. Ví dụ regression sau khi thêm recurrence

Nếu tính năng mới dùng chung Booking Service, bộ regression có thể gồm:

- Đặt phòng một lần.
- Từ chối booking chồng lấn.
- Hai booking chạm biên thời gian được xử lý đúng.
- Hủy một booking.
- Quyền owner và admin.
- Hiển thị lịch trong danh sách.
- Đồng bộ Calendar Provider.
- Notification sau khi booking Confirmed.
- Retry cùng idempotency key.
- Tìm kiếm theo phòng và khoảng thời gian.

Các test này không kiểm tra tính năng định kỳ mới; chúng kiểm tra các hành vi đã có cần được bảo toàn sau khi code dùng chung thay đổi.

### 7.4. Test case mẫu cho regression

**TC-REG-BOOK-ONCE-01 — Đặt phòng một lần vẫn hoạt động sau thay đổi recurrence**

- **Mục tiêu:** bảo vệ luồng đặt phòng đơn lẻ.
- **Test basis:** BR-BOOK-01 và contract hiện hành.
- **Preconditions:** ROOM-B trống, tài khoản Employee hợp lệ.
- **Input:** ngày cụ thể, 14:00–15:00, không gửi recurrence.
- **Steps:** gửi yêu cầu đặt một lần → đọc response → truy vấn booking → xem lịch.
- **Expected:** đúng một booking được tạo; không có series ID hoặc recurrence metadata ngoài quy tắc; trạng thái và hiển thị đúng.
- **Evidence:** request/response, booking record, UI, build và test data.
- **Ý nghĩa regression:** đảm bảo thay đổi recurrence không làm luồng đặt đơn lẻ bị chuyển nhầm sang logic tạo chuỗi.

### 7.5. Regression cần kiểm tra cả side effect

Một thay đổi có thể không làm hỏng response chính nhưng vẫn ảnh hưởng:

- Event phát ra.
- Email hoặc thông báo.
- Audit log.
- Báo cáo.
- Cache và search index.
- Quyền truy cập.
- Dữ liệu cũ và migration.

Chọn điểm quan sát theo rủi ro. Ví dụ, API trả 201 không đủ nếu recurrence vô tình tạo bảy event thông báo thay vì sáu.

## 8. Phân loại regression suite theo phạm vi và thời điểm

### 8.1. Smoke test

**Smoke test** là tập kiểm tra nhanh, tương đối rộng ở mức cơ bản để xác định build/môi trường có đủ ổn định cho kiểm thử sâu hơn không.

Ví dụ:

- Ứng dụng khởi động và health check.
- Đăng nhập được.
- Tìm phòng được.
- Tạo booking đơn giản được.
- Đọc booking vừa tạo được.

Smoke test không chứng minh chất lượng toàn diện. Nếu smoke fail, nhóm nên điều tra build hoặc môi trường trước khi chạy suite dài.

### 8.2. Sanity check

**Sanity check** thường là tập kiểm tra hẹp, tập trung vào thay đổi hoặc khu vực vừa sửa để xác minh build có vẻ sẵn sàng cho bước test tiếp theo. Cách dùng thuật ngữ có thể khác nhau giữa tổ chức; hãy định nghĩa trong quy trình nhóm.

Ví dụ sau khi sửa validation recurrence, sanity check có thể kiểm tra nhanh:

- Chuỗi hợp lệ được chấp nhận.
- Chuỗi vượt giới hạn bị từ chối.
- Luồng đặt một lần vẫn mở được.

Sanity không thay thế retest đầy đủ hoặc regression cần thiết.

### 8.3. Targeted regression

Targeted regression chọn tập test liên quan trực tiếp và gián tiếp đến vùng thay đổi. Phù hợp với pull request, hotfix hoặc thay đổi có phạm vi hiểu rõ.

### 8.4. Full regression

Full regression chạy bộ test rộng trên phạm vi sản phẩm hoặc release đã định. Thường phù hợp:

- Trước mốc release quan trọng.
- Sau thay đổi kiến trúc hoặc shared component lớn.
- Sau nâng cấp runtime/framework có ảnh hưởng rộng.
- Khi rủi ro lan truyền cao hoặc impact analysis không đủ tin cậy.

Full regression vẫn có giới hạn: không thể kiểm tra mọi tổ hợp dữ liệu, người dùng, thiết bị và thời điểm.

### 8.5. So sánh phạm vi

| Run type | Phạm vi | Mục tiêu | Thời điểm điển hình |
| --- | --- | --- | --- |
| Smoke | Rất cơ bản, rộng | Xác nhận build có thể tiếp tục test | Sau deploy/build mới |
| Sanity | Hẹp, theo thay đổi | Kiểm tra nhanh khu vực vừa thay đổi | Sau sửa nhỏ hoặc cập nhật |
| Retest | Defect cụ thể | Xác nhận defect đã sửa | Sau bản sửa |
| Targeted regression | Vùng thay đổi và dependency | Phát hiện side effect có khả năng | Sau change/PR |
| Full regression | Bộ hồi quy rộng | Đánh giá hành vi cần giữ trước release | Release candidate/mốc lớn |

Tên gọi không quan trọng bằng mục tiêu và tiêu chí. Một nhóm có thể dùng tên khác nhưng cần tránh trộn smoke, retest và regression thành một trạng thái không rõ nghĩa.

## 9. Chọn test case hồi quy theo rủi ro

### 9.1. Các yếu tố ưu tiên

Có thể đánh giá mỗi test theo:

- **Impact:** hậu quả nếu hành vi bị hỏng.
- **Likelihood:** khả năng thay đổi gây ảnh hưởng.
- **Change proximity:** mức gần với code/API/schema đã đổi.
- **Dependency reach:** số luồng hoặc hệ thống phụ thuộc.
- **Defect history:** khu vực từng có lỗi.
- **Usage/exposure:** mức sử dụng và số người dùng bị ảnh hưởng.
- **Detectability:** khả năng lỗi được phát hiện trước khi tới người dùng.
- **Recovery/workaround:** mức dễ khôi phục hoặc xử lý tạm.

Không cần biến mọi yếu tố thành một điểm số chính xác. Có thể dùng thang định tính, miễn nhóm ghi rõ cách ưu tiên và người quyết định.

### 9.2. Ma trận ví dụ sau thay đổi Booking Service

| Khu vực | Mức liên quan thay đổi | Hậu quả nếu lỗi | Ưu tiên regression |
| --- | --- | --- | --- |
| Tạo booking đơn lẻ | Dùng chung service | Cao: không đặt được phòng | Cao |
| Kiểm tra overlap | Logic dùng chung | Cao: lịch trùng | Cao |
| Hủy booking | State/transaction dùng chung | Cao: không hủy hoặc hủy sai | Cao |
| Calendar sync | Side effect sau commit | Trung bình/Cao | Cao |
| Notification | Event có thể thay đổi | Trung bình | Trung bình/Cao |
| Báo cáo lịch sử | Đọc dữ liệu booking | Trung bình | Theo impact/schema |
| Trang trợ giúp tĩnh | Không phụ thuộc code thay đổi | Thấp | Thấp |

### 9.3. Coverage không phải chỉ là số test được chạy

Báo cáo regression nên cho biết:

- Thành phần hoặc requirement nào đã được liên kết.
- Test nào thực sự chạy trên build mục tiêu.
- Các điều kiện biên/trạng thái nào đã thử.
- Test nào Blocked/Not Run.
- Môi trường nào chưa đại diện.
- Rủi ro nào vẫn chưa có bằng chứng.

100% test case trong một suite Pass không chứng minh 100% chất lượng. Suite có thể thiếu test cho một failure mode quan trọng.

### 9.4. Code coverage hỗ trợ nhưng không thay thế risk coverage

Line/branch coverage có thể chỉ ra phần code chưa được thực thi. Nhưng:

- Code được chạy không có nghĩa assertion đúng.
- Branch được phủ không có nghĩa mọi dữ liệu và trạng thái đã được kiểm tra.
- Test có coverage cao vẫn có thể dùng oracle sai.
- Một đường code hiếm nhưng có tác động bảo mật cao có thể cần test chuyên biệt.

Hãy kết hợp code coverage với requirement/risk coverage và chất lượng assertion.

## 10. Chuẩn bị build, môi trường và dữ liệu cho mỗi lượt chạy

### 10.1. Ghi rõ build và cấu hình

Mỗi run cần ghi:

- Build ID, commit hoặc artifact version.
- API/schema version.
- Feature flag và cấu hình.
- Database migration/version.
- Browser/device/runtime nếu liên quan.
- Phiên bản service phụ thuộc hoặc sandbox.
- Thời điểm và người/pipeline thực thi.

Không so sánh kết quả giữa hai run nếu không biết chúng chạy trên build và cấu hình nào.

### 10.2. Test data phải phù hợp mục đích

Với tính năng mới:

- Dữ liệu hợp lệ và không hợp lệ.
- Biên số lần định kỳ.
- Ngày qua tháng/năm.
- Múi giờ và thời điểm đặc biệt.
- Xung đột một phần hoặc toàn bộ chuỗi.
- Role và trạng thái khác nhau.

Với retest:

- Giữ điều kiện kích hoạt defect.
- Ghi dữ liệu trước/sau.
- Dùng ID riêng hoặc seed có thể tái tạo.

Với regression:

- Bao gồm dữ liệu lịch sử và dữ liệu đại diện.
- Tránh phụ thuộc record bị test khác thay đổi.
- Kiểm tra migration và tương thích dữ liệu cũ nếu thay schema.

### 10.3. Tránh test run ảnh hưởng lẫn nhau

- Dùng namespace hoặc tenant test riêng.
- Tạo ID duy nhất cho booking/series.
- Cleanup có kiểm soát.
- Không chạy song song test ghi cùng dữ liệu nếu không thiết kế cho concurrency.
- Reset state khi test cần trạng thái ban đầu cố định.
- Ghi rõ test nào chia sẻ external sandbox hoặc quota.

Một regression fail có thể do test khác đã thay đổi dữ liệu, không phải do sản phẩm. Cần kiểm tra tính cô lập trước khi mở defect.

## 11. Manual và automation trong các lượt chạy

### 11.1. Khi nào nên tự động hóa?

Regression lặp lại thường phù hợp với tự động hóa nếu:

- Expected rõ và có thể kiểm tra ổn định.
- Dữ liệu và môi trường có thể tạo/reset.
- Test có tần suất chạy cao.
- Kết quả có thể quan sát qua API, database hoặc UI ổn định.
- Chi phí bảo trì script hợp lý so với lợi ích.

Ví dụ: đặt booking đơn lẻ, kiểm tra overlap, xác minh quyền, retry idempotency.

### 11.2. Khi nào manual/exploratory có giá trị?

Kiểm thử thủ công hoặc exploratory hữu ích khi:

- Tính năng mới còn thay đổi nhanh.
- Yêu cầu có phần trải nghiệm hoặc nội dung cần đánh giá.
- Tester cần khám phá chuỗi thao tác chưa được dự đoán.
- Cần kiểm tra thông báo, cách hiểu của người dùng hoặc thiết bị thực.
- Môi trường chưa đủ ổn định để tự động hóa.

Manual không có nghĩa thiếu kỷ luật: vẫn cần mục tiêu, charter, dữ liệu, quan sát và ghi nhận kết quả.

### 11.3. Automation không thay thế phân tích tác động

Chạy toàn bộ pipeline mỗi lần commit có thể hữu ích, nhưng nếu test suite không bao phủ vùng thay đổi hoặc oracle sai, kết quả xanh vẫn có thể tạo cảm giác an toàn giả. Cần duy trì traceability và rà soát test theo thay đổi.

## 12. Tổ chức các lượt chạy trong CI/CD và trước phát hành

### 12.1. Một chiến lược theo tầng

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Static checks + unit tests"]
    B --> C["Smoke / component integration"]
    C --> D["Targeted regression theo change impact"]
    D --> E["Deploy lên integration/staging"]
    E --> F["Feature tests + confirmation retest"]
    F --> G["Broader regression / non-functional tests"]
    G --> H["Tổng hợp risk coverage và blockers"]
    H --> I["Release decision"]
~~~

Đây là sơ đồ khái niệm. Pipeline thực tế có thể chạy một số test song song hoặc đặt các gate khác nhau theo độ rủi ro.

### 12.2. Chọn gate theo thời gian và rủi ro

- **Pull request:** unit, static checks, contract và targeted regression nhanh.
- **Sau deploy integration:** smoke, feature tests, integration và retest.
- **Nightly:** regression rộng hơn, test ổn định dài hơn, compatibility/performance theo kế hoạch.
- **Release candidate:** full regression phù hợp, security/performance/recovery theo rủi ro, đánh giá defect mở và giới hạn.

Không nên dồn toàn bộ test dài vào mỗi commit nếu thời gian và môi trường không phù hợp. Nhưng test quan trọng cũng không được bỏ khỏi release gate chỉ vì tốn thời gian mà không có quyết định rủi ro.

### 12.3. Tiêu chí bắt đầu và kết thúc run

**Entry criteria** có thể gồm:

- Build đã deploy và xác định version.
- Môi trường/endpoint sẵn sàng.
- Test data và account hợp lệ.
- Test basis và oracle đã duyệt.
- Phụ thuộc không có blocker nghiêm trọng.

**Exit criteria** có thể gồm:

- Các test bắt buộc đã có kết quả.
- Defect ưu tiên cao đã xử lý hoặc có quyết định.
- Blocked/Not Run được giải thích.
- Rủi ro còn lại có owner.
- Evidence và summary được lưu.

Entry/exit criteria cần được điều chỉnh theo run purpose. Một smoke run có tiêu chí khác full regression.

## 13. Quản lý kết quả và flaky tests

### 13.1. Trạng thái kết quả

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Pass** | Actual đáp ứng expected theo oracle và điều kiện đã ghi |
| **Fail** | Actual lệch expected; cần triage |
| **Blocked** | Không thể chạy hoặc kết luận do môi trường/phụ thuộc/thiếu oracle |
| **Not Run** | Chưa thực thi trong run |
| **Skipped** | Bị bỏ qua theo quy tắc hoặc điều kiện; cần ghi lý do |
| **Inconclusive** | Có chạy nhưng bằng chứng chưa đủ để kết luận |
| **Flaky** | Kết quả thay đổi không ổn định trong điều kiện được cho là tương đương; cần điều tra |

Định nghĩa cụ thể có thể khác giữa công cụ. Không chuyển Blocked hoặc Not Run thành Pass để làm đẹp tỷ lệ.

### 13.2. Flaky test là gì?

Một flaky test cho kết quả không ổn định khi chạy lặp lại trong điều kiện được cho là tương đương. Nguyên nhân có thể là:

- Timing/race condition thật của sản phẩm.
- Test phụ thuộc thời gian chờ cố định.
- Dữ liệu dùng chung hoặc cleanup thiếu.
- Môi trường hoặc dịch vụ ngoài không ổn định.
- Selector UI mong manh.
- Test order dependency.
- Assertion phụ thuộc thứ tự không được đảm bảo.

Không nên mặc định mọi flaky test đều là lỗi test. Có trường hợp sự không ổn định chính là failure của hệ thống, đặc biệt khi liên quan concurrency hoặc eventual consistency.

### 13.3. Xử lý flaky test

1. Giữ lại log, timestamp và lần chạy Fail.
2. Chạy lại có kiểm soát và ghi số lần.
3. So sánh build, dữ liệu, environment và thứ tự test.
4. Kiểm tra timing, dependency và state cleanup.
5. Phân biệt lỗi sản phẩm, test harness và môi trường.
6. Nếu quarantine test, ghi owner, lý do, phạm vi bị mất coverage và hạn xử lý.
7. Không xóa test chỉ vì nó thường xuyên Fail.

Retry tự động có thể giúp thu thập thêm dữ liệu, nhưng không được che failure đầu tiên hoặc biến một test flaky thành Pass mà không ghi dấu.

## 14. Phân tích và báo cáo kết quả theo đúng mục đích

### 14.1. Báo cáo tính năng mới

Nêu:

- Yêu cầu mới nào đã kiểm tra.
- Các luồng chính, biên, lỗi và quyền đã chạy.
- Test Pass/Fail/Blocked/Not Run.
- Defect và tác động.
- Các điều kiện hoặc acceptance criteria chưa được xác minh.

### 14.2. Báo cáo retest

Nêu:

- Defect ID và failure ban đầu.
- Build có bản sửa.
- Điều kiện retest có giữ tương đương không.
- Kết quả mới và evidence.
- Defect còn tái hiện hay đã xác minh.
- Giới hạn nếu không tái tạo được điều kiện gốc.

### 14.3. Báo cáo regression

Nêu:

- Thay đổi nào là trigger.
- Phân tích tác động đã dùng.
- Suite/test case nào được chọn và vì sao.
- Hành vi cũ quan trọng nào đã được xác minh.
- Các vùng bị loại khỏi run và lý do.
- Defect mới hoặc side effect.
- Rủi ro còn lại.

### 14.4. Ví dụ test summary

> Trên build RC-7, nhóm đã kiểm tra tính năng đặt phòng định kỳ theo các acceptance criteria về chuỗi sáu lần, quyền tạo và dữ liệu lịch. Các ca tạo chuỗi hợp lệ và validation giới hạn đạt; một ca xung đột một phần đang Blocked vì chính sách xử lý occurrence chưa được product owner chốt. Defect hủy booking tại đúng mốc 120 phút đã được retest và Pass trên build RC-7. Regression cho đặt phòng đơn lẻ, kiểm tra overlap, hủy booking và notification đã chạy; một lỗi hiển thị bộ lọc được mở. Chưa chạy load test ở tải mục tiêu. Bằng chứng hiện có hỗ trợ luồng cơ bản trong phạm vi đã chạy, nhưng chưa đủ để kết luận chính sách xung đột và hiệu năng đã được xác minh đầy đủ.

Đoạn summary phân biệt rõ tính năng mới, retest và regression, đồng thời nêu giới hạn thay vì gộp tất cả thành một tỷ lệ Pass.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ test tính năng mới | Side effect làm hỏng chức năng cũ không được phát hiện | Phân tích tác động và chạy regression |
| Gọi retest là regression | Không biết đã kiểm tra defect cụ thể hay hành vi lân cận | Tách mục tiêu và kết quả từng loại |
| Chạy lại toàn bộ suite mà không phân tích | Tốn thời gian, khó triage, vẫn có thể bỏ sót rủi ro | Chọn targeted regression theo change impact; mở rộng khi cần |
| Chỉ test happy path của tính năng mới | Bỏ sót biên, quyền, lỗi và trạng thái | Phân tích condition và risk |
| Dùng test cũ với oracle lỗi thời | Kết luận sai theo yêu cầu đã thay đổi | Xác minh baseline/version trước run |
| Đánh dấu Blocked thành Pass | Che giấu khoảng trống bằng chứng | Giữ trạng thái thật và nêu owner |
| Bỏ qua flaky test | Failure thật có thể bị che khuất | Điều tra nguyên nhân, không chỉ retry |
| Chỉ dựa vào code coverage | Không biết test có assertion và oracle đúng không | Kết hợp requirement/risk coverage |
| So sánh run khác build mà không ghi version | Không truy nguyên được thay đổi | Gắn build, config và dataset vào mỗi run |
| Dùng một tỷ lệ Pass để quyết định phát hành | Rủi ro nghiêm trọng có thể bị che bởi nhiều ca nhỏ | Đánh giá defect, blocker và residual risk riêng |

## 16. Bài thực hành: tổ chức run cho một thay đổi

### 16.1. Tình huống

Nhóm chuẩn bị release tính năng đặt phòng định kỳ và sửa defect hủy booking tại mốc 120 phút. Thông tin giả định:

- Tính năng mới tạo chuỗi tối đa sáu booking.
- Một booking trong chuỗi bị xung đột; cách xử lý phần còn lại cần product owner xác nhận.
- Defect cũ: owner hủy đúng mốc 120 phút bị từ chối.
- Booking Service và Notification Worker dùng chung với luồng đặt đơn lẻ.
- Build RC-7 đã deploy lên staging.
- Test data gồm phòng trống, phòng bị chiếm, tài khoản Employee và Admin.

**Nhiệm vụ:**

1. Phân loại test nào thuộc feature testing, retest và regression.
2. Viết ít nhất ba test case cho tính năng mới.
3. Viết một test case retest cho defect hủy booking.
4. Chọn ít nhất năm test case regression và giải thích impact.
5. Xác định smoke test cần chạy trước suite.
6. Chỉ ra dữ liệu/môi trường nào cần reset hoặc cô lập.
7. Nêu test nào đang Pending clarification và vì sao.
8. Viết test summary có Pass/Fail/Blocked/Not Run.
9. Đề xuất điều kiện để release owner xem xét phát hành.

### 16.2. Gợi ý phân loại

| Test case | Mục đích | Lý do |
| --- | --- | --- |
| Tạo chuỗi sáu booking hợp lệ | Feature testing | Xác minh hành vi mới |
| Từ chối chuỗi vượt giới hạn | Feature testing | Xác minh validation mới |
| Một occurrence xung đột | Feature testing / pending clarification | Cần expected đã chốt |
| Hủy đúng mốc 120 phút | Confirmation/retest | Xác minh defect đã sửa |
| Đặt phòng một lần | Regression | Hành vi cũ cần giữ |
| Từ chối overlap | Regression | Logic dùng chung |
| Hủy booking ở mốc khác | Regression | Tránh side effect từ sửa boundary |
| Gửi notification | Regression | Worker dùng chung |
| Quyền owner/admin | Regression | Role và policy có thể bị ảnh hưởng |
| Retry tạo chuỗi | Feature + integration regression | Kiểm tra idempotency và side effect |

Một test có thể hỗ trợ nhiều mục tiêu, nhưng run report cần ghi rõ claim chính và căn cứ của nó.

### 16.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Phân biệt feature test, retest và regression.
- Có test cho luồng hợp lệ, validation, biên và lỗi.
- Regression dựa trên impact analysis, không chọn ngẫu nhiên.
- Test Blocked/Pending clarification không bị tính Pass.
- Build, dữ liệu, môi trường và oracle được ghi rõ.
- Kết luận nêu cả bằng chứng và giới hạn.

## 17. Mẫu hồ sơ cho các lượt chạy

### 17.1. Test run charter

~~~text
Run ID:
Run purpose (feature / confirmation / regression / smoke / sanity):
Product / build / commit:
Requirement / defect / change IDs:
Environment / configuration:
Test suites / test case versions:
Entry criteria:
Test data / account / initial state:
Execution owner / pipeline:
Exit criteria:
Risks / dependencies:
Evidence location:
Limitations:
~~~

### 17.2. Change impact record

~~~text
Change ID:
Changed component / API / schema / config:
Related requirements:
Direct dependencies:
Shared workflows:
Historical defects:
Risk assessment:
Selected regression tests:
Excluded tests and reasons:
Environment/data needs:
Owner / review date:
~~~

### 17.3. Test result record

~~~text
Test run ID:
Test ID / version:
Run purpose:
Build / environment:
Preconditions / test data:
Expected:
Actual:
Status (Pass / Fail / Blocked / Not Run / Inconclusive / Flaky):
Evidence:
Defect / follow-up:
Limitations:
~~~

### 17.4. Run summary

~~~text
Run ID / purpose:
Build / environment:
Feature tests: Pass / Fail / Blocked / Not Run
Confirmation tests: Pass / Fail / Blocked / Not Run
Regression tests: Pass / Fail / Blocked / Not Run
Defects / severity / priority:
Risk coverage:
Important untested areas:
Flaky / quarantined tests:
Conclusion within tested scope:
Decision / owner / next action:
~~~

## 18. Tổng kết: xác minh cái mới và bảo vệ cái đang hoạt động

Khi phần mềm thay đổi, nhóm cần kiểm chứng **hành vi mới có đúng** và **hành vi hiện có có được giữ nguyên**. Confirmation testing/retesting xác minh một defect cụ thể đã được sửa; regression testing tìm side effect trên các khu vực có thể bị ảnh hưởng. Ba mục tiêu có liên quan nhưng không thể thay thế nhau.

Hãy tổ chức mỗi lượt chạy bằng các câu hỏi:

1. **Mục đích là gì?** Tính năng mới, xác nhận bản sửa, hồi quy, smoke hay sanity?
2. **Căn cứ nào quyết định expected?** Requirement, acceptance criteria, defect report hay baseline?
3. **Thay đổi ảnh hưởng đâu?** Code, API, schema, cấu hình, dependency và luồng dùng chung?
4. **Test nào được chọn theo rủi ro?** Trực tiếp, lân cận, lịch sử defect và hành vi quan trọng?
5. **Run được thực hiện trên điều kiện nào?** Build, môi trường, dữ liệu, account và thời điểm?
6. **Bằng chứng nói được điều gì?** Pass, Fail, Blocked, Not Run, flaky và residual risk?

Một lượt chạy tốt không chỉ có nhiều test Pass. Nó phải trả lời đúng mục tiêu, dùng oracle có thẩm quyền, chọn phạm vi có căn cứ và cho người ra quyết định thấy rõ **điều đã được xác minh cùng những gì vẫn chưa biết**.
