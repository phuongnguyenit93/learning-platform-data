# Phỏng đoán lỗi từ kinh nghiệm và lịch sử sản phẩm

Một nhóm kiểm thử chuẩn bị phát hành phiên bản mới của nền tảng đặt vé. Yêu cầu mô tả khá rõ luồng tìm chuyến, giữ ghế và thanh toán; các test case theo tài liệu đều pass. Tuy nhiên, một tester có kinh nghiệm nhớ rằng những phiên bản trước từng gặp lỗi khi hai khách chọn cùng một ghế, khi callback thanh toán được gửi lặp và khi ngày đi được chuyển qua múi giờ khác. Tester chủ động thiết kế thêm các phép thử cho những tình huống này. Một lỗi giữ ghế hết hạn nhưng vẫn được thanh toán được phát hiện trước khi phát hành.

Đó là ví dụ của **phỏng đoán lỗi (error guessing)**: dùng kinh nghiệm, hiểu biết về sản phẩm, kiến thức miền nghiệp vụ và lịch sử defect/incident để dự đoán nơi có thể phát sinh lỗi, sau đó thiết kế phép thử nhằm phát hiện chúng. Kỹ thuật này đặc biệt hữu ích khi tài liệu chưa mô tả hết các tình huống, khi sản phẩm có lịch sử lỗi hoặc khi nhóm cần ưu tiên các tình huống dễ bị bỏ sót.

Phỏng đoán lỗi không phải đoán mò hoặc thử ngẫu nhiên. Một phỏng đoán tốt có căn cứ, nêu rõ điều kiện có thể kích hoạt lỗi, hậu quả nếu xảy ra và cách quan sát kết quả. Sau khi kiểm tra, giả thuyết được xác nhận, bác bỏ hoặc chuyển thành câu hỏi cần làm rõ. Khi một defect được xác nhận, nhóm nên lưu bài học và bổ sung kiểm thử hồi quy phù hợp.

Bài học thuộc chương **Tư duy thiết kế ca** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung giải thích cách sử dụng kinh nghiệm và lịch sử sản phẩm để thiết kế test, phân biệt error guessing với các kỹ thuật khác, xây dựng giả thuyết có thể kiểm chứng, ưu tiên theo rủi ro và tránh các thiên kiến khiến nhóm bỏ sót lỗi.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích error guessing và vai trò của nó trong thiết kế kiểm thử.
2. Phân biệt phỏng đoán lỗi có căn cứ với thử ngẫu nhiên hoặc kiểm thử theo tài liệu đơn thuần.
3. Khai thác defect report, incident, log vận hành, phản hồi người dùng và thay đổi gần đây để tìm vùng rủi ro.
4. Nhận diện các mẫu lỗi thường gặp ở dữ liệu, biên, trạng thái, đồng thời, tích hợp, bảo mật và cấu hình.
5. Chuyển một phỏng đoán thành test condition, test scenario và test case có expected result rõ.
6. Ưu tiên các phép thử theo tác động, khả năng xảy ra, mức phơi nhiễm và khả năng phát hiện.
7. Kết hợp error guessing với phân tích yêu cầu, kỹ thuật thiết kế test, exploratory testing và regression testing.
8. Ghi nhận kết quả, cập nhật tri thức sản phẩm và sử dụng lịch sử lỗi để cải thiện những vòng kiểm thử tiếp theo.

## 2. Error guessing là gì?

**Error guessing (phỏng đoán lỗi)** là kỹ thuật thiết kế kiểm thử dựa trên kinh nghiệm, trực giác chuyên môn, hiểu biết về sản phẩm, kiến thức về cách con người thường mắc lỗi và lịch sử vấn đề đã từng xảy ra. Người kiểm thử dự đoán những nơi có khả năng tồn tại defect hoặc những điều kiện dễ làm lộ failure, rồi tạo phép thử phù hợp.

Một phỏng đoán thường bắt đầu bằng câu hỏi:

- Ở đâu nhà phát triển hoặc người viết yêu cầu có thể hiểu nhầm?
- Dữ liệu nào dễ bị bỏ sót?
- Điều gì xảy ra khi người dùng thao tác nhanh, lặp lại hoặc đổi ý?
- Thành phần nào từng gây lỗi trong các phiên bản trước?
- Khi dịch vụ phụ thuộc chậm, mất kết nối hoặc trả dữ liệu bất thường, hệ thống phản ứng ra sao?
- Có quy tắc nào đúng ở trường hợp thông thường nhưng sai tại biên?
- Có trạng thái nào hiếm khi xuất hiện nhưng nếu xảy ra sẽ gây hậu quả lớn?

Ví dụ, nếu sản phẩm từng có lỗi cộng nhầm phí giao hàng vào cơ sở tính giảm giá, người kiểm thử có thể dự đoán các công thức giá mới cũng có nguy cơ tương tự. Họ chọn phí giao dương, mã giảm hợp lệ và một mức tiền dưới trần để phân biệt công thức đúng với công thức sai.

### 2.1. Nguồn gốc của một phỏng đoán

Phỏng đoán có thể đến từ:

- Kinh nghiệm cá nhân khi kiểm thử sản phẩm tương tự.
- Kiến thức miền nghiệp vụ và các quy tắc dễ gây nhầm lẫn.
- Defect report, bug backlog và lịch sử sửa lỗi.
- Incident, postmortem, log, metric và cảnh báo vận hành.
- Phản hồi khách hàng, ticket hỗ trợ và đánh giá người dùng.
- Thay đổi gần đây trong code, kiến trúc, dữ liệu hoặc dependency.
- Những phần có độ phức tạp cao, nhiều trạng thái hoặc nhiều nhánh.
- Các điểm giao tiếp giữa con người, thiết bị, dịch vụ và hệ thống ngoài.

Kinh nghiệm cá nhân là một nguồn hữu ích nhưng không phải nguồn duy nhất. Kết hợp nhiều nguồn giúp tránh việc một tester chỉ kiểm tra những lỗi họ từng gặp và bỏ qua rủi ro mới.

### 2.2. Đầu ra của error guessing

Kết quả không chỉ là danh sách ý tưởng. Một phỏng đoán nên được chuyển thành:

1. **Giả thuyết lỗi:** điều gì có thể sai?
2. **Căn cứ:** vì sao nghi ngờ điều đó?
3. **Điều kiện kích hoạt:** dữ liệu, trạng thái hoặc chuỗi hành động nào làm lỗi xuất hiện?
4. **Expected result:** hệ thống phải hành xử thế nào theo test basis?
5. **Cách quan sát:** cần kiểm tra response, dữ liệu, trạng thái, log hay metric nào?
6. **Mức ưu tiên:** hậu quả và khả năng xảy ra ra sao?
7. **Kết quả:** xác nhận, bác bỏ trong điều kiện thử hoặc cần điều tra thêm.

Nếu phỏng đoán chưa có expected đáng tin, hãy ghi thành câu hỏi hoặc risk cần làm rõ thay vì tự đặt quy tắc.

## 3. Error guessing khác gì với thử ngẫu nhiên?

