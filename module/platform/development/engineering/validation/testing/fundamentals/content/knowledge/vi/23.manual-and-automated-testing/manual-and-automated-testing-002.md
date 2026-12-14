# Phân biệt tự động thực hiện thao tác với tự động đưa ra kết luận

## 1. Script chạy hết chưa có nghĩa hệ thống đã đúng

Một nhóm kiểm thử tự động luồng đặt phòng họp. Browser automation mở trang, đăng nhập, chọn ROOM-A, nhập thời gian, nhấn nút Xác nhận và chờ trang tải xong. Script kết thúc với mã thoát 0. Pipeline hiển thị màu xanh.

Nhưng test không kiểm tra booking có được tạo hay không. Nút Xác nhận có thể đã gửi request thất bại; giao diện vẫn có thể hiển thị trang tiếp theo. Script chỉ tự động thực hiện thao tác và chờ một điều kiện kỹ thuật, chưa tự động đưa ra kết luận về hành vi nghiệp vụ.

Một test khác gửi API request, nhận HTTP 201 và đánh dấu Pass. Tuy nhiên, contract còn yêu cầu response có booking ID, trạng thái Confirmed và record phải được lưu. Nếu chỉ kiểm tra status code, test vẫn có thể Pass khi dữ liệu hoặc trạng thái sai.

Để hiểu đúng kết quả kiểm thử, cần phân biệt bốn hoạt động:

1. **Thực hiện (execution):** tự động hoặc thủ công kích hoạt hành vi cần kiểm tra.
2. **Quan sát (observation):** thu thập response, state, event, log, metric hoặc giao diện.
3. **Đánh giá (evaluation):** đối chiếu observation với expected result và oracle.
4. **Kết luận (decision):** xác định Pass, Fail, Blocked, Inconclusive hoặc cần điều tra thêm.

Tự động hóa thao tác không đồng nghĩa với tự động hóa quan sát; tự động hóa quan sát cũng không tự động tạo ra đánh giá đúng. Muốn máy đưa ra kết luận đáng tin, nhóm phải cung cấp oracle, assertion, ngưỡng và quy tắc phân loại rõ ràng.

Trong chương **Thủ công và tự động** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này giúp bạn phân biệt các lớp tự động hóa, nhận diện test chỉ chạy thao tác mà chưa kiểm chứng hành vi, và thiết kế quy trình kết hợp máy với con người để đưa ra quyết định chất lượng có căn cứ.

Sau bài học, bạn có thể:

1. Phân biệt tự động thực hiện thao tác, thu thập observation, đánh giá và ra quyết định.
2. Giải thích vì sao script chạy thành công hoặc pipeline xanh chưa đủ chứng minh sản phẩm đúng.
3. Xác định oracle, expected result và assertion cần thiết cho một kết luận tự động.
4. Phân loại kết quả Pass, Fail, Blocked, Inconclusive và Infrastructure Error.
5. Thiết kế test tự động có điểm quan sát và assertion đúng phạm vi.
6. Nhận diện false pass, assertion yếu, test flaky và điều kiện chờ sai.
7. Chọn phần việc phù hợp cho tự động hóa, kiểm thử thủ công hoặc quy trình hybrid.
8. Tổ chức review và triage của con người đối với kết quả tự động.
9. Đánh giá coverage và rủi ro còn lại thay vì chỉ nhìn số test xanh.
10. Viết báo cáo cho biết điều gì đã được thực thi, quan sát, đánh giá và chưa được xác minh.

**Tình huống xuyên suốt (giả định học tập):** hệ thống đặt phòng có web UI, Booking API, database, message queue, Calendar Provider và Notification Worker. Các quy tắc, ID và ngưỡng trong bài là ví dụ giảng dạy; dự án thực tế phải dùng requirement, contract và tiêu chí đã được phê duyệt.

## 2. Bốn lớp của một hoạt động kiểm thử

### 2.1. Execution — thực hiện thao tác

Execution là việc kích hoạt hành vi:

- Click nút trên giao diện.
- Gửi API request.
- Chạy SQL hoặc truy vấn dữ liệu test.
- Gửi message vào queue.
- Khởi động service hoặc worker.
- Tạo dữ liệu fixture.
- Điều khiển đồng hồ giả lập.
- Chạy workload hoặc fault simulation trong môi trường được phép.

Automation framework có thể thực hiện các bước này nhanh và lặp lại được. Nhưng việc click thành công chỉ chứng minh thao tác click đã được gửi tới browser; nó không chứng minh hệ thống đã xử lý đúng.

### 2.2. Observation — quan sát kết quả

Observation là dữ liệu thu thập sau hoặc trong khi thực hiện:

- DOM hoặc nội dung UI.
- HTTP status và response body.
- Record database.
- Message queue state.
- Trace span.
- Log và audit event.
- Metric như latency hoặc error rate.
- File được tạo hoặc tải xuống.
- Trạng thái bên ngoài như Calendar event.

Máy có thể tự thu thập observation. Tuy nhiên, dữ liệu quan sát có thể thiếu, sai nguồn, đến quá sớm hoặc không liên quan đến claim.

### 2.3. Evaluation — đánh giá observation

Evaluation so sánh observation với expected và oracle:

- Status code có đúng API contract không?
- Booking state có đúng business rule không?
- Không có record duplicate không?
- p95 có nằm trong ngưỡng đã duyệt không?
- Viewer có bị từ chối truy cập tenant khác không?
- Event có được xử lý trong thời hạn cam kết không?

