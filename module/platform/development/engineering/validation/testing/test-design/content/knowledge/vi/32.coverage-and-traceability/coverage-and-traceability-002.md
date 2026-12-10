# Liên kết yêu cầu, rủi ro, điều kiện kiểm thử và test case

Một test case có thể chạy thành công nhưng không chứng minh được yêu cầu nào đã được kiểm tra. Ngược lại, một yêu cầu có thể được gắn với nhiều test case nhưng tất cả đều kiểm tra cùng một đường đi, bỏ qua điều kiện biên hoặc tình huống có rủi ro cao. Khi không có mối liên kết rõ ràng giữa yêu cầu, rủi ro, điều kiện kiểm thử và test case, nhóm khó biết phạm vi kiểm thử đã đủ chưa, thay đổi nào làm test bị ảnh hưởng và lỗi nào có thể tác động đến người dùng.

**Truy vết kiểm thử (test traceability)** là khả năng theo dõi mối quan hệ giữa yêu cầu và các sản phẩm kiểm thử, từ cách diễn giải yêu cầu đến điều kiện, test case, lần thực thi và bằng chứng. **Bao phủ kiểm thử (test coverage)** mô tả phần phạm vi đã được kiểm tra so với phạm vi được xác định. Hai khái niệm hỗ trợ lẫn nhau: truy vết cho biết test đang kiểm tra điều gì; đo bao phủ cho biết phần nào đã hoặc chưa được kiểm tra.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này hướng dẫn liên kết yêu cầu, rủi ro, điều kiện kiểm thử và test case để tăng độ bao phủ có ý nghĩa. Nội dung đi từ phân rã yêu cầu, xác định rủi ro, tạo test condition, xây dựng ma trận truy vết, đo coverage, phân tích tác động thay đổi đến quản lý bằng chứng và báo cáo. Mục tiêu là giúp mỗi test case có lý do tồn tại, expected result rõ ràng và liên kết có thể kiểm tra lại.

## 1. Vì sao cần liên kết yêu cầu với test case?

Yêu cầu mô tả điều hệ thống phải làm hoặc giới hạn hệ thống phải tuân thủ. Test case mô tả cách tạo điều kiện, thực hiện thao tác và xác minh kết quả. Giữa hai đầu này còn có các bước phân tích quan trọng:

1. Hiểu yêu cầu và quy tắc nghiệp vụ.
2. Xác định điều kiện hoặc hành vi cần kiểm tra.
3. Phân tích rủi ro nếu hành vi sai.
4. Chọn kỹ thuật thiết kế test phù hợp.
5. Viết test case và expected result.
6. Liên kết test với yêu cầu và rủi ro.
7. Thực thi, thu bằng chứng và cập nhật trạng thái.

Nếu bỏ qua bước trung gian, test case có thể không bao phủ đúng ý định của yêu cầu. Ví dụ, yêu cầu “chỉ chủ đơn hàng được phép hủy đơn” không chỉ cần một test chủ đơn hủy thành công. Cần thêm điều kiện người khác cùng tenant, người ở tenant khác, đơn đã giao, quyền bị thu hồi và request lặp nếu các tình huống đó nằm trong phạm vi rủi ro.

### 1.1. Truy vết giúp trả lời những câu hỏi nào?

- Mỗi yêu cầu đã có test condition chưa?
- Mỗi test condition đã có test case cụ thể chưa?
- Rủi ro nghiêm trọng đã được kiểm tra bằng test nào?
- Test case nào cần chạy lại khi yêu cầu thay đổi?
- Test nào không còn liên quan đến yêu cầu hiện hành?
- Có test case nào không có căn cứ hoặc không có mục tiêu rõ ràng?
- Yêu cầu nào chưa có bằng chứng thực thi?
- Coverage đang được tính trên phạm vi nào và theo tiêu chí nào?

### 1.2. Truy vết không chỉ là một cột Requirement ID

Một cột mã yêu cầu trong bảng test case là điểm bắt đầu, nhưng chưa đủ để quản lý phạm vi. Một test có thể xác minh nhiều điều kiện; một yêu cầu có thể cần nhiều test; một rủi ro có thể ảnh hưởng đến nhiều yêu cầu. Cần mô hình hóa quan hệ nhiều-nhiều và lưu đủ thông tin để giải thích tại sao liên kết đó tồn tại.

## 2. Chuỗi truy vết từ yêu cầu đến bằng chứng

Một chuỗi truy vết thường có các lớp:

~~~mermaid
flowchart TD
    A["Business goal / Requirement"] --> B["Rule và acceptance criteria"]
    B --> C["Risk"]
    B --> D["Test condition"]
    C --> D
    D --> E["Test case"]
    E --> F["Test data / fixture"]
    E --> G["Test procedure / automation"]
    F --> H["Test execution"]
    G --> H
    H --> I["Actual result và evidence"]
    I --> J["Defect hoặc kết luận"]
    J --> K["Coverage / release decision"]
~~~

Mỗi liên kết trả lời một câu hỏi khác nhau:
- Requirement đến rule: yêu cầu được diễn giải thành quy tắc nào?
- Rule đến risk: nếu vi phạm, hậu quả là gì?
- Rule/risk đến condition: điều kiện nào cần kiểm tra?
- Condition đến test case: test nào chứng minh điều kiện?
- Test case đến fixture/procedure: cần dữ liệu và bước nào?
- Execution đến evidence: kết quả được chứng minh bằng gì?
- Evidence đến defect/decision: có lỗi hay còn rủi ro tồn đọng nào?

### 2.1. Phân biệt các artifact

| Artifact | Mục đích | Ví dụ |
|---|---|---|
| Requirement | Điều hệ thống phải đáp ứng | REQ-ORD-014 |
| Business rule | Quy tắc chi tiết | Chỉ chủ đơn ở trạng thái cho phép mới được hủy |
| Acceptance criterion | Điều kiện chấp nhận | Chủ đơn hủy đơn PENDING được |
| Risk | Hậu quả nếu sai | Người khác hủy đơn trái phép |
| Test condition | Khía cạnh cần xác minh | Từ chối hủy đơn của người khác |
| Test case | Tình huống có đầu vào và expected | TC-ORD-AUTH-008 |
| Test data/fixture | Dữ liệu để thực hiện | User A, Order B |
| Test procedure | Cách chạy | Gọi DELETE endpoint bằng token A |
| Test execution | Một lần chạy cụ thể | RUN-2026-041 |
| Evidence | Bằng chứng kết quả | Response, DB snapshot, audit trace |
| Defect | Sai lệch được ghi nhận | BUG-482 |
| Coverage item | Đơn vị được dùng để đo | Requirement, condition hoặc risk |

Không nên gộp các artifact này thành một mô tả dài trong test case. Tách lớp giúp thay đổi yêu cầu mà không phải viết lại mọi test và giúp báo cáo coverage có mẫu số rõ ràng.

## 3. Phân rã yêu cầu thành phần có thể kiểm thử

Yêu cầu thường chứa nhiều quy tắc, điều kiện và ngoại lệ. Trước khi tạo test, hãy chia thành các phần có thể quan sát và xác minh độc lập.

### 3.1. Tìm các thành phần trong câu yêu cầu

Với câu “Khách hàng có thể hủy đơn chưa giao trong vòng 30 phút sau khi đặt; hệ thống hoàn lại phần tiền đã thu và giải phóng tồn kho”, có thể tách:

- Actor: khách hàng.
- Action: hủy đơn.
- Resource: đơn hàng.
- Điều kiện trạng thái: chưa giao.
- Điều kiện thời gian: trong vòng 30 phút sau khi đặt.
- Side effect: hoàn tiền phần đã thu.
- Side effect: giải phóng reservation.
- Kết quả không được xảy ra: đơn đã giao không bị hủy theo luồng này.
- Kết quả cần truy vết: trạng thái đơn, giao dịch hoàn tiền, tồn kho và event.

Một câu có nhiều quy tắc nên được tách thành requirement hoặc acceptance criterion riêng nếu việc xác minh và quản lý thay đổi cần độc lập.

### 3.2. Kiểm tra yêu cầu có thể kiểm thử

Một yêu cầu có thể kiểm thử cần:
- Chủ thể và phạm vi rõ.
- Hành động hoặc thuộc tính được mô tả cụ thể.
- Điều kiện kích hoạt và ngoại lệ xác định.
- Kết quả có thể quan sát.
- Ngưỡng hoặc thời hạn có đơn vị.
- Thuật ngữ được định nghĩa.
- Không chứa mâu thuẫn chưa được giải quyết.

Từ ngữ như “nhanh”, “thân thiện”, “an toàn”, “thường xuyên” hoặc “hợp lý” cần được chuyển thành tiêu chí có thể đánh giá. Ví dụ “trang danh sách phản hồi nhanh” cần ngưỡng thời gian, tải, percentile, môi trường và điều kiện đo.

### 3.3. Làm rõ điểm mơ hồ trước khi thiết kế test

Nếu “trong vòng 30 phút” chưa rõ có bao gồm đúng phút thứ 30 hay không, không nên tự chọn expected. Ghi câu hỏi cần xác nhận và trạng thái quyết định. Sau khi được phê duyệt, cập nhật acceptance criterion và các test condition bị ảnh hưởng.

Không tạo nhiều test dựa trên những cách diễn giải khác nhau rồi coi tất cả đều hợp lệ. Mơ hồ trong yêu cầu phải được xử lý như một vấn đề cần quyết định.

## 4. Xác định risk từ yêu cầu

Risk mô tả khả năng xảy ra và hậu quả của một hành vi sai, thiếu hoặc không được kiểm soát. Phân tích risk giúp chọn test condition theo mức độ quan trọng thay vì chỉ theo số lượng.

Một cách mô tả risk:

**Risk = tình huống lỗi + hậu quả + phạm vi ảnh hưởng.**

Ví dụ:
- Tình huống lỗi: người dùng tenant A truy cập được đơn tenant B.
- Hậu quả: rò rỉ dữ liệu và vi phạm quyền riêng tư.
- Phạm vi: mọi endpoint đọc, export, search và cache dùng chung resource.

### 4.1. Các yếu tố đánh giá risk

Có thể xem xét:
- Impact: mức độ hậu quả.
- Likelihood: khả năng xảy ra.
- Exposure: số người, giao dịch hoặc hệ thống có thể bị ảnh hưởng.
- Detectability: khả năng phát hiện trước khi gây hậu quả.
- Reversibility: khả năng khôi phục.
- Regulatory/contractual impact: ảnh hưởng nghĩa vụ pháp lý hoặc hợp đồng.
- Change frequency: tần suất thay đổi của thành phần.

Không có một công thức duy nhất phù hợp cho mọi dự án. Nhóm cần thống nhất thang đo và định nghĩa từng mức.

### 4.2. Ví dụ thang risk đơn giản

| Mức | Impact | Ví dụ |
|---|---|---|
| 1 - Thấp | Bất tiện nhỏ, dễ khôi phục | Sai nhãn phụ không ảnh hưởng thao tác |
| 2 - Trung bình | Gián đoạn chức năng hạn chế | Bộ lọc không áp dụng đúng cho một trường hợp ít dùng |
| 3 - Cao | Mất dữ liệu, sai giao dịch hoặc ảnh hưởng nhiều người | Hủy nhầm đơn hoặc tính sai khoản tiền |
| 4 - Nghiêm trọng | Rò rỉ dữ liệu nhạy cảm, thiệt hại tài chính lớn hoặc vi phạm nghĩa vụ | Truy cập xuyên tenant, thanh toán trùng |

Likelihood và detectability có thể dùng thang riêng. Nếu dùng phép nhân Impact × Likelihood, cần quy định rõ cách xử lý trường hợp điểm bằng nhau và không coi kết quả số học là xác suất thật.

### 4.3. Risk không phải defect

- Risk là khả năng và hậu quả của điều chưa chắc xảy ra.
- Defect là sai lệch đã quan sát được so với yêu cầu hoặc tiêu chí.
- Incident là sự kiện ảnh hưởng đã xảy ra trong môi trường vận hành.

Một risk có thể chưa có defect. Test design dùng risk để quyết định điều kiện cần kiểm tra trước khi lỗi xảy ra.

## 5. Liên kết risk với yêu cầu

Một yêu cầu có thể tạo nhiều risk; một risk có thể ảnh hưởng nhiều yêu cầu. Cần ghi rõ mối quan hệ và lý do.

Ví dụ:

| Requirement | Risk ID | Tình huống lỗi | Hậu quả |
|---|---|---|---|
| REQ-ORD-014 | RSK-ORD-01 | User khác hủy đơn | Hủy trái phép |
| REQ-ORD-014 | RSK-ORD-02 | Hủy đơn đã giao | Sai trạng thái và vận hành |
| REQ-PAY-009 | RSK-PAY-03 | Retry sau timeout tạo capture trùng | Ghi nhận tiền hai lần |
| REQ-INV-006 | RSK-INV-02 | Release reservation lặp | Sai tồn kho |
| REQ-API-011 | RSK-API-04 | Error response lộ dữ liệu | Rò rỉ thông tin |

### 5.1. Ghi risk theo điều kiện cụ thể

Tránh ghi “có thể xảy ra lỗi bảo mật” hoặc “có thể sai dữ liệu”. Hãy chỉ rõ actor, action, resource, trạng thái và hậu quả. Mô tả càng cụ thể thì test condition càng dễ suy ra.

### 5.2. Risk ngoài phạm vi yêu cầu chức năng

Một requirement phi chức năng như thời gian phản hồi, tính sẵn sàng, audit hoặc bảo mật cũng cần risk mapping. Ví dụ, timeout quá dài có thể khiến client retry và tạo giao dịch trùng; đây là liên kết giữa hiệu năng, khả năng phục hồi và tính toàn vẹn dữ liệu.

## 6. Từ requirement và risk đến test condition

Test condition là một khía cạnh, quy tắc hoặc tình huống cần được xác minh. Nó có phạm vi hẹp hơn requirement và có thể được kiểm tra bởi một hoặc nhiều test case.

Ví dụ requirement “chỉ chủ đơn được hủy đơn khi đơn chưa giao” có thể tạo các condition:
- Chủ đơn hủy đơn PENDING.
- Người khác cùng tenant hủy đơn.
- Người ở tenant khác hủy đơn.
- Chủ đơn hủy đơn đã giao.
- Chủ đơn hủy đơn ở trạng thái CANCELLED.
- Quyền bị thu hồi trước khi gửi request.
- Request hủy lặp.
- Hai request hủy đồng thời.

### 6.1. Condition phải diễn đạt điều cần chứng minh

Một condition tốt có:
- ID ổn định.
- Mô tả một quy tắc hoặc khía cạnh.
- Requirement/risk liên quan.
- Tiền điều kiện.
- Expected behavior.
- Phạm vi test level hoặc loại test nếu cần.

