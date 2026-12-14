# Tránh dùng số ca, số assertion hoặc phần trăm bao phủ làm mục tiêu duy nhất

Một nhóm dự án báo cáo rằng bộ kiểm thử đã tăng từ 300 lên 900 test case và độ bao phủ mã nguồn đạt 95%. Các con số trông rất tích cực. Tuy nhiên, một luồng thanh toán quan trọng vẫn cho phép tạo giao dịch trùng khi callback được gửi lại. Nhiều test mới chỉ kiểm tra rằng phương thức được gọi, một số assertion lặp lại cùng một điều kiện, còn phần trăm coverage tăng chủ yếu nhờ chạy qua các dòng khởi tạo và getter đơn giản.

Đây là ví dụ về việc tối ưu số liệu thay vì tối ưu khả năng phát hiện rủi ro. Số lượng test, số assertion và phần trăm coverage đều có ích khi được đặt đúng ngữ cảnh. Nhưng chúng không tự chứng minh rằng yêu cầu quan trọng đã được kiểm tra, rằng expected result chính xác, hay rằng test có thể phát hiện lỗi có ý nghĩa.

**Mục tiêu của kiểm thử là tạo bằng chứng đáng tin về chất lượng và rủi ro của sản phẩm.** Metrics giúp hiểu phạm vi, xu hướng, chi phí và điểm mù; chúng không phải đích đến độc lập. Khi một con số trở thành chỉ tiêu duy nhất, nhóm có thể làm con số đẹp hơn mà không cải thiện khả năng phát hiện defect.

Bài học thuộc chương **Độ bao phủ và số liệu** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung phân tích giới hạn của test count, assertion count và code coverage; cách đọc các loại coverage; cách xây dựng bộ chỉ số cân bằng theo rủi ro; cách nhận diện hành vi chạy theo metric; và cách dùng số liệu để quyết định kiểm thử tiếp theo.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao số test case, số assertion và phần trăm coverage không đại diện đầy đủ cho chất lượng kiểm thử.
2. Phân biệt test count, assertion count, requirement coverage, code coverage và risk coverage.
3. Nhận diện cách metrics bị thao túng hoặc làm đẹp mà không tăng giá trị kiểm thử.
4. Đọc line, statement, branch, condition và function coverage đúng giới hạn của từng loại.
5. Xây dựng coverage theo yêu cầu, rủi ro, luồng nghiệp vụ và dữ liệu quan trọng.
6. Kết hợp coverage với mutation testing, defect trend, flaky rate và thời gian phản hồi.
7. Chọn metric phục vụ một quyết định cụ thể thay vì thu thập số liệu chỉ để báo cáo.
8. Đánh giá kết quả theo mức độ quan trọng của chức năng, tác động lỗi và bằng chứng thực tế.
9. Thiết kế dashboard và mục tiêu cải thiện mà không khuyến khích chạy theo chỉ tiêu đơn lẻ.
10. Đề xuất hành động kiểm thử tiếp theo từ các điểm mù được số liệu chỉ ra.

## 2. Metrics là tín hiệu, không phải mục tiêu cuối cùng

**Metric** là số đo được dùng để mô tả một khía cạnh của hoạt động hoặc sản phẩm. Trong kiểm thử, metric có thể phản ánh quy mô bộ test, phạm vi được thực thi, khả năng phát hiện lỗi, độ ổn định hoặc chi phí chạy.

Ví dụ:

- Có bao nhiêu test case trong suite?
- Bao nhiêu requirement có test liên kết?
- Bao nhiêu nhánh điều kiện đã được thực thi?
- Bao nhiêu mutant bị test phát hiện?
- Bao nhiêu defect nghiêm trọng được tìm thấy trước phát hành?
- Bao nhiêu test flaky?
- Một pipeline mất bao lâu để trả kết quả?

Mỗi câu hỏi mô tả một khía cạnh. Không có một metric đơn lẻ trả lời tất cả.

### 2.1. Phân biệt mục tiêu, metric và target

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Mục tiêu | Kết quả cần đạt | Giảm nguy cơ giao dịch trùng |
| Metric | Cách quan sát một khía cạnh | Số test kiểm tra callback lặp; mutation score của logic idempotency |
| Target | Ngưỡng hoặc hướng cải thiện được thống nhất | Không còn lỗi nghiêm trọng đã biết ở luồng callback lặp trước release |

Target chỉ hữu ích khi nó phản ánh mục tiêu và được hiểu trong ngữ cảnh. Một target như “coverage phải đạt 90%” có thể thúc đẩy nhóm thêm test cho code dễ bao phủ, trong khi bỏ qua một nhánh rủi ro cao.

### 2.2. Goodhart's law trong đo lường kiểm thử

Một nguyên tắc thường được nhắc đến trong quản trị là: khi một thước đo trở thành mục tiêu bị tối ưu trực tiếp, nó có thể mất giá trị đại diện ban đầu. Trong kiểm thử, nếu nhóm bị đánh giá chỉ bằng số test hoặc coverage, họ có động cơ tăng số lượng thay vì tăng khả năng phát hiện defect.

Ví dụ:

- Chia một test thành mười test gần giống để tăng test count.
- Thêm assertion kiểm tra giá trị không liên quan để tăng assertion count.
- Chạy qua các dòng code đơn giản để tăng line coverage.
- Loại code khó kiểm thử khỏi denominator mà không có lý do rõ ràng.
- Bỏ qua test chậm hoặc flaky để dashboard trông đẹp hơn.