Thử ngẫu nhiên có thể tạo ra tình huống bất ngờ, nhưng thường thiếu mục tiêu, căn cứ và khả năng lặp lại. Error guessing có định hướng: tester dự đoán một cơ chế lỗi cụ thể và thiết kế dữ liệu/điều kiện để kiểm tra.

| Cách tiếp cận | Đặc điểm | Ví dụ |
|---|---|---|
| Error guessing | Dựa trên kinh nghiệm và lịch sử để dự đoán lỗi | Callback thanh toán lặp có thể phát hành hai vé |
| Random/ad hoc testing | Thao tác không theo giả thuyết hoặc mục tiêu rõ | Nhập nhiều giá trị bất kỳ vào biểu mẫu |
| Exploratory testing | Vừa học sản phẩm, vừa thiết kế và thực thi phép thử dựa trên quan sát | Khám phá luồng checkout và điều chỉnh hướng kiểm tra khi thấy bất thường |
| Specification-based testing | Thiết kế test từ yêu cầu, quy tắc và contract | Kiểm tra trường số lượng theo miền giá trị được đặc tả |
| Risk-based testing | Ưu tiên theo mức rủi ro | Dành nhiều kiểm thử hơn cho thanh toán và phân quyền |

Các cách tiếp cận này có thể kết hợp. Một phiên exploratory testing có thể dùng error guessing để chọn hướng khám phá; risk-based testing giúp quyết định phỏng đoán nào cần kiểm tra trước; specification-based testing cung cấp expected result và ranh giới hợp lệ.

### 3.1. Một phỏng đoán tốt cần có căn cứ

Ví dụ phỏng đoán yếu:

> Có thể trang thanh toán lỗi nếu bấm lung tung.

Phỏng đoán tốt hơn:

> Trong phiên bản trước, thao tác gửi thanh toán hai lần khi mạng chậm từng tạo hai request. Sau khi thay đổi nút xác nhận và cơ chế retry, có nguy cơ cùng một booking tạo hai giao dịch. Hãy gửi hai request gần như đồng thời với cùng idempotency key và xác minh chỉ có một giao dịch logic.

Phỏng đoán thứ hai nêu lịch sử, thay đổi liên quan, điều kiện kích hoạt và expected có thể kiểm tra.

### 3.2. Phỏng đoán không thay thế test basis

Tester có thể nghi ngờ một hành vi là lỗi, nhưng cần căn cứ để xác định đúng/sai. Nếu chưa rõ chính sách, cần hỏi product owner, BA, architect hoặc người có thẩm quyền.

Ví dụ, khách có được hoàn vé sau giờ khởi hành không? Kinh nghiệm từ ứng dụng khác không đủ để kết luận. Hãy tìm quy tắc của sản phẩm hiện tại, sau đó dùng kinh nghiệm để dự đoán những nhánh dễ bị bỏ sót.

## 4. Khai thác lịch sử defect và incident

Lịch sử sản phẩm là nguồn tri thức quan trọng vì nó cho biết hệ thống đã thất bại trong điều kiện nào, ở thành phần nào và do cơ chế gì. Không nên chỉ đọc tiêu đề bug; cần tìm điều kiện tái hiện, nguyên nhân, tác động và biện pháp đã thực hiện.

### 4.1. Đọc defect report để tìm mẫu lỗi

Khi xem một defect cũ, hãy tìm:

- **Triệu chứng:** người dùng hoặc hệ thống quan sát thấy gì?
- **Điều kiện:** dữ liệu, trạng thái, thời điểm và chuỗi hành động nào?
- **Phạm vi:** module, API, thiết bị, role hoặc dependency nào liên quan?
- **Nguyên nhân:** logic, dữ liệu, race condition, cấu hình hay hiểu sai yêu cầu?
- **Tác động:** dữ liệu, tiền, quyền, khả dụng hoặc trải nghiệm bị ảnh hưởng ra sao?
- **Cách sửa:** thay đổi nào đã được thực hiện?
- **Test sau sửa:** ca nào được thêm để ngăn tái diễn?
- **Khả năng lặp lại:** cơ chế tương tự có tồn tại ở module khác không?

Một defect có thể là dấu hiệu của một mẫu lỗi rộng hơn. Nếu lỗi xuất phát từ việc xử lý null không nhất quán, hãy xem các endpoint hoặc thành phần khác dùng cùng pattern.

### 4.2. Đọc incident và postmortem

Incident thường cung cấp góc nhìn mà test trong môi trường phát triển không thể hiện hết:

- Tải và phân bố người dùng thật.
- Thời gian hoặc thứ tự sự kiện.
- Phụ thuộc ngoài và sự cố mạng.
- Hành vi retry, timeout và queue.
- Cấu hình production.
- Khả năng phát hiện và phục hồi.
- Tác động thực tế đến khách hàng.

Postmortem tốt tập trung vào hệ thống và điều kiện, không chỉ quy lỗi cho một cá nhân. Tester có thể dùng kết luận để bổ sung test, monitoring check, runbook validation hoặc yêu cầu phi chức năng.

### 4.3. Phân tích defect theo thành phần và cơ chế

Có thể nhóm defect theo:

| Nhóm | Câu hỏi khai thác |
|---|---|
| Thành phần/module | Module nào thường có defect? |
| Loại lỗi | Sai logic, dữ liệu, quyền, giao tiếp hay cấu hình? |
| Điều kiện kích hoạt | Biên, trạng thái, tải, thời gian hay thao tác nào? |
| Giai đoạn phát hiện | Requirement, code review, integration, system hay production? |
| Mức tác động | Có ảnh hưởng tiền, dữ liệu, bảo mật hoặc dịch vụ không? |
| Tần suất tái diễn | Lỗi cùng cơ chế có xuất hiện nhiều lần không? |
| Nguyên nhân gốc | Quy trình, kiến trúc, thiết kế, code, test data hay vận hành? |

Phân nhóm giúp nhận ra khu vực cần thêm test. Tuy nhiên, số lượng defect cao có thể do module được kiểm thử kỹ hơn, không nhất thiết module đó có chất lượng kém hơn. Cần diễn giải cùng với mức sử dụng, độ phức tạp và phạm vi test.

### 4.4. Từ một incident thành giả thuyết mới

Ví dụ incident: hệ thống gửi thông báo xác nhận hai lần khi notification provider phản hồi chậm.

Các câu hỏi tiếp theo:

- Nếu provider nhận message nhưng response bị mất thì sao?
- Nếu worker xử lý lại cùng message sau restart thì sao?
- Nếu hai worker lấy cùng một message thì sao?
- Nếu người dùng nhấn gửi lại từ UI thì sao?
- Nếu callback đến sau khi booking đã bị hủy thì sao?

Mỗi câu hỏi có thể tạo test condition riêng. Nhóm cần chọn các tình huống theo contract và rủi ro, không nhất thiết biến mọi biến thể thành E2E test.

## 5. Những mẫu lỗi thường gặp để gợi ý kiểm thử

Các mẫu dưới đây là heuristics, không phải danh sách đầy đủ và không có nghĩa mọi hệ thống đều mắc tất cả lỗi. Hãy dùng chúng để đặt câu hỏi, sau đó xác nhận theo kiến trúc, yêu cầu và rủi ro của sản phẩm.

