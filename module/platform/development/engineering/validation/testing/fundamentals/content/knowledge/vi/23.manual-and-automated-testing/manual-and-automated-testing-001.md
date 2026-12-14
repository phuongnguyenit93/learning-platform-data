# Kiểm thử thủ công và kiểm thử tự động hỗ trợ các mục tiêu khác nhau

> **Chương:** Thủ công và tự động  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Không có một cách kiểm thử phù hợp cho mọi câu hỏi

Một nhóm phát triển tính năng đặt vé xem phim. Trước khi phát hành, nhóm cần trả lời nhiều câu hỏi khác nhau:

- Người dùng có hiểu cách chọn suất chiếu và ghế không?
- Khi ghế đã được người khác giữ, hệ thống có từ chối đúng không?
- Tổng tiền có chính xác khi áp dụng mã giảm giá không?
- Callback thanh toán gửi lặp có tạo hai vé không?
- API có đáp ứng hàng trăm request đồng thời trong giới hạn hiệu năng không?
- Bố cục có dễ sử dụng trên màn hình nhỏ và hỗ trợ bàn phím không?
- Một thay đổi nhỏ có làm hỏng chức năng đã hoạt động trước đó không?

Một tester có thể trực tiếp thao tác trên ứng dụng để quan sát sự dễ hiểu, phát hiện điểm gây nhầm lẫn và thử các cách sử dụng bất ngờ. Một bộ test tự động có thể gửi hàng nghìn request có dữ liệu được kiểm soát, kiểm tra invariant và chạy regression sau mỗi lần thay đổi. Cả hai đều có giá trị, nhưng chúng trả lời những câu hỏi khác nhau.

**Kiểm thử thủ công (manual testing)** là hoạt động mà con người trực tiếp thực hiện hoặc điều khiển các bước kiểm thử, quan sát kết quả, diễn giải hành vi và quyết định bước tiếp theo. Công cụ vẫn có thể hỗ trợ ghi nhận, tạo dữ liệu, chụp ảnh hoặc gọi API; điểm cốt lõi là con người điều khiển và đánh giá hoạt động kiểm thử.

**Kiểm thử tự động (automated testing)** sử dụng script, framework hoặc hệ thống thực thi để chuẩn bị điều kiện, thực hiện thao tác, quan sát kết quả và đánh giá expected result theo quy tắc đã lập trình. Con người vẫn thiết kế test, chọn oracle, review kết quả và xử lý failure.

Hai cách không phải hai lựa chọn loại trừ nhau. Nhóm kiểm thử hiệu quả thường kết hợp chúng theo mục tiêu, rủi ro, tần suất, độ ổn định và chi phí bảo trì.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Giải thích sự khác nhau giữa kiểm thử thủ công và tự động.
- Chọn cách kiểm thử theo câu hỏi cần trả lời và rủi ro cần giảm.
- Nhận diện những nhiệm vụ phù hợp với khám phá của con người và những nhiệm vụ phù hợp với thực thi lặp lại.
- Phân biệt manual execution với việc sử dụng công cụ hỗ trợ.
- Thiết kế test tự động có dữ liệu, oracle, setup, teardown và evidence rõ ràng.
- Đánh giá chi phí xây dựng, chạy và bảo trì automation.
- Kết hợp manual exploratory, usability và automated regression trong cùng chiến lược.
- Đo hiệu quả bằng rủi ro được giảm, chất lượng feedback và khả năng chẩn đoán, không chỉ bằng số lượng test.

## 2. Hai cách kiểm thử khác nhau ở đâu?

Điểm khác biệt chính nằm ở người hoặc hệ thống điều khiển việc thực hiện và diễn giải kết quả.

| Khía cạnh | Kiểm thử thủ công | Kiểm thử tự động |
|---|---|---|
| Điều khiển | Tester trực tiếp thực hiện và điều chỉnh bước. | Script/framework thực hiện theo logic đã định. |
| Quan sát | Con người có thể nhận ra dấu hiệu mới hoặc bất ngờ. | Máy kiểm tra observation đã được lập trình hoặc thu thập. |
| Thích nghi | Có thể đổi hướng ngay khi phát hiện điều bất thường. | Thường cần sửa script hoặc dữ liệu để đổi hành vi. |
| Lặp lại | Có thể tốn thời gian và dễ khác nhau giữa người chạy. | Có thể lặp nhanh, nhất quán nếu môi trường và dữ liệu được kiểm soát. |
| Quy mô | Khó lặp thủ công hàng nghìn tổ hợp hoặc request. | Có thể chạy nhiều case và tích hợp vào pipeline. |
| Chi phí ban đầu | Thường thấp hơn để bắt đầu một kịch bản đơn giản. | Cần đầu tư thiết kế, code, framework và môi trường. |
| Chi phí duy trì | Cần cập nhật procedure và kiến thức khi sản phẩm đổi. | Cần bảo trì code, locator, fixture, dữ liệu và hạ tầng. |
| Phán đoán | Con người có thể đánh giá tính dễ hiểu, tính phù hợp và trải nghiệm. | Chỉ đánh giá được những tiêu chí đã được mô hình hóa. |
| Bằng chứng | Ghi chú, screenshot, video, log và quan sát của tester. | Report, assertion result, trace, log, metric và artifact. |