Giải pháp không phải ngừng đo lường. Cần dùng nhiều tín hiệu, kiểm tra chất lượng của bằng chứng và gắn metric với quyết định cụ thể.

## 3. Vì sao số lượng test case không đo được chất lượng?

Test count cho biết quy mô danh nghĩa của bộ test. Nó không cho biết mỗi test kiểm tra điều gì, có expected đáng tin hay có thể phát hiện defect hay không.

### 3.1. Nhiều test có thể kiểm tra cùng một hành vi

Giả sử 40 test đều gửi cùng một input hợp lệ và xác minh response có status 200. Test count tăng nhưng các trường hợp biên, quyền truy cập, dữ liệu lỗi và side effect chưa được kiểm tra.

Một test có thể được nhân bản với tên khác:

- createsOrderSuccessfullyForCustomerA
- createsOrderSuccessfullyForCustomerB
- createsOrderSuccessfullyForCustomerC

Nếu ba test dùng cùng trạng thái, cùng logic và cùng expected, việc thêm nhiều bản sao có thể ít giá trị hơn một test kiểm tra concurrency hoặc callback lặp.

### 3.2. Một test có thể bao phủ nhiều rủi ro quan trọng

Một test end-to-end được thiết kế tốt có thể xác minh nhiều ranh giới: xác thực, tính giá, thanh toán, ghi dữ liệu và phát event. Số lượng test thấp không đồng nghĩa phạm vi rủi ro thấp.

Tuy vậy, không nên gom quá nhiều hành vi độc lập vào một test lớn khiến failure khó chẩn đoán. Giá trị nằm ở thiết kế và bằng chứng, không nằm ở việc một test có nhiều bước.

### 3.3. Test count không thể hiện độ sâu

Một test chỉ xác minh object khác null và một test kiểm tra trạng thái, dữ liệu lưu, side effect, lỗi và tính idempotent có độ sâu khác nhau. Cả hai đều được đếm là một test.

### 3.4. Test bị skip vẫn có thể nằm trong tổng số

Một báo cáo có thể hiển thị số test được phát hiện, số test được chạy, số test pass, fail, skipped và aborted. Nếu chỉ lấy tổng test case trong repository, người đọc không biết bao nhiêu test thực sự đã cung cấp bằng chứng trong lần chạy đó.

Nên phân biệt:

- **Discovered:** runner tìm thấy test.
- **Executed/started:** test thực sự bắt đầu.
- **Passed:** test hoàn tất với các kiểm tra đạt.
- **Failed:** test có assertion failure hoặc lỗi thực thi.
- **Skipped/disabled:** test không được thực thi.
- **Aborted/blocked:** test không thể hoàn thành do điều kiện cản trở.

### 3.5. Cách dùng test count có ích

Test count vẫn có thể giúp:

- Theo dõi quy mô suite theo thời gian.
- Phát hiện đột ngột mất nhiều test sau refactor.
- Ước lượng chi phí chạy.
- So sánh số test theo loại hoặc module.
- Tìm suite tăng nhanh bất thường.

Nhưng cần phân nhóm theo unit, integration, API, UI, performance và các mục tiêu khác. Một con số tổng không cho thấy suite đang bảo vệ rủi ro nào.

## 4. Vì sao số lượng assertion không đo được độ tin cậy?

Assertion là phép kiểm tra một điều kiện. Số assertion cho biết số lượng phép kiểm tra được viết hoặc thực thi theo cách đếm của framework; nó không cho biết expected có đúng hay điều kiện có quan trọng không.

### 4.1. Nhiều assertion có thể dư thừa

~~~java
assertTrue(order != null);
assertNotNull(order);
assertEquals(true, order != null);
assertTrue(order.getId() != null);
assertNotNull(order.getId());
~~~

Một số assertion lặp lại cùng một ý. Chúng làm số lượng tăng nhưng không mở rộng đáng kể bằng chứng.

### 4.2. Assertion có thể kiểm tra điều không quan trọng

Một test thanh toán chỉ kiểm tra tên class của response hoặc một chuỗi debug có thể có nhiều assertion nhưng vẫn bỏ sót:

- Số tiền bị tính sai.
- Giao dịch bị ghi hai lần.
- Booking chuyển trạng thái sai.
- Token hoặc dữ liệu nhạy cảm bị lộ.

Số lượng không phản ánh mức độ quan trọng của điều kiện.

### 4.3. Assertion yếu có thể khiến test pass giả

Ví dụ:

~~~java
assertNotNull(response);
assertTrue(response.getStatusCode() >= 200);
~~~

Nếu API trả 500 nhưng điều kiện chỉ yêu cầu status từ 200 trở lên, test vẫn có thể pass. Assertion phải mô tả expected result theo contract.

### 4.4. Một assertion có thể kiểm tra một property sâu

Một assertion có thể xác minh rằng tổng tiền được tính chính xác, một tập hợp không có phần tử trùng, hoặc một bất biến được giữ qua nhiều thao tác. Không thể đánh giá độ sâu chỉ bằng số phép assert.

### 4.5. Đánh giá assertion theo chất lượng

Hãy hỏi:

- Expected lấy từ requirement hay được sao chép từ actual?
- Điều kiện có thể phát hiện một defect có ý nghĩa không?
- Assertion có kiểm tra đúng contract và trạng thái cần thiết không?
- Có kiểm tra side effect hoặc trường hợp không được phép xảy ra không?
- Khi fail, thông báo có giúp tìm nguyên nhân không?
- Các assertion có trùng lặp hoặc mâu thuẫn không?

## 5. Phần trăm code coverage nói lên điều gì?

**Code coverage** đo phần code được thực thi trong một lần hoặc một tập lần chạy kiểm thử theo một định nghĩa cụ thể. Coverage hữu ích để tìm code chưa được chạy và hỗ trợ đặt câu hỏi về phạm vi test.

Ví dụ, line coverage 80% thường có nghĩa 80% số dòng được công cụ tính vào denominator đã được thực thi ít nhất một lần trong các lần chạy được đo.

Nó không có nghĩa:

- 80% requirement đã được kiểm tra.
- 80% defect đã được phát hiện.
- 80% logic đã được xác minh đúng.
- 80% rủi ro đã được kiểm soát.
- 80% mọi tổ hợp input đã được thử.

### 5.1. Công thức coverage cơ bản

Coverage = (số phần tử được bao phủ / tổng số phần tử được tính) x 100%.

Ví dụ có 100 dòng được tính và 80 dòng đã thực thi: line coverage là 80%.

Phải biết rõ phần tử nào được tính, cách công cụ đo, code nào bị loại trừ và suite nào tạo dữ liệu. Nếu denominator thay đổi, phần trăm có thể thay đổi dù test không đổi.

### 5.2. Coverage chỉ ghi nhận việc thực thi

Nếu test đi qua một dòng code nhưng không kiểm tra kết quả của dòng đó, coverage vẫn có thể tăng. Coverage không tự biết assertion có ý nghĩa hay không.

~~~java
@Test
void calculatesDiscount() {
    calculator.discount(100_000, 10);
}
~~~

Test gọi hàm và thực thi code tính discount. Nếu không có assertion, test không chứng minh kết quả đúng. Công cụ coverage vẫn có thể ghi nhận các dòng đã chạy.

### 5.3. 100% coverage không có nghĩa không còn defect

Một test có thể thực thi mọi dòng nhưng:

- Chỉ dùng input bình thường.
- Không kiểm tra nhánh lỗi.
- Không xác minh dữ liệu lưu.
- Không thử thứ tự sự kiện.
- Không thử concurrency.
- Không xác minh security boundary.
- Dùng expected sai hoặc assertion yếu.

Coverage cao là bằng chứng về phạm vi thực thi theo một định nghĩa, không phải chứng nhận chất lượng.

## 6. Phân biệt các loại code coverage

Các loại coverage quan sát những khía cạnh khác nhau. Không nên gọi chung tất cả là “coverage” mà không nêu loại.

| Loại | Đo điều gì? | Điểm mù thường gặp |
|---|---|---|
| Statement coverage | Câu lệnh có được thực thi không | Có thể chạy statement mà không kiểm tra output |
| Line coverage | Dòng code có được thực thi không | Một dòng có thể chứa nhiều biểu thức hoặc nhánh |
| Function/method coverage | Hàm/phương thức có được gọi không | Không thể hiện đường đi bên trong |
| Branch coverage | Các nhánh quyết định như true/false có được đi qua không | Không bao phủ mọi tổ hợp điều kiện |
| Condition coverage | Mỗi điều kiện con nhận true và false chưa | Không đảm bảo mọi tổ hợp nhánh |
| Path coverage | Các đường thực thi có được đi qua không | Số đường có thể bùng nổ hoặc vô hạn do vòng lặp |
| MC/DC | Mỗi điều kiện con độc lập ảnh hưởng quyết định chưa | Tốn công, cần xác định điều kiện và quyết định rõ |

### 6.1. Statement và line coverage

~~~java
int fee(int amount) {
    if (amount > 100_000) {
        return 0;
    }
    return 10_000;
}
~~~

Một test với amount = 150.000 chạy dòng return 0, nhưng chưa chạy dòng return 10.000. Line/statement coverage chưa đạt toàn bộ.

### 6.2. Branch coverage

Để bao phủ hai nhánh của điều kiện, cần ít nhất một test đi vào nhánh true và một test đi vào nhánh false:

~~~java
assertEquals(0, fee(150_000));
assertEquals(10_000, fee(80_000));
~~~

Đây là ví dụ đơn giản. Branch coverage không tự chứng minh ngưỡng 100.000 được xử lý đúng ở biên. Cần thêm test amount bằng 100.000 và giá trị lân cận theo requirement.

### 6.3. Condition coverage

Với điều kiện kết hợp:

~~~java
if (isMember && hasValidCoupon) {
    applyDiscount();
}
~~~

Condition coverage quan tâm từng điều kiện con isMember và hasValidCoupon có nhận cả true và false hay chưa. Nhưng chỉ đạt condition coverage không bảo đảm mọi tổ hợp được kiểm tra hoặc từng điều kiện độc lập làm thay đổi kết quả quyết định.

### 6.4. Path coverage

Nếu một hàm có nhiều nhánh và vòng lặp, số đường thực thi có thể tăng theo cấp số nhân. Một số chương trình có số path hữu hạn nhưng rất lớn; một số có vòng lặp khiến số path không giới hạn thực tế.