### 5.1. Dữ liệu rỗng, null và thiếu trường

Lỗi thường xuất hiện khi code giả định mọi trường luôn có giá trị.

Phỏng đoán:

- Trường tùy chọn không được gửi.
- Giá trị là null thay vì chuỗi rỗng.
- Danh sách không có phần tử.
- API trả object thiếu trường.
- Bản ghi liên quan đã bị xóa.

Ví dụ: hồ sơ khách chưa có số điện thoại; trang thanh toán vẫn cố gọi hàm định dạng số điện thoại và bị lỗi.

Test idea: tạo tài khoản thiếu trường tùy chọn, mở trang và thực hiện tác vụ liên quan; expected là hệ thống xử lý theo quy tắc, không crash và không hiển thị dữ liệu giả.

### 5.2. Giá trị biên và giới hạn

Lỗi có thể nằm ở toán tử <, <=, >, >=, độ dài, giới hạn số lượng hoặc thời gian.

Phỏng đoán:

- Giá trị ngay dưới, đúng tại và ngay trên giới hạn.
- Giá trị 0, âm hoặc rất lớn.
- Độ dài chuỗi ở mức tối đa và vượt tối đa một ký tự.
- Ngày đầu/cuối kỳ, cuối tháng, năm nhuận.
- Thời điểm đúng hạn hoặc vừa hết hạn.

Ví dụ: ghế được giữ trong 7 phút; hệ thống có thể so sánh sai tại đúng mốc hết hạn.

Test idea: kiểm tra trước, đúng và sau biên với clock được kiểm soát; expected lấy từ quy tắc thời hạn đã duyệt.

### 5.3. Giá trị đặc biệt và định dạng

Các ký tự hoặc giá trị có thể gây lỗi khi xử lý:

- Unicode, dấu tiếng Việt, emoji và ký tự kết hợp.
- Dấu nháy, dấu gạch chéo, ký tự điều khiển.
- Khoảng trắng đầu/cuối hoặc nhiều khoảng trắng.
- Chuỗi rất dài.
- Định dạng ngày, số thập phân và dấu phân cách địa phương.
- Tên tệp có khoảng trắng hoặc ký tự đặc biệt.

Không mặc định mọi ký tự lạ đều phải bị từ chối. Expected phụ thuộc contract: có thể chấp nhận và xử lý đúng, chuẩn hóa hoặc từ chối với thông báo rõ.

### 5.4. Trạng thái không hợp lệ hoặc chuyển trạng thái sai

Lỗi có thể xuất hiện khi thao tác ở trạng thái không được phép hoặc chuyển trạng thái sai thứ tự.

Phỏng đoán:

- Thanh toán một booking đã hủy.
- Hủy một giao dịch đã hoàn tiền.
- Mở khóa tài khoản đã bị xóa.
- Gửi callback thành công sau khi giao dịch đã thất bại cuối cùng.
- Thực hiện cùng một thao tác hai lần.

Test idea: thiết lập từng trạng thái, gửi hành động được phép/không được phép và kiểm tra trạng thái cuối, side effect và audit.

### 5.5. Thao tác lặp, retry và idempotency

Người dùng có thể nhấn nút nhiều lần; client có thể retry sau timeout; message broker có thể giao message lại.

Phỏng đoán:

- Double-click nút thanh toán.
- Gửi cùng request hai lần.
- Callback/event bị gửi lặp.
- Client mất response nhưng server đã xử lý.
- Worker khởi động lại giữa quá trình xử lý.

Test idea: gửi lại cùng idempotency key hoặc event ID; expected là một giao dịch logic, một lần phát hành tài nguyên và trạng thái nhất quán theo contract.

### 5.6. Đồng thời và race condition

Lỗi cạnh tranh xảy ra khi nhiều tác vụ đọc/ghi cùng tài nguyên trong khoảng thời gian gần nhau.

Phỏng đoán:

- Hai khách cùng giữ ghế cuối.
- Hai nhân viên cùng sửa một đơn.
- Hai request cùng dùng một mã khuyến mãi có giới hạn lượt.
- Một request hủy trong khi request khác thanh toán.
- Hai worker xử lý cùng một job.

Test idea: dùng barrier hoặc cơ chế đồng bộ để gửi request gần như đồng thời, sau đó kiểm tra bất biến dữ liệu cuối. Chỉ kiểm tra response riêng lẻ có thể bỏ sót việc hai giao dịch cùng thành công.

### 5.7. Thời gian, múi giờ và lịch

Lỗi thời gian thường khó tái hiện vì phụ thuộc đồng hồ, locale, DST hoặc thời điểm chuyển ngày.

Phỏng đoán:

- Người dùng ở múi giờ khác.
- Giao dịch đúng nửa đêm.
- Ngày cuối tháng hoặc năm nhuận.
- Thời hạn vừa hết.
- Thời gian hệ thống và database lệch nhau.
- Job chạy lại sau khi bị trễ.

Test idea: kiểm tra cùng một thời điểm ở UTC và múi giờ hiển thị; xác minh cách lưu, so sánh và trình bày thời gian theo quy tắc.

### 5.8. Làm tròn và tính toán số tiền

Lỗi thường xuất hiện ở precision, thứ tự phép tính, đơn vị và cách làm tròn.

Phỏng đoán:

- Tính phần trăm trước hay sau thuế/phí.
- Làm tròn từng dòng hay tổng cuối.
- Tiền tệ có số chữ số thập phân khác nhau.
- Giá trị sát mức trần/giới hạn.
- Chuyển đổi đồng tiền hoặc đơn vị.

Test idea: dùng số liệu có phần lẻ và phí dương để phân biệt các công thức; expected được tính độc lập theo quy tắc đã duyệt.

### 5.9. Phân quyền và ranh giới dữ liệu

Lỗi có thể xuất hiện khi hệ thống chỉ kiểm tra quyền ở UI, dùng ID do client gửi hoặc nhầm chủ sở hữu tài nguyên.

Phỏng đoán:

- Khách A thay ID để đọc tài nguyên của B.
- User role thấp gọi API quản trị.
- Token cũ vẫn dùng được sau thu hồi.
- Một tài khoản bị chuyển nhóm nhưng quyền cũ còn lưu cache.
- Export/report chứa dữ liệu vượt phạm vi.

Test idea: dùng hai danh tính độc lập và tài nguyên riêng, gọi API trực tiếp, xác minh cả response lẫn side effect.

### 5.10. Tích hợp và lỗi mạng

Hệ thống thường giả định dependency trả lời nhanh và đúng. Thực tế có thể có timeout, lỗi tạm thời, response sai schema hoặc mất kết nối.

Phỏng đoán:

- Service trả 5xx hoặc timeout.
- Response thiếu trường bắt buộc.
- Callback đến trễ hoặc sai thứ tự.
- DNS/network gián đoạn.
- Token tích hợp hết hạn.
- Phiên bản API đối tác thay đổi.

Test idea: mô phỏng lỗi dependency trong môi trường kiểm thử; expected là hệ thống phản hồi có kiểm soát, không tạo trạng thái nửa vời và phục hồi theo chính sách.