Không nên kết luận thủ công luôn chậm hoặc tự động luôn chính xác. Một script được thiết kế kém có thể chạy nhanh nhưng kiểm tra sai điều kiện. Một tester có kỹ năng có thể phát hiện vấn đề mà bộ automation chưa từng được lập trình để tìm.

## 3. Kiểm thử thủ công phát huy thế mạnh khi cần khám phá

Con người có khả năng nhận biết ngữ cảnh, diễn giải tín hiệu mơ hồ và thay đổi hướng điều tra. Đây là lợi thế khi nhóm chưa biết đầy đủ failure mode hoặc khi chất lượng cần đánh giá có yếu tố trải nghiệm.

### 3.1. Những tình huống phù hợp

- Khám phá tính năng mới chưa ổn định.
- Đánh giá usability và khả năng hiểu luồng nghiệp vụ.
- Quan sát giao diện, bố cục, nội dung và phản hồi trực quan.
- Thử các hành vi bất ngờ dựa trên quan sát trong lúc chạy.
- Đánh giá trải nghiệm với người dùng hoặc vai trò khác nhau.
- Điều tra failure chưa rõ nguyên nhân.
- Kiểm tra một thay đổi hiếm, ít lặp lại hoặc chưa có oracle đủ ổn định.
- Thực hiện UAT khi cần xác nhận quy trình làm việc thực tế.

### 3.2. Exploratory testing

Exploratory testing là cách kiểm thử trong đó học hỏi về sản phẩm, thiết kế test và thực hiện test diễn ra song song. Tester không chỉ làm theo một danh sách bước cố định; họ dùng kết quả quan sát để chọn bước tiếp theo.

Ví dụ, khi thử luồng đặt vé, tester nhận thấy thông báo giữ ghế biến mất khi đổi tab. Họ có thể tiếp tục:
- Mở hai tab cùng tài khoản.
- Làm mới một tab.
- Đăng nhập tài khoản khác.
- Đợi hold gần hết hạn.
- Quay lại tab ban đầu và thử thanh toán.

Một kịch bản exploratory tốt vẫn có mục tiêu, phạm vi, dữ liệu, thời lượng, ghi chú và evidence. “Tự do khám phá” không có nghĩa là không ghi nhận hoặc không có tiêu chí kết luận.

### 3.3. Khi nào manual giúp phát hiện điều chưa nghĩ tới?

- Requirement còn mơ hồ hoặc chưa bao quát mọi cách sử dụng.
- UI có nhiều tín hiệu nhỏ như focus, thông báo, thứ tự nội dung hoặc trạng thái loading.
- Dữ liệu đầu vào khó dự đoán hết.
- Người dùng có thể đi theo hành trình khác với luồng happy path.
- Một failure quan sát được gợi ý giả thuyết mới cần thử.

## 4. Kiểm thử tự động phát huy thế mạnh khi cần lặp lại và kiểm tra nhất quán

Automation phù hợp khi test có điều kiện và kết quả đủ rõ để máy thực hiện và đánh giá ổn định.

### 4.1. Những tình huống phù hợp

- Regression cho hành vi đã được xác định rõ.
- Unit/component test chạy thường xuyên.
- API contract và validation.
- Tính toán, quy tắc và invariant dữ liệu.
- Nhiều tổ hợp dữ liệu có thể sinh và kiểm tra bằng quy tắc.
- Kiểm tra lặp lại trên nhiều build hoặc cấu hình.
- Smoke test sau deploy.
- Kiểm tra migration hoặc dữ liệu batch có oracle rõ.
- Load/performance test cần tạo tải có kiểm soát.
- Security checks có phạm vi và expected result xác định.

### 4.2. Vì sao automation hữu ích cho regression?

Khi một hành vi đã ổn định và được kiểm tra nhiều lần, automation có thể:
- Chạy lại sau mỗi thay đổi.
- Phát hiện sớm regression.
- Kiểm tra nhiều dữ liệu biên.
- Thực hiện nhanh hơn so với lặp thủ công.
- Lưu kết quả và bằng chứng nhất quán.
- Chạy theo lịch hoặc trong CI/CD.

Ví dụ, mỗi lần sửa logic discount, bộ test tự động có thể kiểm tra các rule đã được định nghĩa: mã hết hạn, đơn dưới ngưỡng, khách không đủ hạng và trường hợp hợp lệ. Tester vẫn cần đánh giá liệu rule mới có bị bỏ sót hay không.

### 4.3. Automation không tự hiểu mục tiêu

Script chỉ kiểm tra những gì được viết. Nếu test chỉ assert response status 200, nó không tự biết cần kiểm tra số tiền, trạng thái order hay số vé được phát hành. Chất lượng automation phụ thuộc chất lượng test design và oracle.

## 5. Manual và automated không phải là cấp độ kiểm thử

Cần phân biệt **cách thực hiện** với **cấp độ hoặc loại kiểm thử**.

- Manual/automated mô tả ai hoặc cái gì thực hiện và đánh giá bước kiểm thử.
- Unit, component, integration, system và acceptance mô tả phạm vi/cấp độ.
- Functional, performance, security, usability, compatibility và accessibility mô tả mục tiêu hoặc thuộc tính được kiểm tra.

