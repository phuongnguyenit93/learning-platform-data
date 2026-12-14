# Đối chiếu kết quả thực tế với kết quả mong đợi và các giả định

Một test cho chức năng đặt vé gửi yêu cầu giữ ghế A12 và nhận response HTTP 200. Nếu chỉ nhìn status code, người kiểm thử có thể kết luận test pass. Nhưng response còn chứa trạng thái `PENDING`, trong khi yêu cầu nói rằng ghế phải được giữ thành công trong thời hạn quy định và booking phải có mã xác nhận. Cùng lúc đó, một truy vấn kiểm tra cho thấy ghế vẫn được đánh dấu `AVAILABLE`. Kết quả thực tế có một phần giống mong đợi, nhưng hành vi tổng thể chưa đúng.

Một trường hợp khác: test kiểm tra tổng tiền bằng 100.000 đồng, nhưng kết quả thực tế là 100.000,0002 do phép tính số thực. Chênh lệch rất nhỏ có thể nằm trong sai số biểu diễn và không ảnh hưởng nghiệp vụ. Nếu so sánh tuyệt đối mà không xét kiểu dữ liệu và quy tắc làm tròn, test có thể báo lỗi giả. Ngược lại, đặt tolerance quá rộng có thể che giấu một khoản chênh lệch thực sự.

Vì vậy, phân tích kết quả kiểm thử không chỉ là nhìn pass/fail. Người kiểm thử cần xác định **expected result** có căn cứ, thu thập **actual result** từ bằng chứng phù hợp, nhận diện các **assumption** đang được dùng và đánh giá sự khác biệt theo contract, rủi ro và ngữ cảnh thực thi. Một kết luận đáng tin phải chỉ ra điều gì đã xảy ra, điều gì đáng lẽ phải xảy ra, bằng chứng nào hỗ trợ kết luận và giả định nào còn chưa được xác minh.

Bài học thuộc chương **Kết quả và báo lỗi** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung hướng dẫn cách xây dựng expected result, quan sát actual result, đối chiếu theo nhiều chiều, xử lý sai số và dữ liệu không ổn định, kiểm tra giả định, phân loại kết quả chưa rõ ràng và ghi nhận bằng chứng để hỗ trợ điều tra defect.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt expected result, actual result, observation, assertion và assumption.
2. Xây dựng expected result dựa trên requirement, acceptance criteria, business rule, API contract hoặc oracle phù hợp.
3. Thu thập actual result từ response, giao diện, log, database, event và hành vi quan sát được.
4. So sánh kết quả theo trạng thái, dữ liệu, side effect, thời gian, thứ tự và các thuộc tính phi chức năng liên quan.
5. Xử lý khác biệt do rounding, precision, timezone, thứ tự collection và dữ liệu không ổn định.
6. Nhận diện assumption ẩn và kiểm tra mức độ hợp lệ của chúng.
7. Phân biệt pass, fail, blocked, skipped, inconclusive và môi trường không hợp lệ.
8. Tránh sửa expected chỉ để khớp actual hoặc bỏ qua khác biệt có ý nghĩa.
9. Lưu bằng chứng đủ để tái hiện và điều tra sai lệch.
10. Viết kết luận kiểm thử rõ ràng, có giới hạn và liên kết với requirement/rủi ro.

## 2. Bốn khái niệm cần phân biệt

### 2.1. Expected result

**Expected result** là kết quả hoặc hành vi mà hệ thống phải thể hiện khi thực hiện một test trong những điều kiện đã xác định. Nó phải dựa trên test basis đáng tin, chẳng hạn:

- Requirement và acceptance criteria.
- Business rule đã được phê duyệt.
- API contract hoặc schema.
- Quy định về bảo mật, hiệu năng và vận hành.
- Thiết kế hoặc đặc tả đã được thống nhất.
- Một oracle độc lập có thẩm quyền.

Expected result có thể là một giá trị cụ thể, một trạng thái, một thông báo, một ngoại lệ, một sự kiện hoặc một giới hạn đo lường.

Ví dụ:

- Với số lượng 2 và đơn giá 50.000 đồng, line total phải là 100.000 đồng.
- Người dùng không có quyền phải nhận phản hồi từ chối và không được tạo giao dịch.
- Khi thanh toán được chấp nhận, booking chuyển sang CONFIRMED.
- API phải phản hồi trong giới hạn thời gian đã thỏa thuận.
- Một yêu cầu có idempotency key lặp lại không tạo thêm giao dịch logic.

Expected không nên chỉ là điều tester nghĩ rằng hợp lý. Nếu chưa có căn cứ, cần ghi rõ đó là giả định cần xác nhận.

### 2.2. Actual result

**Actual result** là kết quả thực tế quan sát được khi chạy test. Nó cần được thu thập từ nguồn bằng chứng phù hợp:

