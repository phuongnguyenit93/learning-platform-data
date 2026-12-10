# Tối giản bộ test mà vẫn giữ mức bao phủ và giá trị bảo vệ

Một bộ test lớn không tự động đồng nghĩa với khả năng bảo vệ tốt. Theo thời gian, test được thêm để xử lý lỗi, mở rộng tính năng và kiểm tra nhiều tầng khác nhau. Một số test có thể trở nên trùng mục tiêu, kiểm tra dữ liệu không còn đại diện hoặc chỉ xác minh chi tiết implementation đã thay đổi. Chúng làm tăng thời gian chạy và chi phí bảo trì, trong khi các rủi ro quan trọng vẫn có thể chưa được bảo vệ.

Tối giản bộ test là quá trình chọn và tổ chức lại test sao cho giảm được phần trùng lặp hoặc chi phí không cần thiết mà vẫn giữ các mục tiêu bao phủ và bằng chứng có giá trị. Không thể chỉ xóa các test có tên giống nhau hoặc giữ lại một test cho mỗi chức năng. Hai test cùng gọi một API có thể bảo vệ hai rủi ro khác nhau; ngược lại, hai test ở hai file khác nhau có thể cùng kiểm tra một điều kiện với cùng dữ liệu và cùng oracle.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Bài viết này hướng dẫn cách mô hình hóa mục tiêu bao phủ, phát hiện test trùng hoặc bị test khác bao hàm, đánh giá đóng góp duy nhất và chi phí, rồi rút gọn bộ test mà vẫn bảo vệ các requirement, boundary, state transition và risk quan trọng.

## 1. Tối giản bộ test có nghĩa là gì?

Một bộ test cần cung cấp bằng chứng cho những điều hệ thống phải làm đúng và những rủi ro cần được phát hiện. Tối giản không có nghĩa là làm cho số lượng test nhỏ nhất bằng mọi giá. Mục tiêu là giữ một tập test đủ mạnh với chi phí thực thi và bảo trì hợp lý.

Khi xem xét một test, cần trả lời:
- Test đang bảo vệ requirement, business rule, NFR, contract hoặc risk nào?
- Điều kiện và failure mode nào được kiểm tra?
- Test có đóng góp bằng chứng riêng mà test khác chưa có không?
- Nếu bỏ test, loại lỗi nào có thể không còn bị phát hiện?
- Có test khác thay thế được cùng mục tiêu với độ tin cậy tương đương không?
- Chi phí chạy, setup, dữ liệu, môi trường và bảo trì là bao nhiêu?

Một test chỉ nên được loại bỏ khi có bằng chứng rằng phần bảo vệ của nó đã được bao phủ đầy đủ ở nơi khác hoặc mục tiêu đó không còn thuộc phạm vi cần bảo vệ.

### 1.1. Phân biệt giảm số lượng với giảm giá trị

Ví dụ, có 10 test UI cùng tạo đơn hàng với dữ liệu gần giống nhau. Nếu tất cả chỉ xác minh một thông báo “Đặt hàng thành công”, có thể một số test đang lặp lại cùng mục tiêu. Nhưng nếu từng test kiểm tra quyền tenant, coupon, tồn kho, thanh toán và trạng thái đơn khác nhau, việc gộp chúng có thể làm mất coverage.

| Thay đổi | Kết quả có thể xảy ra |
|---|---|
| Xóa test trùng objective, input class và oracle | Giảm chi phí mà không mất mục tiêu được bảo vệ |
| Chuyển nhiều trường hợp logic xuống unit/API và giữ một số E2E đại diện | Có thể giảm thời gian chạy và tăng khả năng chẩn đoán |
| Xóa test chỉ vì chạy chậm | Có thể loại bỏ bằng chứng cho risk quan trọng |
| Giữ test có line coverage cao nhất | Có thể bỏ mất test bảo vệ rule hoặc boundary khác |
| Gộp nhiều test vào một test lớn với nhiều nhánh | Giảm số lượng nhưng tăng độ khó chẩn đoán và có thể làm giảm độ rõ của oracle |

### 1.2. Tối giản khác với chọn test để chạy

Hai hoạt động có liên quan nhưng không giống nhau:

- **Test suite minimization:** thay đổi tập test được duy trì lâu dài bằng cách loại bỏ hoặc hợp nhất các test đã được chứng minh là dư thừa.
- **Test selection:** chọn một tập con để chạy trong một lần build hoặc khi một vùng code thay đổi, trong khi toàn bộ suite vẫn được giữ.

Ví dụ, mỗi commit có thể chỉ chạy unit và integration test liên quan tới module bị sửa; trước release vẫn chạy đầy đủ regression suite. Test selection giúp rút ngắn feedback loop mà không nhất thiết loại bỏ test khỏi bộ regression.

## 2. Xác định mục tiêu bao phủ trước khi rút gọn

Không thể biết test nào dư nếu chưa xác định điều gì cần được bao phủ. Bắt đầu bằng cách lập danh sách các mục tiêu kiểm thử (coverage obligations) từ requirement, business rule và risk.