Ví dụ:
- Unit test có thể được tự động hóa.
- Một integration test có thể chạy tự động trong CI hoặc được tester thực hiện thủ công qua công cụ.
- Usability test thường cần người tham gia và quan sát của con người.
- Performance test thường cần automation để tạo tải và thu metric.
- Acceptance test có thể được người dùng thực hiện hoặc tự động hóa một phần khi tiêu chí đủ ổn định.

Không nên gắn nhãn “manual” cho usability hoặc “automated” cho unit như thể đó là quan hệ bắt buộc.

## 6. So sánh lợi ích và giới hạn theo mục tiêu

| Mục tiêu | Manual thường có lợi thế | Automation thường có lợi thế |
|---|---|---|
| Tìm vấn đề chưa biết | Linh hoạt khám phá và đổi hướng. | Có thể fuzz hoặc sinh dữ liệu theo chiến lược, nhưng cần định nghĩa. |
| Regression lặp lại | Có thể xác nhận trực tiếp, nhưng tốn công. | Chạy nhất quán và thường xuyên. |
| Usability | Quan sát cách người dùng hiểu và phản ứng. | Có thể đo một số hành vi, nhưng không thay thế diễn giải trải nghiệm. |
| UI visual | Nhận xét tổng thể, thẩm mỹ và ngữ cảnh. | Screenshot comparison và layout checks có thể bắt sai khác có quy tắc. |
| API validation | Dùng công cụ để thử nhanh từng trường hợp. | Gửi nhiều input, kiểm tra schema và kết quả có hệ thống. |
| Concurrency | Có thể quan sát một số tình huống thực tế. | Tạo nhiều request đồng thời và lặp có kiểm soát. |
| Hiệu năng | Khó tạo tải lớn bằng thao tác thủ công. | Tạo tải và đo percentile/throughput. |
| Security | Tester có thể khám phá luồng và quyền bất thường. | Static/dynamic checks và regression có thể chạy lặp. |
| UAT | Người dùng nghiệp vụ xác nhận phù hợp công việc. | Có thể tự động hóa acceptance criteria ổn định. |

Một mục tiêu có thể cần cả hai. Ví dụ, automation có thể so sánh screenshot với baseline để tìm thay đổi bố cục; con người cần review để quyết định thay đổi đó là defect hay là cập nhật thiết kế có chủ ý.

## 7. Chọn phương pháp dựa trên câu hỏi kiểm thử

Đừng bắt đầu bằng câu hỏi “Có thể tự động hóa test này không?”. Hãy bắt đầu bằng:
- Cần giảm rủi ro nào?
- Cần quan sát điều gì?
- Expected result đã đủ rõ và ổn định chưa?
- Test cần chạy bao nhiêu lần?
- Có cần phán đoán của con người không?
- Môi trường và dữ liệu có thể được kiểm soát không?

### 7.1. Ma trận quyết định

| Đặc điểm | Nghiêng về manual | Nghiêng về automated |
|---|---|---|
| Mục tiêu chưa rõ | Có | Chưa nên tự động hóa toàn bộ |
| Cần phán đoán trải nghiệm | Có | Chỉ hỗ trợ đo một phần |
| Expected result rõ và máy so sánh được | Có thể | Có |
| Chạy thường xuyên | Có thể cho review | Rất phù hợp |
| Nhiều dữ liệu/tổ hợp | Khó làm thủ công | Phù hợp nếu oracle rõ |
| Giao diện thay đổi liên tục | Khám phá linh hoạt | UI automation có chi phí bảo trì cao |
| Dependency khó kiểm soát | Có thể quan sát trực tiếp | Cần sandbox/mock hoặc setup ổn định |
| Rủi ro cao, hậu quả nghiêm trọng | Review chuyên môn cần thiết | Regression lặp lại rất có giá trị |
| Một lần duy nhất | Có thể kinh tế hơn | Chi phí đầu tư có thể không hoàn lại |

### 7.2. Một test có thể bắt đầu thủ công rồi mới tự động hóa

Quy trình thường hợp lý:
1. Tester khám phá và hiểu hành vi.
2. Nhóm xác nhận requirement, rule và oracle.
3. Test case được chuẩn hóa.
4. Nhóm chọn phần có tần suất/rủi ro đủ cao để tự động hóa.
5. Manual tiếp tục khám phá các biến thể chưa được mô hình hóa.
6. Automation regression được cập nhật khi requirement thay đổi.

Không tự động hóa một kịch bản chưa hiểu rõ chỉ vì nó đã được ghi thành vài bước.

## 8. Chi phí và lợi ích của automation

Automation có chi phí ban đầu và chi phí duy trì. Việc tự động hóa chỉ có giá trị khi lợi ích tích lũy lớn hơn chi phí trong phạm vi vòng đời phù hợp.

### 8.1. Các khoản chi phí

- Phân tích và thiết kế test.
- Viết script/framework/helper.
- Thiết lập môi trường, dữ liệu và dependency.
- Tích hợp CI/CD.
- Debug failure và flaky test.
- Cập nhật khi UI/API/contract thay đổi.
- Quản lý secret, account, license và hạ tầng.
- Review, tài liệu và đào tạo người bảo trì.