### 5.11. Cache và dữ liệu cũ

Cache có thể giữ thông tin cũ hoặc không được vô hiệu hóa khi dữ liệu thay đổi.

Phỏng đoán:

- Giá hoặc tồn kho đã đổi nhưng UI vẫn hiển thị cache.
- Quyền vừa bị thu hồi nhưng cache vẫn cho phép truy cập.
- Một người dùng nhìn thấy dữ liệu của phiên trước.
- Cache key thiếu tenant/user/locale.

Test idea: thay đổi dữ liệu nguồn, truy cập lại theo chính sách cache và xác minh dữ liệu mới; kiểm tra phân tách cache giữa người dùng.

### 5.12. Cấu hình, feature flag và migration

Lỗi có thể không nằm trong code nghiệp vụ mà trong cấu hình môi trường hoặc quá trình nâng cấp dữ liệu.

Phỏng đoán:

- Flag bật ở staging nhưng tắt ở production.
- Secret hoặc endpoint sai.
- Giá trị default khác nhau giữa môi trường.
- Migration không xử lý dữ liệu cũ/null.
- Rollback không tương thích schema mới.
- Cấu hình quyền mặc định quá rộng.

Test idea: kiểm tra cấu hình được triển khai, migration trên bản sao dữ liệu đại diện và đường rollback theo kế hoạch.

### 5.13. Tài nguyên và tải

Lỗi có thể xuất hiện khi hệ thống cạn tài nguyên hoặc tải tăng bất thường.

Phỏng đoán:

- Connection pool bị cạn.
- Queue tăng không được xử lý.
- Bộ nhớ tăng dần theo thời gian.
- File handle hoặc thread không được giải phóng.
- Request dài làm worker bị chiếm.

Test idea: chạy workload và thời lượng phù hợp, quan sát latency, throughput, error rate, queue depth và tài nguyên; không chỉ kiểm tra hệ thống có trả response hay không.

## 6. Xây dựng giả thuyết lỗi từ lịch sử sản phẩm

Một defect cũ có thể tạo ra nhiều giả thuyết mới. Quy trình sau giúp tránh sao chép máy móc test cũ mà không hiểu cơ chế.

### 6.1. Quy trình từ defect đến test idea

1. **Đọc defect:** hiểu triệu chứng và điều kiện tái hiện.
2. **Xác định cơ chế:** lỗi do biên, trạng thái, quyền, đồng thời, dữ liệu hay dependency?
3. **Tìm vùng tương tự:** module khác có dùng cùng pattern hoặc thành phần không?
4. **Đặt giả thuyết:** cơ chế tương tự có thể gây lỗi ở đâu?
5. **Xác định điều kiện kích hoạt:** dữ liệu, thời gian, thứ tự, role hoặc môi trường.
6. **Xác định oracle:** quy tắc nào cho biết hành vi đúng?
7. **Thiết kế test:** chọn cấp độ, dữ liệu và điểm quan sát.
8. **Ưu tiên:** đánh giá hậu quả, khả năng và mức phơi nhiễm.
9. **Ghi nhận kết quả:** xác nhận, bác bỏ trong điều kiện thử hoặc cần điều tra.
10. **Cập nhật tri thức:** liên kết test với defect/risk và thêm regression khi phù hợp.

### 6.2. Ví dụ: lỗi làm tròn trong hóa đơn

Defect cũ: tổng tiền của giỏ hàng bị lệch một đồng khi có nhiều dòng hàng với phần thập phân.

Giả thuyết mở rộng:

- Phí giao hàng có phần thập phân có thể bị làm tròn sai.
- Thuế được tính trên tổng đã làm tròn hay từng dòng có thể không nhất quán.
- Hoàn tiền một phần có thể dùng công thức làm tròn khác.
- Báo cáo đối soát có thể cộng các dòng đã làm tròn theo cách khác hóa đơn.

Test condition:

- Nhiều dòng hàng có phần lẻ.
- Phí giao dương có phần lẻ.
- Hoàn tiền một phần.
- So sánh hóa đơn, payment amount và report.

Expected cần dựa trên quy tắc tiền tệ đã duyệt, không suy ra từ kết quả của phiên bản cũ.

### 6.3. Ví dụ: incident do callback đến trễ

Incident: callback thanh toán thành công đến sau khi booking đã hết hạn và được giải phóng ghế. Hệ thống vẫn đánh dấu booking PAID nhưng ghế đã được bán cho người khác.

Các phỏng đoán:

- Callback thành công đến sau trạng thái CANCELLED.
- Callback thất bại đến sau callback thành công.
- Callback của booking cũ đến sau khi khách tạo booking mới.
- Callback bị lặp khi retry.
- Hai callback đến đồng thời.

Các phép thử cần kiểm tra bất biến: một booking không thể vừa bị hủy/giải phóng tài nguyên vừa được xác nhận thanh toán theo cách mâu thuẫn; việc xử lý phải tuân theo chính sách đã định nghĩa cho giao dịch muộn và hoàn tiền/đối soát.

## 7. Chuyển phỏng đoán thành test condition và test case

Phỏng đoán chỉ trở thành phép kiểm chứng khi có điều kiện, expected và cách quan sát.

### 7.1. Mẫu ghi một phỏng đoán

| Trường | Nội dung cần ghi |
|---|---|
| Hypothesis ID | Mã nhận diện giả thuyết |
| Source | Defect/incident/change/experience nào gợi ý |
| Suspected failure | Điều gì có thể sai |
| Triggering condition | Dữ liệu, trạng thái, thời gian hoặc thao tác kích hoạt |
| Impact | Hậu quả nếu xảy ra |
| Test basis/oracle | Quy tắc hoặc yêu cầu dùng để đánh giá |
| Observation | Response, trạng thái, dữ liệu, log, metric cần kiểm tra |
| Priority | Mức ưu tiên và lý do |
| Result | Confirmed, not observed, inconclusive hoặc needs clarification |
| Follow-up | Defect, test case, regression, yêu cầu hoặc monitoring cần cập nhật |

### 7.2. Ví dụ phỏng đoán có thể kiểm chứng

**Nguồn:** incident trước đây về gửi callback lặp.

**Giả thuyết:** callback thành công được xử lý hai lần có thể phát hành hai vé cho cùng booking.

**Điều kiện:** booking hợp lệ, cùng event ID được gửi hai lần, lần thứ hai đến sau khi lần đầu đã được xử lý.

**Expected:** chỉ một giao dịch logic và một vé hợp lệ; trạng thái booking/payment nhất quán.

**Quan sát:** số giao dịch, số vé, trạng thái booking, event log và response callback.

**Test level:** integration để kiểm tra xử lý event; system nếu cần xác minh toàn hành trình phát hành vé.

### 7.3. Từ test idea sang test case

~~~text
Test idea:
  Có thể tạo hai booking thành công cho cùng một ghế khi request đồng thời.

Test condition:
  Hai khách khác nhau xác nhận cùng ghế/chuyến trong khoảng thời gian gần như đồng thời.

Preconditions:
  Ghế còn trống; hai tài khoản độc lập; môi trường hỗ trợ đồng bộ request.

