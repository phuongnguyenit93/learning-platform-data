# Phân biệt test dư thừa với test tương tự nhưng bắt lỗi khác

Trong một bộ test lớn, nhiều test có thể trông rất giống nhau: cùng gọi một API, mở cùng màn hình, dùng dữ liệu gần giống hoặc kiểm tra cùng một trường kết quả. Điều đó chưa đủ để kết luận chúng dư thừa. Hai test chỉ thực sự trùng lặp khi chúng cung cấp gần như cùng bằng chứng về cùng hành vi và cùng nhóm lỗi có thể phát hiện. Ngược lại, các test có vẻ tương tự vẫn có thể bảo vệ những quy tắc, đường đi, rủi ro hoặc failure mode khác nhau.

Ví dụ, hai test đăng nhập đều nhập email và mật khẩu rồi kiểm tra HTTP 200 có thể là trùng nếu cùng điều kiện và cùng mục tiêu. Nhưng một test đăng nhập bằng mật khẩu hợp lệ và một test xác minh session không còn sử dụng được sau khi đăng xuất bảo vệ hai thuộc tính bảo mật khác nhau. Xóa test thứ hai chỉ vì giao diện và endpoint giống nhau sẽ làm giảm khả năng phát hiện lỗi.

Rà soát test cần dựa trên bằng chứng về giá trị phát hiện lỗi, không chỉ dựa trên tên test, số dòng code hoặc mức độ giống nhau của bước thực hiện. Bài học này hướng dẫn so sánh requirement, risk, failure mode, test data, oracle, execution layer và khả năng chẩn đoán để quyết định giữ riêng, hợp nhất, tham số hóa hoặc loại bỏ một test.

Sau bài học, người học có thể:

- Phân biệt test dư thừa, test tương tự, test bổ sung và test lặp có chủ đích.
- So sánh test theo requirement, quy tắc, rủi ro, failure mode và oracle.
- Nhận diện các test trông giống nhau nhưng đi qua nhánh hoặc trạng thái khác nhau.
- Đánh giá giá trị tăng thêm của một test so với phần coverage đã có.
- Dùng ma trận truy vết, fault model và mutation evidence để hỗ trợ quyết định.
- Xác định khi nào nên giữ test riêng, hợp nhất hoặc tham số hóa.
- Bảo toàn khả năng chẩn đoán và cô lập lỗi khi tối giản suite.
- Ghi lý do thay đổi và xác minh coverage sau khi refactor test.

## 1. Test giống nhau không đồng nghĩa với test dư thừa

Hai test có thể giống nhau ở bề mặt nhưng khác nhau ở thuộc tính được bảo vệ. Ngược lại, hai test có tên và code khác nhau vẫn có thể kiểm tra cùng một điều kiện, cùng dữ liệu và cùng expected result.

### 1.1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Cách xử lý thường gặp |
|---|---|---|
| Test dư thừa (redundant) | Không bổ sung bằng chứng hoặc khả năng phát hiện lỗi đáng kể so với test khác | Có thể loại bỏ hoặc hợp nhất sau khi xác minh |
| Test tương tự (similar) | Có bước, dữ liệu hoặc cấu trúc giống nhau nhưng có thể kiểm tra hành vi khác | So sánh failure mode và oracle trước khi quyết định |
| Test bổ sung (complementary) | Mỗi test kiểm tra một phần khác nhau của cùng requirement hoặc workflow | Thường giữ cả hai |
| Test lặp có chủ đích (repeat/reliability) | Lặp cùng điều kiện để đánh giá độ ổn định, race hoặc xác suất lỗi | Giữ theo mục tiêu reliability; không coi là duplicate đơn thuần |
| Test hồi quy (regression) | Giữ bằng chứng cho defect đã từng xảy ra | Giữ nếu vẫn bảo vệ rủi ro hoặc có giá trị lịch sử rõ |
| Test thay thế (alternative) | Các test dùng cách tiếp cận khác nhau để xác minh cùng thuộc tính | Chọn theo phạm vi, độ tin cậy, chi phí và khả năng chẩn đoán |

### 1.2. Một số dấu hiệu không đủ để kết luận dư thừa

- Cùng gọi một endpoint.
- Cùng mở một màn hình.
- Cùng dùng một loại tài khoản.
- Có nhiều dòng setup giống nhau.
- Có assertion giống nhau ở cuối test.
- Cùng được gắn một requirement ID.
- Một test chạy nhanh hơn test kia.
- Hai test có tên gần giống nhau.

Những dấu hiệu này chỉ giúp tìm cặp test cần review. Chúng không chứng minh hai test bắt được cùng lỗi.

### 1.3. Câu hỏi cốt lõi

Hãy hỏi: **Nếu một defect cụ thể xuất hiện, test nào sẽ phát hiện? Hai test có thể phát hiện những defect khác nhau không?**

Nếu có defect mà test A phát hiện nhưng test B không phát hiện, hai test có giá trị bổ sung trong failure model đó. Nếu mọi hành vi và failure mode quan trọng đều được test B bao phủ với chất lượng tương đương, test A có thể dư thừa.

## 2. Phân tích test theo nhiều chiều

Không nên so sánh test chỉ theo input và output. Một cặp test cần được đánh giá trên nhiều chiều vì một thay đổi nhỏ trong precondition có thể làm thay đổi đường đi nội bộ hoặc quy tắc được kích hoạt.

### 2.1. Các chiều so sánh