Một mục tiêu bao phủ có thể là:
- Một acceptance criterion.
- Một equivalence class hoặc boundary.
- Một tổ hợp điều kiện trong decision table.
- Một state transition hợp lệ hoặc bị cấm.
- Một invariant cần được bảo toàn.
- Một failure mode tại boundary.
- Một NFR với workload và ngưỡng đo.
- Một contract hoặc cấu hình được hỗ trợ.
- Một regression defect đã từng xảy ra.

### 2.1. Các chiều bao phủ cần xem xét

| Chiều bao phủ | Ví dụ mục tiêu |
|---|---|
| Requirement / acceptance criterion | Thành viên active đủ điều kiện được giảm giá |
| Business rule | Tổng tiền bằng hoặc lớn hơn ngưỡng mới được áp dụng discount |
| Equivalence class | Member active, guest, member expired |
| Boundary | Giá trị dưới, tại và trên ngưỡng |
| Decision combination | Membership hợp lệ kết hợp với subtotal đủ điều kiện |
| State transition | PENDING sang PAID; CANCELLED không sang DELIVERED |
| Invariant | Không bán vượt tồn kho; không thu tiền hai lần |
| Risk / failure mode | Retry sau timeout không tạo payment trùng |
| Integration boundary | Event không mất sau database commit |
| Non-functional requirement | p95 latency đạt ngưỡng ở workload quy định |
| Compatibility | Browser, OS hoặc API version thuộc phạm vi hỗ trợ |
| Historical regression | Lỗi đã từng xảy ra không tái xuất hiện |

Không phải mọi test phải bao phủ mọi chiều. Hãy gắn mỗi test với những mục tiêu mà dữ liệu, hành động và oracle thực sự xác minh.

### 2.2. Xác định mục tiêu bắt buộc và mục tiêu có thể tối ưu

Trước khi tối giản, phân loại coverage obligation:
- **Bắt buộc:** yêu cầu pháp lý, bảo mật, tài chính, safety, contract hoặc risk cao.
- **Quan trọng:** hành vi thường dùng, boundary phổ biến, luồng tích hợp trọng yếu.
- **Bổ trợ:** kiểm tra phụ, trường hợp ít rủi ro hoặc bằng chứng bổ sung.
- **Không còn áp dụng:** hành vi đã bị loại bỏ hoặc requirement được thay thế.

Việc phân loại cần dựa trên risk và quyết định của owner. Không tự chuyển một mục tiêu bắt buộc thành bổ trợ chỉ vì test khó chạy.

## 3. Xây dựng ma trận coverage

Ma trận coverage cho biết test nào bảo vệ mục tiêu nào. Đây là cơ sở để phát hiện test trùng và phần coverage chỉ có một test duy nhất.

Ví dụ:

| Test ID | BR-01 Discount | BR-02 Guest | RISK-01 Payment duplicate | RISK-02 Oversell | RISK-03 Event loss |
|---|---:|---:|---:|---:|---:|
| T-01 Member boundary unit | ✓ |  |  |  |  |
| T-02 Member discount above threshold | ✓ |  |  |  |  |
| T-03 Guest discount unit |  | ✓ |  |  |  |
| T-04 Checkout API member active | ✓ |  |  |  |  |
| T-05 Checkout UI member active | ✓ |  |  |  |  |
| T-06 Payment retry integration |  |  | ✓ |  |  |
| T-07 Inventory concurrency |  |  |  | ✓ |  |
| T-08 Outbox recovery |  |  |  |  | ✓ |
| T-09 Checkout UI guest |  | ✓ |  |  |  |

Ma trận chỉ là mô hình đơn giản. Trong thực tế, mỗi mục tiêu có thể cần nhiều mức bằng chứng, ví dụ:
- Unit test chứng minh phép tính discount.
- API integration test chứng minh dữ liệu và contract.
- E2E test chứng minh một hành trình người dùng quan trọng.

Không nên đánh dấu coverage chỉ vì test có nhắc tới feature. Cần xác minh precondition, input, action và oracle thực sự kiểm tra mục tiêu đó.

### 3.1. Ma trận coverage có trọng số

Một mục tiêu có thể có mức độ quan trọng khác mục tiêu khác. Ghi trọng số dựa trên impact, likelihood, exposure và yêu cầu bắt buộc.

| Coverage obligation | Trọng số ví dụ | Mức yêu cầu |
|---|---:|---|
| Không thu tiền hai lần | 10 | Bắt buộc |
| Không bán vượt tồn kho | 10 | Bắt buộc |
| Event không mất sau commit | 9 | Bắt buộc |
| Discount đúng tại boundary | 7 | Quan trọng |
| Guest không nhận ưu đãi thành viên | 6 | Quan trọng |
| Thông báo hiển thị đúng câu chữ phụ | 2 | Bổ trợ |