Ví dụ:
- COND-ORD-021: Hệ thống từ chối hủy đơn khi caller không phải owner.
- COND-ORD-022: Hệ thống từ chối hủy đơn khi trạng thái đã SHIPPED.
- COND-ORD-023: Request lặp không giải phóng tồn kho hai lần.

### 6.2. Phân biệt condition và test case

Một condition có thể cần nhiều test case để kiểm tra các lớp dữ liệu hoặc kỹ thuật khác nhau. Ví dụ condition “hệ thống từ chối hủy đơn ngoài quyền” có thể cần:
- Test owner khác.
- Test tenant khác.
- Test ID đoán được.
- Test batch endpoint.
- Test export hoặc background command nếu cùng rule được áp dụng ở đó.

Không tạo một condition riêng cho mỗi giá trị dữ liệu nếu chúng chỉ là biến thể của cùng một quy tắc. Nhưng cũng không gộp các điều kiện có expected behavior khác nhau.

## 7. Chọn kỹ thuật thiết kế test cho từng condition

Kỹ thuật test cần phù hợp với cấu trúc điều kiện.

| Cấu trúc yêu cầu | Kỹ thuật phù hợp | Ví dụ |
|---|---|---|
| Miền giá trị | Equivalence partitioning | Tuổi hợp lệ/không hợp lệ |
| Ngưỡng | Boundary value analysis | Ngay trước, tại và sau 30 phút |
| Nhiều điều kiện boolean | Decision table | Owner, trạng thái, thời hạn |
| Luồng trạng thái | State transition testing | DRAFT → CONFIRMED |
| Tổ hợp tham số | Pairwise hoặc combinatorial | Locale, role, filter |
| Hành vi theo dữ liệu | Data-driven test | Nhiều loại tài khoản |
| Rủi ro và tác động | Risk-based testing | Thanh toán, quyền, dữ liệu |
| Quan hệ input-output | Metamorphic/property-based | Sắp xếp không làm đổi tập ID |
| Đường đi trong workflow | Scenario testing | Đặt hàng đến hoàn tiền |

### 7.1. Không ép mọi requirement vào một kỹ thuật

Một điều kiện có thể cần kết hợp nhiều kỹ thuật. Ví dụ, giới hạn hủy trong 30 phút cần boundary value analysis cho thời gian, decision table cho owner và status, state transition cho trạng thái đơn và risk analysis cho payment/inventory side effects.

### 7.2. Ghi lý do chọn kỹ thuật

Trong test design, ghi kỹ thuật giúp reviewer hiểu tại sao các test case được chọn và phạm vi nào đã được bao phủ. Không cần ghi thuật ngữ cho mọi test đơn giản; nhưng với điều kiện phức tạp hoặc risk cao, lý do chọn kỹ thuật rất hữu ích.

## 8. Viết test case có liên kết truy vết

Một test case phải đủ thông tin để người khác có thể thực hiện và đánh giá độc lập.

Các trường thường dùng:
- Test Case ID.
- Requirement ID.
- Risk ID.
- Test Condition ID.
- Test technique.
- Priority.
- Preconditions.
- Test data/fixture.
- Steps hoặc request.
- Expected result.
- Evidence cần thu thập.
- Automation status.
- Execution status.

### 8.1. Ví dụ test case

~~~text
Test Case ID: TC-ORD-AUTH-008
Requirement: REQ-ORD-014
Risk: RSK-ORD-01
Condition: COND-ORD-021
Technique: Authorization / negative test
Priority: High

Preconditions:
  Order O-200 thuộc User B, Tenant B
  User A có token hợp lệ, thuộc Tenant A
  User A không có quyền quản trị xuyên tenant

Action:
  User A gửi DELETE /api/orders/O-200

Expected:
  API từ chối theo authorization contract
  Response không chứa dữ liệu đơn hàng
  Order O-200 giữ nguyên trạng thái
  Không có inventory release
  Không có OrderCancelled event
  Audit ghi nhận deny nếu policy yêu cầu

Evidence:
  HTTP response
  Database snapshot
  Inventory reservation lookup
  Event query theo correlation ID
  Audit reference
~~~

Test case này có một mục tiêu chính và các assertion liên quan. Nó liên kết trực tiếp đến yêu cầu, risk và condition.

### 8.2. Tránh test case không có expected cụ thể

“Kiểm tra API hoạt động đúng” không phải expected result. Hãy nêu status, field, trạng thái, số lượng, thứ tự hoặc invariant có thể quan sát. Nếu expected phụ thuộc policy chưa được xác nhận, ghi blocker hoặc open question thay vì tự điền.

## 9. Mô hình ma trận truy vết

Ma trận truy vết yêu cầu và kiểm thử (RTM - Requirements Traceability Matrix) là cách biểu diễn quan hệ giữa yêu cầu và các artifact kiểm thử.

Một ma trận tối thiểu có thể gồm:
- Requirement ID.
- Risk ID.
- Condition ID.
- Test Case ID.
- Test level/type.
- Priority.
- Execution status.
- Evidence/defect reference.

### 9.1. Ma trận nhiều-nhiều

| Requirement | Risk | Condition | Test case |
|---|---|---|---|
| REQ-ORD-014 | RSK-ORD-01 | COND-ORD-021 | TC-ORD-AUTH-008 |
| REQ-ORD-014 | RSK-ORD-02 | COND-ORD-022 | TC-ORD-STATE-004 |
| REQ-ORD-014 | RSK-ORD-03 | COND-ORD-023 | TC-ORD-IDEM-002 |
| REQ-PAY-009 | RSK-PAY-03 | COND-PAY-011 | TC-PAY-RETRY-006 |
| REQ-INV-006 | RSK-INV-02 | COND-INV-008 | TC-INV-RELEASE-003 |

Một test case có thể liên kết nhiều requirement nếu thực sự xác minh chúng. Tuy nhiên, cần tránh gắn test vào mọi requirement có liên quan gián tiếp chỉ để làm tăng tỷ lệ coverage.

### 9.2. Ma trận dạng hai chiều

Có thể dùng hàng là requirement và cột là test case:

| Requirement / Test | TC-01 | TC-02 | TC-03 | TC-04 |
|---|---:|---:|---:|---:|
| REQ-01 | X | X |  |  |
| REQ-02 |  | X | X |  |
| REQ-03 |  |  | X | X |
| REQ-04 |  |  |  |  |

Ký hiệu X chỉ cho biết có liên kết. Ma trận này chưa chứng minh test đã chạy hoặc pass. Cần thêm trạng thái execution và evidence.

### 9.3. Truy vết ở cấp condition

Requirement-level mapping có thể che giấu lỗ hổng nếu một yêu cầu chứa nhiều condition. Ví dụ REQ-ORD-014 có sáu condition nhưng chỉ một test thành công được gắn vào. Requirement vẫn hiện X, nhưng phần lớn hành vi chưa được kiểm tra.

Vì vậy, với requirement phức tạp hoặc risk cao, hãy truy vết xuống condition và risk thay vì chỉ dừng ở Requirement ID.

## 10. Truy vết xuôi và truy vết ngược

### 10.1. Forward traceability

Theo dõi từ requirement tới test:
- Requirement nào tạo condition nào?
- Condition nào có test case?
- Test case nào đã chạy?
- Bằng chứng nào xác nhận kết quả?

Forward trace giúp tìm requirement chưa được kiểm thử.

### 10.2. Backward traceability

