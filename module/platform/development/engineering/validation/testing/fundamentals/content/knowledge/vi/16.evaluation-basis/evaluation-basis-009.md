# Tín hiệu báo lỗi sai và lỗi thật bị bộ kiểm thử bỏ sót

> **Chương: Căn cứ đánh giá** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một bộ kiểm thử có thể tạo ra hai kiểu kết luận sai. **False positive** xảy ra khi test báo lỗi dù hành vi thực tế vẫn đáp ứng yêu cầu; **false negative** xảy ra khi test báo pass dù sản phẩm có defect hoặc vi phạm yêu cầu. False positive khiến nhóm tốn thời gian điều tra và có thể trì hoãn bản build tốt. False negative tạo cảm giác an toàn giả và để lỗi lọt tới người dùng. Bài học này giúp nhận diện tín hiệu, phân tích nguyên nhân, triage kết quả và cải thiện oracle, dữ liệu, assertion, môi trường cùng chiến lược bao phủ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt false positive, false negative, true positive và true negative trong đánh giá kiểm thử.
2. Giải thích vì sao một test fail không tự động chứng minh sản phẩm có defect, và một test pass không chứng minh sản phẩm không có defect.
3. Nhận diện nguyên nhân từ oracle sai, assertion yếu, test data, môi trường, phụ thuộc, timing và phạm vi kiểm thử.
4. Phân loại một lần chạy fail thành lỗi sản phẩm, lỗi test, lỗi môi trường hoặc vấn đề chưa đủ căn cứ.
5. Điều tra test pass nhưng vẫn có thể bỏ sót defect bằng cách review assertion, coverage, rủi ro và hậu điều kiện.
6. Sử dụng test độc lập, boundary analysis, negative testing, mutation testing và exploratory testing để tìm lỗ hổng.
7. Đánh giá precision, recall và false positive rate đúng ngữ cảnh, không dùng chỉ số như bằng chứng tuyệt đối về chất lượng.
8. Ghi nhận kết quả, nguyên nhân và hành động khắc phục để tăng độ tin cậy của bộ kiểm thử.

## 2. Hai kiểu kết luận sai

Một test run tạo ra kết quả như pass hoặc fail. Để biết kết quả đó có phản ánh đúng tình trạng sản phẩm hay không, cần so sánh với **sự thật tham chiếu**: yêu cầu có hiệu lực, hành vi được phê duyệt hoặc defect đã được xác minh.

- **False positive (dương tính giả):** test hoặc công cụ báo có lỗi/vi phạm, nhưng sản phẩm thực tế đáp ứng yêu cầu trong điều kiện kiểm tra.
- **False negative (âm tính giả):** test hoặc công cụ báo không có lỗi/pass, nhưng sản phẩm thực tế có defect hoặc vi phạm yêu cầu.

Hai khái niệm mô tả chất lượng của kết luận so với sự thật tham chiếu. Chúng không đồng nghĩa với “test fail” và “test pass” trong mọi trường hợp:

- Một test fail do môi trường không sẵn sàng có thể là **blocked**, chưa đủ cơ sở gọi là false positive.
- Một test pass có thể chỉ chứng minh một phần nhỏ của yêu cầu; phần chưa kiểm tra là **thiếu bằng chứng**, chưa nhất thiết đã xác nhận false negative.
- Chỉ khi có bằng chứng độc lập cho thấy kết luận của test sai, ta mới phân loại chắc chắn false positive hoặc false negative.

### 2.1. Ma trận kết quả

Giả sử ta đánh giá một test hoặc một công cụ phát hiện defect trên một tập trường hợp đã biết tình trạng thật:

| Tình trạng thực tế | Test báo có defect / fail | Test báo không có defect / pass |
| --- | --- | --- |
| Có defect | **True positive (TP):** phát hiện đúng | **False negative (FN):** bỏ sót defect |
| Không có defect | **False positive (FP):** báo lỗi sai | **True negative (TN):** kết luận đúng không có lỗi trong phạm vi |

Ví dụ:

- Có defect về quyền truy cập, test bảo mật phát hiện được: TP.
- Có defect nhưng test chỉ kiểm tra HTTP 200 và không kiểm tra dữ liệu rò rỉ: FN.
- Sản phẩm trả đúng kết quả nhưng test dùng expected result sai nên báo fail: FP.
- Sản phẩm đáp ứng yêu cầu và test xác minh đúng các điều kiện trong phạm vi: TN.

Trong kiểm thử phần mềm thực tế, “sự thật” không phải lúc nào cũng biết trước. Một test pass chỉ có thể được xem là TN đối với các tình huống đã được xác minh độc lập; không thể suy ra TN cho toàn bộ sản phẩm.

### 2.2. Ví dụ đơn giản

Yêu cầu đã phê duyệt: đơn nội địa có tổng tiền hàng sau giảm giá từ 500.000 VND trở lên được miễn phí giao tiêu chuẩn.