Actions:
  Gửi hai request xác nhận cùng ghế qua barrier.

Expected:
  Tối đa một booking được xác nhận; inventory có một chủ sở hữu hợp lệ;
  không phát hành hai vé cho cùng ghế/chuyến.

Evidence:
  Response hai request, booking records, inventory state, ticket records.
~~~

Test case này có thể chạy lặp với dữ liệu được reset. Kết quả cần được đánh giá ở trạng thái cuối, không chỉ từ response của từng request.

## 8. Ưu tiên phỏng đoán theo rủi ro

Tester có thể tạo ra nhiều giả thuyết hơn thời gian cho phép kiểm tra. Cần chọn theo rủi ro và giá trị thông tin.

### 8.1. Các yếu tố ưu tiên

- **Impact:** hậu quả nếu lỗi xảy ra: mất tiền, lộ dữ liệu, sai quyết định, ngừng dịch vụ hay trải nghiệm kém.
- **Likelihood:** khả năng lỗi xảy ra dựa trên độ phức tạp, lịch sử, thay đổi và điều kiện kích hoạt.
- **Exposure:** số người dùng, giao dịch hoặc dữ liệu có thể bị ảnh hưởng.
- **Detectability:** khả năng phát hiện lỗi trước khi gây hậu quả.
- **Change relevance:** mức liên quan của thay đổi hiện tại với vùng nghi ngờ.
- **Evidence gap:** hiện có bao nhiêu bằng chứng bảo vệ rủi ro này?
- **Test cost:** thời gian và điều kiện cần để kiểm tra.

### 8.2. Ma trận ví dụ

Thang điểm 1–5 dưới đây chỉ để minh họa cách thảo luận. Điểm không phải xác suất thống kê và cần được hiệu chỉnh theo quy tắc quản lý rủi ro của tổ chức.

| Phỏng đoán | Impact | Likelihood | Exposure | Ưu tiên tham khảo | Lý do |
|---|---:|---:|---:|---|---|
| Callback lặp tạo hai vé | 5 | 3 | 4 | Rất cao | Có thể thu tiền/phát hành trùng |
| Khách A đọc được vé B | 5 | 2 | 4 | Rất cao | Rủi ro riêng tư và bảo mật |
| Hai khách giữ cùng ghế | 5 | 4 | 4 | Rất cao | Race condition, ảnh hưởng bán vé |
| Sai định dạng ngày ở locale ít dùng | 3 | 3 | 2 | Trung bình | Phụ thuộc thị trường và cấu hình |
| Nhãn phụ bị lệch nhẹ | 1 | 2 | 2 | Thấp | Tác động nhỏ nếu không ảnh hưởng thao tác |

Rủi ro nghiêm trọng có thể cần kiểm tra ngay cả khi xác suất thấp. Không để một phép nhân điểm đơn giản thay thế đánh giá chuyên môn, nghĩa vụ bảo mật hoặc tiêu chí bắt buộc.

### 8.3. Ưu tiên theo thay đổi

Một phỏng đoán có thể rất quan trọng nói chung nhưng ít liên quan đến thay đổi hiện tại. Ngược lại, một thay đổi nhỏ ở module nhạy cảm có thể cần kiểm tra sâu.

Ví dụ:

- Sửa logic phân quyền: ưu tiên test role, ownership, token và cache quyền.
- Nâng cấp thư viện thời gian: ưu tiên timezone, DST, ngày cuối tháng và serialization.
- Thay database driver: ưu tiên transaction, null, precision, ordering và connection failure.
- Đổi payment callback: ưu tiên retry, duplicate, ordering, timeout và đối soát.

Impact analysis giúp thu hẹp các giả thuyết vào vùng thay đổi và phụ thuộc.

## 9. Kết hợp error guessing với các kỹ thuật thiết kế test

Error guessing thường tạo ra ý tưởng về nơi cần kiểm tra. Các kỹ thuật khác giúp cụ thể hóa dữ liệu và phạm vi.

| Kỹ thuật | Cách kết hợp |
|---|---|
| Equivalence partitioning | Phỏng đoán nhóm dữ liệu nào dễ gây lỗi rồi chia lớp tương đương |
| Boundary value analysis | Dùng lịch sử lỗi ở giới hạn để chọn giá trị sát biên |
| Decision table | Phân tích tổ hợp điều kiện nghiệp vụ dễ bị bỏ sót |
| State transition testing | Dùng defect trạng thái cũ để tìm chuyển đổi sai hoặc trạng thái bất hợp lệ |
| Pairwise/combinatorial testing | Kết hợp các yếu tố cấu hình có thể tương tác |
| Use case/scenario testing | Tạo hành trình có điều kiện lỗi dựa trên incident |
| Exploratory testing | Dùng giả thuyết để định hướng khám phá và điều chỉnh theo quan sát |
| Risk-based testing | Xếp thứ tự giả thuyết theo tác động và khả năng |

### 9.1. Ví dụ kết hợp boundary analysis

Lịch sử cho thấy lỗi xuất hiện khi số lượng bằng giới hạn tối đa 99. Thay vì chỉ thử 99, dùng phân tích giá trị biên:

| Giá trị | Mục tiêu |
|---:|---|
| 0 | Dưới miền hợp lệ |
| 1 | Biên dưới hợp lệ |
| 2 | Gần biên dưới |
| 98 | Gần biên trên |
| 99 | Biên trên hợp lệ |
| 100 | Vượt miền hợp lệ |

Expected cần dựa trên contract. Nếu trường là số nguyên, cần xem thêm null, chuỗi và số thập phân theo quy tắc đầu vào.

### 9.2. Ví dụ kết hợp state transition

Defect cũ: đơn hàng đã hủy vẫn nhận callback thanh toán thành công và chuyển sang PAID.

Hãy mô hình hóa trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PAID: payment confirmed
    PENDING --> CANCELLED: cancel / hold expired
    PAID --> REFUNDED: refund accepted
    CANCELLED --> PAID: callback late (suspected invalid)
    PAID --> PAID: duplicate callback
~~~

Sơ đồ nêu vùng cần đặt câu hỏi, không tự khẳng định mọi chuyển đổi đều hợp lệ hoặc bất hợp lệ. Cần xác minh chính sách giao dịch muộn. Sau đó thiết kế test cho callback đến trước/sau hủy, callback lặp và hai sự kiện đồng thời; expected phải mô tả trạng thái cuối và xử lý tài chính theo contract.

## 10. Sử dụng phản hồi người dùng và dữ liệu vận hành

Không phải mọi vấn đề đều được ghi thành defect trong hệ thống quản lý lỗi. Người dùng có thể báo “màn hình bị treo”, “không nhận được vé” hoặc “bị trừ tiền hai lần” mà không có bước tái hiện.

### 10.1. Nguồn phản hồi

- Ticket hỗ trợ và khiếu nại.
- Đánh giá ứng dụng và khảo sát.
- Session replay hoặc analytics được thu thập hợp lệ.
- Log lỗi và distributed trace.
- Metric latency, error rate, queue depth và resource usage.
- Cảnh báo SRE và incident timeline.
- Dữ liệu hoàn tiền, hủy đơn hoặc giao dịch thất bại.