Trọng số chỉ hỗ trợ ưu tiên, không thay thế các yêu cầu bắt buộc. Một mục tiêu có trọng số thấp vẫn có thể phải được giữ nếu contract hoặc policy yêu cầu.

## 4. Nhận diện test trùng lặp

Test trùng lặp là test cung cấp gần như cùng bằng chứng cho cùng mục tiêu. Không nên chỉ so sánh tên, file hoặc endpoint.

Hãy so sánh sáu yếu tố:
1. Objective hoặc requirement/risk được bảo vệ.
2. Preconditions và trạng thái ban đầu.
3. Input class, boundary hoặc tổ hợp điều kiện.
4. Hành động và boundary được đi qua.
5. Oracle, invariant và side effect được kiểm tra.
6. Failure mode mà test có thể phát hiện.

Hai test chỉ được xem là ứng viên trùng khi các yếu tố này tương đương đủ mức và việc loại một test không làm mất bằng chứng cần thiết.

### 4.1. Ví dụ test trùng

T-10:
- Tạo member active.
- Subtotal 600.000.
- Gọi pricing service.
- Assert discount 10%.

T-11:
- Tạo member active.
- Subtotal 600.000.
- Gọi cùng pricing service.
- Assert discount 10%.

Nếu cả hai dùng cùng loại fixture, cùng tầng, cùng oracle và không có khác biệt về môi trường hoặc regression history, chúng có thể là duplicate. Có thể giữ một test có tên rõ, dữ liệu ổn định và assertion đầy đủ.

### 4.2. Cùng endpoint không có nghĩa là trùng

Hai test đều gọi **POST /orders** có thể bảo vệ hai mục tiêu khác nhau:
- User không thể tạo đơn trong tenant khác.
- Retry cùng **idempotency key** không tạo đơn trùng.

Cùng endpoint nhưng actor, điều kiện, risk và oracle khác nhau. Không gộp chúng chỉ vì cùng API.

### 4.3. Cùng expected status không có nghĩa là cùng oracle

Hai test đều mong đợi HTTP 403 có thể kiểm tra:
- Người dùng thiếu role.
- Người dùng thuộc tenant khác.
- Resource đã bị thu hồi quyền.
- Token hợp lệ nhưng thiếu scope.

Nếu chỉ assert status 403, các test có thể trông giống nhau nhưng cần xem từng rule và dữ liệu. Một test có thể cần xác minh không lộ dữ liệu, không tạo side effect hoặc ghi audit event đúng.

## 5. Test subsumption: một test có bao hàm test khác không?

Một test A được xem là có khả năng bao hàm test B nếu A kiểm tra mọi mục tiêu quan trọng mà B bảo vệ, với bằng chứng có chất lượng tương đương hoặc tốt hơn. Đây là quan hệ **subsumption**, mạnh hơn việc hai test có vẻ giống nhau.

Ví dụ:
- B kiểm tra member active ở subtotal 600.000.
- A kiểm tra một tập dữ liệu gồm 499.999, 500.000 và 600.000, với assertion đúng cho từng trường hợp.
- Nếu A chạy cùng tầng hoặc có mức bằng chứng phù hợp, B có thể không còn đóng góp riêng.

Tuy nhiên, một test integration không tự động bao hàm unit test chỉ vì nó chạy qua cùng logic. Unit test có thể kiểm tra nhiều nhánh và boundary độc lập nhanh hơn, dễ chẩn đoán hơn. Integration test lại cung cấp bằng chứng về wiring, serialization và persistence. Mức bằng chứng khác nhau cần được ghi nhận.

### 5.1. Điều kiện để kết luận subsumption

Trước khi loại test B, xác minh:
- Mọi coverage obligation của B đều có trong A.
- A tạo đúng dữ liệu và điều kiện của B.
- Oracle của A kiểm tra cùng kết quả hoặc invariant.
- A chạy ổn định và có môi trường đáng tin cậy.
- A không chỉ dựa vào mock cho boundary mà B đang xác minh thật.
- Thời gian phản hồi khi A fail vẫn đủ để chẩn đoán.
- Không có lịch sử regression hoặc policy yêu cầu giữ B riêng.

### 5.2. Không nhầm test bao hàm với test mạnh hơn ở mọi mặt

Một E2E test có thể đi qua nhiều thành phần hơn unit test, nhưng không nhất thiết tốt hơn ở mọi mục tiêu. E2E thường chậm, dễ bị nhiễu môi trường và khó xác định nguyên nhân. Unit test có thể kiểm tra boundary value rất chính xác.

Thay vì chọn một tầng duy nhất, có thể giữ một bộ bằng chứng nhiều tầng:
- Unit cho quy tắc và biên.
- Integration cho transaction, contract và persistence.
- E2E cho một số hành trình quan trọng.

Tối giản là giảm phần dư thừa trong từng lớp và giữa các lớp, đồng thời giữ các bằng chứng bổ sung thực sự cần thiết.

## 6. Đánh giá đóng góp duy nhất của từng test