### 8.2. Các lợi ích

- Giảm thời gian chạy lặp.
- Phản hồi sớm sau thay đổi.
- Tăng số tổ hợp có thể kiểm tra.
- Giảm thao tác lặp thủ công.
- Tăng khả năng phát hiện regression.
- Có bằng chứng và lịch sử chạy nhất quán.
- Hỗ trợ kiểm thử thường xuyên hơn trong CI/CD.

### 8.3. Ví dụ tính lợi ích đơn giản

Giả sử một regression suite mất 3 giờ chạy thủ công mỗi lần và cần chạy 8 lần trong một tháng. Tổng công là 24 giờ/tháng.

Nếu xây automation cần 32 giờ ban đầu và bảo trì trung bình 4 giờ/tháng, thời gian chạy tự động cần 20 phút mỗi lần, tổng khoảng 2 giờ 40 phút/tháng. Chưa tính review kết quả, điều tra failure và chi phí hạ tầng.

Phần thời gian chạy tiết kiệm mỗi tháng khoảng 21 giờ 20 phút. Tuy nhiên, lợi ích thực tế phụ thuộc độ ổn định, chi phí debug, mức độ suite được chạy và việc tester có dùng thời gian tiết kiệm cho hoạt động giá trị cao hơn hay không.

Không dùng một công thức ROI duy nhất để quyết định mọi automation. Một test security rủi ro cao có thể đáng tự động hóa dù tần suất chạy thấp; một UI test dễ vỡ có thể không đáng đầu tư dù được chạy thường xuyên.

## 9. Chọn ứng viên tự động hóa

Các ứng viên thường tốt:
- Có expected result rõ.
- Có thể tạo trạng thái ban đầu lặp lại.
- Chạy thường xuyên hoặc trên nhiều cấu hình.
- Có hậu quả đáng kể nếu regression không được phát hiện.
- Có thể quan sát bằng API, state hoặc oracle đáng tin.
- Có thời gian thực hiện thủ công đáng kể.
- Có thể chạy ổn định trong môi trường được kiểm soát.

### 9.1. Các ứng viên thường chưa phù hợp

- Kịch bản exploratory chưa có kết luận ổn định.
- UI đang thay đổi lớn mỗi ngày.
- Test cần đánh giá thẩm mỹ hoặc cảm nhận con người.
- Expected result còn tranh luận hoặc chưa được phê duyệt.
- Setup không thể lặp lại và không có owner.
- Test chỉ chạy một lần, ít rủi ro và rẻ khi làm thủ công.
- Script sẽ phải dùng workaround phức tạp hơn giá trị mà nó mang lại.

### 9.2. Chấm điểm ưu tiên

Có thể đánh giá ứng viên bằng các yếu tố:
- Tần suất chạy.
- Rủi ro/hậu quả của failure.
- Mức ổn định của requirement.
- Khả năng tự động setup và cleanup.
- Độ tin cậy của oracle.
- Chi phí xây dựng và bảo trì.
- Thời gian feedback cần đạt.

Không nhất thiết tạo điểm số chính xác giả tạo. Bảng định tính High/Medium/Low có thể đủ để so sánh và giải thích quyết định.

## 10. Chọn đúng lớp automation

Automation không chỉ là UI script. Có thể kiểm tra ở nhiều lớp, thường nên chọn lớp thấp nhất vẫn cung cấp bằng chứng phù hợp.

| Lớp | Ví dụ | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Unit | Kiểm tra hàm tính discount. | Nhanh, cô lập, lỗi dễ định vị. | Không chứng minh tích hợp. |
| Component/service | Kiểm tra booking service với dependency thay thế. | Kiểm tra logic của thành phần. | Phụ thuộc fidelity của test double. |
| API/contract | Gửi request giữ ghế và kiểm tra response/state. | Ít phụ thuộc UI, dễ tạo dữ liệu. | Không kiểm tra toàn bộ trải nghiệm giao diện. |
| Integration | Kết hợp service với database hoặc queue thật. | Kiểm tra ranh giới tích hợp. | Chậm hơn và cần môi trường. |
| UI/end-to-end | Thao tác từ giao diện tới kết quả cuối. | Bao phủ hành trình người dùng. | Chậm, dễ bị ảnh hưởng bởi UI và môi trường. |
| Performance | Tạo tải và đo latency/throughput. | Đánh giá năng lực dưới tải. | Cần môi trường và phương pháp đo phù hợp. |

### 10.1. Tránh đặt mọi thứ ở UI

Nếu một quy tắc discount có thể kiểm tra ở unit/API, không cần dùng browser để kiểm tra mọi tổ hợp. UI automation nên tập trung vào hành vi tích hợp và luồng người dùng có giá trị.

Một test E2E ít nhưng có ý nghĩa có thể kiểm tra hành trình quan trọng; nhiều test nhỏ hơn kiểm tra các rule và trạng thái ở lớp thích hợp.

## 11. Thiết kế automation đáng tin cậy

Một automated test cần có các phần tương tự test case thủ công:
- Mục tiêu và liên kết requirement/risk.
- Preconditions và fixture.
- Dữ liệu đầu vào.
- Steps hoặc hành động.
- Expected result và oracle.
- Assertions.
- Timeout/retry policy.
- Cleanup.
- Evidence khi fail.