### 10.2. Từ triệu chứng đến giả thuyết

Phản hồi “khách không nhận được vé” có thể do:

- Thanh toán thành công nhưng callback bị mất.
- Booking chưa chuyển trạng thái.
- Notification provider bị chậm.
- Email sai địa chỉ hoặc bị từ chối.
- Vé được phát hành nhưng không hiển thị do cache.

Không nên tạo ngay một test cho giả thuyết đầu tiên. Cần thu thập correlation ID, trạng thái giao dịch và log để thu hẹp nguyên nhân. Sau đó thiết kế test cho cơ chế đã xác nhận và các tình huống liên quan.

### 10.3. Dữ liệu vận hành cần được bảo vệ

Khi khai thác log, ticket hoặc telemetry:

- Tuân thủ quyền truy cập và chính sách lưu trữ.
- Ẩn hoặc loại bỏ thông tin cá nhân, token và bí mật.
- Không sao chép dữ liệu khách hàng thật vào test environment nếu không có cơ sở và biện pháp bảo vệ.
- Không suy luận danh tính hoặc hành vi cá nhân từ dữ liệu không đủ căn cứ.
- Chỉ sử dụng dữ liệu cần thiết cho mục tiêu kiểm thử.

## 11. Những thiên kiến và giới hạn của kinh nghiệm

Kinh nghiệm giúp nhận ra mẫu lỗi nhanh, nhưng cũng có thể làm tester tập trung quá mức vào những gì đã biết.

### 11.1. Availability bias – thiên kiến dễ nhớ

Một lỗi từng gây sự cố lớn có thể luôn xuất hiện trong suy nghĩ, khiến tester kiểm tra nó ở mọi nơi và bỏ qua rủi ro mới.

**Cách giảm:** dùng lịch sử defect cùng với requirement, change impact, risk assessment và dữ liệu vận hành; không để một incident duy nhất quyết định toàn bộ phạm vi.

### 11.2. Confirmation bias – thiên kiến xác nhận

Khi tin rằng một module có lỗi, tester có thể chỉ tìm bằng chứng ủng hộ giả thuyết và bỏ qua kết quả trái ngược.

**Cách giảm:** xác định trước expected, điều kiện bác bỏ giả thuyết và bằng chứng cần thu thập; nhờ reviewer khác kiểm tra cách diễn giải.

### 11.3. Familiarity bias – quá quen thuộc

Tester đã hiểu sản phẩm có thể vô thức bỏ qua bước setup hoặc giả định người dùng thao tác đúng.

**Cách giảm:** thử với tài khoản mới, trạng thái mới, vai trò khác và người chưa quen sản phẩm; đọc lại luồng từ góc nhìn người dùng.

### 11.4. Anchoring – bám vào giả định đầu tiên

Một giả thuyết ban đầu có thể khiến nhóm bỏ qua nguyên nhân khác. Ví dụ, thấy thanh toán chậm liền cho rằng gateway lỗi, trong khi queue nội bộ mới là điểm nghẽn.

**Cách giảm:** liệt kê các nguyên nhân cạnh tranh, dùng log/trace và phép thử tách biệt để phân biệt.

### 11.5. Overgeneralization – khái quát quá mức

Một defect ở module A không chứng minh module B dùng cùng cách triển khai hoặc có cùng lỗi.

**Cách giảm:** xác minh pattern, dependency và code path trước khi áp dụng giả thuyết sang vùng khác.

### 11.6. Kinh nghiệm không thay thế người dùng và chuyên gia miền

Tester có thể hiểu công nghệ nhưng không biết chính sách nghiệp vụ, quy định ngành hoặc cách người dùng thực sự làm việc.

**Cách giảm:** kết hợp tester với BA, product owner, developer, security, operations và người dùng đại diện khi cần. Làm rõ quy tắc trước khi chốt expected.

## 12. Ghi nhận kết quả của một phỏng đoán

Không phải mọi phỏng đoán đều dẫn đến defect. Ghi kết quả rõ giúp phân biệt điều đã kiểm tra với điều chưa được chứng minh.

### 12.1. Các trạng thái kết quả

| Kết quả | Ý nghĩa |
|---|---|
| **Confirmed defect** | Phép thử cho thấy actual vi phạm expected có căn cứ |
| **Not observed** | Không tái hiện được trong điều kiện đã thử |
| **Inconclusive** | Điều kiện, dữ liệu hoặc bằng chứng chưa đủ để kết luận |
| **Needs clarification** | Expected hoặc chính sách chưa rõ |
| **Accepted risk** | Người có thẩm quyền quyết định chấp nhận rủi ro với lý do được ghi nhận |
| **Improvement idea** | Có cơ hội cải thiện nhưng chưa phải defect theo tiêu chí hiện tại |

“Không tái hiện được” không đồng nghĩa “không có lỗi”. Cần ghi chính xác điều kiện thử, số lần chạy, môi trường và giới hạn.

### 12.2. Mẫu ghi nhận error guessing

| Trường | Ví dụ |
|---|---|
| Hypothesis ID | EG-PAY-004 |
| Source | Incident callback bị gửi lặp |
| Suspected issue | Phát hành hai vé cho cùng booking |
| Trigger | Gửi lại event ID sau khi lần đầu đã xử lý |
| Test basis | Quy tắc idempotency và payment contract |
| Expected | Một giao dịch logic, một vé hợp lệ |
| Observation | Hai event được nhận, một giao dịch và một vé được lưu |
| Result | Not observed trong điều kiện đã thử |
| Limitation | Chưa kiểm tra hai worker xử lý đồng thời |
| Follow-up | Bổ sung concurrency test |

Mẫu này cho thấy một lần test không tái hiện lỗi vẫn có thể phát hiện khoảng trống khác: concurrency chưa được kiểm tra.

### 12.3. Khi phỏng đoán phát hiện defect

Bug report cần có:

- Tiêu đề nêu triệu chứng.
- Build, môi trường và cấu hình.
- Tiền điều kiện và dữ liệu.
- Các bước tái hiện.
- Expected và actual.
- Bằng chứng đã che dữ liệu nhạy cảm.
- Tác động và mức độ nghiêm trọng theo tiêu chí dự án.
- Liên kết với giả thuyết, defect lịch sử hoặc incident nguồn.

Không ghi nguyên nhân như một sự thật nếu mới chỉ là suy đoán. Có thể tách “quan sát” và “giả thuyết nguyên nhân”.

## 13. Chuyển kết quả thành regression test và tri thức dùng lại

Một phỏng đoán đã xác nhận defect nên tạo ra bài học có thể dùng lại.

### 13.1. Quy trình đóng vòng

1. Xác nhận defect theo expected và bằng chứng.
2. Điều tra nguyên nhân hoặc cơ chế gây lỗi.
3. Chọn cấp độ kiểm thử phù hợp để bảo vệ cơ chế.
4. Tạo test case có ID và mục tiêu rõ.
5. Liên kết test với requirement/risk/defect.
6. Chạy trên phiên bản lỗi nếu có thể tái hiện an toàn.
7. Chạy confirmation sau khi sửa.
8. Chọn regression test cho vùng liên quan.
9. Cập nhật checklist, heuristic hoặc tài liệu khi pattern có thể lặp.