Một test có giá trị đặc biệt nếu nó là test duy nhất bao phủ một mục tiêu hoặc failure mode. Trước khi xóa, hãy tìm các **unique coverage obligations** mà test đang bảo vệ.

Ví dụ:
- Chỉ T-06 kiểm tra retry sau khi payment provider đã commit nhưng response bị mất.
- Chỉ T-07 kiểm tra concurrency khi tồn kho còn một đơn vị.
- Chỉ T-08 kiểm tra outbox khi broker unavailable sau DB commit.

Dù các test này chạy lâu hơn, chúng có thể bảo vệ risk lớn và không nên bị loại vì số lượng test khác đã bao phủ cùng feature.

### 6.1. Unique coverage không chỉ là một dấu ✓

Cần xác định test thực sự tạo điều kiện:
- Test concurrency phải chạy nhiều request đồng thời, không chỉ chạy tuần tự.
- Test timeout payment phải đặt fault sau provider commit nếu mục tiêu là unknown outcome.
- Test outbox phải làm broker lỗi sau khi database đã commit.
- Test authorization phải dùng actor hoặc tenant khác thực sự.
- Test NFR phải tạo workload và đo metric theo ngưỡng.

Một dấu ✓ trong ma trận mà không có điều kiện và oracle cụ thể có thể tạo coverage giả.

## 7. Đánh giá chi phí và độ tin cậy của test

Coverage là một phía; chi phí và độ tin cậy là phía còn lại. Một test có thể bao phủ nhiều mục tiêu nhưng:
- Chạy rất lâu.
- Cần môi trường khó khởi tạo.
- Thường xuyên flaky.
- Tạo dữ liệu khó cleanup.
- Fail nhưng không chỉ ra nguyên nhân.
- Phụ thuộc vào service bên ngoài.
- Khó chạy song song.

Các yếu tố cần ghi nhận:

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Execution time | Mất bao lâu để chạy và chờ kết quả? |
| Setup cost | Cần khởi tạo bao nhiêu dependency và fixture? |
| Maintenance cost | Có thường phải sửa khi implementation thay đổi không? |
| Flakiness | Tần suất fail không ổn định là bao nhiêu? |
| Diagnostic value | Khi fail có xác định được nguyên nhân không? |
| Isolation | Có chạy song song mà không va chạm dữ liệu không? |
| Environment dependency | Có cần sandbox hoặc môi trường đặc biệt không? |
| Unique protection | Có mục tiêu nào chỉ test này bảo vệ không? |
| Risk importance | Nếu bỏ test, hậu quả tiềm tàng là gì? |

Không nên xếp hạng test chỉ theo execution time. Một test 10 phút bảo vệ payment idempotency có thể đáng giữ hơn một test 2 giây không có mục tiêu rõ.

### 7.1. Flaky test không tự động là test dư

Flaky test là test có kết quả thay đổi không ổn định trong điều kiện tương đương. Nó có thể phản ánh:
- Race condition thật.
- Test data dùng chung.
- Timing hoặc clock phụ thuộc môi trường.
- Dependency không ổn định.
- Oracle thiếu đồng bộ.
- Cleanup chưa hoàn tất.

Nếu test bảo vệ risk cao, cần điều tra và sửa độ ổn định. Quarantine có thể là biện pháp tạm thời để quản lý pipeline, nhưng phải có owner, lý do và thời hạn review. Không xóa test chỉ để làm đẹp tỷ lệ pass.

## 8. Ước lượng giá trị bảo vệ

Có thể dùng một mô hình đánh giá đơn giản để hỗ trợ quyết định. Mô hình không phải chuẩn bắt buộc và không nên thay thế review.

Một cách nhìn:

~~~text
Test value =
  unique risk-weighted coverage
  x evidence confidence
  x diagnostic usefulness
  ------------------------------------------------
  execution cost + maintenance cost + instability cost
~~~

Trong đó:
- **Unique risk-weighted coverage:** trọng số của các mục tiêu mà test là bằng chứng duy nhất hoặc bổ sung quan trọng.
- **Evidence confidence:** mức tin cậy của môi trường, oracle và boundary thực sự được kiểm tra.
- **Diagnostic usefulness:** khả năng xác định nguyên nhân khi test fail.
- **Execution cost:** thời gian và tài nguyên chạy.
- **Maintenance cost:** công sức giữ test đúng khi yêu cầu và implementation thay đổi.
- **Instability cost:** chi phí điều tra flaky result và rerun.

Không cần tính ra một điểm chính xác cho mọi test. Mô hình giúp người review không đánh đồng “test chạy lâu” với “test ít giá trị”.

### 8.1. Bảng quyết định giữ, sửa hoặc loại