Evaluation có thể được tự động hóa bằng assertion, schema validator, invariant checker, threshold hoặc rule engine. Nhưng quy tắc đánh giá phải được xác định trước và có nguồn đáng tin.

### 2.4. Decision — kết luận

Decision phân loại kết quả và xác định hành động tiếp:

- Pass: bằng chứng đáp ứng tiêu chí trong phạm vi test.
- Fail: có bằng chứng cho thấy tiêu chí bị vi phạm.
- Blocked: không thể thực thi vì thiếu điều kiện hoặc dependency.
- Inconclusive: observation chưa đủ để kết luận.
- Infrastructure Error: công cụ hoặc môi trường gặp lỗi làm mất tính hợp lệ của run.

Một pipeline có thể tự động gán status, nhưng các trường hợp mơ hồ, defect nghiêm trọng, test flaky hoặc oracle tranh chấp thường cần con người triage.

### 2.5. Mô hình tổng thể

~~~mermaid
flowchart LR
    A["Test basis / risk"] --> B["Execution"]
    B --> C["Observation"]
    C --> D["Evaluation: oracle + assertion"]
    D --> E{"Decision"}
    E -->|"Pass / Fail"| F["Kết quả có bằng chứng"]
    E -->|"Blocked / Inconclusive"| G["Triage / thu thập thêm"]
    G --> B
    F --> H["Báo cáo và quyết định release"]
~~~

Một hệ thống test tự động đáng tin cần đủ cả bốn lớp. Nếu thiếu evaluation, nó chỉ là robot thao tác và ghi nhận. Nếu thiếu observation, assertion không có nguồn dữ liệu. Nếu thiếu decision policy, kết quả khó được dùng nhất quán.

## 3. Phân biệt các mức tự động hóa

### 3.1. Tự động hóa thao tác (action automation)

Máy thực hiện bước thay cho con người:

- Browser click, type, select.
- API client gửi request.
- Script tạo dữ liệu.
- Công cụ khởi động container.
- Load generator tạo traffic.
- Test runner gọi function.

Ví dụ:

~~~typescript
await page.getByLabel("Room").selectOption("ROOM-A");
await page.getByLabel("Start time").fill("09:00");
await page.getByLabel("End time").fill("10:00");
await page.getByRole("button", { name: "Confirm" }).click();
~~~

Đoạn code cho biết browser automation đã thực hiện các thao tác. Nó chưa chứng minh booking được xác nhận.

### 3.2. Tự động hóa quan sát (observation automation)

Máy thu thập trạng thái sau thao tác:

~~~typescript
const statusText = await page.getByTestId("booking-status").textContent();
const response = await api.getBooking(bookingId);
const saved = await repository.findById(bookingId);
~~~

Quan sát cần đúng nguồn và đúng thời điểm. Ví dụ UI có thể hiển thị cache cũ; API response có thể báo đã nhận request nhưng chưa xác nhận persistence.

### 3.3. Tự động hóa đánh giá (evaluation automation)

Máy so sánh observation với oracle:

~~~typescript
expect(statusText).toContain("Confirmed");
expect(response.status).toBe(200);
expect(saved.status).toBe("Confirmed");
~~~

Các assertion phải phản ánh đúng test basis. Nếu chỉ kiểm tra text UI trong khi claim là dữ liệu đã commit, evaluation chưa đủ.

### 3.4. Tự động hóa quyết định (decision automation)

Hệ thống có thể tổng hợp nhiều assertion và quy tắc:

- Tất cả assertion bắt buộc Pass thì test case Pass.
- Assertion quan trọng Fail thì test case Fail.
- Precondition không đáp ứng thì Blocked.
- Timeout quan sát trong khi dependency không phản hồi thì cần phân loại theo contract.
- Run không có kết quả hợp lệ thì Inconclusive hoặc Infrastructure Error.

Decision policy phải tránh biến mọi lỗi công cụ thành defect sản phẩm hoặc biến mọi timeout thành Pass sau retry.

### 3.5. Bảng phân biệt

| Lớp | Câu hỏi | Ví dụ đầu ra | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| Execution | Đã làm thao tác gì? | Click, request, command, workload | Hành vi đúng |
| Observation | Đã nhìn thấy gì? | Response, DOM, DB state, trace | Observation đáp ứng expected |
| Evaluation | Actual có thỏa oracle? | Assertion Pass/Fail | Rủi ro ngoài phạm vi |
| Decision | Run được phân loại thế nào? | Pass, Fail, Blocked, Inconclusive | Release chắc chắn an toàn |

Một test có thể tự động hóa cả bốn lớp. Một test khác chỉ tự động hóa execution và observation, còn evaluation cần reviewer. Tên “automated test” không cho biết mức tự động hóa thực tế.

## 4. Ví dụ: pipeline xanh nhưng hành vi chưa được kiểm chứng

### 4.1. Script chỉ thực hiện thao tác

~~~typescript
test("create booking", async ({ page }) => {
  await page.goto("/bookings/new");
  await page.getByLabel("Room").selectOption("ROOM-A");
  await page.getByLabel("Start").fill("09:00");
  await page.getByLabel("End").fill("10:00");
  await page.getByRole("button", { name: "Confirm" }).click();
});
~~~

Test runner có thể báo Pass nếu không có exception từ các lệnh automation. Nhưng script chưa kiểm tra:

- Response có thành công không.
- Booking ID có được tạo không.
- Trạng thái có Confirmed không.
- Record có tồn tại không.
- Event có được phát không.
- Có duplicate hay side effect sai không.

### 4.2. Thêm observation

~~~typescript
const confirmation = page.getByTestId("booking-confirmation");
await expect(confirmation).toBeVisible();

const bookingId = await page.getByTestId("booking-id").textContent();
~~~

Bây giờ test đã quan sát UI và lấy booking ID. Nhưng nếu test chỉ kiểm tra confirmation visible, nó vẫn chưa chứng minh toàn bộ claim về persistence hoặc integration.

### 4.3. Thêm evaluation đúng phạm vi

~~~typescript
await expect(confirmation).toHaveText("Booking confirmed");

const saved = await repository.findById(bookingId!);
expect(saved).toMatchObject({
  roomId: "ROOM-A",
  status: "Confirmed"
});
~~~

Nếu test objective bao gồm việc booking được lưu, assertion persistence bổ sung bằng chứng. Nếu test chỉ kiểm tra UI behavior, truy vấn database có thể là chi tiết không cần thiết.

### 4.4. Ghi rõ giới hạn

Ngay cả khi các assertion trên Pass, test chưa tự chứng minh:

- Calendar Provider đã nhận event.
- Notification đã được gửi.
- Luồng hoạt động ở mọi browser.
- Không có race condition dưới tải cao.
- Backup/restore giữ dữ liệu.

Kết luận chỉ nên nói booking đã được tạo và lưu theo các điểm quan sát trong run.

## 5. Oracle quyết định máy có thể kết luận điều gì

### 5.1. Oracle là căn cứ đánh giá

Oracle xác định actual đúng hay sai. Nguồn oracle có thể là:

- Requirement và acceptance criteria.
- API/event contract.
- Business rule.
- State transition model.
- Invariant.
- Approved example.
- Công thức độc lập.
- Threshold đã được duyệt.
- Reference implementation đáng tin cậy.

Không có oracle rõ, máy có thể thu thập dữ liệu nhưng không biết dữ liệu đó có đúng hay không.

### 5.2. Expected phải độc lập với actual

Sai lầm thường gặp là lấy actual làm expected:

~~~typescript
const actual = await calculateFee(order);
const expected = await calculateFee(order);
expect(actual).toBe(expected);
~~~

Hai phía dùng cùng implementation nên cùng sai vẫn có thể Pass.

Expected cần được xác định độc lập, ví dụ từ công thức đã duyệt hoặc test data có kết quả chuẩn.

### 5.3. Oracle có thể là quy tắc, không chỉ giá trị cố định

Ví dụ invariant:

> Không có hai booking Confirmed chồng lấn trong cùng phòng.

Automation có thể đọc tập booking và kiểm tra mọi cặp theo quy tắc overlap đã duyệt. Đây là đánh giá dựa trên thuộc tính thay vì một output đơn lẻ.

### 5.4. Oracle mơ hồ cần người làm rõ

Nếu requirement nói “phải hủy kịp thời” mà không có giới hạn thời gian, automation không thể tự chọn 120 phút làm expected. Người có thẩm quyền cần xác nhận quy tắc. Trong lúc chưa rõ, kết quả phù hợp có thể là Inconclusive hoặc Blocked theo quy trình.

### 5.5. Không dùng AI hoặc heuristic như oracle mặc định

Một mô hình hoặc heuristic có thể hỗ trợ phân loại log, gợi ý anomaly hoặc tóm tắt kết quả. Nhưng nếu nó quyết định Pass/Fail, cần định nghĩa:

- Tiêu chí đánh giá.
- Độ chính xác và giới hạn.
- Cách xử lý kết quả không chắc chắn.
- Cơ chế review.
- Phiên bản mô hình/rule.
- Evidence có thể kiểm tra lại.

Không để một nhận định sinh tự động thay thế expected đã được phê duyệt trong kiểm thử quan trọng.

## 6. Thiết kế assertion cho từng loại observation

### 6.1. UI observation

Có thể kiểm tra:

- Thành phần hiển thị.
- Nội dung và trạng thái.
- Control được bật/tắt.
- Điều hướng.
- Accessibility attribute.
- Dữ liệu được hiển thị theo role.

Ví dụ:

~~~typescript
await expect(page.getByTestId("booking-status"))
  .toHaveText("Confirmed");
~~~

Chỉ kiểm tra UI khi UI thuộc phạm vi claim. Text “Confirmed” không tự chứng minh database commit.

### 6.2. API observation

Kiểm tra:

- HTTP status.
- Schema/version.
- Error code.
- Field bắt buộc.
- Resource ID.
- Authorization behavior.
- Response headers nếu thuộc contract.

~~~typescript
expect(response.status).toBe(409);
expect(response.body.code).toBe("ROOM_TIME_CONFLICT");
~~~

Không dùng status code đơn lẻ để suy rộng sang persistence hoặc side effect.

### 6.3. Database observation

Nếu claim bao gồm persistence, kiểm tra:

- Record tồn tại.
- Field và trạng thái đúng.
- Quan hệ và foreign key hợp lệ.
- Không tạo duplicate.
- Transaction và invariant được giữ.

~~~typescript
const rows = await repository.findConfirmedByRoom("ROOM-A");
expect(rows).toHaveLength(1);
~~~