### 11.1. Cấu trúc Arrange–Act–Assert

Một pattern phổ biến:

~~~typescript
// Arrange: prepare state and dependencies
const repository = new InMemoryFakeHoldRepository();
const service = new HoldSeatService(repository);
const now = 1000;

// Act: perform the behavior under test
const result = await service.hold(
  {
    id: "HOLD-1",
    showId: "SHOW-1",
    seatId: "A12",
    customerId: "H1",
    expiresAt: 5000
  },
  now
);

// Assert: compare observation with the expected behavior
expect(result).toBe("HELD");
~~~

Ví dụ này minh họa cấu trúc, không chứng minh database hoặc concurrency thật. Với test API/integration, Arrange cần tạo fixture qua đường phù hợp và Assert cần kiểm tra cả response lẫn state/side effect cần thiết.

### 11.2. Test phải độc lập

- Mỗi test tạo hoặc nhận fixture có ownership rõ.
- Không phụ thuộc thứ tự test trước.
- Dữ liệu có namespace riêng.
- Teardown không xóa tài nguyên của run khác.
- Test có thể chạy riêng và trong suite.
- Khi thất bại, evidence đủ để tái hiện.

### 11.3. Assertion phải có ý nghĩa

Tránh:
- Chỉ kiểm tra response tồn tại.
- Chỉ kiểm tra HTTP 2xx.
- Chỉ kiểm tra element xuất hiện mà không xác minh nội dung/trạng thái.
- Catch exception rồi đánh dấu test pass.
- Bỏ qua lỗi cleanup hoặc side effect quan trọng.

## 12. Kiểm soát flaky tests

Flaky test là test có thể pass hoặc fail không nhất quán khi code và điều kiện liên quan không thay đổi đáng kể. Flaky test làm giảm niềm tin vào automation và khiến nhóm bỏ qua failure.

### 12.1. Nguyên nhân thường gặp

- Dùng sleep cố định thay cho chờ condition.
- Dữ liệu hoặc account dùng chung.
- Thứ tự test ảnh hưởng kết quả.
- Selector UI không ổn định.
- Clock/timezone không kiểm soát.
- Network/dependency biến động.
- Race condition trong setup hoặc cleanup.
- Retry che failure thật.
- Test dựa vào animation hoặc timing không cần thiết.

### 12.2. Cách giảm flaky

- Dùng explicit wait theo trạng thái có ý nghĩa.
- Cô lập dữ liệu, session và tài nguyên.
- Tạo fixture deterministically.
- Dùng test clock khi phù hợp.
- Dùng selector ổn định theo accessibility/contract.
- Phân biệt timeout sản phẩm với timeout test harness.
- Ghi trace, screenshot, log và execution context.
- Điều tra nguyên nhân gốc trước khi thêm retry.
- Theo dõi flaky rate và thời gian xử lý.

Không tự động rerun vô hạn cho đến khi pass. Retry có thể hữu ích để thu thêm bằng chứng, nhưng kết quả lần đầu vẫn phải được ghi nhận và điều tra.

## 13. Manual exploratory testing cần có cấu trúc

Exploratory testing không cần script chi tiết nhưng cần charter hoặc mục tiêu phiên kiểm thử.

### 13.1. Mẫu test charter

~~~text
CHARTER:
Mục tiêu khám phá:

PHẠM VI:
Tính năng / vai trò / nền tảng:

RỦI RO:
Điều gì có thể gây hậu quả lớn?

DỮ LIỆU VÀ MÔI TRƯỜNG:
Tài khoản / trạng thái / build:

THỜI LƯỢNG:
Thời gian phiên:

HƯỚNG KHÁM PHÁ:
Các ý tưởng hoặc nhánh cần thử:

OBSERVATIONS:
Hành vi bất ngờ / câu hỏi / bằng chứng:

KẾT QUẢ:
Defect / risk / câu hỏi / vùng đã thử:
~~~

### 13.2. Ghi nhận đủ để tái hiện

Khi phát hiện vấn đề, ghi:
- Build, môi trường và thiết bị/browser.
- Vai trò và dữ liệu test.
- Điều kiện ban đầu.
- Hành động đã thực hiện.
- Expected và actual.
- Screenshot/video/log nếu cần.
- Thời điểm và correlation ID.
- Mức độ tái hiện và giới hạn.

Manual testing vẫn cần chất lượng evidence và test design. Không thể thay thế tài liệu bằng trí nhớ của tester.

## 14. Usability và accessibility thường cần đánh giá của con người

Một automation có thể kiểm tra một số tiêu chí khách quan:
- Element có accessible name.
- Focus order theo cấu trúc dự kiến.
- Contrast ratio theo tiêu chuẩn.
- Form field có label.
- Không có lỗi console quan trọng.
- Layout không tràn ở một số viewport.

Nhưng các kiểm tra đó không tự trả lời đầy đủ:
- Người dùng có hiểu nội dung không?
- Thông báo có giúp họ phục hồi sau lỗi không?
- Luồng có tạo cảm giác khó hiểu hoặc gây áp lực không?
- Người dùng có hoàn thành nhiệm vụ dễ dàng không?
- Thứ tự thông tin có hợp lý trong ngữ cảnh không?