| Chiều | Câu hỏi cần trả lời |
|---|---|
| Requirement/rule | Hai test bảo vệ cùng requirement và cùng quy tắc chi tiết không? |
| User/business outcome | Kết quả nghiệp vụ mà test bảo vệ có giống nhau không? |
| Preconditions/state | Trạng thái ban đầu có giống nhau không? |
| Input partition/boundary | Input thuộc cùng lớp tương đương và cùng vùng biên không? |
| Execution path | Hai test có đi qua cùng nhánh, service, transaction hoặc dependency không? |
| Failure mode | Chúng có phát hiện cùng loại lỗi không? |
| Oracle/assertion | Tiêu chí pass/fail có xác minh cùng thuộc tính không? |
| Environment/dependency | Chúng có kiểm tra cùng môi trường, protocol hoặc tích hợp thật không? |
| Timing/concurrency | Có khác biệt về timeout, thứ tự, retry hoặc cạnh tranh không? |
| Security/risk | Có khác quyền, tenant, dữ liệu nhạy cảm hoặc mức tác động không? |
| Diagnostic value | Khi fail, mỗi test có cung cấp bằng chứng hoặc khoanh vùng khác nhau không? |
| Repeatability | Một test có mục tiêu lặp để phát hiện lỗi xác suất hoặc flaky không? |

### 2.2. Không cần mọi chiều đều khác mới là test bổ sung

Chỉ một khác biệt quan trọng cũng có thể làm hai test cần được giữ riêng. Ví dụ cùng input và endpoint nhưng một test chạy với role quản trị, test còn lại với role người dùng thường. Khác biệt authorization có thể tạo failure mode riêng.

Ngược lại, khác biệt không có ý nghĩa với mục tiêu test không nhất thiết tạo thêm coverage. Ví dụ hai test dùng hai tên hiển thị khác nhau nhưng vẫn thuộc cùng lớp dữ liệu, cùng trạng thái và cùng expected behavior có thể chỉ là biến thể dữ liệu không bổ sung giá trị.

### 2.3. Bằng chứng quan trọng hơn cảm nhận

Kết luận nên dựa trên test design, requirement, code path, defect history, mutation/fault analysis và kết quả chạy. Không kết luận “duplicate” chỉ vì người review thấy hai test nhìn giống nhau.

## 3. Failure mode là cơ sở để đánh giá giá trị khác biệt

Failure mode là cách một thành phần hoặc quy trình có thể thất bại. Test có giá trị khi có khả năng phát hiện một hoặc nhiều failure mode quan trọng bằng oracle đủ mạnh.

### 3.1. Ví dụ với đăng nhập

| Test | Điều kiện | Failure mode được nhắm tới |
|---|---|---|
| AUTH-01 | Email và mật khẩu hợp lệ | Người dùng hợp lệ bị từ chối hoặc không tạo được session |
| AUTH-02 | Mật khẩu sai | Hệ thống chấp nhận credential sai |
| AUTH-03 | Tài khoản bị khóa | Tài khoản bị khóa vẫn đăng nhập được |
| AUTH-04 | Đăng xuất rồi dùng lại session cũ | Session đã thu hồi vẫn được chấp nhận |
| AUTH-05 | Người dùng thường truy cập chức năng quản trị | Kiểm tra quyền bị bỏ qua |

Các test đều có thể gọi endpoint đăng nhập hoặc liên quan tới session, nhưng failure mode khác nhau. Chúng không dư thừa chỉ vì cùng thuộc nhóm Authentication.

### 3.2. Một test có thể bao phủ nhiều failure mode, nhưng cần chứng minh

Một test end-to-end có thể kiểm tra nhiều quy tắc trong một workflow. Tuy nhiên, nếu test dừng ở assertion cuối cùng, một lỗi trung gian có thể bị che hoặc khó xác định. Cần xem nó có thật sự kiểm tra từng invariant hay chỉ tình cờ đi qua các bước.

### 3.3. Dùng defect history

Nếu hai test từng bắt hai defect khác nhau, đó là bằng chứng mạnh cho thấy chúng có thể bảo vệ failure mode riêng. Tuy nhiên, lịch sử defect không phải điều kiện duy nhất: một test chưa từng bắt defect vẫn có thể cần thiết nếu nó bao phủ một rủi ro chưa từng xảy ra.

## 4. Requirement và rule granularity

Một requirement cấp cao thường chứa nhiều quy tắc chi tiết. Hai test cùng liên kết tới requirement ID không có nghĩa là chúng kiểm tra cùng một rule.

Ví dụ requirement:

> Hệ thống cho phép người dùng cập nhật thông tin đơn hàng khi đơn chưa được bàn giao.

Các rule có thể gồm:

- Chủ đơn được phép cập nhật.
- Người không phải chủ đơn không được cập nhật.
- Đơn đã bàn giao không được cập nhật.
- Địa chỉ mới phải hợp lệ.
- Thay đổi phải được lưu và hiển thị sau khi tải lại.
- Cập nhật đồng thời phải phát hiện xung đột.

Nếu test A kiểm tra owner, test B kiểm tra trạng thái đơn và test C kiểm tra optimistic locking, chúng cùng trace tới một requirement nhưng không dư thừa.

### 4.1. Truy vết tới rule cụ thể

Nên liên kết test với requirement và rule ID chi tiết nếu có. Nếu chỉ dùng một requirement ID lớn, việc đánh giá coverage overlap sẽ khó và dễ loại nhầm test.

### 4.2. Kiểm tra cả điều kiện dương và âm