Điểm quan sát cần phù hợp với test level. Unit test có thể dùng Fake repository; integration test cần xác minh kho dữ liệu thực trong môi trường test.

### 6.4. Event và message observation

Kiểm tra:

- Event type và version.
- Aggregate/entity ID.
- Correlation ID.
- Payload theo schema.
- Delivery/ack semantics.
- Retry và duplicate handling.

Không kết luận consumer đã xử lý chỉ vì producer publish thành công.

### 6.5. Metric observation

Đối với performance hoặc reliability:

- Xác định metric và đơn vị.
- Xác định cửa sổ đo.
- Xác định workload.
- Định nghĩa percentile hoặc aggregation.
- Định nghĩa ngưỡng.
- Xử lý warm-up, retry và lỗi.
- Ghi môi trường và số lượng mẫu.

Một số trung bình không đủ để kết luận p95 đạt yêu cầu.

## 7. Phân loại kết quả tự động

### 7.1. Pass

Pass nghĩa là tất cả assertion bắt buộc trong test case đã được đánh giá và thỏa expected trong phạm vi xác định.

Pass không có nghĩa sản phẩm không còn defect. Nó chỉ hỗ trợ claim đã được kiểm tra.

### 7.2. Fail

Fail nghĩa là có observation hợp lệ cho thấy một hoặc nhiều tiêu chí không được đáp ứng.

Ví dụ:

- Expected 409 nhưng actual 201.
- Expected không tạo record nhưng database có record mới.
- Expected một notification nhưng có hai.
- p95 vượt threshold theo cách đo đã định.

Cần giữ evidence, input, build và oracle để điều tra.

### 7.3. Blocked

Blocked khi test không thể bắt đầu hoặc tiếp tục do thiếu điều kiện:

- Environment không khả dụng.
- Tài khoản không được cấp.
- Test data chưa chuẩn bị.
- Dependency cần thiết chưa sẵn sàng.
- Precondition không thể thiết lập.

Blocked không đồng nghĩa Pass hoặc Fail sản phẩm.

### 7.4. Inconclusive

Inconclusive khi đã thực thi hoặc thu thập dữ liệu nhưng không đủ căn cứ để kết luận:

- Observation không đầy đủ.
- Oracle mơ hồ.
- Async operation chưa đạt trạng thái có thể đánh giá trong giới hạn cho phép.
- Nguồn dữ liệu mâu thuẫn.
- Kết quả đo không hợp lệ.

Không ép Inconclusive thành Pass để làm pipeline xanh.

### 7.5. Infrastructure Error

Infrastructure Error xảy ra khi công cụ hoặc môi trường kiểm thử lỗi:

- Browser driver crash.
- Runner mất kết nối.
- Agent hết tài nguyên.
- Test report bị hỏng.
- Secret/config không được cấp đúng.

Cần phân biệt lỗi hạ tầng với defect sản phẩm, đồng thời không bỏ qua nếu hạ tầng lỗi lặp lại làm giảm độ tin cậy của test suite.

### 7.6. Bảng quyết định

| Tình huống | Phân loại phù hợp | Hành động |
| --- | --- | --- |
| Assertion hợp lệ và đạt expected | Pass | Lưu result/evidence |
| Assertion hợp lệ và vi phạm expected | Fail | Triage defect |
| Không có precondition để chạy | Blocked | Khôi phục điều kiện |
| Có dữ liệu nhưng oracle chưa rõ | Inconclusive | Làm rõ test basis |
| Runner crash trước khi đánh giá | Infrastructure Error | Điều tra test infrastructure |
| Timeout vượt SLA theo contract | Fail hoặc phân loại theo policy | Giữ trace và xác minh |

## 8. Tự động hóa thao tác nhưng để con người đánh giá

### 8.1. Khi nào phù hợp?

Một số hoạt động có thể tự động thực hiện và thu thập dữ liệu, nhưng đánh giá cuối cần chuyên gia:

- Usability testing.
- Exploratory testing.
- Đánh giá nội dung và ngôn ngữ.
- Đánh giá accessibility có yếu tố trải nghiệm.
- Phân tích anomaly chưa có threshold.
- Triage defect với nhiều giả thuyết.
- Review yêu cầu mơ hồ.
- Kiểm tra visual có dung sai phụ thuộc ngữ cảnh.

Ví dụ automation ghi video thao tác và thu console/network log. Tester xem lại để đánh giá liệu người dùng có hiểu thông báo lỗi hay không. Máy hỗ trợ bằng chứng; người đánh giá áp dụng rubric.

### 8.2. Dùng rubric thay cho cảm tính

Nếu cần con người đánh giá, xác định tiêu chí:

- Nhiệm vụ có hoàn thành không?
- Người tham gia có cần trợ giúp không?
- Lỗi nào xảy ra?
- Thời gian hoàn thành đo từ đâu?
- Mức độ nghiêm trọng được phân loại thế nào?
- Có bao nhiêu người và bối cảnh nào?
- Cách ghi nhận ý kiến được chuẩn hóa ra sao?

Rubric giúp nhiều reviewer đánh giá nhất quán hơn. Nó không biến mọi đánh giá chủ quan thành phép đo tuyệt đối.

### 8.3. Human-in-the-loop

Quy trình có thể là:

1. Automation thực hiện thao tác.
2. Automation thu thập screenshot, trace, log và metric.
3. Rule-based check đánh giá phần có oracle rõ.
4. Hệ thống đánh dấu trường hợp cần review.
5. Reviewer xem evidence và đưa ra kết luận.
6. Decision được lưu cùng người đánh giá, thời điểm và rationale.

### 8.4. Phân biệt reviewer với người sửa expected

Reviewer không nên sửa expected chỉ để phù hợp actual. Nếu phát hiện requirement sai hoặc thiếu, cần đi qua quy trình change/clarification và version hóa test basis.

## 9. Chọn phần việc nên tự động hóa

### 9.1. Phù hợp để tự động hóa cao

- Regression có input/output rõ.
- API contract validation.
- Business rule deterministic.
- State transition có oracle.
- Data integrity và invariant.
- Authorization matrix.
- Repeated smoke checks.
- Load generation và metric collection.
- Migration checks có expected schema/data.

### 9.2. Phù hợp với automation hỗ trợ

- Exploratory testing.
- Visual comparison có dung sai.
- Usability observation.
- Accessibility review.
- Triage log và anomaly.
- Scenario có oracle chưa hoàn toàn định lượng.
- Test phụ thuộc dữ liệu hoặc provider không ổn định.

Automation có thể chuẩn bị dữ liệu, chạy thao tác, ghi evidence và gợi ý khu vực cần chú ý. Người kiểm thử vẫn chịu trách nhiệm đánh giá trong phạm vi cần phán đoán.

### 9.3. Cần người quyết định hoặc phê duyệt

- Chấp nhận rủi ro release.
- Chấp nhận deviation so với yêu cầu.
- Diễn giải yêu cầu mâu thuẫn.
- Đánh giá tác động người dùng.
- Xác nhận root cause khi evidence chưa đủ.
- Quyết định xử lý security/privacy incident.
- Phê duyệt thay đổi oracle.

### 9.4. Bảng lựa chọn

| Đặc điểm công việc | Hướng tiếp cận gợi ý | Lý do |
| --- | --- | --- |
| Lặp lại, deterministic, oracle rõ | Automation execution + evaluation | Kết quả ổn định, tái sử dụng |
| Thao tác lặp lại nhưng đánh giá chủ quan | Automation execution/observation + human review | Máy giảm công sức, người áp dụng phán đoán |
| Hành vi mới, yêu cầu chưa rõ | Exploratory/manual + tooling | Cần học và hình thành test idea |
| Nhiều dữ liệu, kiểm tra invariant | Automation + rule/oracle | Máy kiểm tra khối lượng lớn |
| Quyết định rủi ro release | Tổng hợp tự động + owner approval | Cần cân nhắc rủi ro và trách nhiệm |

## 10. Những dấu hiệu false pass trong automation

### 10.1. Không có assertion

Test chỉ gọi hàm hoặc click UI. Nếu không có assertion, framework có thể xem test thành công khi không có exception.

Cách xử lý: mỗi test cần claim và assertion phù hợp, hoặc phải được phân loại là script hỗ trợ/thu thập evidence chứ không tuyên bố đã kiểm chứng hành vi.

### 10.2. Assertion quá yếu

Ví dụ:

~~~typescript
expect(response).toBeTruthy();
expect(items.length).toBeGreaterThan(0);
~~~

Các assertion này có thể Pass khi response sai hoặc danh sách chứa record không liên quan. Cần xác minh field, ID, state và điều kiện nghiệp vụ quan trọng.

### 10.3. Kiểm tra sai điểm quan sát

UI hiển thị thành công nhưng DB không commit; producer log ghi publish nhưng consumer chưa xử lý; API trả 202 nhưng job còn Pending. Chọn điểm quan sát theo claim, không chọn nơi thuận tiện nhất.

### 10.4. Chờ điều kiện kỹ thuật thay cho điều kiện nghiệp vụ

Chờ URL đổi hoặc spinner biến mất không chứng minh booking đã Confirmed. Chờ đúng trạng thái nghiệp vụ hoặc event theo contract.

### 10.5. Expected lấy từ actual

Không tạo expected bằng cách gọi lại chính function đang kiểm tra hoặc đọc cùng giá trị từ cùng nguồn mà không có oracle độc lập.

### 10.6. Bỏ qua assertion bất đồng bộ

Promise assertion không được await hoặc polling không được kiểm tra kết quả cuối có thể khiến test Pass trước khi kiểm chứng hoàn tất.

### 10.7. Retry đến khi Pass

Retry có thể che flaky behavior hoặc lỗi thật. Lưu tất cả attempt và áp dụng policy phân loại rõ ràng.

## 11. Độ tin cậy của kết quả tự động

### 11.1. Deterministic test

Test deterministic cho cùng input và điều kiện sẽ có kết quả nhất quán. Để đạt điều này:

- Cô lập test data.
- Kiểm soát clock/random seed.
- Không phụ thuộc thứ tự test.
- Mock/stub đúng boundary.
- Quản lý external dependency.
- Dùng timeout có căn cứ.
- Cleanup đúng cách.

### 11.2. Flaky test

Flaky test có thể Pass hoặc Fail khi điều kiện không đổi do timing, concurrency, dữ liệu dùng chung, môi trường hoặc dependency.

Không nên bỏ qua flaky test bằng retry vô hạn. Theo dõi tỷ lệ flaky, nguyên nhân, thời điểm, build và ảnh hưởng đến tín hiệu release.

### 11.3. Test double có thể tạo cảm giác đúng giả