Do đó, 100% path coverage thường không khả thi. Nên chọn đường đi dựa trên rủi ro, điều kiện biên, trạng thái và các tổ hợp quan trọng.

### 6.5. MC/DC và hệ thống quan trọng

Modified Condition/Decision Coverage (MC/DC) kiểm tra mỗi điều kiện con có thể độc lập làm thay đổi kết quả quyết định hay không. Kỹ thuật này xuất hiện trong các miền có yêu cầu assurance nghiêm ngặt. Nó cần thiết kế test cẩn thận và không thể thay thế việc hiểu requirement, data coupling hoặc các rủi ro hệ thống khác.

## 7. Coverage không chỉ là code coverage

Để hiểu mức bảo vệ của bộ test, cần xem nhiều chiều coverage.

### 7.1. Requirement coverage

Đo requirement hoặc acceptance criterion nào có test liên kết và trạng thái thực thi tương ứng.

Ví dụ:

| Requirement | Test liên kết | Trạng thái |
|---|---|---|
| R-01: khách hợp lệ tạo booking | TC-01, TC-02 | Pass |
| R-02: payment bị từ chối không xác nhận booking | TC-03 | Pass |
| R-03: callback lặp không tạo giao dịch thứ hai | TC-04 | Chưa chạy |
| R-04: người dùng khác tenant không đọc booking | TC-05 | Fail |

Requirement coverage giúp thấy khoảng trống theo hành vi được yêu cầu. Một requirement có test liên kết chưa chắc đã được xác minh đầy đủ; cần xem test có đúng expected và đã chạy hay chưa.

### 7.2. Risk coverage

Risk coverage xem các rủi ro đã nhận diện có biện pháp kiểm thử tương ứng hay chưa và mức độ bằng chứng ra sao.

Ví dụ:

- Rủi ro giao dịch trùng: test idempotency và callback lặp.
- Rủi ro lộ dữ liệu: test authorization, tenant isolation và masking.
- Rủi ro mất booking: test persistence, retry và recovery.
- Rủi ro tính tiền sai: test boundary, rounding và currency.

Một chức năng có ít code nhưng tác động tài chính lớn có thể cần ưu tiên cao hơn một module nhiều dòng code nhưng ít ảnh hưởng.

### 7.3. Feature và workflow coverage

Đo các chức năng và luồng đầu-cuối quan trọng đã được kiểm tra:

- Đăng ký và xác thực.
- Tìm kiếm và đặt chỗ.
- Thanh toán và hoàn tiền.
- Hủy và thay đổi booking.
- Phân quyền theo vai trò/tenant.

Workflow coverage giúp nhận ra các bước riêng lẻ đã test nhưng tương tác giữa chúng chưa được xác minh.

### 7.4. Data và state coverage

Đánh giá các nhóm dữ liệu, trạng thái và chuyển trạng thái:

- ACTIVE, LOCKED, DISABLED.
- PENDING, CONFIRMED, CANCELLED, EXPIRED.
- Payment APPROVED, DECLINED, TIMEOUT, UNKNOWN.
- Dữ liệu rỗng, thiếu, biên, rất lớn, sai định dạng.
- Trùng lặp, đồng thời và thứ tự sự kiện.

State coverage đặc biệt hữu ích với workflow và hệ thống event-driven.

### 7.5. Platform và configuration coverage

Đánh giá nền tảng, browser, thiết bị, hệ điều hành, database version, feature flag và cấu hình có liên quan đến rủi ro.

Không cần thử mọi tổ hợp cấu hình nếu chi phí quá lớn. Chọn tổ hợp đại diện, tổ hợp rủi ro cao và tổ hợp có lịch sử lỗi.

## 8. Đánh giá coverage theo rủi ro

Coverage nên giúp trả lời: **rủi ro quan trọng nào đã có bằng chứng đủ mạnh, rủi ro nào còn khoảng trống và cần kiểm thử gì tiếp theo?**

### 8.1. Xác định rủi ro

Với mỗi chức năng hoặc failure mode, đánh giá:

- **Likelihood:** khả năng xảy ra.
- **Impact:** mức ảnh hưởng nếu xảy ra.
- **Exposure:** mức độ phơi nhiễm hoặc phạm vi người dùng/tài sản bị ảnh hưởng.
- **Detectability:** khả năng phát hiện trước khi gây hậu quả.

Có thể dùng ma trận hoặc thang điểm định tính. Không nhất thiết phải tạo công thức chính xác nếu dữ liệu không đủ. Điều quan trọng là cách xếp hạng được nhóm hiểu và áp dụng nhất quán.

### 8.2. Ví dụ xếp hạng ưu tiên

| Rủi ro | Khả năng | Tác động | Ưu tiên kiểm thử |
|---|---|---|---|
| Callback thanh toán lặp tạo giao dịch trùng | Trung bình | Rất cao | Rất cao |
| Sai màu biểu tượng ít dùng | Thấp | Thấp | Thấp |
| Người dùng tenant khác đọc booking | Thấp đến trung bình | Rất cao | Rất cao |
| Lỗi căn lề trên màn hình phụ | Trung bình | Thấp | Trung bình/thấp |
| Làm tròn phí sai một đơn vị tiền nhỏ nhất | Trung bình | Cao | Cao |