| Unique protection | Risk | Độ tin cậy | Chi phí | Quyết định tham khảo |
|---|---|---|---|---|
| Cao | Cao | Cao | Vừa | Giữ |
| Cao | Cao | Thấp | Cao | Sửa hoặc thay thế, chưa xóa |
| Thấp | Thấp | Cao | Cao | Xem xét hợp nhất hoặc loại |
| Thấp | Cao | Thấp | Thấp | Cải thiện oracle hoặc tầng kiểm thử |
| Trùng hoàn toàn | Thấp/Vừa | Tương đương | Một test rẻ hơn | Giữ đại diện tốt hơn |
| Trùng mục tiêu nhưng khác boundary | Cao | Khác nhau | Vừa | Giữ cả hai nếu bảo vệ điều kiện khác nhau |

## 9. Dùng bài toán Set Cover như một công cụ hỗ trợ

Khi có nhiều test và nhiều coverage obligation, có thể mô hình hóa bài toán chọn tập test như **Set Cover**:
- Tập U: các mục tiêu cần được bao phủ.
- Mỗi test Tᵢ: tập các mục tiêu mà test đó thực sự kiểm tra.
- Chi phí Cᵢ: thời gian, tài nguyên và bảo trì.
- Trọng số Wⱼ: mức quan trọng của từng mục tiêu.

Mục tiêu là chọn một tập test có tổng chi phí hợp lý nhưng vẫn bao phủ tất cả mục tiêu bắt buộc.

Bài toán chọn tập tối ưu có thể phức tạp khi suite lớn và có nhiều ràng buộc. Một heuristic tham lam có thể hỗ trợ sắp xếp, nhưng kết quả cần được review.

### 9.1. Heuristic chọn test theo đóng góp biên

Có thể lặp:
1. Chọn trước các test bắt buộc theo policy hoặc risk.
2. Tính các coverage obligation chưa được bảo vệ.
3. Với từng test còn lại, tính tổng trọng số mục tiêu mới mà nó bao phủ.
4. Chia phần đóng góp mới cho chi phí ước lượng.
5. Chọn test có tỷ lệ đóng góp/chi phí cao.
6. Cập nhật tập mục tiêu còn thiếu.
7. Lặp tới khi mọi mục tiêu bắt buộc được bao phủ.
8. Review các test bị loại để bảo đảm không mất bằng chứng theo tầng hoặc lịch sử.

Pseudocode minh họa:

~~~python
selected = set(mandatory_tests)
uncovered = required_obligations - coverage(selected)

while uncovered:
    candidates = []

    for test in remaining_tests - selected:
        new_items = coverage(test) & uncovered
        weighted_gain = sum(weight(item) for item in new_items)
        cost = estimate_cost(test)

        if new_items:
            score = float("inf") if cost == 0 else weighted_gain / cost
            candidates.append((score, test))

    if not candidates:
        raise CoverageGap(uncovered)

    best_test = max(candidates, key=lambda item: item[0])[1]
    selected.add(best_test)
    uncovered -= coverage(best_test)
~~~

Mã chỉ mô tả ý tưởng. Cần xử lý trường hợp cost bằng 0, ràng buộc tầng test, dependency, nhóm test phải chạy cùng nhau và mục tiêu cần nhiều hơn một loại bằng chứng. Không nên để thuật toán tự xóa test mà không có review.

### 9.2. Khi một mục tiêu cần nhiều bằng chứng

Set Cover cơ bản thường xem một mục tiêu được bao phủ khi có ít nhất một test. Nhưng một số risk cần bằng chứng độc lập ở nhiều tầng:
- Unit test xác minh rule idempotency trong service.
- Integration test xác minh provider reference không bị duplicate.
- Recovery test xác minh response loss sau commit.

Trong trường hợp này, mục tiêu có thể được mô hình hóa thành nhiều obligation riêng, ví dụ **idempotency_logic**, **provider_contract** và **unknown_outcome_recovery**, thay vì một mục tiêu chung “payment idempotent”.

## 10. Ví dụ tối giản bộ test checkout

Giả sử checkout có các yêu cầu:
- BR-01: Member active được giảm giá khi subtotal đạt ngưỡng.
- BR-02: Guest không nhận member discount.
- RISK-01: Retry sau payment timeout không thu tiền hai lần.
- RISK-02: Không bán vượt tồn kho khi nhiều request đồng thời.
- RISK-03: Event không mất sau database commit khi broker unavailable.

Danh sách test ban đầu:

| Test | Mô tả | Chi phí giả định |
|---|---|---:|
| T-01 | Unit member discount tại ngưỡng | 1 |
| T-02 | Unit member discount trên ngưỡng | 1 |
| T-03 | Unit guest không nhận discount | 1 |
| T-04 | API checkout member active | 4 |
| T-05 | UI checkout member active | 8 |
| T-06 | Payment retry sau response loss | 6 |
| T-07 | Inventory concurrency | 7 |
| T-08 | Outbox recovery khi broker lỗi | 7 |
| T-09 | UI checkout guest không có discount | 8 |
| T-10 | Unit test gọi private discount helper | 1 |

Chi phí là điểm tương đối minh họa, không phải số phút thực tế.

### 10.1. Xác định đóng góp