### 13.2. Không chỉ lưu test, hãy lưu bài học

Test case ghi cách kiểm chứng một điều kiện cụ thể. Heuristic ghi mẫu tư duy có thể áp dụng rộng hơn.

Ví dụ:

- **Test cụ thể:** callback ID EVT-123 gửi hai lần không tạo hai vé.
- **Heuristic:** với mọi luồng event/message có retry hoặc delivery at-least-once, hãy kiểm tra duplicate, ordering và idempotency.

Lưu cả hai giúp nhóm vừa bảo vệ defect đã gặp vừa nhớ cách tìm lỗi tương tự ở chức năng mới.

### 13.3. Cập nhật tri thức mà không làm suite phình to

Khi một pattern đã được kiểm tra ở nhiều cấp độ:

- Giữ test có giá trị phát hiện riêng.
- Hợp nhất ca trùng hoàn toàn nếu không mất coverage.
- Chọn unit/integration/system level theo cơ chế.
- Ghi heuristic dùng lại thay vì sao chép hàng chục test giống nhau.
- Rà soát test cũ khi requirement hoặc kiến trúc thay đổi.

## 14. Tổ chức phiên error guessing hiệu quả

Một phiên ngắn có thể giúp nhóm phát hiện rủi ro mà test theo tài liệu bỏ sót.

### 14.1. Chuẩn bị

- Chọn feature, release hoặc module cụ thể.
- Đọc thay đổi gần đây và lịch sử defect/incident liên quan.
- Chuẩn bị sơ đồ luồng, trạng thái và dependency.
- Xác định test basis và người có thể làm rõ quy tắc.
- Chọn môi trường và dữ liệu an toàn.
- Xác định thời lượng và cách ghi giả thuyết.

### 14.2. Trong phiên

1. Tác giả thay đổi mô tả điều gì đã đổi.
2. Tester và chuyên gia nêu vùng dễ lỗi dựa trên bằng chứng.
3. Nhóm chuyển mỗi ý tưởng thành điều kiện kích hoạt và expected.
4. Đánh giá impact/likelihood/exposure.
5. Chọn các phép thử khả thi và phân công.
6. Ghi câu hỏi cần owner trả lời trước khi kết luận.

### 14.3. Sau phiên

- Thực thi các test được ưu tiên.
- Ghi kết quả và bằng chứng.
- Tạo defect hoặc yêu cầu làm rõ khi cần.
- Bổ sung regression test cho defect đã xác nhận.
- Cập nhật risk register và checklist.
- Ghi giả thuyết chưa kiểm tra cùng lý do và owner.

Không dùng số lượng ý tưởng như chỉ số thành công. Giá trị nằm ở chất lượng giả thuyết, mức rủi ro được kiểm tra và bài học được chuyển thành hành động.

## 15. Ví dụ xuyên suốt: phỏng đoán lỗi trong hệ thống đặt vé

Giả sử nhóm chuẩn bị phát hành thay đổi liên quan giữ ghế và thanh toán. Lịch sử có ba incident: bán trùng ghế, callback lặp và hiển thị sai giờ khởi hành.

### 15.1. Bản đồ giả thuyết

| Nguồn | Giả thuyết | Điều kiện kiểm tra | Expected trọng tâm |
|---|---|---|---|
| Incident bán trùng ghế | Hai request cùng xác nhận một ghế có thể đều thành công | Hai khách, cùng chuyến/ghế, request đồng thời | Tối đa một booking/vé hợp lệ |
| Incident callback lặp | Event lặp tạo thêm giao dịch hoặc vé | Gửi cùng event ID nhiều lần | Idempotent theo contract |
| Ticket sai giờ | Múi giờ trình bày khác múi giờ lưu | Người dùng ở locale/timezone khác | Thời gian hiển thị theo quy tắc |
| Defect hết hạn giữ | Booking hết hạn vẫn được thanh toán | Thao tác ngay trước/đúng/sau deadline | Không xác nhận trạng thái đã hết hạn trái quy tắc |
| Thay đổi payment adapter | Timeout làm trạng thái nửa vời | Payment xử lý nhưng client mất response | Trạng thái và đối soát nhất quán |

### 15.2. Chi tiết một test case concurrency

**Mục tiêu:** phát hiện khả năng hai khách cùng xác nhận một ghế.

**Tiền điều kiện:**

- Ghế A12 trên chuyến T01 còn trống.
- Khách A và B có tài khoản độc lập.
- Không có booking giữ ghế trước đó.
- Môi trường có thể đồng bộ thời điểm gửi request.

**Bước:**

1. Tạo hai phiên độc lập.
2. Chuẩn bị hai request xác nhận A12.
3. Dùng barrier gửi hai request gần như đồng thời.
4. Thu response của cả hai.
5. Truy vấn trạng thái booking, inventory và vé.

**Expected:**

- Không có hơn một booking xác nhận hợp lệ cho A12/T01.
- Inventory chỉ liên kết ghế với một booking hợp lệ.
- Không phát hành hai vé.
- Request còn lại nhận kết quả từ chối/không khả dụng theo contract.

**Bằng chứng:** response, booking IDs, inventory state, ticket IDs và correlation IDs.

Một lần chạy pass không chứng minh race condition không tồn tại trong mọi tình huống. Có thể cần chạy lặp, thay đổi độ trễ và kiểm tra ở cấp tích hợp phù hợp.

### 15.3. Phân biệt giả thuyết với kết luận

Nếu hai request đồng thời chỉ tạo một booking, kết luận chính xác là:

> Không quan sát thấy bán trùng ghế trong các lần chạy với dữ liệu, build và môi trường đã ghi.

Không nên kết luận:

> Hệ thống không thể bán trùng ghế.

Kết luận thứ hai tuyệt đối hơn bằng chứng. Báo cáo phải nêu số lần chạy, điều kiện đồng thời, giới hạn và các test khác đã thực hiện.

## 16. Những sai lầm thường gặp khi dùng error guessing

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Đoán ngẫu nhiên không có căn cứ | Nhiều thao tác nhưng ít bằng chứng hữu ích | Gắn giả thuyết với defect, thay đổi, kiến trúc hoặc rủi ro |
| Chỉ kiểm tra lỗi từng gặp | Bỏ sót rủi ro mới và vùng chưa có lịch sử | Kết hợp requirement, change impact và risk analysis |
| Coi phỏng đoán là expected | Áp đặt quy tắc chưa được phê duyệt | Xác minh test basis hoặc ghi needs clarification |
| Chỉ thử UI | Bỏ sót API, dữ liệu, side effect và quyền | Chọn điểm quan sát phù hợp với rủi ro |
| Không lưu điều kiện tái hiện | Không thể lặp lại hoặc chuyển thành regression | Ghi dữ liệu, trạng thái, build, môi trường và steps |
| Gán nguyên nhân quá sớm | Điều tra sai hướng | Tách observation khỏi hypothesis |
| Coi không tái hiện là không có lỗi | Bỏ qua điều kiện hiếm hoặc chưa được kiểm soát | Ghi giới hạn, chạy lại có mục tiêu và thu thêm bằng chứng |
| Dùng lịch sử defect để xếp hạng cá nhân | Làm giảm chia sẻ vấn đề và tạo văn hóa đổ lỗi | Phân tích cơ chế và hệ thống, không quy lỗi cá nhân |
| Thêm mọi ý tưởng thành E2E test | Suite chậm, trùng lặp, khó bảo trì | Chọn cấp độ thấp nhất có thể kiểm tra cơ chế |
| Không cập nhật heuristic sau incident | Cùng pattern tiếp tục bị bỏ sót | Đóng vòng bằng regression test và bài học dùng lại |