| Tình huống | Hành vi sản phẩm | Kết luận của test | Phân loại |
| --- | --- | --- | --- |
| Tổng sau giảm giá 500.000 VND, phí thực tế 0 VND | Đúng yêu cầu | Test báo fail vì expected dùng ngưỡng 600.000 VND | FP |
| Tổng sau giảm giá 500.000 VND, phí thực tế 30.000 VND | Vi phạm yêu cầu | Test chỉ kiểm tra API trả 200 nên báo pass | FN |
| Tổng sau giảm giá 500.000 VND, phí thực tế 30.000 VND | Vi phạm yêu cầu | Test xác minh phí và báo fail | TP |
| Tổng sau giảm giá 450.000 VND, phí thực tế 30.000 VND | Đúng yêu cầu | Test xác minh đúng phí và báo pass | TN |

Các kết luận này chỉ đúng khi khu vực giao hàng, phương thức giao, loại đơn và mọi ngoại lệ đã được xác định. Nếu những điều kiện đó chưa rõ, cần làm rõ oracle trước khi gắn nhãn FP/FN.

## 3. Vì sao false positive nguy hiểm?

False positive thường được xem là “chỉ báo động nhầm”, nhưng nếu lặp lại nhiều lần, nó gây tác động đáng kể:

- Developer và tester mất thời gian điều tra lỗi không tồn tại.
- Pipeline thường xuyên đỏ khiến nhóm bỏ qua cảnh báo hoặc tắt test.
- Bản build đúng bị trì hoãn vì một oracle hoặc test script sai.
- Người sở hữu tính năng mất niềm tin vào báo cáo tự động.
- Khi có lỗi thật, nhóm khó phân biệt tín hiệu quan trọng giữa nhiều cảnh báo nhiễu.
- Test flaky bị retry nhiều lần có thể che mất vấn đề độ ổn định.

Ví dụ, test so sánh toàn bộ JSON response theo đúng thứ tự key trong khi contract không quy định thứ tự. Một response hợp lệ có key được sắp xếp khác sẽ làm test fail. Nếu nhóm liên tục sửa code để “làm test xanh”, họ có thể thêm logic không cần thiết và làm implementation phụ thuộc vào một chi tiết không thuộc hợp đồng.

## 4. Vì sao false negative nguy hiểm?

False negative thường khó nhận biết hơn vì bộ kiểm thử vẫn xanh:

- Defect lọt tới môi trường staging hoặc production.
- Nhóm phát hành dựa trên báo cáo pass nhưng chưa có bằng chứng cho rủi ro quan trọng.
- Assertion kiểm tra quá ít, chỉ nhìn status code hoặc thông báo bề mặt.
- Test data không kích hoạt nhánh lỗi.
- Test double che giấu hành vi thật của dependency.
- Coverage đo được cao nhưng không phản ánh chất lượng oracle hoặc assertion.
- Một test không độc lập với implementation có thể lặp lại cùng giả định sai.

Ví dụ, test tạo đơn chỉ kiểm tra response có HTTP 201. API có thể trả 201 nhưng lưu sai tổng tiền, không giữ hàng hoặc tạo bản ghi thanh toán trùng. Nếu test không kiểm tra các hậu điều kiện thuộc yêu cầu, nó có thể pass trong khi defect vẫn tồn tại.

False negative đặc biệt đáng lo khi hậu quả liên quan đến tiền, quyền truy cập, dữ liệu cá nhân, an toàn, tính toàn vẹn hoặc hoạt động cốt lõi. Mức độ nghiêm trọng phụ thuộc rủi ro, không phụ thuộc việc test suite có màu xanh hay không.

## 5. Nguyên nhân thường gặp của false positive

### 5.1. Oracle hoặc expected result sai

Đây là nguyên nhân phổ biến:

- Test dùng yêu cầu cũ trong khi chính sách đã thay đổi.
- Người viết test tự suy diễn một quy tắc chưa được nghiệp vụ phê duyệt.
- Expected result dùng sai đơn vị, múi giờ, ngưỡng hoặc quy tắc làm tròn.
- Dữ liệu tham chiếu (golden data) đã lỗi thời.
- Test so sánh với implementation tham chiếu vốn có cùng defect.

**Ví dụ:** chính sách quy định ngưỡng miễn phí giao hàng là 500.000 VND sau giảm giá, nhưng test vẫn dùng ngưỡng 600.000 VND từ phiên bản trước. Sản phẩm đúng ở mức 500.000 VND nhưng test báo fail.

### 5.2. Assertion quá chặt hoặc không theo contract

- Kiểm tra thứ tự thuộc tính JSON không được cam kết.
- So sánh timestamp tới mili giây trong khi hệ thống chỉ cam kết độ chính xác tới giây.
- So sánh toàn bộ thông báo, dấu câu hoặc khoảng trắng dù yêu cầu chỉ quy định nội dung.
- Assert thứ tự event nội bộ không được đặc tả.
- Kiểm tra chi tiết implementation private thay vì hành vi quan sát được.

Khi contract không yêu cầu một chi tiết, test không nên biến chi tiết đó thành điều kiện pass/fail.

### 5.3. Dữ liệu test hoặc tiền điều kiện không đúng

- Fixture không được reset, khiến test nhận dữ liệu cũ.
- Tài khoản test hết hạn hoặc thiếu quyền.
- Múi giờ của test runner khác với môi trường ứng dụng.
- Dữ liệu bị một test khác thay đổi trong lúc chạy song song.
- Seed data không còn tương thích với schema mới.

Trong các trường hợp này, test có thể fail vì điều kiện chạy không đúng. Cần kiểm tra tiền điều kiện trước khi kết luận defect sản phẩm.