- T-01 và T-02 kiểm tra hai lớp giá trị khác nhau. Nếu yêu cầu chỉ cần chứng minh biên và công thức ở các giá trị đó, có thể dùng parameterized test nhưng vẫn giữ từng case trong report.
- T-03 bảo vệ guest path.
- T-04 kiểm tra API integration, dữ liệu và contract checkout.
- T-05 kiểm tra hành trình UI member. Nó có thể bổ sung bằng chứng về hiển thị và tích hợp frontend.
- T-06 bảo vệ payment unknown outcome.
- T-07 bảo vệ invariant tồn kho dưới concurrency.
- T-08 bảo vệ outbox và event recovery.
- T-09 có thể trùng phần lớn với T-03 nếu chỉ kiểm tra cùng quy tắc guest; nhưng nếu nó bảo vệ nội dung UI hoặc hiển thị giá, cần ghi mục tiêu đó riêng.
- T-10 chỉ kiểm tra private helper. Nếu không có contract kỹ thuật hoặc risk riêng, có thể thay bằng test public behavior hoặc loại sau khi xác minh.

### 10.2. Một bộ rút gọn có thể chấp nhận

Giả sử T-04 đã kiểm tra member discount ở API và T-05 chỉ xác minh cùng kết quả đó trên UI mà không có mục tiêu UI riêng. Có thể giữ T-01, T-02, T-03, T-04, T-06, T-07 và T-08; xem xét loại T-05 hoặc giảm phạm vi để chỉ kiểm tra một hành trình UI đại diện; xem xét T-09 sau khi xác minh không có oracle hiển thị riêng; thay thế hoặc retire T-10 nếu không tìm được mục tiêu kỹ thuật.

Không được loại T-06, T-07 hoặc T-08 chỉ vì T-04 chạy qua checkout thành công. T-04 không tạo các fault và interleaving mà ba test kia cần kiểm tra.

### 10.3. So sánh trước và sau

| Mục tiêu | Trước tối giản | Sau tối giản |
|---|---|---|
| Member discount boundary | T-01, T-02, T-04, T-05 | T-01, T-02, T-04 |
| Guest discount | T-03, T-09 | T-03 |
| Payment unknown outcome | T-06 | T-06 |
| Inventory concurrency | T-07 | T-07 |
| Outbox recovery | T-08 | T-08 |
| UI presentation | T-05, T-09 nếu có assertion riêng | Giữ một UI test nếu đây là mục tiêu bắt buộc |

Bộ sau có ít test hơn nhưng vẫn giữ các mục tiêu quan trọng. Nếu UI presentation là requirement riêng, phải giữ bằng chứng UI tương ứng; không dùng API test để tuyên bố đã bao phủ hiển thị giao diện.

## 11. Gộp test mà không làm mất khả năng chẩn đoán

Gộp test có thể giảm setup lặp lại, nhưng một test quá lớn thường làm tăng số nguyên nhân có thể khiến nó fail.

Ví dụ, một test checkout duy nhất có thể:
- Tạo user.
- Tạo cart.
- Áp dụng coupon.
- Giữ tồn kho.
- Thanh toán.
- Tạo đơn.
- Phát event.
- Gửi email.

Nếu test fail ở cuối, khó biết lỗi ở rule giảm giá, inventory, payment, persistence hay notification. Nếu mỗi bước có mục tiêu riêng, nên giữ các test nhỏ ở tầng phù hợp và chỉ có một số E2E đại diện.

### 11.1. Có thể hợp nhất khi nào?

Hợp nhất phù hợp khi:
- Các test có cùng objective.
- Điều kiện và dữ liệu không đại diện cho các equivalence class khác nhau.
- Oracle tương đương.
- Không cần phân biệt kết quả hoặc owner riêng.
- Việc parameterize không làm mất khả năng xác định row thất bại.
- Test sau hợp nhất không tạo thêm side effect hoặc phụ thuộc khó kiểm soát.

### 11.2. Không nên gộp khi nào?

Không nên gộp nếu:
- Các test bảo vệ risk khác nhau.
- Các test kiểm tra boundary hoặc transition khác nhau.
- Một test cần dependency thật, test kia dùng mock có mục tiêu riêng.
- Một test là regression cho incident quan trọng.
- Việc gộp làm một failure che lấp các assertion khác.
- Một test có thể chạy độc lập nhưng test gộp yêu cầu môi trường đặc biệt.
- Test cần tần suất chạy hoặc mức ưu tiên khác nhau.

## 12. Giữ lại bằng chứng nhiều tầng

Một test suite cân bằng thường có nhiều tầng, vì mỗi tầng phát hiện một nhóm lỗi khác nhau.