Theo dõi từ test về requirement:
- Test case này tồn tại để chứng minh điều gì?
- Nó có requirement hoặc risk hợp lệ không?
- Test còn phù hợp với phiên bản requirement hiện tại không?
- Test có thể xóa hoặc hợp nhất mà không làm mất coverage không?

Backward trace giúp phát hiện test không có căn cứ, test trùng hoặc test đã lỗi thời.

### 10.3. Orphan artifacts

| Loại orphan | Ý nghĩa | Cách xử lý |
|---|---|---|
| Requirement không có condition | Chưa được phân tích thành phần kiểm thử | Phân rã hoặc ghi lý do không test |
| Condition không có test | Có khía cạnh chưa được bao phủ | Tạo test hoặc chấp nhận ngoại lệ có phê duyệt |
| Risk không có test | Rủi ro chưa có biện pháp kiểm chứng | Bổ sung condition/test hoặc mitigation |
| Test không có requirement/risk | Mục tiêu chưa rõ hoặc test kỹ thuật độc lập | Liên kết đúng hoặc giải thích mục tiêu |
| Test không có execution | Chưa có bằng chứng chạy | Lập kế hoạch thực thi |
| Execution không có evidence | Không thể xác minh kết quả | Thu bằng chứng hoặc đánh dấu không đủ dữ liệu |
| Defect không có requirement/condition | Khó đánh giá tác động | Liên kết với quy tắc bị vi phạm |

Không phải mọi test kỹ thuật đều phải gắn với một requirement chức năng. Ví dụ smoke test hạ tầng có thể liên kết với operational requirement hoặc mục tiêu vận hành. Điều quan trọng là mục tiêu và phạm vi phải được ghi rõ.

## 11. Đo coverage có mẫu số rõ ràng

Coverage là tỷ lệ của các đơn vị trong phạm vi đã được đáp ứng theo một tiêu chí cụ thể. Trước khi tính, cần xác định:
- Đơn vị đo là requirement, condition, risk, test case, decision, state transition hay code element?
- Tập nào nằm trong scope?
- Thế nào là covered?
- Trạng thái nào được tính: linked, designed, executed hay passed?
- Exclusion nào được chấp thuận?

### 11.1. Requirement coverage

\[
Requirement\ Coverage =
\frac{\text{Số requirement có ít nhất một test liên kết}}
{\text{Tổng requirement trong scope}}
\times 100\%
\]

Chỉ số này cho biết yêu cầu có được gắn test hay chưa. Nó không chứng minh mọi condition đã được kiểm tra hoặc test đã pass.

### 11.2. Test condition coverage

\[
Condition\ Coverage =
\frac{\text{Số condition có ít nhất một test case}}
{\text{Tổng condition trong scope}}
\times 100\%
\]

Condition coverage chi tiết hơn requirement coverage khi một requirement có nhiều quy tắc.

### 11.3. Risk coverage

Có thể tính tỷ lệ risk đã có test được thiết kế:

\[
Risk\ Coverage =
\frac{\text{Số risk có test case liên kết}}
{\text{Tổng risk trong scope}}
\times 100\%
\]

Nên báo cáo riêng theo mức risk. Một tỷ lệ tổng cao có thể che giấu việc các risk nghiêm trọng chưa được kiểm tra.

### 11.4. Execution coverage và pass coverage

Phân biệt:
- Designed: đã có test case.
- Executed: test đã được chạy.
- Passed: test chạy và đạt expected.
- Failed: test chạy và phát hiện sai lệch.
- Blocked: không thể kết luận do môi trường hoặc dependency.
- Not run: chưa chạy.

Ví dụ:

\[
Execution\ Coverage =
\frac{\text{Số test case đã thực thi}}
{\text{Số test case được lập kế hoạch trong scope}}
\times 100\%
\]

\[
Pass\ Rate =
\frac{\text{Số test case PASS}}
{\text{Số test case đã thực thi có kết quả PASS hoặc FAIL}}
\times 100\%
\]

Không đưa BLOCKED hoặc NOT RUN vào mẫu số pass rate nếu báo cáo định nghĩa chúng riêng. Nêu rõ cách tính để các nhóm không so sánh những con số có định nghĩa khác nhau.

## 12. Coverage không đồng nghĩa với chất lượng

Một con số 100% có thể gây hiểu nhầm nếu:
- Requirement quá chung.
- Condition chưa được phân rã.
- Test chỉ kiểm tra happy path.
- Expected result yếu.
- Test không chạy hoặc bị skip.
- Test bị disable nhưng vẫn được tính là linked.
- Risk nghiêm trọng chưa có test.
- Fixture không thể kích hoạt lỗi.
- Assertion không quan sát side effect.

Coverage là chỉ báo về phạm vi, không phải bằng chứng duy nhất về chất lượng. Cần kết hợp risk, chất lượng test design, kết quả thực thi, defect history và review.

### 12.1. Phân biệt các loại coverage

| Coverage | Đơn vị được đo | Câu hỏi |
|---|---|---|
| Requirement coverage | Requirement | Có test cho từng yêu cầu? |
| Condition coverage | Test condition | Các quy tắc đã có test? |
| Risk coverage | Risk | Rủi ro đã được kiểm tra? |
| Decision/branch coverage | Điều kiện logic | Các nhánh quyết định đã được thực hiện? |
| State transition coverage | Transition | Các chuyển trạng thái cần thiết đã được kiểm tra? |
| Data coverage | Lớp/giá trị dữ liệu | Các miền và biên đã được thử? |
| Code coverage | Statement/branch/path | Code nào đã được thực thi? |
| API/contract coverage | Endpoint/operation/response | Contract nào đã được kiểm tra? |

Không thay thế requirement coverage bằng code coverage. Code có thể chạy đủ dòng nhưng vẫn không kiểm tra đúng quy tắc nghiệp vụ.

### 12.2. Coverage có trọng số

Có thể tính chỉ số ưu tiên theo trọng số risk, nhưng phải ghi rõ công thức và mục đích.

Ví dụ:
- Critical: trọng số 5.
- High: trọng số 3.
- Medium: trọng số 2.
- Low: trọng số 1.

\[
Weighted\ Coverage =
\frac{\sum \text{trọng số của risk đã được bao phủ}}
{\sum \text{trọng số của risk trong scope}}
\times 100\%
\]

Chỉ số này hữu ích để nhìn mức bao phủ theo mức độ ảnh hưởng. Nó vẫn có thể che giấu một risk critical chưa được kiểm tra, vì vậy luôn hiển thị danh sách risk critical còn thiếu riêng.

## 13. Xác định tiêu chí “được bao phủ”

Một liên kết tồn tại chưa chắc đủ để tính covered. Nhóm cần định nghĩa tiêu chí theo từng loại coverage.

Ví dụ, một condition chỉ được xem là covered khi:
- Có ít nhất một test case có mục tiêu phù hợp.
- Test case có precondition, input và expected result.
- Test có thể thực thi trong môi trường xác định.
- Test không bị obsolete hoặc disabled.
- Có bằng chứng nếu đang báo cáo execution coverage.

Có thể dùng các trạng thái riêng:
- Not analyzed.
- Analyzed.
- Test designed.
- Ready for execution.
- Executed.
- Passed.
- Failed.
- Blocked.
- Waived/Accepted.
- Obsolete.

### 13.1. Linked không có nghĩa là passed