### 5.4. Timing, đồng bộ và phụ thuộc môi trường

- Test đợi một khoảng thời gian cố định quá ngắn cho xử lý bất đồng bộ.
- Mạng hoặc sandbox tạm thời không sẵn sàng.
- Test phụ thuộc vào đồng hồ thật, scheduler hoặc dịch vụ ngoài.
- Dữ liệu chỉ nhất quán sau một khoảng thời gian hợp lệ nhưng test assert ngay lập tức.
- Tải của runner làm thao tác chậm hơn ngưỡng giả định của test.

Một lần fail do dependency không sẵn sàng không nên tự động gắn nhãn FP. Trước hết phải xác định trạng thái thực tế của dependency và điều kiện đã cam kết.

### 5.5. Test script hoặc framework có defect

- Locator UI chọn nhầm phần tử.
- Helper chuyển đổi đơn vị sai.
- Mock trả response không phù hợp contract.
- Cleanup xóa dữ liệu mà test sau cần.
- Assertion đọc nhầm trường hoặc so sánh sai kiểu dữ liệu.

Test code cũng là phần mềm và cần được review, kiểm thử, duy trì.

## 6. Nguyên nhân thường gặp của false negative

### 6.1. Assertion yếu hoặc kiểm tra sai điểm

Ví dụ:

```python
# Assertion yếu: chỉ kiểm tra request được tiếp nhận
assert response.status_code == 201
```

Nếu yêu cầu còn quy định đơn phải được lưu, giữ hàng thành công và tổng tiền chính xác, assertion trên không đủ. Test có thể pass dù hậu điều kiện nghiệp vụ sai.

### 6.2. Thiếu dữ liệu biên và trường hợp âm

Một test chỉ dùng dữ liệu “đẹp” thường bỏ sót:

- Giá trị đúng bằng ngưỡng.
- Giá trị ngay dưới và ngay trên ngưỡng.
- Dữ liệu rỗng, null, sai kiểu hoặc ngoài phạm vi.
- Tài khoản thiếu quyền, bị khóa hoặc hết hạn.
- Trạng thái trung gian, retry và thao tác lặp.
- Dữ liệu lớn, trùng, thiếu hoặc có thứ tự bất thường.

Nếu nhánh lỗi chỉ xuất hiện ở giá trị biên mà test không đưa dữ liệu đó vào, test pass không có nhiều giá trị chứng minh cho nhánh này.

### 6.3. Test double che giấu lỗi tích hợp

Mock có thể trả về đúng response mà hệ thống ngoài thực tế không bao giờ trả hoặc có schema khác. Unit/component test pass nhưng integration test với dependency thật thất bại.

Ví dụ, mock Payment Gateway luôn trả SUCCESS, trong khi gateway thật có thể trả PENDING, callback lặp hoặc timeout. Nếu test không kiểm tra các trạng thái đó, defect xử lý thanh toán có thể bị bỏ sót.

### 6.4. Thiếu hậu điều kiện và tác động phụ

Test chỉ kiểm tra response nhưng không xác minh:

- Bản ghi đã được lưu đúng chưa.
- Có giao dịch trùng không.
- Số dư/tồn kho có giữ bất biến không.
- Event hoặc notification có được phát đúng không.
- Quyền và audit log có đúng không.
- Trạng thái cuối có nhất quán giữa các thành phần không.

Đây là nguồn false negative thường gặp trong API và hệ thống phân tán.

### 6.5. Coverage không đồng nghĩa với chất lượng

Một bộ test có line coverage cao vẫn có thể không phát hiện defect nếu:

- Assertion không kiểm tra giá trị có ý nghĩa.
- Expected result được tạo bằng cùng logic sai với production.
- Chỉ chạy đường đi thành công.
- Không kiểm tra lỗi, quyền, trạng thái và dữ liệu biên.
- Test không bao phủ tương tác giữa component hoặc cấu hình thực tế.

Coverage chỉ đo những phần tử mà công cụ định nghĩa. Nó không tự cho biết oracle đúng hay test có đủ nhạy với defect.

### 6.6. Test bị vô hiệu hóa hoặc không chạy

Một test bị skip, quarantine, exclude khỏi pipeline hoặc không được kích hoạt do điều kiện sai không tạo bằng chứng pass. Nếu báo cáo chỉ tổng hợp các test đã chạy mà bỏ qua số test không chạy, người đọc có thể hiểu nhầm phạm vi đã được kiểm tra.

## 7. Phân biệt false positive với lỗi test, lỗi môi trường và defect sản phẩm

Không phải mọi test fail đều là false positive. Hãy phân loại theo bằng chứng:

| Quan sát | Khả năng cần điều tra | Cách xác minh |
| --- | --- | --- |
| Actual vi phạm yêu cầu rõ ràng và tái hiện ổn định | Defect sản phẩm (true positive) | Lặp lại với dữ liệu/môi trường xác định, kiểm tra log và hậu điều kiện |
| Actual đáp ứng yêu cầu nhưng test báo fail | False positive | Đối chiếu oracle, expected result, assertion và contract |
| Test fail vì runner không truy cập được DB hoặc sandbox | Blocked/lỗi môi trường | Kiểm tra health, kết nối, quyền và dependency |
| Test script crash trước khi gửi request | Lỗi test automation | Kiểm tra stack trace, helper, dependency và phiên bản framework |
| Kết quả lúc pass lúc fail với cùng build/điều kiện | Flaky test hoặc race condition | Lưu từng lần chạy, kiểm tra timing, dữ liệu chia sẻ và concurrency |
| Test pass nhưng có defect được tái hiện độc lập | False negative | Xác định assertion/coverage/fixture nào không phát hiện defect |