Một test cập nhật thành công không chứng minh hệ thống từ chối cập nhật khi điều kiện không hợp lệ. Test positive và negative thường bảo vệ các failure mode khác nhau.

## 5. Input và boundary có thể tạo test tương tự nhưng không trùng

Hai test cùng gọi một hàm validation có thể kiểm tra các vùng input khác nhau.

Ví dụ trường số lượng chấp nhận từ 1 tới 10:

| Test | Input | Thuộc tính được kiểm tra |
|---|---:|---|
| QTY-01 | 5 | Giá trị hợp lệ ở giữa miền |
| QTY-02 | 1 | Biên dưới hợp lệ |
| QTY-03 | 0 | Ngay dưới biên dưới |
| QTY-04 | 10 | Biên trên hợp lệ |
| QTY-05 | 11 | Ngay trên biên trên |
| QTY-06 | null | Thiếu giá trị |
| QTY-07 | "2" | Sai kiểu hoặc coercion theo hợp đồng |

Nếu test QTY-01 và QTY-02 cùng chỉ kiểm tra giá trị hợp lệ nhưng không có quy tắc khác, có thể xem xét tham số hóa hoặc loại một test tùy mục tiêu. Không được loại QTY-03 hoặc QTY-05 chỉ vì chúng cùng kỳ vọng lỗi; chúng kiểm tra hai biên khác nhau.

### 5.1. Cùng kết quả không có nghĩa cùng điều kiện

Nhiều test có thể cùng kỳ vọng HTTP 400 nhưng kiểm tra các error code, field, rule hoặc nhánh validation khác nhau. Assertion chỉ kiểm tra status code có thể quá yếu để phân biệt chúng.

### 5.2. Oracle phải đủ chi tiết

Nếu test chỉ assert “request bị từ chối”, nó có thể pass khi hệ thống từ chối nhầm vì một lý do khác. Cần kiểm tra error code, field path, state sau request và side effect không xảy ra theo hợp đồng.

## 6. Test tương tự nhưng khác trạng thái và chuyển trạng thái

Một thao tác có thể có kết quả khác nhau tùy trạng thái ban đầu.

Ví dụ hủy đơn hàng:

| Test | Trạng thái trước | Hành động | Failure mode |
|---|---|---|---|
| ORD-CAN-01 | PENDING | Hủy đơn | Không hủy được đơn đang chờ dù rule cho phép |
| ORD-CAN-02 | PAID | Hủy đơn | Không xử lý hoàn tiền hoặc xử lý sai tiền |
| ORD-CAN-03 | SHIPPED | Hủy đơn | Hủy trái phép sau khi bàn giao |
| ORD-CAN-04 | CANCELLED | Hủy lại | Lặp side effect hoặc thay đổi trạng thái sai |

Các test cùng gọi thao tác hủy đơn, nhưng trạng thái đầu vào làm thay đổi quy tắc và tác động. Chúng là các test condition khác nhau.

### 6.1. Kiểm tra state transition

Để đánh giá trùng lặp, so sánh:

- State nguồn.
- Event/hành động.
- Guard condition.
- State đích mong đợi.
- Side effect.
- Các transition bị cấm.

Hai test có cùng action nhưng khác state hoặc guard có thể bắt lỗi khác nhau.

## 7. Test cùng API nhưng khác rủi ro và security boundary

Một endpoint có thể được gọi từ nhiều vai trò, tenant hoặc mức quyền. Những test này thường có cấu trúc gần giống nhau nhưng không nên gộp thành một assertion chung.

### 7.1. Ví dụ truy cập tài nguyên

| Test | Principal | Resource | Điều được bảo vệ |
|---|---|---|---|
| SEC-01 | Owner | Tài nguyên của mình | Truy cập hợp lệ được phép |
| SEC-02 | User khác | Tài nguyên người khác | Object-level authorization |
| SEC-03 | Admin | Tài nguyên trong phạm vi quản trị | Quyền quản trị theo policy |
| SEC-04 | Tenant A | Tài nguyên Tenant B | Tenant isolation |
| SEC-05 | Anonymous | Tài nguyên yêu cầu đăng nhập | Authentication enforcement |

Test SEC-02 và SEC-04 có thể dùng hai user khác nhau nhưng bảo vệ hai ranh giới quyền khác nhau. Một test không thay thế test còn lại nếu policy phân biệt ownership và tenant.

### 7.2. Tránh gộp làm mất bằng chứng security

Nếu gộp tất cả trường hợp vào một test tham số hóa, vẫn cần báo cáo riêng từng role/tenant và giữ assertion riêng. Không để một case pass làm toàn bộ parameterized test trông như đã bao phủ tất cả khi một biến thể không chạy.

## 8. Test tương tự nhưng chạy ở các tầng khác nhau

Một quy tắc có thể được kiểm tra ở unit, integration, contract và end-to-end. Các test này có thể lặp một số assertion nhưng bằng chứng không tương đương.

| Tầng | Bằng chứng chính | Giới hạn |
|---|---|---|
| Unit | Logic hoặc nhánh code hoạt động với dependency được kiểm soát | Không chứng minh tích hợp thật |
| Integration | Thành phần phối hợp với database, queue hoặc dependency thật trong môi trường test | Không đại diện toàn bộ hành trình người dùng |
| Contract | Consumer/provider tuân thủ cấu trúc và semantics giao tiếp đã công bố | Không chứng minh mọi runtime behavior |
| End-to-end | Luồng từ giao diện/API tới kết quả nghiệp vụ | Có thể chậm, khó chẩn đoán và ít bao phủ tổ hợp |
| Exploratory/manual | Hành vi thực tế, vấn đề khó mô hình hóa và khả năng hiểu của người dùng | Khó lặp lại và đo lường tự động |