- Giá trị trả về từ hàm hoặc API.
- Nội dung và trạng thái trên giao diện.
- Bản ghi được lưu trong database.
- Event được phát hoặc nhận.
- Log, trace và metric.
- File được tạo hoặc nội dung được xuất.
- Thời gian xử lý và mức sử dụng tài nguyên.
- Hành vi quan sát được của thiết bị hoặc dịch vụ tích hợp.

Actual result phải phản ánh những gì đã xảy ra, kể cả khi nó không như dự đoán. Không sửa dữ liệu quan sát để làm nó trông giống expected.

### 2.3. Observation và evidence

**Observation** là điều người kiểm thử quan sát được tại một thời điểm hoặc trong một bước kiểm tra. **Evidence** là dữ liệu hoặc bản ghi hỗ trợ observation và kết luận.

Ví dụ:

- Observation: màn hình hiển thị “Đặt chỗ thành công”.
- Evidence: ảnh chụp màn hình, response ID, booking record và timestamp.
- Observation: API trả HTTP 409.
- Evidence: request/response đã loại bỏ token, correlation ID và log tương ứng.

Một observation có thể chưa đủ để kết luận. Ví dụ, toast “Thành công” không chứng minh dữ liệu đã được commit vào database. Cần chọn bằng chứng đúng với hành vi cần xác minh.

### 2.4. Assumption

**Assumption** là điều được tạm coi là đúng để thiết kế, thực thi hoặc diễn giải test nhưng chưa được xác minh đầy đủ.

Ví dụ:

- Đồng hồ của ứng dụng và test runner cùng dùng UTC.
- Một payment sandbox trả response đồng bộ sau khi nhận request.
- Dữ liệu test không bị một suite khác thay đổi.
- API trả danh sách theo thứ tự cố định.
- Người dùng thử nghiệm có quyền truy cập một chức năng.
- Một giá trị tiền đã được làm tròn trước khi được lưu.

Assumption có thể hợp lý, nhưng nếu nó sai, kết quả test có thể bị diễn giải sai hoặc test không còn đáng tin.

## 3. Mối quan hệ giữa expected, actual và assumption

Một kết luận kiểm thử hình thành từ nhiều yếu tố:

~~~text
Requirement / contract / business rule
                 |
                 v
          Expected result
                 |
                 |       Assumptions
                 |      /     |      \
                 v     v      v       v
            Test conditions and setup
                 |
                 v
             Execute test
                 |
                 v
          Actual observations
                 |
                 v
        Compare with expected
                 |
                 v
     Pass / Fail / Inconclusive / Blocked
                 |
                 v
        Evidence and conclusion
~~~

Assumption ảnh hưởng cả điều kiện chạy và cách diễn giải kết quả. Vì vậy, khi actual khác expected, không nên lập tức kết luận sản phẩm có defect trước khi kiểm tra test basis, setup, dữ liệu và môi trường. Đồng thời, cũng không được dùng assumption chưa xác minh làm lý do tự động bỏ qua sai lệch.

## 4. Xây dựng expected result có căn cứ

Expected result là điểm tham chiếu của phép đối chiếu. Expected sai sẽ khiến test báo sai ngay cả khi sản phẩm hoạt động đúng.

### 4.1. Bắt đầu từ test basis

Với mỗi test, xác định nguồn quy định hành vi:

| Test objective | Test basis phù hợp |
|---|---|
| Tính tổng đơn hàng | Business rule về giá, giảm giá, thuế và phí |
| Quyền truy cập API | Authorization policy và API contract |
| Xác nhận thanh toán | Payment contract và state transition |
| Thời hạn booking | Requirement về deadline và timezone |
| Sắp xếp danh sách | API/UI contract về thứ tự |
| Thời gian phản hồi | Performance requirement/SLO |
| Xử lý dữ liệu cá nhân | Privacy policy và security requirement |

Không suy ra expected chỉ từ cách code hiện tại đang hoạt động. Implementation có thể chính là nơi chứa defect.

### 4.2. Chuyển requirement thành điều kiện quan sát được

Requirement mơ hồ:

“Hệ thống phải xử lý thanh toán nhanh.”

Expected có thể kiểm chứng cần được làm rõ:

- Thao tác nào được đo?
- Đo từ thời điểm nào đến thời điểm nào?
- Tải và môi trường nào được áp dụng?
- Phân vị hoặc giới hạn thời gian là bao nhiêu?
- Lỗi hoặc timeout được tính như thế nào?

Khi chưa có ngưỡng đã thống nhất, tester không nên tự đặt một con số rồi báo fail. Hãy ghi rõ requirement chưa đủ để tạo expected có thể đo và đề nghị chủ sở hữu requirement làm rõ.

### 4.3. Tách expected thành các khía cạnh

Một hành vi thường có nhiều expected:

1. **Functional result:** kết quả nghiệp vụ.
2. **State:** trạng thái được lưu.
3. **Side effect:** event, email, payment hoặc thông báo được phát.
4. **Error behavior:** mã lỗi và nội dung lỗi theo contract.
5. **Timing:** thời điểm hoặc giới hạn thời gian.
6. **Security:** quyền và dữ liệu được phép tiết lộ.
7. **Non-functional behavior:** hiệu năng, độ ổn định và khả năng phục hồi.

Ví dụ, “hủy booking thành công” có thể yêu cầu trạng thái CANCELLED, ghế được trả lại, payment được hoàn theo chính sách, event cancellation được phát và người dùng nhận thông báo. Chỉ kiểm tra response HTTP 200 có thể bỏ sót các expected quan trọng.

### 4.4. Xác định expected cho trường hợp lỗi

Expected không chỉ mô tả luồng thành công. Với mỗi failure condition, cần xác định:

- Hệ thống từ chối hay thử lại?
- Trạng thái hiện tại có được giữ nguyên không?
- Có rollback side effect đã thực hiện không?
- Có tạo audit record hoặc event lỗi không?
- Client nhận mã lỗi nào?
- Có tiết lộ thông tin nhạy cảm không?

Nếu chính sách chưa rõ, ghi assumption và yêu cầu xác nhận thay vì tự chọn hành vi.

## 5. Thu thập actual result đúng cách

Actual result phải đến từ quan sát phù hợp với expected. Một nguồn có thể chứng minh một phần hành vi nhưng không chứng minh toàn bộ.

### 5.1. Response không phải lúc nào cũng là kết quả cuối

Ví dụ API trả HTTP 202 Accepted. Điều này có thể chỉ có nghĩa request đã được tiếp nhận, không có nghĩa công việc bất đồng bộ đã hoàn thành.

Để xác minh kết quả cuối, có thể cần:

- Polling status endpoint.
- Quan sát event hoàn tất.
- Kiểm tra trạng thái trong read model.
- Đối chiếu audit record.
- Chờ điều kiện với timeout đã định.

Expected cần phân biệt “được tiếp nhận” với “đã hoàn tất”.

### 5.2. Giao diện có thể chưa phản ánh trạng thái lưu

Thông báo trên UI có thể được hiển thị trước khi server commit. Một màn hình có thể dùng cache hoặc dữ liệu optimistic.

Nếu test objective là trải nghiệm người dùng, UI observation là cần thiết. Nếu objective là tính toàn vẹn dữ liệu, cần thêm bằng chứng từ API, database hoặc luồng đồng bộ tương ứng.

### 5.3. Log và trace cần được liên kết

Khi có nhiều request đồng thời, log đơn lẻ khó xác định thuộc test nào. Dùng correlation ID, request ID hoặc test run ID để liên kết:

- Request.
- Response.
- Service logs.
- Database operation.
- Event/message.
- Downstream call.

Lưu timestamp kèm timezone hoặc định dạng UTC nhất quán. Trước khi chia sẻ evidence, loại bỏ token, secret và dữ liệu cá nhân không cần thiết.

### 5.4. Quan sát phải không làm thay đổi hành vi

Một phép kiểm tra có thể gây side effect nếu nó gọi lại API, cập nhật trạng thái hoặc tiêu thụ message. Ưu tiên nguồn đọc an toàn, snapshot hoặc truy vấn chỉ đọc. Nếu cần gọi thao tác làm thay đổi trạng thái, ghi rõ trong test design và bảo đảm dữ liệu được cô lập.

## 6. Cách đối chiếu expected với actual

Không phải mọi kết quả đều được so sánh bằng phép bằng tuyệt đối. Cách đối chiếu phụ thuộc vào kiểu dữ liệu, semantics và contract.

### 6.1. So sánh chính xác

Dùng equality khi contract yêu cầu giá trị chính xác:

- Mã trạng thái.
- ID cố định của fixture.
- Boolean.
- Số lượng nguyên.
- Mã lỗi.
- Nội dung chuẩn hóa theo quy định.

Ví dụ:

~~~java
assertEquals(BookingStatus.CONFIRMED, actualStatus);
assertEquals(2, actualTicketCount);
assertEquals("PAYMENT_DECLINED", actualErrorCode);
~~~

Không dùng equality tuyệt đối cho giá trị có độ chính xác hoặc thứ tự không được contract bảo đảm.

### 6.2. So sánh theo tolerance

Với phép đo số thực, cảm biến hoặc kết quả tính toán có sai số, có thể so sánh trong tolerance:

~~~java
assertEquals(expectedRatio, actualRatio, 0.0001);
~~~

Tolerance cần có căn cứ:

- Độ chính xác của thuật toán.
- Độ phân giải của thiết bị.
- Quy tắc nghiệp vụ.
- Sai số được chấp nhận trong requirement.

Không đặt tolerance lớn chỉ để test pass. Tolerance quá rộng có thể che giấu defect.