### 7.1. Quy trình triage một test fail

1. **Xác minh danh tính run:** build, commit, môi trường, test suite và thời điểm.
2. **Đọc expected và oracle:** nguồn yêu cầu nào, phiên bản nào, điều kiện nào?
3. **Kiểm tra tiền điều kiện:** dữ liệu, quyền, feature flag, cấu hình và dependency có đúng không?
4. **Xem actual và evidence:** request/response, log, trace, DB state, ảnh hoặc video.
5. **Tái hiện có kiểm soát:** dùng dữ liệu riêng, cùng build và cùng điều kiện.
6. **Kiểm tra test code:** locator, fixture, mock, timeout, cleanup và assertion.
7. **Phân loại:** defect sản phẩm, false positive, lỗi test, lỗi môi trường, flaky hoặc chưa đủ căn cứ.
8. **Ghi quyết định:** owner, mức độ ảnh hưởng, bước tiếp theo và điều kiện xác minh lại.

Không nên sửa code sản phẩm chỉ để làm test xanh trước khi biết test đang kiểm tra một quy tắc đúng. Cũng không nên sửa expected result chỉ để phù hợp actual nếu chưa có quyết định cập nhật yêu cầu.

### 7.2. Khi chưa thể phân loại

Nếu chưa xác định được nguyên nhân:

- Giữ trạng thái **investigating/blocked** theo quy ước.
- Lưu evidence và điều kiện đã thử.
- Không gắn nhãn FP chỉ vì chưa tái hiện được.
- Không đóng defect chỉ vì một lần chạy lại pass.
- Chỉ tiếp tục các test độc lập không bị ảnh hưởng nếu điều kiện môi trường cho phép.

## 8. Ví dụ false positive: oracle làm test báo sai

Yêu cầu đã được phê duyệt: đơn đủ điều kiện được miễn phí giao tiêu chuẩn khi tổng tiền sau giảm giá từ 500.000 VND trở lên.

Implementation:

```python
def shipping_fee(total_after_discount: int) -> int:
    if total_after_discount >= 500_000:
        return 0
    return 30_000
```

Test cũ:

```python
def test_free_shipping_threshold():
    # Sai: test dùng ngưỡng cũ 600.000 VND
    assert shipping_fee(500_000) == 30_000
```

Test fail vì expected result không còn đúng. Đây là false positive nếu các điều kiện khác của yêu cầu đều được thỏa mãn.

**Cách xử lý:**

1. Tìm nguồn và phiên bản chính sách hiện hành.
2. Xác nhận ngưỡng 500.000 VND, cơ sở tính sau giảm giá và phạm vi giao hàng.
3. Sửa test basis/expected result theo quyết định có thẩm quyền.
4. Thêm kiểm tra biên 499.999, 500.000 và 500.001 VND.
5. Review các test khác còn dùng ngưỡng cũ.

Test đã được sửa nên phản ánh chính sách, không phải chỉ làm cho kết quả xanh.

## 9. Ví dụ false negative: assertion không kiểm tra hậu điều kiện

Yêu cầu: khi tạo đơn thành công, hệ thống phải lưu đơn với tổng tiền đúng và giữ đủ hàng trước khi chuyển trạng thái CONFIRMED.

Test yếu:

```python
def test_create_order(client):
    response = client.post(
        "/orders",
        json={"product_id": "P-100", "quantity": 2},
    )
    assert response.status_code == 201
```

Test có thể pass dù:

- Tổng tiền bị tính sai.
- Đơn chưa được lưu.
- Không có reservation.
- Trạng thái chuyển sang CONFIRMED trước khi giữ hàng.
- Một request retry tạo thêm đơn trùng.

Test mạnh hơn (minh họa, các repository và fixture là giả định):

```python
def test_create_order_persists_consistent_order(
    client, order_repository, inventory_repository
):
    response = client.post(
        "/orders",
        json={"product_id": "P-100", "quantity": 2},
        headers={"Idempotency-Key": "smoke-order-001"},
    )

    assert response.status_code == 201
    payload = response.json()
    order_id = payload["order_id"]

    saved_order = order_repository.get(order_id)
    assert saved_order is not None
    assert saved_order.total_amount == 200_000
    assert saved_order.status == "CONFIRMED"
    assert inventory_repository.reserved_quantity("P-100") == 2
```

Assertion này cung cấp bằng chứng sâu hơn cho một số hậu điều kiện. Tuy nhiên, test vẫn cần:

- Oracle độc lập cho giá 100.000 VND mỗi sản phẩm và tổng 200.000 VND.
- Dữ liệu tồn kho ban đầu, trạng thái và chính sách reservation rõ.
- Xác minh không tạo đơn trùng khi retry nếu đó là yêu cầu.
- Test tích hợp hoặc system test phù hợp để kiểm tra transaction và tương tác thật.