| Tầng | Giá trị bảo vệ | Ví dụ |
|---|---|---|
| Unit | Logic, boundary, decision rule, invariant cục bộ | Discount calculation |
| Component/service | Hành vi service và collaborator | Coupon eligibility |
| API integration | Contract, validation, auth, persistence | Checkout request và order state |
| Database integration | Transaction, constraint, isolation, locking | Không lost update |
| Message integration | Publish, acknowledgement, redelivery | Outbox và consumer dedup |
| UI/E2E | Hành trình người dùng và kết nối nhiều thành phần | Checkout member |
| NFR | Hiệu năng, độ tin cậy và sức chứa | Load, soak và recovery metrics |

Không cần mỗi rule có test ở mọi tầng. Chọn tầng dựa trên nơi có thể quan sát oracle tốt nhất và loại lỗi cần phát hiện. Giữ các test ở tầng cao cho những rủi ro xuyên boundary hoặc hành trình quan trọng.

## 13. Test selection theo thay đổi code

Nếu mục tiêu là rút ngắn thời gian CI, có thể chọn test dựa trên tác động của thay đổi:
- File hoặc module bị sửa.
- Dependency graph.
- Requirement và risk liên quan.
- Test tag hoặc ownership.
- Lịch sử lỗi và vùng thường thay đổi.
- Các test smoke hoặc contract bắt buộc.

Ví dụ:
- Sửa pricing rule: chạy unit boundary, pricing service, checkout API và một E2E đại diện.
- Sửa payment adapter: chạy contract, payment integration, idempotency/recovery và các test checkout quan trọng.
- Sửa outbox publisher: chạy database/outbox, broker integration, redelivery và recovery tests.

Test selection không được bỏ qua test bắt buộc theo policy. Cần có full regression định kỳ hoặc trước release để phát hiện phụ thuộc mà impact analysis không nhận ra.

### 13.1. Tránh phụ thuộc hoàn toàn vào lịch sử

Test chưa từng fail vẫn có thể bảo vệ risk cao. Test selection chỉ dựa trên lịch sử fail có thể bỏ sót những test quan trọng nhưng ít khi phát hiện lỗi. Dùng lịch sử như một tín hiệu bổ sung, không phải tiêu chí duy nhất.

## 14. Đánh giá tác động trước khi xóa test

Trước khi retire test, cần thực hiện một review có kiểm soát:

1. Đọc objective, requirement/risk link, precondition và oracle.
2. Xác định coverage obligation duy nhất.
3. Tìm test khác có thể bao hàm mục tiêu.
4. So sánh test level và boundary được xác minh.
5. Kiểm tra lịch sử defect mà test từng bắt.
6. Kiểm tra test có được gọi bởi suite, pipeline hoặc quy trình release nào.
7. Kiểm tra fixture, setup hoặc artifact có được test khác dùng chung không.
8. Chạy candidate replacement và xác minh oracle.
9. Cập nhật traceability và ghi lý do.
10. Retire theo quy trình có thể khôi phục nếu xuất hiện khoảng trống.

Không xóa test trước rồi mới tìm cách chứng minh coverage còn nguyên. Hãy xác nhận test thay thế trước khi loại test cũ.

### 14.1. Ghi nhận quyết định

Một quyết định tối giản nên có:
- Test ID được xem xét.
- Requirement/risk và coverage obligation liên quan.
- Test thay thế hoặc lý do không cần thay thế.
- Khác biệt về tầng, oracle và boundary.
- Kết quả chạy xác minh.
- Owner và thời điểm quyết định.
- Rủi ro còn lại hoặc phần coverage chưa được chứng minh.

## 15. Đo hiệu quả sau tối giản

Sau khi thay đổi suite, so sánh trước và sau trên cùng điều kiện.

Các metric hữu ích:
- Tổng execution time.
- Thời gian feedback của CI.
- Tỷ lệ flaky.
- Tỷ lệ test fail có thể chẩn đoán.
- Số coverage obligation được bảo vệ.
- Số requirement/risk chưa có evidence.
- Số defect được phát hiện theo tầng.
- Chi phí setup và bảo trì.
- Tỷ lệ test phải retry hoặc quarantine.

Ví dụ:

| Chỉ số | Trước | Sau | Diễn giải |
|---|---:|---:|---|
| Số test | 420 | 350 | Giảm 70 test sau review |
| Thời gian suite | 48 phút | 34 phút | Giảm thời gian chạy |
| Flaky rate | 3,2% | 1,1% | Có cải thiện nếu đo cùng định nghĩa |
| Coverage obligation bắt buộc | 100% | 100% | Phải giữ nguyên |
| High-risk obligation có evidence | 100% | 100% | Không được suy giảm |
| Requirement chưa có test | 4 | 4 | Không thay đổi; vẫn cần quyết định |
| Test có oracle yếu | 18 | 9 | Đã cải thiện hoặc thay thế |