Ví dụ, unit test kiểm tra hàm tính tổng đơn và integration test kiểm tra tổng được lưu đúng vào database. Chúng có thể cùng assert tổng tiền nhưng kiểm tra các failure mode khác nhau.

### 8.1. Assertion giống nhau không làm bằng chứng giống nhau

Unit test có thể pass dù mapping ORM sai hoặc transaction không commit. Integration test mới kiểm tra được đường ghi thật. Không xóa integration test chỉ vì unit test có assertion về cùng trường dữ liệu.

### 8.2. Tránh lặp toàn bộ logic ở mọi tầng

Ngược lại, không cần nhân bản mọi biến thể input ở end-to-end nếu unit/contract test đã kiểm tra chi tiết và E2E chỉ cần xác minh một số luồng đại diện. Phân chia theo mục tiêu và rủi ro, không theo quy tắc cứng rằng mọi test phải tồn tại ở mọi tầng.

## 9. Test lặp có chủ đích để phát hiện lỗi xác suất

Có những test được chạy nhiều lần với cùng hoặc biến thể điều kiện nhằm phát hiện lỗi không xuất hiện ở mọi lần chạy.

Ví dụ:

- Race condition phụ thuộc lịch thread.
- Flaky integration do xử lý bất đồng bộ.
- Tính ổn định của retry và recovery.
- Kiểm tra hệ thống không rò rỉ tài nguyên sau nhiều vòng.
- Đánh giá phân phối latency hoặc tỷ lệ lỗi.

Các lần lặp có thể dùng cùng test logic nhưng có mục tiêu reliability. Không nên xóa chúng như duplicate nếu số lần chạy, thời gian quan sát hoặc xác suất phát hiện là một phần của requirement.

### 9.1. Phân biệt repetition với duplicate

- Duplicate: chạy lại cùng một test không tạo thêm bằng chứng đáng kể và không có mục tiêu lặp được xác định.
- Repetition có chủ đích: số lần chạy, điều kiện tải, seed hoặc khoảng thời gian được chọn để đánh giá độ ổn định.

Ghi rõ mục tiêu, số lần lặp và tiêu chí thống kê. Không nhân bản file test nhiều lần nếu framework có cơ chế lặp hoặc stress run phù hợp.

## 10. Oracle và độ mạnh của assertion

Oracle là tiêu chí xác định kết quả thực tế có đúng hay không. Hai test chỉ có thể được xem là tương đương về bằng chứng nếu oracle của chúng kiểm tra đủ các thuộc tính cần thiết.

### 10.1. Assertion quá yếu tạo cảm giác trùng lặp

Hai test cùng assert HTTP 200 có thể trông giống nhau, nhưng cả hai đều có thể bỏ sót lỗi payload, quyền hoặc side effect. Trước khi loại một test, kiểm tra oracle có bao phủ:

- Status/result category.
- Error code hoặc business outcome.
- Dữ liệu trả về.
- Dữ liệu được lưu.
- State transition.
- Side effect.
- Quyền và ranh giới tenant.
- Tính idempotent hoặc khả năng retry nếu liên quan.

### 10.2. Test không có assertion phân biệt

Nếu test A và B có input khác nhau nhưng cùng chỉ kiểm tra response không rỗng, có thể chúng không chứng minh được quy tắc dự kiến. Không nên giữ nhiều test yếu chỉ để tăng số lượng. Hãy sửa oracle trước khi quyết định trùng lặp.

### 10.3. Một test có nhiều assertion không tự động tốt hơn

Gộp nhiều hành vi vào một test lớn có thể làm test khó chẩn đoán. Nếu assertion đầu fail, các thuộc tính sau không được kiểm tra. Nên cân nhắc tách test khi mỗi thuộc tính có failure mode hoặc mức rủi ro độc lập.

## 11. Đánh giá coverage overlap và giá trị tăng thêm

Coverage overlap là phần requirement, rule, branch hoặc failure mode được nhiều test cùng bao phủ. Overlap không mặc nhiên xấu: một thuộc tính quan trọng có thể cần nhiều lớp bảo vệ. Cần phân biệt overlap có chủ đích với lặp lại không tạo thêm giá trị.

### 11.1. Ma trận test và failure mode

Ví dụ quản lý đơn hàng:

| Test | Không đủ quyền | Sai trạng thái | Sai dữ liệu biên | DB không commit | Retry trùng |
|---|---:|---:|---:|---:|---:|
| ORD-01: cập nhật hợp lệ |  |  |  | ✓ |  |
| ORD-02: user khác cập nhật | ✓ |  |  |  |  |
| ORD-03: đơn đã giao |  | ✓ |  |  |  |
| ORD-04: số lượng tại biên |  |  | ✓ |  |  |
| ORD-05: timeout sau commit |  |  |  | ✓ | ✓ |
| ORD-06: cập nhật hợp lệ với cùng dữ liệu ORD-01 |  |  |  | ✓ |  |

ORD-01 và ORD-06 có thể dư thừa nếu chúng cùng setup, cùng đường đi, cùng oracle và không có mục tiêu lặp. ORD-05 có assertion về retry/idempotency và kết quả commit không rõ nên không thể thay bằng test cập nhật thành công thông thường.

### 11.2. Incremental coverage