Stub hoặc Mock có thể khiến test kiểm tra logic nội bộ nhưng bỏ qua tích hợp thật. Fake có thể khác behavior của database hoặc provider. Hãy ghi rõ boundary được thay thế và bổ sung integration test ở nơi cần xác minh contract.

### 11.4. Test infrastructure cũng cần được kiểm chứng

Automation framework cần kiểm tra:

- Runner version.
- Browser/driver compatibility.
- Secret/config.
- Test data provisioning.
- Report completeness.
- Artifact retention.
- Clock synchronization.
- Network and dependency health.

Một hệ thống test không đáng tin có thể đưa ra decision sai ngay cả khi assertion viết đúng.

## 12. Xử lý bất đồng bộ và eventual consistency

### 12.1. Không đồng nhất response với trạng thái cuối

API có thể trả 202 Accepted trong khi worker chưa xử lý xong. Test phải hiểu contract:

- Request đã được nhận?
- Job đã được enqueue?
- Worker đã xử lý?
- Provider đã xác nhận?
- State cuối đã cập nhật?

Mỗi mốc là một claim khác nhau.

### 12.2. Chờ có giới hạn theo điều kiện nghiệp vụ

~~~typescript
await waitUntil(
  async () => {
    const booking = await repository.findById(bookingId);
    return booking?.syncStatus === "Synced";
  },
  { timeoutMs: 5000, intervalMs: 100 }
);

const finalBooking = await repository.findById(bookingId);
expect(finalBooking?.syncStatus).toBe("Synced");
~~~

Pseudocode trên cần timeout theo SLA/contract. Nếu timeout, không tự động đánh dấu Pass vì API ban đầu đã trả thành công.

### 12.3. Phân loại timeout

- Timeout trước khi request được gửi: có thể là Infrastructure Error.
- Timeout do API vượt SLA: có thể là Fail.
- Worker chưa xử lý trong thời hạn contract: Fail.
- Không biết event đã được nhận do mất trace: Inconclusive.
- Dependency sandbox không khả dụng: Blocked hoặc Infrastructure Error tùy nguyên nhân.

### 12.4. Quan sát end-to-end

Với luồng đặt phòng và Calendar:

1. Ghi request ID.
2. Xác nhận API response.
3. Xác nhận booking state.
4. Xác nhận event được publish.
5. Xác nhận worker nhận event.
6. Xác nhận provider record.
7. Đối chiếu external reference và thời điểm.

Nếu test chỉ kiểm tra bước 2, không kết luận bước 6 đã thành công.

## 13. Pipeline tự động và quality gate

### 13.1. Pipeline có nhiều lớp kết quả

Một pipeline có thể chạy:

- Build và static checks.
- Unit tests.
- API/component tests.
- Integration tests.
- UI smoke tests.
- Security checks.
- Performance checks.
- Report aggregation.

Mỗi lớp có phạm vi và oracle riêng. Quality gate cần nêu tiêu chí nào bắt buộc, tiêu chí nào chỉ cảnh báo và ai có quyền chấp nhận ngoại lệ.

### 13.2. Phân biệt job success với product quality

Job thành công có thể chỉ có nghĩa command exit code 0. Cần kiểm tra:

- Test runner có thực sự chạy test không?
- Có test bị skip không?
- Report có được tạo đầy đủ không?
- Assertion failure có bị nuốt không?
- Kết quả có đúng build không?
- Quality gate có đọc đúng report không?

### 13.3. Không để report thiếu thành Pass

Nếu test runner không xuất report, pipeline không nên suy ra không có failure. Thiếu report là trạng thái cần xử lý, thường là Infrastructure Error hoặc Inconclusive theo policy.

### 13.4. Quality gate minh bạch

Ví dụ policy:

| Điều kiện | Kết quả gate |
| --- | --- |
| Critical test Fail | Fail |
| Critical suite không chạy | Blocked |
| Report thiếu/hỏng | Infrastructure Error |
| Test flaky vượt ngưỡng policy | Cần review hoặc Fail theo policy |
| Tất cả test bắt buộc Pass và report hợp lệ | Pass trong phạm vi gate |
| Oracle chưa được phê duyệt | Inconclusive / Blocked |

Gate không thay thế quyết định release của người chịu trách nhiệm. Nó cung cấp bằng chứng để quyết định.

## 14. Đo hiệu quả tự động hóa mà không nhầm số lượng với chất lượng

### 14.1. Các metric có ích

- Tỷ lệ test được tự động hóa trong phạm vi phù hợp.
- Thời gian feedback.
- Tỷ lệ test flaky.
- Tỷ lệ false pass/false fail được phát hiện.
- Tỷ lệ assertion có liên kết requirement/risk.
- Tỷ lệ test có evidence đầy đủ.
- Chi phí bảo trì suite.
- Thời gian triage.
- Defect escape hoặc defect được phát hiện ở từng giai đoạn.

### 14.2. Metric dễ gây hiểu lầm

- Số lượng script.
- Số lần click tự động.
- Tỷ lệ line coverage đơn lẻ.
- Số test xanh mà không biết assertion.
- Số giờ chạy automation.
- Số defect được mở mà không xét chất lượng finding.

Một nghìn script chỉ click và chụp ảnh có thể cung cấp ít bằng chứng hơn một bộ test nhỏ với oracle rõ và assertion mạnh.

### 14.3. Đánh giá theo giá trị thông tin và rủi ro