Ma trận có thể đánh dấu một requirement đã có test nhưng test đó đang fail. Báo cáo phải phân biệt:
- Requirement được thiết kế test.
- Requirement đã được thực thi.
- Requirement có kết quả pass.
- Requirement còn defect mở.
- Requirement được chấp nhận ngoại lệ.

Không dùng một cột Covered duy nhất nếu nó trộn nhiều trạng thái.

### 13.2. Waiver và exclusion

Một condition có thể không được test trong một release vì:
- Chức năng chưa được bật.
- Dependency chưa sẵn sàng.
- Rủi ro đã được xử lý bằng kiểm soát khác.
- Phạm vi release không bao gồm.
- Có quyết định chấp nhận rủi ro.

Ghi rõ lý do, người phê duyệt, ngày hiệu lực, phạm vi, thời hạn và điều kiện xem xét lại. Không xóa condition khỏi mẫu số một cách âm thầm để làm tăng coverage.

## 14. Ưu tiên coverage theo risk

Không phải mọi requirement đều cần cùng mức test depth. Khi thời gian có hạn, ưu tiên dựa trên hậu quả, khả năng xảy ra, độ khó phát hiện và mức độ phơi nhiễm.

### 14.1. Ví dụ ma trận ưu tiên

| Risk | Impact | Likelihood | Priority gợi ý | Hướng test |
|---|---|---|---|---|
| Truy cập xuyên tenant | Nghiêm trọng | Trung bình | Critical | Negative authorization, API, export, cache |
| Thanh toán trùng sau retry | Cao | Trung bình | High | Idempotency, timeout, concurrency |
| Sort sai ở một trường ít dùng | Trung bình | Thấp | Medium | Data fixture, sort boundary |
| Nhãn phụ hiển thị sai | Thấp | Trung bình | Low | UI assertion |

Priority cuối cùng phải theo risk assessment đã được nhóm phê duyệt. Ví dụ trên không thay thế đánh giá thực tế.

### 14.2. Độ sâu kiểm thử theo risk

Với risk cao, có thể cần:
- Positive và negative test.
- Boundary và decision table.
- State transition.
- Concurrency.
- Failure injection.
- Security test.
- Integration hoặc end-to-end evidence.
- Regression automation.

Với risk thấp, một test ở cấp phù hợp có thể đủ. Không nhân test case chỉ để tăng số lượng.

### 14.3. Residual risk

Sau khi thiết kế và chạy test, vẫn có thể còn risk chưa loại bỏ:
- Chưa test được môi trường production-like.
- Dependency sandbox không phản ánh hoàn toàn provider.
- Một số trường hợp concurrency khó tái lập.
- Test bị blocked.
- Phạm vi dữ liệu hoặc tải không đủ đại diện.

Ghi residual risk và quyết định chấp nhận/mitigation. Pass của test không đồng nghĩa risk bằng không.

## 15. Ví dụ xuyên suốt: hủy đơn trong 30 phút

Giả sử yêu cầu minh họa:

**REQ-ORD-014:** Khách hàng có thể hủy đơn ở trạng thái PENDING hoặc CONFIRMED trong vòng 30 phút từ lúc đặt; hệ thống giải phóng reservation và hoàn tiền phần đã thu theo chính sách thanh toán.

Các quy tắc cần xác nhận trong contract:
- Mốc thời gian tính từ createdAt hay thời điểm xác nhận?
- Đúng 30 phút có được hủy không?
- Timezone và precision sử dụng?
- CONFIRMED có luôn có payment hay không?
- Refund là đồng bộ hay bất đồng bộ?
- Nếu release inventory hoặc refund timeout thì trạng thái nào được giữ?
- Request lặp có idempotent không?

Không bắt đầu chốt expected result cho các điểm này trước khi chủ sở hữu yêu cầu xác nhận.

### 15.1. Phân rã requirement

| ID | Rule/acceptance criterion |
|---|---|
| REQ-ORD-014-A | Chỉ owner được yêu cầu hủy |
| REQ-ORD-014-B | Chỉ trạng thái PENDING/CONFIRMED được hủy |
| REQ-ORD-014-C | Hủy trong thời hạn 30 phút theo time rule đã xác nhận |
| REQ-ORD-014-D | Reservation được giải phóng đúng một lần |
| REQ-ORD-014-E | Khoản tiền đã thu được hoàn theo payment policy |
| REQ-ORD-014-F | Request lặp không tạo compensation trùng |

### 15.2. Xác định risk

| Risk ID | Tình huống lỗi | Hậu quả |
|---|---|---|
| RSK-ORD-01 | User khác hủy đơn | Hủy trái phép |
| RSK-ORD-02 | Hủy đơn đã giao | Sai vận hành và trạng thái |
| RSK-ORD-03 | Sai biên thời gian | Cho phép hoặc từ chối nhầm |
| RSK-ORD-04 | Release reservation lặp | Sai tồn kho |
| RSK-ORD-05 | Refund trùng | Hoàn tiền nhiều lần |
| RSK-ORD-06 | Timeout sau side effect | Không rõ kết quả, retry tạo trùng |

### 15.3. Tạo test condition

| Condition ID | Nội dung |
|---|---|
| COND-ORD-01 | Owner hủy đơn hợp lệ |
| COND-ORD-02 | Non-owner bị từ chối |
| COND-ORD-03 | Đơn ở trạng thái không cho phép bị từ chối |
| COND-ORD-04 | Thời điểm ngay trước giới hạn |
| COND-ORD-05 | Thời điểm đúng giới hạn |
| COND-ORD-06 | Thời điểm ngay sau giới hạn |
| COND-ORD-07 | Reservation chỉ được giải phóng một lần |
| COND-ORD-08 | Refund đúng số tiền còn phải hoàn |
| COND-ORD-09 | Retry sau timeout không tạo refund trùng |
| COND-ORD-10 | Trạng thái cuối được đối soát sau lỗi dependency |

### 15.4. Ma trận truy vết ví dụ

| Requirement | Risk | Condition | Test case |
|---|---|---|---|
| REQ-ORD-014-A | RSK-ORD-01 | COND-ORD-02 | TC-ORD-AUTH-008 |
| REQ-ORD-014-B | RSK-ORD-02 | COND-ORD-03 | TC-ORD-STATE-004 |
| REQ-ORD-014-C | RSK-ORD-03 | COND-ORD-04/05/06 | TC-ORD-TIME-011/012/013 |
| REQ-ORD-014-D | RSK-ORD-04 | COND-ORD-07 | TC-INV-RELEASE-003 |
| REQ-ORD-014-E | RSK-ORD-05 | COND-ORD-08 | TC-PAY-REFUND-006 |
| REQ-ORD-014-F | RSK-ORD-06 | COND-ORD-09/10 | TC-ORD-RETRY-014/015 |

### 15.5. Test case mẫu tại biên thời gian

~~~text
Test Case ID: TC-ORD-TIME-012
Requirement: REQ-ORD-014-C
Risk: RSK-ORD-03
Condition: COND-ORD-05
Technique: Boundary Value Analysis

Preconditions:
  order thuộc caller
  status = PENDING
  createdAt được cố định bằng test clock
  thời gian hiện tại = createdAt + 30 phút

Action:
  caller gửi yêu cầu hủy đơn

Expected:
  kết quả allow/deny theo quy tắc biên đã được phê duyệt
  trạng thái order theo contract
  reservation và refund theo đúng side effect được phép
  response có status và error/success schema đúng

Evidence:
  request/trace ID
  order snapshot trước/sau
  inventory reservation
  payment reference
  test clock value
~~~