Giá trị tăng thêm của test là phần rủi ro, requirement hoặc failure mode mà nó bổ sung so với suite hiện tại. Có thể đánh giá định tính:

- Test mới có bảo vệ rule chưa có test nào bảo vệ không?
- Có phát hiện mutation/fault mà test hiện tại không phát hiện không?
- Có bao phủ một môi trường, boundary hoặc trạng thái mới không?
- Có tăng khả năng phát hiện lỗi ở một thành phần rủi ro cao không?
- Có cải thiện khả năng chẩn đoán hoặc giảm thời gian điều tra không?

Không cần tạo một điểm số phức tạp nếu nhóm chưa có mô hình đo. Ghi rõ bằng chứng và lý do giữ/xóa thường hữu ích hơn một con số tùy ý.

## 12. Mutation testing và fault injection hỗ trợ quyết định

Mutation testing tạo thay đổi nhỏ có chủ đích trong code để xem test suite có phát hiện không. Fault injection tạo lỗi tại dependency hoặc ranh giới để xem test có bắt được không. Hai kỹ thuật này có thể cung cấp bằng chứng về giá trị khác biệt của test.

### 12.1. Ví dụ mutation

Giả sử rule là chỉ chủ đơn mới được cập nhật đơn:

- Mutation M1 bỏ kiểm tra owner.
- Test SEC-02 phải fail khi mutation được kích hoạt.
- Nếu chỉ test owner cập nhật đơn thành công, mutation có thể vẫn sống (survive), cho thấy test positive không bảo vệ quyền từ chối.

### 12.2. So sánh hai test

Nếu test A kill mutation M1 còn test B không kill, hai test không tương đương đối với failure mode đó. Nếu cả hai đều kill cùng tập mutation và không có khác biệt về requirement, environment hoặc chẩn đoán, có thể đánh giá phần overlap để hợp nhất.

### 12.3. Giới hạn

- Mutation score không chứng minh mọi lỗi thực tế đều được phát hiện.
- Mutation có thể không đại diện đúng failure mode nghiệp vụ.
- Một test có thể kill mutation do assertion tình cờ, không phải vì kiểm tra đúng requirement.
- Fault injection có thể kiểm tra một lớp nhưng không thay thế tích hợp thật.

Dùng kết quả như bằng chứng hỗ trợ, kết hợp requirement, risk và oracle. Không dùng mutation score làm tiêu chí duy nhất để xóa test.

## 13. Khi nào nên giữ hai test riêng?

Nên giữ riêng nếu có một trong các khác biệt quan trọng sau:

- Requirement hoặc business rule khác nhau.
- Failure mode hoặc security boundary khác nhau.
- Trạng thái đầu vào hoặc state transition khác nhau.
- Boundary/equivalence class khác nhau và có khả năng lỗi riêng.
- Dependency, protocol hoặc execution layer khác nhau.
- Một test kiểm tra commit/durability, test kia chỉ kiểm tra response.
- Một test kiểm tra lỗi đồng bộ, test kia kiểm tra timeout/mất response/retry.
- Một test kiểm tra dữ liệu, test kia kiểm tra quyền hoặc side effect.
- Có lịch sử defect khác nhau hoặc rủi ro chưa được test khác bao phủ.
- Mục tiêu lặp/reliability được xác định rõ.
- Tách riêng giúp failure diagnosis và ownership tốt hơn đáng kể.

### 13.1. Ví dụ: từ chối thanh toán và timeout thanh toán

Hai test đều gọi API tạo thanh toán và có thể nhận response không thành công:

- Declined: provider đã xử lý và từ chối giao dịch; không retry như lỗi mạng.
- Timeout: client không biết provider đã xử lý hay chưa; cần tra cứu/idempotency trước retry.

Gộp hai test thành “payment failed” sẽ làm mất khác biệt quan trọng về trạng thái giao dịch và hành động tiếp theo.

### 13.2. Ví dụ: lỗi validation và lỗi authorization

Hai test đều nhận HTTP 4xx nhưng một test kiểm tra input không hợp lệ, test kia kiểm tra người dùng không có quyền. Mã lỗi, dữ liệu không được tiết lộ và side effect khác nhau. Không xem chúng là duplicate chỉ vì status code giống nhau.

## 14. Khi nào có thể hợp nhất hoặc tham số hóa?

Hợp nhất phù hợp khi các test thực sự kiểm tra cùng một hành vi và khác biệt chỉ là dữ liệu biến thể không làm thay đổi failure mode hoặc oracle.

### 14.1. Dấu hiệu có thể tham số hóa

- Cùng requirement/rule.
- Cùng precondition và đường thực thi.
- Cùng oracle và mức rủi ro.
- Dữ liệu chỉ là các giá trị đại diện trong cùng lớp tương đương.
- Không có khác biệt về side effect, quyền hoặc state transition.
- Mỗi biến thể vẫn được báo cáo và chạy độc lập.

Ví dụ kiểm tra trường tên chấp nhận các ký tự hợp lệ khác nhau trong cùng một equivalence class. Có thể dùng parameterized test với nhiều input, miễn là từng case vẫn có tên/ID và kết quả rõ.

### 14.2. Thận trọng khi tham số hóa

Không gộp các trường hợp chỉ vì chúng có cùng expected status. Ví dụ 400 INVALID_QUANTITY, 400 INVALID_ADDRESS và 400 INVALID_COUPON có thể bảo vệ ba rule khác nhau. Nếu tham số hóa, cần assertion riêng cho error code/field và trạng thái sau mỗi biến thể.