Ưu tiên automation khi nó:

- Lặp lại thường xuyên.
- Có oracle rõ.
- Có thể cô lập dữ liệu.
- Giảm thời gian feedback.
- Phát hiện lỗi quan trọng sớm.
- Tạo evidence có thể truy vết.

Không tự động hóa chỉ để đạt tỷ lệ mục tiêu nếu chi phí bảo trì lớn hơn lợi ích hoặc hành vi chưa đủ rõ để đánh giá.

## 15. Quy trình thiết kế một automated test có kết luận đáng tin

### 15.1. Các bước

1. **Xác định claim:** hành vi hoặc thuộc tính nào cần kiểm chứng?
2. **Xác định test basis:** requirement, contract, rule hoặc risk nào hỗ trợ claim?
3. **Chọn execution:** UI, API, component, database hoặc workload tool.
4. **Chọn observation:** nơi nào cung cấp bằng chứng trực tiếp?
5. **Định nghĩa oracle:** expected, invariant hoặc threshold nào được duyệt?
6. **Viết assertion:** kiểm tra kết quả dương và âm quan trọng.
7. **Định nghĩa decision policy:** Pass, Fail, Blocked, Inconclusive, Infrastructure Error.
8. **Cô lập và tái tạo:** dữ liệu, môi trường, seed, clock và dependency.
9. **Lưu evidence:** run ID, build, input, actual và report.
10. **Review:** kiểm tra test có thể Pass khi behavior sai không.
11. **Theo dõi:** flaky, false result, maintenance và coverage.
12. **Triage:** con người xem các trường hợp mơ hồ hoặc rủi ro cao.

### 15.2. Ví dụ thiết kế cho booking overlap

**Claim:** request tạo booking chồng lấn cùng phòng bị từ chối và không tạo side effect thành công.

- Test basis: business rule BR-BOOK-01 và API contract API-BOOK-v2.
- Execution: API client gửi request.
- Observation: response, database records, notification event.
- Oracle: overlap rule và expected error code.
- Assertions: status 409, code ROOM_TIME_CONFLICT, record count không đổi, không có event Confirmed mới.
- Decision: Pass khi tất cả assertion bắt buộc đạt; Fail nếu có tiêu chí bị vi phạm; Inconclusive nếu không quan sát được database/event trong giới hạn hợp lệ.
- Evidence: request ID, booking IDs, event ID, build và timestamp.

### 15.3. Ví dụ báo cáo kết quả đúng phạm vi

> Test AUTO-BOOK-OVERLAP-01 Pass trên build RC-8 tại staging. Request chồng lấn nhận error code ROOM_TIME_CONFLICT; số booking Confirmed của ROOM-A không đổi; không quan sát thấy event BookingConfirmed mới trong queue test. Test chưa xác minh Calendar Provider ngoài sandbox và không hỗ trợ kết luận về concurrency dưới tải cao.

## 16. Phối hợp manual, automation và human review

### 16.1. Hybrid testing

Một quy trình hybrid có thể chia việc:

- Con người hiểu yêu cầu và xác định risk.
- Automation chuẩn bị dữ liệu và thực hiện thao tác lặp lại.
- Tool thu thập observation.
- Assertion đánh giá phần có oracle rõ.
- Con người xem finding, anomaly và ngoại lệ.
- Owner quyết định chấp nhận rủi ro hoặc release.

Cách phân công cần rõ để không ai hiểu nhầm rằng script đã tự phê duyệt kết quả.

### 16.2. Exploratory testing được hỗ trợ bởi automation

Automation có thể:

- Reset môi trường.
- Tạo data set.
- Thu screenshot/video.
- Ghi network trace.
- Thu log và metric.
- Replay một hành động đã phát hiện.
- Sinh báo cáo evidence.

Tester vẫn đặt câu hỏi, thay đổi hướng khám phá, đánh giá usability và xác định test idea mới.

### 16.3. Review theo mức rủi ro

Không phải mọi kết quả cần cùng một mức review:

- Critical security/data-loss failure: review và escalation theo quy trình.
- Assertion fail deterministic: triage defect/test issue.
- Flaky failure: điều tra tính ổn định, giữ lịch sử.
- Visual difference nhỏ: review theo rubric/tolerance.
- Oracle chưa rõ: hỏi owner, không tự sửa expected.
- Infrastructure failure: xác minh runner/environment.

### 16.4. Trách nhiệm không được ẩn sau automation

Cần xác định:

- Ai sở hữu test basis/oracle?
- Ai duy trì automation?
- Ai triage kết quả?
- Ai xử lý defect?
- Ai chấp nhận residual risk?
- Ai phê duyệt release?

Automation hỗ trợ quyết định; trách nhiệm quyết định vẫn phải được giao cho vai trò có thẩm quyền.