Test case này không tự quyết định biên 30 phút được bao gồm hay không. Điều đó phải được xác nhận trong acceptance criterion.

## 16. Quản lý liên kết nhiều-nhiều

Trong thực tế:
- Một requirement có thể có nhiều condition.
- Một condition có thể được kiểm tra bởi nhiều test.
- Một test có thể xác minh nhiều condition.
- Một risk có thể liên quan đến nhiều requirement.
- Một test execution có thể thực hiện nhiều test case trong một suite.

Cần biểu diễn quan hệ này bằng ID hoặc liên kết có thể truy vấn, không dựa vào text search trong mô tả.

### 16.1. Khi nào một test nên liên kết nhiều requirement?

Chỉ liên kết nhiều requirement khi test có assertion cụ thể cho từng requirement. Ví dụ một end-to-end test đặt hàng có thể xác minh tạo order, giữ inventory và phát event. Nhưng nếu test chỉ assert response order, không nên gắn nó với yêu cầu inventory và event.

### 16.2. Khi nào nên tách test case?

Tách khi:
- Expected result khác nhau.
- Risk hoặc priority khác nhau đáng kể.
- Failure cần được chẩn đoán độc lập.
- Test setup quá phức tạp.
- Một test fail làm mất thông tin về nhiều quy tắc.
- Điều kiện có thể chạy ở test level khác nhau.

Có thể giữ một scenario tổng hợp cho luồng end-to-end, đồng thời có test nhỏ tập trung vào từng condition.

### 16.3. Tránh liên kết chỉ để tăng coverage

Liên kết cần phản ánh assertion thực tế. Không gắn mọi test trong một suite với mọi requirement trong module. Reviewer phải có thể mở test và chỉ ra bằng chứng cụ thể cho từng liên kết.

## 17. Truy vết với test suite và test automation

Test case có thể được tổ chức trong suite, file test hoặc pipeline. Cần giữ mapping ổn định giữa Test Case ID và implementation.

### 17.1. Một test case có thể có nhiều implementation

Ví dụ condition authorization có thể được kiểm tra ở:
- Unit test cho policy function.
- API integration test cho endpoint.
- End-to-end test cho luồng user.

Các test này có mục tiêu khác nhau. Ghi rõ test level để không đếm nhiều implementation như nhiều condition độc lập.

### 17.2. ID trong code và test management

Có thể gắn ID bằng:
- Annotation/tag.
- Test name hoặc metadata.
- Test management link.
- File mapping.
- CI report property.

Ví dụ:
~~~java
@Tag("TC-ORD-AUTH-008")
@Tag("REQ-ORD-014-A")
@Test
void nonOwnerCannotCancelOrder() {
    // Arrange, Act, Assert
}
~~~

Không nên chỉ dựa vào tên method nếu tên có thể thay đổi hoặc trùng. Giữ ID ổn định trong metadata hoặc hệ thống quản lý test.

### 17.3. Theo dõi test bị skip hoặc disable

Test bị skip vẫn có liên kết nhưng không có bằng chứng thực thi. Báo cáo cần hiển thị:
- Disabled/Skipped.
- Lý do.
- Người quyết định.
- Thời hạn xem xét lại.
- Risk còn lại.
- Test thay thế nếu có.

Không tính test disabled là executed hoặc passed.

## 18. Quản lý execution và evidence

Traceability không kết thúc khi test case được viết. Mỗi lần thực thi cần có record riêng.

### 18.1. Test execution record

Một record có thể gồm:
- Run ID.
- Build/version.
- Environment.
- Test Case ID.
- Fixture/data version.
- Start/end time.
- Status.
- Actual result.
- Evidence reference.
- Defect ID nếu fail.
- Người hoặc pipeline thực hiện.

### 18.2. Evidence đủ để tái kiểm tra

Evidence cần đủ để người khác xác minh kết luận:
- Response hoặc UI result.
- State snapshot.
- Event/queue record.
- Log/trace ID.
- Screenshot khi UI là đối tượng kiểm tra.
- Metric hoặc performance measurement.
- Test data/fixture ID.

Không cần lưu toàn bộ log hoặc payload nếu có dữ liệu nhạy cảm. Lưu reference và dữ liệu tối thiểu theo chính sách retention.

### 18.3. Phân biệt FAIL và BLOCKED

- FAIL: test đã thực thi và actual khác expected.
- BLOCKED: không thể thực thi hoặc kết luận do dependency, quyền, môi trường hoặc dữ liệu không sẵn sàng.
- NOT RUN: chưa được thực thi.
- PASS: actual đáp ứng expected.
- SKIPPED: có quyết định không chạy trong lần này.

Không đổi BLOCKED thành PASS chỉ vì không phát hiện lỗi. Báo cáo coverage phải giữ các trạng thái này riêng.

## 19. Phân tích tác động khi requirement thay đổi

Khi requirement thay đổi, truy vết giúp xác định các test, fixture, automation và evidence cần xem xét lại.

### 19.1. Thay đổi nội dung requirement

Ví dụ thời hạn hủy đơn đổi từ 30 thành 45 phút. Cần truy tìm:
- Acceptance criterion thời gian.
- Risk liên quan đến sai biên.
- Test condition trước/tại/sau 30 phút.
- Test data và fake clock.
- Test automation.
- API documentation hoặc UI message.
- Defect hoặc waiver đang mở.

Không chỉ sửa literal 30 thành 45 trong test. Cần xem quy tắc liên quan và expected side effect.

### 19.2. Thay đổi risk

Nếu mức độ ảnh hưởng tăng, có thể cần:
- Thêm negative test.
- Thêm concurrency/failure test.
- Nâng priority.
- Chạy lại test ở integration hoặc staging.
- Bổ sung evidence hoặc review.

Nếu risk giảm, ghi căn cứ và người phê duyệt; không tự xóa test quan trọng chỉ vì release hiện tại không có incident.

### 19.3. Thay đổi implementation

Một refactor có thể không đổi requirement nhưng làm thay đổi:
- Module hoặc service sở hữu logic.
- API route.
- Database schema.
- Event contract.
- Cache key.
- Test level phù hợp.

Dùng component/dependency mapping để bổ sung impact analysis bên cạnh requirement traceability.

### 19.4. Baseline và version

Giữ version hoặc baseline của:
- Requirement.
- Risk assessment.
- Test condition.
- Test case.
- Test suite.
- Build và environment.

Khi báo cáo coverage, cần nói rõ coverage theo baseline nào. Nếu requirement thay đổi giữa hai lần chạy, không gộp kết quả mà không ghi version.

## 20. Coverage cho yêu cầu phi chức năng

Requirement phi chức năng cũng cần condition, risk và test case.

| Nhóm | Requirement mẫu | Condition/Test gợi ý |
|---|---|---|
| Performance | P95 response time dưới ngưỡng | Tải đại diện, percentile, warm/cold cache |
| Security | Chỉ owner truy cập resource | Allow/deny, tenant, object-level |
| Reliability | Tác vụ phục hồi sau restart | Failure injection, checkpoint, retry |
| Availability | Dịch vụ đáp ứng SLA | Health, failover, recovery window |
| Usability | Form có thể hoàn thành bằng keyboard | Keyboard navigation, focus, validation |
| Accessibility | Nội dung có thể dùng với screen reader | Semantic structure, labels, announcements |
| Compatibility | Hỗ trợ browser được chỉ định | Browser/OS/version matrix |
| Data integrity | Không mất hoặc nhân đôi giao dịch | Constraint, retry, reconciliation |
| Privacy | Không lộ dữ liệu trong log | Redaction, trace, audit review |