Các số liệu là minh họa. Không dùng số lượng test giảm hoặc thời gian CI ngắn hơn làm bằng chứng duy nhất cho thành công.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Xóa test có tên giống nhau | Có thể mất coverage khác nhau | So sánh objective, data, oracle và risk |
| Chỉ tối ưu line coverage | Bỏ sót business rule và failure mode | Dùng requirement/risk coverage |
| Giữ test chạy nhanh nhất | Mất bằng chứng integration hoặc recovery | Cân bằng cost và unique protection |
| Gộp tất cả vào E2E | Suite chậm và khó chẩn đoán | Chọn đúng tầng cho từng oracle |
| Gộp test thành một kịch bản quá lớn | Một lỗi che lấp nhiều nguyên nhân | Tách theo mục tiêu độc lập |
| Xóa flaky test ngay | Có thể bỏ qua race hoặc lỗi thật | Điều tra, sửa, quarantine có thời hạn |
| Coi test integration bao hàm unit | Mất kiểm tra boundary và logic chi tiết | Đánh giá chất lượng evidence theo tầng |
| Dùng set cover máy móc | Bỏ sót yêu cầu cần nhiều bằng chứng | Thêm constraint và review thủ công |
| Chỉ chọn test theo lịch sử fail | Bỏ test bảo vệ risk hiếm nhưng nghiêm trọng | Dùng risk và policy làm điều kiện bắt buộc |
| Xóa trước rồi kiểm tra sau | Tạo khoảng trống khó truy vết | Xác minh replacement trước khi retire |
| Chỉ đo thời gian CI | Không biết giá trị bảo vệ có giảm không | So sánh coverage và evidence cùng chi phí |

## 17. Quy trình tối giản bộ test

1. **Chốt phạm vi:** xác định module, suite, release hoặc pipeline cần tối giản.
2. **Lập baseline:** lưu danh sách test, coverage, execution time, flaky rate và lịch sử defect.
3. **Lập coverage obligations:** requirement, rule, boundary, state, risk, contract và NFR.
4. **Xây dựng ma trận:** xác định test nào thực sự bảo vệ từng mục tiêu.
5. **Phát hiện ứng viên dư thừa:** duplicate, subsumed, stale, weak oracle hoặc implementation-only.
6. **Đánh giá đóng góp duy nhất:** tìm mục tiêu chỉ có một test bảo vệ và mục tiêu cần nhiều tầng bằng chứng.
7. **Đánh giá chi phí và độ tin cậy:** thời gian, setup, maintenance, flakiness và khả năng chẩn đoán.
8. **Chọn phương án:** giữ, sửa, parameterize, split, merge, move, thay thế hoặc retire.
9. **Xác minh test thay thế:** chạy và kiểm tra oracle trước khi loại test cũ.
10. **Cập nhật traceability:** ghi requirement/risk mapping và quyết định.
11. **So sánh sau thay đổi:** coverage bắt buộc, high-risk evidence, thời gian và độ ổn định.
12. **Theo dõi:** review lại khi requirement, architecture hoặc risk thay đổi.

### 17.1. Checklist review một test trước khi loại

- Test bảo vệ requirement, risk, contract hoặc invariant nào?
- Mục tiêu đó còn hiệu lực không?
- Test có đóng góp unique coverage không?
- Test khác có bao hàm cùng input class, boundary và oracle không?
- Test thay thế có cùng mức bằng chứng ở boundary cần thiết không?
- Test có lịch sử bắt defect quan trọng không?
- Test có dependency hoặc artifact mà test khác đang dùng không?
- Nếu bỏ test, có risk nào không còn được kiểm tra?
- Test có thể được sửa hoặc chuyển tầng thay vì xóa không?
- Quyết định có owner, lý do và evidence không?

### 17.2. Checklist xác minh sau tối giản

- Mọi coverage obligation bắt buộc còn được bảo vệ không?
- Các risk cao còn đủ bằng chứng không?
- Boundary và state transition quan trọng có bị mất không?
- Các test replacement đã pass trên môi trường phù hợp chưa?
- Test ở các tầng khác nhau còn bổ sung giá trị không?
- Full regression trước release có còn bao gồm các test bắt buộc không?
- Flaky rate và diagnostic value có được cải thiện không?
- Traceability hai chiều đã được cập nhật chưa?
- Các gap còn lại có owner và quyết định chấp nhận rủi ro không?

## 18. Kết luận

Tối giản bộ test cần bắt đầu từ mục tiêu bao phủ và risk, không bắt đầu từ số lượng test. Hãy xác định mỗi test bảo vệ requirement, boundary, state transition hoặc failure mode nào; tìm các test thực sự trùng hoặc bị bao hàm; đánh giá đóng góp duy nhất, chất lượng oracle, tầng bằng chứng và chi phí.

Chỉ loại test sau khi đã xác minh mục tiêu của nó được bảo vệ ở nơi khác hoặc không còn áp dụng. Giữ các test cần thiết cho risk cao, regression quan trọng và boundary mà test khác không thể chứng minh. Sau khi rút gọn, đo lại cả coverage, chất lượng bằng chứng, độ ổn định và chi phí chạy. Một bộ test tốt hơn là bộ test dễ duy trì và chẩn đoán hơn trong khi vẫn phát hiện được những lỗi mà hệ thống cần tránh.