Kết hợp automated accessibility checks với keyboard testing, screen reader review và usability sessions. Automation giúp tìm lỗi có quy tắc; con người đánh giá trải nghiệm và khả năng sử dụng thực tế.

## 15. Regression, smoke và CI/CD

Automation thường có giá trị cao khi được đặt đúng thời điểm trong vòng đời phát triển.

### 15.1. Smoke test

Smoke test kiểm tra nhanh các khả năng trọng yếu sau build/deploy:
- Ứng dụng khởi động.
- Đăng nhập hoạt động.
- API quan trọng phản hồi.
- Có thể truy cập một luồng nghiệp vụ cơ bản.
- Dependency thiết yếu sẵn sàng.

Smoke test nên ngắn, ổn định và phát hiện lỗi nghiêm trọng sớm. Nó không thay thế regression đầy đủ.

### 15.2. Regression test

Regression test kiểm tra các hành vi hiện có sau thay đổi. Có thể chọn theo:
- Component bị thay đổi.
- Dependency liên quan.
- Requirement/risk bị ảnh hưởng.
- Lịch sử defect.
- Phạm vi release.

Automation giúp chạy thường xuyên, nhưng manual exploratory vẫn cần để tìm tác động ngoài dự kiến.

### 15.3. Pipeline nhiều lớp

Một pipeline có thể:
1. Chạy unit tests nhanh khi có commit.
2. Chạy component/API tests sau build.
3. Chạy integration tests khi dependency sẵn sàng.
4. Chạy smoke sau deploy vào môi trường test.
5. Chạy UI/E2E suite có chọn lọc.
6. Chạy performance/security suite theo lịch hoặc điều kiện release.
7. Yêu cầu review manual/UAT cho thay đổi có tác động trải nghiệm hoặc nghiệp vụ.

Không cần mọi test chạy ở mọi commit. Chọn feedback nhanh cho thay đổi thường xuyên và kiểm tra sâu ở thời điểm phù hợp.

## 16. Manual và automated phối hợp trong một workflow

Ví dụ triển khai tính năng mã giảm giá:

| Giai đoạn | Manual contribution | Automated contribution |
|---|---|---|
| Làm rõ requirement | Trao đổi các trường hợp mơ hồ và ngoại lệ. | Chưa nên khóa expected result khi rule chưa rõ. |
| Khám phá ban đầu | Thử UI, API và các cách sử dụng khác nhau. | Có thể tạo harness thử nghiệm, chưa nhất thiết đưa vào regression. |
| Xác nhận rule | Review expected result và business behavior. | Chạy decision table cases sau khi rule được duyệt. |
| Regression | Spot-check trải nghiệm và thay đổi ngoài dự kiến. | Chạy các rule ổn định trên nhiều dữ liệu. |
| Release | UAT/visual review cho luồng quan trọng. | Smoke/regression và kiểm tra integration. |
| Sau release | Thu phản hồi và khám phá vấn đề thực tế. | Theo dõi metric/synthetic checks và regression khi sửa lỗi. |

Manual giúp nhóm hiểu sản phẩm và phát hiện câu hỏi mới. Automation bảo vệ các hành vi đã hiểu và cần kiểm tra lặp lại.

## 17. Ví dụ hoàn chỉnh: chiến lược kiểm thử cho đặt vé

### 17.1. Mục tiêu và rủi ro

Tính năng cho phép khách chọn suất, giữ ghế, áp mã giảm giá và thanh toán. Rủi ro:
- Hai khách giữ cùng ghế.
- Giá tính sai.
- Thanh toán thành công nhưng không có vé.
- Callback lặp tạo vé trùng.
- Khách truy cập đơn của người khác.
- Giao diện gây nhầm trạng thái giữ ghế.

### 17.2. Những kiểm tra phù hợp với automation

- Unit test cho tính phí và discount.
- API tests cho validation, role và trạng thái ghế.
- Integration test cho repository transaction/constraint.
- Contract test cho payment callback.
- Regression test cho idempotency và phát hành vé.
- Performance test cho tìm suất và giữ ghế dưới tải.
- Smoke test cho đăng nhập và luồng đặt cơ bản.

### 17.3. Những kiểm tra cần manual

- Khách có hiểu thời gian hold còn lại không?
- Thông báo khi ghế vừa bị người khác giữ có rõ không?
- Luồng đổi suất hoặc bỏ ghế có dễ hiểu không?
- Trải nghiệm trên màn hình nhỏ có hợp lý không?
- Người dùng có nhận ra tổng tiền và phí trước khi xác nhận không?
- Các trạng thái loading/error có gây hiểu nhầm không?

### 17.4. Một số kịch bản có thể kết hợp

**Kịch bản giữ ghế đã có hold**
- Automation: tạo hold H1, gửi request H2, assert response và invariant chỉ một hold còn hiệu lực.
- Manual: quan sát thông báo và cách UI cập nhật trạng thái ghế khi có xung đột.

**Kịch bản thanh toán callback lặp**
- Automation: gửi cùng event ID hai lần, assert một payment logic và một ticket.
- Manual: review thông báo cho khách và trạng thái đơn sau khi xử lý.