### 20.1. Coverage của performance test

Ghi rõ workload, dữ liệu, concurrency, duration, percentile, error rate, resource limit và môi trường. Một test “chạy tải” không tự động bao phủ mọi yêu cầu hiệu năng.

### 20.2. Coverage của security test

Liên kết policy, threat/risk, attack surface, test condition và evidence. Không chỉ gắn một test penetration tổng quát vào mọi security requirement.

### 20.3. Coverage của reliability test

Liên kết failure mode, recovery behavior, invariant và expected final state. Test restart hoặc retry phải chỉ rõ điểm lỗi và side effect đã xảy ra.

## 21. Coverage theo decision, state và data domain

Requirement traceability cần phản ánh kỹ thuật test được dùng, đặc biệt khi một yêu cầu có nhiều điều kiện logic hoặc miền dữ liệu.

### 21.1. Decision coverage

Nếu quyết định phụ thuộc owner, trạng thái và thời hạn, lập bảng tổ hợp để bảo đảm các nhánh quan trọng được kiểm tra. Gắn từng row/rule với condition và test case ID.

### 21.2. State transition coverage

Với state machine, truy vết:
- State ban đầu.
- Event/command.
- Guard.
- Transition hợp lệ.
- Transition bị cấm.
- State đích.
- Side effect.

Không chỉ gắn test vào requirement “đơn có thể hủy”. Hãy chỉ rõ transition PENDING → CANCELLED, CONFIRMED → CANCELLED và các transition không hợp lệ.

### 21.3. Data domain coverage

Với field có miền giá trị, ghi:
- Equivalence partition.
- Boundary.
- Null/missing/empty.
- Format.
- Combination.
- Test data ID.

Một requirement có thể được linked nhưng chỉ test một giá trị điển hình. Condition-level trace giúp nhìn thấy các miền chưa được kiểm tra.

## 22. Kiểm soát thay đổi liên kết và tính toàn vẹn của RTM

Ma trận truy vết cũng là dữ liệu cần quản lý. Liên kết sai, ID trùng hoặc mapping lỗi thời có thể làm báo cáo coverage không đáng tin.

Các kiểm tra cần có:
- Requirement ID tồn tại và đúng version.
- Risk ID tồn tại.
- Condition ID có parent hợp lệ.
- Test Case ID duy nhất.
- Liên kết không trỏ tới artifact đã obsolete nếu chưa được thay thế.
- Test execution thuộc đúng test version.
- Defect liên kết với condition hoặc requirement bị vi phạm.
- Exclusion có approval và thời hạn.
- Không có orphan ngoài danh sách được chấp nhận.

### 22.1. Thay đổi ID

Nếu đổi ID, cần alias hoặc migration mapping để lịch sử execution và defect không mất liên kết. Không tái sử dụng ID cũ cho một requirement khác.

### 22.2. Version hóa test case

Khi thay đổi input, expected hoặc precondition có ý nghĩa, cần quản lý version hoặc revision. Execution cũ phải trỏ đến revision đã chạy, không tự động được xem là bằng chứng cho revision mới.

### 22.3. Kiểm tra consistency tự động

Có thể dùng script hoặc test quản lý dữ liệu để phát hiện:
- ID trùng.
- Liên kết không tồn tại.
- Test không có requirement/risk.
- Requirement không có condition.
- Condition không có test.
- Test đã disabled nhưng vẫn tính trong coverage.
- Evidence thiếu cho execution đã kết thúc.

Các kiểm tra dữ liệu RTM không thay thế review nội dung liên kết. Script có thể xác nhận ID tồn tại, nhưng không biết test có thực sự chứng minh requirement hay không.

## 23. Báo cáo coverage cho quyết định release

Báo cáo nên cho thấy phạm vi, chất lượng liên kết, trạng thái thực thi và risk còn lại.

### 23.1. Các chỉ số nên báo cáo riêng

- Requirement coverage.
- Condition coverage.
- Risk coverage theo mức.
- Test execution coverage.
- Pass/fail/blocked/not-run.
- Defect theo severity và requirement.
- Critical condition chưa test.
- Waiver/exclusion đang hiệu lực.
- Coverage theo component, release hoặc test level.

### 23.2. Ví dụ báo cáo

Giả sử một release có:
- 40 requirements trong scope.
- 36 requirements có test liên kết.
- 52 conditions trong scope.
- 45 conditions có test case.
- 20 risks, trong đó 5 critical/high.
- 18 risks có test case.
- 80 test cases được lập kế hoạch.
- 72 đã chạy: 65 pass, 5 fail, 2 blocked.

Có thể báo cáo:

| Chỉ số | Kết quả | Diễn giải |
|---|---:|---|
| Requirement coverage | 90% | 36/40 có test liên kết |
| Condition coverage | 86,5% | 45/52 có test |
| Risk coverage | 90% | 18/20 có test |
| Execution coverage | 90% | 72/80 đã chạy |
| Pass rate | 92,9% | 65/70 kết quả pass/fail |
| Blocked | 2 | Cần xử lý trước quyết định cuối |

Pass rate ở đây dùng 70 test có kết quả PASS hoặc FAIL; 2 BLOCKED không nằm trong mẫu số. Báo cáo phải công bố quy tắc tính này.

Không thể kết luận release an toàn chỉ từ các tỷ lệ. Cần xem 4 requirement chưa có test, 7 condition chưa được cover, risk nào còn thiếu, 5 test fail và 2 test blocked.

### 23.3. Trình bày gap theo risk

Bảng gap hữu ích hơn một con số tổng:

| Gap | Risk | Mức | Trạng thái | Quyết định cần có |
|---|---|---|---|---|
| COND-SEC-014 chưa có test | Truy cập xuyên tenant | Critical | Open | Bổ sung test trước release |
| COND-PAY-008 blocked | Refund timeout | High | Blocked | Khôi phục sandbox/provider |
| COND-UI-021 chưa test | Nhãn phụ sai | Low | Open | Đánh giá có thể hoãn |
| REQ-OPS-004 waiver | Metric dashboard | Medium | Approved đến ngày X | Xem xét trước release sau |

### 23.4. Exit criteria

Release criteria có thể quy định:
- Tất cả critical requirements có test đã pass.
- Không còn defect blocker/critical chưa xử lý.
- Risk high còn lại có quyết định chấp nhận được phê duyệt.
- Blocked test có phương án thay thế hoặc được chấp nhận rõ.
- Evidence và baseline được lưu.
- Coverage đạt ngưỡng đã thống nhất.

Ngưỡng và quyền phê duyệt phải do tổ chức xác định, không áp dụng một tỷ lệ chung cho mọi dự án.