### 6.3. So sánh tiền tệ

Tiền tệ cần xác định rõ đơn vị, scale và quy tắc rounding:

- VND có thể được biểu diễn theo đơn vị đồng nguyên.
- Một số loại tiền có đơn vị nhỏ nhất khác nhau.
- Phép tính thuế hoặc tỷ giá có thể yêu cầu làm tròn ở từng bước hoặc chỉ ở kết quả cuối.

Ví dụ dùng decimal:

~~~java
BigDecimal expected = new BigDecimal("750000.00");
BigDecimal actual = invoice.total();

assertEquals(0, expected.compareTo(actual));
~~~

`BigDecimal.equals` xét cả scale, trong khi `compareTo` so sánh giá trị số. Lựa chọn phải phù hợp contract. Nếu scale là một phần của định dạng hoặc API, hãy kiểm tra scale riêng thay vì bỏ qua.

### 6.4. So sánh thời gian

Thời gian cần làm rõ:

- Instant hay local date/time?
- Timezone nào?
- Có bao gồm đầu mút không?
- Độ chính xác là giây, mili giây hay nano giây?
- Có cho phép clock skew không?

Ví dụ, hai timestamp khác nhau 2 mili giây có thể tương đương trong một contract chỉ bảo đảm độ chính xác đến giây. Nhưng nếu hệ thống xử lý deadline hoặc thứ tự giao dịch, chênh lệch nhỏ có thể có ý nghĩa.

Không tự loại bỏ timezone hoặc truncate timestamp khi requirement cần phân biệt chúng.

### 6.5. So sánh collection

Xác định collection có yêu cầu:

- Cùng phần tử và cùng số lượng?
- Cùng thứ tự?
- Không trùng phần tử?
- Có thể có phần tử bổ sung?
- Phân trang có ổn định không?

Nếu API không cam kết thứ tự, có thể so sánh tập phần tử sau khi chuẩn hóa theo key. Nếu thứ tự ưu tiên là hành vi được yêu cầu, phải so sánh thứ tự chính xác.

### 6.6. So sánh chuỗi và payload

JSON có thể khác thứ tự thuộc tính mà vẫn cùng semantics. Hãy parse và so sánh cấu trúc nếu contract không quy định thứ tự key. Tuy nhiên, với nội dung văn bản, chữ ký số hoặc payload canonicalized, byte-level equality có thể là yêu cầu.

Không xóa khoảng trắng, field hoặc ký tự đặc biệt một cách tùy tiện. Chuẩn hóa chỉ khi test basis cho phép.

## 7. Xử lý dữ liệu không ổn định và giá trị biến đổi

Một số giá trị thay đổi giữa các lần chạy dù hành vi chính không đổi:

- UUID sinh tự động.
- Timestamp.
- Request ID.
- Thứ tự kết quả không được bảo đảm.
- Nội dung có dữ liệu cá nhân được mask.
- Thời gian xử lý phụ thuộc tải.

### 7.1. Xác định phần ổn định và phần biến đổi

Ví dụ response:

~~~json
{
  "bookingId": "bkg-7f3a",
  "status": "CONFIRMED",
  "createdAt": "2026-12-14T10:00:02.123Z",
  "requestId": "req-91a2"
}
~~~

Nếu test xác minh booking được xác nhận, expected có thể tập trung vào status và các trường nghiệp vụ bắt buộc. `bookingId`, `createdAt` và `requestId` có thể được kiểm tra theo định dạng, tính tồn tại hoặc quan hệ thay vì một giá trị cố định.

### 7.2. Không bỏ qua toàn bộ field động

Field động đôi khi chứa thông tin quan trọng:

- ID phải duy nhất.
- Timestamp phải nằm trong khoảng hợp lý.
- Request ID phải khớp giữa log và response.
- Token phải có audience và expiry phù hợp.

Kiểm tra property thay vì hardcode giá trị cụ thể:

~~~java
assertNotNull(response.bookingId());
assertTrue(response.createdAt().isAfter(testStart.minusSeconds(1)));
assertEquals(requestId, response.requestId());
~~~

### 7.3. Snapshot và golden file

Snapshot hữu ích khi output lớn và có cấu trúc ổn định. Nhưng cập nhật snapshot tự động sau mỗi lần test fail có thể hợp thức hóa defect.

Trước khi chấp nhận thay đổi snapshot:

1. Xác định phần nào thay đổi.
2. Đối chiếu với requirement hoặc contract.
3. Phân biệt thay đổi hợp lệ với dữ liệu ngẫu nhiên.
4. Xem xét các field bị loại khỏi snapshot.
5. Review diff và lưu lý do cập nhật.

Snapshot là expected result được lưu lại, không phải oracle độc lập tự động.

## 8. Kiểm tra assumption một cách có hệ thống