**Kịch bản mã giảm giá**
- Automation: chạy các rule và giá trị biên đã được xác định.
- Manual: khám phá cách người dùng hiểu điều kiện áp dụng, lỗi nhập mã và cách sửa giỏ hàng.

## 18. Đo hiệu quả mà không chạy theo số lượng test

Số lượng test tự động không phải thước đo duy nhất của chất lượng. Một bộ test lớn nhưng flaky, trùng lặp hoặc assert yếu có thể tạo cảm giác an toàn giả.

### 18.1. Chỉ số có ích

- **Risk coverage:** các rủi ro quan trọng có test/evidence phù hợp.
- **Requirement/rule coverage:** quy tắc đã có test và trạng thái thực thi.
- **Regression detection:** defect hồi quy được phát hiện trước khi phát hành.
- **Feedback time:** thời gian từ thay đổi tới kết quả có thể hành động.
- **Flaky rate:** tỷ lệ test có kết quả không ổn định.
- **Maintenance effort:** công sức sửa test và hạ tầng.
- **Failure diagnosis time:** thời gian tìm nguyên nhân từ failure.
- **Escaped defects:** defect được phát hiện sau khi phát hành.
- **Manual exploration findings:** vấn đề mới tìm thấy qua khám phá.

### 18.2. Báo cáo phải có mẫu số và ngữ cảnh

Ví dụ:
- 42/50 rule có automated regression đã chạy.
- 6 rule có test nhưng đang blocked.
- 2 rule chưa có test.
- 3 test UI flaky trong 100 lần chạy.
- Median feedback time là 12 phút trong pipeline đã đo.

Không gọi 42/50 là “100% coverage” chỉ vì 42 test đều pass. Phải nói rõ phạm vi, loại coverage, trạng thái và phần chưa kiểm tra.

### 18.3. Đánh giá cả giá trị của manual

Manual exploration có thể phát hiện defect chưa nằm trong requirement hoặc test suite. Ghi nhận các phát hiện, mức độ ảnh hưởng, khả năng tái hiện và thời gian khám phá. Không so sánh năng suất manual và automation chỉ bằng số case đã chạy vì hai hoạt động có mục tiêu khác nhau.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Coi automation thay thế toàn bộ manual | Bỏ sót usability, exploratory và hành vi chưa biết. | Duy trì khám phá và đánh giá của con người. |
| Tự động hóa ngay khi requirement còn mơ hồ | Script mã hóa giả định sai. | Làm rõ rule và oracle trước. |
| Đưa mọi test lên UI | Suite chậm và dễ vỡ. | Chọn lớp thấp nhất cung cấp bằng chứng phù hợp. |
| Đếm số script làm KPI | Khuyến khích test trùng và assertion yếu. | Đo risk coverage, feedback và defect detection. |
| Retry đến khi pass | Che failure thật và làm mất niềm tin. | Ghi lần đầu, điều tra flaky và retry có kiểm soát. |
| Dùng test tự động nhưng dữ liệu chung | Kết quả phụ thuộc thứ tự/chạy song song. | Fixture riêng, namespace và cleanup. |
| Không bảo trì test | Test lỗi thời hoặc false positive. | Owner, review và lịch cập nhật. |
| Chỉ manual regression | Tốn thời gian, dễ bỏ sót biến thể. | Tự động hóa phần ổn định, lặp lại và rủi ro cao. |
| Coi automated pass là không còn rủi ro | Test chỉ chứng minh phạm vi đã mô hình hóa. | Báo cáo giới hạn và tiếp tục exploratory. |
| Không xem xét failure message | Debug lâu, dễ bỏ qua test fail. | Assertion rõ và evidence đầy đủ. |

## 20. Bài tập thực hành

### Tình huống

Nhóm chuẩn bị phát hành tính năng đổi vé. Tính năng cho phép khách:
- Chọn vé hiện tại.
- Chọn suất mới còn chỗ.
- Tính chênh lệch giá.
- Thanh toán thêm hoặc hoàn phần chênh lệch.
- Nhận vé mới.

Yêu cầu nghiệp vụ đã được duyệt cho các quy tắc giá, quyền đổi và thời hạn. Giao diện vẫn đang được điều chỉnh; API và domain service tương đối ổn định.

**Yêu cầu:**
1. Liệt kê rủi ro chính.
2. Chọn phần nên kiểm thử thủ công và giải thích vì sao.
3. Chọn phần nên tự động hóa và giải thích vì sao.
4. Xác định lớp phù hợp cho unit, API, integration và E2E.
5. Đề xuất một exploratory charter.
6. Đề xuất smoke/regression suite trước release.
7. Nêu cách quản lý fixture, payment sandbox, account và evidence.
8. Đề xuất chỉ số báo cáo và giới hạn của chúng.

### Gợi ý lời giải

**Manual**
- Khám phá cách người dùng tìm vé và chọn suất mới.
- Kiểm tra nội dung giải thích khoản chênh lệch.
- Quan sát lỗi khi suất mới hết chỗ trong lúc người dùng thao tác.
- Review khả năng hiểu của thông báo hoàn tiền/thanh toán thêm.
- UAT với vai trò nghiệp vụ phù hợp.