Ma trận này là ví dụ định tính. Nhóm cần cân nhắc quy mô sử dụng, khả năng phát hiện, biện pháp giảm thiểu và mức chấp nhận rủi ro của tổ chức.

### 8.3. Đánh giá cả độ sâu của bằng chứng

Không nên chỉ ghi “rủi ro có test”. Có thể phân loại:

- **Chưa có test:** chưa thiết kế hoặc chưa liên kết.
- **Có test nhưng chưa chạy:** test tồn tại nhưng chưa có bằng chứng lần chạy.
- **Đã chạy, chưa đủ:** test chỉ kiểm tra một phần điều kiện.
- **Đã chạy và pass:** expected được xác minh trong phạm vi đã nêu.
- **Fail:** có sai lệch cần điều tra.
- **Blocked/inconclusive:** chưa thể kết luận.

Điều này ngăn dashboard đánh đồng test được viết với test đã thực thi và cung cấp bằng chứng.

### 8.4. Không phân bổ effort theo dòng code đơn thuần

Một đoạn code ngắn có thể kiểm tra quyền truy cập hoặc chuyển tiền; một đoạn code dài có thể chỉ định dạng báo cáo. Số dòng không phản ánh tác động nghiệp vụ.

Coverage và effort nên ưu tiên theo tài sản, luồng, failure mode và hậu quả.

## 9. Dùng mutation testing để đánh giá sức mạnh của test

Code coverage cho biết code được chạy. **Mutation testing** tạo những thay đổi nhỏ có chủ đích trong code (mutants) để xem bộ test có phát hiện chúng không.

Ví dụ code gốc:

~~~java
boolean canRefund(Payment payment) {
    return payment.status() == APPROVED;
}
~~~

Một mutant có thể đổi phép so sánh:

~~~java
boolean canRefund(Payment payment) {
    return payment.status() != APPROVED;
}
~~~

Nếu test vẫn pass với mutant, bộ test có thể chưa kiểm tra đủ property liên quan đến điều kiện đó.

### 9.1. Mutation score

Một cách tính phổ biến:

Mutation score = (mutant bị test phát hiện / mutant có thể đánh giá) x 100%.

Các mutant tương đương về hành vi có thể không thể bị test phân biệt; mutant không chạy hoặc không biên dịch cũng cần được phân loại riêng theo công cụ. Phải hiểu denominator trước khi so sánh score.

### 9.2. Mutation testing bổ sung cho coverage

Ví dụ:

- Line coverage 95%, mutation score 30%: nhiều code được chạy nhưng nhiều thay đổi sai vẫn không bị phát hiện.
- Line coverage 70%, mutation score cao trên logic cốt lõi: test có thể kiểm tra khá sâu một phần quan trọng nhưng còn code chưa chạy.

Hai con số không thay thế nhau. Chúng giúp đặt câu hỏi khác nhau.

### 9.3. Giới hạn mutation testing

- Có thể tốn thời gian chạy.
- Số mutant và chất lượng operator ảnh hưởng kết quả.
- Mutant tương đương khó phân loại.
- Score cao không chứng minh requirement đầy đủ.
- Mutation ở code không quan trọng có thể gây nhiễu.

Ưu tiên mutation testing cho logic nghiệp vụ, authorization, tính tiền và state transition có rủi ro cao. Không nhất thiết chạy toàn bộ repository trong mọi pipeline.

## 10. Các metric bổ sung để nhìn chất lượng kiểm thử

Một bộ metric cân bằng có thể kết hợp:

| Nhóm | Metric | Câu hỏi giúp trả lời |
|---|---|---|
| Phạm vi | Requirement/risk coverage | Rủi ro nào chưa có test? |
| Thực thi | Executed, passed, failed, skipped | Test nào thực sự chạy? |
| Độ sâu | Branch coverage, mutation score | Test có phân biệt được hành vi sai? |
| Kết quả | Defect theo severity, escaped defects | Lỗi nào được phát hiện ở đâu? |
| Ổn định | Flaky rate, rerun rate | Kết quả có đáng tin và lặp lại không? |
| Tốc độ | Pipeline duration, feedback time | Nhóm nhận phản hồi nhanh đến đâu? |
| Bảo trì | Test repair time, obsolete tests | Chi phí duy trì suite ra sao? |
| Hiệu quả | Defect detection yield theo rủi ro | Nỗ lực đang phát hiện loại lỗi nào? |

Không cần thu thập tất cả metrics ngay từ đầu. Chọn những số liệu hỗ trợ một quyết định đang cần đưa ra.

### 10.1. Defect detection và escaped defects

Theo dõi defect tìm thấy trong các giai đoạn khác nhau:

- Development/unit.
- Integration/system.
- Acceptance/UAT.
- Production.

Defect lọt ra production có thể cho thấy khoảng trống trong test basis, coverage, môi trường hoặc review. Nhưng không nên kết luận một nhóm kém chỉ từ một số lượng thô; cần xét severity, mức phơi nhiễm, độ phức tạp thay đổi và cơ hội phát hiện.

### 10.2. Flaky rate

Flaky test là test cho kết quả không ổn định khi điều kiện sản phẩm và test basis không đổi. Theo dõi:

- Tỷ lệ test phải rerun.
- Tỷ lệ test đổi pass/fail giữa các lần chạy.
- Số flaky test đang mở.
- Thời gian từ lúc phát hiện đến lúc sửa.