Không nên coi một test mạnh hơn là test toàn diện. Mỗi assertion cần gắn với claim cụ thể.

## 10. Flaky test: tín hiệu không ổn định cần phân tích riêng

**Flaky test** là test có thể cho kết quả khác nhau giữa các lần chạy dù mã sản phẩm và điều kiện được cho là giống nhau. Flakiness có thể tạo false positive (báo fail sai) hoặc che giấu defect thật, tùy nguyên nhân và cách nhóm xử lý.

Nguyên nhân thường gặp:

- Phụ thuộc thời gian hoặc sleep cố định.
- Test chạy song song nhưng dùng chung dữ liệu.
- Race condition trong test runner hoặc sản phẩm.
- Thứ tự thực thi không được kiểm soát.
- Mạng, sandbox hoặc dịch vụ ngoài không ổn định.
- Dữ liệu ngẫu nhiên không được seed hoặc lưu lại.
- Cleanup không hoàn tất.

### 10.1. Phân biệt flaky test với defect tái hiện không ổn định

Một lỗi sản phẩm có thể chỉ xuất hiện dưới tải, cạnh tranh hoặc một chuỗi sự kiện hiếm. Việc test không tái hiện mỗi lần không tự chứng minh test flaky.

Để phân biệt:

1. Lưu seed, thời điểm, request ID, trace và dữ liệu.
2. Chạy lại với cùng build và điều kiện, không thay đổi nhiều yếu tố cùng lúc.
3. Kiểm tra test runner, dữ liệu chia sẻ và dependency.
4. Thử thay đổi mức song song hoặc cố định clock nếu phù hợp.
5. Xác định failure có phản ánh vi phạm yêu cầu trong một điều kiện hợp lệ không.

Nếu race condition trong sản phẩm là rủi ro thật, không nên “sửa” bằng cách chỉ tuần tự hóa test. Cần xác minh sản phẩm có bảo đảm bất biến khi nhiều request đồng thời như yêu cầu hay không.

### 10.2. Quản lý retry

Retry có thể giúp phân biệt lỗi nhất thời, nhưng:

- Không retry vô hạn.
- Không ghi lần pass cuối rồi xóa dấu vết fail đầu.
- Ghi số lần, thời điểm và nguyên nhân.
- Theo dõi tỷ lệ flaky theo suite/test.
- Điều tra và sửa nguồn không ổn định.

Một test pass sau retry vẫn cần báo cáo nếu lần fail đầu có ý nghĩa. Nếu failure do dependency nằm ngoài scope, ghi blocked/environment issue theo quy ước thay vì gọi sản phẩm pass toàn diện.

## 11. Cách giảm false positive

### 11.1. Củng cố oracle

- Dùng nguồn yêu cầu có hiệu lực, ID và phiên bản rõ.
- Xác nhận quy tắc với người có thẩm quyền.
- Làm rõ đơn vị, biên, thời gian, làm tròn và ngoại lệ.
- Không dùng actual behavior hoặc code production làm oracle duy nhất.
- Review dữ liệu tham chiếu độc lập.

### 11.2. Làm assertion vừa đủ

- Kiểm tra contract và hành vi được cam kết.
- Tránh assert chi tiết nội bộ không thuộc yêu cầu.
- Dùng tolerance cho số liệu biến thiên khi tiêu chí cho phép.
- Xử lý bất đồng bộ bằng polling/timeout theo SLA, không sleep tùy tiện.
- Xác minh tiền điều kiện trước khi đánh giá actual.

### 11.3. Cải thiện độ ổn định của test

- Tạo dữ liệu riêng cho mỗi test hoặc test run.
- Làm cleanup an toàn kể cả khi test fail.
- Cô lập dependency không liên quan đến mục tiêu test.
- Dùng clock, random seed và fixture có thể kiểm soát khi phù hợp.
- Giữ log và trace để điều tra.
- Review helper, mock và test framework như code sản phẩm.

## 12. Cách giảm false negative

### 12.1. Tăng chất lượng assertion

Thay vì chỉ kiểm tra “request thành công”, xác minh các hậu điều kiện quan trọng:

- Dữ liệu được lưu đúng.
- Trạng thái cuối đúng.
- Tác động phụ không xảy ra ngoài chính sách.
- Quyền truy cập được áp dụng.
- Không có bản ghi hoặc giao dịch trùng.
- Event/notification được phát đúng khi yêu cầu có quy định.

Không cần assert mọi chi tiết DB trong mọi test. Hãy chọn điểm quan sát đáng tin cậy cho từng rủi ro.

### 12.2. Bổ sung dữ liệu và đường đi có rủi ro

- Boundary value analysis: dưới, bằng và trên ngưỡng.
- Equivalence partitioning: đại diện cho các lớp dữ liệu hợp lệ/không hợp lệ.
- Negative testing: thiếu quyền, dữ liệu sai, trạng thái không cho phép.
- State transition testing: trạng thái hợp lệ và chuyển trạng thái bị cấm.
- Concurrency testing: nhiều request cùng tác động tài nguyên.
- Retry/idempotency testing: request hoặc callback lặp.
- Exploratory testing: tìm giả định và luồng chưa được mô hình hóa.