### 14.3. Giữ test case độc lập trong một bộ tham số

Parameterized test nên tạo fixture riêng cho mỗi case, không chia sẻ mutable data giữa các biến thể. Nếu một case fail, các case còn lại vẫn phải chạy theo chính sách runner và không bị nhiễm trạng thái.

### 14.4. Hợp nhất test không đồng nghĩa với làm test lớn hơn

Nếu hợp nhất khiến setup phức tạp, assertion khó hiểu, thời gian chạy tăng hoặc failure diagnosis kém, lợi ích giảm số file có thể không đáng. Mục tiêu là suite dễ tin cậy và bảo trì, không phải tối thiểu số lượng test bằng mọi giá.

## 15. Khi nào nên loại bỏ test dư thừa?

Chỉ nên loại test sau khi có bằng chứng rằng phần coverage quan trọng của nó đã được test khác giữ lại.

### 15.1. Điều kiện xem xét loại bỏ

- Test A và B cùng requirement/rule hoặc cùng hành vi được bảo vệ.
- Preconditions và execution path không tạo khác biệt có ý nghĩa.
- Oracle của test còn lại kiểm tra ít nhất cùng các thuộc tính.
- Failure mode/risk quan trọng của test bị xóa vẫn được test còn lại phát hiện.
- Không mất coverage về environment, protocol, state, boundary hoặc security.
- Không mất mục tiêu repeat/reliability hoặc regression history có giá trị.
- Khả năng chẩn đoán sau hợp nhất vẫn chấp nhận được.
- Traceability và test report được cập nhật.

### 15.2. Không xóa test chỉ vì đang flaky

Một test flaky có thể đang phát hiện race hoặc timing issue. Xóa nó vì gây đỏ suite có thể che một rủi ro thật. Hãy điều tra nguyên nhân, cải thiện synchronization, dữ liệu, deadline hoặc môi trường trước khi kết luận test không có giá trị.

### 15.3. Không xóa regression test mà không xem lại defect

Test được thêm sau defect có thể là bằng chứng rằng một failure mode từng xảy ra. Nếu muốn xóa, cần chứng minh test khác vẫn bắt được defect đó hoặc rủi ro đã được loại bỏ bằng thay đổi thiết kế khác.

## 16. Quy trình review một cặp test

1. Chọn cặp test có dấu hiệu giống nhau từ tên, code, dữ liệu hoặc coverage report.
2. Đọc requirement và rule chi tiết mà từng test bảo vệ.
3. So sánh precondition, input partition, state và execution path.
4. Liệt kê failure mode mà từng test nhắm tới.
5. So sánh oracle và side effect assertion.
6. Kiểm tra defect history, mutation/fault evidence và môi trường.
7. Xác định phần coverage giao nhau và phần coverage chỉ một test cung cấp.
8. Đánh giá risk nếu bỏ một test.
9. Chọn giữ riêng, tham số hóa, hợp nhất hoặc loại bỏ.
10. Cập nhật test ID, traceability và rationale.
11. Chạy lại các test liên quan và kiểm tra coverage không bị giảm ngoài dự kiến.
12. Review kết quả cùng owner của requirement hoặc rủi ro nếu có tác động lớn.

### 16.1. Hướng dẫn ra quyết định

~~~mermaid
flowchart TD
    A[Chọn hai test tương tự] --> B[So sánh requirement, state, input, path và oracle]
    B --> C{Có failure mode/risk khác?}
    C -->|Có| D[Giữ riêng hoặc nhóm theo suite]
    C -->|Không rõ| E[Thu thập thêm bằng chứng]
    E --> B
    C -->|Không| F{Test còn lại giữ đủ oracle và coverage?}
    F -->|Không| D
    F -->|Có| G{Khác biệt chỉ là dữ liệu cùng lớp?}
    G -->|Có| H[Tham số hóa, giữ từng case riêng]
    G -->|Không| I[Đánh giá hợp nhất hoặc loại bỏ]
    H --> J[Chạy lại và cập nhật traceability]
    I --> J
    D --> J
~~~

### 16.2. Ghi quyết định

Không chỉ ghi “duplicate”. Nêu test nào được giữ, test nào thay đổi, phần coverage giao nhau, failure mode còn được bảo vệ và bằng chứng đã kiểm tra.

## 17. Ví dụ tổng hợp: hai test cập nhật đơn hàng

Giả sử hai test có tên:

- update_order_with_valid_data_returns_success
- update_order_for_owner_saves_changes

Cả hai đều:

- Tạo một đơn hàng.
- Gửi PATCH /orders/{id}.
- Thay đổi địa chỉ giao hàng.
- Kiểm tra response thành công.

Thoạt nhìn chúng có vẻ dư thừa. Cần đọc sâu hơn.

### 17.1. So sánh thiết kế

| Thuộc tính | Test A | Test B |
|---|---|---|
| Principal | Service account có quyền rộng | Chủ đơn hàng |
| Precondition | Đơn ở trạng thái PENDING | Đơn ở trạng thái PENDING |
| Rule | Payload hợp lệ | Ownership authorization |
| Oracle | Response 200 và địa chỉ mới trong response | Response 200, DB readback đúng, user khác bị từ chối trong biến thể security riêng |
| Failure mode | Validation/mapping/save lỗi | Owner check bị bỏ qua hoặc dữ liệu không được lưu |