## 17. Bài tập thực hành

### Bài 1 – Tạo phỏng đoán từ defect cũ

Defect cũ: hệ thống tính giảm giá cả phí giao hàng dù yêu cầu chỉ cho giảm tiền hàng. Hãy tạo ba giả thuyết liên quan và nêu dữ liệu để phân biệt công thức đúng/sai.

**Gợi ý:** phí giao dương; mức giảm sát trần; nhiều dòng hàng có phần lẻ; expected tính độc lập theo quy tắc đã duyệt.

### Bài 2 – Từ incident đến test condition

Incident: người dùng bị trừ tiền nhưng không nhận vé khi payment callback đến chậm. Hãy nêu ít nhất bốn test condition.

**Gợi ý:** callback sau timeout, callback sau booking hết hạn, callback lặp, callback đến sai thứ tự, client retry cùng idempotency key và dịch vụ booking tạm thời không sẵn sàng.

### Bài 3 – Phân biệt phỏng đoán và expected

Tester cho rằng tài khoản bị khóa phải được mở khóa tự động sau 30 phút, nhưng yêu cầu không nói thời hạn. Có thể viết expected như vậy không?

**Đáp án:** Không. Đây là giả định cần làm rõ với owner. Có thể ghi hypothesis/question và kiểm tra những quy tắc đã xác định; không tự biến kinh nghiệm từ sản phẩm khác thành expected.

### Bài 4 – Chọn mẫu lỗi phù hợp

Một thay đổi nâng cấp thư viện ngày/giờ. Hãy liệt kê các phỏng đoán cần kiểm tra.

**Gợi ý:** timezone, DST, ngày cuối tháng, năm nhuận, serialization, UTC/local conversion, thời điểm đúng deadline và đồng bộ clock giữa service.

### Bài 5 – Ưu tiên giả thuyết

Bạn có ba ý tưởng: lỗi lệch màu biểu tượng, khách xem được đơn của người khác, và callback lặp thu tiền hai lần. Hãy xếp thứ tự ưu tiên và giải thích.

**Gợi ý:** thường ưu tiên rủi ro lộ dữ liệu và thu tiền trùng do hậu quả cao; vẫn xét yêu cầu bắt buộc và khả năng xảy ra. Lỗi giao diện có thể ưu tiên thấp hơn nếu không ảnh hưởng thao tác hoặc accessibility.

### Bài 6 – Viết test case từ giả thuyết

Giả thuyết: hai khách có thể cùng giữ ghế cuối. Hãy viết mục tiêu, precondition, action, expected và evidence.

**Gợi ý:** hai tài khoản, cùng chuyến/ghế, request đồng thời; expected tối đa một booking hợp lệ; evidence gồm response, inventory, booking và ticket records.

### Bài 7 – Diễn giải kết quả

Test callback lặp chạy 20 lần không tái hiện phát hành vé trùng. Có thể tuyên bố lỗi đã được loại bỏ hoàn toàn không?

**Đáp án:** Không. Chỉ kết luận không quan sát thấy trong điều kiện và số lần chạy đã ghi. Cần xem concurrency, timing, queue/restart và các giới hạn khác.

### Bài 8 – Nhận diện thiên kiến

Tester chỉ kiểm tra lỗi timezone vì từng gặp sự cố đó, dù thay đổi hiện tại liên quan phân quyền. Thiên kiến nào có thể xuất hiện và cách điều chỉnh?

**Gợi ý:** availability bias hoặc familiarity bias. Dùng change impact và risk assessment để bổ sung quyền/ownership, đồng thời vẫn giữ timezone nếu thay đổi có ảnh hưởng.

## 18. Checklist áp dụng error guessing

- [ ] Phỏng đoán gắn với nguồn cụ thể: kinh nghiệm, defect, incident, phản hồi, thay đổi hoặc kiến trúc.
- [ ] Mô tả rõ điều gì có thể sai và hậu quả.
- [ ] Xác định điều kiện kích hoạt: dữ liệu, trạng thái, thời gian, quyền hoặc thứ tự.
- [ ] Có test basis/oracle để xác định hành vi đúng.
- [ ] Nếu expected chưa rõ, ghi câu hỏi thay vì tự đặt quy tắc.
- [ ] Chọn cấp độ và điểm quan sát phù hợp.
- [ ] Ưu tiên theo impact, likelihood, exposure và evidence gap.
- [ ] Kiểm tra các mẫu lỗi phù hợp: null, biên, trạng thái, retry, concurrency, timezone, tiền, quyền, tích hợp, cache và cấu hình.
- [ ] Dùng dữ liệu có khả năng phân biệt hành vi đúng và sai.
- [ ] Ghi build, môi trường, dữ liệu, steps, expected, actual và evidence.
- [ ] Phân biệt confirmed, not observed, inconclusive và needs clarification.
- [ ] Không gán nguyên nhân khi mới có giả thuyết.
- [ ] Chuyển defect đã xác nhận thành regression test ở cấp phù hợp.
- [ ] Cập nhật heuristic/checklist và chia sẻ bài học.
- [ ] Xem xét thiên kiến và nhờ góc nhìn chuyên môn khác khi cần.

## 19. Ghi nhớ

**Phỏng đoán lỗi từ kinh nghiệm và lịch sử sản phẩm là cách dự đoán có định hướng những nơi dễ phát sinh defect, rồi biến dự đoán thành phép thử có thể kiểm chứng.** Nguồn tốt gồm defect report, incident, phản hồi người dùng, log vận hành, thay đổi gần đây, kiến trúc và kiến thức miền nghiệp vụ.

Hãy tìm các mẫu như dữ liệu null, giá trị biên, trạng thái sai, retry, concurrency, thời gian, làm tròn, phân quyền, tích hợp, cache và cấu hình. Mỗi phỏng đoán cần có điều kiện kích hoạt, expected dựa trên test basis, điểm quan sát và mức ưu tiên theo rủi ro. Kết hợp error guessing với các kỹ thuật thiết kế test khác để biến ý tưởng thành test case rõ ràng.

Kinh nghiệm có thể dẫn đường nhưng cũng có thể tạo thiên kiến. Không tái hiện được không chứng minh lỗi không tồn tại; baseline hoặc lịch sử không thay thế yêu cầu hiện tại; và giả thuyết nguyên nhân không phải sự thật đã xác nhận. Khi defect được chứng minh, hãy lưu bằng chứng, bổ sung regression test và cập nhật tri thức để nhóm phát hiện tốt hơn trong những thay đổi tiếp theo.