### 12.3. Dùng nhiều nguồn bằng chứng độc lập

- Unit test cho logic.
- Integration/contract test cho ranh giới.
- System test cho luồng xuyên ứng dụng.
- Acceptance test cho mục tiêu sử dụng.
- Static analysis, security scan và review khi phù hợp.
- Monitoring/telemetry sau phát hành để phát hiện hành vi ngoài môi trường test.

Các nguồn độc lập giúp giảm nguy cơ mọi test cùng lặp lại một giả định sai. Tuy nhiên, nhiều test dùng chung cùng fixture, oracle hoặc implementation tham chiếu không thực sự độc lập.

## 13. Mutation testing và kiểm tra độ nhạy của bộ test

**Mutation testing** tạo các biến thể nhỏ có chủ đích trong mã (mutants), chẳng hạn đổi toán tử, bỏ điều kiện hoặc thay giá trị trả về, rồi kiểm tra suite có phát hiện thay đổi đó không.

Ví dụ, implementation:

```python
def is_free_shipping(total: int) -> bool:
    return total >= 500_000
```

Một mutant có thể đổi phép so sánh lớn hơn hoặc bằng thành chỉ lớn hơn:

```python
def is_free_shipping_mutant(total: int) -> bool:
    return total > 500_000
```

Nếu test có trường hợp đúng bằng 500.000 VND và expected result được xác định đúng, mutant cần bị phát hiện. Nếu tất cả test vẫn pass, có thể suite chưa kiểm tra biên quan trọng.

### 13.1. Mutation score

Một chỉ số thường dùng:

\[
\text{Mutation Score} =
\frac{\text{Mutants bị kill}}{\text{Mutants có thể đánh giá}}
\times 100\%
\]

Mutant bị **kill** khi test phát hiện hành vi khác biệt; mutant **survived** khi suite không phát hiện. Có thể có **equivalent mutant** (thay đổi không làm thay đổi hành vi quan sát được) hoặc mutant không thể chạy; cần phân loại và không tính chúng như một defect bị bỏ sót đơn giản.

Mutation testing giúp đánh giá độ nhạy của test với một số lỗi mô phỏng. Nó không chứng minh đã phát hiện mọi defect và không thay thế review yêu cầu, kiểm thử tích hợp hay phân tích rủi ro.

## 14. Đo lường false positive và false negative

Khi có một tập trường hợp đã được gán nhãn tình trạng thật độc lập, có thể tính một số chỉ số:

| Chỉ số | Công thức | Ý nghĩa |
| --- | --- | --- |
| **Precision** | TP / (TP + FP) | Trong các cảnh báo, tỷ lệ cảnh báo đúng |
| **Recall / Sensitivity** | TP / (TP + FN) | Trong các defect đã biết, tỷ lệ được phát hiện |
| **False positive rate (FPR)** | FP / (FP + TN) | Trong các trường hợp không có defect, tỷ lệ bị báo nhầm |
| **False negative rate (FNR)** | FN / (TP + FN) | Trong các defect đã biết, tỷ lệ bị bỏ sót |

Ví dụ, một công cụ quét có TP=72, FP=18, FN=8 và TN=102:

- Precision = 72 / (72 + 18) = 80%.
- Recall = 72 / (72 + 8) = 90%.
- FPR = 18 / (18 + 102) = 15%.
- FNR = 8 / (72 + 8) = 10%.

Các con số chỉ có ý nghĩa khi tập dữ liệu và nhãn tham chiếu đủ tin cậy. Trong dự án thật, ta thường không biết toàn bộ defect chưa phát hiện, nên recall tuyệt đối khó tính. Có thể dùng defect đã xác nhận, bộ benchmark hoặc mutation testing như một phần đánh giá, nhưng phải nêu giới hạn.

### 14.1. Vì sao accuracy có thể gây hiểu nhầm?

Nếu phần lớn trường hợp không có defect, một công cụ luôn báo “không có lỗi” có thể có accuracy cao nhưng recall bằng 0. Ví dụ trong 1.000 trường hợp chỉ có 10 defect, công cụ bỏ sót cả 10 vẫn đúng với 990 trường hợp còn lại.

Vì vậy:

- Dùng precision để hiểu chất lượng cảnh báo.
- Dùng recall để hiểu khả năng phát hiện trong tập defect đã biết.
- Xem FPR/FNR cùng mức độ nghiêm trọng và chi phí điều tra.
- Không tối ưu một chỉ số đơn lẻ nếu điều đó làm tăng rủi ro quan trọng khác.

### 14.2. Không áp dụng máy móc chỉ số phân loại cho mọi test

Một test case thông thường không luôn có một tập nhãn TP/FP/TN/FN rõ ràng. Các chỉ số phù hợp hơn khi đánh giá scanner, classifier, bộ test trên benchmark hoặc một tập tình huống đã xác minh độc lập. Với test suite của sản phẩm, cần kết hợp:

- Coverage theo requirement/risk/branch.
- Defect escape và defect được phát hiện theo giai đoạn.
- Tỷ lệ flaky và false alarm.
- Mutation score khi phù hợp.
- Chất lượng assertion và oracle qua review.
- Những rủi ro chưa có bằng chứng.

## 15. Quy trình cải thiện một test suite có nhiều cảnh báo sai hoặc bỏ sót lỗi