Assumption thường ẩn trong setup, fixture, môi trường và cách diễn giải. Hãy viết ra những điều có thể làm thay đổi kết quả.

### 8.1. Assumption về dữ liệu

Ví dụ:

- Customer luôn ACTIVE.
- Ghế A12 luôn AVAILABLE trước test.
- Coupon chưa hết hạn.
- Không có booking khác giữ cùng ghế.
- Số tiền đã ở đơn vị VND.

Cách xác minh:

- Kiểm tra trạng thái ban đầu bằng truy vấn hoặc API đọc.
- Tạo fixture cô lập cho test.
- Dùng ID riêng cho từng run.
- Kiểm tra constraint và dữ liệu liên quan.

### 8.2. Assumption về môi trường

Ví dụ:

- Test đang chạy trên đúng build.
- Feature flag có giá trị dự kiến.
- Múi giờ của service được cấu hình đúng.
- Dependency sandbox dùng đúng phiên bản.
- Credential còn hiệu lực và có đúng quyền.

Ghi nhận cấu hình môi trường, build/version, feature flag và dependency endpoint. Không ghi secret vào report.

### 8.3. Assumption về thời gian và đồng bộ

Ví dụ:

- Worker xử lý message trong 2 giây.
- Scheduler đã chạy trước khi test kiểm tra.
- Đồng hồ hệ thống không lệch.
- Read model đã cập nhật sau khi write.

Hãy dùng điều kiện đồng bộ hóa có giới hạn thay cho sleep tùy ý. Nếu SLA không quy định thời gian, cần phân biệt timeout của test harness với failure của sản phẩm.

### 8.4. Assumption về quyền và danh tính

Một test từ chối truy cập chỉ có giá trị nếu danh tính thực sự có role và permission được dự kiến. Kiểm tra:

- User ID và tenant.
- Role/permission.
- Scope của token.
- Trạng thái tài khoản.
- Ownership của resource.

Nếu token cũ hoặc session khác được dùng, actual result có thể không phản ánh điều kiện mà test định kiểm tra.

### 8.5. Ghi assumption trong test record

Một assumption cần được ghi cùng:

- Mô tả điều đang giả định.
- Lý do cần giả định.
- Mức độ ảnh hưởng nếu sai.
- Cách xác minh hoặc người chịu trách nhiệm.
- Trạng thái: chưa xác minh, đã xác minh hoặc không còn áp dụng.

Không cần ghi mọi điều hiển nhiên. Ưu tiên assumption có khả năng thay đổi expected hoặc kết luận.

## 9. Phân biệt sai lệch sản phẩm với sai lệch của test

Actual khác expected không tự động chứng minh sản phẩm có defect. Cần điều tra nguồn sai lệch.

### 9.1. Các nguồn sai lệch thường gặp

1. **Product defect:** implementation không đáp ứng requirement.
2. **Expected sai:** test basis bị hiểu nhầm hoặc expected được tính sai.
3. **Test data sai:** dữ liệu không đáp ứng tiền điều kiện.
4. **Test setup sai:** cấu hình, dependency hoặc fixture không đúng.
5. **Environment issue:** mạng, service ngoài, database hoặc tài nguyên không sẵn sàng.
6. **Timing/race:** test quan sát trước khi xử lý hoàn tất hoặc có tranh chấp.
7. **Observation sai:** chọn nhầm record, request hoặc log.
8. **Assumption sai:** một điều được coi là đúng nhưng thực tế không đúng.

### 9.2. Trình tự điều tra

- Xác nhận test đã chạy đúng version và đúng test data.
- Đọc expected và truy lại test basis.
- Kiểm tra trạng thái ban đầu.
- Liên kết request, response, log và record bằng ID.
- Kiểm tra môi trường và dependency.
- Chạy lại có kiểm soát để xác định tính lặp lại.
- Thử một test độc lập hoặc một oracle khác nếu có.
- Kết luận nguồn sai lệch với bằng chứng.

Không chạy lại vô hạn cho đến khi test pass. Một lần pass sau nhiều lần fail có thể là dấu hiệu flaky hoặc race condition, cần được ghi nhận.

### 9.3. Không sửa expected để làm test xanh

Khi actual khác expected, không cập nhật expected chỉ vì kết quả hiện tại đã thay đổi. Trước khi sửa:

- Xác nhận requirement có thay đổi không.
- Kiểm tra approval của thay đổi.
- Đánh giá ảnh hưởng đến các test và người dùng.
- Lưu lý do và nguồn của expected mới.

Nếu requirement thay đổi hợp lệ, cập nhật test basis và expected theo quy trình quản lý thay đổi. Nếu implementation sai, sửa sản phẩm hoặc ghi nhận defect.

## 10. Kết luận kết quả kiểm thử

Không phải mọi lần chạy đều chỉ có pass hoặc fail.