Hai test có mục tiêu khác nhau. Nếu test A chỉ dùng service account, nó không chứng minh người dùng đúng chủ đơn mới được phép cập nhật. Giữ test B hoặc tách test authorization rõ ràng.

### 17.2. Trường hợp thật sự có thể hợp nhất

Nếu sau review xác nhận cả hai dùng cùng principal, cùng trạng thái, cùng payload class, cùng endpoint, cùng oracle và không có khác biệt về risk/failure mode, có thể hợp nhất thành một test hoặc một parameterized case. Phải kiểm tra test được giữ vẫn có ID và traceability phù hợp.

## 18. Mẫu ma trận so sánh test

~~~markdown
## Review ID: TEST-OVERLAP-01

- Test A ID:
- Test B ID:
- Requirement/rule IDs:
- Review owner:

### Similarities
- Shared setup:
- Shared inputs/data class:
- Shared execution path:
- Shared assertions:

### Differences
- Preconditions/state:
- Role/tenant/security boundary:
- Failure modes:
- Oracle/side effects:
- Environment/dependency/timing:
- Defect history/reliability objective:

### Coverage analysis
- Overlapping requirement/risk:
- Failure modes only A detects:
- Failure modes only B detects:
- Mutation/fault evidence:
- Incremental value of each test:

### Decision
- Keep separate / parameterize / merge / remove:
- Rationale:
- Coverage retained:
- Coverage no longer directly tested:
- Required approval:

### Validation after change
- Tests executed:
- Coverage/traceability updated:
- Failure diagnosis impact:
- Review result:
~~~

## 19. Ma trận quyết định nhanh

| Điều kiện quan sát | Hướng xử lý ban đầu | Kiểm tra bắt buộc |
|---|---|---|
| Cùng rule, cùng precondition, cùng oracle và cùng failure mode | Xem xét duplicate | Xác minh test còn lại giữ đủ coverage và chẩn đoán |
| Cùng endpoint nhưng khác role/tenant | Giữ riêng | Kiểm tra security boundary và object-level authorization |
| Cùng expected status nhưng khác error code/rule | Giữ riêng hoặc parameterize có assertion riêng | Xác minh error code, field và side effect |
| Cùng workflow nhưng khác state transition | Giữ riêng | Kiểm tra guard, state đích và side effect |
| Cùng logic nhưng khác execution layer | Đánh giá theo mục tiêu tầng | Xác minh bằng chứng integration/contract/E2E không bị mất |
| Cùng test lặp để đánh giá reliability | Giữ mục tiêu lặp | Xác minh số lần, seed, tải và tiêu chí thống kê |
| Khác input nhưng cùng equivalence class | Có thể parameterize | Mỗi biến thể vẫn chạy và có kết quả riêng |
| Một test chỉ khác dữ liệu không làm thay đổi rule/path/oracle | Có thể hợp nhất | Kiểm tra không mất traceability |
| Một test flaky nhưng nhắm failure mode độc lập | Không xóa vội | Điều tra race, timing, state và môi trường |
| Một test được thêm để tái hiện defect riêng | Thường giữ | Xác minh test khác có bắt được defect đó không |

## 20. Đo lường và báo cáo sau khi tối giản

Tối giản suite cần cải thiện khả năng bảo trì mà vẫn giữ hoặc tăng khả năng phát hiện lỗi. Đánh giá sau thay đổi bằng các chỉ số phù hợp:

- Số test được hợp nhất hoặc loại bỏ.
- Thời gian chạy suite trước/sau.
- Requirement/rule/failure mode còn được bao phủ.
- Số mutation/fault case được phát hiện trước/sau nếu có dữ liệu.
- Tỷ lệ flaky và số lần retry.
- Thời gian chẩn đoán khi test fail.
- Số test có setup/fixture trùng lặp được loại bỏ.
- Số khoảng trống coverage mới phát sinh.

Không chỉ báo “giảm 20% số test” như thành công nếu đồng thời mất test bảo vệ rủi ro cao. Một suite nhỏ hơn nhưng bỏ qua authorization, recovery hoặc boundary quan trọng không phải là suite tốt hơn.

### 20.1. Theo dõi coverage nhiều chiều

Coverage có thể xem theo:

- Requirement và business rule.
- Equivalence class và boundary.
- State transition.
- Failure mode và risk.
- API/contract/component.
- Security role/tenant.
- Environment và dependency.
- Reliability/concurrency condition.

Một test có thể bao phủ nhiều chiều. Không nên gộp chúng thành một tỷ lệ duy nhất nếu làm mất thông tin về khoảng trống cụ thể.

### 20.2. So sánh trước và sau

Trước khi xóa hoặc hợp nhất, lưu snapshot test inventory và traceability. Sau thay đổi, so sánh:

- Requirement nào còn test.
- Failure mode nào không còn test trực tiếp.
- Assertion nào đã chuyển sang test khác.
- Có thay đổi execution layer hoặc environment không.
- Có test case nào bị bỏ khỏi parameterized set ngoài ý muốn không.

## 21. Những sai lầm thường gặp

**Xóa test vì cùng endpoint.** Endpoint có thể có nhiều rule, role, state và failure mode. So sánh thuộc tính được bảo vệ.

**Xóa test vì cùng expected status.** Một status có thể đại diện nhiều lỗi khác nhau. Kiểm tra error code, payload, state và side effect.

**Gộp positive và negative test.** Thành công và từ chối bảo vệ hai phía của rule. Giữ assertion riêng cho cả hai.

**Coi cùng requirement ID là cùng coverage.** Requirement cấp cao có thể chứa nhiều rule. Truy vết xuống mức chi tiết.