### Bước 1 — Thu thập tín hiệu

Tổng hợp test fail, test flaky, defect production, lỗi bị người dùng báo, test bị skip và các vùng chưa có coverage. Gắn từng tín hiệu với build, môi trường, yêu cầu và mức độ ảnh hưởng.

### Bước 2 — Phân loại theo nguyên nhân

Nhóm các trường hợp thành:

- Oracle/requirement không rõ hoặc sai phiên bản.
- Assertion/test design yếu.
- Test code/framework có lỗi.
- Dữ liệu/môi trường/dependency.
- Timing/concurrency/flakiness.
- Thiếu test ở cấp độ hoặc loại phù hợp.
- Defect sản phẩm đã xác nhận.

### Bước 3 — Ưu tiên theo rủi ro

Ưu tiên xử lý:

- False negative có hậu quả cao: bảo mật, tiền, dữ liệu, quyền và trạng thái cốt lõi.
- False positive làm chặn pipeline hoặc khiến cảnh báo quan trọng bị bỏ qua.
- Test flaky trên đường phát hành.
- Khoảng trống ở luồng có tần suất sử dụng hoặc tác động lớn.

### Bước 4 — Sửa nguyên nhân gốc

Không chỉ thêm retry hoặc sửa expected để xanh. Hãy sửa oracle, test data, assertion, fixture, dependency hoặc sản phẩm đúng với nguyên nhân đã xác định.

### Bước 5 — Bổ sung test hồi quy có mục đích

Khi defect thật được xác nhận, thêm test tái hiện defect ở cấp thấp nhất có thể phát hiện ổn định, rồi bổ sung cấp cao nếu lỗi liên quan ranh giới/tích hợp/người dùng.

### Bước 6 — Đánh giá lại

Chạy suite trên build và môi trường xác định; xem false alarm, defect bị bỏ sót trong benchmark, mutation survivors, flaky rate và coverage theo rủi ro. Ghi lại giới hạn còn lại.

## 16. Ví dụ triage tổng hợp

Một pipeline có ba test:

| Test | Kết quả | Tình trạng sau điều tra |
| --- | --- | --- |
| T-01: tính phí giao tại ngưỡng | Fail | Expected dùng chính sách cũ; sản phẩm đúng theo yêu cầu mới — false positive |
| T-02: tạo đơn | Pass | Chỉ kiểm tra HTTP 201; phát hiện đơn không được lưu — false negative |
| T-03: email xác nhận | Lúc pass, lúc fail | Test assert ngay sau khi gửi event; hệ thống cho phép xử lý bất đồng bộ trong SLA — test cần chờ theo oracle, hiện tại flaky/false alarm |

Hành động:

1. T-01: cập nhật test basis và expected sau khi xác nhận phiên bản chính sách; thêm test biên.
2. T-02: bổ sung assertion về bản ghi đơn, tổng tiền, trạng thái và tác động tồn kho theo yêu cầu; thêm integration/system test nếu cần.
3. T-03: xác nhận SLA, kiểm tra event và trạng thái gửi; dùng polling có timeout; giữ log của mọi lần fail và điều tra nếu vượt SLA.

Không nên gộp cả ba trường hợp thành “test automation không ổn định”. Mỗi trường hợp có nguyên nhân và cách xử lý khác nhau.

## 17. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Phân loại FP hay FN

Yêu cầu: tài khoản bị khóa không được đăng nhập. Test báo fail khi tài khoản bị khóa nhận HTTP 401, vì expected result trong test là HTTP 200.

**Câu hỏi:** Đây là FP hay defect?

**Đáp án gợi ý:** Nếu yêu cầu/contract xác nhận tài khoản bị khóa phải bị từ chối, sản phẩm đang thực hiện đúng; test dùng expected sai nên là false positive. Cần xác minh contract và thông điệp lỗi có đúng quy định trước khi kết luận.

### Bài tập 2 — Test pass nhưng thiếu hậu điều kiện

Test tạo đơn chỉ assert HTTP 201. Sau đó phát hiện đơn có tổng tiền sai.

**Câu hỏi:** Vì sao test có thể pass? Cần bổ sung oracle/assertion nào?

**Đáp án gợi ý:** Test chỉ kiểm tra mã phản hồi, không kiểm tra nội dung và dữ liệu đã lưu. Cần oracle về công thức tổng tiền, expected value độc lập, kiểm tra response và bản ghi đơn; bổ sung biên giảm giá/thuế/phí nếu có.

### Bài tập 3 — Phân biệt lỗi môi trường

Smoke test đăng nhập fail vì identity provider sandbox không truy cập được.

**Câu hỏi:** Có nên mở defect cho chức năng đăng nhập ngay không?

**Đáp án gợi ý:** Chưa đủ căn cứ. Kiểm tra health/kết nối sandbox, log và khả năng tái hiện khi dependency hoạt động. Ghi blocked hoặc issue môi trường theo quy trình; nếu lỗi vẫn tồn tại với dependency sẵn sàng, tiếp tục điều tra sản phẩm.

### Bài tập 4 — Nhận diện oracle phụ thuộc implementation

Test tính tổng gọi cùng hàm production để tạo expected rồi so sánh với actual.

**Câu hỏi:** Rủi ro là gì?