| Kết quả | Ý nghĩa | Ví dụ |
|---|---|---|
| PASS | Actual đáp ứng toàn bộ expected trong phạm vi test | Booking CONFIRMED, vé được phát hành đúng |
| FAIL | Có bằng chứng đáng tin cho thấy actual vi phạm expected | Booking vẫn AVAILABLE sau khi xác nhận |
| BLOCKED | Không thể thực thi hoặc kết luận do điều kiện cản trở | Payment sandbox không truy cập được |
| SKIPPED | Test được chủ động bỏ qua theo điều kiện hoặc cấu hình | Test chỉ chạy khi feature flag bật |
| INCONCLUSIVE | Có quan sát nhưng chưa đủ bằng chứng để quyết định | Response 202 nhưng không truy cập được trạng thái cuối |
| INVALID TEST/RUN | Setup, expected hoặc test procedure sai đến mức kết quả không có giá trị | Dùng nhầm tenant hoặc sai build |

### 10.1. Pass phải gắn với phạm vi

Một test pass chỉ chứng minh các expected đã kiểm tra trong điều kiện chạy đó. Nó không chứng minh toàn bộ tính năng không có defect.

Ví dụ, test xác minh API trả đúng `CONFIRMED` chưa chứng minh email đã được gửi hoặc database có transaction đúng. Báo cáo cần nêu phạm vi và các expected đã thực sự kiểm tra.

### 10.2. Fail cần chỉ ra sai lệch cụ thể

Một kết luận fail tốt ghi:

- Expected.
- Actual.
- Bằng chứng.
- Điều kiện chạy.
- Mức độ lặp lại.
- Ảnh hưởng hoặc rủi ro liên quan.

Tránh ghi “không hoạt động” mà không mô tả thao tác và kết quả quan sát được.

### 10.3. Blocked khác với fail

Nếu test không thể chạy vì môi trường không sẵn sàng, không nên kết luận sản phẩm fail. Ghi blocked, nêu điều kiện cản trở và bằng chứng. Nếu môi trường đó thuộc trách nhiệm của sản phẩm hoặc là một phần của requirement, có thể có defect riêng về môi trường/vận hành.

### 10.4. Inconclusive khác với pass

Khi bằng chứng không đủ, không chọn pass chỉ để hoàn tất báo cáo. Nêu phần đã quan sát, phần chưa xác minh và bước cần thiết để kết luận.

## 11. Ví dụ thực hành: đối chiếu kết quả đặt vé

### 11.1. Test objective và expected

Mục tiêu: khi khách xác nhận booking với payment được chấp nhận, hệ thống xác nhận booking và giữ đúng ghế.

Test basis:

- Booking ở trạng thái PENDING.
- Ghế A12 đang AVAILABLE.
- Payment provider trả kết quả APPROVED.
- Một ghế chỉ được gán cho tối đa một booking đang hiệu lực.

Expected:

1. Kết quả checkout là CONFIRMED.
2. Booking được lưu ở trạng thái CONFIRMED.
3. Ghế A12 được giữ cho booking đó.
4. Không có booking khác cùng giữ ghế A12.
5. Event BookingConfirmed được phát đúng một lần theo contract.

Assumptions cần kiểm tra:

- Fixture không có booking khác giữ A12.
- Payment stub trả đúng response và không tạo side effect ngoài.
- Read model được cập nhật trong giới hạn chờ.

### 11.2. Actual observations

Sau khi thực thi:

| Quan sát | Actual |
|---|---|
| HTTP response | 200 |
| Checkout result | CONFIRMED |
| Booking record | CONFIRMED |
| Seat record | AVAILABLE |
| Event count | 1 BookingConfirmed |

### 11.3. Phân tích sai lệch

Ba quan sát đầu có vẻ đáp ứng expected, nhưng seat record vẫn AVAILABLE. Đây là sai lệch có ý nghĩa vì bất biến “một ghế không được cấp cho hai booking” có thể bị vi phạm.

Trước khi kết luận:

1. Xác nhận truy vấn đang đọc đúng seat ID, trip ID và tenant.
2. Kiểm tra trạng thái ghế được cập nhật ở bảng/aggregate nào theo thiết kế.
3. Xác minh read model có eventual consistency và đã hết thời gian chờ chưa.
4. Kiểm tra transaction hoặc event handler cập nhật ghế.
5. Kiểm tra có booking khác hoặc fixture khác tác động đến dữ liệu không.

Nếu sau khi xác minh đúng nguồn dữ liệu và điều kiện đồng bộ mà ghế vẫn AVAILABLE, có cơ sở ghi nhận defect. Nếu truy vấn đọc nhầm read model hoặc chưa chờ đồng bộ, test có thể inconclusive hoặc setup/observation cần sửa.

### 11.4. Kết luận có thể ghi