**Gộp unit và integration test.** Hai tầng cung cấp bằng chứng khác nhau. Không để unit test thay thế bằng chứng tích hợp thật.

**Gộp nhiều state transition vào một test khó đọc.** Test lớn có thể khó chẩn đoán và bỏ qua assertion trung gian. Tách theo failure mode khi cần.

**Xóa regression test vì defect đã sửa.** Defect có thể tái xuất hiện. Giữ test nếu nó bảo vệ failure mode có ý nghĩa.

**Xóa test flaky mà không điều tra.** Flaky có thể chỉ ra race hoặc lỗi timing. Điều tra trước khi quyết định.

**Dùng mutation score làm tiêu chí duy nhất.** Mutation không đại diện toàn bộ rủi ro nghiệp vụ. Kết hợp nhiều bằng chứng.

**Tham số hóa làm mất kết quả từng case.** Mỗi biến thể cần ID, assertion và report riêng để không che case chưa chạy.

**Tối ưu số lượng thay vì giá trị.** Mục tiêu là giảm lặp không cần thiết, giữ khả năng phát hiện và chẩn đoán.

## 22. Checklist review test dư thừa và test tương tự

- Hai test có cùng requirement và cùng rule chi tiết không?
- Có khác precondition, state, input class hoặc boundary không?
- Có khác role, tenant, permission hoặc security boundary không?
- Có đi qua execution path hoặc dependency khác nhau không?
- Có bảo vệ failure mode khác nhau không?
- Oracle có kiểm tra cùng thuộc tính và cùng mức độ chi tiết không?
- Side effect, database state và transaction có được xác minh giống nhau không?
- Một test có mục tiêu reliability, repeatability hoặc regression riêng không?
- Có defect history hoặc mutation/fault evidence cho thấy test bắt lỗi khác không?
- Nếu bỏ test A, test B có phát hiện được các lỗi mà A nhắm tới không?
- Nếu hợp nhất, khả năng chẩn đoán và cô lập failure có giảm không?
- Parameterized cases có giữ ID, assertion và báo cáo riêng không?
- Requirement/risk traceability có được cập nhật hai chiều không?
- Có snapshot coverage trước/sau để chứng minh không mất thuộc tính quan trọng không?
- Người sở hữu requirement/risk đã review quyết định có tác động lớn chưa?

## 23. Tự kiểm tra kiến thức

1. Vì sao hai test cùng gọi một endpoint chưa chắc dư thừa?
2. Test positive và negative có thể bảo vệ failure mode khác nhau như thế nào?
3. Vì sao cùng requirement ID không chứng minh cùng coverage?
4. Khi nào một test lặp có chủ đích không nên bị xem là duplicate?
5. Mutation testing có thể hỗ trợ quyết định giữ hai test ra sao?
6. Vì sao unit test không tự động thay thế integration test có assertion tương tự?
7. Khi nào nên parameterize hai test tương tự?
8. Những bằng chứng nào cần kiểm tra trước khi xóa một regression test?

**Gợi ý trả lời:**

1. Endpoint có thể xử lý nhiều role, state, rule, boundary và failure mode; đường đi giống bề mặt nhưng thuộc tính được bảo vệ khác nhau.
2. Positive test kiểm tra hành vi hợp lệ được chấp nhận; negative test kiểm tra hành vi không hợp lệ bị từ chối đúng và không tạo side effect.
3. Requirement cấp cao có thể chứa nhiều rule nhỏ; cần truy vết tới rule/test condition cụ thể.
4. Khi số lần lặp, seed, tải hoặc thời gian quan sát là một phần mục tiêu reliability, race hoặc xác suất lỗi.
5. Nếu hai test phát hiện các mutation khác nhau, chúng có giá trị bổ sung; nếu tập mutation và phạm vi tương đương, có thể xem xét overlap nhưng vẫn cần đánh giá các bằng chứng khác.
6. Unit test thường dùng dependency giả và không chứng minh database, transaction, mapping hoặc tích hợp thật.
7. Khi cùng rule, precondition, path và oracle, khác biệt chỉ là dữ liệu cùng lớp tương đương; mỗi case vẫn cần chạy và báo cáo riêng.
8. Defect gốc, failure mode được bảo vệ, test còn lại có tái hiện được defect không, traceability và rủi ro nếu mất test.

## 24. Ghi nhớ khi phân biệt test dư thừa với test tương tự

- So sánh test theo requirement/rule, state, input, execution path, failure mode, oracle và risk.
- Cùng endpoint, tên, dữ liệu hoặc status code không chứng minh test dư thừa.
- Giữ test nếu nó bảo vệ failure mode, security boundary, state transition hoặc execution layer khác.
- Test positive, negative, boundary, concurrency và recovery thường kiểm tra các thuộc tính khác nhau.
- Test lặp có chủ đích cần được đánh giá theo mục tiêu reliability và thống kê.
- Dùng traceability, defect history, mutation/fault evidence để đánh giá incremental coverage.
- Chỉ hợp nhất khi test còn lại giữ đủ oracle, coverage, khả năng chẩn đoán và báo cáo từng case.
- Không xóa test flaky hoặc regression chỉ để giảm số lượng trước khi hiểu rủi ro.
- Sau khi tối giản, chạy lại test liên quan và so sánh coverage trước/sau.
- Mục tiêu là loại bỏ lặp không tạo giá trị trong khi giữ khả năng phát hiện và điều tra defect.