## 24. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ gắn Test Case ID vào Requirement ID | Bỏ qua condition và risk | Truy vết xuống condition/risk |
| Một test được gắn với mọi requirement | Coverage bị thổi phồng | Chỉ link khi có assertion cụ thể |
| Coi linked là passed | Báo cáo sai trạng thái | Tách designed, executed, passed |
| Tính coverage không nêu mẫu số | Không thể so sánh | Công bố scope và denominator |
| Chỉ đo requirement coverage | Bỏ sót condition bên trong | Đo thêm condition/risk coverage |
| Dùng code coverage thay requirement coverage | Không chứng minh nghiệp vụ | Báo cáo từng loại riêng |
| Không truy vết ngược | Test lỗi thời vẫn tồn tại | Kiểm tra orphan test |
| Không cập nhật khi requirement đổi | Test kiểm tra quy tắc cũ | Change impact analysis |
| Không lưu version | Execution cũ bị gắn nhầm với test mới | Version hóa artifact |
| Bỏ test blocked khỏi báo cáo | Che giấu gap | Hiển thị blocked riêng |
| Loại requirement khỏi scope không có phê duyệt | Tăng coverage giả tạo | Ghi waiver/exclusion |
| Chỉ test happy path | Bỏ sót rủi ro quan trọng | Risk-based negative/boundary/state tests |
| Không giữ evidence | Không thể kiểm chứng kết quả | Lưu execution record và reference |
| Chỉ dùng matrix thủ công | Liên kết nhanh lỗi thời | Kiểm tra consistency định kỳ |
| Đếm nhiều implementation là nhiều condition | Coverage bị hiểu sai | Phân biệt condition và test level |

## 25. Quy trình xây dựng ma trận truy vết

1. Xác định baseline requirement và phạm vi release.
2. Kiểm tra requirement có rõ và testable không.
3. Phân rã requirement thành rule và acceptance criteria.
4. Đánh giá risk cho từng rule hoặc nhóm rule.
5. Tạo test condition từ requirement và risk.
6. Chọn kỹ thuật thiết kế test phù hợp.
7. Viết test case có input, precondition, steps và expected result.
8. Gắn Requirement ID, Risk ID và Condition ID.
9. Liên kết fixture, automation và test level.
10. Review forward trace và backward trace.
11. Định nghĩa coverage scope, denominator và tiêu chí covered.
12. Thực thi, lưu evidence và cập nhật status.
13. Phân tích gap, defect và residual risk.
14. Cập nhật mapping khi requirement, risk hoặc test thay đổi.

### 25.1. Review liên kết

Với mỗi liên kết, reviewer nên hỏi:
- Test có thực sự xác minh requirement không?
- Assertion nào chứng minh điều đó?
- Có condition quan trọng nào chưa có test?
- Test có risk tương ứng không?
- Có thể chạy và thu evidence không?
- Expected có dựa trên requirement đã phê duyệt không?

### 25.2. Duy trì ma trận trong suốt vòng đời

Cập nhật mapping khi:
- Requirement được thêm, sửa hoặc xóa.
- Risk thay đổi mức độ.
- Test case được thêm, tách, gộp hoặc retire.
- Test automation đổi ID hoặc cấu trúc.
- Defect phát hiện một condition bị thiếu.
- Release scope hoặc acceptance criteria thay đổi.

Không đợi đến cuối dự án mới tạo RTM từ trí nhớ. Truy vết nên được cập nhật cùng lúc với thay đổi artifact.

## 26. Mẫu cấu trúc dữ liệu truy vết

Có thể lưu mapping trong test management tool, spreadsheet hoặc hệ thống quản lý yêu cầu. Cấu trúc tối thiểu:

~~~text
Requirement:
  id: REQ-ORD-014
  version: 3
  statement: Customer may cancel eligible order within approved time window

Risk:
  id: RSK-ORD-03
  impact: HIGH
  likelihood: MEDIUM
  description: Incorrect time boundary permits or rejects cancellation

Condition:
  id: COND-ORD-05
  requirementIds:
    - REQ-ORD-014
  riskIds:
    - RSK-ORD-03
  technique: BOUNDARY_VALUE_ANALYSIS

TestCase:
  id: TC-ORD-TIME-012
  conditionIds:
    - COND-ORD-05
  priority: HIGH
  testLevel: API
  automation: AUTOMATED
  expected: Decision follows approved boundary rule

Execution:
  runId: RUN-2026-041
  testCaseId: TC-ORD-TIME-012
  testRevision: 2
  build: BUILD-245
  status: PASS
  evidence:
    - response-reference
    - state-snapshot-reference
~~~

Ví dụ này minh họa quan hệ. Tên field thực tế cần theo công cụ và schema của dự án. Không lưu secret hoặc payload nhạy cảm trong mapping.

## 27. Các vai trò trong quản lý truy vết

Trách nhiệm có thể phân chia như sau:

| Vai trò | Trách nhiệm |
|---|---|
| Product/business owner | Làm rõ yêu cầu và chấp nhận quy tắc |
| Business analyst | Phân rã rule, acceptance criteria và ID |
| Risk owner | Đánh giá impact, likelihood và residual risk |
| Test analyst | Tạo condition, kỹ thuật và test case |
| Developer | Làm rõ implementation behavior và unit-level evidence |
| Automation engineer | Liên kết test case với implementation/pipeline |
| Test lead | Review coverage, gap và báo cáo |
| Release owner | Quyết định theo exit criteria và risk được phê duyệt |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ. Điều quan trọng là trách nhiệm phê duyệt risk và chấp nhận waiver phải rõ ràng.

## 28. Checklist review coverage và traceability

**Requirement**
- Requirement có ID ổn định và version?
- Nội dung có thể kiểm thử?
- Rule, acceptance criteria và ngoại lệ đã được tách?
- Điểm mơ hồ đã được xác nhận?

**Risk**
- Risk có mô tả tình huống và hậu quả?
- Impact/likelihood và mức ưu tiên có căn cứ?
- Risk critical/high đã có condition và test?
- Residual risk có owner và quyết định?

**Condition và test case**
- Mỗi condition có expected behavior?
- Kỹ thuật test phù hợp với cấu trúc điều kiện?
- Test có precondition, input, steps và expected rõ?
- Assertion chứng minh liên kết requirement?
- Test có kiểm tra negative path, boundary và side effect khi cần?

**Traceability**
- Có forward và backward trace?
- Requirement/risk/condition/test ID liên kết đúng version?
- Orphan artifact đã được xem xét?
- Test disabled, blocked và waived được phân biệt?
- Thay đổi requirement có impact analysis?

**Coverage và execution**
- Coverage scope và denominator được công bố?
- Requirement, condition và risk coverage được tách?
- Designed, executed, passed, failed, blocked và not run được phân biệt?
- Evidence gắn với run, build và test revision?
- Gap critical được hiển thị riêng?
- Exit criteria có owner và approval?

**Duy trì**
- Mapping được cập nhật cùng thay đổi?
- ID không bị tái sử dụng?
- Có kiểm tra liên kết lỗi hoặc trùng?
- Evidence và dữ liệu nhạy cảm tuân theo retention policy?

## 29. Kết luận

Liên kết yêu cầu, rủi ro, điều kiện kiểm thử và test case giúp nhóm biết mỗi test được tạo ra để chứng minh điều gì, phần nào đã được kiểm tra và gap nào còn tồn tại. Truy vết cần đi từ requirement qua rule, risk và condition đến test case, fixture, execution và evidence; đồng thời cần có khả năng truy ngược từ test về yêu cầu để phát hiện test không còn căn cứ.

Coverage chỉ có ý nghĩa khi đơn vị đo, phạm vi, mẫu số và tiêu chí covered được định nghĩa rõ. Hãy phân biệt requirement coverage, condition coverage, risk coverage, execution coverage và pass rate; không dùng một tỷ lệ tổng để che giấu risk nghiêm trọng hoặc test blocked. Khi ma trận được duy trì theo version, liên kết dựa trên assertion thực tế và bằng chứng được lưu theo từng lần chạy, nhóm có thể đánh giá phạm vi kiểm thử, phân tích tác động thay đổi và đưa ra quyết định release dựa trên dữ liệu có thể kiểm chứng.