“Test FAIL: API trả CONFIRMED và booking record đã được lưu CONFIRMED, nhưng seat A12 vẫn ở trạng thái AVAILABLE sau thời hạn đồng bộ theo contract. Đã xác minh truy vấn dùng đúng trip/seat/tenant và không có booking khác tác động. Evidence gồm request ID, booking ID, seat ID, timestamp và record snapshot. Cần điều tra transaction cập nhật inventory hoặc event handler.”

Kết luận này phân biệt rõ các phần đã đúng, phần sai và bằng chứng hỗ trợ.

## 12. Ghi nhận bằng chứng để có thể tái hiện

Bằng chứng nên đủ để người khác hiểu và xác minh kết luận.

### 12.1. Thông tin tối thiểu

- Test case ID và tên test.
- Build/version/commit được kiểm tra.
- Environment và cấu hình liên quan.
- Test data ID và trạng thái ban đầu.
- Steps hoặc request đã thực hiện.
- Expected result.
- Actual result.
- Timestamp và timezone.
- Correlation/request ID.
- Log, response, screenshot hoặc snapshot cần thiết.
- Kết luận và giới hạn còn lại.

### 12.2. Bằng chứng phải có nguồn và thời điểm

Một ảnh chụp màn hình không có timestamp hoặc ID có thể khó liên kết với request. Một log không có correlation ID có thể thuộc lần chạy khác. Ghi rõ nguồn dữ liệu và thời điểm thu thập.

### 12.3. Bảo vệ dữ liệu

- Che token, password, API key và secret.
- Chỉ giữ thông tin cá nhân cần thiết.
- Dùng dữ liệu tổng hợp hoặc đã mask khi phù hợp.
- Giới hạn quyền truy cập evidence.
- Tuân thủ thời hạn lưu trữ và chính sách của tổ chức.

Evidence hữu ích không cần chứa toàn bộ dữ liệu hệ thống. Chỉ thu thập phần đủ để tái hiện và chứng minh sai lệch.

## 13. Những lỗi thường gặp khi đối chiếu kết quả

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Expected lấy từ implementation hiện tại | Test có thể hợp thức hóa defect | Dựa trên requirement hoặc oracle độc lập |
| Chỉ kiểm tra HTTP status | Bỏ sót trạng thái và side effect | Kiểm tra các kết quả thuộc contract |
| Coi 202 là hoàn tất | Kết luận trước khi xử lý async xong | Theo dõi trạng thái cuối |
| So sánh số thực tuyệt đối | False failure do precision | Dùng tolerance có căn cứ |
| Tolerance quá rộng | Che giấu sai lệch | Gắn tolerance với requirement/độ chính xác |
| Bỏ qua timezone | So sánh thời gian sai | Xác định instant, zone và precision |
| Bỏ qua thứ tự collection | Bỏ sót defect về ordering | Kiểm tra theo contract |
| Coi mọi field động là không quan trọng | Bỏ qua ID/timestamp có ý nghĩa | Kiểm tra property và quan hệ |
| Sửa expected để test pass | Che giấu thay đổi hoặc defect | Xác minh test basis và quy trình thay đổi |
| Bỏ qua assumption | Kết luận dựa trên tiền đề sai | Ghi và xác minh assumption trọng yếu |
| Chạy lại đến khi pass | Che giấu flaky/race | Lưu từng lần chạy và điều tra nguyên nhân |
| Chọn pass khi evidence thiếu | Đánh giá quá mức chất lượng | Dùng inconclusive/blocked đúng nghĩa |
| Evidence không có ID hoặc thời gian | Khó liên kết và tái hiện | Lưu correlation ID, timestamp và version |

## 14. Bài tập thực hành

### Bài 1 – Phân biệt expected và actual

Một API được yêu cầu trả trạng thái `CONFIRMED` khi payment approved. Test nhận `PENDING`. Hãy xác định expected, actual và điều cần kiểm tra tiếp.

**Đáp án gợi ý:** Expected là CONFIRMED theo contract; actual là PENDING. Kiểm tra payment response, state transition, request ID, dữ liệu ban đầu và liệu response có mô tả trạng thái tạm thời hay không.

### Bài 2 – Expected có căn cứ không?

Requirement chỉ ghi “phản hồi nhanh”, tester tự đặt ngưỡng 100 ms rồi báo fail ở 150 ms. Vấn đề là gì?

**Đáp án:** Expected chưa có căn cứ được phê duyệt. Cần làm rõ ngưỡng, tải, percentile, môi trường và cách đo trước khi kết luận.

### Bài 3 – So sánh tiền tệ

Expected là `100.00`, actual là `100.0`. Hai giá trị có nhất thiết khác nhau không?

**Đáp án:** Không nhất thiết. Cần xác định contract có yêu cầu scale/format hay chỉ yêu cầu giá trị số. Với BigDecimal, `equals` và `compareTo` có semantics khác nhau.

### Bài 4 – Xử lý timestamp