**Automated**
- Unit test cho tính chênh lệch giá, phí và điều kiện đổi.
- API tests cho quyền, thời hạn và trạng thái suất.
- Integration tests cho transaction và cập nhật vé.
- Contract tests cho payment/refund provider sandbox.
- Regression cho callback lặp và không phát hành vé trùng.
- Smoke test cho hành trình đổi vé cơ bản.

**Exploratory charter**
- Mục tiêu: tìm các cách người dùng có thể mất trạng thái hoặc hiểu sai số tiền khi đổi vé.
- Phạm vi: đổi suất, hết chỗ, giá cao hơn/thấp hơn, timeout và quay lại màn hình.
- Dữ liệu: account CUSTOMER, vé có thể đổi, suất mới còn chỗ và một suất gần hết chỗ.
- Evidence: build, thiết bị, bước, expected/actual, screenshot và request/correlation ID.

**Báo cáo**
- Rule coverage, risk coverage, regression pass/fail/blocked.
- Flaky rate và feedback time.
- Defect theo severity và nơi phát hiện.
- Các vùng chỉ manual hoặc chưa được tự động hóa.
- Ghi rõ môi trường và giới hạn của kết quả.

## 21. Lộ trình áp dụng automation có kiểm soát

Một nhóm chưa có automation không cần bắt đầu bằng một UI suite lớn.

1. **Hiểu sản phẩm:** manual exploration để làm rõ hành vi, dữ liệu và failure mode.
2. **Chuẩn hóa test basis:** xác nhận requirement, rule, expected result và oracle.
3. **Tạo nền tảng:** chọn framework, môi trường, fixture, secret handling và reporting.
4. **Bắt đầu ở lớp phù hợp:** unit/API/component cho rule ổn định, có giá trị lặp lại.
5. **Tích hợp pipeline:** chạy smoke/regression theo mức feedback cần thiết.
6. **Bổ sung integration/E2E:** tập trung vào các ranh giới và hành trình quan trọng.
7. **Đo và cải thiện:** theo dõi flaky, maintenance, risk coverage và thời gian chẩn đoán.
8. **Tiếp tục manual exploration:** dùng hiểu biết mới để phát hiện rủi ro chưa có trong suite.

Mỗi automation cần owner, mục tiêu, test data, oracle, evidence và cách bảo trì. Nếu không ai chịu trách nhiệm khi test hỏng, suite sẽ nhanh chóng mất giá trị.

## 22. Checklist lựa chọn manual hay automated

### Mục tiêu và rủi ro
- [ ] Câu hỏi kiểm thử đã được diễn đạt rõ?
- [ ] Rủi ro và hậu quả nếu bỏ sót đã được đánh giá?
- [ ] Có cần phán đoán của con người hoặc phản hồi người dùng?
- [ ] Expected result/oracle đã đủ rõ và ổn định?

### Khả năng thực hiện
- [ ] Test có thể tạo dữ liệu và trạng thái lặp lại?
- [ ] Môi trường/dependency có thể kiểm soát?
- [ ] Có cần chạy nhiều lần, nhiều build hoặc nhiều tổ hợp?
- [ ] Lớp automation nào cung cấp bằng chứng phù hợp với chi phí thấp nhất?

### Chi phí và bảo trì
- [ ] Đã tính chi phí xây dựng, chạy, debug và bảo trì?
- [ ] Có owner và thời gian cập nhật?
- [ ] Test có thể chạy độc lập và ổn định?
- [ ] Failure message và evidence đủ để điều tra?

### Kết hợp và báo cáo
- [ ] Có exploratory/usability/manual review ở vùng cần phán đoán?
- [ ] Regression ổn định đã được tự động hóa ở mức phù hợp?
- [ ] Đã phân biệt manual execution, automated execution, test level và test type?
- [ ] Báo cáo có mẫu số, phạm vi, blocked/not run và giới hạn?

## 23. Ghi nhớ

**Kiểm thử thủ công và kiểm thử tự động hỗ trợ các mục tiêu khác nhau.** Manual testing giúp con người khám phá, diễn giải trải nghiệm, đặt câu hỏi mới và đánh giá hành vi trong ngữ cảnh. Automated testing giúp thực hiện lặp lại, kiểm tra nhất quán, mở rộng dữ liệu/tải và cung cấp regression feedback nhanh.

Chọn phương pháp theo câu hỏi cần trả lời, rủi ro, độ ổn định của requirement, khả năng tạo oracle, tần suất chạy và chi phí vòng đời. Không tự động hóa mọi thao tác, cũng không dựa hoàn toàn vào manual cho các kiểm tra lặp lại có thể thực thi ổn định. Kết hợp exploratory/usability với unit, API, integration, smoke và regression ở đúng lớp.

Một bộ automation có giá trị khi test độc lập, dữ liệu được cô lập, assertion có ý nghĩa, failure có thể chẩn đoán và có người bảo trì. Manual testing có giá trị khi mục tiêu, phạm vi, quan sát và evidence được ghi nhận. Trước khi chọn cách thực hiện, hãy hỏi: **“Tôi cần học điều gì hoặc chứng minh điều gì, con người có cần phán đoán không, và phương pháp nào cung cấp bằng chứng đáng tin cậy với chi phí hợp lý?”**