Một suite có coverage cao nhưng nhiều flaky test tạo ra tín hiệu kém tin cậy. Rerun tự động có thể giúp pipeline tiếp tục, nhưng không nên xóa dấu vết failure ban đầu.

### 10.3. Test execution time

Thời gian chạy ảnh hưởng tần suất nhóm nhận feedback. Cần phân tích theo suite và loại test:

- Unit test nên phản hồi nhanh để chạy thường xuyên.
- Integration test cần thời gian và tài nguyên môi trường.
- UI/E2E test có thể chậm hơn và cần chọn lọc.

Không giảm thời gian bằng cách bỏ test rủi ro cao chỉ để đạt target pipeline. Có thể phân tầng suite, chạy song song an toàn, tối ưu fixture và loại bỏ test trùng lặp.

### 10.4. Defect detection yield

Số defect tìm được trên mỗi giờ kiểm thử có thể hỗ trợ đánh giá hiệu quả của một hoạt động khám phá. Nhưng metric này có thể khuyến khích tìm nhiều lỗi nhỏ và bỏ qua một rủi ro nghiêm trọng khó tái hiện.

Phân tích thêm severity, impact, novelty và risk coverage; không xếp hạng tester chỉ bằng số defect.

## 11. Thiết kế dashboard không khuyến khích chạy theo số liệu

Dashboard nên giúp người đọc quyết định, không chỉ hiển thị con số lớn.

### 11.1. Gắn mỗi metric với câu hỏi

Ví dụ:

| Câu hỏi quản lý | Metric phù hợp | Hành động có thể phát sinh |
|---|---|---|
| Luồng thanh toán nào chưa được bảo vệ? | Risk coverage theo payment workflow | Bổ sung test callback lặp/timeout |
| Test nào chưa cung cấp bằng chứng? | Executed/skipped/blocked | Khôi phục môi trường hoặc bỏ filter sai |
| Code được chạy nhưng test yếu ở đâu? | Branch coverage kết hợp mutation | Thêm expected cho nhánh quan trọng |
| Pipeline có tín hiệu không ổn định? | Flaky rate và rerun rate | Điều tra race, clock, shared data |
| Feedback quá chậm ở đâu? | Duration theo suite | Tối ưu fixture và phân tầng suite |
| Defect nghiêm trọng lọt ra ở đâu? | Escaped defects theo severity và phase | Phân tích gap trong test basis |

### 11.2. Hiển thị denominator và định nghĩa

Không hiển thị “coverage 92%” mà thiếu:

- Loại coverage.
- Công cụ và phiên bản.
- Build/commit được đo.
- Phạm vi module.
- File hoặc code bị loại trừ.
- Denominator.
- Bộ test đã chạy.

Hai báo cáo cùng ghi 92% có thể đo hai phạm vi khác nhau.

### 11.3. Theo dõi xu hướng, không chỉ snapshot

Một số liệu tại một thời điểm có thể bị ảnh hưởng bởi thay đổi denominator, suite hoặc cấu hình. Theo dõi xu hướng theo build và ghi chú các thay đổi lớn:

- Thêm module mới.
- Thay đổi coverage tool.
- Loại generated code.
- Chuyển test sang suite khác.
- Thay đổi test selection.

### 11.4. Phân nhóm theo rủi ro và loại test

Dashboard tổng thể nên cho phép xem chi tiết theo:

- Module/service.
- Business workflow.
- Risk level.
- Unit/integration/API/UI/performance/security.
- Requirement hoặc acceptance criterion.
- Severity của defect.

Một phần trăm tổng hợp có thể che khuất một module quan trọng đang không được kiểm tra.

### 11.5. Tránh bảng xếp hạng cá nhân theo metric thô

Test count hoặc defect count của từng người không phản ánh độ khó, mức rủi ro, phạm vi trách nhiệm hay chất lượng bằng chứng. Dùng metric để cải thiện hệ thống và quy trình, không khuyến khích hành vi tối ưu số lượng.

## 12. Ví dụ: hai bộ test có coverage giống nhau nhưng giá trị khác nhau

Giả sử hai bộ test cho service tính giá đều có line coverage 90%.

| Khía cạnh | Suite A | Suite B |
|---|---|---|
| Số test | 120 | 65 |
| Line coverage | 90% | 90% |
| Branch coverage ở logic giảm giá | 50% | 100% |
| Test biên ngưỡng | Thiếu | Có |
| Currency/rounding | Chỉ VND, số nguyên | Nhiều currency và scale |
| Payment timeout | Không có | Có |
| Mutation score trên logic giá | 25% | 78% |
| Flaky rate | 8% | 1% |

Suite A có nhiều test hơn nhưng suite B cung cấp bằng chứng sâu hơn cho một số rủi ro đã chọn. Điều đó không tự động chứng minh suite B hoàn hảo; vẫn cần xem requirement coverage, dữ liệu, môi trường và defect thực tế.

### 12.1. Quyết định từ dữ liệu

Nếu rủi ro lớn nhất là sai rounding và callback thanh toán lặp, nhóm nên:

1. Kiểm tra requirement coverage của các quy tắc rounding.
2. Bổ sung test biên cho ngưỡng và đơn vị tiền.
3. Kiểm tra idempotency và callback lặp ở cấp phù hợp.
4. Điều tra flaky test để khôi phục độ tin cậy.
5. Chạy mutation testing trên logic giá và trạng thái thanh toán.