## 17. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Script chạy hết là Pass | Không có behavioral assertion | Xác minh outcome theo oracle |
| Chỉ kiểm tra status code | Bỏ sót state và side effect | Thêm assertion phù hợp claim |
| Pipeline xanh vì không có report | Kết quả thiếu bị coi như không lỗi | Fail closed hoặc phân loại infrastructure |
| Chờ spinner biến mất | Không chứng minh nghiệp vụ hoàn tất | Chờ state/outcome theo contract |
| Expected lấy từ actual | Hai phía cùng sai vẫn Pass | Oracle độc lập |
| Retry đến khi xanh | Che flaky và failure | Giữ mọi attempt, triage |
| Mock mọi dependency | Không kiểm tra tích hợp thật | Chọn boundary và bổ sung integration |
| Tự động quyết định mọi finding | Bỏ qua mơ hồ và rủi ro | Human-in-the-loop |
| Gộp Blocked vào Pass | Báo cáo sai chất lượng | Phân loại trạng thái riêng |
| Coverage cao đồng nghĩa chất lượng cao | Tạo cảm giác an toàn giả | Review assertion và mutation |
| Test chạy đúng nhưng evidence không lưu | Không thể điều tra hoặc audit | Gắn run/build/input/evidence |
| Metric không có threshold | Máy không có tiêu chí đánh giá | Phê duyệt oracle và measurement rule |

## 18. Bài thực hành: đánh giá một pipeline đặt phòng

### 18.1. Tình huống

Pipeline chạy một browser script:

1. Mở trang booking.
2. Đăng nhập bằng Employee test account.
3. Chọn ROOM-A.
4. Nhập thời gian 09:00–10:00.
5. Nhấn Confirm.
6. Chờ spinner biến mất.
7. Kết thúc với exit code 0.

Report chỉ ghi một test passed. Không có response assertion, không có booking ID, không kiểm tra database, event hoặc notification. Nhóm muốn dùng kết quả này làm quality gate cho release.

**Nhiệm vụ:**

1. Xác định pipeline hiện tự động hóa những lớp nào trong execution/observation/evaluation/decision.
2. Nêu claim nào có thể và không thể hỗ trợ.
3. Đề xuất oracle từ API contract và business rule.
4. Bổ sung observation phù hợp cho UI, API và database.
5. Viết assertion cho response và trạng thái booking.
6. Xác định khi nào cần kiểm tra event/notification.
7. Đề xuất decision policy cho Pass, Fail, Blocked và Infrastructure Error.
8. Nêu evidence cần lưu.
9. Xác định phần nào cần human review trước release.
10. Viết kết luận có giới hạn sau khi test Pass.

### 18.2. Gợi ý bảng phân tích

| Lớp | Hiện tại | Bổ sung cần thiết |
| --- | --- | --- |
| Execution | Browser thao tác | Ghi build, account, input và run ID |
| Observation | Spinner biến mất | Response, booking ID, state theo claim |
| Evaluation | Chưa rõ | Oracle và assertion |
| Decision | Exit code 0 được gọi Pass | Policy phân loại kết quả và report completeness |

### 18.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Không đồng nhất thao tác với kiểm chứng.
- Xác định claim cụ thể.
- Expected có nguồn độc lập.
- Chọn điểm quan sát phù hợp.
- Assertion đủ nhạy với lỗi quan trọng.
- Có policy cho trạng thái không kết luận được.
- Human review có phạm vi và owner.
- Kết luận không vượt quá evidence.

## 19. Mẫu hồ sơ sử dụng trong dự án

### 19.1. Automation scope record

~~~text
Test ID:
Claim / behavior:
Test basis / requirement:
Execution automated:
Observation automated:
Evaluation automated:
Decision automated:
Human review required:
Out of scope:
Owner:
~~~

### 19.2. Oracle and assertion record

~~~text
Test ID:
Expected result:
Oracle source / version:
Observation source:
Assertion:
Negative behavior:
Threshold / timeout:
Why the oracle is independent:
Known limitations:
Reviewer:
~~~

### 19.3. Automated result record

~~~text
Run ID:
Build / commit:
Environment:
Test ID:
Execution status:
Observation artifacts:
Assertion results:
Decision (Pass / Fail / Blocked / Inconclusive / Infrastructure Error):
Failure / unknown:
Evidence links:
Retry history:
Human triage:
Owner / timestamp:
~~~

### 19.4. Human review record

~~~text
Review ID:
Automated run:
Reason for review:
Evidence examined:
Oracle / rubric:
Reviewer:
Assessment:
Uncertainty / limitations:
Decision:
Follow-up / owner:
~~~

## 20. Tổng kết: tự động hóa thao tác chưa đủ để tự động kết luận

Tự động hóa có thể thực hiện thao tác nhanh, lặp lại và thu thập nhiều dữ liệu. Nhưng kết luận đúng-sai cần observation có chất lượng, oracle độc lập, assertion đủ mạnh và decision policy minh bạch.

Hãy giữ sáu nguyên tắc:

1. **Tách bốn lớp:** execution, observation, evaluation và decision.
2. **Bắt đầu từ claim:** xác định điều cần chứng minh trước khi viết script.
3. **Cung cấp oracle:** expected phải có nguồn và version rõ ràng.
4. **Kiểm tra outcome:** assertion phải phản ánh hành vi, state và side effect thuộc phạm vi.
5. **Phân loại trung thực:** Pass, Fail, Blocked, Inconclusive và Infrastructure Error không thể thay thế nhau.
6. **Giữ con người trong quyết định phù hợp:** yêu cầu mơ hồ, rủi ro cao và finding chưa rõ cần review có trách nhiệm.

Một script chạy hết chỉ chứng minh các lệnh của script đã hoàn tất theo cách runner ghi nhận. Một automated test chỉ đưa ra kết luận đáng tin khi nó thu thập đúng bằng chứng, đánh giá bằng tiêu chí có thẩm quyền và giới hạn kết luận trong phạm vi đã kiểm tra.