**Đáp án gợi ý:** Nếu hàm production sai, expected cũng sai theo, tạo false negative. Dùng dữ liệu chuẩn độc lập, công thức được review hoặc mô hình tham chiếu riêng.

### Bài tập 5 — Chọn test cho giá trị biên

Chính sách miễn phí giao hàng áp dụng từ 500.000 VND trở lên.

**Câu hỏi:** Chọn dữ liệu nào để phát hiện lỗi dùng phép so sánh lớn hơn thay vì lớn hơn hoặc bằng?

**Đáp án gợi ý:** 499.999, 500.000 và 500.001 VND. Trường hợp đúng bằng ngưỡng là quan trọng nhất để phân biệt hai phép so sánh.

### Bài tập 6 — Điều tra flaky test

Test xác minh email xác nhận có lúc pass, có lúc fail dù build không đổi. Email thường đến sau 2–5 giây.

**Câu hỏi:** Nên sửa thế nào?

**Đáp án gợi ý:** Xác minh SLA và oracle thời gian, quan sát event/queue, dùng polling có timeout theo SLA, kiểm tra duplicate và lưu trace. Không dùng sleep quá ngắn hoặc retry vô hạn. Nếu email vượt SLA, đó có thể là defect thật.

### Bài tập 7 — Đánh giá coverage

Bộ test có 98% line coverage nhưng không có test cho quyền truy cập và callback thanh toán lặp.

**Câu hỏi:** Có thể kết luận nguy cơ false negative thấp không?

**Đáp án gợi ý:** Không. Line coverage không chứng minh test kiểm tra đúng quyền hoặc idempotency. Cần test theo rủi ro, assertion và hậu điều kiện, thêm integration/system tests phù hợp.

### Bài tập 8 — Đọc confusion matrix

Một scanner trên benchmark có TP=40, FP=10, FN=20, TN=130.

**Câu hỏi:** Tính precision, recall và FNR.

**Đáp án gợi ý:**

- Precision = 40 / (40 + 10) = 80%.
- Recall = 40 / (40 + 20) ≈ 66,7%.
- FNR = 20 / (40 + 20) ≈ 33,3%.

Scanner có tỷ lệ cảnh báo đúng khá tốt nhưng vẫn bỏ sót khoảng một phần ba defect trong benchmark. Cần xem mức nghiêm trọng của các defect bị bỏ sót và tính đại diện của benchmark.

## 18. Checklist đánh giá độ tin cậy của bộ kiểm thử

### Đối với false positive

- [ ] Oracle có nguồn, phiên bản và người phê duyệt rõ.
- [ ] Expected result khớp điều kiện, đơn vị, ngưỡng, thời gian và ngoại lệ.
- [ ] Assertion không kiểm tra chi tiết ngoài contract.
- [ ] Dữ liệu, quyền, môi trường và dependency sẵn sàng.
- [ ] Test script, fixture, mock và cleanup đã được review.
- [ ] Test fail được tái hiện có kiểm soát trước khi kết luận defect.

### Đối với false negative

- [ ] Assertion kiểm tra hành vi và hậu điều kiện quan trọng, không chỉ status code.
- [ ] Có dữ liệu biên, negative cases, trạng thái và quyền.
- [ ] Các ranh giới tích hợp quan trọng có test phù hợp.
- [ ] Test double/mock không che giấu rủi ro ngoài scope.
- [ ] Có kiểm tra bất biến, retry, idempotency và concurrency khi liên quan.
- [ ] Coverage được đọc cùng chất lượng oracle, assertion và rủi ro.
- [ ] Defect đã biết được giữ thành regression tests.
- [ ] Test bị skip/blocked/not run được báo riêng, không tính là pass.

### Đối với toàn bộ suite

- [ ] Mỗi test có mục tiêu và lý do tồn tại.
- [ ] Kết quả gắn với build, môi trường, dữ liệu và thời điểm.
- [ ] Flaky tests được theo dõi và điều tra nguyên nhân.
- [ ] Mutation testing hoặc kỹ thuật đánh giá độ nhạy được dùng khi phù hợp.
- [ ] False alarm và defect escape được xem xét định kỳ.
- [ ] Rủi ro chưa có bằng chứng được nêu rõ trong báo cáo.

---

## Ghi nhớ

**False positive** là test báo lỗi khi sản phẩm thực tế đáp ứng yêu cầu; **false negative** là test báo pass khi sản phẩm có defect. False positive thường đến từ oracle sai, assertion quá chặt, dữ liệu hoặc môi trường không đúng, test code có lỗi và timing không ổn định. False negative thường đến từ assertion yếu, thiếu dữ liệu biên/negative cases, mock che giấu lỗi tích hợp, thiếu hậu điều kiện hoặc hiểu nhầm coverage. Một test fail cần được triage trước khi kết luận defect; một test pass chỉ chứng minh những điều mà oracle và assertion thực sự kiểm tra. Hãy dùng nguồn chuẩn độc lập, test theo rủi ro, kiểm tra hậu điều kiện, lưu bằng chứng, điều tra flaky tests và đánh giá độ nhạy của suite. Mục tiêu không phải tạo thật nhiều test xanh, mà là **giảm cảnh báo sai và tăng khả năng phát hiện những defect có ý nghĩa**.