Không cần đặt mục tiêu tăng test count từ 120 lên 150 nếu những khoảng trống này chưa được xử lý.

## 13. Những anti-pattern khi quản lý coverage và metrics

### 13.1. Chạy theo phần trăm coverage

Nhóm thêm test cho getter, setter hoặc code dễ chạy để đạt ngưỡng, trong khi nhánh quan trọng vẫn thiếu test.

**Cải thiện:** dùng coverage để tìm code chưa thực thi, sau đó đánh giá theo risk và requirement. Không yêu cầu mọi module có cùng target bất kể vai trò.

### 13.2. Chạy theo test count

Chia test, nhân bản test hoặc thêm test không có expected rõ để tăng số lượng.

**Cải thiện:** xem test theo mục tiêu, độ độc lập, expected và rủi ro được bảo vệ. Theo dõi số test thực sự chạy, không chỉ số file hoặc method.

### 13.3. Chạy theo assertion count

Thêm nhiều phép kiểm tra lặp hoặc điều kiện không liên quan.

**Cải thiện:** review chất lượng assertion, expected source và failure message. Đếm assertion chỉ có ý nghĩa thống kê hạn chế.

### 13.4. Loại code khỏi denominator để làm đẹp báo cáo

Loại file hoặc module khó kiểm thử mà không có lý do kỹ thuật được thống nhất.

**Cải thiện:** công bố quy tắc exclusion, review thay đổi denominator và báo cáo phần code bị loại riêng.

### 13.5. Chỉ báo cáo pass rate

Pass rate cao có thể đến từ việc bỏ qua test lỗi, không chạy test, dùng expected sai hoặc test quá yếu.

**Cải thiện:** hiển thị discovered, executed, passed, failed, skipped, blocked và flaky; điều tra test không chạy.

### 13.6. Tự động rerun để che flaky test

Pipeline rerun đến khi pass rồi chỉ báo lần cuối.

**Cải thiện:** giữ kết quả ban đầu, ghi rerun, theo dõi flaky rate và mở công việc sửa nguyên nhân.

### 13.7. Gắn target cứng cho mọi nhóm

Một ngưỡng coverage chung có thể không phù hợp với module có rủi ro và kiến trúc khác nhau.

**Cải thiện:** đặt guardrail theo rủi ro, giải thích ngoại lệ và xem xét chất lượng bằng chứng.

## 14. Quy trình sử dụng metrics để quyết định kiểm thử tiếp theo

1. **Xác định quyết định:** cần biết rủi ro nào chưa được kiểm tra, vì sao pipeline chậm hay vì sao defect lọt ra?
2. **Chọn metric liên quan:** requirement coverage, branch coverage, mutation score, flaky rate hoặc defect trend.
3. **Xác minh định nghĩa:** denominator, nguồn dữ liệu, build và phạm vi.
4. **Phân nhóm theo rủi ro:** ưu tiên chức năng, tài sản và failure mode có tác động cao.
5. **Đối chiếu bằng chứng:** xem test thực sự chạy, expected có đúng và assertion có ý nghĩa không.
6. **Tìm điểm mù:** nhánh, trạng thái, dữ liệu, role, platform hoặc integration chưa được kiểm tra.
7. **Chọn hành động:** thêm test, sửa test, sửa môi trường, điều tra defect hoặc thay đổi requirement.
8. **Đo lại sau thay đổi:** xem rủi ro đã giảm chưa, không chỉ xem phần trăm tăng.
9. **Ghi giới hạn:** nêu điều chưa được kiểm tra và assumption còn tồn tại.

### 14.1. Ví dụ quyết định

Dashboard cho thấy branch coverage giảm từ 82% xuống 75% sau khi thêm module mới. Trước khi yêu cầu tăng coverage:

- Xác định denominator có tăng do module mới không.
- Xem nhánh chưa chạy thuộc code nào.
- Đánh giá module mới có rủi ro gì.
- Kiểm tra requirement và risk coverage.
- Chọn test cần bổ sung dựa trên các nhánh và failure mode quan trọng.

Giảm phần trăm có thể phản ánh phạm vi code mới, không nhất thiết là chất lượng test cũ giảm.

## 15. Bài tập thực hành

### Bài 1 – Test count tăng

Một suite tăng từ 200 lên 500 test, nhưng tất cả test mới đều kiểm tra cùng một response status. Có thể kết luận chất lượng tăng không?

**Đáp án:** Không. Test count tăng nhưng chưa có bằng chứng rằng các rủi ro hoặc hành vi mới được kiểm tra. Cần xem mục tiêu, expected và độ độc lập của test.

### Bài 2 – Coverage 100%

Một module đạt 100% line coverage nhưng không có assertion ở một số test. Điều gì được chứng minh và điều gì chưa?

**Đáp án:** Code được thực thi theo định nghĩa line coverage. Chưa chứng minh output hoặc state đúng, requirement được bao phủ hay defect có thể bị phát hiện.

### Bài 3 – Assertion count

Một test có 25 assertion nhưng 20 assertion kiểm tra cùng một điều kiện not-null. Cách review nào phù hợp?