Expected là `10:00 UTC`, actual hiển thị `17:00` tại múi giờ UTC+7. Có thể kết luận sai không?

**Đáp án:** Chưa. Cần chuyển về cùng instant/timezone và xác minh contract về cách hiển thị.

### Bài 5 – Kiểm tra assumption

Test cho rằng danh sách ghế luôn được trả theo thứ tự tăng dần nhưng API không cam kết ordering. Điều gì cần sửa?

**Đáp án:** Assumption không có căn cứ. Nếu thứ tự không thuộc contract, so sánh theo tập phần tử/key; nếu cần ordering, yêu cầu phải được đặc tả.

### Bài 6 – Phân loại kết quả

Test gửi request thành công nhưng payment sandbox đang downtime, nên không thể xác minh kết quả cuối. Nên báo pass, fail hay blocked?

**Đáp án:** Blocked nếu dependency downtime ngăn thực thi; inconclusive nếu đã có một phần observation nhưng chưa đủ bằng chứng. Ghi rõ nguyên nhân và phạm vi.

### Bài 7 – Điều tra sai lệch

UI hiển thị booking CONFIRMED nhưng database vẫn PENDING. Hãy nêu các giả thuyết cần kiểm tra.

**Gợi ý:** UI cache/optimistic update, đọc nhầm database/tenant, transaction chưa commit, eventual consistency, event handler lỗi hoặc UI hiển thị dữ liệu cũ.

### Bài 8 – Expected thay đổi

Requirement thay đổi quy tắc phí giao hàng sau khi test đã được viết. Có nên đổi expected ngay để suite pass?

**Đáp án:** Chỉ cập nhật sau khi xác nhận requirement change đã được phê duyệt, đánh giá tác động và cập nhật test basis. Không thay expected chỉ dựa trên actual mới.

### Bài 9 – Viết kết luận có bằng chứng

Một test nhận HTTP 200, booking record CONFIRMED nhưng event count bằng 0 trong khi contract yêu cầu phát một event. Hãy viết kết luận.

**Gợi ý:** Nêu expected event count là 1, actual là 0; đính kèm booking/request/correlation ID, timestamp và nguồn kiểm tra event. Xác minh event broker/read model và thời gian đồng bộ trước khi kết luận defect.

## 15. Checklist đối chiếu kết quả

- [ ] Expected có nguồn từ requirement, business rule, contract hoặc oracle đáng tin.
- [ ] Test objective và phạm vi expected được xác định.
- [ ] Actual được thu thập từ nguồn phù hợp với hành vi cần kiểm tra.
- [ ] Observation và evidence được phân biệt rõ.
- [ ] Đã kiểm tra trạng thái ban đầu và dữ liệu test.
- [ ] Các assumption quan trọng được ghi và xác minh.
- [ ] Đã đối chiếu functional result, state và side effect cần thiết.
- [ ] Precision, rounding, timezone và ordering được xử lý theo contract.
- [ ] Giá trị động được kiểm tra bằng property phù hợp, không hardcode tùy tiện.
- [ ] Không sửa expected chỉ để khớp actual.
- [ ] Đã xem xét environment, build, feature flag và dependency.
- [ ] Kết quả được phân loại pass/fail/blocked/skipped/inconclusive/invalid đúng nghĩa.
- [ ] Failure có expected, actual, evidence và điều kiện tái hiện.
- [ ] Evidence có timestamp, version và correlation ID phù hợp.
- [ ] Secret và dữ liệu cá nhân được bảo vệ.
- [ ] Kết luận nêu rõ giới hạn và phần chưa xác minh.

## 16. Ghi nhớ

**Đối chiếu kết quả kiểm thử là so sánh actual result với expected result có căn cứ, trong những điều kiện và assumption đã được xác định.** Expected phải đến từ requirement, business rule, contract hoặc oracle đáng tin. Actual phải được quan sát từ nguồn phù hợp. Log, screenshot hay response chỉ là evidence cho một phần hành vi, không mặc nhiên chứng minh toàn bộ luồng đã hoàn tất.

Khi so sánh, cần xét semantics của dữ liệu: equality, tolerance, rounding, timezone, ordering và giá trị biến đổi. Hãy kiểm tra assumption về dữ liệu, môi trường, thời gian, quyền và dependency; phân biệt defect của sản phẩm với lỗi test, setup hoặc observation. Không sửa expected để làm test xanh và không kết luận pass khi bằng chứng chưa đủ.

Một kết luận tốt nêu rõ expected, actual, sai lệch, bằng chứng, điều kiện chạy và giới hạn. Khi chưa thể kết luận, hãy dùng blocked hoặc inconclusive đúng nghĩa. Kết quả kiểm thử chỉ đáng tin khi người khác có thể hiểu căn cứ, xác minh bằng chứng và tái hiện điều kiện đã tạo ra kết quả đó.