**Đáp án:** Xem assertion nào bổ sung bằng chứng độc lập, loại trùng lặp và bổ sung kiểm tra có ý nghĩa với expected, state và side effect.

### Bài 4 – Chọn metric cho rủi ro

Rủi ro là callback payment lặp tạo hai giao dịch. Bạn sẽ xem những bằng chứng nào?

**Gợi ý:** Requirement/risk coverage, test idempotency, state transition, database record, event count, mutation test cho logic deduplication và defect history.

### Bài 5 – Đọc coverage thay đổi

Line coverage giảm sau khi thêm nhiều code mới. Có nên yêu cầu nhóm thêm test cho đến khi phần trăm trở lại mức cũ?

**Đáp án:** Chưa. Trước tiên kiểm tra denominator, code mới, rủi ro và requirement. Chọn test dựa trên khoảng trống quan trọng; không tối ưu phần trăm một cách mù quáng.

### Bài 6 – Pass rate cao nhưng production defect tăng

Suite có pass rate 99%, nhưng defect nghiêm trọng vẫn lọt ra production. Nêu các khả năng cần điều tra.

**Gợi ý:** Test basis thiếu, expected sai, coverage không đúng chiều rủi ro, assertion yếu, integration chưa được kiểm tra, dữ liệu/môi trường khác production hoặc test không được chạy đầy đủ.

### Bài 7 – Flaky test

Một test pass 7 lần và fail 3 lần với cùng build. Dashboard chỉ ghi lần chạy cuối pass. Điều gì cần thay đổi?

**Đáp án:** Lưu toàn bộ kết quả, phân loại flaky, theo dõi rerun rate và điều tra shared state, timing, race, dependency hoặc dữ liệu ngẫu nhiên.

### Bài 8 – Thiết kế dashboard

Chọn tối đa năm metric để trả lời câu hỏi “các rủi ro nghiêm trọng đã có bằng chứng đủ tin cậy chưa?”.

**Gợi ý:** Risk coverage theo severity, requirement coverage của luồng quan trọng, executed/pass/blocked, mutation score cho logic cốt lõi và escaped defects theo severity/phase. Nêu rõ phạm vi và denominator.

### Bài 9 – Chuyển metric thành hành động

Branch coverage của authorization thấp, nhưng line coverage tổng là 96%. Hành động tiếp theo là gì?

**Đáp án:** Xác định các nhánh role/tenant/ownership chưa được thực thi, đánh giá tác động bảo mật, thiết kế test cho allow/deny và truy cập chéo tenant, sau đó kiểm tra trạng thái và dữ liệu không bị lộ.

## 16. Checklist sử dụng coverage và metrics

- [ ] Mục tiêu chất lượng hoặc quyết định cần hỗ trợ được nêu rõ.
- [ ] Test count được phân biệt với số test đã thực sự chạy.
- [ ] Assertion count không được dùng làm đại diện cho độ sâu kiểm thử.
- [ ] Mỗi coverage report nêu rõ loại coverage và denominator.
- [ ] Exclusion và thay đổi phạm vi được công khai.
- [ ] Code coverage được xem cùng requirement, workflow, state và risk coverage.
- [ ] Test có expected đáng tin và assertion có ý nghĩa.
- [ ] Các rủi ro cao có test và bằng chứng phù hợp.
- [ ] Mutation testing được cân nhắc cho logic cốt lõi.
- [ ] Defect trend và escaped defects được phân tích theo severity và phase.
- [ ] Flaky rate và rerun được ghi nhận đầy đủ.
- [ ] Thời gian chạy được xem cùng giá trị và mức rủi ro của suite.
- [ ] Dashboard theo dõi xu hướng và phân nhóm theo module/rủi ro.
- [ ] Không xếp hạng cá nhân bằng test count hoặc defect count thô.
- [ ] Target có lý do, ngoại lệ được giải thích và không khuyến khích làm đẹp số.
- [ ] Mỗi metric dẫn đến câu hỏi hoặc hành động cụ thể.
- [ ] Kết luận nêu rõ điểm mù và phần chưa được xác minh.

## 17. Ghi nhớ

**Số test case, số assertion và phần trăm coverage là các tín hiệu hữu ích nhưng không phải mục tiêu duy nhất của kiểm thử.** Test count mô tả quy mô, assertion count mô tả số phép kiểm tra theo cách đếm của công cụ, còn code coverage mô tả phần code đã được thực thi. Không số nào tự chứng minh expected đúng, requirement được bảo vệ hay defect sẽ bị phát hiện.

Hãy đọc coverage theo đúng loại và denominator; kết hợp requirement, workflow, state và risk coverage. Đánh giá chiều sâu bằng chất lượng assertion, các nhánh quan trọng, mutation testing và khả năng phát hiện defect. Theo dõi thêm flaky rate, escaped defects, thời gian phản hồi và chi phí bảo trì để hiểu cả độ tin cậy lẫn hiệu quả vận hành của bộ test.

Mỗi metric nên phục vụ một câu hỏi và dẫn đến một hành động. Ưu tiên rủi ro có tác động cao, giữ bằng chứng về test thực sự đã chạy, công khai giới hạn và không thay đổi expected hay loại bỏ phạm vi chỉ để làm dashboard đẹp hơn. Chất lượng kiểm thử được thể hiện qua mức độ giảm bất định và phát hiện sai lệch có ý nghĩa, không phải qua một con số đơn lẻ.
